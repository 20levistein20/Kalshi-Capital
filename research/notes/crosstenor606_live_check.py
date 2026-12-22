#!/usr/bin/env python3
"""CROSSTENOR-606 live cross-check. Quotes are hand-copied from mcp__Kalshi__get_market results (public read tool) fetched
2026-12-22 08:13:58Z (Brent T90, gold T3850) and 08:19:09Z (Brent T92, Brent LOW T80); sizes are the displayed top-of-book sizes.
Computes the same-strike package costs of crosstenor606_reflection_scan.py (A: NO touch + 2 same-side terminal, fair cost 1;
B: YES touch + 2 opposite-side terminal, fair cost 2) with the engine's fee rule at 10 touch lots / 20 terminal lots. No orders, no credentials.
Usage: python3 research/notes/crosstenor606_live_check.py"""
import math, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
from engine.fees import kalshi_fee

# (label, high?, touch bid, touch ask, term bid, term ask)   YES prices of the touch market and of the 'above K' terminal rung
Q = [
    ("Brent HIGHM T90  vs MON 89.99  (08:13:58Z)", True, 0.63, 0.73, 0.34, 0.38),
    ("Brent HIGHM T92  vs MON 91.99  (08:19:09Z)", True, 0.44, 0.54, 0.20, 0.23),
    ("Brent LOWM  T80  vs MON 79.99  (08:19:09Z)", False, 0.09, 0.17, 0.93, 0.98),
    ("Gold  HIGHM T3850 vs MON 3846.99 (08:13:58Z)", True, 0.11, 0.21, 0.05, 0.08),
]
f = lambda px, q: kalshi_fee(px, q) / 10.0  # per touch-contract (10 lots)
for lab, high, tb, ta, mb, ma in Q:
    if high:
        a = (1 - tb) + 2 * ma; af = f(1 - tb, 10) + f(ma, 20)
        b = ta + 2 * (1 - mb); bf = f(ta, 10) + f(1 - mb, 20)
        tmid = (mb + ma) / 2
    else:
        a = (1 - tb) + 2 * (1 - mb); af = f(1 - tb, 10) + f(1 - mb, 20)
        b = ta + 2 * ma; bf = f(ta, 10) + f(ma, 20)
        tmid = 1 - (mb + ma) / 2
    print("%-46s touch mid %.3f / 2x term-mid %.3f | A cost %.3f fee %.3f -> net %+.3f | B cost %.3f fee %.3f -> net %+.3f" % (
        lab, (tb + ta) / 2, 2 * tmid, a, af, 1 - a - af, b, bf, 2 - b - bf))
