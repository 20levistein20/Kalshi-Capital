import sys, pickle, json, math, datetime, statistics as st, bisect
ROOT="/home/claude/kalshi-capital"; sys.path.insert(0,ROOT); sys.path.insert(0,ROOT+"/scripts")
import backtest as bt
from engine.model import wrap, Obj
from engine.sdk import norm_cdf, norm_ppf
from strategies.p5_path.p5_aaa_path import AAAPathParity as A
S=__import__("os").environ.get("P5_SCRATCH", "/tmp/p5_scratch")
a=object.__new__(A); a.p=Obj(A.PARAMS)
END=A.tday("K:X-26DEC31-1")
snaps=bt.ledger_snaps(ROOT+"/data",30)
class C: pass
res=[]   # per frame, per und, per side
for s in snaps:
    c=C(); c.markets=[wrap(m) for m in s["markets"]]
    for und,(tser,_) in A.UND.items():
        rungs,notes=a.terminal(c,tser,END)
        rec={"ts":s["ts"],"und":und,"n_rungs":len(rungs),"errs":{}}
        for side in ("a","b"):
            pts=A.curve(rungs,side)
            rec["n_"+side]=len(pts)
            e=[]
            for i in range(1,len(pts)-1):
                (k0,z0),(k1,z1)=pts[i-1],pts[i+1]
                k,z=pts[i]
                zh=z0+(z1-z0)*(k-k0)/(k1-k0)
                e.append((k,abs(norm_cdf(zh)-norm_cdf(z)), abs(norm_cdf(zh)-norm_cdf(z))))
            rec["errs"][side]=[(k,x) for k,x,_ in e]
            rec["pts_"+side]=pts
        # mid curve LOO (raw rungs, mid prob, no de-dup)
        mids=[(K,0.5*(yb+ya)) for K,yb,ya in rungs]
        em=[]
        for i in range(1,len(mids)-1):
            (k0,p0),(k1,p1),(k,p)=mids[i-1],mids[i+1],mids[i]
            z0,z1=norm_ppf(min(.995,max(.005,1-p0))),norm_ppf(min(.995,max(.005,1-p1)))
            zh=z0+(z1-z0)*(k-k0)/(k1-k0)
            em.append(abs((1-norm_cdf(zh))-p))
        rec["mid_errs"]=em
        res.append(rec)
pickle.dump(res,open(S+"/loo.pkl","wb"))
def summ(xs):
    xs=sorted(xs)
    if not xs: return None
    return {"n":len(xs),"mean":round(sum(xs)/len(xs),4),"median":round(xs[len(xs)//2],4),"p90":round(xs[int(.9*(len(xs)-1))],4)}
for und in ("gas","dsl"):
    rs=[r for r in res if r["und"]==und]
    allx=[x for r in rs for sd in "ab" for _,x in r["errs"][sd]]
    midx=[x for r in rs for x in r["mid_errs"]]
    fr_with=sum(1 for r in rs if any(r["errs"][sd] for sd in "ab"))
    print(und,"frames",len(rs),"frames with>=1 interior anchor",fr_with,"curve-LOO(bid+ask)",summ(allx),"mid-LOO",summ(midx))
    for half in ("in","out"):
        pass
