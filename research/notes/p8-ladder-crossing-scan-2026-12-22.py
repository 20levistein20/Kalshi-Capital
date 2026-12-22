import gzip,json,glob,collections,math
fs=sorted(glob.glob('data/snaps/*/*.json.gz'))
fee=lambda p:0.07*p*(1-p)
viol=[];types=collections.Counter();bucketsum=[]
for f in fs:
    d=json.load(gzip.open(f,'rt'))
    ev=collections.defaultdict(list)
    for m in d['markets']:
        if m.get('cat')!='commodities': continue
        ev[m['event']].append(m)
    for e,ms in ev.items():
        for m in ms: types[(m.get('strike') or {}).get('type')]+=1
        g=[m for m in ms if (m.get('strike') or {}).get('type')=='greater' and m.get('yb') is not None and m.get('ya') is not None]
        g.sort(key=lambda m:m['strike']['floor'])
        for i in range(len(g)):
            for j in range(i+1,len(g)):
                lo,hi=g[i],g[j]
                # buy YES lo at ask, buy NO hi at 1-yb(hi): cost = ya_lo + 1 - yb_hi
                if lo['ya']>0 and hi['yb']>0 and hi['yb']>=lo['ya']:
                    cost=lo['ya']+(1-hi['yb'])
                    fees=fee(lo['ya'])+fee(1-hi['yb'])
                    sz=min(lo.get('yas',0),hi.get('ybs',0))
                    viol.append((f[-16:-8],e,lo['strike']['floor'],hi['strike']['floor'],lo['ya'],hi['yb'],round(1-cost-fees,4),sz))
        # bucket-sum on exhaustive partitions: between types
        bt=[m for m in ms if (m.get('strike') or {}).get('type') in ('between','less','greater') ]
print(types)
print(len(viol))
for v in viol[:40]: print(v)
net=[v for v in viol if v[6]>0]
print('net positive',len(net))
for v in net[:40]: print(v)
