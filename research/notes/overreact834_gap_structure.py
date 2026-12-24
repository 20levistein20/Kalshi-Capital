"""OVERREACT-834 / cell 3: structure of the ladder-centre gap g = ln(centre / perp ref) (bps) across ladders.
Centre = strike where the rung-mid interpolates through 50c (two-sided rungs, spread <= 5c, mid 2-98c); >= 1.5 h to close; perp open.
(a) sd of the 30-min change dg, with the anchor = ref and = perp mid; (b) correlation of dg between sibling ladders, raw and after
removing both perps' same-frame ref returns; (c) own reversal: dg(t+1) on dg(t); (d) does the gap LEAD the perp: next-frame ref return
on the detrended gap (gap_t minus the median of the previous 12 gaps of the same event).  No settlement outcome is used.
Run: python3 -I research/notes/overreact834_gap_structure.py
"""
import json,gzip,glob,math,collections,statistics as st
PM={'KXGOLDD':'P:KXGOLDPERP','KXSILVERD':'P:KXSILVERPERP','KXCOPPERD':'P:KXCOPPERPERP','KXBRENTD':'P:KXBRENTFUTURE','KXWTI':'P:KXWTIFUTURE','KXNATGASD':'P:KXHHGASFUTURE'}
rows=[]
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    s=json.load(gzip.open(f))
    if not s.get('ok'): continue
    ev=collections.defaultdict(list)
    for m in s['markets']:
        se=m['series']
        if se in PM and m.get('strike',{}).get('type')=='greater' and m.get('yb') is not None and m.get('ya') is not None and m['ya']>0 \
           and m['ya']-m['yb']<=0.05 and 0.02<=(m['yb']+m['ya'])/2<=0.98:
            ev[(se,m['event'],m['close'])].append((m['strike']['floor'],(m['yb']+m['ya'])/2))
    for (se,e,cl),v in ev.items():
        v.sort()
        for (k1,p1),(k2,p2) in zip(v,v[1:]):
            if p1>=0.5>=p2 and p1>p2:
                c=k1+(p1-0.5)/(p1-p2)*(k2-k1); p=s['perps'].get(PM[se])
                if p and p.get('open') and p.get('ref') and cl-s['ts']>=1.5*3600:
                    sc=10**round(math.log10(c/p['ref']))
                    rows.append((s['ts'],se,e,c,p['ref']*sc,(p['bid']+p['ask'])/2*sc))
                break
seq=collections.defaultdict(list)
for r in rows: seq[(r[1],r[2])].append(r)
for v in seq.values(): v.sort()
series=list(PM)
def consecutive(v):
    for a,b in zip(v,v[1:]):
        if b[0]-a[0]<=2400: yield a,b
DG={'ref':collections.defaultdict(dict),'mid':collections.defaultdict(dict)}; RET=collections.defaultdict(dict)
for (se,e),v in seq.items():
    for a,b in consecutive(v):
        DG['ref'][se][b[0]]=(math.log(b[3]/b[4])-math.log(a[3]/a[4]))*1e4
        DG['mid'][se][b[0]]=(math.log(b[3]/b[5])-math.log(a[3]/a[5]))*1e4
        RET[se][b[0]]=(b[4]/a[4]-1)*1e4
def corr(a,b):
    ks=sorted(set(a)&set(b)); x=[a[k] for k in ks]; y=[b[k] for k in ks]; mx,my=st.mean(x),st.mean(y)
    return sum((u-mx)*(w-my) for u,w in zip(x,y))/math.sqrt(sum((u-mx)**2 for u in x)*sum((w-my)**2 for w in y)),len(ks)
def ols(X,Y):
    k=len(X[0]); A=[[sum(r[i]*r[j] for r in X) for j in range(k)] for i in range(k)]
    def solve(rhs):
        M=[A[i]+[rhs[i]] for i in range(k)]
        for i in range(k):
            p=max(range(i,k),key=lambda r:abs(M[r][i])); M[i],M[p]=M[p],M[i]
            for r in range(k):
                if r!=i:
                    f=M[r][i]/M[i][i]; M[r]=[a-f*c for a,c in zip(M[r],M[i])]
        return [M[i][k]/M[i][i] for i in range(k)]
    beta=solve([sum(r[i]*y for r,y in zip(X,Y)) for i in range(k)])
    res=[y-sum(b*x for b,x in zip(beta,r)) for r,y in zip(X,Y)]; s2=sum(e*e for e in res)/(len(Y)-k)
    se=[math.sqrt(s2*solve([1.0 if i==j else 0.0 for i in range(k)])[j]) for j in range(k)]
    return beta,se,res
print('(a) sd of 30-min change in gap (bps): anchor=ref | anchor=perp mid   [n]')
for se in series: print(f"   {se:10s} {st.pstdev(DG['ref'][se].values()):5.1f} | {st.pstdev(DG['mid'][se].values()):5.1f}   [{len(DG['ref'][se])}]")
print('(b) sibling correlation of dg (same frame): raw | after removing own and sibling same-frame ref returns')
for a,b in (('KXBRENTD','KXWTI'),('KXGOLDD','KXSILVERD'),('KXSILVERD','KXCOPPERD'),('KXGOLDD','KXCOPPERD')):
    ks=sorted(set(DG['ref'][a])&set(DG['ref'][b])&set(RET[a])&set(RET[b]))
    X=[[1,RET[a][k],RET[b][k]] for k in ks]
    ra=dict(zip(ks,ols(X,[DG['ref'][a][k] for k in ks])[2])); rb=dict(zip(ks,ols(X,[DG['ref'][b][k] for k in ks])[2]))
    r,n=corr(DG['ref'][a],DG['ref'][b]); rr,_=corr(ra,rb)
    print(f"   {a}-{b}: raw {r:+.2f} (n={n}) | partial {rr:+.2f}   (anchor=mid raw {corr(DG['mid'][a],DG['mid'][b])[0]:+.2f})")
print('(c) own reversal: dg(t+1) = a + b * dg(t)  (b, se, n, events)')
for se in series:
    X=[];Y=[];E=set()
    for (s2,e),v in seq.items():
        if s2!=se: continue
        for a,b,c in zip(v,v[1:],v[2:]):
            if b[0]-a[0]<=2400 and c[0]-b[0]<=2400:
                g0=math.log(b[3]/b[4])-math.log(a[3]/a[4]); g1=math.log(c[3]/c[4])-math.log(b[3]/b[4]); X.append([1,g0*1e4]); Y.append(g1*1e4); E.add(e)
    b,s,_=ols(X,Y); print(f"   {se:10s} b={b[1]:+.2f} (se {s[1]:.2f}) n={len(Y)} events={len(E)}")
print('(d) lead test: next-frame perp REF return (bps) on detrended gap x_t')
for se in series:
    X=[];Y=[];E=set()
    for (s2,e),v in seq.items():
        if s2!=se: continue
        for i in range(12,len(v)-1):
            if v[i+1][0]-v[i][0]>2400: continue
            base=st.median((x[3]/x[4]-1)*1e4 for x in v[i-12:i]); X.append([1,(v[i][3]/v[i][4]-1)*1e4-base]); Y.append((v[i+1][4]/v[i][4]-1)*1e4); E.add(e)
    b,s,_=ols(X,Y); big=[(x[1],y) for x,y in zip(X,Y) if abs(x[1])>=15]
    bm=st.mean(math.copysign(1,x)*y for x,y in big) if big else float('nan')
    print(f"   {se:10s} slope {b[1]:+.2f} (se {s[1]:.2f}) n={len(Y)} events={len(E)}; |x|>=15bp: n={len(big)} signed next ref ret {bm:+.1f}bp")
