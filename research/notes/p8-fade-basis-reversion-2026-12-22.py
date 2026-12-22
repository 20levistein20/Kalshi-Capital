#!/usr/bin/env python3
"""P8 ladder-overreaction fade: does the entry signal revert after fees, and does a ladder-fit-anchored fair change it?
(2026-12-22). READ-ONLY research script.   Run from anywhere:  python3 -I research/notes/p8-fade-basis-reversion-2026-12-22.py

Reads only data/snaps/*/*.json.gz, data/episodes/*/steps.jsonl.gz, data/meta/{settled,perp_tape,perp_bars}.json,
data/cache/perp_candles.json, and the TEXT of strategies/p8_flow/p8_ladder_overreaction_fade_m3.py (parsed with ast to read
its PARAMS dict; nothing from engine/ or strategies/ is imported or executed). Writes nothing, no network, no Kalshi tool.

What it replicates (m3 on_tick entry loop, one frame = one tick, "now" = the frame's ts):
  perp open; S = ref/cs; vol = 0.5*prior + 0.5*realised (hourly closes, steps > 3960 s skipped, >= 24 steps), clamped to
  [0.75*prior, 2*prior]; rung with yb/ya, strike, close; 40 min <= time to close <= 30 h; ya - yb <= max_spread; |jump| >= jump_min
  (jump = mid_now - mid_prev on the previous frame that holds the rung, gap <= 5400 s); S_prev = latest tape ref <= t_prev;
  f_now, f_prev = lognormal P(above K); excess = jump - (f_now - f_prev); |excess| >= jump_min, same sign as jump;
  p_lo <= f_now <= p_hi; |f_now - mid_prev| <= max_gap; side opposite the excess; ask < 0.97; fair_side - (ask + fee/ct) >= margin.
What it does NOT replicate: max_open, held positions, resting orders, the calendar gates (series close / perp reopen; they
are emulated as a flag column only), the engine's fill model, size_mult.
Variant (b): the same rule with S and S_prev both shifted by a CAUSAL offset = median over the last 4..12 earlier open-perp
frames (at most 8 h old) of (ladder-fit centre c - ref/cs) of the same series (front-event fit).
"""
import ast
import bisect
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import statistics
import warnings

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = lambda *p: os.path.join(ROOT, "data", *p)
Z = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%m-%d %H:%M")
YEAR_S = 365.0 * 86400.0
NCDF = statistics.NormalDist().cdf
BOOT_B, BOOT_SEED = 4000, 20261222


def hdr(s):
    print("\n" + "=" * 110 + "\n" + s + "\n" + "=" * 110)


def med(a):
    return float(np.median(a)) if len(a) else float("nan")


def fm(x, nd=2):
    return "   n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:{6 + nd - 2}.{nd}f}"


# --------------------------------------------------------------------------------------------- constants from the m3 file
SRC = open(os.path.join(ROOT, "strategies", "p8_flow", "p8_ladder_overreaction_fade_m3.py")).read()
PARAMS = None
for node in ast.walk(ast.parse(SRC)):
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "PARAMS" for t in node.targets):
        PARAMS = ast.literal_eval(node.value)
P = type("P", (), PARAMS)
SERIES = PARAMS["series"]                         # series -> perp ticker
ORDER = ["KXGOLDD", "KXWTI", "KXBRENTD"]
TAKER_RATE = 0.07                                  # config/fund.json fees.kalshi.taker (verified by grep, read not computed)
WTI_PRINT_UTC = (19, 30)                           # ASSUMED print time, same assumption as the basis audit
OFF_MIN_N, OFF_MAX_N, OFF_MAX_AGE_S = 4, 12, 8 * 3600
MID_LO, MID_HI, FIT_MAX_SPREAD, FIT_MIN_RUNGS = 0.03, 0.97, 0.05, 5
PERP_MAX_SPREAD_BPS, PERP_MAX_DEV = 60.0, 0.01     # open-ok perp class from the basis audit (never binds there)
USUAL_EDGE_C = P.margin * 100.0                    # "usual edge" = the bot's own entry margin (3c); flag threshold 3x = 9c

# --------------------------------------------------------------------------------------------- load
FR = []
for fn in sorted(glob.glob(D("snaps", "*", "*.json.gz"))):
    d = json.load(gzip.open(fn))
    mk = d["markets"]
    FR.append({"ts": d["ts"], "ok": d["ok"], "markets": mk, "by": {m["id"]: m for m in mk},
               "perps": {p["ticker"]: p for p in d["perps"].values()}})
TAPE = json.load(open(D("meta", "perp_tape.json")))
BARS = json.load(open(D("meta", "perp_bars.json")))
CAND = json.load(open(D("cache", "perp_candles.json")))["candles"]
SETTLED = json.load(open(D("meta", "settled.json")))
TAPE_TS = {k: [r[0] for r in v] for k, v in TAPE.items() if k != "_spread"}
EP_BOOKS, EP_TRADES = {}, {}
for fn in sorted(glob.glob(D("episodes", "*", "steps.jsonl.gz"))):
    for line in gzip.open(fn):
        r = json.loads(line)
        EP_BOOKS[round(r["ts"], 3)] = r["books"]
        for t in r["trades"]:
            EP_TRADES.setdefault(t["t"], {})[(t["ts"], t["yp"], t["n"], t["side"])] = t
EP_TRADES = {k: sorted(v) for k, v in EP_TRADES.items()}

hdr("0. INPUTS, CONSTANTS, CHECKS")
print(f"frames {len(FR)} ({Z(FR[0]['ts'])}Z .. {Z(FR[-1]['ts'])}Z), ok=True in {sum(f['ok'] for f in FR)}; "
      f"spacing min {min(b['ts']-a['ts'] for a,b in zip(FR,FR[1:]))/60:.1f} / median {med([b['ts']-a['ts'] for a,b in zip(FR,FR[1:])])/60:.1f} / max {max(b['ts']-a['ts'] for a,b in zip(FR,FR[1:]))/60:.1f} min")
print(f"perp tape coverage {Z(TAPE['KXGOLDPERP'][0][0])}Z .. {Z(TAPE['KXGOLDPERP'][-1][0])}Z; episode steps {len(EP_BOOKS)}; settled ids {len(SETTLED)}")
_m0 = _m1 = _n = 0
for _t in ORDER:
    _rows, _tts = TAPE[SERIES[_t]], TAPE_TS[SERIES[_t]]
    for _c in CAND[SERIES[_t]]:
        for _off, _acc in ((0, 0), (3600, 1)):
            _i = bisect.bisect_right(_tts, _c[0] + _off) - 1
            if _i >= 0 and _tts[0] <= _c[0] and _c[0] + _off <= _tts[-1]:
                if _off == 0:
                    _n += 1
                if abs(_rows[_i][3] - _c[4]) < 1e-9:
                    if _off == 0:
                        _m0 += 1
                    else:
                        _m1 += 1
print(f"candle timestamp check (hourly candle close vs tape last-trade within the tape window): {_n} candles; close equals the tape last at the row at/before ts: {_m0}; "
      f"at/before ts+3600: {_m1}  (so the candle ts is the period END; candles with ts <= now are causal)")
print("m3 PARAMS parsed from the file by ast (not imported):")
for k in ("series", "vol_prior", "jump_min", "margin", "max_spread", "p_lo", "p_hi", "max_gap", "stop_min", "vol_hn", "vol_w", "vol_floor",
          "cal_after_min", "cal_reopen_min", "notional"):
    print(f"  {k} = {PARAMS[k]}")
print(f"taker fee rate {TAKER_RATE} (read from config/fund.json); usual-edge reference for the flag section = the bot's entry margin {USUAL_EDGE_C:.1f}c (3x = {3*USUAL_EDGE_C:.1f}c); "
      f"offset window {OFF_MIN_N}..{OFF_MAX_N} earlier open frames, max age {OFF_MAX_AGE_S/3600:.0f} h")
for s in ORDER:
    ev = sorted({m["event"] for f in FR for m in f["markets"] if m["series"] == s})
    print(f"  {s}: {len(ev)} events in the snapshots: {', '.join(e[2:] for e in ev)}")


# --------------------------------------------------------------------------------------------- m3 building blocks (copied)
def taker_fee_per(m, px):
    """engine/fees.py kalshi_fee on a 100-lot, per contract (== ctx.cost_per(m, px) - px)."""
    f = m.get("fee") or ["k", 1.0, 0]
    mult = f[1] if len(f) > 1 and f[1] is not None else 1.0
    if px is None:
        return 0.0
    raw = TAKER_RATE * mult * 100 * max(0.0, px * (1.0 - px))
    return (math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0) / 100.0


def prob_above(spot, strike, t_years, vol):
    if spot <= 0 or strike <= 0:
        return None
    if t_years <= 0 or vol <= 0:
        return 1.0 if spot > strike else 0.0
    sd = vol * math.sqrt(t_years)
    return NCDF((math.log(spot / strike) - 0.5 * sd * sd) / sd)


def strike_prob_greater(m, fn):
    s = m.get("strike") or {}
    if s.get("type") in ("greater", "greater_or_equal") and s.get("floor") is not None:
        try:
            return fn(s["floor"])
        except (ValueError, ZeroDivisionError):
            return None
    return None


def hist_mid(m):
    b, a = m.get("yb"), m.get("ya")
    return (b + a) / 2.0 if (b is not None and a is not None) else m.get("last")


def hourly_series(perp, now):
    """ctx.perp_hist(perp,'mid',res='hourly',und=True,n=vol_hn) as of `now`: candle closes (row ts = period END, verified against the
    tape), then the engine's 30-min bars on the hour after the last candle. Causal: candles with ts <= now, bars complete by now."""
    out = [(r[0], r[4]) for r in CAND.get(perp, []) if r[4] is not None and r[0] <= now]
    last = out[-1][0] if out else 0
    for row in BARS.get(perp, []):
        if row[0] > last + 3500 and row[1] is not None and int(row[0]) % 3600 == 0 and row[0] <= now - 1800:
            out.append((row[0], row[1]))
    return out[-int(P.vol_hn):]


def vol_at(ser, perp, now, cs):
    hh = [(t, v / cs) for t, v in hourly_series(perp, now)]
    acc, span, k = 0.0, 0.0, 0
    for (t0_, a_), (t1_, b_) in zip(hh, hh[1:]):
        dt_ = t1_ - t0_
        if a_ and b_ and a_ > 0 and b_ > 0 and 0.0 < dt_ <= 3960.0:
            acc += math.log(b_ / a_) ** 2
            span += dt_
            k += 1
    v = math.sqrt(acc / span * YEAR_S) if (k >= 24 and span > 0) else None
    vp = float(P.vol_prior.get(ser, 0.3))
    vol = vp if v is None else (1.0 - P.vol_w) * vp + P.vol_w * v
    return max(float(P.vol_floor) * vp, min(2.0 * vp, vol)), v, k


def s_prev_at(perp, t_prev, fi_prev, cs):
    """m3 tape_at: latest tape ref/cs at or before t_prev, <= 3600 s old. Before the tape starts (24 h file) the previous frame's own
    snapshot ref (== the tape row of that tick) is used; returns (value, source)."""
    rows, tts = TAPE.get(perp, []), TAPE_TS.get(perp, [])
    i = bisect.bisect_right(tts, t_prev) - 1
    if i >= 0 and rows[i][4] is not None and t_prev - tts[i] <= 3600.0 and tts[0] <= t_prev - 1:
        return rows[i][4] / cs, "tape"
    q = FR[fi_prev]["perps"].get(perp)
    if q and q.get("ref") and abs(FR[fi_prev]["ts"] - t_prev) < 1e-6:
        return q["ref"] / (q.get("cs") or 1.0), "snapshot"
    return None, None


# --------------------------------------------------------------------------------------------- ladder fit (copied from the basis audit)
def good_rungs(markets, event):
    out = []
    for m in markets:
        if m["event"] != event or not m.get("strike") or m["strike"]["type"] != "greater":
            continue
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or yb <= 0 or ya <= 0 or ya < yb:
            continue
        mid = (yb + ya) / 2
        if MID_LO - 1e-9 <= mid <= MID_HI + 1e-9 and ya - yb <= FIT_MAX_SPREAD + 1e-9:
            out.append((float(m["strike"]["floor"]), mid))
    return sorted(out)


def fit_ladder(rungs):
    K = np.array([r[0] for r in rungs])
    y = np.array([r[1] for r in rungs])
    span = max(K.max() - K.min(), 1e-9)
    k0 = 0.5 * (K.max() + K.min())
    c_int = None
    for a in range(len(K) - 1):
        if (y[a] - 0.5) * (y[a + 1] - 0.5) <= 0 and y[a] != y[a + 1]:
            c_int = K[a] + (0.5 - y[a]) * (K[a + 1] - K[a]) / (y[a + 1] - y[a])
            break
    starts = [(cc, ww * span) for cc in ([c_int] if c_int is not None else []) + [k0, K.min(), K.max()] for ww in (0.15, 0.5, 1.5)]

    def res(p):
        return norm.cdf((p[0] - K) / math.exp(p[1])) - y

    best = None
    for cc, ww in starts:
        try:
            r = least_squares(res, [cc, math.log(ww)], bounds=([K.min() - 5 * span, math.log(span * 1e-3)], [K.max() + 5 * span, math.log(span * 20)]), x_scale=[span, 1.0])
        except Exception:
            continue
        if best is None or r.cost < best.cost - 1e-15:
            best = r
    if best is None:
        return None
    c, w = float(best.x[0]), math.exp(best.x[1])
    at_bound = (abs(best.x[1] - math.log(span * 1e-3)) < 1e-6) or (abs(best.x[1] - math.log(span * 20)) < 1e-6) or \
               (abs(c - (K.min() - 5 * span)) < 1e-6) or (abs(c - (K.max() + 5 * span)) < 1e-6)
    return dict(c=c, w=w, ok=bool(best.success), bound=bool(at_bound), n=len(K))


# fits: one per (series, frame): the front event (earliest close with a kept fit), open-ok perp class only
OFFS = {s: [] for s in ORDER}       # series -> [(ts, offset, fi)]
fit_cnt = collections.Counter()
for fi, x in enumerate(FR):
    for s in ORDER:
        p = x["perps"].get(SERIES[s])
        if not p:
            continue
        if not p.get("open"):
            fit_cnt[(s, "perp closed (no fit used)")] += 1
            continue
        mid_p = (p["bid"] + p["ask"]) / 2 if (p.get("bid") and p.get("ask")) else None
        if mid_p is None or (p["ask"] - p["bid"]) / mid_p * 1e4 >= PERP_MAX_SPREAD_BPS or abs(mid_p - p["ref"]) / p["ref"] >= PERP_MAX_DEV:
            fit_cnt[(s, "perp quality gate")] += 1
            continue
        evs = sorted({m["event"] for m in x["markets"] if m["series"] == s}, key=lambda e: min(m["close"] for m in x["markets"] if m["event"] == e))
        done = False
        for e in evs:
            rg = good_rungs(x["markets"], e)
            if len(rg) < FIT_MIN_RUNGS:
                continue
            ft = fit_ladder(rg)
            if ft is None or not ft["ok"] or ft["bound"]:
                fit_cnt[(s, "fit failed/at bound")] += 1
                continue
            OFFS[s].append((x["ts"], ft["c"] - p["ref"] / p["cs"], fi))
            fit_cnt[(s, "front-event fit kept")] += 1
            done = True
            break
        if not done:
            fit_cnt[(s, "no event with >= 5 rungs")] += 1
print("\nladder-fit offsets (front event, open-ok perp frames): " + "; ".join(f"{s}: {len(OFFS[s])} fits" for s in ORDER))
for s in ORDER:
    print(f"  {s}: " + ", ".join(f"{k[1]}={v}" for k, v in sorted(fit_cnt.items()) if k[0] == s) +
          (f"; offset c-ref/cs median {med([o for _, o, _ in OFFS[s]]):+.4f}, min {min(o for _, o, _ in OFFS[s]):+.4f}, max {max(o for _, o, _ in OFFS[s]):+.4f}" if OFFS[s] else ""))


def offset_at(s, ts):
    prior = [(t, o) for t, o, _ in OFFS[s] if t < ts and ts - t <= OFF_MAX_AGE_S][-OFF_MAX_N:]
    return (float(np.median([o for _, o in prior])), len(prior)) if len(prior) >= OFF_MIN_N else (None, len(prior))


# --------------------------------------------------------------------------------------------- calendar-gate emulation (flag only)
CAL = {}    # (series, fi) -> reason or None (what m3's cal_block would say at that tick)
for s in ORDER:
    lc, nc_prev, ro = None, None, None
    perp = SERIES[s]
    open_prev = None
    for fi, x in enumerate(FR):
        now = x["ts"]
        fut = [m["close"] for m in x["markets"] if m["series"] == s and m.get("close") and m["close"] > now]
        if nc_prev is not None and nc_prev <= now:
            lc = max(lc or 0.0, nc_prev)
        nc_prev = min(fut) if fut else None
        q = x["perps"].get(perp)
        op = 1 if (q and q.get("open")) else 0
        if open_prev == 0 and op == 1:
            ro = now
        open_prev = op
        r = None
        if lc is not None and 0.0 <= now - lc < P.cal_after_min * 60.0:
            r = "series close"
        elif ro is not None and 0.0 <= now - ro < P.cal_reopen_min * 60.0:
            r = "perp reopen"
        CAL[(s, fi)] = r

# --------------------------------------------------------------------------------------------- the replay
STAGES = ["no_S_prev", "fair_none", "excess_fail", "p_range_fail", "gap_fail", "ask_fail", "margin_fail", "PASS"]
REC = []        # one record per (frame, rung) that clears the jump test; stage per variant
FUN = collections.Counter()
SPREV_SRC = collections.Counter()
SPREV_DIFF = []
for fi in range(1, len(FR)):
    x, xp = FR[fi], FR[fi - 1]
    now = x["ts"]
    for s in ORDER:
        perp = SERIES[s]
        q = x["perps"].get(perp)
        if not q or not q.get("open"):
            continue
        S = (q["ref"] / (q.get("cs") or 1.0)) if q.get("ref") else None
        if not S or S <= 0:
            continue
        cs = q.get("cs") or 1.0
        vol, vraw, vk = vol_at(s, perp, now, cs)
        off, noff = offset_at(s, now)
        for m in x["markets"]:
            if m["series"] != s or m.get("yb") is None or m.get("ya") is None or not m.get("strike") or not m.get("close"):
                continue
            tl = m["close"] - now
            if tl < P.stop_min * 60.0 or tl > 30 * 3600.0:
                continue
            FUN[(s, "rung-frames in time window")] += 1
            if m["ya"] - m["yb"] > P.max_spread:
                continue
            FUN[(s, "+ spread <= max_spread")] += 1
            # previous frame holding the rung (ctx.hist h[-2])
            fj = None
            for k in range(fi - 1, -1, -1):
                if m["id"] in FR[k]["by"]:
                    v = hist_mid(FR[k]["by"][m["id"]])
                    if v is not None:
                        fj = k
                        break
            if fj is None:
                continue
            t_prev, mid_prev = FR[fj]["ts"], hist_mid(FR[fj]["by"][m["id"]])
            mid_now = hist_mid(m)
            if (now - t_prev) > 5400.0 or now - t_prev <= 0:
                continue
            FUN[(s, "+ has prev frame within 5400 s")] += 1
            jump = mid_now - mid_prev
            if abs(jump) < P.jump_min:
                continue
            FUN[(s, "+ |jump| >= jump_min   [jump-rungs]")] += 1
            sp, src = s_prev_at(perp, t_prev, fj, cs)
            if sp is not None and src == "tape":
                qs = FR[fj]["perps"].get(perp)
                if qs and qs.get("ref"):
                    SPREV_DIFF.append(sp - qs["ref"] / (qs.get("cs") or 1.0))
            SPREV_SRC[src] += 1
            rec = dict(fi=fi, fj=fj, s=s, id=m["id"], event=m["event"], ts=now, t_prev=t_prev, close=m["close"], K=float(m["strike"]["floor"]),
                       mid_prev=mid_prev, mid_now=mid_now, jump=jump, S=S, S_prev=sp, sp_src=src, vol=vol, tl=tl, off=off, noff=noff,
                       ya=m["ya"], na=m.get("na"), yb=m["yb"], nb=m.get("nb"), yas=m.get("yas"), ybs=m.get("ybs"), fee=m.get("fee"),
                       cal=CAL[(s, fi)], var={})
            for vname in ("raw", "off"):
                o = 0.0 if vname == "raw" else off
                v = dict(stage=None)
                rec["var"][vname] = v
                if vname == "off" and o is None:
                    v["stage"] = "NO_OFFSET"
                    continue
                if sp is None:
                    v["stage"] = "no_S_prev"
                    continue
                f_now = strike_prob_greater(m, lambda K: prob_above(S + o, K, (m["close"] - now) / YEAR_S, vol))
                f_prev = strike_prob_greater(m, lambda K: prob_above(sp + o, K, max(m["close"] - t_prev, 1.0) / YEAR_S, vol))
                if f_now is None or f_prev is None:
                    v["stage"] = "fair_none"
                    continue
                explained = f_now - f_prev
                excess = jump - explained
                v.update(f_now=f_now, f_prev=f_prev, excess=excess)
                if abs(excess) < P.jump_min or excess * jump <= 0:
                    v["stage"] = "excess_fail"
                    continue
                if not (P.p_lo <= f_now <= P.p_hi):
                    v["stage"] = "p_range_fail"
                    continue
                if abs(f_now - mid_prev) > P.max_gap:
                    v["stage"] = "gap_fail"
                    continue
                side = "N" if excess > 0 else "Y"
                ask = m["ya"] if side == "Y" else m.get("na")
                fs = f_now if side == "Y" else 1.0 - f_now
                v.update(side=side, ask=ask, fs=fs)
                if not ask or ask >= 0.97:
                    v["stage"] = "ask_fail"
                    continue
                fee_in = taker_fee_per(m, ask)
                v.update(fee_in=fee_in, edge=fs - (ask + fee_in))
                if fs - (ask + fee_in) < P.margin:
                    v["stage"] = "margin_fail"
                    continue
                v["stage"] = "PASS"
            REC.append(rec)

hdr("1. FUNNEL (rung-frames; one rung in one frame; adjacent rungs are NOT independent)")
for s in ORDER:
    print(f"  {s}: " + "; ".join(f"{k[1]}: {v}" for k, v in FUN.items() if k[0] == s))
print(f"  S_prev source over jump-rungs: {dict(SPREV_SRC)}; tape-based S_prev minus the previous frame's own snapshot ref/cs: n {len(SPREV_DIFF)}, "
      f"median {med(SPREV_DIFF):+.4f}, max |diff| {max((abs(d) for d in SPREV_DIFF), default=float('nan')):.4f}")
_ad = np.array([abs(d) for d in SPREV_DIFF])
print(f"  tape-based S_prev vs snapshot ref of the previous frame: exactly equal in {np.mean(_ad < 1e-9):.2f} of {len(_ad)}; when different, the tape row is the 2-min-earlier row (round(ts) > t_prev), median |diff| {np.median(_ad[_ad >= 1e-9]) if (_ad >= 1e-9).any() else float('nan'):.4f}, p90 {np.percentile(_ad, 90):.4f}")
for s_ in ORDER:
    vv = [(r["ts"], r["vol"]) for r in REC if r["s"] == s_]
    print(f"  {s_}: vol used at jump-rungs: median {med([v for _, v in vv]):.3f} (prior {PARAMS['vol_prior'][s_]}), min {min(v for _, v in vv):.3f}, max {max(v for _, v in vv):.3f}")
print("  calendar-gate emulation, ticks gated: " + "; ".join(f"{s_} {dict(collections.Counter(v for (ss, _), v in CAL.items() if ss == s_ and v))}" for s_ in ORDER))
for vn, lab in (("raw", "(a) raw ref rule"), ("off", "(b) offset rule")):
    c = collections.Counter((r["s"], r["var"][vn]["stage"]) for r in REC)
    print(f"  stage reached by the {len(REC)} jump-rungs under {lab}:")
    for s in ORDER:
        print(f"    {s:8s} " + ", ".join(f"{st}={c[(s, st)]}" for st in ["NO_OFFSET"] * (vn == "off") + STAGES if c[(s, st)]))


# --------------------------------------------------------------------------------------------- outcomes (independent of the bot's fair)
def sign_of(side):
    return 1.0 if side == "Y" else -1.0


def outcomes(r, vn):
    """Realised outcomes of the candidate (r, variant vn) vs independent values, at +1 and +2 frames."""
    v = r["var"][vn]
    side, ask, fee_in = v["side"], v["ask"], v["fee_in"]
    r_out = {}
    mid0 = r["mid_now"]
    exc, jmp = v["excess"], r["jump"]
    sgn = 1.0 if jmp > 0 else -1.0
    for k in (1, 2):
        d = None
        fk = r["fi"] + k
        if fk < len(FR):
            mk = FR[fk]["by"].get(r["id"])
            if mk is not None and mk.get("yb") is not None and mk.get("ya") is not None:
                midk = (mk["yb"] + mk["ya"]) / 2.0
                bid = mk["yb"] if side == "Y" else mk.get("nb")
                if bid is not None:
                    d = dict(midk=midk, bid=bid, gap_min=(FR[fk]["ts"] - r["ts"]) / 60.0)
        if d is None:
            r_out[k] = None
            continue
        midk, bid = d["midk"], d["bid"]
        o = dict(bid=bid, dmid=(midk - mid0) * sign_of(side) * 100.0,
                 bid_gross=(bid - ask) * 100.0,
                 bid_net=(bid - ask - fee_in) * 100.0,
                 rt=(bid - ask - fee_in - taker_fee_per(FR[r["fi"] + k]["by"][r["id"]], bid)) * 100.0,
                 rev=(mid0 - midk) * sgn / abs(exc),
                 retr=(mid0 - midk) * sgn / abs(jmp))
        # model-differenced: remove the part of the mid move the perp explains (same fair variant, same vol)
        qk = FR[r["fi"] + k]["perps"].get(SERIES[r["s"]])
        oo = 0.0 if vn == "raw" else r["off"]
        if qk and qk.get("ref") and qk.get("open") and FR[r["fi"] + k]["ts"] < r["close"]:
            fk_ = prob_above(qk["ref"] / (qk.get("cs") or 1.0) + oo, r["K"], (r["close"] - FR[r["fi"] + k]["ts"]) / YEAR_S, r["vol"])
            f0_ = v["f_now"]
            o["rev_adj"] = (-((midk - mid0) - (fk_ - f0_))) * sgn / abs(exc) if fk_ is not None else None
        else:
            o["rev_adj"] = None
        r_out[k] = o
    # settlement
    st = SETTLED.get(r["id"])
    r_out["settle"] = None if st is None else ((st[0] if side == "Y" else 1.0 - st[0]) - ask - fee_in) * 100.0
    r_out["payout"] = None if st is None else (st[0] if side == "Y" else 1.0 - st[0])
    return r_out


for r in REC:
    for vn in ("raw", "off"):
        if r["var"][vn]["stage"] == "PASS":
            r["var"][vn]["out"] = outcomes(r, vn)

# --------------------------------------------------------------------------------------------- set construction
def key(r, vn):
    v = r["var"][vn]
    return (r["id"], r["fi"], v["side"])


A = [r for r in REC if r["var"]["raw"]["stage"] == "PASS"]
B = [r for r in REC if r["var"]["off"]["stage"] == "PASS"]
a_keys = {key(r, "raw") for r in A}
b_keys = {key(r, "off") for r in B}
SETS = collections.OrderedDict()
SETS["(a) raw rule: all takes"] = [(r, "raw") for r in A]
SETS["(b) offset rule: all takes"] = [(r, "off") for r in B]
SETS["(a) and (b) both take (same rung, frame, side)"] = [(r, "raw") for r in A if key(r, "raw") in b_keys]
SETS["(a) takes, (b) rejects [offset available]"] = [(r, "raw") for r in A if key(r, "raw") not in b_keys and r["var"]["off"]["stage"] != "NO_OFFSET"]
SETS["(b) takes, (a) rejects"] = [(r, "off") for r in B if key(r, "off") not in a_keys]
NOOFF = [(r, "raw") for r in A if r["var"]["off"]["stage"] == "NO_OFFSET"]
SETS["(a) takes, (b) not evaluable (no offset yet)"] = NOOFF

# naive control: fade EVERY jump rung (spread <= max_spread, time window) against the jump, no fair, no excess test
CTRL = []
for r in REC:
    side = "N" if r["jump"] > 0 else "Y"
    ask = r["ya"] if side == "Y" else r["na"]
    if not ask or ask >= 0.97:
        continue
    fee_in = taker_fee_per({"fee": r["fee"]}, ask)
    v = dict(stage="PASS", side=side, ask=ask, fee_in=fee_in, excess=r["jump"], f_now=r["mid_now"], edge=float("nan"), fs=float("nan"))
    r2 = dict(r)
    r2["var"] = {"ctl": v}
    # reuse outcomes() through a temporary variant name: model-differenced field is not meaningful here
    r2["off"] = 0.0
    v["f_now"] = None
    CTRL.append(r2)


def ctl_outcomes(r):
    v = r["var"]["ctl"]
    out = {}
    side, ask, fee_in = v["side"], v["ask"], v["fee_in"]
    sgn = 1.0 if r["jump"] > 0 else -1.0
    for k in (1, 2):
        fk = r["fi"] + k
        mk = FR[fk]["by"].get(r["id"]) if fk < len(FR) else None
        if mk is None or mk.get("yb") is None or mk.get("ya") is None:
            out[k] = None
            continue
        midk = (mk["yb"] + mk["ya"]) / 2.0
        bid = mk["yb"] if side == "Y" else mk.get("nb")
        if bid is None:
            out[k] = None
            continue
        out[k] = dict(dmid=(midk - r["mid_now"]) * sign_of(side) * 100.0, bid_gross=(bid - ask) * 100.0, bid_net=(bid - ask - fee_in) * 100.0,
                      rt=(bid - ask - fee_in - taker_fee_per(mk, bid)) * 100.0, rev=(r["mid_now"] - midk) * sgn / abs(r["jump"]),
                      retr=(r["mid_now"] - midk) * sgn / abs(r["jump"]), rev_adj=None)
    st = SETTLED.get(r["id"])
    out["settle"] = None if st is None else ((st[0] if side == "Y" else 1.0 - st[0]) - ask - fee_in) * 100.0
    out["payout"] = None if st is None else (st[0] if side == "Y" else 1.0 - st[0])
    return out


for r in CTRL:
    r["var"]["ctl"]["out"] = ctl_outcomes(r)
SETS_CTRL = {"control: fade EVERY one-tick jump >= jump_min (no fair, no excess test, same spread/time gates)": [(r, "ctl") for r in CTRL]}

# signal-level (before the margin test): passes everything up to and including the ask test
SIG = {"raw": [r for r in REC if r["var"]["raw"]["stage"] in ("margin_fail", "PASS")],
       "off": [r for r in REC if r["var"]["off"]["stage"] in ("margin_fail", "PASS")]}
for vn in ("raw", "off"):
    for r in SIG[vn]:
        if "out" not in r["var"][vn]:
            r["var"][vn]["out"] = outcomes(r, vn)


# --------------------------------------------------------------------------------------------- statistics
def cluster_stats(items, getter, rng):
    """items: [(r, vn)], getter -> value or None. Returns dict with n, mean, median, share>0, clusters, cluster-mean, 90% bootstrap CI."""
    vals, cl = [], collections.defaultdict(list)
    for r, vn in items:
        x = getter(r, vn)
        if x is None or (isinstance(x, float) and math.isnan(x)):
            continue
        vals.append(x)
        cl[(r["event"], r["fi"])].append(x)
    out = dict(n=len(vals), mean=float(np.mean(vals)) if vals else float("nan"), med=med(vals),
               pos=float(np.mean([v > 0 for v in vals])) if vals else float("nan"), ncl=len(cl))
    cm = np.array([np.mean(v) for v in cl.values()])
    out["cmean"] = float(cm.mean()) if len(cm) else float("nan")
    if len(cm) >= 5:
        bs = rng.choice(cm, size=(BOOT_B, len(cm)), replace=True).mean(axis=1)
        out["lo"], out["hi"] = float(np.percentile(bs, 5)), float(np.percentile(bs, 95))
    else:
        out["lo"] = out["hi"] = float("nan")
    return out


def getm(k, name):
    def g(r, vn):
        o = r["var"][vn]["out"]
        return None if o.get(k) is None else o[k].get(name)
    return g


METRICS = [("held-side mid chg +1f (c)", 1, "dmid"), ("held-side mid chg +2f (c)", 2, "dmid"),
           ("bid-marked, gross of fees +1f (c)", 1, "bid_gross"), ("bid-marked, gross of fees +2f (c)", 2, "bid_gross"),
           ("bid-marked less entry fee +1f (c)", 1, "bid_net"), ("bid-marked less entry fee +2f (c)", 2, "bid_net"),
           ("taker round trip, both fees +1f (c)", 1, "rt"), ("taker round trip, both fees +2f (c)", 2, "rt"),
           ("excess reverted, raw mid +1f (frac)", 1, "rev"), ("excess reverted, raw mid +2f (frac)", 2, "rev"),
           ("excess reverted, perp-differenced +1f", 1, "rev_adj"), ("excess reverted, perp-differenced +2f", 2, "rev_adj"),
           ("share of the whole jump retraced +1f", 1, "retr"), ("share of the whole jump retraced +2f", 2, "retr")]


def edge_of(r, vn):
    e = r["var"][vn].get("edge")
    return None if e is None else e * 100.0


def table(title, items, brent_only=False):
    its = [(r, vn) for r, vn in items if (not brent_only or r["s"] == "KXBRENTD")]
    rng = np.random.default_rng(BOOT_SEED)
    ev = {r["event"] for r, _ in its}
    cl = {(r["event"], r["fi"]) for r, _ in its}
    fr = {r["fi"] for r, _ in its}
    ser = collections.Counter(r["s"] for r, _ in its)
    print(f"\n--- {title}{' [BRENT ONLY]' if brent_only else ''}")
    print(f"    candidates (rung x frame x side) {len(its)}; independent units: ladder-event x frame clusters {len(cl)}, distinct frames {len(fr)}, "
          f"distinct ladder-events (subjects) {len(ev)}; by series {dict(ser)}")
    if not its:
        return
    print(f"    {'metric':42s} {'n':>4s} {'mean':>7s} {'median':>7s} {'share>0':>8s} {'clusters':>8s} {'clu-mean':>8s}  90% boot CI of clu-mean")
    e = cluster_stats(its, lambda r, vn: edge_of(r, vn), rng)
    if e["n"]:
        print(f"    {'booked edge, fair - ask - fee (c)':42s} {e['n']:4d} {fm(e['mean'])} {fm(e['med'])} {e['pos']:8.2f} {e['ncl']:8d} {fm(e['cmean'])}")
    for lab, k, nm in METRICS:
        st = cluster_stats(its, getm(k, nm), rng)
        ci = "n/a (<5 clusters)" if math.isnan(st["lo"]) else f"[{st['lo']:+.2f}, {st['hi']:+.2f}]"
        print(f"    {lab:42s} {st['n']:4d} {fm(st['mean'])} {fm(st['med'])} {st['pos']:8.2f} {st['ncl']:8d} {fm(st['cmean'])}  {ci}")
    st = cluster_stats(its, lambda r, vn: r["var"][vn]["out"].get("settle"), rng)
    ids = len({r["id"] for r, vn in its if r["var"][vn]["out"].get("settle") is not None})
    evs = len({r["event"] for r, vn in its if r["var"][vn]["out"].get("settle") is not None})
    ci = "n/a (<5 clusters)" if math.isnan(st["lo"]) else f"[{st['lo']:+.2f}, {st['hi']:+.2f}]"
    print(f"    {'held to settlement, less entry fee (c)':42s} {st['n']:4d} {fm(st['mean'])} {fm(st['med'])} {st['pos']:8.2f} {st['ncl']:8d} {fm(st['cmean'])}  {ci}"
          f"   [{ids} distinct rungs on {evs} settled events]")


hdr("2. HEADLINE COUNTS")
def cnt_line(lab, items):
    cl = {(r["event"], r["fi"]) for r, _ in items}
    ev = {r["event"] for r, _ in items}
    ser = collections.Counter(r["s"] for r, _ in items)
    print(f"  {lab:58s} candidates {len(items):3d} | event-frame clusters {len(cl):3d} | ladder-events {len(ev):2d} | " +
          ", ".join(f"{s} {ser[s]}" for s in ORDER))
for lab, it in list(SETS.items()):
    cnt_line(lab, it)
cnt_line("   of (a) takes: Brent only", [(r, vn) for r, vn in SETS["(a) raw rule: all takes"] if r["s"] == "KXBRENTD"])
cnt_line("   of (b) takes: Brent only", [(r, vn) for r, vn in SETS["(b) offset rule: all takes"] if r["s"] == "KXBRENTD"])
cnt_line("signal-level (before margin test), raw", [(r, "raw") for r in SIG["raw"]])
cnt_line("signal-level (before margin test), offset", [(r, "off") for r in SIG["off"]])
cnt_line("control: every one-tick jump >= jump_min faded", SETS_CTRL[next(iter(SETS_CTRL))])
flips = [r for r in REC if r["var"]["raw"]["stage"] == "PASS" and r["var"]["off"]["stage"] == "PASS" and r["var"]["raw"]["side"] != r["var"]["off"]["side"]]
print(f"  rung-frames that pass under both rules but on opposite sides: {len(flips)}")
print(f"  (a) takes with a series-close / perp-reopen calendar gate active at that tick (m3 would have blocked these): "
      f"{sum(1 for r in A if r['cal'])} of {len(A)}  {dict(collections.Counter(r['cal'] for r in A if r['cal']))}")
post = [r for r in A if r["s"] == "KXWTI" and dt.datetime.fromtimestamp(r["ts"], dt.timezone.utc).replace(second=0, microsecond=0) >=
        dt.datetime.fromtimestamp(r["close"], dt.timezone.utc).replace(hour=WTI_PRINT_UTC[0], minute=WTI_PRINT_UTC[1], second=0, microsecond=0)]
print(f"  (a) WTI takes at/after the ASSUMED 19:30Z print on their event day: {len(post)}")
print(f"  (a) takes with the offset unavailable ({OFF_MIN_N}+ earlier open frames needed): {len(NOOFF)}")

hdr("3. WHY (b) REJECTS AN (a) TAKE, AND WHY (a) REJECTS A (b) TAKE (stage reached under the other rule)")
c1 = collections.Counter(r["var"]["off"]["stage"] for r in A if key(r, "raw") not in b_keys)
c2 = collections.Counter(r["var"]["raw"]["stage"] for r in B if key(r, "off") not in a_keys)
print(f"  (a) takes that (b) does not take, by (b) stage: {dict(c1)}")
print(f"  (b) takes that (a) does not take, by (a) stage: {dict(c2)}")
# how much does the offset move the quantities that matter
dl = [(r["var"]["off"]["excess"] - r["var"]["raw"]["excess"]) * 100 for r in REC if "excess" in r["var"]["off"] and "excess" in r["var"]["raw"]]
df = [(r["var"]["off"]["f_now"] - r["var"]["raw"]["f_now"]) * 100 for r in REC if "f_now" in r["var"]["off"] and "f_now" in r["var"]["raw"]]
print(f"  over the {len(df)} jump-rungs where both rules computed a fair: offset-rule minus raw-rule f_now: median {med(df):+.2f}c, "
      f"p10 {np.percentile(df,10):+.2f}c, p90 {np.percentile(df,90):+.2f}c; excess: median {med(dl):+.3f}c, p10 {np.percentile(dl,10):+.3f}c, p90 {np.percentile(dl,90):+.3f}c "
      f"(a constant shift of S and S_prev changes the level of fair, hardly the jump decomposition)")
for s in ORDER:
    z = [(r["var"]["off"]["f_now"] - r["var"]["raw"]["f_now"]) * 100 for r in REC if r["s"] == s and "f_now" in r["var"]["off"] and "f_now" in r["var"]["raw"]]
    o = [r["off"] for r in REC if r["s"] == s and r["off"] is not None]
    print(f"    {s}: offset median {med(o):+.4f} (n {len(o)} jump-rungs); f_now shift median {med(z):+.2f}c")

hdr("4. OUTCOME TABLES (all series). Price metrics in cents per contract; fractions are shares of the excess/jump")
print("  Every markout uses the rung's own later quotes (YES mid, held-side bid) or the settled payout, never the bot's fair. 'perp-differenced' removes the model-implied\n"
      "  move from the perp ref between the two frames (the model is used only as a difference, same vol); it is the weakest of the three reversion measures.\n"
      "  For the control rows the excess is replaced by the whole jump, so 'excess reverted' equals 'share of the whole jump retraced'.")
for lab, it in SETS.items():
    table(lab, it)
for lab, it in SETS_CTRL.items():
    table(lab, it)
table("signal-level (a): passes jump, excess, range, gap, ask tests, before the margin test", [(r, "raw") for r in SIG["raw"]])
table("signal-level (b): same, offset rule", [(r, "off") for r in SIG["off"]])

hdr("5. BRENT ONLY (KXBRENTD)")
for lab, it in SETS.items():
    table(lab, it, brent_only=True)
table("signal-level (a), Brent", [(r, "raw") for r in SIG["raw"]], brent_only=True)
table("signal-level (b), Brent", [(r, "off") for r in SIG["off"]], brent_only=True)
table("control: fade every one-tick jump, Brent", SETS_CTRL[next(iter(SETS_CTRL))], brent_only=True)
for s in ("KXGOLDD", "KXWTI"):
    print(f"\n  {s}: (a) takes {sum(1 for r in A if r['s']==s)}, (b) takes {sum(1 for r in B if r['s']==s)}")


# --------------------------------------------------------------------------------------------- per ladder-event
hdr("6. BY LADDER-EVENT (the subject): candidates and mean outcomes, rule (a) and rule (b)")
print(f"  {'event':26s} {'a n':>4s} {'a clu':>5s} {'b n':>4s} {'b clu':>5s}  {'(a) edge c':>10s} {'(a) bid+1f net':>14s} {'(a) bid+2f net':>14s} {'(a) rt+1f':>10s} {'settle c':>9s}")
evs = sorted({r["event"] for r in REC})
for e in evs:
    ia = [(r, "raw") for r in A if r["event"] == e]
    ib = [(r, "off") for r in B if r["event"] == e]
    if not ia and not ib:
        continue
    rng = np.random.default_rng(1)
    g = lambda its, k, nm: np.mean([x for x in (getm(k, nm)(r, vn) for r, vn in its) if x is not None] or [float("nan")])
    ed = np.mean([edge_of(r, vn) for r, vn in ia] or [float("nan")])
    se = np.mean([x for x in (r["var"]["raw"]["out"].get("settle") for r, _ in ia) if x is not None] or [float("nan")])
    print(f"  {e[2:]:26s} {len(ia):4d} {len({r['fi'] for r,_ in ia}):5d} {len(ib):4d} {len({r['fi'] for r,_ in ib}):5d}  {fm(ed):>10s} {fm(g(ia,1,'bid_net')):>14s} {fm(g(ia,2,'bid_net')):>14s} {fm(g(ia,1,'rt')):>10s} {fm(se):>9s}")

# --------------------------------------------------------------------------------------------- candidate list, flags
hdr("7. EVERY (a) TAKE AND EVERY (b) TAKE (rung level; time UTC; c = cents per contract)")
def row(r, vn):
    v = r["var"][vn]
    o = v["out"]
    g = lambda k, nm: (f"{o[k][nm]:+6.1f}" if o.get(k) else "   n/a")
    return (f"  {Z(r['ts'])} {r['s'][2:7]:5s} {r['id'].split('-')[-1]:>7s} {v['side']} jump{r['jump']*100:+5.1f} exc{v['excess']*100:+6.1f} ask{v['ask']:.2f} fair{v['fs']:.3f} edge{v['edge']*100:+5.1f} "
            f"dmid1{g(1,'dmid')} bid1net{g(1,'bid_net')} bid2net{g(2,'bid_net')} rev1{(o[1]['rev'] if o.get(1) else float('nan')):+5.2f} settle{(' %+6.1f' % o['settle']) if o.get('settle') is not None else '   n/a'}"
            f" tl{r['tl']/3600:5.1f}h cal={r['cal'] or '-'} off={('%+.3f' % r['off']) if r['off'] is not None else 'n/a'}")
print(" (a) raw-rule takes:")
for r in A:
    print(row(r, "raw") + ("  [(b) also takes]" if key(r, "raw") in b_keys else ("  [(b) REJECTS: " + r["var"]["off"]["stage"] + "]")))
print(" (b) offset-rule takes that (a) does not take:")
for r in B:
    if key(r, "off") not in a_keys:
        print(row(r, "off") + f"  [(a) stage: {r['var']['raw']['stage']}]")

hdr(f"8. BASIS / STALE-INPUT FLAG: booked edge above 3x the usual edge (usual = bot's own entry margin {USUAL_EDGE_C:.0f}c -> {3*USUAL_EDGE_C:.0f}c; sensitivity below)")
for thr_c, lab in ((3 * USUAL_EDGE_C, "3 x margin"), (3 * 1.6, "3 x 1.6c (top of the ledger's held-out ladder-fit error 0.9-1.6c, read from the basis audit)")):
    fa = [r for r in A if r["var"]["raw"]["edge"] * 100 > thr_c]
    fb = [r for r in B if r["var"]["off"]["edge"] * 100 > thr_c]
    print(f"  threshold {thr_c:.1f}c ({lab}): (a) {len(fa)} of {len(A)}, by series {dict(collections.Counter(r['s'] for r in fa))}; (b) {len(fb)} of {len(B)}, by series {dict(collections.Counter(r['s'] for r in fb))}")
med_a = med([r["var"]["raw"]["edge"] * 100 for r in A])
print(f"  data-derived usual edge: median booked edge over the (a) takes {med_a:.1f}c (circular; shown only as context), 3x = {3*med_a:.1f}c: "
      f"(a) {sum(1 for r in A if r['var']['raw']['edge']*100 > 3*med_a)}, (b) {sum(1 for r in B if r['var']['off']['edge']*100 > 3*med_a)}")
thr = 3 * USUAL_EDGE_C
flag_a = [r for r in A if r["var"]["raw"]["edge"] * 100 > thr]
flag_b = [r for r in B if r["var"]["off"]["edge"] * 100 > thr]
print(f"\n  flagged under (a) ({len(flag_a)}), with the (b) verdict and the markouts:")
rng = np.random.default_rng(BOOT_SEED)
for r in flag_a:
    vb = r["var"]["off"]
    print(row(r, "raw") + f"  [(b): {vb['stage']}" + (f", edge {vb['edge']*100:+.1f}c" if vb["stage"] == "PASS" else (f", fair_b-side {(vb['fs'] if 'fs' in vb else float('nan')):.3f}" if "fs" in vb else "")) + "]")
print(f"\n  flagged under (b) ({len(flag_b)}):")
for r in flag_b:
    print(row(r, "off") + f"  [(a): {r['var']['raw']['stage']}]")
if flag_a:
    table("FLAGGED (a) takes (edge > 3x usual)", [(r, "raw") for r in flag_a])
    _fl = {id(r) for r in flag_a}
    table("UNFLAGGED (a) takes", [(r, "raw") for r in A if id(r) not in _fl])
# how much of each booked edge is the ref-vs-ladder offset: fair of the (a) side under the raw ref minus under the offset anchor
def side_fair_gap(r):
    vr, vo = r["var"]["raw"], r["var"]["off"]
    if "f_now" not in vo:
        return None
    return ((vr["f_now"] - vo["f_now"]) if vr["side"] == "Y" else (vo["f_now"] - vr["f_now"])) * 100.0
for lab, sel in (("all (a) takes", A), ("flagged (a) takes", flag_a), ("(a) Brent takes", [r for r in A if r["s"] == "KXBRENTD"]),
                 ("flagged (a) Brent takes", [r for r in flag_a if r["s"] == "KXBRENTD"]), ("(a) WTI takes", [r for r in A if r["s"] == "KXWTI"])):
    g = [x for x in (side_fair_gap(r) for r in sel) if x is not None]
    print(f"  fair of the (a) side, raw minus offset-anchored, {lab}: n {len(g)} (offset available), median {med(g):+.1f}c, mean {np.mean(g) if g else float('nan'):+.1f}c  "
          f"(= the part of the booked edge that is the ref-vs-ladder offset)")
print("  realised vs booked for the flagged / unflagged (a) takes is in the two tables above (booked edge row vs the round-trip rows).")

# --------------------------------------------------------------------------------------------- depth and prints
hdr("9. DEPTH AND PRINTS FOR THE (a) AND (b) TAKES (episode books and trade prints; the episodes cover 160 markets per step)")
def depth_info(r, vn):
    v = r["var"][vn]
    side, ask = v["side"], v["ask"]
    qty = int(max(1.0, P.notional / ask))
    top = r["yas"] if side == "Y" else r["ybs"]
    bk = EP_BOOKS.get(round(r["ts"], 3), {}).get(r["id"][2:])
    deep = None
    if bk is not None:
        lv = bk.get("no" if side == "Y" else "yes") or []     # resting bids on the other side; ask for our side = 1 - their price
        deep = sum(sz for px, sz in lv if (1.0 - px) <= ask + 0.0100001 + 1e-9)
        agree = abs((1.0 - lv[0][0]) - ask) < 1e-6 if lv else None
        best = ((1.0 - lv[0][0]), lv[0][1]) if lv else None
    else:
        agree, best = None, None
    r.setdefault("_depth", {})[vn] = dict(qty=qty, top=top, deep=deep, best=best)
    return qty, top, deep, agree


seen = set()
for lab, items in (("(a)", [(r, "raw") for r in A]), ("(b)", [(r, "off") for r in B])):
    q, tops, fills, deeps, agr, nbk = [], [], [], [], [], 0
    for r, vn in items:
        qty, top, deep, agree = depth_info(r, vn)
        q.append(qty)
        if top is not None:
            tops.append(top)
            fills.append(min(1.0, top / qty))
        if deep is not None:
            nbk += 1
            deeps.append(min(1.0, deep / qty))
        if agree is not None:
            agr.append(agree)
    print(f"  {lab}: {len(items)} takes; order size at notional {P.notional:g} (size_mult 1, ASSUMED): median {med(q):.0f} contracts; size shown at the ask (snapshot): median {med(tops):.0f}; "
          f"share of the order fillable at the ask level: mean {np.mean(fills):.2f}, median {med(fills):.2f}, fully fillable {np.mean([f_ >= 1 for f_ in fills]):.2f}; "
          f"episode book present for {nbk}/{len(items)} (within +1c of ask: mean fillable share {np.mean(deeps) if deeps else float('nan'):.2f}); episode best ask equals snapshot ask in {sum(agr)}/{len(agr)}")
print("  per take: snapshot ask / size at the ask vs the episode book best ask / size (a mismatch means the two recorders saw different quotes):")
for lab, items in (("(a)", [(r, "raw") for r in A]), ("(b) only", [(r, "off") for r in B if key(r, "off") not in a_keys])):
    for r, vn in items:
        d = r["_depth"][vn]
        v = r["var"][vn]
        print(f"    {lab:8s} {Z(r['ts'])} {r['s'][2:7]:5s} {r['id'].split('-')[-1]:>7s} {v['side']} ask {v['ask']:.2f} size {d['top'] if d['top'] is not None else float('nan'):7.1f} | episode best ask "
              f"{('%.2f size %7.1f' % d['best']) if d['best'] else 'n/a'} | order {d['qty']} ct, fillable at ask {min(1.0, (d['top'] or 0) / d['qty']):.2f}")


def depth_fill(r, vn):
    """Broker-style fill of the m3 entry (limit = the snapshot ask) against the episode depth book at the same tick: sweeps the levels
    whose ask <= limit, up to the order size. Returns (qty, vwap) or None when the episode holds no book for the rung."""
    v = r["var"][vn]
    bk = EP_BOOKS.get(round(r["ts"], 3), {}).get(r["id"][2:])
    if bk is None:
        return None
    lv = sorted(((1.0 - px, sz) for px, sz in (bk.get("no" if v["side"] == "Y" else "yes") or [])))
    need, got, cost = r["_depth"][vn]["qty"], 0.0, 0.0
    for ap, sz in lv:
        if ap > v["ask"] + 1e-9 or got >= need:
            break
        t = min(sz, need - got)
        got += t
        cost += t * ap
    return (got, cost / got) if got > 0 else (0.0, None)


print("  broker-style fill of each take against the episode depth book (limit = snapshot ask; fills only at depth asks <= limit; order size as above):")
for lab, items in (("(a)", [(r, "raw") for r in A]), ("(b)", [(r, "off") for r in B])):
    n_book = n_fill = 0
    fq, fneed, imp, mk1, mk2, mk1c, dol1 = [], [], [], [], [], 0, 0.0
    for r, vn in items:
        v = r["var"][vn]
        df_ = depth_fill(r, vn)
        if df_ is None:
            continue
        n_book += 1
        qty = r["_depth"][vn]["qty"]
        o1 = v["out"].get(1)
        print(f"      {lab} {Z(r['ts'])} {r['s'][2:7]:5s} {r['id'].split('-')[-1]:>7s} {v['side']}: order {qty} ct, depth-book fill {df_[0]:.0f} ct @ " +
              (f"{df_[1]:.3f}" if df_[1] is not None else "n/a") + f" (snapshot ask {v['ask']:.2f}); bid at +1f " + (f"{o1['bid']:.2f}" if o1 else "n/a"))
        fneed.append(qty)
        fq.append(df_[0])
        if df_[0] > 0:
            n_fill += 1
            imp.append((df_[1] - v["ask"]) * 100)
            o = v["out"]
            fee_ = taker_fee_per({"fee": r["fee"]}, df_[1])
            for k, lst in ((1, mk1), (2, mk2)):
                if o.get(k):
                    lst.append((o[k]["bid"] - df_[1] - fee_) * 100)
            if o.get(1):
                dol1 += df_[0] * (o[1]["bid"] - df_[1] - fee_)
    print(f"  {lab}: {n_book} takes with an episode book; any fill {n_fill}; contracts filled {sum(fq):.0f} of {sum(fneed):.0f} ordered ({sum(fq)/max(sum(fneed),1):.3f}); "
          f"fill vwap minus snapshot ask when filled: median {med(imp):+.1f}c; bid-marked less entry fee at the depth fill price: +1f mean {np.mean(mk1) if mk1 else float('nan'):+.2f}c "
          f"median {med(mk1):+.2f}c (n {len(mk1)}), +2f mean {np.mean(mk2) if mk2 else float('nan'):+.2f}c median {med(mk2):+.2f}c (n {len(mk2)}); "
          f"contract-weighted +1f P&L on the filled lots ${dol1:+.2f} (indicative; one rung-frame can be several rungs of one ladder)")
print("  prints (episode trades, deduplicated; yp = YES price): for each take, prints on the rung in [t, t+10 min] and [t, t_next_frame]; held-side print price vs the ask")
for lab, items in (("(a)", [(r, "raw") for r in A]), ("(b)", [(r, "off") for r in B])):
    n10, d10, nlast, dlast, ndown = 0, [], 0, [], 0
    for r, vn in items:
        v = r["var"][vn]
        tk = r["id"][2:]
        tr = EP_TRADES.get(tk, [])
        side = v["side"]
        tn = FR[r["fi"] + 1]["ts"] if r["fi"] + 1 < len(FR) else None
        in10 = [t for t in tr if r["ts"] <= t[0] <= r["ts"] + 600]
        if in10:
            n10 += 1
            px = in10[0][1] if side == "Y" else 1.0 - in10[0][1]
            d10.append((px - v["ask"]) * 100)
        if tn:
            inw = [t for t in tr if r["ts"] <= t[0] <= tn]
            if inw:
                nlast += 1
                px = inw[-1][1] if side == "Y" else 1.0 - inw[-1][1]
                dlast.append((px - v["ask"]) * 100)
    print(f"  {lab}: takes with >= 1 print in the first 10 min {n10}/{len(items)} (first print, held-side price minus ask: median {med(d10):+.1f}c, mean {np.mean(d10) if d10 else float('nan'):+.1f}c); "
          f"with >= 1 print before the next frame {nlast}/{len(items)} (last print minus ask: median {med(dlast):+.1f}c, mean {np.mean(dlast) if dlast else float('nan'):+.1f}c)")

hdr("10. WHAT THIS SAMPLE CANNOT SAY")
print(f"  frames {len(FR)}; open-perp frames per series: " + ", ".join(f"{s} {len(OFFS[s])}" for s in ORDER) +
      f"; ladder-events with any (a) take {len({r['event'] for r in A})}, with any (b) take {len({r['event'] for r in B})}; settled rungs among (a) takes {sum(1 for r in A if r['var']['raw']['out'].get('settle') is not None)}")
print("  markouts at +1/+2 frames are 30-46 min and 60-90 min apart (frame spacing); +2f overlaps the next candidate's +1f when the same event jumps in consecutive frames.")
print("  snapshot quotes are fetched 85-160 s after the frame stamp while S is at the stamp (LESSONS, P8-02 audit); entry at the displayed ask is a paper assumption.")
