"""OVERREACT-837 extension (Quant P8, 2026-12-24 17Z): scores the 12-24 AAA daily and the KXDIESELD dailies against their
settled bracket, same fit as overreact-837-aaa-d-priced.py (earliest frame >= 9 h before close, >=3 rungs with mid
0.04-0.96 and spread <= 4c, probit centre). Print bracket = [highest YES-settled floor, lowest NO-settled floor) from
data/meta/settled.json; the error is centre minus bracket midpoint (the bracket is 5 mills wide, so +-0.25c is quantisation).
Read-only on data/. stdlib, python3 -I."""
import json,gzip,glob,collections,re
from statistics import NormalDist
N=NormalDist()
S=json.load(open('data/meta/settled.json'))
def bracket(series,event):
    yes=[];no=[]
    for k,(res,_) in S.items():
        m=re.match(r'(%s)-([0-9]+[A-Z]+[0-9]+)-T?([0-9.]+)$'%series,k[2:]) if k[2:].startswith(event+'-') or False else None
        m=re.match(r'(%s)-T?([0-9.]+)$'%re.escape(event[2:]),k[2:])
        if m:(yes if res==1.0 else no).append(float(m.group(2)))
    return (max(yes),min(no)) if yes and no else None
ev=collections.defaultdict(lambda:collections.defaultdict(list))
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f,'rt'))
    for m in d['markets']:
        if m['series'] in('KXAAAGASD','KXDIESELD') and m.get('yb') is not None and m.get('ya') is not None:
            ev[(m['series'],m['event'])][d['ts']].append((m['strike']['floor'],(m['yb']+m['ya'])/2,m['ya']-m['yb'],m['close']))
def fit(rows):
    pts=[(k,mid) for k,mid,sp,_ in rows if 0.04<mid<0.96 and sp<=0.04]
    if len(pts)<3: return None
    xs=[N.inv_cdf(1-m) for k,m in pts]; ys=[k for k,m in pts]
    mx=sum(xs)/len(xs); my=sum(ys)/len(ys); sxx=sum((x-mx)**2 for x in xs)
    if sxx==0: return None
    s=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sxx; return my-s*mx,s,len(pts)
print('series event lead_h centre(c) bracket(c) mid(c) err(c) inside sd(c) rungs')
errs=[]
for (se,e),fr in sorted(ev.items()):
    b=bracket(se,e)
    if not b: continue
    close=list(fr.values())[0][0][3]
    for ts in sorted(fr):
        if (close-ts)/3600<9: break
        r=fit(fr[ts])
        if r:
            lo,hi=b[0]*100,b[1]*100; c=r[0]*100; mid=(lo+hi)/2
            print(se,e[-5:],'%.1f'%((close-ts)/3600),'%.2f [%.1f,%.1f) %.2f %+.2f %s %.2f %d'%(c,lo,hi,mid,c-mid,'Y' if lo<=c<hi else 'n',r[1]*100,r[2]))
            errs.append((se,c-mid)); break
for se in('KXAAAGASD','KXDIESELD'):
    x=[v for s,v in errs if s==se]
    if x: print(se,'n=%d mean err %+.2fc, mean |err| %.2fc'%(len(x),sum(x)/len(x),sum(abs(v) for v in x)/len(x)))
