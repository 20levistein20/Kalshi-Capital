"""RATIOMR-607 step 2: is the gold/silver log ratio mean-reverting at a MULTI-MONTH horizon, and does a causal rule earn
more than 1.5 x the 48 bps two-leg wall on independent episodes?  Deterministic (seeded numpy); run from the repo root:
    python3 -I research/notes/ratiomr_607_longrun.py
Data (copied unchanged into research/notes/, both fetched 2026-12-24 from raw.githubusercontent.com, World Bank Pink Sheet
monthly AVERAGES, nominal USD/oz): ratiomr_607_gold_monthly_processed.csv, ratiomr_607_silver_monthly.csv.

PRE-REGISTRATION (fixed in this header before the first run; nothing below was tuned after seeing a result):
  sample        main 1973-01..2026-11 (both prices float; gold peg ended 1971-73, silver deregulated); sensitivities 1960-, 1980-, 1990-.
  signal        z_t = (x_t - mean(x_{t-W..t-1})) / sd(x_{t-W..t-1}), x = ln(gold/silver); W = 120 months, past only, current month excluded.
  trade         |z_t| >= ZIN (2.0): decided at the end of month t; entry price = month t+1 average (one-month lag, no look-ahead);
                exit price = month t+1+H average, H = 6 months. Dollar-neutral: P&L (bps of one leg's notional) = -sign(z) * 1e4*(x_exit - x_entry).
                Non-overlapping: after an entry, no new entry until the exit month. Trades are therefore independent in time.
  secondary     ZIN 1.5; H 3 and 12; W 60 and 'expanding from 60'.
  cost          4 x 12 bps fees + both legs' median open-book touch spread (0.83 + 1.89 bps, ratiomr_607_inventory.out.txt) = 50.7 bps; hurdle 1.5 x = 76.1 bps.
                Funding is NOT in 50.7: it is shown separately as a per-day budget (inventory step) and as a break-even.
  null          sign-flip (Rademacher) of the real monthly steps of x, B = 2000, same rule: p = share of null mean >= observed mean.
  unit root     AR(1) OLS, Dickey-Fuller t vs simulated iid-RW critical values, Hansen (1999) grid-bootstrap CI for the root and half-life.
  cointegration Engle-Granger on ln Au vs ln Ag, residual DF vs critical values from bootstrapped independent RWs (paired steps).
  break         sup-F over Chow breaks in the middle 70% of the sample on the AR(1) (a, b jointly), p by iid-residual bootstrap of the stable fit.
"""
import csv, math
import numpy as np

SEED = 607
HEAD = 4 * 12.0 + 0.83 + 1.89          # bps round trip
HURDLE = 1.5 * HEAD

def load(path, datecol, pricecol):
    out = {}
    with open(path) as f:
        r = csv.DictReader(f)
        for row in r:
            out[row[datecol][:7]] = float(row[pricecol])
    return out

au = load('research/notes/ratiomr_607_gold_monthly_processed.csv', 'Date', 'Price')
ag = load('research/notes/ratiomr_607_silver_monthly.csv', 'date', 'price_usd_per_troy_ounce')
months = sorted(set(au) & set(ag))
months = [m for m in months if m >= '1960-01']
lg = np.array([math.log(au[m]) for m in months]); ls = np.array([math.log(ag[m]) for m in months])
x_all = lg - ls
print("months in common 1960-01..: %d (%s .. %s)" % (len(months), months[0], months[-1]))
print("gold/silver ratio: 1973-01 %.1f, 1980-01 %.1f, 1991-02 %.1f, 2011-04 %.1f, 2020-03 %.1f, 2026-01 %.1f, 2026-11 %.1f ; sample min %.1f (%s) max %.1f (%s)" % (
    *[au[m] / ag[m] for m in ('1973-01', '1980-01', '1991-02', '2011-04', '2020-03', '2026-01', '2026-11')],
    min(au[m] / ag[m] for m in months if m >= '1973-01'), min((m for m in months if m >= '1973-01'), key=lambda m: au[m] / ag[m]),
    max(au[m] / ag[m] for m in months if m >= '1973-01'), max((m for m in months if m >= '1973-01'), key=lambda m: au[m] / ag[m])))

def sl(start):
    i = months.index(start)
    return i
def ar1(x):
    y = x[1:]; X = np.column_stack([np.ones(len(x) - 1), x[:-1]])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta; s2 = e @ e / (len(y) - 2)
    cov = s2 * np.linalg.inv(X.T @ X)
    return beta[0], beta[1], math.sqrt(cov[1, 1]), e
def hl(b):
    return math.log(2) / -math.log(b) if 0 < b < 1 else float('inf')

rng = np.random.default_rng(SEED)

def df_crit(T, B=4000):
    ts = np.empty(B)
    for i in range(B):
        d = rng.standard_normal(T)
        x = np.cumsum(d)
        a, b, se, _ = ar1(x)
        ts[i] = (b - 1) / se
    return ts

print("\n=== 1. AR(1) / Dickey-Fuller on x = ln(Au/Ag), monthly ===")
for lab, start in (("1973-", '1973-01'), ("1960-", '1960-01'), ("1980-", '1980-01'), ("1990-", '1990-01')):
    x = x_all[sl(start):]
    T = len(x)
    a, b, se, e = ar1(x)
    t = (b - 1) / se
    crit = df_crit(T, 3000)
    p = float(np.mean(crit <= t))
    print("%s T=%d  b=%.4f  se=%.4f  DF t=%.2f  RW-simulated p=%.3f (5%% crit %.2f)  half-life %.1f months (naive point)  mean ratio %.1f  sd(x) %.3f" % (
        lab, T, b, se, t, p, np.quantile(crit, .05), hl(b), math.exp(x.mean()), x.std()))

# Hansen grid bootstrap on the main sample
def grid_ci(x, B=400, level=0.05):
    T = len(x)
    a, b, se, e = ar1(x)
    mu = x.mean()
    grid = np.arange(0.90, 1.0101, 0.002)
    keep = []
    tobs = {}
    res = e - e.mean()
    for rho in grid:
        # simulate AR(1) with root rho, same unconditional mean, resampled residuals
        idx = rng.integers(0, len(res), size=(B, T - 1))
        eps = res[idx]
        xs = np.empty((B, T)); xs[:, 0] = x[0]
        c = mu * (1 - rho)
        for k in range(1, T):
            xs[:, k] = c + rho * xs[:, k - 1] + eps[:, k - 1]
        # vectorised OLS per path
        y = xs[:, 1:]; z = xs[:, :-1]
        zm = z.mean(1, keepdims=True); ym = y.mean(1, keepdims=True)
        bh = ((z - zm) * (y - ym)).sum(1) / ((z - zm) ** 2).sum(1)
        ah = ym[:, 0] - bh * zm[:, 0]
        r = y - ah[:, None] - bh[:, None] * z
        s2 = (r ** 2).sum(1) / (T - 3)
        seh = np.sqrt(s2 / ((z - zm) ** 2).sum(1))
        tt = (bh - rho) / seh
        lo, hi = np.quantile(tt, [level / 2, 1 - level / 2])
        tstat = (b - rho) / se
        if lo <= tstat <= hi:
            keep.append(rho)
    return keep

x73 = x_all[sl('1973-01'):]
ks = grid_ci(x73)
if ks:
    lo, hi = min(ks), max(ks)
    print("\nHansen grid-bootstrap 95%% CI for the AR root, 1973-: [%.3f, %.3f]  -> half-life [%.1f, %s] months  (grid step 0.002, B=400 per point; upper edge of grid 1.010)" % (
        lo, hi, hl(lo), ("%.1f" % hl(hi)) if hi < 1 else "infinite"))
else:
    print("\ngrid CI empty")
a, b, se, e = ar1(x73)
print("1973- OLS b=%.4f -> half-life %.1f months = %.1f years (naive); Kendall bias ~ -(1+3b)/T = %.4f  -> corrected b %.4f, half-life %.1f months" % (
    b, hl(b), hl(b) / 12, -(1 + 3 * b) / len(x73), b + (1 + 3 * b) / len(x73), hl(b + (1 + 3 * b) / len(x73))))

print("\n=== 2. Engle-Granger on ln Au vs ln Ag (1973-) ===")
G = lg[sl('1973-01'):]; S = ls[sl('1973-01'):]
X = np.column_stack([np.ones(len(S)), S]); beta, *_ = np.linalg.lstsq(X, G, rcond=None)
res = G - X @ beta
a2, b2, se2, _ = ar1(res)
te = (b2 - 1) / se2
print("lnAu = %.3f + %.3f lnAg ; residual AR(1) b=%.4f  EG t=%.2f ; half-life %.1f months ; unit slope (ratio) b=%.4f" % (beta[0], beta[1], b2, te, hl(b2), ar1(x73)[1]))
dG = np.diff(G); dS = np.diff(S); D = np.column_stack([dG, dS]); D = D - D.mean(0)
crit = []
for i in range(3000):
    ix = rng.integers(0, len(D), len(D))
    d = D[ix]
    g = np.cumsum(d[:, 0]); s = np.cumsum(d[:, 1])
    Xb = np.column_stack([np.ones(len(s)), s]); bb, *_ = np.linalg.lstsq(Xb, g, rcond=None)
    rb = g - Xb @ bb
    _, bb2, seb, _ = ar1(rb)
    crit.append((bb2 - 1) / seb)
crit = np.array(crit)
print("EG t=%.2f; null (independent RWs, paired resampled steps) 5%% crit %.2f, p=%.3f" % (te, np.quantile(crit, .05), float(np.mean(crit <= te))))

print("\n=== 3. structural breaks ===")
T = len(x73); y = x73[1:]; Z = np.column_stack([np.ones(T - 1), x73[:-1]])
def rss(yy, ZZ):
    bb, *_ = np.linalg.lstsq(ZZ, yy, rcond=None); r = yy - ZZ @ bb; return r @ r
def supF(yy, ZZ):
    n = len(yy); r0 = rss(yy, ZZ); best = (0, None)
    for k in range(int(.15 * n), int(.85 * n)):
        r1 = rss(yy[:k], ZZ[:k]) + rss(yy[k:], ZZ[k:])
        F = ((r0 - r1) / 2) / (r1 / (n - 4))
        if F > best[0]: best = (F, k)
    return best
F0, k0 = supF(y, Z)
a_, b_, se_, e_ = ar1(x73)
cnt = 0; B = 300; Fs = []
res_ = e_ - e_.mean()
for i in range(B):
    ee = res_[rng.integers(0, len(res_), len(res_))]
    xs = np.empty(T); xs[0] = x73[0]
    for k in range(1, T): xs[k] = a_ + b_ * xs[k - 1] + ee[k - 1]
    Fb, _ = supF(xs[1:], np.column_stack([np.ones(T - 1), xs[:-1]]))
    Fs.append(Fb)
print("sup-F = %.1f at %s ; bootstrap 95%% crit %.1f ; p = %.3f" % (F0, months[sl('1973-01') + 1 + k0], np.quantile(Fs, .95), float(np.mean(np.array(Fs) >= F0))))
for lab, s0, s1 in (("1973-1989", '1973-01', '1989-12'), ("1990-2007", '1990-01', '2007-12'), ("2008-2026", '2008-01', '2026-11')):
    xx = x_all[sl(s0):sl(s1) + 1]; a3, b3, se3, _ = ar1(xx)
    print("  %s T=%d b=%.3f (se %.3f) half-life %.1f m  mean ratio %.1f  range %.1f-%.1f" % (lab, len(xx), b3, se3, hl(b3), math.exp(xx.mean()), math.exp(xx.min()), math.exp(xx.max())))

print("\n=== 4. causal walk-forward, independent (non-overlapping) trades ===")
def zscores(x, W, expanding=False, minW=60):
    z = np.full(len(x), np.nan)
    for t in range(len(x)):
        lo = 0 if expanding else max(0, t - W)
        hist = x[lo:t]
        n = len(hist)
        if n >= (minW if expanding else W):
            z[t] = (x[t] - hist.mean()) / hist.std(ddof=1)
    return z
def walk(x, W, zin, H, expanding=False, first=0):
    z = zscores(x, W, expanding)
    trades = []; t = max(first, 0)
    while t < len(x) - 1 - H - 1:
        if not np.isnan(z[t]) and abs(z[t]) >= zin:
            e_i = t + 1; x_i = e_i + H
            pnl = -np.sign(z[t]) * 1e4 * (x[x_i] - x[e_i])
            trades.append((t, np.sign(z[t]), z[t], pnl))
            t = x_i
        else:
            t += 1
    return trades
def summ(tr):
    if not tr: return "n=0"
    p = np.array([q[3] for q in tr])
    return "n=%d mean %+.0f bps  sd %.0f  hit %.0f%%  t %.2f" % (len(p), p.mean(), p.std(ddof=1) if len(p) > 1 else float('nan'), 100 * (p > 0).mean(), p.mean() / (p.std(ddof=1) / math.sqrt(len(p))) if len(p) > 1 and p.std(ddof=1) > 0 else float('nan'))
def null_p(x, W, zin, H, obs_mean, expanding=False, B=2000, first=0):
    d = np.diff(x); out = []
    for i in range(B):
        s = rng.choice([-1.0, 1.0], len(d))
        xs = np.concatenate([[x[0]], x[0] + np.cumsum(d * s)])
        tr = walk(xs, W, zin, H, expanding, first)
        if tr: out.append(np.mean([q[3] for q in tr]))
    out = np.array(out)
    return float(np.mean(out >= obs_mean)), float(out.mean()), len(out)
i73 = sl('1973-01'); i60 = sl('1960-01')
xs_full = x_all
print("hurdle: cost %.1f bps, 1.5x = %.1f bps (funding excluded)" % (HEAD, HURDLE))
cells = [("MAIN W120 z2.0 H6", 120, 2.0, 6, False), ("W120 z1.5 H6", 120, 1.5, 6, False), ("W120 z2.0 H3", 120, 2.0, 3, False), ("W120 z2.0 H12", 120, 2.0, 12, False),
         ("W120 z1.5 H12", 120, 1.5, 12, False), ("W60 z2.0 H6", 60, 2.0, 6, False), ("expanding(60) z2.0 H6", 60, 2.0, 6, True)]
results = {}
for lab, W, zin, H, ex in cells:
    # signals may use pre-1973 history for the z window but entries only from 1973-01
    tr = walk(xs_full, W, zin, H, ex, first=i73)
    results[lab] = tr
    p = np.array([q[3] for q in tr]) if tr else np.array([])
    pv = null_p(xs_full, W, zin, H, p.mean(), ex, B=800, first=i73) if len(p) else (float('nan'),) * 3
    ci = ""
    if len(p) >= 3:
        bs = np.array([rng.choice(p, len(p)).mean() for _ in range(4000)]); ci = " boot95 [%+.0f, %+.0f]" % tuple(np.quantile(bs, [.025, .975]))
    print("%-24s %s%s | null mean %+.0f p(obs<=null) %.3f (nulls with trades %d)" % (lab, summ(tr), ci, pv[1], pv[0], pv[2]))
    if lab.startswith("MAIN") or lab == "W120 z1.5 H6":
        for q in tr:
            print("    signal %s  side %s z %+.2f  ratio at entry %.1f -> exit %.1f  pnl %+.0f bps" % (
                months[q[0]], "short Au/long Ag" if q[1] > 0 else "long Au/short Ag", q[2],
                math.exp(xs_full[q[0] + 1]), math.exp(xs_full[q[0] + 1 + [c for c in cells if c[0] == lab][0][3]]), q[3]))

print("\n=== 5. forward regression using every month (non-overlapping samples every H months), W=120, 1973- ===")
z = zscores(xs_full, 120)
for H in (3, 6, 12, 24):
    idx = [t for t in range(i73, len(xs_full) - 1 - H) if not np.isnan(z[t])]
    # overlapping all months with Newey-West; plus the non-overlapping subsample
    yv = np.array([1e4 * (xs_full[t + 1 + H] - xs_full[t + 1]) for t in idx]); zv = np.array([z[t] for t in idx])
    X = np.column_stack([np.ones(len(zv)), zv]); bt, *_ = np.linalg.lstsq(X, yv, rcond=None); r = yv - X @ bt
    L = H + 1; S = np.zeros((2, 2))
    for l in range(L + 1):
        w = 1 if l == 0 else 1 - l / (L + 1)
        G = (X[l:] * r[l:, None]).T @ (X[:len(X) - l] * r[:len(r) - l, None])
        S += w * (G if l == 0 else G + G.T)
    XtXi = np.linalg.inv(X.T @ X); V = XtXi @ S @ XtXi
    sub = idx[::H + 1]
    ys = np.array([1e4 * (xs_full[t + 1 + H] - xs_full[t + 1]) for t in sub]); zs = np.array([z[t] for t in sub])
    Xs = np.column_stack([np.ones(len(zs)), zs]); bs_, *_ = np.linalg.lstsq(Xs, ys, rcond=None); rs = ys - Xs @ bs_
    ses = math.sqrt((rs @ rs / (len(ys) - 2)) * np.linalg.inv(Xs.T @ Xs)[1, 1])
    print("H=%2d: slope %.0f bps per unit z (NW t %.2f, n=%d overlapping months) ; non-overlapping n=%d slope %.0f (t %.2f); implied gross at |z|=2: %.0f bps" % (
        H, bt[1], bt[1] / math.sqrt(V[1, 1]), len(idx), len(sub), bs_[1], bs_[1] / ses, -2 * bt[1]))

print("\n=== 6. now ===")
zn = zscores(xs_full, 120)
print("latest month %s: ratio %.1f, z(W=120) %+.2f ; mean of the past 120 months %.1f, sd of ln ratio %.3f" % (
    months[-1], math.exp(xs_full[-1]), zn[-1], math.exp(xs_full[-121:-1].mean()), xs_full[-121:-1].std(ddof=1)))
for k in (2, 3, 6, 12):
    print("   %s ratio %.1f z %+.2f" % (months[-k], math.exp(xs_full[-k]), zn[-k]))
print("share of months since 1973 with |z|>=2: %.1f%% ; z>=2 only: %.1f%%" % (100 * np.nanmean(np.abs(zn[i73:]) >= 2), 100 * np.nanmean(zn[i73:] >= 2)))
