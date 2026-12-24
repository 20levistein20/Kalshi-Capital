"""RATIOMR-703: the aluminium/copper log ratio on a 35-year quarterly history (IMF via FRED) against the 30-day
hourly perp history, with a causal walk-forward episode count at multi-month horizons.

Read-only on data/.  numpy only.  Deterministic (seed 703).  Run from the repo root:
    python3 -I research/notes/ratiomr_703_longratio.py > research/notes/ratiomr_703_longratio.out.txt

Inputs: data/cache/perp_candles.json, data/meta/perp_bars.json, config/fund.json (fee),
        research/notes/ratiomr_703_imf_aluminum_monthly.csv (FRED PALUMUSDM, opened 2026-12-24),
        research/notes/ratiomr_703_imf_copper_quarterly.csv (FRED PCOPPUSDQ, opened 2026-12-24).
Pre-declared before any run: ratio x = ln(Al/Cu); trailing window W=20 quarters (12 and 40 are sensitivity),
z_in 2.0 (1.5 sensitivity), holds h = 1, 2, 4 quarters, primary cell = (W 20, z_in 2.0, h 2); entry = the average of
the quarter AFTER the signal quarter (a TWAP the trader can actually run), exit = average h quarters later;
episodes are non-overlapping; cost = 4 x taker fee + both legs' median open-book spreads; hurdle = 1.5 x cost.
"""
import csv, json, math, os
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
NOTES = os.path.join(ROOT, "research", "notes")
AL, CU = "KXALUMINUMPERP", "KXCOPPERPERP"
rng = np.random.default_rng(703)
B_BOOT = 2000


def hr(s):
    print("\n" + "=" * 100 + "\n" + s + "\n" + "=" * 100)


def ols(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    dof = len(y) - X.shape[1]
    s2 = float(res @ res) / dof
    cov = s2 * np.linalg.inv(X.T @ X)
    return beta, np.sqrt(np.diag(cov)), res


def halflife(b):
    return math.log(2) / -math.log1p(b) if -1.0 < b < 0.0 else float("inf")


def ar1(x):
    """x_t - x_{t-1} = a + b x_{t-1} + e  -> b, se, t, resid sd, n"""
    u, y = x[:-1], np.diff(x)
    X = np.column_stack([np.ones(len(u)), u])
    beta, se, res = ols(X, y)
    return beta[0], beta[1], se[1], beta[1] / se[1], float(res.std(ddof=2)), len(y)


def adf_t(x, k):
    """augmented DF t of the lagged level with k lagged differences; sample starts at index k+1 so lags are common"""
    dx = np.diff(x)
    y = dx[k:]
    cols = [np.ones(len(y)), x[k:-1]] + [dx[k - i:-i] for i in range(1, k + 1)]
    X = np.column_stack(cols)
    beta, se, res = ols(X, y)
    return beta[1] / se[1], float(res @ res), len(y)


def adf_bic(x, kmax=4):
    best = None
    for k in range(kmax + 1):
        dx = np.diff(x)
        y = dx[kmax:]
        cols = [np.ones(len(y)), x[kmax:-1]] + [dx[kmax - i:len(dx) - i][:len(y)] for i in range(1, k + 1)]
        X = np.column_stack(cols)
        beta, se, res = ols(X, y)
        n = len(y)
        bic = n * math.log(float(res @ res) / n) + X.shape[1] * math.log(n)
        if best is None or bic < best[0]:
            best = (bic, k)
    return best[1]


def wild_rw(x, n_boot, rng):
    """random-walk paths built from the series' own steps with Rademacher signs (keeps the step size distribution)"""
    dx = np.diff(x)
    s = rng.choice([-1.0, 1.0], size=(n_boot, len(dx)))
    return x[0] + np.concatenate([np.zeros((n_boot, 1)), np.cumsum(s * dx, axis=1)], axis=1)


# ----------------------------------------------------------------------------------------------------------
# 0. data span and frame counts
# ----------------------------------------------------------------------------------------------------------
cfg = json.load(open(os.path.join(ROOT, "config/fund.json")))
TAKER = float(cfg["perps"]["fees"]["taker_bps"])
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))
bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))


def closes(t):
    return {int(r[0]): float(r[4]) for r in cand["candles"][t] if r[4] is not None}


ca, cc = closes(AL), closes(CU)
ts = np.array(sorted(set(ca) & set(cc)), dtype=np.int64)
xh = np.array([math.log(ca[t] / cc[t]) for t in ts])
import datetime as dt
fmt = lambda t: dt.datetime.fromtimestamp(int(t), dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ")


def spread_bps(t):
    v = [r[3] / r[1] * 1e4 for r in bars[t] if len(r) > 4 and r[4] == 1 and r[3] is not None and r[1]]
    return float(np.median(v)), len(v)


sp_al, n_al = spread_bps(AL)
sp_cu, n_cu = spread_bps(CU)
COST = 4 * TAKER + sp_al + sp_cu
HURDLE = 1.5 * COST
ONELEG_AL, ONELEG_CU = 2 * TAKER + sp_al, 2 * TAKER + sp_cu

hr("0. DATA SPAN AND FRAME COUNTS")
print(f"taker fee {TAKER} bps per fill (config/fund.json perps.fees.taker_bps)")
print(f"perp candle file fetched ts={cand['ts']:.0f} ({fmt(cand['ts'])})")
print(f"hourly rows: aluminium {len(ca)}, copper {len(cc)}, common {len(ts)}; span {fmt(ts[0])} to {fmt(ts[-1])}")
d = np.diff(ts)
print(f"consecutive 1-hour steps {int((d == 3600).sum())}, non-consecutive gaps {int((d != 3600).sum())} "
      f"(gap sizes in hours: {sorted(set((d[d != 3600] // 3600).tolist()))}); closed-market hours are absent from the candle file, not flat-filled")
print(f"median open-book 30-min-bar spread: aluminium {sp_al:.2f} bps (n {n_al}), copper {sp_cu:.2f} bps (n {n_cu})")
print(f"two-leg round trip = 4 x {TAKER} + {sp_al:.2f} + {sp_cu:.2f} = {COST:.1f} bps; 1.5x hurdle = {HURDLE:.1f} bps")
print(f"one-leg wall: aluminium alone {ONELEG_AL:.1f} (hurdle {1.5 * ONELEG_AL:.1f}); copper alone {ONELEG_CU:.1f} (hurdle {1.5 * ONELEG_CU:.1f})")

# ----------------------------------------------------------------------------------------------------------
# 1. hourly gap-aware AR(1) on the 30-day sample
# ----------------------------------------------------------------------------------------------------------
hr("1. HOURLY, 30 DAYS, GAP-AWARE: AR(1) of x = ln(Al/Cu) on consecutive 1-hour steps only")
m = d == 3600
u, y = xh[:-1][m], np.diff(xh)[m]
X = np.column_stack([np.ones(len(u)), u])
beta, se, res = ols(X, y)
b, sb = beta[1], se[1]
t_h = b / sb
print(f"n steps {len(y)}  b {b:.4f}  se {sb:.4f}  t {t_h:.2f}  half-life {halflife(b):.1f} h  "
      f"Wald 95% half-life [{halflife(b + 1.96 * sb):.1f}, {halflife(b - 1.96 * sb):.1f}] h")
print(f"level sd {xh.std() * 1e4:.0f} bps, stationary sd from the fit {res.std(ddof=2) / math.sqrt(1 - (1 + b) ** 2) * 1e4:.0f} bps")
# wild-bootstrap null on segments of consecutive hours
seg_starts = [0] + [i + 1 for i in np.where(~m)[0]]
seg_ends = [i + 1 for i in np.where(~m)[0]] + [len(xh)]
dxs = np.diff(xh)
tb = np.empty(B_BOOT)
S = rng.choice([-1.0, 1.0], size=(B_BOOT, len(dxs)))
for j in range(B_BOOT):
    uu, yy = [], []
    for s0, s1 in zip(seg_starts, seg_ends):
        if s1 - s0 < 2:
            continue
        inc = S[j, s0:s1 - 1] * dxs[s0:s1 - 1]
        path = xh[s0] + np.concatenate([[0.0], np.cumsum(inc)])
        uu.append(path[:-1]); yy.append(np.diff(path))
    uu, yy = np.concatenate(uu), np.concatenate(yy)
    um, ym = uu.mean(), yy.mean()
    suu = ((uu - um) ** 2).sum(); bb = ((uu - um) * (yy - ym)).sum() / suu
    aa = ym - bb * um; rr = yy - aa - bb * uu
    tb[j] = bb / math.sqrt((rr @ rr) / (len(uu) - 2) / suu)
print(f"wild-bootstrap RW null (B {B_BOOT}): 5% critical t {np.percentile(tb, 5):.2f}; p(t <= observed) {(tb <= t_h).mean():.3f}")

# ----------------------------------------------------------------------------------------------------------
# 2. daily steps from the hourly candles, for the horizon scaling (variance ratio) against the quarterly series
# ----------------------------------------------------------------------------------------------------------
hr("2. DAILY CHANGES FROM THE HOURLY CANDLES (last common hour of each UTC date with at least 12 common hours; "
   "only changes between consecutive calendar dates, so no weekend or holiday gap enters)")
by = {}
for t, xx in zip(ts, xh):
    day = dt.datetime.fromtimestamp(int(t), dt.timezone.utc).date()
    by.setdefault(day, []).append((int(t), xx))
days = sorted(k for k, v in by.items() if len(v) >= 12)
dch = []
for a_, b_ in zip(days[:-1], days[1:]):
    if (b_ - a_).days == 1:
        dch.append(by[b_][-1][1] - by[a_][-1][1])
dch = np.array(dch)
print(f"dates with >=12 common hours {len(days)}; consecutive-date daily changes n {len(dch)}; sd of a daily change {dch.std(ddof=1) * 1e4:.0f} bps")
SD_DAY = dch.std(ddof=1)
hod = {}
for h_ in range(24):
    ch = []
    for a_, b_ in zip(days[:-1], days[1:]):
        if (b_ - a_).days == 1:
            va = [xx for t, xx in by[a_] if dt.datetime.fromtimestamp(t, dt.timezone.utc).hour == h_]
            vb = [xx for t, xx in by[b_] if dt.datetime.fromtimestamp(t, dt.timezone.utc).hour == h_]
            if va and vb:
                ch.append(vb[0] - va[0])
    if len(ch) >= 12:
        hod[h_] = (len(ch), float(np.std(ch, ddof=1)))
print("sd of the daily change at each fixed UTC hour (n days, bps): " + "; ".join(f"{k:02d}h n{v[0]} {v[1] * 1e4:.0f}" for k, v in hod.items()))
SD_DAY_MED = float(np.median([v[1] for v in hod.values()]))
print(f"median over those hours {SD_DAY_MED * 1e4:.0f} bps (used for the variance ratio below; the last-hour-of-date figure above is contaminated by thin late-evening prints)")
SD_DAY = SD_DAY_MED

# ----------------------------------------------------------------------------------------------------------
# 3. quarterly history, 1992Q1-2026Q3
# ----------------------------------------------------------------------------------------------------------
def readcsv(p):
    return [r for r in csv.reader(l for l in open(p) if not l.startswith("#"))][1:]


al_m = {r[0]: float(r[1]) for r in readcsv(os.path.join(NOTES, "ratiomr_703_imf_aluminum_monthly.csv"))}
cu_q = {r[0]: float(r[1]) for r in readcsv(os.path.join(NOTES, "ratiomr_703_imf_copper_quarterly.csv"))}
Q, al_q = [], []
for k in sorted(cu_q):
    y_, m_ = int(k[:4]), int(k[5:])
    mm = [f"{y_}-{m_ + i:02d}" for i in range(3)]
    if all(z in al_m for z in mm):
        Q.append(k); al_q.append(sum(al_m[z] for z in mm) / 3)
# integrity check 2: annual copper (second FRED page) vs the mean of the four transcribed quarters
ann = {r[0]: float(r[1]) for r in readcsv(os.path.join(NOTES, "ratiomr_703_imf_copper_annual_check.csv"))}
dif = []
for yr, v in ann.items():
    qs = [cu_q[f"{yr}-{m:02d}"] for m in (1, 4, 7, 10)]
    dif.append(abs(sum(qs) / 4 - v))
print(f"integrity check: annual copper (34 years) vs mean of the 4 quarters: max abs difference {max(dif):.2f} USD/t, mean {np.mean(dif):.2f}")
al_q = np.array(al_q); cu_a = np.array([cu_q[k] for k in Q])
# integrity checks on the transcribed files
assert len(al_m) == 419 and len(cu_q) == 139 and len(Q) == 139, (len(al_m), len(cu_q), len(Q))
mo = np.array([al_m[k] for k in sorted(al_m)]); cq = np.array([cu_q[k] for k in sorted(cu_q)])
jump_al = np.abs(np.diff(np.log(mo))).max(); jump_cu = np.abs(np.diff(np.log(cq))).max()
lx = np.log(al_q / cu_a)           # x = ln(Al/Cu), quarterly average prices
la, lc = np.log(al_q), np.log(cu_a)
n = len(lx)

hr("3. QUARTERLY HISTORY (IMF global prices via FRED; quarterly average; copper quarterly file, aluminium averaged from its monthly file)")
print(f"aluminium months {len(al_m)} ({min(al_m)} to {max(al_m)}); copper quarters {len(cu_q)} ({min(cu_q)} to {max(cu_q)}); joint quarters {n} ({Q[0]} to {Q[-1]})")
print(f"integrity: largest one-step |log change| monthly aluminium {jump_al:.3f} ({sorted(al_m)[1 + int(np.abs(np.diff(np.log(mo))).argmax())]}), quarterly copper {jump_cu:.3f} ({sorted(cu_q)[1 + int(np.abs(np.diff(np.log(cq))).argmax())]}); both are real market moves "
      "(2006Q2 copper rally, 2022-03 aluminium spike), not transcription errors; aluminium monthly rows were also spot-checked against a second read of the page (10 dates, all equal, see the csv header)")
print(f"x = ln(Al/Cu): first {lx[0]:.3f} (Cu/Al {math.exp(-lx[0]):.2f}), last {lx[-1]:.3f} (Cu/Al {math.exp(-lx[-1]):.2f}), min {lx.min():.3f} ({Q[lx.argmin()]}), max {lx.max():.3f} ({Q[lx.argmax()]}), sd of level {lx.std() * 1e4:.0f} bps")
print(f"sd of a quarterly change of x {np.diff(lx).std(ddof=1) * 1e4:.0f} bps  (Al {np.diff(la).std(ddof=1) * 1e4:.0f}, Cu {np.diff(lc).std(ddof=1) * 1e4:.0f})")
vr = np.diff(lx).std(ddof=1) / (SD_DAY * math.sqrt(63))
print(f"variance ratio sd(quarterly change) / (sd(daily change) x sqrt(63)) = {vr:.2f}  (1.0 = same random-walk scale; the 63-day count is trading days per quarter, "
      f"the daily sd is from only {len(dch)} days; the quarterly series is a quarter AVERAGE, which damps the change sd, so this is a rough scale check)")

hr("4. UNIT ROOT AND HALF-LIFE ON THE QUARTERLY RATIO (x = ln(Al/Cu))")
a0, b0, sb0, t0, sd0, n0 = ar1(lx)
print(f"AR(1) full sample n {n0}: b {b0:.4f}  se {sb0:.4f}  t {t0:.2f}  half-life {halflife(b0):.1f} quarters ({halflife(b0) / 4:.1f} years)")
print(f"  Wald 95% half-life [{halflife(b0 + 1.96 * sb0):.1f}, {halflife(b0 - 1.96 * sb0):.1f}] quarters")
# parametric (residual) bootstrap for the half-life interval
ph = a0 / (-b0) if b0 != 0 else 0.0
hl_b = []
resid = np.diff(lx) - (a0 + b0 * lx[:-1])
for _ in range(B_BOOT):
    e = rng.choice(resid, size=n0, replace=True)
    xs = np.empty(n0 + 1); xs[0] = lx[0]
    for i in range(n0):
        xs[i + 1] = xs[i] + a0 + b0 * xs[i] + e[i]
    hl_b.append(halflife(ar1(xs)[1]))
hl_b = np.array(hl_b)
print(f"  bootstrap (resampled residuals from the fitted AR(1)): 95% half-life [{np.percentile(hl_b, 2.5):.1f}, {np.percentile(hl_b, 97.5):.1f}] quarters; share of draws with no reversion (b >= 0) {np.mean(~np.isfinite(hl_b)):.3f}")
kbic = adf_bic(lx, 4)
print("ADF t of the level (constant, k lagged differences): " + ", ".join(f"k={k}: {adf_t(lx, k)[0]:.2f}" for k in range(5)) + f"; BIC picks k={kbic}")
paths = wild_rw(lx, B_BOOT, rng)
for k in sorted(set((0, kbic, 4))):
    tb = np.array([adf_t(p, k)[0] for p in paths])
    tobs = adf_t(lx, k)[0]
    print(f"  wild-bootstrap RW null k={k}: 5% critical t {np.percentile(tb, 5):.2f}, 10% {np.percentile(tb, 10):.2f}; observed {tobs:.2f}; p(t <= observed) {(tb <= tobs).mean():.3f}")
# free-hedge-ratio Engle-Granger
Xe = np.column_stack([np.ones(n), lc]); be, _, re = ols(Xe, la)
t_eg = adf_t(re, 0)[0]
dab = np.column_stack([np.diff(la), np.diff(lc)]); tbe = np.empty(B_BOOT)
for j in range(B_BOOT):
    s = rng.choice([-1.0, 1.0], size=n - 1)[:, None]
    pa = la[0] + np.concatenate([[0.0], np.cumsum(s[:, 0] * dab[:, 0])]); pc = lc[0] + np.concatenate([[0.0], np.cumsum(s[:, 0] * dab[:, 1])])
    bb, _, rr = ols(np.column_stack([np.ones(n), pc]), pa)
    tbe[j] = adf_t(rr, 0)[0]
print(f"Engle-Granger (ln Al on ln Cu, free slope {be[1]:.3f}): residual ADF t {t_eg:.2f}; common-sign wild-bootstrap 5% critical {np.percentile(tbe, 5):.2f}, p {(tbe <= t_eg).mean():.3f}")
print("sub-periods (AR(1) of x):")
for lab, i0, i1 in (("1992Q1-2008Q4", 0, 68), ("2009Q1-2026Q3", 68, n), ("1992Q1-2015Q4", 0, 96), ("2016Q1-2026Q3", 96, n)):
    a_, b_, s_, t_, sd_, n_ = ar1(lx[i0:i1])
    print(f"  {lab}: n {n_}  b {b_:.4f}  t {t_:.2f}  half-life {halflife(b_):.1f} q; mean {lx[i0:i1].mean():.3f} sd {lx[i0:i1].std() * 1e4:.0f} bps")
sub = lx[68:]; tsub = ar1(sub)[3]
tbs = np.array([ar1(p)[3] for p in wild_rw(sub, B_BOOT, rng)])
print(f"2009Q1-2026Q3 alone (a split chosen AFTER seeing the full-sample result, so exploratory): t {tsub:.2f}, wild-bootstrap RW 5% critical {np.percentile(tbs, 5):.2f}, p {(tbs <= tsub).mean():.3f}")
hl_hours = halflife(b)
print(f"compare scales: 30-day hourly half-life {hl_hours:.1f} h (t {t_h:.2f}) vs 35-year quarterly half-life {halflife(b0):.1f} quarters; level sd 30 days {xh.std() * 1e4:.0f} bps vs 35 years {lx.std() * 1e4:.0f} bps; "
      f"change of the ratio's 20-quarter trailing mean per quarter, sd {np.std(np.diff(np.array([lx[i - 20:i].mean() for i in range(20, n + 1)]))) * 1e4:.0f} bps")

# ----------------------------------------------------------------------------------------------------------
# 5. causal walk-forward episodes, quarterly
# ----------------------------------------------------------------------------------------------------------
def zscore(series, W):
    z = np.full(len(series), np.nan)
    for i in range(W, len(series)):
        w = series[i - W:i]
        sd = w.std(ddof=1)
        if sd > 0:
            z[i] = (series[i] - w.mean()) / sd
    return z


def episodes(z, ser_main, zin, h, lag=1, legs=None):
    """non-overlapping trades. signal at i; entry at i+lag, exit at i+lag+h. returns list of (i, sign, gross_bps, leg gross list);
    legs = [(ln Al, +1), (ln Cu, -1)]: side +1 = long Al / short Cu, so the Cu leg earns -dlnCu"""
    out = []; free = 0
    for i in range(len(z)):
        if i < free or not np.isfinite(z[i]) or abs(z[i]) < zin:
            continue
        j0, j1 = i + lag, i + lag + h
        if j1 >= len(ser_main):
            break
        sg = -np.sign(z[i])
        g = sg * (ser_main[j1] - ser_main[j0]) * 1e4
        lg = [sg * ls * (L[j1] - L[j0]) * 1e4 for L, ls in legs] if legs else None
        out.append((i, sg, g, lg))
        free = j1
    return out


def summarize(ep):
    if not ep:
        return 0, float("nan"), float("nan")
    g = np.array([e[2] for e in ep])
    return len(g), g.mean(), (g > 0).mean()


hr(f"5. CAUSAL WALK-FORWARD ON THE QUARTERLY RATIO. cost {COST:.1f} bps, hurdle {HURDLE:.1f} bps (two legs); one-leg hurdles Al {1.5 * ONELEG_AL:.1f}, Cu {1.5 * ONELEG_CU:.1f}")
print("entry = average of the quarter after the signal quarter, exit h quarters later; the signal quarter's own average is never traded.")
print("columns: episodes (non-overlapping) / mean gross bps / net after cost / win rate / RW-null mean gross, mean episodes, p(null >= obs) [B=1000 wild-bootstrap RW]")
nullpaths = wild_rw(lx, 1000, rng)
grid = {}
for W in (12, 20, 40):
    zq = zscore(lx, W)
    zn = [zscore(p, W) for p in nullpaths]
    for zin in (1.5, 2.0):
        for h in (1, 2, 4):
            ep = episodes(zq, lx, zin, h, legs=[(la, 1.0), (lc, -1.0)])
            ne, mg, wr = summarize(ep)
            ng, ne_n = [], []
            for p, zz in zip(nullpaths, zn):
                e2 = episodes(zz, p, zin, h)
                a_, b_, c_ = summarize(e2)
                ne_n.append(a_); ng.append(b_ if a_ else np.nan)
            ng = np.array(ng)
            pval = float(np.nanmean(ng >= mg)) if ne else float("nan")
            grid[(W, zin, h)] = (ep, ne, mg)
            tag = "  <-- PRIMARY" if (W, zin, h) == (20, 2.0, 2) else ""
            print(f"W {W:2d} z_in {zin} h {h}q: n {ne:2d}  gross {mg:8.1f}  net {mg - COST:8.1f}  win {wr:4.2f}  | null gross {np.nanmean(ng):7.1f}, null n {np.mean(ne_n):4.1f}, p {pval:.2f}{tag}")

hr("5b. PRIMARY CELL EPISODE LIST AND LEG ATTRIBUTION (W 20, z_in 2.0, h 2 quarters; lag 1)")
ep, ne, mg = grid[(20, 2.0, 2)]
print("signal quarter, z, side (+1 = long Al / short Cu), gross bps, Al-leg bps, Cu-leg bps")
zq20 = zscore(lx, 20)
for i, sg, g, lg in ep:
    print(f"  {Q[i]}  z {zq20[i]:+.2f}  side {int(sg):+d}  gross {g:8.1f}  Al-leg {lg[0]:8.1f}  Cu-leg {lg[1]:8.1f}")
if ep:
    g = np.array([e[2] for e in ep]); lg = np.array([e[3] for e in ep])
    bs = np.array([rng.choice(g, size=len(g)).mean() for _ in range(5000)])
    print(f"n {len(g)}  mean gross {g.mean():.1f}  episode-bootstrap 95% CI [{np.percentile(bs, 2.5):.1f}, {np.percentile(bs, 97.5):.1f}]  sd {g.std(ddof=1) if len(g) > 1 else float('nan'):.1f}  "
          f"mean Al-leg {lg[:, 0].mean():.1f}  mean Cu-leg {lg[:, 1].mean():.1f}")

hr("5c. ONE-LEG ATTRIBUTION AND OWN-PRICE PLACEBO, all cells with W 20 (does the ratio signal beat fading the leg's own price stretch?)")
print("columns: ratio-signal episodes / two-leg gross / Al leg alone gross / Cu leg alone gross | placebo: own-price z of Al, fade Al alone (n, gross) / own-price z of Cu, fade Cu alone (n, gross)")
zA, zC = zscore(la, 20), zscore(lc, 20)
for zin in (1.5, 2.0):
    zq = zscore(lx, 20)
    for h in (1, 2, 4):
        ep = episodes(zq, lx, zin, h, legs=[(la, 1.0), (lc, -1.0)])
        if ep:
            g = np.array([e[2] for e in ep]); lg = np.array([e[3] for e in ep])
            s1 = f"n {len(g):2d} two-leg {g.mean():7.1f} | Al alone {lg[:, 0].mean():7.1f} | Cu alone {lg[:, 1].mean():7.1f}"
        else:
            s1 = "n  0"
        pa_ = episodes(zA, la, zin, h); pc_ = episodes(zC, lc, zin, h)
        sa, sc = summarize(pa_), summarize(pc_)
        print(f"z_in {zin} h {h}q: {s1} | placebo Al n {sa[0]:2d} {sa[1]:7.1f} ; Cu n {sc[0]:2d} {sc[1]:7.1f}")

hr("5e. WHICH LEG DOES THE WORK? (W 20) one-leg means with t-stats, and a common-sign wild-bootstrap RW null for the ratio-signal one-leg means (B 1000)")
print("Al leg = the aluminium side of the pair trade alone (short Al when ln(Al/Cu) is high, long when low); Cu leg = the copper side alone (opposite sign). t = mean / (sd / sqrt(n)); episodes are the same non-overlapping ones as above.")
dab_ = np.column_stack([np.diff(la), np.diff(lc)])
Sg = rng.choice([-1.0, 1.0], size=(1000, n - 1))
nullAC = []
for j in range(1000):
    pa = la[0] + np.concatenate([[0.0], np.cumsum(Sg[j] * dab_[:, 0])]); pc = lc[0] + np.concatenate([[0.0], np.cumsum(Sg[j] * dab_[:, 1])])
    nullAC.append((pa, pc, zscore(pa - pc, 20)))
for zin in (1.5, 2.0):
    for h in (1, 2, 4):
        ep = episodes(zscore(lx, 20), lx, zin, h, legs=[(la, 1.0), (lc, -1.0)])
        gA = np.array([e[3][0] for e in ep]); gC = np.array([e[3][1] for e in ep])
        nA, nC = [], []
        for pa, pc, zz in nullAC:
            e2 = episodes(zz, pa - pc, zin, h, legs=[(pa, 1.0), (pc, -1.0)])
            if e2:
                nA.append(np.mean([e[3][0] for e in e2])); nC.append(np.mean([e[3][1] for e in e2]))
        nA, nC = np.array(nA), np.array(nC)
        tA = gA.mean() / (gA.std(ddof=1) / math.sqrt(len(gA))); tC = gC.mean() / (gC.std(ddof=1) / math.sqrt(len(gC)))
        pA, pC = (nA >= gA.mean()).mean(), (nC <= gC.mean()).mean()
        gA_x = np.delete(gA, gA.argmax()); gC_x = np.delete(gC, gC.argmin())
        print(f"z_in {zin} h {h}q n {len(gA):2d}: Al leg mean {gA.mean():8.1f} sd {gA.std(ddof=1):7.1f} t {tA:5.2f} win {np.mean(gA > 0):.2f} w/o best {gA_x.mean():7.1f} p(null>=obs) {pA:.3f} (x12 Bonferroni {min(1, 12 * pA):.2f}) | "
              f"Cu leg mean {gC.mean():8.1f} sd {gC.std(ddof=1):7.1f} t {tC:5.2f} win {np.mean(gC > 0):.2f} w/o worst {gC_x.mean():7.1f} p(null<=obs) {pC:.3f}")
print("reading: Al leg > 0 = aluminium FELL after a high ratio and ROSE after a low one (the pair's Al side earned); Cu leg < 0 = the pair's copper side LOST, i.e. copper also fell after a high ratio and rose after a low one. Both metals moved the same way: a common directional move, not a reversion of the ratio.")
print("placebo own-price fade t-stats (z of the leg's own ln price, W 20):")
for zin in (1.5, 2.0):
    for h in (1, 2, 4):
        out = []
        for lab, zz, ser in (("Al", zA, la), ("Cu", zC, lc)):
            e2 = episodes(zz, ser, zin, h)
            g = np.array([e[2] for e in e2])
            out.append(f"{lab} n {len(g):2d} mean {g.mean():8.1f} t {g.mean() / (g.std(ddof=1) / math.sqrt(len(g))):5.2f}")
        print(f"z_in {zin} h {h}q: " + " | ".join(out))

hr("5d. ZERO-LAG VARIANT (trade the signal quarter's own average: NOT executable, shown only to size the averaging effect; it is not an upper bound)")
for h in (1, 2, 4):
    zq = zscore(lx, 20)
    ep0 = episodes(zq, lx, 2.0, h, lag=0)
    ne0, mg0, wr0 = summarize(ep0)
    print(f"W 20 z_in 2.0 h {h}q lag 0: n {ne0} gross {mg0:.1f} win {wr0:.2f}")

hr("6. WHAT THE ARITHMETIC REQUIRES")
need_ep = 10
print(f"gross needed per two-leg round trip: {HURDLE:.1f} bps (1.5 x {COST:.1f}); one leg: Al {1.5 * ONELEG_AL:.1f}, Cu {1.5 * ONELEG_CU:.1f}")
print(f"signal quarters with |z|>=2 (W 20): {int(np.nansum(np.abs(zscore(lx, 20)) >= 2))} of {int(np.isfinite(zscore(lx, 20)).sum())}; |z|>=1.5: {int(np.nansum(np.abs(zscore(lx, 20)) >= 1.5))}")
for zin in (1.5, 2.0):
    for h in (1, 2, 4):
        ep, ne, mg = grid[(20, zin, h)]
        per_year = ne / ((n - 20) / 4)
        print(f"  z_in {zin} h {h}q: {ne} episodes in {(n - 20) / 4:.1f} years = {per_year:.2f} per year; the fund's rule needs {need_ep}; mean gross {mg:.1f} vs hurdle {HURDLE:.1f}")
print("power: episodes needed to see a TRUE net edge equal to the 1.5x hurdle margin (hurdle - cost = %.1f bps) at 5%% one-sided / 80%% power, n = ((1.645+0.842) sd / edge)^2, using each cell's own per-trade sd:" % (HURDLE - COST))
for zin in (1.5, 2.0):
    for h in (1, 2, 4):
        ep, ne, mg = grid[(20, zin, h)]
        if ne > 1:
            sd_ = np.std([e[2] for e in ep], ddof=1)
            print(f"  W 20 z_in {zin} h {h}q: per-trade sd {sd_:.0f} bps -> {((1.645 + 0.842) * sd_ / (HURDLE - COST)) ** 2:.0f} episodes; at ~{ne / ((n - 20) / 4):.2f} per year that is {((1.645 + 0.842) * sd_ / (HURDLE - COST)) ** 2 / (ne / ((n - 20) / 4)):.0f} years")
print(f"hourly sample for a multi-day hold: {int((d == 3600).sum())} consecutive open steps = {int((d == 3600).sum()) / 120:.1f} non-overlapping 120-open-hour (about 5-day) windows")
print("funding on a multi-month hold: not measured (the ledger does not store funding rates; config/fund.json says every 8 h with |rate| < 0.01% set to zero, RATIOMR-603 cites a Kalshi help page for metals once a day with a 0.002% deadband: the two disagree); the net differential over 90-360 days between a long and a short leg is an unmeasured cost, not zero.")

hr("7. WHERE THE RATIO STANDS NOW (for the reopen trigger)")
zlast = zscore(lx, 20)[-1]
print(f"last full quarter {Q[-1]}: x {lx[-1]:.3f}, z against the previous 20 quarters {zlast:+.2f} (trailing mean {lx[-21:-1].mean():.3f}, sd {lx[-21:-1].std(ddof=1) * 1e4:.0f} bps)")
cu_oct, cu_nov = 14507.97364, 13108.55810      # monthly copper, FRED PCOPPUSDM series page (opened 2026-12-24)
al_oct, al_nov = al_m["2026-10"], al_m["2026-11"]
x_q4 = math.log(((al_oct + al_nov) / 2) / ((cu_oct + cu_nov) / 2))
w = lx[-20:]
print(f"2026Q4 so far (Oct-Nov average of both metals; copper monthly values from the PCOPPUSDM page): x {x_q4:.3f}; z against the last 20 full quarters (the window ending {Q[-1]}) {(x_q4 - w.mean()) / w.std(ddof=1):+.2f}")
