"""OVERREACT-828 datum: re-centring slope of (W/M centre change) on x = c_D - A (pre-registered S1), also on (p-A) and (p-c_D);
exact bootstrap over mornings, bracket-corner range for the print uncertainty, noise-floor SE from 4.5-h changes outside the window,
leave-one-out, and a wholesale (RBOB / ULSD perp ref) context column. Reads morning_table.json + data/snaps. python3 -I from repo root."""
import sys,os,json,itertools,statistics as S,math,gzip,glob
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
OUT='research/notes/p4-overreact-828-datum-2026-12-23/'
T=json.load(open(OUT+'morning_table.json'))
frames=load(); tab=centres(frames)
def ols0(pts):
    sxx=sum(x*x for x,_ in pts); return sum(x*y for x,y in pts)/sxx if sxx else float('nan')
def ols1(pts):
    n=len(pts)
    if n<3: return None
    mx=sum(x for x,_ in pts)/n; my=sum(y for _,y in pts)/n; sxx=sum((x-mx)**2 for x,_ in pts)
    return (sum((x-mx)*(y-my) for x,y in pts)/sxx, my-mx*sum((x-mx)*(y-my) for x,y in pts)/sxx) if sxx else None
def boot(pts):
    """exact bootstrap over mornings: all n^n resamples (clusters = mornings); percentiles of the through-origin slope"""
    n=len(pts); vals=[]
    for idx in itertools.product(range(n),repeat=n):
        s=[pts[i] for i in idx]
        if sum(x*x for x,_ in s)>0: vals.append(ols0(s))
    vals.sort(); q=lambda p: vals[min(len(vals)-1,int(p*len(vals)))]
    return q(.05),q(.5),q(.95),len(vals)
# 1. noise floor: sd of 4.5h (4.25-4.75h) changes of each ladder centre, start times outside 06:30-10:00Z (no publication in the window)
def noise(series,key):
    ser=tab.get(key,{}); ts=sorted(ser); ch=[]
    for t0 in ts:
        h=utc(t0).hour+utc(t0).minute/60
        if 6.5<=h<=10.0: continue
        for t1 in ts:
            if 4.25*3600<=t1-t0<=4.75*3600: ch.append(100*(ser[t1]-ser[t0])); break
    return ch
NOISE={}
for name,keys in {'gas W':[('KXAAAGASW','26DEC28')],'gas M':[('KXAAAGASM','26DEC31')],'diesel W':[('KXDIESELW','26DEC28')],'diesel M':[('KXDIESELMON','26DEC31')]}.items():
    ch=[c for k in keys for c in noise(None,k)]
    NOISE[name]=(len(ch),S.pstdev(ch) if ch else None,S.mean(ch) if ch else None)
print('NOISE FLOOR: sd of 4.5h centre changes starting outside 06:30-10:00Z (overlapping windows; includes real wholesale moves)')
for k,(n,sd,mu) in NOISE.items(): print(f'  {k:9s} n={n:3d} sd={sd:.2f}c mean={mu:+.2f}c')
# 2. wholesale context: RBOB / ULSD perp refs change 07:30 -> 12:00
def perp_ref(sym):
    r={}
    for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
        d=json.load(gzip.open(f)); p=d['perps'].get(sym)
        if p and p.get('ref'): r[d['ts']]=p['ref']
    return r
RB=perp_ref('P:KXRBOBFUTURE'); UL=perp_ref('P:KXDIESELFUTURE')
def dwh(ser,day,a,b):
    ta=nearest(ser,dt(day,*a),25); tb=nearest(ser,dt(day,*b),25)
    return None if ta is None or tb is None else 100*(ser[tb]-ser[ta])
WH={d:{'rbob':dwh(RB,d,(7,30),(12,0)),'ulsd':dwh(UL,d,(7,30),(12,0))} for d in (20,21,22,23)}
print('\nWHOLESALE perp ref change 07:30->12:00Z (cents/gal):',{d:{k:(None if v is None else round(v,2)) for k,v in w.items()} for d,w in WH.items()})
# 3. build the observations
def delta(leg,a,b): 
    A=leg['c'].get(a); B=leg['c'].get(b)
    return None if A is None or B is None else 100*(B['v']-A['v'])
OBS={}
for k,r in T.items():
    for legname,leg in r['legs'].items():
        if r['day']==20 and legname=='W': continue   # W-21 is a day-ahead ladder
        d=delta(leg,'07:30','12:00')
        if d is None: continue
        OBS.setdefault((r['fuel'],legname),[]).append(dict(day=r['day'],x=r['x_c'],pa=r['p_minus_A_c'],pc=r['p_minus_cD_c'],
            d1200=d,d1000=delta(leg,'07:30','10:00'),d1600=delta(leg,'07:30','16:00'),dentry=delta(leg,'05:00','12:00'),dpre=delta(leg,'pre','12:00'),wh=WH[r['day']]['rbob' if r['fuel']=='gas' else 'ulsd']))
print('\n=== OBSERVATIONS (cents): x=c_D-A, pa=p-A, pc=p-c_D, centre change 07:30->12:00 (S1), 07:30->10:00, 07:30->16:00, 05:00->12:00; wholesale 07:30->12:00')
for k,rows in OBS.items():
    print(k)
    for o in rows: print('   %d: x=%+.2f p-A=%+.2f p-cD=%+.2f | d12=%+.2f d10=%+.2f d16=%s d05-12=%s | wholesale %s'%(o['day'],o['x'],o['pa'],o['pc'],o['d1200'],o['d1000'],None if o['d1600'] is None else round(o['d1600'],2),None if o['dentry'] is None else round(o['dentry'],2),None if o['wh'] is None else round(o['wh'],2)))
# 4. slopes
RES={}
print('\n=== S1 SLOPES: change(07:30->12:00) on regressor, OLS through origin; exact bootstrap over mornings (5%,50%,95%, #resamples); noise-floor SE = sd4.5h/sqrt(sum x^2); leave-one-out')
def line(name,reg,pts,sig):
    b=ols0(pts); lo,md,hi,nb=boot(pts); sxx=sum(x*x for x,_ in pts); se=sig/math.sqrt(sxx) if sig else float('nan')
    loo=[round(ols0(pts[:i]+pts[i+1:]),2) for i in range(len(pts))] if len(pts)>2 else []
    print(f'  {name:9s} on {reg:4s} n={len(pts)} b={b:+.2f}  boot[{lo:+.2f},{md:+.2f},{hi:+.2f}] ({nb} resamples)  noise-SE={se:.2f} -> 1-sided 95% [{b-1.645*se:+.2f},{b+1.645*se:+.2f}]  LOO={loo}  sign-agree={sum(1 for x,y in pts if x*y>0)}/{len(pts)}')
    return dict(b=b,boot=(lo,md,hi),n=len(pts),se=se,loo=loo)
for (fuel,leg),rows in OBS.items():
    nm=f'{fuel} {leg}'; sig=NOISE[nm][1]
    for reg,key in (('x','x'),('p-A','pa'),('p-cD','pc')):
        pts=[(o[key],o['d1200']) for o in rows]
        RES[f'{nm}|{reg}']=line(nm,reg,pts,sig)
# pooled over the four legs (cluster = morning: gas M, gas W, diesel M, diesel W of the same morning are one subject)
print('\n=== POOLED over legs, cluster bootstrap by MORNING (12-20..12-23; all legs of one morning are resampled together). NOT independent evidence: same subject.')
mor={}
for (fuel,leg),rows in OBS.items():
    for o in rows: mor.setdefault(o['day'],[]).append((o['x'],o['d1200']))
days=sorted(mor); print('  mornings',days,'legs per morning',{d:len(mor[d]) for d in days})
def pooled(sel): return ols0([p for d in sel for p in mor[d]])
vals=sorted(pooled(s) for s in itertools.product(days,repeat=len(days)) if sum(x*x for d in s for x,_ in mor[d])>0)
print('  pooled b=%+.2f  exact-bootstrap 5/50/95%%: %+.2f %+.2f %+.2f (%d resamples)'%(pooled(days),vals[int(.05*len(vals))],vals[len(vals)//2],vals[int(.95*len(vals))],len(vals)))
# forward-only (12-23)
print('\n=== FORWARD sample only (12-23, the first forward morning per the pre-registration; n=1 cluster): b = d12/x per leg')
for (fuel,leg),rows in OBS.items():
    for o in rows:
        if o['day']==23: print(f'  {fuel} {leg}: x={o["x"]:+.2f} d12={o["d1200"]:+.2f} -> b={o["d1200"]/o["x"]:+.2f}; vs p-A={o["pa"]:+.2f}: {o["d1200"]/o["pa"]:+.2f}')
# 5. bracket-corner range of the S1 slope on x (print-bracket uncertainty +-0.25c on 12-22/12-23 gas prints and every diesel print)
print('\n=== PRINT-BRACKET SENSITIVITY: x depends on A (the prior print). Gas A(12-23)=bracket mid +-0.25c; diesel A all +-0.25c. Range of S1 slope on x over all corner combinations')
for (fuel,leg),rows in OBS.items():
    hw={'gas':{20:0,21:0,22:0,23:0.25},'diesel':{20:0.25,21:0.25,22:0.25,23:0.25}}[fuel]   # half-width of A in cents, by morning (A of day d = print d-1)
    sl=[]
    for sg in itertools.product((-1,1),repeat=len(rows)):
        pts=[(o['x']+s*hw[o['day']]*(-1),o['d1200']) for o,s in zip(rows,sg)]   # x = cD - A
        sl.append(ols0(pts))
    print(f'  {fuel} {leg}: slope range over corners [{min(sl):+.2f},{max(sl):+.2f}] (point {ols0([(o["x"],o["d1200"]) for o in rows]):+.2f})')
json.dump({'noise':NOISE,'wholesale':WH,'res':{k:{'b':v['b'],'boot':v['boot'],'n':v['n'],'se':v['se']} for k,v in RES.items()}},open(OUT+'slope.json','w'),indent=1)
# 6. wholesale-adjusted sensitivity: beta = OLS-through-origin of 4.5h ladder-centre change on 4.5h perp-ref change (RBOB for gas, ULSD for diesel),
# window start outside 06:30-10:00Z, all frames 12-19..12-23 (overlapping windows: the sample is far smaller than it looks). Adjusted change = d12 - beta*dWholesale.
print('\n=== WHOLESALE-ADJUSTED SENSITIVITY (descriptive; beta from overlapping 4.5h windows outside the publication window)')
def beta(key,wh):
    ser=tab.get(key,{}); ts=sorted(ser); pts=[]
    for t0 in ts:
        h=utc(t0).hour+utc(t0).minute/60
        if 6.5<=h<=10.0: continue
        for t1 in ts:
            if 4.25*3600<=t1-t0<=4.75*3600:
                a=nearest(wh,utc(t0),20) if False else min(wh,key=lambda t:abs(t-t0)); b=min(wh,key=lambda t:abs(t-t1))
                if abs(a-t0)<1500 and abs(b-t1)<1500: pts.append((100*(wh[b]-wh[a]),100*(ser[t1]-ser[t0])))
                break
    return ols0(pts),len(pts)
KEY={('gas','M'):('KXAAAGASM','26DEC31'),('gas','W'):('KXAAAGASW','26DEC28'),('diesel','M'):('KXDIESELMON','26DEC31'),('diesel','W'):('KXDIESELW','26DEC28')}
ADJ={}
for (fuel,leg),rows in OBS.items():
    bt,n=beta(KEY[(fuel,leg)],RB if fuel=='gas' else UL)
    pts=[(o['x'],o['d1200']-bt*o['wh']) for o in rows if o['wh'] is not None]
    raw=[(o['x'],o['d1200']) for o in rows if o['wh'] is not None]
    lo,md,hi,nb=boot(pts)
    print(f'  {fuel} {leg}: beta(centre on wholesale)={bt:+.2f} (n={n} overlapping windows); slope on x raw {ols0(raw):+.2f} -> adjusted {ols0(pts):+.2f} boot[{lo:+.2f},{hi:+.2f}] n={len(pts)}; adjusted changes',[round(y,2) for _,y in pts])
    ADJ[f'{fuel} {leg}']=dict(beta=bt,raw=ols0(raw),adj=ols0(pts),n=len(pts))
json.dump({'noise':NOISE,'wholesale':WH,'res':{k:{'b':v['b'],'boot':v['boot'],'n':v['n'],'se':v['se']} for k,v in RES.items()},'adj':ADJ},open(OUT+'slope.json','w'),indent=1)
# 7. other windows on x (through origin): what an actual taker (05:00 entry, 10:00 exit) sees, the pre-publication leg (pre-close -> 07:30), the publication leg (07:30 -> 10:00), later (07:30 -> 16:00)
print('\n=== OTHER WINDOWS, slope on x through origin (n mornings; cents of centre per cent of x)')
WIN_={'05:00->10:00 (taker window)':('05:00','10:00'),'pre-close->07:30 (before publication)':('pre','07:30'),'07:30->10:00 (publication)':('07:30','10:00'),'07:30->16:00':('07:30','16:00'),'05:00->12:00':('05:00','12:00')}
W2={}
for wn,(a,b) in WIN_.items():
    row=[]
    for (fuel,leg) in OBS:
        pts=[]
        for k,r in T.items():
            if r['fuel']!=fuel or leg not in r['legs'] or (r['day']==20 and leg=='W'): continue
            d=delta(r['legs'][leg],a,b)
            if d is not None: pts.append((r['x_c'],d))
        if pts: row.append(f'{fuel} {leg}: b={ols0(pts):+.2f} (n={len(pts)}, sign {sum(1 for x,y in pts if x*y>0)}/{len(pts)})'); W2[f'{wn}|{fuel} {leg}']=ols0(pts)
    print(f'  {wn:42s}',' | '.join(row))
json.dump(W2,open(OUT+'slope_windows.json','w'),indent=1)
