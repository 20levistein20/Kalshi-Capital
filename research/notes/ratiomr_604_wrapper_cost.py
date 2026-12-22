"""RATIOMR-604 step 3: what does it cost to hold a ratio view as TWO held-to-settlement daily-ladder rungs instead of two perp legs?

For the nearest-to-close KXGOLDD / KXSILVERD / KXCOPPERD event in every snapshot frame (data/snaps, 30-min frames since
2026-12-19), take the rung whose YES mid is closest to 0.5, record its ask, bid, sizes and hours to close, and compute
  cost per contract c = (ask - mid) + taker fee ceil(0.07 * C * p * (1 - p)) / C       (C = 100 contracts; fee rounded up to the cent per order)
  delta per bp of leg move  d = phi(0) / (leg hourly sd * sqrt(h) in bps) * 100 cents per bp   (digital, ATM, driftless lognormal approx)
A pair of rungs with EQUAL bp exposure e on each leg (buy the cheap leg's YES, sell the rich leg's, i.e. buy YES on one and NO on the other)
costs e * (c1/d1 + c2/d2) cents and earns e * R cents when the ratio reverts R bps, so  R* = c1/d1 + c2/d2  (bps) is the ladder wrapper's wall.
The perp wrapper's wall is 2 legs x (2 x 12 bps fee + median open spread) from config/fund.json and the 30-min bars.
Read-only on data/, numpy only.   Run from the repo root:  python3 -I research/notes/ratiomr_604_wrapper_cost.py
"""
import glob, gzip, json, math, os, datetime as dt
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
cfg = json.load(open(os.path.join(ROOT, "config/fund.json")))
TAKER_BPS = float(cfg["perps"]["fees"]["taker_bps"])
bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
print("config perps.fees.taker_bps = %.1f" % TAKER_BPS)

def fee_c(p, C=100):
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0 / C      # dollars per contract; the order's fee in dollars is rounded UP to the cent

SER = {"KXGOLDD": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP", "KXCOPPERD": "KXCOPPERPERP"}
atm = {k: [] for k in SER}
for f in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
    d = json.load(gzip.open(f, "rt"))
    if not d.get("ok"):
        continue
    ts = d["ts"]
    ev = {}
    for m in d["markets"]:
        if m["series"] in SER and m.get("status") == "active" and m.get("strike") and m["close"] > ts and m.get("yb") is not None and m.get("ya") is not None:
            ev.setdefault((m["series"], m["close"]), []).append(m)
    best = {}
    for (s, c), rg in ev.items():
        if s not in best or c < best[s][0]:
            best[s] = (c, rg)
    for s, (c, rg) in best.items():
        m = min(rg, key=lambda r: abs((r["yb"] + r["ya"]) / 2 - 0.5))
        mid = (m["yb"] + m["ya"]) / 2
        if abs(mid - 0.5) > 0.15:
            continue
        atm[s].append((ts, (c - ts) / 3600.0, m["yb"], m["ya"], m.get("ybs") or 0.0, m.get("yas") or 0.0, m.get("vol24") or 0.0))

def hourly_sd_bps(t):
    c = {int(r[0]): float(r[4]) for r in cand[t] if r[4] is not None}
    k = sorted(c)
    r = [(math.log(c[b] / c[a])) for a, b in zip(k[:-1], k[1:]) if b - a == 3600 and c[b] != c[a]]
    # drop flat (closed-book) hours: exact-zero returns
    return float(np.std(r) * 1e4), len(r)

SD = {}
for s, t in SER.items():
    SD[s] = hourly_sd_bps(t)
    print("%-10s hourly sd of open (non-flat) candle returns: %.1f bps (n=%d)" % (s, *SD[s]))

print("\n=== ATM rung of the nearest daily close, by hours to close: half-spread, fee, depth (frames, all hours of day)")
buckets = [(0, 3), (3, 6), (6, 12), (12, 18), (18, 24), (24, 48)]
cost = {}
for s in SER:
    A = np.array(atm[s]) if atm[s] else np.zeros((0, 7))
    print("%s: %d frames with an ATM rung (|mid-0.5|<=0.15)" % (s, len(A)))
    for lo, hi in buckets:
        sel = A[(A[:, 1] >= lo) & (A[:, 1] < hi)] if len(A) else A
        if len(sel) < 3:
            continue
        mid = (sel[:, 2] + sel[:, 3]) / 2
        hs = (sel[:, 3] - sel[:, 2]) / 2
        fee = np.array([fee_c(a) for a in sel[:, 3]])
        c = hs + fee                 # dollars per contract to buy at the ask, vs mid, hold to settlement
        cost[(s, lo, hi)] = (np.median(c), np.median(hs), np.median(fee), np.median(sel[:, 5]), np.median(sel[:, 6]), len(sel))
        print("   h %2d-%2d: n %3d  spread median %.3f  half %.3f  fee %.4f  cost/contract %.4f  ask size median %6.0f  bid size median %6.0f  vol24 median %7.0f" % (
            lo, hi, len(sel), np.median(sel[:, 3] - sel[:, 2]), np.median(hs), np.median(fee), np.median(c), np.median(sel[:, 5]), np.median(sel[:, 4]), np.median(sel[:, 6])))

print("\n=== wall of each wrapper, in bps of RATIO reversion that must be earned just to break even")
spreads = {}
for t in ("KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP"):
    v = [r[3] / r[1] * 1e4 for r in bars[t] if len(r) > 4 and r[4] == 1 and r[3] is not None and r[1]]
    spreads[t] = float(np.median(v))
    print("%s median open spread %.2f bps (30-min bars, n=%d)" % (t, spreads[t], len(v)))
for a, b, ta, tb in (("KXGOLDD", "KXSILVERD", "KXGOLDPERP", "KXSILVERPERP"), ("KXCOPPERD", "KXGOLDD", "KXCOPPERPERP", "KXGOLDPERP")):
    perp_wall = 2 * (2 * TAKER_BPS) + spreads[ta] + spreads[tb]
    print("\npair %s / %s : PERP wrapper wall = 2 legs x 2 fills x %.0f + spreads %.1f + %.1f = %.1f bps" % (a, b, TAKER_BPS, spreads[ta], spreads[tb], perp_wall))
    for lo, hi in buckets[:5]:
        ka, kb = (a, lo, hi), (b, lo, hi)
        if ka not in cost or kb not in cost:
            continue
        h = (lo + hi) / 2.0
        wall = 0.0
        parts = []
        for s, k in ((a, ka), (b, kb)):
            sd_h = SD[s][0] * math.sqrt(h)
            delta = 0.3989 / sd_h             # probability per bp of leg move (ATM digital, driftless)
            c = cost[k][0]
            parts.append("%s c %.1fc / (%.3fc per bp) = %.1f bps" % (s, c * 100, delta * 100, c / delta))
            wall += c / delta
        print("   h %2d-%2d (use h=%.1f): LADDER wrapper wall = %.1f bps   [%s]   ratio to perp wall %.2f" % (lo, hi, h, wall, "; ".join(parts), wall / perp_wall))
print("\ncapacity (median ATM ask size, contracts) at 6-18 h to close: gold %s, silver %s, copper %s" % tuple(
    "%.0f" % np.median([cost[(s, lo, hi)][3] for lo, hi in ((6, 12), (12, 18)) if (s, lo, hi) in cost] or [float('nan')]) for s in ("KXGOLDD", "KXSILVERD", "KXCOPPERD")))
