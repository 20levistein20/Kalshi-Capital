#!/usr/bin/env python3
"""P5 research: is the reflection-principle touch probability calibrated on REAL hourly metals perp paths?
Run: python3 -I research/notes/p5-reflection-real-paths-metals-2026-12-27.py   (deterministic; reads data/ only, writes nothing)

PRE-REGISTERED DESIGN (fixed before any result was looked at; see the .md for the prose)
 series   : KXGOLDPERP KXSILVERPERP KXCOPPERPERP KXPLATINUMPERP KXPALLADIUMPERP KXALUMINUMPERP; only those whose archive
            spans >= 60 days are analysed (spans printed).
 times    : every hour end t that has a candle; S = close of the candle ending at t. Needs a full 336-hour trailing window
            (t >= first candle hour + 336), >= 100 usable non-flat hourly returns in it, and the full horizon inside the archive.
 sigma_hat: sd (ddof 1) of hourly log returns ln(c_h / c_{h-1}) over the 336 calendar hours ending at t, using only bars that
            are NOT flat (flat = high==low==open==close) and whose previous bar is exactly one hour earlier.
            Variant A (calendar): sigma_H = sigma_hat*sqrt(H).   Variant B (open-hours): sigma_H = sigma_hat*sqrt(H*f),
            f = (number of non-flat bars in the 336-hour window)/336. Both reported, neither chosen afterwards.
 horizons : H = 24, 72, 168, 336 hours.   d in {+-0.5,+-1,+-1.5,+-2}: B = S*exp(d*sigma_hat*sqrt(H)) (variant-A scale for both variants).
 model    : p = 2*(1-Phi(|ln(B/S)|/sigma_H)) = 2*(1-Phi(|d|)) (A), 2*(1-Phi(|d|/sqrt(f))) (B).
 outcome  : upper: any hourly HIGH of a candle with end in (t, t+H] >= B; lower: any LOW <= B. Missing hours (closed book) have no candle.
 samples  : (a) all t (overlapping; point estimate); (b) non-overlapping: for each phase k in 0..H-1 take t with hour_index % H == k,
            average the per-phase frequency over phases; n_eff = mean number of windows per phase.
 intervals: 95%. Two are built: (i) moving-block bootstrap of the overlapping sample by calendar block (168-hour blocks; 336-hour for
            H=336), 2000 resamples, seed 20261227, statistic = mean(y)-mean(p); (ii) Wilson interval of the non-overlapping frequency with
            n=round(n_eff), shifted by the mean p. The reported interval is the UNION of the two (conservative). Never the overlapping count.
 halves   : first/second half of each series' prediction span (split at the midpoint hour of [first t, last candle]).
 lead     : a (series,H,d,variant) cell whose interval excludes 0 in BOTH halves (same sign) AND full-sample n_eff >= 15. All else 'not told apart'.
 tried    : counted and printed at the end.
 pooled   : all series, all d, by model-p bucket 0-.1,.1-.3,.3-.5,.5-.7,.7-1 per H; bootstrap by calendar block across series (same block ids),
            Wilson on the pooled non-overlap count. Gold/silver and platinum/palladium are correlated; pooled n_eff is an UPPER bound.
 vol check: per series, H, variant: z = ln(last close <= t+H / S)/sigma_H; report RMS(z) (realised/trailing ratio), sd, mean, excess kurtosis.
"""
import math, sys, datetime
from pathlib import Path
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

SERIES = ["KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP", "KXPLATINUMPERP", "KXPALLADIUMPERP", "KXALUMINUMPERP"]
HS = [24, 72, 168, 336]
DS = [-2.0, -1.5, -1.0, -0.5, 0.5, 1.0, 1.5, 2.0]
W = 336
MIN_RET = 100
NBOOT = 2000
SEED = 20261227
BUCKETS = [(0, .1), (.1, .3), (.3, .5), (.5, .7), (.7, 1.0001)]
MIN_DAYS = 60
VARS = ["A", "B"]
Phi = lambda x: 0.5 * math.erfc(-x / math.sqrt(2))
utc = lambda ts: datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")


def wilson(p, n, z=1.96):
    if n <= 0:
        return (float("nan"), float("nan"))
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


def boot_diff(p, y, blk, rng, nboot=NBOOT):
    """block bootstrap of mean(y)-mean(p); blk = int block ids"""
    u, inv = np.unique(blk, return_inverse=True)
    nb = len(u)
    if nb < 2:
        return (float("nan"), float("nan"), nb)
    cnt = np.bincount(inv).astype(float); sy = np.bincount(inv, weights=y); sp = np.bincount(inv, weights=p)
    idx = rng.integers(0, nb, size=(nboot, nb))
    d = sy[idx].sum(1) / cnt[idx].sum(1) - sp[idx].sum(1) / cnt[idx].sum(1)
    return float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5)), nb


def nonoverlap(p, y, hh, H):
    """per-phase means, averaged. returns (n_eff, mean p, obs freq)"""
    ph = hh % H
    ns, ps, ys = [], [], []
    for k in range(H):
        m = ph == k
        if m.any():
            ns.append(m.sum()); ps.append(p[m].mean()); ys.append(y[m].mean())
    if not ns:
        return 0.0, float("nan"), float("nan")
    return float(np.mean(ns)), float(np.mean(ps)), float(np.mean(ys))


def cell_stats(p, y, hh, H, rng):
    """full stats for one set of observations. returns dict"""
    n = len(p)
    if n == 0:
        return None
    neff, pno, yno = nonoverlap(p, y, hh, H)
    blen = 336 if H == 336 else 168
    lo_b, hi_b, nb = boot_diff(p, y, hh // blen, rng)
    lo_w, hi_w = wilson(yno, max(1, int(round(neff))))
    lo_w -= pno; hi_w -= pno
    lo = np.nanmin([lo_b, lo_w]); hi = np.nanmax([hi_b, hi_w])
    return dict(n=n, neff=neff, p=float(p.mean()), y=float(y.mean()), diff=float(y.mean() - p.mean()),
                lo=float(lo), hi=float(hi), lo_b=lo_b, hi_b=hi_b, lo_w=lo_w, hi_w=hi_w, nb=nb,
                excl=bool(lo > 0 or hi < 0), sign=(1 if lo > 0 else -1 if hi < 0 else 0))


def build(tk, rows):
    h = np.array([int(round(r[0] / 3600)) for r in rows])
    H0, H1 = h[0], h[-1]
    N = H1 - H0 + 1
    o = np.full(N, np.nan); hi = o.copy(); lo = o.copy(); c = o.copy(); vol = o.copy()
    i = h - H0
    arr = np.array([r[1:6] for r in rows], dtype=float)
    o[i], hi[i], lo[i], c[i], vol[i] = arr.T
    pres = ~np.isnan(c)
    flat = pres & (hi == lo) & (lo == o) & (o == c)
    return dict(H0=H0, N=N, o=o, hi=hi, lo=lo, c=c, vol=vol, pres=pres, flat=flat)


def make_obs(s):
    """per-hour arrays: sigma_hat, f"""
    N, c, pres, flat = s["N"], s["c"], s["pres"], s["flat"]
    ret = np.full(N, np.nan)
    ok = pres[1:] & pres[:-1] & ~flat[1:]
    ret[1:][ok] = np.log(c[1:][ok] / c[:-1][ok])
    nf = (pres & ~flat).astype(float)
    cs = np.concatenate([[0], np.cumsum(nf)])
    sig = np.full(N, np.nan); f = np.full(N, np.nan); nr = np.zeros(N, int)
    for i in range(W, N):
        if not pres[i]:
            continue
        w = ret[i - W + 1:i + 1]
        w = w[~np.isnan(w)]
        nr[i] = len(w)
        if len(w) >= MIN_RET:
            sig[i] = w.std(ddof=1)
        f[i] = (cs[i + 1] - cs[i + 1 - W]) / W
    s["sig"], s["f"], s["nr"] = sig, f, nr
    s["hmax"] = np.where(pres, s["hi"], -np.inf)
    s["lmin"] = np.where(pres, s["lo"], np.inf)
    idx = np.where(pres, np.arange(N), -1)
    s["lastidx"] = np.maximum.accumulate(idx)  # forward-filled index of the last bar at or before each hour


def series_obs(s, ts_ok):
    """for each H: prediction times, sigma_hat, f, spot, forward max high / min low over (t, t+H], realised log return"""
    N = s["N"]; res = {}
    for H in HS:
        ti = ts_ok[ts_ok + H <= N - 1]
        hm = sliding_window_view(s["hmax"][1:], H)  # row i -> hours i+1..i+H  (strictly after t)
        lm = sliding_window_view(s["lmin"][1:], H)
        fmax = hm[ti].max(axis=1); fmin = lm[ti].min(axis=1)
        li = s["lastidx"][ti + H]
        zlog = np.log(s["c"][li] / s["c"][ti])
        res[H] = dict(t=ti, hh=ti + s["H0"], sig=s["sig"][ti], f=s["f"][ti], S=s["c"][ti], fmax=fmax, fmin=fmin, zlog=zlog)
    return res


def selftest():
    """pipeline check on a SIMULATED driftless Brownian path (5-minute steps, constant vol, own rng): the same code should return diff ~ 0
    up to 5-minute discretisation (touches slightly under-counted) and sigma-estimation noise."""
    out = print
    r = np.random.default_rng(7)
    n_h = 2555; steps = 12; sd_h = 0.0030
    x = np.concatenate([[0.0], np.cumsum(r.normal(0, sd_h / math.sqrt(steps), n_h * steps))])
    px = 4.0 * np.exp(x)
    base = 1790000000 // 3600 * 3600
    rows = []
    for k in range(n_h):
        seg = px[k * steps:(k + 1) * steps + 1]
        rows.append([base + (k + 1) * 3600, seg[0], seg.max(), seg.min(), seg[-1], 1.0])
    s = build("SIM", rows); make_obs(s)
    ts_ok = np.where(s["pres"] & ~np.isnan(s["sig"]))[0]
    o = series_obs(s, ts_ok)
    rr = np.random.default_rng(11)
    out("\n== PIPELINE SELF-TEST on a simulated driftless 5-minute Brownian path (sd %.4f/h, %d hours, constant vol; variant A) ==" % (sd_h, n_h))
    out("%4s %5s | %6s %6s %6s %7s %17s" % ("H", "d", "n", "neff", "p", "obs", "diff [interval]"))
    for H in (24, 72, 168):
        for dd in (-2.0, -1.0, 1.0, 2.0):
            oo = o[H]
            p = np.full(len(oo["t"]), 2 * (1 - Phi(abs(dd))))
            B = oo["S"] * np.exp(dd * oo["sig"] * math.sqrt(H))
            y = (oo["fmax"] >= B).astype(float) if dd > 0 else (oo["fmin"] <= B).astype(float)
            c = cell_stats(p, y, oo["hh"], H, rr)
            out("%4d %+5.1f | %6d %6.1f %6.3f %6.3f %+7.3f [%+6.3f,%+6.3f]%s" % (H, dd, c["n"], c["neff"], c["p"], c["y"], c["diff"], c["lo"], c["hi"], "*" if c["excl"] else " "))
    zs = np.sqrt(np.mean((o[24]["zlog"] / (o[24]["sig"] * math.sqrt(24))) ** 2))
    out("simulated RMS(z) at H=24: %.3f (should be about 1)" % zs)


def model_p(var, ad, f):
    if var == "A":
        return np.full(len(f), 2 * (1 - Phi(ad)))
    return np.array([2 * (1 - Phi(ad / math.sqrt(min(1.0, max(ff, 1e-6))))) for ff in f])


def main():
    out = print
    d = panel.perp_candles(str(ROOT / "data"))
    src = "engine.panel.perp_candles('data') (archive + cache)"
    if not d:
        import json
        d = {k: v for k, v in json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"].items()}
        src = "FALLBACK data/cache/perp_candles.json"
    out("source:", src)
    out("design: W=%d hours, min usable returns %d, H=%s, d=%s, bootstrap %d reps seed %d" % (W, MIN_RET, HS, DS, NBOOT, SEED))
    selftest()
    rng = np.random.default_rng(SEED)
    used = []
    out("\n== DATA AUDIT (per series) ==")
    S = {}
    for tk in SERIES:
        rows = d.get(tk)
        if not rows:
            out("%-16s absent" % tk); continue
        ts = [r[0] for r in rows]
        days = (ts[-1] - ts[0]) / 86400
        s = build(tk, rows)
        nbars = int(s["pres"].sum()); miss = s["N"] - nbars
        gaps = np.diff(np.array([int(round(t / 3600)) for t in ts]))
        bad = sum(1 for r in rows if not (r[3] <= min(r[1], r[4]) + 1e-12 and r[2] >= max(r[1], r[4]) - 1e-12))
        cr = np.abs(np.diff(np.log(s["c"][s["pres"]]))); zv = int((s["vol"][s["pres"]] == 0).sum())
        out("%-16s %s .. %s  %.1f days  bars %d of %d hours (%d missing, %d gaps>=3h, longest gap %dh)  flat %d (%.1f%%)  zero-vol %d  OHLC-inconsistent %d  max |1h ret| %.2f%%  first %.4f last %.4f (%.1f%%)  %s" % (
            tk, utc(ts[0]), utc(ts[-1]), days, nbars, s["N"], miss, int((gaps >= 3).sum()), int(gaps.max()) - 1,
            int(s["flat"].sum()), 100 * s["flat"].sum() / nbars, zv, bad, 100 * cr.max(), rows[0][4], rows[-1][4],
            100 * (rows[-1][4] / rows[0][4] - 1), "USED" if days >= MIN_DAYS else "EXCLUDED (<%d days)" % MIN_DAYS))
        if days >= MIN_DAYS:
            S[tk] = s; used.append(tk)
    if not used:
        out("no series with enough history"); return
    out("\nseries used: %s" % ", ".join(used))
    out("correlated underlyings (NOT independent): GOLD/SILVER, PLATINUM/PALLADIUM")

    out("\n== PREDICTION SET ==")
    OBS = {}
    for tk in used:
        s = S[tk]; make_obs(s); N = s["N"]
        ts_ok = np.where(s["pres"] & ~np.isnan(s["sig"]))[0]
        s["tmid"] = (ts_ok[0] + (N - 1)) / 2.0
        out("%-16s first t %s, last candle %s, split at %s; sigma_hat/h: median %.5f (min %.5f max %.5f); f: mean %.3f min %.3f" % (
            tk, utc((s["H0"] + ts_ok[0]) * 3600), utc((s["H0"] + N - 1) * 3600), utc((s["H0"] + s["tmid"]) * 3600),
            np.nanmedian(s["sig"]), np.nanmin(s["sig"]), np.nanmax(s["sig"]), np.nanmean(s["f"][ts_ok]), np.nanmin(s["f"][ts_ok])))
        OBS[tk] = series_obs(s, ts_ok)
        for H in HS:
            out("   H=%3d: %d prediction times (n_eff windows ~ %.1f)" % (H, len(OBS[tk][H]["t"]), len(OBS[tk][H]["t"]) / H))

    tried = dict(full=0, half=0, pooled=0)
    leads = []; allcells = []
    out("\n== PER-SERIES CELLS ==  n=overlapping obs, neff=non-overlapping windows; p=mean model prob; obs=touch freq; diff=obs-p; [95% union interval]")
    out("   H1 = first half, H2 = second half of each series' prediction span. * = interval excludes 0.")
    for var in VARS:
        out("\n---- variant %s (%s) ----" % (var, "calendar-time: sigma_H = sigma_hat*sqrt(H)" if var == "A" else "open-hours: sigma_H = sigma_hat*sqrt(H*f)"))
        out("%-15s %4s %5s | %6s %5s %6s %6s %7s %17s | H1: %5s %6s %6s %7s %17s | H2: %5s %6s %6s %7s %17s | %s" % (
            "series", "H", "d", "n", "neff", "p", "obs", "diff", "interval", "neff", "p", "obs", "diff", "interval", "neff", "p", "obs", "diff", "interval", "flag"))
        for tk in used:
            s = S[tk]
            for H in HS:
                o = OBS[tk][H]
                half1 = o["t"] < s["tmid"]
                for dd in DS:
                    p = model_p(var, abs(dd), o["f"])
                    B = o["S"] * np.exp(dd * o["sig"] * math.sqrt(H))
                    y = (o["fmax"] >= B).astype(float) if dd > 0 else (o["fmin"] <= B).astype(float)
                    full = cell_stats(p, y, o["hh"], H, rng)
                    h1 = cell_stats(p[half1], y[half1], o["hh"][half1], H, rng)
                    h2 = cell_stats(p[~half1], y[~half1], o["hh"][~half1], H, rng)
                    tried["full"] += 1; tried["half"] += 2
                    lead = bool(full and h1 and h2 and h1["excl"] and h2["excl"] and h1["sign"] == h2["sign"] and full["neff"] >= 15)
                    fl = "LEAD" if lead else ("opp-sign" if (h1 and h2 and h1["excl"] and h2["excl"] and h1["sign"] != h2["sign"]) else "")
                    if lead:
                        leads.append((var, tk, H, dd, full, h1, h2))
                    allcells.append((var, tk, H, dd, full, h1, h2))
                    f_ = lambda c: "%5.1f %6.3f %6.3f %+7.3f [%+6.3f,%+6.3f]%s" % (c["neff"], c["p"], c["y"], c["diff"], c["lo"], c["hi"], "*" if c["excl"] else " ")
                    out("%-15s %4d %+5.1f | %6d %5.1f %6.3f %6.3f %+7.3f [%+6.3f,%+6.3f]%s |     %s |     %s | %s" % (
                        tk, H, dd, full["n"], full["neff"], full["p"], full["y"], full["diff"], full["lo"], full["hi"], "*" if full["excl"] else " ",
                        f_(h1), f_(h2), fl))

    out("\n== POOLED CALIBRATION BY MODEL-p BUCKET (all used series, all 8 d; observations overlap in t, d and across correlated series: read the interval, not n) ==")
    for var in VARS:
        out("\n---- variant %s ----" % var)
        out("%4s %-9s | %7s %9s %6s %6s %7s %17s | %s" % ("H", "bucket", "n", "neff(UB)", "p", "obs", "diff", "interval", "note"))
        for H in HS:
            P, Y, HH = [], [], []
            for tk in used:
                o = OBS[tk][H]
                for dd in DS:
                    p = model_p(var, abs(dd), o["f"])
                    B = o["S"] * np.exp(dd * o["sig"] * math.sqrt(H))
                    y = (o["fmax"] >= B).astype(float) if dd > 0 else (o["fmin"] <= B).astype(float)
                    P.append(p); Y.append(y); HH.append(o["hh"])
            P = np.concatenate(P); Y = np.concatenate(Y); HH = np.concatenate(HH)
            for lo_, hi_ in BUCKETS:
                m = (P >= lo_) & (P < hi_)
                lab = "%.1f-%.1f" % (lo_, min(hi_, 1.0))
                if m.sum() == 0:
                    out("%4d %-9s | %7d  (empty)" % (H, lab, 0)); continue
                c = cell_stats(P[m], Y[m], HH[m], H, rng)
                tried["pooled"] += 1
                out("%4d %-9s | %7d %9.1f %6.3f %6.3f %+7.3f [%+6.3f,%+6.3f]%s | %s" % (
                    H, lab, c["n"], c["neff"], c["p"], c["y"], c["diff"], c["lo"], c["hi"], "*" if c["excl"] else " ",
                    "interval excludes 0" if c["excl"] else "not told apart from the model"))

    out("\n== REALISED-VS-TRAILING VOL CHECK ==  z = ln(close(t+H)/S)/sigma_H, close = last close <= t+H; RMS(z)=realised/trailing ratio (1 = forecast right); mean(z) = drift in sigma units")
    out("%-15s %4s %3s | %6s %5s | %6s %15s %6s %7s %7s" % ("series", "H", "var", "n", "neff", "RMS", "95% block-boot", "sd", "mean", "exkurt"))
    for tk in used:
        for H in HS:
            o = OBS[tk][H]
            for var in VARS:
                sh = o["sig"] * math.sqrt(H) * (1.0 if var == "A" else np.sqrt(np.minimum(1.0, np.maximum(o["f"], 1e-6))))
                z = o["zlog"] / sh
                blen = 336 if H == 336 else 168
                u, inv = np.unique(o["hh"] // blen, return_inverse=True)
                cnt = np.bincount(inv).astype(float); sz = np.bincount(inv, weights=z * z)
                idx = rng.integers(0, len(u), size=(NBOOT, len(u)))
                rms_b = np.sqrt(sz[idx].sum(1) / cnt[idx].sum(1))
                k = ((z - z.mean()) ** 4).mean() / (z.var() ** 2) - 3
                out("%-15s %4d %3s | %6d %5.1f | %6.3f [%5.3f,%5.3f] %6.3f %+7.3f %7.2f" % (
                    tk, H, var, len(z), len(z) / H, math.sqrt((z * z).mean()), np.percentile(rms_b, 2.5), np.percentile(rms_b, 97.5),
                    z.std(ddof=1), z.mean(), k))

    out("\n== SUMMARY ==")
    ntot = tried["full"] + tried["half"] + tried["pooled"]
    out("tried: %d primary per-series cells (%d series x %d H x %d d x 2 variants) + %d half-sample views of those + %d non-empty pooled bucket cells = %d interval computations" % (
        tried["full"], len(used), len(HS), len(DS), tried["half"], tried["pooled"], ntot))
    out("primary tests: %d cells + %d pooled = %d" % (tried["full"], tried["pooled"], tried["full"] + tried["pooled"]))
    out("LEADS (interval excludes 0 in both halves, same sign, full-sample n_eff >= 15): %d" % len(leads))
    for var, tk, H, dd, full, h1, h2 in leads:
        out("   LEAD var %s %s H=%d d=%+.1f: p %.3f obs %.3f diff %+.3f [%+.3f,%+.3f] neff %.1f | H1 %+.3f [%+.3f,%+.3f] | H2 %+.3f [%+.3f,%+.3f]" % (
            var, tk, H, dd, full["p"], full["y"], full["diff"], full["lo"], full["hi"], full["neff"], h1["diff"], h1["lo"], h1["hi"], h2["diff"], h2["lo"], h2["hi"]))
    nfull_excl = sum(1 for c in allcells if c[4]["excl"])
    bothc = [c for c in allcells if c[5] and c[6] and c[5]["excl"] and c[6]["excl"]]
    out("cells whose FULL-sample interval excludes 0: %d of %d; excluding 0 in both halves (any n_eff, any sign): %d; of those with n_eff>=15: %d" % (
        nfull_excl, len(allcells), len(bothc), sum(1 for c in bothc if c[4]["neff"] >= 15)))
    out("cells with full-sample n_eff >= 15: %d of %d" % (sum(1 for c in allcells if c[4]["neff"] >= 15), len(allcells)))
    out("\nsign of (obs - p) over all per-series cells, by variant and H (neg = model too high; pos = model too low):")
    out("%3s %4s | %5s %5s %5s | %9s" % ("var", "H", "neg", "pos", "zero", "mean diff"))
    for var in VARS:
        for H in HS:
            ds = [c[4]["diff"] for c in allcells if c[0] == var and c[2] == H]
            out("%3s %4d | %5d %5d %5d | %+9.4f" % (var, H, sum(1 for x in ds if x < 0), sum(1 for x in ds if x > 0), sum(1 for x in ds if x == 0), float(np.mean(ds))))
    out("\nmean diff by barrier side (all series, all H):")
    for var in VARS:
        for side, nm in ((1, "upper"), (-1, "lower")):
            ds = [c[4]["diff"] for c in allcells if c[0] == var and (c[3] > 0) == (side > 0)]
            out("  var %s %s barriers: mean diff %+.4f over %d cells" % (var, nm, float(np.mean(ds)), len(ds)))
    out("\nmean diff by |d| (all series, all H; model p under A = %s):" % ", ".join("%.3f" % (2 * (1 - Phi(a))) for a in (0.5, 1, 1.5, 2)))
    for var in VARS:
        for a in (0.5, 1.0, 1.5, 2.0):
            ds = [c[4]["diff"] for c in allcells if c[0] == var and abs(c[3]) == a]
            out("  var %s |d|=%.1f: mean diff %+.4f over %d cells" % (var, a, float(np.mean(ds)), len(ds)))
    out("\nnot told apart from the model: every cell that is not a LEAD.")

    # ---------------- POST-HOC (added after the pre-registered run above was read; NOT pre-registered, never eligible as a lead) ----------------
    out("\n== POST-HOC (not pre-registered): drift in the sample, and the two-sided average that cancels first-order drift ==")
    out("All four series fell over the span. Trend per series (log change of close, first t -> split -> last candle):")
    for tk in used:
        s = S[tk]; N = s["N"]
        i0 = int(np.where(s["pres"] & ~np.isnan(s["sig"]))[0][0]); im = int(s["lastidx"][int(s["tmid"])]); i1 = N - 1
        out("  %-15s first half %+6.1f%%   second half %+6.1f%%   (closes %.4f -> %.4f -> %.4f)" % (
            tk, 100 * (s["c"][im] / s["c"][i0] - 1), 100 * (s["c"][i1] / s["c"][im] - 1), s["c"][i0], s["c"][im], s["c"][i1]))
    out("Two-sided average: y = (upper touch + lower touch)/2 at the same t and |d|. Intervals as above (union). 'tried' for this block is counted separately.")
    out("%-15s %4s %4s | %6s %5s | A: %6s %6s %7s %17s H1 %7s H2 %7s | B: %6s %6s %7s %17s H1 %7s H2 %7s" % (
        "series", "H", "|d|", "n", "neff", "p", "obs", "diff", "interval", "diff", "diff", "p", "obs", "diff", "interval", "diff", "diff"))
    ph_tried = 0
    sym_diffs = {v: {} for v in VARS}
    for tk in used:
        s = S[tk]
        for H in HS:
            o = OBS[tk][H]; half1 = o["t"] < s["tmid"]
            for ad in (0.5, 1.0, 1.5, 2.0):
                res = {}
                for var in VARS:
                    p = model_p(var, ad, o["f"])
                    yu = (o["fmax"] >= o["S"] * np.exp(ad * o["sig"] * math.sqrt(H))).astype(float)
                    yd = (o["fmin"] <= o["S"] * np.exp(-ad * o["sig"] * math.sqrt(H))).astype(float)
                    y = 0.5 * (yu + yd)
                    res[var] = (cell_stats(p, y, o["hh"], H, rng), cell_stats(p[half1], y[half1], o["hh"][half1], H, rng),
                                cell_stats(p[~half1], y[~half1], o["hh"][~half1], H, rng))
                    ph_tried += 3
                    sym_diffs[var].setdefault(H, []).append(res[var][0]["diff"])
                a, b = res["A"], res["B"]
                st = lambda c: "*" if c["excl"] else " "
                out("%-15s %4d %4.1f | %6d %5.1f | %6.3f %6.3f %+7.3f [%+6.3f,%+6.3f]%s %+7.3f%s %+7.3f%s | %6.3f %6.3f %+7.3f [%+6.3f,%+6.3f]%s %+7.3f%s %+7.3f%s" % (
                    tk, H, ad, a[0]["n"], a[0]["neff"], a[0]["p"], a[0]["y"], a[0]["diff"], a[0]["lo"], a[0]["hi"], st(a[0]), a[1]["diff"], st(a[1]), a[2]["diff"], st(a[2]),
                    b[0]["p"], b[0]["y"], b[0]["diff"], b[0]["lo"], b[0]["hi"], st(b[0]), b[1]["diff"], st(b[1]), b[2]["diff"], st(b[2])))
    out("post-hoc interval computations: %d (full + two halves x 64 series-H-|d| combos x 2 variants)" % ph_tried)
    out("two-sided mean diff by variant and H (average of the 16 series x |d| cells):")
    for var in VARS:
        out("  var %s: %s" % (var, "  ".join("H=%d %+.4f" % (H, float(np.mean(sym_diffs[var][H]))) for H in HS)))
    grand = ph_tried + tried["full"] + tried["half"] + tried["pooled"]
    out("grand total interval computations including post-hoc: %d" % grand)


if __name__ == "__main__":
    main()
