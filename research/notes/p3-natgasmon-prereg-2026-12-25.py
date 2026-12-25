"""P3 pre-registered scorer: KXNATGASMON-26DEC3117 (Pyth NATGAS 1-min close 5pm ET Dec 31).
Frames only (data/snaps), mids of two-sided rungs, normal-CDF fit by least squares (grid search).
Uses nothing after each frame's own ts. Run: python3 -I research/notes/p3-natgasmon-prereg-2026-12-25.py [settle_value]
If settle_value is given (Pyth close, USD/MMBtu), prints z = (settle - centre)/width at 24h/72h/7d horizons
for the PRE-REGISTERED rule: centre OK if |z|<1.5; width calibrated only after >=10 independent months (n=1 here)."""
import glob, gzip, json, math, sys
EV = 'K:KXNATGASMON-26DEC3117'
def ncdf(x): return 0.5*(1+math.erf(x/math.sqrt(2)))
def fit(pts):  # pts: (strike, mid P(above))
    best=None
    for c in [2.6+0.005*i for i in range(160)]:
        for s in [0.04+0.01*j for j in range(40)]:
            e=sum((p-(1-ncdf((k-c)/s)))**2 for k,p in pts)
            if best is None or e<best[0]: best=(e,c,s)
    return best
rows=[]
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f)); pts=[]
    for m in d['markets']:
        if m.get('event')==EV and m.get('yb') is not None and m.get('ya') is not None and m['yb']>0 and m['ya']<1 and m['ya']-m['yb']<=0.12:
            fl=m['strike'].get('floor')
            if fl is not None: pts.append((fl,(m['yb']+m['ya'])/2))
    ref=None
    for p in (d.get('perps') or []) if isinstance(d.get('perps'),list) else []:
        if 'HHGAS' in str(p.get('id') or p.get('t') or p): ref=p.get('ref')
    if len(pts)>=4:
        e,c,s=fit(pts); rows.append((d['ts'],len(pts),c,s,ref,math.sqrt(e/len(pts))))
print('frames with >=4 two-sided rungs:',len(rows))
import datetime
for r in rows[::max(1,len(rows)//25)]:
    print(datetime.datetime.fromtimestamp(r[0],datetime.UTC).strftime('%m-%d %H:%MZ'),'n',r[1],'centre %.3f width %.3f rmse %.3f perp_ref %s'%(r[2],r[3],r[5],r[4]))
if len(sys.argv)>1 and rows:
    v=float(sys.argv[1]); close=1798754400.0  # 2026-12-31 22:00Z
    for h in (24,72,168):
        c=[r for r in rows if r[0]<=close-3600*h]
        if c: r=c[-1]; print('h',h,'centre %.3f width %.3f z %.2f'%(r[2],r[3],(v-r[2])/r[3]))
