#!/usr/bin/env python3
"""P4 quant 2026-12-26: is there a persistent, tradable premium or discount of one AAA rung against a leave-one-out
(LOO) normal-CDF fit of its neighbours?   python3 research/notes/p4-rungpremium-2026-12-26.py > ...out.txt

Read-only (data/ through engine.panel). Series: KXAAAGASW, KXAAAGASD, KXDIESELW, KXDIESELD.

SPECIFICATION, FIXED BEFORE ANY OUTCOME WAS LOADED (stage 1 below never touches panel.outcomes; stage 2 does):
  frames        recorded frames (panel.frames: 30-min, bid/ask, displayed sizes) and Kalshi's hourly candle frames
                (panel.history_frames: yb/ya = CLOSING best bid/ask of the hour, sizes 0). Frames with ts above CUTOFF
                (the last recorded frame when this note was written) are ignored so the output reproduces.
  eligible rung two-sided (0 < yb < ya < 1), spread <= 5c, mid = (yb+ya)/2 inside [0.03, 0.97].
  block         a maximal run of rungs adjacent in strike order (as listed in that frame) that are all eligible.
                A frame qualifies for an event when some block has >= 4 rungs.
  target        every INTERIOR rung of a block (not its first or last rung): its LOO fit is interpolation.
  LOO fit       the OTHER rungs only: up to the 2 nearest eligible rungs below and 2 above in the block (so 3 or 4
                neighbours). Weighted least squares of z = Phi^-1(mid) on strike K (the 2-parameter normal CDF
                P(>K) = Phi((mu-K)/sigma) in probit space), weights phi(z)^2 (a mid error of equal size in price
                gives a z error of size 1/phi(z); weight = inverse variance). Needs slope b < 0, else no observation.
                pred = Phi(a + b K); resid = mid - pred.
  decision      per event the NEWEST qualifying frame whose time to close is inside [h, h+1] hours: h = 3 is the
                declared one (frame at least 3 h, at most 4 h, before close); h = 1, 6, 24, 48 are sensitivity (24 and 48
                were added after the stage-1 coverage counts showed weekly ladders hold < 4 two-sided rungs at 3 h;
                no outcome had been read).
                ONE observation per rung there; nested rungs of one event are one bet (event mean); events closing on
                one UTC day are one day (pooled rows are by close day).
  trade         |resid| >= 5c: buy the cheap side of the rung at the taker price (resid >= +5c: rung rich, buy NO at
                1 - yb; resid <= -5c: rung cheap, buy YES at ya). MIRROR cell: the same rungs, the opposite side.
                net per contract = payout - price - taker fee, fee = kalshi_fee(price, 100 lots, series multiplier)/100
                (= 0.07 p (1-p) rounded up to the cent on the lot), held to settlement, no exit fee.
  tried         every printed cell (horizon x side x slice) and every regression is counted by the code and printed.
"""
import math
import pathlib
import statistics
import sys
import time
from statistics import NormalDist

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

DATA = ROOT / "data"
N = NormalDist()
SERIES = ("KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXDIESELW")
LABEL = {"KXAAAGASD": "gas D", "KXAAAGASW": "gas W", "KXDIESELD": "diesel D", "KXDIESELW": "diesel W"}
CUTOFF = 1798275984.0          # last recorded frame at writing: 2026-12-26 09:06:23Z
SPREAD_MAX = 0.05
MID_LO, MID_HI = 0.03, 0.97
NEAR = 2                        # nearest neighbours each side
THRESH = 0.05                   # |resid| to trade
EPS = 1e-12
WINDOWS = {"h3": (3.0, 4.0), "h1": (1.0, 2.0), "h6": (6.0, 7.0), "h24": (24.0, 25.0), "h48": (48.0, 49.0)}
SENS = ("h1", "h6", "h24", "h48")   # h24, h48 added after stage 1 showed weekly ladders have < 4 two-sided rungs at 3 h
MAIN = "h3"
W28 = "K:KXAAAGASW-26DEC28"
PATH_FROM = 1798070400.0       # 2026-12-24 00:00Z
TRIED = {"cells": 0, "regressions": 0, "variants": 0}


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


# ------------------------------------------------------------------------------------------------- stage 1: fits
def wls_probit(pts):
    """pts: [(K, mid)] -> (a, b) of z = a + b K by WLS with weights phi(z)^2, or None (needs b < 0)."""
    xs, zs, ws = [], [], []
    for k, mid in pts:
        z = N.inv_cdf(mid)
        phi = math.exp(-0.5 * z * z) / math.sqrt(2 * math.pi)
        xs.append(k)
        zs.append(z)
        ws.append(phi * phi)
    sw = sum(ws)
    if sw <= 0:
        return None
    mx = sum(w * x for w, x in zip(ws, xs)) / sw
    mz = sum(w * z for w, z in zip(ws, zs)) / sw
    sxx = sum(w * (x - mx) ** 2 for w, x in zip(ws, xs))
    if sxx <= 0:
        return None
    b = sum(w * (x - mx) * (z - mz) for w, x, z in zip(ws, xs, zs)) / sxx
    if not b < 0:
        return None
    return mz - b * mx, b


def rungs_of(markets):
    """{event: [rung dicts sorted by strike]} for the four series, from one frame's markets."""
    ev = {}
    for m in markets:
        if m.get("series") not in SERIES or (m.get("strike") or {}).get("type") != "greater":
            continue
        k = (m.get("strike") or {}).get("floor")
        if k is None or not m.get("close"):
            continue
        yb, ya = m.get("yb"), m.get("ya")
        two = yb is not None and ya is not None and 0.0 < yb < ya < 1.0
        mid = (yb + ya) / 2.0 if two else None
        fe = m.get("fee") or []
        ev.setdefault(m["event"], []).append(
            {"id": m["id"], "event": m["event"], "series": m["series"], "k": float(k), "close": m["close"], "yb": yb,
             "ya": ya, "mid": mid, "ybs": m.get("ybs") or 0.0, "yas": m.get("yas") or 0.0,
             "mult": fe[1] if len(fe) > 1 and fe[1] is not None else 1.0,
             "ok": bool(two and ya - yb <= SPREAD_MAX + 1e-9 and MID_LO <= mid <= MID_HI)})
    for v in ev.values():
        v.sort(key=lambda r: r["k"])
    return ev


def blocks(rungs):
    out, cur = [], []
    for r in rungs:
        if r["ok"]:
            cur.append(r)
        else:
            if cur:
                out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def loo(block, i):
    """LOO prediction of block[i] from its nearest NEAR neighbours each side. Returns dict or None."""
    nb = block[max(0, i - NEAR):i] + block[i + 1:i + 1 + NEAR]
    fit = wls_probit([(r["k"], r["mid"]) for r in nb])
    if fit is None:
        return None
    a, b = fit
    pred = N.cdf(a + b * block[i]["k"])
    return {"pred": pred, "resid": block[i]["mid"] - pred, "sd": -1.0 / b, "mu": -a / b, "nb": len(nb)}


def observations(markets, ts, src):
    """Every interior rung of every >=4 block of every event in one frame."""
    obs = []
    for ev, rungs in sorted(rungs_of(markets).items()):
        for blk in blocks(rungs):
            if len(blk) < 4:
                continue
            for i in range(1, len(blk) - 1):
                fit = loo(blk, i)
                if fit is None:
                    continue
                obs.append(dict(blk[i], ts=ts, src=src, blocklen=len(blk), **fit))
    return obs


def stage1(data):
    """Walk every frame once. Returns (picked, w28path, counters, cover); picked[window][event] = {ts, obs}. No outcomes."""
    picked = {w: {} for w in WINDOWS}
    cover = {w: {} for w in WINDOWS}      # newest frame in the window per event, qualifying or not: coverage only
    path = []
    cnt = {"frames": {"candle": 0, "recorded": 0}, "qual_frames": {"candle": 0, "recorded": 0}, "obs": 0}
    for src, it in (("candle", panel.history_frames(data, end=CUTOFF)), ("recorded", panel.frames(data, end=CUTOFF))):
        for fr in it:
            if not fr.get("ok", True) or fr.get("ts") is None or fr["ts"] > CUTOFF:
                continue
            ts = fr["ts"]
            cnt["frames"][src] += 1
            obs = observations(fr.get("markets") or [], ts, src)
            for ev, rs in rungs_of(fr.get("markets") or []).items():
                h = (rs[0]["close"] - ts) / 3600.0
                for w, (lo, hi) in WINDOWS.items():
                    if lo <= h <= hi:
                        cover[w][ev] = (rs[0]["series"], sum(1 for r in rs if r["mid"] is not None),
                                        max((len(b) for b in blocks(rs)), default=0))
            if obs:
                cnt["qual_frames"][src] += 1
            by_ev = {}
            for o in obs:
                by_ev.setdefault(o["event"], []).append(o)
            for ev, os_ in by_ev.items():
                cnt["obs"] += len(os_)
                h = (os_[0]["close"] - ts) / 3600.0
                for w, (lo, hi) in WINDOWS.items():
                    if lo <= h <= hi:
                        picked[w][ev] = {"ts": ts, "obs": os_, "src": src}   # newest qualifying frame wins
            if src == "recorded" and ts >= PATH_FROM:
                rs = rungs_of(fr.get("markets") or []).get(W28)
                if rs:
                    path.append((ts, rs, [o for o in obs if o["event"] == W28]))
    return picked, path, cnt, cover


# ------------------------------------------------------------------------------------------------- stage 2: scores
def binary(outcomes):
    return {k: float(v[0]) for k, v in (outcomes or {}).items()
            if isinstance(v, (list, tuple)) and v and v[0] in (0.0, 1.0)}


def trade(o, side, pay):
    """Net, gross-vs-mid, half-spread and fee for one contract bought on `side` at the taker price (cents)."""
    if side == "no":
        px, win, sidemid = 1.0 - o["yb"], 1.0 - pay, 1.0 - o["mid"]
    else:
        px, win, sidemid = o["ya"], pay, o["mid"]
    fee = kalshi_fee(px, 100, o["mult"]) / 100.0
    return {"net": (win - px - fee) * 100, "gross": (win - sidemid) * 100, "spr": (px - sidemid) * 100,
            "fee": fee * 100, "size": o["ybs"] if side == "no" else o["yas"]}


def scored(picked, results):
    """{window: [rung records with pay]}: rungs of the decision frames that have a binary result."""
    out, dropped = {}, {}
    for w, evs in picked.items():
        rows, drop = [], 0
        for ev, rec in sorted(evs.items()):
            for o in rec["obs"]:
                pay = results.get(o["id"])
                if pay is None:
                    drop += 1
                    continue
                rows.append(dict(o, pay=pay, day=day_of(o["close"])))
        out[w], dropped[w] = rows, drop
    return out, dropped


def cell_events(rows, mirror=False, only=None, series=None, src=None):
    """Per-event records of the cell. only: 'rich' (resid >= +5c, buy NO) or 'cheap' (resid <= -5c, buy YES)."""
    ev = {}
    for o in rows:
        if series and o["series"] != series:
            continue
        if src and o["src"] != src:
            continue
        if o["resid"] >= THRESH - EPS:
            kind, side = "rich", "no"
        elif o["resid"] <= -THRESH + EPS:
            kind, side = "cheap", "yes"
        else:
            continue
        if only and kind != only:
            continue
        if mirror:
            side = "yes" if side == "no" else "no"
        ev.setdefault(o["event"], []).append((o, trade(o, side, o["pay"])))
    out = []
    for e, lst in sorted(ev.items()):
        o0 = lst[0][0]
        rec = {"event": e, "series": o0["series"], "close": o0["close"], "day": o0["day"], "rungs": len(lst),
               "src": o0["src"], "size": [t["size"] for _, t in lst]}
        for key in ("net", "gross", "spr", "fee"):
            rec[key] = statistics.fmean(t[key] for _, t in lst)
        out.append(rec)
    return sorted(out, key=lambda r: (r["close"], r["series"]))


def by_day(events, key="net"):
    d = {}
    for e in events:
        d.setdefault(e["day"], []).append(e[key])
    return [(k, statistics.fmean(v)) for k, v in sorted(d.items())]


def st(values):
    n = len(values)
    if not n:
        return {"n": 0, "mean": None, "t": None, "lost": 0, "worst": None, "sd": None, "mde": None}
    mean = statistics.fmean(values)
    sd = statistics.stdev(values) if n >= 2 else None
    t = mean / (sd / math.sqrt(n)) if (n >= 3 and sd) else None
    mde = 2.8 * sd / math.sqrt(n) if sd is not None else None
    return {"n": n, "mean": mean, "t": t, "lost": sum(1 for v in values if v < 0), "worst": min(values), "sd": sd,
            "mde": mde}


def halves(vals):
    k = len(vals) // 2
    a, b = vals[:k], vals[k:]
    return (statistics.fmean(a) if a else None, statistics.fmean(b) if b else None)


def f(x, fmt="{:+.2f}"):
    return "n/a" if x is None else fmt.format(x)


def fc(x, fmt="{:+.2f}"):
    """cents with a unit, or n/a."""
    return "n/a" if x is None else fmt.format(x) + "c"


def report(label, events):
    """One printed cell, pooled by close day. Counts toward `tried`."""
    TRIED["cells"] += 1
    days = [v for _, v in by_day(events)]
    s = st(days)
    se = st([e["net"] for e in events])
    h1, h2 = halves(days)
    g = {k: (statistics.fmean(v for _, v in by_day(events, k)) if events else None) for k in ("gross", "spr", "fee")}
    return ["  %-32s events %3d  days %3d  net %s/day  t %s  lost days %d (events %d)  worst day %s  "
            "halves %s / %s  MDE80 %s" % (label, len(events), s["n"], fc(s["mean"]), f(s["t"], "{:.2f}"), s["lost"],
                                          se["lost"], fc(s["worst"], "{:+.1f}"), fc(h1), fc(h2), fc(s["mde"], "{:.2f}")),
            "  %-32s   gross-vs-mid %s, half-spread paid %s, fee %s  (per contract, mean of days)" % (
                "", fc(g["gross"]), fc(g["spr"], "{:.2f}"), fc(g["fee"], "{:.2f}"))]


def report_series(label, events):
    TRIED["cells"] += 1
    nets = [e["net"] for e in events]
    s = st(nets)
    h1, h2 = halves(nets)
    return "    %-17s events %3d  rungs %4d  net %s/event  t %s  lost events %d  worst %s  halves %s / %s  " \
           "MDE80 %s" % (label, len(events), sum(e["rungs"] for e in events), fc(s["mean"]), f(s["t"], "{:.2f}"),
                         s["lost"], fc(s["worst"], "{:+.1f}"), fc(h1), fc(h2), fc(s["mde"], "{:.2f}"))


def regression(rows):
    """y = pay - mid (cents) on x = resid (cents), one observation per rung, intercept, cluster-robust (CR1, by close
    day) standard error. Efficient rung: slope 0. Rung = smooth fit plus noise that reverts to the fit: slope -1."""
    TRIED["regressions"] += 1
    xs = [o["resid"] * 100 for o in rows]
    ys = [(o["pay"] - o["mid"]) * 100 for o in rows]
    n = len(xs)
    if n < 5:
        return None
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return None
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    a = my - b * mx
    g = {}
    for o, x, y in zip(rows, xs, ys):
        g[o["day"]] = g.get(o["day"], 0.0) + (x - mx) * (y - a - b * x)
    G = len(g)
    ne = len({o["event"] for o in rows})
    if G < 10:      # reporting rule added after the first run: a cluster-robust se on < 10 clusters is meaningless
        return {"n": n, "G": G, "b": b, "se": None, "t": None, "events": ne}
    se = math.sqrt(G / (G - 1) * sum(v * v for v in g.values())) / sxx
    return {"n": n, "G": G, "b": b, "se": se, "t": b / se if se else None, "events": ne}


BINS = [("resid <= -5c", lambda r: r <= -0.05 + EPS),
        ("-5c < resid <= -2c", lambda r: -0.05 + EPS < r <= -0.02 + EPS),
        ("-2c < resid < +2c", lambda r: -0.02 + EPS < r < 0.02 - EPS),
        ("+2c <= resid < +5c", lambda r: 0.02 - EPS <= r < 0.05 - EPS),
        ("resid >= +5c", lambda r: r >= 0.05 - EPS)]


def bins(rows):
    out = []
    for name, pred in BINS:
        sel = [o for o in rows if pred(o["resid"])]
        out.append((name, len(sel), len({o["event"] for o in sel}),
                    statistics.fmean(o["resid"] for o in sel) * 100 if sel else None,
                    statistics.fmean(o["pay"] - o["mid"] for o in sel) * 100 if sel else None))
    return out


# ------------------------------------------------------------------------------------------------- W-28 path
def path_report(path):
    """The live W-28 >3.34 rung's LOO gap in every recorded frame since 2026-12-24. Uses quotes only: this event has
    not settled and no outcome is read here."""
    TRIED["variants"] += 1
    print("\n=== 4. W-28 gas >3.34 (%s) LOO gap path, recorded frames since 2026-12-24 00:00Z (no outcome used) ===" % W28)
    print("main   = frozen spec (WLS probit on the 2+2 nearest eligible neighbours; needs a >=4-rung eligible block "
          "that holds the target)")
    print("3rung  = the 12-25 note's interpolation (z of 3.33 and 3.35 averaged; needs 3.33, 3.34, 3.35 two-sided, "
          "mids in (0.01, 0.99))")
    print("askvar = the trader's wording: WLS on the 3.33 and 3.35 mids plus 3.36 as an ask-only rung valued at ask/2 "
          "(a variant, counted in tried)")
    print("columns: UTC frame | 3.33 bid/ask | 3.34 bid/ask (bid lots) | 3.35 bid/ask | 3.36 bid/ask | longest eligible "
          "block | main resid c | 3rung resid c | askvar resid c")
    rows = []
    for ts, rs, obs in path:
        q = {round(r["k"], 4): r for r in rs}

        def two(k):
            r = q.get(k)
            return r if r and r["mid"] is not None else None

        def bq(k):
            r = q.get(k)
            if not r:
                return "  -  "
            return "%s/%s" % ("--" if r["yb"] is None else "%.2f" % r["yb"], "--" if r["ya"] is None else "%.2f" % r["ya"])
        main = next((o["resid"] * 100 for o in obs if abs(o["k"] - 3.34) < 1e-9), None)
        blk = max((len(b) for b in blocks(rs)), default=0)
        r33, r34, r35 = two(3.33), two(3.34), two(3.35)
        three = None
        if r33 and r34 and r35 and all(0.01 < r["mid"] < 0.99 for r in (r33, r34, r35)):
            zi = (N.inv_cdf(r33["mid"]) + N.inv_cdf(r35["mid"])) / 2
            three = (r34["mid"] - N.cdf(zi)) * 100
        avar = None
        r36 = q.get(3.36)
        if r33 and r34 and r35 and r36 and r36["yb"] is None and r36["ya"] is not None and r36["ya"] <= 0.05 \
                and all(0.03 <= r["mid"] <= 0.97 for r in (r33, r35)):
            fit = wls_probit([(3.33, r33["mid"]), (3.35, r35["mid"]), (3.36, r36["ya"] / 2.0)])
            if fit:
                avar = (r34["mid"] - N.cdf(fit[0] + fit[1] * 3.34)) * 100
        rows.append((ts, main, three, avar, r34["mid"] if r34 else None))
        print("%s | %s | %s (%s) | %s | %s | %d | %s | %s | %s" % (
            time.strftime("%m-%d %H:%M", time.gmtime(ts)), bq(3.33), bq(3.34), "-" if not r34 else "%.0f" % r34["ybs"],
            bq(3.35), bq(3.36), blk, f(main, "{:+.1f}"), f(three, "{:+.1f}"), f(avar, "{:+.1f}")))
    print("\nsummary (frames are 30 min apart and strongly autocorrelated: one open event is ONE observation of the "
          "gap, not %d):" % len(rows))
    for name, idx in (("main", 1), ("3rung", 2), ("askvar", 3)):
        v = [r[idx] for r in rows if r[idx] is not None]
        if not v:
            print("  %-7s no frames" % name)
            continue
        day = {}
        for r in rows:
            if r[idx] is not None:
                day.setdefault(day_of(r[0]), []).append(r[idx])
        ac = None
        if len(v) > 3:
            m = statistics.fmean(v)
            den = sum((x - m) ** 2 for x in v)
            ac = sum((v[i] - m) * (v[i + 1] - m) for i in range(len(v) - 1)) / den if den else None
        print("  %-7s frames %3d of %3d  mean %+.1fc  median %+.1fc  min %+.1fc  max %+.1fc  frames >= +5c: %d  "
              "frames <= -5c: %d  lag-1 autocorr %s" % (
                  name, len(v), len(rows), statistics.fmean(v), statistics.median(v), min(v), max(v),
                  sum(1 for x in v if x >= 5), sum(1 for x in v if x <= -5), f(ac, "{:.2f}")))
        print("          by UTC day: " + "; ".join("%s %+.1fc (n %d)" % (d, statistics.fmean(x), len(x))
                                                   for d, x in sorted(day.items())))
        h1, h2 = halves(v)
        print("          first half of frames %s c, second half %s c" % (f(h1, "{:+.1f}"), f(h2, "{:+.1f}")))
    TRIED["regressions"] += 1
    xs, ys = [], []
    for i, r in enumerate(rows):
        if r[2] is None or r[4] is None:
            continue
        for r2 in rows[i + 1:]:
            dt = (r2[0] - r[0]) / 3600.0
            if 2.75 <= dt <= 3.25:
                if r2[4] is not None:
                    xs.append(r[2])
                    ys.append((r2[4] - r[4]) * 100)
                break
            if dt > 3.25:
                break
    if len(xs) > 5:
        mx, my = statistics.fmean(xs), statistics.fmean(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else None
        print("  convergence on this one event (descriptive; frames overlap, no test): change in the 3.34 mid over the "
              "next ~3 h on the 3rung gap: slope %s over %d frame pairs (-1 = the gap closes fully by moving the 3.34 "
              "mid; 0 = it does not)" % (f(b, "{:+.2f}"), len(xs)))
    if rows:
        print("  last frame in the cut: %s  3.34 mid %s  main %s c  3rung %s c  askvar %s c" % (
            time.strftime("%m-%d %H:%M", time.gmtime(rows[-1][0])), f(rows[-1][4], "{:.3f}"),
            f(rows[-1][1], "{:+.1f}"), f(rows[-1][2], "{:+.1f}"), f(rows[-1][3], "{:+.1f}")))


# ------------------------------------------------------------------------------------------------- main
def main():
    print("P4 rung premium vs LOO normal-CDF fit, 2026-12-26. Data cut: frames up to %s Z." % time.strftime(
        "%Y-%m-%d %H:%M:%S", time.gmtime(CUTOFF)))
    print("Spec: eligible rung = two-sided, spread <= %.0fc, mid in [%.2f, %.2f]; block >= 4 adjacent eligible rungs; "
          "targets = interior rungs; fit = WLS probit (weights phi(z)^2) on the %d nearest neighbours each side; trade "
          "threshold |resid| >= %.0fc; decision frame = newest qualifying frame with time to close in [h, h+1] h, "
          "h = 3 declared; 1, 6, 24, 48 sensitivity." % (SPREAD_MAX * 100, MID_LO, MID_HI, NEAR, THRESH * 100))
    print("Candle frames (history) carry the CLOSING best bid/ask of an hour and size 0: the quote existed at the "
          "hour's close, the depth behind it is unknown. Recorded frames carry real bid/ask and displayed sizes.")
    picked, path, cnt, cover = stage1(DATA)
    print("\n=== 1. Stage 1 (quotes only, no outcome read) ===")
    print("frames scanned: candle %d, recorded %d; frames with >=1 qualifying block: candle %d, recorded %d; "
          "interior-rung observations in all frames: %d" % (
              cnt["frames"]["candle"], cnt["frames"]["recorded"], cnt["qual_frames"]["candle"],
              cnt["qual_frames"]["recorded"], cnt["obs"]))
    print("coverage at the newest frame inside each window (events listed; with >=1 two-sided rung; with an eligible "
          "block >= 4):")
    for w, (lo, hi) in WINDOWS.items():
        print("  %-4s %s" % (w, "; ".join("%s %d/%d/%d" % (LABEL[s], sum(1 for v in cover[w].values() if v[0] == s),
                                                          sum(1 for v in cover[w].values() if v[0] == s and v[1] >= 1),
                                                          sum(1 for v in cover[w].values() if v[0] == s and v[2] >= 4))
                                         for s in SERIES)))
    for w, (lo, hi) in WINDOWS.items():
        evs = picked[w]
        per = {s: [e for e, r in evs.items() if r["obs"][0]["series"] == s] for s in SERIES}
        nr = sum(len(r["obs"]) for r in evs.values())
        print("window %s (%g-%g h before close): events with a decision frame %d, rungs %d; by series %s; by source "
              "candle %d, recorded %d" % (w, lo, hi, len(evs), nr, ", ".join("%s %d" % (LABEL[s], len(per[s])) for s in SERIES),
                                          sum(1 for r in evs.values() if r["src"] == "candle"),
                                          sum(1 for r in evs.values() if r["src"] == "recorded")))
    rs = sorted(o["resid"] * 100 for r in picked[MAIN].values() for o in r["obs"])
    if rs:
        def q(p):
            return rs[min(len(rs) - 1, int(p * (len(rs) - 1)))]
        print("resid distribution at the %s decision frames (cents): n %d  p5 %+.1f  p25 %+.1f  median %+.1f  "
              "p75 %+.1f  p95 %+.1f  share |resid| >= 5c: %.1f%%" % (
                  MAIN, len(rs), q(.05), q(.25), q(.5), q(.75), q(.95), 100.0 * sum(1 for x in rs if abs(x) >= 5) / len(rs)))

    # ---- stage 2: outcomes enter here and nowhere before
    results = binary(panel.outcomes(DATA))
    rows_by, dropped = scored(picked, results)
    print("\n=== 2. Stage 2: outcomes joined to the frozen observations ===")
    for w in WINDOWS:
        print("window %s: rungs scored %d, rungs without a binary result (open or void) dropped %d" % (
            w, len(rows_by[w]), dropped[w]))

    print("\n=== 3. Does the sign/size of resid predict the outcome? ===")
    print("Cells: buy the cheap side of a rung with |resid| >= 5c at the ask (YES) or at 1 - bid (NO), taker fee "
          "included, held to settlement. Pooled rows are by close day (events of one UTC close day = one day, nested "
          "rungs = one event). MDE80 = 2.8 x sd / sqrt(n) of the day (or event) nets: the smallest true mean this "
          "sample would detect with 80% power at 5% two-sided.")
    for w in (MAIN,) + SENS:
        tag = "DECLARED" if w == MAIN else "sensitivity (not declared)"
        rows = rows_by[w]
        print("\n--- window %s (%g-%g h before close): %s ---" % (w, WINDOWS[w][0], WINDOWS[w][1], tag))
        for line in report("cheap side (the trade)", cell_events(rows)):
            print(line)
        for line in report("MIRROR (rich side, same rungs)", cell_events(rows, mirror=True)):
            print(line)
        if w in ("h24", "h48"):
            for s_ in SERIES:
                print(report_series(LABEL[s_], cell_events(rows, series=s_)))
        if w == MAIN:
            for lab, kw in (("trade: rich rungs -> buy NO", dict(only="rich")),
                            ("trade: cheap rungs -> buy YES", dict(only="cheap")),
                            ("MIRROR of rich -> buy YES", dict(only="rich", mirror=True)),
                            ("MIRROR of cheap -> buy NO", dict(only="cheap", mirror=True))):
                for line in report(lab, cell_events(rows, **kw)):
                    print(line)
            dv = [v for _, v in by_day(cell_events(rows))]
            sd = statistics.stdev(dv) if len(dv) > 1 else None
            if sd:
                print("  POWER of the declared cell: sd of the daily net %.1fc over %d days; true mean detectable at "
                      "80%% power = %.1fc; close days needed to detect +3c (about one fee) at this sd: %d; +5c: %d." % (
                          sd, len(dv), 2.8 * sd / math.sqrt(len(dv)), math.ceil((2.8 * sd / 3.0) ** 2),
                          math.ceil((2.8 * sd / 5.0) ** 2)))
            print("  by sample (candle closes vs recorded frames; never the same event):")
            for src in ("candle", "recorded"):
                for line in report("trade, %s only" % src, cell_events(rows, src=src)):
                    print(line)
            print("  by series (the trade, by event, then its mirror):")
            for s in SERIES:
                print(report_series(LABEL[s], cell_events(rows, series=s)))
            for s in SERIES:
                print(report_series(LABEL[s] + " MIRROR", cell_events(rows, series=s, mirror=True)))
            sz = sorted(x for e in cell_events(rows) if e["src"] == "recorded" for x in e["size"])
            print("  recorded-frame trades: displayed size at the quote taken, n %d rungs, median %s lots" % (
                len(sz), f(statistics.median(sz) if sz else None, "{:.0f}")))
        r = regression(rows)
        if r:
            print("  regression of (pay - mid) c on resid c, all rungs, one per rung at the decision frame: slope "
                  "%+.3f (se %s, t %s; se only with >= 10 close days) over %d rungs, %d events, %d close days. 0 = rung priced right; -1 = rung "
                  "reverts fully to the neighbours' fit." % (r["b"], f(r["se"], "{:.3f}"), f(r["t"], "{:.2f}"),
                                                             r["n"], r["events"], r["G"]))
        if w == MAIN:
            for s in SERIES:
                r = regression([o for o in rows if o["series"] == s])
                if r:
                    print("    %-9s slope %+.3f (se %s, t %s) rungs %d, events %d, close days %d" % (
                        LABEL[s], r["b"], f(r["se"], "{:.3f}"), f(r["t"], "{:.2f}"), r["n"], r["events"], r["G"]))
            print("  descriptive bins of resid (all rungs at the decision frame; rungs are correlated within an "
                  "event, so no test):")
            for name, n, ne, mr, my in bins(rows):
                print("    %-20s rungs %4d events %3d  mean resid %s c  mean (pay - mid) %s c" % (
                    name, n, ne, f(mr, "{:+.2f}"), f(my, "{:+.2f}")))

    path_report(path)
    print("\n=== 5. Count of what was looked at ===")
    print("%d printed cells (horizon x side x slice, pooled or per series, each with its t) + %d regressions + %d "
          "spec variant (the trader's ask-only W-28 fit, path only). Threshold: one (5c). Windows: five (3 h declared; 1 h, "
          "6 h, 24 h, 48 h sensitivity; 24 h and 48 h were added after stage 1 coverage counts, before any outcome). Fit specifications: one (frozen); nothing was tuned after stage 2." % (
              TRIED["cells"], TRIED["regressions"], TRIED["variants"]))
    print("tried = %d" % (TRIED["cells"] + TRIED["regressions"] + TRIED["variants"]))


if __name__ == "__main__":
    main()
