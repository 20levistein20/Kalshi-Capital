#!/usr/bin/env python3
"""P6 quant audit part 2 (2026-12-27): drift sensitivity curve, selection-free last-hour drift, ladder PIT at the entry
quote, month split, exact hit-count test, and the recorded frames (12-19 on).  Imports part 1 for the cell's own scoring.
Read-only, deterministic.  Run:
  python3 -I research/notes/code/p6_shoulder_drift_audit2.py > research/notes/code/p6_shoulder_drift_audit2.out.txt
"""
import importlib.util
import math
import statistics
import sys
import time
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtr

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("a1", HERE / "p6_shoulder_drift_audit.py")
a = importlib.util.module_from_spec(spec)
sys.modules["a1"] = a
spec.loader.exec_module(a)
cell, panel = a.cell, a.panel
H = 3600.0
DATA = a.DATA
OUT = []


def P(s=""):
    OUT.append(s)


def shift_score(events, side, shifts):
    """re-score the same rungs with print' = print * exp(shift[series]) (shift>0 removes a downward drift)."""
    out = []
    for e in events:
        if e["print"] is None:
            continue
        nets = []
        for r in e["rungs"]:
            yes = 1.0 if e["print"] * math.exp(shifts[e["series"]]) > r["K"] else 0.0
            nets.append((((1.0 - yes) if side == "no" else yes) - r["px"]) * 100 - r["fee"])
        out.append(dict(e, net=statistics.fmean(nets)))
    return out


def poisson_binomial_cdf(ps, k):
    dist = [1.0]
    for p in ps:
        new = [0.0] * (len(dist) + 1)
        for i, q in enumerate(dist):
            new[i] += q * (1 - p)
            new[i + 1] += q * p
        dist = new
    return sum(dist[: k + 1]), dist


def fit_ladder(rows):
    """normal-CDF fit of the rung mids: P(YES at K) = 1 - Phi((K - c)/sigma). rows = [(K, mid_prob)]. Returns (c, sigma) or None."""
    rows = sorted(rows)
    Ks = np.array([r[0] for r in rows])
    ps = np.array([r[1] for r in rows])
    if len(rows) < 4:
        return None
    # initial centre: interpolate where the mid crosses 0.5; sigma from the 16-84 spread
    c0 = float(np.interp(0.5, ps[::-1], Ks[::-1])) if ps[0] > 0.5 > ps[-1] else float(Ks[len(Ks) // 2])
    s0 = max(abs(Ks[-1] - Ks[0]) / 4.0, 1e-6)

    def res(x):
        return (1.0 - ndtr((Ks - x[0]) / abs(x[1]))) - ps

    try:
        sol = least_squares(res, [c0, s0])
    except Exception:
        return None
    return float(sol.x[0]), abs(float(sol.x[1]))


def main():
    results = cell.binary(panel.outcomes(DATA))
    names = list(a.MAIN) + list(a.PLACEBO)
    hist = cell.collect(panel.history_frames(DATA), results, names, {"main": a.WINDOW})["main"]
    mc = [e for e in a.build(hist, a.BAND, "no") if e["series"] in a.MAIN]
    mm = [e for e in a.build(hist, a.BAND, "no", mirror=True) if e["series"] in a.MAIN]
    P("# P6 shoulder-vs-drift audit, part 2: raw output of p6_shoulder_drift_audit2.py\n")

    # ------------------------------------------------ selection-free last-hour drift (all closes, not only cell events)
    P("## (e1) the metal's move in the LAST hour (close-1h -> close) on EVERY gold/silver close, vs every other hour\n")
    sd1 = {}
    mean1 = {}
    for s in a.MAIN:
        tk = a.PERP[s][0]
        mv = []
        for ev, v in a.PRINTS.items():
            if v.get("series") == s and v.get("close"):
                p0, p1 = a.px_at(tk, v["close"] - H, 3 * H), a.px_at(tk, v["close"], 1.5 * H)
                if p0 and p1 and p0 != p1:
                    mv.append(math.log(p1 / p0))
        sd1[s] = statistics.pstdev(mv)
        mean1[s] = statistics.fmean(mv)
        # all consecutive hourly candles up to the end of the candle history used by the ladder cell (2026-12-19 04:00Z)
        ts, cl = a.PX[tk]
        allh = [math.log(cl[i] / cl[i - 1]) for i in range(1, len(ts)) if ts[i] - ts[i - 1] == H and ts[i] <= 1797652800.0 and cl[i] != cl[i - 1]]
        P(f"- {s}: last-hour move over {len(mv)} closes: mean {10000 * mean1[s]:+.2f} bp (se {10000 * sd1[s] / math.sqrt(len(mv)):.2f}), sd {10000 * sd1[s]:.1f} bp, "
          f"mean/sd {mean1[s] / sd1[s]:+.3f}; every consecutive moving hourly candle {len(allh)}: mean {10000 * statistics.fmean(allh):+.2f} bp, "
          f"sd {10000 * statistics.pstdev(allh):.1f} bp (pro-rata drift per moving hour in last-hour sd units {statistics.fmean(allh) / sd1[s]:+.3f})")
    P("")

    # ------------------------------------------------ drift sensitivity curve
    P("## (e2) drift sensitivity: shift every print by +x last-hour sd (x>0 removes a downward drift) and re-score the same rungs\n")
    P("x = 0 is the realised sample. Pro-rata trend share per hour is ~0.05 sd for both metals (e1); the sample's own last-hour mean drift is in e1.\n")
    P("| x (sd of the last hour) | cell NO 10-25: net/day, t, losing days | mirror YES 75-90 | pair (2 contracts) |")
    P("|---|---|---|---|")
    grid = [0, 0.02, 0.035, 0.05, 0.07, 0.10, 0.14, 0.20, 0.30]
    be = None
    prev = None
    for x in [i / 100 for i in range(0, 61)]:
        sh = {s: x * sd1[s] for s in a.MAIN}
        c = shift_score(mc, "no", sh)
        v = a.st_of([m for _, m in a.day_means(c)])
        if be is None and v["mean"] <= 0:
            be = x
        if x in [g for g in grid]:
            m = shift_score(mm, "yes", sh)
            cd, md = dict(a.day_means(c)), dict(a.day_means(m))
            both = sorted(set(cd) & set(md))
            pr = a.st_of([cd[d] + md[d] for d in both])
            P(f"| {x:.3f} | {a.fmt(v)} | {a.fmt(a.st_of(list(md.values())))} | n={pr['n']} {pr['mean']:+.2f}c t {pr['t']:.2f} |")
    for x in (0.035, 0.05, 0.07, 0.14):
        if x not in grid:
            sh = {s: x * sd1[s] for s in a.MAIN}
            c = shift_score(mc, "no", sh)
            m = shift_score(mm, "yes", sh)
            cd, md = dict(a.day_means(c)), dict(a.day_means(m))
            both = sorted(set(cd) & set(md))
            pr = a.st_of([cd[d] + md[d] for d in both])
            P(f"| {x:.3f} | {a.fmt(a.st_of(list(cd.values())))} | {a.fmt(a.st_of(list(md.values())))} | n={pr['n']} {pr['mean']:+.2f}c t {pr['t']:.2f} |")
    P(f"\nfirst x on a 0.01 grid at which the cell's net/day is <= 0: {be}\n")
    # negative direction: what if the drift had been the other way
    P("shift the other way (x<0 ADDS downward drift):\n")
    P("| x | cell NO 10-25 | mirror YES 75-90 |")
    P("|---|---|---|")
    for x in (-0.14, -0.07, -0.035):
        sh = {s: x * sd1[s] for s in a.MAIN}
        P(f"| {x:.3f} | {a.fmt(a.st_of([m for _, m in a.day_means(shift_score(mc, 'no', sh))]))} | "
          f"{a.fmt(a.st_of([m for _, m in a.day_means(shift_score(mm, 'yes', sh))]))} |")
    P("")

    # ------------------------------------------------ exact hit-count test
    P("## (e3) hit count: YES hits among the cell's rungs vs the number the mids imply\n")
    rungs = [(e, r) for e in mc for r in e["rungs"]]
    ps = [r["mid"] / 100 for _, r in rungs]
    k = int(round(sum(r["pay"] for _, r in rungs)))
    cdf, dist = poisson_binomial_cdf(ps, k)
    P(f"- rungs {len(rungs)} (one per event); expected YES hits at the mids {sum(ps):.2f} (sd {math.sqrt(sum(p * (1 - p) for p in ps)):.2f}); observed {k}; "
      f"P(X <= {k}) under independence = {cdf:.4f}")
    # by day (gold and silver the same day are correlated: take the day as one trial with p = max/any)
    byday = {}
    for e, r in rungs:
        byday.setdefault(e["day"], []).append((r["mid"] / 100, r["pay"]))
    pd_ = [1 - math.prod(1 - p for p, _ in v) for v in byday.values()]
    kd = sum(1 for v in byday.values() if any(y == 1.0 for _, y in v))
    cdf_d, _ = poisson_binomial_cdf(pd_, kd)
    P(f"- by close day (a day is a hit if any rung hit; p = 1 - prod(1 - mid)): days {len(byday)}, expected hit days {sum(pd_):.2f}, observed {kd}, P(X <= {kd}) = {cdf_d:.4f}")
    P("")
    for lab, subset in (("KXGOLDD", [x for x in rungs if x[0]['series'] == 'KXGOLDD']), ("KXSILVERD", [x for x in rungs if x[0]['series'] == 'KXSILVERD'])):
        pp = [r["mid"] / 100 for _, r in subset]
        kk = int(round(sum(r["pay"] for _, r in subset)))
        c_, _ = poisson_binomial_cdf(pp, kk)
        P(f"- {lab}: rungs {len(subset)}, expected {sum(pp):.2f}, observed {kk}, P(X <= {kk}) = {c_:.4f}")
    P("")
    P("Hits in detail (the events that LOSE the NO bet):\n")
    P("| event | entry mid | strike | print | print - strike (bp of strike) | entry->close perp move (bp) | 24h move (bp) | net |")
    P("|---|---|---|---|---|---|---|---|")
    for e in mc:
        for r in e["rungs"]:
            if r["pay"] == 1.0:
                gap = 10000 * math.log(e["print"] / r["K"]) if e["print"] else float("nan")
                P(f"| {e['event']} | {r['mid']:.1f}c | {r['K']:g} | {e['print']} | {gap:+.1f} | "
                  f"{'n/a' if e['mcl'] is None else format(10000 * e['mcl'], '+.1f')} | {'n/a' if e['m24'] is None else format(10000 * e['m24'], '+.1f')} | {r['net']:+.1f}c |")
    P("")
    P("Near misses (NO wins by less than 5 bp of the strike):\n")
    nm = [(e["event"], r["K"], e["print"], 10000 * math.log(r["K"] / e["print"])) for e in mc for r in e["rungs"] if r["pay"] == 0.0 and e["print"] and 0 < 10000 * math.log(r["K"] / e["print"]) < 5]
    P(f"{len(nm)} of {len(rungs)} cell rungs: " + "; ".join(f"{x[0]} K {x[1]:g} print {x[2]:g} ({x[3]:.1f} bp)" for x in nm) + "\n")

    # ------------------------------------------------ month split
    P("## (e4) by calendar month of the close (the sample's one down-trend, in pieces)\n")
    P("| month | cell NO 10-25 | mirror YES 75-90 | gold print first -> last close of month | silver print first -> last |")
    P("|---|---|---|---|---|")
    pr = a.PRINTS
    def mrange(series, mon):
        rows = sorted((v["close"], v["v"]) for v in pr.values() if v.get("series") == series and v.get("close") and a.day(v["close"]).startswith(mon))
        return f"{rows[0][1]:g} -> {rows[-1][1]:g} ({100 * math.log(rows[-1][1] / rows[0][1]):+.1f}%)" if len(rows) > 1 else "n/a"
    for mon in ("2026-08", "2026-09", "2026-10", "2026-11", "2026-12"):
        c = [e for e in mc if e["day"].startswith(mon)]
        m = [e for e in mm if e["day"].startswith(mon)]
        P(f"| {mon} | {a.fmt(a.st_of([v for _, v in a.day_means(c)]))} | {a.fmt(a.st_of([v for _, v in a.day_means(m)]))} | {mrange('KXGOLDD', mon)} | {mrange('KXSILVERD', mon)} |")
    P("")

    # ------------------------------------------------ PIT at the entry quote, ALL closes
    P("## (f) ladder PIT at the entry quote on EVERY gold/silver/WTI/copper close (selection-free; width and centre of the ladder vs the print)\n")
    P("Normal-CDF fit of the rung YES mids (mid in 2-98c, spread <= 8c, at least 4 rungs) at the newest hourly quote 0.5-1.5 h before the close; z = (print - fitted centre)/fitted sigma.\n")
    P("| series | closes fitted | mean z | se | sd z | centre vs print (bp) | fitted sigma / realised 1h sd (perp) | share z>+1 | share z<-1 |")
    P("|---|---|---|---|---|---|---|---|---|")
    pit = {}
    for s in names:
        zs, lean, sig_bp = [], [], []
        for (ss, ev), rec in hist.items():
            if ss != s or a.PRINTS.get(ev, {}).get("v") is None:
                continue
            rows = [((r["id"].split("-T")[-1]), (r["yb"] + r["ya"]) / 2) for r in rec["rows"]
                    if 0.02 <= (r["yb"] + r["ya"]) / 2 <= 0.98 and (r["ya"] - r["yb"]) <= 0.08 + 1e-9]
            rows = [(float(k), p) for k, p in rows]
            f = fit_ladder(rows)
            if not f:
                continue
            c, sg = f
            v = float(a.PRINTS[ev]["v"])
            zs.append((v - c) / sg)
            lean.append(10000 * math.log(v / c))
            sig_bp.append(10000 * sg / c)
        if len(zs) > 3:
            pit[s] = zs
            real = (10000 * sd1[s]) if s in sd1 else float("nan")
            P(f"| {s} | {len(zs)} | {statistics.fmean(zs):+.3f} | {statistics.stdev(zs) / math.sqrt(len(zs)):.3f} | {statistics.stdev(zs):.3f} | "
              f"{statistics.fmean(lean):+.1f} (se {statistics.stdev(lean) / math.sqrt(len(lean)):.1f}) | "
              f"{statistics.fmean(sig_bp):.1f} bp vs {real:.1f} bp | {sum(1 for z in zs if z > 1) / len(zs):.3f} | {sum(1 for z in zs if z < -1) / len(zs):.3f} |")
    P("\nIf the ladder were calibrated: mean z 0, sd z 1, 0.159 on each side of +-1. Mean z < 0 = centre above the print (drift/lean); sd z < 1 = ladder too wide.\n")

    # ------------------------------------------------ recorded frames
    P("## (g) recorded frames (12-19 on): gold/silver/copper/WTI daily closes, which qualify for the cell\n")
    rec_events = {}
    for fr in panel.frames(DATA):
        for m in fr.get("markets") or []:
            if m.get("series") in names and (m.get("strike") or {}).get("type") == "greater":
                rec_events[(m["series"], m["event"])] = m["close"]
    P("recorded close events by series (event close day): " + "; ".join(
        f"{s}: " + ",".join(sorted(a.day(c) for (ss, ev), c in rec_events.items() if ss == s)) for s in names))
    P("settled with a print: " + ", ".join(sorted(f"{s}:{a.day(c)}" for (s, ev), c in rec_events.items() if ev in a.PRINTS and a.PRINTS[ev].get('src') != 'history')))
    got = cell.collect(panel.frames(DATA), results, names, {"main": a.WINDOW})["main"]
    cell_r = [e for e in a.build(got, a.BAND, "no") if e["series"] in a.MAIN]
    mir_r = [e for e in a.build(got, a.BAND, "no", mirror=True) if e["series"] in a.MAIN]
    P(f"\ncell rule as in cell.py (newest recorded frame in 0.5-1.5 h): cell events {len(cell_r)}, mirror events {len(mir_r)}")
    for e in cell_r + mir_r:
        P(f"  {e['event']} entry {time.strftime('%m-%d %H:%M', time.gmtime(e['ts']))} h={(e['close'] - e['ts']) / H:.2f} net {e['net']:+.1f}c")
    # variant: the recorded frame nearest to 1.0 h inside 0.5-1.5 (one more look)
    P("\nvariant (one more look): recorded frame nearest to 1.0 h before the close within 0.5-1.5 h:")
    best = {}
    for fr in panel.frames(DATA):
        if not fr.get("ok", True):
            continue
        ts = fr["ts"]
        per = {}
        for m in fr.get("markets") or []:
            if m.get("series") in names and (m.get("strike") or {}).get("type") == "greater" and m.get("close") and m["close"] > ts \
                    and m.get("yb") is not None and m.get("ya") is not None and 0 < m["yb"] < m["ya"] < 1 and m["id"] in results:
                per.setdefault((m["series"], m["event"], m["close"]), []).append(m)
        for (s, ev, close), rows in per.items():
            h = (close - ts) / H
            if 0.5 <= h <= 1.5:
                d = abs(h - 1.0)
                if (s, ev) not in best or d < best[(s, ev)][0]:
                    best[(s, ev)] = (d, ts, close, rows)
    for side, mirror in (("no", False), ("no", True)):
        evs = []
        for (s, ev), (d, ts, close, rows) in sorted(best.items(), key=lambda kv: kv[1][2]):
            picked = {(s, ev): {"ts": ts, "close": close, "rows": [
                {"id": m["id"], "yb": m["yb"], "ya": m["ya"], "pay": results[m["id"]],
                 "mult": (m.get("fee") or [0, 1.0])[1] if len(m.get("fee") or []) > 1 and m["fee"][1] is not None else 1.0,
                 "ybs": m.get("ybs") or 0.0, "yas": m.get("yas") or 0.0} for m in rows]}}
            for e in a.build(picked, a.BAND, side, mirror=mirror):
                evs.append((e, {r["id"]: m for r in e["rungs"] for m in rows if m["id"] == r["id"]}))
        lab = "mirror YES 75-90" if mirror else "cell NO 10-25"
        P(f"- {lab}: " + (", ".join(
            f"{e['event']} (frame {time.strftime('%m-%d %H:%M', time.gmtime(e['ts']))}, h={(e['close'] - e['ts']) / H:.2f}, mid {e['mid']:.1f}c, size shown {', '.join(format(x.get('ybs') or 0, 'g') for x in mm_.values())}, YES hit {e['hit']:.0f}) net {e['net']:+.1f}c"
            for e, mm_ in evs if e['series'] in a.MAIN) or "none"))
    P("")

    # ------------------------------------------------ (h) where does print-minus-entry come from: basis, last-hour drift, ladder-vs-perp
    P("## (h) decomposition of ln(print / ladder centre) at the entry quote: perp-vs-print basis, last-hour perp drift, ladder centre vs perp\n")
    P("For each gold/silver close with a fitted ladder: lean = ln(print/c) = basis + drift + ladder_vs_perp, with basis = ln(print/(perp close at the close x unit)), "
      "drift = ln(perp close at close / perp close at entry), ladder_vs_perp = ln(c / (perp close at entry x unit)). Means in bp.\n")
    P("| series | closes | basis (print vs perp at the close) | last-hour perp drift | ladder centre vs perp at entry | sum = ln(print/c) |")
    P("|---|---|---|---|---|---|")
    for s_ in a.MAIN:
        tk, unit = a.PERP[s_]
        rows_b, rows_d, rows_l, rows_t = [], [], [], []
        for (ss, ev), rec in hist.items():
            if ss != s_ or a.PRINTS.get(ev, {}).get("v") is None:
                continue
            rr = [(float(r["id"].split("-T")[-1]), (r["yb"] + r["ya"]) / 2) for r in rec["rows"]
                  if 0.02 <= (r["yb"] + r["ya"]) / 2 <= 0.98 and (r["ya"] - r["yb"]) <= 0.08 + 1e-9]
            f = fit_ladder(rr)
            p0 = a.px_at(tk, rec["ts"], 3 * H)
            p1 = a.px_at(tk, rec["close"], 1.5 * H)
            if not f or not p0 or not p1:
                continue
            v = float(a.PRINTS[ev]["v"])
            rows_b.append(10000 * math.log(v / (p1 * unit)))
            rows_d.append(10000 * math.log(p1 / p0))
            rows_l.append(10000 * math.log(f[0] / (p0 * unit)))
            rows_t.append(10000 * math.log(v / f[0]))
        if rows_b:
            def ms(x):
                return f"{statistics.fmean(x):+.1f} (se {statistics.stdev(x) / math.sqrt(len(x)):.1f})"
            P(f"| {s_} | {len(rows_b)} | {ms(rows_b)} | {ms(rows_d)} | {ms(rows_l)} | {ms(rows_t)} |")
    P("")
    P("Basis on EVERY close (not only fitted ladders), by month: ln(print / (perp close at the close x unit)) in bp:\n")
    P("| month | KXGOLDD mean (se), n | KXSILVERD mean (se), n |")
    P("|---|---|---|")
    for mon in ("2026-09", "2026-10", "2026-11", "2026-12"):
        cols = []
        for s_ in a.MAIN:
            tk, unit = a.PERP[s_]
            b = []
            for ev, v in a.PRINTS.items():
                if v.get("series") == s_ and v.get("close") and a.day(v["close"]).startswith(mon):
                    p1 = a.px_at(tk, v["close"], 1.5 * H)
                    if p1:
                        b.append(10000 * math.log(float(v["v"]) / (p1 * unit)))
            cols.append(f"{statistics.fmean(b):+.1f} ({statistics.stdev(b) / math.sqrt(len(b)):.1f}), {len(b)}" if len(b) > 2 else "n/a")
        P(f"| {mon} | {cols[0]} | {cols[1]} |")
    P("")
    P("Does the ex-ante 24h move predict the LAST-hour move? mean last-hour perp move (bp) by sign of m24 (every close with both):\n")
    for s_ in a.MAIN:
        tk, unit = a.PERP[s_]
        dn, up = [], []
        for ev, v in a.PRINTS.items():
            if v.get("series") == s_ and v.get("close"):
                m24 = a.m24_at(s_, v["close"] - H)
                p0, p1 = a.px_at(tk, v["close"] - H, 3 * H), a.px_at(tk, v["close"], 1.5 * H)
                if m24 is not None and p0 and p1:
                    (dn if m24 < 0 else up).append(10000 * math.log(p1 / p0))
        P(f"- {s_}: after a falling 24h: n={len(dn)} mean {statistics.fmean(dn):+.2f} bp (se {statistics.stdev(dn) / math.sqrt(len(dn)):.2f}); after a rising 24h: n={len(up)} mean {statistics.fmean(up):+.2f} bp (se {statistics.stdev(up) / math.sqrt(len(up)):.2f})")
    P("")

    # ------------------------------------------------ (i) symmetric vs one-sided mispricing
    P("## (i) is the overpricing symmetric (width / longshot premium) or one-sided (drift / centre lean)?\n")
    P("u = YES mid minus YES hit rate on the cell's upper-wing rungs (NO 10-25c); d = YES hit rate minus YES mid on the mirror's lower-wing rungs (YES 75-90c): "
      "d > 0 means the downside tail is ALSO overpriced. A pure premium gives u = d; a pure down-drift gives u > 0 and d < 0. "
      "S = (u + d)/2 is the symmetric part, A = (u - d)/2 the one-sided part (equal weights, an identity not a model). Day-level means, c per contract.\n")
    P("| pool | u (cell) | d (mirror) | S sym | A one-sided | cell net | mirror net |")
    P("|---|---|---|---|---|---|---|")
    def gap_day(evs, sign):
        ev2 = [dict(e, net=statistics.fmean(sign * (r["mid"] - 100 * r["pay"]) for r in e["rungs"])) for e in evs]
        d_ = a.day_means(ev2)
        return a.st_of([v for _, v in d_])
    pools = [("gold+silver", a.MAIN)] + [(x, (x,)) for x in a.PLACEBO]
    for lab, ser in pools:
        c_ = [e for e in a.build(hist, a.BAND, "no") if e["series"] in ser]
        m_ = [e for e in a.build(hist, a.BAND, "no", mirror=True) if e["series"] in ser]
        u, d_ = gap_day(c_, +1.0), gap_day(m_, -1.0)
        se_u = (u["mean"] / u["t"]) if u["t"] else float("nan")
        se_d = (d_["mean"] / d_["t"]) if d_["t"] else float("nan")
        S, A = (u["mean"] + d_["mean"]) / 2, (u["mean"] - d_["mean"]) / 2
        se = 0.5 * math.sqrt(se_u ** 2 + se_d ** 2)
        P(f"| {lab} | {u['mean']:+.2f}c (se {abs(se_u):.2f}, n={u['n']}) | {d_['mean']:+.2f}c (se {abs(se_d):.2f}, n={d_['n']}) | {S:+.2f}c (se ~{se:.2f}) | {A:+.2f}c (se ~{se:.2f}) | "
          f"{a.st_of([v for _, v in a.day_means(c_)])['mean']:+.2f}c | {a.st_of([v for _, v in a.day_means(m_)])['mean']:+.2f}c |")
    P("\n(se of S and A assume the two day-sets are independent; they share days, so the true se differs.)\n")
    return OUT


if __name__ == "__main__":
    a.PRINTS_CLOSE = {ev: v["close"] for ev, v in a.PRINTS.items() if v.get("close")}
    print("\n".join(main()))
