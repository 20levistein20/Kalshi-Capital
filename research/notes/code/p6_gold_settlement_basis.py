#!/usr/bin/env python3
"""P6 quant: basis between the KXGOLDD settlement series (Pyth 1OZGOLD/USD 1-minute close at 22:00Z) and the gold perp ref/mid.

READ-ONLY. Reads only data/meta/{settled,perp_tape}.json, data/episodes/*/settlement.json,
data/cache/perp_candles.json and data/snaps/*/*.json.gz. Writes nothing; prints markdown to stdout.

Rerun (from the repo root):
    python3 research/notes/code/p6_gold_settlement_basis.py                      # ledger only
    python3 research/notes/code/p6_gold_settlement_basis.py --extra-result K:KXGOLDD-26DEC2117-T3628=0
        # adds a settled result that is NOT in the ledger (here read from the public Kalshi get_market tool,
        # field `result`, status finalized); every such input is printed with its provenance flag.
Needs numpy and scipy. Deterministic, about 5 s.

Conventions (same as research/notes/code/gold_vol_calibration.py):
  * underlying = price / cs, cs = 0.001 for the gold perp (ref 3.6219 -> $3,621.9).
  * rung YES = the 1-minute candle close at close time is ABOVE the strike (strict); the settlement value is rounded to 2 dp.
    So a settled-YES rung at K means S* > K and a settled-NO rung at K means S* <= K; the bound is (lo, hi].
  * zero-drift lognormal: P(S_T > K) = Phi((ln(L/K) - 0.5 sd^2) / sd), sd = vol * sqrt(h / 8760), h = TRADING hours to close
    (weekend closure Fri 22:00 - Sun 23:00 UTC removed), vol annualised = sqrt(mean(r^2) * 8760) on hourly candles.
  * candle `ts` in perp_candles.json is the END of the candle (assumption tested in gold_vol_calibration.py section 1.0).
"""
import argparse
import glob
import gzip
import json
import math
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[3]
HRS_YR = 8760.0
CS = 0.001
SERIES = "KXGOLDD"
PERP = "KXGOLDPERP"


def utc(t, fmt="%m-%d %H:%M:%S"):
    return datetime.fromtimestamp(t, timezone.utc).strftime(fmt)


def f1(x, n=2):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%." + str(n) + "f") % x


def table(header, rows):
    print("| " + " | ".join(header) + " |")
    print("|" + "|".join(["---"] * len(header)) + "|")
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")
    print()


# ------------------------------------------------------------------------------------------------ closure clock
def closed_start(h):
    """hour index h (since epoch) lies in the weekend closure Fri 22:00 - Sun 23:00 UTC"""
    t = int(h) * 3600
    wd = (t // 86400 + 3) % 7  # Mon=0
    hr = (t // 3600) % 24
    return (wd == 4 and hr >= 22) or wd == 5 or (wd == 6 and hr < 23)


def trading_hours_between(t0, t1):
    tot, h = 0.0, int(t0 // 3600)
    while h * 3600 < t1:
        a, b = max(t0, h * 3600), min(t1, (h + 1) * 3600)
        if not closed_start(h):
            tot += b - a
        h += 1
    return tot / 3600.0


def p_above(L, K, hours, vol):
    if hours <= 0:
        return 1.0 if L > K else 0.0
    sd = vol * math.sqrt(hours / HRS_YR)
    return float(norm.cdf((math.log(L / K) - 0.5 * sd * sd) / sd))


# ------------------------------------------------------------------------------------------------ data
def load_frames():
    frames = []
    for p in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
        d = json.load(gzip.open(p))
        frames.append(d)
    frames.sort(key=lambda d: d["ts"])
    return frames


def perp_of(frame):
    q = (frame.get("perps") or {}).get("P:" + PERP) or {}
    if not q.get("ref"):
        return None
    mid = (q["bid"] + q["ask"]) / 2 / q["cs"] if q.get("bid") and q.get("ask") else None
    return dict(ts=frame["ts"], ref=q["ref"] / q["cs"], mid=mid, bid=q["bid"] / q["cs"] if q.get("bid") else None,
                ask=q["ask"] / q["cs"] if q.get("ask") else None, last=q["last"] / q["cs"] if q.get("last") else None)


def candle_vol(candles, ts, days=7, label="end"):
    """trailing `days` trading-hour realised vol as of ts (no look-ahead: candle must have ended by ts)."""
    off = 0 if label == "end" else 3600
    rows = [c for c in candles if c[0] + off <= ts]
    rows = rows[-(days * 24 + 60):]  # enough history
    r2, n = 0.0, 0
    cut = ts - days * 86400
    for a, b in zip(rows, rows[1:]):
        if b[0] - a[0] != 3600 or b[0] + off <= cut:
            continue
        hstart = int((b[0] - 3600) // 3600) if label == "end" else int(b[0] // 3600)
        if closed_start(hstart):
            continue
        r = math.log(b[4] / a[4])
        r2 += r * r
        n += 1
    return (math.sqrt(r2 / n * HRS_YR) if n else float("nan")), n, (ts - rows[-1][0]) / 3600.0 if rows else float("nan")


# ------------------------------------------------------------------------------------------------ fits
def rungs_of(frame, close, filt):
    out = []
    for m in frame["markets"]:
        if m.get("series") != SERIES or m.get("close") != close or (m.get("strike") or {}).get("type") != "greater":
            continue
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None:
            continue
        mid = (yb + ya) / 2
        if filt == "F1":      # the filter gold_vol_calibration.py section 4 used
            ok = ya - yb <= 0.05 + 1e-9 and 0.03 <= mid <= 0.97
        else:                 # F2: any two-sided rung with a non-extreme mid
            ok = 0.02 <= mid <= 0.98
        if ok:
            out.append((m["strike"]["floor"], mid, yb, ya))
    return sorted(out)


def fit_level(rungs, hours, vol, centre):
    K = np.array([r[0] for r in rungs])
    P = np.array([r[1] for r in rungs])
    sse = lambda L: float(np.sum((np.array([p_above(L, k, hours, vol) for k in K]) - P) ** 2))
    grid = np.linspace(centre * 0.97, centre * 1.03, 601)
    g = grid[int(np.argmin([sse(x) for x in grid]))]
    res = minimize_scalar(sse, bounds=(g - 0.0001 * centre * 5, g + 0.0001 * centre * 5), method="bounded", options={"xatol": 1e-6})
    return float(res.x), math.sqrt(res.fun / len(K))


def fit_vol(rungs, hours, centre):
    K = np.array([r[0] for r in rungs])
    P = np.array([r[1] for r in rungs])
    sse = lambda v: float(np.sum((np.array([p_above(centre, k, hours, v) for k in K]) - P) ** 2))
    res = minimize_scalar(sse, bounds=(0.02, 1.5), method="bounded", options={"xatol": 1e-6})
    return float(res.x)


def fit_joint(rungs, hours, centre):
    """free level AND vol: grid then bounded refinement. Returns (L, vol, rmse, flat) where flat flags a weakly identified fit."""
    K = np.array([r[0] for r in rungs])
    P = np.array([r[1] for r in rungs])
    def sse(L, v):
        return float(np.sum((np.array([p_above(L, k, hours, v) for k in K]) - P) ** 2))
    best = None
    for v in np.linspace(0.05, 1.0, 96):
        res = minimize_scalar(lambda L: sse(L, v), bounds=(centre * 0.99, centre * 1.01), method="bounded", options={"xatol": 1e-5})
        if best is None or res.fun < best[0]:
            best = (res.fun, float(res.x), float(v))
    return best[1], best[2], math.sqrt(best[0] / len(K))


# ------------------------------------------------------------------------------------------------ settlement bounds
def settled_results(extra):
    res = {}
    src = {}
    s = json.load(open(ROOT / "data/meta/settled.json"))
    for k, v in s.items():
        if SERIES + "-" in k:
            res[k], src[k] = float(v[0]), "ledger data/meta/settled.json (settled at %s)" % utc(v[1], "%m-%d %H:%M:%SZ")
    for p in sorted(glob.glob(str(ROOT / "data/episodes/*/settlement.json"))):
        for k, v in json.load(open(p)).items():
            kk = "K:" + k if not k.startswith("K:") else k
            if SERIES + "-" in kk:
                if kk in res and res[kk] != float(v):
                    print("WARNING: settled.json and %s disagree on %s" % (p, kk))
                res.setdefault(kk, float(v))
                src.setdefault(kk, "ledger " + p.split("data/")[1])
    for e in extra:
        k, v = e.split("=")
        res[k] = float(v)
        src[k] = "EXTERNAL (not in ledger): --extra-result"
    return res, src


def event_of(mid):
    return mid.rsplit("-T", 1)[0]


def strike_of(mid):
    return float(mid.rsplit("-T", 1)[1])


def interval_for(event, res):
    yes = [strike_of(k) for k, v in res.items() if event_of(k) == event and v == 1.0]
    no = [strike_of(k) for k, v in res.items() if event_of(k) == event and v == 0.0]
    lo = max(yes) if yes else None   # S* > lo
    hi = min(no) if no else None     # S* <= hi
    bad = lo is not None and hi is not None and lo >= hi
    return lo, hi, yes, no, bad


def last_at_or_before(rows, t, tsidx=0):
    best = None
    for r in rows:
        if r[tsidx] <= t:
            best = r
        else:
            break
    return best


def dist_to_interval(L, lo, hi):
    """signed lower bound on (S* - L): >0 means S* is above L by at least this much, <0 means below; 0 if L inside (lo, hi]."""
    if lo is not None and L <= lo:
        return lo - L
    if hi is not None and L > hi:
        return hi - L
    return 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extra-result", action="append", default=[], help="K:KXGOLDD-...-T<strike>=0|1 (provenance flagged EXTERNAL)")
    ap.add_argument("--bands", type=float, nargs="*", default=[2.0, 5.0], help="fixed +-$ bands around ref for the inside/outside test")
    a = ap.parse_args()

    frames = load_frames()
    tape = json.load(open(ROOT / "data/meta/perp_tape.json"))[PERP]  # [ts, bid, ask, last, ref]
    candles = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"][PERP]  # [ts, o, h, l, c, v]
    print("# p6_gold_settlement_basis output (all numbers below are printed by this script)\n")
    print("Inputs: %d frames %s to %s UTC; perp tape %d rows %s to %s UTC (fields [ts,bid,ask,last,ref], 2-min cadence, max gap %d s); "
          "hourly candles %d rows, last ts %s UTC.\n" % (
              len(frames), utc(frames[0]["ts"], "%m-%d %H:%M"), utc(frames[-1]["ts"], "%m-%d %H:%M"), len(tape),
              utc(tape[0][0], "%m-%d %H:%M"), utc(tape[-1][0], "%m-%d %H:%M"), max(b[0] - a_[0] for a_, b in zip(tape, tape[1:])),
              len(candles), utc(candles[-1][0], "%m-%d %H:%M")))

    # ---------------------------------------------------------------- which closes exist
    closes = {}
    for fr in frames:
        for m in fr["markets"]:
            if m.get("series") == SERIES:
                closes.setdefault(m["close"], set()).add(m["id"].rsplit("-T", 1)[0])
    other_gold = {}
    for fr in frames:
        for m in fr["markets"]:
            if "GOLD" in (m.get("series") or "") and m["close"] <= frames[-1]["ts"] and m["series"] != SERIES:
                other_gold.setdefault((m["series"], m["close"]), 0)
                other_gold[(m["series"], m["close"])] += 1
    print("## 0. Which KXGOLDD closes exist in the ledger\n")
    table(["close (UTC)", "weekday", "event id(s)", "closed before last frame?"],
          [[utc(c, "%Y-%m-%d %H:%M"), utc(c, "%a"), ",".join(sorted(v)), "yes" if c <= frames[-1]["ts"] else "NO (future)"] for c, v in sorted(closes.items())])
    print("Other gold-series markets with a close at or before the last frame: %s. First frame: %s UTC. "
          "There is no KXGOLDD event closing on 12-19 or 12-20 in any frame (those are Sat/Sun; the series has no weekend close, "
          "and the first frame is after the relaunch).\n" % (sorted(other_gold) if other_gold else "none", utc(frames[0]["ts"], "%m-%d %H:%M")))

    res, src = settled_results(a.extra_result)
    print("Settled KXGOLDD results found (`%d`):\n" % len(res))
    table(["market", "result (1=YES)", "source"], [[k, "%d" % v, src[k]] for k, v in sorted(res.items())])

    # ---------------------------------------------------------------- task 1
    print("## 1. Settlement interval per close\n")
    ivals = {}
    for variant, use in (("ledger only", lambda k: not src[k].startswith("EXTERNAL")), ("ledger + external results", lambda k: True)):
        sub = {k: v for k, v in res.items() if use(k)}
        rows = []
        for c, evs in sorted(closes.items()):
            for ev in sorted(evs):
                lo, hi, yes, no, bad = interval_for(ev, sub)
                if not (yes or no):
                    rows.append([utc(c, "%m-%d %H:%MZ"), ev, "-", "-", "no settled rung", "-", "-"])
                    continue
                w = (hi - lo) if (lo is not None and hi is not None) else None
                rows.append([utc(c, "%m-%d %H:%MZ"), ev, "%s" % (f1(lo, 0) if lo is not None else "none"), "%s" % (f1(hi, 0) if hi is not None else "none"),
                             "(lo, hi]" if not bad else "INCONSISTENT", f1(w, 0) if w is not None else "unbounded above" if hi is None else "unbounded below",
                             "%d YES / %d NO rungs" % (len(yes), len(no))])
                ivals[(variant, ev)] = (lo, hi, c)
        print("**%s**\n" % variant)
        table(["close", "event", "highest settled-YES strike lo (S* > lo)", "lowest settled-NO strike hi (S* <= hi)", "bound", "width $", "settled rungs used"], rows)
    final_key = "ledger + external results" if a.extra_result else "ledger only"

    # ---------------------------------------------------------------- task 2
    print("## 2. Perp underlying vs the settlement interval at close, close-30 min, close-60 min\n")
    print("Perp sources: TAPE = last tape row with ts <= T (2-min cadence; ts is the engine's fetch time, so +-30 s of timing noise is possible); "
          "FRAME = last 30-min snapshot with ts <= T (its age is shown); CANDLE = close of the hourly perp candle whose end-label is T (perp trade price, "
          "not the settlement feed). `ref-mid_S*` = ref minus the interval midpoint; `excl` = lower bound on |S* - level| when the level lies outside (lo, hi] "
          "(positive = S* above the level).\n")
    for (variant, ev), (lo, hi, close) in sorted(ivals.items()):
        if variant != final_key or lo is None or hi is None:
            if variant == final_key:
                print("Event %s: interval is one-sided (lo=%s, hi=%s); inside/outside tests use the one bound.\n" % (ev, lo, hi))
            if variant != final_key or (lo is None and hi is None):
                continue
        mid_S = (lo + hi) / 2 if (lo is not None and hi is not None) else None
        print("### %s (close %s UTC), interval %s < S* <= %s (variant: %s)\n" % (ev, utc(close, "%m-%d %H:%M"), f1(lo, 0), f1(hi, 0), variant))
        rows = []
        vol7_close, _, _ = candle_vol(candles, close)
        for lab, T in (("close", close), ("close-30m", close - 1800), ("close-60m", close - 3600)):
            sd = vol7_close * math.sqrt(trading_hours_between(T, close) / HRS_YR) * 3620.0 if T < close else 0.0
            for src_name in ("TAPE", "FRAME", "CANDLE"):
                if src_name == "TAPE":
                    r = last_at_or_before(tape, T)
                    if not r:
                        continue
                    ts, ref, mid, last = r[0], r[4] / CS, (r[1] + r[2]) / 2 / CS, r[3] / CS
                elif src_name == "FRAME":
                    pr = [perp_of(fr) for fr in frames if fr["ts"] <= T]
                    pr = [p for p in pr if p]
                    if not pr:
                        continue
                    p = pr[-1]
                    ts, ref, mid, last = p["ts"], p["ref"], p["mid"], p["last"]
                else:
                    c = [x for x in candles if x[0] == T]
                    if not c:
                        continue
                    ts, ref, mid, last = c[0][0], None, None, c[0][4] / CS
                lvl = {"ref": ref, "mid": mid, "last/candle": last}
                for nm, L in lvl.items():
                    if L is None or (src_name == "CANDLE" and nm != "last/candle") or (src_name != "CANDLE" and nm == "last/candle" and src_name == "FRAME" and L is None):
                        continue
                    ex = dist_to_interval(L, lo, hi)
                    cmpmid = (L - mid_S) if mid_S is not None else None
                    tests = []
                    for b in a.bands:
                        if lo is not None and hi is not None:
                            inside = L - b <= lo and hi <= L + b  # whole interval inside the band
                            disj = hi < L - b or lo >= L + b      # interval disjoint from [L-b, L+b] (lo is exclusive)
                            tests.append("%s" % ("inside" if inside else ("outside" if disj else "partly")))
                    row = [lab, utc(T, "%H:%M:%S"), src_name, "%s (age %ds)" % (utc(ts, "%H:%M:%S"), int(T - ts)), nm, f1(L), f1(cmpmid),
                           ("0 (inside)" if ex == 0 else f1(ex)), *tests]
                    rows.append(row)
        table(["T", "T (UTC)", "source", "row ts", "level", "$", "level - interval mid", "excl: S* - level lower bound"] + ["band +-$%g" % b for b in a.bands], rows)
        # tape path through the close
        print("Tape path around the close (fetch-time stamped). `in (lo,hi]` tests the level itself:\n")
        rows = []
        for r in tape:
            if close - 600 <= r[0] <= close + 360:
                ref, mid = r[4] / CS, (r[1] + r[2]) / 2 / CS
                rows.append([utc(r[0], "%H:%M:%S"), f1(ref), f1(mid), f1(r[3] / CS), f1(mid - ref),
                             "yes" if (lo is None or ref > lo) and (hi is None or ref <= hi) else "no",
                             "yes" if (lo is None or mid > lo) and (hi is None or mid <= hi) else "no"])
        table(["tape ts", "ref $", "mid $", "last $", "mid-ref $", "ref in (lo,hi]", "mid in (lo,hi]"], rows)
        # within-interval consistency: the fraction of tape rows in the last 30 min whose ref / mid lie inside the interval
        w = [r for r in tape if close - 1800 <= r[0] <= close]
        if w and lo is not None and hi is not None:
            fin = lambda x: lo < x <= hi
            print("Last 30 min before close (%d tape rows): ref inside the interval in %d, mid inside in %d; ref min/max $%s/$%s, mid min/max $%s/$%s.\n" % (
                len(w), sum(fin(r[4] / CS) for r in w), sum(fin((r[1] + r[2]) / 2 / CS) for r in w),
                f1(min(r[4] for r in w) / CS), f1(max(r[4] for r in w) / CS),
                f1(min((r[1] + r[2]) / 2 for r in w) / CS), f1(max((r[1] + r[2]) / 2 for r in w) / CS)))

    # mid - ref on the tape (is a $1-2 premium normal?)
    d = [(r[1] + r[2]) / 2 / CS - r[4] / CS for r in tape]
    print("### mid - ref on the whole tape (gold perp, $)\n")
    qs = np.percentile(d, [5, 25, 50, 75, 95])
    print("n=%d, mean %s, median %s, 5/25/75/95 pct %s; by hour-of-day for 21:00-22:00Z rows: n=%d mean %s." % (
        len(d), f1(statistics.mean(d)), f1(statistics.median(d)), "/".join(f1(x) for x in qs),
        len([1 for r in tape if 21 <= datetime.fromtimestamp(r[0], timezone.utc).hour < 22]),
        f1(statistics.mean([(r[1] + r[2]) / 2 / CS - r[4] / CS for r in tape if 21 <= datetime.fromtimestamp(r[0], timezone.utc).hour < 22]))))
    w = [(r[1] + r[2]) / 2 / CS - r[4] / CS for r in tape if 21 * 3600 <= (r[0] % 86400) <= 21 * 3600 + 55 * 60]
    print("\nmid - ref over 21:00-21:55Z tape rows (the window LESSONS P8-03 quotes as $1.1-1.6): n=%d, min %s, mean %s, max %s." % (
        len(w), f1(min(w)), f1(statistics.mean(w)), f1(max(w))))
    # per-day windows are only a single day on this tape
    print("\nTape spans %s to %s UTC, so it holds the 21:00-22:00Z window of %d close(s).\n" % (
        utc(tape[0][0], "%m-%d %H:%M"), utc(tape[-1][0], "%m-%d %H:%M"), len({utc(r[0], '%m-%d') for r in tape if 21 <= datetime.fromtimestamp(r[0], timezone.utc).hour < 22})))

    # ---------------------------------------------------------------- task 3
    print("## 3. Ladder-implied perp level vs ref in the last 90 minutes before each close\n")
    print("Fit: one free parameter, the level L, minimising sum (mid_i - P_lognormal(L, K_i, h, vol))^2 over the rungs that pass the filter; zero drift; h = trading "
          "hours from the frame `ts` to close. Variants: **V7** vol = trailing 7-day trading-hour realised vol from hourly candles ended by the frame ts; "
          "**VI** vol = ladder-implied vol, fitted with the centre at ref on the most recent frame (same close, ts <= this frame) that has >= 3 filtered rungs "
          "(no look-ahead; n/a if none); **VJ** joint free level and vol when >= 3 rungs (weakly identified, shown for completeness). Filters: **F1** two-sided, spread <= 5c, "
          "mid in [0.03, 0.97]; **F2** two-sided, mid in [0.02, 0.98]. Quotes in a frame are fetched over the 1-2 minutes after its ts (LESSONS: 91-121 s), "
          "so a frame's time to close is up to about 2 minutes too long.\n")
    allrows = []
    for c, evs in sorted(closes.items()):
        for ev in sorted(evs):
            fr_in = [fr for fr in frames if c - 5400 <= fr["ts"] < c]
            if not fr_in:
                print("- **%s (close %s UTC): no frame in the 90 minutes before the close** (last frame %s UTC)%s.\n" % (
                    ev, utc(c, "%m-%d %H:%M"), utc(frames[-1]["ts"], "%m-%d %H:%M"), "; the close is in the future" if c > frames[-1]["ts"] else ""))
                continue
            lo, hi, _ = ivals.get((final_key, ev), (None, None, None))
            lo2, hi2 = (lo, hi)
            print("### %s (close %s UTC): %d frame(s) in the last 90 min\n" % (ev, utc(c, "%m-%d %H:%M"), len(fr_in)))
            rows = []
            implied_cache = {}  # (frame ts) -> implied vol (F1) with >=3 rungs
            for fr in [x for x in frames if x["ts"] < c and x["ts"] >= c - 6 * 3600]:
                p = perp_of(fr)
                if not p:
                    continue
                h = trading_hours_between(fr["ts"], c)
                rg = rungs_of(fr, c, "F1")
                if len(rg) >= 3:
                    implied_cache[fr["ts"]] = fit_vol(rg, h, p["ref"])
            for fr in fr_in:
                p = perp_of(fr)
                mins = (c - fr["ts"]) / 60.0
                bucket = "90-60" if mins > 60 else ("60-30" if mins > 30 else "30-0")
                h = trading_hours_between(fr["ts"], c)
                v7, n7, age = candle_vol(candles, fr["ts"])
                v7s, _, _ = candle_vol(candles, fr["ts"], label="start")
                prev = [t for t in implied_cache if t <= fr["ts"]]
                vi = implied_cache[max(prev)] if prev else None
                vi_from = utc(max(prev), "%H:%M") if prev else "-"
                rg1 = rungs_of(fr, c, "F1")
                for filt in ("F1", "F2"):
                    rg = rungs_of(fr, c, filt)
                    if filt == "F2" and rg == rg1:
                        continue  # identical rung set: F2 adds nothing for this frame
                    if not rg:
                        rows.append([utc(fr["ts"], "%H:%M:%S"), "%.1f" % mins, bucket, filt, 0, "-", "-", "-", "-", "-", "-", "-", "-", "-"])
                        continue
                    for vn, v in (("V7", v7), ("V7x0.75", 0.75 * v7), ("V7x1.25", 1.25 * v7), ("VI", vi)):
                        if v is None or (isinstance(v, float) and math.isnan(v)):
                            rows.append([utc(fr["ts"], "%H:%M:%S"), "%.1f" % mins, bucket, filt, len(rg), vn, "n/a", "-", "-", "-", "-", "-", "-", "-"])
                            continue
                        L, rm = fit_level(rg, h, v, p["ref"])
                        allrows.append(dict(ev=ev, close=c, ts=fr["ts"], mins=mins, bucket=bucket, filt=filt, vn=vn, d_ref=L - p["ref"], d_mid=(L - p["mid"]) if p["mid"] else None,
                                            L=L, ref=p["ref"], mid=p["mid"], lo=lo2, hi=hi2))
                        rows.append([utc(fr["ts"], "%H:%M:%S"), "%.1f" % mins, bucket, filt, len(rg), "%s (%.3f)" % (vn, v), f1(L), f1(p["ref"]), f1(p["mid"]),
                                     f1(L - p["ref"]), f1((L - p["mid"]) if p["mid"] else None), f1(rm * 100, 2),
                                     f1(L - (lo2 + hi2) / 2) if lo2 is not None and hi2 is not None else "-", f1(dist_to_interval(L, lo2, hi2)) if lo2 is not None else "-"])
                    if len(rg) >= 3:
                        Lj, vj, rmj = fit_joint(rg, h, p["ref"])
                        rows.append([utc(fr["ts"], "%H:%M:%S"), "%.1f" % mins, bucket, filt, len(rg), "VJ (%.3f)" % vj, f1(Lj), f1(p["ref"]), f1(p["mid"]),
                                     f1(Lj - p["ref"]), f1((Lj - p["mid"]) if p["mid"] else None), f1(rmj * 100, 2),
                                     f1(Lj - (lo2 + hi2) / 2) if lo2 is not None and hi2 is not None else "-", f1(dist_to_interval(Lj, lo2, hi2)) if lo2 is not None else "-"])
                print("Frame %s: 7d trading-hour vol %.3f (n=%d returns, last candle %.1f h before the frame; if candle ts were START-labelled: %.3f); ladder-implied "
                      "vol (centre ref) used for VI: %s (from the %s frame)." % (utc(fr["ts"], "%H:%M:%S"), v7, n7, age, v7s, f1(vi, 3) if vi else "n/a", vi_from))
            print()
            print("Frames where the F2 rung set differs from F1: %d of %d (F2 rows are printed only for those).\n" % (
                sum(1 for fr in fr_in if rungs_of(fr, c, "F2") != rungs_of(fr, c, "F1")), len(fr_in)))
            table(["frame ts", "min to close", "bucket", "filter", "rungs", "vol", "implied level $", "ref $", "mid $", "implied - ref $", "implied - mid $",
                   "fit rmse (c)", "implied - interval mid $", "S* - implied: lower bound $"], rows)
            print("Rungs used per frame (F1): " + "; ".join("%s: %s" % (utc(fr["ts"], "%H:%M"), ", ".join("%g@%.3f(%.2f/%.2f)" % (r[0], r[1], r[2], r[3]) for r in rungs_of(fr, c, "F1")) or "none") for fr in fr_in) + "\n")

    print("### Summary by minutes-to-close bucket (implied level - ref/0.001, $)\n")
    rows = []
    keys = sorted({(r["ev"], r["filt"], r["vn"], r["bucket"]) for r in allrows}, key=lambda k: (k[0], k[1], k[2], ["90-60", "60-30", "30-0"].index(k[3])))
    for ev, filt, vn, b in keys:
        x = [r["d_ref"] for r in allrows if (r["ev"], r["filt"], r["vn"], r["bucket"]) == (ev, filt, vn, b)]
        xm = [r["d_mid"] for r in allrows if (r["ev"], r["filt"], r["vn"], r["bucket"]) == (ev, filt, vn, b) and r["d_mid"] is not None]
        rows.append([ev, filt, vn, b, len(x), f1(statistics.mean(x)), f1(statistics.median(x)), f1(min(x)), f1(max(x)), f1(statistics.mean(xm)) if xm else "-"])
    table(["event", "filter", "vol", "bucket", "n frames", "mean", "median", "min", "max", "mean implied - mid"], rows)
    print("All frames pooled over all closes (V7, F1): " + (lambda x: "n=%d mean %s median %s" % (len(x), f1(statistics.mean(x)), f1(statistics.median(x))) if x else "no rows")(
        [r["d_ref"] for r in allrows if r["vn"] == "V7" and r["filt"] == "F1"]) + "\n")
    named = {"1 dollar": 1.0, "median mid-ref (tape)": statistics.median(d)}
    xs = [r["d_ref"] for r in allrows if r["vn"] == "V7" and r["filt"] == "F1"]
    if xs:
        named["mean |implied-ref| (V7,F1)"] = statistics.mean(abs(x) for x in xs)
    for (variant, ev), (lo_, hi_, c_) in sorted(ivals.items()):
        if variant == final_key and lo_ is not None and hi_ is not None:
            r_ = last_at_or_before(tape, c_)
            named["interval mid - ref at close"] = (lo_ + hi_) / 2 - r_[4] / CS
    section4(frames, candles, tape, named)
    print("Closes with settled rungs and frames in the window: %d. Frames per bucket per close are %s; the per-bucket 'mean/median/min/max' are therefore single frames.\n" % (
        len({r["ev"] for r in allrows}), "listed in the table above"))


def section4(frames, candles, tape, named):
    print("## 4. Dollars of level in cents of at-the-money rung fair\n")
    fr = [x for x in frames if perp_of(x)]
    p = perp_of(fr[-1])
    v7, _, _ = candle_vol(candles, fr[-1]["ts"])
    print("Digital at the money (strike = level) under the zero-drift lognormal: dP/dL = phi(d)/sd, sd = vol * L * sqrt(h/8760). Level L = ref of the latest frame "
          "(%s UTC, $%s), vol = 7d trading-hour realised as of that frame (%.3f). Hours to close h is the only free input.\n" % (utc(fr[-1]["ts"], "%m-%d %H:%M"), f1(p["ref"]), v7))
    rows = []
    names = list(named)
    for h in (1.5, 1.0, 0.5, 0.25, 0.1):
        sd = v7 * p["ref"] * math.sqrt(h / HRS_YR)
        d = -0.5 * v7 * math.sqrt(h / HRS_YR)
        slope = 100 * norm.pdf(d) / sd
        rows.append([h, f1(sd), f1(slope, 1)] + [f1(slope * named[n], 1) for n in names])
    table(["h to close", "sd of S at close $", "c per $1"] + ["%s ($%s) = c" % (n, f1(named[n])) for n in names], rows)
    print("Basis scales used (all measured above): " + "; ".join("%s = $%s" % (n, f1(named[n])) for n in names) + ".\n")


if __name__ == "__main__":
    main()
