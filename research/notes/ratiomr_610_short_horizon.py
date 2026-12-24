"""RATIOMR-610 step 2: is there ratio reversion in the LAST 1-6 HOURS before the 22:00Z daily close, where a ladder wrapper's wall is only
5-12 bps (ratiomr_610_wall_frontier.out.txt) instead of the perp wrapper's 51 bps?  One declared signal, causal, counted in independent days.

Declared before looking (nothing is tuned on the outcome):
  * data: hourly perp candles (data/cache/perp_candles.json, label = period END, close = field 4), 30 days to 2026-12-24 00:00Z.
  * x = ln(leg A / leg B) in underlying units; primary pair gold/silver (KXGOLDPERP/KXSILVERPERP), exploratory copper/gold.
  * z_t = (x_t - mean)/sd of the trailing window of the last 240 OPEN hours ending at t (window includes t; t's close is public at t).
    Open = both legs have a non-flat close (flat = the close equals the previous close exactly: the frozen-book template).
  * entry: weekdays Mon-Thu (Fri excluded: weekend rule of P6-02/P7-02), fill at the close of hour F = 22 - h (UTC), signal candle S = F - LAG, LAG in {0, 1};
    the 1-h lag is the number a bot can get (it sees the candle at its close and fills on the next 30-min tick); h in {1,2,3,4,6}.
    Held to the 22:00Z close (the ladder wrapper holds to settlement; no exit trade).  A day counts only if every hourly candle from S to 22 is open for both legs.
    The 2026-12-24 early close (18:45Z) is not in the data yet; 11-26 and 11-27 (US holiday, early CME close) are dropped by the open-candle rule for copper pairs only.
  * thresholds |z_S| >= 1.5 and >= 2.0 (the same two as RATIOMR-604) and an all-days row (|z| >= 0, signed by z, a pure mean-reversion-sign test).
  * outcome = signed move TOWARD the trailing mean from F to 22:00 in bps: -sign(z_S) * (x_22 - x_F) * 1e4.
  * wall(h) = measured ladder-wrapper wall at that h (ratiomr_610_wall_frontier.out.txt: wall_vol and wall_lad, taken from the nearest bucket) and the perp wall 50.7 bps.
  * inference: day-cluster bootstrap CI of the mean (5,000 resamples of days), one-sided circular-shift p (shift the z series by whole days, 1..14 and -1..-14
    days, so a day's z is paired with another day's outcome), and a power line: number of independent days needed to see a true mean equal to the wall at 80%.
Read-only on data/, numpy only.   Run from the repo root:  python3 -I research/notes/ratiomr_610_short_horizon.py
"""
import datetime as dt, json, math, os, sys
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import gzip as _gz
_CP = os.path.join(ROOT, "data/cache/perp_candles.json")
if "--candles" in sys.argv:                       # frozen copy, e.g. research/notes/ratiomr_610_candles_2026-12-24.json.gz
    _CP = sys.argv[sys.argv.index("--candles") + 1]
cand = (json.load(_gz.open(_CP, "rt")) if _CP.endswith(".gz") else json.load(open(_CP)))["candles"]
rng = np.random.default_rng(6100)
W = 240
# measured walls (bps) from ratiomr_610_wall_frontier.out.txt: (wall_vol, wall_lad) by pair and hours-to-close bucket
WALL = {"gold/silver": {1: (9.7, 6.8), 2: (9.7, 6.8), 3: (9.7, 6.8), 4: (11.6, 8.7), 6: (17.5, 15.1)},
        "copper/gold": {1: (6.2, 4.6), 2: (6.2, 4.6), 3: (8.4, 5.0), 4: (11.0, 7.0), 6: (14.6, 11.1)}}
PERP_WALL = {"gold/silver": 50.7, "copper/gold": 51.6}
print("NOTE wall(h) for h=1,2 on gold/silver is the 3-4 h bucket (no frames closer to the close hold an ATM silver rung); it is a LOWER bound on the true wall there.")


def closes(t):
    return {int(r[0]): float(r[4]) for r in cand[t] if r[4] is not None}


def build(ta, tb, scale_a, scale_b):
    A, B = closes(ta), closes(tb)
    ks = np.array(sorted(set(A) & set(B)))
    a = np.array([A[k] for k in ks]) * scale_a
    b = np.array([B[k] for k in ks]) * scale_b
    # flat = exact repeat of the previous close in EITHER leg => closed book
    flat = np.zeros(len(ks), bool)
    flat[1:] = (np.diff(a) == 0) | (np.diff(b) == 0)
    flat[0] = True
    return ks, np.log(a / b), flat


def zseries(x, flat):
    n = len(x)
    z = np.full(n, np.nan)
    openidx = np.where(~flat)[0]
    pos = {i: j for j, i in enumerate(openidx)}
    for t in openidx:
        j = pos[t]
        if j < 120:
            continue
        w = x[openidx[max(0, j - W + 1): j + 1]]
        sd = w.std()
        if sd > 0:
            z[t] = (x[t] - w.mean()) / sd
    return z


def run(name, ta, tb, sa, sb):
    ks, x, flat = build(ta, tb, sa, sb)
    z = zseries(x, flat)
    idx = {int(k): i for i, k in enumerate(ks)}
    days = sorted({int(k // 86400) for k in ks})
    print("\n" + "=" * 118)
    print("%s: %d hourly rows %s -> %s, open hours %d, z defined on %d hours" % (
        name, len(ks), dt.datetime.fromtimestamp(ks[0], dt.UTC).strftime("%m-%d %H:%M"), dt.datetime.fromtimestamp(ks[-1], dt.UTC).strftime("%m-%d %H:%M"),
        int((~flat).sum()), int(np.isfinite(z).sum())))
    res = {}

    def entries(zz, thr, h, lag, shift=0):
        out = []
        for d in days:
            dow = (d + 3) % 7                      # Mon = 0
            if dow > 3:
                continue
            F = d * 86400 + (22 - h) * 3600
            S = F - lag * 3600
            E = d * 86400 + 22 * 3600
            if not all(k in idx for k in (S, F, E)):
                continue
            i0, iF, iE = idx[S], idx[F], idx[E]
            if flat[i0:iE + 1].any() or iE - i0 != (E - S) // 3600:
                continue
            ks_sh = S - shift * 86400
            if ks_sh not in idx:
                continue
            zv = zz[idx[ks_sh]]
            if not np.isfinite(zv) or abs(zv) < thr:
                continue
            out.append((d, -np.sign(zv) * (x[iE] - x[iF]) * 1e4, zv))
        return out

    print("%-4s %-3s %-4s %5s | %8s %7s %6s | %-22s %-8s | %-27s | %-23s" % ("lag", "h", "thr", "days", "mean bps", "median", "frac>0", "day-cluster 95% CI", "p_shift", "net of wall_vol / wall_lad", "net of perp wall"))
    for lag in (1, 0):
        for h in (1, 2, 3, 4, 6):
            for thr in (0.0, 1.5, 2.0):
                e = entries(z, thr, h, lag)
                if len(e) < 3:
                    print("%-4d %-3d %-4.1f %5d | too few days" % (lag, h, thr, len(e)))
                    continue
                v = np.array([r[1] for r in e]); dd = np.array([r[0] for r in e])
                bs = np.array([v[rng.integers(0, len(v), len(v))].mean() for _ in range(5000)])
                null = []
                for k in list(range(1, 15)) + list(range(-14, 0)):
                    ee = entries(z, thr, h, lag, shift=k)
                    if len(ee) >= 3:
                        null.append(np.mean([r[1] for r in ee]))
                null = np.array(null)
                p = (np.sum(null >= v.mean()) + 1) / (len(null) + 1) if len(null) else float("nan")
                wv, wl = WALL[name][h]
                res[(lag, h, thr)] = (len(v), v.mean(), v.std(ddof=1), p, bs)
                print("%-4d %-3d %-4.1f %5d | %8.1f %7.1f %6.2f | [%7.1f, %7.1f]       %-8.2f | %+7.1f / %+7.1f           | %+7.1f" % (
                    lag, h, thr, len(v), v.mean(), np.median(v), (v > 0).mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5), p, v.mean() - wv, v.mean() - wl, v.mean() - PERP_WALL[name]))
    # power line for the primary cell (lag 1, h = 3, thr 1.5): days needed to see a true mean equal to 1.5 x wall at one-sided 5% / 80%
    print("\npower (one-sided 5%%, 80%%): independent days needed to detect a true net of +X bps given the per-entry sd of the markout")
    for key in ((1, 3, 1.5), (1, 6, 1.5), (1, 3, 0.0)):
        if key in res:
            n, m, sd, p, bs = res[key]
            for X in (3.0, 5.0, 10.0):
                need = (1.645 + 0.842) ** 2 * sd ** 2 / X ** 2
                print("   cell lag %d h %d thr %.1f: sd per entry %.1f bps -> +%.0f bps needs %.0f days (%.1f months of weekdays, 4 usable days/week)" % (key[0], key[1], key[2], sd, X, need, need / 4.0 / 4.33))
    return res


r1 = run("gold/silver", "KXGOLDPERP", "KXSILVERPERP", 1e3, 10)
r2 = run("copper/gold", "KXCOPPERPERP", "KXGOLDPERP", 1.0, 1e3)
