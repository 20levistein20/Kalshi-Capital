#!/usr/bin/env python3
"""P4 (AAA retail fuel) quant helper: is there a systematic "premium" on the AAA ladder rung nearest the 0.5 crossing?

Read-only: data/ through engine.panel only; prints to stdout. Re-run (same data snapshot) byte-identically:
    python3 research/notes/p4-rung-premium-2026-12-26.py > research/notes/p4-rung-premium-2026-12-26.out.txt
Series: KXAAAGASD/KXAAAGASW (gas), KXDIESELD/KXDIESELW (diesel = placebo).

Point-in-time: a frame's rung record uses only that frame's yb/ya (and, for recorded events, the strike list seen in
frames up to and including that frame; for history events the static strike list of the event). The settlement
print / results are attached AFTER a frame is chosen and are used only to score.
Observation: ONE per (event, horizon window): the newest frame inside the window in which the nearest-0.5 rung is
"eligible" (see eligible()). Windows are hours before the market close: 1-2h, 3-6h, 12-24h (bounds inclusive).
"""
import calendar
import collections
import math
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel                      # noqa: E402
from engine.fees import kalshi_fee            # noqa: E402
from scipy import stats as sps                # noqa: E402

D = ROOT / "data"
SER = ["KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXDIESELW"]
SERSET = set(SER)
WIN = [("1-2h", 1.0, 2.0), ("3-6h", 3.0, 6.0), ("12-24h", 12.0, 24.0)]
WNAMES = [w[0] for w in WIN]
PHI = statistics.NormalDist()
LOT = 100
MIN_DAYS = 20
TRIED = []          # every hypothesis cell whose statistic is printed: (part, label)
PART = ["setup"]


def reg(label):
    TRIED.append((PART[0], label))


# ------------------------------------------------------------------------------------------------ helpers
def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def tstats(vals):
    """n, mean, median, sd, t, two-sided p (t dist), minimum detectable effect (80% power, 5% two-sided)."""
    n = len(vals)
    out = {"n": n, "mean": None, "med": None, "sd": None, "t": None, "p": None, "mde": None}
    if n == 0:
        return out
    out["mean"] = statistics.fmean(vals)
    out["med"] = statistics.median(vals)
    if n >= 3:
        sd = statistics.stdev(vals)
        out["sd"] = sd
        out["mde"] = 2.8 * sd / math.sqrt(n)
        if sd > 0:
            out["t"] = out["mean"] / (sd / math.sqrt(n))
            out["p"] = 2.0 * sps.t.sf(abs(out["t"]), n - 1)
    return out


def fmt(x, f="{:+.2f}"):
    return "   n/a" if x is None else f.format(x)


def lag1(vals):
    n = len(vals)
    if n < 5:
        return None
    m = statistics.fmean(vals)
    den = sum((v - m) ** 2 for v in vals)
    if den <= 0:
        return None
    return sum((vals[i] - m) * (vals[i + 1] - m) for i in range(n - 1)) / den


def row(label, vals, order_days=None, unit_note=""):
    """One printed line + registered test. vals in time order (events) -> n mean med sd t p mde rho t_eff."""
    reg(label)
    s = tstats(vals)
    rho = lag1(vals)
    teff = None
    if s["t"] is not None and rho is not None and rho > 0:
        teff = s["t"] * math.sqrt((1 - rho) / (1 + rho))
    elif s["t"] is not None:
        teff = s["t"]
    pos = sum(1 for v in vals if v > 0)
    neg = sum(1 for v in vals if v < 0)
    k = len(vals) // 2
    h1, h2 = tstats(vals[:k]), tstats(vals[k:])
    return (f"{label:<34}| n={s['n']:>3} mean={fmt(s['mean'])} med={fmt(s['med'])} sd={fmt(s['sd'], '{:.2f}')} "
            f"t={fmt(s['t'])} p={fmt(s['p'], '{:.3f}')} MDE80={fmt(s['mde'], '{:.2f}')} +/-/0={pos}/{neg}/{s['n'] - pos - neg} "
            f"rho1={fmt(rho, '{:+.2f}')} t_ar1={fmt(teff)} | H1 n={h1['n']} mean={fmt(h1['mean'])} t={fmt(h1['t'])}"
            f" | H2 n={h2['n']} mean={fmt(h2['mean'])} t={fmt(h2['t'])}{unit_note}")


def by_day(recs, key):
    days = collections.defaultdict(list)
    for r in recs:
        days[day_of(r["close"])].append(key(r))
    return [statistics.fmean(v) for _, v in sorted(days.items())]


def order(recs):
    return sorted(recs, key=lambda r: (r["close"], r["event"]))


def wls_centre(q):
    """Probit-linear WLS fit z = a + b K over two-sided rungs with mid in [0.03,0.97]; weights phi(z)^2.
    Returns (mu, sigma, nfit) with mu the strike where the fitted z is 0 (the ladder centre), or None."""
    ks, zs, ws = [], [], []
    for k, (yb, ya) in q.items():
        m = (yb + ya) / 2.0
        if 0.03 <= m <= 0.97:
            z = PHI.inv_cdf(m)
            ks.append(k)
            zs.append(z)
            ws.append(math.exp(-z * z) / (2 * math.pi))      # phi(z)^2 = exp(-z^2)/(2 pi)
    if len(ks) < 3:
        return None
    sw = sum(ws)
    kb = sum(w * k for w, k in zip(ws, ks)) / sw
    zb = sum(w * z for w, z in zip(ws, zs)) / sw
    sxx = sum(w * (k - kb) ** 2 for w, k in zip(ws, ks))
    sxz = sum(w * (k - kb) * (z - zb) for w, k, z in zip(ws, ks, zs))
    if sxx <= 0:
        return None
    b = sxz / sxx
    if b >= 0:
        return None
    return kb - zb / b, -1.0 / b, len(ks)


def eligible(ms, strikes):
    """The nearest-0.5 rung of one event at one frame, with both neighbours, or None.
    Nearest rung is taken over ALL two-sided rungs (0 < yb < ya < 1); if it (or a neighbour) fails the conditions the
    frame is not eligible (no fallback to the second-nearest rung). Neighbours are the adjacent strikes of the
    event's strike list."""
    q, info = {}, {}
    for m in ms:
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
            continue
        k = round(m["strike"]["floor"], 4)
        q[k] = (yb, ya)
        info[k] = m
    if len(q) < 3:
        return None
    k0 = min(q, key=lambda k: (abs((q[k][0] + q[k][1]) / 2.0 - 0.5), k))
    i = strikes.index(k0) if k0 in strikes else -1
    if i <= 0 or i >= len(strikes) - 1:
        return None
    klo, khi = strikes[i - 1], strikes[i + 1]
    if klo not in q or khi not in q:
        return None
    mid = {k: (q[k][0] + q[k][1]) / 2.0 for k in (klo, k0, khi)}
    if any(not 0.03 <= v <= 0.97 for v in mid.values()):
        return None
    w = (k0 - klo) / (khi - klo)
    z = {k: PHI.inv_cdf(v) for k, v in mid.items()}
    zhat = z[klo] + w * (z[khi] - z[klo])
    phat = PHI.cdf(zhat)
    lin = mid[klo] + w * (mid[khi] - mid[klo])
    fit = wls_centre(q)
    m0 = info[k0]
    return {"k": k0, "id": m0["id"], "mid": mid[k0], "yb": q[k0][0], "ya": q[k0][1],
            "ybs": m0.get("ybs") or 0.0, "yas": m0.get("yas") or 0.0, "mult": (m0.get("fee") or ["k", 1.0])[1] if len(m0.get("fee") or []) > 1 else 1.0,
            "klo": klo, "khi": khi, "gap_lo": round(k0 - klo, 4), "gap_hi": round(khi - k0, 4),
            "mlo": mid[klo], "mhi": mid[khi], "phat": phat, "linhat": lin,
            "r_pro": (mid[k0] - phat) * 100.0, "r_lin": (mid[k0] - lin) * 100.0, "r_z": z[k0] - zhat,
            "fit": fit, "nq": len(q)}


def scan(frames, static_strikes, skip, source):
    cum = collections.defaultdict(set)
    best, lastf = {}, {}
    nfr, tmin, tmax = 0, None, None
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        ts = fr["ts"]
        nfr += 1
        tmin = ts if tmin is None else min(tmin, ts)
        tmax = ts if tmax is None else max(tmax, ts)
        byev = collections.defaultdict(list)
        for m in fr["markets"]:
            if m.get("series") in SERSET and (m.get("strike") or {}).get("type") == "greater" and m.get("event") not in skip \
                    and m.get("close") and m["strike"].get("floor") is not None:
                byev[m["event"]].append(m)
        for ev, ms in byev.items():
            if static_strikes is None:
                for m in ms:
                    cum[ev].add(round(m["strike"]["floor"], 4))
                strikes = sorted(cum[ev])
            else:
                strikes = static_strikes.get(ev)
                if not strikes:
                    continue
            close = ms[0]["close"]
            h = (close - ts) / 3600.0
            for wn, lo, hi in WIN:
                if lo <= h <= hi:
                    lastf[(ev, wn)] = ts
                    r = eligible(ms, strikes)
                    if r:
                        r.update(event=ev, series=ms[0]["series"], close=close, ts=ts, h=h, win=wn, src=source)
                        best[(ev, wn)] = r
    return best, lastf, nfr, tmin, tmax


# ------------------------------------------------------------------------------------------------ build
def build():
    outc = panel.outcomes(D)
    prints = panel.prints(D)
    hist = panel.history_markets(D)
    hs = collections.defaultdict(set)
    for mid, v in hist.items():
        m = v["m"]
        if m.get("series") in SERSET and (m.get("strike") or {}).get("type") == "greater" and m["strike"].get("floor") is not None:
            hs[m["event"]].add(round(m["strike"]["floor"], 4))
    hs = {e: sorted(s) for e, s in hs.items()}
    rec_best, rec_last, n1, a1, b1 = scan(panel.frames(D), None, set(), "rec")
    rec_events = {k[0] for k in rec_best} | {k[0] for k in rec_last}
    his_best, his_last, n2, a2, b2 = scan(panel.history_frames(D), hs, rec_events, "hist")
    info = {"rec_frames": n1, "rec_first": a1, "rec_last": b1, "hist_frames": n2, "hist_first": a2, "hist_last": b2,
            "hist_events_total": len(hs), "overlap_dropped": len(rec_events & set(hs))}
    allb, allast = {}, {}
    allb.update(rec_best), allb.update(his_best)
    allast.update(rec_last), allast.update(his_last)
    recs, dropped = [], collections.Counter()
    for (ev, wn), r in allb.items():
        pr = prints.get(ev)
        res = outc.get(r["id"])
        if pr is None or pr.get("v") is None or res is None or res[0] not in (0, 0.0, 1, 1.0):
            dropped["no print/result"] += 1
            continue
        r["print"] = pr["v"]
        r["pay"] = float(res[0])
        r["fallback"] = allast[(ev, wn)] != r["ts"]
        recs.append(r)
    # events/windows seen at all in the series, with a print, but with no eligible frame
    seen = {k for k in allast if prints.get(k[0]) and prints[k[0]].get("v") is not None}
    noelig = len(seen - {(r["event"], r["win"]) for r in recs})
    info["no_eligible"] = noelig
    info["seen"] = collections.Counter((k[0].split("-")[0][2:], k[1]) for k in seen)
    info["dropped"] = dict(dropped)
    return sorted(recs, key=lambda r: (r["close"], r["event"], r["win"])), info


def sel(recs, series=None, win=None, src=None):
    return [r for r in recs if (series is None or r["series"] in series) and (win is None or r["win"] == win)
            and (src is None or r["src"] == src)]


SHORT = {"KXAAAGASD": "GASD", "KXAAAGASW": "GASW", "KXDIESELD": "DSLD", "KXDIESELW": "DSLW", "GAS D+W": "GAS", "DIESEL D+W (placebo)": "DSL"}
GAS = ("KXAAAGASD", "KXAAAGASW")
DSL = ("KXDIESELD", "KXDIESELW")
POOLS = [("KXAAAGASD", ("KXAAAGASD",)), ("KXAAAGASW", ("KXAAAGASW",)), ("KXDIESELD", ("KXDIESELD",)),
         ("KXDIESELW", ("KXDIESELW",)), ("GAS D+W", GAS), ("DIESEL D+W (placebo)", DSL)]


def part0():
    print("=" * 110)
    print("PART 0. The quoted observation: W-28 gas rung 3.34 on 2026-12-25 vs neighbours 3.33 / 3.35 (recorded frames, UTC day)")
    t0 = calendar.timegm((2026, 12, 25, 0, 0, 0))
    ll, lin, pro = [], [], []
    n_two = n_all = 0
    for fr in panel.frames(D, start=t0, end=t0 + 86399):
        q = {}
        for m in fr["markets"]:
            if m.get("event") == "K:KXAAAGASW-26DEC28":
                q[round(m["strike"]["floor"], 4)] = (m.get("yb"), m.get("ya"))
        if not all(k in q for k in (3.33, 3.34, 3.35)):
            continue
        n_all += 1
        if any(q[k][0] is None or q[k][1] is None for k in (3.33, 3.34, 3.35)):
            continue
        mid = {k: (q[k][0] + q[k][1]) / 2 for k in q if q[k][0] is not None and q[k][1] is not None}
        n_two += 1
        ll.append((mid[3.34] - math.exp((math.log(mid[3.33]) + math.log(mid[3.35])) / 2)) * 100)
        lin.append((mid[3.34] - (mid[3.33] + mid[3.35]) / 2) * 100)
        zh = (PHI.inv_cdf(mid[3.33]) + PHI.inv_cdf(mid[3.35])) / 2
        pro.append((mid[3.34] - PHI.cdf(zh)) * 100)
    print(f"frames with all three strikes listed: {n_all}; with all three two-sided: {n_two}")
    for name, v in (("log-linear (the desk's definition, geometric mean of neighbour mids)", ll),
                    ("linear price space", lin), ("probit space", pro)):
        pos = sum(1 for x in v if x > 0)
        print(f"  {name:<68} mean {statistics.fmean(v):+6.1f}c  median {statistics.median(v):+6.1f}c  positive {pos}/{len(v)}  "
              f"range {min(v):+.1f} .. {max(v):+.1f}")
    print("The quoted +9.4c / 14 of 16 / -7..+29 is NOT reproduced by any definition on the 12-25 UTC day; the frame subset "
          "behind it is unknown to me.")
    print("Note: log-linear interpolation of probabilities across a steep sigmoid is biased positive by construction "
          "(geometric mean < arithmetic mean of the neighbours, so the rung looks rich).")
    # the residual against where the rung sits relative to 0.5, same frames
    xs, ys = [], []
    for fr in panel.frames(D, start=t0, end=t0 + 86399):
        q = {}
        for m in fr["markets"]:
            if m.get("event") == "K:KXAAAGASW-26DEC28":
                q[round(m["strike"]["floor"], 4)] = (m.get("yb"), m.get("ya"))
        if all(k in q and q[k][0] is not None and q[k][1] is not None for k in (3.33, 3.34, 3.35)):
            mid = {k: (q[k][0] + q[k][1]) / 2 for k in (3.33, 3.34, 3.35)}
            xs.append(mid[3.34] - 0.5)
            ys.append((mid[3.34] - (mid[3.33] + mid[3.35]) / 2) * 100)
    f = sps.linregress(xs, ys)
    print(f"Same {len(xs)} frames, linear residual on (mid3.34 - 0.5): slope {f.slope:+.1f}c per 1.0, intercept {f.intercept:+.2f}c (se {f.intercept_stderr:.2f}), "
          f"corr {f.rvalue:+.2f}; frames with mid3.34 >= 0.5: {sum(1 for v in xs if v >= 0)}/{len(xs)}. (Frames are 30 min apart, strongly autocorrelated; this is one rung of one event.)")


def part1(recs):
    print("=" * 110)
    print("PART 1. Residual of the rung nearest 0.5: mid(rung) - interpolation between its two neighbours' mids, CENTS")
    print("Units = events (one per event per horizon). H1/H2 = first/second half of the events by close date. "
          "t_ar1 = t deflated for lag-1 autocorrelation across consecutive events.")
    for space, key in (("PROBIT space", "r_pro"), ("LINEAR price space", "r_lin")):
        for wn in WNAMES:
            print(f"--- {space}, horizon {wn} before close ---")
            for name, ser in POOLS:
                rr = order(sel(recs, ser, wn))
                print(row(f"{name} [{wn}] {key}", [r[key] for r in rr]))
                if len(ser) > 1:
                    dv = by_day(rr, lambda r: r[key])
                    print(row(f"{name} [{wn}] {key} by close-day", dv))
    # sign by side of 0.5 in linear space (curvature check) and selection check
    print("--- Linear-space residual by side of the crossing (curvature check; concave above 0.5 => positive, convex below => negative) ---")
    for wn in WNAMES:
        for name, ser in (("GAS D+W", GAS), ("DIESEL D+W (placebo)", DSL)):
            rr = order(sel(recs, ser, wn))
            for side, f in (("mid>=0.5", lambda r: r["mid"] >= 0.5), ("mid<0.5", lambda r: r["mid"] < 0.5)):
                x = [r for r in rr if f(r)]
                print(row(f"{name} [{wn}] r_lin {side}", [r["r_lin"] for r in x]))
                print(row(f"{name} [{wn}] r_pro {side}", [r["r_pro"] for r in x]))


def part1b(recs):
    PART[0] = "1b"
    print("=" * 110)
    print("PART 1b. Is the residual just where the rung sits relative to 0.5?  OLS of residual (cents) on (mid - 0.5), per pool; "
          "intercept = the residual of a rung sitting exactly at 0.5 (the 'premium' once the mechanical part is removed).")
    print("Ties in |mid-0.5| are broken toward the lower strike (higher YES price). Units = events.")
    for space, key in (("PROBIT", "r_pro"), ("LINEAR", "r_lin")):
        for wn in WNAMES:
            for name, ser in POOLS:
                rr = order(sel(recs, ser, wn))
                if len(rr) < 8:
                    continue
                reg(f"1b {space} {name} [{wn}]")
                x = [r["mid"] - 0.5 for r in rr]
                y = [r[key] for r in rr]
                f = sps.linregress(x, y)
                k = len(rr) // 2
                f1 = sps.linregress(x[:k], y[:k])
                f2 = sps.linregress(x[k:], y[k:])
                print(f"{space:<6} {name:<22} [{wn:>6}] n={len(rr):>3} intercept={f.intercept:+6.2f}c (se {f.intercept_stderr:.2f}, t {f.intercept / f.intercept_stderr:+.2f}) "
                      f"slope={f.slope:+6.1f}c per 1.0 of (mid-0.5) corr={f.rvalue:+.2f} R2={f.rvalue ** 2:.2f} | H1 icpt={f1.intercept:+.2f} "
                      f"(t {f1.intercept / f1.intercept_stderr if f1.intercept_stderr else float('nan'):+.2f}) H2 icpt={f2.intercept:+.2f} "
                      f"(t {f2.intercept / f2.intercept_stderr if f2.intercept_stderr else float('nan'):+.2f}) | share mid>=0.5: {sum(1 for v in x if v >= 0) / len(x):.2f}")
    PART[0] = "1"


def spacing_class(r):
    if abs(r["gap_lo"] - r["gap_hi"]) < 1e-9:
        return f"gap {r['gap_lo']:.4f}"
    return "mixed gaps"


def end_class(r):
    u = round(r["k"] * 1000)
    if u % 10 == 5:
        return "half-cent (x.xx5)"
    if u % 10 != 0:
        return "sub-cent (0.002 steps)"
    return "whole-cent ends 0/5" if (u // 10) % 5 == 0 else "whole-cent other digit"


def welch(a, b):
    if len(a) < 3 or len(b) < 3:
        return None
    r = sps.ttest_ind(a, b, equal_var=False)
    return r.statistic, r.pvalue


def part2(recs):
    print("=" * 110)
    print("PART 2. Does the residual depend on strike spacing, or on whether the strike ends in 0/5 cents?")
    print("NOTE the ladders contain gaps 0.002, 0.005, 0.01, 0.02 (no 0.05); gap is confounded with series: daily ladders are 0.005, "
          "diesel weekly 0.02, gas weekly 0.01/0.02 (some 0.002/0.005 zones). 'mixed gaps' = lower and upper gap differ.")
    for name, ser in (("GAS D+W", GAS), ("DIESEL D+W (placebo)", DSL)):
        for wn in WNAMES:
            rr = sel(recs, ser, wn)
            print(f"--- {name} [{wn}] by spacing class: n events | probit mean (t) | linear mean (t) ---")
            for cls in sorted({spacing_class(r) for r in rr}):
                x = order([r for r in rr if spacing_class(r) == cls])
                print(row(f"{SHORT[name]} {wn} {cls} pro", [r["r_pro"] for r in x]))
                print(row(f"{SHORT[name]} {wn} {cls} lin", [r["r_lin"] for r in x]))
            print(f"--- {name} [{wn}] by strike-ending class ---")
            for cls in sorted({end_class(r) for r in rr}):
                x = order([r for r in rr if end_class(r) == cls])
                print(row(f"{SHORT[name]} {wn} {cls} pro", [r["r_pro"] for r in x]))
                print(row(f"{SHORT[name]} {wn} {cls} lin", [r["r_lin"] for r in x]))
            for space, key in (("pro", "r_pro"), ("lin", "r_lin")):
                a = [r[key] for r in rr if end_class(r) == "whole-cent ends 0/5"]
                b = [r[key] for r in rr if end_class(r) == "whole-cent other digit"]
                c = [r[key] for r in rr if end_class(r) == "half-cent (x.xx5)"]
                for lab, x, y in (("0/5 vs other whole-cent", a, b), ("whole-cent(all) vs half-cent", a + b, c)):
                    reg(f"welch {SHORT[name]} {wn} {space} {lab}")
                    w = welch(x, y)
                    print(f"Welch {SHORT[name]} {wn} {space} {lab}: nA={len(x)} nB={len(y)} meanA={fmt(statistics.fmean(x) if x else None)} "
                          f"meanB={fmt(statistics.fmean(y) if y else None)} t={fmt(w and w[0])} p={fmt(w and w[1], '{:.3f}')}")
            sp = collections.defaultdict(list)
            for r in rr:
                sp[spacing_class(r)].append(r["r_pro"])
            groups = [v for k, v in sorted(sp.items()) if len(v) >= 3]
            if len(groups) >= 2:
                reg(f"anova spacing {SHORT[name]} {wn} pro")
                f = sps.f_oneway(*groups)
                print(f"One-way ANOVA across spacing classes (n>=3 each), probit: F={f.statistic:.2f} p={f.pvalue:.3f} groups={len(groups)}")


# ------------------------------------------------------------------------------------------------ part 3
def ols(x, y):
    n = len(x)
    if n < 3:
        return None
    xb, yb = statistics.fmean(x), statistics.fmean(y)
    sxx = sum((a - xb) ** 2 for a in x)
    if sxx <= 0:
        return None
    b = sum((a - xb) * (c - yb) for a, c in zip(x, y)) / sxx
    return yb - b * xb, b


def part3(recs):
    print("=" * 110)
    print("PART 3. Does the neighbour residual predict the print better than the ladder centre alone?")
    print("centre = probit-linear WLS fit over all two-sided rungs with mid in [0.03,0.97] at the frame (weights phi(z)^2), the strike where fitted z=0.")
    print("e = print - centre (cents). r_s = sigma_fit * r_z (the rung's probit residual in strike units, cents). "
          "Fit e = a + b r_s on the FIRST half of events by close date; score on the SECOND half.")
    print("Predictors: A = centre alone; B = centre + a (bias only, control); C = centre + a + b r_s. Paired by event: d = |e_A| - |e_other| "
          "(positive = other better). 'halves' = events by close date.")
    for name, ser in POOLS[:4]:
        for wn in WNAMES:
            rr = [r for r in order(sel(recs, (ser[0],), wn)) if r["fit"] is not None]
            n = len(rr)
            k = n // 2
            tr, te = rr[:k], rr[k:]
            e = lambda r: (r["print"] - r["fit"][0]) * 100.0
            rs = lambda r: r["fit"][1] * r["r_z"] * 100.0
            fit = ols([rs(r) for r in tr], [e(r) for r in tr])
            print(f"--- {name} [{wn}]: events with a fit {n} (train {len(tr)} / test {len(te)}); "
                  f"train-fit {'n/a' if fit is None else 'a=%+.2fc b=%+.3f' % fit} ---")
            if fit is None or len(te) < 3:
                continue
            a, b = fit
            eA = [e(r) for r in te]
            eB = [x - a for x in eA]
            eC = [e(r) - a - b * rs(r) for r in te]
            for lab, v in (("A centre alone", eA), ("B centre+bias", eB), ("C centre+bias+resid", eC)):
                print(f"    {lab:<22} test n={len(v)} MAE={statistics.fmean([abs(x) for x in v]):.3f}c RMSE={math.sqrt(statistics.fmean([x * x for x in v])):.3f}c "
                      f"mean err={statistics.fmean(v):+.3f}c")
            for lab, v1, v2 in (("C vs A", eA, eC), ("B vs A", eA, eB), ("C vs B (residual's increment)", eB, eC)):
                dabs = [abs(x) - abs(y) for x, y in zip(v1, v2)]
                dsq = [x * x - y * y for x, y in zip(v1, v2)]
                for nm, dd in (("|e|", dabs), ("e^2", dsq)):
                    reg(f"p3 {name} {wn} {lab} {nm}")
                    s = tstats(dd)
                    print(f"    paired {lab:<30} d({nm}) n={s['n']} mean={fmt(s['mean'], '{:+.4f}')} t={fmt(s['t'])} p={fmt(s['p'], '{:.3f}')} "
                          f"MDE80={fmt(s['mde'], '{:.4f}')}")
    print("--- 3b. Rung level: does the neighbour interpolation (probit) predict the RUNG'S OWN settlement better than its own mid? ---")
    print("d = (pay-mid)^2 - (pay-p_hat)^2 per event (positive = interpolation better; no fitted parameter). Brier units x1e4.")
    for name, ser in POOLS:
        for wn in WNAMES:
            rr = order(sel(recs, ser, wn))
            dv = [((r["pay"] - r["mid"]) ** 2 - (r["pay"] - r["phat"]) ** 2) * 1e4 for r in rr]
            print(row(f"{name} [{wn}] dBrier", dv))
    print("--- 3c. Realised minus mid on the rung, by sign of the probit residual (cents; pay - mid; a premium would show pay-mid < 0 when r_pro>0) ---")
    for name, ser in POOLS[4:]:
        for wn in WNAMES:
            rr = order(sel(recs, ser, wn))
            for lab, f in (("r_pro>0", lambda r: r["r_pro"] > 0), ("r_pro<0", lambda r: r["r_pro"] < 0)):
                x = [r for r in rr if f(r)]
                print(row(f"{name} [{wn}] pay-mid {lab}", [(r["pay"] - r["mid"]) * 100 for r in x]))


# ------------------------------------------------------------------------------------------------ part 4
def fee_c(px, mult, qty=LOT):
    return kalshi_fee(px, qty, mult) / qty * 100.0


def net_sell_yes(r):
    return (r["yb"] - r["pay"]) * 100.0 - fee_c(r["yb"], r["mult"])      # == buy NO at 1-yb


def net_buy_yes(r):
    return (r["pay"] - r["ya"]) * 100.0 - fee_c(r["ya"], r["mult"])


def verdict(vals):
    s = tstats(vals)
    n = s["n"]
    if n < MIN_DAYS:
        return f"not evidence yet: {n} close days, {MIN_DAYS} needed"
    if s["mean"] <= 0:
        return f"no gain: {s['mean']:+.2f}c a contract over {n} close days (t {fmt(s['t'])})"
    lost = sum(1 for v in vals if v < 0)
    if lost == 0:
        return f"unproven: no losing day in {n}"
    if s["t"] is None or s["t"] < 2.0:
        return f"positive but not told apart from luck: {s['mean']:+.2f}c over {n} close days, t {fmt(s['t'])} (bar 2.0)"
    k = n // 2
    h1, h2 = statistics.fmean(vals[:k]), statistics.fmean(vals[k:])
    if h1 <= 0 or h2 <= 0:
        return f"one half only: first half {h1:+.2f}c, second half {h2:+.2f}c; {s['mean']:+.2f}c, t {s['t']:.2f} over {n} close days"
    return f"holds in both halves: {s['mean']:+.2f}c, t {s['t']:.2f}, halves {h1:+.2f}c/{h2:+.2f}c ({n} close days)"


def trade_row(label, rr, fn):
    """rr: events (one rung each); aggregate by close day (events of one close day = one day)."""
    reg(label)
    days = collections.defaultdict(list)
    for r in rr:
        days[day_of(r["close"])].append(fn(r))
    dv = [statistics.fmean(v) for _, v in sorted(days.items())]
    s = tstats(dv)
    k = len(dv) // 2
    h1 = statistics.fmean(dv[:k]) if k else None
    h2 = statistics.fmean(dv[k:]) if dv[k:] else None
    ev = tstats([fn(r) for r in rr])
    return (f"{label:<46}| events={len(rr):>3} days={s['n']:>3} net/day={fmt(s['mean'])}c t={fmt(s['t'])} MDE80={fmt(s['mde'], '{:.2f}')}c "
            f"win-days={sum(1 for v in dv if v > 0)}/{len(dv)} halves={fmt(h1)}/{fmt(h2)} | {verdict(dv)}")


def part4(recs):
    print("=" * 110)
    print("PART 4. Tradeable? Taker fee = ceil-to-cent(0.07*q*p*(1-p)) (engine.fees.kalshi_fee, 100-lot, mult from the market), per contract.")
    rec = [r for r in recs if r["src"] == "rec"]
    print(f"recorded-frame observations (sizes real): {len(rec)} (event x horizon) over events: "
          f"{len({r['event'] for r in rec})}; close days: {len({day_of(r['close']) for r in rec})}")
    for px in (0.5, 0.4, 0.3, 0.2):
        print(f"   fee at p={px}: 100-lot {fee_c(px, 1.0):.3f}c/contract, 1-lot {fee_c(px, 1.0, 1):.1f}c, 10-lot {fee_c(px, 1.0, 10):.2f}c/contract")
    print("'sell YES at the bid' is the SAME trade as 'buy NO at 1-yb' (same cash flows, same fee). The two mirrors scored below are:")
    print("  (i) the opposite leg on the same rung: buy YES at the ask; (ii) signal-conditional: sell YES if r_pro>T (rich), buy YES if r_pro<-T (cheap).")
    print("Displayed sizes (contracts) at the quote taken, recorded frames only:")
    for name, ser in POOLS[:4] + POOLS[4:]:
        for wn in WNAMES:
            x = sel(rec, ser, wn)
            if not x:
                print(f"   {name} [{wn}]: no recorded observation")
                continue
            sb = [r["ybs"] for r in x]
            sa = [r["yas"] for r in x]
            sp = [(r["ya"] - r["yb"]) * 100 for r in x]
            print(f"   {name} [{wn}] n={len(x)}: YES bid size med={statistics.median(sb):.0f} min={min(sb):.0f} max={max(sb):.0f} (zero in {sum(1 for v in sb if v <= 0)}); "
                  f"YES ask size med={statistics.median(sa):.0f} min={min(sa):.0f} max={max(sa):.0f}; spread mean={statistics.fmean(sp):.2f}c; "
                  f"mean fee(sell)={statistics.fmean([fee_c(r['yb'], r['mult']) for r in x]):.2f}c; mean r_pro={statistics.fmean([r['r_pro'] for r in x]):+.2f}c")
    for src, tag in (("rec", "RECORDED frames (real sizes)"), ("hist", "HISTORY candle quotes (LEAD ONLY: closing hourly bid/ask, size unknown, may not have been takeable)")):
        print(f"--- {tag} ---")
        for name, ser in POOLS[4:]:
            for wn in WNAMES:
                x = order(sel(recs, ser, wn, src))
                if not x:
                    continue
                print(trade_row(f"{src} {SHORT[name]} [{wn}] sell YES@bid", x, net_sell_yes))
                print(trade_row(f"{src} {SHORT[name]} [{wn}] MIRROR buy YES@ask", x, net_buy_yes))
                pos = [r for r in x if r["r_pro"] > 0]
                neg = [r for r in x if r["r_pro"] < 0]
                print(trade_row(f"{src} {SHORT[name]} [{wn}] r_pro>0 sell YES@bid", pos, net_sell_yes))
                print(trade_row(f"{src} {SHORT[name]} [{wn}] r_pro<0 MIRROR buy YES@ask", neg, net_buy_yes))
                p3 = [r for r in x if r["r_pro"] > 3.0]
                n3 = [r for r in x if r["r_pro"] < -3.0]
                print(trade_row(f"{src} {SHORT[name]} [{wn}] r_pro>+3c sell YES@bid", p3, net_sell_yes))
                print(trade_row(f"{src} {SHORT[name]} [{wn}] r_pro<-3c MIRROR buy YES@ask", n3, net_buy_yes))
    print("--- gross (before fee, at the quote) vs costs on all observations, mean cents: half-spread, fee ---")
    for src in ("rec", "hist"):
        for name, ser in POOLS[4:]:
            x = sel(recs, ser, None, src)
            if x:
                print(f"   {src} {SHORT[name]}: n={len(x)} half-spread mean={statistics.fmean([(r['ya'] - r['yb']) * 50 for r in x]):.2f}c "
                      f"fee(100-lot) mean={statistics.fmean([fee_c(r['yb'], r['mult']) for r in x]):.2f}c mean|r_pro|={statistics.fmean([abs(r['r_pro']) for r in x]):.2f}c")


def main():
    import json
    h = json.load(open(D / "health.json"))
    print(f"data snapshot: tick {h.get('tick')} at {h.get('iso')} (this output is reproducible only against the same snapshot)")
    recs, info = build()
    print("P4 rung-premium study. Data: engine.panel; recorded frames:", info["rec_frames"],
          "from", time.strftime("%F %T", time.gmtime(info["rec_first"])), "to", time.strftime("%F %T", time.gmtime(info["rec_last"])),
          "UTC; history frames:", info["hist_frames"], "from", time.strftime("%F %T", time.gmtime(info["hist_first"])), "to",
          time.strftime("%F %T", time.gmtime(info["hist_last"])), "UTC")
    print("History-frame differences from recorded ones: (1) yb/ya = CLOSING best bid/ask of the hour (one quote an hour); "
          "(2) sizes = 0 (depth unknown); (3) no perps.")
    print(f"history events with strike lists: {info['hist_events_total']}; overlap with recorded dropped from history: {info['overlap_dropped']}")
    print(f"event-windows with a print but NO eligible frame: {info['no_eligible']}; dropped (no print/result): {info['dropped']}")
    c = collections.Counter((r["series"], r["win"], r["src"]) for r in recs)
    ev = collections.defaultdict(set)
    for r in recs:
        ev[(r["series"], r["win"])].add(r["event"])
    print("observations (events) per series x window, and share whose frame was NOT the last frame inside the window (fallback to an earlier eligible frame):")
    for s in SER:
        for wn in WNAMES:
            x = sel(recs, (s,), wn)
            print(f"   {s} [{wn}]: events with a print and >=1 frame in window={info['seen'][(s, wn)]}, eligible events={len(x)} (recorded {sum(1 for r in x if r['src'] == 'rec')}, history {sum(1 for r in x if r['src'] == 'hist')}) "
                  f"fallback={sum(1 for r in x if r['fallback'])} mean|mid-0.5|={statistics.fmean([abs(r['mid'] - 0.5) for r in x]) if x else float('nan'):.3f}")
    PART[0] = "0"
    part0()
    PART[0] = "1"
    part1(recs)
    part1b(recs)
    PART[0] = "2"
    part2(recs)
    PART[0] = "3"
    part3(recs)
    PART[0] = "4"
    part4(recs)
    print("=" * 110)
    n = len(TRIED)
    byp = collections.Counter(p for p, _ in TRIED)
    print(f"N TRIED = {n} printed hypothesis cells (a cell = one series/pool x horizon x space x class/side/test line; by part: "
          f"{dict(sorted(byp.items()))}). The 'by close-day' pooled lines and the side-of-0.5 lines are counted as cells.")
    print(f"Bonferroni two-sided 5% over N: p < {0.05 / n:.5f}; expected |t|>2 cells by luck alone ~ {0.05 * n:.1f}")


if __name__ == "__main__":
    main()
