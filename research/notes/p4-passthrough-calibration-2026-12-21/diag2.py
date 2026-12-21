import os
import sys, json
import numpy as np
prod = sys.argv[1]; sys.argv = ["cal.py", prod]
import cal
from cal import *
o = json.load(open(os.path.join(cal.HERE,"results",f"out_{prod}.json"))); f = o["fit_lag"]
Ls, ku, kd, m = f["L"], f["ku"], f["kd"], f["m"]
res = {}
for nm, mm in (("fixed", m), ("m26", adaptive_margin(test_origins, Ls, nwk=26)), ("m52", adaptive_margin(test_origins, Ls, nwk=52))):
    P = simulate(test_origins, Ls, ku, kd, mm)
    res[nm] = {}
    for h in (1, 7, 14):
        pr = P[:, h] - R[test_origins]; rl = target_at(test_origins, h) - R[test_origins]; ok = ~np.isnan(rl)
        sl = np.polyfit(pr[ok], rl[ok], 1)[0]
        res[nm][h] = dict(sd_pred_c=100*float(np.std(pr[ok])), mean_abs_pred_c=100*float(np.mean(np.abs(pr[ok]))), sd_real_c=100*float(np.std(rl[ok])),
                          corr=float(np.corrcoef(pr[ok], rl[ok])[0, 1]), slope=float(sl), hit=float(np.mean(np.sign(pr[ok]) == np.sign(rl[ok]))),
                          share_gt2c=float(np.mean(np.abs(pr[ok]) > 0.02)), share_gt4c=float(np.mean(np.abs(pr[ok]) > 0.04)))
        # shrunk forecast rmse
        e_s = (sl * pr[ok]) - rl[ok]; res[nm][h]["rmse_shrunk_c_insample_slope"] = 100*rmse(e_s); res[nm][h]["rmse_rw_c"] = 100*rmse(-rl[ok])
# first-half vs second-half of test for fixed h=7 ratio
P = simulate(test_origins, Ls, ku, kd, m); half = len(test_origins) // 2
for nm, sl_ in (("test_first_half", slice(0, half)), ("test_second_half", slice(half, None))):
    oo = test_origins[sl_]; e = P[sl_, 7] - target_at(oo, 7); er = R[oo] - target_at(oo, 7); ok = ~np.isnan(e)
    res[nm] = dict(n=int(ok.sum()), ratio=rmse(e[ok]) / rmse(er[ok]), start=str(dd(oo[0])), end=str(dd(oo[-1])))
print(json.dumps(res, indent=1))
json.dump(res, open(os.path.join(cal.HERE,"results",f"diag2_{prod}.json"), "w"), indent=1)
