#!/usr/bin/env python3
"""P5 desk: is the reflection-principle touch probability calibrated on REAL energy-perp hourly paths?

Read-only study. Reads hourly perp candles via engine.panel.perp_candles('data') (fallback data/cache/perp_candles.json).
Writes nothing. Deterministic (fixed bootstrap seed). Prints everything.   Run:  python3 <this file>

PRE-REGISTERED DESIGN (fixed before any result was looked at; it is not changed after):
 Series      WTI, Brent, HH gas, RBOB, diesel perps (energy only). TTF perp: excluded when its span is under 60 days.
 Grid        calendar hour grid from each series' first bar. A bar is (ts_end, o, h, l, c, vol), covering [ts_end-3600, ts_end].
             Hours with no bar in the archive are closed-book hours, exactly like flat bars (o==h==l==c).
 Pred. time  t = every hour end that is itself a non-flat bar. Spot S = close of that bar. No bar after t is used for S or sigma.
 Vol         sigma_hat = sample sd (ddof 1) of the close-to-close log returns of the NON-FLAT bars in the 336 calendar hours
             ending at t (return = ln(close / close of the previous bar in the series, so a reopen bar carries the gap move).
             The window is cut at the series start; t is eligible only with >= 120 such returns in the window.
 Variants    V1: sigma_hat * sqrt(H) (calendar hours in the horizon).  V2: sigma_hat * sqrt(f*H), f = non-flat bars / hours in
             the (possibly cut) trailing window. Both are reported, neither chosen afterwards.
 Horizons    H = 24, 72, 168, 336 hours; the window is (t, t+H] and must lie inside the data (t+H <= last bar).
 Barriers    B = S*exp(d*sigma_hat*sqrt(H_eff)), d in {-2,-1.5,-1,-0.5,+0.5,+1,+1.5,+2}. Model p = 2*(1-Phi(|d|)) = erfc(|d|/sqrt2)
             (so p is a constant per d: 0.0455, 0.1336, 0.3173, 0.6171; the 0.7-1 bucket is empty by construction).
             Upper (d>0) touched if any hourly HIGH in (t,t+H] >= B; lower (d<0) if any hourly LOW <= B.
 Independence (a) all eligible times (overlapping; point estimate only); (b) non-overlapping: for each of the H phase offsets
             (grid index mod H) one prediction time every H hours (slots with no eligible bar are skipped); n_eff = mean over
             the H phases of the number of windows; observed frequency = mean over phases of the per-phase frequency.
 Intervals   primary: Wilson interval of the non-overlapping frequency with n = n_eff (non-integer allowed, needs n_eff >= 2).
             Cross-check: bootstrap by calendar week (2000 resamples of weeks, ISO-style Monday weeks) on the overlapping sample
             (for the pooled cells the weeks are resampled across all series together, so cross-series correlation is kept).
 Halves      each (series, H) split at the midpoint of its eligible prediction-time range (by t).
 Lead flag   interval of the non-overlapping frequency excludes the model p in BOTH halves, with the same sign, and full-sample
             n_eff >= 15. Everything else: 'not told apart from the model'.
 Tried       every printed (series,H,d,variant) cell + pooled (H,d,variant) cells + pooled bucket cells with data.
 Also        realised-vs-trailing vol ratio (z = next-H log return / (sigma_hat*sqrt(H_eff)), sd of z), reopen-wick count (touch
             whose first touching bar is the first bar after a gap of >= 2 hours or after a flat bar).
"""
import sys
import math
import json
import datetime as dt
from pathlib import Path

import warnings

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view  # noqa: F401  (kept for clarity)

warnings.filterwarnings("ignore")
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

SERIES = ["KXWTIFUTURE", "KXBRENTFUTURE", "KXHHGASFUTURE", "KXRBOBFUTURE", "KXDIESELFUTURE"]
TTF = ["KXTTFFUTURE", "KXTTFPERP"]
HS = [24, 72, 168, 336]
DS = [-2.0, -1.5, -1.0, -0.5, 0.5, 1.0, 1.5, 2.0]
WIN = 336
MINRET = 120
VARS = ["V1", "V2"]
BUCKETS = [(0.0, 0.1), (0.1, 0.3), (0.3, 0.5), (0.5, 0.7), (0.7, 1.0001)]
NBOOT = 2000
Z95 = 1.96
SHORT = {"KXWTIFUTURE": "WTI", "KXBRENTFUTURE": "BRENT", "KXHHGASFUTURE": "HHGAS",
         "KXRBOBFUTURE": "RBOB", "KXDIESELFUTURE": "DIESEL", "KXTTFFUTURE": "TTF"}


def pmodel(d):
    return math.erfc(abs(d) / math.sqrt(2.0))


def wilson(p, n):
    if n is None or not np.isfinite(n) or n < 2:
        return (float("nan"), float("nan"))
    den = 1 + Z95 ** 2 / n
    c = (p + Z95 ** 2 / (2 * n)) / den
    hw = Z95 * math.sqrt(p * (1 - p) / n + Z95 ** 2 / (4 * n * n)) / den
    return (max(0.0, c - hw), min(1.0, c + hw))


def excl(obs, n, p):
    """+1 if model p is below the interval (observed higher), -1 if above, 0 if inside / not computable."""
    lo, hi = wilson(obs, n)
    if not np.isfinite(lo):
        return 0
    if p < lo:
        return 1
    if p > hi:
        return -1
    return 0


def fmt_ci(lo, hi, w=5):
    if not np.isfinite(lo):
        return " n/a ".center(2 * w + 3)
    return f"[{lo:+.3f},{hi:+.3f}]"


def week_id(ts):
    return ((np.asarray(ts) - 345600) // 604800).astype(int)


def wk_boot(wk, z, seed):
    """95% interval of mean(z) resampling calendar weeks; (nan,nan) when fewer than 3 weeks."""
    wk = np.asarray(wk)
    z = np.asarray(z, float)
    if len(z) == 0:
        return (float("nan"), float("nan"))
    u, inv = np.unique(wk, return_inverse=True)
    if len(u) < 3:
        return (float("nan"), float("nan"))
    s = np.bincount(inv, weights=z)
    c = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(u), size=(NBOOT, len(u)))
    m = s[idx].sum(1) / c[idx].sum(1)
    return (float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)))


def phase_stats(ge, v, H):
    """Non-overlapping stats over H phase offsets. Returns (n_ovl, n_eff, obs_nonoverlap, obs_overlap)."""
    n = len(ge)
    if n == 0:
        return (0, 0.0, float("nan"), float("nan"))
    ph = (ge % H).astype(int)
    nk = np.bincount(ph, minlength=H).astype(float)
    sk = np.bincount(ph, weights=v, minlength=H)
    ok = nk > 0
    return (n, float(nk.mean()), float(np.mean(sk[ok] / nk[ok])), float(np.mean(v)))


# --------------------------------------------------------------------------- data
def load():
    src = "engine.panel.perp_candles('data')"
    try:
        from engine import panel
        c = panel.perp_candles(str(REPO / "data"))
    except Exception as e:  # pragma: no cover
        print("panel.perp_candles failed:", repr(e))
        c = {}
    if not c:
        j = json.loads((REPO / "data" / "cache" / "perp_candles.json").read_text())
        c = j.get("candles", j)
        src = "FALLBACK data/cache/perp_candles.json"
    return c, src


class Ser:
    pass


def build(name, rows):
    rows = [r for r in rows if r and all(x is not None for x in r[:5])]
    ts = np.array([int(r[0]) for r in rows], dtype=np.int64)
    s = Ser()
    s.name = name
    s.t0 = int(ts[0])
    s.offhour = int(np.sum((ts - s.t0) % 3600 != 0))
    g = (ts - s.t0) // 3600
    N = int(g[-1]) + 1
    s.N = N
    arr = {k: np.full(N, np.nan) for k in "ohlcv"}
    for i, key in enumerate("ohlcv", start=1):
        arr[key][g] = [float(r[i]) if r[i] is not None else np.nan for r in rows]
    s.o, s.h, s.l, s.c, s.v = (arr[k] for k in "ohlcv")
    s.ex = np.zeros(N, bool)
    s.ex[g] = True
    s.flat = s.ex & (s.o == s.h) & (s.h == s.l) & (s.l == s.c)
    s.nf = s.ex & ~s.flat
    idx = np.flatnonzero(s.ex)
    s.idx = idx
    s.ret = np.full(N, np.nan)
    s.gapb = np.zeros(N, int)
    s.prevflat = np.zeros(N, bool)
    s.ret[idx[1:]] = np.log(s.c[idx[1:]] / s.c[idx[:-1]])
    s.gapb[idx[1:]] = idx[1:] - idx[:-1]
    s.prevflat[idx[1:]] = s.flat[idx[:-1]]
    s.reopen = s.nf & ((s.gapb >= 2) | s.prevflat)
    s.longgap = s.nf & (s.gapb >= 12)
    s.valid = s.nf & np.isfinite(s.ret)
    z = lambda a: np.concatenate([[0.0], np.cumsum(a)])  # noqa: E731
    s.C_n = z(s.valid.astype(float))
    s.C_1 = z(np.where(s.valid, s.ret, 0.0))
    s.C_2 = z(np.where(s.valid, s.ret ** 2, 0.0))
    s.C_nf = z(s.nf.astype(float))
    # forward-filled close
    cf = np.where(s.ex, s.c, np.nan)
    last = np.nan
    for i in range(N):
        if np.isfinite(cf[i]):
            last = cf[i]
        cf[i] = last
    s.cff = cf
    s.hh = np.where(s.ex, s.h, -np.inf)
    s.ll = np.where(s.ex, s.l, np.inf)
    s.ts_end = s.t0 + 3600 * np.arange(N)
    return s


def trailing(s):
    """Per grid index: n returns, sd, f (non-flat share) using the 336 calendar hours ending at g (no look-ahead)."""
    N = s.N
    g = np.arange(N)
    lo = np.maximum(0, g - WIN + 1)
    n = s.C_n[g + 1] - s.C_n[lo]
    s1 = s.C_1[g + 1] - s.C_1[lo]
    s2 = s.C_2[g + 1] - s.C_2[lo]
    with np.errstate(invalid="ignore", divide="ignore"):
        var = (s2 - s1 ** 2 / n) / (n - 1)
    sd = np.sqrt(np.where(var > 0, var, np.nan))
    hours = g - lo + 1
    nnf = s.C_nf[g + 1] - s.C_nf[lo]
    f = nnf / hours
    return n, sd, f


def run_series(s):
    """Return dict[(H,var)] = dict(ge, touch[8,n], z[n], zscale..., reopen info)."""
    n_ret, sd, f = trailing(s)
    out = {}
    dsa = np.array(DS)
    up = dsa > 0
    for H in HS:
        last_g = s.N - 1 - H
        if last_g < 0:
            for v in VARS:
                out[(H, v)] = None
            continue
        elig = [g for g in range(0, last_g + 1)
                if s.nf[g] and n_ret[g] >= MINRET and np.isfinite(sd[g]) and sd[g] > 0]
        elig = np.array(elig, dtype=int)
        for v in VARS:
            if len(elig) == 0:
                out[(H, v)] = None
                continue
            touch = np.zeros((len(DS), len(elig)), bool)
            reo = np.zeros((len(DS), len(elig)), np.int8)  # 0 none, 1 first touch not reopen, 2 reopen(gap>=2h/flat), 3 reopen and gap>=12h
            reo_bar = [[] for _ in DS]
            zv = np.zeros(len(elig))
            for k, g in enumerate(elig):
                Heff = H if v == "V1" else f[g] * H
                scale = sd[g] * math.sqrt(Heff)
                S = s.c[g]
                B = S * np.exp(dsa * scale)
                hi = s.hh[g + 1:g + H + 1]
                lo = s.ll[g + 1:g + H + 1]
                hit_up = hi[None, :] >= B[up][:, None]
                hit_dn = lo[None, :] <= B[~up][:, None]
                hits = np.zeros((len(DS), H), bool)
                hits[~up] = hit_dn
                hits[up] = hit_up
                anyh = hits.any(1)
                touch[:, k] = anyh
                first = hits.argmax(1)
                for di in range(len(DS)):
                    if anyh[di]:
                        j = g + 1 + first[di]
                        if s.longgap[j] and s.reopen[j]:
                            reo[di, k] = 3
                        elif s.reopen[j]:
                            reo[di, k] = 2
                        else:
                            reo[di, k] = 1
                        if s.reopen[j]:
                            reo_bar[di].append(int(j))
                zv[k] = math.log(s.cff[g + H] / S) / scale
            out[(H, v)] = dict(ge=elig, touch=touch, z=zv, reo=reo, reo_bar=reo_bar)
    return out


def control():
    """Pipeline sanity check on a synthetic driftless Brownian path (constant vol, contiguous, 20 sub-steps per hour so the
    hourly high/low is nearly continuous). The same code (build, run_series, phase_stats) must return touch freq ~ p."""
    rng = np.random.default_rng(271227)
    N, sub, sig_h = 12000, 20, 0.004
    inc = rng.normal(0.0, sig_h / math.sqrt(sub), size=(N, sub))
    lp = np.log(0.80) + np.concatenate([[0.0], np.cumsum(inc.ravel())])
    px = np.exp(lp)
    rows = []
    t0 = 1_790_000_000 // 3600 * 3600
    for i in range(N):
        seg = px[i * sub:(i + 1) * sub + 1]
        rows.append([t0 + 3600 * (i + 1), seg[0], seg.max(), seg.min(), seg[-1], 1000.0])
    s = build("CTRL", rows)
    r = run_series(s)
    print("   synthetic driftless Brownian path, 12000 contiguous hourly bars, hourly vol 0.4%, 20 sub-steps per hour")
    print("   expected: observed ~ p, slightly below (discrete monitoring of 20 sub-steps and a noisy sigma_hat). overlapping obs - p, V1 (V2 identical: no closed hours)")
    print(f"   {'H':>4s} {'n_ovl':>6s} {'n_eff':>6s} | " + " ".join(f"{d:+5.1f}" for d in DS) + " | sd(z)")
    for H in HS:
        rr = r[(H, "V1")]
        diffs = []
        for di, d in enumerate(DS):
            diffs.append(float(np.mean(rr["touch"][di])) - pmodel(d))
        ne = float(np.bincount((rr["ge"] % H).astype(int), minlength=H).mean())
        print(f"   {H:4d} {len(rr['ge']):6d} {ne:6.1f} | " + " ".join(f"{x:+5.3f}" for x in diffs) + f" | {np.std(rr['z'], ddof=1):.2f}")


# --------------------------------------------------------------------------- main
def main():
    print("P5 reflection-principle calibration on real ENERGY perp hourly paths   (run date 2026-12-27; paper fund, read-only)")
    print("Run:  python3 research/notes/p5-reflection-real-paths-energy-2026-12-27.py")
    print()
    print("PRE-REGISTERED DESIGN: see the docstring of this script and the top of the .md note (unchanged after the run).")
    cand, src = load()
    print("data source:", src)
    print()
    print("=" * 110)
    print("1. SERIES AND DATA QUALITY")
    print("=" * 110)
    utc = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")  # noqa: E731
    sers = {}
    for tk in SERIES + TTF:
        rows = cand.get(tk)
        if not rows:
            if tk in TTF and tk != "KXTTFFUTURE":
                continue
            print(f"{tk}: not present in candles")
            continue
        ts0, ts1 = rows[0][0], rows[-1][0]
        span = (ts1 - ts0) / 86400.0
        print(f"{tk}: {len(rows)} bars, first end {utc(ts0)}Z, last end {utc(ts1)}Z, span {span:.1f} days")
        if tk in TTF and span < 60:
            print(f"   -> EXCLUDED (TTF span {span:.1f} days < 60)")
            continue
        sers[tk] = build(tk, rows)
    print()
    print("quality checks per series (bars; flat = o==h==l==c; missing = grid hours with no bar in the archive):")
    print(f"{'series':8s} {'bars':>5s} {'grid h':>6s} {'missing':>7s} {'flat':>4s} {'h<l':>4s} {'c/o out of [l,h]':>16s} {'nonhour ts':>10s} {'zero-vol nonflat':>16s} {'stale runs>=6':>13s} {'|ret|>5%':>8s} {'max|ret|':>8s}")
    for tk, s in sers.items():
        miss = int(s.N - s.ex.sum())
        hl = int(np.sum(s.ex & (s.h < s.l)))
        outr = int(np.sum(s.ex & ((s.c > s.h) | (s.c < s.l) | (s.o > s.h) | (s.o < s.l))))
        zv = int(np.sum(s.nf & ((s.v == 0) | ~np.isfinite(s.v))))
        # stale: >=6 consecutive existing non-flat bars with identical close
        runs = 0
        run = 1
        cl = s.c[s.idx]
        for a, b in zip(cl[:-1], cl[1:]):
            if a == b:
                run += 1
            else:
                if run >= 6:
                    runs += 1
                run = 1
        if run >= 6:
            runs += 1
        big = int(np.sum(np.abs(s.ret[s.valid]) > 0.05))
        mx = float(np.nanmax(np.abs(s.ret[s.valid])))
        print(f"{SHORT[tk]:8s} {int(s.ex.sum()):5d} {s.N:6d} {miss:7d} {int(s.flat.sum()):4d} {hl:4d} {outr:16d} {s.offhour:10d} {zv:16d} {runs:13d} {big:8d} {mx:8.4f}")
    print()
    print("bars with |close-to-close return| > 5% (kept in the sample: the design does not trim):")
    for tk, s in sers.items():
        for g in np.flatnonzero(s.valid & (np.abs(s.ret) > 0.05)):
            print(f"   {SHORT[tk]:6s} bar ending {utc(s.t0 + 3600 * int(g))}Z  o {s.o[g]:.4f} h {s.h[g]:.4f} l {s.l[g]:.4f} c {s.c[g]:.4f} vol {s.v[g]:.0f}  ret {s.ret[g]:+.4f}  gap before {int(s.gapb[g])}h")
    print()
    print("gap structure (hours between consecutive bars; 1 = contiguous):")
    for tk, s in sers.items():
        gaps = s.gapb[s.idx[1:]]
        u, cnt = np.unique(gaps, return_counts=True)
        print(f"  {SHORT[tk]:7s}", ", ".join(f"{int(a)}h x{int(b)}" for a, b in zip(u, cnt)),
              f"| reopen bars (gap>=2h or after flat): {int(s.reopen.sum())}, of which gap>=12h: {int(s.longgap.sum())}")
    print()

    # correlation of 24h returns across series
    print("correlation of daily (24h-bucket, last close) log returns over each pair's overlap (these series are NOT independent):")
    daily = {}
    for tk, s in sers.items():
        days = {}
        for g in s.idx:
            days[(s.t0 + 3600 * int(g)) // 86400] = s.c[g]
        daily[tk] = days
    names = list(sers)
    hdr = "         " + "".join(f"{SHORT[b]:>8s}" for b in names)
    print(hdr)
    for a in names:
        row = f"  {SHORT[a]:7s}"
        for b in names:
            da, db = daily[a], daily[b]
            ks = sorted(set(da) & set(db))
            if len(ks) < 6:
                row += f"{'n/a':>8s}"
                continue
            xa = np.diff(np.log([da[k] for k in ks]))
            xb = np.diff(np.log([db[k] for k in ks]))
            # only consecutive-day steps
            kk = np.diff(ks) == 1
            xa, xb = xa[kk], xb[kk]
            row += f"{np.corrcoef(xa, xb)[0, 1]:8.2f}" if len(xa) >= 5 else f"{'n/a':>8s}"
        print(row)
    print()

    # run everything
    res = {}
    for tk, s in sers.items():
        res[tk] = run_series(s)

    # per cell stats
    cells = {}   # (tk,H,var,di) -> dict
    for tk, s in sers.items():
        for H in HS:
            for v in VARS:
                r = res[tk][(H, v)]
                for di, d in enumerate(DS):
                    p = pmodel(d)
                    if r is None:
                        cells[(tk, H, v, di)] = None
                        continue
                    ge = r["ge"]
                    tv = r["touch"][di].astype(float)
                    mid = 0.5 * (ge.min() + ge.max())
                    m1 = ge < mid
                    m2 = ~m1
                    full = phase_stats(ge, tv, H)
                    h1 = phase_stats(ge[m1], tv[m1], H)
                    h2 = phase_stats(ge[m2], tv[m2], H)
                    tsg = s.t0 + 3600 * ge
                    cells[(tk, H, v, di)] = dict(
                        p=p, d=d, full=full, h1=h1, h2=h2, wk=week_id(tsg), zt=tv - p,
                        ge=ge, tv=tv, tsg=tsg)

    tried = 0
    leads = []

    def lead_check(label, p, full, h1, h2):
        e1 = excl(h1[2], h1[1], p)
        e2 = excl(h2[2], h2[1], p)
        ok = (e1 != 0 and e1 == e2 and full[1] >= 15)
        if ok:
            leads.append((label, e1, full[1]))
        return e1, e2, ok

    sym = {1: "+", -1: "-", 0: "."}

    print("=" * 110)
    print("2. PER-SERIES CELLS   (series, H, variant, d)   diff = observed non-overlapping touch freq - model p")
    print("   CI = Wilson on n_eff; wk = bootstrap by calendar week on the overlapping sample; h1/h2 = first/second half: n_eff obs sign")
    print("   sign in halves: '+' model p below the half's interval (observed higher), '-' above (observed lower), '.' inside or n/a")
    print("=" * 110)
    for tk, s in sers.items():
        first_t = utc(s.t0)
        print(f"\n--- {SHORT[tk]} ({tk}) bars {int(s.ex.sum())}, span {utc(s.t0)}Z .. {utc(s.t0 + 3600 * (s.N - 1))}Z ---")
        for H in HS:
            for v in VARS:
                r = res[tk][(H, v)]
                if r is None:
                    print(f"{SHORT[tk]} H={H:3d} {v}: NO ELIGIBLE PREDICTION TIME (needs >= {MINRET} returns in trailing window and t+H inside data)")
                    for di, d in enumerate(DS):
                        tried += 1
                    continue
                zsd = float(np.std(r["z"], ddof=1)) if len(r["z"]) > 1 else float("nan")
                print(f"{SHORT[tk]} H={H:3d} {v}  eligible t: {len(r['ge'])}  first {utc(s.t0 + 3600 * int(r['ge'].min()))}Z last {utc(s.t0 + 3600 * int(r['ge'].max()))}Z")
                print(f"   {'d':>5s} {'p_mod':>6s} {'n_ovl':>5s} {'n_eff':>6s} {'obs_ovl':>7s} {'obs_nov':>7s} {'diff':>7s} {'Wilson CI of diff':>19s} {'wk-boot CI of diff (ovl)':>25s} | h1: n_eff  obs sg | h2: n_eff  obs sg | lead")
                for di, d in enumerate(DS):
                    c = cells[(tk, H, v, di)]
                    tried += 1
                    p = c["p"]
                    n_ovl, n_eff, obs, obs_o = c["full"]
                    lo, hi = wilson(obs, n_eff)
                    wlo, whi = wk_boot(c["wk"], c["zt"], 1000 + 7 * di + 13 * H)
                    e1, e2, ok = lead_check(f"{SHORT[tk]} H={H} {v} d={d:+.1f}", p, c["full"], c["h1"], c["h2"])
                    print(f"   {d:+5.1f} {p:6.3f} {n_ovl:5d} {n_eff:6.1f} {obs_o:7.3f} {obs:7.3f} {obs - p:+7.3f} {fmt_ci(lo - p, hi - p):>19s} {fmt_ci(wlo, whi):>25s} |"
                          f" {c['h1'][1]:6.1f} {c['h1'][2]:5.2f} {sym[e1]}  | {c['h2'][1]:6.1f} {c['h2'][2]:5.2f} {sym[e2]}  | {'LEAD' if ok else ''}")

    # pooled cells
    def pool(keys):
        """keys: list of (tk,H,var,di). returns dict with summed n_eff, obs weighted, halves, wk arrays."""
        out = {}
        for part in ("full", "h1", "h2"):
            n_ovl = n_eff = ssum = 0.0
            for k in keys:
                c = cells[k]
                if c is None:
                    continue
                a = c[part]
                if a[1] > 0 and np.isfinite(a[2]):
                    n_ovl += a[0]
                    n_eff += a[1]
                    ssum += a[1] * a[2]
            out[part] = (int(n_ovl), n_eff, (ssum / n_eff) if n_eff > 0 else float("nan"))
        wk = [cells[k]["wk"] for k in keys if cells[k] is not None]
        zt = [cells[k]["zt"] for k in keys if cells[k] is not None]
        out["wk"] = np.concatenate(wk) if wk else np.array([])
        out["zt"] = np.concatenate(zt) if zt else np.array([])
        return out

    print()
    print("=" * 110)
    print("3. POOLED ACROSS THE FIVE SERIES, by (H, variant, d). n_eff is summed over series, which OVERSTATES independence")
    print("   (WTI, Brent, RBOB, diesel are one crude/products factor; HH gas is separate). wk-boot resamples weeks of all series together.")
    print("=" * 110)
    pooled = {}
    for H in HS:
        for v in VARS:
            print(f"\nPOOLED H={H} {v}")
            print(f"   {'d':>5s} {'p_mod':>6s} {'n_ovl':>6s} {'n_eff':>6s} {'obs_nov':>7s} {'diff':>7s} {'Wilson CI of diff':>19s} {'wk-boot CI of diff (ovl)':>25s} | h1: n_eff  obs sg | h2: n_eff  obs sg | lead")
            for di, d in enumerate(DS):
                keys = [(tk, H, v, di) for tk in sers]
                P = pool(keys)
                pooled[(H, v, di)] = P
                p = pmodel(d)
                tried += 1
                n_ovl, n_eff, obs = P["full"]
                lo, hi = wilson(obs, n_eff)
                wlo, whi = wk_boot(P["wk"], P["zt"], 5000 + 7 * di + 13 * H + (0 if v == "V1" else 1))
                e1, e2, ok = lead_check(f"POOLED H={H} {v} d={d:+.1f}", p, P["full"], P["h1"], P["h2"])
                print(f"   {d:+5.1f} {p:6.3f} {n_ovl:6d} {n_eff:6.1f} {obs:7.3f} {obs - p:+7.3f} {fmt_ci(lo - p, hi - p):>19s} {fmt_ci(wlo, whi):>25s} |"
                      f" {P['h1'][1]:6.1f} {P['h1'][2]:5.2f} {sym[e1]}  | {P['h2'][1]:6.1f} {P['h2'][2]:5.2f} {sym[e2]}  | {'LEAD' if ok else ''}")

    print()
    print("=" * 110)
    print("4. POOLED CALIBRATION BY MODEL-p BUCKET (all five series, both sides), per H and variant")
    print("   bucket (0.7-1] is empty by construction: the largest model p in the design is 0.617 (d=0.5)")
    print("=" * 110)
    bucket_rows = []
    for H in HS:
        for v in VARS:
            print(f"\nBUCKETS H={H} {v}")
            print(f"   {'bucket':>10s} {'cells d':>14s} {'mean p':>7s} {'n_ovl':>6s} {'n_eff':>6s} {'obs_nov':>7s} {'diff':>7s} {'Wilson CI of diff':>19s} {'wk-boot CI of diff (ovl)':>25s} | h1: n_eff  obs sg | h2: n_eff  obs sg | lead")
            for bi, (a, b) in enumerate(BUCKETS):
                dis = [di for di, d in enumerate(DS) if a <= pmodel(d) < b]
                lab = f"({a:.1f}-{min(b, 1.0):.1f}]"
                if not dis:
                    print(f"   {lab:>10s} {'-':>14s}  (no model p in this bucket)")
                    continue
                keys = [(tk, H, v, di) for tk in sers for di in dis]
                P = pool(keys)
                pm = float(np.mean([pmodel(DS[di]) for di in dis]))
                n_ovl, n_eff, obs = P["full"]
                tried += 1
                lo, hi = wilson(obs, n_eff)
                wlo, whi = wk_boot(P["wk"], P["zt"], 9000 + 17 * bi + 13 * H + (0 if v == "V1" else 1))
                e1, e2, ok = lead_check(f"BUCKET {lab} H={H} {v}", pm, P["full"], P["h1"], P["h2"])
                ds_lab = ",".join(f"{abs(DS[di]):.1f}" for di in dis[:len(dis) // 2 or 1]) + " +-"
                print(f"   {lab:>10s} {ds_lab:>14s} {pm:7.3f} {n_ovl:6d} {n_eff:6.1f} {obs:7.3f} {obs - pm:+7.3f} {fmt_ci(lo - pm, hi - pm):>19s} {fmt_ci(wlo, whi):>25s} |"
                      f" {P['h1'][1]:6.1f} {P['h1'][2]:5.2f} {sym[e1]}  | {P['h2'][1]:6.1f} {P['h2'][2]:5.2f} {sym[e2]}  | {'LEAD' if ok else ''}")
                bucket_rows.append((H, v, lab, pm, n_eff, obs))

    # upper vs lower pooled summary (descriptive)
    print()
    print("5. SIGN OF THE MISCALIBRATION, pooled series (diff = obs - p, non-overlapping; descriptive summary of section 3 cells)")
    print(f"   {'H':>4s} {'var':>3s} | " + " ".join(f"{d:+5.1f}" for d in DS) + " | mean over lower d | mean over upper d")
    for H in HS:
        for v in VARS:
            diffs = [pooled[(H, v, di)]["full"][2] - pmodel(DS[di]) for di in range(len(DS))]
            lowm = np.nanmean([x for x, d in zip(diffs, DS) if d < 0])
            upm = np.nanmean([x for x, d in zip(diffs, DS) if d > 0])
            print(f"   {H:4d} {v:>3s} | " + " ".join(f"{x:+5.2f}" for x in diffs) + f" | {lowm:+.3f}            | {upm:+.3f}")

    print()
    print("5b. POST-HOC SENSITIVITY (NOT pre-registered, not counted in 'tried', no lead rule applied): pooled diff = obs - p by series subset")
    print("    subsets: ALL five; EX-BRENT (the 11-24 22:00Z bar of -10.8% / +10.2% inflates Brent's trailing sd for 14 days); CRUDE+PRODUCTS (WTI,Brent,RBOB,diesel); HHGAS alone")
    subsets = [("ALL", list(sers)), ("EX-BRENT", [k for k in sers if k != "KXBRENTFUTURE"]),
               ("CRUDE+PRODUCTS", [k for k in sers if k != "KXHHGASFUTURE"]), ("HHGAS", ["KXHHGASFUTURE"])]
    print(f"   {'subset':15s} {'H':>4s} {'var':>3s} {'n_eff':>6s} | " + " ".join(f"{d:+5.1f}" for d in DS))
    for name, lst in subsets:
        for H in HS:
            for v in VARS:
                dd = []
                ne = None
                for di, d in enumerate(DS):
                    P = pool([(tk, H, v, di) for tk in lst])
                    dd.append(P["full"][2] - pmodel(d))
                    ne = P["full"][1]
                print(f"   {name:15s} {H:4d} {v:>3s} {ne:6.1f} | " + " ".join(f"{x:+5.2f}" for x in dd))

    # vol ratio
    print()
    print("=" * 110)
    print("6. REALISED vs TRAILING VOL: z = ln(close at t+H / close at t) / (sigma_hat*sqrt(H_eff)); sd(z) = 1 means the vol forecast is right on average")
    print("   (mean z ~ 0 tests drift; excess kurtosis > 0 = fat tails of the H-horizon return). sd(z) CI is the normal approximation sd*(1 +- 1.96/sqrt(2(n_eff-1))).")
    print("=" * 110)
    print(f"{'series':7s} {'H':>4s} {'var':>3s} {'n_ovl':>6s} {'n_eff':>6s} {'mean z':>7s} {'sd z ovl':>8s} {'sd z nov':>8s} {'approx CI of sd(nov)':>21s} {'exc.kurt':>8s} {'share |z|>2':>11s} {'normal 0.046':>12s}")
    zall = {}
    for tk, s in sers.items():
        for H in HS:
            for v in VARS:
                r = res[tk][(H, v)]
                if r is None:
                    print(f"{SHORT[tk]:7s} {H:4d} {v:>3s}   no eligible prediction time")
                    continue
                z = r["z"]
                ge = r["ge"]
                zall.setdefault((H, v), []).append((ge, z, s))
                ph = (ge % H).astype(int)
                sds = []
                nk = np.bincount(ph, minlength=H)
                for k in range(H):
                    zz = z[ph == k]
                    if len(zz) >= 3:
                        sds.append(np.std(zz, ddof=1))
                sdn = float(np.mean(sds)) if sds else float("nan")
                n_eff = float(nk.mean())
                if np.isfinite(sdn) and n_eff > 2:
                    hw = 1.96 / math.sqrt(2 * (n_eff - 1))
                    ci = f"[{sdn * (1 - hw):.2f},{sdn * (1 + hw):.2f}]"
                else:
                    ci = "n/a"
                zs = np.std(z, ddof=1)
                kurt = float(np.mean(((z - z.mean()) / zs) ** 4) - 3) if len(z) > 3 else float("nan")
                print(f"{SHORT[tk]:7s} {H:4d} {v:>3s} {len(z):6d} {n_eff:6.1f} {z.mean():+7.2f} {zs:8.2f} {sdn:8.2f} {ci:>21s} {kurt:8.2f} {np.mean(np.abs(z) > 2):11.3f} {math.erfc(2 / math.sqrt(2)):12.3f}")
    print("\n pooled over the five series (overlapping z stacked; n_eff summed, overstated):")
    for H in HS:
        for v in VARS:
            L = zall.get((H, v), [])
            if not L:
                continue
            zz = np.concatenate([x[1] for x in L])
            neff = sum(float(np.bincount((x[0] % H).astype(int), minlength=H).mean()) for x in L)
            print(f"   H={H:3d} {v}: n_ovl {len(zz):6d} n_eff {neff:6.1f} mean z {zz.mean():+.2f} sd z {np.std(zz, ddof=1):.2f}")

    print()
    print("6b. POST-HOC DIAGNOSTIC (NOT pre-registered; overlapping point estimates pooled over the five series; no tests, not counted in 'tried'):")
    print("    for a Brownian path touch = 2 x P(terminal beyond the barrier). Columns: T = observed share of windows whose terminal z (close at t+H) is beyond d,")
    print("    N = normal 1-Phi(|d|), M = observed touch share, M/T (Brownian: 2.00). T/N != 1 is a terminal-distribution error (vol forecast, fat tails, drift);")
    print("    M/T != 2 is a path-shape error (reversal within the window, gaps, discrete bars).")
    print(f"   {'H':>4s} {'var':>3s} {'d':>5s} {'N':>6s} {'T':>6s} {'T/N':>5s} {'M':>6s} {'M/T':>5s}")
    for H in HS:
        for v in VARS:
            L = [res[tk][(H, v)] for tk in sers if res[tk][(H, v)] is not None]
            zz = np.concatenate([x["z"] for x in L])
            for di, d in enumerate(DS):
                tt = np.concatenate([x["touch"][di] for x in L]).astype(float)
                T = float(np.mean(zz >= d)) if d > 0 else float(np.mean(zz <= d))
                Nn = 0.5 * pmodel(d)
                M = float(np.mean(tt))
                print(f"   {H:4d} {v:>3s} {d:+5.1f} {Nn:6.3f} {T:6.3f} {T / Nn:5.2f} {M:6.3f} {(M / T if T > 0 else float('nan')):5.2f}")

    # reopen
    print()
    print("=" * 110)
    print("7. REOPEN WICKS: windows (overlapping, all 8 barrier cells summed) whose FIRST touching bar is the first bar after a >=2h gap or after a flat bar")
    print("   (those are the bars the venue's index may not print). 'distinct bars' = number of different bars that were the first touch of some window.")
    print("=" * 110)
    print(f"{'series':7s} {'H':>4s} {'var':>3s} {'touch windows':>14s} {'first touch = reopen bar':>25s} {'share':>6s} {'of which gap>=12h':>18s} {'distinct reopen bars':>21s} {'reopen bars in series':>22s}")
    reo_tot = {}
    for tk, s in sers.items():
        for H in HS:
            for v in VARS:
                r = res[tk][(H, v)]
                if r is None:
                    continue
                reo = r["reo"]
                nt = int((reo > 0).sum())
                nr = int((reo >= 2).sum())
                nl = int((reo == 3).sum())
                dist = len(set(j for lst in r["reo_bar"] for j in lst))
                a = reo_tot.setdefault((H, v), [0, 0, 0])
                a[0] += nt
                a[1] += nr
                a[2] += nl
                print(f"{SHORT[tk]:7s} {H:4d} {v:>3s} {nt:14d} {nr:25d} {(nr / nt if nt else float('nan')):6.3f} {nl:18d} {dist:21d} {int(s.reopen.sum()):22d}")
    print("\n pooled over series:")
    for (H, v), a in sorted(reo_tot.items()):
        print(f"   H={H:3d} {v}: touch windows {a[0]}, first touch on a reopen bar {a[1]} ({a[1] / a[0]:.3f}), of which gap>=12h {a[2]}" if a[0] else f"   H={H} {v}: none")

    print()
    print("=" * 110)
    print("8. PIPELINE CONTROL ON A SYNTHETIC BROWNIAN PATH (same code; not part of the tried count)")
    print("=" * 110)
    control()
    print()
    print("=" * 110)
    print("9. TRIED COUNT AND LEADS")
    print("=" * 110)
    print(f"cells examined for touch-frequency vs model p (per-series + pooled-by-d + pooled buckets with data): {tried}")
    print(f"  = per-series {len(sers)} series x {len(HS)} H x {len(DS)} d x {len(VARS)} variants = {len(sers) * len(HS) * len(DS) * len(VARS)}"
          f" + pooled {len(HS) * len(DS) * len(VARS)} + buckets with data {tried - len(sers) * len(HS) * len(DS) * len(VARS) - len(HS) * len(DS) * len(VARS)}"
          " (vol-ratio z cells, reopen counts and the section-5 sign summary are descriptive and not counted)")
    print(f"LEADS (interval of observed frequency excludes model p in BOTH halves, same sign, full-sample n_eff >= 15): {len(leads)}")
    for lab, sg, ne in leads:
        print(f"   LEAD  {lab}: observed {'ABOVE' if sg > 0 else 'BELOW'} model, n_eff {ne:.1f}")
    if not leads:
        print("   none: every cell is 'not told apart from the model' by the pre-registered rule")
    print()
    print("Cells where the full-sample non-overlapping Wilson interval excludes p (informational, NOT leads unless listed above):")
    cnt = 0
    for H in HS:
        for v in VARS:
            for di, d in enumerate(DS):
                P = pooled[(H, v, di)]
                e = excl(P["full"][2], P["full"][1], pmodel(d))
                if e != 0:
                    cnt += 1
                    print(f"   POOLED H={H} {v} d={d:+.1f}: obs {P['full'][2]:.3f} vs p {pmodel(d):.3f} (n_eff {P['full'][1]:.1f}), halves {sym[excl(P['h1'][2], P['h1'][1], pmodel(d))]}/{sym[excl(P['h2'][2], P['h2'][1], pmodel(d))]}")
    if cnt == 0:
        print("   none among the pooled cells")
    print("Per-series cells whose full-sample non-overlapping Wilson interval excludes p (informational; halves signs shown):")
    cnt2 = 0
    for key, c in cells.items():
        if c is None:
            continue
        e = excl(c["full"][2], c["full"][1], c["p"])
        if e != 0:
            cnt2 += 1
            tk, H, v, di = key
            print(f"   {SHORT[tk]:6s} H={H:3d} {v} d={c['d']:+.1f}: obs {c['full'][2]:.3f} vs p {c['p']:.3f} (n_eff {c['full'][1]:.1f}), halves {sym[excl(c['h1'][2], c['h1'][1], c['p'])]}/{sym[excl(c['h2'][2], c['h2'][1], c['p'])]}")
    print(f"   {cnt2} of {sum(1 for c in cells.values() if c is not None)} per-series cells with data (about {0.05 * sum(1 for c in cells.values() if c is not None):.0f} expected by chance alone at 95%, before dependence between cells)")
    print("\nCaveats printed with the data: hourly highs/lows understate one-minute touches (observed touch freq is biased DOWN);"
          " the HH perp is not the venue's natgas (basis sd 338 bp): this calibrates the perp's own path only;"
          " trailing windows early in each series are cut (>=120 returns); data end 2026-12-24 19:00Z (holiday week not covered).")


if __name__ == "__main__":
    main()
