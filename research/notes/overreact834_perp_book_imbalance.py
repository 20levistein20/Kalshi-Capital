"""OVERREACT-834 / cell 1: does the perp's top-of-book size imbalance (bs vs as) predict the NEXT 30-min perp mid return?
Reads data/snaps only. Signal at frame t uses only frame t; outcome is the mid change to frame t+1 (<= 40 min later, perp open at both).
I = (bs - as)/(bs + as); microprice shift = (bid*as + ask*bs)/(bs+as) / mid - 1.  Run: python3 -I research/notes/overreact834_perp_book_imbalance.py
"""
import json, gzip, glob, math, statistics as st
fr=[]
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    s=json.load(gzip.open(f))
    if s.get('ok'): fr.append((s['ts'],s['perps']))
print('frames',len(fr))
def rank(v):
    o=sorted(range(len(v)),key=lambda i:v[i]);r=[0]*len(v)
    for k,i in enumerate(o): r[i]=k
    return r
def spear(a,b):
    ra,rb=rank(a),rank(b);n=len(a);m=(n-1)/2
    num=sum((x-m)*(y-m) for x,y in zip(ra,rb));d=math.sqrt(sum((x-m)**2 for x in ra))*math.sqrt(sum((y-m)**2 for y in rb))
    return num/d if d else 0.0
print('perp | n pairs | spearman(I, next 30m mid return) | sd of 30m return bp | median spread bp | sd of microprice shift bp | I>0.8: n, mean next ret bp | I<-0.8: n, mean next ret bp')
for n in sorted(fr[-1][1]):
    X=[];Y=[];SP=[];MP=[]
    for i in range(len(fr)-1):
        a=fr[i][1].get(n);b=fr[i+1][1].get(n)
        if not a or not b or not (a.get('open') and b.get('open')) or fr[i+1][0]-fr[i][0]>2400: continue
        try:
            ma=(a['bid']+a['ask'])/2; mb=(b['bid']+b['ask'])/2
            I=(a['bs']-a['as'])/(a['bs']+a['as'])
            micro=(a['bid']*a['as']+a['ask']*a['bs'])/(a['bs']+a['as'])
        except Exception: continue
        X.append(I);Y.append((mb/ma-1)*1e4);SP.append((a['ask']-a['bid'])/ma*1e4);MP.append((micro/ma-1)*1e4)
    if len(X)<30: print(n,len(X)); continue
    hi=[y for x,y in zip(X,Y) if x>0.8];lo=[y for x,y in zip(X,Y) if x<-0.8]
    f=lambda v:(f"{len(v):3d}, {st.mean(v):+5.1f}" if v else "  0,   nan")
    print(f"{n:18s} | {len(X):3d} | {spear(X,Y):+.3f} | {st.pstdev(Y):5.1f} | {st.median(SP):4.1f} | {st.pstdev(MP):4.2f} | {f(hi)} | {f(lo)}")
print('fee wall for any perp trade: 12 bps per fill x 2 = 24 bps round trip, before spread.')
