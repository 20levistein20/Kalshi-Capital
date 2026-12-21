#!/usr/bin/env python3
"""P4 pass-through calibration: lag, rockets-and-feathers speeds, margin, OOS forecast error.

Inputs (EIA public series, transcribed from the pages named in the note; see DATA dir):
  retail weekly (Monday), wholesale daily NYH spot (Mon..Fri rows).
Model form (live bot): A[s] = A[s-1] + k * (W[s-L] + m - A[s-1]),  k = k_up if target > A else k_down,
daily steps, W forward-filled on calendar days, no value used after the forecast origin.

Usage: python3 cal.py gas|diesel
"""
import sys, math, json, datetime as dt
import numpy as np
from scipy.optimize import minimize

import os
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data") + "/"
PRODUCT = sys.argv[1] if len(sys.argv) > 1 else "gas"
SEED = 20261221
rng = np.random.default_rng(SEED)

D0 = dt.date(2019, 1, 7)
def di(d): return (d - D0).days
def dd(i): return D0 + dt.timedelta(days=int(i))

# ---------------------------------------------------------------- load
def load_daily(fn):
    out = {}
    for ln in open(DATA + fn):
        ln = ln.strip()
        if not ln: continue
        a, b = ln.split(":")
        mon = dt.date.fromisoformat(a)
        vals = b.split()
        assert len(vals) == 5, ln
        for j, v in enumerate(vals):
            if v != "-":
                out[mon + dt.timedelta(days=j)] = float(v)
    return out

def load_weekly(fn):
    out = {}
    for ln in open(DATA + fn):
        a, b = ln.split()
        out[dt.date.fromisoformat(a)] = float(b)
    return out

if PRODUCT == "gas":
    wd = load_daily("nyh_gas_spot_daily.txt"); rt = load_weekly("retail_gas_weekly.txt"); chk = load_weekly("chk_gas_weekly.txt")
else:
    wd = load_daily("nyh_ulsd_spot_daily.txt"); rt = load_weekly("retail_diesel_weekly.txt"); chk = load_weekly("chk_ulsd_weekly.txt")

last_w = max(wd)
N = di(last_w) + 1
W = np.full(N, np.nan)                       # calendar-day forward-filled wholesale
cur = np.nan
for i in range(N):
    d = dd(i)
    if d in wd: cur = wd[d]
    W[i] = cur
Wraw_days = sorted(wd)

# retail on calendar days index (Mondays only)
R = np.full(N + 30, np.nan)
for d, v in rt.items():
    if di(d) < len(R): R[di(d)] = v
mondays = [i for i in range(28, N, 7) if not np.isnan(R[i])]

# ---------------------------------------------------------------- integrity check
def integrity():
    # EIA weekly spot (week ending Friday) = mean of that week's daily prints
    diffs = []
    for d, v in sorted(chk.items()):
        mon = d - dt.timedelta(days=4)
        xs = [wd[mon + dt.timedelta(days=j)] for j in range(5) if (mon + dt.timedelta(days=j)) in wd]
        if xs: diffs.append((d, v, float(np.mean(xs)), len(xs)))
    ad = np.array([abs(a - b) for _, a, b, _ in diffs])
    bad = [(str(d), a, round(b, 4), n) for d, a, b, n in diffs if abs(a - b) > 0.0016]
    return dict(n=len(diffs), mean_abs=float(ad.mean()), max_abs=float(ad.max()), n_gt_0p0016=len(bad), bad=bad[:12])

# ---------------------------------------------------------------- model
H = 14
CAP = True
def simulate(t0s, L, ku, kd, m, A0=None, form="lag", tau=6.0, hmax=H):
    """Return array [n_origins, hmax+1] of model retail path; path[:,0]=A0. Uses W up to t0-1 only."""
    t0s = np.asarray(t0s)
    A = (R[t0s] if A0 is None else A0).astype(float).copy()
    out = np.empty((len(t0s), hmax + 1)); out[:, 0] = A
    last = W[t0s - 1]
    for d in range(1, hmax + 1):
        s = t0s + d
        if form == "lag":
            idx = np.minimum(s - L, t0s - 1) if CAP else np.minimum(s - L, N - 1)
            wl = W[idx]
        else:  # ema form: EMA_tau of W through min(s, t0-1)
            wl = EMA_at(np.minimum(s, t0s - 1), tau)
        tgt = wl + m
        k = np.where(tgt > A, ku, kd)
        A = A + k * (tgt - A)
        out[:, d] = A
    return out

_ema_cache = {}
def EMA_at(idx, tau):
    key = round(tau, 4)
    if key not in _ema_cache:
        a = 1 - math.exp(-1.0 / tau)
        e = np.empty(N); e[0] = W[0]
        for i in range(1, N): e[i] = e[i - 1] + a * (W[i] - e[i - 1])
        _ema_cache[key] = e
    return _ema_cache[key][idx]

def target_at(t0s, h):
    """Retail on day t0+h, linear interpolation between Mondays (exact for h=7,14). NaN if a flank is missing."""
    t0s = np.asarray(t0s); out = np.full(len(t0s), np.nan)
    for j, t in enumerate(t0s):
        w = h // 7; r = h % 7
        a = R[t + 7 * w] if t + 7 * w < len(R) else np.nan
        if r == 0: out[j] = a
        else:
            b = R[t + 7 * (w + 1)] if t + 7 * (w + 1) < len(R) else np.nan
            out[j] = a + (b - a) * r / 7.0
    return out

def margin_obs(L, form="lag", tau=6.0):
    """m_j = R[t_j] - lagged wholesale known at t_j (W[t_j - max(L,1)]) for every Monday with data."""
    ts = np.array(mondays)
    if form == "lag": wl = W[ts - max(L, 1)]
    else: wl = EMA_at(ts - 1, tau)
    return ts, R[ts] - wl

def adaptive_margin(t0s, L, nwk=8, form="lag", tau=6.0):
    ts, mo = margin_obs(L, form, tau)
    pos = {t: i for i, t in enumerate(ts)}
    out = []
    for t in t0s:
        i = pos[t]; xs = mo[max(0, i - nwk + 1): i + 1]
        out.append(float(np.median(xs)))
    return np.array(out)

# split
SPLIT = dt.date(2023, 12, 31)           # pre-declared: fit targets <= this date
TEST_START = di(dt.date(2024, 1, 1))
valid_origin = [t for t in mondays if t >= 1 and t + 7 < len(R) and not np.isnan(R[t + 7]) and t + 7 < N + 7]
fit_origins = np.array([t for t in valid_origin if t + 7 <= di(SPLIT)])
test_origins = np.array([t for t in valid_origin if t >= TEST_START])

def sse_params(theta, L, origins, form="lag", tau=6.0):
    ku, kd, m = theta
    if not (0.001 < ku < 0.95 and 0.001 < kd < 0.95): return 1e9
    p = simulate(origins, L, ku, kd, m, hmax=7, form=form, tau=tau)
    e = p[:, 7] - R[origins + 7]
    return float(np.sum(e * e))

def fit(origins, Ls=range(0, 22), form="lag", taus=(6.0,), starts=None):
    best = None; table = []
    for tau in (taus if form == "ema" else (6.0,)):
        for L in (Ls if form == "lag" else [0]):
            bl = None
            m0 = float(np.median(R[origins] - W[origins - max(L, 1)])) if form == "lag" else float(np.median(R[origins] - EMA_at(origins - 1, tau)))
            for ku0, kd0 in ((0.10, 0.05), (0.2, 0.1), (0.05, 0.05)):
                r = minimize(sse_params, [ku0, kd0, m0], args=(L, origins, form, tau), method="Nelder-Mead",
                             options=dict(xatol=1e-5, fatol=1e-9, maxiter=800))
                if bl is None or r.fun < bl.fun: bl = r
            table.append((L if form == "lag" else tau, bl.fun, *bl.x))
            if best is None or bl.fun < best[0]:
                best = (bl.fun, L if form == "lag" else 0, tau, bl.x)
    return best, table

def rmse(e): e = e[~np.isnan(e)]; return float(np.sqrt(np.mean(e * e))) if len(e) else float("nan")

def nw_t(d, lag=2):
    d = np.asarray(d); d = d[~np.isnan(d)]; n = len(d); mu = d.mean(); u = d - mu
    s = np.sum(u * u) / n
    for l in range(1, lag + 1):
        s += 2 * (1 - l / (lag + 1)) * np.sum(u[l:] * u[:-l]) / n
    return float(mu / math.sqrt(max(s, 1e-18) / n))

def block_boot_ratio(e_m, e_b, block=6, reps=2000):
    ok = ~(np.isnan(e_m) | np.isnan(e_b)); e_m = e_m[ok]; e_b = e_b[ok]; n = len(e_m)
    out = []
    for _ in range(reps):
        idx = []
        while len(idx) < n:
            s = rng.integers(0, n); idx.extend(range(s, min(n, s + block)))
        idx = np.array(idx[:n])
        out.append(math.sqrt(np.mean(e_m[idx] ** 2) / np.mean(e_b[idx] ** 2)))
    return np.percentile(out, [5, 50, 95]).tolist()

HZ = (1, 3, 7, 10, 14)

def evaluate(origins, forecasters):
    """forecasters: name -> function(origins)->array[n,H+1] of forecast paths. Returns metrics."""
    res = {}
    for name, f in forecasters.items():
        P = f(origins); res[name] = {}
        for h in HZ:
            tg = target_at(origins, h)
            res[name][h] = (P[:, h] - tg, tg)
    return res

def main():
    out = {"product": PRODUCT}
    out["integrity"] = integrity()
    out["n_retail_obs"] = len(mondays); out["n_fit_origins"] = int(len(fit_origins)); out["n_test_origins"] = int(len(test_origins))
    out["fit_range"] = [str(dd(fit_origins[0])), str(dd(fit_origins[-1] + 7))]
    out["test_range"] = [str(dd(test_origins[0])), str(dd(test_origins[-1] + 7))]

    # (1) cross-correlation lag scan: weekly retail change vs wholesale 7-day change ending t+7-L (fit window)
    cc = []
    for L in range(0, 29):
        x = []; y = []
        for t in fit_origins:
            a = t + 7 - L
            if a - 7 < 0 or a - 1 >= t + 7: continue
            ia = min(a, t - 1 + 7)       # descriptive only (uses data through t+7-L)
            x.append(W[ia] - W[ia - 7]); y.append(R[t + 7] - R[t])
        cc.append((L, float(np.corrcoef(x, y)[0, 1])))
    out["xcorr_fit"] = cc

    # (2) joint fit on fit window: lag form
    (best, table) = fit(fit_origins)
    sse, L, _tau, th = best
    out["fit_lag"] = dict(L=int(L), ku=float(th[0]), kd=float(th[1]), m=float(th[2]), rmse7=math.sqrt(sse / len(fit_origins)),
                          n=int(len(fit_origins)))
    out["lag_profile"] = [(int(a), math.sqrt(b / len(fit_origins)), float(c), float(d), float(e)) for a, b, c, d, e in table]
    # RW baseline in-sample rmse7
    out["fit_rw_rmse7"] = rmse(R[fit_origins] - R[fit_origins + 7])

    if PRODUCT == "diesel":
        (bst, tbl) = fit(fit_origins, form="ema", taus=(1.0, 2.0, 3.0, 4.0, 6.0, 8.0, 10.0, 14.0))
        out["fit_ema"] = dict(tau=float(bst[2]), ku=float(bst[3][0]), kd=float(bst[3][1]), m=float(bst[3][2]), rmse7=math.sqrt(bst[0] / len(fit_origins)))
        out["ema_profile"] = [(float(a), math.sqrt(b / len(fit_origins)), float(c), float(d), float(e)) for a, b, c, d, e in tbl]

    global CAP
    CAP = False
    (bu, tu) = fit(fit_origins)
    out["fit_uncapped"] = dict(L=int(bu[1]), ku=float(bu[3][0]), kd=float(bu[3][1]), m=float(bu[3][2]), rmse7=math.sqrt(bu[0] / len(fit_origins)))
    out["lag_profile_uncapped"] = [(int(a), math.sqrt(b / len(fit_origins)), float(c), float(d), float(e)) for a, b, c, d, e in tu]
    (bu2, tu2) = fit(np.array(valid_origin))
    out["fit_uncapped_full"] = dict(L=int(bu2[1]), ku=float(bu2[3][0]), kd=float(bu2[3][1]), m=float(bu2[3][2]), rmse7=math.sqrt(bu2[0] / len(valid_origin)))
    out["lag_profile_uncapped_full"] = [(int(a), math.sqrt(b / len(valid_origin)), float(c), float(d), float(e)) for a, b, c, d, e in tu2]
    CAP = True
    # (3) bootstrap CI for fit params on fit window (block bootstrap of origins)
    boots = []
    nb = 120
    for _ in range(nb):
        n = len(fit_origins); idx = []
        while len(idx) < n:
            s = rng.integers(0, n); idx.extend(range(s, min(n, s + 8)))
        samp = fit_origins[np.array(idx[:n])]
        (b2, _t) = fit(samp, Ls=range(0, 15))
        boots.append((b2[1], *b2[3]))
    boots = np.array(boots)
    out["boot_fit"] = {nm: np.percentile(boots[:, i], [5, 50, 95]).tolist() for i, nm in enumerate(["L", "ku", "kd", "m"])}

    # (4) OOS forecasters
    Lstar, kus, kds, ms = int(L), float(th[0]), float(th[1]), float(th[2])
    def f_rw(o): return np.repeat(R[o][:, None], H + 1, axis=1)
    def f_mom(o):
        mom = (R[o] - R[o - 7])
        return R[o][:, None] + mom[:, None] * (np.arange(H + 1)[None, :] / 7.0)
    def f_live(o):    # live priors, adaptive margin from last 8 prints
        return simulate(o, 5, 0.10, 0.05, adaptive_margin(o, 5)[:, None].ravel())
    def f_fitfix(o): return simulate(o, Lstar, kus, kds, ms)
    def f_fitad(o): return simulate(o, Lstar, kus, kds, adaptive_margin(o, Lstar))
    def f_m26(o): return simulate(o, Lstar, kus, kds, adaptive_margin(o, Lstar, nwk=26))
    def f_m52(o): return simulate(o, Lstar, kus, kds, adaptive_margin(o, Lstar, nwk=52))
    fc = {"RW": f_rw, "MOM": f_mom, "LIVE_PRIOR(L5,.10/.05,adapt m)": f_live,
          f"FIT_fixed(L{Lstar},{kus:.3f}/{kds:.3f},m{ms:.3f})": f_fitfix, f"FIT_adaptive_m(L{Lstar},{kus:.3f}/{kds:.3f})": f_fitad,
          "FIT_m26wk": f_m26, "FIT_m52wk": f_m52}
    if PRODUCT == "diesel":
        ep = out["fit_ema"]
        def f_ema_fix(o): return simulate(o, 0, ep["ku"], ep["kd"], ep["m"], form="ema", tau=ep["tau"])
        def f_ema_ad(o): return simulate(o, 0, ep["ku"], ep["kd"], adaptive_margin(o, 0, form="ema", tau=ep["tau"]), form="ema", tau=ep["tau"])
        def f_live_ema(o):  # live diesel form: EMA tau 6, k .08/.04, adaptive margin
            return simulate(o, 0, 0.08, 0.04, adaptive_margin(o, 0, form="ema", tau=6.0), form="ema", tau=6.0)
        fc[f"EMA_fit_fixed(tau{ep['tau']:.0f})"] = f_ema_fix
        fc[f"EMA_fit_adaptive_m(tau{ep['tau']:.0f})"] = f_ema_ad
        fc["LIVE_DIESEL_FORM(tau6,.08/.04,adapt m)"] = f_live_ema

    oos = {}
    for label, origins in (("TEST", test_origins), ("FIT(in-sample)", fit_origins)):
        ev = evaluate(origins, fc); tab = {}
        for name in fc:
            tab[name] = {}
            for h in HZ:
                e, tg = ev[name][h]; erw, _ = ev["RW"][h]
                ok = ~np.isnan(e) & ~np.isnan(erw)
                d = (erw[ok] ** 2 - e[ok] ** 2)
                row = dict(n=int(ok.sum()), rmse=rmse(e), rmse_rw=rmse(erw), ratio=rmse(e) / rmse(erw) if rmse(erw) > 0 else float("nan"))
                if name != "RW" and ok.sum() > 10:
                    row["dm_t"] = nw_t(d)
                    if label == "TEST": row["ratio_ci"] = block_boot_ratio(e, erw, reps=1000)
                tab[name][h] = row
        oos[label] = tab
    out["oos"] = oos

    # directional / slope diagnostics on TEST for fitted-adaptive model, h=7
    name = f"FIT_adaptive_m(L{Lstar},{kus:.3f}/{kds:.3f})"
    P = fc[name](test_origins); tg7 = target_at(test_origins, 7)
    pred = P[:, 7] - R[test_origins]; real = tg7 - R[test_origins]
    ok = ~np.isnan(real)
    diag = dict(sd_pred_7=float(np.std(pred[ok])), sd_real_7=float(np.std(real[ok])),
                corr=float(np.corrcoef(pred[ok], real[ok])[0, 1]),
                slope=float(np.polyfit(pred[ok], real[ok], 1)[0]),
                hit=float(np.mean(np.sign(pred[ok]) == np.sign(real[ok]))),
                mean_abs_pred_cents=float(100 * np.mean(np.abs(pred[ok]))),
                share_pred_gt2c=float(np.mean(np.abs(pred[ok]) > 0.02)))
    out["diag_test_h7"] = diag
    # same for each horizon: sd pred and corr
    dh = {}
    for h in HZ:
        pr = P[:, h] - R[test_origins]; rl = target_at(test_origins, h) - R[test_origins]; ok = ~np.isnan(rl)
        dh[h] = dict(sd_pred_c=float(100 * np.std(pr[ok])), sd_real_c=float(100 * np.std(rl[ok])), corr=float(np.corrcoef(pr[ok], rl[ok])[0, 1]),
                     slope=float(np.polyfit(pr[ok], rl[ok], 1)[0]))
    out["diag_by_h"] = dh

    subs = {"2024": ("2024-01-01", "2024-12-31"), "2025": ("2025-01-01", "2025-12-31"), "2026 Jan-Feb": ("2026-01-01", "2026-02-28"),
            "2026 Mar-Jun (shock)": ("2026-03-01", "2026-06-30"), "2026 Jul-Dec": ("2026-07-01", "2026-12-31")}
    sp = {}
    for nm, (a, b) in subs.items():
        o = np.array([t for t in test_origins if dt.date.fromisoformat(a) <= dd(t) <= dt.date.fromisoformat(b)])
        sp[nm] = {"n": len(o)}
        for name in fc:
            if name == "RW": continue
            P = fc[name](o)
            e = P[:, 7] - target_at(o, 7); erw = R[o] - target_at(o, 7); ok = ~np.isnan(e)
            sp[nm][name] = [rmse(e[ok]), rmse(erw[ok])]
    out["subperiods_h7"] = sp
    # (5) margin stability at L*
    ts, mo = margin_obs(Lstar)
    yrs = {}
    for t, v in zip(ts, mo): yrs.setdefault(dd(t).year, []).append(v)
    out["margin_by_year"] = {y: dict(n=len(v), med=float(np.median(v)), q25=float(np.percentile(v, 25)), q75=float(np.percentile(v, 75)),
                                     mn=float(min(v)), mx=float(max(v)), sd=float(np.std(v))) for y, v in yrs.items()}
    seas = {"DJF": (12, 1, 2), "MAM": (3, 4, 5), "JJA": (6, 7, 8), "SON": (9, 10, 11)}
    sm = {}
    for s, ms_ in seas.items():
        v = [x for t, x in zip(ts, mo) if dd(t).month in ms_]
        sm[s] = dict(n=len(v), med=float(np.median(v)), q25=float(np.percentile(v, 25)), q75=float(np.percentile(v, 75)))
    out["margin_by_season"] = sm
    fitm = [x for t, x in zip(ts, mo) if t + 7 <= di(SPLIT)]; tstm = [x for t, x in zip(ts, mo) if t >= TEST_START]
    out["margin_fit_vs_test"] = dict(fit_med=float(np.median(fitm)), fit_iqr=[float(np.percentile(fitm, 25)), float(np.percentile(fitm, 75))],
                                     test_med=float(np.median(tstm)), test_iqr=[float(np.percentile(tstm, 25)), float(np.percentile(tstm, 75))])
    # rolling 26-wk median & 8-wk median spread / week-to-week change
    mo_a = np.array(mo)
    rm26 = np.array([np.median(mo_a[max(0, i - 25): i + 1]) for i in range(len(mo_a))])
    out["margin_roll26_range"] = [float(rm26[26:].min()), float(rm26[26:].max())]
    out["margin_weekly_change_sd"] = float(np.std(np.diff(mo_a)))
    out["margin_overall"] = dict(med=float(np.median(mo_a)), q05=float(np.percentile(mo_a, 5)), q95=float(np.percentile(mo_a, 95)))
    # margin vs price level (OLS on wholesale level)
    wl = np.array([W[t - max(Lstar, 1)] for t in ts]); b = np.polyfit(wl, mo_a, 1)
    out["margin_vs_wholesale_level"] = dict(slope=float(b[0]), intercept=float(b[1]), corr=float(np.corrcoef(wl, mo_a)[0, 1]))
    # last 12 weekly margins
    out["margin_last12"] = [(str(dd(t)), float(v)) for t, v in list(zip(ts, mo))[-12:]]

    # (6) per-year refit (L, ku, kd, m)
    py = {}
    allo = np.array(valid_origin)
    for y in range(2019, 2027):
        o = np.array([t for t in allo if dd(t).year == y])
        if len(o) < 30: continue
        (b3, _t) = fit(o, Ls=range(0, 15))
        py[y] = dict(n=len(o), L=int(b3[1]), ku=float(b3[3][0]), kd=float(b3[3][1]), m=float(b3[3][2]),
                     rmse7=math.sqrt(b3[0] / len(o)), rw7=rmse(R[o] - R[o + 7]))
    out["per_year_fit"] = py

    # (7) walk-forward: expanding window, refit each Jan 1 for 2022..2026, test that calendar year (origins in year)
    wf = {"RW": [], "FITWF_adaptive": [], "FITWF_fixed": [], "LIVE": []}
    wfp = {}
    for y in range(2022, 2027):
        fo = np.array([t for t in allo if t + 7 <= di(dt.date(y - 1, 12, 31))]); to = np.array([t for t in allo if dd(t).year == y])
        (b4, _t) = fit(fo)
        L4, th4 = b4[1], b4[3]; wfp[y] = dict(L=int(L4), ku=float(th4[0]), kd=float(th4[1]), m=float(th4[2]), n_fit=len(fo), n_test=len(to))
        for h in HZ:
            tg = target_at(to, h)
            for key, P4 in (("RW", f_rw(to)), ("FITWF_adaptive", simulate(to, L4, th4[0], th4[1], adaptive_margin(to, L4))),
                            ("FITWF_fixed", simulate(to, L4, th4[0], th4[1], th4[2])), ("LIVE", f_live(to))):
                wf[key].append((h, y, P4[:, h] - tg))
    wfs = {}
    for key in wf:
        wfs[key] = {}
        for h in HZ:
            e = np.concatenate([x[2] for x in wf[key] if x[0] == h]); wfs[key][h] = rmse(e)
    ratio_wf = {k: {h: wfs[k][h] / wfs["RW"][h] for h in HZ} for k in wfs if k != "RW"}
    # DM for adaptive WF
    dm = {}
    for h in HZ:
        e_m = np.concatenate([x[2] for x in wf["FITWF_adaptive"] if x[0] == h]); e_b = np.concatenate([x[2] for x in wf["RW"] if x[0] == h])
        ok = ~(np.isnan(e_m) | np.isnan(e_b)); dm[h] = nw_t(e_b[ok] ** 2 - e_m[ok] ** 2)
    out["walk_forward"] = dict(params=wfp, rmse=wfs, ratio=ratio_wf, dm_t_adaptive=dm)

    # (8) full-sample refit (recommended values) + bootstrap CI
    (bf, tf) = fit(np.array(allo))
    out["fit_full"] = dict(L=int(bf[1]), ku=float(bf[3][0]), kd=float(bf[3][1]), m=float(bf[3][2]), rmse7=math.sqrt(bf[0] / len(allo)), rw7=rmse(R[allo] - R[allo + 7]), n=int(len(allo)))
    out["lag_profile_full"] = [(int(a), math.sqrt(b / len(allo)), float(c), float(d), float(e)) for a, b, c, d, e in tf]
    boots = []
    for _ in range(100):
        n = len(allo); idx = []
        while len(idx) < n:
            s = rng.integers(0, n); idx.extend(range(s, min(n, s + 8)))
        (b5, _t) = fit(allo[np.array(idx[:n])], Ls=range(0, 15))
        boots.append((b5[1], *b5[3]))
    boots = np.array(boots)
    out["boot_full"] = {nm: np.percentile(boots[:, i], [5, 50, 95]).tolist() for i, nm in enumerate(["L", "ku", "kd", "m"])}
    # ku == kd test: fit symmetric model (k tied) on fit window, compare SSE
    def sse_sym(theta, L, origins):
        return sse_params([theta[0], theta[0], theta[1]], L, origins)
    r = minimize(sse_sym, [0.1, 1.0], args=(Lstar, fit_origins), method="Nelder-Mead")
    out["symmetric_fit_window"] = dict(k=float(r.x[0]), m=float(r.x[1]), rmse7=math.sqrt(r.fun / len(fit_origins)), asym_rmse7=out["fit_lag"]["rmse7"])
    json.dump(out, open(os.path.join(HERE, "results", f"out_{PRODUCT}.json"), "w"), indent=1, default=str)
    print("done", PRODUCT)

if __name__ == "__main__":
    main()
