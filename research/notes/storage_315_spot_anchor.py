"""STORAGE-315 analysis: is the KXNGASMAX (EIA Henry Hub SPOT max) YES-4.00 rung priced off the Pyth futures-index level instead of the EIA spot level?

PRE-DECLARED (written before the numbers below were computed):
  Q1  spot minus Pyth-index basis: how large and how stable on the days where both are known (n tiny, reported as such).
  Q2  for each recorded frame with a two-sided P4.00 quote, the daily sd of log spot (sigma_d) that a 0-drift discrete-monitored
      max model needs to reproduce the quote mid, once anchored on (a) the Pyth ladder centre and (b) the last PUBLISHED EIA spot.
      Anchor (b) is used only for frames at or after the publication time of the spot it uses (no look-ahead).
  Q3  fair value at the sigma_d the December spot data show, and the fee-adjusted edge of selling YES (buying NO at 1 - YES bid).
All EXT numbers are typed from pages opened this session (sources in the idea file); everything else is read from data/snaps and
data/cache/perp_candles.json. Read-only. Run: python3 -I research/notes/storage_315_spot_anchor.py from the repo root.
"""
import json,gzip,glob,math,datetime,statistics,sys
sys.path.insert(0,'.')
from engine.fees import kalshi_fee
UTC=datetime.UTC
def Z(ts): return datetime.datetime.fromtimestamp(ts,UTC)
def phi(x): return 0.5*(1+math.erf(x/math.sqrt(2)))

# ---- EXT inputs (opened pages) ----
FRED_DAILY={ '2026-12-16':3.55,'2026-12-17':3.26,'2026-12-18':3.22,'2026-12-21':2.99,'2026-12-22':2.70}  # fred DHHNGSP, updated 12-23 12:32 CST = 18:32Z
FRED_PUB=datetime.datetime(2026,12,23,18,32,tzinfo=UTC)
PYTH_SETTLE_BRACKET={'2026-12-16':(3.325,3.330),'2026-12-17':(3.155,3.160),'2026-12-21':(3.130,3.135)}  # p8-natgas-settle-offset-2026-12-22.md (re-fetched by P8)
B=4.005  # '$4.01 or above' = spot > 4.00 at EIA 2-decimals; threshold 4.005 on a continuous model

print('== Q1 spot minus Pyth close (EXT spot, EXT Pyth bracket midpoint)')
bs=[]
for d,(lo,hi) in PYTH_SETTLE_BRACKET.items():
    mid=(lo+hi)/2; b=FRED_DAILY[d]-mid; bs.append(b)
    print(f'  {d} spot {FRED_DAILY[d]:.2f}  Pyth close in ({lo:.3f},{hi:.3f}]  spot-Pyth {b:+.3f}')

# ---- frames ----
fs=sorted(glob.glob('data/snaps/*/*.json.gz'))
def ladder_centre(mk,evt):
    pts=[]
    for m in mk:
        if m['event']!=evt or m.get('strike',{}).get('type')!='greater': continue
        yb,ya=m.get('yb'),m.get('ya')
        if yb and ya and ya>yb and ya-yb<=0.04: pts.append((m['strike']['floor'],(yb+ya)/2))
    pts.sort()
    for (k0,p0),(k1,p1) in zip(pts,pts[1:]):
        if p0>=0.5>=p1 and p0>p1: return k0+(k1-k0)*(p0-0.5)/(p0-p1)
    return None
frames=[]
for f in fs:
    d=json.load(gzip.open(f,'rt')); ts=d['ts']; mk=d['markets']
    # nearest-to-close open KXNATGASD event with close after ts
    evs={}
    for m in mk:
        if m.get('series')=='KXNATGASD' and m['close']>ts: evs[m['event']]=m['close']
    if not evs: continue
    ev=min(evs,key=evs.get)
    c=ladder_centre(mk,ev)
    r={m['id']:m for m in mk if m.get('series')=='KXNGASMAX'}
    p=r.get('K:KXNGASMAX-26DEC31-P4.00')
    frames.append((ts,c,p.get('yb') if p else None,p.get('ya') if p else None,p.get('ybs') if p else None,p.get('yas') if p else None,ev))
print('\nframes with a Pyth ladder centre:',sum(1 for x in frames if x[1]),'of',len(frames))
print('frames with two-sided P4.00:',sum(1 for x in frames if x[1] and x[2] and x[3]))

# 12-22 close basis from the ladder itself (median at last frame before 22:00Z on 12-22 of the 12-22 event)
cand=[x for x in frames if Z(x[0]).strftime('%m-%d')=='12-22' and Z(x[0]).hour<=21 and x[1] and x[6].endswith('26DEC2217')]
if cand:
    t,c=cand[-1][0],cand[-1][1]
    print(f'  12-22 ladder centre {c:.4f} at {Z(t):%H:%M}Z (last frame before the 22:00Z close of KXNATGASD-26DEC2217); spot 12-22 2.70 -> spot-centre {2.70-c:+.3f}  [EXT spot, ladder centre not a settlement]')
    bs.append(2.70-c)
print(f'  basis list n={len(bs)} mean {statistics.mean(bs):+.3f} sd {statistics.stdev(bs):.3f}')

# ---- model ----
def p_max(S0,sd,N,B=B):
    """P(max over N discrete daily observations of S0*exp(sd*W - sd^2/2 k) > B), BGK-shifted reflection, zero drift in log-mean"""
    if N<=0: return 0.0
    Bs=B*math.exp(0.5826*sd)
    x=math.log(Bs/S0)
    return min(1.0,2*(1-phi(x/(sd*math.sqrt(N)))))
def mc(S0,sd,N,B=B,n=200000):
    import random
    rnd=random.Random(315); hit=0
    for _ in range(n):
        x=0.0
        for k in range(1,N+1):
            x+=rnd.gauss(-sd*sd/2,sd)
            if S0*math.exp(x)>B: hit+=1; break
    return hit/n
print('\n== model check (BGK reflection vs seeded Monte Carlo, S0 2.70, N 6)')
for sd in (0.05,0.08,0.10):
    print(f'  sd_d {sd:.2f}: reflection {p_max(2.70,sd,6):.4f}  MC {mc(2.70,sd,6):.4f}')
def implied_sd(S0,N,price):
    lo,hi=0.005,1.0
    if p_max(S0,hi,N)<price: return None
    for _ in range(60):
        m=(lo+hi)/2
        if p_max(S0,m,N)<price: lo=m
        else: hi=m
    return (lo+hi)/2

# ---- realised daily vol of the HH index perp (hourly candles, price/0.1) ----
cj=json.load(open('data/cache/perp_candles.json'))['candles']['KXHHGASFUTURE']
cl=[(c[0],c[4]) for c in cj]
# 22:00Z candle closes ~ daily sample, one per UTC day when present
byday={}
for ts,px in cl:
    z=Z(ts)
    if z.hour==22 and z.weekday()<5: byday[z.date()]=px
days=sorted(byday); rets=[math.log(byday[b]/byday[a]) for a,b in zip(days,days[1:]) if (b-a).days==1]
print(f'\n== realised daily sd of the HH index perp (22:00Z hourly-candle close, consecutive weekdays): n={len(rets)} sd {statistics.stdev(rets):.4f}  first {days[0]} last {days[-1]}')
sd_perp=statistics.stdev(rets)
sp=[math.log(FRED_DAILY[b]/FRED_DAILY[a]) for a,b in (('2026-12-16','2026-12-17'),('2026-12-17','2026-12-18'))]+[math.log(2.99/3.22),math.log(2.70/2.99)]
print(f'== spot (FRED) log changes Dec 16->22 (4 steps, one spans a weekend): {[round(x,4) for x in sp]} rms {math.sqrt(sum(x*x for x in sp)/len(sp)):.4f}')
sd_spot=math.sqrt(sum(x*x for x in sp)/len(sp))

print('\n== Q2 implied sigma_d from the P4.00 mid, per frame (N remaining spot dates; 12-23,24,28,29,30,31 = 6 from 12-23 00:00Z; before that, 8 incl. 12-21,22)')
NDAYS=[datetime.datetime(2026,12,d,tzinfo=UTC) for d in (21,22,23,24,28,29,30,31)]
rows=[]
for ts,c,yb,ya,ybs,yas,ev in frames:
    if not(c and yb and ya): continue
    mid=(yb+ya)/2; t=Z(ts)
    N=sum(1 for d in NDAYS if d+datetime.timedelta(hours=24)>t)  # a date still counts as unknown until the end of that day
    sa=implied_sd(c,N,mid)
    ss=implied_sd(2.70,N,mid) if t>=FRED_PUB else None
    rows.append((t,c,mid,N,sa,ss,yb,ya,ybs,yas))
last_day=None
for t,c,mid,N,sa,ss,yb,ya,ybs,yas in rows:
    key=(t.strftime('%m-%d'),t.hour//6)
    if key!=last_day:
        print(f'  {t:%m-%d %H:%MZ} Pyth centre {c:.3f} P4.00 {yb:.2f}/{ya:.2f} mid {mid:.3f} N {N}  sd_d(Pyth-anchor) {sa if sa is None else round(sa,4)}  sd_d(spot 2.70 anchor) {ss if ss is None else round(ss,4)}')
        last_day=key
post=[r for r in rows if r[5] is not None]
print(f'\nframes at/after the spot publication ({FRED_PUB:%m-%d %H:%MZ}) with a two-sided P4.00: {len(post)}')
if post:
    print('  implied sd_d (spot-anchored) min/median/max: %.4f / %.4f / %.4f'%(min(r[5] for r in post),statistics.median(r[5] for r in post),max(r[5] for r in post)))
    print('  P4.00 mid min/median/max: %.3f / %.3f / %.3f ; YES bid min/max %.2f/%.2f ; best YES-bid size seen %.1f'%(min(r[2] for r in post),statistics.median(r[2] for r in post),max(r[2] for r in post),min(r[6] for r in post),max(r[6] for r in post),max(r[8] or 0 for r in post)))

print('\n== Q3 fair value of YES-4.00 on the last frame, S0 = 2.70 (last published spot), N = 6, by sd_d')
tl=rows[-1]; print(f'  last frame {tl[0]:%m-%d %H:%MZ}: quote {tl[6]:.2f}/{tl[7]:.2f}, bid size {tl[8]}, ask size {tl[9]}')
for name,sd in (('Dec spot rms, 4 steps',sd_spot),('HH index perp daily sd',sd_perp),('2 x Dec spot rms',2*sd_spot),('0.08',0.08),('0.10',0.10)):
    print(f'  sd_d {sd:.4f} ({name}): fair YES {p_max(2.70,sd,6):.4f}')
print('  if the quoter anchors on the Pyth centre instead (S0 = last centre %.3f, same sd_d = perp sd): fair YES %.4f'%(tl[1],p_max(tl[1],sd_perp,6)))
print('\n== fee arithmetic: buy NO at 1 - YES bid (sell the 4.00 rung to the bid)')
yb,ysz=tl[6],tl[8]
no=1-yb
for C in (10,50,100):
    fee=kalshi_fee(no,C)
    print(f'  C={C:3d} NO at {no:.2f}: taker fee ${fee:.2f} = {100*fee/C:.2f}c/contract; max win {100*(yb):.0f}c less fee = {100*(yb-fee/C):.2f}c; max loss {100*(no+fee/C):.2f}c')
print(f'  displayed YES bid size at that frame: {ysz}  -> max dollars of NO that can be bought at the bid = {ysz*no:.2f}')

print('\n== Q4 does the P4.00 quote follow the Pyth centre at all? (all frames with both)')
xs=[(r[1],r[2]) for r in rows]
def corr(a,b):
    ma,mb=statistics.mean(a),statistics.mean(b)
    sa=math.sqrt(sum((x-ma)**2 for x in a)); sb=math.sqrt(sum((y-mb)**2 for y in b))
    return sum((x-ma)*(y-mb) for x,y in zip(a,b))/(sa*sb)
print(f'  n frames {len(xs)}; level corr(Pyth centre, P4.00 mid) = {corr([x for x,_ in xs],[y for _,y in xs]):+.3f}')
dx=[b[0]-a[0] for a,b in zip(xs,xs[1:])]; dy=[b[1]-a[1] for a,b in zip(xs,xs[1:])]
print(f'  corr of frame-to-frame changes = {corr(dx,dy):+.3f}  (sd of centre change {statistics.stdev(dx):.4f}, of mid change {statistics.stdev(dy):.4f})')
pre=[(r[1],r[2],r[0]) for r in rows if r[0]<datetime.datetime(2026,12,23,0,0,tzinfo=UTC)]
print(f'  before 12-23 00:00Z ({len(pre)} frames): Pyth centre range {min(p[0] for p in pre):.3f}-{max(p[0] for p in pre):.3f}; P4.00 mid range {min(p[1] for p in pre):.3f}-{max(p[1] for p in pre):.3f}; distinct mids {len(set(round(p[1],3) for p in pre))}')
print('  (descriptive; the quoted mid is what the resting orders say, not a model output)')
# monotonicity of the NGASMAX ladder at each frame: bid(higher strike) <= ask(lower strike)
viol=0;tot=0
for f in fs:
    d=json.load(gzip.open(f,'rt'))
    r=sorted(((m['strike']['floor'],m.get('yb'),m.get('ya')) for m in d['markets'] if m.get('series')=='KXNGASMAX'))
    for (k0,b0,a0),(k1,b1,a1) in zip(r,r[1:]):
        if a0 is not None and b1 is not None:
            tot+=1
            if b1>a0+1e-9: viol+=1
print(f'  adjacent-rung monotonicity (bid of higher strike > ask of lower strike): {viol} violations in {tot} pair-frames')
