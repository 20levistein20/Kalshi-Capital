"""P2 maker-wall gross-reversion check (prereg: p2-maker-wall-2026-12-25.prereg.txt). Brent-WTI only; my own implementation.
Spike rule: step |ds| > 6*MAD of ds (centred), leak-free expanding median/MAD is NOT used (full-sample, as the replicator); 3 bars after dropped."""
import json, math, statistics as st, collections
d = json.load(open('data/cache/perp_candles.json'))['candles']
b = {int(r[0]): r[4] for r in d['KXBRENTFUTURE']}; w = {int(r[0]): r[4] for r in d['KXWTIFUTURE']}
ts = sorted(set(b) & set(w)); s = [1e4*math.log(b[t]/w[t]) for t in ts]
gap = [ (ts[i]-ts[i-1])>=24*3600 for i in range(len(ts))]
ds = [None]+[s[i]-s[i-1] for i in range(1,len(s))]
vals = [x for i,x in enumerate(ds) if x is not None and not gap[i]]
med = st.median(vals); mad = st.median(abs(x-med) for x in vals)
spike = [x is not None and not gap[i] and abs(x-med) > 6*mad for i,x in enumerate(ds)]
bad = [False]*len(ts)
for i,sp in enumerate(spike):
    if sp:
        for j in range(i, min(i+4,len(ts))): bad[j]=True
for i,g in enumerate(gap):
    if g:
        for j in range(max(0,i-3), min(i+3,len(ts))): bad[j]=True   # >=2 hourly bars each side of the weekend gap
idx = {t:i for i,t in enumerate(ts)}
def run(k,h):
    rows=[]
    for i in range(167,len(ts)):
        if bad[i]: continue
        win=s[i-167:i+1]; m=sum(win)/168; sd=st.stdev(win); dev=s[i]-m
        if abs(dev) < k*sd: continue
        j=idx.get(ts[i]+h*3600)
        if j is None or any(gap[i+1:j+1]): continue
        rows.append((ts[i], -math.copysign(1,dev)*(s[j]-s[i])))
    return rows
def clus(rows):
    g=collections.defaultdict(list)
    for t,c in rows: g[t//86400].append(c)
    n=len(rows); mu=sum(c for _,c in rows)/n
    se=math.sqrt(sum(sum(x-mu for x in v)**2 for v in g.values()))/n
    return n,len(g),mu,se
mid=(ts[167]+ts[-1])/2
print(f"MAD {mad:.2f} thr {6*mad:.1f} bp; spikes {sum(spike)}; joint bars {len(ts)}")
for k in (1,1.5,2):
    for h in (4,8,24):
        r=run(k,h)
        if not r: print(k,h,'none'); continue
        n,nc,mu,se=clus(r)
        h1=[c for t,c in r if t<mid]; h2=[c for t,c in r if t>=mid]
        f=lambda x: f"{sum(x)/len(x):.1f}({len(x)})" if x else "-"
        print(f"k={k} h={h:2d} n={n:3d} days={nc:2d} c={mu:6.1f} se={se:5.1f} lo80={mu-1.28*se:6.1f} h1={f(h1)} h2={f(h2)}")
