#!/usr/bin/env python3
"""p5-pathquote-leadlag-2026-12-27-A.py - do the quotes of P5 PATH rungs lag the underlying perp? (pre-registered design)

Paper only. Read-only on data/ (recorded frames through engine.panel; the candle cache and perp tape through the
unchanged scorer's Data class). Nothing is written except stdout. Run from anywhere:
    python3 -I research/notes/p5-pathquote-leadlag-2026-12-27-A.py > research/notes/p5-pathquote-leadlag-2026-12-27-A.out.txt

DESIGN (fixed before any result was seen; see the .md)
  Unit: a rung (market id) in three consecutive RECORDED frames t-1, t, t+1 (no frame of the triple with ok != True,
  both gaps 20..45 min).  Conditions
    at t-1, t, t+1 : status active, yb and ya present with yb <= ya (two-sided), perp open == 1, perp ref present and
                     fresh (age <= 3 h by the scorer's ref_age: ref_ts if recorded, else time since the ref last changed)
    at t only      : mid in [0.05, 0.95]; spread ya-yb <= 0.08; close - t > 24 h; the barrier(s) not yet crossed by the
                     perp record since the window start (the scorer's seed(): hourly candles plus tape/frame ticks; a row the
                     check cannot seed is DROPPED and counted); trailing 14-day hourly-candle vol with >= 100 candles
  x_prev = ln(ref_t/ref_{t-1}); x_next = ln(ref_{t+1}/ref_t); dm_prev = mid_t - mid_{t-1}; dm_next = mid_{t+1} - mid_t.
  d = dP/dlnS at the rung's own barrier, S = ref_t / cs (the scorer's units), vol = trailing 14 d (calendar-time
  annualisation, no floor), T = (close - t)/year, by a CENTRAL finite difference (step 1e-3 in lnS):
    single barrier (HIGHM, LOWM, WHEN*HIT): the scorer's `reflect` imported UNCHANGED (martingale lognormal, continuous
        monitoring);
    two-barrier 'hit A before B' (KXGOLDHIT, KXSILVERHIT, KXWTIHIT): P(YES = the first-named level is hit first) with the
        infinite-horizon martingale formula P(lo first) = (U-S)/(U-L), P(hi first) = (S-L)/(U-L) (the venue horizon is a
        year, far past the 4-9% distances; this is my own implementation, flagged 'two-barrier' in the tables).
  Regression, pooled, no intercept:  dm_next - d*x_next = beta * (d*x_prev) + e.   beta = 0: already absorbed; beta > 0: lags.
  Contemporaneous check: gamma = dm_prev on d*x_prev (should be near 1); beta/gamma is reported as well.
  Inference: cluster bootstrap by (UTC calendar day of t) x underlying, 4000 resamples, seed 20261227, 90% percentile.
  Economics: rows with |d*x_prev| >= 0.01, signal sign(d*x_prev) (+1 = buy YES at the ask, -1 = sell YES / buy NO at the bid),
  gross = sign * dm_next.  Cost A 'hold to next mid' = half spread at t + 0.07 mid (1-mid) (taker in, exit marked at the next mid);
  cost B 'round trip' = half spread at t + half spread at t+1 + fee(mid_t) + fee(mid_{t+1}) (taker in and out).
"""
import datetime as dt
import importlib.util
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path("/home/claude/kalshi-capital")
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402

SCORER = ROOT / "research/notes/p5-prereg-score-2026-12-31/score_extrema.py"
_spec = importlib.util.spec_from_file_location("score_extrema_unchanged", SCORER)
SE = importlib.util.module_from_spec(_spec)
sys.modules["score_extrema_unchanged"] = SE
_spec.loader.exec_module(SE)          # imported unchanged; nothing in the file is edited

from engine import panel  # noqa: E402

BOOT_N, SEED, CI = 4000, 20261227, 0.90
STEP = 1e-3                           # central difference in lnS
MAX_STALE = 3 * 3600.0
GAP_LO, GAP_HI = 20 * 60.0, 45 * 60.0
MID_LO, MID_HI, MAX_SPREAD = 0.05, 0.95, 0.08
MIN_TO_CLOSE = 24 * 3600.0
ZMIN = 0.01
FEE = 0.07

# series -> (perp ticker, underlying, kind): kind 'hi' / 'lo' single barrier, '2b' two barrier
SER = {}
for _n, _tk in [("WTI", "KXWTIFUTURE"), ("BRENT", "KXBRENTFUTURE"), ("GOLD", "KXGOLDPERP"), ("SILVER", "KXSILVERPERP"),
                ("COPPER", "KXCOPPERPERP"), ("NATGAS", "KXHHGASFUTURE")]:
    SER["KX%sHIGHM" % _n] = (_tk, _n, "hi")
    SER["KX%sLOWM" % _n] = (_tk, _n, "lo")
SER["KXWHENWTIHIT"] = ("KXWTIFUTURE", "WTI", "hi")
SER["KXWHENGOLDHIT"] = ("KXGOLDPERP", "GOLD", "hi")
SER["KXWHENSILVERHIT"] = ("KXSILVERPERP", "SILVER", "hi")
SER["KXGOLDHIT"] = ("KXGOLDPERP", "GOLD", "2b")
SER["KXSILVERHIT"] = ("KXSILVERPERP", "SILVER", "2b")
SER["KXWTIHIT"] = ("KXWTIFUTURE", "WTI", "2b")
SE.ALL_SERIES = set(SE.ALL_SERIES) | set(SER)     # in this process only: let the scorer's Data keep these rows

TRIED = []                                         # every interval / cut looked at


def tried(label):
    TRIED.append(label)


def iso(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ")


def day(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d")


# ---------------------------------------------------------------- barriers and model
import re  # noqa: E402


def barriers(m):
    """-> (kind, B or (yes_level, other_level)) or None."""
    tk, und, kind = SER[m["series"]]
    st = m.get("strike") or {}
    if kind == "hi":
        if st.get("floor") is not None:
            return st["floor"]
        mm = re.match(r"K:KXWHEN\w+HIT-(\d+(?:\.\d+)?)-", m["id"])
        return float(mm.group(1)) if mm else None
    if kind == "lo":
        return st.get("cap")
    t = m.get("title") or ""
    a = re.search(r"\$([\d,\.]+) before \$([\d,\.]+)\?", t)
    f = re.search(r"\[\$([\d,\.]+) first\]", t)
    if not a or not f:
        return None
    x, y = (float(a.group(1).replace(",", "")), float(a.group(2).replace(",", "")))
    first = float(f.group(1).replace(",", ""))
    if abs(first - x) > 1e-9:
        return None
    return (x, y)


def p_model(kind, S, B, T, vol):
    if kind in ("hi", "lo"):
        return SE.reflect(S, B, T, vol, kind)
    a, b = B                                        # YES = a is hit first, b the other level
    lo, hi = min(a, b), max(a, b)
    if not (lo < S < hi):
        return None
    return (hi - S) / (hi - lo) if a == lo else (S - lo) / (hi - lo)


def model_delta(kind, S, B, T, vol):
    up, dn = p_model(kind, S * math.exp(STEP), B, T, vol), p_model(kind, S * math.exp(-STEP), B, T, vol)
    if up is None or dn is None:
        return None
    return (up - dn) / (2 * STEP)


# ---------------------------------------------------------------- bootstrap
def boot_ratio(num, den, keys, extra=None):
    """Cluster bootstrap of sum(num)/sum(den) (+ optional second ratio sum(extra)/sum(den)). keys: list of cluster labels per row."""
    tried_flag = True  # noqa: F841
    ks = sorted(set(keys))
    ix = {k: i for i, k in enumerate(ks)}
    c = np.array([ix[k] for k in keys])
    G = len(ks)
    n = np.zeros(G)
    sn = np.zeros(G)
    sd = np.zeros(G)
    np.add.at(n, c, 1.0)
    np.add.at(sn, c, np.asarray(num, float))
    np.add.at(sd, c, np.asarray(den, float))
    pt = sn.sum() / sd.sum() if sd.sum() != 0 else float("nan")
    if G < 2:
        return pt, float("nan"), float("nan"), G
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, G, size=(BOOT_N, G))
    dd = sd[idx].sum(1)
    est = np.where(dd != 0, sn[idx].sum(1) / np.where(dd != 0, dd, 1), np.nan)
    a = (1 - CI) / 2
    return pt, float(np.nanquantile(est, a)), float(np.nanquantile(est, 1 - a)), G


def fmt_ci(r, nd=3):
    pt, lo, hi, G = r
    return "%+.*f [%+.*f, %+.*f] G=%d" % (nd, pt, nd, lo, nd, hi, G)


# ---------------------------------------------------------------- build rows
def build():
    asof = None
    allf = []                                       # (ts, ok)
    for f in panel.frames(str(ROOT / "data"), start=0, end=2 ** 31):
        allf.append((f["ts"], f.get("ok") is True))
    asof = allf[-1][0]
    D = SE.Data(ROOT, asof)
    fidx = {f["ts"]: i for i, f in enumerate(D.frames)}
    rowsby = []                                     # per D frame: dict id -> market row
    for f in D.frames:
        rowsby.append({m["id"]: m for m in f["rows"] if m["series"] in SER})
    F = Counter()                                   # funnel
    Fs = defaultdict(Counter)                       # funnel by series
    out = []
    volc = {}
    seedc = {}

    def drop(stage, ser):
        F[stage] += 1
        Fs[ser][stage] += 1

    n_triples = 0
    for i in range(1, len(allf) - 1):
        (t0, o0), (t1, o1), (t2, o2) = allf[i - 1], allf[i], allf[i + 1]
        if not (o0 and o1 and o2):
            continue
        if not (GAP_LO <= t1 - t0 <= GAP_HI and GAP_LO <= t2 - t1 <= GAP_HI):
            continue
        n_triples += 1
        i0, i1, i2 = fidx[t0], fidx[t1], fidx[t2]
        for rid, m1 in rowsby[i1].items():
            ser = m1["series"]
            F["rung-frames at t (series list, ok triple)"] += 1
            Fs[ser]["rung-frames at t (series list, ok triple)"] += 1
            m0, m2 = rowsby[i0].get(rid), rowsby[i2].get(rid)
            if m0 is None or m2 is None:
                drop("not in all three frames", ser)
                continue
            ms = (m0, m1, m2)
            if any(m.get("status") != "active" for m in ms):
                drop("status not active", ser)
                continue
            if any(m.get("yb") is None or m.get("ya") is None or m["yb"] > m["ya"] for m in ms):
                drop("not two-sided at all three", ser)
                continue
            mid = [0.5 * (m["yb"] + m["ya"]) for m in ms]
            if not (MID_LO <= mid[1] <= MID_HI):
                drop("mid at t outside [.05,.95]", ser)
                continue
            if m1["ya"] - m1["yb"] > MAX_SPREAD + 1e-12:
                drop("spread at t > 0.08", ser)
                continue
            if m1["close"] - t1 <= MIN_TO_CLOSE:
                drop("<= 24 h to close", ser)
                continue
            tk, und, kind = SER[ser]
            ages, refs, opens = [], [], []
            for fi in (i0, i1, i2):
                age, derived, op, ref = D.ref_age(tk, fi)
                ages.append(age)
                refs.append(ref)
                opens.append(op)
            if any(o != 1 for o in opens):
                drop("perp not open (==1) at all three", ser)
                continue
            if any(a is None or a > MAX_STALE for a in ages) or any(r is None or r <= 0 for r in refs):
                drop("perp ref missing/stale (>3h) at any of three", ser)
                continue
            B = barriers(m1)
            if B is None:
                drop("barrier not parsed", ser)
                continue
            vk = (tk, t1)
            if vk not in volc:
                volc[vk] = D.vol(tk, t1)
            vol, npts, vage = volc[vk]
            if vol is None or npts < 100:
                drop("vol: fewer than 100 candles", ser)
                continue
            cs = D.cs.get(tk)
            if not cs:
                drop("no candle scale", ser)
                continue
            S = refs[1] / cs
            rule = D.rules.get(rid)
            ws, wsrc = SE.window_start(rule, m1.get("open"))
            sk = (tk, ws, t1, kind)
            if sk not in seedc:
                if kind == "2b":
                    sh, sl = D.seed(tk, ws, t1, i1, "hi"), D.seed(tk, ws, t1, i1, "lo")
                    seedc[sk] = (sh["ok"] and sl["ok"], sh.get("ext"), sl.get("ext"))
                else:
                    s_ = D.seed(tk, ws, t1, i1, kind)
                    seedc[sk] = (s_["ok"], s_.get("ext"), None)
            ok, e1, e2 = seedc[sk]
            if not ok:
                drop("touch check unseeded (dropped)", ser)
                continue
            if kind == "hi":
                touched = e1 >= B
            elif kind == "lo":
                touched = e1 <= B
            else:
                touched = (e1 >= max(B)) or (e2 <= min(B))
            if touched:
                drop("barrier already crossed (touched)", ser)
                continue
            T = (m1["close"] - t1) / SE.YEAR_S
            d = model_delta(kind, S, B, T, vol)
            if d is None:
                drop("model delta undefined", ser)
                continue
            # information about t+1 used only to flag, not to select (sensitivity)
            tk2 = D.seed(tk, ws, t2, i2, kind if kind != "2b" else "hi") if kind != "2b" else None
            if kind == "hi":
                t2touch = bool(tk2["ok"] and tk2["ext"] >= B)
            elif kind == "lo":
                t2touch = bool(tk2["ok"] and tk2["ext"] <= B)
            else:
                t2touch = False
            x_prev = math.log(refs[1] / refs[0])
            x_next = math.log(refs[2] / refs[1])
            F["USED"] += 1
            Fs[ser]["USED"] += 1
            out.append({"id": rid, "ser": ser, "und": und, "kind": kind, "t": t1, "day": day(t1),
                        "x_prev": x_prev, "x_next": x_next, "d": d, "z": d * x_prev, "w": d * x_next,
                        "dm_prev": mid[1] - mid[0], "dm_next": mid[2] - mid[1], "mid": mid[1],
                        "spr": m1["ya"] - m1["yb"], "spr2": m2["ya"] - m2["yb"], "mid2": mid[2],
                        "T_days": (m1["close"] - t1) / 86400.0, "vol": vol, "t2touch": t2touch,
                        "p_model": p_model(kind, S, B, T, vol)})
    return out, F, Fs, allf, n_triples, D


# ---------------------------------------------------------------- reporting helpers
def regress(rows, label, count=True, scaled=True):
    if count:
        tried("beta: " + label)
    if not rows:
        return "%-34s n=0" % label
    z = np.array([r["z"] for r in rows])
    y = np.array([r["dm_next"] - r["w"] for r in rows])
    dp = np.array([r["dm_prev"] for r in rows])
    keys = [(r["day"], r["und"]) for r in rows]
    b = boot_ratio(y * z, z * z, keys)
    s = "%-34s n=%4d clusters=%3d  beta %s" % (label, len(rows), b[3], fmt_ci(b))
    if scaled:
        g = boot_ratio(dp * z, z * z, keys)
        s += "\n%-34s %26s gamma(dm_prev on z) %s" % ("", "", fmt_ci(g))
        if g[0] != 0 and abs(g[0]) > 1e-9:
            s += "  beta/gamma %+.3f" % (b[0] / g[0])
    return s


def econ(rows, label, cost, count=True):
    """gross = sign(z)*dm_next over rows with |z| >= ZMIN; cost per contract."""
    if count:
        tried("econ(%s): %s" % (cost, label))
    sel = [r for r in rows if abs(r["z"]) >= ZMIN]
    if not sel:
        return "%-34s n=0 (no |z|>=%.2f rows)" % (label, ZMIN)
    sg = np.array([math.copysign(1.0, r["z"]) for r in sel])
    gross = sg * np.array([r["dm_next"] for r in sel])
    if cost == "A":
        c = np.array([0.5 * r["spr"] + FEE * r["mid"] * (1 - r["mid"]) for r in sel])
    else:
        c = np.array([0.5 * r["spr"] + 0.5 * r["spr2"] + FEE * r["mid"] * (1 - r["mid"]) + FEE * r["mid2"] * (1 - r["mid2"])
                      for r in sel])
    keys = [(r["day"], r["und"]) for r in sel]
    g = boot_ratio(gross, np.ones(len(sel)), keys)
    return ("%-34s n=%4d clusters=%3d  gross %s  cost %.4f  net %+.4f  %s" %
            (label, len(sel), g[3], fmt_ci(g, 4), c.mean(), g[0] - c.mean(),
             "CLEARS" if g[1] - c.mean() > 0 else ("point>cost, CI no" if g[0] - c.mean() > 0 else "no")))


def main():
    print("p5-pathquote-leadlag-2026-12-27-A  (paper only; read-only; deterministic)")
    out, F, Fs, allf, n_triples, D = build()
    print("\n== DATA ==")
    print("recorded frames: %d (%s to %s), ok != True: %d; frames used by Data (ok): %d" %
          (len(allf), iso(allf[0][0]), iso(allf[-1][0]), sum(1 for _, o in allf if not o), len(D.frames)))
    gaps = np.diff([t for t, _ in allf]) / 60.0
    print("frame gap minutes: min %.1f median %.1f max %.1f; gaps outside 20..45: %d" %
          (gaps.min(), np.median(gaps), gaps.max(), int(((gaps < 20) | (gaps > 45)).sum())))
    print("ok triples with both gaps 20..45 min: %d" % n_triples)
    print("scorer module imported unchanged:", SCORER.relative_to(ROOT), "| candle cache ts", iso(D.candles_ts))
    print("\nfunnel (rung-triples; each stage counted for rows that survived the stages above it):")
    order = ["rung-frames at t (series list, ok triple)", "not in all three frames", "status not active",
             "not two-sided at all three", "mid at t outside [.05,.95]", "spread at t > 0.08", "<= 24 h to close",
             "perp not open (==1) at all three", "perp ref missing/stale (>3h) at any of three", "barrier not parsed",
             "vol: fewer than 100 candles", "no candle scale", "touch check unseeded (dropped)",
             "barrier already crossed (touched)", "model delta undefined", "USED"]
    for s in order:
        print("  %-52s %7d" % (s, F.get(s, 0)))
    print("by series (candidate rung-frames -> USED):")
    for s in sorted(SER):
        c = Fs.get(s, Counter())
        top = [(k, v) for k, v in c.items() if k not in ("rung-frames at t (series list, ok triple)", "USED")]
        top.sort(key=lambda kv: -kv[1])
        print("  %-16s cand %6d used %5d | main drops: %s" %
              (s, c.get("rung-frames at t (series list, ok triple)", 0), c.get("USED", 0),
               "; ".join("%s %d" % kv for kv in top[:3])))
    if not out:
        print("\nNO USABLE ROWS. Verdict: the sample is empty.")
        return
    ts = np.array([r["t"] for r in out])
    print("\nUSED rows: %d, span %s to %s, distinct rungs %d, distinct (day, und) clusters %d, distinct days %d" %
          (len(out), iso(ts.min()), iso(ts.max()), len({r["id"] for r in out}),
           len({(r["day"], r["und"]) for r in out}), len({r["day"] for r in out})))
    print("by underlying: " + ", ".join("%s n=%d clusters=%d rungs=%d" % (
        u, sum(1 for r in out if r["und"] == u), len({r["day"] for r in out if r["und"] == u}),
        len({r["id"] for r in out if r["und"] == u})) for u in sorted({r["und"] for r in out})))
    print("by series: " + ", ".join("%s %d" % (s, sum(1 for r in out if r["ser"] == s)) for s in sorted({r["ser"] for r in out})))
    print("by day: " + ", ".join("%s %d" % (d, sum(1 for r in out if r["day"] == d)) for d in sorted({r["day"] for r in out})))
    z = np.array([r["z"] for r in out])
    print("d*x_prev: sd %.4f, |z|>=0.01: %d rows; |d|: median %.3f, p90 %.3f; |x_prev| median %.5f; vol median %.3f; T_days median %.1f" %
          (z.std(), int((np.abs(z) >= ZMIN).sum()), np.median([abs(r["d"]) for r in out]),
           np.percentile([abs(r["d"]) for r in out], 90), np.median([abs(r["x_prev"]) for r in out]),
           np.median([r["vol"] for r in out]), np.median([r["T_days"] for r in out])))
    print("x_prev == 0 rows: %d (perp ref unchanged between frames)" % sum(1 for r in out if r["x_prev"] == 0))
    print("dm_prev == 0 rows: %d of %d; dm_next == 0: %d" % (sum(1 for r in out if r["dm_prev"] == 0), len(out),
                                                              sum(1 for r in out if r["dm_next"] == 0)))

    print("\n== RESULTS (beta: dm_next - d*x_next = beta * d*x_prev; 90%% cluster bootstrap by day x underlying, %d resamples, seed %d) ==" % (BOOT_N, SEED))
    print(regress(out, "POOLED (primary)"))
    print("\nby underlying:")
    for u in sorted({r["und"] for r in out}):
        print(regress([r for r in out if r["und"] == u], u))
    print("\nsplit by time (median of row times %s):" % iso(float(np.median(ts))))
    med = float(np.median(ts))
    h1 = [r for r in out if r["t"] <= med]
    h2 = [r for r in out if r["t"] > med]
    print(regress(h1, "first half  (%s..%s)" % (iso(min(r["t"] for r in h1)), iso(max(r["t"] for r in h1)))))
    print(regress(h2, "second half (%s..%s)" % (iso(min(r["t"] for r in h2)), iso(max(r["t"] for r in h2)))) if h2 else "second half: empty")
    print("\nsensitivity (counted in 'tried'): rows whose barrier is crossed at t+1 removed, series family:")
    print(regress([r for r in out if not r["t2touch"]], "drop touched-at-t+1", scaled=False))
    print(regress([r for r in out if r["kind"] != "2b"], "single-barrier rungs only", scaled=False))
    print(regress([r for r in out if r["kind"] == "2b"], "two-barrier rungs only", scaled=False))

    print("\n== ECONOMICS: rows |d*x_prev| >= %.2f, gross = sign(d*x_prev)*dm_next vs cost per contract ==" % ZMIN)
    print("(cost A: half spread at t + 0.07 mid(1-mid), exit marked at next mid; cost B: half spreads at t and t+1 + both fees)")
    for c in ("A", "B"):
        print("-- cost %s" % c)
        print(econ(out, "POOLED", c))
        for u in sorted({r["und"] for r in out}):
            print(econ([r for r in out if r["und"] == u], u, c))
        print(econ(h1, "first half", c))
        print(econ(h2, "second half", c))
    sel = [r for r in out if abs(r["z"]) >= ZMIN]
    if sel:
        # residual version: remove the model-implied contemporaneous move from dm_next (counted)
        tried("econ residual (dm_next - d*x_next), pooled, cost A")
        sg = np.array([math.copysign(1.0, r["z"]) for r in sel])
        res = sg * np.array([r["dm_next"] - r["w"] for r in sel])
        cA = np.array([0.5 * r["spr"] + FEE * r["mid"] * (1 - r["mid"]) for r in sel])
        g = boot_ratio(res, np.ones(len(sel)), [(r["day"], r["und"]) for r in sel])
        print("residual signal P&L (sign*(dm_next - d*x_next)), pooled: n=%d gross %s cost A %.4f net %+.4f" %
              (len(sel), fmt_ci(g, 4), cA.mean(), g[0] - cA.mean()))

    print("\n== DIAGNOSTIC (not a cut): mid bounce and quote granularity ==")
    dp = np.array([r["dm_prev"] for r in out])
    dn = np.array([r["dm_next"] for r in out])
    print("corr(dm_prev, dm_next) = %+.3f; share dm_prev==0 %.2f; median spread %.3f" %
          (np.corrcoef(dp, dn)[0, 1], float((dp == 0).mean()), float(np.median([r["spr"] for r in out]))))
    print("\n== TRIED: %d intervals/cuts looked at ==" % len(TRIED))
    for t in TRIED:
        print("  -", t)


if __name__ == "__main__":
    main()
