#!/usr/bin/env python3
"""OVERREACT-841 step 4: calibration at fill vs settled outcome, rung level, clustered by close. READ-ONLY, no network.
python3 -I research/notes/overreact_841_calib.py > research/notes/overreact_841_calib.out.txt
Rules fixed before the join: frame = newest frame at or before close - L min (L in 120 primary, 60, 180) with >=4 qualifying rungs (events.json fits);
rungs: two-sided quote, spread <= 10c, mid in [0.05,0.95]; outcome by settle bracket (rungs strictly inside the bracket skipped).
Buy-YES net = y - ya - fee(ya); buy-NO net = (1-y) - (1-yb) - fee(yb)  (taker fee ceil(0.07*C*p*(1-p)), C=100 -> per contract).
Unit of analysis = one close (series-day): rungs of a close are one subject (LESSONS), so average within the close first.
"""
import json, math, os, numpy as np, collections
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
E = json.load(open(os.path.join(R, "research/notes/overreact_841_events.json")))
def fee(p, C=100): return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0 / C
np.random.seed(841)
for L in ("120", "60", "180"):
    per = []; allr = []
    for k, e in E.items():
        f = e["fits"].get(L)
        if not f: continue
        ry, rn, mids, ys = [], [], [], []
        for r in f["rungs"]:
            yb, ya = r["yb"], r["ya"]
            if yb is None or ya is None or yb <= 0 or ya < yb or ya - yb > 0.10 + 1e-9: continue
            mid = (yb + ya) / 2
            if not (0.05 <= mid <= 0.95): continue
            K = r["K"]
            if e["lo"] < K < e["hi"]: continue
            y = 1 if K <= e["lo"] else 0
            ry.append(y - ya - fee(ya)); rn.append((1 - y) - (1 - yb) - fee(yb)); mids.append(mid); ys.append(y)
            allr.append((mid, y))
        if ry: per.append((k, e["day"], len(ry), np.mean(ry), np.mean(rn), np.mean(mids), np.mean(ys)))
    n = len(per)
    Y = np.array([p[3] for p in per]); N = np.array([p[4] for p in per])
    print(f"\n=== lead {L}: {n} closes, {sum(p[2] for p in per)} rungs")
    print("  mean over closes of: mid %.3f  YES rate %.3f" % (np.mean([p[5] for p in per]), np.mean([p[6] for p in per])))
    for nm, a in (("buy YES at ask", Y), ("buy NO at 1-bid", N)):
        se = a.std(ddof=1) / math.sqrt(n)
        byday = collections.defaultdict(list)
        for p, v in zip(per, a): byday[p[1]].append(v)
        dm = [float(np.mean(v)) for v in byday.values()]
        print(f"  {nm}: net after fee {a.mean()*100:+.2f}c  (close-level se {se*100:.2f}c, t {a.mean()/se:+.2f}; by day means {[round(x*100,1) for x in dm]})  wins/closes>0: {int((a>0).sum())}/{n}")
    mids = np.array([m for m, y in allr]); ys = np.array([y for m, y in allr])
    print("  rung-level Brier %.4f vs 0.25 flat; calibration (pooled rungs, NOT independent): mid-bucket n, mean mid, YES rate" % np.mean((mids - ys) ** 2))
    for lo, hi in ((.05, .25), (.25, .5), (.5, .75), (.75, .95001)):
        m = (mids >= lo) & (mids < hi)
        if m.any(): print(f"    [{lo:.2f},{min(hi,0.95):.2f}): n {int(m.sum())}  mean mid {mids[m].mean():.3f}  YES {ys[m].mean():.3f}")
