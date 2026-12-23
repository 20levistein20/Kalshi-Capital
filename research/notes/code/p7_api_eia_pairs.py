"""P7: measure beta of EIA commercial crude weekly change on the API estimate (2026-01-02 .. 2026-10-16).
Paper research only. Inputs are public: EIA WCESTUS1 weekly levels (thousand bbl, fetched 2026-12-23 from a
cached eia.gov page that ends 2026-10-16) and API weekly commercial-crude changes (million bbl) collected by
two subagents from fxstreet/tradingeconomics/oilprice/seekingalpha/Reuters pages; every row carries >=2 sources.
Nothing here is a live signal; it only replaces the judgement beta 0.4 / sd 4.0M in
research/notes/p7-eia-crude-preregistered-2026-12-23.md with a measured one."""
import json, math, sys
EIA = {  # week-ending -> commercial crude level, thousand bbl (WCESTUS1)
"2025-12-26":422888,"2026-01-02":419056,"2026-01-09":422447,"2026-01-16":426049,"2026-01-23":423754,"2026-01-30":420299,
"2026-02-06":428829,"2026-02-13":419815,"2026-02-20":435804,"2026-02-27":439279,"2026-03-06":443103,"2026-03-13":449259,
"2026-03-20":456185,"2026-03-27":461636,"2026-04-03":464717,"2026-04-10":463804,"2026-04-17":465729,"2026-04-24":459495,
"2026-05-01":457182,"2026-05-08":452876,"2026-05-15":445013,"2026-05-22":441686,"2026-05-29":433712,"2026-06-05":426485,
"2026-06-12":418222,"2026-06-19":412134,"2026-06-26":408359,"2026-07-03":411357,"2026-07-10":409665,"2026-07-17":411675,
"2026-07-24":404508,"2026-07-31":406987,"2026-08-07":424410,"2026-08-14":428815,"2026-08-21":428910,"2026-08-28":424460,
"2026-09-04":424069,"2026-09-11":423429,"2026-09-18":426398,"2026-09-25":427320,"2026-10-02":424134,"2026-10-09":415577,
"2026-10-16":412517}
API = {  # week-ending -> API change, million bbl (build +)
"2026-01-02":-2.8,"2026-01-09":5.27,"2026-01-16":3.04,"2026-01-23":-0.25,"2026-01-30":-11.1,"2026-02-06":13.4,
"2026-02-13":-0.609,"2026-02-20":11.4,"2026-02-27":5.6,"2026-03-06":-1.7,"2026-03-13":6.6,"2026-03-20":2.3,
"2026-03-27":10.263,"2026-04-03":3.719,"2026-04-10":6.1,"2026-04-17":-4.4,"2026-04-24":-1.79,"2026-05-01":-8.1,
"2026-05-08":-2.188,"2026-05-15":-9.1,"2026-05-22":-2.8,"2026-05-29":-6.75,"2026-06-05":-9.12,"2026-06-12":-8.33,
"2026-06-19":-0.765,"2026-06-26":-6.072,"2026-07-03":-0.399,"2026-07-10":-0.564,"2026-07-17":2.603,"2026-07-24":-3.296,
"2026-07-31":2.69,"2026-08-07":9.07,"2026-08-14":-0.328,"2026-08-21":4.2,"2026-08-28":-2.6,"2026-09-04":-0.3,
"2026-09-11":7.14,"2026-09-18":1.786,"2026-09-25":1.019,"2026-10-02":-2.09,"2026-10-09":-11.12,"2026-10-16":-4.93}
SIGN_DISPUTED = {"2026-07-24"}   # sources conflict on the sign of the API number (draw 3.296 used)
wk = sorted(API); keys = sorted(EIA)
rows = []
for w in wk:
    i = keys.index(w); d = (EIA[w]-EIA[keys[i-1]])/1000.0
    rows.append((w, API[w], d))
def ols(xs, ys):
    n=len(xs); mx=sum(xs)/n; my=sum(ys)/n
    sxx=sum((x-mx)**2 for x in xs); sxy=sum((x-mx)*(y-my) for x,y in zip(xs,ys))
    b=sxy/sxx; a=my-b*mx; res=[y-a-b*x for x,y in zip(xs,ys)]
    s=math.sqrt(sum(r*r for r in res)/(n-2)); se=s/math.sqrt(sxx)
    syy=sum((y-my)**2 for y in ys); r=sxy/math.sqrt(sxx*syy)
    return dict(n=n,alpha=a,beta=b,se_beta=se,resid_sd=s,corr=r)
def through0(xs, ys):
    b=sum(x*y for x,y in zip(xs,ys))/sum(x*x for x in xs); res=[y-b*x for x,y in zip(xs,ys)]
    return dict(n=len(xs),beta=b,resid_sd=math.sqrt(sum(r*r for r in res)/(len(xs)-1)))
def run(label, sel):
    xs=[r[1] for r in sel]; ys=[r[2] for r in sel]
    print(label, "OLS", {k:round(v,3) for k,v in ols(xs,ys).items()}, "| thru0", {k:round(v,3) for k,v in through0(xs,ys).items()})
print("week_end   API   EIA_change")
for r in rows: print(f"{r[0]} {r[1]:7.3f} {r[2]:8.3f}")
run("ALL 42                ", rows)
run("excl disputed sign    ", [r for r in rows if r[0] not in SIGN_DISPUTED])
run("excl 08-07 (17.4M)    ", [r for r in rows if r[0]!="2026-08-07"])
run("H1 (to 05-29)         ", [r for r in rows if r[0]<="2026-05-29"])
run("H2 (from 06-05)       ", [r for r in rows if r[0]>="2026-06-05"])
# naive pre-registered model: change = 0.4*API, sd 4.0
e=[r[2]-0.4*r[1] for r in rows]; print("pre-reg 0.4*API: rmse %.3f, mean err %.3f, share |err|<=8: %.2f, share |err|<=4: %.2f"%(math.sqrt(sum(x*x for x in e)/len(e)),sum(e)/len(e),sum(abs(x)<=8 for x in e)/len(e),sum(abs(x)<=4 for x in e)/len(e)))
# no-info baseline: change = 0
e0=[r[2] for r in rows]; print("zero-change baseline rmse %.3f"%math.sqrt(sum(x*x for x in e0)/len(e0)))
# walk-forward: beta fit on weeks before w (min 12), predict w
wf=[]; 
for k in range(12,len(rows)):
    tr=rows[:k]; b=through0([r[1] for r in tr],[r[2] for r in tr])["beta"]; wf.append(rows[k][2]-b*rows[k][1])
print("walk-forward (through-0 beta, k>=12) rmse %.3f n=%d ; zero-baseline same weeks %.3f"%(math.sqrt(sum(x*x for x in wf)/len(wf)),len(wf),math.sqrt(sum(r[2]**2 for r in rows[12:])/len(wf))))
# direction hit rate when |API|>=2
big=[r for r in rows if abs(r[1])>=2]; print("sign agreement when |API|>=2: %d/%d"%(sum(r[1]*r[2]>0 for r in big),len(big)))
json.dump([dict(week_end=a,api=b,eia=c) for a,b,c in rows],open("research/notes/code/p7_api_eia_pairs.json","w"),indent=1)
