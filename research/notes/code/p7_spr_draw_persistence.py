"""P7 SPR weekly draw persistence (stdlib, deterministic, no network). Levels in million bbl, EIA WPSR Table 1
'Crude Oil in SPR' as read by a subagent from EIA tables / first-print PDFs (research/notes/p7-spr-draw-series-2026-12-23.md).
12-18 is Reuters-via-BOE-Report's DOE Monday figure (259.4), NOT yet an EIA print (EIA prints 12-23 15:30Z)."""
import statistics as st
L=[("08-21",289.726),("08-28",286.604),("09-04",285.360),("09-11",284.957),("09-18",284.552),("09-25",283.767),
   ("10-02",282.983),("10-09",282.983),("10-16",282.683),("10-23",282.583),("10-30",282.184),("11-06",279.535),
   ("11-13",276.361),("11-20",273.465),("11-27",270.458),("12-04",267.072),("12-11",263.108),("12-18",259.4)]
d=[(L[i][0],round(L[i-1][1]-L[i][1],3)) for i in range(1,len(L))]
print("weekly draws:",d)
dd=[(d[i][0],round(d[i][1]-d[i-1][1],3)) for i in range(1,len(d))]
print("change of draw:",dd)
def stats(name,xs):
    v=[x for _,x in xs]; print(f"{name}: n={len(v)} mean|d|={st.mean(abs(x) for x in v):.3f} sd={st.pstdev(v):.3f} max|d|={max(abs(x) for x in v):.3f}")
stats("all weeks",dd)
reg=[x for x in dd if x[0]>="11-13"]
stats("since 11-06 regime (11-13..12-18)",reg)
stats("before regime (09-04..11-06)",[x for x in dd if x[0]<"11-13"])
big=[x for x in dd if abs(x[1])>1.0]
print("|change of draw|>1.0 weeks:",big)
last6=dd[-6:]; print("704 kill test (3 of last 6 weeks >1.0):",sum(abs(x)>1.0 for _,x in last6),"of 6 ->", "NOT fired" if sum(abs(x)>1.0 for _,x in last6)<3 else "FIRED")
# knife-edge scoring: persistence level for week ending 12-18 from 12-11
lvl_persist=round(263.108-3.964,3); print("persistence level 12-18:",lvl_persist,"actual (DOE Mon):",259.4)
for K in (258,259,260,261): print(f"T{K}: above? {259.4>K}")
# What sd of the draw would the pre-Monday coin-flip (0.50-0.60) imply? P(draw>=4.05)=0.45 at mu 3.964 -> sd:
from math import erf,sqrt
def cdf(z): return 0.5*(1+erf(z/sqrt(2)))
for s in (0.3,0.4,0.5,0.8): print(f"P(draw>=4.05 | mu 3.964, sd {s}) = {1-cdf((4.05-3.964)/s):.3f}")
