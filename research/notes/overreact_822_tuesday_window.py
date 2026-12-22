"""OVERREACT-822 pre-registered Tuesday-window measurement (frozen before any Tuesday frame was read).
Usage (read-only on data/, run after `bash scripts/sync_data.sh`):
  python3 -I research/notes/overreact_822_tuesday_window.py --date 2026-12-22 --event KXHORMUZWEEKLY-26DEC20 \
        --next KXHORMUZWEEKLY-26DEC27 [--results results.json]
results.json = {"KXHORMUZWEEKLY-26DEC20-T25": "yes", ...} copied from the public connector get_market `result` field
(missing results => quotes are printed but no stale-side verdict is computed; a missing result is fetched, never skipped).
Window = frames with ts in [date 13:00Z, date 16:00Z]; F-1 = last frame before 14:00Z, F0 = first frame >= 14:00Z.
STALE rung (pre-registered): decided side's ask a with net = 1 - a - fee/ct >= 0.05 and displayed size >= 50 lots,
fee/ct = ceil(0.07*C*a*(1-a) to the cent)/C with C = min(500, size/2) (the broker fills <= 50% of a displayed level).
YES-decided: ask = ya, size = yas. NO-decided: ask = 1 - yb, size = ybs (frames keep YES-side sizes only; NO size derived).
"""
import argparse, calendar, glob, gzip, json, math, time
import numpy as np
from math import erf, sqrt

ap = argparse.ArgumentParser()
ap.add_argument('--date', required=True); ap.add_argument('--event', required=True)
ap.add_argument('--next', default=None); ap.add_argument('--results', default=None)
a = ap.parse_args()
y, mo, d = map(int, a.date.split('-'))
t0 = calendar.timegm((y, mo, d, 13, 0, 0)); tp = calendar.timegm((y, mo, d, 14, 0, 0)); t1 = calendar.timegm((y, mo, d, 16, 0, 0))
def tt(t): return time.strftime('%m-%d %H:%M:%SZ', time.gmtime(t))
res = json.load(open(a.results)) if a.results else {}

frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    dd = json.load(gzip.open(f, 'rt'))
    if t0 <= dd['ts'] <= t1: frames.append((dd['ts'], dd['markets']))
print('window frames', len(frames), [tt(x[0]) for x in frames])
if not frames: print('NO FRAMES IN WINDOW: recorded as "no window" (not as a pass).'); raise SystemExit

def fee_ct(C, p):
    C = max(1, int(C)); return math.ceil(round(0.07 * C * p * (1 - p) * 100, 9)) / 100 / C
def Phi(x): return 0.5 * (1 + erf(x / sqrt(2)))
def fit(ms, ev):
    pts = [(m['strike']['floor'], (m['yb'] + m['ya']) / 2) for m in ms if m['event'] == 'K:' + ev and m.get('yb') is not None
           and m.get('ya') is not None and m['ya'] - m['yb'] <= 0.06 + 1e-9 and 0.03 <= (m['yb'] + m['ya']) / 2 <= 0.97]
    if len(pts) < 5: return None
    ks = np.array([p[0] for p in pts]); ys = np.array([p[1] for p in pts]); best = None
    for c in np.arange(8, 45, 0.1):
        for w in np.arange(1.5, 12, 0.1):
            e = float(np.sum((1 - np.array([Phi((k + 0.5 - c) / w) for k in ks]) - ys) ** 2))
            if best is None or e < best[0]: best = (e, c, w)
    return best[1], best[2]

for ts, ms in frames:
    tag = 'F-1' if ts < tp else 'F+'
    print('\n[%s] %s  (%+.0f s from 14:00:00Z)' % (tag, tt(ts), ts - tp))
    stale = []
    for m in sorted([m for m in ms if m['event'] == 'K:' + a.event], key=lambda m: m['strike']['floor']):
        tk = m['id'][2:]; r = res.get(tk)
        yb, ya, ybs, yas = m.get('yb'), m.get('ya'), m.get('ybs') or 0, m.get('yas') or 0
        line = '  T%-5g yes %s/%s  size %s/%s  status %s  result %s' % (m['strike']['floor'], yb, ya, ybs, yas, m.get('status'), r)
        if r in ('yes', 'no'):
            ask, size = (ya, yas) if r == 'yes' else ((1 - yb) if yb is not None else None, ybs)
            if ask is not None and size >= 50:
                C = min(500, size / 2); net = 1 - ask - fee_ct(C, ask)
                if net >= 0.05: stale.append((tk, r, ask, size, net, net * C)); line += '   <== STALE net %.3f' % net
        print(line)
    if res: print('  stale rungs: %d  total $ at <=500 lots/rung: %.0f' % (len(stale), sum(s[5] for s in stale)))
    if a.next:
        f1 = fit(ms, a.next); f0 = fit(ms, a.event)
        print('  fitted centre/width  decided week: %s   next week: %s' % (None if f0 is None else '%.1f/%.1f' % f0, None if f1 is None else '%.1f/%.1f' % f1))
