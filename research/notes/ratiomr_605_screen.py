"""RATIOMR-605 step 1: pre-registered episode-count gate on every perp pair (gap-aware hourly candles; read-only).
Gate (fixed before running): causal rolling z (trailing 240 rows, min 120, current row excluded), entry |z|>=Z_IN at the close of hour t, filled at
the close of t+1 (one-hour lag), exit when |z_frozen|<=0.4 (entry-frozen mean and sd) decided at close s, filled at s+1, time stop 48 h,
stop |z|>=4.5, forced flat on the last row before any data gap >1 h (weekend / holiday: closed-market hours are absent from the candles, so
no frozen bars), no entry on a row whose previous step was a gap.  Cost = 4 x 12 bps + the two legs' median open-book 30-min-bar spreads.
Null = wild (Rademacher) bootstrap of the pair's own steps (random walk with the same vol clustering and gap pattern), B draws.
Run from repo root:  python3 -I research/notes/ratiomr_605_screen.py"""
import json, math, os, sys, itertools
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
T = ["KXALUMINUMPERP", "KXBRENTFUTURE", "KXCOPPERPERP", "KXDIESELFUTURE", "KXGOLDPERP", "KXHHGASFUTURE",
     "KXPALLADIUMPERP", "KXPLATINUMPERP", "KXRBOBFUTURE", "KXSILVERPERP", "KXWTIFUTURE"]
S = {t: t.replace("KX", "").replace("PERP", "").replace("FUTURE", "") for t in T}
FEE = 4 * 12.0
W, WMIN, Z_OUT, MAXH, STOP = 240, 120, 0.4, 48, 4.5
B = int(os.environ.get("B", "300"))
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
cfg = json.load(open(os.path.join(ROOT, "config/fund.json")))
assert cfg["perps"]["fees"]["taker_bps"] == 12.0

def spread_bps(t):
    v = [r[3] / r[1] * 1e4 for r in bars[t] if len(r) > 4 and r[4] == 1 and r[3] is not None and r[1]]
    return float(np.median(v)), len(v)
SP = {t: spread_bps(t)[0] for t in T}
CL = {t: {int(r[0]): float(r[4]) for r in cand[t] if r[4]} for t in T}

def joint(a, b):
    ks = sorted(set(CL[a]) & set(CL[b]))
    ts = np.array(ks, dtype=np.int64)
    x = np.log(np.array([CL[a][k] for k in ks]) / np.array([CL[b][k] for k in ks]))
    return ts, x

def ar1(x, ts):
    m = np.diff(ts) == 3600
    u, y = x[:-1][m], np.diff(x)[m]
    n = len(u)
    um, ym = u.mean(), y.mean()
    suu = ((u - um) ** 2).sum()
    b = ((u - um) * (y - ym)).sum() / suu
    a = ym - b * um
    res = y - a - b * u
    se = math.sqrt((res ** 2).sum() / (n - 2) / suu)
    hl = math.log(2) / -math.log1p(b) if -1 < b < 0 else float("inf")
    sd = math.sqrt((res ** 2).sum() / (n - 2) / (1 - (1 + b) ** 2)) if -2 < b < 0 else float("nan")
    return b, b / se, hl, sd * 1e4, n

def walk(ts, x, z_in, cost):
    """returns list of (entry_idx, exit_idx, gross_bps, net_bps, reason, hold_h)"""
    n = len(x); gap_after = np.append(np.diff(ts) != 3600, True)   # row i is last before a gap
    out = []; pos = 0
    i = WMIN
    pend = None
    while i < n - 1:
        if pos == 0:
            if i >= 1 and ts[i] - ts[i - 1] == 3600 and not gap_after[i]:
                lo = max(0, i - W)
                # trailing window rows i-W..i-1 but never across the earliest data
                win = x[lo:i]
                if len(win) >= WMIN:
                    mu, sd = win.mean(), win.std(ddof=1)
                    z = (x[i] - mu) / sd if sd > 0 else 0.0
                    if abs(z) >= z_in:
                        # fill at close of i+1 (must be consecutive)
                        j = i + 1
                        if ts[j] - ts[i] == 3600:
                            pos = -1 if z > 0 else 1   # z>0: ratio rich -> short ratio
                            ent, mu0, sd0, e_i = x[j], mu, sd, j
                            i = j
            i += 1
        else:
            z = (x[i] - mu0) / sd0
            held = (ts[i] - ts[e_i]) / 3600
            reason = None
            if abs(z) <= Z_OUT: reason = "revert"
            elif abs(z) >= STOP: reason = "stop"
            elif held >= MAXH: reason = "time"
            if reason and not gap_after[i] and i + 1 < n and ts[i + 1] - ts[i] == 3600:
                xe, ex = x[i + 1], i + 1
            elif reason or gap_after[i]:
                xe, ex = x[i], i
                reason = reason or "gap"
            else:
                i += 1; continue
            g = pos * (xe - ent) * 1e4
            out.append((e_i, ex, g, g - cost, reason, (ts[ex] - ts[e_i]) / 3600))
            pos = 0; i = ex + 1 if ex == i + 1 else i + 1
    return out

def summarise(tr):
    if not tr: return 0, float("nan"), float("nan"), 0
    g = np.array([t[2] for t in tr]); nn = np.array([t[3] for t in tr])
    return len(tr), g.mean(), nn.mean(), int((nn > 0).sum())

def run(a, b, Zs=(1.5, 2.0, 2.5), do_null=True, seed=605):
    ts, x = joint(a, b)
    cost = FEE + SP[a] + SP[b]
    bb, t, hl, sd, n = ar1(x, ts)
    row = dict(pair=f"{S[a]}/{S[b]}", rows=len(x), steps=n, b=bb, t=t, hl=hl, sd=sd, cost=cost, hurdle=1.5 * cost, ts=ts, x=x, res={})
    rng = np.random.default_rng(seed)
    for z in Zs:
        tr = walk(ts, x, z, cost)
        c, g, nn, w = summarise(tr)
        pn = float("nan"); nullmean = float("nan"); nullcnt = float("nan")
        if do_null:
            d = np.diff(x); ms = []; cs = []
            for _ in range(B):
                xs = np.concatenate([[x[0]], x[0] + np.cumsum(d * rng.choice([-1.0, 1.0], size=len(d)))])
                t2 = walk(ts, xs, z, cost)
                c2, g2, n2, w2 = summarise(t2)
                cs.append(c2); ms.append(n2 if c2 else np.nan)
            ms = np.array(ms); cs = np.array(cs)
            nullcnt = cs.mean(); nullmean = np.nanmean(ms) if np.isfinite(ms).any() else float("nan")
            pn = float(np.mean(np.where(np.isfinite(ms), ms, -1e9) >= nn)) if c else float("nan")
        row["res"][z] = dict(n=c, gross=g, net=nn, wins=w, null_count=nullcnt, null_net=nullmean, p=pn, trades=tr)
    return row

if __name__ == "__main__":
    print(f"candles to {int(max(max(CL[t]) for t in T))}; B={B}; fee wall {FEE} bps; W={W} Z_OUT={Z_OUT} MAXH={MAXH}")
    print("median open-book spread bps:", {S[t]: round(SP[t], 2) for t in T})
    pairs = list(itertools.combinations(T, 2))
    rows = []
    for a, b in pairs:
        r = run(a, b, do_null=False)
        rows.append(r)
    print("\n%-18s %5s %6s %6s %6s %6s %6s | n(z>=1.5) n(2.0) n(2.5) | net@2.0 gross@2.0" % ("pair", "rows", "t", "hl_h", "sd", "cost", "hurd"))
    for r in sorted(rows, key=lambda r: -r["res"][2.0]["n"]):
        q = r["res"]
        print("%-18s %5d %6.2f %6.1f %6.0f %6.1f %6.1f | %5d %5d %5d | %7.1f %7.1f" % (r["pair"], r["rows"], r["t"], r["hl"], r["sd"], r["cost"], r["hurdle"],
              q[1.5]["n"], q[2.0]["n"], q[2.5]["n"], q[2.0]["net"], q[2.0]["gross"]))
    ok = [r for r in rows if r["res"][2.0]["n"] >= 10]
    print("\npairs with >=10 closed episodes at z_in 2.0:", [r["pair"] for r in ok])
    ok15 = [r for r in rows if r["res"][1.5]["n"] >= 10]
    print("pairs with >=10 closed episodes at z_in 1.5:", [(r["pair"], round(r["res"][1.5]["net"], 1)) for r in ok15])
    print("max episodes z 2.0: %d ; z 1.5: %d ; z 2.5: %d" % tuple(max(r["res"][z]["n"] for r in rows) for z in (2.0, 1.5, 2.5)))
