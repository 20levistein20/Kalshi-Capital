#!/usr/bin/env python3
"""OVERREACT-841 step 5: arithmetic for the kill rule: fees, break-even slope, closes needed, ICC. READ-ONLY, no network.
python3 -I research/notes/overreact_841_power.py > research/notes/overreact_841_power.out.txt
"""
import json, math, os, numpy as np, collections
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
E = json.load(open(os.path.join(R, "research/notes/overreact_841_events.json")))
def fee_total(p, C): return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0    # dollars on the order: 0.07*C*p*(1-p) dollars rounded UP to the cent
print("taker fee on the order, dollars (ceil to cent), per contract in cents:")
for p in (0.2, 0.35, 0.5, 0.65, 0.8):
    print("  p=%.2f  C=10: $%.2f (%.1fc/ct)   C=100: $%.2f (%.2fc/ct)   C=500: $%.2f (%.2fc/ct)" % (p, fee_total(p, 10), fee_total(p, 10) / 10 * 100, fee_total(p, 100), fee_total(p, 100) / 100 * 100, fee_total(p, 500), fee_total(p, 500) / 500 * 100))
# primary table
rows = []
for k, e in E.items():
    f1, f0 = e["fits"]["120"], e["fits"]["240"]
    rows.append((e["day"], e["series"], (f1["c"] - f0["c"]) / f1["w"], ((e["lo"] + e["hi"]) / 2 - f1["c"]) / f1["w"], f1["w"], (e["hi"] - e["lo"]) / f1["w"]))
S = np.array([r[2] for r in rows]); Z = np.array([r[3] for r in rows])
print("\nsd(s) = %.2f  sd(z) = %.2f  mean bracket width / w = %.2f (bracket-midpoint z has error up to half of that)" % (S.std(ddof=1), Z.std(ddof=1), np.mean([r[5] for r in rows])))
# one-way ICC by day
for nm, V in (("z", Z), ("s", S)):
    g = collections.defaultdict(list)
    for r, v in zip(rows, V): g[r[0]].append(v)
    k = len(g); m = len(rows) / k; grand = V.mean()
    msb = sum(len(v) * (np.mean(v) - grand) ** 2 for v in g.values()) / (k - 1)
    msw = sum(((np.array(v) - np.mean(v)) ** 2).sum() for v in g.values()) / (len(rows) - k)
    icc = (msb - msw) / (msb + (m - 1) * msw)
    print("ICC of %s across the 6 closes of one day (3 days): %.2f  (design effect 1+(m-1)*icc = %.2f)" % (nm, icc, 1 + (m - 1) * max(icc, 0)))
# break-even slope for the ATM fade: probability shift = rho*|s|*phi(0) = 0.399*rho*|s|; one-way cost = fee(~2c at C=100) + half spread (~0.5c)
wall = 0.020 + 0.005
for smin in (0.5, 0.75, 1.0):
    big = np.abs(S) >= smin
    print("|s|>=%.2f: %d of %d closes (%.0f%%); mean |s| there %.2f; break-even reversion rho = wall/(0.399*mean|s|) = %.3f" % (smin, big.sum(), len(S), 100 * big.mean(), np.abs(S[big]).mean(), wall / (0.399 * np.abs(S[big]).mean())))
# closes needed
sdres = math.sqrt(max(Z.var(ddof=1) - 0, 0.0)); sds = S.std(ddof=1)
print("\nCloses needed for a 2-standard-error test of the slope b (z on s), se(b) = sd_resid/(sd_s*sqrt(n)), sd_resid ~ %.2f, sd_s %.2f:" % (sdres, sds))
for b in (0.1, 0.2, 0.3):
    n = (2 * sdres / (sds * b)) ** 2
    print("  |b| = %.1f -> n = %.0f closes (x design effect for day clustering)" % (b, n))
print("Closes needed for the held-to-settle fade P&L (sd ~0.52 per close at the ATM rung) at 2 se:")
for e_ in (0.03, 0.05, 0.10):
    print("  mean net +%.0fc -> n = %.0f closes" % (e_ * 100, (2 * 0.52 / e_) ** 2))
print("\nIndependent-close accrual: 6 ladders per trading day (Brent, copper, gold, silver, natgas, WTI); 18 settled by 12-23; 12-24 adds 6 (24); 12-28..12-31 add 24 (48); 01-04..01-07 adds 24 (72), if every ladder is listed daily (holiday listings not verified).")
