"""SPREADMR-205 part 3: (a) family-wise (max-T) p of the Engle-Granger statistic over ALL pairs of the nine non-product perps,
so the three pairs named in the brief are not graded as if they had been picked blind; (b) a split-sample out-of-sample EG
check: hedge ratio from one half, AR(1) of the residual on the other half with beta frozen; (c) volume split of the
reversion signal.  Common-sign wild bootstrap null (no cointegration), seed 2051.
Run from the repo root:  python3 -I research/notes/spreadmr-205-family.py"""
import importlib.util, os, sys, math, itertools
import numpy as np
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("c205", os.path.join(here, "spreadmr-205-common.py"))
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
cand, bars, tape, cfg = C.load()
rng = np.random.default_rng(2051)

NINE = ["ALUMINUM", "BRENT", "COPPER", "GOLD", "HH", "PALLADIUM", "PLATINUM", "SILVER", "WTI"]
TKX = dict(C.TK); TKX.update({"BRENT": "KXBRENTFUTURE", "HH": "KXHHGASFUTURE", "WTI": "KXWTIFUTURE"})
C.TK.update(TKX)
cl = {nm: C.candles(cand, nm) for nm in NINE}
ts = np.array(sorted(set.intersection(*[set(cl[nm]) for nm in NINE])), dtype=np.int64)
LP = np.log(np.array([[cl[nm][k][3] for k in ts] for nm in NINE]))
mask = np.diff(ts) == 3600
n = len(ts)
print("9-perp common grid: %d rows, %d consecutive steps" % (n, mask.sum()))
B = 3000
d = np.diff(LP, axis=1)
eps = rng.choice([-1.0, 1.0], size=(B, n - 1))
SIM = np.concatenate([np.repeat(LP[:, :1][None], B, 0), LP[:, :1][None] + np.cumsum(eps[:, None, :] * d[None], axis=2)], axis=2)  # (B, 9, n)


def obs_t(i, j):
    c, beta, xr = C.eg_series(LP[i], LP[j])
    a, b, t, s = C.ar1(xr[:-1][mask], np.diff(xr)[mask])
    return t


stat_obs, stat_sim = {}, {}
for i, j in itertools.combinations(range(len(NINE)), 2):
    t_ij = min(obs_t(i, j), obs_t(j, i))
    ts1, _, _ = C.eg_batch(SIM[:, i], SIM[:, j], mask)
    ts2, _, _ = C.eg_batch(SIM[:, j], SIM[:, i], mask)
    stat_obs[(i, j)] = t_ij
    stat_sim[(i, j)] = np.minimum(ts1, ts2)
keys = list(stat_obs)
minsim = np.min(np.stack([stat_sim[k] for k in keys], 1), axis=1)       # family min t per draw
print("family = %d pairs x best orientation. Family 5%% critical value of the min t: %.2f" % (len(keys), np.percentile(minsim, 5)))
rows = sorted(keys, key=lambda k: stat_obs[k])
print("%-22s %7s %9s %9s" % ("pair (best orientation)", "EG t", "single p", "max-T p"))
for k in rows[:8]:
    sp = float((stat_sim[k] <= stat_obs[k]).mean())
    fp = float((minsim <= stat_obs[k]).mean())
    print("%-22s %7.2f %9.4f %9.4f" % ("%s/%s" % (NINE[k[0]], NINE[k[1]]), stat_obs[k], sp, fp))
for nm in [("PLATINUM", "PALLADIUM"), ("GOLD", "PLATINUM"), ("COPPER", "ALUMINUM")]:
    i, j = sorted((NINE.index(nm[0]), NINE.index(nm[1])))
    k = (i, j)
    print("pre-declared %-20s EG t %.2f single p %.4f  family max-T p %.4f   Holm over the 3 declared: single-p x3 = %.3f" % (
        "%s/%s" % nm, stat_obs[k], float((stat_sim[k] <= stat_obs[k]).mean()), float((minsim <= stat_obs[k]).mean()),
        min(1.0, 3 * float((stat_sim[k] <= stat_obs[k]).mean()))))

# ------------------------------------------------ (b) split-sample out-of-sample EG (beta frozen from the other half)
print("\n=== (b) split-sample: beta from one half of the pair's own grid, AR(1) of that frozen residual on the other half")
for a, b in C.PAIRS:
    t2, la, lb, va, vb = C.pair_grid(cand, a, b)
    N = len(t2); h = N // 2
    m = np.diff(t2) == 3600
    out = []
    for (lo1, hi1, lo2, hi2, tag) in ((0, h, h, N, "beta H1 -> test H2"), (h, N, 0, h, "beta H2 -> test H1")):
        c, beta = C.ols(lb[lo1:hi1], la[lo1:hi1])
        x = la[lo2:hi2] - beta * lb[lo2:hi2] - c
        mm = m[lo2:hi2 - 1]
        aa, bb, tt, ss = C.ar1(x[:-1][mm], np.diff(x)[mm])
        # null: wild bootstrap of the TEST half with the frozen beta
        da, db = np.diff(la[lo2:hi2]), np.diff(lb[lo2:hi2])
        e = rng.choice([-1.0, 1.0], size=(2000, len(da)))
        XA = np.concatenate([np.zeros((2000, 1)), np.cumsum(e * da, 1)], 1)
        XB = np.concatenate([np.zeros((2000, 1)), np.cumsum(e * db, 1)], 1)
        X = XA - beta * XB
        u = X[:, :-1][:, mm]; y = np.diff(X, axis=1)[:, mm]
        um = u.mean(1, keepdims=True); ym = y.mean(1, keepdims=True)
        bq = ((u - um) * (y - ym)).sum(1) / ((u - um) ** 2).sum(1)
        aq = ym[:, 0] - bq * um[:, 0]
        rs = y - aq[:, None] - bq[:, None] * u
        tq = bq / np.sqrt((rs ** 2).sum(1) / (u.shape[1] - 2) / ((u - um) ** 2).sum(1))
        ou = C.ou_from_ar1(aa, bb, ss)
        out.append("%s: beta %.2f t %.2f hl %s p %.3f" % (tag, beta, tt, "%.1f" % ou[2] if ou else "inf", float((tq <= tt).mean())))
    print("  %s/%s  %s | %s" % (a, b, out[0], out[1]))

# ------------------------------------------------ (c) volume split: does the reversion live in thin hours of the thinner leg?
print("\n=== (c) reversion by the thinner leg's volume in the step's hour (EG residual, full-sample beta): slope b of dx on x(-1)")
for a, b in C.PAIRS:
    t2, la, lb, va, vb = C.pair_grid(cand, a, b)
    c, beta, xr = C.eg_series(la, lb)
    m = np.diff(t2) == 3600
    u = xr[:-1][m]; y = np.diff(xr)[m]
    thin = np.minimum(va / np.median(va), vb / np.median(vb))[1:][m]       # volume relative to each leg's own median, next hour
    q = np.percentile(thin, [33.3, 66.7])
    parts = []
    for lo, hi, tag in ((-1, q[0], "low"), (q[0], q[1], "mid"), (q[1], 1e18, "high")):
        s = (thin > lo) & (thin <= hi)
        aa, bb, tt, ss = C.ar1(u[s], y[s])
        parts.append("%s n%d b %.3f t %.2f" % (tag, s.sum(), bb, tt))
    print("  %s/%s  %s" % (a, b, " | ".join(parts)))
