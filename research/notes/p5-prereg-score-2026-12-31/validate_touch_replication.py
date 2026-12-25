#!/usr/bin/env python3
"""Replication of the two validation-(b) cases that were outside 1.5 SE on the first seeds (silver 45 / 2 d, WTI 85 / 1 d):
new seeds, more paths, exact one-minute monitoring, pooled with the first run's seeds (same cases as validate_touch.py).
Paper only. Output: validation_touch_replication.out.txt"""
import math, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import validate_touch as v, score_touch as st

CASES = {"silver 45 / 2 d": (42.6, 45.0, 2.0, 0.35, 400000, 102 + 0, [901, 902], 800000),   # first-run: n 400k, seed 100+k (k=3)
         "WTI 85 / 1 d": (80.5, 85.0, 1.0, 0.31, 1000000, 100, [911, 912], 1500000)}
CASES["silver 45 / 2 d"] = (42.6, 45.0, 2.0, 0.35, 400000, 103, [901, 902], 800000)
for lbl, (S, B, T, sg, n0, sd0, seeds, n) in CASES.items():
    runs = [(n0, v.mc_when(S, B, T, sg, n0, sd0, True)[0])] + [(n, v.mc_when(S, B, T, sg, n, sd, True)[0]) for sd in seeds]
    f = st.p_touch_when(S, B, T / 365.0, sg)
    st.SHIFT, c0 = 0.0, st.SHIFT
    f0 = st.p_touch_when(S, B, T / 365.0, sg)
    st.SHIFT = c0
    for k, (nn, p) in enumerate(runs):
        se = math.sqrt(p * (1 - p) / nn)
        print("%s run %d: n %d MC %.6f SE %.6f z(formula) %+.2f" % (lbl, k, nn, p, se, (f - p) / se), flush=True)
    tot = sum(nn for nn, _ in runs)
    pm = sum(nn * p for nn, p in runs) / tot
    se = math.sqrt(pm * (1 - pm) / tot)
    print("%s POOLED n %d: formula %.6f (no-shift %.6f) MC %.6f SE %.6f z(formula) %+.2f z(no-shift) %+.2f; formula/MC - 1 = %+.2f%%" % (lbl, tot, f, f0, pm, se, (f - pm) / se, (f0 - pm) / se, 100 * (f / pm - 1)), flush=True)
