#!/usr/bin/env python3
"""P8 research: before a daily commodity ladder closes, what predicts the exact settlement print better:
the ladder's OWN implied centre (probit fit to its rung mids) or the perp's ref?   (PAPER MONEY; read-only on data/)

Run from the repo root:   python3 -I research/notes/p8-ladder-centre-vs-print-2026-12-25.py
Deterministic: no randomness, no clock, no network. Reads data/snaps, data/meta/settle_values.json,
data/meta/perp_tape.json (+ research/perp_tape/recovered-*.json.gz through engine.perptape.stitch). Writes nothing.

Rules (all fixed before looking at errors):
  * one observation = one (underlying, close) event; nested rungs of an event are one bet.
  * horizon h in {240,120,60,30} min: frame = latest data/snaps frame with ts <= close - h*60 and
    (close - h*60) - ts <= TOL (900 s). Otherwise the observation is SKIPPED at that horizon (listed).
  * rungs: markets of that event in that frame (series' 'T<strike>' = 'greater' strikes), two-sided quote
    (yb and ya both present), mid = (yb+ya)/2. Fit rungs: LO <= mid <= HI (0.03..0.97 inclusive), need >= 4.
  * fit: P(YES at K) = 1 - Phi((K-c)/s), unweighted least squares on the mids (scipy least_squares in (c, ln s),
    start from a probit-regression guess). Second way: pure-python successive grid zoom.
  * cross: linear interpolation of the strike where the mid crosses 0.5, over ALL two-sided rungs sorted by strike
    (first downward crossing from the low-strike end); NaN if none.
  * perp: ticker row = latest stitched tape row with ts <= frame ts and frame ts - row ts <= 300 s; ref and
    mid=(bid+ask)/2 times the unit scale (power of ten derived from median print/ref, see SCALES block).
  * no look-ahead in any forecast: the ladder frame, the rung quotes and the perp row are all at or before the frame
    time. The print is used only (a) as the thing to be predicted, (b) to pick the power-of-ten unit of each perp,
    (c) in the leave-one-out diagnostic (which rung is nearest the print) - that one is a diagnostic, not a forecast.
"""
import bisect
import json
import math
import pathlib
import statistics
import sys
import gzip

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine.perptape import stitch  # noqa: E402

DATA = ROOT / "data"
SERIES = {"KXGOLDD": ("GOLD", "KXGOLDPERP"), "KXSILVERD": ("SILVER", "KXSILVERPERP"),
          "KXBRENTD": ("BRENT", "KXBRENTFUTURE"), "KXWTI": ("WTI", "KXWTIFUTURE"),
          "KXNATGASD": ("NATGAS", "KXHHGASFUTURE"), "KXCOPPERD": ("COPPER", "KXCOPPERPERP")}
UNDS = ["GOLD", "SILVER", "BRENT", "WTI", "NATGAS", "COPPER"]
HORIZONS = [240, 120, 60, 30]
TOL = 900.0          # max age of ladder frame vs (close - h)
PERP_TOL = 300.0     # max age of the perp row vs the frame
LO, HI = 0.03, 0.97
MIN_RUNGS = 4
AGREE = 0.05         # fit disagreement between the two methods, in units of s, above which we call the fit FAILED


# ---------------------------------------------------------------------------------------------- data loading
def load_frames():
    import glob
    frames = []
    for f in sorted(glob.glob(str(DATA / "snaps" / "*" / "*.json.gz"))):
        j = json.load(gzip.open(f))
        if not j.get("ok"):
            continue
        keep = [m for m in j["markets"] if m.get("series") in SERIES]
        frames.append({"ts": float(j["ts"]), "markets": keep, "file": f.split("snaps/")[1]})
    frames.sort(key=lambda x: x["ts"])
    return frames


def load_events():
    sv = json.load(open(DATA / "meta" / "settle_values.json"))
    ev = []
    for k, v in sv.items():
        if v.get("series") in SERIES:
            ev.append({"event": k, "und": SERIES[v["series"]][0], "series": v["series"], "perp": SERIES[v["series"]][1],
                       "close": float(v["close"]), "print": float(v["v"])})
    ev.sort(key=lambda e: (UNDS.index(e["und"]), e["close"]))
    # one observation per (underlying, close): assert uniqueness
    keys = [(e["und"], e["close"]) for e in ev]
    assert len(keys) == len(set(keys)), "duplicate (underlying, close)"
    return ev


def pick_frame(frames, ts_list, target, tol):
    i = bisect.bisect_right(ts_list, target) - 1
    if i < 0:
        return None
    if target - ts_list[i] > tol:
        return None
    return frames[i]


def pick_frame_scan(frames, target, tol):                       # second way: linear scan
    best = None
    for f in frames:
        if f["ts"] <= target and (best is None or f["ts"] > best["ts"]):
            best = f
    if best is None or target - best["ts"] > tol:
        return None
    return best


def perp_row(rows, tss, t, tol):
    i = bisect.bisect_right(tss, t) - 1
    if i < 0 or t - tss[i] > tol:
        return None
    return rows[i]


def perp_row_scan(rows, t, tol):
    c = [r for r in rows if r[0] <= t]
    if not c:
        return None
    r = max(c, key=lambda r: r[0])
    return r if t - r[0] <= tol else None


def rungs_of(frame, event):
    out = []
    for m in frame["markets"]:
        if m["event"] != event:
            continue
        st = m.get("strike") or {}
        if st.get("type") != "greater" or st.get("floor") is None:
            continue
        yb, ya = m.get("yb"), m.get("ya")
        out.append({"K": float(st["floor"]), "yb": yb, "ya": ya, "id": m["id"]})
    out.sort(key=lambda r: r["K"])
    return out


# ---------------------------------------------------------------------------------------------- fitting
def model(K, c, s):
    return 1.0 - norm.cdf((K - c) / s)


def fit_scipy(K, p):
    K = np.asarray(K, float)
    p = np.asarray(p, float)
    z = norm.ppf(1.0 - np.clip(p, 1e-4, 1 - 1e-4))              # = (K-c)/s
    A = np.vstack([K, np.ones_like(K)]).T
    slope, icpt = np.linalg.lstsq(A, z, rcond=None)[0]
    if slope <= 0:
        slope = 1.0 / max(K.max() - K.min(), 1e-9)
    s0 = 1.0 / slope
    c0 = -icpt / slope
    r = least_squares(lambda x: model(K, x[0], math.exp(x[1])) - p, [c0, math.log(s0)], method="lm",
                      xtol=1e-14, ftol=1e-14, gtol=1e-14, max_nfev=2000)
    c, s = float(r.x[0]), float(math.exp(r.x[1]))
    rms = float(math.sqrt(np.mean(r.fun ** 2)))
    return c, s, rms, bool(r.success)


def sse(K, p, c, s):
    return sum((pi - (1.0 - 0.5 * math.erfc(-((Ki - c) / s) / math.sqrt(2.0)))) ** 2 for Ki, pi in zip(K, p))


def fit_grid(K, p):
    """Independent second way: successive 2-D grid zoom on (c, ln s) with the pure-python normal cdf."""
    rng = max(K) - min(K)
    c_lo, c_hi = min(K) - rng, max(K) + rng
    ls_lo, ls_hi = math.log(rng / 200.0), math.log(rng * 4.0)
    n = 41
    best = None
    for _ in range(14):
        best = None
        for i in range(n):
            c = c_lo + (c_hi - c_lo) * i / (n - 1)
            for j in range(n):
                ls = ls_lo + (ls_hi - ls_lo) * j / (n - 1)
                v = sse(K, p, c, math.exp(ls))
                if best is None or v < best[0]:
                    best = (v, c, ls, i, j)
        _, c, ls, i, j = best
        dc, dl = (c_hi - c_lo) / (n - 1), (ls_hi - ls_lo) / (n - 1)
        c_lo, c_hi = c - 2 * dc, c + 2 * dc
        ls_lo, ls_hi = ls - 2 * dl, ls + 2 * dl
    return best[1], math.exp(best[2])


def cross_half(rungs):
    """First strike (from the low end) where the mid goes from >=0.5 to <0.5, linear interpolation. NaN if none."""
    pts = [(r["K"], (r["yb"] + r["ya"]) / 2.0) for r in rungs if r["yb"] is not None and r["ya"] is not None]
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 > p1:
            return k0 + (0.5 - p0) * (k1 - k0) / (p1 - p0)
    return float("nan")


def cross_half_check(rungs):
    """Second way: list sign changes of (mid-0.5) and use np.interp on the bracketing pair."""
    pts = [(r["K"], (r["yb"] + r["ya"]) / 2.0) for r in rungs if r["yb"] is not None and r["ya"] is not None]
    for a in range(len(pts) - 1):
        if pts[a][1] - 0.5 >= 0 > pts[a + 1][1] - 0.5:
            ks = [pts[a][0], pts[a + 1][0]]
            ps = [pts[a][1], pts[a + 1][1]]
            return float(np.interp(0.5, ps[::-1], ks[::-1]))
    return float("nan")


# ---------------------------------------------------------------------------------------------- observation builder
def build(frames, events, tape, scales, tol=TOL, lo=LO, hi=HI):
    fts = [f["ts"] for f in frames]
    tss = {t: [r[0] for r in rows] for t, rows in tape.items()}
    obs, skips = [], []
    for e in events:
        for h in HORIZONS:
            target = e["close"] - h * 60.0
            fr = pick_frame(frames, fts, target, tol)
            fr2 = pick_frame_scan(frames, target, tol)
            assert (fr is None) == (fr2 is None) and (fr is None or fr["ts"] == fr2["ts"]), "frame pick mismatch"
            tag = f"{e['und']} close={e['close']:.0f} h={h}m"
            if fr is None:
                skips.append(tag + ": no frame within tolerance")
                continue
            rg = rungs_of(fr, e["event"])
            two = [r for r in rg if r["yb"] is not None and r["ya"] is not None]
            fit = [r for r in two if lo <= (r["yb"] + r["ya"]) / 2.0 <= hi]
            if len(fit) < MIN_RUNGS:
                skips.append(tag + f": only {len(fit)} fit rungs ({len(two)} two-sided of {len(rg)})")
                continue
            row = perp_row(tape[e["perp"]], tss[e["perp"]], fr["ts"], PERP_TOL)
            row2 = perp_row_scan(tape[e["perp"]], fr["ts"], PERP_TOL)
            assert (row is None) == (row2 is None) and (row is None or row[0] == row2[0]), "perp pick mismatch"
            if row is None or row[4] is None or row[1] is None or row[2] is None:
                skips.append(tag + ": no perp row within 300 s")
                continue
            K = [r["K"] for r in fit]
            p = [(r["yb"] + r["ya"]) / 2.0 for r in fit]
            c, s, frms, ok = fit_scipy(K, p)
            cg, sg = fit_grid(K, p)
            dis = max(abs(c - cg), 0.0) / s
            failed = (not ok) or dis > AGREE or not math.isfinite(c) or s <= 0
            # leave-one-out: drop the fitted rung whose strike is nearest the print (ties: lower strike)
            jn = min(range(len(K)), key=lambda i: (abs(K[i] - e["print"]), K[i]))
            K2, p2 = K[:jn] + K[jn + 1:], p[:jn] + p[jn + 1:]
            loo = None
            if len(K2) >= MIN_RUNGS:
                c2, s2, _, ok2 = fit_scipy(K2, p2)
                cg2, _ = fit_grid(K2, p2)
                loo = {"dropK": K[jn], "c": c2, "s": s2, "ok": ok2, "dis": abs(c2 - cg2) / s2}
            cr, cr2 = cross_half(two), cross_half_check(two)
            assert (math.isnan(cr) and math.isnan(cr2)) or abs(cr - cr2) < 1e-9 * max(1.0, abs(cr)), "cross mismatch"
            sc = scales[e["und"]]
            obs.append({"und": e["und"], "close": e["close"], "h": h, "age": target - fr["ts"], "fts": fr["ts"],
                        "nfit": len(fit), "ntwo": len(two), "nall": len(rg), "c": c, "s": s, "frms": frms,
                        "c_grid": cg, "dis": dis, "failed": failed, "cross": cr, "ref": row[4] * sc,
                        "pmid": (row[1] + row[2]) / 2.0 * sc, "perp_age": fr["ts"] - row[0], "print": e["print"],
                        "loo": loo, "allpos": all(x > 0.5 for x in p), "allneg": all(x < 0.5 for x in p)})
    return obs, skips


def derive_scales(frames, events, tape):
    """Unit scale of each perp: 10**round(log10(median(print/ref_raw))) over every event using the row nearest the close
    (at or before close-30min). Only a unit (power of ten) is chosen from the print."""
    out, detail = {}, {}
    for u in UNDS:
        ratios = []
        for e in events:
            if e["und"] != u:
                continue
            rows = tape[e["perp"]]
            tss = [r[0] for r in rows]
            r = perp_row(rows, tss, e["close"] - 1800.0, 600.0)
            if r and r[4]:
                ratios.append(e["print"] / r[4])
        med = statistics.median(ratios)
        out[u] = 10.0 ** round(math.log10(med))
        detail[u] = (med, out[u], len(ratios))
    return out, detail


# ---------------------------------------------------------------------------------------------- statistics
def stats_np(x):
    a = np.asarray(x, float)
    return float(a.mean()), float(np.sqrt((a ** 2).mean()))


def stats_py(x):
    n = len(x)
    m = sum(x) / n
    return m, math.sqrt(sum(v * v for v in x) / n)


def se_mean(x):
    n = len(x)
    return float(statistics.stdev(x) / math.sqrt(n)) if n > 1 else float("nan")


def se_mean_np(x):
    a = np.asarray(x, float)
    return float(a.std(ddof=1) / math.sqrt(len(a))) if len(a) > 1 else float("nan")


def summarize(rows, kind):
    """rows: list of obs for one underlying (kind='native') or pooled (kind='bp': errors / print * 1e4)."""
    f = (lambda o, v: v) if kind == "native" else (lambda o, v: v / o["print"] * 1e4)
    ec = [f(o, o["print"] - o["c"]) for o in rows]
    er = [f(o, o["print"] - o["ref"]) for o in rows]
    em = [f(o, o["print"] - o["pmid"]) for o in rows]
    ex = [f(o, o["print"] - o["cross"]) for o in rows if not math.isnan(o["cross"])]
    off = [f(o, o["c"] - o["ref"]) for o in rows]
    d = [a * a - b * b for a, b in zip(ec, er)]            # paired: ladder-centre sq error minus ref sq error
    res = {}
    for name, x in (("print-centre", ec), ("print-ref", er), ("print-mid", em), ("print-cross50", ex), ("centre-ref", off)):
        if not x:
            continue
        m1, r1 = stats_np(x)
        m2, r2 = stats_py(x)
        assert abs(m1 - m2) < 1e-9 * max(1, abs(m1)) and abs(r1 - r2) < 1e-9 * max(1, abs(r1)), "stat mismatch " + name
        assert abs(se_mean(x) - se_mean_np(x)) < 1e-9 * max(1.0, abs(se_mean(x))) or len(x) < 2, "se mismatch"
        res[name] = {"n": len(x), "mean": m1, "rms": r1, "se_mean": se_mean(x) if len(x) > 1 else float("nan")}
    res["dsq_mean"] = float(np.mean(d))
    res["dsq_se"] = se_mean(d) if len(d) > 1 else float("nan")
    res["wins_centre"] = sum(1 for a, b in zip(ec, er) if abs(a) < abs(b))
    res["n"] = len(rows)
    return res


def fmt(v, w=9, p=3):
    return f"{v:{w}.{p}f}" if isinstance(v, float) and math.isfinite(v) else f"{'nan':>{w}}"


def report_tables(obs, label):
    print(f"\n=== {label} ===")
    for h in HORIZONS:
        rows = [o for o in obs if o["h"] == h and not o["failed"]]
        print(f"\n--- horizon {h} min before close: n={len(rows)} obs "
              f"(per underlying: " + ", ".join(f"{u}={sum(1 for o in rows if o['und'] == u)}" for u in UNDS) + ") ---")
        print(f"{'und':7}{'n':>3} | {'mean(pr-ctr)':>12}{'rms':>9} | {'mean(pr-ref)':>12}{'rms':>9} | {'mean(pr-pmid)':>13}{'rms':>9}"
              f" | {'mean(ctr-ref)':>13}{'se':>8} | {'cross50 rms':>11} | lower rms (ctr vs ref)")
        for u in UNDS:
            r = [o for o in rows if o["und"] == u]
            if not r:
                print(f"{u:7}{0:>3} | no observations")
                continue
            s = summarize(r, "native")
            a, b = s["print-centre"], s["print-ref"]
            print(f"{u:7}{s['n']:>3} | {fmt(a['mean'], 12)}{fmt(a['rms'])} | {fmt(b['mean'], 12)}{fmt(b['rms'])} | "
                  f"{fmt(s['print-mid']['mean'], 13)}{fmt(s['print-mid']['rms'])} | {fmt(s['centre-ref']['mean'], 13)}"
                  f"{fmt(s['centre-ref']['se_mean'], 8)} | {fmt(s['print-cross50']['rms'] if 'print-cross50' in s else float('nan'), 11)}"
                  f" | {'CENTRE' if a['rms'] < b['rms'] else 'REF'}")
        if rows:
            s = summarize(rows, "bp")
            a, b = s["print-centre"], s["print-ref"]
            print(f"{'POOLED':7}{s['n']:>3} | (bp of print)  mean(pr-ctr)={a['mean']:8.2f} rms={a['rms']:8.2f} se_mean={a['se_mean']:6.2f}"
                  f" | mean(pr-ref)={b['mean']:8.2f} rms={b['rms']:8.2f} se_mean={b['se_mean']:6.2f}")
            print(f"{'':10}mean(pr-pmid)={s['print-mid']['mean']:8.2f} rms={s['print-mid']['rms']:8.2f} | "
                  f"mean(ctr-ref)={s['centre-ref']['mean']:8.2f} rms={s['centre-ref']['rms']:8.2f} se_mean={s['centre-ref']['se_mean']:6.2f}"
                  f" | cross50 rms={s['print-cross50']['rms']:8.2f} (n={s['print-cross50']['n']})")
            print(f"{'':10}lower pooled rms: {'CENTRE' if a['rms'] < b['rms'] else 'REF'}; centre beats ref in "
                  f"{s['wins_centre']}/{s['n']} obs by |error|; paired mean(e_ctr^2 - e_ref^2)={s['dsq_mean']:.1f} bp^2, "
                  f"se={s['dsq_se']:.1f} (t={s['dsq_mean'] / s['dsq_se']:.2f}; neg = centre better)")


def main():
    frames = load_frames()
    events = load_events()
    tape = stitch(DATA, extra=[str(ROOT / "research" / "perp_tape")], tickers={e["perp"] for e in events})
    print(f"frames: {len(frames)} ok frames, {pathlib.Path(frames[0]['file']).name} .. {frames[-1]['file']}")
    ts = [f["ts"] for f in frames]
    gaps = np.diff(ts)
    print(f"frame spacing s: min={gaps.min():.0f} median={np.median(gaps):.0f} max={gaps.max():.0f}")
    print("events per underlying (distinct closes with a settle value): " +
          ", ".join(f"{u}={sum(1 for e in events if e['und'] == u)}" for u in UNDS))
    for e in events:
        print(f"  {e['event']:28} close={e['close']:.0f} print={e['print']}")
    scales, det = derive_scales(frames, events, tape)
    print("\nSCALES (print / raw perp ref at close-30m; unit = nearest power of ten):")
    for u in UNDS:
        print(f"  {u:7} median ratio={det[u][0]:10.3f} -> scale x{det[u][1]:g} (n={det[u][2]})")
    obs, skips = build(frames, events, tape, scales)
    print(f"\nmain run: tol={TOL:.0f}s rungs mid in [{LO},{HI}], >= {MIN_RUNGS} rungs. observations built: {len(obs)}, skipped: {len(skips)}")
    print("SKIPPED (horizon, no frame within 15 min / too few rungs / no perp row):")
    for s in skips:
        print("  " + s)
    print("\nOBSERVATIONS (every number used below):")
    print(f"{'und':7}{'close':>11}{'h':>5}{'age_s':>6}{'nfit':>5}{'ntwo':>5}{'nall':>5}{'centre':>10}{'scale':>9}{'cross50':>10}"
          f"{'ref':>10}{'pmid':>10}{'print':>10}{'fitrms':>8}{'|dgrid|/s':>10} flags")
    for o in obs:
        fl = ("FAILED " if o["failed"] else "") + ("allAbove.5 " if o["allpos"] else "") + ("allBelow.5" if o["allneg"] else "")
        print(f"{o['und']:7}{o['close']:11.0f}{o['h']:5d}{o['age']:6.0f}{o['nfit']:5d}{o['ntwo']:5d}{o['nall']:5d}"
              f"{o['c']:10.3f}{o['s']:9.3f}{fmt(o['cross'], 10)}{o['ref']:10.3f}{o['pmid']:10.3f}{o['print']:10.3f}"
              f"{o['frms']:8.4f}{o['dis']:10.4f} {fl}")
    nf = [o for o in obs if o["failed"]]
    print(f"\nFITS FAILED (not converged or the two fit methods disagree by > {AGREE} s): {len(nf)}; excluded from tables, not patched.")
    report_tables(obs, "MAIN (frame age <= 15 min, rung mids in [0.03, 0.97])")

    # leave-one-out
    print("\n=== LEAVE-ONE-OUT: refit without the fitted rung nearest the print; move = c_loo - c, native units and in units of s ===")
    print(f"{'und':7}{'h':>5}{'dropK':>10}{'print':>10}{'c':>10}{'c_loo':>10}{'move':>9}{'move/s':>8}{'move/|pr-c|':>12}")
    mv = {h: [] for h in HORIZONS}
    for o in obs:
        if o["failed"] or not o["loo"]:
            continue
        L = o["loo"]
        m = L["c"] - o["c"]
        mv[o["h"]].append((m / o["s"], m / o["print"] * 1e4, abs(m) / abs(o["print"] - o["c"]) if o["print"] != o["c"] else float("nan"),
                           L["ok"] and L["dis"] <= AGREE))
        print(f"{o['und']:7}{o['h']:5d}{L['dropK']:10.3f}{o['print']:10.3f}{o['c']:10.3f}{L['c']:10.3f}{m:9.3f}{m / o['s']:8.3f}"
              f"{abs(m) / abs(o['print'] - o['c']) if o['print'] != o['c'] else float('nan'):12.3f}"
              f"{'' if mv[o['h']][-1][3] else '  LOO FIT CHECK FAILED'}")
    for h in HORIZONS:
        if mv[h]:
            a = [x[0] for x in mv[h]]
            b = [x[1] for x in mv[h]]
            print(f"  h={h:3d}m: n={len(a)} mean|move|/s={np.mean(np.abs(a)):.3f} max|move|/s={np.max(np.abs(a)):.3f} "
                  f"mean|move|={np.mean(np.abs(b)):.2f} bp max={np.max(np.abs(b)):.2f} bp | independent: "
                  f"{sum(abs(x) for x in a) / len(a):.3f} {max(abs(x) for x in a):.3f}")

    # sensitivities (same code, other tolerances) - only pooled bp rms
    print("\n=== SENSITIVITY (not the main spec): pooled rms in bp of print; n; (centre | ref | mid) ===")
    for tol, lo, hi, name in ((TOL, LO, HI, "main"), (2100.0, LO, HI, "frame age <= 35 min"), (TOL, 0.05, 0.95, "rungs in [0.05,0.95]")):
        ob2, sk2 = build(frames, events, tape, scales, tol, lo, hi)
        for h in HORIZONS:
            rows = [o for o in ob2 if o["h"] == h and not o["failed"]]
            if not rows:
                print(f"  {name:22} h={h:3d}: n=0")
                continue
            s = summarize(rows, "bp")
            print(f"  {name:22} h={h:3d}: n={s['n']:2d}  centre rms={s['print-centre']['rms']:7.2f}  ref rms={s['print-ref']['rms']:7.2f}"
                  f"  mid rms={s['print-mid']['rms']:7.2f}  mean(ctr-ref)={s['centre-ref']['mean']:7.2f} bp  failed={sum(1 for o in ob2 if o['h'] == h and o['failed'])}")
    print("\nCHECKS PASSED (asserts above would have aborted): frame pick (bisect vs scan), perp-row pick (bisect vs scan), "
          "cross50 (loop vs np.interp), mean/rms/se (numpy vs pure python), centre (scipy LM vs grid zoom, flag > 0.05 s).")
    allfit = [o for o in obs if not o["failed"]]
    if allfit:
        print(f"max |c_scipy - c_grid| / s over all fits: {max(o['dis'] for o in allfit):.5f}")
    # independent recomputation of the headline pooled numbers by a third path: straight from the printed observation list
    for h in HORIZONS:
        rows = [o for o in allfit if o["h"] == h]
        if not rows:
            continue
        ec = [(o["print"] - o["c"]) / o["print"] * 1e4 for o in rows]
        er = [(o["print"] - o["ref"]) / o["print"] * 1e4 for o in rows]
        rc = math.sqrt(sum(v * v for v in ec) / len(ec))
        rr = math.sqrt(sum(v * v for v in er) / len(er))
        s = summarize(rows, "bp")
        assert abs(rc - s["print-centre"]["rms"]) < 1e-9 and abs(rr - s["print-ref"]["rms"]) < 1e-9
        print(f"  recheck h={h:3d}: pooled rms centre={rc:.2f} bp, ref={rr:.2f} bp (matches table)")


if __name__ == "__main__":
    main()
