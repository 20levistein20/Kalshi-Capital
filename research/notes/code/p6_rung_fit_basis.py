#!/usr/bin/env python3
"""P6 quant: rung-implied level L* of the KXGOLDD daily ladder vs the gold perp ref / mid, per close and horizon,
sign stability, the settlement-implied bound, and a pre-registered ABSTAIN-RULE test for bot P6-03
(strategies/p6_metals/p6_gold_ladder_fair_m1.py).

READ-ONLY. Reads only data/snaps/*/*.json.gz, data/cache/perp_candles.json, data/meta/{settled,perp_tape,perp_bars}.json,
data/episodes/*/settlement.json and (sanity anchor only) data/accounts/P6-03.json `notes`. Writes nothing; prints markdown.
Reuses helpers (closure clock, p_above, snapshot loader, fit_level, settlement-interval functions) from
research/notes/code/p6_gold_settlement_basis.py (must sit in the same directory).

Rerun (repo root; numpy + scipy; deterministic; about 1 min):
    bash scripts/sync_data.sh                                   # refresh data/ first (read-only mirror of the data branch)
    python3 research/notes/code/p6_rung_fit_basis.py            # ledger only (settled.json + episodes/*/settlement.json)
    python3 research/notes/code/p6_rung_fit_basis.py \\
        --extra-result K:KXGOLDD-26DEC2117-T3628=0 \\
        --extra-result K:KXGOLDD-26DEC2217-T3590=1 --extra-result K:KXGOLDD-26DEC2217-T3600=0 \\
        --extra-result K:KXGOLDD-26DEC2317-T3619=1 --extra-result K:KXGOLDD-26DEC2317-T3629=0
        # adds results that are NOT in the ledger (read on 2026-12-24 14:31Z from the public Kalshi get_market tool, field
        # `result`, status finalized). Every such input is printed with an EXTERNAL provenance flag. No outcome is hard-coded.
The output depends on the data/ snapshot: new frames / closes change the numbers (the 12-24 close is partial until it settles).

Definitions (all fixed BEFORE looking at outcomes; thresholds are not tuned):
  * Frames: the 30-min ledger snapshots. For a close C and horizon h in {6,3,2,1,0.5} h, the frame is the one whose ts is
    nearest to C - h*3600 within +-900 s (earlier on a tie); hours to close are recomputed from the frame ts, in TRADING hours
    (bot's closed_seconds, weekend Fri 22:00 - Sun 23:00 UTC removed). Only frames with ts < C and ts <= last frame are used;
    a close later than the last frame is labelled PARTIAL.
  * Level units: underlying = price / cs, cs = 0.001 (ref 3.6378 -> $3,637.8). perp ref = frame perps P:KXGOLDPERP ref;
    perp mid = (bid+ask)/2 of the same frame.
  * Vol = bot's vol_est: hourly candle closes (data/cache/perp_candles.json, ts = candle END, no candle later than the frame ts),
    stitched with the engine's own hourly-mark bars (data/meta/perp_bars.json) only beyond the last candle (as ctx.perp_hist does),
    consecutive 1 h steps within 7 d of the last bar, closure steps dropped, rv = sqrt(sum r^2 / span * YEAR_S), span >= 60 h,
    vol = max(0.12, 0.5*rv + 0.5*0.15).
  * Fit: zero-drift lognormal P(S_T > K) = Phi((ln(L/K) - sd^2/2)/sd), sd = vol*sqrt(h_trading/8760); least squares on MID prices
    ((yb+ya)/2) of two-sided rungs (yb and ya both quoted, ya >= yb) of the close's event with |ln(K/ref)| <= 3 sd.
    A5 = all such rungs, required n >= 5. R3 = the 3 such rungs nearest to ref (the desk's '3-rung variant'), required n >= 3.
    rmse in cents of probability. d_ref = L* - ref, d_mid = L* - perp mid (dollars).
  * Settlement: S* in (lo, hi]: lo = highest settled-YES strike, hi = lowest settled-NO strike (YES at K <=> S* > K, rounded to 2 dp).
    Because rungs are $10 apart and (lo, hi] has width $10, monotonicity then fixes every other rung's outcome (K <= lo YES,
    K >= hi NO); that inference is flagged in the output.
  * Entries: the bot's own rule, taker side only (maker bids are NOT modelled): per rung and side Y/N, ask in [0.04, 0.96],
    cost = ask + fee/100 with fee on a 100-lot = ceil(7*p*(1-p)*100 - eps)/100 (engine/fees.py), fair_c = min over vol in
    {v*0.7, v, v*1.3} of fair YES (Y) or 1 - max (N), edge = fair_c - cost >= 0.05, only if the perp spread <= 12 bps and
    trade time to close >= 0.75 h (so the 0.5 h frames can never carry an entry). Sizing / Kelly caps are ignored (signals, not fills).
    Pay-off per contract = outcome - cost (settlement pays 1 or 0, no settlement fee).
  * Abstain rule (pre-registered by the request): block every entry in a frame when a fit exists and |L* - ref| > T, T = $2 (and one
    alternative T = $1). If no fit exists (too few rungs) the rule cannot fire and nothing is blocked. Computed for A5 and R3.
"""
import argparse
import bisect
import calendar
import time
import glob
import json
import math
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402
from scipy.optimize import minimize_scalar  # noqa: E402
from scipy.special import ndtr  # noqa: E402
import p6_gold_settlement_basis as B  # noqa: E402  (reused helpers)

ROOT = B.ROOT
CS = B.CS
PERP = B.PERP
SERIES = B.SERIES
YEAR_S = 365.0 * 86400.0
HORIZONS = [6.0, 3.0, 2.0, 1.0, 0.5]
SNAP_TOL = 900.0
P = dict(edge_min=0.05, edge_floor=0.04, vol_floor=0.12, vol_long=0.15, vol_blend=0.5, vol_bump=0.30, min_hours=0.75, px_lo=0.04, px_hi=0.96,
         max_perp_bps=12.0)
THRESH = [2.0, 1.0]


# --------------------------------------------------------------------------- bot replicas (copied logic, see header)
def closed_seconds(a, b):
    """verbatim from the bot: seconds in [a, b] when the perp is shut (Fri 22:00 to Sun 23:00 UTC)."""
    if b <= a:
        return 0.0
    wk = 7 * 86400.0
    mon0 = 4 * 86400.0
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


def vol_est_at(candles, bars, T):
    """bot's vol_est evaluated on the series the bot would have: candle closes with ts <= T, then hourly-mark bars after them."""
    s = [(r[0], r[4] / CS) for r in candles if r[4] is not None and r[0] <= T]
    if not s:
        return None, None
    last = s[-1][0]
    s += [(r[0], r[1] / CS) for r in bars if r[0] > last + 3500 and r[1] is not None and int(r[0]) % 3600 == 0 and r[0] <= T]
    t_end = s[-1][0]
    acc = span = 0.0
    for (t0, a), (t1, b) in zip(s, s[1:]):
        if t1 - t0 != 3600 or t1 < t_end - 7 * 86400 or not (a and b and a > 0 and b > 0):
            continue
        if closed_seconds(t0, t1) > 0:
            continue
        acc += math.log(b / a) ** 2
        span += 3600.0
    if span < 60 * 3600:
        return None, None
    rv = math.sqrt(acc / span * YEAR_S)
    return max(P["vol_floor"], P["vol_blend"] * rv + (1 - P["vol_blend"]) * P["vol_long"]), rv


def fee100(px):
    raw = 0.07 * 100 * max(0.0, px * (1 - px))
    return math.ceil(raw * 100.0 - 1e-9) / 100.0 / 100.0 if raw > 0 else 0.0


def cost_per(px):
    return px + fee100(px)


def entries_of(rungs_all, ref_u, vol, trade_s, perp_bps):
    """every taker candidate (rung, side) the bot would price on one frame (ask inside [0.04, 0.96], perp spread and min-hours gates
    passed), with its edge = fair_c - cost; callers keep edge >= emin. rungs_all: list of market dicts for ONE close."""
    if perp_bps > P["max_perp_bps"] or trade_s < P["min_hours"] * 3600.0:
        return []
    t_y = trade_s / YEAR_S
    v_lo, v_hi = vol * (1 - P["vol_bump"]), vol * (1 + P["vol_bump"])
    out = []
    for m in rungs_all:
        K = m["strike"]["floor"]
        p0 = B.p_above(ref_u, K, trade_s / 3600.0, vol)
        pv = [B.p_above(ref_u, K, trade_s / 3600.0, v) for v in (v_lo, v_hi)]
        p_lo, p_hi = min(pv + [p0]), max(pv + [p0])
        for side, ask, fair_c in (("Y", m.get("ya"), p_lo), ("N", m.get("na"), 1.0 - p_hi)):
            if ask is None or not (P["px_lo"] <= ask <= P["px_hi"]):
                continue
            c = cost_per(ask)
            out.append(dict(K=K, side=side, ask=ask, cost=c, edge=fair_c - c, fair=fair_c, mid_id=m["id"]))
    return out


# --------------------------------------------------------------------------- selection and fits
def qualifying(frame, close, ref_u, sd):
    out = []
    for m in frame["markets"]:
        if m.get("series") != SERIES or m.get("close") != close or (m.get("strike") or {}).get("type") != "greater":
            continue
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or ya < yb:
            continue
        K = m["strike"]["floor"]
        if abs(math.log(K / ref_u)) <= 3 * sd:
            out.append((K, (yb + ya) / 2.0, yb, ya))
    return sorted(out)


def fit_level_fast(rungs, hours, vol, centre):
    """same algorithm as B.fit_level (601-point grid over +-3 % then bounded refinement), vectorised with ndtr. B.fit_level is
    the reference; main() asserts the two agree on the horizon-grid frames."""
    K = np.array([r[0] for r in rungs])
    Pm = np.array([r[1] for r in rungs])
    sd = vol * math.sqrt(hours / B.HRS_YR)

    def sse(L):
        return float(np.sum((ndtr((np.log(L / K) - 0.5 * sd * sd) / sd) - Pm) ** 2))
    grid = np.linspace(centre * 0.97, centre * 1.03, 601)
    G = ndtr((np.log(grid[:, None] / K[None, :]) - 0.5 * sd * sd) / sd)
    g = grid[int(np.argmin(np.sum((G - Pm[None, :]) ** 2, axis=1)))]
    res = minimize_scalar(sse, bounds=(g - 0.0001 * centre * 5, g + 0.0001 * centre * 5), method="bounded", options={"xatol": 1e-6})
    return float(res.x), math.sqrt(res.fun / len(K))


def fit(rungs, hours, vol, ref_u, nmin, nearest=None):
    r = rungs
    if nearest:
        r = sorted(rungs, key=lambda x: (abs(math.log(x[0] / ref_u)), x[0]))[:nearest]
        r = sorted(r)
    if len(r) < nmin:
        return None
    L, rmse = fit_level_fast(r, hours, vol, ref_u)
    return dict(L=L, rmse_c=rmse * 100.0, n=len(r))


def pick_frame(frames, tss, T, last_ts, close):
    i = bisect.bisect_left(tss, T)
    cands = [j for j in (i - 1, i) if 0 <= j < len(frames)]
    cands = [j for j in cands if abs(tss[j] - T) <= SNAP_TOL and tss[j] < close and tss[j] <= last_ts]
    if not cands:
        return None
    return frames[min(cands, key=lambda j: (abs(tss[j] - T), tss[j]))]


def stats(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return ["0", "-", "-", "-", "-", "-"]
    return [str(len(xs)), "%.2f" % statistics.median(xs), "%.2f" % statistics.mean(xs),
            "%.2f" % statistics.stdev(xs) if len(xs) > 1 else "n/a", "%.0f%%" % (100.0 * sum(1 for x in xs if x > 0) / len(xs)),
            "%d/%d" % (sum(1 for x in xs if x > 0), len(xs))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extra-result", action="append", default=[], help="K:KXGOLDD-...-T<strike>=0|1 (provenance flagged EXTERNAL)")
    a = ap.parse_args()

    frames = B.load_frames()
    tss = [f["ts"] for f in frames]
    last_ts = frames[-1]["ts"]
    candles = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"][PERP]
    bars = json.load(open(ROOT / "data/meta/perp_bars.json"))[PERP]
    tape = json.load(open(ROOT / "data/meta/perp_tape.json"))[PERP]
    res_all, src = B.settled_results(a.extra_result)
    res_ledger = {k: v for k, v in res_all.items() if not src[k].startswith("EXTERNAL")}
    res = res_all
    variant = "ledger + external results" if a.extra_result else "ledger only"

    print("# p6_rung_fit_basis output (every number below is printed by this script)\n")
    print("Inputs: %d frames %s to %s UTC (last frame ts = the 'now' used: no later frame exists); hourly candles %d rows, last ts %s UTC; "
          "perp_bars %d rows to %s UTC; perp tape %d rows %s to %s UTC. Settlement variant used for sections 4-5: **%s**.\n" % (
              len(frames), B.utc(frames[0]["ts"], "%m-%d %H:%M"), B.utc(last_ts, "%m-%d %H:%M"), len(candles),
              B.utc(candles[-1][0], "%m-%d %H:%M"), len(bars), B.utc(bars[-1][0], "%m-%d %H:%M"), len(tape), B.utc(tape[0][0], "%m-%d %H:%M"),
              B.utc(tape[-1][0], "%m-%d %H:%M"), variant))

    # ------------------------------------------------------------------ closes
    closes = {}
    for fr in frames:
        for m in fr["markets"]:
            if m.get("series") == SERIES:
                closes.setdefault(m["close"], m["event"])
    closes = dict(sorted(closes.items()))
    partial = {c: c > last_ts for c in closes}
    print("## 0. Closes and settlement inputs\n")
    B.table(["close (UTC)", "event", "status"], [[B.utc(c, "%Y-%m-%d %H:%M"), ev, "PARTIAL (close after the last frame; unsettled)" if partial[c] else "closed"]
                                                 for c, ev in closes.items()])
    print("Settled KXGOLDD rungs known (`%d`):\n" % len(res))
    B.table(["market", "result (1=YES)", "source"], [[k, "%d" % v, src[k]] for k, v in sorted(res.items())])

    # ------------------------------------------------------------------ sanity anchor: bot's own logged vol at the last frame
    try:
        note = json.load(open(ROOT / "data/accounts/P6-03.json"))["notes"][0]
        mm = re.match(r"gold ([\d.]+) vol ([\d.]+) rungs (\d+)", note)
        v_last, rv_last = vol_est_at(candles, bars, last_ts)
        pf = B.perp_of(frames[-1])
        print("Sanity anchor (P6-03 account notes, read-only): bot's last logged line `%s`; this script's vol at the last frame (ts %s) = %.3f, "
              "ref %.1f. (Logged `rungs %s` counts the bot's whole KXGOLDD view, the snapshot holds %d KXGOLDD rungs: not comparable.)\n" % (
                  note, B.utc(last_ts, "%m-%d %H:%M:%S"), v_last, pf["ref"], mm.group(3) if mm else "?",
                  sum(1 for m in frames[-1]["markets"] if m.get("series") == SERIES)))
    except Exception as e:  # noqa
        print("Sanity anchor unavailable: %s\n" % e)

    # ------------------------------------------------------------------ frame table
    jobs = []  # (close, label, T)
    for c in closes:
        for h in HORIZONS:
            jobs.append((c, "%g h" % h, c - h * 3600.0))
    recs = []
    missing = []
    for c, lab, T in jobs:
        fr = pick_frame(frames, tss, T, last_ts, c)
        if fr is None:
            missing.append((c, lab))
            continue
        recs.append(build(fr, c, lab, closes[c], candles, bars))
    chk = [abs(fit_level_fast(r["q_rungs"], r["h_trd"], r["vol"], r["ref"])[0] - B.fit_level(r["q_rungs"], r["h_trd"], r["vol"], r["ref"])[0])
           for r in recs if r["vol"] and len(r["q_rungs"]) >= 3]
    print("Implementation check: vectorised fit vs the reused B.fit_level on %d horizon-grid frames, max |L* difference| = $%.6f.\n" % (len(chk), max(chk)))
    # the desk's two round-trip times and the latest frame of the partial close (diagnostic rows, excluded from pooled stats)
    diag = []
    for md, lab, hhmm in (("12-22", "RT1 12-22 09:02Z", "2026-12-22 09:02"), ("12-23", "RT2 12-23 19:49Z", "2026-12-23 19:49")):
        c = closes_at(closes, md)
        T = float(calendar.timegm(time.strptime(hhmm, "%Y-%m-%d %H:%M")))
        if c is None:
            continue
        fr = pick_frame(frames, tss, T, last_ts, c)
        if fr is not None:
            diag.append(build(fr, c, lab, closes[c], candles, bars))
    cl_open = [c for c in closes if partial[c]]
    for c in cl_open:
        fr = frames[-1]
        if fr["ts"] < c:
            diag.append(build(fr, c, "latest frame", closes[c], candles, bars))

    print("## 1. Rung-implied level L* vs perp ref / mid\n")
    print("Frame = nearest 30-min snapshot to close - h (+-15 min), hours to close are trading hours at the frame's own ts. `q` = number of "
          "two-sided rungs within 3 sd of ref (the A5 set; needs >= 5). A5 = fit on all q rungs; R3 = fit on the 3 nearest-to-ref of them. "
          "rmse in cents. `-` = fit not available. Missing frames (no snapshot within 15 min): %s.\n" % (
              ", ".join("%s %s" % (B.utc(c, "%m-%d"), l) for c, l in missing) or "none"))
    hdr = ["close", "h", "frame ts", "h_trd", "vol", "ref $", "mid $", "mid-ref", "q", "A5 L*", "A5 rmse c", "A5 L*-ref", "A5 L*-mid",
           "R3 L*", "R3 rmse c", "R3 L*-ref", "R3 L*-mid", "entries"]

    def row(r):
        f5, f3 = r["A5"], r["R3"]
        return [B.utc(r["close"], "%m-%d") + ("*" if partial[r["close"]] else ""), r["lab"], B.utc(r["ts"], "%m-%d %H:%M"), "%.2f" % r["h_trd"],
                "%.3f" % r["vol"] if r["vol"] else "n/a", "%.1f" % r["ref"], "%.1f" % r["mid"], "%.2f" % (r["mid"] - r["ref"]), r["q"],
                "%.1f" % f5["L"] if f5 else "-", "%.2f" % f5["rmse_c"] if f5 else "-", "%+.2f" % (f5["L"] - r["ref"]) if f5 else "-",
                "%+.2f" % (f5["L"] - r["mid"]) if f5 else "-",
                "%.1f" % f3["L"] if f3 else "-", "%.2f" % f3["rmse_c"] if f3 else "-", "%+.2f" % (f3["L"] - r["ref"]) if f3 else "-",
                "%+.2f" % (f3["L"] - r["mid"]) if f3 else "-", sum(1 for e in r["entries"] if e["edge"] >= P["edge_min"])]

    B.table(hdr, [row(r) for r in recs])
    print("`*` = PARTIAL close (12-24 18:45Z, unsettled at the last frame).\n")
    print("Diagnostic rows (NOT in any pooled statistic below: off the horizon grid). RT1/RT2 are the desk's two round-trip times; the desk "
          "reported a 13-rung level +$6.0 above ref (RT1) and a 3-rung level $1.8 below ref (RT2) with its own fit; compare:\n")
    B.table(hdr, [row(r) for r in diag])

    # ------------------------------------------------------------------ sign stability
    print("## 2. Sign stability (dollars; d = L* - ref and L* - mid)\n")
    print("Frames within a close are serially correlated (same rungs, same settlement, minutes apart): the effective n is closer to the number "
          "of closes than to the number of frames. Pooled rows are over horizon-grid frames only. `pos` = fraction with d > 0.\n")
    for var in ("A5", "R3"):
        rows = []
        groups = [(B.utc(c, "%m-%d") + (" PARTIAL" if partial[c] else ""), [r for r in recs if r["close"] == c]) for c in closes]
        groups.append(("pooled, complete closes", [r for r in recs if not partial[r["close"]]]))
        groups.append(("pooled, all incl. partial", recs))
        for lab, rs in groups:
            for nm, fn in (("L*-ref", lambda r, v=var: r[v]["L"] - r["ref"] if r[v] else None),
                           ("L*-mid", lambda r, v=var: r[v]["L"] - r["mid"] if r[v] else None)):
                rows.append([lab, nm] + stats([fn(r) for r in rs]))
        print("**%s**\n" % ("A5 (>= 5 rungs)" if var == "A5" else "R3 (3 nearest rungs)"))
        B.table(["group", "d", "n", "median $", "mean $", "sd $", "pos %", "pos k/n"], rows)
    # by horizon
    rows = []
    for h in HORIZONS:
        rs = [r for r in recs if r["lab"] == "%g h" % h and not partial[r["close"]]]
        rows.append(["%g h" % h, "A5 L*-ref"] + stats([r["A5"]["L"] - r["ref"] if r["A5"] else None for r in rs]))
        rows.append(["%g h" % h, "R3 L*-ref"] + stats([r["R3"]["L"] - r["ref"] if r["R3"] else None for r in rs]))
    print("**By horizon, complete closes only**\n")
    B.table(["h", "d", "n", "median $", "mean $", "sd $", "pos %", "pos k/n"], rows)
    # per-close medians sign (closes as the unit)
    rows = []
    for var in ("A5", "R3"):
        meds = []
        for c in closes:
            xs = [r[var]["L"] - r["ref"] for r in recs if r["close"] == c and r[var]]
            if xs:
                meds.append((c, statistics.median(xs), len(xs)))
        rows.append([var, "; ".join("%s %+.2f (n=%d)%s" % (B.utc(c, "%m-%d"), m, n, "*" if partial[c] else "") for c, m, n in meds),
                     "%d of %d" % (sum(1 for _, m, _n in meds if m > 0), len(meds))])
    print("**Per-close median of L*-ref (closes as the unit)**\n")
    B.table(["fit", "per-close medians", "closes with median > 0"], rows)
    # vol sensitivity
    rows = []
    for k in (0.75, 1.0, 1.25):
        ds = []
        for r in recs:
            if r["vol"] and len(r["q_rungs"]) >= 5:
                ff = fit_level_fast(r["q_rungs"], r["h_trd"], r["vol"] * k, r["ref"])
                ds.append(ff[0] - r["ref"])
        rows.append(["x%.2f" % k] + stats(ds))
    print("**Vol sensitivity of A5 d_ref, same frames (rung set held at the bot-vol 3 sd filter)**\n")
    B.table(["vol multiplier", "n", "median $", "mean $", "sd $", "pos %", "pos k/n"], rows)

    allfr = []
    for c, ev in closes.items():
        for fr in frames:
            if fr["ts"] < c and fr["ts"] <= last_ts and any(m.get("event") == ev for m in fr["markets"]) and \
                    (c - fr["ts"]) - closed_seconds(fr["ts"], c) >= 0.4 * 3600:
                allfr.append(build(fr, c, "%.1f h" % ((c - fr["ts"]) / 3600.0), ev, candles, bars))
    print("### 2b. Same statistic on every frame (all %d frames with >= 0.4 trading hours to a close; the full 30-min opportunity set)\n" % len(allfr))
    print("Strongly serially dependent (consecutive frames share the ladder and the settlement): use the per-close rows, not the pooled n, as the "
          "unit of evidence. Buckets are trading hours to close.\n")
    buckets = [("< 1.5 h", 0.4, 1.5), ("1.5-4 h", 1.5, 4.0), ("4-8 h", 4.0, 8.0), ("8 h +", 8.0, 1e9)]
    rows = []
    for var in ("A5", "R3"):
        groups = [(B.utc(c, "%m-%d") + (" PARTIAL" if partial[c] else ""), [r for r in allfr if r["close"] == c]) for c in closes]
        groups.append(("pooled, complete closes", [r for r in allfr if not partial[r["close"]]]))
        groups += [("pooled complete, " + bl, [r for r in allfr if not partial[r["close"]] and lo_ <= r["h_trd"] < hi_]) for bl, lo_, hi_ in buckets]
        for lab, rs in groups:
            rows.append([var, lab, "L*-ref"] + stats([r[var]["L"] - r["ref"] if r[var] else None for r in rs]))
    B.table(["fit", "group", "d", "n", "median $", "mean $", "sd $", "pos %", "pos k/n"], rows)

    # ------------------------------------------------------------------ settlement bound
    print("## 3. Settlement-implied bound on S* and the level at the close frame\n")
    ivs = {}
    for lab, rr in (("ledger only", res_ledger), (variant if a.extra_result else None, res)):
        if lab is None:
            continue
        rows = []
        for c, ev in closes.items():
            lo, hi, yes, no, bad = B.interval_for(ev, rr)
            ivs[(lab, c)] = (lo, hi)
            if partial[c]:
                rows.append([B.utc(c, "%m-%d %H:%M"), ev, "-", "-", "unsettled (PARTIAL)"])
            elif not (yes or no):
                rows.append([B.utc(c, "%m-%d %H:%M"), ev, "-", "-", "no settled rung in this variant"])
            else:
                rows.append([B.utc(c, "%m-%d %H:%M"), ev, "none" if lo is None else "%.0f" % lo, "none" if hi is None else "%.0f" % hi,
                             "(lo, hi], width $%.0f" % (hi - lo) if (lo is not None and hi is not None) else "one-sided"])
        print("**%s**\n" % lab)
        B.table(["close", "event", "lo (highest settled-YES strike; S* > lo)", "hi (lowest settled-NO strike; S* <= hi)", "bound"], rows)
    print("Level at the last frame at or before each close (frame ts, age, ref, mid) against (lo, hi] of the **%s** variant; for the close inside "
          "the 24 h tape the 2-min tape row at or before the close is shown too. `excl` = lower bound on |S* - level| when outside, signed "
          "(+ = S* above level), 0 when inside.\n" % variant)
    rows = []
    rkey = variant if a.extra_result else "ledger only"
    for c, ev in closes.items():
        if partial[c]:
            continue
        lo, hi = ivs[(rkey, c)]
        fr = [f for f in frames if f["ts"] <= c][-1]
        pf = B.perp_of(fr)
        srcs = [("frame", pf["ts"], pf["ref"], pf["mid"])]
        trow = [t for t in tape if t[0] <= c]
        if trow and c - trow[-1][0] < 300:
            t = trow[-1]
            srcs.append(("tape", t[0], t[4] / CS, (t[1] + t[2]) / 2 / CS))
        for nm, ts_, ref, mid in srcs:
            def ins(L):
                if lo is None and hi is None:
                    return "no bound"
                ex = B.dist_to_interval(L, lo, hi)
                return "inside" if ex == 0 else "OUTSIDE excl %+.2f" % ex
            rows.append([B.utc(c, "%m-%d"), nm, B.utc(ts_, "%H:%M:%S"), "%ds" % int(c - ts_), "%.1f" % ref, ins(ref), "%.1f" % mid, ins(mid),
                         "%.1f - %.1f" % (lo, hi) if lo is not None and hi is not None else ("> %.0f" % lo if lo is not None else "none")])
    B.table(["close", "src", "row ts", "age before close", "ref $", "ref vs (lo,hi]", "mid $", "mid vs (lo,hi]", "(lo, hi]"], rows)

    # ------------------------------------------------------------------ abstain rule
    print("## 4. Abstain-rule test (entries = the bot's own 5c taker signals; see header)\n")

    def outcome(ev, K):
        lo, hi, yes, no, bad = B.interval_for(ev, res)
        if bad:
            return None
        if lo is not None and K <= lo:
            return 1.0
        if hi is not None and K >= hi:
            return 0.0
        return None

    def pnl(e, ev):
        o = outcome(ev, e["K"])
        if o is None:
            return None
        return (o if e["side"] == "Y" else 1.0 - o) - e["cost"]

    def abstain(rx, title, dedup=False, emin=0.05):
        print("### %s (entries = edge >= %.2f)\n" % (title, emin))
        rx = [dict(r, entries=[e for e in r["entries"] if e["edge"] >= emin]) for r in rx]
        if dedup:
            first = {}
            for r in sorted(rx, key=lambda r: r["ts"]):
                for e in r["entries"]:
                    first.setdefault((r["close"], e["K"], e["side"]), r["ts"])
            rx = [dict(r, entries=[e for e in r["entries"] if first[(r["close"], e["K"], e["side"])] == r["ts"]]) for r in rx]
        allE = [(r, e) for r in rx for e in r["entries"]]
        print("Entry signals: **%d** entries in %d frames (of %d frames); grid-horizon counts: %s. Entries at 0.5 h: %d "
              "(the bot's min_hours = 0.75 forbids them). Settled outcome known (by the interval inference) for %d of them (%d closes).\n" % (
                  len(allE), sum(1 for r in rx if r["entries"]), len(rx),
                  ", ".join("%s: %d" % (h, sum(len(r["entries"]) for r in rx if r["lab"] == "%g h" % h)) for h in HORIZONS),
                  sum(len(r["entries"]) for r in rx if r["lab"] == "0.5 h"),
                  sum(1 for r, e in allE if pnl(e, r["event"]) is not None), len({r["close"] for r, e in allE if pnl(e, r["event"]) is not None})))
        # rule availability / firing
        rows = []
        for var in ("A5", "R3"):
            for T in THRESH:
                avail = [r for r in rx if r[var]]
                fire = [r for r in avail if abs(r[var]["L"] - r["ref"]) > T]
                rows.append([var, "$%g" % T, len(rx), len(avail), len(fire), "%.0f%%" % (100.0 * len(fire) / len(avail)) if avail else "-"])
        print("**How often the rule fires (frames in this set)**\n")
        B.table(["fit", "T", "frames", "frames with a fit", "frames |L*-ref| > T", "% of frames with a fit"], rows)
        rows = []
        for var in ("A5", "R3"):
            for T in THRESH:
                tot = len(allE)
                blocked = [(r, e) for r, e in allE if r[var] and abs(r[var]["L"] - r["ref"]) > T]
                kept = [(r, e) for r, e in allE if not (r[var] and abs(r[var]["L"] - r["ref"]) > T)]
                noft = [(r, e) for r, e in allE if not r[var]]
                fe = [r for r in rx if r["entries"]]
                fb = [r for r in fe if r[var] and abs(r[var]["L"] - r["ref"]) > T]

                def pl(lst):
                    xs = [pnl(e, r["event"]) for r, e in lst]
                    xs = [x for x in xs if x is not None]
                    return xs
                pk, pb = pl(kept), pl(blocked)
                rows.append([var, "$%g" % T, tot, len(blocked), "%.0f%%" % (100.0 * len(blocked) / tot) if tot else "-", len(noft),
                             "%d/%d" % (len(fb), len(fe)), len(kept), len(pk), len({r["close"] for r, e in kept if pnl(e, r["event"]) is not None}),
                             "%+.3f" % statistics.mean(pk) if pk else "-", "%.2f" % sum(pk) if pk else "-",
                             len(pb), "%+.3f" % statistics.mean(pb) if pb else "-"])
        print("**Entries removed and what the remainder paid** (per contract, net of the taker fee; `settled` = entries whose rung outcome is known; "
              "entries are correlated: same rung re-signalled in several frames and all rungs of a close share one S*)\n")
        B.table(["fit", "T", "entries", "removed", "% removed", "entries w/o a fit (kept)", "frames w/ entries blocked", "kept", "kept settled n",
                 "closes in kept settled", "kept mean net $/ct", "kept sum net $ (1 ct each)", "removed settled n", "removed mean net $/ct"], rows)
        print("All entries, settled ones: n = %d, mean net %s $/contract, sum %s.\n" % (
            len([1 for r, e in allE if pnl(e, r["event"]) is not None]),
            "%+.3f" % statistics.mean([pnl(e, r["event"]) for r, e in allE if pnl(e, r["event"]) is not None]) if any(pnl(e, r["event"]) is not None for r, e in allE) else "n/a",
            "%.2f" % sum(pnl(e, r["event"]) for r, e in allE if pnl(e, r["event"]) is not None)))
        # per-entry listing (small)
        rows = []
        for r, e in allE:
            o = outcome(r["event"], e["K"])
            rows.append([B.utc(r["close"], "%m-%d") + ("*" if partial[r["close"]] else ""), r["lab"], B.utc(r["ts"], "%H:%M"), "T%.0f %s" % (e["K"], e["side"]),
                         "%.2f" % e["ask"], "%.3f" % e["edge"], "%+.2f" % (r["A5"]["L"] - r["ref"]) if r["A5"] else "-",
                         "%+.2f" % (r["R3"]["L"] - r["ref"]) if r["R3"] else "-", "-" if o is None else ("YES" if o else "NO"),
                         "-" if pnl(e, r["event"]) is None else "%+.3f" % pnl(e, r["event"])])
        print("**Every entry signal** (A5/R3 columns = L*-ref of that frame; rows sorted by close, horizon)\n")
        B.table(["close", "h", "frame", "rung/side", "ask", "edge", "A5 d_ref", "R3 d_ref", "rung settled", "net $/ct"], rows)
        nclose = len({r["close"] for r, e in allE if pnl(e, r["event"]) is not None})
        print("Closes with any settled entry: %d (complete closes in the ledger: %d). **n = %d settled closes: everything in this section is %s.**\n" % (
            nclose, sum(1 for c in closes if not partial[c]), nclose, "UNPROVEN (n < 10 closes)" if nclose < 10 else "above the n >= 10 floor"))


    abstain(recs, "4a. Horizon-grid frames (6, 3, 2, 1, 0.5 h; pre-registered)")
    abstain(recs, "4a-ii. Horizon-grid frames, entry-definition sensitivity (1c slack, see 4c)", emin=P["edge_floor"])
    print("### 4b. Every frame of every close with >= 0.4 trading hours to go (the bot's full 30-min opportunity set; secondary, declared before the outcomes were joined)\n")
    print("%d frames over %d closes. Frames within a close are strongly dependent.\n" % (len(allfr), len(closes)))
    abstain(allfr, "4b-i. all such frames")
    abstain(allfr, "4b-ii. first signal only: each (close, rung, side) counted once, at its earliest frame", dedup=True)
    abstain(allfr, "4b-iii. all frames, entry-definition sensitivity (1c slack, see 4c)", emin=P["edge_floor"])
    abstain(allfr, "4b-iv. first signal only, entry-definition sensitivity (1c slack)", dedup=True, emin=P["edge_floor"])

    # ------------------------------------------------------------------ replication check against the ledger fills
    print("### 4c. Replication check: does this script's entry rule reproduce the bot's own ledger buys? (data/fills, P6-03, tag 'rung cheap')\n")
    print("Edge here = this script's fair_c - cost on the frame whose ts is within 120 s of the fill; the ledger's own `edge` field is fair(p0) - px "
          "without the vol bump or fee, so it is larger by construction.\n")
    rows = []
    for fp in sorted(glob.glob(str(ROOT / "data/fills/*.jsonl"))):
        for line in open(fp):
            d = json.loads(line)
            if d.get("bot") != "P6-03" or not str(d.get("tag", "")).startswith("rung cheap") or SERIES not in d.get("inst", ""):
                continue
            ev = d["inst"].rsplit("-T", 1)[0]
            K = float(d["inst"].rsplit("-T", 1)[1].split(":")[0])
            side = d["inst"].rsplit(":", 1)[1]
            fr = [f for f in frames if abs(f["ts"] - d["ts"]) <= 120]
            cl = [c for c, e in closes.items() if e == ev]
            if not fr or not cl:
                rows.append([B.utc(d["ts"], "%m-%d %H:%M:%S"), d["inst"], "%.2f" % d["px"], "no frame within 120 s", "-", "-"])
                continue
            rr = build(fr[0], cl[0], "fill", ev, candles, bars)
            hit = [e for e in rr["cands"] if e["K"] == K and e["side"] == side]
            rows.append([B.utc(d["ts"], "%m-%d %H:%M:%S"), d["inst"], "%.2f" % d["px"], B.utc(fr[0]["ts"], "%H:%M:%S"),
                         "%.2f" % hit[0]["ask"] if hit else "-", "%.4f" % hit[0]["edge"] if hit else "-"])
    B.table(["fill ts", "instrument", "fill px", "frame ts", "frame ask", "replica edge (fair_c - cost)"], rows)


def closes_at(closes, md):
    for c in closes:
        if B.utc(c, "%m-%d") == md:
            return c
    return None


def build(fr, close, lab, event, candles, bars):
    pf = B.perp_of(fr)
    q = (fr.get("perps") or {}).get("P:" + PERP) or {}
    bps = (q["ask"] - q["bid"]) / ((q["ask"] + q["bid"]) / 2.0) * 1e4
    trade_s = (close - fr["ts"]) - closed_seconds(fr["ts"], close)
    h_trd = trade_s / 3600.0
    vol, rv = vol_est_at(candles, bars, fr["ts"])
    ref, mid = pf["ref"], pf["mid"]
    qr, f5, f3, ent, cands = [], None, None, [], []
    if vol:
        sd = vol * math.sqrt(h_trd / 8760.0)
        qr = qualifying(fr, close, ref, sd)
        f5 = fit(qr, h_trd, vol, ref, 5)
        f3 = fit(qr, h_trd, vol, ref, 3, nearest=3)
        rungs_all = [m for m in fr["markets"] if m.get("series") == SERIES and m.get("close") == close and (m.get("strike") or {}).get("type") == "greater"]
        cands = entries_of(rungs_all, ref, vol, trade_s, bps)
        ent = [e for e in cands if e["edge"] >= P["edge_floor"]]
    return dict(close=close, lab=lab, ts=fr["ts"], event=event, h_trd=h_trd, vol=vol, ref=ref, mid=mid, q=len(qr), q_rungs=qr, A5=f5, R3=f3,
                entries=ent, cands=cands, bps=bps)


if __name__ == "__main__":
    main()
