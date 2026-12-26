#!/usr/bin/env python3
"""LADDERFAIR NO-favourite (YES-longshot) cell, last hour before close (2026-12-25). Read-only on data/.

Why this exists: ladderfair-20261225-favcell.py ran a 32-cell secondary grid (favourite shelf 0.90-0.99, both sides,
horizons 1/4/12/24 h, ANY/TIGHT quote rule, history/recorded). With m = 32 the only history cell that survives a
Bonferroni threshold (two-sided alpha 0.05 over m = 32: |z| >= 3.16) in the profitable direction is  NO taker at ~1 h, TIGHT:
349 events, 3 losing rungs against 17.2 expected at the ask, +1.91c per contract, t +3.82 by event, +3.60 by close day.
(the YES 24-h cell is also past the threshold, in the LOSING direction: reported, not traded.)
This script takes that one cell apart. It is a second-stage test, NOT a fresh confirmation: the cell was chosen
from the grid, so every number below is conditional on that choice (a winner's-curse haircut is stated in the idea).

Pre-declared cell (fixed before the cuts below were run):
  one frame per market, nearest 1.0 h before close (|h-1| <= 0.5 h), two-sided with ask-bid <= 0.06,
  buy NO at na (= 1 - yb) when na in [0.90, 0.99]  (i.e. YES bid 1c-10c), held to settlement,
  fee ceil(0.07*100*p*(1-p))/100 per contract, cluster = close day (primary) and event.
No look-ahead: frame ts < close and ts < settle_ts; outcome joined after the frame is chosen.
"""
import collections
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel                         # noqa: E402
from engine.fees import kalshi_fee               # noqa: E402

DATA = ROOT / "data"


def fee_c(px, mult=1.0):
    return kalshi_fee(px, 100, mult) / 100


def collect():
    outcomes = panel.outcomes(DATA)
    binary = {k: (float(v[0]), float(v[1])) for k, v in outcomes.items()
              if isinstance(v, (list, tuple)) and len(v) >= 2 and v[0] in (0.0, 1.0) and v[1] is not None}
    obs = {}   # mid -> best frame near 1 h
    meta = {}

    def eat(frame, src):
        if not frame.get("ok"):
            return
        ts = float(frame["ts"])
        for m in frame.get("markets") or []:
            mid = m.get("id")
            if mid not in binary:
                continue
            close = m.get("close")
            if close is None or ts >= close or ts >= binary[mid][1]:
                continue
            h = (close - ts) / 3600.0
            if not 0.5 <= h < 1.5:
                continue
            d = abs(h - 1.0)
            if mid in obs and obs[mid][0] <= d:
                continue
            f = m.get("fee") or []
            mult = f[1] if len(f) > 1 and f[1] is not None else 1.0
            obs[mid] = (d, h, ts, m.get("yb"), m.get("ya"), m.get("ybs"), m.get("na"), src)
            meta[mid] = {"event": m.get("event") or mid, "series": m.get("series") or "?", "close": close, "mult": mult,
                         "strike": m.get("strike") or {}, "und": m.get("und")}

    for f in panel.history_frames(DATA):
        eat(f, "candles")
    for f in panel.frames(DATA):
        eat(f, "recorded")
    return obs, meta, binary


def cluster(pairs):
    by = collections.defaultdict(list)
    for k, v in pairs:
        by[k].append(v)
    means = [math.fsum(v) / len(v) for v in by.values()]
    n = len(means)
    if n < 2:
        return (means[0] if means else float("nan")), float("nan"), float("nan"), n
    mu = math.fsum(means) / n
    se = math.sqrt(math.fsum((x - mu) ** 2 for x in means) / (n - 1) / n)
    return mu, se, (mu / se if se > 1e-12 else float("nan")), n


def pb_cdf_le(ps, k):
    dp = [1.0]
    for p in ps:
        nd = [0.0] * (len(dp) + 1)
        for j, v in enumerate(dp):
            nd[j] += v * (1 - p)
            nd[j + 1] += v * p
        dp = nd
    return sum(dp[: k + 1])


def line(label, rows):
    if not rows:
        print(f"{label:46s} n=0")
        return
    net = [(r["pay"] - r["ask"] - r["fee"]) * 100 for r in rows]
    gross = [(r["pay"] - r["ask"]) * 100 for r in rows]
    mu, se, t, ne = cluster([(r["event"], v) for r, v in zip(rows, net)])
    dmu, dse, dt, nd = cluster([(r["day"], v) for r, v in zip(rows, net)])
    losers = sum(1 for r in rows if r["pay"] == 0.0)
    exp_l = math.fsum(1 - r["ask"] for r in rows)
    print(f"{label:46s} rungs {len(rows):4d} ev {ne:4d} days {nd:3d} | ask {math.fsum(r['ask'] for r in rows)/len(rows)*100:5.1f}c "
          f"| losers {losers:2d} (exp {exp_l:5.1f}, P<= {pb_cdf_le([1-r['ask'] for r in rows], losers):.4f}) "
          f"| gross {math.fsum(gross)/len(gross):+5.2f}c net/event {mu:+5.2f}c t {t:+5.2f} | net/day {dmu:+5.2f}c t {dt:+5.2f}")


def main():
    obs, meta, binary = collect()
    rows = []
    for mid, (d, h, ts, yb, ya, ybs, na, src) in obs.items():
        if yb is None or ya is None or not 0.0 < yb < ya < 1.0 or ya - yb > 0.06 + 1e-9:
            continue
        nask = na if na is not None else 1.0 - yb
        if not 0.90 <= nask <= 0.99:
            continue
        mt = meta[mid]
        rows.append({"id": mid, "event": mt["event"], "series": mt["series"], "src": src, "ts": ts, "h": h, "yb": yb, "ya": ya,
                     "ybs": ybs, "ask": nask, "pay": 1.0 - binary[mid][0], "fee": fee_c(nask, mt["mult"]),
                     "day": time.strftime("%Y-%m-%d", time.gmtime(mt["close"])), "close": mt["close"],
                     "month": time.strftime("%Y-%m", time.gmtime(mt["close"])), "wd": time.strftime("%a", time.gmtime(mt["close"])),
                     "und": mt["und"], "settle": binary[mid][1]})
    print("=== the pre-declared cell: NO taker, frame nearest 1.0 h, two-sided spread <= 6c, NO ask 0.90-0.99 ===")
    line("ALL", rows)
    for s in ("candles", "recorded"):
        line(f"source {s}", [r for r in rows if r["src"] == s])

    print("\n=== by NO ask (the fee-limited shelf: a 99c NO can earn at most 1c) ===")
    for lo, hi in ((0.90, 0.95), (0.95, 0.98), (0.98, 0.995)):
        line(f"NO ask [{lo:.2f}, {hi:.3f}) = YES bid {round((1-hi)*100+0.5):d}-{round((1-lo)*100):d}c", [r for r in rows if lo <= r["ask"] < hi])

    print("\n=== by series (history+recorded; events >= 10 printed) ===")
    by = collections.defaultdict(list)
    for r in rows:
        by[r["series"]].append(r)
    nser = 0
    for s in sorted(by):
        nser += 1
        if len({r["event"] for r in by[s]}) >= 10:
            line(f"series {s}", by[s])
    print(f"(series cells: {nser})")

    print("\n=== by month of close (stability) ===")
    for mth in sorted({r["month"] for r in rows}):
        line(f"month {mth}", [r for r in rows if r["month"] == mth])

    print("\n=== by close time-of-day UTC (does the settle print precede the close?) ===")
    by = collections.defaultdict(list)
    for r in rows:
        by[time.strftime("%H:%M", time.gmtime(r["close"]))].append(r)
    for k in sorted(by):
        if len({r["event"] for r in by[k]}) >= 10:
            line(f"close {k}Z", by[k])

    print("\n=== every losing rung ===")
    for r in sorted(rows, key=lambda r: r["ts"]):
        if r["pay"] == 0.0:
            print(f"  {time.strftime('%F %H:%MZ', time.gmtime(r['ts']))} {r['id']} src {r['src']} yb {r['yb']} ya {r['ya']} "
                  f"NO ask {r['ask']:.2f}  h {r['h']:.2f}")

    print("\n=== one bet per close-day ('the day is the unit'): per-day mean of rung nets; sign test and bootstrap ===")
    by = collections.defaultdict(list)
    for r in rows:
        by[r["day"]].append((r["pay"] - r["ask"] - r["fee"]) * 100)
    dm = {d: math.fsum(v) / len(v) for d, v in by.items()}
    pos = sum(1 for v in dm.values() if v > 0)
    neg = sum(1 for v in dm.values() if v < 0)
    print(f"  days {len(dm)}: positive {pos}, negative {neg}, zero {len(dm)-pos-neg}; worst day {min(dm.values()):+.2f}c, best {max(dm.values()):+.2f}c")
    # moving-block bootstrap over days (seeded) for the mean of day means
    import random
    rnd = random.Random(20261225)
    keys = sorted(dm)
    vals = [dm[k] for k in keys]
    boots = []
    for _ in range(4000):
        b = []
        while len(b) < len(vals):
            i = rnd.randrange(len(vals))
            b.extend(vals[i:i + 3])
        boots.append(math.fsum(b[:len(vals)]) / len(vals))
    boots.sort()
    print(f"  mean of day means {math.fsum(vals)/len(vals):+.2f}c; block-3 bootstrap 90% [{boots[200]:+.2f}, {boots[3800]:+.2f}]c (4000 draws, seed 20261225)")

    print("\n=== winner's-curse haircut: leave-out the 3 best days ===")
    best3 = set(sorted(dm, key=lambda k: -dm[k])[:3])
    line("excluding 3 best days", [r for r in rows if r["day"] not in best3])

    # size on recorded frames
    sz = sorted(r["ybs"] for r in rows if r["src"] == "recorded" and r["ybs"])
    if sz:
        print(f"\nRECORDED YES-bid size (the NO we would hit) at the 1-h frame: n {len(sz)} median {sz[len(sz)//2]:.0f} "
              f"p25 {sz[len(sz)//4]:.0f} p75 {sz[3*len(sz)//4]:.0f}")
    # daily/weekly mix
    mix = collections.Counter((r["series"][-1] if r["series"].endswith(("D", "W")) else "other") for r in rows)
    print(f"series suffix mix: {dict(mix)}")


if __name__ == "__main__":
    main()
