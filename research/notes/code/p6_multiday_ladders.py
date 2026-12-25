#!/usr/bin/env python3
"""P6 quant: the MULTI-DAY gold / silver ladders (KXGOLDW, KXSILVERW weekly; KXGOLDMON, KXSILVERMON month-end Dec-31 17:00 ET;
KXGOLDDIRY year-end Dec-31 H1700) measured against the perp ref of the SAME snapshot.  MEASUREMENT ONLY: reads data/, writes nothing.

Rerun (repo root; numpy + scipy only; deterministic, no randomness; ~1 min):
    python3 -I research/notes/code/p6_multiday_ladders.py > research/notes/code/p6_multiday_ladders.out.txt

Inputs (read-only): data/snaps/*/*.json.gz (every frame), data/cache/perp_candles.json (hourly candles, ts = candle END),
data/meta/perp_bars.json (engine hourly marks; used only AFTER the last candle, as ctx.perp_hist does), data/meta/settled.json.
EXTERNAL inputs (not in the ledger; flagged where used): the 4 public get_market reads in EXTERNAL_RESULTS below.
No path/touch (HIGHM/LOWM) fit is done here: terminal-lognormal pricing does not apply (section 6 gives only a reflection bound).

Definitions fixed BEFORE looking at any outcome (none is tuned on outcomes):
  * Clock: trading hours = calendar hours minus the weekend closure Fri 22:00Z - Sun 23:00Z (the bot's closed_seconds). Holiday gap
    (flagged, NOT removed from the primary clock): HOL = 2026-12-24 18:30Z (CME early close) to 2026-12-25 22:00Z.  Frames inside the
    closure or HOL are 'not live' (the perp ref is frozen or near-frozen) and are excluded from the live statistics; section 2 reports
    the holiday-clock sensitivity for the Dec-31 ladders.
  * Spot = perps['P:KXGOLDPERP'|'P:KXSILVERPERP'].ref / cs of the SAME frame (cs 0.001 gold, 0.1 silver).
  * Rungs used in a fit: strike type 'greater', both yes bid and ask quoted, ask >= bid, ask-bid <= 0.10, mid in [0.02, 0.98].
    P(YES) = Phi((ln(L/K) - sd^2/2)/sd), sd = sigma*sqrt(h/8760) (zero drift, h = trading hours from the frame to the close).
  * Fit A (IV):   L = ref, sigma free, least squares on mids, n >= 3 rungs.
    Fit B (offset): sigma = trailing-7d realised vol (knowable at the frame), L free: offset_B = L - ref, n >= 3.
    Fit C (joint):  L and sigma both free, n >= 5 (weakly identified at short tenor; reported as a cross-check only).
    Resolution of the level: sqrt(sum J_i^2 s_i^2)/sum J_i^2 with J_i = dP_i/dL and s_i = (ask_i-bid_i)/sqrt(12) (a uniform-in-spread
    quote-noise ASSUMPTION, not a measurement).
  * RV: close-to-close log returns of consecutive hourly closes (candle closes with ts <= frame ts, then engine hourly marks after the
    last candle), hours outside the closure only, zero-mean, annualised sqrt(mean r^2 * 8760); trailing 7/14/30 days ending at the frame.
    The candle file starts 2026-11-25 01:00Z so the 30d window is partial (<30 d) until 2026-12-25: its coverage is printed.
  * Census edge rule: fair - ask > taker_fee(ask) + (ask-bid)/2 per contract, fee = ceil(7 p(1-p) 100)/100/100 (100-lot, engine/fees.py,
    multiplier 1.0 for all these series).  Variants of 'fair': 7d = P at the 7d vol; lit = literal reading of the brief (YES side at the
    LOWEST of 7/14/30d vol, NO side at the 1 - P(YES) of the HIGHEST vol); worst = min over the three vols of the side's own fair.
  * Outcomes: settled.json first, then EXTERNAL_RESULTS.  Because strikes are adjacent, monotonicity (YES at K <=> S* > K) fixes every
    other rung of the event from two direct reads; those are labelled INFERRED.
"""
import bisect
import collections
import datetime as dt
import glob
import gzip
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.special import ndtr

ROOT = Path(__file__).resolve().parents[3]
UTC = dt.timezone.utc
HRS_YR = 8760.0
SERIES = {"KXGOLDW": ("KXGOLDPERP", 0.001), "KXSILVERW": ("KXSILVERPERP", 0.1), "KXGOLDMON": ("KXGOLDPERP", 0.001),
          "KXSILVERMON": ("KXSILVERPERP", 0.1), "KXGOLDDIRY": ("KXGOLDPERP", 0.001)}
PATHS = ("KXGOLDHIGHM", "KXGOLDLOWM", "KXSILVERHIGHM", "KXSILVERLOWM")
BUCKETS = [("<6", 0.0, 6.0), ("6-24", 6.0, 24.0), ("24-72", 24.0, 72.0), (">72", 72.0, 1e9)]
ZONES = [("<=0.10", 0.0, 0.10), ("0.10-0.90", 0.10, 0.90), (">=0.90", 0.90, 1.0)]
MAX_SPREAD, MID_LO, MID_HI = 0.10, 0.02, 0.98
HOL = (dt.datetime(2026, 12, 24, 18, 30, tzinfo=UTC).timestamp(), dt.datetime(2026, 12, 25, 22, 0, tzinfo=UTC).timestamp())
# EXTERNAL: public Kalshi get_market (field `result`, status 'finalized'), fetched 2026-12-25T02:54:00Z, 4 calls total.
EXTERNAL_RESULTS = {"KXGOLDW-26DEC2413-T3622.99": 1, "KXGOLDW-26DEC2413-T3642.99": 0,
                    "KXSILVERW-26DEC2413-T41.99": 1, "KXSILVERW-26DEC2413-T42.99": 0}


def T(x):
    return dt.datetime.fromtimestamp(x, UTC).strftime("%m-%d %H:%MZ")


# ------------------------------------------------------------------ clock
def closed_seconds(a, b):
    """verbatim from the bot: seconds in [a, b] inside the weekend closure Fri 22:00 - Sun 23:00 UTC."""
    if b <= a:
        return 0.0
    wk, mon0 = 7 * 86400.0, 4 * 86400.0
    w = math.floor((a - mon0) / wk) - 1
    total = 0.0
    for _ in range(60):
        s = mon0 + w * wk + 4 * 86400 + 22 * 3600
        e = mon0 + w * wk + 6 * 86400 + 23 * 3600
        if s >= b:
            break
        total += max(0.0, min(b, e) - max(a, s))
        w += 1
    return total


def hol_seconds(a, b):
    """seconds of [a,b] inside HOL that are not already weekend-closed (HOL ends 22:00Z Fri = weekend start, so no overlap)."""
    return max(0.0, min(b, HOL[1]) - max(a, HOL[0]))


def trade_h(a, b, hol=False):
    return (b - a - closed_seconds(a, b) - (hol_seconds(a, b) if hol else 0.0)) / 3600.0


def pct(x, q):
    return float(np.percentile(x, q)) if len(x) else float("nan")


def fmt(x, n=3):
    return "n/a" if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))) else ("%." + str(n) + "f") % x


def in_zone(a, zn):
    return a <= 0.10 if zn == "<=0.10" else (a >= 0.90 if zn == ">=0.90" else 0.10 < a < 0.90)


def bucket_of(h):
    for nm, lo, hi in BUCKETS:
        if lo <= h < hi:
            return nm
    return None


# ------------------------------------------------------------------ perp hourly series and RV
class Perp:
    def __init__(self, tk, candles, bars):
        s = [(r[0], r[4]) for r in candles if r[4] is not None]
        last = s[-1][0]
        self.last_candle = last
        self.start = s[0][0]
        s += [(r[0], r[1]) for r in bars if r[0] > last + 3500 and r[1] is not None and int(r[0]) % 3600 == 0]
        s.sort()
        self.t1, self.r2, self.r2h = [], [], []   # r2h: also drops hours that overlap HOL
        for (t0, a), (t1, b) in zip(s, s[1:]):
            if t1 - t0 != 3600 or not (a > 0 and b > 0) or closed_seconds(t0, t1) > 0:
                continue
            self.t1.append(t1)
            self.r2.append(math.log(b / a) ** 2)
            self.r2h.append(None if hol_seconds(t0, t1) > 0 else math.log(b / a) ** 2)
        self.t1 = np.array(self.t1)
        self.r2 = np.array(self.r2)
        self.r2h_ok = np.array([x is not None for x in self.r2h])
        self.r2h = np.array([0.0 if x is None else x for x in self.r2h])
        self.c_r2 = np.concatenate([[0.0], np.cumsum(self.r2)])
        self.c_h = np.concatenate([[0.0], np.cumsum(self.r2h)])
        self.c_hn = np.concatenate([[0.0], np.cumsum(self.r2h_ok.astype(float))])

    def rv(self, Tm, days, hol=False):
        """(annualised vol, n hourly returns, coverage = n / trading hours in the window)."""
        i1 = int(np.searchsorted(self.t1, Tm, side="right"))
        i0 = int(np.searchsorted(self.t1, Tm - days * 86400.0, side="right"))
        if hol:
            n = self.c_hn[i1] - self.c_hn[i0]
            ss = self.c_h[i1] - self.c_h[i0]
        else:
            n = i1 - i0
            ss = self.c_r2[i1] - self.c_r2[i0]
        if n < 24:
            return float("nan"), int(n), 0.0
        w0 = max(Tm - days * 86400.0, self.start)
        cov = n / max(1.0, trade_h(w0, Tm, hol))
        return math.sqrt(ss / n * HRS_YR), int(n), cov


# ------------------------------------------------------------------ model
def p_yes(L, K, sd):
    return ndtr((np.log(L / K) - 0.5 * sd * sd) / sd)


def fee100(p):
    raw = 0.07 * 100 * max(0.0, p * (1 - p))
    return math.ceil(raw * 100.0 - 1e-9) / 100.0 / 100.0 if raw > 0 else 0.0


def fit_sigma(L, K, Pm, h):
    g = np.geomspace(0.02, 3.0, 300)
    sse = np.array([np.sum((p_yes(L, K, s * math.sqrt(h / HRS_YR)) - Pm) ** 2) for s in g])
    i = int(np.argmin(sse))
    lo, hi = g[max(i - 1, 0)], g[min(i + 1, len(g) - 1)]
    r = minimize_scalar(lambda s: float(np.sum((p_yes(L, K, s * math.sqrt(h / HRS_YR)) - Pm) ** 2)), bounds=(lo, hi), method="bounded",
                        options={"xatol": 1e-7})
    return float(r.x), math.sqrt(r.fun / len(K)), (i == 0 or i == len(g) - 1)


def fit_level(S, K, Pm, h, sigma):
    sd = sigma * math.sqrt(h / HRS_YR)
    hw = max(0.03, 3.0 * sd)
    g = S * np.linspace(1 - hw, 1 + hw, 801)
    sse = np.array([np.sum((p_yes(L, K, sd) - Pm) ** 2) for L in g])
    i = int(np.argmin(sse))
    lo, hi = g[max(i - 1, 0)], g[min(i + 1, len(g) - 1)]
    r = minimize_scalar(lambda L: float(np.sum((p_yes(L, K, sd) - Pm) ** 2)), bounds=(lo, hi), method="bounded", options={"xatol": 1e-6})
    return float(r.x), math.sqrt(r.fun / len(K)), (i == 0 or i == len(g) - 1)


def fit_joint(S, K, Pm, h):
    def sse(x):
        L, s = S * math.exp(x[0]), math.exp(x[1])
        return float(np.sum((p_yes(L, K, s * math.sqrt(h / HRS_YR)) - Pm) ** 2))
    best = None
    for lx in np.linspace(-0.03, 0.03, 25):
        for ls in np.log(np.geomspace(0.05, 2.0, 30)):
            v = sse((lx, ls))
            if best is None or v < best[0]:
                best = (v, lx, ls)
    r = minimize(sse, [best[1], best[2]], method="Nelder-Mead", options={"xatol": 1e-7, "fatol": 1e-12, "maxiter": 2000})
    return S * math.exp(r.x[0]), math.exp(r.x[1]), math.sqrt(r.fun / len(K))


def level_resolution(L, K, h, sigma, spreads):
    sd = sigma * math.sqrt(h / HRS_YR)
    d = (np.log(L / K) - 0.5 * sd * sd) / sd
    J = np.exp(-0.5 * d * d) / math.sqrt(2 * math.pi) / (L * sd)
    s = spreads / math.sqrt(12.0)
    return math.sqrt(float(np.sum(J ** 2 * s ** 2))) / float(np.sum(J ** 2))


# ------------------------------------------------------------------ load
def load():
    frames = [json.load(gzip.open(f, "rt")) for f in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz")))]
    cd = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"]
    bars = json.load(open(ROOT / "data/meta/perp_bars.json"))
    perps = {tk: Perp(tk, cd[tk], bars[tk]) for tk in ("KXGOLDPERP", "KXSILVERPERP")}
    settled = json.load(open(ROOT / "data/meta/settled.json"))
    return frames, perps, settled, cd, bars


def event_rungs(fr, series, close):
    out = []
    for m in fr["markets"]:
        if m["series"] != series or m["close"] != close or (m.get("strike") or {}).get("type") != "greater" or m.get("status") != "active":
            continue
        out.append(dict(K=m["strike"]["floor"], yb=m.get("yb"), ya=m.get("ya"), id=m["id"]))
    return sorted(out, key=lambda r: r["K"])


def sides(r):
    """(side, ask, bid) for YES and NO from the same YES quotes: NO ask = 1 - yes bid, NO bid = 1 - yes ask."""
    yb, ya = r["yb"], r["ya"]
    y = ("Y", ya, yb if yb is not None else 0.0) if ya is not None else None
    n = ("N", 1.0 - yb, (1.0 - ya) if ya is not None else 0.0) if yb is not None else None
    return [x for x in (y, n) if x is not None]


# ------------------------------------------------------------------ main computation
def main():
    frames, perps, settled, cd, bars = load()
    ts_all = [f["ts"] for f in frames]
    print("# P6 multi-day gold / silver ladders: measurement output (p6_multiday_ladders.py)\n")
    print(f"frames: {len(frames)} from {T(ts_all[0])} to {T(ts_all[-1])}; candle file ends {T(perps['KXGOLDPERP'].last_candle)} and starts "
          f"{T(perps['KXGOLDPERP'].start)}; bars stitched after the last candle; HOL window {T(HOL[0])} - {T(HOL[1])}")
    # consistency of the candle close and the engine mark on the overlap (diagnostic)
    for tk in perps:
        cmap = {r[0]: r[4] for r in cd[tk]}
        d = [abs(math.log(r[1] / cmap[r[0]])) * 1e4 for r in bars[tk] if r[0] in cmap and r[1] and cmap[r[0]]]
        print(f"candle-close vs engine-bar r[1] on the overlap, {tk}: n={len(d)}, median |diff| {fmt(pct(d,50),2)} bps, p95 {fmt(pct(d,95),2)} bps")
    # ---------------- per-frame records
    recs = []      # one per (frame, event) with a fit attempt
    census = []    # one per (frame, event, rung-side)
    ev_info = {}
    for fi, fr in enumerate(frames):
        Tm = fr["ts"]
        in_clos = closed_seconds(Tm, Tm + 1.0) > 0
        in_hol = HOL[0] <= Tm < HOL[1]
        live = not in_clos and not in_hol
        for series, (ptk, cs) in SERIES.items():
            closes = sorted({m["close"] for m in fr["markets"] if m["series"] == series})
            for close in closes:
                if close <= Tm:
                    continue
                rungs = event_rungs(fr, series, close)
                if not rungs:
                    continue
                pk = fr["perps"]["P:" + ptk]
                S = pk["ref"] / cs
                h = trade_h(Tm, close)
                hh = trade_h(Tm, close, hol=True)
                ev_info[(series, close)] = ev_info.get((series, close), 0) + 1
                rv = {d: perps[ptk].rv(Tm, d) for d in (7, 14, 30)}
                rvh = {d: perps[ptk].rv(Tm, d, hol=True) for d in (7, 14, 30)}
                rec = dict(series=series, close=close, fi=fi, ts=Tm, live=live, closed=in_clos, hol=in_hol, S=S, h=h, hh=hh,
                           b=bucket_of(h), rv7=rv[7][0], rv14=rv[14][0], rv30=rv[30][0], cov30=rv[30][2], n7=rv[7][1],
                           rv7h=rvh[7][0], iv=None, offB=None, offC=None, ivC=None, res=None, nr=0, rmse=None, spacing=None, edge_sat=False)
                # fit rungs
                fr_rungs = [r for r in rungs if r["yb"] is not None and r["ya"] is not None and r["ya"] >= r["yb"]
                            and r["ya"] - r["yb"] <= MAX_SPREAD and MID_LO <= (r["ya"] + r["yb"]) / 2 <= MID_HI]
                rec["nr"] = len(fr_rungs)
                if h > 0.05 and len(fr_rungs) >= 3:
                    K = np.array([r["K"] for r in fr_rungs])
                    Pm = np.array([(r["ya"] + r["yb"]) / 2 for r in fr_rungs])
                    sp = np.array([r["ya"] - r["yb"] for r in fr_rungs])
                    sA, rmA, satA = fit_sigma(S, K, Pm, h)
                    rec.update(iv=sA, rmse=rmA, edge_sat=satA)
                    Ks = [r["K"] for r in rungs]
                    rec["spacing"] = float(np.median(np.diff(Ks))) if len(Ks) > 1 else None
                    if not math.isnan(rec["rv7"]):
                        Lb, rmB, satB = fit_level(S, K, Pm, h, rec["rv7"])
                        rec.update(offB=(Lb - S) * 1.0, res=level_resolution(Lb, K, h, rec["rv7"], sp), satB=satB)
                    if len(fr_rungs) >= 5:
                        Lc, sc, rmc = fit_joint(S, K, Pm, h)
                        rec.update(offC=Lc - S, ivC=sc)
                recs.append(rec)
                # census rung-sides (all quoted rungs, not only the fit set)
                if h > 0.05 and not any(math.isnan(rv[d][0]) for d in (7, 14, 30)):
                    vols = [rv[7][0], rv[14][0], rv[30][0]]
                    for r in rungs:
                        Py = [float(p_yes(S, r["K"], v * math.sqrt(h / HRS_YR))) for v in vols]
                        for side, ask, bid in sides(r):
                            if not (0.01 <= ask <= 0.99):
                                continue
                            if side == "Y":
                                f7, flit, fw = Py[0], Py[int(np.argmin(vols))], min(Py)
                            else:
                                f7, flit, fw = 1 - Py[0], 1 - Py[int(np.argmax(vols))], 1 - max(Py)
                            cost = ask + fee100(ask)
                            hs = (ask - bid) / 2.0
                            census.append(dict(series=series, close=close, fi=fi, ts=Tm, live=live, b=bucket_of(h), K=r["K"], side=side,
                                               ask=ask, bid=bid, cost=cost, hs=hs, f7=f7, flit=flit, fw=fw, mid=(r["yb"] + r["ya"]) / 2
                                               if r["yb"] is not None and r["ya"] is not None else None, Py7=Py[0], h=h, S=S,
                                               rv7=vols[0], iv=rec["iv"]))
    close_of = {k: T(k[1]) for k in ev_info}
    print("\n## 0. What the ledger holds (frames per event; closes)\n")
    print("| series | event close | frames carrying it | live frames (outside closure/HOL) | closed before last frame |")
    print("|---|---|---|---|---|")
    for (series, close), n in sorted(ev_info.items()):
        nl = sum(1 for r in recs if r["series"] == series and r["close"] == close and r["live"])
        print(f"| {series} | {close_of[(series, close)]} | {n} | {nl} | {'yes' if close <= ts_all[-1] else 'no'} |")
    pt = collections.Counter()
    for fr in frames:
        for m in fr["markets"]:
            if m["series"] in PATHS:
                pt[m["series"]] += 1
    print(f"\npath/touch series in the ledger (market-frame counts): {dict(pt)}\n")

    # ---------------- 1. IV by tenor bucket
    live = [r for r in recs if r["live"]]
    print("## 1. Ladder-implied vol (fit A, L = ref) vs realised trading-hour vol of the perp, by series and tenor bucket (live frames)\n")
    print("Annualised on the 8760 trading-hour year; IV/RV = fit A vol over the trailing 7/14/30d vol; cells show median [p10, p90] over frames. "
          "'events' = distinct closes in the bucket (= independent settle clusters); 'frames' are overlapping looks at those events.\n")
    print("| series | bucket (trading h) | frames fit / live | events | rungs med | IV med [p10,p90] | RV7 med | IV/RV7 med [p10,p90] | IV/RV14 med [p10,p90] | IV/RV30 med [p10,p90] | rmse c med | IV at grid edge |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    ivtab = {}
    for series in SERIES:
        for bn, lo, hi in BUCKETS:
            inb = [r for r in live if r["series"] == series and r["b"] == bn]
            fit = [r for r in inb if r["iv"] is not None]
            if not inb:
                continue
            ev = len({r["close"] for r in fit})
            row = [series, bn, f"{len(fit)} / {len(inb)}", str(ev)]
            if not fit:
                print("| " + " | ".join(row + ["n/a"] * 8) + " |")
                continue
            iv = [r["iv"] for r in fit]
            def rat(key):
                x = [r["iv"] / r[key] for r in fit if r[key] and not math.isnan(r[key])]
                return x
            cells = []
            for key in ("rv7", "rv14", "rv30"):
                x = rat(key)
                cells.append(f"{fmt(pct(x,50),2)} [{fmt(pct(x,10),2)}, {fmt(pct(x,90),2)}]")
            ivtab[(series, bn)] = dict(iv=pct(iv, 50), r7=rat("rv7"), r14=rat("rv14"), r30=rat("rv30"), n=len(fit))
            print("| " + " | ".join(row + [str(int(pct([r["nr"] for r in fit], 50))), f"{fmt(pct(iv,50))} [{fmt(pct(iv,10))}, {fmt(pct(iv,90))}]",
                                           fmt(pct([r["rv7"] for r in fit], 50)), *cells, fmt(100 * pct([r["rmse"] for r in fit], 50), 2),
                                           str(sum(r["edge_sat"] for r in fit))]) + " |")
    print("\nRV windows: 30d coverage (hours used / trading hours in the window) over the live frames of each series; <0.9 means a partial window.\n")
    for series in SERIES:
        c = [r["cov30"] for r in live if r["series"] == series]
        print(f"- {series}: 30d coverage min {fmt(min(c),2)} median {fmt(pct(c,50),2)} max {fmt(max(c),2)}; frames with coverage<0.9: {sum(1 for x in c if x < 0.9)} of {len(c)}")
    # time-split inside weekly >72 and 24-72 (is the ratio persistent across the event?)
    print("\n### 1b. Within-event time split (weekly, IV/RV7 by UTC calendar day of the frame; live fit frames) - the same event seen on different days, NOT independent\n")
    print("| series | day (UTC) | frames | median hours-to-close | IV med | RV7 med | IV/RV7 med |")
    print("|---|---|---|---|---|---|---|")
    for series in ("KXGOLDW", "KXSILVERW", "KXGOLDMON", "KXSILVERMON", "KXGOLDDIRY"):
        days = sorted({dt.datetime.fromtimestamp(r["ts"], UTC).strftime("%m-%d") for r in live if r["series"] == series and r["iv"] is not None})
        for d in days:
            x = [r for r in live if r["series"] == series and r["iv"] is not None and dt.datetime.fromtimestamp(r["ts"], UTC).strftime("%m-%d") == d]
            print(f"| {series} | {d} | {len(x)} | {fmt(pct([r['h'] for r in x],50),1)} | {fmt(pct([r['iv'] for r in x],50))} | "
                  f"{fmt(pct([r['rv7'] for r in x],50))} | {fmt(pct([r['iv']/r['rv7'] for r in x],50),2)} |")
    # holiday sensitivity for Dec-31 ladders
    print("\n### 1c. Holiday sensitivity (Dec-31 ladders, live frames): remove HOL hours from the horizon and from the RV window\n")
    print("sd is pinned by the fit, so sigma_hol = sigma * sqrt(h / h_hol).\n")
    print("| series | frames | median h | median h without HOL | IV primary | IV without HOL | RV7 primary | RV7 without HOL | IV/RV7 primary | IV/RV7 without HOL |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for series in ("KXGOLDMON", "KXSILVERMON", "KXGOLDDIRY"):
        x = [r for r in live if r["series"] == series and r["iv"] is not None and not math.isnan(r["rv7h"])]
        if not x:
            continue
        ivh = [r["iv"] * math.sqrt(r["h"] / r["hh"]) for r in x]
        print(f"| {series} | {len(x)} | {fmt(pct([r['h'] for r in x],50),1)} | {fmt(pct([r['hh'] for r in x],50),1)} | {fmt(pct([r['iv'] for r in x],50))} | "
              f"{fmt(pct(ivh,50))} | {fmt(pct([r['rv7'] for r in x],50))} | {fmt(pct([r['rv7h'] for r in x],50))} | "
              f"{fmt(pct([r['iv']/r['rv7'] for r in x],50),2)} | {fmt(pct([a/r['rv7h'] for a, r in zip(ivh, x)],50),2)} |")
    nclosed = [r for r in recs if r["closed"]]
    xs = [r for r in nclosed if r["iv"] is not None]
    print(f"\nFrames inside the weekend closure (ref frozen/near-frozen; excluded above): {len(nclosed)} event-frames, {len(xs)} with a fit; "
          f"median IV/RV7 there {fmt(pct([r['iv']/r['rv7'] for r in xs],50),2)} (all five series pooled).")

    # ---------------- 2. level offset
    print("\n## 2. The ladder's own level offset (fit level - perp ref, dollars per oz, same snapshot), by tenor (live frames)\n")
    print("Fit B: sigma fixed at trailing 7d RV, L free. Fit C: L and sigma free (n >= 5 rungs). 'resolution' is the quote-noise-implied "
          "1-sd error of L (assumption: noise uniform across each rung's bid-ask). 'spacing' = median strike spacing of the event.\n")
    print("| series | bucket | frames B / C | offset B med [p10,p90] $ | share B>0 | offset C med [p10,p90] $ | IV C med | quote-noise resolution med $ | empirical scatter sd $ = (p90-p10)/2.56 | spacing $ | spacing / empirical sd | ref-level $ |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for series in SERIES:
        for bn, lo, hi in BUCKETS:
            x = [r for r in live if r["series"] == series and r["b"] == bn and r["offB"] is not None]
            if not x:
                continue
            c = [r for r in x if r["offC"] is not None]
            ob = [r["offB"] for r in x]
            oc = [r["offC"] for r in c]
            res = pct([r["res"] for r in x], 50)
            spc = pct([r["spacing"] for r in x], 50)
            print(f"| {series} | {bn} | {len(x)} / {len(c)} | {fmt(pct(ob,50),2)} [{fmt(pct(ob,10),2)}, {fmt(pct(ob,90),2)}] | "
                  f"{fmt(sum(1 for v in ob if v>0)/len(ob),2)} | {fmt(pct(oc,50),2)} [{fmt(pct(oc,10),2)}, {fmt(pct(oc,90),2)}] | "
                  f"{fmt(pct([r['ivC'] for r in c],50))} | {fmt(res,2)} | {fmt((pct(ob,90)-pct(ob,10))/2.56,2)} | {fmt(spc,2)} | {fmt(spc/max(1e-9,(pct(ob,90)-pct(ob,10))/2.56),1)} | {fmt(pct([r['S'] for r in x],50),2)} |")
    print("\nFor scale (not a result): the offset is in the units of the underlying; gold $ per oz, silver $ per oz. 1 bp of ref = "
          "$0.36 on gold ($3,640) and $0.0043 on silver ($42.6).")

    # ---------------- 3. census
    print("\n## 3. Model-edge census: share of rung-sides (every quoted rung, YES side and NO side, taker at the touch) whose lognormal fair beats "
          "ask + fee + half-spread\n")
    print("Fair variants: 7d = vol is the trailing 7d RV; lit = YES side at the lowest of 7/14/30d vol, NO side at the highest (the brief's wording); "
          "worst = min over the three vols of the side's own fair (the conservative reading). Frames are 30 min apart and overlap in "
          "horizon, so counts are rung-side-FRAMES of ONE event per series, not independent trials. Live frames only.\n")
    live_c = [c for c in census if c["live"]]
    print("| series | bucket | zone (side ask) | rung-side-frames | share 7d | share lit | share worst | of 7d-flagged: share YES side | mean 7d edge net c (flagged) | events |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    def edge(c, k):
        return c[k] - c["cost"] - c["hs"]
    rows = []
    for series in SERIES:
        for bn, _, _ in BUCKETS:
            for zn, zlo, zhi in ZONES:
                x = [c for c in live_c if c["series"] == series and c["b"] == bn and in_zone(c["ask"], zn)]
                if not x:
                    continue
                f7 = [c for c in x if edge(c, "f7") > 0]
                fl = [c for c in x if edge(c, "flit") > 0]
                fw = [c for c in x if edge(c, "fw") > 0]
                rows.append((series, bn, zn, x, f7, fl, fw))
                print(f"| {series} | {bn} | {zn} | {len(x)} | {fmt(len(f7)/len(x),3)} | {fmt(len(fl)/len(x),3)} | {fmt(len(fw)/len(x),3)} | "
                      f"{fmt(sum(1 for c in f7 if c['side']=='Y')/len(f7),2) if f7 else 'n/a'} | "
                      f"{fmt(100*np.mean([edge(c,'f7') for c in f7]),2) if f7 else 'n/a'} | {len({c['close'] for c in x})} |")
    tot = len(live_c)
    print(f"\nAll live rung-side-frames {tot}: share 7d {fmt(sum(1 for c in live_c if edge(c,'f7')>0)/tot,3)}, lit {fmt(sum(1 for c in live_c if edge(c,'flit')>0)/tot,3)}, "
          f"worst {fmt(sum(1 for c in live_c if edge(c,'fw')>0)/tot,3)}.  Non-live (closure/HOL) rung-side-frames excluded: {len(census)-tot}.")
    print("\nBy tenor bucket only (all series, all zones, live frames):\n")
    print("| bucket | rung-side-frames | share 7d | share lit | share worst |")
    print("|---|---|---|---|---|")
    for bn, _, _ in BUCKETS:
        x = [c for c in live_c if c["b"] == bn]
        if x:
            print(f"| {bn} | {len(x)} | {fmt(sum(1 for c in x if edge(c,'f7')>0)/len(x),3)} | {fmt(sum(1 for c in x if edge(c,'flit')>0)/len(x),3)} | "
                  f"{fmt(sum(1 for c in x if edge(c,'fw')>0)/len(x),3)} |")

    # ---------------- 4. outcomes and scoring
    print("\n## 4. Settled events: outcomes and calibration\n")
    out_src = {}
    for k, v in settled.items():
        if k.startswith("K:KX") and any(k.startswith("K:" + s + "-") for s in SERIES):
            out_src[k[2:]] = (int(round(v[0])), "ledger settled.json")
    for k, v in EXTERNAL_RESULTS.items():
        out_src.setdefault(k, (v, "EXTERNAL get_market (finalized), fetched 2026-12-25T02:54Z"))
    print("direct outcomes used (ticker, result, provenance):")
    for k, (v, src) in sorted(out_src.items()):
        print(f"- {k} -> {v}   [{src}]")
    # interval of S* per closed event
    interval = {}
    for (series, close) in ev_info:
        if close > ts_all[-1]:
            continue
        pref = f"{series}-"
        yes_k, no_k = [], []
        for k, (v, _) in out_src.items():
            if k.startswith(pref):
                K = float(k.rsplit("-T", 1)[1])
                (yes_k if v == 1 else no_k).append(K)
        if yes_k or no_k:
            interval[(series, close)] = (max(yes_k) if yes_k else None, min(no_k) if no_k else None)
    for (series, close), (lo, hi) in interval.items():
        print(f"- {series} closed {T(close)}: the settlement value S* lies in ({lo}, {hi}]  (YES at K <=> S* > K); every other rung is INFERRED by monotonicity")
    scored = []     # census rows with outcome
    for c in census:
        iv_ = interval.get((c["series"], c["close"]))
        if iv_ is None:
            continue
        lo, hi = iv_
        if lo is not None and c["K"] <= lo:
            yes = 1
        elif hi is not None and c["K"] >= hi:
            yes = 0
        else:
            continue
        c["out"] = (yes if c["side"] == "Y" else 1 - yes)
        scored.append(c)
    n_events_closed = len({(c["series"], c["close"]) for c in scored})
    print(f"\nclosed events with outcomes: {n_events_closed} series-events ({sorted({c['series'] for c in scored})}), all closing "
          f"{sorted({T(c['close']) for c in scored})} (ONE weekly close; the two series share the minute, so one date). Dec-31 ladders: 0 closes.")
    print("Every rung of one event is a deterministic function of the single number S*, so everything below is ONE draw per series, not a sample.\n")
    sl = [c for c in scored if c["live"]]
    print("### 4a. Calibration of the taker price and of the lognormal fair, rung-sides of the closed weekly (live frames)\n")
    print("| series | bucket | zone | rung-side-frames | mean outcome | mean ask | mean fair 7d | outcome - ask | outcome - fair7 | mean net P&L/ct if bought at touch incl fee |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for series in ("KXGOLDW", "KXSILVERW"):
        for bn, _, _ in BUCKETS:
            for zn, zlo, zhi in ZONES:
                x = [c for c in sl if c["series"] == series and c["b"] == bn and in_zone(c["ask"], zn)]
                if not x:
                    continue
                mo, ma, mf = (np.mean([c[k] for c in x]) for k in ("out", "ask", "f7"))
                print(f"| {series} | {bn} | {zn} | {len(x)} | {fmt(mo,3)} | {fmt(ma,3)} | {fmt(mf,3)} | {fmt(mo-ma,3)} | {fmt(mo-mf,3)} | {fmt(np.mean([c['out']-c['cost'] for c in x]),3)} |")
    print("\n### 4b. Flagged rung-sides (census rule) scored against the outcome: net P&L per contract = outcome - ask - fee (touch, 100-lot fee; no half-spread charged again)\n")
    print("| series | variant | bucket | zone | flagged rung-side-frames | share winning | mean net P&L / ct | sd of per-ct P&L |")
    print("|---|---|---|---|---|---|---|---|")
    flagged_pnl = {}
    for series in ("KXGOLDW", "KXSILVERW"):
        for var in ("f7", "flit", "fw"):
            for bn, _, _ in BUCKETS:
                for zn, zlo, zhi in ZONES:
                    x = [c for c in sl if c["series"] == series and c["b"] == bn and edge(c, var) > 0 and
                         in_zone(c["ask"], zn)]
                    if not x:
                        continue
                    p = np.array([c["out"] - c["cost"] for c in x])
                    flagged_pnl.setdefault((series, var), []).extend(p.tolist())
                    print(f"| {series} | {var} | {bn} | {zn} | {len(x)} | {fmt(np.mean([c['out'] for c in x]),2)} | {fmt(float(np.mean(p)),3)} | {fmt(float(np.std(p, ddof=1)) if len(p)>1 else float('nan'),3)} |")
    print("\n### 4c. Terminal move against the model's own sd and the ladder's own sd (live fit frames, one S* per series: both ends of the interval shown)\n")
    print("z_model = ln(S*/ref) / (RV7 * sqrt(h/8760));  z_ladder = ln(S*/ref) / (IV_fitA * sqrt(h/8760)).  A calibrated sd gives |z| around 0.67 (median of |N(0,1)|); one draw cannot test it.\n")
    print("| series | bucket | frames | median z_model (S* lo .. hi) | median z_ladder (S* lo .. hi) |")
    print("|---|---|---|---|---|")
    for (series, close), (lo, hi) in interval.items():
        for bn, _, _ in BUCKETS:
            x = [r for r in live if r["series"] == series and r["close"] == close and r["b"] == bn and r["iv"] is not None and not math.isnan(r["rv7"])]
            if not x or lo is None or hi is None:
                continue
            zm = [[math.log(s_ / r["S"]) / (r["rv7"] * math.sqrt(r["h"] / HRS_YR)) for s_ in (lo, hi)] for r in x]
            zl = [[math.log(s_ / r["S"]) / (r["iv"] * math.sqrt(r["h"] / HRS_YR)) for s_ in (lo, hi)] for r in x]
            print(f"| {series} | {bn} | {len(x)} | {fmt(pct([a[0] for a in zm],50),2)} .. {fmt(pct([a[1] for a in zm],50),2)} | "
                  f"{fmt(pct([a[0] for a in zl],50),2)} .. {fmt(pct([a[1] for a in zl],50),2)} |")

    # ---------------- 5. power
    print("\n## 5. Power: independent clusters needed for a true net edge of 3c / 5c per contract (80% power)\n")
    z1, z2 = 1.6449 + 0.8416, 1.9600 + 0.8416
    sds = []
    allp = [v for k, vs in flagged_pnl.items() for v in vs]
    sd_pool = float(np.std(allp, ddof=1)) if len(allp) > 1 else float("nan")
    sd_all = [c["out"] - c["cost"] for c in sl if 0.10 < c["ask"] < 0.90]
    sd_mid = float(np.std(sd_all, ddof=1)) if len(sd_all) > 1 else float("nan")
    # cluster means: mean per-ct P&L of ALL mid-zone rung-sides, one value per (series-event) at the frame nearest 24 trading hours to close
    cm = []
    for series in ("KXGOLDW", "KXSILVERW"):
        x = [c for c in sl if c["series"] == series and 0.10 < c["ask"] < 0.90 and 20 <= c["h"] <= 28]
        if x:
            cm.append(float(np.mean([c["out"] - c["cost"] for c in x])))
    print(f"- pooled per-contract P&L sd over every flagged rung-side-frame scored (all variants; within-cluster, treats each as a draw): {fmt(sd_pool,3)} (n={len(allp)})")
    print(f"- per-contract P&L sd over all mid-zone (0.10-0.90) rung-sides scored, live frames: {fmt(sd_mid,3)} (n={len(sd_all)})")
    print(f"- cluster means (mid-zone rung-sides at 20-28 trading h to close, one per series-event): {[fmt(v,3) for v in cm]}; with n=%d clusters from ONE close "
          "the between-cluster sd is NOT estimable (n=2 values from the same minute are not two independent clusters)." % len(cm))
    print("- reference value 0.34 per contract is an EXTERNAL input (quoted in research/notes/spreadmr-metals-20261225-census.out.txt, from LADDERFAIR-108), not measured here.")
    print("\nn = ceil(((z_alpha + z_beta) * sd / edge)^2); one-sided 5% (z 2.4865) and two-sided 5% (z 2.8016).\n")
    print("| sd used | edge 3c one-sided | edge 3c two-sided | edge 5c one-sided | edge 5c two-sided |")
    print("|---|---|---|---|---|")
    for lab, sd in (("measured pooled flagged " + fmt(sd_pool, 3), sd_pool), ("measured mid-zone " + fmt(sd_mid, 3), sd_mid), ("EXTERNAL 0.34", 0.34)):
        if math.isnan(sd):
            continue
        print(f"| {lab} | " + " | ".join(str(math.ceil((z * sd / e) ** 2)) for e in (0.03, 0.05) for z in (z1, z2)) + " |")
    print("\nHow long that is at the listing cadence (clusters/year: weekly 52 per series, monthly 12, year-end 1; gold and silver close the same minute and are "
          "correlated 0.16-0.36 per the external LADDERFAIR-108 figure, so the independent count per date is between 1 and 2):\n")
    print("| clusters needed | weekly gold only (52/y) | weekly gold+silver as 2/date (104/y) | monthly (12/y) | year-end (1/y) |")
    print("|---|---|---|---|---|")
    for lab, sd in (("0.34, 3c one-sided", 0.34), ):
        for e in (0.03, 0.05):
            n = math.ceil((z1 * sd / e) ** 2)
            print(f"| {n} ({int(e*100)}c, sd {sd}) | {n/52:.1f} y | {n/104:.1f} y | {n/12:.1f} y | {n:d} y |")
    # ---------------- 6. path markets
    print("\n## 6. Path / touch markets (KXGOLDHIGHM/LOWM, KXSILVERHIGHM/LOWM): reflection-principle bound comparison ONLY (not a lognormal fit)\n")
    print("Bound (driftless, continuous path, the touch counted on the 1-min closes): P(max >= B) <= 2 * P(S_T >= B) for B above spot, "
          "P(min <= B) <= 2 * P(S_T <= B) for B below spot, where P(S_T..) is read from the SAME-snapshot ladder: KXGOLDMON for gold, KXSILVERMON for silver, "
          "interpolated linearly in strike between the two bracketing rungs' mids. Window: 'after Dec 9 17:20 ET'; the max/min already printed before the frame "
          "is NOT removed: a barrier already touched makes the bound moot (flagged in the last column). Last live frame:\n")
    lastlive = [f for f in frames if closed_seconds(f["ts"], f["ts"] + 1) == 0 and not (HOL[0] <= f["ts"] < HOL[1])][-1]
    print(f"frame {T(lastlive['ts'])}\n")
    print("| path market | strike B | path yes bid / ask | terminal-ladder P (interp) | 2*P bound | bid <= bound? | ask <= bound? | barrier touched by the perp's hourly candles since 2026-12-09 22:20Z? |")
    print("|---|---|---|---|---|---|---|---|")
    t0 = dt.datetime(2026, 12, 9, 22, 20, tzinfo=UTC).timestamp()
    for pser, tser, ptk, cs, up in (("KXGOLDHIGHM", "KXGOLDMON", "KXGOLDPERP", 0.001, True), ("KXGOLDLOWM", "KXGOLDMON", "KXGOLDPERP", 0.001, False),
                                    ("KXSILVERHIGHM", "KXSILVERMON", "KXSILVERPERP", 0.1, True), ("KXSILVERLOWM", "KXSILVERMON", "KXSILVERPERP", 0.1, False)):
        fr = lastlive
        pm = [m for m in fr["markets"] if m["series"] == pser]
        if not pm:
            fr = next((f for f in reversed(frames) if any(m["series"] == pser for m in f["markets"])), None)
            if fr is None:
                print(f"| {pser} | not in the ledger | | | | | | |")
                continue
            pm = [m for m in fr["markets"] if m["series"] == pser]
        term = sorted([(m["strike"]["floor"], (m["yb"] + m["ya"]) / 2) for m in fr["markets"] if m["series"] == tser and m.get("yb") is not None and m.get("ya") is not None])
        ext = [(r[0], r[2] / cs, r[3] / cs, r[4] / cs) for r in cd[ptk] if r[0] >= t0]
        hi_r = max(ext, key=lambda r: r[1])
        lo_r = min(ext, key=lambda r: r[2])
        hi_c = max(ext, key=lambda r: r[3])
        lo_c = min(ext, key=lambda r: r[3])
        for m in sorted(pm, key=lambda m: m["strike"]["floor"] or m["strike"]["cap"] or 0):
            B = m["strike"].get("floor") if up else m["strike"].get("cap")
            yb, ya = m.get("yb"), m.get("ya")
            ks = [t[0] for t in term]
            wick = (hi_r[1] >= B) if up else (lo_r[2] <= B)
            clos = (hi_c[3] >= B) if up else (lo_c[3] <= B)
            tch = (("hourly CLOSE touched (" + (fmt(hi_c[3], 2) if up else fmt(lo_c[3], 2)) + " at " + T(hi_c[0] if up else lo_c[0]) + ")") if clos else
                   "no hourly close through it (closest close " + (fmt(hi_c[3], 2) if up else fmt(lo_c[3], 2)) + ")") + \
                  ("; candle WICK touched (" + (fmt(hi_r[1], 2) if up else fmt(lo_r[2], 2)) + " at " + T(hi_r[0] if up else lo_r[0]) + ")" if wick else "")
            if not term or B < ks[0] or B > ks[-1]:
                print(f"| {pser} {m['id'].rsplit('-',1)[1]} | {B} | {yb}/{ya} | outside the terminal rung range ({fmt(ks[0],2)}..{fmt(ks[-1],2)}) | | | | {tch} |")
                continue
            pt_ = float(np.interp(B, ks, [t[1] for t in term]))
            pb = pt_ if up else 1.0 - pt_
            bound = min(1.0, 2 * pb)
            print(f"| {pser} {m['id'].rsplit('-',1)[1]} | {B} | {yb}/{ya} | {fmt(pb,3)} | {fmt(bound,3)} | "
                  f"{('yes' if yb <= bound else 'NO') if yb is not None else 'no bid'} | {('yes' if ya <= bound else 'NO') if ya is not None else 'no ask'} | {tch} |")
    print("\nLabel: the above is a reflection-principle UPPER BOUND comparison read from one frame; it is not a price and no edge is claimed from it. "
          "A barrier already touched makes the bound moot. Perp hourly closes/wicks are NOT Pyth 1-min closes; a one-candle wick (gold 12-23 23:00Z: low 3505.0 "
          "against open 3628.1 and close 3622.4) may be a perp artefact, so the 'touched' column is indicative only.")


if __name__ == "__main__":
    main()
