"""P2 quant 2026-12-23: do contract rolls put steps into the Brent-WTI spread and the cracks?
Reads only data/cache/perp_candles.json (hourly OHLC). Prints hour-to-hour spread changes
(close-to-close) with z against the robust (MAD) sd, flags the largest, and prints the window
around the two rolls that sit inside the 30-day window (Brent Jan-27 LTD 2026-11-30, WTI Jan-27 LTD 2026-12-21)."""
import json, datetime as dt, statistics as st
d=json.load(open('data/cache/perp_candles.json'))['candles']
cs={'WTI':0.01,'BRENT':0.01,'RBOB':1/42,'DSL':1/42}
def ser(t):
    return {int(r[0]):r[4] for r in d[t]}
W,B,R,D=ser('KXWTIFUTURE'),ser('KXBRENTFUTURE'),ser('KXRBOBFUTURE'),ser('KXDIESELFUTURE')
ts=sorted(set(W)&set(B))
def f(x): return dt.datetime.utcfromtimestamp(x).strftime('%m-%d %H:%MZ')
print('window',f(ts[0]),f(ts[-1]),len(ts))
def spread(t): return B[t]/0.01-W[t]/0.01
def dsl(t): return D[t]*42-W[t]/0.01
def rbb(t): return R[t]*42-W[t]/0.01
def steps(fn, tset):
    out=[]
    for a,b in zip(tset,tset[1:]):
        if b-a==3600: out.append((b,fn(b)-fn(a)))
    return out
for name,fn,tset in [('Brent-WTI',spread,ts),('diesel crack',dsl,sorted(set(W)&set(D))),('RBOB crack',rbb,sorted(set(W)&set(R)))]:
    s=steps(fn,tset); v=[x for _,x in s]
    med=st.median(v); mad=st.median([abs(x-med) for x in v])*1.4826
    print(f'\n{name}: {len(v)} 1h steps, robust sd {mad:.3f} $/bbl, plain sd {st.pstdev(v):.3f}')
    big=sorted(s,key=lambda p:-abs(p[1]))[:8]
    for t,x in big: print('  ',f(t),f'{x:+.3f}',f'z={(x-med)/mad:+.1f}')
def window(name,fn,center,tset,hh=6):
    print(f'\n{name} around {f(center)}')
    for t in tset:
        if abs(t-center)<=hh*3600: print('  ',f(t),f'{fn(t):.3f}')
sp=sorted(set(W)&set(B))
# WTI roll: LTD Mon 12-21 (3 bd before Dec 24); Pyth rolls after close -> next open Mon 12-21 ~23:00Z
window('Brent-WTI',spread,int(dt.datetime(2026,12,21,23,0,tzinfo=dt.timezone.utc).timestamp()),sp,8)
# Brent roll: LTD Mon 11-30
window('Brent-WTI',spread,int(dt.datetime(2026,11,30,23,0,tzinfo=dt.timezone.utc).timestamp()),sp,8)
