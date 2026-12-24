#!/usr/bin/env python3
"""OVERREACT-841 step 2: settle-outcome test of ladder over/under-reaction. READ-ONLY, no network. Needs overreact_841_events.json (step 1).
Run: python3 -I research/notes/overreact_841_test.py > research/notes/overreact_841_test.out.txt
PRE-DECLARED (fixed before the outcome join; the three sensitivity leads are printed, none dropped):
 primary: ladder fit at the newest frame at or before close-120 min (c1,w1,t1); prior fit at the newest frame at or before close-240 min (c0,t0);
          shock s = (c1-c0)/w1  (centre move in widths); settle z = ((L+U)/2 - c1)/w1.   H1 (overreaction): slope of z on s is negative.
 fade rule: s>0 -> buy NO on the rung nearest c1 at the NO ask (1-yb); s<0 -> buy YES at ya; hold to settlement; fee ceil(0.07*C*p*(1-p)) with C=100.
 filter variant: |s| >= 0.5 only.  Events with the nearest rung strictly inside the settle bracket are excluded (outcome unknown).
"""
import json, math, os, random
import numpy as np
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
E = json.load(open(os.path.join(R, "research/notes/overreact_841_events.json")))
def fee(p, C=100): return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0 / C
random.seed(841); np.random.seed(841)
def run(lead1, lead0, label, smin=0.0, verbose=True):
    rows = []
    for key, e in E.items():
        f1, f0 = e["fits"].get(str(lead1)), e["fits"].get(str(lead0))
        if not f1 or not f0: continue
        c1, w1, c0 = f1["c"], f1["w"], f0["c"]
        s = (c1 - c0) / w1
        zmid = ((e["lo"] + e["hi"]) / 2 - c1) / w1
        zlo, zhi = (e["lo"] - c1) / w1, (e["hi"] - c1) / w1
        # nearest rung to c1 with a two-sided quote
        cand = [r for r in f1["rungs"] if r["yb"] is not None and r["ya"] is not None and r["yb"] > 0 and r["ya"] >= r["yb"]]
        if not cand: continue
        r = min(cand, key=lambda r: abs(r["K"] - c1))
        K = r["K"]
        if e["lo"] < K < e["hi"]: y = None
        else: y = 1 if K <= e["lo"] else 0
        rows.append(dict(key=key, day=e["day"], series=e["series"], s=s, z=zmid, zlo=zlo, zhi=zhi, w=w1, lead1=f1["lead_true"], lead0=f0["lead_true"], K=K, yb=r["yb"], ya=r["ya"], y=y, c1=c1, c0=c0))
    n = len(rows)
    if verbose: print(f"\n=== {label}: lead1={lead1} lead0={lead0}  n events={n}")
    S = np.array([r["s"] for r in rows]); Z = np.array([r["z"] for r in rows])
    if verbose:
        for r in rows:
            print(f"  {r['key']:14s} lead {r['lead1']:4.0f}/{r['lead0']:4.0f}  c0 {r['c0']:9.4f} c1 {r['c1']:9.4f} w {r['w']:.4f}  s {r['s']:+.2f}  settle in ({r['zlo']:+.2f},{r['zhi']:+.2f}] w  rung K {r['K']} yb {r['yb']} ya {r['ya']} y={r['y']}")
    print(f"  mean z {Z.mean():+.3f}  sd z {Z.std(ddof=1):.3f}  (calibrated ladder: mean 0, sd ~1; bracket-midpoint z, censoring error up to half the bracket)")
    X = np.vstack([np.ones(n), S]).T
    b = np.linalg.lstsq(X, Z, rcond=None)[0]
    res = Z - X @ b; s2 = res @ res / (n - 2); se = math.sqrt(s2 / ((S - S.mean()) ** 2).sum())
    corr = np.corrcoef(S, Z)[0, 1]
    perm = [np.corrcoef(np.random.permutation(S), Z)[0, 1] for _ in range(20000)]
    pneg = float(np.mean(np.array(perm) <= corr))
    print(f"  OLS z = a + b*s : a {b[0]:+.3f}  b {b[1]:+.3f} (se {se:.3f}, t {b[1]/se:+.2f})  corr {corr:+.3f}  perm one-sided P(corr<=obs) {pneg:.3f}  (b<0 = reversion/overreaction)")
    # leave-one-day-out and leave-one-series-out slopes
    for g in ("day", "series"):
        vals = []
        for gv in sorted(set(r[g] for r in rows)):
            idx = [i for i, r in enumerate(rows) if r[g] != gv]
            if len(idx) > 3:
                vals.append((gv, np.polyfit(S[idx], Z[idx], 1)[0]))
        print(f"  leave-one-{g}-out slopes: " + ", ".join(f"{a}:{v:+.2f}" for a, v in vals))
    # fade P&L held to settle at the ATM rung
    pl = []
    for r in rows:
        if r["y"] is None or abs(r["s"]) < smin: continue
        if r["s"] > 0: p = 1 - r["yb"]; side = "NO"; win = 1 - r["y"]
        else: p = r["ya"]; side = "YES"; win = r["y"]
        net = win - p - fee(p)
        # naive "always YES" and "always NO" nulls on same rung for context
        pl.append((r["key"], side, p, win, net, r["s"]))
    if pl:
        a = np.array([x[4] for x in pl])
        print(f"  FADE held to settle (|s|>={smin}): n={len(a)} wins {sum(x[3] for x in pl)}  mean net {a.mean()*100:+.2f}c/contract  sd {a.std(ddof=1)*100:.1f}c  se {a.std(ddof=1)/math.sqrt(len(a))*100:.1f}c")
        for x in pl: print(f"     {x[0]:14s} s {x[5]:+.2f} buy {x[1]} at {x[2]:.2f} win {x[3]} net {x[4]*100:+.1f}c")
        # momentum = the opposite side
        print(f"  (sign flipped: continuation would be {-a.mean()*100 - 2*np.mean([fee(x[2]) for x in pl])*100:+.2f}c before... see note: gross fade {np.mean([x[3]-x[2] for x in pl])*100:+.2f}c, fees {np.mean([fee(x[2]) for x in pl])*100:.2f}c)")
    return rows
run(120, 240, "PRIMARY")
run(60, 180, "sens 60/180")
run(180, 300, "sens 180/300")
run(120, 240, "PRIMARY |s|>=0.5", smin=0.5, verbose=False)
