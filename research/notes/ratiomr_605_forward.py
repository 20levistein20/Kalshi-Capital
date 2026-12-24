"""RATIOMR-605 step 2: does the causal rolling z predict the forward change of the ratio, and by how much vs the cost wall?
For every pair (gap-aware hourly candles) regress  x_{t+h} - x_t  on  z_t  (z from the trailing 240 rows, current excluded, min 120; only rows where t+h
exists on the clock, so no step across a closed-market gap is bridged), NW(h) t-stat.  Family-wise null: wild (Rademacher) bootstrap of the pair's own
steps, max over all 55 pairs of the negative-slope t (common sign draws are NOT used across pairs: pairs are screened individually; the max-T is
therefore a conservative-for-the-null bound only if pairs were independent, so we report both single and Bonferroni-55).  B from env.
Run: python3 -I research/notes/ratiomr_605_forward.py"""
import os, sys, math, itertools, importlib.util
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
spec = importlib.util.spec_from_file_location("scr", os.path.join(ROOT, "research/notes/ratiomr_605_screen.py"))
scr = importlib.util.module_from_spec(spec); spec.loader.exec_module(scr)
W, WMIN = 240, 120
B = int(os.environ.get("B", "400"))
H = int(os.environ.get("H", "24"))

def zseries(x):
    n = len(x); z = np.full(n, np.nan); sd = np.full(n, np.nan)
    c = np.concatenate([[0], np.cumsum(x)]); c2 = np.concatenate([[0], np.cumsum(x * x)])
    for i in range(WMIN, n):
        lo = max(0, i - W); k = i - lo
        m = (c[i] - c[lo]) / k; v = (c2[i] - c2[lo]) / k - m * m
        v = v * k / (k - 1)
        if v > 0: sd[i] = math.sqrt(v); z[i] = (x[i] - m) / sd[i]
    return z, sd

def fwd_index(ts, h):
    pos = {int(t): i for i, t in enumerate(ts)}
    return np.array([pos.get(int(t) + h * 3600, -1) for t in ts])

def reg(ts, x, h, idx=None):
    z, sd = zseries(x)
    if idx is None: idx = fwd_index(ts, h)
    ok = (idx >= 0) & np.isfinite(z)
    i = np.where(ok)[0]
    zz = z[i]; y = (x[idx[i]] - x[i]) * 1e4
    n = len(i)
    zm, ym = zz.mean(), y.mean()
    szz = ((zz - zm) ** 2).sum(); b = ((zz - zm) * (y - ym)).sum() / szz
    e = (y - ym) - b * (zz - zm)
    # Newey-West with L = h
    L = h
    xe = (zz - zm) * e
    s = (xe ** 2).sum()
    for l in range(1, L + 1):
        w = 1 - l / (L + 1)
        # only pair rows l apart in the *sample index*; rows are mostly contiguous so this is a conservative-enough approximation
        s += 2 * w * (xe[l:] * xe[:-l]).sum()
    se = math.sqrt(max(s, 1e-12)) / szz
    return b, b / se, n, np.nanmedian(sd[i]) * 1e4

if __name__ == "__main__":
    T = scr.T; S = scr.S; pairs = list(itertools.combinations(T, 2))
    rng = np.random.default_rng(6050)
    out = []
    data = {}
    for a, b_ in pairs:
        ts, x = scr.joint(a, b_)
        idx = fwd_index(ts, H)
        beta, t, n, sd = reg(ts, x, H, idx)
        data[(a, b_)] = (ts, x, idx)
        out.append((f"{S[a]}/{S[b_]}", n, beta, t, sd, scr.FEE + scr.SP[a] + scr.SP[b_], (a, b_)))
    # null: wild bootstrap with ONE sign per calendar hour shared by every pair (keeps the cross-correlation of the legs), B draws
    base = min(int(d[0][0]) for d in data.values()) // 3600
    top = max(int(d[0][-1]) for d in data.values()) // 3600
    signs = rng.choice([-1.0, 1.0], size=(B, top - base + 2))
    nulls = {}
    for (a, b_), (ts, x, idx) in data.items():
        d = np.diff(x); col = (ts[1:] // 3600 - base).astype(int)
        v = np.empty(B)
        for k in range(B):
            xs = np.concatenate([[x[0]], x[0] + np.cumsum(d * signs[k, col])])
            v[k] = reg(ts, xs, H, idx)[1]
        nulls[(a, b_)] = v
    keys = list(data)
    N = np.vstack([nulls[k] for k in keys])                       # (pairs, B)
    # per-pair p of each draw (rank within the pair's own null), then Westfall-Young min-p
    P = np.empty_like(N)
    for r in range(N.shape[0]):
        srt = np.sort(N[r]); P[r] = (np.searchsorted(srt, N[r], side="right")) / (B + 1)
    minp = P.min(0)
    print(f"H={H} h forward horizon, B={B}; beta = bps of x per unit z (negative reverts); gross@2 = -2*beta; p_single = P(null t <= t_obs); p_FWER = P(min-p over 55 pairs <= p_single)")
    print("%-18s %5s %8s %7s %6s %6s %7s %6s %9s %8s" % ("pair", "n", "beta", "t_NW", "sd", "cost", "gross@2", "g/cost", "p_single", "p_FWER"))
    for r in sorted(out, key=lambda r: float(np.mean(nulls[r[6]] <= r[3]))):
        k = r[6]; p1 = float(np.mean(nulls[k] <= r[3])); pm = float(np.mean(minp <= p1))
        g2 = -r[2] * 2.0
        print("%-18s %5d %8.1f %7.2f %6.0f %6.1f %7.1f %6.2f %9.3f %8.3f" % (r[0], r[1], r[2], r[3], r[4], r[5], g2, g2 / r[5], p1, pm))
