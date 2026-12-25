#!/usr/bin/env python3
"""Independent check of the optimiser in p8-hist-blindfit-2026-12-25.py: for every fitted (event, H) rebuild the rung set from the
same frame and compare the SSE of the reported (c, s) with a coarse-to-fine brute-force grid over (c, ln s). Read-only."""
import csv, importlib.util, sys, math, collections
import numpy as np
from scipy.stats import norm
spec = importlib.util.spec_from_file_location("bf", "/home/claude/kalshi-capital/research/notes/p8-hist-blindfit-2026-12-25.py")
bf = importlib.util.module_from_spec(spec); spec.loader.exec_module(bf)
hm, pr, ev, frames = bf.load()
rows = list(csv.DictReader(open("/home/claude/kalshi-capital/research/notes/p8-hist-blindfit-2026-12-25-events.csv")))
worse = []; n = 0
for r in rows:
    t = float(r["frame_ts"]); recs = frames[t][r["event"]]
    ok = sorted((float(m["strike"]["floor"]), (m["yb"] + m["ya"]) / 2) for m in recs
                if m["strike"]["type"] == "greater" and m.get("yb") and m.get("ya") and m["ya"] > m["yb"] > 0 and 0.03 < (m["yb"] + m["ya"]) / 2 < 0.97)
    K = np.array([a for a, _ in ok]); y = np.array([b for _, b in ok]); assert len(K) == int(r["nrung"])
    sse = lambda c, s: float(((y - norm.cdf((c - K) / s)) ** 2).sum())
    c0, s0 = float(r["c"]), float(r["s"]); best = sse(c0, s0)
    rng = float(np.ptp(K)) or 1.0
    c_c, s_c = c0, s0; span_c, span_s = 3 * rng, 3.0
    gb = (np.inf, None)
    cs = np.linspace(K.min() - rng, K.max() + rng, 81); ss = np.exp(np.linspace(math.log(rng / 200), math.log(rng * 3), 81))
    for c in cs:
        for s in ss:
            v = sse(c, s)
            if v < gb[0]: gb = (v, (c, s))
    for _ in range(4):                       # refine around the grid best
        c1, s1 = gb[1]; cs = np.linspace(c1 - rng / 20, c1 + rng / 20, 41); ss = s1 * np.exp(np.linspace(-0.2, 0.2, 41))
        for c in cs:
            for s in ss:
                v = sse(c, s)
                if v < gb[0]: gb = (v, (c, s))
        rng /= 4
    n += 1
    if gb[0] < best - 1e-9: worse.append((r["event"], r["H"], best, gb[0]))
print("fits checked", n, "; fits where brute force found a lower SSE by >1e-9:", len(worse))
for w in worse[:20]: print(w)
