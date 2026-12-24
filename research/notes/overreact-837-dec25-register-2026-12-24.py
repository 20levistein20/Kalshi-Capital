"""OVERREACT-837 forward registration (Quant P8, bell E, 2026-12-24 ~21:45Z): the same probit centre fit as
overreact-837-ext-2026-12-24.py (earliest frame >= 9 h before close; rungs with mid 0.04-0.96 and spread <= 4c; >= 3
rungs; centre = intercept of strike on probit(1 - mid)) applied to the KXAAAGASD and KXDIESELD events that close on
12-25 and have NO settled rung yet. Prints the centre BEFORE the print exists, so the 12-25 point is out of sample.
Score later: error = centre - midpoint of [highest YES floor, lowest NO floor) from data/meta/settled.json or connector.
Read-only on data/. stdlib, python3 -I."""
import json,gzip,glob,collections,datetime
from statistics import NormalDist
N=NormalDist()
S=json.load(open('data/meta/settled.json'))
ev=collections.defaultdict(lambda:collections.defaultdict(list))
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f,'rt'))
    for m in d['markets']:
        if m['series'] in('KXAAAGASD','KXDIESELD') and m['event'].endswith('26DEC25') and m.get('yb') is not None and m.get('ya') is not None:
            ev[(m['series'],m['event'])][d['ts']].append((m['strike']['floor'],(m['yb']+m['ya'])/2,m['ya']-m['yb'],m['close'],m['id']))
def fit(rows):
    pts=[(k,mid) for k,mid,sp,_,_ in rows if 0.04<mid<0.96 and sp<=0.04]
    if len(pts)<3: return None
    xs=[N.inv_cdf(1-m) for k,m in pts]; ys=[k for k,m in pts]
    mx=sum(xs)/len(xs); my=sum(ys)/len(ys); sxx=sum((x-mx)**2 for x in xs)
    if sxx==0: return None
    s=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sxx; return my-s*mx,s,len(pts)
iso=lambda t:datetime.datetime.fromtimestamp(t,datetime.timezone.utc).strftime('%m-%d %H:%MZ')
print('series event close frame lead_h centre(c) sd(c) rungs settled_rungs_on_disk')
for (se,e),fr in sorted(ev.items()):
    settled=sum(1 for k in S if k.startswith(e+'-'))
    close=list(fr.values())[0][0][3]
    done=False
    for ts in sorted(fr):
        if (close-ts)/3600<9: break
        r=fit(fr[ts])
        if r:
            print(se,e[-7:],iso(close),iso(ts),'%.1f'%((close-ts)/3600),'%.2f %.2f %d'%(r[0]*100,r[1]*100,r[2]),settled)
            done=True; break
    if not done: print(se,e[-7:],iso(close),'NO QUALIFYING FRAME >= 9 h before close; frames:',len(fr),settled)

# Informational only (NOT the registered rule): the registered spread filter `sp <= 0.04` drops 4c-wide rungs whose
# float difference is 0.04000000000000001 (e.g. 0.14 - 0.10). Same fit with a 1e-9 tolerance, printed so the
# float edge is visible; the registered point above stays the one that is scored.
def fit_tol(rows):
    pts=[(k,mid) for k,mid,sp,_,_ in rows if 0.04<mid<0.96 and sp<=0.04+1e-9]
    if len(pts)<3: return None
    xs=[N.inv_cdf(1-m) for k,m in pts]; ys=[k for k,m in pts]
    mx=sum(xs)/len(xs); my=sum(ys)/len(ys); sxx=sum((x-mx)**2 for x in xs)
    if sxx==0: return None
    s=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sxx; return my-s*mx,s,len(pts)
print('informational, spread tolerance 1e-9:')
for (se,e),fr in sorted(ev.items()):
    close=list(fr.values())[0][0][3]
    for ts in sorted(fr):
        if (close-ts)/3600<9: print(se,e[-7:],'no tolerant fit either'); break
        r=fit_tol(fr[ts])
        if r: print(se,e[-7:],iso(ts),'%.1f'%((close-ts)/3600),'%.2f %.2f %d'%(r[0]*100,r[1]*100,r[2])); break
# Newest-frame ladder state (informational): implied bracket probabilities from adjacent YES mids.
newest=max(ts for fr in ev.values() for ts in fr)
print('newest frame',iso(newest))
for (se,e),fr in sorted(ev.items()):
    rows=sorted(fr.get(newest,[]))
    mids=[(k,(yb_ya)) for k,yb_ya,_,_,_ in rows]
    for (k1,m1),(k2,m2) in zip(mids,mids[1:]):
        if m1-m2>=0.10: print(se,e[-7:],'P(%.3f <= print < %.3f) ~ %.2f'%(k1,k2,m1-m2))
