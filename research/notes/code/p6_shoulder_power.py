#!/usr/bin/env python3
"""How many close days would it take?  Day-level sd of the gold+silver NO 10-25 cell (cell.py's scoring) and the number of
independent close days for t = 2 (and 3) at the realised mean, at the drift-free symmetric part, and at half the realised
mean.  n = (t * sd / mean)^2.  Read-only.  Run: python3 -I research/notes/code/p6_shoulder_power.py"""
import importlib.util, statistics, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("a1", Path(__file__).resolve().parent / "p6_shoulder_drift_audit.py")
a = importlib.util.module_from_spec(spec); sys.modules["a1"] = a; spec.loader.exec_module(a)
cell, panel = a.cell, a.panel
res = cell.binary(panel.outcomes(a.DATA))
h = cell.collect(panel.history_frames(a.DATA), res, list(a.MAIN), {"main": a.WINDOW})["main"]
mc = [e for e in a.build(h, a.BAND, "no") if e["series"] in a.MAIN]
days = [v for _, v in a.day_means(mc)]
sd, mean, n = statistics.stdev(days), statistics.fmean(days), len(days)
print(f"days {n}, mean {mean:+.2f}c, sd {sd:.1f}c a day, t {mean/(sd/n**0.5):.2f}")
print(f"typical winning day {statistics.median([d for d in days if d > 0]):+.1f}c, losing days {sorted(round(d,1) for d in days if d < 0)}")
for label, m in (("realised mean", mean), ("half of it (drift share removed)", mean / 2), ("2.3c (the symmetric part net of costs, i.e. S 4.2 - 1.9)", 2.3)):
    for t in (2.0, 3.0):
        print(f"  mean {m:+.2f}c ({label}): independent close days for t={t:g}: {(t*sd/m)**2:.0f}")
