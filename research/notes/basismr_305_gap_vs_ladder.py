"""BASISMR-305 step 4: is the HH perp gap (mid-ref) a function of the Pyth-ladder offset (centre-ref)?  Reads basismr_305_ladder_centres.out.txt
(the printed output of basismr_305_ladder_centres.py), keeps daily-ladder (KXNATGASD) fits 0.5-26 h before the close and the monthly ladder (KXNATGASMON),
and prints the correlation and OLS slope of gap (bps) on offset (bps), pooled and by UTC day, plus first differences (frame to frame).
Usage (repo root): python3 -I research/notes/basismr_305_gap_vs_ladder.py"""
import numpy as np
rows = []
for l in open("research/notes/basismr_305_ladder_centres.out.txt").read().splitlines()[1:]:
    p = l.split()
    rows.append(dict(frame=p[0]+" "+p[1], day=p[0], ev=p[2].split("-")[0][2:], hrs=float(p[5]), off=float(p[9]) * 100, gap=float(p[10])))
def rep(name, sel):
    r = [x for x in rows if sel(x)]
    if len(r) < 10: print(name, "n", len(r)); return
    o = np.array([x["off"] for x in r]); g = np.array([x["gap"] for x in r])
    s = np.polyfit(o, g, 1)[0]
    print(f"{name:34s} n {len(r):3d}  offset mean {o.mean():8.1f} sd {o.std():6.1f} bps | gap mean {g.mean():7.1f} sd {g.std():5.1f} | corr {np.corrcoef(o,g)[0,1]:+.2f} slope {s:+.3f}")
    ds = np.diff(o); dg = np.diff(g)
    if len(ds) > 10: print(f"{'':34s} first differences: corr {np.corrcoef(ds,dg)[0,1]:+.2f}")
rep("daily ladder, 0.5-26 h to close", lambda x: x["ev"] == "KXNATGASD" and 0.5 <= x["hrs"] <= 26)
rep("monthly ladder (Dec-31 22:00Z close)", lambda x: x["ev"] == "KXNATGASMON")
rep("weekly ladder (Dec-24 close)", lambda x: x["ev"] == "KXNATGASW")
for d in sorted({x["day"][:5] for x in rows}):
    rep(f"daily ladder, day {d}", lambda x, d=d: x["ev"] == "KXNATGASD" and 0.5 <= x["hrs"] <= 26 and x["day"][:5] == d)
print("\nmonthly minus daily centre (same frame, bps of ref): the market's Pyth level for Dec-31 22:00Z against the nearest daily event")
by = {}
for x in rows: by.setdefault(x["frame"], {})[x["ev"]] = x["off"]
dd = [v["KXNATGASMON"] - v["KXNATGASD"] for v in by.values() if "KXNATGASMON" in v and "KXNATGASD" in v]
print(f"n frames {len(dd)}  mean {np.mean(dd):.1f}  min {np.min(dd):.1f}  max {np.max(dd):.1f}")
