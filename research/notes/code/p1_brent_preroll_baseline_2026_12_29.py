#!/usr/bin/env python3
"""P1 Quant, 2026-12-29 ~14:25Z. FROZEN BEFORE the 12-30 Brent expiry (G27) exists in the ledger. Read-only.

Question (pre-registered here, before the numbers below were printed):
  B = Brent perp `ref` - KXBRENTD ladder median (V1 ladder as in pods/P1/desk/gates.py: rungs with spread<=0.10, monotone,
  median = 50% quantile) at every recorded 30-min frame whose nearest open KXBRENTD close is 4-26 h away, perps live.
  Prints B by day, so the LAST 24 h before 12-30 22:00Z can be compared to the days before it (G3 uses exactly this B).
  Pairing: quote paired with the PREVIOUS frame's perp ref (perp clock rule in roles/_COMMON.md) -- frames before 12-29
  carry a perp index newer than the quotes, so same-frame pairing would look ahead; B_lag uses the previous frame's ref.
  No edge is claimed; the table is the baseline that G3 and any roll claim must beat.
  FROZEN PREDICTION (written now): the roll does not show up as a one-day step in B larger than 0.50 (about 1 sd of the
  daily changes in B below); if the 12-30 22:00Z -> 12-31 frames show |mean B day-over-day change| > 0.50 the
  'ladder on the second contract' reading (OVERREACT-812) gains weight, otherwise the constant -0.5 offset reading stays.
"""
import sys, time, statistics as st
sys.path.insert(0, ".")
import numpy as np
from engine import panel

D = "data"
START = time.mktime(time.strptime("2026-12-19", "%Y-%m-%d")) - time.timezone


def day(ts): return time.strftime("%Y-%m-%d", time.gmtime(ts))


def ladder(frame, pref):
    rows = []
    for x in frame["markets"]:
        if x["id"].startswith("K:" + pref + "-") and x.get("yb") is not None and x.get("ya") is not None \
                and (x.get("strike") or {}).get("type") == "greater" and x["ya"] - x["yb"] <= 0.10:
            rows.append((x["strike"]["floor"], (x["yb"] + x["ya"]) / 2, x["close"], x["id"].split("-")[1]))
    if not rows:
        return None
    # one event at a time: the nearest close
    c0 = min(r[2] for r in rows)
    rows = sorted(r for r in rows if r[2] == c0)
    if len(rows) < 4:
        return None
    K = np.array([r[0] for r in rows]); P = np.array([r[1] for r in rows])
    P = np.maximum.accumulate(P[::-1])[::-1]
    if not (P.min() <= 0.5 <= P.max()):
        return None
    return float(np.interp(-0.5, -P, K)), c0


def perp_ref(frame):
    for p in frame.get("perps", []) if isinstance(frame.get("perps"), list) else []:
        if p.get("id", p.get("ticker", "")).endswith("KXBRENTFUTURE") or "BRENTFUTURE" in str(p.get("id", p.get("ticker", ""))):
            return p.get("ref"), p.get("ref_ts")
    pp = frame.get("perps")
    if isinstance(pp, dict):
        for k, p in pp.items():
            if "BRENTFUTURE" in k:
                return p.get("ref"), p.get("ref_ts")
    return None, None


rows = []
prev = None
for f in panel.frames(D, start=START):
    if f.get("fine"):
        continue
    ref, rts = perp_ref(f)
    lad = ladder(f, "KXBRENTD")
    if lad and prev is not None and prev[0] is not None:
        med, close = lad
        h = (close - f["ts"]) / 3600.0
        if 4 <= h <= 26:
            unit = 0.01
            rows.append((f["ts"], h, med, prev[0] / unit if prev[0] < 5 else prev[0], ref / unit if ref and ref < 5 else ref, close))
    prev = (ref, rts)

print(f"frames used: {len(rows)}  (KXBRENTD median vs perp ref, h 4-26 before the nearest close, perp = previous frame's ref)")
by = {}
for ts, h, med, ref_lag, ref_same, close in rows:
    by.setdefault(day(ts), []).append(ref_lag - med)
print("day         n    mean B_lag   sd     (B = perp ref - ladder median, $/bbl)")
means = []
for d in sorted(by):
    v = by[d]
    m = st.mean(v); means.append(m)
    print(f"{d}  {len(v):3d}  {m:+8.3f}  {st.pstdev(v) if len(v)>1 else float('nan'):6.3f}")
if len(means) > 1:
    dd = [b - a for a, b in zip(means, means[1:])]
    print(f"day-over-day change in mean B: {', '.join(f'{x:+.2f}' for x in dd)}   sd {st.pstdev(dd):.3f}  (n {len(dd)})")
print("last 6 frames (ts, h, median, ref_lag, B_lag):")
for ts, h, med, rl, rs, c in rows[-6:]:
    print(f"  {time.strftime('%m-%d %H:%MZ', time.gmtime(ts))} h {h:5.1f} med {med:7.2f} ref_lag {rl:7.2f} B {rl-med:+.2f}")
