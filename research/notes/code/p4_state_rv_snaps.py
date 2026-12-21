"""P4 state-series RV: snaps-only parts (run from repo root, python3 this_file). Sections: CD bucket locks, TX/NJ ladder crossings vs national, TX-2.90 model-vs-quote. Read-only on data/snaps."""
# ---- cd.py
import gzip,json,glob,collections,statistics as st,math
fs=sorted(glob.glob('data/snaps/*/*.json.gz'))
ev=collections.defaultdict(lambda:collections.defaultdict(dict)) # event -> frame -> id -> m
vol={}
for i,f in enumerate(fs):
    d=json.load(gzip.open(f))
    for m in d['markets']:
        if m['series'].startswith('KXAAAGASCD'):
            ev[m['event']][i][m['id']]=m
print('CD events',len(ev))
tot=collections.Counter()
rows=[]
for e,fr in ev.items():
    for i,ms in fr.items():
        tot['eventframes']+=1
        n=len(ms)
        tot['n%d'%n]+=1
        if n==5:
            asks=[m.get('ya') for m in ms.values()]; bids=[m.get('yb') for m in ms.values()]
            if all(a is not None for a in asks):
                s=sum(asks); tot['all5ask']+=1
                if s<1.0: tot['asksum<1']+=1; rows.append((e,i,s))
            if all(b is not None for b in bids):
                s=sum(bids); tot['all5bid']+=1
                if s>1.0: tot['bidsum>1']+=1; rows.append((e,i,'bid',s))
print(tot)
print(rows[:20])
# overall liquidity: per state last frame vol24, oi, median spread
last=collections.defaultdict(list)
byser=collections.defaultdict(lambda:[0,0,0,0])
for e,fr in ev.items():
    i=max(fr)
    for m in fr[i].values():
        s=m['series']; 
        byser[s][0]+=m['vol24']; byser[s][1]+=m['oi']
        if m.get('yb') is not None and m.get('ya') is not None: byser[s][2]+=1; byser[s][3]+=m['ya']-m['yb']
print('series total (last frame of each event): vol24 sum', sum(v[0] for v in byser.values()), 'oi', sum(v[1] for v in byser.values()))
for s,v in sorted(byser.items(),key=lambda kv:-kv[1][0])[:8]: print(s,[round(x,1) for x in v])
# max vol24 per market over any frame
mx=[ (max(fr[i][k]['vol24'] for i in fr if k in fr[i]),k) for e,fr in ev.items() for k in set(k for i in fr for k in fr[i])]
mx.sort(reverse=True);print(mx[:8], 'n mkts',len(mx))
sp=[]
for e,fr in ev.items():
    for i,ms in fr.items():
        for m in ms.values():
            if m.get('yb') is not None and m.get('ya') is not None: sp.append((m['ya']-m['yb'])*100)
print('two-sided market-frames',len(sp),'median spread c',st.median(sp),'mean',st.mean(sp))

# ---- rv.py
import gzip,json,glob,collections,statistics as st,math
from statistics import NormalDist
N=NormalDist()
fs=sorted(glob.glob('data/snaps/*/*.json.gz'))
def cross(rungs):
    # rungs: list of (K,bid,ask) both-sided only; mid>0.5 -> mid<=0.5 bracket, linear in K
    r=sorted((k,(b+a)/2) for k,b,a in rungs if b is not None and a is not None and a>b)
    for (k1,p1),(k2,p2) in zip(r,r[1:]):
        if p1>=0.5>p2: return k1+(k2-k1)*(p1-0.5)/(p1-p2),(k1,p1,k2,p2)
    return None,None
def ladder(ms,ev):
    out=[]
    for m in ms:
        if m['event']==ev and m['strike'] and m['strike'].get('type')=='greater':
            out.append((m['strike']['floor'],m.get('yb'),m.get('ya')))
    return out
rows=[]
for i,f in enumerate(fs):
    d=json.load(gzip.open(f)); ms=d['markets']
    nat=ladder(ms,'K:KXAAAGASM-26DEC31'); tx=ladder(ms,'K:KXAAAGASMTX-26DEC31'); nj=ladder(ms,'K:KXAAAGASEOYNJ-26DEC31')
    cn,bn=cross(nat); ctx,_=cross(tx); cnj,bnj=cross(nj)
    # daily national Dec-21 ladder crossing (same-date cross-check, level)
    rows.append((i,f[-16:-8],cn,ctx,cnj,len(nat),len(tx),len(nj),tx))
n_nat=sum(1 for r in rows if r[2]); n_tx=sum(1 for r in rows if r[3]); n_nj=sum(1 for r in rows if r[4])
print('frames',len(rows),'national crossing available',n_nat,'TX crossing',n_tx,'NJ crossing',n_nj)
print('national M rung count per frame (min/med/max)',min(r[5] for r in rows),st.median(r[5] for r in rows),max(r[5] for r in rows))
print('TX rung count per frame',collections.Counter(r[6] for r in rows),'NJ',collections.Counter(r[7] for r in rows))
cs=[r[2] for r in rows if r[2]]
print('national crossing over frames: first %.4f last %.4f min %.4f max %.4f'%(cs[0],cs[-1],min(cs),max(cs)))
# TX 2.90 rung series
print('TX 2.90 rung (K,bid,ask) per frame:')
for r in rows:
    print(r[1],'nat%s'%(round(r[2],4) if r[2] else None),[ (k,b,a) for k,b,a in r[8]])
print('---- NJ')
sp=[]
for r in rows:
    if r[4] and r[2]:
        sp.append((r[1],r[4],r[2],(r[4]-r[2])*100))
for s in sp: print(s[0],'NJ %.4f nat %.4f spread %.2fc'%(s[1],s[2],s[3]))
v=[s[3] for s in sp]
print('NJ-nat n',len(v),'mean %.2f sd %.2f min %.2f max %.2f'%(st.mean(v),st.stdev(v),min(v),max(v)))
dv=[b-a for a,b in zip(v,v[1:])]
print('frame-to-frame d: sd %.2f maxabs %.2f'%(st.stdev(dv),max(abs(x) for x in dv)))

# ---- snapfair.py
import gzip,json,glob,math,statistics as st
from statistics import NormalDist
N=NormalDist()
fs=sorted(glob.glob('data/snaps/*/*.json.gz'))
def fee(p,q=100): return math.ceil(0.07*q*p*(1-p)*100-1e-9)/100/q
def natfn(ms):
    pts=sorted((m['strike']['floor'],(m['yb']+m['ya'])/2) for m in ms if m['event']=='K:KXAAAGASM-26DEC31' and m.get('yb') is not None and m.get('ya') is not None and m['ya']>m['yb'])
    pp=[(k,N.inv_cdf(min(max(p,0.004),0.996))) for k,p in pts if 0.02<p<0.98]
    if len(pp)<2: return None
    def z(x):
        if x<=pp[0][0]: s=(pp[1][1]-pp[0][1])/(pp[1][0]-pp[0][0]); return pp[0][1]+s*(x-pp[0][0])
        if x>=pp[-1][0]: s=(pp[-1][1]-pp[-2][1])/(pp[-1][0]-pp[-2][0]); return pp[-1][1]+s*(x-pp[-1][0])
        for (a,za),(b,zb) in zip(pp,pp[1:]):
            if a<=x<=b: return za+(zb-za)*(x-a)/(b-a)
    return lambda x:N.cdf(z(x)), pp
def fair(P,K,s,sig):
    xs=[-3+0.5*i for i in range(13)]; w=[N.pdf(x) for x in xs]; W=sum(w)
    return sum(wi*P(K-s-sig*x) for wi,x in zip(w,xs))/W
res={}
for sig in (0.0,0.04,0.07):
    nb=ns=0; n=0; best=[]; gaps=[]
    for f in fs:
        d=json.load(gzip.open(f)); ms=d['markets']
        r=natfn(ms)
        if not r: continue
        P,pp=r
        for m in ms:
            if m['event']=='K:KXAAAGASMTX-26DEC31':
                K=m['strike']['floor']; fa=fair(P,K,-0.4227,sig); b,a=m.get('yb'),m.get('ya'); n+=1
                gaps.append((fa-(b+a)/2)*100 if b is not None and a is not None else None)
                if a is not None and fa-a-fee(a)>0: nb+=1
                if b is not None and b-fa-fee(1-b)>0: ns+=1; best.append((f[-16:-8],K,round(fa,3),b,a))
    g=[x for x in gaps if x is not None]
    print('sigma',sig,'TX-2.90 frames',n,'net-positive BUY frames',nb,'net-positive SELL-YES frames',ns,'model-mid gap c: mean %.1f min %.1f max %.1f'%(st.mean(g),min(g),max(g)))
    if best: print('   sell-yes frames',best[:6])
print('--- detail sigma 0.04')
tot=0
for f in fs:
    d=json.load(gzip.open(f)); ms=d['markets']; r=natfn(ms)
    if not r: continue
    P,pp=r
    for m in ms:
        if m['event']=='K:KXAAAGASMTX-26DEC31':
            fa=fair(P,2.9,-0.4227,0.04); a=m.get('ya'); e=fa-a-fee(a) if a else None
            if e and e>0: print(f[-16:-8],'fair %.3f bid %s ask %s askdepth %s bidsz %s edge net %.3f vol24 %s'%(fa,m.get('yb'),a,m.get('yas'),m.get('ybs'),e,m['vol24'])); tot+=1
