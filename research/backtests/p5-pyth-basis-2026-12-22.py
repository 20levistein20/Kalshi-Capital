#!/usr/bin/env python3
"""P5 quant: how far does a Kalshi perp sit from the Pyth feed that settles the Pyth markets? (2026-12-22)

Read-only. Reads the synced ledger (data/snaps/*, data/meta/{settled,perp_bars,rules}.json,
data/cache/perp_candles.json) and prints markdown tables. Run from anywhere:

    python3 research/backtests/p5-pyth-basis-2026-12-22.py

Nothing under data/ is written. No Kalshi call is made here (the shell cannot reach Kalshi). The only values
that did NOT come from the ledger are the CONNECTOR_SETTLED results below: public `get_market` reads of
already-finalised daily-ladder rungs, fetched 2026-12-22T01:30Z, transcribed by hand with the ticker so each
one can be re-checked with the same public call.

Parts
  A  candle alignment (which instant does a perp hourly candle's close belong to?)
  B  settlement brackets of the 12-21 22:00Z daily ladders vs the perp at the same instant -> basis interval
  C  market-implied level of the daily ladders vs the perp ref, every frame within 26 h of the close
  D  monthly Pyth high/low rungs: perp extreme vs barrier, bid/ask/depth, reflection price, implied basis
  E  buffer summary per underlying
"""
import glob
import gzip
import json
import math
import os
import re
import statistics as st
import sys
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
D = os.path.join(ROOT, "data")
YEAR_S = 365.0 * 86400.0
UTC = timezone.utc


def tstr(t, f="%m-%d %H:%MZ"):
    return datetime.fromtimestamp(t, UTC).strftime(f)


def utc(y, mo, d, h, mi=0):
    return datetime(y, mo, d, h, mi, tzinfo=UTC).timestamp()


# ---------------------------------------------------------------- inputs
FRAMES = []
for f in sorted(glob.glob(os.path.join(D, "snaps", "*", "*.json.gz"))):
    j = json.load(gzip.open(f))
    FRAMES.append((j["ts"], j["markets"], j["perps"]))
CAND = json.load(open(os.path.join(D, "cache", "perp_candles.json")))["candles"]   # [ts, o, h, l, c, vol] hourly
BARS = json.load(open(os.path.join(D, "meta", "perp_bars.json")))                  # [ts, mid, ref, spread, n] 30 min
SETTLED = json.load(open(os.path.join(D, "meta", "settled.json")))                 # id -> [result, ts]
CS = {}
for k, v in FRAMES[-1][2].items():
    CS[v["ticker"]] = v["cs"]

# underlying -> (perp ticker, daily Pyth ladder series, monthly high series, monthly low series, nominal strike step)
U = {
    "gold":   ("KXGOLDPERP",    "KXGOLDD",    "KXGOLDHIGHM",    "KXGOLDLOWM",    10.0),
    "brent":  ("KXBRENTFUTURE", "KXBRENTD",   "KXBRENTHIGHM",   "KXBRENTLOWM",   0.5),
    "silver": ("KXSILVERPERP",  "KXSILVERD",  "KXSILVERHIGHM",  "KXSILVERLOWM",  0.25),
    "copper": ("KXCOPPERPERP",  "KXCOPPERD",  "KXCOPPERHIGHM",  "KXCOPPERLOWM",  0.02),
    "natgas": ("KXHHGASFUTURE", "KXNATGASD",  "KXNATGASHIGHM",  "KXNATGASLOWM",  0.005),
    "wti":    ("KXWTIFUTURE",   None,         "KXWTIHIGHM",     "KXWTILOWM",     None),   # no Pyth WTI daily ladder
}

# Public `get_market` reads, fetched 2026-12-22T01:30Z (status finalized, field "result"), event close 2026-12-21T22:00Z.
# Rule text of each: "close price of the 1-minute candlestick ... on December 21, 2026 at 5:00 PM EST is above X";
# "The settlement value is rounded to the nearest 2 decimal places" (3 for natural gas).
CONNECTOR_SETTLED = {
    "KXGOLDD-26DEC2117-T3608": "yes", "KXGOLDD-26DEC2117-T3618": "yes", "KXGOLDD-26DEC2117-T3628": "no",
    "KXBRENTD-26DEC2117-T88.50": "yes",
    "KXSILVERD-26DEC2117-T42": "yes", "KXSILVERD-26DEC2117-T42.25": "no",
    "KXCOPPERD-26DEC2117-T5.50": "no",
    "KXNATGASD-26DEC2117-T3.125": "yes", "KXNATGASD-26DEC2117-T3.130": "yes", "KXNATGASD-26DEC2117-T3.135": "no",
}
S_CLOSE = utc(2026, 12, 21, 22, 0)         # 5:00 PM EST
W0 = utc(2026, 12, 9, 22, 20)              # monthly window opens 5:20 PM ET Dec 9
MONTH_END = 1798779599.0                   # 2027-01-01T04:59:59Z (close of the *M markets)


BR = {}   # underlying -> list of (measure name, lo_frac, hi_frac) from part B
LM = {}   # underlying -> median ladder-implied gap, frames <= 4 h to close (part C)


def und_px(tk, x):
    return x / CS[tk]


def candles(tk):
    return {int(r[0]): r for r in CAND[tk]}


def bars(tk):
    return {int(r[0]): r for r in BARS[tk]}


def fmt(x, n=4):
    return "n/a" if x is None else ("%.*f" % (n, x))


def pct(x, n=2):
    return "n/a" if x is None else ("%+.*f%%" % (n, 100 * x))


def realized_vol(series):
    acc = span = 0.0
    n = 0
    for (t0, a), (t1, b) in zip(series, series[1:]):
        if a and b and a > 0 and b > 0 and t1 > t0:
            acc += math.log(b / a) ** 2
            span += t1 - t0
            n += 1
    return math.sqrt(acc / span * YEAR_S) if n >= 3 and span > 0 else None


def ncdf(x):
    return 0.5 * math.erfc(-x / math.sqrt(2))


def reflect(S, B, T, vol, kind, dt_s=60.0):
    """P(path touches B before T), driftless lognormal, discrete 1-minute monitoring shift (as p5_reflect_extremum_m1)."""
    if S <= 0 or B <= 0 or T <= 0 or vol <= 0:
        return None
    shift = 0.5826 * vol * math.sqrt(dt_s / YEAR_S)
    Be = B * math.exp(shift if kind == "hi" else -shift)
    s = vol * math.sqrt(T)
    v2 = 0.5 * s * s
    if kind == "hi":
        if S >= Be:
            return 1.0
        b = math.log(Be / S)
        return min(1.0, ncdf((-b - v2) / s) + (S / Be) * ncdf((-b + v2) / s))
    if S <= Be:
        return 1.0
    a = math.log(S / Be)
    return min(1.0, ncdf((-a + v2) / s) + (S / Be) * ncdf((-a - v2) / s))


def md(rows, head):
    print("| " + " | ".join(head) + " |")
    print("|" + "|".join("---" for _ in head) + "|")
    for r in rows:
        print("| " + " | ".join(str(x) for x in r) + " |")
    print()


# ================================================================ A. candle alignment
def part_a():
    print("## A. Which instant does a perp hourly candle label belong to?\n")
    print("Test 1: close(candle ts) minus the 30-min bar `ref` at ts+off, per offset; the offset with the smallest sd "
          "is the instant the close belongs to. `perp_bars` rows are labelled by bar start (value is the bar's end).\n")
    rows = []
    best = {}
    for u, (tk, *_r) in U.items():
        c, b = candles(tk), bars(tk)
        cells = []
        for off in (-3600, -1800, 0, 1800, 3600):
            d = [(r[4] - b[int(r[0]) + off][2]) / b[int(r[0]) + off][2] for r in c.values() if int(r[0]) + off in b]
            cells.append("%.1f (n=%d)" % (1e4 * st.pstdev(d), len(d)) if len(d) > 5 else "n/a")
        rows.append([u] + cells)
    md(rows, ["perp", "sd bps @ bar ts-3600", "ts-1800", "ts+0", "ts+1800", "ts+3600"])
    print("Test 2 (real timestamps): frames within 10 min after a full hour h: sd of (frame ref - close of candle ts=h) "
          "vs (frame ref - close of candle ts=h-3600), in bps of price.\n")
    rows = []
    for u, (tk, *_r) in U.items():
        c = candles(tk)
        a, b2 = [], []
        for t, _m, p in FRAMES:
            sec = t % 3600
            q = p.get("P:" + tk)
            if sec > 600 or not q or not q.get("open"):
                continue
            h = int(t - sec)
            if h in c:
                a.append((q["ref"] - c[h][4]) / q["ref"])
            if h - 3600 in c:
                b2.append((q["ref"] - c[h - 3600][4]) / q["ref"])
        rows.append([u, len(a), "%.1f" % (1e4 * st.pstdev(a)) if len(a) > 4 else "n/a", len(b2),
                     "%.1f" % (1e4 * st.pstdev(b2)) if len(b2) > 4 else "n/a"])
    md(rows, ["perp", "n (ts=h)", "sd bps vs candle ts=h", "n (ts=h-3600)", "sd bps vs candle ts=h-3600"])
    print("Reading: smallest sd at bar offset -1800 and at ts=h means **the candle labelled h closes at instant h** "
          "(end-labelled); the candle labelled 22:00Z is the hour 21:00-22:00Z and its close is the perp at the 22:00Z settle "
          "instant. Test 3: what price series is the candle? mean (candle close - bar ref) and (candle close - bar mid), "
          "as % of price, at bar ts-1800.\n")
    rows = []
    for u, (tk, *_r) in U.items():
        c, b = candles(tk), bars(tk)
        dr = [(r[4] - b[int(r[0]) - 1800][2]) / b[int(r[0]) - 1800][2] for r in c.values() if int(r[0]) - 1800 in b]
        dm = [(r[4] - b[int(r[0]) - 1800][1]) / b[int(r[0]) - 1800][1] for r in c.values() if int(r[0]) - 1800 in b]
        if len(dr) > 5:
            rows.append([u, len(dr), pct(st.mean(dr), 3), "%.3f%%" % (100 * st.pstdev(dr)), pct(st.mean(dm), 3),
                         "%.3f%%" % (100 * st.pstdev(dm))])
    md(rows, ["perp", "n", "mean(close-ref)", "sd", "mean(close-mid)", "sd"])


# ================================================================ B. settlement brackets
def strike_of(id_):
    m = re.search(r"-T([0-9.]+)$", id_)
    return float(m.group(1)) if m else None


def part_b():
    print("## B. 12-21 22:00Z (5:00 PM EST) daily ladders: Pyth bracket vs the perp at the settle instant\n")
    obs = {}   # series -> {strike: result}
    for id_, (res, _ts) in SETTLED.items():
        m = re.match(r"K:(KX[A-Z]+)-26DEC2117-T", id_)
        if m:
            obs.setdefault(m.group(1), {})[strike_of(id_)] = "yes" if res >= 0.5 else "no"
    ledger_n = {s: len(v) for s, v in obs.items()}
    for id_, res in CONNECTOR_SETTLED.items():
        s = id_.split("-")[0]
        obs.setdefault(s, {})[strike_of(id_)] = res
    # strikes listed in the last frame before close, for spacing
    last_listed = {}
    for t, mk, _p in FRAMES:
        if t < S_CLOSE:
            for m in mk:
                if abs(m["close"] - S_CLOSE) < 1:
                    last_listed.setdefault(m["series"], {})[m["strike"]["floor"]] = t
    # perp measures at the settle instant
    out = {}
    rows, rows2 = [], []
    for u, (tk, ser, *_r) in U.items():
        if ser is None:
            continue
        o = obs.get(ser, {})
        yes = [k for k, v in o.items() if v == "yes"]
        no = [k for k, v in o.items() if v == "no"]
        lo, hi = max(yes), min(no)
        assert lo < hi, (ser, lo, hi)
        c, b = candles(tk), bars(tk)
        cs = CS[tk]
        meas = {}
        meas["candle close ts=22:00 (primary)"] = und_px(tk, c[int(S_CLOSE)][4])
        meas["30-min bar ref (bar ts 21:30)"] = und_px(tk, b[int(S_CLOSE) - 1800][2])
        meas["30-min bar mid (bar ts 21:30)"] = und_px(tk, b[int(S_CLOSE) - 1800][1])
        pre = [(t, p["P:" + tk]) for t, _m, p in FRAMES if t <= S_CLOSE][-1]
        post = [(t, p["P:" + tk]) for t, _m, p in FRAMES if t > S_CLOSE][0]
        w = (S_CLOSE - pre[0]) / (post[0] - pre[0])
        meas["frame ref interpolated 21:47->22:17"] = und_px(tk, pre[1]["ref"] * (1 - w) + post[1]["ref"] * w)
        meas["alt: candle ts=21:00 close (if labels were open-times)"] = und_px(tk, c[int(S_CLOSE) - 3600][4])
        step = sorted(set(last_listed.get(ser, {})))
        gaps = [round(b2 - a, 6) for a, b2 in zip(step, step[1:]) if lo - 1e-9 <= a <= hi + 1e-9 or lo - 1e-9 <= b2 <= hi + 1e-9]
        rows.append([u, ser, "%g yes (%d strikes)" % (lo, len(yes)), "%g no (%d strikes)" % (hi, len(no)),
                     "%g" % (hi - lo), pct((hi - lo) / ((hi + lo) / 2)), "%d ledger + %d connector" % (ledger_n.get(ser, 0), len(o) - ledger_n.get(ser, 0)),
                     len(step)])
        for name, m in meas.items():
            rows2.append([u, name, fmt(m, 4 if m < 100 else 1), "(%s, %s]" % (fmt(lo - m, 4 if m < 100 else 1), fmt(hi - m, 4 if m < 100 else 1)),
                          "(%s, %s]" % (pct((lo - m) / m), pct((hi - m) / m)), pct(((lo + hi) / 2 - m) / m)])
        out[u] = {"lo": lo, "hi": hi, "meas": meas}
        BR[u] = [(n_, (lo - m_) / m_, (hi - m_) / m_) for n_, m_ in meas.items() if not n_.startswith("alt") and "mid" not in n_]
    md(rows, ["underlying", "series", "highest YES strike", "lowest NO strike", "bracket width", "width % of level",
              "results used", "rungs listed in last pre-close frame"])
    print("Pyth 1-min close at 22:00Z lies in (YES strike, NO strike] (settlement rounded to 2 dp; 3 dp for gas). "
          "Basis = Pyth minus perp, in underlying units and as a fraction of the perp level.\n")
    md(rows2, ["underlying", "perp measure at 22:00Z", "perp level", "basis interval (Pyth - perp)", "as fraction", "bracket-midpoint basis"])
    return out


# ================================================================ C. ladder-implied level vs perp
def ladder_median(rungs, step):
    """rungs: [(strike, yb, ya)] -> strike where P(above)=0.5 on mids of two-sided rungs (spread<=0.10), monotone."""
    r = sorted((k, 0.5 * (b + a)) for k, b, a in rungs if b is not None and a is not None and a - b <= 0.10)
    mids = []
    run = 1.0
    for k, mid in r:
        run = min(run, mid)
        mids.append((k, run))
    for (k0, m0), (k1, m1) in zip(mids, mids[1:]):
        if m0 >= 0.5 > m1 and k1 - k0 <= 5 * step + 1e-9:
            return k0 + (k1 - k0) * (m0 - 0.5) / (m0 - m1), len(r)
    return None, len(r)


def part_c():
    print("## C. Daily-ladder implied median (market's Pyth level) minus perp ref, frames with the perp open\n")
    res = {}
    for u, (tk, ser, _h, _l, step) in U.items():
        if ser is None:
            continue
        for t, mk, p in FRAMES:
            q = p.get("P:" + tk)
            if not q or not q.get("open") or not q.get("ref"):
                continue
            by_ev = {}
            for m in mk:
                if m["series"] == ser and m.get("strike", {}).get("floor") is not None:
                    by_ev.setdefault(m["event"], []).append(m)
            for ev, ms in by_ev.items():
                tte = (ms[0]["close"] - t) / 3600.0
                if not (0.25 < tte <= 26):
                    continue
                med, n = ladder_median([(m["strike"]["floor"], m.get("yb"), m.get("ya")) for m in ms], step)
                if med is None:
                    continue
                ref = und_px(tk, q["ref"])
                res.setdefault(u, []).append((t, ev, tte, n, med, ref, (med - ref) / ref, ms[0]["close"]))
    rows = []
    for u, v in res.items():
        for lab, sel in (("<=26 h", lambda x: True), ("<=4 h", lambda x: x[2] <= 4)):
            g = [x[6] for x in v if sel(x)]
            if len(g) >= 3:
                g2 = sorted(g)
                rows.append([u, lab, len(g), pct(st.median(g)), pct(st.mean(g)), "%.2f%%" % (100 * st.pstdev(g)), pct(g2[0]), pct(g2[-1]),
                             "%d..%d" % (min(x[3] for x in v if sel(x)), max(x[3] for x in v if sel(x)))])
    md(rows, ["underlying", "time to close", "n frames", "median gap", "mean gap", "sd", "min", "max", "two-sided rungs used"])
    for u, v in res.items():
        g4 = [x[6] for x in v if x[2] <= 4]
        if len(g4) >= 3:
            LM[u] = st.median(g4)
    print("Per event (close time), same frames:\n")
    rows = []
    for u, v in res.items():
        for cl in sorted({x[7] for x in v}):
            g = [x[6] for x in v if x[7] == cl]
            if len(g) >= 3:
                rows.append([u, tstr(cl), len(g), pct(st.median(g)), pct(min(g)), pct(max(g)), tstr(min(x[0] for x in v if x[7] == cl)),
                             tstr(max(x[0] for x in v if x[7] == cl))])
    md(rows, ["underlying", "event close", "n frames", "median gap", "min", "max", "first frame", "last frame"])
    # the 12-21 event in the two hours before it settled
    print("Frames of the 12-21 event within 2 h of its close (the market's own read of Pyth at the settle):\n")
    rows = []
    for u, v in res.items():
        for t, ev, tte, n, med, ref, g, cl in v:
            if abs(cl - S_CLOSE) < 1 and tte <= 2:
                rows.append([u, tstr(t), "%.2f" % tte, n, fmt(med, 4 if med < 100 else 1), fmt(ref, 4 if ref < 100 else 1), pct(g)])
    md(rows, ["underlying", "frame", "h to close", "rungs", "ladder median", "perp ref", "gap"])
    return res


# ================================================================ D. monthly rungs
def part_d(fi=-1, only=None, head=True):
    tn, mk, pf = FRAMES[fi]
    if head:
        print("## D. Monthly Pyth high/low rungs in the latest frame (%s)\n" % tstr(tn, "%m-%d %H:%MZ"))
    else:
        print("Frame %s (rungs no longer listed in the latest frame; extremes as of that frame):\n" % tstr(tn))
    T = (MONTH_END - tn) / YEAR_S
    info = {}
    rows0 = []
    for u, (tk, _s, hs, ls, _st) in U.items():
        c = candles(tk)
        cl = [(int(r[0]), und_px(tk, r[4])) for r in sorted(c.values())][-336:]
        vol = realized_vol(cl)
        strict = [r for r in c.values() if r[0] - 3600 >= W0 and r[0] <= tn]   # candle hour fully inside the window, completed by tn
        hi_h = max(und_px(tk, r[2]) for r in strict); lo_l = min(und_px(tk, r[3]) for r in strict)
        hi_c = max(und_px(tk, r[4]) for r in strict); lo_c = min(und_px(tk, r[4]) for r in strict)
        ref = und_px(tk, pf["P:" + tk]["ref"])
        hh = max(strict, key=lambda r: r[2]); ll = min(strict, key=lambda r: r[3])
        info[u] = dict(vol=vol, hi_h=max(hi_h, ref), lo_l=min(lo_l, ref), hi_c=max(hi_c, ref), lo_c=min(lo_c, ref), ref=ref, tk=tk)
        rows0.append([u, "%.5g" % ref, "%.3f" % vol, len(strict), "%.4g @ %s" % (hi_h, tstr(hh[0])), "%.4g" % hi_c, "%.4g @ %s" % (lo_l, tstr(ll[0])),
                      "%.4g" % lo_c])
    if head:
      md(rows0, ["underlying", "perp ref now", "realised vol (last 336 hourly closes)", "hourly candles in window",
                                 "max hourly HIGH", "max hourly CLOSE", "min hourly LOW", "min hourly CLOSE"])
    rows = []
    sol = []
    for m in sorted((m for m in mk if m["series"].endswith(("HIGHM", "LOWM")) and m.get("strike") and (only is None or m["id"] in only)),
                    key=lambda m: (m["series"], m["strike"].get("floor") or m["strike"].get("cap"))):
        s = m["series"]
        u = next((u for u, v in U.items() if s in (v[2], v[3])), None)
        if u is None:
            continue
        kind = "hi" if s == U[u][2] else "lo"
        B = m["strike"]["floor"] if kind == "hi" else m["strike"]["cap"]
        i = info[u]
        Eu = i["hi_h"] if kind == "hi" else i["lo_l"]       # upper bound of the perp's 1-min-close extreme (wick)
        El = i["hi_c"] if kind == "hi" else i["lo_c"]       # lower bound (hourly closes only)
        ex_u = (Eu - B) / B if kind == "hi" else (B - Eu) / B
        ex_l = (El - B) / B if kind == "hi" else (B - El) / B
        yb, ya = m.get("yb"), m.get("ya")
        lastp = m.get("last")
        mid = 0.5 * (yb + ya) if yb is not None and ya is not None else None
        S = i["ref"]
        p0 = reflect(S, B, T, i["vol"], kind)
        p_lo, p_hi = reflect(S, B, T, i["vol"] * 0.8, kind), reflect(S, B, T, i["vol"] * 1.2, kind)
        touched_u, touched_l = ex_u > 0, ex_l > 0

        def solve(p, E):
            """Basis d (Pyth/perp - 1) with reflection price == p, on the NOT-yet-touched branch (the Pyth extreme E*(1+d) has not
            reached B, i.e. d < B/E-1 for a high rung, d > B/E-1 for a low rung). None: p is outside what that branch can quote
            (above it: the quote is consistent with 'already touched')."""
            if p is None or p >= 1:
                return None
            d0 = B / E - 1
            a, b2 = (-0.15, min(0.15, d0 - 1e-9)) if kind == "hi" else (max(-0.15, d0 + 1e-9), 0.15)
            if a >= b2:
                return None
            f = lambda d: reflect(S * (1 + d), B, T, i["vol"], kind) - p
            sgn = 1 if kind == "hi" else -1          # reflect increases with d for a high rung, decreases for a low rung
            if sgn * f(a) > 0 or sgn * f(b2) < 0:
                return None
            for _ in range(80):
                mdl = 0.5 * (a + b2)
                if sgn * f(mdl) < 0:
                    a = mdl
                else:
                    b2 = mdl
            return 0.5 * (a + b2)

        def model_at(d):
            if d is None:
                return None
            if (kind == "hi" and El * (1 + d) > B) or (kind == "lo" and El * (1 + d) < B):
                return 1.0
            return reflect(S * (1 + d), B, T, i["vol"], kind)

        br = BR.get(u)
        blo = min(x[1] for x in br) if br else None
        bhi = max(x[2] for x in br) if br else None
        m_lad = model_at(LM.get(u))
        m_br = ("%s..%s" % (fmt(model_at(blo), 2), fmt(model_at(bhi), 2))) if br else "n/a"
        d0u = B / Eu - 1      # basis at which the perp wick extreme just equals B in Pyth terms
        d0l = B / El - 1
        di_b, di_a, di_m = solve(yb, El), solve(ya, El), solve(mid, El)
        depth = "%s/%s" % ("%g" % m.get("ybs", 0), "%g" % m.get("yas", 0))
        rows.append([m["id"].split(":")[1].replace("-31DEC26", ""), kind, "%g" % B, "%.4g" % S, pct(ex_u), pct(ex_l),
                     fmt(yb, 2), fmt(ya, 2), fmt(lastp, 2), depth, "%.0f/%.0f" % (m["vol"], m["vol24"]),
                     fmt(p0, 2), "%s..%s" % (fmt(p_lo, 2), fmt(p_hi, 2)), fmt(m_lad, 2), m_br, pct(d0u), pct(d0l), pct(di_b), pct(di_m), pct(di_a)])
        sol.append((u, kind, B, ex_u, ex_l, yb, ya, mid, p0, d0u, d0l, di_b, di_m, di_a))
    md(rows, ["rung", "kind", "barrier", "perp ref", "excess: wick extreme", "excess: hourly-close extreme", "YES bid", "YES ask", "last",
              "bid/ask size", "vol/vol24", "reflect price @ basis 0", "reflect @ vol x0.8..x1.2", "model @ ladder-median basis (C, <=4h)",
              "model @ 12-21 settle bracket ends (B)", "basis d0 where wick extreme just touches",
              "d0 using closes", "implied basis from bid", "from mid", "from ask"])
    if head:
      print("excess = (extreme - barrier)/barrier for a high rung, (barrier - extreme)/barrier for a low rung; positive = the perp "
          "has already crossed. 'implied basis' = the Pyth/perp-1 for which the not-yet-touched reflection price equals the quote "
          "computed with the hourly-close extreme (Pyth settles on closes; wicks are not closes) and the branch where the Pyth extreme has not reached the barrier (n/a: the quote is above anything that branch can quote, i.e. consistent with already touched); constant basis assumed, vol as stated.\n")
    return info, sol


def part_d4():
    print("### D4. Rungs quoted earlier but gone from the latest frame (last frame each was listed)\n")
    last_seen = {}
    ids_last = {m["id"] for m in FRAMES[-1][1]}
    for fi, (t, mk, p) in enumerate(FRAMES):
        for m in mk:
            if m["series"].endswith(("HIGHM", "LOWM")) and m.get("strike") and m["id"] not in ids_last:
                last_seen[m["id"]] = fi
    byf = {}
    for id_, fi in last_seen.items():
        byf.setdefault(fi, set()).add(id_)
    for fi in sorted(byf):
        part_d(fi, byf[fi], head=False)


def part_d2():
    print("### D2. Quote history of the three rungs the desk trader cited (every 8th frame, 4 h; bid/ask of YES)\n")
    keys = {"K:KXGOLDLOWM-31DEC26-T3750": "gold LOWM T3750", "K:KXGOLDLOWM-31DEC26-T3600": "gold LOWM T3600",
            "K:KXBRENTHIGHM-31DEC26-T90": "brent HIGHM T90"}
    rows = []
    allb = {k: [] for k in keys}
    for idx, (t, mk, p) in enumerate(FRAMES):
        d = {m["id"]: m for m in mk}
        for k in keys:
            if k in d:
                m = d[k]
                allb[k].append((t, m.get("yb"), m.get("ya"), m.get("last")))
    for k, name in keys.items():
        v = allb[k]
        bids = [x[1] for x in v if x[1] is not None]
        asks = [x[2] for x in v if x[2] is not None]
        rows.append([name, len(v), "%s..%s" % (fmt(min(bids), 2), fmt(max(bids), 2)) if bids else "none", sum(1 for x in v if x[2] is None),
                     "%s..%s" % (fmt(min(asks), 2), fmt(max(asks), 2)) if asks else "none"])
    md(rows, ["rung", "frames present", "YES bid range", "frames with no YES ask", "YES ask range"])
    for k, name in keys.items():
        v = allb[k][::8] + ([allb[k][-1]] if allb[k] else [])
        md([[tstr(t), fmt(b, 2), fmt(a, 2), fmt(l, 2)] for t, b, a, l in v], [name + " frame", "yb", "ya", "last"])


def part_d3():
    print("### D3. Reproducing the desk's claim and the Brent wick\n")
    c = candles("KXGOLDPERP")
    last = [r for r in sorted(c.values())][-264:]
    below = sum(1 for r in last if und_px("KXGOLDPERP", r[4]) < 3750)
    print("gold perp: %d of the last %d hourly closes are below 3750 (desk: 248 of 264); min hourly low in the window %.1f; "
          "max hourly high %.1f.\n" % (below, len(last), min(und_px("KXGOLDPERP", r[3]) for r in c.values() if r[0] - 3600 >= W0),
                                        max(und_px("KXGOLDPERP", r[2]) for r in c.values() if r[0] - 3600 >= W0)))
    cb = candles("KXBRENTFUTURE")
    top = sorted((r for r in cb.values() if r[0] - 3600 >= W0), key=lambda r: -r[2])[:6]
    md([[tstr(r[0]), fmt(und_px("KXBRENTFUTURE", r[1]), 2), fmt(und_px("KXBRENTFUTURE", r[2]), 2), fmt(und_px("KXBRENTFUTURE", r[3]), 2),
         fmt(und_px("KXBRENTFUTURE", r[4]), 2), "%.0f" % r[5]] for r in top],
       ["Brent perp candle label (end of hour)", "open", "high", "low", "close", "volume"])
    print("Perp quotes in the frames after the 22:00Z halt (Brent): bid/ask are far apart while ref is stationary:\n")
    rows = []
    for t, _m, p in FRAMES:
        if utc(2026, 12, 21, 21, 0) <= t <= utc(2026, 12, 22, 2, 0):
            q = p["P:KXBRENTFUTURE"]
            rows.append([tstr(t), q["open"], fmt(und_px("KXBRENTFUTURE", q["bid"]), 2), fmt(und_px("KXBRENTFUTURE", q["ask"]), 2),
                         fmt(und_px("KXBRENTFUTURE", q["ref"]), 2), fmt(und_px("KXBRENTFUTURE", q["last"]), 2)])
    md(rows, ["frame", "open", "perp bid", "perp ask", "ref", "last"])


def part_e():
    print("## E. Buffer the evidence supports (hit_buf is a fraction of the barrier; current value 0.004)\n")
    print("Basis d = Pyth/perp - 1. Union of the bracket over the perp measures candle close, bar ref, interpolated frame ref (B). "
          "High rung: perp extreme must exceed the barrier by at least -d to guarantee the Pyth close did; low rung: by at least +d. "
          "'at least' = the adverse basis that the 12-21 bracket proves was present; 'enough on that day' = the worst the bracket allows. "
          "One settle per underlying: this is a range for that instant, not a distribution.\n")
    rows = []
    for u in ("gold", "brent", "silver", "copper", "natgas", "wti"):
        if u not in BR:
            rows.append([u, "no Pyth daily ladder", "n/a", "n/a", "n/a", "n/a"])
            continue
        lo = min(x[1] for x in BR[u])
        hi = max(x[2] for x in BR[u])
        need_lo, need_hi = max(0, -hi), max(0, lo)       # buffers the bracket proves are needed (hi rung, lo rung)
        enough = max(0, -lo, hi)
        if max(need_lo, need_hi) > 0.004:
            verdict = "NOT covered (needs >= %.2f%%)" % (100 * max(need_lo, need_hi))
        elif enough <= 0.004:
            verdict = "covered on that day"
        else:
            verdict = "0.4%% lies inside [at least, enough]: sufficiency not shown (bracket %.2f%% wide)" % (100 * (hi - lo))
        rows.append([u, "(%s, %s]" % (pct(lo), pct(hi)), "%.2f%% .. %.2f%%" % (100 * max(0, -hi), 100 * max(0, -lo)),
                     "%.2f%% .. %.2f%%" % (100 * max(0, lo), 100 * max(0, hi)), pct(LM[u]) if u in LM else "n/a", verdict])
    md(rows, ["underlying", "basis interval (union)", "HIGH-rung buffer: at least .. enough", "LOW-rung buffer: at least .. enough",
              "ladder-implied gap (<=4 h, median)", "does hit_buf 0.4% cover it?"])


def main():
    print("# P5 Pyth-vs-perp basis: %d frames (%s .. %s)\n" % (len(FRAMES), tstr(FRAMES[0][0]), tstr(FRAMES[-1][0])))
    part_a()
    b = part_b()
    part_c()
    part_d()
    part_d4()
    part_e()
    part_d2()
    part_d3()


if __name__ == "__main__":
    main()
