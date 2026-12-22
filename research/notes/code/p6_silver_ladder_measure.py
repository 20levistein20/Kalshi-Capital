#!/usr/bin/env python3
"""P6 silver ladder (KXSILVERD) measurement: ladder-implied vol vs realised, Brier of fairs, taker replay.
READ-ONLY: reads data/cache/perp_candles.json, data/meta/settled.json, data/snaps/*/*.json.gz; writes nothing.

Run:   python3 research/notes/code/p6_silver_ladder_measure.py          (needs numpy, scipy; ~10 s; deterministic, no RNG)

Reuses the helpers of research/notes/code/gold_vol_calibration.py (Series, closed_hours_between, prob_above, closed_start):
  * candle row = [ts, o, h, l, c, vol]; ts is the candle END time (the gold note's evidence; re-checked in S0 below).
  * returns are close-to-close log returns of consecutive hourly candles; weekend closure = Fri 22:00 - Sun 23:00 UTC.
  * realised vol = sqrt(mean(r^2) * 8760) over trading-hour returns in the trailing 7 / 14 calendar days whose candle END <= frame ts
    (so no look-ahead); ladder time to close is measured in perp trading hours (closure hours removed) and
    sd = vol * sqrt(trading_hours / 8760); fair = N((ln(S/K) - sd^2/2) / sd)  (zero drift lognormal digital).
  * silver level: perp 'ref' / cs  (cs = 0.1 -> ref 4.21 = $42.1/oz).
Pre-declared (not tuned): primary sample = frames where the index is live (not weekend closure, not the 22:00-23:00 UTC daily break,
where the recorded ref is frozen); all-frames numbers are shown beside it. Every variant tried is printed.
"""
import glob
import gzip
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gold_vol_calibration as G  # noqa: E402  (helpers: Series, closed_hours_between, prob_above, closed_start)

ROOT = G.ROOT
HRS = G.HRS_YR
C = 20                      # contracts for the fee
BUCKETS = [(">12h", 12, 1e9), ("6-12h", 6, 12), ("3-6h", 3, 6), ("1-3h", 1, 3), ("<1h", 0, 1)]
AMBIG_BPS = 15.0            # proxy outcome only trusted when the rung is >= 15 bps from the perp's closing candle (declared before looking)
MIN_RUNGS = 3
BAND_SD = 1.5
CS = 0.1                    # silver perp contract size: underlying = perp price / CS (config/engine: ref 4.21 -> $42.1/oz)


def utc(ts):
    return datetime.fromtimestamp(ts, timezone.utc)


def fmt_t(ts):
    return utc(ts).strftime("%m-%d %H:%M")


def f3(x):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else "%.3f" % x


def table(header, rows):
    print("| " + " | ".join(header) + " |")
    print("|" + "|".join(["---"] * len(header)) + "|")
    for r in rows:
        print("| " + " | ".join(str(x) for x in r) + " |")
    print()


def pct(a, q):
    return float(np.percentile(a, q)) if len(a) else float("nan")


def fee_pc(p, c=C):
    """taker fee per contract, dollars: ceil_to_cent(0.07*C*P*(1-P)) / C"""
    raw = 0.07 * c * p * (1 - p)
    return (math.ceil(raw * 100 - 1e-9) / 100.0 / c) if raw > 0 else 0.0


def fair(S, K, h, v):
    return G.prob_above(S, K, h, v)


def in_wkend(ts):
    return G.closed_start(int(ts // 3600))


# ------------------------------------------------------------------------------------------------ load
def load_obs():
    cd = json.load(open(ROOT / "data/cache/perp_candles.json"))
    S = G.Series(cd["candles"]["KXSILVERPERP"], "end")
    obs = []
    nframes = 0
    for p in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
        d = json.load(gzip.open(p))
        nframes += 1
        pq = d["perps"].get("P:KXSILVERPERP") or {}
        if not pq.get("ref") or not pq.get("cs"):
            continue
        ts = d["ts"]
        spot = pq["ref"] / pq["cs"]
        pmid = (pq["bid"] + pq["ask"]) / 2 / pq["cs"] if pq.get("bid") and pq.get("ask") else float("nan")
        by_close = defaultdict(list)
        for m in d["markets"]:
            if m["series"] == "KXSILVERD" and (m.get("strike") or {}).get("type") == "greater":
                by_close[m["close"]].append(m)
        e_now = int(ts // 3600)
        i = min(S.n - 1, e_now - S.e0)
        assert S.idx[i] <= e_now          # last candle used ended at or before the frame: no look-ahead
        rv7, n7 = S.trail_vol(i, 7)
        rv14, n14 = S.trail_vol(i, 14)
        for close, ms in by_close.items():
            if close <= ts:
                continue
            cal_h = (close - ts) / 3600.0
            tr_h = cal_h - G.closed_hours_between(ts, close)
            rungs = [dict(id=m["id"], K=m["strike"]["floor"], yb=m.get("yb"), ya=m.get("ya"), ybs=m.get("ybs"), yas=m.get("yas"))
                     for m in ms]
            rungs.sort(key=lambda r: r["K"])
            wk = in_wkend(ts)
            brk = utc(ts).hour == 22 and not wk
            obs.append(dict(ts=ts, close=close, spot=spot, pmid=pmid, cal_h=cal_h, tr_h=tr_h, rv7=rv7, rv14=rv14, n7=n7,
                            n14=n14, stale_h=e_now - int(S.idx[i]), rungs=rungs, wk=wk, brk=brk, live=not (wk or brk),
                            frame_date=utc(ts).strftime("%m-%d")))
    return S, obs, nframes


# ------------------------------------------------------------------------------------------------ implied vol
def fit_iv(spot, hours, rv, rungs, min_rungs=MIN_RUNGS):
    """least-squares (price space) vol of a zero-drift lognormal digital to rung mids within +-1.5 sd of spot
    (sd from the trailing 7d realised vol, known at the frame). Returns (iv, n_rungs, rmse) or (nan, n, nan)."""
    if hours <= 0.25 or not rv or math.isnan(rv):
        return float("nan"), 0, float("nan")
    sd0 = rv * math.sqrt(hours / HRS)
    use = [(r["K"], (r["yb"] + r["ya"]) / 2) for r in rungs
           if r["yb"] is not None and r["ya"] is not None and abs(math.log(r["K"] / spot)) <= BAND_SD * sd0]
    if len(use) < min_rungs:
        return float("nan"), len(use), float("nan")
    K = np.array([u[0] for u in use])
    mid = np.array([u[1] for u in use])

    def sse(v):
        return float(sum((fair(spot, k, hours, v) - md) ** 2 for k, md in zip(K, mid)))
    v = minimize_scalar(sse, bounds=(0.02, 3.0), method="bounded", options={"xatol": 1e-5}).x
    return float(v), len(use), math.sqrt(sse(v) / len(K))


def bucket_of(h):
    for nm, lo, hi in BUCKETS:
        if lo <= h < hi:
            return nm
    return None


def s0_checks(S, obs, nframes):
    print("### S0. Data and conventions\n")
    print("- frames read: %d; (frame, close) ladder observations with KXSILVERD: %d; distinct closes: %s" %
          (nframes, len(obs), ", ".join(sorted(set(fmt_t(o["close"]) + "Z" for o in obs)))))
    print("- candles: %d hourly rows, ts %s to %s UTC (ts = candle END per the gold note)" % (int(S.present.sum()), fmt_t(S.idx[0] * 3600), fmt_t(S.idx[-1] * 3600)))
    print("- observations by frame class: index live %d, weekend closure %d, 22:00-23:00 UTC break %d" %
          (sum(o["live"] for o in obs), sum(o["wk"] for o in obs), sum(o["brk"] for o in obs)))
    a_end, a_prev, seen = [], [], set()
    for o in obs:
        if not o["live"] or o["ts"] in seen:
            continue
        seen.add(o["ts"])
        if utc(o["ts"]).minute >= 12:
            continue
        i = int(o["ts"] // 3600) - S.e0
        if i < 1 or i >= S.n or not S.present[i] or not S.present[i - 1]:
            continue
        a_end.append(abs(math.log(o["spot"] * CS / S.c[i])) * 1e4)
        a_prev.append(abs(math.log(o["spot"] * CS / S.c[i - 1])) * 1e4)
    print("- candle-label check on %d live frames taken within 12 min after an hour: median |ln(ref / close of candle ts=h)| = %.1f bps vs "
          "|ln(ref / close of candle ts=h-1h)| = %.1f bps (end-label predicts the first is smaller)" %
          (len(a_end), np.median(a_end) if a_end else float("nan"), np.median(a_prev) if a_prev else float("nan")))
    fr = {}
    for o in obs:
        fr[o["ts"]] = (o["spot"], o["brk"], o["wk"])
    ts_sorted = sorted(fr)
    frozen_b = [fmt_t(t) for a, t in zip(ts_sorted, ts_sorted[1:]) if fr[t][1] and fr[a][1] and fr[t][0] == fr[a][0]]
    nb = sum(1 for t in ts_sorted if fr[t][1])
    print("- 22:00-23:00 UTC non-weekend frames: %d; consecutive pairs with an identical recorded ref (index frozen): %d (%s)" % (nb, len(frozen_b), ", ".join(frozen_b) or "none"))
    wk = [t for t in ts_sorted if fr[t][2]]
    print("- weekend-closure frames: %d, distinct recorded ref values among them: %d (index frozen at the Friday value while the perp bid/ask moved)\n" %
          (len(wk), len(set(round(fr[t][0], 6) for t in wk))))


def s1b(S):
    """Descriptive only (whole 30-day candle history, not used by any rule): realised vol by UTC hour the candle covers."""
    print("#### 1b. Realised vol of the silver perp by covered UTC hour, trading hours only, all 30 days of candles (descriptive; not a forecast, not used above)\n")
    r2 = {}
    for i in range(1, S.n):
        if S.tradret[i]:
            r2.setdefault((int(S.idx[i]) - 1) % 24, []).append(S.r[i] ** 2)
    blocks = [("00-05", range(0, 6)), ("06-11", range(6, 12)), ("12-18", range(12, 19)), ("19-21 (the 3 h before the 22:00Z close)", range(19, 22)),
              ("22 (daily-break hour)", [22]), ("23", [23])]
    rows = []
    tot = [x for k in r2 for x in r2[k]]
    for nm, hrs in blocks:
        x = [v for h in hrs for v in r2.get(h, [])]
        rows.append([nm, len(x), f3(math.sqrt(np.mean(x) * HRS)) if x else "n/a"])
    rows.append(["all trading hours", len(tot), f3(math.sqrt(np.mean(tot) * HRS))])
    table(["covered UTC hours", "hourly returns", "annualised vol"], rows)
    print("This is the descriptive realised-vol shape across the day; compare with the ladder IV falling with time to close in S1. (Weekday data only differs from this by the Fri-before-22:00 hours; closure hours are excluded.)\n")


def s1(obs, minr=MIN_RUNGS, label="", live_only=True, show=True):
    res = []
    for o in obs:
        if live_only and not o["live"]:
            continue
        iv, nr, rm = fit_iv(o["spot"], o["tr_h"], o["rv7"], o["rungs"], minr)
        res.append((o, iv, nr, rm))
    if not show:
        return res
    print("#### %s, min rungs %d" % (label, minr))
    print("(obs = (frame, close) pairs; IV needs >= %d two-sided rungs within +-%.1f sd (sd from 7d realised); IV and RV annualised on the trading clock)\n" % (minr, BAND_SD))
    out = []
    for nm, lo, hi in BUCKETS:
        sub = [(o, iv, nr) for o, iv, nr, rm in res if lo <= o["tr_h"] < hi]
        ok = [(o, iv, nr) for o, iv, nr in sub if not math.isnan(iv)]
        v = np.array([iv for o, iv, nr in ok])
        r7 = np.array([o["rv7"] for o, iv, nr in ok])
        r14 = np.array([o["rv14"] for o, iv, nr in ok])
        out.append([nm, len(sub), len(ok), f3(np.median(v)) if len(v) else "n/a", f3(pct(v, 10)), f3(pct(v, 90)),
                    f3(np.median(r7)) if len(v) else "n/a", f3(np.median(r14)) if len(v) else "n/a",
                    f3(np.median(v / r7)) if len(v) else "n/a", f3(np.median(v / r14)) if len(v) else "n/a",
                    "%.1f" % np.median([nr for o, iv, nr in ok]) if len(v) else "n/a",
                    "%.1f" % (100 * np.median([rm for o2, iv2, nr2, rm in res if lo <= o2["tr_h"] < hi and not math.isnan(iv2)])) if len(v) else "n/a"])
    allv = np.array([iv for o, iv, nr, rm in res if not math.isnan(iv)])
    allr = np.array([o["rv7"] for o, iv, nr, rm in res if not math.isnan(iv)])
    out.append(["all", len(res), len(allv), f3(np.median(allv)) if len(allv) else "n/a", f3(pct(allv, 10)), f3(pct(allv, 90)),
                f3(np.median(allr)) if len(allv) else "n/a", "", f3(np.median(allv / allr)) if len(allv) else "n/a", "", "", ""])
    table(["hours to close (trading clock)", "obs", "obs with IV", "IV median", "IV p10", "IV p90", "RV 7d median", "RV 14d median",
           "median IV/RV7", "median IV/RV14", "median rungs used", "median fit rmse c"], out)
    return res


def s1_extra(res):
    ok = [(o, iv) for o, iv, nr, rm in res if not math.isnan(iv)]
    if len(ok) < 5:
        return
    h = np.array([o["tr_h"] for o, iv in ok])
    ratio = np.array([iv / o["rv7"] for o, iv in ok])
    iv = np.array([iv for o, iv in ok])
    rho, _ = spearmanr(h, ratio)
    rho2, _ = spearmanr(h, iv)
    closes = sorted(set(o["close"] for o, _ in ok))
    print("- Spearman(hours to close, IV/RV7) = %+.2f, Spearman(hours to close, IV) = %+.2f on %d overlapping obs from %d close(s) / %d frame dates "
          "(frames are 30 minutes apart and overlap; no p-value is quoted because it would be invalid)." %
          (rho, rho2, len(ok), len(closes), len(set(o["frame_date"] for o, _ in ok))))
    for c in closes:
        sub = [(o, v) for o, v in ok if o["close"] == c]
        print("  - close %sZ: %d obs with IV, IV median %.3f (min %.3f, max %.3f), RV7 median %.3f, hours-to-close span %.1f-%.1f" %
              (fmt_t(c), len(sub), np.median([v for _, v in sub]), min(v for _, v in sub), max(v for _, v in sub),
               np.median([o["rv7"] for o, _ in sub]), min(o["tr_h"] for o, _ in sub), max(o["tr_h"] for o, _ in sub)))
    print()


# ------------------------------------------------------------------------------------------------ outcomes
def settled_silver():
    s = json.load(open(ROOT / "data/meta/settled.json"))
    return {k: v for k, v in s.items() if "KXSILVER" in k}, len(s)


def proxy_close(S, close):
    """closing price proxy = close of the hourly perp candle ending at the close time; None if not recorded yet."""
    e = int(close // 3600)
    if e > S.idx[-1]:
        return None
    i = e - S.e0
    return float(S.c[i] / CS) if 0 <= i < S.n and S.present[i] else None


def outcome(r, Sc):
    """(y, valid): proxy YES outcome from the perp's closing candle, invalid when within AMBIG_BPS of the strike."""
    if Sc is None:
        return None, False
    if abs(math.log(r["K"] / Sc)) * 1e4 < AMBIG_BPS:
        return None, False
    return (1.0 if Sc > r["K"] else 0.0), True


def s2(S, obs):
    print("### S2. Settled outcomes and Brier\n")
    off, nset = settled_silver()
    print("- official KXSILVERD results in `data/meta/settled.json`: **%d** (the file holds %d markets, none silver). So the official-outcome Brier has n = 0 rungs, 0 days: **untestable on settled results**." %
          (len(off), nset))
    closes = sorted(set(o["close"] for o in obs))
    print("- KXSILVERD closes recorded in frames: %s. The Dec 19 and Dec 20 closes were never listed in a frame (Sat/Sun; the first frame is %s Z)." %
          (", ".join(fmt_t(c) + "Z" for c in closes), fmt_t(min(o["ts"] for o in obs))))
    pc_ = {c: proxy_close(S, c) for c in closes}
    for c in closes:
        print("- close %sZ: proxy closing price (close of the perp hourly candle ending at the close) = %s" %
              (fmt_t(c), ("%.3f $/oz" % pc_[c]) if pc_[c] else "not yet recorded (the close is after the last candle)"))
    print("\nEverything below uses that **perp-candle PROXY, not Kalshi's Pyth 1-minute result**; rungs within %.0f bps of the proxy are dropped as ambiguous (limit fixed before looking). It is a sensitivity check only.\n" % AMBIG_BPS)
    done = [c for c in closes if pc_[c]]
    for c in done:
        e = int(c // 3600) - S.e0
        rr = [S.r[j] for j in (e - 2, e - 1, e) if not math.isnan(S.r[j])]
        print("- ex-post (uses candles after the frames; context only): realised vol of the final %d hourly returns before the %sZ close = %.3f annualised (n = %d hours, so very noisy), "
              "|ln(close candle / candle 3 h earlier)| = %.1f bps" % (len(rr), fmt_t(c), math.sqrt(np.mean(np.square(rr)) * HRS), len(rr), abs(math.log(S.c[e] / S.c[e - 3])) * 1e4))
    print()
    for c in done:
        Sc = pc_[c]
        lst = sorted([o for o in obs if o["close"] == c and o["live"]], key=lambda o: o["ts"])
        rows = []
        for lead_min, lab in ((30, "last frame >= 30 min before close (the asked rule)"), (180, ">= 3 h before (robustness)"), (360, ">= 6 h before (robustness)")):
            cand = [o for o in lst if c - o["ts"] >= lead_min * 60]
            if not cand:
                continue
            F = cand[-1]
            iv_prev, nr_prev, ivt = float("nan"), 0, None
            for o in reversed([o for o in lst if o["ts"] < F["ts"]]):
                v, nr, _ = fit_iv(o["spot"], o["tr_h"], o["rv7"], o["rungs"])
                if not math.isnan(v):
                    iv_prev, nr_prev, ivt = v, nr, o["ts"]
                    break
            sd7 = F["rv7"] * math.sqrt(F["tr_h"] / HRS)
            sets = (("all rungs", lambda r: True), ("within 1.5 sd", lambda r: abs(math.log(r["K"] / F["spot"])) <= 1.5 * sd7))
            nq = sum(1 for r in F["rungs"] if r["yb"] is None or r["ya"] is None)
            for nm, sel in sets:
                a, b, cc, ys = [], [], [], []
                for r in F["rungs"]:
                    if r["yb"] is None or r["ya"] is None:
                        continue
                    y, ok = outcome(r, Sc)
                    if not ok or not sel(r):
                        continue
                    a.append((r["yb"] + r["ya"]) / 2)
                    b.append(fair(F["spot"], r["K"], F["tr_h"], F["rv7"]))
                    cc.append(fair(F["spot"], r["K"], F["tr_h"], iv_prev) if not math.isnan(iv_prev) else float("nan"))
                    ys.append(y)
                if not ys:
                    continue
                ys = np.array(ys)

                def br(p):
                    return float(np.mean((np.array(p) - ys) ** 2))
                first = nm == "all rungs"
                rows.append([lab if first else "", ("%sZ (%.2f trading h to close; %d of %d rungs one-sided, skipped)" % (fmt_t(F["ts"]), F["tr_h"], nq, len(F["rungs"]))) if first else "", nm, len(ys),
                             f3(br(a)), f3(br(b)), f3(br(cc)) if not np.isnan(cc).any() else "n/a",
                             ("%.3f (frame %sZ, %d rungs)" % (iv_prev, fmt_t(ivt), nr_prev)) if first and ivt else "", f3(F["rv7"]) if first else ""])
        print("Close %sZ (proxy %.3f $/oz; 1 independent day):\n" % (fmt_t(c), Sc))
        table(["frame rule", "frame", "rung set", "n rungs", "Brier (a) ladder mid", "Brier (b) perp ref + RV7", "Brier (c) previous-frame ladder IV", "IV used in (c)", "RV7 used in (b)"], rows)
    print("Independent days with a proxy outcome: %d (the later close had not happened at the last frame). Rungs within a day share one price path, so n rungs overstates the evidence; this is not significant and cannot be.\n" % len(done))
    return pc_


# ------------------------------------------------------------------------------------------------ taker replay
def edges(o, base_vol, lo=0.85, hi=1.15):
    out = []
    for r in o["rungs"]:
        K = r["K"]
        p_lo, p_hi = fair(o["spot"], K, o["tr_h"], base_vol * lo), fair(o["spot"], K, o["tr_h"], base_vol * hi)
        p_mid = fair(o["spot"], K, o["tr_h"], base_vol)
        if r["ya"] is not None and 0 < r["ya"] < 1:
            e = min(p_lo, p_hi) - r["ya"] - fee_pc(r["ya"])
            out.append(dict(o=o, r=r, side="YES", px=r["ya"], size=r["yas"], edge=e, mid_fair=p_mid))
        if r["yb"] is not None and 0 < r["yb"] < 1:
            na = 1 - r["yb"]
            e = (1 - max(p_lo, p_hi)) - na - fee_pc(na)
            out.append(dict(o=o, r=r, side="NO", px=na, size=r["ybs"], edge=e, mid_fair=1 - p_mid))
    return out


def s3(S, obs, pc_):
    print("### S3. Taker replay\n")
    print("Fee per contract = ceil_to_cent(0.07 x %d x P x (1-P)) / %d. Edge = (conservative fair) - ask - fee, conservative fair = the worse of vol x0.85 and x1.15 for the side "
          "(YES: min of the two fairs; NO: 1 - max). Base vol = 7d trading-hour realised at the frame (the perp-only model, not the ladder). NO ask = 1 - best YES bid.\n" % (C, C))
    print("Fee per contract at P=0.50: %.4f; at 0.80: %.4f; at 0.95: %.4f.\n" % (fee_pc(0.5), fee_pc(0.8), fee_pc(0.95)))

    def run(sel, key, label):
        allE = []
        for o in obs:
            if sel(o) and not math.isnan(o[key]):
                allE += edges(o, o[key])
        res = {}
        row = [label, len(set(e["o"]["ts"] for e in allE)), len(allE)]
        for thr in (0.03, 0.05):
            opp = [e for e in allE if e["edge"] >= thr]
            uniq = {}
            for e in opp:
                uniq.setdefault((e["r"]["id"], e["side"]), e)
            sz = [e for e in opp if e["size"] is not None and e["size"] >= C]
            row += [len(opp), len(uniq), len(set(e["o"]["close"] for e in opp)), len(set(e["o"]["frame_date"] for e in opp)), len(sz)]
            res[thr] = (opp, uniq)
        row.append("%.3f" % max([e["edge"] for e in allE], default=float("nan")))
        return row, res, allE

    hdr = ["sample", "frames", "frame-rung-sides", "n>=3c", "unique rung-sides", "closes", "frame dates", "ask size>=20",
           "n>=5c", "unique", "closes", "frame dates", "ask size>=20", "max edge $"]
    variants = [("PRIMARY: index-live frames, 7d RV, x0.85/x1.15", lambda o: o["live"], "rv7"),
                ("all frames (incl. weekend closure and 22-23Z break; ref stale there), 7d RV", lambda o: True, "rv7"),
                ("variant: index-live frames, 14d RV", lambda o: o["live"], "rv14")]
    rows, store = [], {}
    for lab, sel, key in variants:
        row, res, allE = run(sel, key, lab)
        rows.append(row)
        store[lab] = (res, allE)
    table(hdr, rows)

    P = variants[0][0]
    res, allE = store[P]
    for thr in (0.03, 0.05):
        opp, _ = res[thr]
        print("Primary >= %dc: YES %d, NO %d; by hours-to-close bucket: %s; by close: %s" % (
            round(thr * 100), sum(e["side"] == "YES" for e in opp), sum(e["side"] == "NO" for e in opp),
            ", ".join("%s %d" % (nm, sum(1 for e in opp if lo <= e["o"]["tr_h"] < hi)) for nm, lo, hi in BUCKETS),
            ", ".join("%sZ %d" % (fmt_t(c), sum(1 for e in opp if e["o"]["close"] == c)) for c in sorted(set(e["o"]["close"] for e in allE)))))
    print()

    print("**Returns on the perp-candle PROXY outcome** (no official silver result exists; rungs within %.0f bps of the proxy dropped; fee included; cents per contract; $ at %d contracts each):\n" % (AMBIG_BPS, C))
    rows = []
    for lab in (variants[0][0], variants[1][0], variants[2][0]):
        res, _ = store[lab]
        for thr in (0.03, 0.05):
            opp, uniq = res[thr]
            for scope, items in (("all frame-rungs (overlapping)", opp), ("unique rung-side, first frame", list(uniq.values()))):
                pnl, n_unres, n_amb = [], 0, 0
                for e in items:
                    Sc = pc_.get(e["o"]["close"])
                    if Sc is None:
                        n_unres += 1
                        continue
                    y, ok = outcome(e["r"], Sc)
                    if not ok:
                        n_amb += 1
                        continue
                    win = y if e["side"] == "YES" else 1 - y
                    pnl.append(win - e["px"] - fee_pc(e["px"]))
                pnl = np.array(pnl)
                rows.append(["primary" if lab.startswith("PRIMARY") else ("all frames" if lab.startswith("all") else "14d RV"), "%dc" % round(thr * 100), scope, len(items), n_unres, n_amb, len(pnl),
                             ("%+.1f" % (100 * pnl.mean())) if len(pnl) else "n/a",
                             ("%d/%d" % (int((pnl > 0).sum()), len(pnl))) if len(pnl) else "n/a",
                             ("%+.2f" % (pnl.sum() * C)) if len(pnl) else "n/a"])
    table(["sample", "threshold", "set", "opportunities", "unresolved (close not yet happened)", "ambiguous proxy", "scored", "mean P&L c/contract", "winners/scored", "total $ at 20 contracts each"], rows)
    scored_closes = set(e["o"]["close"] for thr in (0.03, 0.05) for e in store[P][0][thr][0] if pc_.get(e["o"]["close"]))
    print("Independent closes scored in the primary sample: %d. The same rung recurs across frames, so the overlapping rows are one bet counted many times.\n" % len(scored_closes))

    E = np.array([e["edge"] for e in allE]) * 100
    print("Primary edge distribution over %d frame-rung-sides (cents): p50 %.1f, p90 %.1f, p99 %.1f, max %.1f; share >= 0c: %.1f%%, >= 1c: %.1f%%, >= 2c: %.1f%%.\n" % (
        len(E), np.percentile(E, 50), np.percentile(E, 90), np.percentile(E, 99), E.max(), 100 * np.mean(E >= 0), 100 * np.mean(E >= 1), 100 * np.mean(E >= 2)))

    sp, gap, bybk = [], [], defaultdict(list)
    for o in obs:
        if not o["live"] or math.isnan(o["rv7"]):
            continue
        sd = o["rv7"] * math.sqrt(o["tr_h"] / HRS)
        for r in o["rungs"]:
            if r["yb"] is None or r["ya"] is None or abs(math.log(r["K"] / o["spot"])) > sd:
                continue
            s_ = (r["ya"] - r["yb"]) * 100
            sp.append(s_)
            bybk[bucket_of(o["tr_h"])].append(s_)
            gap.append(abs(fair(o["spot"], r["K"], o["tr_h"], o["rv7"]) - (r["yb"] + r["ya"]) / 2) * 100)
    sp, gap = np.array(sp), np.array(gap)
    print("**Spread of rungs within 1 sd of the perp (index-live frames, two-sided quotes)**: n = %d rung-frames; spread in cents: mean %.2f, median %.1f, p25 %.1f, p75 %.1f, max %.1f; "
          "share with spread <= 2c: %.0f%%. Taker fee at P=0.5 is %.2fc per contract. "
          "Median |model fair(7d RV) - ladder mid| on the same rungs: %.1fc (p90 %.1fc).\n" % (
              len(sp), sp.mean(), np.median(sp), pct(sp, 25), pct(sp, 75), sp.max(), 100 * np.mean(sp <= 2), 100 * fee_pc(0.5), np.median(gap), pct(gap, 90)))
    table(["hours to close", "rung-frames within 1 sd", "median spread c", "mean spread c"],
          [[nm, len(bybk[nm]), "%.1f" % np.median(bybk[nm]) if bybk[nm] else "n/a", "%.2f" % np.mean(bybk[nm]) if bybk[nm] else "n/a"] for nm, _, _ in BUCKETS])


def main():
    S, obs, nframes = load_obs()
    s0_checks(S, obs, nframes)
    print("### S1. Ladder-implied vol by hours to close vs trailing realised vol\n")
    res = s1(obs, MIN_RUNGS, "PRIMARY: index-live frames")
    s1_extra(res)
    s1b(S)
    print("Variants tried (all printed; none selected):\n")
    s1(obs, 2, "variant A: index-live frames", True)
    s1(obs, MIN_RUNGS, "variant B: ALL frames incl. weekend closure and 22-23Z break (stale ref)", False)
    obsC = [dict(o, spot=o["pmid"]) for o in obs if not math.isnan(o["pmid"])]
    s1(obsC, MIN_RUNGS, "variant C: index-live frames, spot = perp bid/ask mid instead of ref", True)
    pc_ = s2(S, obs)
    s3(S, obs, pc_)


if __name__ == "__main__":
    main()
