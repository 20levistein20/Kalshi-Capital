#!/usr/bin/env python3
"""Settlement-basis table from PUBLIC settled rungs vs the perp candle close at the settlement instant.

Run:  python3 -I research/notes/settlement-basis-2026-12-22.py        (about 2 s, deterministic, no network, no clock read)
Reads (read-only): data/cache/perp_candles.json, data/meta/perp_tape.json, data/meta/settled.json.
Writes nothing but stdout.  Calls no Kalshi tool.

PROVENANCE OF THE RUNGS.  The shell cannot reach Kalshi.  Every rung result in RUNGS below was read by the author
through the Kalshi connector's PUBLIC tool get_market (status "finalized", field `result`) on 2026-12-22 between
04:11Z and 04:33Z, and is copied here by hand from those tool results (the `fetched_at` of each call is in the
research note's call log).  Rungs of the 2026-12-21 events that the engine already holds are ALSO read from
data/meta/settled.json and checked against the connector values (a disagreement is printed and aborts).
The connector returns only `result` (yes/no), never a settlement value, so every day is a BRACKET:
  settle in (highest YES strike, lowest NO strike]   (rules: YES iff settle > strike).
Nothing here is a settlement value; every "basis" below is an interval.
"""
import json, math, os, sys, datetime as dt
from statistics import median, mean, pstdev

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
UTC = dt.timezone.utc


def ts(y, m, d, hh=0, mm=0):
    return int(dt.datetime(y, m, d, hh, mm, tzinfo=UTC).timestamp())


# series -> (perp ticker, contract size, instant UTC hour:min of the settlement source, rule label)
SER = {
    "BRENT": ("KXBRENTFUTURE", 0.01, (22, 0)),
    "WTI": ("KXWTIFUTURE", 0.01, (19, 30)),      # ICE settle 14:30 ET assumed (see note); candle interpolated
    "NATGAS": ("KXHHGASFUTURE", 0.1, (22, 0)),
    "SILVER": ("KXSILVERPERP", 0.1, (22, 0)),
    "COPPER": ("KXCOPPERPERP", 1.0, (22, 0)),
    "GOLD": ("KXGOLDPERP", 0.001, (22, 0)),
}

# (series, kind, (y,m,d), [(strike, 1=YES/0=NO), ...], event ticker)   kind: D daily, W weekly(Fri), M month-end
RUNGS = [
    ("BRENT", "D", (2026, 12, 7), [(87.50, 1), (88, 1), (88.50, 1), (89, 1), (89.50, 0)], "KXBRENTD-26DEC0717"),
    ("BRENT", "D", (2026, 12, 8), [(88.50, 1), (89, 1), (89.50, 1), (90, 1), (90.50, 0)], "KXBRENTD-26DEC0817"),
    ("BRENT", "D", (2026, 12, 9), [(89, 1), (89.50, 0)], "KXBRENTD-26DEC0917"),
    ("BRENT", "D", (2026, 12, 10), [(88, 1), (88.50, 0)], "KXBRENTD-26DEC1017"),
    ("BRENT", "D", (2026, 12, 14), [(83, 1), (83.50, 0)], "KXBRENTD-26DEC1417"),
    ("BRENT", "D", (2026, 12, 15), [(81.50, 1), (82, 0)], "KXBRENTD-26DEC1517"),
    ("BRENT", "D", (2026, 12, 16), [(84.50, 1), (85, 0), (85.50, 0), (86, 0)], "KXBRENTD-26DEC1617"),
    ("BRENT", "D", (2026, 12, 17), [(86.50, 1), (87.50, 0)], "KXBRENTD-26DEC1717"),
    ("BRENT", "D", (2026, 12, 21), [(88, 1), (88.50, 1), (89, 0), (89.50, 0), (90, 0)], "KXBRENTD-26DEC2117"),
    ("BRENT", "M", (2026, 11, 30), [(89.99, 1), (91.99, 0)], "KXBRENTMON-26NOV3017"),
    ("WTI", "D", (2026, 12, 7), [(81.49, 1), (81.99, 0)], "KXWTI-26DEC0714"),
    ("WTI", "D", (2026, 12, 8), [(81.49, 1), (81.99, 1), (82.49, 0)], "KXWTI-26DEC0814"),
    ("WTI", "D", (2026, 12, 9), [(81.49, 1), (81.99, 1), (82.49, 0)], "KXWTI-26DEC0914"),
    ("WTI", "D", (2026, 12, 10), [(81.49, 1), (81.99, 0)], "KXWTI-26DEC1014"),
    ("WTI", "D", (2026, 12, 14), [(77.49, 1), (77.99, 0)], "KXWTI-26DEC1414"),
    ("WTI", "D", (2026, 12, 15), [(75.49, 1), (75.99, 1), (76.49, 0)], "KXWTI-26DEC1514"),
    ("WTI", "D", (2026, 12, 16), [(77.49, 1), (77.99, 0), (78.49, 0)], "KXWTI-26DEC1614"),
    ("WTI", "D", (2026, 12, 17), [(80.49, 1), (80.99, 0)], "KXWTI-26DEC1714"),
    ("WTI", "D", (2026, 12, 18), [(79.99, 1), (80.49, 1), (80.99, 0), (81.49, 0)], "KXWTI-26DEC1818"),
    ("WTI", "D", (2026, 12, 21), [(80.49, 1), (80.99, 1), (81.49, 1), (81.99, 0)], "KXWTI-26DEC2118"),
    ("NATGAS", "M", (2026, 11, 30), [(3.399, 1), (3.499, 0)], "KXNATGASMON-26NOV3017"),
    ("NATGAS", "D", (2026, 12, 10), [(3.580, 1), (3.630, 1), (3.680, 0)], "KXNATGASD-26DEC1017"),
    ("NATGAS", "D", (2026, 12, 17), [(3.105, 1), (3.155, 1), (3.205, 0), (3.255, 0), (3.305, 0)], "KXNATGASD-26DEC1717"),
    ("NATGAS", "D", (2026, 12, 21), [(3.105, 1), (3.125, 1), (3.130, 1), (3.135, 0), (3.140, 0)], "KXNATGASD-26DEC2117"),
    ("SILVER", "M", (2026, 11, 30), [(41.99, 1), (42.99, 0)], "KXSILVERMON-26NOV3017"),
    ("SILVER", "D", (2026, 12, 15), [(42.75, 1), (43, 0)], "KXSILVERD-26DEC1517"),
    ("SILVER", "D", (2026, 12, 16), [(42.25, 1), (42.50, 0)], "KXSILVERD-26DEC1617"),
    ("SILVER", "D", (2026, 12, 17), [(43.25, 1), (43.50, 0)], "KXSILVERD-26DEC1717"),
    ("SILVER", "D", (2026, 12, 21), [(42, 1), (42.25, 0)], "KXSILVERD-26DEC2117"),
    ("COPPER", "M", (2026, 11, 30), [(5.49, 1), (5.55, 0)], "KXCOPPERMON-26NOV3017"),
    ("COPPER", "D", (2026, 12, 16), [(5.32, 1), (5.34, 0)], "KXCOPPERD-26DEC1617"),
    ("COPPER", "D", (2026, 12, 17), [(5.48, 1), (5.50, 0)], "KXCOPPERD-26DEC1717"),
    ("COPPER", "D", (2026, 12, 21), [(5.42, 1), (5.44, 1), (5.46, 1), (5.48, 1), (5.50, 0)], "KXCOPPERD-26DEC2117"),
    ("GOLD", "D", (2026, 12, 16), [(3654, 1), (3664, 0)], "KXGOLDD-26DEC1617"),
    ("GOLD", "D", (2026, 12, 17), [(3692, 1), (3702, 0)], "KXGOLDD-26DEC1717"),
    ("GOLD", "W", (2026, 12, 18), [(3654.99, 1), (3674.99, 0)], "KXGOLDW-26DEC1817"),
    ("GOLD", "D", (2026, 12, 21), [(3608, 1), (3618, 1), (3628, 0)], "KXGOLDD-26DEC2117"),
]

# 2026-12-21 ledger ids (data/meta/settled.json) -> (series, strike) used only as a cross-check of RUNGS
LEDGER_MAP = {"KXBRENTD-26DEC2117": "BRENT", "KXWTI-26DEC2118": "WTI", "KXCOPPERD-26DEC2117": "COPPER",
              "KXGOLDD-26DEC2117": "GOLD"}


def load():
    c = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
    t = json.load(open(os.path.join(ROOT, "data/meta/perp_tape.json")))
    s = json.load(open(os.path.join(ROOT, "data/meta/settled.json")))
    return c, t, s


CAND, TAPE, SETTLED = load()


def candle_map(tk):
    return {int(r[0]): r for r in CAND[tk]}


CM = {k: candle_map(v[0]) for k, v in SER.items()}


def perp_at(series, y, m, d, hh, mm):
    """perp trade price (hourly candle close; ts = END of the candle) at the instant, in underlying units.
    On the hour: that candle's close.  Half hour: linear between the two surrounding closes (flagged)."""
    tk, cs, _ = SER[series]
    base = ts(y, m, d, hh, 0)
    if mm == 0:
        r = CM[series].get(base)
        return (r[4] / cs, 0.0, "exact") if r else (None, None, "missing")
    a = CM[series].get(base)
    b = CM[series].get(base + 3600)
    if not a or not b:
        return None, None, "missing"
    pa, pb = a[4] / cs, b[4] / cs
    return (pa + pb) / 2, abs(pb - pa) / 2, "interp"


def bracket(rungs):
    ys = [k for k, r in rungs if r == 1]
    ns = [k for k, r in rungs if r == 0]
    lo = max(ys) if ys else None
    hi = min(ns) if ns else None
    if lo is not None and hi is not None and not lo < hi:
        raise SystemExit("INCONSISTENT bracket %r" % (rungs,))
    for k, r in rungs:       # monotone check: no NO below a YES
        if r == 0 and lo is not None and k <= lo:
            raise SystemExit("NO below YES %r" % (rungs,))
    return lo, hi


def Phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def hourly_vol(series, end_ts, days=14):
    cm = CM[series]
    xs = sorted(k for k in cm if end_ts - days * 86400 < k <= end_ts)
    rs = []
    for a, b in zip(xs, xs[1:]):
        if b - a == 3600 and cm[a][4] > 0 and cm[b][4] > 0:
            rs.append(math.log(cm[b][4] / cm[a][4]))
    if len(rs) < 100:
        return None, len(rs)
    return math.sqrt(sum(r * r for r in rs) / len(rs) * 8760), len(rs)


def p_yes(S, K, sig, hrs):
    tau = hrs / 8760.0
    sd = sig * math.sqrt(tau)
    return 1 - Phi((math.log(K / S) + 0.5 * sd * sd) / sd)


SD = {}


def main():
    out = print
    out("# settlement-basis-2026-12-22.py  (python3 -I; read-only on data/; rungs = connector get_market results, see header)")
    out("candles: %s  tape rows/series: %d (first %s, last %s UTC)" % (
        ", ".join("%s=%d" % (k, len(v)) for k, v in CAND.items() if k in [s[0] for s in SER.values()]),
        len(TAPE["KXGOLDPERP"]),
        dt.datetime.fromtimestamp(TAPE["KXGOLDPERP"][0][0], UTC).strftime("%m-%d %H:%MZ"),
        dt.datetime.fromtimestamp(TAPE["KXGOLDPERP"][-1][0], UTC).strftime("%m-%d %H:%MZ")))
    # --- cross-check against the ledger -------------------------------------------------------------
    nchk = 0
    for sid, (res, _) in SETTLED.items():
        ev = sid[2:].rsplit("-T", 1)
        if len(ev) != 2 or ev[0] not in LEDGER_MAP:
            continue
        k = float(ev[1])
        found = [r for (s_, kd, dd, rg, et) in RUNGS if et == ev[0] for (kk, r) in rg if abs(kk - k) < 1e-9]
        if not found:
            raise SystemExit("ledger rung %s not in RUNGS" % sid)
        if found[0] != int(res):
            raise SystemExit("LEDGER DISAGREES %s ledger=%s connector=%s" % (sid, res, found[0]))
        nchk += 1
    out("ledger cross-check: %d settled.json rungs of the 12-21 events agree with the connector copies (0 disagreements)" % nchk)

    # --- 1. bracket table ----------------------------------------------------------------------------
    out("\n## 1. Per instrument-day: bracket, perp candle close at the instant, basis interval (settle minus perp candle close)")
    out("series kind day      instant  rungs lo        hi        width     perp@inst  (interp +-)  basis interval (lo-P, hi-P]        mid     ref-in-bracket?")
    rows = []
    for (s, kd, (y, m, d), rg, et) in RUNGS:
        lo, hi = bracket(rg)
        hh, mm = SER[s][2]
        P, pm, how = perp_at(s, y, m, d, hh, mm)
        if P is None:
            out("%-6s %s %04d-%02d-%02d  NO CANDLE at instant" % (s, kd, y, m, d))
            continue
        bl = None if lo is None else lo - P
        bh = None if hi is None else hi - P
        w = None if (lo is None or hi is None) else hi - lo
        mid = None if w is None else (lo + hi) / 2 - P
        inside = (lo is not None and hi is not None and lo < P <= hi)
        rows.append(dict(s=s, kd=kd, day=dt.date(y, m, d), lo=lo, hi=hi, w=w, P=P, bl=bl, bh=bh, mid=mid, et=et, rg=rg,
                         inst=ts(y, m, d, hh, mm), inside=inside, how=how, pm=pm))
        out("%-6s %s  %04d-%02d-%02d %02d:%02dZ  %d   %-9s %-9s %-9s %-10.4f %-6s  (%.4f, %.4f]  %s  %s" % (
            s, kd, y, m, d, hh, mm, len(rg), lo, hi, ("%.3f" % w) if w else "-", P, ("+-%.3f" % pm) if how == "interp" else "exact",
            bl if bl is not None else float("nan"), bh if bh is not None else float("nan"),
            ("%+.4f" % mid) if mid is not None else "one-sided", "YES" if inside else "no"))

    # --- 2. per-series distribution --------------------------------------------------------------------
    out("\n## 2. Per series: distribution of the basis interval midpoints and whether ONE constant offset is feasible")
    out("(sd_obs = population sd of the interval midpoints; floor = sqrt(mean(width^2)/12) = the sd a constant would show from interval noise alone;")
    out(" sd_true_est = sqrt(max(0, sd_obs^2 - floor^2)); intersection = the set of constant offsets consistent with EVERY day's interval)")
    out("series  n_days n_2sided  mean_mid  median_mid  sd_obs   floor    sd_true_est  mean_width  intersection_of_intervals           feasible_constant?  raw-perp-in-bracket (days)")
    perser = {}
    for s in SER:
        R = [r for r in rows if r["s"] == s]
        two = [r for r in R if r["mid"] is not None]
        if not two:
            continue
        mids = [r["mid"] for r in two]
        ws = [r["w"] for r in two]
        sd = pstdev(mids) if len(mids) > 1 else float("nan")
        floor = math.sqrt(mean(w * w for w in ws) / 12)
        tr = math.sqrt(max(0.0, sd * sd - floor * floor)) if len(mids) > 1 else float("nan")
        L = max(r["bl"] for r in two)
        H = min(r["bh"] for r in two)
        feas = L < H
        hit = sum(1 for r in two if r["inside"])
        perser[s] = dict(two=two, mids=mids, sd=sd, floor=floor, tr=tr, L=L, H=H)
        out("%-7s %-6d %-9d %+9.4f %+10.4f %-8.4f %-8.4f %-12.4f %-11.4f (%+.4f, %+.4f]%s   %-18s  %d/%d" % (
            s, len(R), len(two), mean(mids), median(mids), sd, floor, tr, mean(ws), L, H, "" if feas else " EMPTY", "yes" if feas else "NO", hit, len(two)))

    out("\nBy day (series: day -> midpoint offset, interval):")
    for s in perser:
        out("  " + s + ": " + "; ".join("%s%s %+.3f (%.3f..%.3f)" % (r["day"].strftime("%m-%d"), r["kd"] if r["kd"] != "D" else "", r["mid"], r["bl"], r["bh"]) for r in perser[s]["two"]))

    # lag-1 autocorrelation of midpoints (daily D events only, in date order)
    out("\nLag-1 autocorrelation of the interval midpoints (daily D events, date order; indicative only):")
    for s in perser:
        xs = [r["mid"] for r in sorted(perser[s]["two"], key=lambda r: r["day"]) if r["kd"] in ("D", "W")]
        if len(xs) >= 5:
            a, b = xs[:-1], xs[1:]
            ma, mb = mean(a), mean(b)
            num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
            den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
            out("  %-7s n=%d  rho1=%+.2f" % (s, len(xs), num / den if den else float("nan")))

    # --- 3. candle close vs ref on the tape ----------------------------------------------------------------
    out("\n## 3. Perp candle close vs the engine's `ref` (so a candle-based basis can be read against `ref`): tape rows [ts,bid,ask,last,ref], last 24 h")
    out("series   n_rows  median(last-ref)  p25      p75      row at 22:00:00Z of 12-21 (or 19:30 for WTI): last, ref, last-ref")
    for s, (tk, cs, (hh, mm)) in SER.items():
        T = TAPE[tk]
        diffs = sorted((r[3] - r[4]) / cs for r in T)
        n = len(diffs)
        t0 = ts(2026, 12, 21, hh, mm)
        best = None
        for r in T:
            if r[0] <= t0 and (best is None or r[0] > best[0]):
                best = r
        q = lambda p: diffs[int(p * (n - 1))]
        bs = ("%s: last %.4f ref %.4f diff %+.4f" % (dt.datetime.fromtimestamp(best[0], UTC).strftime("%H:%M:%S"), best[3] / cs, best[4] / cs, (best[3] - best[4]) / cs)) if best else "none"
        out("%-8s %-7d %+.4f           %+.4f %+.4f  %s" % (s, n, median(diffs), q(0.25), q(0.75), bs))

    # --- 4. trailing-offset correction test ----------------------------------------------------------------
    out("\n## 4. Would a trailing offset have improved the rung fairs?  (digital P(settle > K), lognormal, zero drift, vol = trailing 14-day hourly-candle realised vol)")
    out("Forecast made H hours before the instant from the perp candle price then. Raw: S = P.  Corrected: S = P + offset, offset = settle-minus-perp interval MIDPOINT of earlier days.")
    out("Variants: trail1 = previous available two-sided day; trail3 = median of the previous up to 3 available days (>=2 needed); LODO = median of ALL OTHER days (non-causal, leave-one-day-out); oracle = the same day's midpoint (in-sample bound).")
    out("Scored on the rungs that were read (3-5 per day, chosen around the settle: they are the informative ones, selected by looking at where the outcome flipped, so absolute losses are overstated for every variant alike).")
    HORIZONS = (1, 3, 6)
    for H in HORIZONS:
        out("\n### horizon H = %d h" % H)
        out("series  variant  n_days n_rungs  Brier      logloss    vs raw: days better/worse   mean paired dBrier (corr - raw)  [min, max]")
        for s in perser:
            days = sorted(perser[s]["two"], key=lambda r: r["day"])
            res = {v: [] for v in ("raw", "trail1", "trail3", "LODO", "oracle")}
            for i, r in enumerate(days):
                prev = days[:i]
                hh, mm = SER[s][2]
                inst = r["inst"]
                ft = inst - H * 3600
                # perp price at forecast time (candle close at the hour; WTI half hour -> interpolate)
                tk, cs, _ = SER[s]
                if mm == 0:
                    c = CM[s].get(ft)
                    S0 = c[4] / cs if c else None
                else:
                    a = CM[s].get(ft - 1800)
                    b = CM[s].get(ft + 1800)
                    S0 = (a[4] + b[4]) / 2 / cs if a and b else None
                sig, nret = hourly_vol(s, ft)
                if S0 is None or sig is None:
                    continue
                offs = {"raw": 0.0, "oracle": r["mid"]}
                if len(prev) >= 1:
                    offs["trail1"] = prev[-1]["mid"]
                if len(prev) >= 2:
                    offs["trail3"] = median([p["mid"] for p in prev[-3:]])
                others = [d2["mid"] for d2 in days if d2 is not r]
                if len(others) >= 2:
                    offs["LODO"] = median(others)
                for v, off in offs.items():
                    Sx = S0 + off
                    if Sx <= 0:
                        continue
                    br = ll = 0.0
                    for K, y in r["rg"]:
                        p = min(max(p_yes(Sx, K, sig, H), 0.005), 0.995)
                        br += (p - y) ** 2
                        ll += -(y * math.log(p) + (1 - y) * math.log(1 - p))
                    n = len(r["rg"])
                    res[v].append((r["day"], br / n, ll / n, n))
            base = {d: b for (d, b, l, n) in res["raw"]}
            for v in ("raw", "trail1", "trail3", "LODO", "oracle"):
                if not res[v]:
                    continue
                nr = sum(n for (_, _, _, n) in res[v])
                brier = sum(b * n for (_, b, _, n) in res[v]) / nr
                ll = sum(l * n for (_, _, l, n) in res[v]) / nr
                dd = [(b - base[d]) for (d, b, l, n) in res[v] if d in base]
                better = sum(1 for x in dd if x < -1e-9)
                worse = sum(1 for x in dd if x > 1e-9)
                tail = "" if v == "raw" else "   %d/%d   %+.4f   [%+.4f, %+.4f]" % (better, worse, mean(dd), min(dd), max(dd))
                out("%-7s %-8s %-6d %-7d %.4f     %.4f%s" % (s, v, len(res[v]), nr, brier, ll, tail))

    # --- 5. level error in cents -----------------------------------------------------------------------------
    out("\n## 5. Level error against the bracket midpoint, in dollars and in cents of fair at the rung struck at the settle level")
    out("error = (P + offset) - bracket midpoint (the midpoint itself is uncertain by +-width/2: RMS floor = sqrt(mean(w^2)/12)).")
    out("centre-rung cents = 100 x (Phi(|error| / sd) - 0.5), sd = S x sigma x sqrt(H/8760), sigma = trailing 14-day hourly realised vol, H = 3 h (median over the days scored)")
    out("series  n(trail3)  RMS raw    RMS trail3  RMS floor  median sd(3h)   centre cents raw  centre cents trail3   | mean|err| raw  trail3  days |err| smaller with trail3")
    for s in perser:
        days = sorted(perser[s]["two"], key=lambda r: r["day"])
        er, et, fl, cr, ct = [], [], [], [], []
        for i, r in enumerate(days):
            prev = days[:i]
            if len(prev) < 2:
                continue
            off = median([p["mid"] for p in prev[-3:]])
            e0 = -r["mid"]
            e1 = off - r["mid"]
            er.append(e0); et.append(e1); fl.append(r["w"] ** 2 / 12)
            sig, _ = hourly_vol(s, r["inst"] - 3 * 3600)
            if sig:
                sdv = r["P"] * sig * math.sqrt(3 / 8760.0)
                cr.append(100 * (Phi(abs(e0) / sdv) - 0.5)); ct.append(100 * (Phi(abs(e1) / sdv) - 0.5))
                SD.setdefault(s, []).append(sdv)
        if not er:
            continue
        rr = math.sqrt(mean(x * x for x in er)); rt = math.sqrt(mean(x * x for x in et)); rf = math.sqrt(mean(fl))
        better = sum(1 for x, y in zip(er, et) if abs(y) < abs(x) - 1e-12)
        out("%-7s %-10d %-10.4f %-11.4f %-10.4f %-15.4f %-17.1f %-21.1f | %.4f  %.4f  %d/%d" % (
            s, len(er), rr, rt, rf, median(SD[s]), median(cr), median(ct), mean(abs(x) for x in er), mean(abs(x) for x in et), better, len(er)))

    # --- 6. Brent 12-21 (and others) ref-based interval ---------------------------------------------------------
    out("\n## 6. 2026-12-21 against the engine tape `ref` (the quantity the bots use) at the instant")
    out("series  bracket                 tape ref@instant   settle-minus-ref interval         (candle-based interval, for comparison)")
    for r in rows:
        if r["day"] != dt.date(2026, 12, 21) or r["mid"] is None:
            continue
        tk, cs, (hh, mm) = SER[r["s"]]
        t0 = ts(2026, 12, 21, hh, mm)
        best = None
        for q in TAPE[tk]:
            if q[0] <= t0 and (best is None or q[0] > best[0]):
                best = q
        ref = best[4] / cs
        out("%-7s (%s, %s]  %-10.4f (row %s)  (%+.4f, %+.4f]   (%+.4f, %+.4f]" % (
            r["s"], r["lo"], r["hi"], ref, dt.datetime.fromtimestamp(best[0], UTC).strftime("%H:%M:%S"), r["lo"] - ref, r["hi"] - ref, r["bl"], r["bh"]))

    # --- 7. accumulation calendar -------------------------------------------------------------------------------------
    out("\n## 7. Accumulation calendar: business days with a Kalshi daily ladder, counted from 2026-12-22 (assumption: no event on Dec 25 or Jan 1; Friday events exist as daily (WTI, gold weekly-Friday etc.))")
    d0 = dt.date(2026, 12, 22)
    hol = {dt.date(2026, 12, 25), dt.date(2027, 1, 1)}
    n = 0
    d = d0
    got = []
    while n < 12:
        if d.weekday() < 5 and d not in hol:
            n += 1
            got.append((n, d))
        d += dt.timedelta(1)
    out("  new settled days after today's backfill (n, date): " + ", ".join("%d=%s" % (a, b) for a, b in got))
    out("  existing two-sided days per series in this table: " + ", ".join("%s=%d" % (s, len(perser[s]["two"])) for s in perser))


if __name__ == "__main__":
    main()
