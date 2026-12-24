"""Implied median (centre) of the WTI 12-24 daily ladder and of the weekly buckets per frame, vs the WTI perp ref in the same frame.
D centre: linear interpolation of P(D>K)=0.5 on two-sided mids. W centre: cumulative of bucket mids (normalised) at 0.5, buckets treated as uniform in [lo, hi+0.01].
Then: regress frame-to-frame change of each centre on change of perp ref (beta), and the correlation of (D centre - W centre) with the perp ref move."""
import gzip, json, glob, statistics as st, datetime
rows = []
for f in sorted(glob.glob('data/snaps/2026-12-2[23]/*.json.gz')):
    d = json.load(gzip.open(f)); ts = d['ts']
    ev = {}
    for m in d['markets']: ev.setdefault(m['event'], []).append(m)
    if 'K:KXWTIW-26DEC2414' not in ev or 'K:KXWTI-26DEC2418' not in ev: continue
    p = d['perps'].get('P:KXWTIFUTURE'); 
    if not p: continue
    pts = sorted((m['strike']['floor'], (m['yb']+m['ya'])/2) for m in ev['K:KXWTI-26DEC2418'] if m['strike']['type']=='greater' and m.get('yb') is not None and m.get('ya') is not None)
    cD = None
    for (k1,p1),(k2,p2) in zip(pts,pts[1:]):
        if p1>=0.5>=p2: cD = k1 + (p1-0.5)/(p1-p2)*(k2-k1); break
    bk = sorted((m['strike']['floor'], m['strike']['cap'], (m['yb']+m['ya'])/2) for m in ev['K:KXWTIW-26DEC2414'] if m['strike']['type']=='between' and m.get('yb') is not None and m.get('ya') is not None)
    if len(bk) < 5: continue
    tot = sum(b[2] for b in bk); cum = 0; cW = None
    for lo,hi,pm in bk:
        if cum + pm/tot >= 0.5: cW = lo + (0.5-cum)/(pm/tot)*(hi+0.01-lo); break
        cum += pm/tot
    if cD is None or cW is None: continue
    rows.append((ts, cD, cW, p['ref'], len(bk)))
print('frames', len(rows), 'perp open-state not filtered: perp ref moves while the ICE print is closed overnight are flat')
def beta(x, y):
    mx, my = st.mean(x), st.mean(y); sxx = sum((a-mx)**2 for a in x)
    return (sum((a-mx)*(b-my) for a,b in zip(x,y))/sxx) if sxx else float('nan')
dR=[b[3]-a[3] for a,b in zip(rows,rows[1:])]; dD=[b[1]-a[1] for a,b in zip(rows,rows[1:])]; dW=[b[2]-a[2] for a,b in zip(rows,rows[1:])]
mv=[i for i,x in enumerate(dR) if abs(x)>0.05]
print('frame pairs', len(dR), 'with |d ref| > 0.05:', len(mv))
if len(mv)>=5:
    print('beta of daily centre on ref', round(beta([dR[i] for i in mv],[dD[i] for i in mv]),2), ' weekly centre on ref', round(beta([dR[i] for i in mv],[dW[i] for i in mv]),2))
print('sd of (cD-cW) over frames %.3f  mean %.3f' % (st.pstdev([r[1]-r[2] for r in rows]), st.mean([r[1]-r[2] for r in rows])))
for r in rows[::3]: print(datetime.datetime.fromtimestamp(r[0],datetime.UTC).strftime('%d %H:%M'), 'cD %.2f cW %.2f ref %.2f'%(r[1],r[2],r[3]))
