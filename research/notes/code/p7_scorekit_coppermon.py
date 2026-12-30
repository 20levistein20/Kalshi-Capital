#!/usr/bin/env python3
"""P7 SCORING KIT: KXCOPPERMON-26DEC3117 (copper close price, month-end 2026-12-31 5:00 PM EST = 22:00Z).  READ-ONLY.

  python3 -I research/notes/code/p7_scorekit_coppermon.py                  # the real score; prints WAITING (exit 0) until the ledger holds a result
  python3 -I research/notes/code/p7_scorekit_coppermon.py --dry-run        # the same code path on a PRIOR settled copper close on a month-end (default KXCOPPERD-26NOV3017)
  python3 -I research/notes/code/p7_scorekit_coppermon.py --dry-run --event K:KXCOPPERW-26DEC1817   # any other settled copper event in the history

FROZEN (research/notes/p7-coppermon-live-freeze-2026-12-29.md, "Frozen forecast" and "Pre-registered scoring"; the full 40-strike JSON is the
FROZEN_JSON line of research/notes/p7-coppermon-live-rerun-2026-12-29.out.txt, read from there and checked against its SHA-256 e77f35e6...):
  frame 2026-12-29 10:30:41Z, ref 5.4915, s 0.0204 (base), bands x0.75 / x1.25; YES iff unrounded settle >= K + 0.005.
Pre-registered scoring, copied from the note:
  1. After 12-31 22:00Z take the settle value (the event's result in settled.json per rung; the print in settle_values.json or panel.prints).
     Score the frozen base P and the ladder's 10:30Z mid on the same strikes (the 6 listed plus every other strike in the JSON with P in 0.01-0.99):
     Brier and log loss, clip 0.01-0.99, one event = one bet.
  2. Benchmark order named in advance: (a) the 10:30Z ladder mid, (b) the last two-sided mid before 21:00Z on 12-31 (the thin-ladder warning: use
     last trade if the mid is wider than 10c), (c) the frozen model. Report all three; "model beats the ladder" needs a Brier lower on this one
     event AND is worth nothing alone (n = 1).
  3. Also report the settle minus the perp ref at 22:00Z (the Pyth basis, in bp), the sign of the ladder centre's error, and whether the print
     landed inside the x0.75 / x1.25 band's central 90%.
  4. Kill/keep: a model-minus-mid gap above 5c on the 12-31 21:00-21:55Z frames that points at the settled side on 3 or more rungs is a lead to
     measure on the next month-end (KXCOPPERMON ends monthly: Jan 2027), not a seat. No seat on n = 1.

READINGS this script had to choose (printed again where they bite; none changes a frozen number):
  * "the 6 listed": the 6 strikes with a two-sided ladder mid in the 10:30:41Z frame (5.27 5.33 5.39 5.45 5.51 5.63).  The model's 9 strikes with
    P in 0.01-0.99 are also scored (model only; benchmarks have no value on 5.57, 5.69, 5.75).  The headline comparison is on the strikes where
    the model AND the benchmark in question both have a value (and on the strikes all three have a value).
  * (b) last two-sided mid at or before 21:00:00Z; if its spread is wider than 10c the rung's value is the `last` trade field of the last frame
    at or before 21:00Z holding the rung (the note's own fallback).  The unconditional mid and the last trade are printed as extras.
  * rung results: panel.outcomes first; a strike with no recorded result takes its result from the settlement print (v > K, the print has 2 dp,
    which is the same as 'unrounded >= K + 0.005'), labelled DERIVED; a disagreement between the two is printed.
  * rule 4 "on 3 or more rungs": counted two ways, on one frame (stricter, the headline) and on any frame of the window.
No look-ahead: the model is the frozen JSON; ladder values are the frames' own quotes at or before the stated instant; the result is only read after.
The DRY RUN builds a PLACEHOLDER forecast (not the frozen one) from the perp candle archive at the same horizon before that event's close and is NOT a score of anything.
Nothing is written.  No network, no account tool, no random numbers.
"""
import datetime as dt
import hashlib
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_scorekit_common as C  # noqa: E402

panel = C.panel
D = str(C.DATA)
EVENT = "KXCOPPERMON-26DEC3117"
FREEZE_NOTE = "research/notes/p7-coppermon-live-freeze-2026-12-29.md"
FREEZE_OUT = "research/notes/p7-coppermon-live-rerun-2026-12-29.out.txt"
SRC = {FREEZE_NOTE: "9e1adeb9b854b6e0545fb4d4b0ddbbc64f004dfdbd8032904d5b02051f1c85ec",
       FREEZE_OUT: "2e75e06be2f38ea9e3122b015e7d5ca67557d6d684cc08b02ba294046edc2327"}
JSON_SHA = "e77f35e61f3c1a488203a62a60a5814e4316791b54af569da8eaa75868d5615b"
FREEZE_FRAME_TS = C.ts_of("2026-12-29T10:30:41+00:00")          # the frame's ts is 1798540241.6466; matched within 2 s
CLOSE_LIVE = 1798754400.0                                          # 2026-12-31 22:00:00Z
BENCH_B_LEAD_S = 3600                                              # 21:00Z = one hour before the close
WIN4 = (3600, 300)                                                 # frames 21:00:00 .. 21:55:00Z = close-3600 .. close-300
NOTE_MIDS = {5.27: 0.960, 5.33: 0.905, 5.39: 0.795, 5.45: 0.625, 5.51: 0.410, 5.63: 0.125}   # the table of the frozen note
P_RANGE = (0.01, 0.99)
WIDE = 0.10
GAP4 = 0.05
Z90 = 1.6448536269514722
HORIZON_H = 59.49


def kfmt(k):
    return f"{k:.2f}"


def rid(rows, event, k):
    for i in (f"K:{event}-T{k:g}", f"K:{event}-T{kfmt(k)}"):
        if i in rows:
            return i
    return f"K:{event}-T{kfmt(k)}"


# ----------------------------------------------------------------------------------------------------------- frozen forecast
def load_frozen():
    t = open(C.ROOT / FREEZE_OUT).read()
    m = re.search(r"^FROZEN_JSON (.*)$", t, re.M)
    if not m:
        return None, "FROZEN_JSON line not found"
    line = m.group(1)
    h = hashlib.sha256(line.encode()).hexdigest()
    if h != JSON_SHA:
        return None, f"FROZEN_JSON sha256 {h} != registered {JSON_SHA}"
    j = json.loads(line)
    fz = {"label": "FROZEN 2026-12-29 10:30:41Z", "ref": j["perp_ref"], "s": j["s_base"],
          "p": {float(k): (v["base"], v["vol_x0.75"], v["vol_x1.25"]) for k, v in j["p_above"].items()}}
    return fz, h


# ----------------------------------------------------------------------------------------------------------- data access
def collect_live(event, start):
    """rows: id -> [(ts, yb, ya, last)], perps: [(ts, ref)] over the recorded frames (30-min and near-close) from `start`."""
    pre = "K:" + event + "-"
    rows, perps, close, last_ts = {}, [], {}, None
    for fr in panel.frames(D, start=start, fine=True):
        ts = fr.get("ts")
        if ts is None:
            continue
        last_ts = ts
        pp = (fr.get("perps") or {}).get("P:KXCOPPERPERP")
        if pp and pp.get("ref") is not None:
            perps.append((ts, pp["ref"]))
        for m in fr["markets"]:
            i = m["id"]
            if i.startswith(pre):
                rows.setdefault(i, []).append((ts, m.get("yb"), m.get("ya"), m.get("last")))
                if m.get("close"):
                    close[i] = m["close"]
    return rows, perps, close, last_ts


def collect_hist(event, close_ts):
    pre = "K:" + event + "-"
    rows, last_ts = {}, None
    for gen in (panel.history_frames(D, start=close_ts - 200 * 3600, end=close_ts + 3600),
                panel.frames(D, start=close_ts - 200 * 3600, end=close_ts + 3600)):
        for fr in gen:
            ts = fr.get("ts")
            if ts is None:
                continue
            last_ts = ts
            for m in fr["markets"]:
                i = m["id"]
                if i.startswith(pre):
                    rows.setdefault(i, []).append((ts, m.get("yb"), m.get("ya"), m.get("last")))
    for v in rows.values():
        v.sort(key=lambda r: r[0])
    return rows, last_ts


def two_sided(rs, upto=None, at_least=None):
    return [r for r in rs if r[1] is not None and r[2] is not None and (upto is None or r[0] <= upto) and (at_least is None or r[0] >= at_least)]


def mid_at(rs, t, tol=2.0):
    fa = [r for r in rs if abs(r[0] - t) < tol and r[1] is not None and r[2] is not None]
    return (fa[-1][1] + fa[-1][2]) / 2 if fa else None


def bench_values(rows, event, strikes, t_a, t_b):
    """(a) mid at the frame ts t_a; (b) last two-sided mid at or before t_b, last-trade fallback when its spread is wider than 10c."""
    A, B, Bmid, Btr, lines = {}, {}, {}, {}, []
    for k in strikes:
        rs = rows.get(rid(rows, event, k), [])
        a = mid_at(rs, t_a)
        if a is not None:
            A[k] = a
        ts2 = two_sided(rs, upto=t_b)
        lt = [r for r in rs if r[0] <= t_b and r[3] is not None]
        if lt:
            Btr[k] = lt[-1][3]
        head = f"    K {k:.2f}: (a) mid {C.fmt(a) if a is not None else '  n/a '}"
        if ts2:
            r = ts2[-1]
            Bmid[k] = (r[1] + r[2]) / 2
            wide = (r[2] - r[1]) > WIDE + 1e-9
            if not wide:
                B[k] = Bmid[k]
            elif k in Btr:
                B[k] = Btr[k]
            lines.append(f"{head} | (b) last two-sided mid {Bmid[k]:.3f} spread {r[2] - r[1]:.2f} frame {C.utc(r[0])}"
                         + (f" WIDE -> last trade {C.fmt(Btr.get(k), 2)}" if wide else ""))
        else:
            lines.append(f"{head} | (b) no two-sided frame at or before the cutoff" + (f"; last trade {C.fmt(Btr[k], 2)}" if k in Btr else ""))
    return A, B, Bmid, Btr, lines


# ----------------------------------------------------------------------------------------------------------- ladder fit (the study's convention)
def fit_ladder(mids, ref):
    """Least squares over rung MIDS in 0.03-0.97: P(S>K+.005) = N((u - ln(K+.005) - s^2/2)/s), u = ln(implied spot).  Returns (S*, s, rss, n) or None."""
    pts = [(k, m) for k, m in sorted(mids.items()) if 0.03 <= m <= 0.97]
    if len(pts) < 3:
        return None

    def rss(u, s):
        return sum((C.ncdf((u - math.log(k + 0.005) - s * s / 2) / s) - m) ** 2 for k, m in pts)
    uc, sc = math.log(ref), 0.035
    du, ds = 0.06, 0.034
    best = None
    for step in (0.001, 0.0001, 0.00001):
        best = None
        nu, ns = int(round(du / step)), int(round(ds / step))
        for a in range(-nu, nu + 1):
            u = uc + a * step
            for b in range(-ns, ns + 1):
                s = sc + b * step
                if s <= 0.0005:
                    continue
                r = rss(u, s)
                if best is None or r < best[0]:
                    best = (r, u, s)
        uc, sc = best[1], best[2]
        du = ds = step * 12
    return math.exp(best[1]), best[2], best[0], len(pts)


# ----------------------------------------------------------------------------------------------------------- scoring + report
def pct(x):
    return "  n/a " if x is None else f"{x:.3f}"


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def score_report(ctx):
    """ctx: event, dry, frozen {ref, s, p{K:(base,lo,hi)}}, rows, y {k:0/1}, y_src, print_v, t_a (freeze frame ts), close, perp_close (ref, ts, offset s) or None."""
    fz, rows, y, close, event = ctx["frozen"], ctx["rows"], ctx["y"], ctx["close"], ctx["event"]
    t_b = close - BENCH_B_LEAD_S
    strikes_model = sorted(k for k, (b, lo, hi) in fz["p"].items() if P_RANGE[0] <= b <= P_RANGE[1])
    A, B, Bmid, Btr, lines = bench_values(rows, event, strikes_model, ctx["t_a"], t_b)
    A_all = {}
    for k in fz["p"]:                                   # (a) at every strike the freeze frame quoted, for the ladder fit
        a = mid_at(rows.get(rid(rows, event, k), []), ctx["t_a"])
        if a is not None:
            A_all[k] = a
    print(f"\n  MODEL STRIKES (frozen base P in {P_RANGE[0]}-{P_RANGE[1]}): {', '.join(kfmt(k) for k in strikes_model)}  ({len(strikes_model)})")
    print(f"  (a) ladder mid at the freeze frame {C.utc(ctx['t_a'])}: {len(A)} of {len(strikes_model)} model strikes have a two-sided mid ({', '.join(kfmt(k) for k in sorted(A))})")
    print("  BENCHMARK DETAIL")
    print("\n".join(lines))
    ks = [k for k in strikes_model if k in y]
    miss_y = [k for k in strikes_model if k not in y]
    if miss_y:
        print(f"  !!! no result for strikes {[kfmt(k) for k in miss_y]}: not scored")
    yy = {k: y[k] for k in ks}
    forecasts = {"MODEL base": {k: fz["p"][k][0] for k in ks}, "MODEL x0.75": {k: fz["p"][k][1] for k in ks},
                 "MODEL x1.25": {k: fz["p"][k][2] for k in ks}, "(a) mid freeze": {k: v for k, v in A.items() if k in yy},
                 "(b) mid/trade <21Z": {k: v for k, v in B.items() if k in yy}}
    forecasts = {n: v for n, v in forecasts.items() if v}
    print("\n  RESULTS: " + ", ".join(f"{kfmt(k)}={'YES' if yy[k] else 'NO'}" + ("*" if ctx['y_src'].get(k) == 'DERIVED' else "") for k in ks)
          + ("   (* = result derived from the settlement print, no recorded result)" if any(ctx['y_src'].get(k) == 'DERIVED' for k in ks) else ""))
    if not ks:
        print("  nothing to score")
        return None
    C.score_block("RUNG SCORES (P(YES); 'MODEL' = frozen forecast, '(a)' '(b)' = benchmarks of the registered order)", ks, yy, forecasts,
                  sets={"all model strikes with a result": ks, "bracketing four": C.bracketing(ks, yy)},
                  bench=tuple(n for n in forecasts if n.startswith("(")))

    def sc(f, kk):
        return (mean([C.brier(f[k], yy[k]) for k in kk]), mean([C.logloss(f[k], yy[k]) for k in kk]))
    base = forecasts["MODEL base"]
    out = {}
    print("\n  HEADLINE (registered order a, b, c; one event = one bet; means over the strikes where each value exists)")
    for nm, f in (("(a) 10:30Z ladder mid", A), ("(b) last mid/trade before 21:00Z", B)):
        kk = [k for k in ks if k in f]
        if not kk:
            print(f"    {nm}: no scorable strike")
            out[nm] = None
            continue
        (bm, lm), (bb, lb) = sc(base, kk), sc(f, kk)
        out[nm] = (bm, bb)
        print(f"    {nm}: {len(kk)} strikes ({', '.join(kfmt(k) for k in kk)})   Brier model {bm:.4f} vs benchmark {bb:.4f}   log loss model {lm:.4f} vs benchmark {lb:.4f}"
              f"   -> model Brier {'LOWER' if bm < bb else 'NOT lower'} by {abs(bm - bb):.4f}")
    triple = [k for k in ks if k in A and k in B]
    if triple:
        print(f"    same {len(triple)} strikes for all three ({', '.join(kfmt(k) for k in triple)}):  Brier model {sc(base, triple)[0]:.4f}  (a) {sc(A, triple)[0]:.4f}  (b) {sc(B, triple)[0]:.4f}"
              f"   log loss model {sc(base, triple)[1]:.4f}  (a) {sc(A, triple)[1]:.4f}  (b) {sc(B, triple)[1]:.4f}")
    allm = sc(base, ks)
    print(f"    (c) the frozen model on all {len(ks)} scored model strikes: Brier {allm[0]:.4f}  log loss {allm[1]:.4f}"
          + "".join(f"   [{n} Brier {sc(forecasts[n], ks)[0]:.4f}, log loss {sc(forecasts[n], ks)[1]:.4f}]" for n in ("MODEL x0.75", "MODEL x1.25") if n in forecasts))
    for nm, f in {"last two-sided mid before 21:00Z at ANY spread": Bmid, "last-trade field before 21:00Z": Btr}.items():
        kk = [k for k in ks if k in f]
        if kk:
            print(f"    extra (not the registered (b)): {nm}: {len(kk)} strikes, Brier benchmark {sc(f, kk)[0]:.4f} vs model {sc(base, kk)[0]:.4f}")

    # item 3
    print("\n  ITEM 3  (print vs the perp, the ladder centre, the band)")
    v = ctx["print_v"]
    if v is None:
        print("    settlement print not in panel.prints: settle-minus-ref, centre error and band membership NOT computable")
    else:
        pc = ctx["perp_close"]
        if pc:
            print(f"    settle (print) {v} minus perp ref at the close: ref {pc[0]:.4f} (frame/candle {C.utc(pc[1])}, {pc[2]:+.0f} s from the close): {1e4 * math.log(v / pc[0]):+.1f} bp"
                  f" (Pyth-vs-ref basis plus the print's 2-dp rounding of +/-{1e4 * 0.005 / v:.1f} bp)")
        else:
            print("    no frame with a perp ref within 10 minutes of the close: settle-minus-ref at the close NOT computable")
        print(f"    settle (print) {v} minus the FROZEN perp ref {fz['ref']}: {1e4 * math.log(v / fz['ref']):+.1f} bp")
        fit = fit_ladder(A_all, fz["ref"])
        if fit:
            sstar, s_fit, rss, n = fit
            e = v - sstar
            print(f"    ladder centre at the freeze frame (least squares on {n} mids, driftless lognormal, rule K+0.005): implied spot {sstar:.4f}"
                  f" ({1e4 * math.log(sstar / fz['ref']):+.1f} bp from the ref), s {s_fit:.4f} (model s {fz['s']}), rss {rss:.5f}")
            print(f"    SIGN of the ladder centre's error (print - implied spot): {e:+.4f} ({1e4 * math.log(v / sstar):+.1f} bp): the ladder centre was "
                  f"{'TOO LOW (print above it)' if e > 0 else 'TOO HIGH (print below it)' if e < 0 else 'exact'}; the model's centre (the ref): print - ref = {v - fz['ref']:+.4f}")
        else:
            print("    ladder centre: fewer than 3 usable mids (0.03-0.97) at the freeze frame: sign of the centre's error NOT computable")
        u = math.log(fz["ref"])
        for nm, mult in (("x0.75", 0.75), ("base", 1.0), ("x1.25", 1.25)):
            s = fz["s"] * mult
            lo, hi = math.exp(u - s * s / 2 - Z90 * s), math.exp(u - s * s / 2 + Z90 * s)
            print(f"    central 90% of the {nm} band (s {s:.4f}): {lo:.4f} .. {hi:.4f}: print {v} is {'INSIDE' if lo <= v <= hi else 'OUTSIDE'}")

    # item 4
    print("\n  ITEM 4  (gap model - mid above 5c on the frames 21:00-21:55Z, pointing at the settled side)")
    w0, w1 = close - WIN4[0], close - WIN4[1]
    per_frame, per_rung, n_frames = {}, {}, set()
    for k, (b, lo, hi) in sorted(fz["p"].items()):
        if k not in y:
            continue
        for r in two_sided(rows.get(rid(rows, event, k), []), upto=w1, at_least=w0):
            n_frames.add(r[0])
            gap = b - (r[1] + r[2]) / 2
            if (y[k] == 1 and gap > GAP4) or (y[k] == 0 and gap < -GAP4):
                per_frame.setdefault(r[0], set()).add(k)
                per_rung.setdefault(k, []).append((r[0], gap))
    print(f"    frames in the window with a scored two-sided rung: {len(n_frames)}   ({C.utc(w0)} .. {C.utc(w1)})")
    mx = max((len(s) for s in per_frame.values()), default=0)
    bestf = max(per_frame, key=lambda t: len(per_frame[t])) if per_frame else None
    print(f"    reading A (stricter, headline): most rungs on ONE frame meeting 'gap > 5c toward the settled side': {mx}"
          + (f" (frame {C.utc(bestf)}: {', '.join(kfmt(k) for k in sorted(per_frame[bestf]))})" if bestf else ""))
    print(f"    reading B: distinct rungs meeting it on ANY frame of the window: {len(per_rung)} ({', '.join(kfmt(k) for k in sorted(per_rung))})")
    for k in sorted(per_rung):
        g = max(per_rung[k], key=lambda x: abs(x[1]))
        print(f"      K {k:.2f} ({'YES' if y[k] else 'NO'}): {len(per_rung[k])} frame(s), largest gap {g[1] * 100:+.1f}c at {C.utc(g[0])}")

    print("\n  VERDICT" + ("  (DRY RUN ON A PRIOR EVENT WITH A PLACEHOLDER FORECAST: NOT A SCORE OF THE FROZEN FORECAST)" if ctx["dry"]
                         else "  (pre-registered rule, p7-coppermon-live-freeze-2026-12-29.md)"))
    for nm in ("(a) 10:30Z ladder mid", "(b) last mid/trade before 21:00Z"):
        o = out.get(nm)
        print(f"    2 model vs {nm}: " + ("NOT SCORABLE (no value on any scored strike)" if o is None else
              f"model Brier {o[0]:.4f} vs {o[1]:.4f} -> MODEL BEATS THE LADDER ON THIS ONE EVENT" if o[0] < o[1]
              else f"model Brier {o[0]:.4f} vs {o[1]:.4f} -> MODEL DOES NOT BEAT IT"))
    print(f"    4 kill/keep: reading A (one frame) {'TRIGGERED: a LEAD to measure on the next month-end (Jan 2027), not a seat' if mx >= 3 else 'NOT triggered'};"
          f" reading B (any frame) {'would trigger' if len(per_rung) >= 3 else 'not triggered'}")
    print("    n = 1 event (n_eff = 1): a model-beats-ladder Brier is worth nothing alone; NO SEAT, NO TRADE, no copper month-end bot comes from this score.")
    return out


# ----------------------------------------------------------------------------------------------------------- placeholder forecast for the dry run
def closed(ts):
    d = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
    wd = d.weekday()          # Mon=0
    return (wd == 4 and d.hour >= 22) or wd == 5 or (wd == 6 and d.hour < 23)


def placeholder_forecast(close_ts, strikes):
    """Same shape as the frozen forecast, built from the perp candle archive only (candles ending at or before the freeze instant):
    centre = last candle close, sigma = 14-day hourly realised vol (annualised, sqrt 8760), T_open = hours to the close less the assumed weekly
    closure (Fri 22:00Z -> Sun 23:00Z), reopen-gap variance = mean squared jump across prior closures >= 24 h, once per closure ahead.  PLACEHOLDER."""
    t0 = close_ts - HORIZON_H * 3600
    cs = [c for c in panel.perp_candles(D).get("KXCOPPERPERP", []) if c[0] <= t0]
    if len(cs) < 48:
        return None, "perp candle archive too short at that date"
    ref = cs[-1][4]
    win = [c for c in cs if c[0] > t0 - 14 * 86400]
    rets = [math.log(b[4] / a[4]) for a, b in zip(win, win[1:]) if abs(b[0] - a[0] - 3600) < 1]
    sig = math.sqrt(sum(r * r for r in rets) / len(rets) * 8760) if len(rets) >= 24 else 0.25
    gaps = [math.log(b[1] / a[4]) for a, b in zip(win, win[1:]) if b[0] - a[0] >= 24 * 3600]
    g2 = sum(g * g for g in gaps) / len(gaps) if gaps else 0.0
    h_open, n_gap, t, prev = 0.0, 0, t0, closed(t0)
    while t < close_ts:
        c = closed(t)
        if not c:
            h_open += min(600.0, close_ts - t) / 3600
        if prev and not c:
            n_gap += 1
        prev, t = c, t + 600
    s = math.sqrt(sig * sig * h_open / 8760 + n_gap * g2)
    p = {k: tuple(C.ncdf((math.log(ref) - math.log(k + 0.005) - (s * m) ** 2 / 2) / (s * m)) for m in (1.0, 0.75, 1.25)) for k in strikes}
    return {"ref": ref, "s": round(s, 4), "t0": t0, "p": p,
            "desc": f"candle ref {ref} (candle ending {C.utc(cs[-1][0])}), sigma {sig:.4f} from {len(rets)} hourly returns, T_open {h_open:.1f} h, {n_gap} reopen gap(s) at g2 {g2:.2e}, s {s:.4f}"}, None


# ----------------------------------------------------------------------------------------------------------- results and main
def results_for(event, strikes, out, print_v):
    y, src, notes = {}, {}, []
    for k in strikes:
        for i in (f"K:{event}-T{k:g}", f"K:{event}-T{kfmt(k)}"):
            r = out.get(i)
            if r is not None and r[0] in (0, 1):
                y[k], src[k] = int(round(r[0])), "outcome"
                break
        if print_v is not None:
            d = 1 if print_v > k + 0.005 else 0
            if k in y and y[k] != d:
                notes.append(f"!!! DISAGREE at K {kfmt(k)}: outcome {y[k]} vs print-derived {d}")
            if k not in y:
                y[k], src[k] = d, "DERIVED"
    return y, src, notes


def main():
    argv = sys.argv[1:]
    dry = "--dry-run" in argv
    ev_arg = argv[argv.index("--event") + 1] if "--event" in argv else "K:KXCOPPERD-26NOV3017"
    C.banner("P7 SCORE KIT  KXCOPPERMON-26DEC3117 (copper close price, month-end 2026-12-31 22:00Z)" if not dry else
             f"P7 SCORE KIT DRY RUN of the KXCOPPERMON scorer on a PRIOR settled copper close: {ev_arg}")
    print("FROZEN SOURCES")
    for p, h in SRC.items():
        C.check_note(p, h)
    fz, h = load_frozen()
    if fz is None:
        print(f"  !!! FROZEN JSON: {h}\n  REFUSING TO SCORE: the frozen forecast cannot be verified (exit 2)")
        sys.exit(2)
    print(f"  FROZEN_JSON sha256 {h} == registered (e77f35e6...); strikes {len(fz['p'])}; ref {fz['ref']}; s {fz['s']}; frame {C.utc(FREEZE_FRAME_TS)}")
    out, prints = panel.outcomes(D), panel.prints(D)

    if not dry:
        event = EVENT
        rows, perps, close_d, last_ts = collect_live(event, FREEZE_FRAME_TS - 600)
        close = max(close_d.values()) if close_d else CLOSE_LIVE
        n_res = sum(1 for k in fz["p"] if any(out.get(i) is not None for i in (f"K:{event}-T{k:g}", f"K:{event}-T{kfmt(k)}")))
        pr = prints.get("K:" + event)
        print(f"\n  ledger last frame {C.utc(last_ts)}; close {C.utc(close)}; recorded rungs {len(rows)}; frozen strikes with a result {n_res}; settlement print {pr.get('v') if pr else None}")
        if n_res == 0 and not pr:
            n_after = len({r[0] for rs in rows.values() for r in rs if r[0] >= close - 3600})
            print(f"\n  WAITING: {event} has no result and no settlement print in the ledger yet (close {C.utc(close)}; the ledger settles minutes to hours after the close:"
                  " rerun after 2026-12-31 22:30Z and again later).")
            print(f"  readiness: freeze-frame ({C.utc(FREEZE_FRAME_TS)}) rows present for {sum(1 for rs in rows.values() if mid_at(rs, FREEZE_FRAME_TS) is not None)} two-sided rungs;"
                  f" frames of the event at or after 21:00Z on 12-31 so far: {n_after}")
            return
        print_v = pr.get("v") if pr else None
        y, ysrc, notes = results_for(event, sorted(fz["p"]), out, print_v)
        for n in notes:
            print("  " + n)
        mids = {k: mid_at(rows.get(rid(rows, event, k), []), FREEZE_FRAME_TS) for k in NOTE_MIDS}
        same = all(mids[k] is not None and abs(mids[k] - NOTE_MIDS[k]) < 0.0006 for k in NOTE_MIDS)
        print(f"  FREEZE-FRAME CHECK: ledger mids at {C.utc(FREEZE_FRAME_TS)} for the note's 6 strikes "
              + ("IDENTICAL to the note table" if same else "!!! DIFFER from the note table: " + str(mids)))
        pc = None
        if perps:
            near = min(perps, key=lambda p: abs(p[0] - close))
            if abs(near[0] - close) <= 600:
                pc = (near[1], near[0], near[0] - close)
        if print_v is None:
            print("  note: results are in the ledger but the settlement print is not (panel.prints): item 3 is not computable")
        score_report(dict(event=event, dry=False, frozen=fz, rows=rows, y=y, y_src=ysrc, print_v=print_v, t_a=FREEZE_FRAME_TS, close=close, perp_close=pc))
        return

    # ---- dry run
    event = ev_arg[2:] if ev_arg.startswith("K:") else ev_arg
    pr = prints.get("K:" + event)
    if not pr:
        print(f"  no settlement print for {ev_arg} in panel.prints: pick a settled event")
        return
    close = pr["close"]
    print(f"\n  DRY-RUN EVENT {ev_arg}: series {pr.get('series')}, close {C.utc(close)}, print {pr['v']} ({pr.get('n')} rungs, src {pr.get('src')}).")
    print("  WHY THIS EVENT: panel.history_markets holds NO settled KXCOPPERMON event (the series is not in config history.series, and KXCOPPERHIGHM / KXCOPPERLOWM have no history rows either).")
    print("  The nearest prior settled copper close on the last day of a month is the DAILY ladder KXCOPPERD-26NOV3017 (same underlying, same 5:00 PM EST rule text, same 22:00Z close,")
    print("  50 'above K' rungs, hourly history quotes from 83 h out). It is a daily ladder, not the monthly series: say so wherever this output is used.")
    rows, last_ts = collect_hist(event, close)
    strikes_all = sorted({float(i.rsplit("-T", 1)[1]) for i in rows})
    t_a = max((r[0] for rs in rows.values() for r in rs if r[0] <= close - HORIZON_H * 3600), default=None)
    if t_a is None:
        print("  no frame at the 59.5 h horizon for this event")
        return
    ph, err = placeholder_forecast(close, strikes_all)
    if ph is None:
        print("  " + err)
        return
    print(f"  PLACEHOLDER FORECAST at the frame {C.utc(t_a)} ({(close - t_a) / 3600:.1f} h before the close; the live freeze was {HORIZON_H} h): {ph['desc']}.")
    print("  It stands in for the frozen JSON only so that every line below runs on real settled data; its numbers say nothing about the frozen forecast.")
    y, ysrc, notes = results_for(event, strikes_all, out, pr["v"])
    for n in notes:
        print("  " + n)
    print(f"  results: {sum(1 for k in y if ysrc[k] == 'outcome')} from panel.outcomes, {sum(1 for k in y if ysrc[k] == 'DERIVED')} derived from the print; {len(strikes_all)} strikes recorded")
    cc = [c for c in panel.perp_candles(D).get("KXCOPPERPERP", []) if abs(c[0] - close) <= 3600 and c[0] <= close]
    pc = (cc[-1][4], cc[-1][0], cc[-1][0] - close) if cc else None
    if pc:
        print(f"  perp ref at the close (dry run): close of the hourly candle ending {C.utc(pc[1])} = {pc[0]} (the live run reads the recorded frame's ref)")
    score_report(dict(event=event, dry=True, frozen=ph, rows=rows, y=y, y_src=ysrc, print_v=pr["v"], t_a=t_a, close=close, perp_close=pc))


if __name__ == "__main__":
    main()
