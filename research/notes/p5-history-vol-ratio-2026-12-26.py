#!/usr/bin/env python3
"""P5 (path and barrier) quant: ladder-implied vol / realised vol on Kalshi's own history (2026-08-22 .. 2026-12-19).

Run:  python3 -I research/notes/p5-history-vol-ratio-2026-12-26.py > research/notes/p5-history-vol-ratio-2026-12-26.out.txt

Read-only: it reads data/ through engine.panel and writes nothing. stdlib + numpy.

METHOD (fixed before any R was computed; see the .md note):
 1. one event = one close of one series (greater-than ladders only). Hourly history frames (panel.history_frames) at the hour
    ending closest to 24 h before the close (second horizon: 6 h before); a tie (closes at :30) takes the EARLIER hour.
    yb/ya of those frames are the CLOSING best bid/ask of that hour. A rung is usable when it has a bid > 0 and either no ask
    (mid := bid) or an uncrossed ask (mid := (bid+ask)/2) and 0.05 <= mid <= 0.95. At least 4 usable rungs, and (guard fixed
    in advance) a spread of mids of at least 0.25, else the event is skipped.
 2. least squares on mids (probability scale) of P(S_T>K) = N((ln(S0/K) - 0.5 s^2 T)/(s sqrt T)), S0 and s free, T = (close - frame ts)/365 d.
 3. realised vol, calendar time: sqrt(sum r^2 / sum dt), dt in years of 365 d.
      prints : returns between consecutive settlement prints of the underlying (daily and weekly series merged by close time), trailing
               10 returns ending with the last print whose settle ts <= frame ts. Fri->Mon counts as 3 days of dt.
      perp   : hourly perp candle closes in (frame - 14 d, frame], frozen candles (o=h=l=c or volume 0) dropped, returns between
               consecutive remaining closes with dt = the actual elapsed time (a closed weekend is in dt), >= 150 returns.
      primary realised = perp where it exists at the frame time, else prints.
      forward realised (labelled FWD): prints = the 10 returns INTO this event's print and the next 9 prints; perp = the 14 days after the frame.
 4. R = s_implied / realised. Per underlying and pooled: median/mean R over events, geometric mean over close-days, t of mean ln R across
    close-days (events of one close day averaged first, so nested rungs and D+W of one close are one bet), a Newey-West (5) t, halves, 6 h median.
"""
import math
import sys
import time
import collections
from pathlib import Path
from statistics import NormalDist, median

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
YEAR = 365 * 86400.0
UNDS = ["WTI", "BRENT", "GOLD", "SILVER", "COPPER", "NG"]
LABEL = {"WTI": "WTI", "BRENT": "Brent", "GOLD": "gold", "SILVER": "silver", "COPPER": "copper", "NG": "natgas"}
PERP = {"WTI": "KXWTIFUTURE", "BRENT": "KXBRENTFUTURE", "GOLD": "KXGOLDPERP", "SILVER": "KXSILVERPERP",
        "COPPER": "KXCOPPERPERP", "NG": "KXHHGASFUTURE"}
HORIZONS = {24: 24 * 3600, 6: 6 * 3600}
MIN_RUNGS, MIN_SPAN, LO, HI = 4, 0.25, 0.05, 0.95
TRAIL_PRINTS, PERP_WIN, PERP_MIN_RET = 10, 14 * 86400, 150
N = NormalDist()
HOLIDAY_ADJ = {"2026-09-04", "2026-09-07", "2026-09-08", "2026-11-25", "2026-11-26", "2026-11-27"}  # Labor Day, Thanksgiving +-1 d
TRIED = []


def tried(name):
    TRIED.append(name)


def utcdate(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def Phi(z):
    return np.array([0.5 * math.erfc(-x / math.sqrt(2.0)) for x in z])


# ------------------------------------------------------------------------------ the fit
def _sse(par, lnK, p, T):
    c, ls = par
    s = math.exp(ls)
    if not (0.003 < s < 6.0):
        return 1e9
    st = s * math.sqrt(T)
    z = (c - lnK - 0.5 * s * s * T) / st
    return float(np.sum((Phi(z) - p) ** 2))


def _nm(f, x0, step, iters=600, tol=1e-13):
    n = len(x0)
    pts = [np.array(x0, float)]
    for i in range(n):
        q = np.array(x0, float)
        q[i] += step[i]
        pts.append(q)
    vals = [f(q) for q in pts]
    for _ in range(iters):
        o = np.argsort(vals)
        pts = [pts[i] for i in o]
        vals = [vals[i] for i in o]
        if abs(vals[-1] - vals[0]) < tol and np.max(np.abs(pts[-1] - pts[0])) < 1e-9:
            break
        cen = np.mean(pts[:-1], axis=0)
        xr = cen + (cen - pts[-1])
        fr = f(xr)
        if fr < vals[0]:
            xe = cen + 2 * (cen - pts[-1])
            fe = f(xe)
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
        else:
            xc = cen + 0.5 * ((xr if fr < vals[-1] else pts[-1]) - cen)
            fc = f(xc)
            if fc < min(fr, vals[-1]):
                pts[-1], vals[-1] = xc, fc
            else:
                for i in range(1, n + 1):
                    pts[i] = pts[0] + 0.5 * (pts[i] - pts[0])
                    vals[i] = f(pts[i])
    i = int(np.argmin(vals))
    return pts[i], vals[i]


def fit_ladder(K, mid, T):
    """-> (S0, s, rmse) or None. Three starts (probit regression, and two fixed vols), best SSE kept."""
    K = np.array(K, float)
    p = np.array(mid, float)
    lnK = np.log(K)
    starts = []
    z = np.array([N.inv_cdf(min(max(x, 1e-4), 1 - 1e-4)) for x in p])
    A = np.vstack([np.ones_like(lnK), lnK - lnK.mean()]).T
    coef = np.linalg.lstsq(A, z, rcond=None)[0]
    a, b = coef[0], coef[1]
    if b < 0:
        stT = -1.0 / b
        s0 = stT / math.sqrt(T)
        c0 = lnK.mean() + (a + 0.5 * stT) * stT
        starts.append((c0, math.log(min(max(s0, 0.01), 5.0))))
    j = int(np.argmin(np.abs(p - 0.5)))
    for s0 in (0.15, 0.5):
        starts.append((float(lnK[j]), math.log(s0)))
    best = None
    for c0, ls0 in starts:
        x, v = _nm(lambda q: _sse(q, lnK, p, T), [c0, ls0], [0.02, 0.3])
        if best is None or v < best[1]:
            best = (x, v)
    x, v = best
    s = math.exp(x[1])
    if v >= 1e8 or not (0.006 < s < 5.5):
        return None
    return math.exp(x[0]), s, math.sqrt(v / len(p))


# ------------------------------------------------------------------------------ data
def load_events():
    hm = panel.history_markets(DATA)
    ev = {}
    for mid, r in hm.items():
        m = r["m"]
        if m.get("und") not in UNDS or (m.get("strike") or {}).get("type") != "greater":
            continue
        e = ev.setdefault(m["event"], {"id": m["event"], "und": m["und"], "series": m["series"], "close": m["close"], "rungs": {}})
        e["rungs"][m["strike"]["floor"]] = r
    return ev


def target_ts(close, lead):
    t = close - lead
    lo = math.floor(t / 3600.0) * 3600.0
    hi = lo + 3600.0
    return lo if (t - lo) <= (hi - t) else hi


def collect_quotes(events):
    want = collections.defaultdict(lambda: collections.defaultdict(set))   # ts -> event -> {h}
    for e in events.values():
        for h, lead in HORIZONS.items():
            want[target_ts(e["close"], lead)][e["id"]].add(h)
    got = collections.defaultdict(list)     # (event, h) -> [(K, yb, ya)]
    t0, t1 = min(want), max(want)
    nfr = 0
    for fr in panel.history_frames(DATA, start=t0, end=t1):
        w = want.get(fr["ts"])
        if not w:
            continue
        nfr += 1
        for m in fr["markets"]:
            hs = w.get(m.get("event"))
            if not hs or (m.get("strike") or {}).get("type") != "greater":
                continue
            for h in hs:
                got[(m["event"], h)].append((m["strike"]["floor"], m.get("yb"), m.get("ya"), fr["ts"]))
    return got, nfr


def usable(rows, two_sided_only=False):
    K, mid, n2 = [], [], 0
    for k, yb, ya, _ in rows:
        if yb is None or yb <= 0:
            continue
        if ya is None:
            if two_sided_only:
                continue
            md = yb
        else:
            if ya < yb:
                continue
            md = 0.5 * (yb + ya)
            n2 += 1
        if LO <= md <= HI:
            K.append(k)
            mid.append(md)
    return K, mid, n2


# ------------------------------------------------------------------------------ realised vol
def build_prints(events):
    pr = panel.prints(DATA)
    by = collections.defaultdict(dict)
    mism = 0
    for eid, p in pr.items():
        e = events.get(eid)
        if e is None or p.get("v") is None or p.get("ts") is None:
            continue
        cl = e["close"]
        cur = by[e["und"]].get(cl)
        if cur is None:
            by[e["und"]][cl] = (p["v"], p["ts"])
        elif abs(cur[0] - p["v"]) > 1e-9:
            mism += 1
    out = {u: sorted((cl, v, ts) for cl, (v, ts) in d.items()) for u, d in by.items()}
    return out, mism


def prints_vol(plist, i0, i1):
    """returns i0+1..i1 (inclusive) between consecutive prints of plist, calendar time."""
    ss = dd = 0.0
    n = 0
    for i in range(i0 + 1, i1 + 1):
        r = math.log(plist[i][1] / plist[i - 1][1])
        ss += r * r
        dd += (plist[i][0] - plist[i - 1][0]) / YEAR
        n += 1
    return (math.sqrt(ss / dd), n) if n and dd > 0 else (None, 0)


def trailing_prints(plist, ts):
    k = -1
    for i, (cl, v, pts) in enumerate(plist):
        if pts <= ts:
            k = i
    if k < TRAIL_PRINTS:
        return None, 0
    return prints_vol(plist, k - TRAIL_PRINTS, k)


def forward_prints(plist, close):
    idx = [i for i, x in enumerate(plist) if x[0] == close]
    if not idx or idx[0] < 1 or idx[0] + TRAIL_PRINTS - 1 >= len(plist):
        return None, 0
    return prints_vol(plist, idx[0] - 1, idx[0] + TRAIL_PRINTS - 1)


def live(c):
    return not (c[1] == c[2] == c[3] == c[4] or not c[5])


def perp_vol(rows, t0, t1):
    """candles with ts_end in (t0, t1], plus the last live candle at or before t0 as the base; frozen dropped."""
    base = None
    seq = []
    for c in rows:
        if c[0] <= t0:
            if live(c):
                base = c
        elif c[0] <= t1:
            if live(c):
                seq.append(c)
        else:
            break
    if base is None or not seq:
        return None, 0
    seq = [base] + seq
    ss = dd = 0.0
    for a, b in zip(seq, seq[1:]):
        r = math.log(b[4] / a[4])
        ss += r * r
        dd += (b[0] - a[0]) / YEAR
    n = len(seq) - 1
    return (math.sqrt(ss / dd), n) if n >= PERP_MIN_RET and dd > 0 else (None, n)


# ------------------------------------------------------------------------------ stats
def tstat(x):
    x = np.asarray(x, float)
    n = len(x)
    if n < 3:
        return None
    sd = x.std(ddof=1)
    return x.mean() / (sd / math.sqrt(n)) if sd > 0 else None


def nw_t(x, L=5):
    x = np.asarray(x, float)
    n = len(x)
    if n < 8:
        return None
    L = min(L, n // 4)
    u = x - x.mean()
    g0 = float(u @ u) / n
    v = g0
    for l in range(1, L + 1):
        gl = float(u[l:] @ u[:-l]) / n
        v += 2 * (1 - l / (L + 1)) * gl
    return x.mean() / math.sqrt(v / n) if v > 0 else None


def fmt(x, d=3):
    return "  -  " if x is None else f"{x:.{d}f}"


def by_day(recs):
    """recs: [{und,date,lnR}] -> {(und,date): mean lnR}"""
    acc = collections.defaultdict(list)
    for r in recs:
        acc[(r["und"], r["date"])].append(r["lnR"])
    return {k: float(np.mean(v)) for k, v in acc.items()}


def summarise(recs):
    """recs of one underlying (or pooled): dict of stats."""
    if not recs:
        return None
    Rs = [math.exp(r["lnR"]) for r in recs]
    days = by_day(recs)
    ordered = sorted(days.items(), key=lambda kv: kv[0][1])
    x = [v for _, v in ordered]
    # pooled across underlyings: cluster by calendar date (one market-wide shock = one bet)
    dd = collections.defaultdict(list)
    for (u, d), v in days.items():
        dd[d].append(v)
    cx = [float(np.mean(dd[d])) for d in sorted(dd)]
    units = sorted(set(u for u, _ in days))
    cl = cx if len(units) > 1 else x
    dates = sorted(dd) if len(units) > 1 else [d for (_, d), _ in ordered]
    half = len(cl) // 2
    h1, h2 = cl[:half], cl[half:]
    return {"n_ev": len(recs), "n_days": len(cl), "med": float(median(Rs)), "mean": float(np.mean(Rs)),
            "gm": math.exp(float(np.mean(cl))), "t": tstat(cl), "tnw": nw_t(cl),
            "h1n": len(h1), "h1": math.exp(float(np.mean(h1))) if h1 else None, "h2n": len(h2),
            "h2": math.exp(float(np.mean(h2))) if h2 else None,
            "h1t": tstat(h1), "h2t": tstat(h2), "cl": cl, "dates": dates, "se": float(np.std(cl, ddof=1) / math.sqrt(len(cl))) if len(cl) > 2 else None}


def table(title, recs_by_und, extra=None):
    tried(title)
    print(f"\n### {title}")
    hdr = f"{'und':7s} {'n_ev':>5s} {'n_day':>5s} {'medR':>6s} {'meanR':>6s} {'gmR':>6s} {'t':>6s} {'t_nw':>6s} | {'H1 n':>4s} {'H1 gmR':>7s} {'H1 t':>6s} | {'H2 n':>4s} {'H2 gmR':>7s} {'H2 t':>6s}"
    print(hdr)
    out = {}
    pooled = []
    for u in UNDS:
        r = recs_by_und.get(u, [])
        pooled += r
        s = summarise(r) if len(r) >= 3 else None
        out[u] = s
        if s is None:
            print(f"{LABEL[u]:7s} {len(r):5d}  too few usable events")
            continue
        print(f"{LABEL[u]:7s} {s['n_ev']:5d} {s['n_days']:5d} {fmt(s['med']):>6s} {fmt(s['mean']):>6s} {fmt(s['gm']):>6s} {fmt(s['t'],2):>6s} {fmt(s['tnw'],2):>6s} | {s['h1n']:4d} {fmt(s['h1']):>7s} {fmt(s['h1t'],2):>6s} | {s['h2n']:4d} {fmt(s['h2']):>7s} {fmt(s['h2t'],2):>6s}")
    s = summarise(pooled) if len(pooled) >= 3 else None
    out["POOL"] = s
    if s:
        print(f"{'POOLED':7s} {s['n_ev']:5d} {s['n_days']:5d} {fmt(s['med']):>6s} {fmt(s['mean']):>6s} {fmt(s['gm']):>6s} {fmt(s['t'],2):>6s} {fmt(s['tnw'],2):>6s} | {s['h1n']:4d} {fmt(s['h1']):>7s} {fmt(s['h1t'],2):>6s} | {s['h2n']:4d} {fmt(s['h2']):>7s} {fmt(s['h2t'],2):>6s}   (pooled clusters = calendar dates)")
    return out


def touch_cents(R, p):
    """YES touch price p at the market's own vol; price at realised vol = market vol / R (reflection, zero drift: 2*N(-b/(sigma sqrt T)),
    the barrier distance in market-vol units z = -N^-1(p/2) does not depend on T). Returns model price - market price."""
    z = -N.inv_cdf(p / 2.0)
    return 2.0 * N.cdf(-z * R) - p


def fee(p):
    return math.ceil(0.07 * p * (1 - p) * 100 - 1e-9)


# ------------------------------------------------------------------------------ main
def selftest():
    """noise-free ladder from known (S0, s, T) must be recovered by fit_ladder."""
    out = []
    for S0, s, T in ((100.0, 0.40, 1 / 365), (3.1, 0.65, 1 / 365), (4000.0, 0.22, 0.5 / 365), (80.0, 0.9, 1 / 365)):
        K = [S0 * math.exp(x * s * math.sqrt(T)) for x in (-1.6, -1.1, -0.7, -0.3, 0.0, 0.25, 0.6, 1.0, 1.5)]
        z = [(math.log(S0 / k) - 0.5 * s * s * T) / (s * math.sqrt(T)) for k in K]
        mid = [N.cdf(x) for x in z]
        f = fit_ladder(K, mid, T)
        out.append((S0, s, None if f is None else (round(f[0], 4), round(f[1], 4))))
        assert f is not None and abs(f[1] / s - 1) < 1e-3 and abs(f[0] / S0 - 1) < 1e-4, (S0, s, f)
    print("self-test (synthetic ladders, true S0 / s -> fitted):", out)


def main():
    print("P5 history vol ratio | data", DATA)
    selftest()
    events = load_events()
    cnt = collections.Counter((e["und"], e["series"]) for e in events.values())
    print("events (greater ladders, 6 underlyings):", len(events), dict(sorted(cnt.items())))
    print("KXWTIW is 'between' brackets (17 greater rungs in total, one per event): cannot be fitted with this method, not used.")
    got, nfr = collect_quotes(events)
    print("history frames read at target hours:", nfr)
    plist, mism = build_prints(events)
    print("print series:", {LABEL[u]: len(v) for u, v in plist.items()}, "| D/W print mismatches at the same close:", mism)
    pc = panel.perp_candles(DATA)
    for u in UNDS:
        r = pc.get(PERP[u]) or []
        print(f"perp {PERP[u]:14s} candles {len(r):4d}  {utcdate(r[0][0]) if r else '-'} .. {utcdate(r[-1][0]) if r else '-'}"
              f"  frozen {sum(1 for c in r if not live(c))}")
    # print-return outliers (rolls)
    print("largest |daily print return| per underlying (a roll or a data break would show here):")
    for u in UNDS:
        pl = plist[u]
        rr = sorted(((abs(math.log(b[1] / a[1])), utcdate(b[0]), b[1], a[1]) for a, b in zip(pl, pl[1:])), reverse=True)[:3]
        print("  ", LABEL[u], [(f"{x:.3f}", d, f"{vb}/{va}") for x, d, vb, va in rr])

    # ---- fits
    rows = []
    skips = collections.Counter()
    for variant, two in (("main", False), ("2sided", True)):
        for e in sorted(events.values(), key=lambda x: x["close"]):
            for h, lead in HORIZONS.items():
                q = got.get((e["id"], h), [])
                K, mid, n2 = usable(q, two)
                key = (e["und"], h, variant)
                if len(K) < MIN_RUNGS:
                    skips[key + ("<4 rungs",)] += 1
                    continue
                if max(mid) - min(mid) < MIN_SPAN:
                    skips[key + ("mid span<0.25",)] += 1
                    continue
                fts = q[0][3]
                T = (e["close"] - fts) / YEAR
                f = fit_ladder(K, mid, T)
                if f is None:
                    skips[key + ("fit failed",)] += 1
                    continue
                S0, s, rmse = f
                rows.append({"id": e["id"], "und": e["und"], "series": e["series"], "close": e["close"], "date": utcdate(e["close"]),
                             "h": h, "variant": variant, "fts": fts, "T": T, "nr": len(K), "n2": n2, "S0": S0, "s": s, "rmse": rmse,
                             "dow": time.gmtime(e["close"]).tm_wday})
    print("\nfits:", collections.Counter((r["variant"], r["h"]) for r in rows))
    print("skipped (und, horizon, variant, reason): count")
    for k, v in sorted(skips.items()):
        if k[2] == "main":
            print("  ", LABEL[k[0]], k[1:], v)
    main24 = [r for r in rows if r["variant"] == "main" and r["h"] == 24]
    print("main 24h fit quality: median rungs", median([r["nr"] for r in main24]), "median rmse", f"{median([r['rmse'] for r in main24]):.4f}",
          "| median implied vol by und:", {LABEL[u]: round(median([r['s'] for r in main24 if r['und'] == u]), 3) for u in UNDS if any(r['und'] == u for r in main24)})

    # ---- realised vol at the frame
    for r in rows:
        pl = plist[r["und"]]
        r["rv_pr"], r["n_pr"] = trailing_prints(pl, r["fts"])
        r["fw_pr"], _ = forward_prints(pl, r["close"])
        pcr = pc.get(PERP[r["und"]]) or []
        r["rv_pp"], r["n_pp"] = perp_vol(pcr, r["fts"] - PERP_WIN, r["fts"])
        r["fw_pp"], r["n_fpp"] = perp_vol(pcr, r["fts"], r["fts"] + PERP_WIN) if pcr and r["fts"] + PERP_WIN <= pcr[-1][0] else (None, 0)
        r["rv"] = r["rv_pp"] if r["rv_pp"] else r["rv_pr"]
        r["src"] = "perp" if r["rv_pp"] else ("prints" if r["rv_pr"] else None)
        # prior print sanity
        k = [i for i, x in enumerate(pl) if x[2] <= r["fts"]]
        r["prior"] = pl[k[-1]][1] if k else None
        own = [x for x in pl if x[0] == r["close"]]
        r["own"] = own[0][1] if own else None
        r["wk"] = "MON" if r["dow"] == 0 else ("FRI" if r["dow"] == 4 else "")
        r["hol"] = r["date"] in HOLIDAY_ADJ

    def recs(variant, h, rv_key, fn=None):
        out = collections.defaultdict(list)
        for r in rows:
            if r["variant"] != variant or r["h"] != h or not r.get(rv_key):
                continue
            if fn and not fn(r):
                continue
            out[r["und"]].append({"und": r["und"], "date": r["date"], "lnR": math.log(r["s"] / r[rv_key]), "r": r})
        return out

    print("\n===== PRIMARY: 24 h horizon, implied vs TRAILING realised (perp 14-day hourly where held, else trailing 10 prints) =====")
    A = table("A  24h  primary (trailing; perp where it exists else prints)", recs("main", 24, "rv"))
    cov = collections.Counter((r["und"], r["src"]) for r in main24 if r["src"])
    print("realised source of the primary events:", {f"{LABEL[u]}/{s}": n for (u, s), n in sorted(cov.items())})
    B = table("B  24h  trailing 10 PRINTS only (every underlying, whole sample)", recs("main", 24, "rv_pr"))
    C = table("C  24h  trailing 14-day PERP hourly only (perp history: WTI from 10-27, Brent 11-16, others 11-26 => events from ~11-10 / 11-30 / 12-10)", recs("main", 24, "rv_pp"))
    print("\n----- forward-realised versions, LABELLED FORWARD (look ahead by construction; not a signal) -----")
    D = table("D  24h  FWD realised, next 10 prints", recs("main", 24, "fw_pr"))
    E = table("E  24h  FWD realised, next 14 days of perp hourly", recs("main", 24, "fw_pp"))
    print("\n----- 6 h horizon -----")
    F = table("F  6h   primary (trailing; perp else prints)", recs("main", 6, "rv"))
    G = table("G  6h   trailing prints only", recs("main", 6, "rv_pr"))
    print("\n----- sensitivities -----")
    H = table("H  24h  primary, two-sided rungs only (no bid-only rungs)", recs("2sided", 24, "rv"))
    I = table("I  24h  primary, excluding Monday closes (24h frame on Sunday) and Labor Day / Thanksgiving +-1 day", recs("main", 24, "rv", lambda r: r["wk"] != "MON" and not r["hol"]))
    Jm = table("J  24h  primary, Monday closes only", recs("main", 24, "rv", lambda r: r["wk"] == "MON"))
    Kf = table("K  24h  primary, Friday closes only (includes the weekly)", recs("main", 24, "rv", lambda r: r["wk"] == "FRI"))
    Lh = table("L  24h  primary, holiday-adjacent closes only", recs("main", 24, "rv", lambda r: r["hol"]))
    print("\n----- POST-HOC fit-quality variants (added after seeing that natgas ladders fit badly; threshold 3c rms chosen as round number, not tuned) -----")
    Mq = table("M  24h  primary, only fits with rms error <= 0.03 (3c) on the mids", recs("main", 24, "rv", lambda r: r["rmse"] <= 0.03))
    M2 = table("N  24h  trailing PRINTS only, only fits with rms error <= 0.03", recs("main", 24, "rv_pr", lambda r: r["rmse"] <= 0.03))
    print("fits with rmse > 0.03 (dropped in M, N):", {LABEL[u]: f"{sum(1 for r in main24 if r['und']==u and r['rmse']>0.03)}/{sum(1 for r in main24 if r['und']==u)}" for u in UNDS})
    print("implied-vol outliers (s > 1.5) among 24h fits:", {LABEL[u]: sum(1 for r in main24 if r['und']==u and r['s']>1.5) for u in UNDS})

    # bias note: ln of a 10-return vol estimate is biased low by 0.5*(psi(5)+ln(2/10)) ~ -0.0517; 14-day hourly window: negligible
    psi5 = -0.5772156649 + sum(1.0 / k for k in range(1, 5))
    bias10 = 0.5 * (psi5 + math.log(2.0 / 10.0))
    print(f"\nbias of ln(realised) from a 10-return window (chi-square, 10 df): {bias10:+.4f}  => mean lnR from prints is biased UP by {-bias10:.4f} (R by {math.exp(-bias10)-1:+.1%}); ")
    print("table B geometric-mean R corrected for it (divide by exp(0.0517)):", {LABEL[u]: (round(B[u]['gm'] / math.exp(-bias10), 3) if B.get(u) else None) for u in UNDS}, "pooled", round(B["POOL"]["gm"] / math.exp(-bias10), 3) if B.get("POOL") else None)
    print("(the 14-day hourly window has ~300 returns, bias < 0.01; hourly vol also carries bid-ask bounce / stale closes, direction unknown)")

    # ---- sanity: centre vs prior print, and vs own print
    print("\n===== SANITY: fitted centre S0 (24h) vs the last print known at the frame, and vs the event's own print (look-ahead, diagnostic only) =====")
    print(f"{'und':7s} {'n':>4s} {'med ln(S0/prior)':>17s} {'med |.|':>9s} {'in s*sqrtT':>11s} | {'med ln(own/S0)':>15s} {'sd z=ln(own/S0)/(s sqrtT)':>26s}  (z sd ~ realised/implied, 1/R if both were exact)")
    tried("sanity centre vs prior/own print")
    for u in UNDS:
        rr = [r for r in main24 if r["und"] == u and r["prior"] and r["own"]]
        if len(rr) < 3:
            print(LABEL[u], "too few")
            continue
        d1 = [math.log(r["S0"] / r["prior"]) for r in rr]
        z1 = [math.log(r["S0"] / r["prior"]) / (r["s"] * math.sqrt(r["T"])) for r in rr]
        d2 = [math.log(r["own"] / r["S0"]) for r in rr]
        z2 = [math.log(r["own"] / r["S0"]) / (r["s"] * math.sqrt(r["T"])) for r in rr]
        print(f"{LABEL[u]:7s} {len(rr):4d} {median(d1):17.4f} {median([abs(x) for x in d1]):9.4f} {median([abs(x) for x in z1]):11.2f} | {median(d2):15.4f} {float(np.std(z2, ddof=1)):26.3f}")

    # ---- independent cross-checks of the realised-vol inputs
    print("\n===== CROSS-CHECK 1: perp hourly trailing vol vs trailing-prints vol, same frames (24h fits having both) =====")
    tried("cross-check perp vs prints realised")
    for u in UNDS:
        both = [(r["rv_pp"], r["rv_pr"]) for r in main24 if r["und"] == u and r["rv_pp"] and r["rv_pr"]]
        if both:
            print(f"{LABEL[u]:7s} n={len(both):3d} median perp {median([a for a,_ in both]):.3f}  median prints {median([b for _,b in both]):.3f}  median ratio perp/prints {median([a/b for a,b in both]):.2f}")
        else:
            print(f"{LABEL[u]:7s} none")
    print("(a ratio far above 1 = the hourly perp closes carry noise (thin book, bid-ask bounce) that the daily prints do not; then perp-based R is biased LOW)")
    print("\n===== CROSS-CHECK 2 (FORWARD, look-ahead, diagnostic only): Q = sqrt(mean z^2), z = ln(own print / fitted centre)/(s sqrt T), i.e. outcome dispersion / implied; Q<1 = ladder too wide, Q>1 = too narrow. =====")
    tried("cross-check outcome dispersion Q, 24h and 6h, all fits and rmse<=0.03")
    print(f"{'und':7s} | {'24h n':>5s} {'Q all':>6s} {'Q mad':>6s} {'n rmse<=.03':>11s} {'Q':>6s} | {'6h n':>5s} {'Q all':>6s} {'Q mad':>6s} {'n rmse<=.03':>11s} {'Q':>6s}")
    for u in UNDS:
        cells = []
        for h in (24, 6):
            rr = [r for r in rows if r["variant"] == "main" and r["h"] == h and r["und"] == u and r["own"]]
            for sub in (rr, [r for r in rr if r["rmse"] <= 0.03]):
                z = [math.log(r["own"] / r["S0"]) / (r["s"] * math.sqrt(r["T"])) for r in sub]
                if len(z) >= 3:
                    q = math.sqrt(float(np.mean(np.square(z))))
                    mad = 1.4826 * median([abs(x - median(z)) for x in z])
                    cells.append((len(z), q, mad))
                else:
                    cells.append((len(z), None, None))
        c = cells
        print(f"{LABEL[u]:7s} | {c[0][0]:5d} {fmt(c[0][1],2):>6s} {fmt(c[0][2],2):>6s} {c[1][0]:11d} {fmt(c[1][1],2):>6s} | {c[2][0]:5d} {fmt(c[2][1],2):>6s} {fmt(c[2][2],2):>6s} {c[3][0]:11d} {fmt(c[3][1],2):>6s}")
    print("(z includes the error of the fitted centre, which inflates Q a little; Q uses squares, so it weights the volatile days that the geometric-mean R down-weights)")

    # ---- weekend / holiday table of closes
    print("\n===== closes flagged (24h fits, primary): count by flag =====")
    for u in UNDS:
        rr = [r for r in main24 if r["und"] == u]
        print(f"{LABEL[u]:7s} n={len(rr):3d} Mon={sum(1 for r in rr if r['wk']=='MON'):2d} Fri={sum(1 for r in rr if r['wk']=='FRI'):2d} holiday-adj={sum(1 for r in rr if r['hol']):2d} dates={sorted(r['date'] for r in rr if r['hol'])}")

    # ---- implication for a touch model
    print("\n===== WHAT IT MEANS FOR A TOUCH MODEL =====")
    tried("touch-model translation of the table A and B pooled and per underlying")
    print("rule fixed in advance: R > 1.10 (or < 0.90), same sign in both halves, |t| > 2. Tested on table A (primary) and table B (prints, longest history); M and N are the post-hoc fit-quality versions.")
    for name, tab in (("A primary", A), ("B prints", B), ("M post-hoc", Mq), ("N post-hoc", M2)):
        for u in UNDS + ["POOL"]:
            s = tab.get(u)
            if not s:
                continue
            ok = ((s["gm"] > 1.10 and s["h1"] > 1.10 and s["h2"] > 1.10) or (s["gm"] < 0.90 and s["h1"] < 0.90 and s["h2"] < 0.90)) and s["t"] is not None and abs(s["t"]) > 2
            nwok = ok and s["tnw"] is not None and abs(s["tnw"]) > 2
            print(f"  {name:10s} {LABEL.get(u, 'POOLED'):7s} gmR {s['gm']:.3f}  H1 {fmt(s['h1'])} H2 {fmt(s['h2'])} t {fmt(s['t'],2)} t_nw {fmt(s['tnw'],2)}  -> {'CLEARS the rule' if ok else 'does not clear'}{' (also on t_nw)' if nwok else ''}")
    print("\nsize of the mispricing IF a ratio R were real (reflection touch price 2*N(-z*R); z in market-vol units, independent of the 5 days):")
    print("  R      |  YES 0.15 rung: model-market (c), taker fee (c) |  YES 0.30 rung: model-market (c), taker fee (c)")
    for R in (0.85, 0.90, 0.95, 1.00, 1.05, 1.10, 1.15, 1.20, 1.30):
        print(f"  {R:4.2f}   |  {touch_cents(R, 0.15)*100:+7.1f}  {fee(0.15):3d}                          |  {touch_cents(R, 0.30)*100:+7.1f}  {fee(0.30):3d}")
    pool = A.get("POOL")
    if pool and pool.get("se") is not None:
        lo, hi = math.exp(math.log(pool["gm"]) - 1.96 * pool["se"]), math.exp(math.log(pool["gm"]) + 1.96 * pool["se"])
        print(f"\npooled primary gmR {pool['gm']:.3f}, ~95% interval {lo:.3f} .. {hi:.3f} (date-clustered, no overlap adjustment):")
        for R in (lo, pool["gm"], hi):
            print(f"  R {R:.3f}: 0.15 rung {touch_cents(R, 0.15)*100:+.1f}c, 0.30 rung {touch_cents(R, 0.30)*100:+.1f}c")

    print("\n===== BOOKKEEPING =====")
    ncells = len(TRIED)
    print(f"tried: {ncells} reported tables/blocks (each x 6 underlyings + pool): {TRIED}")
    print("variants beyond the stated method: two-sided-only rungs (H), Mon/holiday exclusions and subsets (I, J, K, L), 6 h horizon (F, G, spec'd), forward realised (D, E, spec'd).")
    print("rung fits attempted:", len(rows), "| horizons 2 x rung filters 2 | the 0.25 mid-span guard and bid-only mid:=bid were fixed before any R was computed.")


if __name__ == "__main__":
    main()
