"""SPREADMR-205 shared helpers (read-only on data/ and config/; numpy only).
Imported by spreadmr-205-eg.py and spreadmr-205-replay.py via importlib (file name has a dash).
Run the scripts from the repo root:  python3 -I research/notes/spreadmr-205-eg.py"""
import json, math, os, datetime as dt
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
PAIRS = [("PLATINUM", "PALLADIUM"), ("GOLD", "PLATINUM"), ("COPPER", "ALUMINUM")]   # pre-declared before any run
TK = {"PLATINUM": "KXPLATINUMPERP", "PALLADIUM": "KXPALLADIUMPERP", "GOLD": "KXGOLDPERP",
      "COPPER": "KXCOPPERPERP", "ALUMINUM": "KXALUMINUMPERP", "SILVER": "KXSILVERPERP"}
TAKER_BPS = 12.0
FMT = lambda ts: dt.datetime.fromtimestamp(int(ts), dt.UTC).strftime("%a %m-%d %H:%M")


def load():
    cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))
    bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
    tape = json.load(open(os.path.join(ROOT, "data/meta/perp_tape.json")))
    cfg = json.load(open(os.path.join(ROOT, "config/fund.json")))
    return cand, bars, tape, cfg


def candles(cand, name):
    """dict ts -> (o,h,l,c,v) for hourly candles with a close"""
    return {int(r[0]): (float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5] or 0.0))
            for r in cand["candles"][TK[name]] if r[4] is not None}


def median_spread_bps(bars, tape, name):
    t = TK[name]
    b = [r[3] / r[1] * 1e4 for r in bars[t] if len(r) > 4 and r[4] == 1 and r[3] is not None and r[1]]
    tp = [(r[2] - r[1]) / ((r[1] + r[2]) / 2) * 1e4 for r in tape[t] if r[1] and r[2] and r[2] > r[1] and r[2] < 1e9]
    return (float(np.median(b)) if b else float("nan"), len(b),
            float(np.median(tp)) if tp else float("nan"), len(tp))


def pair_grid(cand, a, b):
    ca, cb = candles(cand, a), candles(cand, b)
    ts = np.array(sorted(set(ca) & set(cb)), dtype=np.int64)
    la = np.log([ca[k][3] for k in ts]); lb = np.log([cb[k][3] for k in ts])
    va = np.array([ca[k][4] for k in ts]); vb = np.array([cb[k][4] for k in ts])
    return ts, la, lb, va, vb


def ols(x, y):
    xm, ym = x.mean(), y.mean()
    sxx = ((x - xm) ** 2).sum()
    b = ((x - xm) * (y - ym)).sum() / sxx
    return ym - b * xm, b


def ar1(u, y):
    """OLS y = a + b u. returns a, b, t, resid sd"""
    n = len(u)
    um, ym = u.mean(), y.mean()
    suu = ((u - um) ** 2).sum()
    b = ((u - um) * (y - ym)).sum() / suu
    a = ym - b * um
    res = y - a - b * u
    s2 = (res ** 2).sum() / (n - 2)
    return a, b, b / math.sqrt(s2 / suu), math.sqrt(s2)


def ou_from_ar1(a, b, sres):
    phi = 1.0 + b
    if b >= 0 or phi <= 0:
        return None
    mu = -a / b
    sd = sres / math.sqrt(1.0 - phi * phi) if phi < 1 else float("nan")
    hl = math.log(2) / -math.log(phi)
    return mu, sd, hl


def eg_series(la, lb, lo=0, hi=None):
    """Engle-Granger first stage on rows [lo,hi): returns c, beta, residual series over ALL rows"""
    hi = len(la) if hi is None else hi
    c, beta = ols(lb[lo:hi], la[lo:hi])
    return c, beta, la - beta * lb - c


def eg_batch(LA, LB, mask):
    """vectorised EG on B simulated pairs (B, n): beta by OLS, residual AR(1) on consecutive steps (mask len n-1).
    returns t-stat per row"""
    lbm = LB.mean(1, keepdims=True); lam = LA.mean(1, keepdims=True)
    beta = ((LB - lbm) * (LA - lam)).sum(1, keepdims=True) / ((LB - lbm) ** 2).sum(1, keepdims=True)
    X = LA - beta * LB
    u = X[:, :-1][:, mask]
    y = np.diff(X, axis=1)[:, mask]
    n = u.shape[1]
    um = u.mean(1, keepdims=True); ym = y.mean(1, keepdims=True)
    suu = ((u - um) ** 2).sum(1)
    b = ((u - um) * (y - ym)).sum(1) / suu
    a = ym[:, 0] - b * um[:, 0]
    res = y - a[:, None] - b[:, None] * u
    se = np.sqrt((res ** 2).sum(1) / (n - 2) / suu)
    return b / se, b, beta[:, 0]


def trade_stats(nets, cluster_ids, rng, B=5000):
    """cluster bootstrap of the pooled mean net bps per trade over episodes. returns mean, lo95, hi95, lo90(one-sided 5%)"""
    nets = np.asarray(nets, float); ids = np.asarray(cluster_ids)
    if len(nets) == 0:
        return None
    ep = sorted(set(ids.tolist()))
    groups = [nets[ids == e] for e in ep]
    means = []
    for _ in range(B):
        pick = rng.integers(0, len(groups), len(groups))
        pool = np.concatenate([groups[i] for i in pick])
        means.append(pool.mean())
    means = np.array(means)
    return float(nets.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5)), float(np.percentile(means, 5.0))
