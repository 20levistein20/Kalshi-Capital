"""CRO post-mortem P7-01: FIFO P&L by instrument and by entry phase (before/after the 12-09 DUNE embargo reveal),
and 1 h markouts of every maker buy against the next-hour slow snapshot. Reads data/fills and data/snaps only."""
import gzip,json,glob,datetime,bisect,collections
U=lambda t: datetime.datetime.fromtimestamp(t,datetime.UTC).strftime('%m-%d %H:%M')
snaps=[]
prints=[]
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f,'rt'))
    ms=d['markets']
    if isinstance(ms,list): ms={m['id']:m for m in ms}
    row={}
    for s in ('72','77','82'):
        m=ms.get('K:KXRT-DUNE-'+s)
        if m and m.get('yb') is not None and m.get('ya') is not None: row[s]=(m['yb'],m['ya'])
    snaps.append((d['ts'],row))
ts=[s[0] for s in snaps]
rows=[json.loads(l) for f in sorted(glob.glob('data/fills/*.jsonl')) for l in open(f) if '"P7-01"' in l]
REVEAL=None
# reveal: first snapshot where 82 mid < 0.10
for t,r in snaps:
    if '82' in r and sum(r['82'])/2<0.10: REVEAL=t; break
print('first snap with 82 mid<0.10', U(REVEAL))
def mid_at(t,s,side):
    i=bisect.bisect_left(ts,t)
    if i>=len(snaps): return None
    r=snaps[i][1].get(s)
    if not r: return None
    m=sum(r)/2
    return m if side=='Y' else 1-m
# FIFO realised by inst, and phase
pos=collections.defaultdict(list); real=collections.defaultdict(float); fees=0
phase_real=collections.defaultdict(float)
mk=[]
for r in rows:
    s=r['inst'].split('-')[2].split(':')[0]; side=r['inst'][-1]
    fees+=r['fee']
    if r['side']=='buy':
        pos[r['inst']].append([r['qty'],r['px'],r['ts']])
        m1=mid_at(r['ts']+3600,s,side)
        if m1 is not None: mk.append((r['ts'],r['inst'],r['qty'],r['px'],r.get('fair'),m1, (m1-r['px'])))
    else:
        q=r['qty']
        while q>1e-9:
            lot=pos[r['inst']][0]; take=min(q,lot[0])
            pnl=take*(r['px']-lot[1]); real[r['inst']]+=pnl
            ph='pre' if lot[2]<REVEAL else 'post'
            ph+= '/liq' if r['tag']=='retired-by-pm' else ''
            phase_real[ph]+=pnl
            lot[0]-=take; q-=take
            if lot[0]<=1e-9: pos[r['inst']].pop(0)
print('realised gross by inst', {k:round(v,2) for k,v in real.items()}, 'total', round(sum(real.values()),2),'fees',round(fees,2))
print('by entry phase', {k:round(v,2) for k,v in phase_real.items()})
buys=[r for r in rows if r['side']=='buy']
print('buys',len(buys),'pre-reveal',sum(1 for r in buys if r['ts']<REVEAL),'sells',sum(1 for r in rows if r['side']=='sell' and r['tag']!='retired-by-pm'),'liq',sum(1 for r in rows if r['tag']=='retired-by-pm'))
print('pre-reveal fills', sum(1 for r in rows if r['ts']<REVEAL))
print('\n1h markout per buy (mid 1h later - px), qty-weighted:')
tot=0;tq=0;pre=[0,0];post=[0,0]
for t,i,q,px,f,m1,d in mk:
    print(U(t),i[2:],q,px,'fair',f,'mid+1h',round(m1,3),'mk',round(d,3), 'vs side fair', round(m1-(f if i.endswith(':Y') else 1-f),3) if f is not None else '')  # fair in the ledger is P(YES)
    tot+=q*d;tq+=q
    (pre if t<REVEAL else post)[0]+=q*d; (pre if t<REVEAL else post)[1]+=q
print('qty-wtd 1h markout', round(tot/tq,4), 'n',len(mk), 'pre',[round(pre[0]/max(pre[1],1),4),pre[1]],'post',[round(post[0]/max(post[1],1),4),post[1]])
import statistics
print('unweighted mean markout', round(statistics.mean(x[6] for x in mk),4), 'positives', sum(1 for x in mk if x[6]>0),'/',len(mk))
