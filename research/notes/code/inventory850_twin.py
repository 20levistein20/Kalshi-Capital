"""INVENTORY-850 (iii): month-end ladder (KX<U>MON) vs the daily/weekly ladder (KX<U>D / KX<U>W) that closes on the SAME day and prints on the SAME 5 PM ET
fixing, history months 2026-08-31, 09-30, 10-30, 11-30 (in sample, panel defaults; hourly CLOSING quotes, size 0; five underlyings).
Run: python3 -I research/notes/code/inventory850_twin.py   (read-only; deterministic)
Hard lock on an EXACT shared strike K (same sentence, same print): buy YES at one ladder's ask + buy NO at the other's (1 - yes_bid):
   net = yb_other - ya_this - fee(ya_this) - fee(1 - yb_other)  per contract (>= 0 is a pure arbitrage whatever the print).
Frames: every hourly frame in the last 24 h before the close where both rungs have both sides quoted. One frame is not independent of the next; the
unit for any P&L statement would be the close DAY (4 of them; the five underlyings on one day are one day), so this script prints counts, not a t.
"""
import collections, sys, time
sys.path.insert(0, '/home/claude/kalshi-capital/research/notes/code')
from inventory850_lib import *
PAIRS = {'GOLD': ('KXGOLDMON', ('KXGOLDD', 'KXGOLDW')), 'SILVER': ('KXSILVERMON', ('KXSILVERD', 'KXSILVERW')), 'COPPER': ('KXCOPPERMON', ('KXCOPPERD', 'KXCOPPERW')),
         'BRENT': ('KXBRENTMON', ('KXBRENTD', 'KXBRENTW')), 'NATGAS': ('KXNATGASMON', ('KXNATGASD', 'KXNATGASW'))}
allser = set(PAIRS[u][0] for u in PAIRS) | set(s for u in PAIRS for s in PAIRS[u][1])
hm = panel.history_markets(D)
out = panel.outcomes(D)
info = {}
for mid, r in hm.items():
    m = r['m']
    if m.get('series') in allser:
        info[mid] = (m['series'], m['event'], m['close'], (m.get('strike') or {}).get('floor'), (m.get('strike') or {}).get('type'))
# frames: (ts, {mid: (yb, ya)})
fr_by = collections.defaultdict(list)
for fr in panel.history_frames(D):
    d = {}
    for m in fr['markets']:
        if m['id'] in info and m.get('yb') is not None and m.get('ya') is not None and m['ya'] > m['yb']:
            d[m['id']] = (m['yb'], m['ya'])
    if d:
        fr_by[fr['ts']] = d
tried = 0
tot_frames = 0; lock_frames = 0; best = {}
soft = collections.defaultdict(list)
cnt_pairs = 0
for u, (mon, others) in PAIRS.items():
    monev = collections.defaultdict(dict)
    for mid, (s, e, c, K, ty) in info.items():
        if s == mon and ty in ('greater', 'greater_or_equal'):
            monev[e][K] = (mid, c)
    for e, rungs in sorted(monev.items()):
        suffix = e.split('-')[-1]
        twin = None
        for o in others:
            tw = {K: (mid, c) for mid, (s, ee, c, K, ty) in info.items() if s == o and ee.split('-')[-1] == suffix and ty in ('greater', 'greater_or_equal')}
            if tw:
                twin = (o, tw)
        if not twin:
            continue
        o, tw = twin
        shared = sorted(set(rungs) & set(tw))
        close = max(c for _, c in rungs.values())
        res_ok = all(out.get(rungs[K][0]) is not None and out.get(tw[K][0]) is not None for K in shared)
        agree = sum(1 for K in shared if out[rungs[K][0]][0] == out[tw[K][0]][0]) if res_ok else None
        nfr = 0; nlock = 0; mx = -9; dm = []
        for ts, d in fr_by.items():
            ttc = (close - ts) / 3600.0
            if not (0.4 <= ttc <= 24.5):
                continue
            for K in shared:
                a, b = rungs[K][0], tw[K][0]
                if a in d and b in d:
                    (ybA, yaA), (ybB, yaB) = d[a], d[b]
                    nfr += 1
                    dm.append(((ybA + yaA) / 2 - (ybB + yaB) / 2, (yaA - ybA), (yaB - ybB), K, ttc))
                    for (ask, bid) in ((yaA, ybB), (yaB, ybA)):      # buy YES at one ask, NO at the other's bid
                        net = bid - ask - fee_c(ask) - fee_c(1 - bid)
                        if net > mx: mx = net
                        if net > 0: nlock += 1
        tot_frames += nfr; lock_frames += nlock
        cnt_pairs += 1
        adm = sorted(abs(x[0]) for x in dm)
        med = adm[len(adm) // 2] if adm else float('nan')
        print(f'{u:7s} {suffix} twin {o:9s} shared strikes {len(shared):2d} results agree {agree}/{len(shared)}  rung-frames(both sides quoted, 0.4-24.5h) {nfr:4d}  lock net>0 on {nlock:3d}  best net {100*mx if nfr else float("nan"):+6.2f}c  median |mid_MON-mid_twin| {100*med:5.2f}c  median spreads {100*sorted(x[1] for x in dm)[len(dm)//2] if dm else float("nan"):.0f}c/{100*sorted(x[2] for x in dm)[len(dm)//2] if dm else float("nan"):.0f}c')
print(f'twin events {cnt_pairs}; rung-frames {tot_frames}; hard-lock net>0 on {lock_frames}')

# ---- detail of every lock frame (net > 0) printed whole ----
print('== lock frames (net>0), hourly closing quotes ==')
for u, (mon, others) in PAIRS.items():
    for o in others:
        ids = {}
        for mid, (s, e, c, K, ty) in info.items():
            if s in (mon, o) and e.split('-')[-1] == '26OCT3017' and ty in ('greater', 'greater_or_equal'):
                ids[(s, K)] = (mid, c)
        shared = sorted(set(K for (s, K) in ids if s == mon) & set(K for (s, K) in ids if s == o))
        for ts, d in sorted(fr_by.items()):
            for K in shared:
                a, b = ids[(mon, K)][0], ids[(o, K)][0]
                if a in d and b in d:
                    (ybA, yaA), (ybB, yaB) = d[a], d[b]
                    for nm, (ask, bid, askid, bidid) in (('YES MON/NO twin', (yaA, ybB, mon, o)), ('YES twin/NO MON', (yaB, ybA, o, mon))):
                        net = bid - ask - fee_c(ask) - fee_c(1 - bid)
                        if net > 0:
                            print(f'{u} K={K:g} {nm}: ask {ask:.2f} bid {bid:.2f} net {100*net:+.2f}c  ttc {(ids[(mon,K)][1]-ts)/3600:.1f}h  MON {ybA:.2f}/{yaA:.2f} twin {ybB:.2f}/{yaB:.2f}  ({time.strftime("%m-%d %H:%MZ", time.gmtime(ts))})')
