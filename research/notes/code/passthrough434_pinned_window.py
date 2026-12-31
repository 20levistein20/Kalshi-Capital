"""PASSTHROUGH-434 step 2: quotes on a path contract (KXAAAGASMAXM / MINM) between the moment the settled daily AAA print
pins it YES and the moment the venue closes it. Read-only. python3 -I research/notes/code/passthrough434_pinned_window.py
Frames: hourly candle frames (history; yb/ya = closing best bid/ask of the hour, sizes 0) and recorded frames (12-19 on).
A frame counts only if frame ts >= print settle ts + GRACE (default 15 min) and ts <= market close."""
import sys, re, datetime, collections, math
sys.path.insert(0, '.')
from engine import panel
from engine.fees import kalshi_fee
UTC = datetime.UTC
D = 'data'
GRACE = 15 * 60
def T(t): return datetime.datetime.fromtimestamp(t, UTC).strftime('%m-%d %H:%MZ')
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def edate(ev):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', ev); return datetime.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))
pr = panel.prints(D); oc = panel.outcomes(D); hm = panel.history_markets(D)
G = {edate(k): (v['v'], v['ts']) for k, v in pr.items() if v['series'] == 'KXAAAGASD'}
meta = {k: v['m'] for k, v in hm.items()}
SER = ('KXAAAGASMAXM', 'KXAAAGASMINM')
# recorded static fields
for fr in panel.frames(D):
    for m in fr['markets']:
        if m['series'] in SER: meta.setdefault(m['id'], m)
def res_of(k):
    o = oc.get(k)
    if o is None: return None, None
    return (o[0], o[1]) if isinstance(o, (list, tuple)) else (o.get('res'), o.get('ts'))
# pin time for every market: first daily print in the month that already satisfies it
pin = {}
for k, m in meta.items():
    if m['series'] not in SER: continue
    r, sts = res_of(k)
    if r is None: continue
    kind = 'min' if m['series'].endswith('MINM') else 'max'
    strike = m['strike']['cap'] if kind == 'min' else m['strike']['floor']
    d0 = edate(m['event']); first = d0.replace(day=1)
    for d in sorted(G):
        if d < first or d > d0: continue
        v, ts = G[d]
        if (kind == 'min' and v < strike) or (kind == 'max' and v > strike):
            pin[k] = (d, v, ts, strike, kind, m['close'], r, sts); break
print('path markets with a result', sum(1 for k, m in meta.items() if m['series'] in SER and res_of(k)[0] is not None), '| pinned by a published daily print before they closed:', len(pin))
# collect quotes in window
obs = collections.defaultdict(list)
def feed(frames):
    for fr in frames:
        ts = fr['ts']
        for m in fr['markets']:
            k = m['id']
            if k in pin:
                d, v, pts, strike, kind, close, r, sts = pin[k]
                if ts >= pts + GRACE and ts <= close + 1:
                    obs[k].append((ts, m.get('yb'), m.get('ya'), m.get('yas') or 0, m.get('hist', 0)))
first_ts = min(v[2] for v in pin.values()) - 3600
feed(panel.history_frames(D, start=first_ts))
feed(panel.frames(D, start=first_ts))
rows = []
for k in sorted(pin, key=lambda k: pin[k][2]):
    d, v, pts, strike, kind, close, r, sts = pin[k]
    q = sorted(set(obs.get(k, [])))
    n_ask = [x for x in q if x[2] is not None]
    best = min((x[2] for x in n_ask), default=None)
    print(f"{k.split(':')[1]:34s} pin print {d} {v:.4f} settled {T(pts)} | close {T(close)} (+{(close-pts)/3600:.1f}h) result {r} | frames {len(q)} with ask {len(n_ask)} | asks {[x[2] for x in n_ask][:8]} bids {[x[1] for x in q][:8]}")
    rows.append((k, d, pts, close, r, q))
# P&L of buying YES at each framed ask, net of taker fee, one bet per market per close day
print('\nper-market first frame after the print with an ask (taker YES, hold to settle):')
byday = collections.defaultdict(list)
for k, d, pts, close, r, q in rows:
    qa = [x for x in q if x[2] is not None]
    if not qa: continue
    ts, yb, ya, yas, hist = qa[0]
    fee = kalshi_fee(1, ya) if callable(kalshi_fee) else None
    pnl = (r - ya) - (fee or 0)
    byday[d].append((k, ts, ya, pnl, hist))
    print(f"  {k.split(':')[1]:34s} frame {T(ts)} ask {ya:.2f} result {r} fee/ct {fee:.4f} net {100*pnl:+.2f}c  {'candle' if hist else 'recorded'}")
