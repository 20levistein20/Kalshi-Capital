import sys, collections, statistics, datetime as dt
sys.path.insert(0,'/home/claude/kalshi-capital')
from engine import panel
D='/home/claude/kalshi-capital/data'
firstv={}; lastv={}; meta={}; sp=collections.defaultdict(list); two=collections.Counter(); seen=collections.Counter()
daily=collections.defaultdict(lambda: collections.defaultdict(float))
prev={}
tmin=None;tmax=None
for fr in panel.frames(D):
    ts=fr['ts']; tmin=tmin or ts; tmax=ts
    day=dt.datetime.fromtimestamp(ts, dt.UTC).strftime('%m-%d')
    for m in fr['markets']:
        i=m['id']; v=m.get('vol') or 0
        s=m.get('series','')
        meta[i]=(s,m.get('event'))
        if i in prev and v>=prev[i]:
            daily[s][day]+= (v-prev[i])
        prev[i]=v
        yb=m.get('yb'); ya=m.get('ya')
        seen[s]+=1
        if yb is not None and ya is not None and ya>0 and yb>0 and ya>yb:
            two[s]+=1; sp[s].append(ya-yb)
print('span days', (tmax-tmin)/86400)
rows=[]
for s in set(x[0] for x in meta.values()):
    tot=sum(daily[s].values())
    ev=len(set(e for (ss,e) in meta.values() if ss==s))
    mk=len([1 for (ss,e) in meta.values() if ss==s])
    rows.append((tot,s,ev,mk,two[s]/max(1,seen[s]),statistics.median(sp[s]) if sp[s] else None))
rows.sort(reverse=True)
for r in rows[:45]: print(f"{r[1]:22s} vol {r[0]:12.0f} events {r[2]:4d} mkts {r[3]:5d} twosided {r[4]:.2f} medspread {r[5]}")
print('--- P7 mandate')
P7=('KXCOPPER','KXEIACRUDEW','KXSPRLVL','KXOILRIGS','KXBARRELS','KXHORMUZ','KXMAXSHIPS','KXPOWERKWH','KXERCOT','KXPAGAS','KXNDKOIL','KXMARCELLUSGAS','KXALUM')
for r in rows:
    if r[1].startswith(P7): print(f"{r[1]:22s} vol {r[0]:12.0f} events {r[2]:4d} mkts {r[3]:5d} twosided {r[4]:.2f} medspread {r[5]}")
