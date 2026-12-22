"""Implied retail margin of the AAA gas ladders: for each recorded frame, the margin that makes the P4-06
carry-forward model (anchor = nearest daily ladder 0.5 crossing, partial adjustment to lagged RBOB + margin)
reproduce the later weekly/monthly ladder crossing. Uses only what each frame shows (RBOB candles/refs up to the frame)."""
import json,glob,gzip,datetime,bisect,statistics,sys
from statistics import NormalDist
N=NormalDist(); probit=lambda p:N.inv_cdf(min(max(p,1e-4),1-1e-4))
UTC=datetime.timezone.utc
cand=json.load(open('data/cache/perp_candles.json'))['candles']['KXRBOBFUTURE']
frames=sorted(glob.glob('data/snaps/*/*.json.gz'))
def val(m):
    yb,ya=m.get('yb'),m.get('ya')
    if yb is not None and ya is not None: return (yb+ya)/2
    return None
def cross(rows):
    rows=sorted(rows)
    for i,(k,v) in enumerate(rows):
        if v is None or v>=0.5: continue
        if i==0 or rows[i-1][1] is None or rows[i-1][1]<0.5: return None
        ka,va=rows[i-1]; za,zb=probit(va),probit(v)
        return ka+(k-ka)*za/(za-zb)
    return None
def dts(s): # '26DEC22' -> 12:00Z
    return datetime.datetime.strptime(s,'%y%b%d').replace(hour=12,tzinfo=UTC).timestamp()
P=dict(k_up=0.05,k_down=0.022)
def carry(level,t0,t1,curve,lag,margin,kup=0.05,kdn=0.022):
    a=level; t=t0+86400
    while t<=t1+1:
        j=bisect.bisect_right(curve[0],t-lag*86400)-1
        if j<0: return None
        tgt=curve[1][j]+margin; k=kup if tgt>a else kdn; a+=k*(tgt-a); t+=86400
    return a
def solve(level,t0,t1,curve,lag,x,**kw):
    lo,hi=0.2,1.8
    for _ in range(40):
        mid=(lo+hi)/2; c=carry(level,t0,t1,curve,lag,mid,**kw)
        if c is None: return None
        if c<x: lo=mid
        else: hi=mid
    return (lo+hi)/2
out=[]
for f in frames:
    d=json.load(gzip.open(f,'rt')); ts=d['ts']
    pr=d['perps'].get('P:KXRBOBFUTURE')
    if not pr or not pr.get('ref'): continue
    bars=[(c[0]+3600,c[4]) for c in cand if c[0]+3600<=ts]  # hourly close known at end of hour
    cur_t=[b[0] for b in bars]; cur_v=[b[1] for b in bars]
    # append frames' own ref history is not available per-frame beyond candles; append live ref
    cur_t.append(ts); cur_v.append(pr['ref']/(pr.get('cs') or 1.0)*1.0 if pr['ref']>10 else pr['ref'])
    curve=(cur_t,cur_v)
    ev={}
    for m in d['markets']:
        if m.get('series') in ('KXAAAGASD','KXAAAGASW','KXAAAGASM') and m.get('status')=='active' and m.get('strike',{}).get('floor') is not None:
            ev.setdefault(m['event'],[]).append((m['strike']['floor'],val(m),m['close']))
    cx={}
    for e,rows in ev.items():
        x=cross([(k,v) for k,v,_ in rows])
        if x: cx[e]=(x,rows[0][2],dts(e.split('-')[-1]))
    D=sorted([(v[1],e,v) for e,v in cx.items() if 'AAAGASD' in e and v[1]>ts])
    if not D: continue
    _,eD,vD=D[0]
    lvl=[]; 
    for lag in (4,6,7):
        j=bisect.bisect_right(curve[0],vD[2]-lag*86400)-1
        lvl.append(round(vD[0]-curve[1][j],3) if j>=0 else None)
    row={'ts':ts,'anchor':eD,'x_anchor':round(vD[0],4),'level_margin_lag4_6_7':lvl}
    for e,v in cx.items():
        if ('AAAGASW' in e or 'AAAGASM' in e) and v[2]>vD[2]:
            for lag in (6,):
                m=solve(vD[0],vD[2],v[2],curve,lag,v[0])
                row[e.split('-')[0][-1]+e.split('-')[-1]+f'_L{lag}']=None if m is None else round(m,3)
                row['x_'+e.split('-')[-1]]=round(v[0],4)
    out.append(row)
json.dump(out,open('/tmp/claude-0/-home-claude-kalshi-capital/d08aba2b-ee7b-581b-90e5-46ef2ab4fe84/scratchpad/implied.json','w'))
print(len(out))
for r in out[::8]+[out[-1]]:
    print(datetime.datetime.fromtimestamp(r['ts'],UTC).strftime('%m-%d %H:%M'), {k:v for k,v in r.items() if k not in('ts',)})
