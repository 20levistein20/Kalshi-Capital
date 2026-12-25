#!/usr/bin/env python3
"""validate_extrema.py - proves the plumbing of score_extrema.py (read-only on data/; scratch output only).

V1  reflection formula vs Monte Carlo of a martingale lognormal (exact Brownian-bridge crossing probabilities)
V2  window-start / seeding logic vs an independent brute-force loop over the raw candle file, on many real windows
V3  frame sampling (horizons, 90-minute stale rule, future/missing)
V4  fee, clearing P&L, Brier and bootstrap arithmetic against hand-computed values
V5  look-ahead: changing candles / frames stamped after t must not change a row at t; determinism
V6  the venue-outcome join on the one settled path market (KXWTIHIT) and the families the scorer scores
V7  end-to-end --rehearsal-score on pseudo outcomes (plumbing only)
Exit code 0 only if every hard check passes.
"""
import copy
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score_extrema as S  # noqa: E402

FAIL = []


def check(name, ok, detail=""):
    print("  [%s] %s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAIL.append(name)


# ------------------------------------------------------------------ V1
def mc_reflect(S0, B, T, vol, kind, n_paths=400000, steps=24, seed=1, martingale=True):
    """P(touch) by simulation. Between grid points the crossing probability of the Brownian bridge is exact, so the only
    error is sampling: the estimator averages 1 - prod(1 - p_step) (conditional on the grid path), SE from its spread."""
    rng = np.random.default_rng(seed)
    dt_ = T / steps
    sig = vol
    mu = (-0.5 * sig * sig) if martingale else 0.0
    b = math.log(B / S0)
    x = np.zeros(n_paths)
    surv = np.ones(n_paths)
    sgn = 1.0 if kind == "hi" else -1.0
    for _ in range(steps):
        z = rng.standard_normal(n_paths)
        xn = x + mu * dt_ + sig * math.sqrt(dt_) * z
        a0, a1 = (b - x) * sgn, (b - xn) * sgn      # distances to the barrier, > 0 while not crossed
        crossed = (a0 <= 0) | (a1 <= 0)
        pc = np.where(crossed, 1.0, np.exp(-2.0 * np.clip(a0, 0, None) * np.clip(a1, 0, None) / (sig * sig * dt_)))
        surv *= (1.0 - pc)
        x = xn
    hit = 1.0 - surv
    return float(hit.mean()), float(hit.std(ddof=1) / math.sqrt(n_paths))


def v1():
    print("V1 reflection formula vs Monte Carlo (martingale lognormal, exact bridge crossing, 400k paths x 24 steps)")
    cases = [(80, 86, 6 / 365, 0.27, "hi"), (80, 84, 2 / 365, 0.27, "hi"), (80, 90, 6 / 365, 0.40, "hi"),
             (3640, 3850, 6 / 365, 0.20, "hi"), (3640, 3760, 30 / 365, 0.20, "hi"), (3.17, 3.8, 6 / 365, 0.50, "hi"),
             (80, 72, 6 / 365, 0.27, "lo"), (80, 77, 2 / 365, 0.27, "lo"), (80, 70, 6 / 365, 0.40, "lo"),
             (3640, 3500, 6 / 365, 0.20, "lo"), (3640, 3500, 30 / 365, 0.20, "lo"), (3.17, 2.8, 6 / 365, 0.50, "lo"),
             (42.6, 49, 6 / 365, 0.37, "hi"), (5.5, 5.0, 6 / 365, 0.25, "lo"), (80, 95, 60 / 365, 0.30, "hi")]
    zs = []
    worst = 0.0
    for i, (s0, bb, T, v, k) in enumerate(cases):
        f = S.reflect(s0, bb, T, v, k)
        m, se = mc_reflect(s0, bb, T, v, k, seed=20261231 + i)
        z = (m - f) / se if se > 0 else 0.0
        zs.append(z)
        worst = max(worst, abs(m - f))
        print("    S=%-7g B=%-7g T=%5.1fd vol=%.2f %s  formula %.5f  MC %.5f  SE %.5f  z %+.2f" % (s0, bb, T * 365, v, k, f, m, se, z))
    n15 = sum(abs(z) > 1.5 for z in zs)
    chi = float(np.sum(np.square(zs)))
    # chi-square upper tail via normal approximation of the Wilson-Hilferty transform
    k_ = len(zs)
    wh = ((chi / k_) ** (1 / 3) - (1 - 2 / (9 * k_))) / math.sqrt(2 / (9 * k_))
    pval = 0.5 * math.erfc(wh / math.sqrt(2))
    print("    cases %d, |z|>1.5: %d (chance alone: %.1f), sum z^2 = %.1f (df %d, upper-tail p ~ %.2f), max abs gap %.5f" % (
        k_, n15, 0.1336 * k_, chi, k_, pval, worst))
    pooled = float(np.sum(zs) / math.sqrt(k_))
    print("    pooled z = sum(z)/sqrt(n) = %+.2f" % pooled)
    print("    note: a per-case 1.5 SE test fails about 13%% of cases by chance even for an exact formula (expected %.1f of %d); the checks"
          " below are therefore (a) no case beyond 3 SE, (b) the pooled z within 1.5, (c) the joint chi-square, plus the raw count above" % (0.1336 * k_, k_))
    check("no case beyond 3 SE", max(abs(z) for z in zs) < 3.0, "(max |z| %.2f)" % max(abs(z) for z in zs))
    check("pooled z within 1.5 SE (no systematic bias)", abs(pooled) < 1.5, "(%+.2f)" % pooled)
    check("joint chi-square not extreme (p > 0.01)", pval > 0.01, "(p ~ %.2f)" % pval)
    check("count of cases beyond 1.5 SE is consistent with chance (binomial p > 0.01)", S.binom_tail(k_, n15, 0.1336) > 0.01, "(%d of %d)" % (n15, k_))
    # information: the log-driftless variant the notes mention differs from the martingale form
    f = S.reflect(80, 86, 6 / 365, 0.27, "hi")
    m, se = mc_reflect(80, 86, 6 / 365, 0.27, "hi", martingale=False, seed=7)
    print("    info: log-driftless MC for S=80 B=86 T=6d vol .27: %.5f vs martingale formula %.5f (gap %.5f, SE %.5f)" % (m, f, m - f, se))
    # information: daily-print shift vs discretely sampled MC (approximate by construction)
    rng = np.random.default_rng(3)
    n, days, vol, S0, B = 400000, 6, 0.27, 80.0, 86.0
    x = np.zeros(n)
    hit = np.zeros(n, bool)
    for _ in range(days):
        x += -0.5 * vol * vol / 365 + vol * math.sqrt(1 / 365) * rng.standard_normal(n)
        hit |= x >= math.log(B / S0)
    fs = S.reflect(S0, B, days / 365, vol, "hi", S.PROTOCOL["bgk"] * vol * math.sqrt(1 / 365))
    print("    info: 6 daily observations: MC %.4f  continuous formula %.4f  with BGK shift %.4f (shift removes %.0f%% of the gap)" % (
        hit.mean(), S.reflect(S0, B, days / 365, vol, "hi"), fs, 100 * (1 - abs(fs - hit.mean()) / abs(S.reflect(S0, B, days / 365, vol, "hi") - hit.mean()))))


# ------------------------------------------------------------------ V2
def brute_seed(raw_path, tk, cs, ws, t, kind, tape_pts=()):
    """Independent re-implementation: read the raw candle JSON, loop in python."""
    c = json.load(open(raw_path))["candles"][tk]
    best = None
    n = 0
    for end, o, h, l, cl, v in c:
        if end - 3600.0 >= ws and end <= t:
            x = (h if kind == "hi" else l) / cs
            n += 1
            best = x if best is None else (max(best, x) if kind == "hi" else min(best, x))
    for x in tape_pts:
        best = x if best is None else (max(best, x) if kind == "hi" else min(best, x))
    return best, n


def v2(D):
    print("V2 window-start / seeding logic against an independent brute force on real perp candles")
    cp = D.candles_path
    perps = ["KXWTIFUTURE", "KXBRENTFUTURE", "KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP", "KXHHGASFUTURE", "KXPLATINUMPERP"]
    span = {tk: (S.iso(D.candles(tk)["end"][0] - 3600), S.iso(D.candles(tk)["end"][-1]), len(D.candles(tk)["end"])) for tk in perps}
    print("    candle coverage (period start of first .. end of last, n candles): %s" % json.dumps(span))
    print("    NOTE: the cache is refreshed daily over a rolling 30 days, so three months of perp candles do not exist; windows below"
          " are 26 daily starts + 4 named starts on 7 perps x 2 kinds")
    # candle-only comparison: t is the end of a candle and no frame/tape tick lies after it
    T_END = dt_ts(2026, 12, 24, 12)      # an hour boundary on 12-24
    fi = max(i for i, x in enumerate(D.fts) if x <= T_END)
    bad = 0
    n_checked = 0
    named = {"Dec 1 00:00Z": dt_ts(2026, 12, 1), "Dec 9 22:20Z (contract rule)": dt_ts(2026, 12, 9, 22, 20),
             "Dec 15 12:00Z": dt_ts(2026, 12, 15, 12), "Dec 5 07:20Z (not on the hour)": dt_ts(2026, 12, 5, 7, 20)}
    # check the numbers behind the named stamps
    chk = {k: S.iso(v) for k, v in named.items()}
    print("    named windows: %s" % json.dumps(chk))
    starts = list(named.values()) + [dt_ts(2026, 11, 26) + 86400 * d for d in range(0, 26)]
    for tk in perps:
        cs = D.cs[tk]
        for ws in starts:
            for kind in ("hi", "lo"):
                # drive the scorer's seed() with no tail ticks: choose t exactly at a candle end that precedes every tape/frame point
                t = T_END
                got = D.seed(tk, ws, t, fi, kind)
                tail_pts = []
                if got.get("ok"):
                    # the scorer may add tape / frame ticks after the last candle end <= t; replicate by brute force
                    last_end = got["last_end"]
                    if tk in D.tape:
                        tt, vv = D.tape[tk]
                        tail_pts += [v / cs for a, v in zip(tt, vv) if last_end < a <= t]
                    tail_pts += [D.frames[k]["perps"][tk]["ref"] / cs for k in range(len(D.frames))
                                 if last_end < D.frames[k]["ts"] <= t and D.frames[k]["perps"].get(tk, {}).get("ref") is not None]
                    exp, n = brute_seed(cp, tk, cs, ws, t, kind, tail_pts)
                    n_checked += 1
                    if abs(got["ext"] - exp) > 1e-9 or got["n_candles"] != n:
                        bad += 1
                        print("      MISMATCH", tk, S.iso(ws), kind, got, exp, n)
    check("seed() equals brute force on %d (perp, window start, kind) combinations" % n_checked, bad == 0, "(%d mismatches)" % bad)
    # the explicit December check from the brief: seeded extreme == max of hourly highs since Dec 1 (candle-only part)
    for tk in ("KXGOLDPERP", "KXWTIFUTURE"):
        cs = D.cs[tk]
        ws = named["Dec 1 00:00Z"]
        raw = json.load(open(cp))["candles"][tk]
        manual_hi = max(h for end, o, h, l, c, v in raw if end >= ws + 3600 and end <= T_END) / cs
        manual_lo = min(l for end, o, h, l, c, v in raw if end >= ws + 3600 and end <= T_END) / cs
        gh = D.seed(tk, ws, T_END, fi, "hi")
        gl = D.seed(tk, ws, T_END, fi, "lo")
        # remove the tail contribution: it can only widen the extreme
        check("%s: December seed >= max of hourly highs since Dec 1 (= %.4f) and equal when the tail adds nothing" % (tk, manual_hi),
              gh["ok"] and gh["ext"] >= manual_hi - 1e-9 and gl["ext"] <= manual_lo + 1e-9,
              "(scorer hi %.4f lo %.4f; candle hi %.4f lo %.4f, candles %d, tail %s)" % (gh["ext"], gl["ext"], manual_hi, manual_lo, gh["n_candles"], gh["tail_src"]))
        # strict equality when the tail is empty: take t at the last candle end and a frame-free interval
    # strict equality with an empty tail: t = a candle end that is not followed by any frame within the hour grid -> use the last candle end
    tk = "KXGOLDPERP"
    cs = D.cs[tk]
    last = float(D.candles(tk)["end"][-1])
    fi2 = max(i for i, x in enumerate(D.fts) if x <= last)
    got = D.seed(tk, named["Dec 1 00:00Z"], last, fi2, "hi")
    exp, n = brute_seed(cp, tk, cs, named["Dec 1 00:00Z"], last, "hi")
    tail_n = got.get("tail_n", -1)
    check("gold: December seed at the last candle end equals the brute-force max of highs since Dec 1", got["ok"] and abs(got["ext"] - exp) < 1e-9 and tail_n == 0,
          "(scorer %.4f brute %.4f, %d candles, tail points %d)" % (got["ext"], exp, got["n_candles"], tail_n))
    # unseeded cases must be flagged, not silently seeded
    t = T_END
    for label, tk, ws in (("window starts Nov 1 (before the cache)", "KXWTIFUTURE", dt_ts(2026, 11, 1)),
                          ("window starts Mar 4 (KXWTIMAX issuance)", "KXWTIFUTURE", dt_ts(2026, 3, 4, 15)),
                          ("window starts Nov 24 23:00Z (one hour before the first candle)", "KXGOLDPERP", dt_ts(2026, 11, 24, 23))):
        got = D.seed(tk, ws, t, fi, "hi")
        check("unseeded: " + label, (not got["ok"]) and got["reason"] == "candles_start", "(%s)" % got)
    got = D.seed("KXGOLDPERP", dt_ts(2026, 11, 25, 0), t, fi, "hi")
    check("seeded: window starts exactly one candle period before the first candle end", got["ok"], "(first period start %s)" % S.iso(D.candles("KXGOLDPERP")["end"][0] - 3600))
    # window start parsing
    r = D.rules
    cases = [("K:KXWTIHIGHM-31DEC26-T86", dt_ts(2026, 12, 9, 22, 20), "rule_after"),
             ("K:KXAAAGASMAXM-26DEC31-4.10", dt_ts(2026, 12, 1, 5, 0), "rule_from"),
             ("K:KXWTIMAX-26DEC31-T115", None, "issuance")]
    for mid, exp, src in cases:
        txt = r.get(mid)
        meta = next((m for f in D.frames for m in f["rows"] if m["id"] == mid), None)
        ws, got_src = S.window_start(txt, meta["open"])
        check("window_start(%s) source %s" % (mid, src), got_src == src and (exp is None or abs(ws - exp) < 1), "(%s %s)" % (S.iso(ws), got_src))
        if exp is None:
            check("  issuance start equals the market open field", abs(ws - meta["open"]) < 1, "(%s)" % S.iso(ws))
        else:
            check("  rule-text start equals the market open field", abs(ws - meta["open"]) < 1, "(rule %s, open %s)" % (S.iso(ws), S.iso(meta["open"])))
    # every HIGHM/LOWM rung in the frames: rule-text start == open field
    mism = 0
    n = 0
    for f in D.frames[-1:]:
        for m in f["rows"]:
            if m["series"] in S.FAM and m["series"].endswith("M"):
                ws, src = S.window_start(r.get(m["id"]), m["open"])
                n += 1
                mism += abs(ws - m["open"]) > 1
    check("all %d HIGHM/LOWM rungs of the last frame: rule-text window start == market open" % n, mism == 0, "(%d differ)" % mism)
    # partial first hour: how much does the declared exclusion matter on the real Dec 9 22:20Z contracts
    diffs = []
    for tk in ("KXWTIFUTURE", "KXBRENTFUTURE", "KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP", "KXHHGASFUTURE"):
        d = D.candles(tk)
        ws = dt_ts(2026, 12, 9, 22, 20)
        m_in = (d["end"] - 3600.0 >= ws) & (d["end"] <= T_END)
        m_with = (d["end"] > ws) & (d["end"] <= T_END)           # also the straddling 22:00-23:00 candle
        for kind, arr in (("hi", d["hi"]), ("lo", d["lo"])):
            a, b = (arr[m_in].max(), arr[m_with].max()) if kind == "hi" else (arr[m_in].min(), arr[m_with].min())
            diffs.append((tk, kind, float(a), float(b)))
    changed = [x for x in diffs if abs(x[2] - x[3]) > 1e-12]
    print("    info: the straddling 22:00-23:00 Dec 9 candle changes the seeded extreme for %d of %d (perp, kind) pairs: %s" % (
        len(changed), len(diffs), json.dumps(changed)))


def dt_ts(y, m, d, h=0, mi=0):
    import datetime as dt
    return dt.datetime(y, m, d, h, mi, tzinfo=dt.timezone.utc).timestamp()


# ------------------------------------------------------------------ V3
class Stub:
    def __init__(self, fts, asof):
        self.fts, self.asof = fts, asof


def v3():
    print("V3 frame sampling")
    close = 100000.0
    fts = [close - 48 * 3600 - 20 * 60, close - 24 * 3600 - 89 * 60, close - 6 * 3600 - 91 * 60, close - 3600 - 10]
    D = Stub(fts, close + 10)
    exp = ["ok", "ok", "stale", "ok"]
    got = [S.pick_frame(D, close, h)[0] for h in (48, 24, 6, 1)]
    check("statuses ok / ok (89 min) / stale (91 min) / ok", got == exp, str(got))
    check("picks the latest frame at or before the target", S.pick_frame(D, close, 48)[1] == 0)
    check("a frame stamped after the target is never picked", S.pick_frame(Stub(fts + [close - 3600 + 1], close + 10), close, 1)[1] == 3)
    check("future", S.pick_frame(Stub(fts, close - 2 * 3600), close, 1)[0] == "future")
    check("missing", S.pick_frame(Stub([close - 40 * 3600], close + 5), close, 48)[0] == "missing")
    check("exactly 90 minutes old is ok, 90 min + 1 s is stale", S.pick_frame(Stub([close - 3600 - 5400], close), close, 1)[0] == "ok" and
          S.pick_frame(Stub([close - 3600 - 5401], close), close, 1)[0] == "stale")


# ------------------------------------------------------------------ V4
def v4():
    print("V4 arithmetic")
    check("fee(0.30) = 0.07*0.3*0.7", abs(S.fee(0.30) - 0.0147) < 1e-12)
    r = {"p": 0.50, "mid": 0.30, "ya": 0.32, "yb": 0.28, "p_lo": 0.40, "p_hi": 0.60, "event": "e"}
    x = S.pnl_row(r, 1)
    check("YES clearing row, y=1: 1 - 0.32 - fee(0.32)", abs(x[0] - (1 - 0.32 - S.fee(0.32))) < 1e-12 and x[1] == "Y" and x[2] is True, str(x))
    x = S.pnl_row(r, 0)
    check("YES clearing row, y=0: -0.32 - fee", abs(x[0] - (-0.32 - S.fee(0.32))) < 1e-12)
    r2 = {"p": 0.10, "mid": 0.30, "ya": 0.32, "yb": 0.28, "p_lo": 0.05, "p_hi": 0.25, "event": "e"}
    x = S.pnl_row(r2, 0)
    check("NO clearing row pays at 1-yb = 0.72", abs(x[0] - (1 - 0.72 - S.fee(0.72))) < 1e-12 and x[1] == "N" and x[2] is False, str(x))
    check("model - mid exactly 0.06 does not clear", S.pnl_row({"p": 0.36, "mid": 0.30, "ya": 0.32, "yb": 0.28, "p_lo": 0.3, "p_hi": 0.4, "event": "e"}, 1) is None)
    rows = [{"event": "a", "p": 0.2, "mid": 0.5, "y": 0, "p_lo": 0.1, "p_hi": 0.3, "ya": 0.52, "yb": 0.48},
            {"event": "b", "p": 0.9, "mid": 0.5, "y": 1, "p_lo": 0.8, "p_hi": 0.95, "ya": 0.52, "yb": 0.48}]
    m = S.summarize(rows, "t")
    check("Brier model 0.025, mid 0.25, d -0.225", abs(m["brier_model"] - 0.025) < 1e-12 and abs(m["brier_mid"] - 0.25) < 1e-12 and abs(m["d"] + 0.225) < 1e-12)
    check("bias model (0.2-0.9+... ) = mean(p-y) = (0.2+(-0.1))/2", abs(m["bias_model"] - 0.05) < 1e-12)
    exp_pnl = (1 - 0.52 - 0.52 * 0.48 * 0.07 * 0 - S.fee(0.52)) + (0 - 0)      # row b: YES clears (0.9-0.5>0.06): y=1; row a: NO clears: y=0 -> (1-0)-0.52-fee
    exp_pnl = (1 - 0.52 - S.fee(0.52)) + ((1 - 0) - 0.52 - S.fee(0.52))
    check("P&L sum", abs(m["pnl_sum"] - exp_pnl) < 1e-12, "(%.4f vs %.4f)" % (m["pnl_sum"], exp_pnl))
    pt, lo, hi = S.boot_ci([1.0, 2.0, 3.0, 4.0], [1, 1, 1, 1])
    check("bootstrap point 2.5 and interval inside [1,4]", abs(pt - 2.5) < 1e-12 and 1 <= lo <= 2.5 <= hi <= 4)
    pt2 = S.boot_ci([1.0, 2.0, 3.0, 4.0], [1, 1, 1, 1])
    check("bootstrap deterministic (fixed seed)", pt2 == (pt, lo, hi))
    check("binomial tail P(X>=6 | 12, .5) = 0.6128", abs(S.binom_tail(12, 6) - 0.612793) < 1e-5, "(%.6f)" % S.binom_tail(12, 6))
    # reflection: boundaries
    check("reflect: spot beyond barrier -> 1", S.reflect(90, 86, 0.01, 0.3, "hi") == 1.0 and S.reflect(70, 72, 0.01, 0.3, "lo") == 1.0)
    check("reflect: monotone in vol", S.reflect(80, 86, 0.02, 0.2, "hi") < S.reflect(80, 86, 0.02, 0.3, "hi") < S.reflect(80, 86, 0.02, 0.4, "hi"))


# ------------------------------------------------------------------ V5
def v5(D):
    print("V5 look-ahead and determinism")
    evs = S.events_in_frames(D)
    model_evs = [e for e, i in evs.items() if i["series"] in S.FAM]
    t = dt_ts(2026, 12, 23, 12)
    fi = max(i for i, x in enumerate(D.fts) if x <= t)
    tft = D.frames[fi]["ts"]
    rows_a = []
    for e in model_evs:
        rows_a += S.build_rows(D, evs[e]["close"], 6, fi, e)
    # (a) poison every candle stamped after the frame
    D2 = copy.copy(D)
    D2.raw_candles = copy.deepcopy(D.raw_candles)
    D2.cn = {}
    D2._derived_cache = {}
    poisoned = 0
    for tk, c in D2.raw_candles.items():
        for row in c:
            if row[0] > tft:
                row[2] = row[2] * 3 + 1000.0
                row[3] = row[3] * 0.1
                poisoned += 1
    rows_b = []
    for e in model_evs:
        rows_b += S.build_rows(D2, evs[e]["close"], 6, fi, e)
    keys = ("p", "p_lo", "p_hi", "vol", "ext", "S", "mid", "touched")
    same = len(rows_a) == len(rows_b) and all(all(a.get(k) == b.get(k) for k in keys) for a, b in zip(rows_a, rows_b))
    check("poisoning %d candles stamped after the frame leaves all %d rows of %d events unchanged" % (poisoned, len(rows_a), len(model_evs)), same and len(rows_a) > 20)
    # (b) a Data object that only knows frames up to the frame time gives the same rows
    D3 = S.Data(S.ROOT, tft + 1.0)
    fi3 = len(D3.frames) - 1
    rows_c = []
    for e in model_evs:
        rows_c += S.build_rows(D3, evs[e]["close"], 6, fi3, e)
    same2 = len(rows_c) == len(rows_a) and all(all(a.get(k) == b.get(k) for k in keys) for a, b in zip(rows_a, rows_c))
    check("a Data object built with asof = the frame time reproduces the %d rows (no later frame, tick or outcome is needed)" % len(rows_c), same2)
    check("rows carry no outcome field before scoring", all("y" not in r for r in rows_a))
    # (c) determinism
    h = []
    for _ in range(2):
        rr = []
        for e in model_evs:
            rr += S.sample_event(D, e, evs[e], dt_ts(2026, 12, 25, 21, 48))[0]
        h.append(hashlib.sha256(json.dumps(rr, sort_keys=True, default=str).encode()).hexdigest())
    check("sample_event deterministic over all events", h[0] == h[1])


# ------------------------------------------------------------------ V6
def v6(D):
    print("V6 venue outcomes available in the panel, and the join")
    out = D.panel.outcomes(S.ROOT / "data")
    keys = [k for k in out if any(x in k for x in ("MAX", "MIN", "HIGHM", "LOWM", "HIT"))]
    print("    outcome keys containing MAX/MIN/HIGHM/LOWM/HIT: %s" % keys)
    fam_keys = [k for k in out if k.split("-")[0][2:] in S.ALL_SERIES]
    check("the panel holds NO outcome of the scored families yet (scorer will skip every event today)", len(fam_keys) == 0, "(%d)" % len(fam_keys))
    # join proof on the one settled path market
    ids = [k for k in keys if "KXWTIHIT" in k]
    n_frames = 0
    seen_ids = set()
    for f in D.panel.frames(S.ROOT / "data", start=0, end=int(D.asof) + 1):
        for m in f["markets"]:
            if m["series"] == "KXWTIHIT":
                n_frames += 1
                seen_ids.add(m["id"])
    print("    KXWTIHIT: outcome key(s) %s -> [yes payout, settle ts] %s; frame row ids %s in %d frame rows" % (ids, [out[i] for i in ids], sorted(seen_ids), n_frames))
    # the outcome key is the market id with the settlement suffix; report whether it equals the frame id
    direct = [i for i in seen_ids if i in out]
    stripped = [i for i in seen_ids if (i + "-YES") in out]
    print("    join by exact frame id: %d of %d; join by frame id + '-YES': %d" % (len(direct), len(seen_ids), len(stripped)))
    check("the KXWTIHIT outcome joins to its frame rows (exact id, or id + '-YES')", len(direct) + len(stripped) == len(seen_ids) > 0)
    # the scorer's own settled_events() on a synthetic id set built from real outcome keys
    sets = {"e1": {"ids": set(ids[:1]), "series": "KXWTIHIT", "close": 0, "first": 0}}
    ok, skipped, nonbin = S.settled_events(None, sets, out)
    check("outcome value shape is [yes_payout, settle_ts] and norm_outcome unpacks it", S.norm_outcome(out[ids[0]]) == (out[ids[0]][0], out[ids[0]][1]) and S.norm_outcome(1.0) == (1.0, None))
    ok_t, sk_t, _ = S.settled_events(None, sets, out, asof=out[ids[0]][1] - 1)
    check("an outcome whose settle ts is after asof is not used (look-ahead guard)", ok_t == {} and sk_t == 1)
    check("settled_events() accepts an event whose every rung has a binary outcome", list(ok) == ["e1"] and skipped == 0, str(ok))
    sets2 = {"e2": {"ids": {"K:KXWTIHIGHM-31DEC26-T86"}, "series": "x", "close": 0, "first": 0}}
    ok2, skipped2, _ = S.settled_events(None, sets2, out)
    check("settled_events() skips an event with an unsettled rung", ok2 == {} and skipped2 == 1)
    sets3 = {"e3": {"ids": set(ids[:1]) | {"K:KXWTIHIGHM-31DEC26-T86"}, "series": "x", "close": 0, "first": 0}}
    ok3, skipped3, _ = S.settled_events(None, sets3, out)
    check("settled_events() skips an event when only SOME rungs have an outcome", ok3 == {} and skipped3 == 1)
    # scorer --score runs today and scores nothing
    with tempfile.TemporaryDirectory() as td:
        p = subprocess.run([sys.executable, str(HERE / "score_extrema.py"), "--score", "--out", td], capture_output=True, text=True)
        txt = p.stdout
        print("    --score today: exit %d; %s" % (p.returncode, [l for l in txt.splitlines() if "VERDICT" in l or "settled events scored" in l]))
        check("--score exits 0 with 0 scored events and a NOT SEATED verdict", p.returncode == 0 and "settled events scored 0" in txt and "NOT SEATED" in txt, p.stderr[-300:])


# ------------------------------------------------------------------ V7
def v7():
    print("V7 end-to-end rehearsal on PSEUDO outcomes (plumbing only; model-vs-market gaps here are meaningless because the market"
          " prices the real 12-31 close while the pseudo close is 2026-12-24 12:00Z)")
    with tempfile.TemporaryDirectory() as td:
        t0 = time.time()
        p = subprocess.run([sys.executable, str(HERE / "score_extrema.py"), "--rehearsal-score", "--out", td], capture_output=True, text=True)
        el = time.time() - t0
        check("--rehearsal-score exits 0", p.returncode == 0, p.stderr[-400:])
        check("runs in under 120 s", el < 120, "(%.1f s)" % el)
        j = json.load(open(Path(td) / "results_rehearsal.json"))
        res = j["results"]
        print("    scored events %d; strata %s" % (j["meta"]["n_scored"], res["strata"]))
        hp = res["headline_pooled"]
        print("    headline rows %s events %s; Brier model %s mid %s; clearing rows %s; verdict %s" % (
            hp.get("n"), hp.get("events"), hp.get("brier_model"), hp.get("brier_mid"), hp.get("n_clear"), res["verdict"]))
        check("rehearsal scored at least one event", j["meta"]["n_scored"] >= 1)
        # recompute one pseudo outcome independently
        rows = j["rows"]
        bad = 0
        n = 0
        D = S.Data(S.ROOT, time.time())
        pc = dt_ts(2026, 12, 24, 12)
        for r in rows:
            if r.get("perp") and not r.get("unseeded"):
                cs = D.cs[r["perp"]]
                raw = json.load(open(D.candles_path))["candles"][r["perp"]]
                ws = r["ws"]
                if r["kind"] == "hi":
                    y = int(any(h / cs >= r["B"] for end, o, h, l, c, v in raw if end - 3600 >= ws and end <= pc))
                else:
                    y = int(any(l / cs <= r["B"] for end, o, h, l, c, v in raw if end - 3600 >= ws and end <= pc))
                n += 1
                bad += y != r["y"]
        check("pseudo outcomes of %d seeded rows equal an independent recomputation" % n, bad == 0 and n > 0, "(%d differ)" % bad)
        tou = [r for r in rows if r["stratum"] == "touched"]
        print("    touched rows %d, share resolving YES under the perp-candle pseudo outcome: %s" % (len(tou), np.mean([r["y"] for r in tou]) if tou else None))


def v8(D):
    print("V8 the venue-outcome code path (run_score, [yes_payout, settle_ts] shape, asof filter) on shifted real frames")
    evs = S.events_in_frames(D)
    pc = dt_ts(2026, 12, 24, 12)
    pseudo, _ = S.pseudo_outcomes(D, evs, pc)
    shaped = {k: [float(y), pc + 60.0] for k, y in pseudo.items()}
    evs2 = {e: dict(info, close=pc) for e, info in evs.items()}
    res_a, rows_a, settled_a, sk_a = S.run_score(D, evs2, shaped, pc + 3600.0, None)
    res_b, rows_b, settled_b, sk_b = S.run_score(D, evs, pseudo, None, pc)
    ha, hb = res_a["headline_pooled"], res_b["headline_pooled"]
    check("real-shaped outcomes through the real code path reproduce the override path", ha["n"] == hb["n"] > 0 and abs(ha["brier_model"] - hb["brier_model"]) < 1e-12
          and abs(ha["pnl_sum"] - hb["pnl_sum"]) < 1e-12, "(rows %d, events scored %d)" % (ha["n"], len(settled_a)))
    res_c, rows_c, settled_c, sk_c = S.run_score(D, evs2, shaped, pc - 1.0, None)
    check("outcomes stamped after asof are ignored: nothing scored, verdict NOT SEATED", len(settled_c) == 0 and res_c["verdict"].startswith("NOT SEATED"), res_c["verdict"])
    # a partially settled event is skipped
    some = dict(list(shaped.items())[:1])
    res_d, rows_d, settled_d, sk_d = S.run_score(D, evs2, some, pc + 3600.0, None)
    check("an event with only one rung settled is skipped", len(settled_d) == 0)


def main():
    t0 = time.time()
    D = S.Data(S.ROOT, time.time())
    v1()
    v2(D)
    v3()
    v4()
    v5(D)
    v6(D)
    v7()
    v8(D)
    print("\nelapsed %.1fs; %s" % (time.time() - t0, "ALL HARD CHECKS PASS" if not FAIL else "FAILED: %s" % FAIL))
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
