#!/usr/bin/env python3
"""P1 quant: record-only forward observation of the KXBRENTD 12-28 ladder (UK substitute bank holiday for Boxing Day).
Reads one recorded frame (data/snaps/<day>/<hhmm>.json.gz), prints the ladder's implied median / IQR-sigma and the
horizon. No model, no trade, no look-ahead (the 12-28 print does not exist yet). Usage: python3 -I <this> <frame.json.gz> <event_prefix>
"""
import gzip, json, sys, time
import numpy as np
frame, pref = sys.argv[1], sys.argv[2]
j = json.load(gzip.open(frame, "rt"))
rows = []
for x in j["markets"]:
    if x["id"].startswith(pref) and x.get("yb") is not None and x.get("ya") is not None and (x.get("strike") or {}).get("type") == "greater":
        if x["ya"] - x["yb"] <= 0.10:
            rows.append((x["strike"]["floor"], (x["yb"] + x["ya"]) / 2, x["close"]))
rows.sort()
K = np.array([r[0] for r in rows]); P = np.array([r[1] for r in rows])
P = np.maximum.accumulate(P[::-1])[::-1]          # monotone non-increasing in strike (running max from the right)
close = rows[0][2]
def q(p):  # strike where P(>K) = p, linear
    return float(np.interp(-p, -P, K)) if P.min() <= p <= P.max() else float("nan")
med, q1, q3 = q(0.5), q(0.75), q(0.25)
print(f"frame {frame}  event {pref}  rungs {len(rows)}  hours to close {(close - j['ts']) / 3600:.1f}")
print(f"median {med:.2f}  q1 {q1:.2f}  q3 {q3:.2f}  sigma_IQR {(q3 - q1) / 1.349:.3f}")
print("rungs:", " ".join(f"{k:g}:{p:.3f}" for k, p in zip(K, P)))
