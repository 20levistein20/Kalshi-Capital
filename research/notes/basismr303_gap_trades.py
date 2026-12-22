"""BASISMR-303 measurement 3: take the gap-reversion rule literally on the 2-min tape and charge real costs (python3 -I).
Signal at row t uses only rows <= t: dev = gap - mean(gap of valid rows in the previous 3 h); enter at the touch (buy at ask if dev<=-th, sell at bid if dev>=+th),
exit when |dev|<0.25*th or after 120 min (touch again). Fee 12 bps per fill. No funding charged (conservative toward the strategy for HH shorts, favourable for HH longs).
Screened: 11 perps x 3 thresholds = 33 cells."""
import json, gzip
import numpy as np
T = json.load(gzip.open("research/notes/basismr303_tape_merged.json.gz")); B = json.load(open("data/meta/perp_bars.json"))
tot = []
for k in sorted(T):
    rows = np.array(T[k], float); ts, bid, ask, last, ref = rows.T
    mid = (bid + ask) / 2; spr = (ask - bid) / ref * 1e4; gap = (mid - ref) / ref * 1e4
    bts = np.array([b[0] for b in B[k]]); bop = np.array([b[4] for b in B[k]])
    idx = np.searchsorted(bts, ts, side="right") - 1
    opn = np.where(idx >= 0, bop[np.clip(idx, 0, None)], 0) == 1
    med = np.median(spr[opn & (spr < 60)]); ok = opn & (spr <= max(4 * med, 15))
    vi = np.where(ok)[0]
    dev = np.full(len(ts), np.nan); j0 = 0
    for jj, i in enumerate(vi):
        while ts[vi[j0]] < ts[i] - 3 * 3600: j0 += 1
        if jj - j0 >= 30: dev[i] = gap[i] - gap[vi[j0:jj]].mean()
    for th in (12, 24, 36):
        pnl = []; pos = 0; ent = 0; tent = 0
        for i in vi:
            if np.isnan(dev[i]): continue
            if pos == 0:
                if dev[i] <= -th: pos, ent, tent = 1, ask[i], ts[i]
                elif dev[i] >= th: pos, ent, tent = -1, bid[i], ts[i]
            else:
                if abs(dev[i]) < 0.25 * th or ts[i] - tent >= 7200:
                    ex = bid[i] if pos == 1 else ask[i]
                    pnl.append((pos * (ex - ent) / ent * 1e4, pos * (ex - ent) / ent * 1e4 - 24)); pos = 0
        if pnl:
            g = np.array(pnl)
            print(f"{k:16s} th {th:2d}: trades {len(g):2d}  gross(incl. spread) mean {g[:,0].mean():7.1f} bps  net of 24 bps fees mean {g[:,1].mean():7.1f}  wins {int((g[:,1]>0).sum())}")
            tot.append((k, th, len(g), g[:,1].mean(), g[:,1].sum()))
        else:
            print(f"{k:16s} th {th:2d}: trades  0")
n = sum(t[2] for t in tot)
print(f"\nall cells: {len(tot)} cells with trades, {n} trades, sum net {sum(t[4] for t in tot):.1f} bps, mean net per trade {sum(t[4] for t in tot)/max(n,1):.1f} bps")
print("cells with positive mean net:", [(t[0], t[1], t[2], round(t[3],1)) for t in tot if t[3] > 0])
