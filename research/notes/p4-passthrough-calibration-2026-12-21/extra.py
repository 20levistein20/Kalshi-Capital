import os
import sys, json, math, datetime as dt
import numpy as np
prod = sys.argv[1]
sys.argv = ["cal.py", prod]
import cal
from cal import *

out = {}
# shock weeks: |wholesale change over the 7 days ending t+7| >= 20c
def dW(a): return W[a] - W[a - 7]
orig = np.array(valid_origin)
shock = np.array([abs(dW(t + 7)) >= 0.20 or abs(dW(t)) >= 0.20 for t in orig])
out["n_origins"] = len(orig); out["n_shock"] = int(shock.sum())
def xc(sel, Ls=range(0, 15)):
    res = []
    for L in Ls:
        x = []; y = []
        for t in sel:
            a = t + 7 - L
            x.append(W[a] - W[a - 7]); y.append(R[t + 7] - R[t])
        res.append((L, float(np.corrcoef(x, y)[0, 1])))
    return res
out["xcorr_all"] = xc(orig); out["xcorr_calm"] = xc(orig[~shock]); out["xcorr_shock"] = xc(orig[shock])
# bootstrap argmax lag (calm and all), block 8
def boot_argmax(sel, reps=300):
    am = []
    n = len(sel)
    for _ in range(reps):
        idx = []
        while len(idx) < n:
            s = rng.integers(0, n); idx.extend(range(s, min(n, s + 8)))
        c = xc(sel[np.array(idx[:n])], range(0, 13)); am.append(max(c, key=lambda z: z[1])[0])
    am = np.array(am); return dict(p05=float(np.percentile(am, 5)), med=float(np.median(am)), p95=float(np.percentile(am, 95)), hist={int(k): int((am == k).sum()) for k in np.unique(am)})
out["argmax_boot_all"] = boot_argmax(orig); out["argmax_boot_calm"] = boot_argmax(orig[~shock])
# uncapped level-model profile on calm origins only (all sample)
cal.CAP = False
calm = orig[~shock]
(bc, tc) = cal.fit(calm, Ls=range(0, 16))
out["calm_uncapped_fit"] = dict(L=int(bc[1]), ku=float(bc[3][0]), kd=float(bc[3][1]), m=float(bc[3][2]), rmse7=math.sqrt(bc[0] / len(calm)))
out["calm_uncapped_profile"] = [(int(a), math.sqrt(b / len(calm)), float(c), float(d), float(e)) for a, b, c, d, e in tc]
shk = orig[shock]
(bs, ts_) = cal.fit(shk, Ls=range(0, 16))
out["shock_uncapped_fit"] = dict(L=int(bs[1]), ku=float(bs[3][0]), kd=float(bs[3][1]), m=float(bs[3][2]), rmse7=math.sqrt(bs[0] / len(shk)))
cal.CAP = True
# capped fit on calm only (forecast-relevant), full sample
(bc2, _t) = cal.fit(calm, Ls=range(0, 8))
out["calm_capped_fit"] = dict(L=int(bc2[1]), ku=float(bc2[3][0]), kd=float(bc2[3][1]), m=float(bc2[3][2]), rmse7=math.sqrt(bc2[0] / len(calm)), rw7=rmse(R[calm] - R[calm + 7]))
# asymmetry bootstrap on full-sample capped fit: P(ku>kd)
cnt = 0; diffs = []
for _ in range(120):
    n = len(orig); idx = []
    while len(idx) < n:
        s = rng.integers(0, n); idx.extend(range(s, min(n, s + 8)))
    (b5, _t) = cal.fit(orig[np.array(idx[:n])], Ls=range(0, 8))
    diffs.append(b5[3][0] - b5[3][1])
diffs = np.array(diffs)
out["asym_boot_full"] = dict(p_ku_gt_kd=float(np.mean(diffs > 0)), diff_pct=np.percentile(diffs, [5, 50, 95]).tolist())
# last-origin drift implied by full-sample fit (info only)
ff = json.load(open(os.path.join(cal.HERE,"results",f"out_{prod}.json")))["fit_full"]
t = np.array([N - 1 - ((N - 1 - di(dt.date(2026, 12, 14))) % 7)])  # Dec 14
t = np.array([di(dt.date(2026, 12, 14))])
P = simulate(t, ff["L"], ff["ku"], ff["kd"], ff["m"], hmax=14)
out["dec14"] = dict(R=float(R[t[0]]), W_last=float(W[t[0] - 1]), W_dec15=float(W[N - 1]), path=[float(x) for x in P[0, [0, 1, 3, 6, 7, 10, 14]]], gap=float(W[t[0]-1] + ff["m"] - R[t[0]]))
json.dump(out, open(os.path.join(cal.HERE,"results",f"extra_{prod}.json"), "w"), indent=1)
print("ok")
