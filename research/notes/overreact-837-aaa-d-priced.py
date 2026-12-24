"""OVERREACT-837 step 2: (a) half-split persistence of the weekday pattern; (b) is it priced by the KXAAAGASD ladder?
(b) For each recorded D event with a settled print, take the EARLIEST frame (>= 9 h before the 04:59Z close) whose
ladder supports a probit fit (>=3 rungs, mid 0.04-0.96, spread<=4c); compare centre with print, last print, naive forecast
(last print + trailing-7-change mean, known at the time) and a calendar-aware forecast (naive + weekday dev from
the 58-day table, in-sample so it flatters the calendar forecast). stdlib, python3 -I."""
import csv,datetime,json,gzip,glob,collections,statistics as st
from statistics import NormalDist
N=NormalDist()
def load(n):
    r=list(csv.DictReader(open(f'research/notes/p4-aaa-history-2026-12-24/{n}_prints.csv')))
    return [(datetime.date.fromisoformat(x['date']),float(x['mid'])*100) for x in r]
P=load('gas'); lvl=dict(P); dates=[d for d,_ in P]
ch={dates[i]:P[i][1]-P[i-1][1] for i in range(1,len(P))}
dev={}
for i in range(4,len(dates)-3):
    d=dates[i]; dev[d]=ch[d]-sum(ch[dates[j]] for j in range(i-3,i+4))/7
def wk(sub):
    g=collections.defaultdict(list)
    for d,v in dev.items():
        if sub(d): g[d.weekday()].append(v)
    return [st.mean(g[w]) if g[w] else float('nan') for w in range(7)]
a=wk(lambda d:d<=datetime.date(2026,11,25)); b=wk(lambda d:d>=datetime.date(2026,11,26)); allw=wk(lambda d:True)
def corr(x,y):
    mx,my=st.mean(x),st.mean(y); return sum((p-mx)*(q-my) for p,q in zip(x,y))/(sum((p-mx)**2 for p in x)*sum((q-my)**2 for q in y))**.5
print('gas weekday mean dev (c)  Mon..Sun')
print(' first half ',[round(x,2) for x in a]); print(' second half',[round(x,2) for x in b]); print(' all        ',[round(x,2) for x in allw])
print(' corr(first,second half weekday means) = %.2f (7 points; random ~0 +-0.38 sd)'%corr(a,b))
# (b)
fs=sorted(glob.glob('data/snaps/*/*.json.gz'))
ev=collections.defaultdict(lambda:collections.defaultdict(list))
for f in fs:
    d=json.load(gzip.open(f,'rt'))
    for m in d['markets']:
        if m['series']=='KXAAAGASD' and m.get('yb') is not None and m.get('ya') is not None:
            ev[m['event']][d['ts']].append((m['strike']['floor'],(m['yb']+m['ya'])/2,m['ya']-m['yb'],m['close']))
def fit(rows):
    pts=[(k,mid) for k,mid,sp,_ in rows if 0.04<mid<0.96 and sp<=0.04]
    if len(pts)<3: return None
    xs=[N.inv_cdf(1-m) for k,m in pts]; ys=[k for k,m in pts]
    mx=sum(xs)/len(xs); my=sum(ys)/len(ys); sxx=sum((x-mx)**2 for x in xs)
    if sxx==0: return None
    s=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sxx; return (my-s*mx)*100,s*100,len(pts)
print('\nevent  weekday lead_h  centre  print  last  naive  calendar-aware | err(centre-print) err(naive-print) err(cal-print)  [cents]')
for e in sorted(ev):
    ds=datetime.date(2026,12,int(e[-2:]))
    if ds not in lvl or ds-datetime.timedelta(1) not in lvl: continue
    close=list(ev[e].values())[0][0][3]
    for ts in sorted(ev[e]):
        if (close-ts)/3600<9: break
        r=fit(ev[e][ts])
        if r:
            prev=ds-datetime.timedelta(1); last=lvl[prev]
            tr=st.mean(ch[prev-datetime.timedelta(k)] for k in range(7))
            naive=last+tr; cal=naive+allw[ds.weekday()]-0  # weekday dev relative to trend
            print(e[-5:],ds.strftime('%a'),'%.1f'%((close-ts)/3600),'%.2f %.2f %.2f %.2f %.2f |'%(r[0],lvl[ds],last,naive,cal),'%+.2f %+.2f %+.2f'%(r[0]-lvl[ds],naive-lvl[ds],cal-lvl[ds]),'(sd %.2fc, %d rungs)'%(r[1],r[2]))
            break
