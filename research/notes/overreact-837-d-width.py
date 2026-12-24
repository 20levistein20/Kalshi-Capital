"""OVERREACT-837 step 3: is the AAA day-ahead ladder's stated width honest at long lead?
For every settled KXAAAGASD / KXDIESELD event in data/snaps (target = the settled print's bracket midpoint, from
research/notes/p4-aaa-history-2026-12-24/*.csv; the signal frames are all earlier than the close, the print is never an input),
fit a probit (centre c_t, sd s_t) to the two-sided rungs of each 30-min frame (>=3 rungs, mid .04-.96, spread<=4c), then
z_t = (print - c_t)/s_t.  If the width is honest, E[z^2] ~ 1 at every lead. Report by lead bin, one number per EVENT
(a ladder's frames are one subject): mean z^2 per event, and the pooled 'excess width' sqrt(mean z^2).
Also: P(|print-c_t| <= half-bracket) vs the ladder's own mass in the same interval (calibration of the body).
python3 -I research/notes/overreact-837-d-width.py"""
import csv,datetime,json,gzip,glob,collections,statistics as st,math
from statistics import NormalDist
N=NormalDist()
def prints(n):
    r=list(csv.DictReader(open(f'research/notes/p4-aaa-history-2026-12-24/{n}_prints.csv')))
    return {datetime.date.fromisoformat(x['date']):(float(x['lo']),float(x['hi'])) for x in r}
PR={'KXAAAGASD':prints('gas'),'KXDIESELD':prints('diesel')}
fs=sorted(glob.glob('data/snaps/*/*.json.gz'))
ev=collections.defaultdict(lambda:collections.defaultdict(list))
for f in fs:
    d=json.load(gzip.open(f,'rt'))
    for m in d['markets']:
        if m['series'] in PR and m.get('yb') is not None and m.get('ya') is not None and m.get('strike'):
            ev[(m['series'],m['event'])][d['ts']].append((m['strike']['floor'],(m['yb']+m['ya'])/2,m['ya']-m['yb'],m['close']))
def fit(rows):
    pts=[(k,mid) for k,mid,sp,_ in rows if 0.04<mid<0.96 and sp<=0.04]
    if len(pts)<3: return None
    xs=[N.inv_cdf(1-m) for k,m in pts]; ys=[k for k,m in pts]
    mx=sum(xs)/len(xs); my=sum(ys)/len(ys); sxx=sum((x-mx)**2 for x in xs)
    if sxx==0: return None
    s=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sxx
    if s<=0: return None
    return (my-s*mx)*100,s*100
bins=[(12,20),(8,12),(4,8),(1,4)]
res=collections.defaultdict(lambda:collections.defaultdict(list))  # bin -> event -> [z2]
rows=[]
for (ser,e),fr in sorted(ev.items()):
    ds=datetime.date(2026,12,int(e[-2:]))
    if ds not in PR[ser]: continue
    lo,hi=PR[ser][ds]; y=(lo+hi)/2*100
    close=list(fr.values())[0][0][3]
    for ts in sorted(fr):
        lead=(close-ts)/3600
        r=fit(fr[ts])
        if not r: continue
        c,s=r; s=max(s,0.15)  # floor the fitted sd at 0.15c (3-rung fits can collapse)
        z=(y-c)/s
        for b in bins:
            if b[0]<=lead<b[1]: res[b][(ser,ds)].append(z*z)
        rows.append((ser,ds,lead,c,s,y,z))
print('events with a settled print and >=1 fitted frame:',sorted({(a,str(b)) for a,b,*_ in rows}))
for b in bins:
    pe={k:st.mean(v) for k,v in res[b].items()}
    if not pe: print(b,'none'); continue
    print('lead %2d-%2dh: events %d  per-event mean z^2: %s  | mean over events %.2f  => width understated by x%.2f ; frames %d'%(b[0],b[1],len(pe),
      {f'{k[0][2:5]}{k[1].day}':round(v,1) for k,v in pe.items()},st.mean(pe.values()),math.sqrt(st.mean(pe.values())),sum(len(v) for v in res[b].values())))
# print abs error vs stated sd at the first frame >=12h and the last frame >=8h
print()
for (ser,e),fr in sorted(ev.items()):
    ds=datetime.date(2026,12,int(e[-2:]))
    rr=[r for r in rows if r[0]==ser and r[1]==ds]
    if rr:
        a=[r for r in rr if r[2]>=12]; b=[r for r in rr if 4<=r[2]<8]
        f=lambda L: ('lead %.1fh c=%.2f s=%.2fc err=%+.2fc z=%+.1f'%(L[0][2],L[0][3],L[0][4],L[0][5]-L[0][3],L[0][6])) if L else 'n/a'
        print(ser[2:5],ds,'>=12h first:',f(a),'| 4-8h first:',f(b))
