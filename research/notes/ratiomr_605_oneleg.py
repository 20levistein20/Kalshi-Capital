"""RATIOMR-605 step 1: one-leg expression of a ratio view.  Does the ratio's stretch carry information about ONE leg's next
6/12/18 h return that pays 1.5x a ONE-leg round trip (2 fills x 12 bps + one spread), and is that information beyond what the leg's own price
stretch (a plain reversal taker) already gives?  How many independent episodes would it take to see it?

Pre-declared BEFORE looking (nothing was tuned afterwards):
  pairs        : aluminium/copper (RATIOMR-603 best), Brent/WTI (largest stationary sd / cost), platinum/palladium (SPREADMR-205/212).  Both legs of each
                 are tested as the single traded leg: 6 one-leg expressions.  NO other pair is run (the 55-pair screen is RATIOMR-603's).
  signal       : z = (x_t - mean)/sd of the trailing 240 OPEN hours of x = ln(A/B) ending at t (candle close is public at t).  |z| >= 2.0 (also 1.5 shown).
  trade        : fill one hour after the signal candle (LAG 1); hold h in {6, 12, 18} hours; entries not Fri 16:00 UTC .. Sun 23:00; all hours consecutive.
                 ratio-high (z>0) = A rich: short A / long B.  One-leg = trade only the named leg in that direction.
  placebo      : the same leg, signal = z of its OWN log price (same 240 h window), direction = fade it.  If the ratio adds nothing over the placebo the
                 "ratio" is a price-pattern reversal taker (LESSONS: removed in v1).
  costs        : 12 bps per fill (config/fund.json perps.fees.taker_bps), plus the median open-book spread of the engine's 30-min bars of the leg(s).
  significance : circular shift of the signal by whole days (28 shifts), day-cluster bootstrap CI of the first-signal-per-day trades.
Read-only on data/, numpy only.  Run from the repo root:  python3 -I research/notes/ratiomr_605_oneleg.py
"""
import json, math, os, datetime as dt
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
cfg = json.load(open(os.path.join(ROOT, "config/fund.json")))
TAKER = float(cfg["perps"]["fees"]["taker_bps"])
rng = np.random.default_rng(6050)
W, LAG, HS, THR = 240, 1, (6, 12, 18), 2.0


def hc(t):
    return {int(r[0]): float(r[4]) for r in cand[t] if r[4] is not None}


def med_spread(t):
    v = [r[3] / r[1] * 1e4 for r in bars[t] if len(r) > 4 and r[4] == 1 and r[3] is not None and r[1]]
    return float(np.median(v)), len(v)


PAIRS = [("ALUMINUM/COPPER", "KXALUMINUMPERP", "KXCOPPERPERP"),
         ("BRENT/WTI", "KXBRENTFUTURE", "KXWTIFUTURE"),
         ("PLATINUM/PALLADIUM", "KXPLATINUMPERP", "KXPALLADIUMPERP")]
print("taker bps per fill (config/fund.json): %.1f" % TAKER)
SP = {}
for _, a, b in PAIRS:
    for t in (a, b):
        SP[t] = med_spread(t)
        print("  median open-book spread %-16s %.2f bps (%d open 30-min bars)" % (t, SP[t][0], SP[t][1]))


def run_pair(name, ta, tb):
    A, B = hc(ta), hc(tb)
    ks = np.array(sorted(set(A) & set(B)))
    a = np.array([A[k] for k in ks]); b = np.array([B[k] for k in ks])
    x = np.log(a / b)
    la, lb = np.log(a), np.log(b)
    N = len(ks)
    dow = ((ks // 86400) + 3) % 7; hr = (ks % 86400) // 3600
    closed = ((dow == 4) & (hr >= 22)) | (dow == 5) | ((dow == 6) & (hr < 23))
    entry_ok = ~(((dow == 4) & (hr >= 16)) | (dow == 5) | (dow == 6))
    print("\n" + "=" * 110)
    print("%s: %d common hourly rows %s -> %s, closed-book hours %d, 1-h step sd of ratio %.1f bps, ratio now %.4f" % (
        name, N, dt.datetime.fromtimestamp(ks[0], dt.UTC).strftime("%m-%d %H:%M"), dt.datetime.fromtimestamp(ks[-1], dt.UTC).strftime("%m-%d %H:%M"),
        closed.sum(), np.diff(x)[~closed[1:] & ~closed[:-1] & (np.diff(ks) == 3600)].std() * 1e4, math.exp(x[-1])))

    def zseries(series):
        z = np.full(N, np.nan)
        for t in range(N):
            if closed[t]:
                continue
            idx = np.where(~closed[: t + 1])[0][-W:]
            if len(idx) < 120:
                continue
            w = series[idx]
            sd = w.std()
            if sd > 0:
                z[t] = (series[t] - w.mean()) / sd
        return z

    zr = zseries(x); za = zseries(la); zb = zseries(lb)
    print("signal availability: ratio z on %d hours, |z|>=2 on %d; own-price z(A) |z|>=2 on %d, z(B) on %d" % (
        np.isfinite(zr).sum(), (np.abs(zr) >= 2).sum(), (np.abs(za) >= 2).sum(), (np.abs(zb) >= 2).sum()))

    def fwd_leg(lv, t, h):
        t0 = t + LAG
        if t0 + h >= N or closed[t:t0 + h + 1].any() or ks[t0 + h] - ks[t] != 3600 * (h + LAG):
            return np.nan
        return lv[t0 + h] - lv[t0]

    def trades(zz, sign_leg, lv_list, h, thr, shift=0):
        """lv_list: list of (level series, direction multiplier on the signal) legs traded together.  Returns gross bps per entry hour and day."""
        zs = np.roll(zz, shift)
        out, days = [], []
        for t in range(N):
            if not (np.isfinite(zs[t]) and abs(zs[t]) >= thr and entry_ok[t]):
                continue
            tot = 0.0; ok = True
            for lv, mult in lv_list:
                d = fwd_leg(lv, t, h)
                if not np.isfinite(d):
                    ok = False; break
                tot += -np.sign(zs[t]) * mult * d * 1e4          # z>0 (rich) -> short that leg when mult = +1
            if ok:
                out.append(tot); days.append(int(ks[t] // 86400))
        return np.array(out), np.array(days)

    def first_per_day(v, d):
        seen, o = set(), []
        for val, day in zip(v, d):
            if day not in seen:
                seen.add(day); o.append(val)
        return np.array(o)

    def boot_ci(v, B=4000):
        if len(v) < 2:
            return (float("nan"), float("nan"))
        m = np.array([rng.choice(v, len(v)).mean() for _ in range(B)])
        return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))

    # expressions: (label, signal z, legs, wall bps)
    sa, sb = SP[ta][0], SP[tb][0]
    exprs = [
        ("%s one-leg (ratio signal)  : trade %s only" % (name, ta[2:-4 if ta.endswith('PERP') else -6]), zr, [(la, +1)], 2 * TAKER + sa),
        ("%s one-leg (ratio signal)  : trade %s only" % (name, tb[2:-4 if tb.endswith('PERP') else -6]), zr, [(lb, -1)], 2 * TAKER + sb),
        ("%s two-leg dollar-neutral (ratio signal)" % name, zr, [(la, +1), (lb, -1)], 4 * TAKER + sa + sb),
        ("PLACEBO own-price fade of %s (no ratio)" % ta[2:8], za, [(la, +1)], 2 * TAKER + sa),
        ("PLACEBO own-price fade of %s (no ratio)" % tb[2:8], zb, [(lb, +1)], 2 * TAKER + sb),
    ]
    rows = []
    for label, zz, legs, wall in exprs:
        print("\n--- %s ; wall %.1f bps, 1.5x wall %.1f bps" % (label, wall, 1.5 * wall))
        print("%-4s %-4s %6s %5s | %9s %9s %8s | %9s %9s %18s | %10s | %8s" % (
            "thr", "h", "hours", "days", "gross", "net", "sd/trd", "1st/day", "n days", "95% CI (1st/day)", "shift-p", "n for +40"))
        for thr in (THR,):
            for h in HS:
                v, d = trades(zz, None, legs, h, thr)
                if len(v) == 0:
                    print("%-4.1f %-4d %6d" % (thr, h, 0)); continue
                f = first_per_day(v, d)
                lo, hi = boot_ci(f - wall)
                null = []
                for k in range(1, 29):
                    vv, _ = trades(zz, None, legs, h, thr, shift=24 * k)
                    if len(vv):
                        null.append(vv.mean())
                p = (np.sum(np.array(null) >= v.mean()) + 1) / (len(null) + 1) if null else float("nan")
                sd = f.std(ddof=1) if len(f) > 1 else float("nan")
                # episodes needed to detect a true net mean of +40 bps with one-sided 5% / 80% power: ((1.645+0.842)*sd/40)^2
                nneed = ((1.645 + 0.842) * sd / 40.0) ** 2 if np.isfinite(sd) else float("nan")
                print("%-4.1f %-4d %6d %5d | %9.1f %9.1f %8.1f | %9.1f %9d %18s | %10.2f | %8.0f" % (
                    thr, h, len(v), len(np.unique(d)), v.mean(), v.mean() - wall, v.std(), f.mean() - wall, len(f), "[%.0f, %.0f]" % (lo, hi), p, nneed))
                rows.append((label, h, len(v), len(f), v.mean(), wall, v.mean() - wall, f.mean() - wall, sd, nneed, p))
    return rows


allrows = []
for name, ta, tb in PAIRS:
    allrows += run_pair(name, ta, tb)

print("\n" + "=" * 110)
print("SUMMARY at h = 12 (net = gross - wall, all qualifying hours; sd = per-first-signal-day trade sd; 'n for +40' = independent episodes needed to see a true +40 bps net at 5%/80%)")
for r in allrows:
    if r[1] == 12:
        print("%-62s hours %4d days %3d gross %7.1f wall %5.1f net %7.1f  1st/day net %7.1f sd %6.1f n_for_+40 %5.0f shift-p %.2f" % (
            r[0][:62], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10]))
