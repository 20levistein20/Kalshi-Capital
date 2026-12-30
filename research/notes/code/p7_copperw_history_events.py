#!/usr/bin/env python3
"""P7 measurement, not a bot. KXCOPPERW (weekly copper ladder) by EVENT on every frame the panel holds (Kalshi's own hourly
history + recorded frames). Question: calibration.py --history flagged YES 75-90c at 2-6 h and YES 90-100c as 'unproven'
(no losing event). Print every event, its qualifying rungs and result, so the zero-loss claim can be read, not trusted.
Rule fixed before the run: last frame of each market with 2 <= hours to close < 6, two-sided quote, spread <= 5c, buy YES at
the ask; band by YES mid. Fee 0.07*p*(1-p) per contract rounded up to the cent over a lot of 100. Nested rungs of one event
are ONE bet (mean over the event's rungs). History quotes are the closing bid/ask of the hour (sizes unknown).
Repro: python3 -I research/notes/code/p7_copperw_history_events.py"""
import math, sys, collections
sys.path.insert(0, '.')
from engine import panel
D = 'data'
SER = sys.argv[1] if len(sys.argv) > 1 else 'KXCOPPERW'
out = panel.outcomes(D)
last = {}
for f in panel.history_frames(D):
    for m in f['markets']:
        if m.get('series') != SER: continue
        h = (m['close'] - f['ts']) / 3600
        if not (2 <= h < 6): continue
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or not (0 < yb <= ya < 1): continue
        last[m['id']] = (f['ts'], h, yb, ya, m['event'], m['close'])
for f in panel.frames(D):
    for m in f['markets']:
        if m.get('series') != SER: continue
        h = (m['close'] - f['ts']) / 3600
        if not (2 <= h < 6): continue
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or not (0 < yb <= ya < 1): continue
        last[m['id']] = (f['ts'], h, yb, ya, m['event'], m['close'])
def fee(p): return math.ceil(0.07 * 100 * p * (1 - p) - 1e-9) / 100 * 100  # cents per contract at lot 100
def res(i):
    r = out.get(i)
    if r is None: return None
    r = r[0] if isinstance(r, (list, tuple)) else r
    return r if r in (0, 1, 0.0, 1.0) else None
bands = [(75, 90), (90, 100), (50, 75)]
for lo, hi in bands:
    ev = collections.defaultdict(list)
    for i, (ts, h, yb, ya, e, cl) in last.items():
        if ya - yb > 0.05: continue
        mid = 100 * (yb + ya) / 2
        if not (lo <= mid < hi): continue
        r = res(i)
        if r is None: continue
        ev[(e, cl)].append(100 * r - 100 * ya - fee(ya))
    print(f"\n== {SER} YES mid {lo}-{hi}c, last frame 2-6 h before close: {len(ev)} events")
    tot = []
    for (e, cl), v in sorted(ev.items(), key=lambda x: x[0][1]):
        m = sum(v) / len(v); tot.append(m)
        print(f"  {e:28s} rungs {len(v):2d} mean net {m:+7.2f}c  worst rung {min(v):+7.2f}c")
    if tot:
        n = len(tot); mu = sum(tot) / n
        sd = (sum((x - mu) ** 2 for x in tot) / (n - 1)) ** .5 if n > 1 else float('nan')
        t = mu / (sd / n ** .5) if sd == sd and sd > 0 else float('nan')
        print(f"  events {n}  mean {mu:+.2f}c  sd {sd:.2f}  t {t:.2f}  losing events {sum(x<0 for x in tot)}")
        # break-even loss rate at this mean win
        wins = [x for x in tot if x > 0]
        if wins:
            w = sum(wins) / len(wins)
            print(f"  mean winning event +{w:.2f}c; a loss costs about -90c: break-even loss rate {w/(w+90)*100:.1f}%; "
                  f"Clopper-Pearson one-sided 95% upper bound on loss rate after 0 of {n}: {(1-0.05**(1/n))*100:.1f}%")
