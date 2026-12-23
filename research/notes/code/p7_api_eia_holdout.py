"""P7: out-of-sample holdout for the API -> EIA beta (weeks ending 2026-10-23 .. 2026-12-11), PM P7, 2026-12-23.
Paper research only. beta 0.79 (through-origin 0.787 OLS) was fit on weeks 2026-01-02..10-16 BEFORE these weeks were read.
Inputs are public numbers collected by two subagents (WebFetch summaries, secondary sources, no eia.gov primary page):
 EIA changes (M bbl): reported to 3 dp by investinglive/newsquawk for 7 weeks; 11-20 (+1.109) and 11-27 (+3.288) come from newsquawk
 'prev' fields. Cumulative check: 412.517 + the eight changes lands on Rigzone's stated 418.906 at 11-20 and on 422.48 at 12-11 (stated 422.5).
 API changes (M bbl): OilPrice + Trading Economics text for every week, >= 2 pages each. Disputed text (sign contradictions inside one page)
 on 11-06 and 12-11 is resolved by the majority of pages and by the EIA sign agreeing."""
import json, math
H = [  # week_end, API, EIA change
("2026-10-23", -2.031, -1.892), ("2026-10-30", -5.267, -0.865), ("2026-11-06", 9.0, 4.657), ("2026-11-13", 5.3, 3.380),
("2026-11-20", 0.126, 1.109), ("2026-11-27", -1.191, 3.288), ("2026-12-04", 2.231, 2.361), ("2026-12-11", -1.432, -2.074)]
def rmse(e): return math.sqrt(sum(x*x for x in e)/len(e))
def thru0(rows):
    b = sum(r[1]*r[2] for r in rows)/sum(r[1]**2 for r in rows); return b
print("week_end   API    EIA   err@0.79  err@0.4")
for w,a,e in H: print(f"{w} {a:6.3f} {e:6.3f} {e-0.79*a:8.3f} {e-0.4*a:8.3f}")
for lab,b in (("beta 0.79",0.79),("beta 0.40",0.40),("zero change",0.0)):
    print(f"{lab:12s} holdout RMSE {rmse([e-b*a for _,a,e in H]):.3f}  mean err {sum(e-b*a for _,a,e in H)/len(H):+.3f}")
print("holdout through-origin beta %.3f"%thru0(H))
old = [(d["week_end"], d["api"], d["eia"]) for d in json.load(open("research/notes/code/p7_api_eia_pairs.json"))]
allr = old + H
print("pooled 50 weeks through-origin beta %.3f, resid sd %.3f"%(thru0(allr), math.sqrt(sum((e-thru0(allr)*a)**2 for _,a,e in allr)/(len(allr)-1))))
n=len(H); sxx=sum(a*a for _,a,_ in H); b=thru0(H); s=math.sqrt(sum((e-b*a)**2 for _,a,e in H)/(n-1)); print("holdout beta se %.3f (n=%d, resid sd %.3f)"%(s/math.sqrt(sxx),n,s))
print("sign agreement |API|>=2: %d/%d"%(sum(a*e>0 for _,a,e in H if abs(a)>=2), sum(abs(a)>=2 for _,a,_ in H)))
print("share |err@0.79| <= 3.9: %d/%d"%(sum(abs(e-0.79*a)<=3.9 for _,a,e in H),n))
levels=[412.517]
for _,_,e in H: levels.append(levels[-1]+e)
print("cumulative levels", [round(x,3) for x in levels])
