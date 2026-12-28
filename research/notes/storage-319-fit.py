"""STORAGE-319 shared helper: per-event, per-lead normal fit of the KXNATGASD / KXNATGASW ladders from Kalshi's hourly history frames
and recorded frames, plus the settlement print.  Read-only on data/. Run from the repo root: python3 -I research/notes/storage-319-fit.py
Frame caveats (roles/_COMMON.md): history frames carry the CLOSING best bid/ask of an hour, sizes 0, no perps; recorded frames are 30-min."""
import sys, math, re, datetime as dt, collections
sys.path.insert(0, '.')
from engine import panel
from statistics import NormalDist
from zoneinfo import ZoneInfo
ET = ZoneInfo('America/New_York')
N = NormalDist()
DATA = 'data'
SERIES = ('KXNATGASD', 'KXNATGASW')

def fit(rows, maxspread=0.04, lo=0.04, hi=0.96, minpts=3):
    """OLS of strike on Phi^-1(1-mid): K = c + s*z.  Returns (c, s, npts) in $; None if the rule fails."""
    pts = [(r['k'], (r['yb'] + r['ya']) / 2) for r in rows if lo < (r['yb'] + r['ya']) / 2 < hi and r['ya'] - r['yb'] <= maxspread + 1e-9]
    if len(pts) < minpts: return None
    xs = [N.inv_cdf(1 - m) for _, m in pts]; ys = [k for k, _ in pts]
    mx = sum(xs) / len(xs); my = sum(ys) / len(ys); sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0: return None
    s = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    if s <= 0: return None
    return my - s * mx, s, len(pts)

def load():
    """returns events: {event: {'close': ts, 'series':..., 'frames': {ts: [rows]}, 'print': v}}"""
    pr = panel.prints(DATA)
    ev = collections.defaultdict(lambda: {'frames': collections.defaultdict(list)})
    for f in panel.history_frames(DATA):
        for m in f['markets']:
            if m.get('series') in SERIES and m.get('strike') and m.get('yb') is not None:
                ya = m.get('ya')
                if ya is None and m.get('nb') is not None: ya = 1 - m['nb']
                if ya is None: continue
                e = ev[m['event']]; e['close'] = m['close']; e['series'] = m['series']
                e['frames'][f['ts']].append(dict(k=m['strike']['floor'], yb=m['yb'], ya=ya))
    for e, d in ev.items():
        d['print'] = pr.get(e, {}).get('v')
    return ev
if __name__ == '__main__':
    ev = load()
    print(len(ev), 'events with history frames')
    for e in sorted(ev, key=lambda x: ev[x].get('close', 0))[:5]:
        d = ev[e]; print(e, d['series'], len(d['frames']), d['print'], min(d['frames']), max(d['frames']))
