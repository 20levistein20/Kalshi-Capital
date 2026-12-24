"""SPREADMR-211 first measurement (read-only; stdlib; run: python3 -I research/notes/spreadmr-211-listing-convergence.py from repo root).

PRE-DECLARED BEFORE THE FIRST NUMBER WAS PRINTED
Question: does the daily AAA ladder (KXAAAGASD / KXDIESELD) carry a STALE centre in the hours after it lists
(about 13:10Z the day before, ~15.8 h before its 04:59Z close), such that the weekly ladder (KXAAAGASW / KXDIESELW),
a different horizon on the same AAA number, predicts where the day-ahead print lands better than the daily's own listing centre?
Signal known at frame time t only:
  S0   = last PUBLISHED AAA print (date d-1; published ~09Z of d-1, i.e. before the listing frame)
  cD   = daily-ladder centre (probit-linear fit of the 0.5 crossing, rungs two-sided, spread<=0.04, mid in [0.04,0.96], >=3 rungs)
  cW   = weekly-ladder centre of the NEXT weekly event (same fit, >=3 rungs), Wdate = its date
  Wint = S0 + (cW - S0) * 1/(Wdate - (d-1))      # the weekly's drift, spread evenly over its days (linear term structure)
  gap  = Wint - cD       (cents)
Outcome: print(d) (settled bracket midpoint, 0.5c bins) - cD.
Pass bar (declared now): >=15 independent day-clusters per fuel with slope of (print-cD) on gap >= 0.5 and day-cluster bootstrap 5th pct > 0,
and median |gap| >= 0.8c (so the signal clears a ~2.3c taker wall at ~32%/c slope).
Frames before 09:30Z of d-1 are never used for event d (print d-1 unknown)."""
import csv,datetime,gzip,glob,json,collections,statistics as st
from statistics import NormalDist
N=NormalDist()
def load(n):
    r=list(csv.DictReader(open(f'research/notes/p4-aaa-history-2026-12-24/{n}_prints.csv')))
    return {datetime.date.fromisoformat(x['date']):float(x['mid'])*100 for x in r}
PR={'gas':load('gas'),'diesel':load('diesel')}
SER={'gas':('KXAAAGASD','KXAAAGASW'),'diesel':('KXDIESELD','KXDIESELW')}
def fit(rows,minn=3,maxsp=0.04):
    pts=[(k,(b+a)/2) for k,b,a in rows if b is not None and a is not None and a-b<=maxsp and 0.04<(b+a)/2<0.96]
    if len(pts)<minn: return None
    xs=[N.inv_cdf(1-m) for k,m in pts]; ys=[k for k,m in pts]
    mx=sum(xs)/len(xs); my=sum(ys)/len(ys); sxx=sum((x-mx)**2 for x in xs)
    if sxx==0: return None
    s=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sxx
    return (my-s*mx)*100,abs(s)*100,len(pts)
MON={m:i+1 for i,m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def evdate(e):
    t=e.split('-')[-1]            # '26DEC24' = yy MON dd (works past the year end)
    return datetime.date(2000+int(t[:2]),MON[t[2:5]],int(t[5:7]))
fs=sorted(glob.glob('data/snaps/*/*.json.gz'))
fr=[]
for f in fs:
    d=json.load(gzip.open(f,'rt'))
    by={}
    for m in d['markets']:
        for fu,(sd,sw) in SER.items():
            if m['series'] in(sd,sw) and m.get('strike') and m['strike'].get('floor') is not None:
                k=(fu,m['series'],m['event'])
                if k not in by: by[k]=[[],m['close']]
                by[k][0].append((m['strike']['floor'],m.get('yb'),m.get('ya')))
    fr.append((d['ts'],by))
def ts2dt(ts): return datetime.datetime.fromtimestamp(ts,datetime.timezone.utc)
rows=[]
for fu,(sd,sw) in SER.items():
    P=PR[fu]
    for ts,by in fr:
        for (f2,ser,e),(rg,close) in by.items():
            if f2!=fu or ser!=sd: continue
            d=evdate(e); prev=d-datetime.timedelta(1)
            if d not in P or prev not in P: continue
            t=ts2dt(ts)
            if t<datetime.datetime.combine(prev,datetime.time(9,30),datetime.timezone.utc): continue
            lead=(close-ts)/3600
            if lead<0.4: continue
            r=fit(rg)
            if not r: continue
            # next weekly event with date > d
            best=None
            for (f3,s3,e3),(rg3,c3) in by.items():
                if f3==fu and s3==sw and evdate(e3)>d and c3>ts:
                    if best is None or evdate(e3)<evdate(best[0]): best=(e3,rg3)
            wr=fit(best[1]) if best else None
            S0=P[prev]; pr=P[d]; cD=r[0]
            w=None; gap=None
            if wr:
                n=(evdate(best[0])-prev).days
                w=S0+(wr[0]-S0)/n; gap=w-cD
            rows.append(dict(fu=fu,e=e[-5:],d=d,ts=ts,lead=lead,cD=cD,sdD=r[1],S0=S0,pr=pr,w=w,gap=gap,wsd=wr[1] if wr else None,nW=(evdate(best[0])-prev).days if wr else None))
print('frames used:',len(rows))
print('\n== A. information arrival: |daily centre - print| by lead (cents), events whose print is published (12-21..12-23) ==')
for fu in('gas','diesel'):
    print(fu)
    for lo,hi in((14,16),(10,14),(6,10),(3,6),(1,3),(0.4,1)):
        sub=[x for x in rows if x['fu']==fu and lo<=x['lead']<hi]
        if not sub: continue
        ev=collections.defaultdict(list)
        for x in sub: ev[x['e']].append(abs(x['cD']-x['pr']))
        em={e:st.mean(v) for e,v in ev.items()}
        rw=[abs(x['S0']-x['pr']) for x in sub]
        print('  lead %4.1f-%4.1f h  frames %3d events %d  mean|cD-print| by event %s  mean %.2f | |S0-print| %.2f'%(lo,hi,len(sub),len(em),{k:round(v,2) for k,v in sorted(em.items())},st.mean(em.values()),st.mean(rw)))
print('\n== B. the signal at the first usable frame (lead 15-16 h) per event ==')
print('fu e   lead  S0    cD    cW-interp  gap(Wint-cD) | print  (print-cD)  (print-Wint)  (print-S0)  | sdD  nW')
first={}
for x in rows:
    if x['w'] is None: continue
    k=(x['fu'],x['e'])
    if k not in first or x['ts']<first[k]['ts']: first[k]=x
B=[]
for k,x in sorted(first.items()):
    print(k[0],k[1],'%5.1f %6.2f %6.2f %6.2f %+6.2f | %6.2f %+6.2f %+6.2f %+6.2f | %.2f %d'%(x['lead'],x['S0'],x['cD'],x['w'],x['gap'],x['pr'],x['pr']-x['cD'],x['pr']-x['w'],x['pr']-x['S0'],x['sdD'],x['nW']))
    B.append(x)
print('\nper fuel: n events, mean |print-cD|, mean |print-Wint|, sign(gap)==sign(print-cD):')
for fu in('gas','diesel'):
    b=[x for x in B if x['fu']==fu]
    if b: print(' ',fu,len(b),'%.2f %.2f'%(st.mean(abs(x['pr']-x['cD']) for x in b),st.mean(abs(x['pr']-x['w']) for x in b)),sum((x['gap']>0)==(x['pr']-x['cD']>0) for x in b),'/',len(b))
print('\n== C. every frame with lead >= 6 h: gap vs outcome (frames are NOT independent; 3 events per fuel) ==')
for fu in('gas','diesel'):
    s=[x for x in rows if x['fu']==fu and x['lead']>=6 and x['gap'] is not None]
    if len(s)<4: continue
    g=[x['gap'] for x in s]; y=[x['pr']-x['cD'] for x in s]
    mg,my=st.mean(g),st.mean(y); sxx=sum((a-mg)**2 for a in g)
    sl=sum((a-mg)*(b-my) for a,b in zip(g,y))/sxx if sxx else float('nan')
    print(' ',fu,'frames',len(s),'events',len({x['e'] for x in s}),'median|gap| %.2f'%st.median(abs(a) for a in g),'slope %.2f'%sl,'mean gap %+.2f mean(print-cD) %+.2f'%(mg,my))
print('\n== D. live, unscored: the D-24 event (print published ~09Z 12-24 is NOT in the repo) =='); 
for fu in('gas','diesel'):
    s=[x for x in rows if x['e']=='DEC24' and x['fu']==fu]
print('  (rows for DEC24 excluded above because P has no 12-24 print)')
