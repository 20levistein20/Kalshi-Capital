#!/usr/bin/env python3
"""P7 quant 2026-12-25: does the vol implied by the KXCOPPERD / KXCOPPERW ladders fall with time to close, and does a
horizon-conditional vol predict rung settlement better than a fixed 0.26 vol or the ladder mid?  (desk request #2 of 2026-12-24)

READ-ONLY.  Reads data/snaps/*/*.json.gz, data/meta/{settled,perp_bars,perp_tape}.json, data/cache/perp_candles.json,
research/notes/code/p7_copper_settle_inputs.json, p7_copper_settle_refs.json and p7_ladder_vol_horizon_inputs.json (public
get_market results that are not in the ledger).  Writes nothing; prints markdown.  Needs numpy + scipy.
Rerun (repo root):  python3 -I research/notes/code/p7_ladder_vol_horizon.py > research/notes/code/p7_ladder_vol_horizon.out.txt

PROTOCOL (everything below was fixed in this header before the first full run; every variant that was run is printed)
 Frames    one per 30-min ledger snapshot with ts < close.  DROPPED from every estimate: (a) perp open flag 0 (weekend/holiday
           closed perp), (b) Thursday 07:55Z-10:10Z (perp/ladder maintenance freeze).  Counts printed per expiry.
 Fair      P(YES at strike K) = 1 - Phi( ln((K+0.005)/c) / (sigma sqrt(T)) ), T = (close-ts)/(365*24 h) in years; c = the frame's own
           perp ref (K+0.005 = the 2-dp rounding rule used by the desk's ladder-fair).  No drift term (< 0.03 sd).
 Ladder IV (A) joint least squares on rung MIDS: free centre c = ref*exp(delta), |delta|<=1%, and sigma, >= 3 rungs;
           (B) per-rung implied vol with centre = ref, reported as the frame median over all rungs (B-all) and over OTM-YES
           wings only (B-wing: K+0.005 > ref, mid <= 0.40).  IV rung set: both quote sides present with size >= 1 contract,
           spread <= 5c, mid in [0.04, 0.96].
 Realised  annualised RMS of log-ref steps, zero mean, sqrt(sum r^2 / sum dt) with dt in years of 365 d; only steps with both ends
           open, consecutive grid points, and not overlapping the Thursday freeze.  Windows: 30-min bars (perp_bars `ref`, a bar is
           usable only once its slot has ended: slot+1800 <= t) for 1.5 h, 3 h, 24 h; hourly candles (perp_candles close, ts =
           hour end, <= t) for 24 h and 7 d; 10-min resample of perp_tape `ref` for 1.5 h and 3 h on the last 24 h of tape only
           (that is the 12-24 pair only).  Minimum steps: 2 of 3, 4 of 6, 24 of 48, 48 hourly steps.
 Models    scored on the SCORE rung set: both sides size >= 1, spread <= 10c, mid in [0.03, 0.97]; probabilities clipped to
           [0.01, 0.99] for every model including the mid.
           MID   ladder mid.            F0 fixed sigma 0.26.
           F1    sigma = RV over window w = max(1.5 h, 1.0*T)  (T = time to close; 30-min bars if w < 6 h else hourly candles);
           F2    same with w = max(1.5 h, 2.0*T).        F3  sigma = 7-day hourly-candle RV (LADDERFAIR-714 m2 style).
           sigma floor 0.10, cap 1.0 on F1-F3.  No parameter was tuned on outcomes.
           Leave-one-SETTLE-out calibrations (fit on the other settles by log loss, equal weight per settle): F0* picks a fixed
           sigma from {0.10,0.12,...,0.40}; F1* picks a scale s from {0.5,0.6,...,2.0} on F1.  The 12-24 D and W ladders settle on the
           same 1-minute candle, so they are held out TOGETHER (4 folds); a 5-fold (per expiry) variant is also printed.
 Outcomes  settled.json + connector results (inputs files) + strike monotonicity.  Nothing is hard-coded.
 Edge      taker, ceil(0.07*q*p*(1-p)) to the cent (engine/fees.py rule), q = 100 per order (and q = 1 where stated), at the quoted
           ask (buy YES: ya, buy NO: 1 - yb).  Spread is therefore paid in full.  No maker fills are modelled.
 n_eff     one settle = one independent subject (4 so far), not the number of frames or rungs.
"""
import glob
import gzip
import json
import math
import statistics as st
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.optimize import brentq, least_squares
from scipy.stats import norm, t as tdist

ROOT = Path(__file__).resolve().parents[3]
PERP = "KXCOPPERPERP"
YEAR_S = 365.0 * 86400.0
BUCKETS = [("<1.5h", 0, 1.5), ("1.5-3h", 1.5, 3), ("3-6h", 3, 6), ("6-12h", 6, 12), (">12h", 12, 1e9)]
BUCKET_ORDER = [b[0] for b in BUCKETS]


def bucket_of(T):
    for n, lo, hi in BUCKETS:
        if lo <= T < hi:
            return n


def utc(ts):
    return datetime.fromtimestamp(ts, timezone.utc)


def fmt_ev(ts):
    return utc(ts).strftime("%m-%d %H:%MZ")


def in_freeze(t):
    d = utc(t)
    if d.weekday() != 3:
        return False
    m = d.hour * 60 + d.minute + d.second / 60.0
    return 7 * 60 + 55 <= m < 10 * 60 + 10


def overlaps_freeze(a, b):
    """interval (a, b] overlaps a Thursday 07:55-10:10Z window on either end's day"""
    for t in (a, b):
        day0 = math.floor(t / 86400.0) * 86400.0
        if utc(day0).weekday() == 3:
            w0, w1 = day0 + 7 * 3600 + 55 * 60, day0 + 10 * 3600 + 10 * 60
            if a < w1 and b > w0:
                return True
    return False


def Phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def p_yes(K, c, sig, T_y):
    return 1.0 - Phi(math.log((K + 0.005) / c) / (sig * math.sqrt(T_y)))


def clip(p):
    return min(0.99, max(0.01, p))


def fee_total(q, p):
    raw = 0.07 * q * p * (1.0 - p)
    return math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0


# ---------------------------------------------------------------------------------------------------- data
def load_frames():
    frames = []
    for f in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
        d = json.load(gzip.open(f))
        pq = (d.get("perps") or {}).get("P:" + PERP)
        if not d.get("ok") or not pq:
            continue
        mk = [m for m in d["markets"] if m.get("series") in ("KXCOPPERD", "KXCOPPERW")]
        frames.append({"ts": d["ts"], "ref": pq.get("ref"), "open": int(bool(pq.get("open"))), "mk": mk})
    return frames


def load_outcomes(events):
    res = {}
    S = json.load(open(ROOT / "data/meta/settled.json"))
    for k, v in S.items():
        if "COPPER" in k:
            res[k[2:]] = int(round(v[0]))
    for fn in ("p7_copper_settle_inputs.json", "p7_ladder_vol_horizon_inputs.json"):
        for r in json.load(open(ROOT / "research/notes/code" / fn))["rungs"]:
            res[r["ticker"]] = 1 if r["result"] == "yes" else 0
    out, src = {}, {}
    for ev, strikes in events.items():
        evt = ev[2:]
        ys = [float(t.rsplit("-T", 1)[1]) for t, r in res.items() if t.startswith(evt + "-T") and r == 1]
        ns = [float(t.rsplit("-T", 1)[1]) for t, r in res.items() if t.startswith(evt + "-T") and r == 0]
        ymax, nmin = (max(ys) if ys else -1e9), (min(ns) if ns else 1e9)
        assert ymax < nmin, (ev, ymax, nmin)  # monotone, consistent
        for k in strikes:
            if k <= ymax + 1e-9:
                out[(ev, k)] = 1
            elif k >= nmin - 1e-9:
                out[(ev, k)] = 0
        src[ev] = (ymax, nmin)
    return out, src


def steps_from(points, nominal, use_freeze=True):
    """points = [(t_end, value, open)], consecutive means t diff == nominal.  Returns [(t_end, dt_s, r)]."""
    out = []
    for (t0, v0, o0), (t1, v1, o1) in zip(points, points[1:]):
        if abs(t1 - t0 - nominal) > 1 or not (o0 and o1) or not v0 or not v1 or v0 <= 0 or v1 <= 0:
            continue
        if use_freeze and overlaps_freeze(t0, t1):
            continue
        out.append((t1, t1 - t0, math.log(v1 / v0)))
    return out


def rv(steps, lo, hi, min_n):
    r = [(dt, x) for t, dt, x in steps if lo < t <= hi]
    if len(r) < min_n:
        return None, len(r)
    return math.sqrt(sum(x * x for dt, x in r) / sum(dt for dt, x in r) * YEAR_S), len(r)


def load_vol_series():
    bars = json.load(open(ROOT / "data/meta/perp_bars.json"))[PERP]
    bar_pts = [(b[0] + 1800.0, b[2], int(b[4])) for b in bars]  # label = slot end (value = last tick of the slot)
    bar_steps = steps_from(bar_pts, 1800.0)
    cdl = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"][PERP]
    cdl_pts = [(r[0], r[4], 1) for r in cdl if r[4]]
    cdl_steps = steps_from(cdl_pts, 3600.0)
    tape = json.load(open(ROOT / "data/meta/perp_tape.json"))[PERP]
    # open flag for tape rows from the bar of the slot (tape has none)
    bopen = {b[0]: int(b[4]) for b in bars}
    t10 = []
    j, last = 0, None
    g0 = math.ceil(tape[0][0] / 600.0) * 600
    for g in range(int(g0), int(tape[-1][0]) + 1, 600):
        while j < len(tape) and tape[j][0] <= g:
            last = tape[j]
            j += 1
        if last is not None and g - last[0] <= 300 and last[4]:
            slot = math.floor((g - 1) / 1800.0) * 1800.0
            t10.append((float(g), last[4], bopen.get(slot, 0)))
    tape_steps = steps_from(t10, 600.0)
    global T10_PTS
    T10_PTS = t10
    return bar_steps, cdl_steps, tape_steps, bars, tape


# ---------------------------------------------------------------------------------------------------- ladder IV
def fit_joint(rungs, ref, T_y):
    """rungs = [(K, mid)].  least squares on mids over (delta, sigma)."""
    Ks = np.array([k + 0.005 for k, m in rungs])
    ms = np.array([m for k, m in rungs])

    def res(x):
        c = ref * math.exp(x[0])
        d = np.log(Ks / c) / (x[1] * math.sqrt(T_y))
        return (1.0 - norm.cdf(d)) - ms

    best = None
    for s0 in (0.08, 0.2, 0.45):
        r = least_squares(res, [0.0, s0], bounds=([-0.01, 0.02], [0.01, 1.5]))
        if best is None or r.cost < best.cost:
            best = r
    return best.x[1], ref * math.exp(best.x[0]), math.sqrt(2 * best.cost / len(rungs))


def iv_rung(K, mid, ref, T_y):
    f = lambda s: p_yes(K, ref, s, T_y) - mid
    try:
        if f(0.005) * f(5.0) > 0:
            return None
        return brentq(f, 0.005, 5.0, xtol=1e-6)
    except ValueError:
        return None


# ---------------------------------------------------------------------------------------------------- stats helpers
def q_(xs, p):
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * p
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def f3(x):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else "%.3f" % x


def table(head, rows):
    print("| " + " | ".join(head) + " |")
    print("|" + "|".join("---" for _ in head) + "|")
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")
    print()


# ---------------------------------------------------------------------------------------------------- main
def main():
    frames = load_frames()
    bar_steps, cdl_steps, tape_steps, bars, tape = load_vol_series()
    events = defaultdict(set)
    close_of = {}
    for fr in frames:
        for m in fr["mk"]:
            events[m["event"]].add(m["strike"]["floor"])
            close_of[m["event"]] = m["close"]
    outcomes, src = load_outcomes(events)
    group_of = {ev: c for ev, c in close_of.items()}  # same close = same settle (D and W twins on 12-24)
    groups = sorted(set(group_of.values()))

    print("# p7_ladder_vol_horizon: output (generated by the script; deterministic)\n")
    print("snapshots read: %d frames, %s to %s; perp bars %s to %s (%d); candles to %s; tape %s to %s (%d rows)\n" % (
        len(frames), utc(frames[0]["ts"]).strftime("%m-%d %H:%MZ"), utc(frames[-1]["ts"]).strftime("%m-%d %H:%MZ"),
        utc(bars[0][0]).strftime("%m-%d %H:%MZ"), utc(bars[-1][0]).strftime("%m-%d %H:%MZ"), len(bars),
        utc(cdl_steps[-1][0]).strftime("%m-%d %H:%MZ"), utc(tape[0][0]).strftime("%m-%d %H:%MZ"), utc(tape[-1][0]).strftime("%m-%d %H:%MZ"), len(tape)))

    # ---- 1. expiry inventory
    print("## 1. Copper D / W expiries in the snapshots, settle results, frames kept and dropped\n")
    evrows = []
    acc = {ev: defaultdict(int) for ev in events}
    for fr in frames:
        evs = {m["event"] for m in fr["mk"]}
        for ev in evs:
            if fr["ts"] >= close_of[ev]:
                continue
            a = acc[ev]
            a["raw"] += 1
            if not fr["open"]:
                a["closed"] += 1
            elif in_freeze(fr["ts"]):
                a["freeze"] += 1
            else:
                a["kept"] += 1
    tot = defaultdict(int)
    for ev in sorted(events, key=lambda e: close_of[e]):
        ymax, nmin = src[ev]
        a = acc[ev]
        first = min(fr["ts"] for fr in frames if any(m["event"] == ev for m in fr["mk"]))
        kept_first = min((fr["ts"] for fr in frames if fr["open"] and not in_freeze(fr["ts"]) and any(m["event"] == ev for m in fr["mk"])), default=None)
        evrows.append([ev[2:], fmt_ev(close_of[ev]), "%.1f" % ((close_of[ev] - first) / 3600.0), "%.1f" % ((close_of[ev] - kept_first) / 3600.0),
                       len(events[ev]), "YES <= %.2f, NO >= %.2f" % (ymax, nmin), a["raw"], a["closed"], a["freeze"], a["kept"]])
        for k in ("raw", "closed", "freeze", "kept"):
            tot[k] += a[k]
    table(["expiry", "close", "rung history h (all frames)", "usable history h (kept frames)", "rungs listed", "settle result (highest YES, lowest NO strike)", "frames", "dropped: perp closed", "dropped: Thu freeze", "kept"], evrows)
    print("Frame totals over the 5 expiries (a frame counts once per expiry): %d raw, %d dropped for a closed perp, %d dropped for the Thursday 07:55-10:10Z freeze, %d kept." % (tot["raw"], tot["closed"], tot["freeze"], tot["kept"]))
    uniq = [fr for fr in frames if any(fr["ts"] < close_of[m["event"]] for m in fr["mk"])]
    print("Unique snapshot frames with at least one copper D/W ladder still open: %d, of which %d have a closed perp and %d fall in the Thursday freeze (a closed-perp frame is not also counted as a freeze frame)." % (
        len(uniq), sum(1 for fr in uniq if not fr["open"]), sum(1 for fr in uniq if fr["open"] and in_freeze(fr["ts"]))))
    print("Independent settles (n_eff): %d (D21, D22, D23 and the 12-24 18:45Z close, where KXCOPPERD-26DEC2413 and KXCOPPERW-26DEC2413 settle on the same 1-minute candle).\n" % len(groups))
    unresolved = [(ev, k) for ev in events for k in events[ev] if (ev, k) not in outcomes]
    print("Rungs listed with no outcome (between highest YES and lowest NO): %d.\n" % len(unresolved))

    # ---- 2. frame-level IV and RV
    FR = []  # per (frame, event) records
    drop = defaultdict(int)
    for fr in frames:
        t = fr["ts"]
        for ev in sorted({m["event"] for m in fr["mk"]}):
            close = close_of[ev]
            if t >= close or not fr["open"] or in_freeze(t) or not fr["ref"]:
                continue
            T_h = (close - t) / 3600.0
            T_y = T_h / 8760.0
            ref = fr["ref"]
            rungs = []
            for m in fr["mk"]:
                if m["event"] != ev:
                    continue
                yb, ya, ybs, yas = m.get("yb"), m.get("ya"), m.get("ybs") or 0, m.get("yas") or 0
                if yb is None or ya is None or ybs < 1 or yas < 1 or ya <= yb:
                    continue
                rungs.append({"K": m["strike"]["floor"], "yb": yb, "ya": ya, "ybs": ybs, "yas": yas, "mid": (yb + ya) / 2.0, "spr": ya - yb})
            rec = {"ev": ev, "grp": group_of[ev], "t": t, "T": T_h, "T_y": T_y, "bk": bucket_of(T_h), "ref": ref, "rungs": rungs}
            # IV
            ivset = [r for r in rungs if r["spr"] <= 0.0501 and 0.04 <= r["mid"] <= 0.96]
            rec["n_iv"] = len(ivset)
            rec["ivA"], rec["cA"], rec["rmsA"] = (None, None, None)
            if len(ivset) >= 3:
                rec["ivA"], rec["cA"], rec["rmsA"] = fit_joint([(r["K"], r["mid"]) for r in ivset], ref, T_y)
            ivs = []
            wing = []
            for r in ivset:
                v = iv_rung(r["K"], r["mid"], ref, T_y)
                if v is None:
                    continue
                ivs.append(v)
                if r["K"] + 0.005 > ref and r["mid"] <= 0.40:
                    wing.append(v)
            rec["ivB"] = st.median(ivs) if ivs else None
            rec["ivBw"] = st.median(wing) if wing else None
            rec["n_ivB"], rec["n_wing"] = len(ivs), len(wing)
            # realised vols, all knowable at t
            rec["rv_b15"] = rv(bar_steps, t - 5400, t, 2)[0]
            rec["rv_b3"] = rv(bar_steps, t - 3 * 3600, t, 4)[0]
            rec["rv_b24"] = rv(bar_steps, t - 24 * 3600, t, 24)[0]
            rec["rv_c24"] = rv([s for s in cdl_steps if s[0] <= t], t - 24 * 3600, t, 12)[0]
            rec["rv_c7"] = rv([s for s in cdl_steps if s[0] <= t], t - 7 * 86400, t, 48)[0]
            rec["rv_t15"] = rv(tape_steps, t - 5400, t, 6)[0] if t >= tape[0][0] + 5400 else None
            rec["rv_t3"] = rv(tape_steps, t - 3 * 3600, t, 12)[0] if t >= tape[0][0] + 3 * 3600 else None
            for tag, k in (("h1", 1.0), ("h2", 2.0)):
                w = max(1.5, k * T_h)
                if w < 6.0:
                    v = rv(bar_steps, t - w * 3600, t, max(2, int(0.6 * w * 2)))[0]
                else:
                    v = rv([s for s in cdl_steps if s[0] <= t], t - w * 3600, t, int(0.6 * w))[0]
                rec["rv_" + tag] = v
            FR.append(rec)

    # ---- 2a bucket table of IVs and RVs
    print("## 2. Ladder-implied vol and perp realised vol by time-to-close bucket (kept frames only)\n")
    print("IV (A) = joint least-squares fit of centre and vol to rung mids (>= 3 rungs with spread <= 5c, mid 0.04-0.96, both sides >= 1 contract). "
          "IV (B-all) = frame median of per-rung implied vol with centre = perp ref; IV (B-wing) the same over OTM-YES wings only (strike above ref, mid <= 0.40).")
    print("Realised vols are annualised RMS of 30-min bar steps (b), hourly candle steps (c) and 10-min tape steps (t, 12-24 pair only); each uses only data up to the frame.\n")
    rows = []
    for bk in BUCKET_ORDER:
        sub = [r for r in FR if r["bk"] == bk]
        def med(key):
            xs = [r[key] for r in sub if r[key] is not None]
            return (st.median(xs), len(xs), len({r["grp"] for r in sub if r[key] is not None})) if xs else (None, 0, 0)
        cells = [bk, len(sub), len({r["grp"] for r in sub})]
        for key in ("ivA", "ivB", "ivBw", "rv_b15", "rv_b3", "rv_b24", "rv_c24", "rv_c7", "rv_t15", "rv_t3"):
            m, n, g = med(key)
            cells.append("%s (%d/%d)" % (f3(m), n, g))
        rows.append(cells)
    table(["T bucket", "frames", "settles", "IV A", "IV B-all", "IV B-wing", "RV 1.5h bars", "RV 3h bars", "RV 24h bars", "RV 24h candles", "RV 7d candles", "RV 1.5h tape10", "RV 3h tape10"], rows)
    print("Cells are medians over frames, then (n frames with a value / n settles with a value).  A fit needs >= 3 rungs in band, so the near-close buckets are thin; the counts show it.\n")

    print("### 2a'. Implied over realised, same frames (median of the frame ratio; n frames / settles)\n")
    rows = []
    for bk in BUCKET_ORDER:
        cells = [bk]
        for ivk in ("ivA", "ivB", "ivBw"):
            for rk in ("rv_h1", "rv_c7"):
                xs = [(r[ivk] / r[rk], r["grp"]) for r in FR if r["bk"] == bk and r[ivk] is not None and r[rk]]
                cells.append("%s (%d/%d)" % (f3(st.median(x for x, g in xs)) if xs else "n/a", len(xs), len({g for x, g in xs})))
        rows.append(cells)
    table(["T bucket", "IV A / RV window=T", "IV A / RV 7d", "IV B-all / RV window=T", "IV B-all / RV 7d", "IV B-wing / RV window=T", "IV B-wing / RV 7d"], rows)
    print("RV window=T is the F1 input (trailing RV over a window equal to the time to close, at least 1.5 h).\n")

    print("### 2b. Per-settle medians of IV (A) and IV (B-wing) by bucket (an expiry is the independent unit)\n")
    rows = []
    for g in groups:
        for lab in ("A", "Bw"):
            key = "ivA" if lab == "A" else "ivBw"
            cells = ["%s %s" % (fmt_ev(g), lab)]
            for bk in BUCKET_ORDER:
                xs = [r[key] for r in FR if r["grp"] == g and r["bk"] == bk and r[key] is not None]
                cells.append("%s (n=%d)" % (f3(st.median(xs)) if xs else "n/a", len(xs)))
            rows.append(cells)
    table(["settle / estimator"] + BUCKET_ORDER, rows)
    # within-settle monotonicity: Spearman-like sign of IV vs T
    def spearman(x, y):
        def rank(v):
            o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v)
            for i, j in enumerate(o): r[j] = i
            return r
        rx, ry = rank(x), rank(y); n = len(x)
        mx, my = st.mean(rx), st.mean(ry)
        num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
        den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
        return num / den if den else float("nan")
    rows = []
    for g in groups:
        for lab, key in (("A", "ivA"), ("B-wing", "ivBw"), ("RV 1.5h bars", "rv_b15")):
            xs = [(r["T"], r[key]) for r in FR if r["grp"] == g and r[key] is not None and r["T"] <= 23.0]
            rows.append([fmt_ev(g), lab, len(xs), f3(spearman([a for a, b in xs], [b for a, b in xs])) if len(xs) > 5 else "n/a",
                         f3(np.polyfit([math.log(a) for a, b in xs], [b for a, b in xs], 1)[0]) if len(xs) > 5 else "n/a"])
    print("Within-settle rank correlation, frames with T <= 23 h only (the same range for every settle: the shortest usable history is 23 h), of the quantity with T (positive = the vol FALLS as close approaches) and the OLS slope on ln T (vol units per e-fold of T):\n")
    table(["settle", "quantity", "frames", "Spearman(T, x)", "slope on ln T"], rows)
    pos = defaultdict(list)
    for g in groups:
        for lab, key in (("A", "ivA"), ("B-wing", "ivBw"), ("RV 1.5h bars", "rv_b15")):
            xs = [(r["T"], r[key]) for r in FR if r["grp"] == g and r[key] is not None and r["T"] <= 23.0]
            if len(xs) > 5:
                pos[lab].append(spearman([a for a, b in xs], [b for a, b in xs]))
    print("Settles with a positive Spearman (vol falls toward the close): " + "; ".join("%s %d of %d" % (k, sum(1 for x in v if x > 0), len(v)) for k, v in pos.items()) + ".\n")

    # ---- realised move to the close vs implied
    print("### 2c. Realised log move from the frame to the settle against the vol the ladder (A, centre = fitted c) and the fixed 0.26 imply\n")
    print("S is only known as a bracket from the rung results: S in [k_yes+0.005, k_no+0.005); its mid-point is used (error <= +-1 c = +-0.2%, which is comparable with sigma sqrt(T) inside 1.5 h, so the <1.5h row is contaminated).  z = ln(S/centre)/(sigma sqrt T); the table shows mean z and mean z^2 (1 if the vol is right; mean z^2 well under 1 means the vol was too high).\n")
    rows = []
    gS = {}
    for g in groups:
        evs = [e for e in events if close_of[e] == g]
        ymax = max(src[e][0] for e in evs); nmin = min(src[e][1] for e in evs)
        gS[g] = (ymax + 0.005 + nmin + 0.005) / 2.0
    for bk in BUCKET_ORDER:
        cells = [bk]
        for tag in ("A", "F0", "H1"):
            zs = []
            for r in FR:
                if r["bk"] != bk:
                    continue
                if tag == "A":
                    if r["ivA"] is None:
                        continue
                    s, c = r["ivA"], r["cA"]
                elif tag == "F0":
                    s, c = 0.26, r["ref"]
                else:
                    if r["rv_h1"] is None:
                        continue
                    s, c = min(1.0, max(0.10, r["rv_h1"])), r["ref"]
                zs.append((r["grp"], math.log(gS[r["grp"]] / c) / (s * math.sqrt(r["T_y"]))))
            # equal weight per settle
            byg = defaultdict(list)
            for g, z in zs:
                byg[g].append(z)
            if byg:
                cells.append("z %.2f, z^2 %.2f (%d fr, %d settles)" % (st.mean(st.mean(v) for v in byg.values()), st.mean(st.mean([x * x for x in v]) for v in byg.values()), len(zs), len(byg)))
            else:
                cells.append("n/a")
        rows.append(cells)
    table(["T bucket", "vs ladder fit vol (A)", "vs fixed 0.26", "vs F1 horizon RV"], rows)
    rows = []
    for g in groups:
        cells = [fmt_ev(g), "%.3f" % gS[g]]
        for bk in BUCKET_ORDER:
            rr = [r for r in FR if r["grp"] == g and r["bk"] == bk]
            cells.append("%+.2f%%" % (100 * st.mean(math.log(gS[g] / r["ref"]) for r in rr)) if rr else "n/a")
        rows.append(cells)
    print("One-sidedness: mean ln(S_mid / ref) per settle and bucket (the move still to come). Every settle above the perp ref would be the drift the desk worried about:\n")
    table(["settle", "S bracket mid"] + BUCKET_ORDER, rows)

    # ---- 3. scoring
    ROWS = []
    for r in FR:
        if r["rv_h1"] is None or r["rv_h2"] is None or r["rv_c7"] is None:
            drop["no RV (F1/F2/F3)"] += len(r["rungs"])
            continue
        sig = {"F1": min(1.0, max(0.10, r["rv_h1"])), "F2": min(1.0, max(0.10, r["rv_h2"])), "F3": min(1.0, max(0.10, r["rv_c7"]))}
        for q in r["rungs"]:
            if q["spr"] > 0.1001 or not (0.03 <= q["mid"] <= 0.97):
                continue
            y = outcomes.get((r["ev"], q["K"]))
            if y is None:
                continue
            row = {"ev": r["ev"], "grp": r["grp"], "t": r["t"], "T": r["T"], "bk": r["bk"], "K": q["K"], "y": y, "ref": r["ref"], "mid": q["mid"], "yb": q["yb"], "ya": q["ya"],
                   "p_MID": q["mid"], "p_F0": p_yes(q["K"], r["ref"], 0.26, r["T_y"]), "sF1": sig["F1"], "T_y": r["T_y"],
                   "p_F1": p_yes(q["K"], r["ref"], sig["F1"], r["T_y"]), "p_F2": p_yes(q["K"], r["ref"], sig["F2"], r["T_y"]), "p_F3": p_yes(q["K"], r["ref"], sig["F3"], r["T_y"]), "ivA": r["ivA"], "cA": r["cA"], "sF2": sig["F2"], "sF3": sig["F3"]}
            ROWS.append(row)
    print("## 3. Out-of-sample scoring of rung settlement (leave one settle out)\n")
    print("Scored rung-frames: %d (SCORE set: both sides >= 1 contract, spread <= 10c, mid 0.03-0.97, frames with F1/F2/F3 inputs available; %d frame-events had no F1/F2/F3 input and were not scored by any model)." % (
        len(ROWS), sum(1 for r in FR if r["rv_h1"] is None or r["rv_h2"] is None or r["rv_c7"] is None)))
    print("Rung-frames per settle: " + ", ".join("%s %d" % (fmt_ev(g), sum(1 for x in ROWS if x["grp"] == g)) for g in groups) + "; observed YES share per settle: " + ", ".join("%.2f" % st.mean(x["y"] for x in ROWS if x["grp"] == g) for g in groups) + ".\n")

    def ll(p, y):
        p = clip(p)
        return -(y * math.log(p) + (1 - y) * math.log(1 - p))

    def br(p, y):
        return (clip(p) - y) ** 2

    def prob(row, model, theta=None):
        if model in ("MID", "F0", "F1", "F2", "F3"):
            return clip(row["p_" + model])
        if model == "F0*":
            return clip(p_yes(row["K"], row["ref"], theta, row["T_y"]))
        if model == "F1*":
            return clip(p_yes(row["K"], row["ref"], min(2.0, max(0.02, theta * row["sF1"])), row["T_y"]))

    SIG_GRID = [round(0.10 + 0.02 * i, 2) for i in range(16)]
    S_GRID = [round(0.5 + 0.1 * i, 1) for i in range(16)]

    def fit_theta(model, train_rows, grid):
        best, bl = None, 1e9
        for th in grid:
            byg = defaultdict(list)
            for x in train_rows:
                byg[x["grp"]].append(ll(prob(x, model, th), x["y"]))
            l = st.mean(st.mean(v) for v in byg.values())
            if l < bl:
                best, bl = th, l
        return best

    def loo(fold_of):
        folds = sorted(set(fold_of(x) for x in ROWS))
        preds = {}
        thetas = {}
        for f in folds:
            tr = [x for x in ROWS if fold_of(x) != f]
            thetas[f] = (fit_theta("F0*", tr, SIG_GRID), fit_theta("F1*", tr, S_GRID))
        for i, x in enumerate(ROWS):
            th = thetas[fold_of(x)]
            preds[i] = {"F0*": prob(x, "F0*", th[0]), "F1*": prob(x, "F1*", th[1])}
        return thetas, preds

    MODELS = ["MID", "F0", "F0*", "F1", "F1*", "F2", "F3"]
    thetasG, predsG = loo(lambda x: x["grp"])
    thetasE, predsE = loo(lambda x: x["ev"])
    print("Calibrations chosen with that settle held out (log loss on the other settles, equal weight per settle): ")
    table(["held-out settle", "F0* fixed sigma", "F1* scale s"], [[fmt_ev(g), "%.2f" % thetasG[g][0], "%.1f" % thetasG[g][1]] for g in groups])

    def model_p(i, x, m, preds):
        return preds[i][m] if m in ("F0*", "F1*") else prob(x, m)

    def group_means(model, preds, sel=lambda x: True):
        out = {}
        for g in groups:
            ii = [(i, x) for i, x in enumerate(ROWS) if x["grp"] == g and sel(x)]
            if ii:
                out[g] = (st.mean(br(model_p(i, x, model, preds), x["y"]) for i, x in ii), st.mean(ll(model_p(i, x, model, preds), x["y"]) for i, x in ii), len(ii))
        return out

    print("### 3a. Per held-out settle, all buckets pooled (mean Brier / mean log loss over that settle's rung-frames)\n")
    rows = []
    GM = {m: group_means(m, predsG) for m in MODELS}
    for g in groups:
        rows.append([fmt_ev(g), GM["MID"][g][2]] + ["%.4f / %.4f" % (GM[m][g][0], GM[m][g][1]) for m in MODELS])
    rows.append(["**mean over 4 settles**", ""] + ["%.4f / %.4f" % (st.mean(GM[m][g][0] for g in groups), st.mean(GM[m][g][1] for g in groups)) for m in MODELS])
    table(["settle", "rung-frames"] + MODELS, rows)
    print("MID = ladder mid; F0 = fixed 0.26; F0* = fixed sigma chosen leaving the settle out; F1 = RV over a window = time to close (min 1.5 h), F1* = F1 times a LOO scale; F2 = window 2 x time to close; F3 = 7-day hourly RV (m2 style).\n")

    print("### 3b. Paired differences by settle (negative = the row model is better than the reference), Brier and log loss\n")
    rows = []
    diffs = {}
    for m, ref_m in (("F1", "F0"), ("F1", "MID"), ("F1*", "F0"), ("F1*", "MID"), ("F1*", "F0*"), ("F2", "F0"), ("F2", "MID"), ("F3", "F0"), ("F3", "MID"), ("F0*", "MID"), ("F0", "MID")):
        dB = [GM[m][g][0] - GM[ref_m][g][0] for g in groups]
        dL = [GM[m][g][1] - GM[ref_m][g][1] for g in groups]
        diffs[(m, ref_m)] = (dB, dL)
        rows.append(["%s - %s" % (m, ref_m)] + ["%+.4f" % x for x in dB] + ["%+.4f (%d/4 better)" % (st.mean(dB), sum(1 for x in dB if x < 0))] +
                    ["%+.4f" % x for x in dL] + ["%+.4f (%d/4 better)" % (st.mean(dL), sum(1 for x in dL if x < 0))])
    table(["pair"] + ["dBrier " + fmt_ev(g) for g in groups] + ["mean dBrier"] + ["dLogLoss " + fmt_ev(g) for g in groups] + ["mean dLogLoss"], rows)

    print("### 3c. Per-expiry (5-fold) variant: the 12-24 D and W are folds of their own, so each one's calibration saw its twin's settle (leaky; shown for the 'leave one expiry out' wording only)\n")
    evs_sorted = sorted(events, key=lambda e: close_of[e])
    def ev_means(model, preds):
        out = {}
        for e in evs_sorted:
            ii = [(i, x) for i, x in enumerate(ROWS) if x["ev"] == e]
            out[e] = (st.mean(br(model_p(i, x, model, preds), x["y"]) for i, x in ii), st.mean(ll(model_p(i, x, model, preds), x["y"]) for i, x in ii))
        return out
    EM = {m: ev_means(m, predsE) for m in MODELS}
    table(["expiry"] + MODELS, [[e[2:]] + ["%.4f / %.4f" % EM[m][e] for m in MODELS] for e in evs_sorted] +
          [["mean over 5"] + ["%.4f / %.4f" % (st.mean(EM[m][e][0] for e in evs_sorted), st.mean(EM[m][e][1] for e in evs_sorted)) for m in MODELS]])

    print("### 3d. By time-to-close bucket (rung-frames pooled over the LOO predictions, equal weight per settle inside the bucket; Brier / log loss; n rung-frames, settles)\n")
    rows = []
    for bk in BUCKET_ORDER:
        sel = lambda x, bk=bk: x["bk"] == bk
        gm = {m: group_means(m, predsG, sel) for m in MODELS}
        gs = sorted(gm["MID"])
        n = sum(gm["MID"][g][2] for g in gs)
        rows.append([bk, n, len(gs)] + ["%.4f / %.4f" % (st.mean(gm[m][g][0] for g in gs), st.mean(gm[m][g][1] for g in gs)) for m in MODELS])
    table(["bucket", "rung-frames", "settles"] + MODELS, rows)

    # richness of F0 / F1 on OTM wings
    print("### 3e. Is the fixed 0.26 fair rich on OTM-YES rungs?  mean(model - outcome) on rungs with strike above the perp ref (positive = model overprices YES), per bucket, equal weight per settle\n")
    rows = []
    for bk in BUCKET_ORDER:
        cells = [bk]
        sub = [x for x in ROWS if x["bk"] == bk and x["K"] + 0.005 > x["ref"]]
        byg = defaultdict(list)
        for x in sub:
            byg[x["grp"]].append(x)
        cells += [len(sub), len(byg)]
        for m in ("MID", "F0", "F1", "F3"):
            if byg:
                v = [st.mean(x["p_" + m] - x["y"] for x in xs) for xs in byg.values()]
                cells.append("%+.3f (%d/%d settles > 0)" % (st.mean(v), sum(1 for a in v if a > 0), len(v)))
            else:
                cells.append("n/a")
        cells.append("%.3f" % st.mean(x["y"] for x in sub) if sub else "n/a")
        rows.append(cells)
    table(["bucket", "OTM rung-frames", "settles", "MID - y", "F0 (0.26) - y", "F1 - y", "F3 (7d) - y", "YES share"], rows)

    print("### 3g. Centre-matched control (removes the ladder-centre / settlement-basis and one-sided drift from the comparison)\n")
    print("Only rung-frames whose frame has a joint fit (A).  Every model here is centred on the ladder's OWN fitted centre c_A instead of the perp ref, so the only thing that differs is the vol: FIT = the fitted ladder vol itself (a smooth version of the mid), F0c = 0.26, F1c = horizon RV, F2c = 2T-window RV, F3c = 7d RV.  Mean Brier / log loss, equal weight per settle (no calibration, so no fold needed).\n")
    CM = ["FIT", "F0c", "F1c", "F2c", "F3c"]
    def cprob(x, m):
        c = x["cA"]
        sg = {"FIT": x["ivA"], "F0c": 0.26, "F1c": x["sF1"], "F2c": x["sF2"], "F3c": x["sF3"]}[m]
        return clip(p_yes(x["K"], c, sg, x["T_y"]))
    sub = [x for x in ROWS if x["ivA"] is not None]
    def cg(sel):
        out = {}
        for g in groups:
            xs = [x for x in sub if x["grp"] == g and sel(x)]
            if xs:
                out[g] = {m: (st.mean(br(cprob(x, m), x["y"]) for x in xs), st.mean(ll(cprob(x, m), x["y"]) for x in xs)) for m in CM}
                out[g]["n"] = len(xs)
        return out
    rows = []
    allg = cg(lambda x: True)
    for g in groups:
        if g in allg:
            rows.append([fmt_ev(g), allg[g]["n"]] + ["%.4f / %.4f" % allg[g][m] for m in CM])
    rows.append(["mean over %d settles" % len(allg), sum(allg[g]["n"] for g in allg)] + ["%.4f / %.4f" % (st.mean(allg[g][m][0] for g in allg), st.mean(allg[g][m][1] for g in allg)) for m in CM])
    table(["settle", "rung-frames"] + CM, rows)
    rows = []
    for bk in BUCKET_ORDER:
        bg = cg(lambda x, bk=bk: x["bk"] == bk)
        if bg:
            rows.append([bk, sum(bg[g]["n"] for g in bg), len(bg)] + ["%.4f / %.4f" % (st.mean(bg[g][m][0] for g in bg), st.mean(bg[g][m][1] for g in bg)) for m in CM])
        else:
            rows.append([bk, 0, 0] + ["n/a"] * len(CM))
    table(["bucket", "rung-frames", "settles"] + CM, rows)
    cdiffs = {}
    for m in ("F1c", "F2c", "F0c", "F3c"):
        dL = [allg[g][m][1] - allg[g]["FIT"][1] for g in allg]
        dB = [allg[g][m][0] - allg[g]["FIT"][0] for g in allg]
        cdiffs[m] = (dB, dL)
        print("%s - FIT per settle (dBrier, dLogLoss): %s; mean %+.4f / %+.4f; settles where %s is better (log loss): %d of %d." % (
            m, "; ".join("%+.4f / %+.4f" % (a, b) for a, b in zip(dB, dL)), st.mean(dB), st.mean(dL), m, sum(1 for x in dL if x < 0), len(dL)))
    print("The three settles that predate the 12-24 pre-registration (D21, D22, D23; the horizon-vol idea was raised after seeing the 12-24 ladders, so 12-24 is not out-of-sample for the hypothesis): F1c - FIT log loss %s, F1 - F0 log loss %s, F1 - MID log loss %s.\n" % (
        ", ".join("%+.4f" % x for x in cdiffs["F1c"][1][:3]), ", ".join("%+.4f" % x for x in diffs[("F1", "F0")][1][:3]), ", ".join("%+.4f" % x for x in diffs[("F1", "MID")][1][:3])))

    # required n
    print("### 3f. What it would take to decide (paired, per settle)\n")
    import datetime as _dt
    def nth_settle_date(k):
        """date of the k-th FUTURE settle assuming one independent settle per Mon-Thu from 2026-12-28 (D ladders Mon-Thu, W twin on Thu), skipping 2027-01-18 and 2027-02-15"""
        d, n = _dt.date(2026, 12, 28), 0
        while True:
            if d.weekday() <= 3 and d not in (_dt.date(2027, 1, 18), _dt.date(2027, 2, 15)):
                n += 1
                if n == k:
                    return d
            d += _dt.timedelta(days=1)
    rows = []
    cand = [(("%s - %s" % (m, rm)), dB, dL) for (m, rm), (dB, dL) in diffs.items() if (m, rm) in (("F1*", "F0"), ("F1*", "MID"), ("F1", "F0"), ("F1", "MID"), ("F3", "F0"), ("F2", "F0"))]
    cand += [("%s - FIT (centre-matched)" % m, cdiffs[m][0], cdiffs[m][1]) for m in ("F1c", "F2c", "F3c", "F0c")]
    for lab_pair, dB, dL in cand:
        for lab, d in (("logloss", dL), ("Brier", dB)):
            mu, sd = st.mean(d), st.stdev(d)
            n_req = ((1.645 + 0.842) * sd / abs(mu)) ** 2 if mu else float("inf")
            need = max(8, math.ceil(n_req + 1)) if n_req < 1e6 else None  # floor of 8 settles (the desk's own bar): a sd from 4 points is itself noisy
            more = max(0, need - len(d)) if need else None
            rows.append([lab_pair, lab, "%+.4f" % mu, "%.4f" % sd, "%.2f" % (mu / (sd / math.sqrt(len(d)))) if sd else "n/a", "%.3f" % tdist.cdf(mu / (sd / math.sqrt(len(d))), len(d) - 1) if sd else "n/a", need if need else "inf",
                         ("%d more, last on %s" % (more, nth_settle_date(more)) if more else "0") if need and more is not None and more < 400 else "not reachable in 2027"])
    table(["pair", "loss", "mean diff", "sd across 4 settles", "paired t (3 df)", "one-sided p of that t", "settles needed in total (one-sided 5%, power 80%, plus 1 for the t, floor 8)", "more settles / date if one settle per Mon-Thu from 12-28"], rows)
    print("With 4 independent settles the best possible exact one-sided sign test is p = 0.5^4 = 0.0625, so no outcome of this sample can reach 5% on a sign test; the paired t has 3 degrees of freedom (one-sided 5% critical value 2.353).\n")

    # ---- 4. taker edge
    print("## 4. Taker edge after the half-spread and the exact fee, by bucket\n")
    print("Buy YES at the ask, or buy NO at 1 - bid, 100 contracts per order, fee ceil(0.07*q*p*(1-p)) to the cent on the order (engine/fees.py), no maker fills.  Net = settle payoff - price - fee per contract.  Rung-frames overlap in time (30 min apart) and share one outcome per rung, so the counts are rung-frames and the columns 'settles' and '+' (settles with a positive mean) say how much independent information there is.\n")
    def pnl(x, side, q=100):
        if side == "YES":
            p = x["ya"]; g = x["y"] - p
        else:
            p = 1.0 - x["yb"]; g = (1 - x["y"]) - p
        return g - fee_total(q, p) / q

    def agg(sel, side, q=100):
        sub = [x for x in ROWS if sel(x)]
        byg = defaultdict(list)
        for x in sub:
            byg[x["grp"]].append(pnl(x, side, q))
        if not sub:
            return None
        gm = [st.mean(v) for v in byg.values()]
        return (len(sub), len(byg), st.mean(gm), sum(1 for a in gm if a > 0), st.mean(x for v in byg.values() for x in v))

    rows = []
    for bk in BUCKET_ORDER:
        for cls, f in (("OTM-YES rungs (K+0.005 > ref)", lambda x: x["K"] + 0.005 > x["ref"]), ("ITM-YES rungs", lambda x: x["K"] + 0.005 <= x["ref"])):
            sel = lambda x, bk=bk, f=f: x["bk"] == bk and f(x)
            sub = [x for x in ROWS if sel(x)]
            if not sub:
                rows.append([bk, cls, 0, 0, "", "", "", "", ""]); continue
            hs = st.mean((x["ya"] - x["yb"]) / 2 for x in sub)
            rich = st.mean(x["mid"] - x["y"] for x in sub)
            a_no, a_yes = agg(sel, "NO"), agg(sel, "YES")
            rows.append([bk, cls, len(sub), a_no[1], "%.3f" % hs, "%+.3f" % rich,
                         "%+.3f (%d/%d +)" % (a_no[2], a_no[3], a_no[1]), "%+.3f (%d/%d +)" % (a_yes[2], a_yes[3], a_yes[1]),
                         "%+.3f / %+.3f" % (st.mean(pnl(x, "NO", 1) for x in sub), st.mean(pnl(x, "YES", 1) for x in sub))])
    table(["bucket", "rung class", "rung-frames", "settles", "mean half-spread", "mean (mid - y)", "net buy-NO @q=100 (settle-weighted)", "net buy-YES @q=100", "pooled net @q=1: NO / YES"], rows)
    print("'mean (mid - y)' is the gross overpricing of YES by the market itself (positive = YES rich), before spread and fee; buy-NO nets it against the half-spread (already inside the ask) and the fee.\n")

    print("### 4b. Model-signalled taker trades against a no-signal placebo (enter only if model fair - price - fee >= theta; same costs)\n")
    print("Each cell: rung-frames traded / settles with a trade: mean net per contract (settles with a positive mean).  'all in-band' is the placebo: take every scored rung in the bucket with no signal.  Because every settle so far finished above most strikes, a buy-YES placebo wins too; only the gap to the placebo could be a signal, and with 4 settles that gap is not testable.\n")
    def cell(sel, side):
        a = agg(sel, side)
        return "n/a" if a is None else "%d / %d: %+.3f (%d +)" % (a[0], a[1], a[2], a[3])
    def sigsel(key, side, theta, bk, cls):
        def f(x):
            if x["bk"] != bk or not cls(x):
                return False
            if side == "YES":
                return x[key] - x["ya"] - fee_total(100, x["ya"]) / 100 >= theta
            return (1 - x[key]) - (1 - x["yb"]) - fee_total(100, 1 - x["yb"]) / 100 >= theta
        return f
    for cname, cls in (("OTM-YES rungs only (strike + 0.005 above the perp ref)", lambda x: x["K"] + 0.005 > x["ref"]), ("all scored rungs", lambda x: True)):
        for side in ("YES", "NO"):
            print("**%s, buy %s**\n" % (cname, side))
            rows = []
            for bk in BUCKET_ORDER:
                cells = [bk, cell(lambda x, bk=bk, cls=cls: x["bk"] == bk and cls(x), side)]
                for key, theta in (("p_F0", 0.0), ("p_F0", 0.03), ("p_F1", 0.0), ("p_F1", 0.03), ("p_F3", 0.0), ("p_F3", 0.03)):
                    cells.append(cell(sigsel(key, side, theta, bk, cls), side))
                rows.append(cells)
            table(["bucket", "all in-band (placebo)", "F0 0.26, theta 0", "F0, theta 3c", "F1 horizon RV, theta 0", "F1, theta 3c", "F3 7d RV, theta 0", "F3, theta 3c"], rows)

    # ---- 5. frame accounting for the scored sets
    print("## 5. Accounting\n")
    print("Kept frame-events %d; with an IV (A) fit %d; with a B-all IV %d; with a B-wing IV %d; with F1/F2/F3 inputs %d." % (
        len(FR), sum(1 for r in FR if r["ivA"] is not None), sum(1 for r in FR if r["ivB"] is not None), sum(1 for r in FR if r["ivBw"] is not None), sum(1 for r in FR if r["rv_h1"] is not None and r["rv_h2"] is not None and r["rv_c7"] is not None)))
    print("Frame-events dropped: %d (perp closed) + %d (Thursday freeze) = %d of %d raw." % (tot["closed"], tot["freeze"], tot["closed"] + tot["freeze"], tot["raw"]))
    print("RV window availability (kept frame-events with a value): " + ", ".join("%s %d" % (k, sum(1 for r in FR if r[k] is not None)) for k in ("rv_b15", "rv_b3", "rv_b24", "rv_c24", "rv_c7", "rv_t15", "rv_t3", "rv_h1", "rv_h2")) + ".")
    fl = [r for r in FR if r["rv_h1"] is not None]
    print("F1 sigma at the 0.10 floor on %d of %d frame-events (by bucket: %s); F1 sigma above 0.40 on %d." % (sum(1 for r in fl if r["rv_h1"] < 0.10), len(fl),
          ", ".join("%s %d/%d" % (bk, sum(1 for r in fl if r["bk"] == bk and r["rv_h1"] < 0.10), sum(1 for r in fl if r["bk"] == bk)) for bk in BUCKET_ORDER), sum(1 for r in fl if r["rv_h1"] > 0.40)))
    fits = [r for r in FR if r["ivA"] is not None]
    print("Joint-fit residual rms over rung mids: median %.4f, p90 %.4f; fitted centre minus ref (c): median %+.1f c, share with delta at the +-1%% bound %.3f." % (
        st.median(r["rmsA"] for r in fits), q_([r["rmsA"] for r in fits], 0.9), 100 * st.median(r["cA"] - r["ref"] for r in fits), sum(1 for r in fits if abs(math.log(r["cA"] / r["ref"])) > 0.0099) / len(fits)))

    # ---- 6. reproduction check of the 12-24 17:20Z frozen forecast note (p7-d24-prereg-2026-12-24.md)
    print("\n## 6. Reproduction check of the realised vols quoted in the 12-24 17:20Z pre-registration (tape, 10-min steps, at 17:19:52Z)\n")
    t0 = 1798132792.0
    nofreeze = steps_from(T10_PTS, 600.0, use_freeze=False)
    rows = []
    for w in (1.5, 3, 6, 12, 24):
        a, na = rv(tape_steps, t0 - w * 3600, t0, 1)
        b, nb = rv(nofreeze, t0 - w * 3600, t0, 1)
        rows.append(["%g h" % w, "%s (%d steps)" % (f3(a), na), "%s (%d steps)" % (f3(b), nb)])
    table(["window", "this script (Thursday freeze steps excluded)", "same without the freeze exclusion (the pre-registration's convention)"], rows)
    print("The pre-registration quoted 0.115 (8 steps), 0.261 (17), 0.295 (34), 0.257 (69), 0.226 (139) for the same windows.")

    # ---- 7. tape ref at the 12-24 close (for the basis files; the tape rolls over 24 h, these rows age out from about 12-25 03:27Z + 15 h)
    cl = max(close_of.values())
    rowsT = [r for r in tape if r[0] <= cl]
    last = rowsT[-1]
    win = [r[4] for r in tape if cl - 480 <= r[0] <= cl + 120 and r[4]]
    print("\n## 7. Tape ref at the 12-24 close (%s)\n" % fmt_ev(cl))
    print("Last tape row with ts <= close: %s ref %.4f (%.0f s before the close); min/max ref over close-8min..close+2min: %.4f / %.4f (%d rows).  Settle bracket from the rung results: [%.3f, %.3f)." % (
        utc(last[0]).strftime("%H:%M:%SZ"), last[4], cl - last[0], min(win), max(win), len(win), max(src[e][0] for e in events if close_of[e] == cl) + 0.005, min(src[e][1] for e in events if close_of[e] == cl) + 0.005))


if __name__ == "__main__":
    main()
