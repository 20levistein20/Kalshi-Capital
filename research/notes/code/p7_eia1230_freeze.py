"""P7 pre-registration for the 2026-12-30 EIA weekly commercial crude print (KXEIACRUDEW-26DEC30).
Reads only the LAST recorded frame (ladder at freeze time); writes nothing but stdout. Run: python3 -I this.py
Model M0 (frozen now): level = 423.309 (12-23 print, p7-eia-spr-scored note) + b*(API_12-29 - 0) with b in {0.40, 0.486, 0.76}, sd 3.9.
The test (scored after 12-30 15:30Z, by p7_eia1230_score logic below): does an API-conditioned mean beat the LADDER's own fitted mean
measured in the last frame BEFORE the print? Ladder mean/sd are fitted here by least squares on mids of P(L>K)."""
import sys, math
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel
def ncdf(x): return 0.5*(1+math.erf(x/math.sqrt(2)))
def fit(rungs):
    best=None
    for mu in [x/20 for x in range(8000,9200)]:   # 400.00..460.00 step .05
        for sd in [0.5+0.1*i for i in range(0,80)]:
            e=sum((1-ncdf((k-mu)/sd)-p)**2 for k,p in rungs)
            if best is None or e<best[0]: best=(e,mu,sd)
    return best
def ladder(frame):
    out=[]
    for r in frame['markets']:
        i=r['id']
        if 'KXEIACRUDEW-26DEC30-T' in i and r.get('yb') is not None and r.get('ya') is not None:
            out.append((float(i.split('-T')[1]), (r['yb']+r['ya'])/2, r['ya']-r['yb']))
    return sorted(out)
if __name__=='__main__':
    last=None
    for f in panel.frames(Path('data')): last=f
    import datetime
    print('frame ts', datetime.datetime.fromtimestamp(last["ts"], datetime.timezone.utc).isoformat())
    L=ladder(last)
    for k,p,s in L: print(f'  T{k}: mid {p:.3f} spread {s:.2f}')
    e,mu,sd=fit([(k,p) for k,p,_ in L])
    print(f'ladder fit: mean {mu:.2f} sd {sd:.2f} rss {e:.4f}  (n rungs {len(L)}; K means "above K", i.e. L > K)')
    prev=423.309
    print(f'previous level 423.309 -> ladder-implied change {mu-prev:+.2f} Mbbl')
    for b in (0.40,0.486,0.76):
        print(f'M0 beta {b}: mean = 423.309 + {b}*API_1229 (API enters 12-29 ~21:30Z; unconditional intercept 0 as in the 12-23 test)')
