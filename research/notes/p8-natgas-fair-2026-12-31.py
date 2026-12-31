#!/usr/bin/env python3
"""P8 quant, 2026-12-31: price the KXNATGASD ladder independently of its book (desk trader's request 5). READ-ONLY, paper, stdlib + engine.panel.
NO EDGE CLAIM. Every number in p8-natgas-fair-2026-12-31.md is a line of p8-natgas-fair-2026-12-31.out.txt.

Run (from the repo root):  python3 research/notes/p8-natgas-fair-2026-12-31.py > research/notes/p8-natgas-fair-2026-12-31.out.txt
`--asof EPOCH` pins the data horizon (default ASOF below): frames, candles and outcomes after it are ignored, so the output does not move.
Never reads the hold-out (default panel readers only: outcomes/prints/history_frames return markets closing on or after 2026-08-22; the perp
candles start 2026-11-16). Calls no Kalshi tool. Writes nothing but stdout.

Definitions (declared before the numbers were looked at):
  S              the market `close` (22:00Z = 17:00 ET). The print is the Pyth NATGAS 1-minute close (the sibling KXNATGASHIGHM rule text names Pyth
                 NATGAS; the daily's own rule text names no source), NOT the HHGAS1M perp index; section 1 measures how they differ.
  F (centre)     the PREVIOUS frame's HHGAS perp `ref`/cs: the frame strictly earlier than the quote frame (_COMMON perp-clock rule). A perp not
                 open in that frame, or whose ref_ts is > 300 s older than that frame's ts, is skipped.
  hourly return  ln(close / previous candle close) for consecutive hourly candles; the first candle after a break uses ln(close/open) of itself.
                 Break/weekend gaps are never bridged.
  H              open hours (the perp trades) from the previous frame's ts to S: candle exists, or the schedule rule for the future.
  sigma_7d,30d   sqrt(mean hourly return^2) over candles ending in the trailing window to the previous frame's ts, times sqrt(H).
  sigma_aligned  sqrt(sum over the open hours between previous frame and S, weighted by the part of the hour left, of the 30-day mean squared
                 hourly return of THAT hour of the day (>= 8 obs, else the overall 30d value)): the vol profile of the clock window the contract lives in.
  Gaussian fair  P(YES) = 1 - Phi((ln(K/F) + sigma^2/2)/sigma), E[S] = F, no drift. K = the strike of "above K".
  Empirical fair P(YES) = share of trailing-30d rolling n-hour log returns (n = round(H), all hours consecutive, demeaned, scaled by sqrt(H/n))
                 with F*exp(r) > K. Windows overlap: effective sample about count/n.
  basis-adjusted Gaussian sigma_aligned with F -> F*exp(b), b = ln(print/ref at close) of the LAST SETTLED day before the quote. A sensitivity, not
                 the main answer (the main answer takes b = 0, as asked).
"""
import argparse
import bisect
import collections
import datetime
import math
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from engine import panel  # noqa: E402

DATA = os.path.join(ROOT, "data")
ASOF = 1798695000.0          # 2026-12-31 05:30:00Z, pinned (the sync read was tick 526 at 04:46Z; the last frame <= ASOF is 04:46Z)
CS = 0.1                     # HHGAS perp contract size: candle prices are in contract units, $/MMBtu = price / CS
PERP = "KXHHGASFUTURE"
PID = "P:" + PERP
SER = "KXNATGASD"
TICK = 0.01
HZ = (1.0, 3.0, 12.0)        # hours before the close at which the ladder is read
TOL = {1.0: 900.0, 3.0: 900.0, 12.0: 1200.0}   # seconds either side of the target
PHI = statistics.NormalDist().cdf
MIN_BUCKET = 8


def utc(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc)


def hm(ts):
    return utc(ts).strftime("%m-%d %H:%MZ")


def day(ts):
    return utc(ts).strftime("%Y-%m-%d")


def mean(x):
    x = list(x)
    return sum(x) / len(x) if x else float("nan")


def se(x):
    x = list(x)
    return statistics.stdev(x) / math.sqrt(len(x)) if len(x) > 1 else float("nan")


def f2(x, d=2):
    return "  n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:+.{d}f}"


def pct(x):
    return "n/a" if x is None else f"{100 * x:.2f}%"


class Candles:
    def __init__(self, rows, asof):
        self.c, self.o = {}, {}
        for r in rows:
            if r[0] <= asof:
                self.o[r[0]], self.c[r[0]] = r[1] / CS, r[4] / CS
        self.ends = sorted(self.c)
        self.last = self.ends[-1]
        self.ret = []
        for u in self.ends:
            p = self.c.get(u - 3600)
            if p:
                self.ret.append((u, math.log(self.c[u] / p)))
            elif self.o[u] and self.c[u]:
                self.ret.append((u, math.log(self.c[u] / self.o[u])))
        self.ret_end = [x[0] for x in self.ret]

    def is_open(self, u):
        if u <= self.last:
            return u in self.c
        s = utc(u - 3600)
        if s.hour == 22:
            return False
        wd = s.weekday()
        return not ((wd == 4 and s.hour >= 22) or wd == 5 or (wd == 6 and s.hour < 23))

    def open_hours(self, t, S):
        out = []
        u = (math.floor(t / 3600.0) + 1) * 3600.0
        while u - 3600 < S - 1e-6:
            w = min(1.0, (u - t) / 3600.0, (S - (u - 3600)) / 3600.0)
            if w > 1e-9 and self.is_open(u):
                out.append((u, w, int((u // 3600) % 24)))
            u += 3600.0
        return out

    def window(self, t, days):
        return self.ret[bisect.bisect_right(self.ret_end, t - days * 86400.0):bisect.bisect_right(self.ret_end, t)]

    def vol1h(self, t, days):
        w = self.window(t, days)
        if len(w) < 24:
            return None, len(w)
        return math.sqrt(sum(x[1] ** 2 for x in w) / len(w)), len(w)

    def aligned_var(self, t, hstart, S, days=30):
        w = self.window(t, days)
        if len(w) < 24:
            return None, 0
        allv = sum(x[1] ** 2 for x in w) / len(w)
        by = collections.defaultdict(list)
        for u, r in w:
            by[int((u // 3600) % 24)].append(r * r)
        tot, fb = 0.0, 0
        for _, wt, b in self.open_hours(hstart, S):
            v = by.get(b)
            if v and len(v) >= MIN_BUCKET:
                tot += wt * sum(v) / len(v)
            else:
                tot += wt * allv
                fb += 1
        return tot, fb

    def horizon_returns(self, t, n, days=30):
        lo, out = t - days * 86400.0, []
        for u in self.ends:
            if u > t:
                break
            if u <= lo:
                continue
            if all((u - 3600 * k) in self.c for k in range(n + 1)):
                out.append(math.log(self.c[u] / self.c[u - 3600 * n]))
        return out


def gauss_p(K, F, sig):
    return 1.0 - PHI((math.log(K / F) + 0.5 * sig * sig) / sig)


class Ctx:
    """information through t (windows), horizon from hstart (default t) to S; centre F; b = basis for the sensitivity."""

    def __init__(self, cd, t, S, F, b=0.0, hstart=None):
        hs = t if hstart is None else hstart
        self.t, self.S, self.F, self.b = t, S, F, (b or 0.0)
        self.H = sum(w for _, w, _ in cd.open_hours(hs, S))
        s7, self.n7 = cd.vol1h(t, 7)
        s30, self.n30 = cd.vol1h(t, 30)
        self.s7 = None if s7 is None else s7 * math.sqrt(self.H)
        self.s30 = None if s30 is None else s30 * math.sqrt(self.H)
        v, self.fb = cd.aligned_var(t, hs, S)
        self.sal = None if v is None else math.sqrt(v)
        n = max(1, int(round(self.H)))
        rs = cd.horizon_returns(t, n)
        self.nemp = len(rs)
        self.emp = None
        if len(rs) >= 30 and self.H > 0:
            m = mean(rs)
            sc = math.sqrt(self.H / n)
            self.emp = sorted((r - m) * sc for r in rs)

    def pg(self, K, which):
        sig = {"s7": self.s7, "s30": self.s30, "sal": self.sal}[which]
        return None if not sig else gauss_p(K, self.F, sig)

    def pbasis(self, K):
        return None if not self.sal else gauss_p(K, self.F * math.exp(self.b), self.sal)

    def pe(self, K):
        if not self.emp:
            return None
        return 1.0 - bisect.bisect_right(self.emp, math.log(K / self.F)) / len(self.emp)


def load(asof):
    """one pass over the merged frame stream: perp rows and KXNATGASD rungs (with the index of the previous frame's perp row)."""
    perps, frames, prev_idx = [], [], None
    for fr in panel.frames(DATA, start=1797600000.0, end=asof, fine=True):
        ts = fr.get("ts")
        if ts is None:
            continue
        rungs = []
        for m in fr.get("markets") or []:
            if m.get("series") == SER and (m.get("strike") or {}).get("type") == "greater":
                rungs.append({"id": m["id"], "ev": m["event"], "K": float(m["strike"]["floor"]), "yb": m.get("yb"), "ya": m.get("ya"),
                              "nb": m.get("nb"), "na": m.get("na"), "close": m["close"], "tick": m.get("tick") or TICK})
        if rungs:
            frames.append((ts, int(bool(fr.get("fine"))), prev_idx, rungs))
        p = (fr.get("perps") or {}).get(PID)
        if p and p.get("ref") and p.get("cs"):
            bk = (p["bid"] + p["ask"]) / 2.0 / p["cs"] if p.get("bid") and p.get("ask") else None
            perps.append((ts, p["ref"] / p["cs"], p.get("open"), p.get("ref_ts"), bk))
            prev_idx = len(perps) - 1
    return perps, frames


def prev_ref(perps, fr):
    """index of the previous frame's perp row: strictly earlier than the quote frame (> 1 s), open, fresh; else None."""
    ts, i = fr[0], fr[2]
    while i is not None and i >= 0 and ts - perps[i][0] < 1.0:
        i -= 1
    if i is None or i < 0:
        return None
    pts, ref, op, rts, bk = perps[i]
    if not op or (rts is not None and pts - rts > 300.0):
        return None
    return i


def ladder_fit(rungs, F):
    """lognormal fit of rung mids: P(above K) = 1 - Phi((ln(K/F) - m)/s), two-sided rungs spread <= 6c, mid in (0.03, 0.97): (m, s, n, rmse)."""
    pts = []
    for r in rungs:
        if r["yb"] is None or r["ya"] is None:
            continue
        mid = (r["yb"] + r["ya"]) / 2.0
        if r["ya"] - r["yb"] <= 0.06 + 1e-9 and 0.03 < mid < 0.97:
            pts.append((math.log(r["K"] / F), mid))
    if len(pts) < 4:
        return None
    sse = lambda m, s: sum((mid - (1.0 - PHI((x - m) / s))) ** 2 for x, mid in pts)
    lo_m, hi_m, lo_s, hi_s = -0.15, 0.15, 0.002, 0.10
    for _ in range(4):
        gm = [lo_m + (hi_m - lo_m) * i / 30.0 for i in range(31)]
        gs = [lo_s + (hi_s - lo_s) * i / 30.0 for i in range(31)]
        best = min((sse(m, s), m, s) for m in gm for s in gs)
        dm, ds = (hi_m - lo_m) / 30.0, (hi_s - lo_s) / 30.0
        lo_m, hi_m = best[1] - 2 * dm, best[1] + 2 * dm
        lo_s, hi_s = max(1e-4, best[2] - 2 * ds), best[2] + 2 * ds
    return best[1], best[2], len(pts), math.sqrt(best[0] / len(pts))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", type=float, default=ASOF)
    asof = ap.parse_args().asof
    cd = Candles(panel.perp_candles(DATA)[PERP], asof)
    outc = {k: v for k, v in panel.outcomes(DATA).items() if v[1] is None or v[1] <= asof}
    prints = {e: v for e, v in panel.prints(DATA).items() if v.get("series") == SER and v["close"] <= asof}
    perps, frames = load(asof)
    ptimes = [p[0] for p in perps]
    print("# p8-natgas-fair-2026-12-31 output (asof %s; %d frames with KXNATGASD rungs; %d HHGAS perp rows; %d HHGAS hourly candles %s..%s)" % (
        hm(asof), len(frames), len(perps), len(cd.ends), hm(cd.ends[0]), hm(cd.last)))
    ev_close = {}
    for ts, fl, pi, rungs in frames:
        for r in rungs:
            ev_close[r["ev"]] = r["close"]

    # ---------------------------------------------------------------- 1. print vs perp
    print("\n== 1. SETTLEMENT PRINT (Pyth NATGAS 1-min close at the close) vs HHGAS PERP: index `ref` of the last recorded frame at or before the close, hourly candle close ending 22:00Z")
    ref_close = {}
    print("event                    print   ref@close candle22Z  book@close | ln(print/ref)  ln(print/candle)   [ref = last OPEN perp row within 30 min before the close]")
    bref, bcan = [], []
    for ev, v in sorted(prints.items(), key=lambda kv: kv[1]["close"]):
        S = v["close"]
        j = bisect.bisect_right(ptimes, S) - 1
        ref = bk = None
        k = j
        while k >= 0 and not perps[k][2]:
            k -= 1
        if k >= 0 and S - perps[k][0] < 1800:
            ref, bk = perps[k][1], perps[k][4]
        cc = cd.c.get(S)
        if ref is None and cc is None:
            continue
        ref_close[ev] = ref
        br = None if ref is None else math.log(v["v"] / ref)
        bc = None if cc is None else math.log(v["v"] / cc)
        if br is not None:
            bref.append(br)
        if bc is not None:
            bcan.append(bc)
        print("%-24s %6.3f  %8s  %8s  %8s | %11s  %14s" % (ev[len("K:KXNATGASD-"):], v["v"], "n/a" if ref is None else "%.4f" % ref,
                                                          "n/a" if cc is None else "%.4f" % cc, "n/a" if bk is None else "%.4f" % bk, pct(br), pct(bc)))
    for nm, x in (("ref (recorded days)", bref), ("candle close (all days with one)", bcan)):
        a0, a1 = x[:-1], x[1:]
        m0, m1 = mean(a0), mean(a1)
        den = math.sqrt(sum((u - m0) ** 2 for u in a0) * sum((v - m1) ** 2 for v in a1))
        ac = sum((u - m0) * (v - m1) for u, v in zip(a0, a1)) / den if den and len(x) > 3 else None
        dx = [v - u for u, v in zip(x[:-1], x[1:])]
        print("   one-step change of that basis (next listed day minus this one): n=%d, sd %s, mean abs %s, last 5: %s" % (
            len(dx), pct(statistics.stdev(dx)), pct(mean(abs(v) for v in dx)), " ".join(pct(v) for v in dx[-5:])))
        print("basis ln(print/%s): n=%d mean %s sd %s min %s max %s lag-1 corr %s (consecutive entries, not all consecutive trading days)" % (
            nm, len(x), pct(mean(x)), pct(statistics.stdev(x)), pct(min(x)), pct(max(x)), "n/a" if ac is None else "%.2f" % ac))
    print("last frame: HHGAS ref %.4f, book mid %s at %s. The desk book's 'basis -0.0029' is book mid minus ref (the perp's own book vs its index), not print vs perp." % (
        perps[-1][1], "n/a" if perps[-1][4] is None else "%.4f" % perps[-1][4], hm(perps[-1][0])))
    basis_before, lastb = {}, None
    for ev, v in sorted(prints.items(), key=lambda kv: kv[1]["close"]):
        basis_before[ev] = lastb
        if ref_close.get(ev):
            lastb = math.log(v["v"] / ref_close[ev])
        elif cd.c.get(v["close"]):
            lastb = math.log(v["v"] / cd.c[v["close"]])      # no recorded ref that day: candle-based basis (hybrid, stated in the note)

    # ---------------------------------------------------------------- 2. sigma
    S31 = max(ev_close.values())
    tnow = perps[-1][0]
    print("\n== 2. ONE-DAY-HORIZON SIGMA OF THE HHGAS PERP (log return to S = %s; windows end at the last candle/frame)" % hm(S31))
    for h in (None, 12.0, 3.0, 1.0):
        if h is None:
            c = Ctx(cd, tnow, S31, perps[-1][1])
            lab = "now (%s, %.1f open h to close)" % (hm(tnow), c.H)
        else:
            c = Ctx(cd, cd.last, S31, perps[-1][1], hstart=S31 - h * 3600.0)
            lab = "%2.0f h before the close (hypothetical clock: today's windows, the hours from %s)" % (h, hm(S31 - h * 3600.0))
        print("  %-78s sigma_7d %s  sigma_30d %s  sigma_aligned %s  (hourly obs 7d %d, 30d %d; aligned buckets on fallback %d)" % (
            lab, pct(c.s7), pct(c.s30), pct(c.sal), c.n7, c.n30, c.fb))
    cc = [(u, cd.c[u]) for u in cd.ends if int((u // 3600) % 24) == 22]
    dr1 = [math.log(b[1] / a[1]) for a, b in zip(cc, cc[1:]) if abs(b[0] - a[0] - 86400) < 100]
    drs = [math.log(b[1] / a[1]) for a, b in zip(cc, cc[1:]) if 0.8 * 86400 < b[0] - a[0] < 4.2 * 86400]
    print("  22:00Z close-to-close, candle closes: 1-day-apart pairs n=%d sd %s (last 10: %s); all pairs up to a weekend n=%d sd %s" % (
        len(dr1), pct(statistics.pstdev(dr1)), pct(statistics.pstdev(dr1[-10:])), len(drs), pct(statistics.pstdev(drs))))
    r30 = [x[1] for x in cd.window(cd.last, 30)]
    m30, sd30 = mean(r30), statistics.pstdev(r30)
    print("  hourly returns trailing 30d: n %d, sd %s, excess kurtosis %.2f, share beyond 3 sd %.2f%% (Gaussian 0.27%%), max |r| %s" % (
        len(r30), pct(sd30), mean([((x - m30) / sd30) ** 4 for x in r30]) - 3.0, 100.0 * sum(1 for x in r30 if abs(x - m30) > 3 * sd30) / len(r30),
        pct(max(abs(x) for x in r30))))
    gz = statistics.NormalDist().inv_cdf
    for n in (1, 3, 12):
        rs = cd.horizon_returns(cd.last, n)
        m = mean(rs)
        rs = sorted(x - m for x in rs)
        sd = statistics.pstdev(rs)
        q = lambda p: rs[min(len(rs) - 1, max(0, int(p * len(rs))))]
        print("  %2d-h rolling log returns, trailing 30d: n %d (~%d independent), sd %s; empirical q1/q5/q50/q95/q99 = %s %s %s %s %s; Gaussian(sd) q1/q99 = %s %s; excess kurtosis %.2f" % (
            n, len(rs), len(rs) // n, pct(sd), pct(q(.01)), pct(q(.05)), pct(q(.5)), pct(q(.95)), pct(q(.99)), pct(gz(.01) * sd), pct(gz(.99) * sd),
            mean([(x / sd) ** 4 for x in rs]) - 3.0))

    # ---------------------------------------------------------------- 3a. live ladder
    print("\n== 3a. LIVE LADDER at the last recorded frame, fair from the PREVIOUS frame's ref")
    fi_l = max(i for i, f in enumerate(frames) if any(r["ev"] == "K:KXNATGASD-26DEC3117" for r in f[3]))
    ts_l, fl_l, _, rg_all = frames[fi_l]
    pj = prev_ref(perps, frames[fi_l])
    F = perps[pj][1]
    c = Ctx(cd, perps[pj][0], S31, F, lastb)
    rg = sorted([r for r in rg_all if r["ev"] == "K:KXNATGASD-26DEC3117"], key=lambda r: r["K"])
    print("quote frame %s (fine=%d); previous-frame perp row %s: ref %.4f; H %.2f h; sigma_7d %s sigma_30d %s sigma_aligned %s; empirical windows %d; basisAdj b = %s (last settled day)" % (
        hm(ts_l), fl_l, hm(perps[pj][0]), F, c.H, pct(c.s7), pct(c.s30), pct(c.sal), c.nemp, pct(lastb)))
    fit = ladder_fit(rg, F)
    if fit:
        print("ladder lognormal fit, %d two-sided rungs spread <= 6c, rmse %.1fc: centre offset vs ref %s (ladder centre %.4f vs ref %.4f), implied sigma %s" % (
            fit[2], 100 * fit[3], pct(fit[0]), F * math.exp(fit[0]), F, pct(fit[1])))
    print("strike  yb    ya    mid  | z_al  | G_7d  G_30d G_al  Emp   basisAdj | mid-G_al mid-G_30d mid-Emp (cents)")
    for r in rg:
        if r["yb"] is None or r["ya"] is None:
            continue
        mid = (r["yb"] + r["ya"]) / 2.0
        if not 0.04 <= mid <= 0.96:
            continue
        em = c.pe(r["K"])
        gal, g30 = c.pg(r["K"], "sal"), c.pg(r["K"], "s30")
        print("%.3f  %.2f  %.2f  %.3f | %+5.2f | %.3f %.3f %.3f %.3f %.3f    | %+6.1f  %+6.1f  %+6.1f%s" % (
            r["K"], r["yb"], r["ya"], mid, math.log(r["K"] / F) / c.sal, c.pg(r["K"], "s7"), g30, gal, em, c.pbasis(r["K"]), 100 * (mid - gal), 100 * (mid - g30),
            100 * (mid - em), "   <== P8-07 rung" if abs(r["K"] - 2.835) < 1e-6 or abs(r["K"] - 2.840) < 1e-6 else ""))
    print("live P8-07 rungs, bot quotes one tick inside the best bid on each side:")
    for r in rg:
        if abs(r["K"] - 2.835) < 1e-6 or abs(r["K"] - 2.840) < 1e-6:
            mid, tk = (r["yb"] + r["ya"]) / 2.0, r["tick"]
            gal = c.pg(r["K"], "sal")
            print("  T%.3f YES %.2f/%.2f NO bid %.2f mid %.3f | fair G_7d %.3f G_30d %.3f G_al %.3f Emp %.3f basisAdj %.3f | mid-G_al %+.1fc | YES bid %.2f EV %+.1fc, NO bid %.2f EV %+.1fc (fair G_al, before fee)" % (
                r["K"], r["yb"], r["ya"], r["nb"], mid, c.pg(r["K"], "s7"), c.pg(r["K"], "s30"), gal, c.pe(r["K"]), c.pbasis(r["K"]), 100 * (mid - gal),
                r["yb"] + tk, 100 * (gal - r["yb"] - tk), r["nb"] + tk, 100 * ((1 - gal) - (r["nb"] + tk))))
    print("sensitivity: change in a rung's Gaussian P(YES) (cents) per +1%% shift of the centre F, sigma_aligned %s:" % pct(c.sal))
    for r in rg:
        if abs(r["K"] - 2.835) < 1e-6 or abs(r["K"] - 2.840) < 1e-6:
            print("  T%.3f: %+.1fc per +1%% centre, %+.1fc per +0.2%% (one tick of the print is about 0.18%%)" % (
                r["K"], 100 * (gauss_p(r["K"], F * 1.01, c.sal) - gauss_p(r["K"], F, c.sal)), 100 * (gauss_p(r["K"], F * 1.002, c.sal) - gauss_p(r["K"], F, c.sal))))

    # ---------------------------------------------------------------- 3b. frames at 1h, 3h, 12h
    print("\n== 3b. RECORDED CLOSES at 1h, 3h, 12h before the close (the frame nearest the target within tolerance; previous frame's ref)")
    sel = {}
    for fi, (ts, fl, pi, rungs) in enumerate(frames):
        for ev in {r["ev"] for r in rungs}:
            for h in HZ:
                d = abs(ts - (ev_close[ev] - h * 3600.0))
                if d <= TOL[h] and (sel.get((ev, h)) is None or d < sel[(ev, h)][0]):
                    sel[(ev, h)] = (d, fi)
    rec, lrows = [], []
    for (ev, h), (d, fi) in sorted(sel.items(), key=lambda kv: (ev_close[kv[0][0]], kv[0][1])):
        ts, fl, pi, rungs = frames[fi]
        pj = prev_ref(perps, frames[fi])
        if pj is None:
            print("  skip %s %gh: no fresh open previous-frame ref" % (ev[2:], h))
            continue
        S, tp, F = ev_close[ev], perps[pj][0], perps[pj][1]
        c = Ctx(cd, tp, S, F, basis_before.get(ev))
        if c.sal is None:
            print("  skip %s %gh: too few candles" % (ev[2:], h))
            continue
        rl = [r for r in rungs if r["ev"] == ev]
        lrows.append((ev, h, ts, F, c, ladder_fit(rl, F), prints.get(ev, {}).get("v")))
        for r in rl:
            if r["yb"] is None or r["ya"] is None or r["ya"] <= r["yb"]:
                continue
            y = outc.get(r["id"])
            rec.append({"ev": ev, "h": h, "K": r["K"], "mid": (r["yb"] + r["ya"]) / 2.0, "sp": r["ya"] - r["yb"], "y": None if y is None else float(y[0]), "ts": ts,
                        "z": math.log(r["K"] / F) / c.sal, "g7": c.pg(r["K"], "s7"), "g30": c.pg(r["K"], "s30"), "gal": c.pg(r["K"], "sal"), "em": c.pe(r["K"]),
                        "ba": c.pbasis(r["K"])})
    print("event      h  frame        F_prev  sig_7d sig_30d sig_al | ladder centre vs ref, ladder sigma | print  ln(print/F_prev) | fit rungs")
    for ev, h, ts, F, c, fit, pr in lrows:
        print("%-9s %2.0f  %s  %.4f  %s %s %s | %8s %8s | %s  %s | %s" % (
            ev[len("K:KXNATGASD-"):], h, hm(ts), F, pct(c.s7), pct(c.s30), pct(c.sal), "n/a" if not fit else pct(fit[0]), "n/a" if not fit else pct(fit[1]),
            "open" if pr is None else "%.3f" % pr, "n/a" if pr is None else pct(math.log(pr / F)), "n/a" if not fit else fit[2]))
    print("\n   centre error vs the PRINT (settled closes only; per close day, % of price) and ladder sigma / perp sigma_aligned:")
    for h in HZ:
        rows = [(ev, fit, F, pr, c) for ev, hh, ts, F, c, fit, pr in lrows if hh == h and fit and pr]
        if not rows:
            continue
        el = [abs(fit[0] - math.log(pr / F)) for ev, fit, F, pr, c in rows]       # ladder centre (as offset vs ref) minus print offset vs ref
        ep = [abs(math.log(pr / F)) for ev, fit, F, pr, c in rows]               # perp ref minus print
        ra = [fit[1] / c.sal for ev, fit, F, pr, c in rows]
        print("   %2.0fh: %d close days: mean |ladder centre - print| %s vs mean |perp ref - print| %s; ladder implied sigma / perp sigma_aligned: mean %.2f (days: %s)" % (
            h, len(rows), pct(mean(el)), pct(mean(ep)), mean(ra), " ".join("%.2f" % x for x in ra)))

    # ---------------------------------------------------------------- 3c. mid - fair by wing and z bin
    t3 = asof - 3 * 86400.0
    usable = lambda r: r["sp"] <= 0.10 + 1e-9 and 0.02 <= r["mid"] <= 0.98
    print("\n== 3c. MID minus PERP-VOL FAIR in cents, by wing and distance z = ln(K/F)/sigma_aligned. Rungs: two-sided, spread <= 10c, mid in [0.02,0.98].")
    print("   upper wing = strike above F (YES cheap/unlikely), lower = strike below F. cells: mean over close days of the day's mean over rungs (days d / rungs r). Positive = ladder RICHER than the fair.")
    bins = [(0.0, 0.5), (0.5, 1.0), (1.0, 1.5), (1.5, 2.0), (2.0, 3.0), (3.0, 99.0)]
    for label, lo_ts in (("LAST 3 DAYS (frames after %s)" % hm(t3), t3), ("ALL RECORDED DAYS", 0.0)):
        print("\n-- %s" % label)
        for fair, key in (("Gaussian sigma_aligned", "gal"), ("Gaussian sigma_7d", "g7"), ("Gaussian sigma_30d", "g30"), ("empirical 30d", "em")):
            print("  fair = %s" % fair)
            for h in HZ:
                for wing in ("upper", "lower"):
                    cells = []
                    for lo, hi in bins:
                        pd = collections.defaultdict(list)
                        for r in rec:
                            if r["h"] == h and r["ts"] >= lo_ts and usable(r) and r[key] is not None and (wing == "upper") == (r["z"] >= 0) and lo <= abs(r["z"]) < hi:
                                pd[day(ev_close[r["ev"]])].append(100.0 * (r["mid"] - r[key]))
                        dm = [mean(v) for v in pd.values()]
                        cells.append("%.1f-%s: %s (%dd/%dr)" % (lo, "inf" if hi > 90 else "%.1f" % hi, f2(mean(dm), 1) if dm else "  --", len(dm), sum(len(v) for v in pd.values())))
                    print("    %2.0fh %-5s  %s" % (h, wing, "  ".join(cells)))
    print("\n-- far rungs |z| >= 1 pooled by wing: per-close-day means (cents) in the order of the days, then their mean")
    for label, lo_ts in (("last 3 days", t3), ("all recorded days", 0.0)):
        for fair, key in (("G_aligned", "gal"), ("G_7d", "g7"), ("G_30d", "g30"), ("Emp30", "em"), ("basisAdj", "ba")):
            parts = []
            for h in HZ:
                for wing in ("upper", "lower"):
                    pd = collections.defaultdict(list)
                    for r in rec:
                        if r["h"] == h and r["ts"] >= lo_ts and usable(r) and r[key] is not None and (wing == "upper") == (r["z"] >= 0) and abs(r["z"]) >= 1.0:
                            pd[day(ev_close[r["ev"]])].append(100.0 * (r["mid"] - r[key]))
                    dm = [mean(pd[d]) for d in sorted(pd)]
                    parts.append("%2.0fh %s %s (%dd: %s)" % (h, wing[:3], f2(mean(dm), 1) if dm else "--", len(dm), " ".join(f2(x, 1).strip() for x in dm)))
            print("  %-17s %-9s %s" % (label, fair, " | ".join(parts)))

    # ---------------------------------------------------------------- 4. scoring
    clip = lambda p: min(0.995, max(0.005, p))
    sc = lambda rows, k: (mean((clip(r[k]) - r["y"]) ** 2 for r in rows),
                          mean(-(r["y"] * math.log(clip(r[k])) + (1 - r["y"]) * math.log(1 - clip(r[k]))) for r in rows))
    models = (("mid", "mid"), ("G_al", "gal"), ("G_7d", "g7"), ("G_30d", "g30"), ("Emp30", "em"), ("G_al+basis", "ba"))
    okr = lambda r: usable(r) and r["y"] is not None and all(r[k] is not None for _, k in models)

    def score_block(recs, hzs, tag):
        for title, extra in (("all usable rungs", lambda r: True), ("far rungs only, |z| >= 1", lambda r: abs(r["z"]) >= 1.0)):
            for h in hzs:
                print("\n-- [%s] %gh before the close, %s: per-day Brier x1000 / log loss" % (tag, h, title))
                evs = sorted({r["ev"] for r in recs if r["h"] == h and okr(r) and extra(r)}, key=lambda e: ev_close[e])
                print("day         rungs  " + "".join("%-17s" % n for n, _ in models))
                agg = {n: ([], []) for n, _ in models}
                for ev in evs:
                    rr = [r for r in recs if r["ev"] == ev and r["h"] == h and okr(r) and extra(r)]
                    cells = []
                    for n, k in models:
                        b, ll = sc(rr, k)
                        agg[n][0].append(b)
                        agg[n][1].append(ll)
                        cells.append("%6.1f /%6.3f  " % (1000 * b, ll))
                    print("%s  %4d   %s" % (day(ev_close[ev]), len(rr), "".join(cells)))
                print("MEAN of %d close days:  %s" % (len(evs), "".join("%6.1f /%6.3f  " % (1000 * mean(agg[n][0]), mean(agg[n][1])) for n, _ in models)))
                for n, _ in models[1:]:
                    d = [x - y for x, y in zip(agg[n][0], agg["mid"][0])]
                    dl = [x - y for x, y in zip(agg[n][1], agg["mid"][1])]
                    print("   %-11s minus mid: Brier x1000 %+.1f (se %.1f; model better on %d of %d days), log loss %+.3f (se %.3f)   [negative = model better than the ladder]" % (
                        n, 1000 * mean(d), 1000 * se(d), sum(1 for x in d if x < 0), len(d), mean(dl), se(dl)))

    print("\n== 4. SCORING ON SETTLED CLOSES: per close day mean over rungs of Brier and log loss, probabilities clipped to [0.005,0.995]")
    print("rungs: two-sided, spread <= 10c, mid in [0.02,0.98], with a result. Every model scores the same rungs. The unit is the close day; nested rungs are averaged inside the day.")
    score_block(rec, HZ, "RECORDED frames 12-21..12-30")

    # 4b. Kalshi's own hourly history (in-sample months only; no hold-out), quotes = CLOSING bid/ask of the hour, sizes unknown, rungs = those that traded
    def hist_recs(lag):
        out = []
        t_lo = min(v["close"] for v in prints.values() if v["close"] >= 1796050000.0)        # first close on/after 11-30 (candles start 11-16: >= 14 days of history)
        for fr in panel.history_frames(DATA, start=t_lo - 13 * 3600.0, end=1797560000.0):
            ts = fr["ts"]
            for m in fr["markets"]:
                if m.get("series") != SER or (m.get("strike") or {}).get("type") != "greater":
                    continue
                S = m["close"]
                h = (S - ts) / 3600.0
                if not any(abs(h - x) < 0.01 for x in HZ) or S < t_lo or m["event"] not in prints:
                    continue
                h = min(HZ, key=lambda x: abs(x - h))
                ya = m.get("ya")
                if ya is None and m.get("nb") is not None:
                    ya = 1.0 - m["nb"]
                yb = m.get("yb")
                if yb is None or ya is None or ya <= yb:
                    continue
                ti = ts - lag * 3600.0
                F = cd.c.get(ti)
                if F is None:
                    continue
                key = (m["event"], h, lag)
                c = hctx.get(key)
                if c is None:
                    c = hctx[key] = Ctx(cd, ti, S, F, basis_before.get(m["event"]))
                if c.sal is None:
                    continue
                y = outc.get(m["id"])
                K = float(m["strike"]["floor"])
                ev_close[m["event"]] = S
                out.append({"ev": m["event"], "h": h, "K": K, "mid": (yb + ya) / 2.0, "sp": ya - yb, "y": None if y is None else float(y[0]), "ts": ts,
                            "z": math.log(K / F) / c.sal, "g7": c.pg(K, "s7"), "g30": c.pg(K, "s30"), "gal": c.pg(K, "sal"), "em": c.pe(K), "ba": c.pbasis(K)})
        return out

    hctx = {}
    for lag, tag in ((1, "HISTORY hourly quotes, perp = candle close one hour BEFORE the quote (honest lag)"), (0, "HISTORY hourly quotes, perp = candle close of the SAME hour (upper bound for the fair)")):
        hr = hist_recs(lag)
        print("\n== 4b. %s: %d rung observations" % (tag, len(hr)))
        print("   Kalshi's own hourly candles: yb/ya are the CLOSING best bid/ask of the hour, sizes unknown, only rungs that traded in the last 8 days of the market are there;")
        print("   the perp is the hourly trade close (not the index `ref`) so the print-vs-perp basis here is candle-based; events closing 11-30..12-17 (>= 14 days of candles before each).")
        score_block(hr, HZ, "HIST lag %dh" % lag)


    # ---------------------------------------------------------------- 5. maker view
    print("\n== 5. THE P8-07 QUOTE AGAINST THE PERP-VOL FAIR (rule as coded: spread >= 4 ticks, mid in [0.05,0.95], the 2 rungs per event nearest 0.50, > 12 h to the close)")
    print("   bids at yb+tick (YES) and nb+tick (NO). EV per contract before fees if the fair is right: YES bid = fair-(yb+tick); NO bid = (1-fair)-(nb+tick). With fair = mid each is +(half spread - tick).")
    mk = []
    for fi, (ts, fl, pi, rungs) in enumerate(frames):
        for ev in sorted({r["ev"] for r in rungs}):
            S = ev_close[ev]
            if not 12.0 * 3600 < S - ts <= 23 * 3600:
                continue
            pj = prev_ref(perps, frames[fi])
            if pj is None:
                continue
            rl = []
            for r in rungs:
                if r["ev"] != ev or None in (r["yb"], r["ya"], r["nb"], r["na"]):
                    continue
                mid = (r["yb"] + r["ya"]) / 2.0
                if round((r["ya"] - r["yb"]) / r["tick"]) >= 4 and 0.05 <= mid <= 0.95:
                    rl.append((abs(mid - 0.5), r, mid))
            if not rl:
                continue
            rl.sort(key=lambda x: x[0])
            tp, F = perps[pj][0], perps[pj][1]
            c = Ctx(cd, tp, S, F, basis_before.get(ev))
            if c.sal is None:
                continue
            for _, r, mid in rl[:2]:
                y = outc.get(r["id"])
                mk.append({"ev": ev, "ts": ts, "K": r["K"], "mid": mid, "tick": r["tick"], "yb": r["yb"], "ya": r["ya"], "nb": r["nb"], "gal": c.pg(r["K"], "sal"),
                           "g30": c.pg(r["K"], "s30"), "em": c.pe(r["K"]), "z": math.log(r["K"] / F) / c.sal, "y": None if y is None else y[0]})
    pdm = collections.defaultdict(list)
    for m in mk:
        pdm[day(ev_close[m["ev"]])].append(m)
    print("maker-eligible (frame, rung) pairs: %d over %d close days (%s)" % (len(mk), len(pdm), " ".join(sorted(pdm))))
    print("close day  pairs  mean z  mid    fair(G_al)  Delta=mid-fair  Delta[G_30d]  Delta[Emp] | EV YESbid  EV NObid  cushion(half spread - tick) | share of these rungs that settled YES")
    D = []
    for d in sorted(pdm):
        L = pdm[d]
        row = (mean(100 * (m["mid"] - m["gal"]) for m in L), mean(100 * (m["mid"] - m["g30"]) for m in L),
               mean([100 * (m["mid"] - m["em"]) for m in L if m["em"] is not None] or [float("nan")]),
               mean(100 * (m["gal"] - m["yb"] - m["tick"]) for m in L), mean(100 * ((1 - m["gal"]) - m["nb"] - m["tick"]) for m in L),
               mean(100 * ((m["ya"] - m["yb"]) / 2.0 - m["tick"]) for m in L))
        D.append(row)
        ys = [m["y"] for m in L if m["y"] is not None]
        print("%s %4d  %+5.2f  %.3f  %.3f      %s c         %s c       %s c   | %s  %s  %s | %s" % (
            d, len(L), mean(m["z"] for m in L), mean(m["mid"] for m in L), mean(m["gal"] for m in L), f2(row[0], 1), f2(row[1], 1), f2(row[2], 1), f2(row[3], 1),
            f2(row[4], 1), f2(row[5], 1), "%.2f of %d" % (mean(ys), len(ys)) if ys else "open"))
    print("mean over %d close days: Delta(G_al) %s c (se %s); EV YESbid %s c, EV NObid %s c, cushion %s c" % (
        len(D), f2(mean(x[0] for x in D), 2), f2(se(x[0] for x in D), 2), f2(mean(x[3] for x in D), 2), f2(mean(x[4] for x in D), 2), f2(mean(x[5] for x in D), 2)))

    # ---------------------------------------------------------------- 5b. flow side
    print("\n== 5b. WHICH SIDE OF A NATGAS RUNG TAKERS HIT (scripts/markout.collect steps on KXNATGASD from 12-27 00:00Z; one step = one volume step with a book <= 200 s older)")
    print("   s=+1: a taker BOUGHT YES at the ask (fills a maker's NO bid). s=-1: a taker SOLD YES at the bid (fills a maker's YES bid). wing vs the perp ref two rows before the step.")
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import markout  # noqa: E402
    steps, drops = markout.collect(panel.frames(DATA, start=1798329600.0, end=asof, fine=True, steps=True), series=[SER], horizons=(600,))
    print("steps %d; drops %s" % (len(steps), dict(drops)))
    byk = collections.defaultdict(lambda: collections.defaultdict(float))
    cnt = collections.defaultdict(lambda: collections.defaultdict(int))
    for st in steps:
        j = bisect.bisect_right(ptimes, st["ts"]) - 2
        if j < 0 or st["yb0"] is None or st["ya0"] is None:
            continue
        K = float(st["id"].split("-T")[-1])
        mid0 = (st["yb0"] + st["ya0"]) / 2.0
        key = ("upper" if K >= perps[j][1] else "lower", "mid<=.35 or >=.65" if (mid0 <= 0.35 or mid0 >= 0.65) else "mid .35-.65", "far(>3h)" if st["far"] else "near-close")
        dd = day(st["close"])
        byk[key][(dd, st["s"])] += st["n"]
        cnt[key][(dd, st["s"])] += 1
    for key in sorted(byk):
        c = byk[key]
        days = sorted({d for d, _ in c})
        print("  %-6s %-18s %-10s taker bought YES %6.1f contracts (%d steps), sold YES %6.1f (%d steps); close days %d [per day: bought/sold]: %s" % (
            key[0], key[1], key[2], sum(v for (d, s), v in c.items() if s > 0), sum(v for (d, s), v in cnt[key].items() if s > 0),
            sum(v for (d, s), v in c.items() if s < 0), sum(v for (d, s), v in cnt[key].items() if s < 0), len(days),
            "; ".join("%s %.0f/%.0f ct, %d/%d steps" % (d[5:], c[(d, 1)], c[(d, -1)], cnt[key][(d, 1)], cnt[key][(d, -1)]) for d in days)))
    # who is paid on the side a post-only quote one tick inside the touch would have been filled on (markout.py's mk+1 book: first in the queue, an upper bound)
    print("\n   Post-only quote one tick inside the touch (markout.py `mk+1`: YES bid when a taker sold YES, NO bid when a taker bought YES), cents a contract, maker fee 0 (fee field ['k',1.0,0]),")
    print("   weight min(contracts, 10) (the bot's lot), steps with an old spread >= 2 ticks only, mean per close day then over days; `+600` = marked at the mid 10 min later, `settle` = held to the result (settled days only).")
    fig = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]))   # key -> (day, side) -> [w*settle, w_settle, w*m600, w_m600, nsteps, contracts]
    for st in steps:
        j = bisect.bisect_right(ptimes, st["ts"]) - 2
        if j < 0 or st["yb0"] is None or st["ya0"] is None:
            continue
        r = markout.pnl(st, outc, None, horizons=(600,))
        mk1 = [x for x in ("mk+1",)]
        K = float(st["id"].split("-T")[-1])
        key = ("upper" if K >= perps[j][1] else "lower", "far(>3h)" if st["far"] else "near-close")
        side = "YESbid hit (taker sold)" if st["s"] < 0 else "NObid hit (taker bought)"
        w = min(st["n"], 10.0)
        a = fig[key][(day(st["close"]), side)]
        if "settle" in r and "mk+1" in r["settle"]:
            a[0] += w * r["settle"]["mk+1"]
            a[1] += w
        if "+600" in r and "mk+1" in r["+600"]:
            a[2] += w * r["+600"]["mk+1"]
            a[3] += w
        if "mk+1" in markout.entries(st, None):
            a[4] += 1
        a[5] += st["n"]
    for key in sorted(fig):
        for side in ("YESbid hit (taker sold)", "NObid hit (taker bought)"):
            ds = sorted({d for d, sd in fig[key] if sd == side})
            sv = [(d, fig[key][(d, side)][0] / fig[key][(d, side)][1]) for d in ds if fig[key][(d, side)][1] > 0]
            mv = [(d, fig[key][(d, side)][2] / fig[key][(d, side)][3]) for d in ds if fig[key][(d, side)][3] > 0]
            print("  %-6s %-10s %-24s settle: %s over %d settled days [%s]; +600: %s over %d days [%s]; steps with a mk+1 entry %d" % (
                key[0], key[1], side, f2(mean(v for _, v in sv), 1) if sv else "  --", len(sv), " ".join("%s %s" % (d[5:], f2(v, 1).strip()) for d, v in sv),
                f2(mean(v for _, v in mv), 1) if mv else "  --", len(mv), " ".join("%s %s" % (d[5:], f2(v, 1).strip()) for d, v in mv),
                sum(fig[key][(d, side)][4] for d in ds)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
