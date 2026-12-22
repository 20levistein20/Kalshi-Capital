"""Shared helpers for the RATIOMR-603 pair screen (read-only on data/; numpy only).
Run the two scripts as:  python3 -I research/notes/ratiomr_603_screen.py   (from the repo root)"""
import json, math, os
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
TICKERS = ["KXALUMINUMPERP", "KXBRENTFUTURE", "KXCOPPERPERP", "KXDIESELFUTURE", "KXGOLDPERP", "KXHHGASFUTURE",
           "KXPALLADIUMPERP", "KXPLATINUMPERP", "KXRBOBFUTURE", "KXSILVERPERP", "KXWTIFUTURE"]
SHORT = {t: t.replace("KX", "").replace("PERP", "").replace("FUTURE", "") for t in TICKERS}
TAKER_BPS = 12.0      # config/fund.json perps.fees.taker_bps (read below as a check)


def load():
    cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))
    bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
    tape = json.load(open(os.path.join(ROOT, "data/meta/perp_tape.json")))
    cfg = json.load(open(os.path.join(ROOT, "config/fund.json")))
    return cand, bars, tape, cfg


def hourly_close(cand, t):
    return {int(r[0]): float(r[4]) for r in cand["candles"][t] if r[4] is not None}


def spread_bps(bars, t):
    """median open-book spread of the engine's 30-min bars, in bps of mid"""
    v = [r[3] / r[1] * 1e4 for r in bars[t] if len(r) > 4 and r[4] == 1 and r[3] is not None and r[1]]
    return float(np.median(v)), len(v)


def common_grid(closes, tks):
    s = None
    for t in tks:
        k = set(closes[t])
        s = k if s is None else s & k
    return np.array(sorted(s), dtype=np.int64)


def ar1_batch(X):
    """OLS dx_k = a + b x_{k-1} + e on every row of X (B, n+1). Returns a, b, t, se."""
    u = X[:, :-1]
    y = np.diff(X, axis=1)
    n = u.shape[1]
    um = u.mean(1, keepdims=True); ym = y.mean(1, keepdims=True)
    suu = ((u - um) ** 2).sum(1)
    suy = ((u - um) * (y - ym)).sum(1)
    b = suy / suu
    a = ym[:, 0] - b * um[:, 0]
    res = y - a[:, None] - b[:, None] * u
    s2 = (res ** 2).sum(1) / (n - 2)
    se = np.sqrt(s2 / suu)
    return a, b, b / se, se


def ar1_pairs(u, y):
    """same for 1-d arrays of (level, next change) pairs; returns a, b, t, se, resid sd"""
    n = len(u)
    um, ym = u.mean(), y.mean()
    suu = ((u - um) ** 2).sum(); suy = ((u - um) * (y - ym)).sum()
    b = suy / suu; a = ym - b * um
    res = y - a - b * u
    s2 = (res ** 2).sum() / (n - 2)
    se = math.sqrt(s2 / suu)
    return a, b, b / se, se, math.sqrt(s2)


def halflife(b):
    if not (-1.0 < b < 0.0):
        return float("inf")
    return math.log(2) / -math.log1p(b)


def consec_pairs(ts, x):
    """(u, y) from consecutive 1-hour steps only; x_{k-1} -> x_k"""
    d = np.diff(ts)
    m = d == 3600
    return x[:-1][m], np.diff(x)[m], int(m.sum()), int((~m).sum())


def ar1_uy(U, Y):
    """batch OLS on masked pair arrays U, Y of shape (B, m): returns a, b, t, se"""
    n = U.shape[1]
    um = U.mean(1, keepdims=True); ym = Y.mean(1, keepdims=True)
    suu = ((U - um) ** 2).sum(1)
    suy = ((U - um) * (Y - ym)).sum(1)
    b = suy / suu
    a = ym[:, 0] - b * um[:, 0]
    res = Y - a[:, None] - b[:, None] * U
    s2 = (res ** 2).sum(1) / (n - 2)
    se = np.sqrt(s2 / suu)
    return a, b, b / se, se


def wild_null_t(x, ts, B, rng):
    """t-stat of b under a random-walk null with the pair's own step pattern: d*_k = d_k * eps_k
    (Rademacher), levels rebuilt on the real grid, regression on consecutive-hour pairs only."""
    d = np.diff(x)
    m = np.diff(ts) == 3600
    eps = rng.choice([-1.0, 1.0], size=(B, len(d)))
    dd = d[None, :] * eps
    X = np.concatenate([np.zeros((B, 1)), np.cumsum(dd, axis=1)], axis=1) + x[0]
    U = X[:, :-1][:, m]
    Y = dd[:, m]
    return ar1_uy(U, Y)
