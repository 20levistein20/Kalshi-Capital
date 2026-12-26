#!/usr/bin/env python3 -I
"""ADDENDUM A1 (written after 2b printed n 5 Mondays with a usable sd; I had seen the 2b table and the per-event d column):
Monday vs Tue-Thu rms of (print - ladder median) at 24 h, in cents, no sd needed. 1 extra look. Imports the 2b script's helpers by re-running it quietly."""
import sys, math, random, statistics, pathlib, io, contextlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
src = (ROOT / "research/notes/p3-second-mechanism-2026-12-26.centre.py").read_text()
ns = {"__file__": str(ROOT / "research/notes/p3-second-mechanism-2026-12-26.centre.py")}
with contextlib.redirect_stdout(io.StringIO()):
    exec(compile(src, "centre", "exec"), ns)
r = ns["records"]("KXNATGASD", "h24")
mon = [x["d"] * 100 for x in r if x["wd"] == "Mon"]
oth = [x["d"] * 100 for x in r if x["wd"] in ("Tue", "Wed", "Thu")]
rms = lambda v: math.sqrt(statistics.fmean([x * x for x in v]))
print(f"Monday n {len(mon)} rms d {rms(mon):.2f}c; Tue-Thu n {len(oth)} rms d {rms(oth):.2f}c; variance ratio {rms(mon)**2/rms(oth)**2:.2f}")
random.seed(20261226); allv = mon + oth; ob = rms(mon) ** 2 / rms(oth) ** 2; c = 0
for _ in range(10000):
    random.shuffle(allv)
    if rms(allv[:len(mon)]) ** 2 / rms(allv[len(mon):]) ** 2 >= ob: c += 1
print(f"one-sided permutation p {c/10000:.3f}; Monday mean d {statistics.fmean(mon):+.2f}c, Tue-Thu mean d {statistics.fmean(oth):+.2f}c")
