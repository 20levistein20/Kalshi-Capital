"""CROSSTENOR-614: tenor term structure of the ladder WING SKEW (right-tail premium minus left-tail premium) and whether a
symmetric risk reversal across the wings pays its own spread and fees.  Read-only: data/snaps/*/*.json.gz.  Same-frame quotes only,
no outcomes, no perp input, no look-ahead (each frame is fitted and scored on its own rungs).
Run: python3 -I research/notes/crosstenor614_skew_termstructure.py   (cwd = repo root)

Fit (per frame x event, event = (series, close)): lognormal digital P(S>K) = 1 - Phi((ln K - m)/s) by least squares on 'greater' rungs with
two-sided books, spread <= 6c and 0.12 < mid < 0.88 (the BODY), >= 3 body rungs, rms residual <= 3c, close > frame + 3 h.
WING rungs = every other 'greater' rung of the event with both sides quoted; z = (ln K - m)/s.  Right wing z > 0 (YES tail), left wing z < 0 (NO tail).
Tail mid = mid (right) or 1 - mid (left); model tail = Phi(-|z|).  Excess = tail mid - model tail (cents).
Risk reversal (RR) per frame-event: SELL a right rung (taker, receive YES bid) and BUY the z-matched left tail (|z_R - |z_L|| <= 0.3, pair nearest |z| = 2 chosen; taker, pay NO ask = 1 - YES bid),
both |z| in [1.5, 3.0], both YES bids present with >= 10 displayed.  Gross = yb_R - (1 - yb_L).  Fee per contract = ceil(0.07*100*p(1-p)) cents / 100 per leg
(engine/fees.py formula, multiplier 1.0 on all these series, lot 100)."""
import gzip,json,glob,math,datetime,collections,statistics,random
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
U=lambda ts: datetime.datetime.fromtimestamp(ts,datetime.UTC)
UND={'BRENT':['KXBRENTD','KXBRENTW','KXBRENTMON'],'GOLD':['KXGOLDD','KXGOLDW','KXGOLDMON'],
 'SILVER':['KXSILVERD','KXSILVERW','KXSILVERMON'],'NATGAS':['KXNATGASD','KXNATGASW','KXNATGASMON'],
 'COPPER':['KXCOPPERD','KXCOPPERW','KXCOPPERMON']}
S2U={s:u for u,l in UND.items() for s in l}
TEN=lambda s:'D' if s.endswith('D') else ('W' if s.endswith('W') else 'M')
def fee_pc(p,lot=100):
    raw=0.07*lot*p*(1-p)
    return (math.ceil(raw*100-1e-9)/100.0)/lot if raw>0 else 0.0
def fit(pts):
    K=np.log(np.array([k for k,_ in pts]));P=np.array([p for _,p in pts]);o=np.argsort(K)
    m0=float(np.interp(0.5,P[o][::-1],K[o][::-1]));s0=max((K.max()-K.min())/3,1e-6);best=None
    for sc in (.3,1,3):
        r=least_squares(lambda x:1-norm.cdf((K-x[0])/abs(x[1]))-P,[m0,s0*sc])
        if best is None or r.cost<best.cost:best=r
    return float(best.x[0]),float(abs(best.x[1])),float(np.sqrt(2*best.cost/len(K)))
frames=sorted(glob.glob('data/snaps/*/*.json.gz'))
fe=[]   # frame-event records
for f in frames:
    d=json.load(gzip.open(f));ts=d['ts']
    ev=collections.defaultdict(list)
    for m in d['markets']:
        s=m['series']
        if s in S2U and m.get('strike') and m['strike'].get('type')=='greater' and m['close']>ts+3*3600 and m['strike'].get('floor',0)>0:
            ev[(s,m['close'])].append(m)
    for (s,c),L in ev.items():
        body=[(m['strike']['floor'],(m['yb']+m['ya'])/2) for m in L if m.get('yb') is not None and m.get('ya') is not None and m['ya']-m['yb']<=0.06 and 0.12<(m['yb']+m['ya'])/2<0.88]
        if len(body)<3: continue
        mu,sd,rms=fit(body)
        if rms>0.03 or sd<=0: continue
        wings=[]
        for m in L:
            yb,ya=m.get('yb'),m.get('ya')
            k=m['strike']['floor']
            z=(math.log(k)-mu)/sd
            mid=None if (yb is None or ya is None) else (yb+ya)/2
            if mid is not None and 0.12<mid<0.88: continue
            if abs(z)<1.5 or abs(z)>3.5: continue
            wings.append(dict(z=z,yb=yb,ya=ya,ybs=m.get('ybs') or 0,mid=mid,fee=(m.get('fee') or ['k',1.0,0])[1]))
        fe.append(dict(ts=ts,day=U(ts).strftime('%m-%d'),und=S2U[s],ten=TEN(s),ev=(s,c),nb=len(body),wings=wings))
print('frames',len(frames),U(json.load(gzip.open(frames[0]))['ts']).isoformat()[:16],'->',U(json.load(gzip.open(frames[-1]))['ts']).isoformat()[:16])
print('frame-events with a valid body fit',len(fe))
for t in 'DWM':
    E=[r for r in fe if r['ten']==t];print(f'  tenor {t}: frame-events {len(E)}, distinct events {len({r["ev"] for r in E})}, distinct UTC days {len({r["day"] for r in E})}, underlyings {sorted({r["und"] for r in E})}')
def tail(w):  # (tail mid, model tail, tail bid, tail ask)
    z=w['z']
    if z>0: return w['mid'],norm.cdf(-z),w['yb'],(w['ya'])
    return (None if w['mid'] is None else 1-w['mid']),norm.cdf(z),(None if w['ya'] is None else 1-w['ya']),(None if w['yb'] is None else 1-w['yb'])
def band_means(wings,sign,lo,hi,floorfree):
    ex=[]
    for w in wings:
        if (w['z']>0)!=(sign>0) or not (lo<=abs(w['z'])<hi) or w['mid'] is None: continue
        if floorfree and not (0.03<=min(w['mid'],1-w['mid'])): continue
        tm,mt,_,_=tail(w);ex.append(tm-mt)
    return ex
print('\nS1. Excess of the wing tail mid over the body-fitted lognormal, cents, mean over frame-events (each frame-event = mean of its rungs).')
print('    band |z| 1.5-2.5, two-sided wings, all rungs. R = right (YES tail), L = left (NO tail). "skew" = R - L within the same frame-event (needs both sides).')
rowsS1={}
for floorfree in (False,True):
    print('  floor-free (tail mid >= 3c, i.e. not sitting on the 1-2c quote floor):' if floorfree else '  all rungs:')
    for t in 'DWM':
        Rl=[];Ll=[];Sk=[];evsk=collections.defaultdict(list)
        for r in fe:
            if r['ten']!=t: continue
            R=band_means(r['wings'],+1,1.5,2.5,floorfree);L=band_means(r['wings'],-1,1.5,2.5,floorfree)
            if R: Rl.append(np.mean(R))
            if L: Ll.append(np.mean(L))
            if R and L:
                sk=np.mean(R)-np.mean(L);Sk.append(sk);evsk[r['ev']].append(sk)
        ev_med=[statistics.median(v) for v in evsk.values()]
        print(f'   {t}: R mean {100*np.mean(Rl):+.2f}c (n {len(Rl)})  L mean {100*np.mean(Ll):+.2f}c (n {len(Ll)})  skew R-L {100*np.mean(Sk):+.2f}c over {len(Sk)} frame-events, {len(ev_med)} events; per-event median skew (c): '+' '.join(f'{100*x:+.1f}' for x in sorted(ev_med)))
        rowsS1[(floorfree,t)]=ev_med
print('\nS2. Same, by underlying (per-event median skew R-L, cents; all rungs |z| 1.5-2.5; blank = no event with both wings)')
for u in UND:
    out=[]
    for t in 'DWM':
        evsk=collections.defaultdict(list)
        for r in fe:
            if r['ten']!=t or r['und']!=u: continue
            R=band_means(r['wings'],+1,1.5,2.5,False);L=band_means(r['wings'],-1,1.5,2.5,False)
            if R and L: evsk[r['ev']].append(np.mean(R)-np.mean(L))
        v=[statistics.median(x) for x in evsk.values()]
        out.append(f'{t}: '+(f'{100*np.mean(v):+.2f}c over {len(v)} ev' if v else 'n/a'))
    print(f'   {u:7s}  '+'   '.join(out))
print('\nS3. Executable risk reversal: SELL a right rung at the YES bid, BUY the z-matched left tail (|z_R - |z_L|| <= 0.3, nearest |z| 2 first) at the NO ask (1 - YES bid), both |z| in [1.5,3.0], YES bids present, >=10 displayed.')
print('    gross = yb_R - (1 - yb_L); fees = ceil(0.07*100*p(1-p))/100 per contract per leg at the traded price; net in cents per contract of each leg.')
res=collections.defaultdict(list)
for r in fe:
    Rw=[w for w in r['wings'] if w['z']>0 and 1.5<=w['z']<=3.0 and w['yb'] and w['yb']>0 and w['ybs']>=10]
    Lw=[w for w in r['wings'] if w['z']<0 and 1.5<=-w['z']<=3.0 and w['yb'] and w['yb']>0 and w['ybs']>=10]
    if not Rw or not Lw: continue
    pairs=[(a_,b_) for a_ in Rw for b_ in Lw if abs(a_['z']+b_['z'])<=0.3]   # z-matched: |z_R - |z_L|| <= 0.3
    if not pairs: continue
    a,b=min(pairs,key=lambda ab:(abs(ab[0]['z']+ab[1]['z']),abs(ab[0]['z']-2)))
    gross=a['yb']-(1-b['yb']);fees=fee_pc(a['yb'])+fee_pc(1-b['yb'])
    res[r['ten']].append((r['ev'],r['day'],gross,gross-fees,a['yb'],1-b['yb']))
for t in 'DWM':
    v=res[t]
    if not v: print(f'   {t}: no frame-event with both legs executable');continue
    g=np.array([x[2] for x in v]);n=np.array([x[3] for x in v])
    print(f'   {t}: frame-events {len(v)}, events {len({x[0] for x in v})}, days {len({x[1] for x in v})}; mean right bid {100*np.mean([x[4] for x in v]):.2f}c, mean left tail ask {100*np.mean([x[5] for x in v]):.2f}c; gross mean {100*g.mean():+.2f}c (max {100*g.max():+.1f}c, >0 in {int((g>0).sum())}); net mean {100*n.mean():+.2f}c (max {100*n.max():+.1f}c, >0 in {int((n>0).sum())}, >=+1c in {int((n>=0.01).sum())})')
    byev=collections.defaultdict(list)
    for x in v: byev[x[0]].append(x[3])
    print('       per-event median net (c): '+' '.join(f'{100*statistics.median(y):+.1f}' for y in byev.values()))
print('\nS4. Round-trip cost anatomy of the risk reversal at the median M frame-event: right bid vs left tail ask differ by the left spread + the right half-spread; see S3 means.')
