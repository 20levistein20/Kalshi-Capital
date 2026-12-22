"""RATIOMR-603 step 2: single-asset diagnostics, out-of-sample walk-forward replay of the OU entry rule on every
pair of the 9-perp block, and a joint random-walk null for the best-of-37 statistic.
Read-only. Run from the repo root:  python3 -I research/notes/ratiomr_603_replay.py"""
import itertools, math, os, sys, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ratiomr_603_common import *

rng = np.random.default_rng(6030)
cand, bars, tape, cfg = load()
closes = {t: hourly_close(cand, t) for t in TICKERS}
F = lambda ts: dt.datetime.fromtimestamp(int(ts), dt.UTC).strftime("%a %m-%d %H:%M")
sp = {t: spread_bps(bars, t)[0] for t in TICKERS}
blk = [t for t in TICKERS if t not in ("KXRBOBFUTURE", "KXDIESELFUTURE")]
gb = common_grid(closes, blk)
LP = np.log(np.array([[closes[t][k] for t in blk] for k in gb]))
mb = np.diff(gb) == 3600

# ---------------------------------------------------------------- A. single-asset diagnostics (common grid)
print("=== A. EACH LEG ON ITS OWN (9-perp common grid, %d rows, %d consecutive hourly steps)" % (len(gb), mb.sum()))
print("%-10s %7s %7s %7s %7s %7s | %6s %6s %6s %6s | own-price AR(1) t   (band +-%.3f)" % ("asset", "ac1", "ac2", "ac3", "ac4", "step sd bps", "VR2", "VR4", "VR8", "VR24", 1.96 / math.sqrt(mb.sum())))
for i, t in enumerate(blk):
    r = np.diff(LP[:, i])[mb]
    r = r - r.mean()
    ac = [float((r[k:] * r[:-k]).sum() / (r * r).sum()) for k in (1, 2, 3, 4)]
    cum = np.concatenate([[0], np.cumsum(r)])
    vr = []
    for k in (2, 4, 8, 24):
        rk = cum[k:] - cum[:-k]
        vr.append(float(rk.var() / (k * r.var())))
    tt = ar1_pairs(LP[:, i][:-1][mb], np.diff(LP[:, i])[mb])[2]
    print("%-10s %7.3f %7.3f %7.3f %7.3f %7.1f | %6.2f %6.2f %6.2f %6.2f | %6.2f" % (SHORT[t], *ac, r.std() * 1e4, *vr, tt))
print("(AC1 of a random walk's returns is about 0 +- band; an own-price t below about -2.9 would be a unit-root rejection on one leg alone)")

# ---------------------------------------------------------------- B. replay machinery
def hour_feats(ts):
    days = ts // 86400
    dow = (days + 3) % 7            # Mon=0 ... Sun=6
    hr = (ts % 86400) // 3600
    return dow, hr

def rolling_fit(x, ts, W=480, minn=96):
    """For each row t: OLS dx = a + b x_{-1} on the last W hourly steps that END at or before row t-1
    (the step into row t is excluded: strictly no look-ahead). Returns arrays mu, sd, hl_h, tstat (nan where unusable)."""
    N = len(x)
    xs = x - x.mean()
    v = (np.diff(ts) == 3600).astype(float)
    u = xs[:-1] * v; y = np.diff(xs) * v
    cs = lambda a: np.concatenate([[0.0], np.cumsum(a)])
    Pn, Pu, Py, Puu, Puy, Pyy = cs(v), cs(u), cs(y), cs(u * u), cs(u * y), cs(y * y)
    mu = np.full(N, np.nan); sd = np.full(N, np.nan); hl = np.full(N, np.nan); tt = np.full(N, np.nan)
    for t in range(2, N):
        hi = t - 1                      # pairs j <= t-2 -> prefix index t-1
        lo = max(0, hi - W)
        n = Pn[hi] - Pn[lo]
        if n < minn:
            continue
        Su, Sy = Pu[hi] - Pu[lo], Py[hi] - Py[lo]
        Suu, Suy, Syy = Puu[hi] - Puu[lo], Puy[hi] - Puy[lo], Pyy[hi] - Pyy[lo]
        den = Suu - Su * Su / n
        if den <= 0:
            continue
        b = (Suy - Su * Sy / n) / den
        a = (Sy - b * Su) / n
        sse = Syy - 2 * a * Sy - 2 * b * Suy + n * a * a + 2 * a * b * Su + b * b * Suu
        s2 = max(sse, 0) / (n - 2)
        if not (-1 < b < 0):
            continue
        phi = 1 + b
        mu[t] = -a / b + x.mean(); sd[t] = math.sqrt(s2 / (1 - phi * phi)); hl[t] = math.log(2) / -math.log(phi)
        tt[t] = b / math.sqrt(s2 / den)
    return mu, sd, hl, tt

def replay(x, ts, cost, lag, W=480, minn=96, z_in=2.0, z_out=0.4, tmax=-1.0, hl_lo=3.0, hl_hi=300.0, hurdle=1.5, fits=None):
    N = len(x)
    mu, sd, hl, tt = fits if fits is not None else rolling_fit(x, ts, W, minn)
    dow, hr = hour_feats(ts)
    z = (x - mu) / sd
    blocked = ((dow == 4) & (hr >= 16)) | (dow == 5) | (dow == 6)
    flat_sig = (dow == 4) & (hr >= 20)
    ok = np.isfinite(z) & (tt <= tmax) & (hl >= hl_lo) & (hl <= hl_hi) & (~blocked)
    gross_exp = (np.abs(np.nan_to_num(z)) - z_out) * np.nan_to_num(sd) * 1e4
    cand_ = ok & (np.abs(np.nan_to_num(z)) >= z_in) & (gross_exp >= hurdle * cost)
    raw_hours = int(np.sum(np.isfinite(z) & (np.abs(np.nan_to_num(z)) >= z_in)))
    fit_hours = int(np.isfinite(z).sum())
    ok_hours = int(ok.sum())
    def fillrow(s):
        return s + lag if (lag and s + lag < N and ts[s + lag] - ts[s] == 3600 * lag) else s
    trades, open_end, s, open_tr = [], 0, 0, None
    idx = np.flatnonzero(cand_)
    ptr = 0
    while True:
        while ptr < len(idx) and idx[ptr] < s:
            ptr += 1
        if ptr >= len(idx):
            break
        sig = idx[ptr]; f = fillrow(sig)
        side = 1 if z[sig] < 0 else -1
        m_, s_, hl_ = mu[sig], sd[sig], hl[sig]
        maxhold = min(3 * hl_, 336.0)
        ex, reason = None, None
        for k in range(f + 1, N):
            zk = (x[k] - m_) / s_
            if side * zk >= -z_out:
                ex, reason = k, "revert"; break
            if (ts[k] - ts[f]) / 3600.0 >= maxhold:
                ex, reason = k, "time"; break
            if flat_sig[k]:
                ex, reason = k, "weekend"; break
        if ex is None:
            open_end += 1
            open_tr = (f, side, abs(z[sig]))
            break
        g = fillrow(ex)
        gross = side * (x[g] - x[f]) * 1e4
        trades.append((f, g, side, gross, gross - cost, reason, (ts[g] - ts[f]) / 3600.0, abs(z[sig])))
        s = g + 1
        ptr += 1
    return dict(trades=trades, open_end=open_end, open_tr=open_tr, raw_hours=raw_hours, fit_hours=fit_hours, ok_hours=ok_hours, nsig=len(idx))

def summarize(res):
    tr = res["trades"]
    n = len(tr)
    if n == 0:
        return dict(n=0, gross=0.0, net=0.0, tot=0.0, win=0.0, hold=0.0)
    g = np.array([t[3] for t in tr]); nt = np.array([t[4] for t in tr])
    return dict(n=n, gross=g.mean(), net=nt.mean(), tot=nt.sum(), win=(nt > 0).mean(), hold=np.mean([t[6] for t in tr]))

# ---------------------------------------------------------------- C. replay on every pair of the block
pairs = list(itertools.combinations(range(len(blk)), 2))
names = ["%s/%s" % (SHORT[blk[i]], SHORT[blk[j]]) for i, j in pairs]
costs = [48.0 + sp[blk[i]] + sp[blk[j]] for i, j in pairs]
# basket
ip, id_, ig = blk.index("KXPLATINUMPERP"), blk.index("KXPALLADIUMPERP"), blk.index("KXGOLDPERP")
def series(k, L=LP):
    if k < len(pairs):
        i, j = pairs[k]; return L[:, i] - L[:, j]
    return 0.5 * (L[:, ip] + L[:, id_]) - L[:, ig]
names.append("sqrt(PLAT*PALL)/GOLD"); costs.append(48.0 + 0.5 * sp["KXPLATINUMPERP"] + 0.5 * sp["KXPALLADIUMPERP"] + sp["KXGOLDPERP"])
K = len(names)
dow, hr = hour_feats(gb)
print("\n=== C. WALK-FORWARD REPLAY, common 9-perp grid %s -> %s (%d rows)" % (F(gb[0]), F(gb[-1]), len(gb)))
print("rule fixed BEFORE looking: fit window up to 480 hourly steps ending the hour before (min 96 consecutive steps), z_in 2.0, z_out 0.4 (entry-frozen mu/sd),")
print("screens t<=-1.0, hl 3-300 h, entry only if (|z|-0.4)*sd_eq >= 1.5 x cost; no entry Fri 16:00-Sun 24:00 UTC; flat by Fri 20:00; time stop min(3 hl, 336 h); cost = 48 + both spreads (bps of one leg).")
fits_all = [rolling_fit(series(k), gb) for k in range(K)]
first_fit = int(np.flatnonzero(np.isfinite(fits_all[0][0]))[0])
oos_hours = (gb[-1] - gb[first_fit]) / 3600.0
print("first row with a usable fit: %s (row %d); out-of-sample span %.0f h = %.2f months of 720 h" % (F(gb[first_fit]), first_fit, oos_hours, oos_hours / 720.0))
res = {}
print("%-22s %5s | lag0: %3s %7s %7s %5s | lag1: %3s %7s %8s %7s %5s %6s | %6s %5s %6s %8s" % ("pair", "cost", "n", "gross", "net", "win", "n", "gross", "net/trd", "sum", "win", "hold h", "raw|z|", "okh", "sig", "entries/mo"))
for k in range(K):
    r0 = replay(series(k), gb, costs[k], 0, fits=fits_all[k]); r1 = replay(series(k), gb, costs[k], 1, fits=fits_all[k])
    res[k] = (r0, r1)
    s0, s1 = summarize(r0), summarize(r1)
    print("%-22s %5.1f | %3d %7.1f %7.1f %5.2f | %3d %7.1f %8.1f %7.1f %5.2f %6.1f | %6d %5d %6d %8.2f" % (
        names[k], costs[k], s0["n"], s0["gross"], s0["net"], s0["win"], s1["n"], s1["gross"], s1["net"], s1["tot"], s1["win"], s1["hold"],
        r1["raw_hours"], r1["ok_hours"], r1["nsig"], (s1["n"] + r1["open_end"]) / (oos_hours / 720.0)))
print("n = closed trades; gross/net = mean bps per round trip of ONE leg's notional; lag0 fills at the signal hour close, lag1 one hour later (conservative); sum = total net bps; raw|z| = hours with |z|>=2 before any screen; okh = hours passing screens + weekend rule; sig = entry-candidate hours")
tot_all = sum(summarize(res[k][1])["n"] for k in range(K))
print("total closed round trips over all %d pairs (lag1): %d" % (K, tot_all))

# ---------------------------------------------------------------- D. random-walk null for 'best pair net P&L' (FWER on the replay itself)
Bn = 300
print("\n=== D. JOINT RANDOM-WALK NULL for the replay (wild bootstrap, B=%d, common Rademacher sign per step across the 9 legs; lag1)" % Bn)
D = np.diff(LP, axis=0)
obs = np.array([summarize(res[k][1])["tot"] for k in range(K)])
obs_n = np.array([summarize(res[k][1])["n"] for k in range(K)])
nullmax = np.empty(Bn); nulltrades = np.zeros((Bn, K)); nulltot = np.zeros((Bn, K))
for bi in range(Bn):
    e = rng.choice([-1.0, 1.0], size=(len(D), 1))
    Lb = np.concatenate([np.zeros((1, LP.shape[1])), np.cumsum(D * e, axis=0)], axis=0) + LP[0]
    for k in range(K):
        xb = series(k, Lb)
        rb = replay(xb, gb, costs[k], 1)
        sb = summarize(rb); nulltot[bi, k] = sb["tot"]; nulltrades[bi, k] = sb["n"]
    nullmax[bi] = nulltot[bi].max()
bestk = int(np.argmax(obs))
print("observed best pair by total net (lag1): %s  sum %.1f bps over %d trades" % (names[bestk], obs[bestk], obs_n[bestk]))
print("null: mean trades per pair per path %.2f; mean net per trade under RW %.1f bps; max-over-%d-pairs total net: median %.1f, 90th %.1f, 95th %.1f" % (
    nulltrades.mean(), nulltot.sum() / max(1, nulltrades.sum()), K, np.median(nullmax), np.quantile(nullmax, .90), np.quantile(nullmax, .95)))
print("FWER p-value of the best observed pair (share of null paths whose best pair total net >= observed best): %.3f" % ((1 + (nullmax >= obs[bestk]).sum()) / (Bn + 1)))
print("pair-level p (share of null paths with total net >= observed) for pairs with >=3 trades:")
for k in np.argsort(-obs)[:8]:
    print("  %-22s sum %7.1f n %2d   p_single %.3f   null mean n %.2f" % (names[k], obs[k], obs_n[k], (1 + (nulltot[:, k] >= obs[k]).sum()) / (Bn + 1), nulltrades[:, k].mean()))

# ---------------------------------------------------------------- E. a closer look at the top candidates (trade lists, current z, 5-day expectation)
def current_state(k):
    i = k
    x = series(k)
    mu, sd, hl, tt = rolling_fit(x, gb)
    # fit using ALL data up to and including the last row: append a dummy row to read the prediction made for the next row
    ts2 = np.concatenate([gb, [gb[-1] + 3600]]); x2 = np.concatenate([x, [x[-1]]])
    mu2, sd2, hl2, tt2 = rolling_fit(x2, ts2)
    return mu2[-1], sd2[-1], hl2[-1], tt2[-1], x[-1]
print("\n=== E. SHORTLIST DETAIL (pairs that the screen flagged at raw p<0.05 plus the 602/702 references)")
want = ["ALUMINUM/COPERP", "PALLADIUM/PLATINUM", "PALLADIUM/SILVER", "PLATINUM/SILVER", "GOLD/SILVER", "COPERP/GOLD"]
for w in want:
    k = names.index(w) if w in names else names.index("/".join(w.split("/")[::-1]))
    r1 = res[k][1]
    s1 = summarize(r1)
    mu_, sd_, hl_, tt_, xl = current_state(k)
    print("\n%s  cost %.1f bps  trades(lag1) %d  open at end %d  |  fit incl. last row %s: hl %.1f h, t %.2f, sd_eq %.0f bps, z_now %.2f, distance to |z|=2: %.0f bps" % (
        names[k], costs[k], s1["n"], r1["open_end"], F(gb[-1]), hl_, tt_, sd_ * 1e4, (xl - mu_) / sd_, (2 - abs(xl - mu_) / sd_) * sd_ * 1e4))
    if r1["open_tr"]:
        print("   OPEN at end of data: in %s side %+d |z|in %.2f (not counted in P&L)" % (F(gb[r1["open_tr"][0]]), r1["open_tr"][1], r1["open_tr"][2]))
    for tr in r1["trades"]:
        print("   in %s out %s side %+d |z|in %.2f hold %5.1f h gross %7.1f net %7.1f %s" % (F(gb[tr[0]]), F(gb[tr[1]]), tr[2], tr[7], tr[6], tr[3], tr[4], tr[5]))
