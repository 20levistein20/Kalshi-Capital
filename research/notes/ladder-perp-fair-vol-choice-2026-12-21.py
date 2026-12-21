#!/usr/bin/env python3
"""Perp-implied fair vs the ladder's own mid on KXGOLDD / KXWTI / KXBRENTD / KXSILVERD, by vol input.

Read-only research script. Reads data/snaps, data/meta/perp_bars.json, data/cache/perp_candles.json and
prints markdown tables to stdout. Writes nothing. Run:  python3 -I research/notes/ladder-perp-fair-vol-choice-2026-12-21.py

No look-ahead: fair(t) uses only the perp reference level in the snapshot taken at t, perp bars with ts <= t,
hourly candles with end-timestamp <= t (a candle's ts is the END of its hour: verified, the 00:00 candle holds
the 23:00-24:00 move), and the ladder's own mids at t (choice d only).  Later mids are used ONLY as targets
in section 3, never as inputs.

Part 1 (sections 1-3) - the recorded ladder window (49 snapshots, 2026-12-19 23:36Z .. 2026-12-21 00:01Z).
   No event in the four series settled inside it, so there is no settlement Brier; section 3 uses later mids.
Part 2 (sections 4-5) - ladder-free calibration of the same vol choices against synthetic rungs settled on
   the perp's own hourly candle close at the ladder's close time, over ~4 weeks of candles.
"""
import gzip
import glob
import json
import math
import os
import random
import sys
from statistics import NormalDist

ND = NormalDist()
sys.dont_write_bytecode = True
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
YEAR_S = 365.0 * 86400.0
SERIES = {  # ladder series -> (perp ticker, vol prior, prior source)
    "KXGOLDD": ("KXGOLDPERP", 0.16, "bot prior"),
    "KXWTI": ("KXWTIFUTURE", 0.34, "bot prior"),
    "KXBRENTD": ("KXBRENTFUTURE", 0.30, "bot code default (no prior set)"),
    "KXSILVERD": ("KXSILVERPERP", 0.30, "bot code default (no prior set)"),
}
CHOICES = ["a", "b", "c", "d", "prior"]
LABEL = {"a": "(a) bot rule", "b": "(b) 7d hourly", "c": "(c) 30d hourly", "d": "(d) ladder-implied [market restated]",
         "prior": "prior only (reference)"}


def ncdf(x):
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def p_above(S, K, T, vol):
    """driftless lognormal N(d2), same as engine.sdk.prob_above"""
    if S <= 0 or K <= 0:
        return None
    if T <= 0 or vol <= 0:
        return 1.0 if S > K else 0.0
    sd = vol * math.sqrt(T)
    return ncdf((math.log(S / K) - 0.5 * sd * sd) / sd)


def clip(p):
    return min(0.995, max(0.005, p))


def rv_irregular(series, max_gap=None):
    """annualised vol from [(ts, px)], time-scaled log returns; gaps > max_gap seconds skipped; None if < 3 returns"""
    acc = span = 0.0
    n = 0
    for (t0, a), (t1, b) in zip(series, series[1:]):
        if a and b and a > 0 and b > 0 and t1 > t0 and (max_gap is None or t1 - t0 <= max_gap):
            acc += math.log(b / a) ** 2
            span += t1 - t0
            n += 1
    if n < 3 or span <= 0:
        return None
    return math.sqrt(acc / span * YEAR_S)


def blend(prior, v):
    """the bot's rule: 0.5*prior + 0.5*realised, clamped to [0.5, 2]x prior"""
    vol = prior if v is None else 0.5 * prior + 0.5 * v
    return max(0.5 * prior, min(2.0 * prior, vol))


def implied_two_rungs(r1, r2, T):
    """vol and forward implied by two rungs' mids alone: z_i = Phi^-1(p_i) = (ln(S'/K_i) - s^2/2)/s with s = sigma*sqrt(T).
    z1 - z2 = ln(K2/K1)/s gives s, then S'. Returns (sigma, S') or None. Independent of the perp level."""
    (k1, p1), (k2, p2) = sorted([r1, r2])
    if k1 == k2 or T <= 0 or not (0 < p1 < 1 and 0 < p2 < 1):
        return None
    z1, z2 = ND.inv_cdf(p1), ND.inv_cdf(p2)
    if z1 - z2 <= 1e-9:
        return None
    sdev = math.log(k2 / k1) / (z1 - z2)
    sig = sdev / math.sqrt(T)
    if not (0.02 <= sig <= 3.0):
        return None
    return sig, math.exp(z1 * sdev + 0.5 * sdev * sdev + math.log(k1))


def mean(x):
    x = list(x)
    return sum(x) / len(x) if x else float("nan")


def median(x):
    x = sorted(x)
    n = len(x)
    if not n:
        return float("nan")
    return x[n // 2] if n % 2 else 0.5 * (x[n // 2 - 1] + x[n // 2])


def hbucket(h):
    return "<24h" if h < 24 else "24-36h" if h < 36 else "36-48h" if h < 48 else ">=48h"


BUCKETS = ["<24h", "24-36h", "36-48h", ">=48h"]


def load():
    bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
    cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
    snaps = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
        d = json.load(gzip.open(f))
        if d.get("ok"):
            snaps.append(d)
    snaps.sort(key=lambda d: d["ts"])
    return snaps, bars, cand


def candle_vol(rows, t, days):
    """hourly candle closes with end-ts in (t-days, t]; returns across gaps > 1.1h skipped"""
    ser = [(r[0], r[4]) for r in rows if t - days * 86400 < r[0] <= t and r[4]]
    return rv_irregular(ser, max_gap=1.1 * 3600), len(ser)


def bar_vol(bars_rows, t, cs, n=96):
    ser = [(r[0], r[2] / cs) for r in bars_rows if r[0] <= t and r[2]][-n:]
    return rv_irregular(ser), len(ser)


# ----------------------------------------------------------------------------------------------------------
def build_window(snaps, bars, cand):
    recs = []
    skipped = {"no_two_sided": 0, "non_greater_strike": 0}
    t_first = snaps[0]["ts"]
    by_mid = {}   # market id -> [(t, mid)]
    for d in snaps:
        t = d["ts"]
        for ser, (perp, prior, _) in SERIES.items():
            q = d["perps"].get("P:" + perp)
            if not q or not q.get("ref"):
                continue
            cs = q.get("cs") or 1.0
            S = q["ref"] / cs
            vols = {"prior": prior}
            va, na = bar_vol(bars.get(perp, []), t, cs)
            vols["a"] = blend(prior, va)
            vols["b"], _ = candle_vol(cand.get(perp, []), t, 7)
            vols["c"], _ = candle_vol(cand.get(perp, []), t, 30)
            ms = [m for m in d["markets"] if m["series"] == ser]
            rows = []
            for m in ms:
                if m.get("yb") is None or m.get("ya") is None or not m.get("yb") and not m.get("ya"):
                    skipped["no_two_sided"] += 1
                    continue
                s = m.get("strike") or {}
                if s.get("type") not in ("greater", "greater_or_equal") or s.get("floor") is None:
                    skipped["non_greater_strike"] += 1
                    continue
                mid = 0.5 * (m["yb"] + m["ya"])
                rows.append((m, mid, float(s["floor"])))
                by_mid.setdefault(m["id"], []).append((t, mid))
            # (d): per event, the two rungs whose mids are nearest 0.5 (strictly inside 3%..97%)
            anchors = {}
            vimp = {}
            fwd = {}
            for ev in {r[0]["event"] for r in rows}:
                evr = [r for r in rows if r[0]["event"] == ev and 0.03 < r[1] < 0.97]
                evr.sort(key=lambda r: abs(r[1] - 0.5))
                top = evr[:2]
                if len(top) < 2:
                    continue
                T = max(top[0][0]["close"] - t, 0) / YEAR_S
                res = implied_two_rungs((top[0][2], top[0][1]), (top[1][2], top[1][1]), T)
                if res is None:
                    continue
                vimp[ev] = res[0]
                fwd[ev] = res[1]
                anchors[ev] = {top[0][0]["id"], top[1][0]["id"]}
            for m, mid, K in rows:
                ev = m["event"]
                T = max(m["close"] - t, 0.0) / YEAR_S
                h = (m["close"] - t) / 3600.0
                v = dict(vols)
                v["d"] = vimp.get(ev)
                fair = {}
                for k in CHOICES:
                    if v.get(k) and v[k] > 0:
                        p = p_above(S, K, T, v[k])
                        fair[k] = None if p is None else clip(p)
                    else:
                        fair[k] = None
                recs.append(dict(series=ser, event=ev, id=m["id"], t=t, h=h, mid=mid, spread=m["ya"] - m["yb"],
                                 open=bool(q.get("open")), S=S, K=K, T=T, fair=fair, vol=v,
                                 anchor=m["id"] in anchors.get(ev, ()), nb=na, fwd=fwd.get(ev)))
    for r in recs:
        tl = by_mid[r["id"]]
        r["later"] = {}
        for lab, dt in (("2h", 7200), ("6h", 21600)):
            tgt = [mm for (tt, mm) in tl if abs(tt - (r["t"] + dt)) <= 900]
            r["later"][lab] = tgt[0] if tgt else None
        last_t, last_m = tl[-1]
        r["later"]["last"] = last_m if last_t - r["t"] >= 3600 else None
        r["last_t"] = last_t
    return recs, skipped


def fmt_c(x):
    return "n/a" if x != x else f"{100 * x:+.2f}"


def table(rows, header):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def sec_window(recs, skipped, snaps):
    mz = [r for r in recs if 0.1 <= r["mid"] <= 0.9]
    print("## 1. Window inventory (what exists)\n")
    print(f"snapshots: {len(snaps)} ({snaps[0]['ts']:.0f} .. {snaps[-1]['ts']:.0f}); rung-steps in the four series: {len(recs)}; "
          f"with 0.1 <= mid <= 0.9: {len(mz)}; skipped rows {skipped}\n")
    ev_rows = []
    for ev in sorted({r["event"] for r in recs}):
        er = [r for r in recs if r["event"] == ev]
        em = [r for r in mz if r["event"] == ev]
        ev_rows.append((ev, er[0]["series"], len({r["id"] for r in er}), len({r["t"] for r in er}), len(em),
                        f"{min(r['h'] for r in er):.1f}-{max(r['h'] for r in er):.1f}", "no (closes in the future)"))
    print(table(ev_rows, ["event", "series", "rungs seen", "steps", "mid-zone rung-steps", "hours to close", "settled in window?"]))
    print()
    print("vol inputs (median over steps) and what (d) says the ladder prices:\n")
    vr = []
    for ser in SERIES:
        sr = [r for r in recs if r["series"] == ser]
        row = [ser]
        for k in ("prior", "a", "b", "c", "d"):
            vs = [r["vol"].get(k) for r in sr if r["vol"].get(k)]
            row.append(f"{100 * median(vs):.1f}% (n={len(vs)})" if vs else "n/a")
        vr.append(row)
    print(table(vr, ["series", "prior", "(a) bot rule", "(b) 7d", "(c) 30d", "(d) implied"]))
    print()
    fl = []
    for ser, (_, prior, src) in SERIES.items():
        steps = {r["t"]: r["vol"]["a"] for r in recs if r["series"] == ser}
        at = sum(1 for v in steps.values() if abs(v - 0.5 * prior) < 1e-9)
        fl.append([ser, f"{prior:.2f} ({src})", len(steps), at, f"{100 * min(steps.values()):.1f}% .. {100 * max(steps.values()):.1f}%"])
    print("how often the bot rule (a) sits on its 0.5x-prior floor (steps, not rung-steps):\n")
    print(table(fl, ["series", "prior", "steps", "steps at the floor", "range of (a)"]))
    print()
    print("the forward the ladder itself implies (two nearest-the-money mids, no perp input) vs the perp level S, in basis points of S, median [min, max] over steps:\n")
    fr = []
    for ser in SERIES:
        for lab, flt in (("perp open", True), ("perp closed", False)):
            xs = [1e4 * (r["fwd"] / r["S"] - 1) for r in recs if r["series"] == ser and r["open"] == flt and r["fwd"]]
            xs = sorted(set(xs)) if False else xs
            fr.append([ser, lab, len(xs), f"{median(xs):+.0f} [{min(xs):+.0f}, {max(xs):+.0f}]" if xs else "n/a"])
    print(table(fr, ["series", "state", "rung-steps", "ladder forward / S - 1, bp"]))
    print()
    op = {}
    for ser in SERIES:
        sr = [r for r in recs if r["series"] == ser]
        op[ser] = (sum(1 for r in sr if r["open"]), len(sr))
    print("perp open flag at the step (rung-steps with the perp open / total): " + ", ".join(f"{s} {a}/{b}" for s, (a, b) in op.items()) + "\n")


def gap_stats(rs, k):
    g = [r["fair"][k] - r["mid"] for r in rs if r["fair"].get(k) is not None]
    if not g:
        return None
    return len(g), mean(g), math.sqrt(mean(x * x for x in g)), mean(abs(x) for x in g)


def sec_gap(recs):
    mz = [r for r in recs if 0.1 <= r["mid"] <= 0.9]
    print("## 2. fair - mid on rungs with 0.1 <= mid <= 0.9 (cents; no settlement involved)\n")

    def block(title, groups):
        print(f"**{title}**\n")
        rows = []
        for name, rs in groups:
            for k in CHOICES:
                st = gap_stats(rs, k)
                if st is None:
                    continue
                n, m, rm, ma = st
                rows.append((name, LABEL[k], n, f"{100 * m:+.2f}", f"{100 * rm:.2f}", f"{100 * ma:.2f}"))
        print(table(rows, ["group", "vol choice", "n rung-steps", "mean(fair-mid) c", "RMS c", "MAE c"]))
        print()

    block("all four series", [("all", mz)])
    block("by series", [(s, [r for r in mz if r["series"] == s]) for s in SERIES])
    block("by hours-to-close bucket (all series)", [(b, [r for r in mz if hbucket(r["h"]) == b]) for b in BUCKETS])
    block("perp open vs closed at the step (the bot returns no fair when closed)",
          [("perp open", [r for r in mz if r["open"]]), ("perp closed (stale ref)", [r for r in mz if not r["open"]])])
    print("**d excluding the two anchor rungs it was fitted to (all series)**\n")
    ex = [r for r in mz if not r["anchor"]]
    st = gap_stats(ex, "d")
    print(f"n={st[0]}, mean {100 * st[1]:+.2f}c, RMS {100 * st[2]:.2f}c, MAE {100 * st[3]:.2f}c\n")
    print("**constant-vol sweep: RMS(fair - mid) in cents, by series (the vol at which fair ~ mid is the ladder's implied vol)**\n")
    grid = [0.04, 0.06, 0.08, 0.10, 0.12, 0.14, 0.16, 0.20, 0.25, 0.30, 0.40, 0.50, 0.60]
    rows = []
    for s in SERIES:
        rs = [r for r in mz if r["series"] == s]
        row = [s, len(rs)]
        for g in grid:
            gaps = [clip(p_above(r["S"], r["K"], r["T"], g)) - r["mid"] for r in rs]
            row.append(f"{100 * math.sqrt(mean(x * x for x in gaps)):.1f}")
        rows.append(row)
    print(table(rows, ["series", "n"] + [f"{int(g * 100)}%" for g in grid]))
    print()
    rows = []
    for s in SERIES:
        rs = [r for r in mz if r["series"] == s]
        row = [s]
        for g in grid:
            gaps = [clip(p_above(r["S"], r["K"], r["T"], g)) - r["mid"] for r in rs]
            row.append(f"{100 * mean(gaps):+.1f}")
        rows.append(row)
    print("mean(fair - mid) in cents at the same constant vols:\n")
    print(table(rows, ["series"] + [f"{int(g * 100)}%" for g in grid]))
    print()


def sec_converge(recs):
    mz = [r for r in recs if 0.1 <= r["mid"] <= 0.9]
    print("## 3. Does the mid move toward fair? (a later mid as a stand-in for the unobserved settlement)\n")
    print("For each choice: dMSE = MSE(fair_t vs mid_t+k) - MSE(mid_t vs mid_t+k), x1e4; negative = fair is closer to the "
          "later mid than the mid itself. beta = OLS slope of (mid_t+k - mid_t) on (fair_t - mid_t): 1 = the mid converges "
          "onto fair, 0 = fair carries no information, <0 = the mid moves away. Under an efficient mid dMSE >= 0 by construction; "
          "this is a lead-lag diagnostic, NOT a Brier against settlement. Rung-steps overlap heavily (correlated), so n is not "
          "the effective sample.\n")
    rows = []
    for hz in ("2h", "6h", "last"):
        for k in CHOICES:
            xs, ys, dm = [], [], []
            for r in mz:
                m2 = r["later"][hz]
                f = r["fair"].get(k)
                if m2 is None or f is None:
                    continue
                xs.append(f - r["mid"])
                ys.append(m2 - r["mid"])
                dm.append(((f - m2) ** 2 - (r["mid"] - m2) ** 2))
            if len(xs) < 10:
                continue
            sxx = sum(x * x for x in xs)
            beta = sum(x * y for x, y in zip(xs, ys)) / sxx if sxx > 0 else float("nan")
            nmoved = sum(1 for y in ys if abs(y) >= 0.005)
            rows.append((hz, LABEL[k], len(xs), nmoved, f"{1e4 * mean(dm):+.1f}", f"{beta:+.2f}", f"{100 * mean(xs):+.2f}", f"{100 * mean(ys):+.2f}"))
    print(table(rows, ["target", "vol choice", "n", "n where mid moved >=0.5c", "dMSE x1e4", "beta", "mean(f-mid) c", "mean(mid_t+k - mid_t) c"]))
    print()
    print("by series, target = last observed mid of the same rung (>= 1h later), choice (b) and (a):\n")
    rows = []
    for s in SERIES:
        for k in ("a", "b", "c"):
            xs, ys, dm = [], [], []
            for r in mz:
                if r["series"] != s:
                    continue
                m2, f = r["later"]["last"], r["fair"].get(k)
                if m2 is None or f is None:
                    continue
                xs.append(f - r["mid"]); ys.append(m2 - r["mid"]); dm.append((f - m2) ** 2 - (r["mid"] - m2) ** 2)
            if len(xs) < 10:
                continue
            sxx = sum(x * x for x in xs)
            rows.append((s, LABEL[k], len(xs), f"{1e4 * mean(dm):+.1f}", f"{sum(x * y for x, y in zip(xs, ys)) / sxx:+.2f}" if sxx else "n/a",
                         f"{100 * mean(xs):+.2f}", f"{100 * mean(ys):+.2f}"))
    print(table(rows, ["series", "vol choice", "n", "dMSE x1e4", "beta", "mean(f-mid) c", "mean(mid_last - mid) c"]))
    print()


# ----------------------------------------------------------------------------------------------------------
def history(cand, dconst):
    """synthetic rungs on perp hourly candles; settle = candle close at the ladder's close hour"""
    import datetime as dt
    close_hour = {"KXGOLDD": 22, "KXSILVERD": 22, "KXBRENTD": 22, "KXWTI": 20}  # WTI: ICE settle is ~19:30Z (2:30pm ET) though the market closes 23:30Z; the 20:00 candle is the nearest; the perp has no 23:00 candle
    leads = [3, 6, 12, 24, 36, 46]
    zs = [-1.28, -0.96, -0.64, -0.32, 0.0, 0.32, 0.64, 0.96, 1.28]
    sweep = [0.04, 0.06, 0.08, 0.10, 0.12, 0.14, 0.16, 0.20, 0.25, 0.30, 0.40, 0.50]
    obs = []
    for ser, (perp, prior, _) in SERIES.items():
        rows = cand.get(perp, [])
        px = {int(r[0]): r[4] for r in rows if r[4]}
        ts_sorted = sorted(px)
        if not ts_sorted:
            continue
        t0 = ts_sorted[0]
        for tc in ts_sorted:
            d = dt.datetime.fromtimestamp(tc, dt.UTC)
            if d.hour != close_hour[ser] or d.weekday() > 4:
                continue
            if tc - t0 < 7 * 86400:       # need a week of history for (b)
                continue
            y_px = px[tc]
            for h in leads:
                t = tc - h * 3600
                prev = [x for x in ts_sorted if x <= t]
                if not prev:
                    continue
                tl = prev[-1]
                age = (t - tl) / 3600.0
                if age > 72:
                    continue
                S = px[tl]
                T = h * 3600.0 / YEAR_S
                hist = [(r[0], r[4]) for r in rows if r[0] <= t and r[4]]
                v = {"prior": prior}
                ser48 = [(a, b) for a, b in hist if a > t - 48 * 3600]
                v["a"] = blend(prior, rv_irregular(ser48, 1.1 * 3600))
                v["b"] = rv_irregular([(a, b) for a, b in hist if a > t - 7 * 86400], 1.1 * 3600)
                v["c"] = rv_irregular([(a, b) for a, b in hist if a > t - 30 * 86400], 1.1 * 3600)
                if None in v.values():
                    continue
                for z in zs:
                    K = S * math.exp(z * prior * math.sqrt(T))
                    y = 1.0 if y_px > K else 0.0
                    f = {k: clip(p_above(S, K, T, v[k])) for k in ("a", "b", "c", "prior")}
                    f["dconst"] = clip(p_above(S, K, T, dconst[ser]))
                    for g in sweep:
                        f[("s", g)] = clip(p_above(S, K, T, g))
                    obs.append(dict(series=ser, day=d.strftime("%Y-%m-%d"), h=h, stale=age > 1.1, z=z, y=y, f=f, v=v))
    return obs


def brier(obs, k):
    return mean((o["f"][k] - o["y"]) ** 2 for o in obs)


def logloss(obs, k):
    return mean(-(o["y"] * math.log(o["f"][k]) + (1 - o["y"]) * math.log(1 - o["f"][k])) for o in obs)


def boot_diff(obs, ka, kb, reps=2000, seed=7):
    """day-cluster bootstrap of Brier(ka) - Brier(kb); returns (mean diff, lo, hi)"""
    days = sorted({o["day"] for o in obs})
    if not days:
        return float("nan"), float("nan"), float("nan")
    by = {d: [o for o in obs if o["day"] == d] for d in days}
    sums = {d: (sum((o["f"][ka] - o["y"]) ** 2 - (o["f"][kb] - o["y"]) ** 2 for o in by[d]), len(by[d])) for d in days}
    rnd = random.Random(seed)
    vals = []
    for _ in range(reps):
        s = n = 0
        for _ in days:
            a, b = sums[rnd.choice(days)]
            s += a; n += b
        vals.append(s / n)
    vals.sort()
    tot = sum(a for a, _ in sums.values()) / sum(b for _, b in sums.values())
    return tot, vals[int(0.025 * reps)], vals[int(0.975 * reps)]


def sec_history(obs, dconst):
    days = sorted({o["day"] for o in obs})
    sd = {(o["series"], o["day"]) for o in obs}
    print("## 4. Ladder-free calibration of the vol choices (synthetic rungs, settled on the perp's own candle close)\n")
    print(f"Rungs: strikes S_t*exp(z*prior*sqrt(T)), z in -1.28..+1.28 step 0.32 (9 per lead), leads 3/6/12/24/36/46 h before "
          f"the ladder's close hour (22:00Z gold/silver/Brent, 20:00Z for WTI = the candle nearest the ~19:30Z ICE settle; WTI lead is measured to that proxy, not to the 23:30Z market close), Mon-Fri closes only; S_t = last candle close <= t "
          f"(stale up to 72 h across the weekend for energy). (a) is approximated on the last 48 hourly closes (the bot uses 96 half-hour bars). "
          f"Independent subject-days = (series, day) pairs: **{len(sd)}** over **{len(days)}** calendar days "
          f"({days[0]} .. {days[-1]}); n obs = {len(obs)} (54 per subject-day, strongly correlated).\n")
    rows = []
    for ser in list(SERIES) + ["ALL"]:
        o = obs if ser == "ALL" else [x for x in obs if x["series"] == ser]
        nsd = len({(x["series"], x["day"]) for x in o})
        row = [ser, nsd, len(o)]
        for k in ("a", "b", "c", "prior", "dconst"):
            row.append(f"{1e4 * brier(o, k):.0f}")
        rows.append(row)
    print("Brier x1e4 vs the realised candle-close outcome (lower is better; 2500 = always 0.5). 'window (d) const' = a constant vol equal to "
          "the median ladder-implied vol of the Dec 19-21 window (" + ", ".join(f"{s} {100 * v:.0f}%" for s, v in dconst.items()) +
          "), i.e. what the mid was pricing AFTER these days, a rough stand-in for the mid's vol:\n")
    print(table(rows, ["series", "subject-days", "n", "(a) bot rule~", "(b) 7d", "(c) 30d", "prior only", "window (d) const"]))
    print()
    rows = []
    for ser in list(SERIES) + ["ALL"]:
        o = obs if ser == "ALL" else [x for x in obs if x["series"] == ser]
        row = [ser]
        for ka, kb in (("b", "a"), ("c", "b"), ("b", "prior"), ("a", "prior"), ("b", "dconst"), ("a", "dconst")):
            m, lo, hi = boot_diff(o, ka, kb)
            row.append(f"{1e4 * m:+.0f} [{1e4 * lo:+.0f}, {1e4 * hi:+.0f}]")
        rows.append(row)
    print("Paired Brier difference x1e4 (first minus second; negative = first is better), 95% day-cluster bootstrap interval:\n")
    print(table(rows, ["series", "b - a", "c - b", "b - prior", "a - prior", "b - dconst", "a - dconst"]))
    print()
    print("By hours-to-close lead (all series), Brier x1e4:\n")
    rows = []
    for h in (3, 6, 12, 24, 36, 46):
        o = [x for x in obs if x["h"] == h]
        rows.append([h, len(o)] + [f"{1e4 * brier(o, k):.0f}" for k in ("a", "b", "c", "prior")])
    print(table(rows, ["lead h", "n", "(a)~", "(b)", "(c)", "prior"]))
    print()
    print("Fresh S (candle <= 1.1 h old) vs stale S (perp closed at t), all series, Brier x1e4:\n")
    rows = []
    for name, o in (("fresh", [x for x in obs if not x["stale"]]), ("stale", [x for x in obs if x["stale"]])):
        rows.append([name, len(o)] + [f"{1e4 * brier(o, k):.0f}" for k in ("a", "b", "c", "prior")])
    print(table(rows, ["S", "n", "(a)~", "(b)", "(c)", "prior"]))
    print()
    print("Brier x1e4 as a function of a CONSTANT vol input (the sweep), by series; best column in bold-marked brackets:\n")
    sweep = sorted({k[1] for k in obs[0]["f"] if isinstance(k, tuple)})
    rows = []
    for ser in SERIES:
        o = [x for x in obs if x["series"] == ser]
        vals = [1e4 * brier(o, ("s", g)) for g in sweep]
        best = min(range(len(vals)), key=vals.__getitem__)
        rows.append([ser] + [(f"[{v:.0f}]" if i == best else f"{v:.0f}") for i, v in enumerate(vals)])
    print(table(rows, ["series"] + [f"{int(g * 100)}%" for g in sweep]))
    print()
    print("Median vol each choice produced in this history, by series:\n")
    rows = []
    for ser in SERIES:
        o = [x for x in obs if x["series"] == ser]
        rows.append([ser] + [f"{100 * median([x['v'][k] for x in o]):.1f}%" for k in ("prior", "a", "b", "c")])
    print(table(rows, ["series", "prior", "(a)~", "(b)", "(c)"]))
    print()
    # realised check: std of the daily-close-to-close... realised hourly-candle vol of the whole sample
    return


def main():
    snaps, bars, cand = load()
    recs, skipped = build_window(snaps, bars, cand)
    print("# output of ladder-perp-fair-vol-choice-2026-12-21.py\n")
    sec_window(recs, skipped, snaps)
    sec_gap(recs)
    sec_converge(recs)
    dconst = {ser: median([r["vol"]["d"] for r in recs if r["series"] == ser and r["vol"].get("d")]) for ser in SERIES}
    sec_history(history(cand, dconst), dconst)


if __name__ == "__main__":
    main()
