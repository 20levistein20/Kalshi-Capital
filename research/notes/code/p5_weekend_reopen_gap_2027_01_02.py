#!/usr/bin/env python3
"""P5 weekend/holiday reopen gap study (quant P5, 2027-01-02). Pre-registered in
research/notes/p5-weekend-reopen-gap-2027-01-02.md (written before this script). Reads data only through
engine.panel.perp_candles / perp_candle_coverage / perp_prints. Output: research/notes/p5-weekend-reopen-gap-2027-01-02.out.txt
"""
import datetime as dt
import math
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
OUT = ROOT / "research" / "notes" / "p5-weekend-reopen-gap-2027-01-02.out.txt"
CUT = 1798855200            # 2027-01-02 02:00Z, last candle held when the note was pre-registered
H = 3600
UTC = dt.timezone.utc
ET = ZoneInfo("America/New_York")
TICKERS = ["KXSILVERPERP", "KXGOLDPERP", "KXWTIFUTURE", "KXCOPPERPERP", "KXBRENTFUTURE", "KXHHGASFUTURE",
           "KXDIESELFUTURE", "KXRBOBFUTURE", "KXPLATINUMPERP", "KXPALLADIUMPERP", "KXALUMINUMPERP"]
TRADES_THROUGH = ["KXGOLDPERP", "KXSILVERPERP"]      # a candle every hour inside the shut
SEED = 20270102
NBOOT = 10000
TS, O, HI, LO, C, V = 0, 1, 2, 3, 4, 5

lines = []


def out(s=""):
    lines.append(s)
    print(s)


def f(ts):
    return dt.datetime.fromtimestamp(ts, UTC).strftime("%a %m-%d %H:%MZ")


def pct(x, d=3):
    return "%+.*f%%" % (d, 100.0 * x)


def apct(x, d=3):
    return "%.*f%%" % (d, 100.0 * x)


# ---------------------------------------------------------------- data
raw = panel.perp_candles(DATA)
cov = panel.perp_candle_coverage(DATA)
candles = {}
for t in TICKERS + ["KXTTFFUTURE"]:
    rows = [r for r in raw.get(t, []) if r[TS] <= CUT]
    candles[t] = rows
by_ts = {t: {int(r[TS]): r for r in candles[t]} for t in candles}

out("P5 WEEKEND/HOLIDAY REOPEN GAP STUDY (script p5_weekend_reopen_gap_2027_01_02.py)")
out("data: engine.panel.perp_candles (spike-cleaned hourly), ts = period END, cut at ts <= %d (%s)" % (CUT, f(CUT)))
out("")
out("COVERAGE (candles held up to the cut)")
for t in TICKERS:
    rows = candles[t]
    out("  %-16s n=%5d first %s last %s  (archive deep: %s)" % (t, len(rows), f(rows[0][TS]), f(rows[-1][TS]), cov[t]["deep"]))
out("  KXTTFFUTURE is in the archive but not in the PM's list: not scored.")
out("  The candle is the PERP's own OHLCV (price in perp units, volume in contracts). It holds no index / reference_price, no ref_ts, no bid/ask.")


# ---------------------------------------------------------------- shuts, type 1 (missing hours)
def gaps(rows, min_missing=3):
    res = []
    for a, b in zip(rows, rows[1:]):
        miss = int(round((b[TS] - a[TS]) / H)) - 1
        if miss >= min_missing:
            res.append({"S": int(a[TS]), "first": int(b[TS]), "R": int(b[TS]) - H, "miss": miss,
                        "p0": a[C], "open1": b[O], "close1": b[C]})
    return res


def open_shut(rows):
    """last candle more than 3 hours before the cut: a shut with no reopen candle yet"""
    last = int(rows[-1][TS])
    miss = int(round((CUT - last) / H))
    return {"S": last, "miss": miss, "p0": rows[-1][C]} if miss >= 3 else None


def wtype(S, R):
    s = dt.datetime.fromtimestamp(S, UTC).weekday()
    r = dt.datetime.fromtimestamp(R, UTC).weekday()
    return "weekly" if (s == 4 and r == 6) else "holiday"


windows = {}       # ticker -> list of completed shuts (dict with S, R, first, p0, open1, close1, type)
open_shuts = {}
for t in TICKERS:
    if t in TRADES_THROUGH:
        continue
    ws = gaps(candles[t])
    for w in ws:
        w["type"] = wtype(w["S"], w["R"])
    windows[t] = ws
    open_shuts[t] = open_shut(candles[t])

# ---------------------------------------------------------------- shuts, type 3 (gold, silver: copper's windows, ET rule before copper)
cu = windows["KXCOPPERPERP"]
cu_first = int(candles["KXCOPPERPERP"][0][TS])


def et_weekend(fri_date):
    s = dt.datetime(fri_date.year, fri_date.month, fri_date.day, 17, 0, tzinfo=ET).astimezone(UTC)
    sun = fri_date + dt.timedelta(days=2)
    r = dt.datetime(sun.year, sun.month, sun.day, 18, 0, tzinfo=ET).astimezone(UTC)
    return int(s.timestamp()), int(r.timestamp())


com_windows = []           # (S, R, source)
d0 = dt.datetime.fromtimestamp(candles["KXGOLDPERP"][0][TS], UTC).date()
d = d0
while d.weekday() != 4:
    d += dt.timedelta(days=1)
while True:
    S, R = et_weekend(d)
    if S >= cu_first:
        break
    com_windows.append((S, R, "ET-rule"))
    d += dt.timedelta(days=7)
for w in cu:
    com_windows.append((w["S"], w["R"], "copper-gap"))
com_open = open_shuts["KXCOPPERPERP"]

out("")
out("SHUT WINDOWS USED FOR GOLD AND SILVER (copper's missing-hour windows from %s; before that Fri 17:00 ET to Sun 18:00 ET)" % f(cu_first))
for S, R, src in com_windows:
    out("  S %s  R %s  length %3d h  %-8s  [%s]" % (f(S), f(R), (R - S) // H, wtype(S, R), src))
if com_open:
    out("  OPEN SHUT (no reopen candle yet, excluded from every statistic): S %s, %d h to the cut  [copper-gap]" % (f(com_open["S"]), com_open["miss"]))
out("  Diagnostic: ET weekly rule against copper's window, weekends where both exist (hours difference in S and in R)")
d = d0
while d.weekday() != 4:
    d += dt.timedelta(days=1)
while d <= dt.date(2026, 12, 25):
    S, R = et_weekend(d)
    match = [w for w in cu if abs(w["S"] - S) <= 8 * H and abs(w["R"] - R) <= 8 * H]
    if match:
        m = match[0]
        out("    Fri %s  ET rule S %s R %s | copper S %s R %s | dS %+d h dR %+d h" % (d, f(S), f(R), f(m["S"]), f(m["R"]), (m["S"] - S) // H, (m["R"] - R) // H))
    d += dt.timedelta(days=7)

for t in TRADES_THROUGH:
    ws = []
    for S, R, src in com_windows:
        a, b = by_ts[t].get(S), by_ts[t].get(R + H)
        if a is None or b is None:
            out("  WARNING %s: window S %s has no candle at S or at R+1h: skipped" % (t, f(S)))
            continue
        ws.append({"S": S, "R": R, "first": R + H, "miss": 0, "p0": a[C], "open1": b[O], "close1": b[C],
                   "type": wtype(S, R), "src": src})
    windows[t] = ws
    open_shuts[t] = ({"S": com_open["S"], "miss": 0, "p0": by_ts[t][com_open["S"]][C]} if com_open and com_open["S"] in by_ts[t] else None)

# ---------------------------------------------------------------- verification on the two known shuts
out("")
out("VERIFICATION ON THE TWO KNOWN SHUTS")
DAY = dt.datetime(2026, 12, 25, tzinfo=UTC).timestamp()
out("  (1) Fri 2026-12-25 (UTC day, candles with ts in (12-25 00:00, 12-26 00:00]): candles present, with volume>0; the window that covers the day")
for t in TICKERS:
    cs = [r for r in candles[t] if DAY < r[TS] <= DAY + 24 * H]
    npos = sum(1 for r in cs if r[V] > 0)
    cov_w = [w for w in windows[t] if w["S"] < DAY + 24 * H and w["R"] >= DAY]
    ws = "; ".join("window S %s R %s (%d h)" % (f(w["S"]), f(w["R"]), (w["R"] - w["S"]) // H) for w in cov_w) or "no window"
    out("    %-16s candles on 12-25: %2d (volume>0: %2d)  %s" % (t, len(cs), npos, ws))
out("  (2) 2027-01-01/01-02 holiday weekend (candles after Thu 12-31 22:00Z up to the cut; the reopen is Sun 01-03 23:00Z, not yet)")
S_NY = int(dt.datetime(2026, 12, 31, 22, tzinfo=UTC).timestamp())
for t in TICKERS:
    cs = [r for r in candles[t] if r[TS] > S_NY]
    npos = sum(1 for r in cs if r[V] > 0)
    nzero = sum(1 for r in cs if r[V] == 0)
    os_ = open_shuts.get(t)
    last = f(candles[t][-1][TS])
    out("    %-16s last candle %s; candles after 12-31 22:00Z: %3d (volume>0: %3d, zero-volume: %d); open shut by missing hours: %s"
        % (t, last, len(cs), npos, nzero, ("yes, %d h to the cut" % os_["miss"]) if (os_ and t not in TRADES_THROUGH) else ("n/a (trades through)" if t in TRADES_THROUGH else "no")))


def med(x):
    x = sorted(x)
    n = len(x)
    return 0.0 if n == 0 else (x[n // 2] if n % 2 else 0.5 * (x[n // 2 - 1] + x[n // 2]))


out("  (3) volume regime, median hourly volume inside the shut against the 24 candles before it (ratio), metals that trade through, windows of each kind")
for t in ["KXGOLDPERP", "KXSILVERPERP", "KXPLATINUMPERP", "KXPALLADIUMPERP"]:
    ratios = []
    for w in windows[t]:
        inside = [r[V] for r in candles[t] if w["S"] < r[TS] <= w["R"]]
        before = [r[V] for r in candles[t] if w["S"] - 24 * H < r[TS] <= w["S"]]
        if inside and before and med(before) > 0:
            ratios.append((w["S"], med(inside) / med(before), len(inside), sum(1 for v in inside if v > 0)))
    if ratios:
        rs = [x[1] for x in ratios]
        out("    %-16s shuts with candles inside: %2d; ratio median %.3f (min %.3f, max %.3f); share of inside candles with volume>0: %.3f"
            % (t, len(ratios), med(rs), min(rs), max(rs), sum(x[3] for x in ratios) / max(1, sum(x[2] for x in ratios))))
    else:
        out("    %-16s no candles inside any detected shut (perp does not trade in the shut)" % t)
for t in ["KXGOLDPERP", "KXSILVERPERP"]:
    for w in windows[t]:
        if w["S"] == int(dt.datetime(2026, 12, 24, 19, tzinfo=UTC).timestamp()):
            inside = [r for r in candles[t] if w["S"] < r[TS] <= w["R"]]
            before = [r[V] for r in candles[t] if w["S"] - 24 * H < r[TS] <= w["S"]]
            out("    %-16s Christmas shut S %s R %s: %d candles inside, %d with volume>0, median inside %.0f vs 24 h before %.0f" %
                (t, f(w["S"]), f(w["R"]), len(inside), sum(1 for r in inside if r[V] > 0), med([r[V] for r in inside]), med(before)))
    if open_shuts[t]:
        S = open_shuts[t]["S"]
        inside = [r[V] for r in candles[t] if S < r[TS] <= CUT]
        before = [r[V] for r in candles[t] if S - 24 * H < r[TS] <= S]
        out("    %-16s open shut from %s: %d candles inside, median volume %.0f vs 24 h before %.0f (ratio %.3f)" %
            (t, f(S), len(inside), med(inside), med(before), med(inside) / med(before)))

# ---------------------------------------------------------------- flat / zero-volume scan outside the windows
out("")
out("TYPE-2 SCAN: runs of >=3 consecutive candles with volume 0 or open=high=low=close, outside the detected windows (listed, not counted as shuts)")
for t in TICKERS:
    ex = [(w["S"], w["R"] + H) for w in windows[t]]
    ok = [r for r in candles[t] if not any(a < r[TS] <= b for a, b in ex)]
    runs, cur = [], []
    for r in ok:
        flat = r[V] == 0 or (r[O] == r[HI] == r[LO] == r[C])
        if flat and (not cur or r[TS] - cur[-1][TS] == H):
            cur.append(r)
        else:
            if len(cur) >= 3:
                runs.append(cur)
            cur = [r] if flat else []
    if len(cur) >= 3:
        runs.append(cur)
    out("  %-16s flat/zero-volume runs of >=3: %d%s" % (t, len(runs), "" if not runs else "  e.g. " + "; ".join("%s x%d" % (f(x[0][TS]), len(x)) for x in runs[:5])))

# ---------------------------------------------------------------- Part A
out("")
out("=" * 110)
out("PART A: reopen gap. G = ln(open of first candle at the reopen / close of last candle before the shut); G1h = ln(close of that candle / p0)")
out("=" * 110)
stat = {}
for t in TICKERS:
    ws = windows[t]
    out("")
    out("%s: %d completed shuts" % (t, len(ws)))
    out("  %-15s %-15s %5s %-8s %10s %10s %10s %9s %9s %s" % ("shut start S", "reopen R", "len h", "type", "p0", "open1", "close1", "G", "G1h", "open==p0"))
    for w in ws:
        g = math.log(w["open1"] / w["p0"])
        g1 = math.log(w["close1"] / w["p0"])
        w["G"], w["G1h"] = g, g1
        w["seeded"] = abs(w["open1"] - w["p0"]) < 1e-12
        out("  %-15s %-15s %5d %-8s %10.4f %10.4f %10.4f %9s %9s %s" % (f(w["S"]), f(w["R"]), (w["R"] - w["S"]) // H, w["type"], w["p0"],
                                                                  w["open1"], w["close1"], pct(g), pct(g1), "yes" if w["seeded"] else "no"))
    if ws:
        G = np.array([w["G"] for w in ws])
        G1 = np.array([w["G1h"] for w in ws])
        stat[t] = {"n": len(ws), "nw": sum(1 for w in ws if w["type"] == "weekly"), "nh": sum(1 for w in ws if w["type"] == "holiday"),
                   "mean": G.mean(), "sd": G.std(ddof=1) if len(G) > 1 else float("nan"), "medabs": float(np.median(np.abs(G))),
                   "meanabs": float(np.mean(np.abs(G))), "p90abs": float(np.percentile(np.abs(G), 90)), "maxabs": float(np.max(np.abs(G))),
                   "seeded": sum(1 for w in ws if w["seeded"]),
                   "mean1": G1.mean(), "sd1": G1.std(ddof=1) if len(G1) > 1 else float("nan"), "medabs1": float(np.median(np.abs(G1))),
                   "G": G, "G1": G1}
out("")
out("PART A SUMMARY (log-return across the shut, percent; sd = sample sd n-1)")
out("  %-16s %3s %3s %3s | %9s %8s %9s %9s %9s %9s | %7s | %9s %8s %9s" % ("perp", "n", "wk", "hol", "mean G", "sd G", "med|G|", "mean|G|", "p90|G|", "max|G|", "open=p0", "mean G1h", "sd G1h", "med|G1h|"))
for t in TICKERS:
    s = stat.get(t)
    if not s:
        out("  %-16s  0 reopens" % t)
        continue
    out("  %-16s %3d %3d %3d | %9s %8s %9s %9s %9s %9s | %3d/%3d | %9s %8s %9s" % (
        t, s["n"], s["nw"], s["nh"], pct(s["mean"]), apct(s["sd"]), apct(s["medabs"]), apct(s["meanabs"]), apct(s["p90abs"]), apct(s["maxabs"]),
        s["seeded"], s["n"], pct(s["mean1"]), apct(s["sd1"]), apct(s["medabs1"])))
for t in TICKERS:
    if open_shuts.get(t) and t not in TRADES_THROUGH:
        out("  open shut (no reopen yet, not counted): %-16s since %s p0 %.4f, last candle %s close %.4f" % (t, f(open_shuts[t]["S"]), open_shuts[t]["p0"], f(candles[t][-1][TS]), candles[t][-1][C]))
sv = stat["KXSILVERPERP"]
out("")
out("HEADLINE A (KXSILVERPERP, the perp-minus-frozen-index gap at the index restart; index proxied by the last pre-shut perp close): n = %d reopens (%d weekly, %d holiday); mean G %s; sd %s; median |G| %s"
    % (sv["n"], sv["nw"], sv["nh"], pct(sv["mean"]), apct(sv["sd"]), apct(sv["medabs"])))
out("  n of reopens per perp: " + ", ".join("%s %d" % (t.replace("KX", ""), stat[t]["n"]) for t in TICKERS if t in stat))
out("  NOTE: gold and silver trade through the shut, so their G is a weekend DRIFT of the perp against the frozen index; the other nine perps have no candle in the shut, so their G is the price step at the reopen as the candle shows it.")

# ---------------------------------------------------------------- Part B
out("")
out("=" * 110)
out("PART B: does the perp at T hours into the shut predict the reopen? (gold and silver only: the perps that trade in the shut)")
out("  x_T = ln(close of candle at S+T h / p0), M = ln(close of first candle at the reopen / p0), G = ln(open of that candle / p0). Unit of observation = the shut.")
out("=" * 110)
shuts = {}     # S -> dict
for t in TRADES_THROUGH:
    for w in windows[t]:
        d_ = shuts.setdefault(w["S"], {"S": w["S"], "R": w["R"], "type": w["type"], "m": {}})
        rec = {"M": w["G1h"], "G": w["G"]}
        for T in (12, 24, 36):
            if T * H < (w["R"] - w["S"]):
                r = by_ts[t].get(w["S"] + T * H)
                rec["x%d" % T] = math.log(r[C] / w["p0"]) if r else None
            else:
                rec["x%d" % T] = None
        d_["m"][t] = rec
slist = [shuts[k] for k in sorted(shuts)]
out("  shuts with a completed reopen for gold and/or silver: %d (S, length h, type, metals present)" % len(slist))
rng = np.random.default_rng(SEED)


def unit_vals(sh, unit, key):
    if unit == "mean":
        v = [sh["m"][t][key] for t in TRADES_THROUGH if t in sh["m"] and sh["m"][t][key] is not None]
        return float(np.mean(v)) if v else None
    t = {"gold": "KXGOLDPERP", "silver": "KXSILVERPERP"}[unit]
    return sh["m"][t][key] if t in sh["m"] else None


def boot(x, y, stat_fn, rng):
    n = len(x)
    res = np.empty(NBOOT)
    idx = rng.integers(0, n, size=(NBOOT, n))
    for i in range(NBOOT):
        res[i] = stat_fn(x[idx[i]], y[idx[i]])
    res = res[~np.isnan(res)]
    return np.percentile(res, 2.5), np.percentile(res, 97.5)


def v_fn(x, y):
    d_ = np.sum(y * y)
    return np.sum(x * y) / d_ if d_ > 0 else np.nan


def b_fn(x, y):
    d_ = np.sum(x * x)
    return np.sum(x * y) / d_ if d_ > 0 else np.nan


def agree_fn(x, y):
    return np.mean((np.sign(x) == np.sign(y)) & (np.sign(x) != 0))


rows = []
out("")
out("  %-3s %-7s %-6s %3s | %-13s %-22s | %-22s %-22s | %s" % ("T", "target", "unit", "n", "sign agree", "agree boot 95% CI", "v = captured fraction", "b = predictive slope", "random-walk benchmark (agree, v)"))
headline = None
for T in (12, 24, 36):
    for target in ("M", "G"):
        for unit in ("mean", "gold", "silver"):
            xs, ys, Ls = [], [], []
            for sh in slist:
                x = unit_vals(sh, unit, "x%d" % T)
                y = unit_vals(sh, unit, target)
                if x is None or y is None:
                    continue
                xs.append(x)
                ys.append(y)
                Ls.append((sh["R"] + H - sh["S"]) / H)
            x = np.array(xs)
            y = np.array(ys)
            n = len(x)
            if n < 3:
                out("  %-3d %-7s %-6s %3d | too few" % (T, target, unit, n))
                continue
            ag = agree_fn(x, y)
            k = int(round(ag * n))
            v = v_fn(x, y)
            b = b_fn(x, y)
            alo, ahi = boot(x, y, agree_fn, rng)
            vlo, vhi = boot(x, y, v_fn, rng)
            blo, bhi = boot(x, y, b_fn, rng)
            L = np.array(Ls)
            bag = float(np.mean(1 - np.arccos(np.sqrt(np.minimum(1.0, T / L))) / math.pi))
            bv = float(np.mean(T / L))
            tag = "   <== HEADLINE" if (T == 24 and target == "M" and unit == "mean") else ""
            out("  %-3d %-7s %-6s %3d | %2d/%-2d=%.3f   [%.3f, %.3f]        | %+.3f [%+.3f, %+.3f]   | %+.3f [%+.3f, %+.3f]   | %.3f, %.3f%s"
                % (T, target, unit, n, k, n, ag, alo, ahi, v, vlo, vhi, b, blo, bhi, bag, bv, tag))
            if tag:
                headline = {"n": n, "k": k, "ag": ag, "v": v, "vlo": vlo, "vhi": vhi, "b": b, "blo": blo, "bhi": bhi, "bag": bag, "bv": bv}
out("")
out("  Per-shut values for the headline series (percent; mean of gold and silver; x = perp at S+T h against p0; M = perp 1 h after the reopen against p0; G = perp at the reopen against p0)")
out("  %-15s %5s %-8s %9s %9s %9s %9s %9s | gold M   silver M" % ("S", "len h", "type", "x12", "x24", "x36", "M", "G"))
for sh in slist:
    def fx(key):
        v = unit_vals(sh, "mean", key)
        return "   n/a   " if v is None else "%9s" % pct(v, 2)
    gm = sh["m"].get("KXGOLDPERP", {}).get("M")
    sm = sh["m"].get("KXSILVERPERP", {}).get("M")
    out("  %-15s %5d %-8s %s %s %s %s %s | %s %s" % (f(sh["S"]), (sh["R"] - sh["S"]) // H, sh["type"], fx("x12"), fx("x24"), fx("x36"), fx("M"), fx("G"),
                                                  "n/a" if gm is None else pct(gm, 2), "n/a" if sm is None else pct(sm, 2)))
out("")
h = headline
cond_n = h["n"] >= 10
cond_ag = h["ag"] >= 0.70
cond_ci = (h["vlo"] > 0) or (h["vhi"] < 0)
out("HEADLINE B: T = 24 h, target M (perp 1 h after the reopen), gold+silver shut-mean: n = %d independent shuts; sign agreement %d/%d = %.3f; captured fraction v = %+.3f, bootstrap 95%% CI [%+.3f, %+.3f] (clustered by shut, %d resamples)."
    % (h["n"], h["k"], h["n"], h["ag"], h["v"], h["vlo"], h["vhi"], NBOOT))
out("  predictive slope b = %+.3f, CI [%+.3f, %+.3f]; random-walk benchmark for these shuts: agreement %.3f, v %.3f." % (h["b"], h["blo"], h["bhi"], h["bag"], h["bv"]))
out("RULE (PM): no lead unless perp-at-24h sign agreement >= 70% of >= 10 independent shuts AND the CI of the captured fraction excludes 0.")
out("  n >= 10: %s (n=%d); agreement >= 0.70: %s (%.3f); CI of v excludes 0: %s" % (cond_n, h["n"], cond_ag, h["ag"], cond_ci))
verdict = "RULE MET (LEAD CANDIDATE; a random-walk perp would also pass it, see benchmark)" if (cond_n and cond_ag and cond_ci) else "NOT TOLD APART"
out("  VERDICT: %s" % verdict)
out("  Reading against the pre-registered 'what would change the desk's mind': b CI includes 1: %s; b CI includes 0: %s; agreement at/above benchmark %.3f: %s"
    % (h["blo"] <= 1.0 <= h["bhi"], h["blo"] <= 0.0 <= h["bhi"], h["bag"], h["ag"] >= h["bag"]))

out("")
out("  Current open shut (from %s), descriptive only, NOT in any statistic: perp against p0 at the latest candles" % (f(com_open["S"]) if com_open else "n/a"))
if com_open:
    for t in TRADES_THROUGH:
        p0 = by_ts[t][com_open["S"]][C]
        cells = []
        for T in (12, 24):
            r = by_ts[t].get(com_open["S"] + T * H)
            cells.append("T=%d h %s" % (T, pct(math.log(r[C] / p0), 3) if r else "n/a"))
        last = candles[t][-1]
        cells.append("last candle %s (T=%d h) %s" % (f(last[TS]), (last[TS] - com_open["S"]) // H, pct(math.log(last[C] / p0), 3)))
        out("    %-13s p0 %.4f  %s" % (t, p0, "; ".join(cells)))

out("")
out("  Prints cross-check (perp tape starts about 12-27 09:13Z: covers the Sun 12-27 23:00Z reopen only, none of the starts). Not in any statistic.")
try:
    R = int(dt.datetime(2026, 12, 27, 23, tzinfo=UTC).timestamp())
    for t in TRADES_THROUGH:
        pr = panel.perp_prints(DATA, R - 3 * H, R + 2 * H, [t])
        pre = [p for p in pr if p["ts"] < R]
        post = [p for p in pr if p["ts"] >= R]
        cd = by_ts[t].get(R + H)
        pc = by_ts[t].get(R)
        out("    %-13s prints in [R-3h, R+2h): %d; last print before R %.4f at %s; first print at/after R %.4f at %s; ln(first/last) %s; candle open(R) %.4f, prev close %.4f"
            % (t, len(pr), pre[-1]["px"] if pre else float("nan"), f(pre[-1]["ts"]) if pre else "n/a", post[0]["px"] if post else float("nan"),
               f(post[0]["ts"]) if post else "n/a", pct(math.log(post[0]["px"] / pre[-1]["px"]), 3) if (pre and post) else "n/a",
               cd[O] if cd else float("nan"), pc[C] if pc else float("nan")))
except Exception as e:      # descriptive only
    out("    prints cross-check failed: %r" % (e,))

# ---------------------------------------------------------------- Part C
out("")
out("=" * 110)
out("PART C: silver 40V45 race, cents of fair per 1% of spot")
out("=" * 110)
L_, U_ = 40.0, 45.0
S_I, S_P = 42.27, 41.90
NOW = dt.datetime(2027, 1, 2, 14, 50, tzinfo=UTC).timestamp()
CLOSE = dt.datetime(2027, 12, 30, 23, 59, tzinfo=UTC).timestamp()
YEAR_S = 365.0 * 86400.0
T_Y = (CLOSE - NOW) / YEAR_S
sc = candles["KXSILVERPERP"]
last_ts = int(sc[-1][TS])
win = [r for r in sc if last_ts - 30 * 86400 < r[TS] <= last_ts]
rets = [math.log(b[C] / a[C]) for a, b in zip(win, win[1:]) if b[TS] - a[TS] == H]
vol30 = float(np.std(rets, ddof=1) * math.sqrt(8760.0))
out("  inputs: barriers %.0f / %.0f; frozen index %.2f; perp mid %.2f (desk note 14:50Z); now %s; close 2027-12-30 23:59Z; T = %.4f y (365 d)" % (L_, U_, S_I, S_P, f(NOW), T_Y))
out("  desk-note quote (input only): YES bid 0.48 / ask 0.57 (spread 9c), last 0.52")
out("  realised vol: sample sd of %d hourly close-to-close log returns of KXSILVERPERP, candles ts in (%s - 30 d, %s], x sqrt(8760) = %.4f annualised"
    % (len(rets), f(last_ts), f(last_ts), vol30))


def exit_up(x, w, tau):
    if tau <= 0:
        return 0.0
    tot = x / w
    for n in range(1, 400):
        term = ((-1) ** n / n) * math.sin(n * math.pi * x / w) * math.exp(-0.5 * n * n * math.pi ** 2 * tau / (w * w))
        tot += 2.0 / math.pi * term
        if abs(term) < 1e-7 and n > 3:
            break
    return min(1.0, max(0.0, tot))


def c1(S, vol, T=T_Y):
    """P($40 hit before $45 and before the close), driftless log walk (the bot's race, YES = lower barrier first)"""
    w = math.log(U_ / L_)
    x = math.log(S / L_)
    return exit_up(w - x, w, vol * vol * T)


def c2(S, vol, T=T_Y):
    """P(leave the band (40, 45) before the close) = touch either barrier"""
    w = math.log(U_ / L_)
    x = math.log(S / L_)
    tau = vol * vol * T
    return exit_up(x, w, tau) + exit_up(w - x, w, tau)


def c3(S, vol=None, T=None):
    return math.log(U_ / S) / math.log(U_ / L_)


try:
    from strategies.p5_path.p5_touch_race import TouchRace
    w = math.log(U_ / L_)
    chk = max(abs(TouchRace.exit_up(math.log(S / L_), w, vol30 ** 2 * T_Y) - exit_up(math.log(S / L_), w, vol30 ** 2 * T_Y)) for S in (41.0, 41.9, 42.27, 43.0))
    out("  check: my exit_up against strategies.p5_path.p5_touch_race.TouchRace.exit_up: max abs difference %.2e" % chk)
except Exception as e:
    out("  check against the bot's exit_up not run: %r" % (e,))


def per1(fn, S, vol):
    return 100.0 * (fn(S * math.exp(0.005), vol) - fn(S * math.exp(-0.005), vol))   # cents of fair per +1% of spot


fee = lambda p: 100.0 * 0.07 * p * (1 - p)
out("")
out("  %-34s %10s %10s %14s %14s" % ("fair (YES = $40 first, cents)", "at %.2f" % S_I, "at %.2f" % S_P, "cents/+1%@idx", "cents/+1%@perp"))
for name, fn in (("C1 race, 30d vol", c1), ("C2 touch either barrier, 30d vol", c2), ("C3 F = ln(U/S)/ln(U/L)", c3)):
    out("  %-34s %10.2f %10.2f %14.3f %14.3f" % (name, 100 * fn(S_I, vol30), 100 * fn(S_P, vol30), per1(fn, S_I, vol30), per1(fn, S_P, vol30)))
for mult in (0.5, 2.0):
    v_ = vol30 * mult
    out("  %-34s %10.2f %10.2f %14.3f %14.3f" % ("C1 race, vol x%.1f (%.3f)" % (mult, v_), 100 * c1(S_I, v_), 100 * c1(S_P, v_), per1(c1, S_I, v_), per1(c1, S_P, v_)))
    out("  %-34s %10.2f %10.2f %14.3f %14.3f" % ("C2 either, vol x%.1f" % mult, 100 * c2(S_I, v_), 100 * c2(S_P, v_), per1(c2, S_I, v_), per1(c2, S_P, v_)))
out("  C1 compared with the desk note: fair at the frozen index %.3f, at the perp %.3f (desk note 0.531 and 0.606); C1 - C3 at %.2f: %.5f (the deadline term)" % (c1(S_I, vol30), c1(S_P, vol30), S_I, c1(S_I, vol30) - c3(S_I)))
out("  C2 is the probability the price leaves (40, 45) before the close: it is %.3f at the index, so a YES that meant 'touch either barrier' would trade near 1, not 0.52; the market quote (last 0.52) matches C1/C3, the race, so the headline uses C1." % c2(S_I, vol30))

c_per1 = per1(c1, S_P, vol30)
obs = math.log(S_P / S_I)
sg = sv["G"]
out("")
out("  cents of C1 fair worth a gap g (perp vs frozen index), computed as 100 x |C1(S_i e^{-|g|}) - C1(S_i)| (a gap toward the $40 barrier raises YES), against spread 1c to 6c and the taker fee at p = fair")
out("  fee 0.07 p (1-p) per contract, cents: at p = %.3f (index fair) %.2f; at p = %.3f (perp fair) %.2f; maximum (p = 0.5) %.2f" % (c1(S_I, vol30), fee(c1(S_I, vol30)), c1(S_P, vol30), fee(c1(S_P, vol30)), fee(0.5)))
out("  %-46s %9s %12s %14s %14s" % ("gap size", "|g|", "cents of fair", "> 1c spread?", "> 6c spread?"))
cases = [("silver median |G| (A, %d reopens)" % sv["n"], sv["medabs"]), ("silver mean |G|", sv["meanabs"]), ("silver sd of G", sv["sd"]),
         ("silver 90th pct |G|", sv["p90abs"]), ("silver max |G|", sv["maxabs"]), ("observed now: ln(41.90/42.27), ~41 h in", abs(obs))]
for name, g in cases:
    cents = 100.0 * abs(c1(S_I * math.exp(-g), vol30) - c1(S_I, vol30))
    out("  %-46s %9s %12.2f %14s %14s" % (name, apct(g), cents, "yes" if cents > 1 else "no", "yes" if cents > 6 else "no"))
cs_ = np.array([100.0 * abs(c1(S_I * math.exp(-abs(g)), vol30) - c1(S_I, vol30)) for g in sg])
out("  silver reopens whose gap is worth more than 1c: %d of %d; more than fee at the index fair (%.2fc): %d of %d; more than 6c: %d of %d"
    % (int(np.sum(cs_ > 1)), len(cs_), fee(c1(S_I, vol30)), int(np.sum(cs_ > fee(c1(S_I, vol30)))), len(cs_), int(np.sum(cs_ > 6)), len(cs_)))
out("  exact fair move for the observed gap: C1(%.2f) - C1(%.2f) = %.2f cents" % (S_P, S_I, 100 * (c1(S_P, vol30) - c1(S_I, vol30))))
out("")
out("HEADLINE C: C1 (race) fair moves %.2f cents per 1%% of silver spot (at the perp %.2f, 30-day vol %.1f%% annualised; the deadline term is %.5f, so the number is ln(U/L)-driven and nearly vol-free). "
    "Silver median |G| %s is worth %.2f cents, the observed %s about %.2f cents. Sizes only: against the 1c-6c spread and the %.2f-%.2f cent taker fee; no edge is claimed."
    % (abs(c_per1), abs(c_per1), 100 * vol30, c1(S_I, vol30) - c3(S_I), apct(sv["medabs"]), 100.0 * abs(c1(S_I * math.exp(-sv["medabs"]), vol30) - c1(S_I, vol30)),
       apct(abs(obs)), 100.0 * abs(c1(S_I * math.exp(-abs(obs)), vol30) - c1(S_I, vol30)), fee(c1(S_I, vol30)), fee(c1(S_P, vol30))))
out("  (sign: YES = $40 first, so YES falls when spot rises; the magnitudes above are per 1% move in either direction)")

# ---------------------------------------------------------------- POST-HOC (added after the first run; NOT pre-registered; labelled exploratory)
out("")
out("=" * 110)
out("POST-HOC, NOT PRE-REGISTERED (added after seeing the first run; exploratory, does not change the verdict above)")
out("=" * 110)
out("  (i) headline B row (T=24, target M, gold+silver mean) with ONE shut left out at a time, to see whether one shut drives it (16 runs; bootstrap seed %d, separate stream)" % (SEED + 1))
rng2 = np.random.default_rng(SEED + 1)
xs_all, ys_all, S_all = [], [], []
for sh in slist:
    x = unit_vals(sh, "mean", "x24")
    y = unit_vals(sh, "mean", "M")
    if x is None or y is None:
        continue
    xs_all.append(x)
    ys_all.append(y)
    S_all.append(sh["S"])
xs_all, ys_all = np.array(xs_all), np.array(ys_all)
out("  %-16s %3s %-14s %-24s %-24s" % ("left out", "n", "sign agree", "v [95% CI]", "b [95% CI]"))
for i, Sx in enumerate(S_all):
    keep = np.arange(len(xs_all)) != i
    x, y = xs_all[keep], ys_all[keep]
    vlo, vhi = boot(x, y, v_fn, rng2)
    blo, bhi = boot(x, y, b_fn, rng2)
    ag = agree_fn(x, y)
    out("  %-16s %3d %2d/%-2d=%.3f   %+.3f [%+.3f, %+.3f]   %+.3f [%+.3f, %+.3f]" % (f(Sx), len(x), int(round(ag * len(x))), len(x), ag, v_fn(x, y), vlo, vhi, b_fn(x, y), blo, bhi))
out("  (ii) silver C1 cents for the first-hour measure G1h (perp one hour after the reopen against p0), the more honest stand-in for 'where the index restarts'")
g1 = sv["G1"]
for name, g in (("silver median |G1h|", float(np.median(np.abs(g1)))), ("silver sd of G1h", float(np.std(g1, ddof=1))), ("silver 90th pct |G1h|", float(np.percentile(np.abs(g1), 90))),
                ("silver max |G1h|", float(np.max(np.abs(g1))))):
    cents = 100.0 * abs(c1(S_I * math.exp(-g), vol30) - c1(S_I, vol30))
    out("  %-46s %9s %12.2f cents" % (name, apct(g), cents))
cs1 = np.array([100.0 * abs(c1(S_I * math.exp(-abs(g)), vol30) - c1(S_I, vol30)) for g in g1])
out("  silver reopens whose G1h is worth more than 1c: %d of %d; more than 1.74c (fee at index fair): %d of %d; more than 6c: %d of %d" % (int(np.sum(cs1 > 1)), len(cs1), int(np.sum(cs1 > fee(c1(S_I, vol30)))), len(cs1), int(np.sum(cs1 > 6)), len(cs1)))

OUT.write_text("\n".join(lines) + "\n")
