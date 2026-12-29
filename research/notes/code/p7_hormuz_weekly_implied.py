"""P7 Hormuz weekly ladder: market-implied mean transit calls vs the settled print, by hours to close.
Paper-only measurement. Reads engine.panel (recorded 30-min frames + near-close frames). No look-ahead: each
frame's implied mean uses only that frame's quotes; the print is joined afterwards.
Implied mean = sum over integer K of P(X > K), with P from the mid of each two-sided rung (bid>0, ask>bid), linear
interpolation in K across missing rungs, P(X>K)=1 below the lowest quoted rung and 0 above the highest quoted
rung that has ask <= 0.05 (reported as 'wings assumed' so the reader can see the bias)."""
import sys, json, collections, statistics, re
sys.path.insert(0, '/home/claude/kalshi-capital')
from engine import panel
D = '/home/claude/kalshi-capital/data'
SER = sys.argv[1] if len(sys.argv) > 1 else 'KXHORMUZWEEKLY'
sv = json.load(open(D + '/meta/settle_values.json'))
prints = {k: v['v'] for k, v in sv.items() if v.get('series') == SER}
close = {k: v['close'] for k, v in sv.items() if v.get('series') == SER}
frames = collections.defaultdict(list)   # event -> [(ts, {K: mid})]
live = {}
for fr in panel.frames(D, fine=True):
    ts = fr['ts']; per = collections.defaultdict(dict)
    for m in fr['markets']:
        if m.get('series') != SER: continue
        ev = m['event']; K = (m.get('strike') or {}).get('floor')
        yb, ya = m.get('yb'), m.get('ya')
        if K is None or yb is None or ya is None or not (ya > yb) or ya <= 0: continue
        if yb <= 0 and ya > 0.05: continue
        per[ev][K] = ((yb + ya) / 2, ya - yb, m.get('close'))
    for ev, d in per.items():
        frames[ev].append((ts, d))
def implied(d):
    ks = sorted(d); lo, hi = ks[0], ks[-1]
    if len(ks) < 4: return None
    tot = 0.0
    for K in range(int(lo) - 0, int(hi)):
        # P(X>K) interpolated between quoted rungs
        a = max([k for k in ks if k <= K], default=None); b = min([k for k in ks if k >= K], default=None)
        if a is None or b is None: continue
        pa = d[a][0]; pb = d[b][0]
        p = pa if a == b else pa + (pb - pa) * (K - a) / (b - a)
        tot += p
    return lo + tot   # P(X>K)=1 for K<lo assumed
rows = []
for ev, fl in sorted(frames.items()):
    pr = prints.get(ev); cl = close.get(ev) or (list(fl[-1][1].values())[0][2] if fl else None)
    series = []
    for ts, d in fl:
        im = implied(d)
        if im is None or cl is None: continue
        series.append(((cl - ts) / 3600.0, im, len(d)))
    print(f"\n{ev}  print={pr}  frames_used={len(series)}")
    for hz in (168, 120, 96, 72, 48, 24, 12, 6, 3, 1):
        c = [s for s in series if abs(s[0] - hz) <= max(1.0, hz * 0.04)]
        if not c: continue
        c.sort(key=lambda s: abs(s[0] - hz)); s = c[0]
        err = (s[1] - pr) if pr is not None else None
        print(f"  h={hz:>4}  frame {s[0]:6.1f}h  implied mean {s[1]:6.2f}  rungs {s[2]:2d}" + (f"  err vs print {err:+.2f}" if err is not None else "  (live: unsettled)"))
    if pr is None and series:
        s = series[-1]; live[ev] = s
print('\nLIVE', {k: (round(v[0], 1), round(v[1], 2), v[2]) for k, v in live.items()})
