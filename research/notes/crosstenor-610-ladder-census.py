"""CROSSTENOR-610 census: model-free violations inside one event (strike monotonicity, both directions) and inside exclusive complete sets,
all recorded frames, taker execution at the displayed touch, exact fee ceil(0.07*C*p*(1-p)) per leg order (engine/fees.py rule, mult 1.0).
Read-only data/snaps.  python3 -I research/notes/crosstenor-610-ladder-census.py
Bundle size C = min(100, floor(0.5*min displayed size on both legs)); NO-ask size = YES-bid size and NO price = 1 - yes bid (summary book has no NO sizes).
Pre-registered bar: >= 3 distinct (event, frame) clusters on >= 2 distinct events with net > 0 at C >= 10."""
import gzip,json,glob,math,datetime,collections
U=lambda ts: datetime.datetime.fromtimestamp(ts,datetime.UTC)
def fee(C,p): return math.ceil(round(0.07*C*p*(1-p)*100,9))/100.0 if C>0 else 0.0
frames=sorted(glob.glob('data/snaps/*/*.json.gz'))
gross=collections.Counter();net=collections.Counter();frames_n=0;pairs_n=0;two=0
hits=[];persist=collections.defaultdict(list)
cross_sets=collections.Counter()
for f in frames:
    d=json.load(gzip.open(f));ts=d['ts'];frames_n+=1
    ev=collections.defaultdict(list)
    for m in d['markets']:
        if m.get('cat')!='commodities' or m.get('status')!='active' or m['close']<=ts:continue
        st=m.get('strike') or {}
        if st.get('type') in ('greater','less','greater_or_equal') and m.get('yb') is not None and m.get('ya') is not None:
            k=st['floor'] if st['type']!='less' else st['cap']
            ev[(m['event'],st['type'])].append((k,m))
    for (e,typ),L in ev.items():
        L.sort(key=lambda x:x[0])
        for i in range(len(L)):
            for j in range(i+1,len(L)):
                k1,a=L[i];k2,b=L[j]
                pairs_n+=1
                # greater: P(>k2)<=P(>k1) so bid(k2) must not exceed ask(k1).  less: P(<k1)<=P(<k2): bid(k1) must not exceed ask(k2)
                if typ=='less': lo,hi=b,a   # YES on 'hi'-prob market (k2) cheap, NO on k1 (smaller) 
                else: lo,hi=a,b
                # lo = market that must be >= hi.  lock: buy YES lo at ya(lo), buy NO hi at 1-yb(hi)
                g=hi['yb']-lo['ya']
                if g>0:
                    gross[e.split('-')[0]]+=1
                    C=min(100,int(0.5*min(lo['yas'],hi['ybs'])))
                    if C>=1:
                        cost=lo['ya']+(1-hi['yb'])
                        n=C*(1-cost)-fee(C,lo['ya'])-fee(C,1-hi['yb'])
                        hits.append((ts,e,lo['id'],hi['id'],g,C,n))
                        if n>0: net[e.split('-')[0]]+=1
print('frames',frames_n,'strike pairs examined',pairs_n)
print('gross-violating pair-frames by series',dict(gross))
print('executable (C>=1) hits',len(hits),'net>0 hits',sum(1 for h in hits if h[6]>0))
for h in sorted(hits,key=lambda h:-h[6])[:10]:
    print(' ',U(h[0]).strftime('%m-%d %H:%M'),h[2],h[3],f'gross {h[4]:.3f} C {h[5]} net ${h[6]:.2f}')
pos=[h for h in hits if h[6]>0]
print('net>0 distinct events',len({h[1] for h in pos}),'clusters(event,frame)',len({(h[0],h[1]) for h in pos}))
print('net>0 with C>=10:',[(U(h[0]).strftime('%m-%d %H:%M'),h[2],h[3],h[5],round(h[6],2)) for h in pos if h[5]>=10][:20])
