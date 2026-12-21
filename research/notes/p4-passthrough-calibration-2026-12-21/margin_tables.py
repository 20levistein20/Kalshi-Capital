"""Margin stability at the live bot's lag form (retail Monday minus wholesale L days earlier) and one extra variant:
symmetric speed fitted on the fit window (variant #8, disclosed in the note)."""
import os, sys, json
import numpy as np
prod = sys.argv[1]; sys.argv = ["cal.py", prod]
import cal
from cal import *
from scipy.optimize import minimize
out = {}
for L in (5, 6):
    ts, mo = margin_obs(L); mo = np.array(mo)
    yrs = {}
    for t, v in zip(ts, mo): yrs.setdefault(dd(t).year, []).append(v)
    tab = {y: dict(n=len(v), med=float(np.median(v)), q25=float(np.percentile(v, 25)), q75=float(np.percentile(v, 75)), mn=float(min(v)), mx=float(max(v))) for y, v in yrs.items()}
    seas = {"DJF": (12, 1, 2), "MAM": (3, 4, 5), "JJA": (6, 7, 8), "SON": (9, 10, 11)}
    st = {}
    for s_, ms_ in seas.items():
        v = [x for t, x in zip(ts, mo) if dd(t).month in ms_]
        st[s_] = dict(n=len(v), med=float(np.median(v)), q25=float(np.percentile(v, 25)), q75=float(np.percentile(v, 75)))
    fitm = [x for t, x in zip(ts, mo) if t + 7 <= di(SPLIT)]; tstm = [x for t, x in zip(ts, mo) if t >= TEST_START]
    rm26 = np.array([np.median(mo[max(0, i - 25): i + 1]) for i in range(len(mo))])
    rm8 = np.array([np.median(mo[max(0, i - 7): i + 1]) for i in range(len(mo))])
    out[f"L{L}"] = dict(by_year=tab, by_season=st,
        fit=dict(med=float(np.median(fitm)), q25=float(np.percentile(fitm, 25)), q75=float(np.percentile(fitm, 75)), sd=float(np.std(fitm))),
        test=dict(med=float(np.median(tstm)), q25=float(np.percentile(tstm, 25)), q75=float(np.percentile(tstm, 75)), sd=float(np.std(tstm))),
        overall=dict(med=float(np.median(mo)), q05=float(np.percentile(mo, 5)), q95=float(np.percentile(mo, 95)), iqr=float(np.percentile(mo, 75) - np.percentile(mo, 25))),
        roll26=dict(min=float(rm26[26:].min()), max=float(rm26[26:].max()), last=float(rm26[-1])), roll8=dict(min=float(rm8[8:].min()), max=float(rm8[8:].max()), last=float(rm8[-1])),
        weekly_change_sd=float(np.std(np.diff(mo))), last6=[(str(dd(t)), float(v)) for t, v in list(zip(ts, mo))[-6:]],
        lag1_autocorr=float(np.corrcoef(mo[:-1], mo[1:])[0, 1]), lag13_autocorr=float(np.corrcoef(mo[:-13], mo[13:])[0, 1]))
# symmetric-k variant
ofit = json.load(open(os.path.join(HERE, "results", f"out_{prod}.json")))
Ls = ofit["fit_lag"]["L"]
def sse_sym(theta): return sse_params([theta[0], theta[0], theta[1]], Ls, fit_origins)
r = minimize(sse_sym, [0.03, float(ofit["fit_lag"]["m"])], method="Nelder-Mead")
k, m = float(r.x[0]), float(r.x[1])
P = simulate(test_origins, Ls, k, k, m); sym = {"k": k, "m": m}
for h in (1, 3, 7, 10, 14):
    tg = target_at(test_origins, h); e = P[:, h] - tg; erw = R[test_origins] - tg; ok = ~np.isnan(e)
    sym[f"h{h}"] = dict(rmse_c=100 * rmse(e[ok]), rw_c=100 * rmse(erw[ok]), ratio=rmse(e[ok]) / rmse(erw[ok]), dm_t=nw_t(erw[ok] ** 2 - e[ok] ** 2),
                       ci=block_boot_ratio(e, erw, reps=1000))
out["sym_variant"] = sym
json.dump(out, open(os.path.join(HERE, "results", f"margin_{prod}.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
