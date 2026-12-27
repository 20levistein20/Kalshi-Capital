#!/usr/bin/env python3
"""spreadmr-r-20261227 clock check: is the LAST hour before the 5 PM ET close quieter, on the perps' own hourly
candles (independent of every ladder), than the width the ladders quote assumes?  Read-only.

Run from the repo root:  python3 -I research/notes/spreadmr-r-20261227-clock.py > research/notes/spreadmr-r-20261227-clock.out.txt

For each daily-ladder close time C and the matching perp's hourly candles: k=1 is the candle ending at C (the last
hour), k=2 ends at C-1h, ... k=6 at C-5h.  r_k = ln(close_k / close_(k+1)) in bp from consecutive candle closes (a close
is used only if all seven closes C-6h..C exist).  Statistic: mean r^2 by k, the ratio of k=1 to the mean of k=2..6, and a
close-day bootstrap CI (seed 7).  One 1,080 bp single-hour Brent print (a glitch or a gap) dominates a raw mean, so every
series is also shown with r^2 winsorised at its own 99th percentile (all k together) and by median.
"""
import importlib, math, statistics, collections, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
L = importlib.import_module("spreadmr-r-20261227-lib")
import numpy as np

pr = L.panel.prints(L.DATA)
pc = L.panel.perp_candles(L.DATA)
cl = {t: {int(r[0]): r[4] for r in rows} for t, rows in pc.items()}
closes = collections.defaultdict(set)
for ev, p in pr.items():
    s, c = p.get("series"), p.get("close")
    if s in ("KXNATGASD", "KXBRENTD", "KXGOLDD", "KXSILVERD", "KXCOPPERD") and c:
        closes[L.und(s)].add(int(c))
g = np.random.default_rng(7)


def ratio_ci(arr, f):
    bs = []
    for _ in range(4000):
        a = arr[g.integers(0, len(arr), len(arr))]
        bs.append(f(a))
    return np.percentile(bs, [2.5, 97.5])


mean_ratio = lambda a: a[:, 0].mean() / a[:, 1:].mean()
med_ratio = lambda a: np.median(a[:, 0]) / np.median(a[:, 1:])
print("series  closes  full-7-candle closes | mean r^2 (bp^2) k=1..6 (raw)                                   | raw ratio  [95%]       | winsorised ratio [95%] | median ratio [95%]")
W = {}
for u in ("NATGAS", "BRENT", "GOLD", "SILVER", "COPPER"):
    cd = cl.get(L.PERP[u], {})
    obs = []
    for c in sorted(closes[u]):
        px = [cd.get(c - 3600 * j) for j in range(0, 7)]
        if any(x is None or x <= 0 for x in px):
            continue
        obs.append([math.log(px[j] / px[j + 1]) * 1e4 for j in range(6)])
    if len(obs) < 8:
        print(f"{u:7s} {len(closes[u]):4d}   {len(obs):4d} (too few)")
        continue
    arr = np.array(obs) ** 2
    cap = np.percentile(arr, 99)
    war = np.minimum(arr, cap)
    W[u] = war / war[:, 1:].mean()
    r = ratio_ci(arr, mean_ratio); rw = ratio_ci(war, mean_ratio); rm = ratio_ci(arr, med_ratio)
    print(f"{u:7s} {len(closes[u]):4d}   {len(obs):4d}                  | " + " ".join(f"{x:8.0f}" for x in arr.mean(axis=0)) +
          f" | {mean_ratio(arr):6.2f} [{r[0]:.2f},{r[1]:.2f}] | {mean_ratio(war):5.2f} [{rw[0]:.2f},{rw[1]:.2f}] (cap {cap:.0f}) | {med_ratio(arr):5.2f} [{rm[0]:.2f},{rm[1]:.2f}]")
if W:
    pooled = np.vstack(list(W.values()))
    n = len(pooled)
    bs = [pooled[g.integers(0, n, n)].mean(axis=0) for _ in range(4000)]
    k1 = np.array([b[0] for b in bs]); k12 = np.array([b[0] / b[1] for b in bs])
    print(f"\npooled, winsorised, each series scaled by its own k=2..6 mean: {n} close-events")
    print("   mean r^2 by k: " + ", ".join(f"k={k+1} {pooled[:,k].mean():.2f}" for k in range(6)))
    print(f"   last hour (k=1) / a typical earlier hour = {pooled[:,0].mean():.2f} [{np.percentile(k1,2.5):.2f}, {np.percentile(k1,97.5):.2f}]  (1.00 = an hour like the others)")
    print(f"   k=1 / k=2 = {pooled[:,0].mean()/pooled[:,1].mean():.2f} [{np.percentile(k12,2.5):.2f}, {np.percentile(k12,97.5):.2f}]; "
          f"last hour's share of the last two hours' variance = {pooled[:,0].mean()/(pooled[:,0].mean()+pooled[:,1].mean()):.2f} (a sqrt-time maker assumes 0.50)")
