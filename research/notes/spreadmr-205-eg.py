"""SPREADMR-205 part 1: is any of the three PRE-DECLARED pairs (platinum/palladium, gold/platinum, copper/aluminium)
cointegrated with an ESTIMATED hedge ratio (Engle-Granger), and how fast does it revert?  Hourly candles only.
Pairs, tests and seeds were fixed before the first run; nothing was selected from a wider screen (RATIOMR-603 already
screened 56 beta=1 hypotheses, this is the EG-beta extension for the three pairs the brief names).
Run from the repo root:  python3 -I research/notes/spreadmr-205-eg.py"""
import importlib.util, os, sys, math
import numpy as np
here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("c205", os.path.join(here, "spreadmr-205-common.py"))
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)

rng = np.random.default_rng(205)
cand, bars, tape, cfg = C.load()
assert cfg["perps"]["fees"]["taker_bps"] == 12.0
print("candle cache fetched ts", cand["ts"], C.FMT(cand["ts"]))

# ---------------------------------------------------------------- 0. data hygiene per leg
print("\n=== 0. LEG HYGIENE (hourly candles; spread = median open-book half-hour bar spread | 24 h tape spread, bps of mid)")
print("%-10s %5s %9s %9s %10s %12s %10s" % ("leg", "rows", "flat%", "vol med", "vol p10", "bar sp(n)", "tape sp(n)"))
SPR = {}
for nm in ["PLATINUM", "PALLADIUM", "GOLD", "COPPER", "ALUMINUM", "SILVER"]:
    c = C.candles(cand, nm)
    ts = sorted(c)
    flat = np.mean([1.0 if (c[k][0] == c[k][1] == c[k][2] == c[k][3]) else 0.0 for k in ts]) * 100
    v = np.array([c[k][4] for k in ts])
    bs, nb, tsp, nt = C.median_spread_bps(bars, tape, nm)
    SPR[nm] = max(bs, tsp)
    print("%-10s %5d %8.1f%% %9.0f %10.0f %7.2f(%3d) %7.2f(%3d)" % (nm, len(ts), flat, np.median(v), np.percentile(v, 10), bs, nb, tsp, nt))
print("spread used in costs = max(bar median, tape median):", {k: round(v, 2) for k, v in SPR.items()})

# ---------------------------------------------------------------- 1. per pair
B = 4000
for a, b in C.PAIRS:
    ts, la, lb, va, vb = C.pair_grid(cand, a, b)
    mask = np.diff(ts) == 3600
    n = len(ts)
    print("\n" + "=" * 100)
    print("PAIR %s / %s : %d common hourly rows %s .. %s, %d consecutive 1-hour steps (%d gaps)" % (
        a, b, n, C.FMT(ts[0]), C.FMT(ts[-1]), mask.sum(), (~mask).sum()))
    # (i) beta = 1 ratio
    x1 = la - lb
    a1, b1, t1, s1 = C.ar1(x1[:-1][mask], np.diff(x1)[mask])
    ou1 = C.ou_from_ar1(a1, b1, s1)
    print("(i) beta=1 log ratio:  b %.4f  t %.2f  hl %s h  stationary sd %s bps" % (
        b1, t1, "%.1f" % ou1[2] if ou1 else "inf", "%.0f" % (ou1[1] * 1e4) if ou1 else "-"))
    # (ii) Engle-Granger, beta estimated on the whole sample (descriptive: in-sample)
    c0, beta, xr = C.eg_series(la, lb)
    a2, b2, t2, s2 = C.ar1(xr[:-1][mask], np.diff(xr)[mask])
    ou2 = C.ou_from_ar1(a2, b2, s2)
    print("(ii) EG: la = %.4f + %.3f lb   resid AR(1) b %.4f  t %.2f  hl %s h  stationary sd %s bps  (R2 of levels %.3f)" % (
        c0, beta, b2, t2, "%.1f" % ou2[2] if ou2 else "inf", "%.0f" % (ou2[1] * 1e4) if ou2 else "-",
        1 - ((xr) ** 2).sum() / ((la - la.mean()) ** 2).sum()))
    # step correlation (is beta of returns close to beta of levels?)
    ra, rb = np.diff(la)[mask], np.diff(lb)[mask]
    rb_beta = (ra * rb).sum() / (rb * rb).sum()
    print("    return beta (hourly steps) %.3f, return corr %.3f; level beta %.3f" % (rb_beta, np.corrcoef(ra, rb)[0, 1], beta))
    # (iii) wild bootstrap null: common Rademacher signs on both legs' steps -> no cointegration, preserves
    #       cross-correlation, vol clustering and weekend jump sizes.  EG beta re-estimated in every draw.
    da, db = np.diff(la), np.diff(lb)
    eps = rng.choice([-1.0, 1.0], size=(B, n - 1))
    LA = np.concatenate([np.full((B, 1), la[0]), la[0] + np.cumsum(eps * da, axis=1)], axis=1)
    LB = np.concatenate([np.full((B, 1), lb[0]), lb[0] + np.cumsum(eps * db, axis=1)], axis=1)
    tt, bb, be = C.eg_batch(LA, LB, mask)
    p_eg = float((tt <= t2).mean())
    # beta=1 ratio null (same draws)
    X1 = LA - LB
    u = X1[:, :-1][:, mask]; y = np.diff(X1, axis=1)[:, mask]
    um = u.mean(1, keepdims=True); ym = y.mean(1, keepdims=True)
    bq = ((u - um) * (y - ym)).sum(1) / ((u - um) ** 2).sum(1)
    aq = ym[:, 0] - bq * um[:, 0]
    rs = y - aq[:, None] - bq[:, None] * u
    tq = bq / np.sqrt((rs ** 2).sum(1) / (u.shape[1] - 2) / ((u - um) ** 2).sum(1))
    p_1 = float((tq <= t1).mean())
    print("(iii) wild-bootstrap p (B=%d, seed 205): EG residual t %.2f -> p %.4f (5%% crit %.2f);  beta=1 ratio t %.2f -> p %.4f" % (
        B, t2, p_eg, np.percentile(tt, 5), t1, p_1))
    # (iv) half-life, moving-block bootstrap over the (u, dy) pairs of the EG residual (blocks of 24 pairs)
    u = xr[:-1][mask]; y = np.diff(xr)[mask]; m = len(u)
    L = 24
    hls, bs_ = [], []
    nb = int(math.ceil(m / L))
    for _ in range(B):
        st = rng.integers(0, m - L + 1, nb)
        idx = np.concatenate([np.arange(s, s + L) for s in st])[:m]
        aa, b_, t_, ss = C.ar1(u[idx], y[idx])
        bs_.append(b_)
        o = C.ou_from_ar1(aa, b_, ss)
        hls.append(o[2] if o else np.inf)
    hls = np.array(hls)
    print("(iv) half-life block bootstrap (24 h blocks, B=%d): point %.1f h; 2.5/50/97.5 pct = %.1f / %.1f / %s h; P(b>=0 i.e. no reversion) = %.3f" % (
        B, ou2[2] if ou2 else float("inf"), np.percentile(hls, 2.5), np.percentile(hls, 50),
        "inf" if np.isinf(np.percentile(hls, 97.5)) else "%.1f" % np.percentile(hls, 97.5), np.mean(np.isinf(hls))))
    # (v) measurement-noise guard: regress x(k+3)-x(k+1) on x(k) (noise at k cannot create a negative slope, it
    #     only attenuates).  Under a random walk the slope is 0.  Wild-bootstrap p on the same statistic.
    ok = np.ones(n - 3, bool)
    for j in range(3):
        ok &= (np.diff(ts)[j:n - 3 + j] == 3600)
    def skip_t(Xr):
        uu = Xr[:n - 3][ok]; yy = (Xr[3:] - Xr[1:n - 2])[ok]
        a_, b_, t_, s_ = C.ar1(uu, yy)
        return b_, t_
    # Newey-West (3 lags) t for the observed series
    uu = xr[:n - 3][ok]; yy = (xr[3:] - xr[1:n - 2])[ok]
    um_ = uu - uu.mean(); X = np.column_stack([np.ones(len(uu)), uu]); beta_ = np.linalg.lstsq(X, yy, rcond=None)[0]
    e = yy - X @ beta_
    S = (X * e[:, None]).T @ (X * e[:, None])
    for l in (1, 2, 3):
        w = 1 - l / 4.0
        G = (X[l:] * e[l:, None]).T @ (X[:-l] * e[:-l, None])
        S += w * (G + G.T)
    XtXi = np.linalg.inv(X.T @ X)
    V = XtXi @ S @ XtXi
    tnw = beta_[1] / math.sqrt(V[1, 1])
    # null distribution of the OLS slope (EG beta re-estimated each draw), compare slope
    sl = []
    for i in range(1000):
        la_, lb_ = LA[i], LB[i]
        c_, be_ = C.ols(lb_, la_)
        Xs = la_ - be_ * lb_ - c_
        sl.append(skip_t(Xs)[0])
    sl = np.array(sl)
    print("(v) skip-one regression x(k+3)-x(k+1) on x(k): slope %.4f, NW t %.2f; wild-bootstrap p (1000 draws) = %.3f. "
          "(lag-1 slope was %.4f)" % (beta_[1], tnw, float((sl <= beta_[1]).mean()), b2))
    # (vi) stability of the hedge ratio: EG beta by calendar week and for first/second half
    wk = (ts - ts[0]) // (7 * 86400)
    parts = []
    for w in sorted(set(wk.tolist())):
        sel = wk == w
        if sel.sum() >= 60:
            parts.append("wk%d n%d beta %.2f" % (w, sel.sum(), C.ols(lb[sel], la[sel])[1]))
    h = n // 2
    print("(vi) EG beta by week: %s | halves: %.2f / %.2f" % ("; ".join(parts), C.ols(lb[:h], la[:h])[1], C.ols(lb[h:], la[h:])[1]))
    # (vii) volume gate: share of hours where the thinner leg printed no volume / flat candle
    thin = np.minimum(va, vb)
    print("(vii) hours with zero volume on at least one leg: %.1f%% ; median thinner-leg hourly volume %.0f" % (
        float(np.mean((va == 0) | (vb == 0)) * 100), float(np.median(thin))))
