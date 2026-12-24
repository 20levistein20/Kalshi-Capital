#!/usr/bin/env python3
"""CROSSTENOR-620 / TTF twin: KXTTFD-24DEC261359 vs KXTTFW-24DEC261359 (identical rules text, identical strike, one close 12-24 18:59:59Z).
Read-only data/snaps. Run: python3 -I research/notes/crosstenor-r-20261224-ttf-twin.py
Lock A: buy YES on X (ask) + buy NO on Y (1 - yes bid of Y); pays >= $1 whenever X.strike <= Y.strike... here same strike => pays exactly $1.
Net = 1 - ask_X - (1 - bid_Y) - fee(X)/C - fee(Y)/C ; fee = ceil(0.07*C*p*(1-p) to cent), C = min(displayed sizes) (>=1)."""
import glob, gzip, json, math, os, re, collections, datetime as dt
ROOT=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."))
def fee(p,c):
    if c<=0 or p is None: return 0.0
    raw=0.07*c*p*(1-p); return math.ceil(raw*100-1e-9)/100
frames=sorted(glob.glob(ROOT+"/data/snaps/*/*.json.gz"))
rows=[]; tw_frames=0
per_strike=collections.defaultdict(list)
for f in frames:
    d=json.load(gzip.open(f)); ts=d['ts']
    D={};W={}
    for m in d['markets']:
        i=m['id']
        mm=re.match(r'K:KXTTF([DW])-24DEC261359-T(\d+)P000',i)
        if mm: (D if mm.group(1)=='D' else W)[int(mm.group(2))]=m
    if not (D or W): continue
    tw_frames+=1
    for k in sorted(set(D)&set(W)):
        a,b=D[k],W[k]
        for nm,x,y in (("buyYES_D+buyNO_W",a,b),("buyYES_W+buyNO_D",b,a)):
            ax,by=x.get('ya'),y.get('yb')
            if ax is None or by is None: continue
            c=int(min(x.get('yas') or 0,y.get('ybs') or 0))
            gross=by-ax
            cc=max(c,1)
            net=gross-(fee(ax,cc)+fee(1-by,cc))/cc
            per_strike[k].append((dt.datetime.fromtimestamp(ts,dt.UTC).strftime('%m-%d %H:%MZ'),nm,ax,by,c,round(gross*100,1),round(net*100,2)))
print("frames with any TTFD/TTFW 24DEC rung:",tw_frames,"of",len(frames))
tot=0;gp=0;npos=0
for k,v in sorted(per_strike.items()):
    g=[x for x in v if x[5]>0]; n=[x for x in v if x[6]>0]
    tot+=len(v);gp+=len(g);npos+=len(n)
    print(f"strike {k}: executable-direction frame-pairs {len(v)}, gross>0 {len(g)}, net>0 {len(n)}, best gross {max((x[5] for x in v),default=None)}, best net {max((x[6] for x in v),default=None)}")
    for x in sorted(v,key=lambda x:-x[6])[:3]: print("   ",x)
print("TOTAL",tot,"gross>0",gp,"net>0",npos)
# one-sidedness census: how often are both a bid and an ask displayed on a twin rung?
two=0;n=0;tiny=0
for f in frames:
    d=json.load(gzip.open(f))
    for m in d['markets']:
        if re.match(r'K:KXTTF[DW]-24DEC261359',m['id']):
            n+=1
            if m.get('yb') is not None and m.get('ya') is not None: two+=1
            sz=[s for s in (m.get('ybs'),m.get('yas')) if s]
            if sz and max(sz)<=5: tiny+=1
print("rung-frames",n,"two-sided",two,"max displayed size<=5:",tiny)
