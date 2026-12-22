"""P8 intra-frame probe analysis (PREREG.md). python3 -I analyse.py. Reads brent-raw.json, wti-raw.json (gold, silver
only report coverage: page 1 holds far-OTM rungs with no bids). Centre = YES-mid 0.50 crossing, linear interpolation over
rungs with both sides quoted. Perp mid -> $/bbl via x100."""
import json, sys, re
def centre(rungs):
    pts=[]
    for r in rungs:
        k=r.get('strike_from_ticker') or r.get('strike') or r.get('yes_sub_title')
        if k is None: k=r['ticker'].rsplit('-T',1)[-1]
        try: k=float(re.sub(r'[^0-9.]','',str(k)))
        except: continue
        b=r.get('yes_bid_dollars', r.get('yes_bid')); a=r.get('yes_ask_dollars', r.get('yes_ask'))
        if b in (None,'') or a in (None,''): continue
        b=float(b); a=float(a)
        pts.append((k,(a+b)/2,a-b))
    pts.sort()
    for (k1,m1,_),(k2,m2,_) in zip(pts,pts[1:]):
        if m1>=0.5>=m2 and m1!=m2: return k1+(m1-0.5)/(m1-m2)*(k2-k1), len(pts)
    return None, len(pts)
def pm(p):
    bb=p['perp'].get('best_bid'); ba=p['perp'].get('best_ask')
    if isinstance(bb,list): bb,ba=bb[0],ba[0]
    return (float(bb)+float(ba))/2*100
for name in ('brent','wti','gold','silver'):
    d=json.load(open(f'{name}-raw.json')); rows=[]
    for p in d['polls']:
        R=(p.get('ladder') or {}).get('rungs') or p.get('rungs')
        if not R: continue
        c,n=centre(R)
        rows.append((p.get('index',p.get('poll')),float(p['t_start']),pm(p),c,n))
    print(name,'polls with ladder',len(rows),'centre found',sum(r[3] is not None for r in rows))
    for r in rows: print('  poll %s t=%.0f perp=%.3f centre=%s rungs2sided=%s'%(r[0],r[1],r[2],'%.3f'%r[3] if r[3] else None,r[4]))
    ok=[r for r in rows if r[3] is not None]
    gaps=[(b[0]-a[0],b[1]-a[1],b[2]-a[2],b[3]-a[3]) for a,b in zip(ok,ok[1:])]
    print('  consecutive-usable pairs',len(gaps))
    for g in gaps: print('   dpoll %d dt %.0fs dPerp %+.3f dCentre %+.3f'%g)
    big=[g for g in gaps if abs(g[2])>=0.05]
    print('  pairs with |dPerp|>=0.05 $:',len(big),'-> pass bar needs >=6 independent moves: ', 'MET' if len(big)>=6 else 'NOT MET')
