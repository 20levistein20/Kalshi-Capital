#!/usr/bin/env python3
"""P6: how big would the barrier-feed vs perp gap have to be to turn a 'crossed' silver/gold LOWM strike into NO?
Empirical basis = perp hourly candle close at the settle hour vs the KXSILVERD / KXGOLDD settlement print (offset 0 h,
the alignment the PM's correction found right). Cushion = (strike - lowest perp hourly close in the window) / strike.
Reads data/ only. Run: python3 -I research/notes/code/p6_barrier_cushion_vs_basis.py"""
import sys, os, re, json, statistics as st
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'); sys.path.insert(0, R)
from engine import panel
D = os.path.join(R, 'data')
cand = panel.perp_candles(D)
prints = panel.prints(D)
CS = {'KXGOLDD': ('KXGOLDPERP', 0.001), 'KXSILVERD': ('KXSILVERPERP', 0.1)}
def ev_close(ev):  # KX..D-26DEC2217 -> close hour utc from the HH in the id is ET; use the print's own ts if present
    return None
out = {}
for series, (perp, cs) in CS.items():
    rows = cand.get(perp, [])
    by_end = {int(r[0]): r for r in rows}
    diffs = []
    for k, v in prints.items():
        if not k.split('-')[0].endswith(series): continue
        px = v[0] if isinstance(v, (list, tuple)) else (v.get('v') if isinstance(v, dict) else v)
        ts = v[1] if isinstance(v, (list, tuple)) and len(v) > 1 else (v.get('ts') if isinstance(v, dict) else None)
        if px is None or ts is None: continue
        ts = int(ts); h = ts - ts % 3600
        for cand_end in (h, h + 3600):          # candle ending on the hour of / just after the settle minute
            if cand_end in by_end and abs(cand_end - ts) <= 3600:
                c = by_end[cand_end][4] / cs
                diffs.append((c - float(px)) / float(px) * 1e4)
                break
    out[series] = diffs
    if diffs:
        a = [abs(x) for x in diffs]
        print(f"{series}: n={len(diffs)} mean {st.mean(diffs):+.1f} bp  mean|d| {st.mean(a):.1f}  p95|d| {sorted(a)[int(.95*len(a))-1]:.1f}  max|d| {max(a):.1f} bp")
    else:
        print(series, 'no aligned prints')
# cushion table, current window
w0 = 1796854800
for metal, perp, cs, strikes in (('GOLD', 'KXGOLDPERP', 0.001, [3600, 3650, 3700, 3750, 3800]),
                                 ('SILVER', 'KXSILVERPERP', 0.1, [41, 43, 44, 45, 46, 47])):
    cl = [r[4] / cs for r in cand[perp] if r[0] > w0]; lo = [r[3] / cs for r in cand[perp] if r[0] > w0]
    mc, ml = min(cl), min(lo)
    mx = max(abs(x) for x in out['KXGOLDD' if metal == 'GOLD' else 'KXSILVERD']) if out.get('KXGOLDD' if metal == 'GOLD' else 'KXSILVERD') else float('nan')
    print(f"\n{metal}: window n={len(cl)} hourly bars, lowest close {mc:.2f}, lowest wick {ml:.2f}; largest |perp-print| basis seen {mx:.1f} bp")
    for K in strikes:
        cu = (K - mc) / K * 1e4
        print(f"  K={K:<6} cushion over the lowest hourly CLOSE {cu:+7.1f} bp   over the lowest WICK {(K-ml)/K*1e4:+7.1f} bp   cushion/max-basis {cu/mx:+.1f}x")
