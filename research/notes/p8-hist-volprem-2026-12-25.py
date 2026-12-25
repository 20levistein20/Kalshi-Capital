#!/usr/bin/env python3
"""P8 (flow / market making) research: is the commodity ladders' implied distribution wider than the realised one?

Pre-registered (fixed before any data was read, see the task brief and the .md):
  H1  implied distribution wider than realised (variance risk premium): sd of z = (print - c)/s is < 1, and buying NO on far
      OTM YES rungs (selling tails) earns a positive net P&L after Kalshi's taker fee.
  H2  the ladder's implied centre c is biased against the settlement print by a stable amount per underlying: mean z != 0.

Data: Kalshi's own history, via engine.panel (read only): history_markets (static fields, res, v), history_frames (HOURLY
frames, `ts` = END of the hour, yb/ya = CLOSING best bid/ask of that hour in dollars 0-1, only markets that traded that
hour, sizes 0), prints (settlement print per event).  Never touches data/ for writing, never calls any network or account tool.

Method (per event = one underlying close, per horizon h in 1,2,4,8,24 h):
  * frame = the last hourly frame with ts <= close - h (global frame list, bisect), quotes of that frame only.
  * rungs: two-sided quotes yb>0 and ya<1 and ya>yb; mid = (yb+ya)/2.
  * PRIMARY fit: least squares of P(above K) = 1 - Phi((K-c)/s) on the rungs with 0.03 < mid < 0.97; need >= 4 such rungs
    else the event-horizon is skipped.  ALT fit: the same on ALL two-sided rungs (on the same event-horizons), reported
    as a robustness table.
  * z = (print - c)/s.  Calibrated: mean z = 0, sd z = 1.  Bootstrap 95% CI resamples EVENTS (percentile, B=4000, seed 20261225).
  * split: events closing before 2026-12-01 00:00Z = train, on/after = test.  Verdicts use test only.
  * TRADE TEST, only for series/horizon cells (and the pooled cell ALL) whose TRAIN sd z < 1 (and train n >= 5):
      NO tail : |K-c|/s >= thr and K > c and mid < 0.15 -> buy NO at 1 - yb (taker)
      YES tail: |K-c|/s >= thr and K < c and mid > 0.85 -> buy YES at ya (taker)
    thr in {1.0, 1.5, 2.0}, all three reported.  net per contract = payoff - price - fee, fee = engine.fees.kalshi_fee(px,100)/100
    (7% * p(1-p), rounded UP to the cent on a 100-lot).  One bet = one event: rung P&L summed inside the event, then averaged
    over events with >= 1 trade; t = mean / (sd/sqrt(n)) over events (clustered by event).  Train and test separately.

Usage: python3 research/notes/p8-hist-volprem-2026-12-25.py > out.txt     (tables are printed as markdown)
"""
from __future__ import annotations

import bisect
import calendar
import collections
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel                      # noqa: E402
from engine.fees import kalshi_fee            # noqa: E402

DATA = ROOT / "data"
DAILY = ["KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXWTI", "KXBRENTD", "KXNATGASD"]
WEEKLY = ["KXGOLDW", "KXSILVERW", "KXCOPPERW", "KXBRENTW", "KXNATGASW"]
SERIES = DAILY + WEEKLY
HORIZONS = [1, 2, 4, 8, 24]
SPLIT_TS = float(calendar.timegm((2026, 12, 1, 0, 0, 0)))   # 2026-12-01T00:00:00Z
THRS = [1.0, 1.5, 2.0]
B = 4000
MIN_CI_N = 5                                   # no interval is reported for fewer events
SEED = 20261225
N_TESTS = {"ci_cells": 0, "trade_cells": 0, "intervals": 0}


# ----------------------------------------------------------------------------------------------------- fit
def fit_ladder(K, mid):
    """Least squares fit of mid ~ 1 - Phi((K-c)/s). Returns (c, s, rmse) or None."""
    K = np.asarray(K, float)
    mid = np.asarray(mid, float)
    o = np.argsort(K)
    K, mid = K[o], mid[o]
    span = K[-1] - K[0]
    if span <= 0:
        return None
    # c0: strike where mid crosses 0.5 (mid decreases in K); s0 from the 0.84/0.16 crossings
    def cross(level):
        m = mid[::-1]
        k = K[::-1]
        if m[0] > level:
            return k[0]
        if m[-1] < level:
            return k[-1]
        return float(np.interp(level, m, k))
    c0 = cross(0.5)
    s0 = max((cross(0.16) - cross(0.84)) / 2.0, span / 20.0, 1e-9)
    best = None
    for sm in (0.5, 1.0, 2.0):
        for dc in (0.0, -0.25 * s0, 0.25 * s0):
            try:
                r = least_squares(lambda p: (1.0 - norm.cdf((K - p[0]) / p[1])) - mid, x0=[c0 + dc, s0 * sm],
                                  bounds=([K[0] - 5 * span, span * 1e-6], [K[-1] + 5 * span, span * 50.0]), method="trf")
            except Exception:
                continue
            if best is None or r.cost < best.cost:
                best = r
    if best is None:
        return None
    c, s = float(best.x[0]), float(best.x[1])
    return c, s, math.sqrt(2 * best.cost / len(K)), best.status > 0


def fee_pc(px, mult):
    return kalshi_fee(px, 100, mult) / 100.0


# ----------------------------------------------------------------------------------------------------- load
def load():
    hm = panel.history_markets(DATA)
    # group markets by (series, close); dedupe strikes (one defect: WTI 2026-11-03 listed twice)
    groups = collections.defaultdict(dict)
    dup_strikes = []
    for mid in sorted(hm):                                   # sorted: first id wins a duplicated strike
        r = hm[mid]
        m = r["m"]
        if m.get("series") not in SERIES or (m.get("strike") or {}).get("type") != "greater":
            continue
        if r.get("v") is None or r.get("res") is None:
            continue
        key = (m["series"], float(m["close"]))
        k = float(m["strike"]["floor"])
        if k in groups[key]:
            dup_strikes.append((mid, groups[key][k]["id"]))
            continue
        groups[key][k] = {"id": mid, "K": k, "res": float(r["res"]), "v": float(r["v"]), "fee": (m.get("fee") or ["k", 1.0, 0])[1],
                          "event": m["event"]}
    id2key = {}
    events = {}
    for key, rungs in groups.items():
        vs = {x["v"] for x in rungs.values()}
        ev = sorted({x["event"] for x in rungs.values()})
        events[key] = {"series": key[0], "close": key[1], "v": next(iter(vs)), "n_v": len(vs), "events": ev,
                       "rungs": {k: x for k, x in rungs.items()}}
        for k, x in rungs.items():
            id2key[x["id"]] = (key, k)
    # one pass through the hourly frames
    fts = []
    q = collections.defaultdict(lambda: collections.defaultdict(list))     # key -> ts -> [(K, yb, ya)]
    defects = collections.Counter()
    for fr in panel.history_frames(DATA):
        ts = float(fr["ts"])
        fts.append(ts)
        for m in fr["markets"]:
            ref = id2key.get(m.get("id"))
            if ref is None:
                continue
            yb, ya = m.get("yb"), m.get("ya")
            defects["rows"] += 1
            if yb is None or ya is None:
                defects["one_sided_or_empty"] += 1
                continue
            if not (0.0 <= yb <= 1.0 and 0.0 <= ya <= 1.0):
                defects["out_of_0_1"] += 1
                continue
            if ya < yb:
                defects["crossed"] += 1
            elif ya == yb:
                defects["locked"] += 1
            if ts > ref[0][1]:
                defects["row_after_close"] += 1
            q[ref[0]][ts].append((ref[1], yb, ya))
    fts = sorted(set(fts))
    return events, q, fts, dup_strikes, defects, hm


def collect(events, q, fts):
    """One record per (event, horizon): fit results and the rung table."""
    recs = []
    skips = collections.defaultdict(collections.Counter)
    for key, ev in events.items():
        close = ev["close"]
        for h in HORIZONS:
            tgt = close - h * 3600.0
            i = bisect.bisect_right(fts, tgt + 1e-6) - 1
            if i < 0:
                skips[h]["no frame"] += 1
                continue
            ts = fts[i]
            rows = q.get(key, {}).get(ts)
            if not rows:
                skips[h]["no quotes in frame"] += 1
                continue
            # two-sided rungs
            two = [(K, yb, ya) for K, yb, ya in rows if yb > 0 and ya < 1 and ya > yb]
            K = np.array([r[0] for r in two])
            mid = np.array([(r[1] + r[2]) / 2 for r in two])
            inner = (mid > 0.03) & (mid < 0.97)
            if inner.sum() < 4:
                skips[h]["<4 interior rungs"] += 1
                continue
            f = fit_ladder(K[inner], mid[inner])
            if f is None or not f[3]:
                skips[h]["fit failed"] += 1
                continue
            c, s, rmse, _ = f
            fa = fit_ladder(K, mid)
            rec = {"series": ev["series"], "close": close, "h": h, "ts": ts, "lag": tgt - ts, "c": c, "s": s, "rmse": rmse,
                   "z": (ev["v"] - c) / s, "bp": (ev["v"] - c) / c * 1e4, "v": ev["v"], "n_in": int(inner.sum()), "n_two": len(two),
                   "train": close < SPLIT_TS, "key": key, "rows": two}
            if fa is not None and fa[3]:
                rec["z_all"] = (ev["v"] - fa[0]) / fa[1]
                rec["c_all"], rec["s_all"] = fa[0], fa[1]
            recs.append(rec)
    return recs, skips


def extra_checks(events, hm):
    """Data-defect checks that do not feed any estimate."""
    import json
    bad = tot = 0
    for r in hm.values():
        m = r["m"]
        if m.get("series") in SERIES and r.get("v") is not None and r.get("res") is not None and (m.get("strike") or {}).get("type") == "greater":
            tot += 1
            bad += (r["v"] > m["strike"]["floor"]) != (r["res"] == 1.0)
    print(f"- rungs whose result disagrees with (print > strike): {bad} of {tot}")
    pr = panel.prints(DATA)
    miss = [e for e in {x for ev in events.values() for x in ev["events"]} if e not in pr]
    early = [(e, round((p["ts"] - p["close"]) / 3600, 1)) for e, p in pr.items() if p.get("series") in SERIES and p.get("ts") and p.get("close") and p["ts"] < p["close"]]
    print(f"- event ids without a print: {len(miss)}; prints of the 11 series stamped before the event's close: {len(early)} {early[:3]}")
    hrs = collections.defaultdict(collections.Counter)
    for ev in events.values():
        t = time.gmtime(ev["close"])
        hrs[ev["series"]][f"{t.tm_hour:02d}:{t.tm_min:02d}Z"] += 1
    print("- close clock (UTC) per series: " + "; ".join(f"{s} {dict(hrs[s])}" for s in SERIES))
    odd = [time.strftime("%F %H:%MZ", time.gmtime(e["close"])) for e in events.values() if e["series"] == "KXWTI" and time.gmtime(e["close"]).tm_hour == 23]
    print(f"- KXWTI events closing 23:30Z (18:30 ET), all others 14:30 ET: {odd}")
    # candle stamp alignment: volume and two-sidedness of the candle at ts = close + k hours, daily metals/Brent/natgas, Dec 1-18
    daily = ("KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXBRENTD", "KXNATGASD")
    st = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])
    root = DATA / "meta" / "panel" / "history" / "candles"
    for pth in sorted(root.glob("2026-12-*.jsonl")):
        with open(pth) as f:
            for ln in f:
                r = json.loads(ln)
                m = hm.get(r["id"])
                if not m or m["m"]["series"] not in daily:
                    continue
                for row in r["c"]:
                    off = round((row[0] - m["m"]["close"]) / 3600)
                    if -3 <= off <= 1:
                        a = st[off]
                        a[0] += 1
                        a[3] += row[4] or 0.0
                        if row[1] is not None and row[2] is not None:
                            a[1] += 1
                            a[2] += ((row[1] + row[2]) / 2 - m["res"]) ** 2
    print("- candle stamp check (ts - close in hours: rows, two-sided rows, Brier of mid vs result, mean hourly volume); a candle stamped at its END has its last hour's volume at ts = close and no ask:")
    for off in sorted(st):
        a = st[off]
        print(f"    {off:+d}h: {a[0]} rows, {a[1]} two-sided, Brier {a[2] / max(a[1], 1):.4f}, mean volume {a[3] / max(a[0], 1):.1f}")


# ----------------------------------------------------------------------------------------------------- stats
def boot_ci(x, stat, rng):
    x = np.asarray(x, float)
    n = len(x)
    if n < MIN_CI_N:
        return (float("nan"), float("nan"))
    N_TESTS["intervals"] += 1
    idx = rng.integers(0, n, size=(B, n))
    s = np.array([stat(x[i]) for i in idx])
    s = s[np.isfinite(s)]
    return (float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5)))


def sd1(a):
    return float(np.std(a, ddof=1)) if len(a) > 1 else float("nan")


def cell(zs, rng, ci=True):
    zs = np.asarray(zs, float)
    n = len(zs)
    out = {"n": n, "mean": float(zs.mean()) if n else float("nan"), "sd": sd1(zs) if n else float("nan")}
    if ci and n >= MIN_CI_N:
        out["mean_ci"] = boot_ci(zs, np.mean, rng)
        out["sd_ci"] = boot_ci(zs, sd1, rng)
        N_TESTS["ci_cells"] += 1
    else:
        out["mean_ci"] = out["sd_ci"] = (float("nan"), float("nan"))
    return out


def f2(x):
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:+.2f}"


def f2u(x):
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.2f}"


def fmt_mean(c):
    return f"{f2(c['mean'])} [{f2(c['mean_ci'][0])}, {f2(c['mean_ci'][1])}]"


def fmt_sd(c):
    return f"{f2u(c['sd'])} [{f2u(c['sd_ci'][0])}, {f2u(c['sd_ci'][1])}]"


# ----------------------------------------------------------------------------------------------------- trades
def trade_event(rec, ev, thr):
    """(net pnl per contract summed over the event's qualifying rungs, list of rung dicts)."""
    c, s = rec["c"], rec["s"]
    out = []
    for K, yb, ya in rec["rows"]:
        u = (K - c) / s
        mid = (yb + ya) / 2
        res = ev["rungs"][K]["res"]
        mult = ev["rungs"][K]["fee"]
        if u >= thr and mid < 0.15:
            px = 1.0 - yb
            pay = 1.0 - res
            side = "NO"
        elif u <= -thr and mid > 0.85:
            px = ya
            pay = res
            side = "YES"
        else:
            continue
        fee = fee_pc(px, mult)
        out.append({"side": side, "px": px, "fee": fee, "net": pay - px - fee, "win": pay})
    return sum(r["net"] for r in out), out


def trade_stats(recs, events, thr, day_cluster=False):
    per = []
    rungs = []
    days = []
    for r in recs:
        p, rs = trade_event(r, events[r["key"]], thr)
        if rs:
            per.append(p)
            rungs += rs
            days.append(time.strftime("%Y-%m-%d", time.gmtime(r["close"])))
    n = len(per)
    if n == 0:
        return {"n_ev": 0, "n_rung": 0}
    a = np.array(per)
    mean = float(a.mean())
    t = mean / (a.std(ddof=1) / math.sqrt(n)) if n >= 3 and a.std(ddof=1) > 0 else float("nan")
    tday = float("nan")
    if day_cluster:
        d = collections.defaultdict(float)
        for p, dd in zip(per, days):
            d[dd] += p
        v = np.array(list(d.values()))
        if len(v) >= 3 and v.std(ddof=1) > 0:
            tday = float(v.mean() / (v.std(ddof=1) / math.sqrt(len(v))))
    nr = len(rungs)
    return {"n_ev": n, "n_rung": nr, "mean": mean, "t": t, "t_day": tday, "min": float(a.min()), "max": float(a.max()),
            "hit": float(np.mean([r["win"] for r in rungs])) if nr else float("nan"),
            "px": float(np.mean([r["px"] for r in rungs])), "fee": float(np.mean([r["fee"] for r in rungs])),
            "n_loss_ev": int((a < 0).sum()), "rung_mean": float(np.mean([r["net"] for r in rungs]))}


# ----------------------------------------------------------------------------------------------------- main
def main():
    rng = np.random.default_rng(SEED)
    events, q, fts, dup, defects, hm = load()
    print("# P8 history vol-premium study: raw output of p8-hist-volprem-2026-12-25.py\n")
    print(f"split: train = close < 2026-12-01T00:00Z ({SPLIT_TS}), test = on/after. Series: {', '.join(SERIES)}\n")
    # --- data checks
    nev = collections.Counter(e["series"] for e in events.values())
    ev_candle = collections.Counter(e["series"] for k, e in events.items() if k in q)
    print("## Data checks")
    print(f"- hourly frames in history: {len(fts)}, first {time.strftime('%F %T', time.gmtime(fts[0]))}Z, last {time.strftime('%F %T', time.gmtime(fts[-1]))}Z")
    print(f"- events (series, close) in the 11 series: {len(events)}; with at least one hourly quote row: {sum(ev_candle.values())}")
    print(f"- duplicate (series, close, strike) markets dropped (first id sorted wins): {len(dup)}; e.g. {dup[:2]}")
    print(f"- events whose rungs carry more than one distinct print: {sum(1 for e in events.values() if e['n_v'] > 1)}")
    print(f"- events built from more than one `event` id: {[(e['events']) for e in events.values() if len(e['events']) > 1]}")
    print(f"- candle rows of the 11 series: {dict(defects)}")
    print("- events and events-with-candles per series: " + ", ".join(f"{s} {nev[s]}/{ev_candle[s]}" for s in SERIES))
    extra_checks(events, hm)
    first_c = min(e["close"] for k, e in events.items() if k in q)
    print(f"- earliest event close with any quote: {time.strftime('%F', time.gmtime(first_c))}; events before that have a print and a result but no quotes\n")

    recs, skips = collect(events, q, fts)
    print("## Skips (event-horizon pairs not fitted)")
    for h in HORIZONS:
        n_ok = sum(1 for r in recs if r["h"] == h)
        print(f"- {h}h: fitted {n_ok}; skipped " + ", ".join(f"{k}: {v}" for k, v in sorted(skips[h].items())))
    lag = [r["lag"] / 3600 for r in recs]
    print(f"- frame lag (target time minus the frame's ts, hours): min {min(lag):.2f}, median {np.median(lag):.2f}, max {max(lag):.2f} (0.5 = :30 closes)")
    print(f"- fits: median interior rungs {np.median([r['n_in'] for r in recs]):.0f}, median two-sided rungs {np.median([r['n_two'] for r in recs]):.0f}, "
          f"median rmse of mids {np.median([r['rmse'] for r in recs]):.3f}\n")

    # --- calibration tables
    groups = SERIES + ["ALL"]

    def sel(g, h, part, key="z"):
        return [r[key] for r in recs if (g == "ALL" or r["series"] == g) and r["h"] == h and
                (part == "all" or (part == "train") == r["train"]) and key in r]

    cells = {}
    for part in ("test", "train"):
        for h in HORIZONS:
            for g in groups:
                cells[(part, h, g)] = cell(sel(g, h, part), rng)
    for part in ("test", "train"):
        print(f"## {part.upper()} split: mean z (H2, centre bias) and sd z (H1, width), bootstrap 95% CI over events\n")
        print("| series | " + " | ".join(f"{h}h n" for h in HORIZONS) + " |")
        print("|---|" + "---|" * len(HORIZONS))
        for g in groups:
            print(f"| {g} | " + " | ".join(str(cells[(part, h, g)]["n"]) for h in HORIZONS) + " |")
        for stat, fm in (("mean z", fmt_mean), ("sd z", fmt_sd)):
            print(f"\n{part} {stat}:\n")
            print("| series | " + " | ".join(f"{h}h" for h in HORIZONS) + " |")
            print("|---|" + "---|" * len(HORIZONS))
            for g in groups:
                print(f"| {g} | " + " | ".join(fm(cells[(part, h, g)]) for h in HORIZONS) + " |")
        print()

    # centre bias in bp of the print (descriptive, same events)
    print("## Centre bias in basis points of the centre, (print - c)/c * 1e4, mean [bootstrap 95% CI over events], TEST split\n")
    print("| series | " + " | ".join(f"{h}h" for h in HORIZONS) + " |")
    print("|---|" + "---|" * len(HORIZONS))
    for g in groups:
        row = []
        for h in HORIZONS:
            x = np.array([r["bp"] for r in recs if (g == "ALL" or r["series"] == g) and r["h"] == h and not r["train"]])
            if len(x) < MIN_CI_N:
                row.append("n/a")
                continue
            lo, hi = boot_ci(x, np.mean, rng)
            row.append(f"{x.mean():+.1f} [{lo:+.1f}, {hi:+.1f}]")
        print(f"| {g} | " + " | ".join(row) + " |")
    print()

    # robustness: all-rung fit
    print("## Robustness: ALT fit on ALL two-sided rungs (same event-horizons), pooled ALL\n")
    print("| split | h | n | primary mean z | primary sd z | alt mean z | alt sd z | max abs diff in a series cell (mean / sd) |")
    print("|---|---|---|---|---|---|---|---|")
    alt_diff = False
    for part in ("test", "train"):
        for h in HORIZONS:
            both = [r for r in recs if r["h"] == h and (part == "train") == r["train"] and "z_all" in r]
            if len(both) < 3:
                continue
            z1 = np.array([r["z"] for r in both])
            z2 = np.array([r["z_all"] for r in both])
            md, sdd = 0.0, 0.0
            for g in SERIES:
                a = np.array([r["z"] for r in both if r["series"] == g])
                b = np.array([r["z_all"] for r in both if r["series"] == g])
                if len(a) >= 5:
                    md = max(md, abs(a.mean() - b.mean()))
                    sdd = max(sdd, abs(sd1(a) - sd1(b)))
            alt_diff |= (abs(z1.mean() - z2.mean()) > 0.1 or abs(sd1(z1) - sd1(z2)) > 0.1)
            print(f"| {part} | {h}h | {len(both)} | {z1.mean():+.2f} | {sd1(z1):.2f} | {z2.mean():+.2f} | {sd1(z2):.2f} | {md:.2f} / {sdd:.2f} |")
    print(f"\nALT differs from PRIMARY by more than 0.1 in pooled mean z or sd z somewhere: {alt_diff}\n")

    # --- weekly vs daily pooled (descriptive, same machinery)
    print("## Pooled daily vs weekly (test split), sd z [CI]\n")
    print("| group | " + " | ".join(f"{h}h" for h in HORIZONS) + " |")
    print("|---|" + "---|" * len(HORIZONS))
    for name, ss in (("daily", DAILY), ("weekly", WEEKLY)):
        row = []
        for h in HORIZONS:
            x = [r["z"] for r in recs if r["series"] in ss and r["h"] == h and not r["train"]]
            row.append(f"{len(x)}: {fmt_sd(cell(x, rng))}")
        print(f"| {name} | " + " | ".join(row) + " |")
    print()


    # --- extra diagnostics (added to the same script; descriptive, counted below)
    def boot_cluster(items, stat, rng):
        """items: [(cluster, z)]; resample clusters (close days)."""
        cl = collections.defaultdict(list)
        for c_, z_ in items:
            cl[c_].append(z_)
        arr = list(cl.values())
        if len(arr) < MIN_CI_N:
            return (float("nan"), float("nan"))
        vals = []
        for _ in range(B):
            pick = rng.integers(0, len(arr), size=len(arr))
            vals.append(stat(np.concatenate([arr[i] for i in pick])))
        N_TESTS["intervals"] += 1
        return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))

    print("## Pooled ALL, TEST split, day-clustered bootstrap (resamples close DAYS; events of one day share the market's move)\n")
    print("| h | events | days | mean z [95% CI] | sd z [95% CI] |")
    print("|---|---|---|---|---|")
    for h in HORIZONS:
        rs = [r for r in recs if r["h"] == h and not r["train"]]
        items = [(time.strftime("%Y-%m-%d", time.gmtime(r["close"])), r["z"]) for r in rs]
        if len(items) < MIN_CI_N:
            continue
        ci_m = boot_cluster(items, np.mean, rng)
        ci_s = boot_cluster(items, sd1, rng)
        z = np.array([r["z"] for r in rs])
        print(f"| {h}h | {len(rs)} | {len({d for d, _ in items})} | {z.mean():+.2f} [{ci_m[0]:+.2f}, {ci_m[1]:+.2f}] | {sd1(z):.2f} [{ci_s[0]:.2f}, {ci_s[1]:.2f}] |")
    print()

    print("## KXWTI sensitivity: the 2026-12-18 event closes 23:30Z (18:30 ET) while every earlier KXWTI event closed at the 14:30 ET settle (19:30Z/18:30Z)\n")
    print("| h | split | with 12-18: n, mean z, sd z | without 12-18: n, mean z, sd z |")
    print("|---|---|---|---|")
    bad_close = float(calendar.timegm((2026, 12, 18, 23, 30, 0)))
    for h in HORIZONS:
        for part in ("test",):
            a = [r["z"] for r in recs if r["series"] == "KXWTI" and r["h"] == h and not r["train"]]
            b = [r["z"] for r in recs if r["series"] == "KXWTI" and r["h"] == h and not r["train"] and r["close"] != bad_close]
            if len(a) >= 2 and len(b) >= 2:
                print(f"| {h}h | {part} | {len(a)}, {np.mean(a):+.2f}, {sd1(a):.2f} | {len(b)}, {np.mean(b):+.2f}, {sd1(b):.2f} |")
    print()

    inv = []
    for r in recs:
        rows = sorted(r["rows"])
        mids = [(yb + ya) / 2 for _, yb, ya in rows]
        inv.append(any(mids[i + 1] > mids[i] + 0.02 for i in range(len(mids) - 1)))
    print(f"## Ladder sanity: fitted event-horizons whose two-sided mids rise with strike by more than 2c somewhere: {sum(inv)} of {len(inv)}\n")

    print("## KXNATGASD event table (the one series whose train and test sd z are both well below 1), horizon 4h and 8h, thr 1.5\n")
    print("| close | split | h | c | s | print | z | interior/two-sided rungs | NO/YES tail rungs | net (sum over rungs) |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in sorted([r for r in recs if r["series"] == "KXNATGASD" and r["h"] in (4, 8)], key=lambda r: (r["h"], r["close"])):
        p_, rs_ = trade_event(r, events[r["key"]], 1.5)
        print(f"| {time.strftime('%F', time.gmtime(r['close']))} | {'train' if r['train'] else 'test'} | {r['h']}h | {r['c']:.3f} | {r['s']:.3f} | {r['v']} | {r['z']:+.2f} | "
              f"{r['n_in']}/{r['n_two']} | {len(rs_)} | {p_:+.3f} |")
    print()

    # --- tail-risk arithmetic for the gated natgas cells at thr 1.5 (train + test pooled), stylised: a losing event loses every rung
    print("## Tail-risk arithmetic, KXNATGASD thr 1.5, train+test pooled (stylised: a losing event loses ALL its rungs at the mean entry price + fee)\n")
    print("| h | events traded | losing events | 95% upper bound on the per-event loss frequency, 1-0.025^(1/n) (0 losses) | mean net per winning event | mean rungs per event | loss if all rungs lose | break-even loss frequency |")
    print("|---|---|---|---|---|---|---|---|")
    for h in (1, 2, 4, 8, 24):
        rr = [r for r in recs if r["series"] == "KXNATGASD" and r["h"] == h]
        per, nr, cost = [], [], []
        for r in rr:
            pnl, rs_ = trade_event(r, events[r["key"]], 1.5)
            if rs_:
                per.append(pnl)
                nr.append(len(rs_))
                cost.append(np.mean([x["px"] + x["fee"] for x in rs_]))
        if not per:
            continue
        per = np.array(per)
        losing = int((per < 0).sum())
        wins = per[per >= 0]
        ub = (1 - 0.025 ** (1.0 / len(per))) if losing == 0 else float("nan")
        L = float(np.mean(nr) * np.mean(cost))
        W = float(wins.mean()) if len(wins) else float("nan")
        print(f"| {h}h | {len(per)} | {losing} | {('%.1f%%' % (100 * ub)) if ub == ub else 'n/a (has losers)'} | {W:+.3f} | {np.mean(nr):.1f} | -{L:.2f} | {100 * W / (W + L):.1f}% |")
    print()

    # --- trade test
    print("## Trade test (gate: TRAIN sd z < 1 and train n >= 5; cells: series x horizon plus pooled ALL)\n")
    gated = []
    for h in HORIZONS:
        for g in groups:
            c = cells[("train", h, g)]
            if c["n"] >= 5 and c["sd"] < 1.0:
                gated.append((g, h))
    print(f"gated cells ({len(gated)} of {len(groups) * len(HORIZONS)}): " + ", ".join(f"{g}@{h}h" for g, h in gated) + "\n")
    print("net = $ per contract after the 100-lot taker fee, one bet = one event (sum over the event's rungs, mean over events "
          "with >= 1 trade); t clustered by event (t_day: pooled ALL only, clustered by close day); rung = mean net per rung; "
          "hit = share of rungs that paid out the bought side; px = mean entry price; fee = mean fee per contract.\n")
    print("| series | h | thr | split | events traded | rungs | net/event | t | t_day | min..max event | hit | px | fee | rung net | events < 0 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    summary = {}
    for g, h in gated:
        for thr in THRS:
            for part in ("test", "train"):
                rr = [r for r in recs if (g == "ALL" or r["series"] == g) and r["h"] == h and (part == "train") == r["train"]]
                st = trade_stats(rr, events, thr, day_cluster=(g == "ALL"))
                N_TESTS["trade_cells"] += 1
                summary[(g, h, thr, part)] = st
                if st["n_ev"] == 0:
                    print(f"| {g} | {h}h | {thr} | {part} | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
                    continue
                print(f"| {g} | {h}h | {thr} | {part} | {st['n_ev']} | {st['n_rung']} | {st['mean']:+.4f} | {f2(st['t'])} | {f2(st['t_day'])} | "
                      f"{st['min']:+.3f}..{st['max']:+.3f} | {st['hit']:.3f} | {st['px']:.3f} | {st['fee']:.4f} | {st['rung_mean']:+.4f} | {st['n_loss_ev']} |")
    print()
    # pooled-all gated or not: ungated descriptive for ALL at the focus horizons is NOT run (spec: gate only)
    print("## Count of statistical tests run\n")
    n_ci = N_TESTS["ci_cells"]
    print(f"- calibration cells with bootstrap CIs (mean z and sd z each): {n_ci} (= {n_ci * 2} intervals; both splits, 11 series + ALL, 5 horizons); "
          f"verdict-bearing (test split): {sum(1 for k, c in cells.items() if k[0] == 'test' and c['n'] >= 3)} cells = "
          f"{2 * sum(1 for k, c in cells.items() if k[0] == 'test' and c['n'] >= 3)} intervals; at 5% about "
          f"{0.05 * 2 * sum(1 for k, c in cells.items() if k[0] == 'test' and c['n'] >= 3):.1f} intervals are expected to exclude the null by chance")
    print(f"- ALL bootstrap intervals computed anywhere in this script (calibration tables, bp table, daily/weekly, day-clustered): {N_TESTS['intervals']}")
    print(f"- trade cells (gated cell x 3 thresholds x 2 splits): {N_TESTS['trade_cells']}; test-split trade cells {N_TESTS['trade_cells'] // 2}")
    # significance count in the test split
    sig_mean = [(k, c) for k, c in cells.items() if k[0] == "test" and c["n"] >= MIN_CI_N and not (c["mean_ci"][0] <= 0 <= c["mean_ci"][1])]
    sig_sd = [(k, c) for k, c in cells.items() if k[0] == "test" and c["n"] >= MIN_CI_N and not (c["sd_ci"][0] <= 1 <= c["sd_ci"][1])]
    print(f"- TEST cells whose mean-z CI excludes 0: {len(sig_mean)}: " + "; ".join(f"{k[2]}@{k[1]}h {fmt_mean(c)} n={c['n']}" for k, c in sig_mean))
    print(f"- TEST cells whose sd-z CI excludes 1: {len(sig_sd)}: " + "; ".join(f"{k[2]}@{k[1]}h {fmt_sd(c)} n={c['n']}" for k, c in sig_sd))
    print("\n## Example fits (first 3 fitted events at 4h, test split)\n")
    for r in [r for r in recs if r["h"] == 4 and not r["train"]][:3]:
        print(f"- {r['series']} close {time.strftime('%F %H:%MZ', time.gmtime(r['close']))}: c={r['c']:.4f} s={r['s']:.4f} print={r['v']} z={r['z']:+.2f} "
              f"interior rungs {r['n_in']}, two-sided {r['n_two']}, frame ts {time.strftime('%F %H:%MZ', time.gmtime(r['ts']))}")


if __name__ == "__main__":
    main()
