#!/usr/bin/env python3
"""OVERREACT-827 part 1: realised variance multiple of the 08:30 ET (13:30Z in EST) US-data hour on the commodity perps.
Read-only: data/cache/perp_candles.json (hourly [ts,o,h,l,c,v], 30 days). Release dates (BLS schedule page, opened):
NFP Fri 2026-12-04, CPI Thu 2026-12-10, PPI Tue 2026-12-15 (all 08:30 ET). Tier-1 = NFP, CPI. PPI reported separately.
Run: python3 -I research/notes/overreact_827_release_hour.py
"""
import json, os, math, datetime, random, statistics as st
R = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
C = json.load(open(f'{R}/data/cache/perp_candles.json'))['candles']
U = datetime.timezone.utc
P = ['KXGOLDPERP','KXSILVERPERP','KXPLATINUMPERP','KXPALLADIUMPERP','KXCOPPERPERP','KXALUMINUMPERP','KXWTIFUTURE','KXBRENTFUTURE']
REL = {'NFP':'2026-12-04','CPI':'2026-12-10','PPI':'2026-12-15'}
def dt(ts): return datetime.datetime.fromtimestamp(ts,U)
random.seed(827)
res = {}
for p in P:
    rows = C[p]
    # close-to-close log returns keyed by hour start ts, only where consecutive hours exist and candle not flat (h==l)
    ret = {}
    for i in range(1,len(rows)):
        if rows[i][0]-rows[i-1][0]==3600 and rows[i][2]>rows[i][3]:
            ret[rows[i][0]] = math.log(rows[i][4]/rows[i-1][4])
    # baseline sd per hour-of-day is too thin (n~20) so use robust sd of all open weekday hours 12-20Z excluding release days
    reldays = set(REL.values())
    base = [v for t,v in ret.items() if dt(t).weekday()<5 and 12<=dt(t).hour<=20 and dt(t).strftime('%Y-%m-%d') not in reldays]
    sd = st.pstdev(base)
    out = {}
    for name,d in REL.items():
        t = datetime.datetime.strptime(d+' 13',"%Y-%m-%d %H").replace(tzinfo=U).timestamp()  # candle 13:00-14:00Z holds 13:30Z print
        out[name] = (ret.get(t), ret.get(t)/sd if t in ret else None)
    # same-hour controls: 13Z candle on non-release weekdays
    ctrl = [v/sd for t,v in ret.items() if dt(t).hour==13 and dt(t).weekday()<5 and dt(t).strftime('%Y-%m-%d') not in reldays]
    res[p] = (sd, out, ctrl, len(base))
    print(f"{p:16s} sd(12-20Z hrs,n={len(base)})={sd*1e4:6.1f}bp  " + '  '.join(f"{n}: {o[0]*1e4:+7.1f}bp z={o[1]:+5.2f}" if o[0] is not None else f"{n}: NA" for n,o in out.items()) + f"  ctrl13Z n={len(ctrl)} rms z={math.sqrt(sum(x*x for x in ctrl)/len(ctrl)):.2f}")
# pooled: variance multiple of the release hour for tier1 (NFP,CPI) across 8 perps; day-cluster bootstrap and permutation vs control 13Z days
def pooled(names):
    zs=[]
    for p in P:
        for n in names:
            if res[p][1][n][1] is not None: zs.append((n,p,res[p][1][n][1]))
    return zs
for names in (['NFP','CPI'],['NFP','CPI','PPI'],['NFP'],['CPI'],['PPI']):
    zs = pooled(names)
    m2 = sum(z*z for _,_,z in zs)/len(zs)
    # control: same statistic for random non-release weekday 13Z days (pairs of days, same count of days), pooled over perps
    days = {}
    for p in P:
        # rebuild control by day
        pass
    print('release set',names,'n perp-events',len(zs),'mean z^2 (variance multiple of the 12-20Z hour) =',round(m2,2),' rms z=',round(math.sqrt(m2),2))
# permutation: day-level. build z^2 per (day, perp) for all weekdays at 13Z; draw len(names) random days, average over perps
allz = {}
for p in P:
    rows=C[p]; sd=res[p][0]
    prev=None
    for i in range(1,len(rows)):
        t=rows[i][0]
        if rows[i][0]-rows[i-1][0]==3600 and rows[i][2]>rows[i][3] and dt(t).hour==13 and dt(t).weekday()<5:
            day=dt(t).strftime('%Y-%m-%d'); allz.setdefault(day,{})[p]=(math.log(rows[i][4]/rows[i-1][4])/sd)**2
days=sorted(allz); print('weekday 13Z days with data:',len(days))
def dayscore(d): 
    v=list(allz[d].values()); return sum(v)/len(v)
for names in (['NFP','CPI'],['NFP','CPI','PPI']):
    obs=sum(dayscore(REL[n]) for n in names)/len(names)
    others=[d for d in days if d not in REL.values()]
    cnt=0; N=20000
    for _ in range(N):
        s=random.sample(days,len(names)); 
        if sum(dayscore(d) for d in s)/len(names)>=obs: cnt+=1
    print('perm',names,'obs day-mean z^2=%.2f'%obs,'p(any %d of %d days >= obs)=%.3f'%(len(names),len(days),cnt/N),'| other-days mean z^2=%.2f'%(sum(dayscore(d) for d in others)/len(others)))
for d in days: print(d, round(dayscore(d),2), [k for k,v in REL.items() if v==d])
# upper bound on the release-day variance multiple: day-level scores of the 18 ordinary days, bootstrap of release-day mean
oth=[dayscore(d) for d in days if d not in REL.values()]
print('ordinary days: n=%d mean z^2=%.2f sd=%.2f'%(len(oth),st.mean(oth),st.pstdev(oth)))
rel2=[dayscore(REL[n]) for n in ('NFP','CPI')]
bs=sorted(sum(random.choice(rel2) for _ in range(2))/2 for _ in range(20000))
print('release days NFP,CPI day scores',[round(x,2) for x in rel2],'bootstrap 90%% interval of mean (n=2, wide by construction): [%.2f, %.2f]'%(bs[1000],bs[19000]))
print('ratio release/ordinary = %.2f (NFP+CPI), %.2f (with PPI)'%(st.mean(rel2)/st.mean(oth), st.mean([dayscore(REL[n]) for n in REL])/st.mean(oth)))
