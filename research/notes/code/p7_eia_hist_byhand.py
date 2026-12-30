#!/usr/bin/env python3
"""P7 KXEIACRUDEW history study: ONE WEEK RECOMPUTED BY HAND from the raw panel files, not through engine.panel (pre-registration section 4).
Week chosen by the pre-registered rule (earliest week with a ledger print and a fit at 24 h in p7_eia_hist_centre.out.txt): KXEIACRUDEW-26OCT07.
Reads data/meta/panel/history/markets.jsonl and candles/<close day>.jsonl directly; fit with a DIFFERENT optimiser (scipy least_squares from a grid of starts,
then a fine local grid) against the same objective; compares to the script's grid fit (mean 428.80, sd 5.8, err -4.70, z -0.81). Run: python3 -I p7_eia_hist_byhand.py"""
import json
import math
import time
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parents[3]
H = ROOT / "data/meta/panel/history"
EV = "K:KXEIACRUDEW-26OCT07"
rungs = {}
for ln in open(H / "markets.jsonl"):
    r = json.loads(ln)
    if r["id"].startswith(EV + "-T"):
        rungs[r["id"]] = r
close = {r["m"]["close"] for r in rungs.values()}
assert len(close) == 1
close = close.pop()
day = time.strftime("%Y-%m-%d", time.gmtime(close))
print(f"event {EV}: {len(rungs)} rungs settled on file; close field {time.strftime('%Y-%m-%d %H:%M:%SZ', time.gmtime(close))} (candle file {day}.jsonl)")
print("print v:", sorted({r.get("v") for r in rungs.values()}), " YES results:", {r["id"].rsplit('-T', 1)[1]: r["res"] for r in sorted(rungs.values(), key=lambda r: r["m"]["strike"]["floor"])})
cand = {}
for ln in open(H / "candles" / f"{day}.jsonl"):
    r = json.loads(ln)
    if r["id"] in rungs:
        cand[r["id"]] = r["c"]
cut = close - 24 * 3600
frame_ts = max(row[0] for c in cand.values() for row in c if row[0] <= cut)
print(f"newest candle hour-end <= close - 24 h: {time.strftime('%m-%d %H:%MZ', time.gmtime(frame_ts))}  (time to close {(close - frame_ts) / 3600:.2f} h)")
pts = []
for i, c in sorted(cand.items(), key=lambda kv: rungs[kv[0]]["m"]["strike"]["floor"]):
    rows = [row for row in c if row[0] == frame_ts]
    if not rows:
        print(f"  {i.rsplit('-T', 1)[1]}: no candle row at that hour")
        continue
    _, yb, ya = rows[0][:3]
    k = rungs[i]["m"]["strike"]["floor"]
    sp = ya - yb
    mid = (yb + ya) / 2
    ok = sp <= 0.12 + 1e-9
    print(f"  T{k:.0f}: bid {yb} ask {ya} mid {mid:.3f} spread {sp:.2f} {'usable' if ok else 'dropped (spread > 0.12)'}")
    if ok:
        pts.append((k, mid))
print(f"usable rungs {len(pts)} (script reported 9)")
ks = np.array([p[0] for p in pts])
ms = np.array([p[1] for p in pts])


def resid(x):
    mu, sd = x
    return 1.0 - 0.5 * (1.0 + np.vectorize(math.erf)((ks - mu) / (sd * math.sqrt(2.0)))) - ms


best = None
for mu0 in range(405, 450, 5):
    for sd0 in (1.0, 3.0, 6.0, 10.0):
        r = least_squares(resid, [mu0, sd0], bounds=([400, 0.3], [460, 12]))
        if best is None or r.cost < best.cost:
            best = r
mu, sd = best.x
print(f"scipy least_squares (multi-start): mean {mu:.3f} sd {sd:.3f} rss {2 * best.cost:.5f}")
g = min(((float(np.sum(resid([m, s]) ** 2)), m, s) for m in np.arange(mu - 1, mu + 1, 0.01) for s in np.arange(max(0.3, sd - 1), sd + 1, 0.01)))
print(f"fine local grid (0.01): mean {g[1]:.2f} sd {g[2]:.2f} rss {g[0]:.5f}")
L = sorted({r.get("v") for r in rungs.values()})[0]
print(f"print {L}: err {L - mu:+.2f}  z {(L - mu) / sd:+.2f}   (script grid fit: mean 428.80 sd 5.8, err -4.70, z -0.81; grid steps .05 / .1)")
bad = abs(mu - 428.80) > 0.1 or abs(sd - 5.8) > 0.15
print("AGREES with the script's fit within its grid step" if not bad else "!!! DISAGREES with the script's fit")
