#!/usr/bin/env python3
"""OVERREACT-824: is there a persistent offset between the gold perp price at 22:00Z and the value the settled
KXGOLDD ladder implies?  Interval-censored maximum likelihood on a 16-day backfill (research, read-only).

Run:  python3 -I research/notes/overreact-824-gold-settle-offset-2026-12-22.py   (numpy + scipy, ~3 s, no network,
writes nothing, fully deterministic: the Monte Carlo uses a fixed seed).  Output saved next to it as .out.txt.

Inputs
  * BRACKETS below: results of the public Kalshi connector `get_market` (field `result`, status finalized) for the
    two rungs either side of the settlement, read by the author on 2026-12-22 11:21-11:28Z.  YES at strike K means
    settlement S* > K (strict); NO means S* <= K.  So S* is in (L, U], L = highest YES strike, U = lowest NO strike
    of that day's ladder (a $10 grid).  The connector returns no settlement value.  The strike-grid phase changes
    daily (last digit 5,3,3.. see table) so each day's cell sits at a different place relative to the price.
  * data/cache/perp_candles.json   hourly perp candles [ts_end, o, h, l, c, vol]; price/cs with cs = 0.001 for gold.
    The candle labelled 22:00Z closes at 22:00:00Z (end-labelled; tested in gold_vol_calibration.py section 1.0).
    This is the perp's LAST TRADE price, not its `ref` (index) and not Kalshi's Pyth 1-minute close.
  * data/meta/perp_bars.json       30-min bars [ts, mid, ref, spread, open] since 12-19 23:30Z: used only to size
    the perp premium (mid - ref) so a candle-based offset can be translated to a ref-based one.
  * data/meta/settled.json         cross-check of the rungs it already holds.

Model: S*_i = C_i + delta + eps_i, eps ~ N(0, sigma^2); each day contributes P(L_i < S*_i <= U_i).  delta is the
settlement-minus-perp-candle-close offset; sigma lumps feed noise, perp-vs-Pyth tracking and the candle's
distance from the 1-minute close.  Nothing here uses any outcome that postdates the instant it is compared with.
"""
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.stats import norm, chi2

ROOT = Path(__file__).resolve().parents[2]
CS = 0.001
UTC = timezone.utc

# (day, event ticker, L = highest YES strike, U = lowest NO strike, how read)
# all 16 read through connector get_market, fetched_at 2026-12-22T11:21Z..11:28Z (12-16/12-17/12-21 re-read 11:28Z)
BRACKETS = [
    ("2026-11-23", "KXGOLDD-26NOV2317", 3633, 3643),
    ("2026-11-24", "KXGOLDD-26NOV2417", 3555, 3565),
    ("2026-11-25", "KXGOLDD-26NOV2517", 3583, 3593),
    ("2026-11-30", "KXGOLDD-26NOV3017", 3625, 3635),
    ("2026-12-01", "KXGOLDD-26DEC0117", 3606, 3616),
    ("2026-12-02", "KXGOLDD-26DEC0217", 3651, 3661),
    ("2026-12-03", "KXGOLDD-26DEC0317", 3724, 3734),
    ("2026-12-07", "KXGOLDD-26DEC0717", 3779, 3789),
    ("2026-12-08", "KXGOLDD-26DEC0817", 3756, 3766),
    ("2026-12-09", "KXGOLDD-26DEC0917", 3832, 3842),
    ("2026-12-10", "KXGOLDD-26DEC1017", 3680, 3690),
    ("2026-12-14", "KXGOLDD-26DEC1417", 3661, 3671),
    ("2026-12-15", "KXGOLDD-26DEC1517", 3703, 3713),
    ("2026-12-16", "KXGOLDD-26DEC1617", 3654, 3664),
    ("2026-12-17", "KXGOLDD-26DEC1717", 3692, 3702),
    ("2026-12-21", "KXGOLDD-26DEC2117", 3618, 3628),
]
# Not in the table (and why): 11-26 (Thanksgiving; no rung found at any of the 10 strike endings near the price),
# Fridays 11-27, 12-04, 12-11, 12-18 (weekly series, $20 grid, x.99 strikes; 12-18W bracket (3654.99, 3674.99] is
# in gold-settlement-basis note, not re-read here), Sat/Sun (no close), 12-22 (not yet settled at run time of the
# notes: the close is 22:00Z 2026-12-22).
ONE_SIDED_NOTE = "none: every day has a YES rung and a NO rung (two-sided)"

W = 10.0


def load_candles():
    c = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"]["KXGOLDPERP"]
    return {int(r[0]): r for r in c}


def close_at_22z(candles, day):
    y, m, d = map(int, day.split("-"))
    ts = int(datetime(y, m, d, 22, 0, tzinfo=UTC).timestamp())
    r = candles.get(ts)
    assert r is not None, "missing 22:00Z candle for " + day
    return r[4] / CS, r[1] / CS, ts


def nll(params, C, L, U):
    delta, logs = params
    s = math.exp(logs)
    p = norm.cdf((U - C - delta) / s) - norm.cdf((L - C - delta) / s)
    return -np.sum(np.log(np.clip(p, 1e-300, None)))


def fit(C, L, U, fix_delta=None):
    best = None
    for d0 in (-2.0, 0.0, 2.0):
        for s0 in (0.3, 1.0, 2.0):
            if fix_delta is None:
                r = minimize(nll, [d0, math.log(s0 * 2)], args=(C, L, U), method="Nelder-Mead",
                             options={"xatol": 1e-7, "fatol": 1e-10, "maxiter": 4000})
                if best is None or r.fun < best[0]:
                    best = (r.fun, r.x[0], math.exp(r.x[1]))
            else:
                r = minimize(lambda x: nll([fix_delta, x[0]], C, L, U), [math.log(s0 * 2)], method="Nelder-Mead",
                             options={"xatol": 1e-7, "fatol": 1e-10, "maxiter": 4000})
                if best is None or r.fun < best[0]:
                    best = (r.fun, fix_delta, math.exp(r.x[0]))
    return best


def profile_delta(C, L, U, grid):
    out = []
    for d in grid:
        f = fit(C, L, U, fix_delta=d)
        out.append((d, f[0], f[2]))
    return out


def main():
    candles = load_candles()
    settled = json.load(open(ROOT / "data/meta/settled.json"))
    print("## OVERREACT-824 gold settlement offset (script output; every number below is printed here)\n")
    print("### 0. Inputs")
    rows = []
    for day, ev, L, U in BRACKETS:
        C, O, ts = close_at_22z(candles, day)
        rows.append((day, ev, L, U, C, O))
    n = len(rows)
    print("brackets: %d daily KXGOLDD closes, 2026-11-23 .. 2026-12-21, all two-sided (%s)" % (n, ONE_SIDED_NOTE))
    led = [(k, v) for k, v in settled.items() if k.startswith("K:KXGOLDD")]
    print("ledger cross-check (data/meta/settled.json KXGOLDD ids): %s" % sorted(led))
    for k, v in led:
        K = float(k.split("-T")[1])
        day_row = [r for r in rows if r[1] in k]
        assert day_row, k
        _, _, L, U, _, _ = day_row[0]
        yes = v[0] == 1.0
        assert (yes and K <= L) or ((not yes) and K >= U), ("ledger disagrees with table", k, v)
    print("  every ledger KXGOLDD result is consistent with the table (assertion passed)")

    print("\n### 1. Per day: bracket (L, U], perp 22:00Z candle close C, and where C sits")
    print("%-10s %-18s %6s %6s %9s %7s %7s %5s  %s" % ("day", "event", "L", "U", "C", "C-L", "U-C", "u", "C in (L,U]?"))
    inside = 0
    us = []
    for day, ev, L, U, C, O in rows:
        u = (C - L) / W
        ok = L < C <= U
        inside += ok
        us.append(u)
        print("%-10s %-18s %6d %6d %9.1f %7.1f %7.1f %5.2f  %s" % (day, ev, L, U, C, C - L, U - C, u, "yes" if ok else "NO"))
    print("C inside the settled bracket on %d of %d days; mean position u = (C-L)/10 = %.3f (0.5 = centred), median %.3f"
          % (inside, n, float(np.mean(us)), float(np.median(us))))
    print("  If |S*-C| were large against the $10 cell the count would be about n*(1-E|S*-C|/10); the realised share is %.0f%%"
          % (100.0 * inside / n))

    C = np.array([r[4] for r in rows])
    L = np.array([float(r[2]) for r in rows])
    U = np.array([float(r[3]) for r in rows])

    print("\n### 2. Is a constant offset feasible? (noise-free: delta_i in (L_i - C_i, U_i - C_i])")
    lo = float(np.max(L - C))
    hi = float(np.min(U - C))
    print("intersection over %d days: (%.2f, %.2f]  -> %s" % (n, lo, hi, "non-empty" if lo < hi else "EMPTY (a noise-free constant offset is excluded)"))
    print("  binding days: lower bound from %s (L-C = %.2f), upper bound from %s (U-C = %.2f)" % (
        rows[int(np.argmax(L - C))][0], lo, rows[int(np.argmin(U - C))][0], hi))

    print("\n### 3. Interval-censored likelihood for delta (settle minus perp candle close), sigma FIXED at a priori values")
    print("(a free-sigma MLE is degenerate here: the noise-free intersection above is non-empty, so the likelihood keeps rising"
          " as sigma -> 0; it is printed once for the record and not used)")
    nl, d_free, s_free = fit(C, L, U)
    print("free-sigma MLE (degenerate, not used): delta %+.3f sigma %.3f" % (d_free, s_free))
    # premium (mid - ref) from the 30-min bars
    bars = json.load(open(ROOT / "data/meta/perp_bars.json"))["KXGOLDPERP"]
    T_CUT = int(datetime(2026, 12, 22, 11, 0, tzinfo=UTC).timestamp())  # fixed so a later data sync does not move the premium
    bars = [b for b in bars if b[0] <= T_CUT]
    prem = np.array([(b[1] - b[2]) / CS for b in bars if b[4] == 1])
    pm = float(np.median(prem))
    t22 = int(datetime(2026, 12, 21, 22, 0, tzinfo=UTC).timestamp())
    b22 = [b for b in bars if int(b[0]) in (t22 - 1800, t22, t22 + 1800)]
    p22 = [(b[1] - b[2]) / CS for b in b22 if int(b[0]) == t22]
    print("perp premium (bar mid - bar ref, open bars, 12-19 23:30Z to 12-22 11:00Z): n=%d median %.2f mean %.2f p10 %.2f p90 %.2f dollars"
          % (len(prem), pm, prem.mean(), np.percentile(prem, 10), np.percentile(prem, 90)))
    print("  bars around 12-21 22:00Z: " + "; ".join("%s mid-ref %.2f" % (datetime.fromtimestamp(b[0], UTC).strftime("%H:%M"), (b[1] - b[2]) / CS) for b in b22)
          + "   (tape row 22:00:00: last 3620.70 ref 3618.80 = +1.90, from the gold-settlement-basis note)")
    dgrid = np.round(np.arange(-8.0, 8.0001, 0.05), 2)

    def ll_fixed(sig):
        z_hi = (U[None, :] - C[None, :] - dgrid[:, None]) / sig
        z_lo = (L[None, :] - C[None, :] - dgrid[:, None]) / sig
        p = norm.cdf(z_hi) - norm.cdf(z_lo)
        return np.log(np.clip(p, 1e-300, None)).sum(axis=1)

    print("%6s %9s %22s %22s | LR p vs: %8s %10s %10s" % ("sigma", "delta_hat", "95% CI (profile)", "68% CI", "d=0", "d=-0.90", "d=-1.35"))
    summary = {}
    for sig in (0.5, 1.0, 1.5, 2.5):
        ll = ll_fixed(sig)
        i = int(np.argmax(ll))
        keep95 = dgrid[2 * (ll[i] - ll) <= chi2.ppf(0.95, 1)]
        keep68 = dgrid[2 * (ll[i] - ll) <= chi2.ppf(0.68, 1)]
        def pval(d0):
            j = int(np.argmin(np.abs(dgrid - d0)))
            lr = max(2 * (ll[i] - ll[j]), 0.0)
            return 1 - chi2.cdf(lr, 1)
        summary[sig] = (dgrid[i], keep95.min(), keep95.max())
        print("%6.1f %+9.2f  (%+6.2f, %+6.2f]        (%+6.2f, %+6.2f]      | %8.3f %10.3f %10.3f" % (
            sig, dgrid[i], keep95.min(), keep95.max(), keep68.min(), keep68.max(), pval(0.0), pval(-0.90), pval(-1.35)))
    print("  H_last: settle = the perp's last trade at 22:00 (delta = 0).  H_ref: settle = index `ref` and the candle close sits one")
    print("  premium above it (delta = -premium; -0.90 is the 22:00 bar on 12-21, -1.35 the all-hours median).")
    print("In ref terms, delta_ref = settle - ref = delta + (C - ref); with C - ref taken as the median premium %.2f (assumption, one"
          " number for 16 days): at sigma 1.0, delta_ref 95%% CI (%+.2f, %+.2f], point %+.2f" % (
              pm, summary[1.0][1] + pm, summary[1.0][2] + pm, summary[1.0][0] + pm))

    print("\n### 4. Robustness")
    for name, sl in (("first 8 days (11-23..12-03)", slice(0, 8)), ("last 8 days (12-07..12-21)", slice(8, 16))):
        print("%s: noise-free intersection (%.2f, %.2f]" % (name, float(np.max(L[sl] - C[sl])), float(np.min(U[sl] - C[sl]))))
    for i in range(n):
        m = np.ones(n, bool)
        m[i] = False
        lo_i, hi_i = float(np.max(L[m] - C[m])), float(np.min(U[m] - C[m]))
        if i in (1, 6):
            print("drop %s: intersection (%.2f, %.2f]" % (rows[i][0], lo_i, hi_i))
    Co = np.array([r[5] for r in rows])
    f = fit(Co, L, U)
    print("placebo/resolution check, candle OPEN (the perp price one hour before the settle) as the centre: delta %+.2f sigma %.2f"
          " (free-sigma MLE, non-degenerate; the instrument sees an hour-old price as ~$%.0f of noise)" % (f[1], f[2], f[2]))
    nin_o = int(np.sum((L < Co) & (Co <= U)))
    print("  the open lies inside the settled bracket on %d of %d days (the close: %d of %d)" % (nin_o, n, inside, n))
    below = int(np.sum(C - L < W / 2))
    from scipy.stats import binomtest
    print("position test: C is in the lower half of its cell on %d of %d days; two-sided binomial p (0.5) = %.3f" % (
        below, n, binomtest(below, n, 0.5).pvalue))
    print("NOTE: all 16 days lie in one month and one volatile regime (gold 3833 -> 3620); days are the clusters, n = 16.")
    print("NOTE: the candle close is the perp's last trade in 21:00-22:00Z, not its `ref`, and not Pyth; the table cannot say how"
          " `ref` itself sat against the settle on 11-23..12-19 (the tape keeps 24 h only).")

    print("\n### 5. Power (seeded Monte Carlo, vectorised grid likelihood, sigma = 1.0 truth and fit)")
    rng = np.random.default_rng(824)
    sig = 1.0
    gs = np.round(np.arange(-8, 8.0001, 0.05), 2)

    def sim(delta_true, nd, reps):
        est = np.empty(reps)
        idx = np.arange(nd) % n
        Cs = C[idx]
        phase = L[idx] % W
        for r in range(reps):
            S = Cs + delta_true + sig * rng.standard_normal(nd)
            Lc = np.floor((S - phase) / W) * W + phase
            Uc = Lc + W
            z = norm.cdf((Uc[None, :] - Cs[None, :] - gs[:, None]) / sig) - norm.cdf((Lc[None, :] - Cs[None, :] - gs[:, None]) / sig)
            est[r] = gs[int(np.argmax(np.log(np.clip(z, 1e-300, None)).sum(axis=1)))]
        return est
    res = {}
    for nd in (16, 28):
        for dt in (0.0, -pm):
            e = sim(dt, nd, 1500)
            res[(nd, dt)] = e
            print("n=%2d days, true delta %+.2f: estimate mean %+.2f, sd %.2f (= standard error); P(|est - truth| < 1) = %.2f"
                  % (nd, dt, e.mean(), e.std(), float(np.mean(np.abs(e - dt) < 1.0))))
    for nd in (16, 28):
        se = float(np.mean([res[(nd, 0.0)].std(), res[(nd, -pm)].std()]))
        print("separation of delta=0 from delta=-premium (%.2f) = %.1f standard errors at n=%d (sigma 1.0)" % (pm, pm / se, nd))
    # forward-only power: 12 new days with the tape ref as the centre (extra timing noise: sigma 1.5)
    sig = 1.5
    e1 = sim(1.0, 12, 1500)
    e0 = sim(0.0, 12, 1500)
    print("forward n=12 days, centre = tape ref, sigma 1.5: se of the estimate %.2f (truth +1.0) / %.2f (truth 0);"
          " P(estimate > +0.75 | truth +1.0) = %.2f; P(estimate > +0.75 | truth 0) = %.2f"
          % (e1.std(), e0.std(), float(np.mean(e1 > 0.75)), float(np.mean(e0 > 0.75))))
    sig = 1.0

    print("\n### 6. Cents: what a dollar of level error is worth on the gold ladder, and the fee wall")
    ts = sorted(candles)
    px = [candles[t][4] / CS for t in ts]
    rets = []
    for a, b in zip(px[:-1], px[1:]):
        r = math.log(b / a)
        if r != 0.0:
            rets.append(r)
    rets = np.array(rets[-24 * 14:])
    vol = float(np.std(rets) * math.sqrt(8760.0))
    S0 = float(C[-1])
    print("hourly-close realised vol, last 336 non-zero returns: %.3f annualised (trading-clock); level %.0f" % (vol, S0))
    for h in (2.0, 1.0, 0.5, 0.25):
        sd = S0 * vol * math.sqrt(h / 8760.0)
        c_per_dollar = 100.0 * norm.pdf(0) / sd
        print("  ATM digital, %.2f h to close: sd $%.2f, slope %.1f c per $1 of level; delta=%.2f -> %.1f c; sigma=%.2f -> %.1f c"
              % (h, sd, c_per_dollar, pm, c_per_dollar * pm, 1.0, c_per_dollar * 1.0))
    print("fees, 1 contract at P in (0.2,0.5,0.8), taker 0.07*P*(1-P) per contract before ceil: %s cents; ceil on 100 lots:"
          % ", ".join("%.2f" % (7 * p * (1 - p)) for p in (0.2, 0.5, 0.8)))
    for p in (0.2, 0.5, 0.8):
        print("   P=%.1f, C=100: taker $%.2f = %.2fc per contract; maker $0.00 (KXGOLDD fee_type quadratic, multiplier 1, no maker fee: research/notes/p8-maker-fee-series-2026-12-22.out.txt)"
              % (p, math.ceil(0.07 * 100 * p * (1 - p) * 100 - 1e-9) / 100.0, math.ceil(0.07 * 100 * p * (1 - p) * 100 - 1e-9) / 100.0))
    print("perp: 12 bps per fill taker in the paper broker; at 3620 that is $%.2f per ounce per side, $%.2f round trip" % (3620 * 0.0012, 3620 * 0.0024))


if __name__ == "__main__":
    sys.exit(main())
