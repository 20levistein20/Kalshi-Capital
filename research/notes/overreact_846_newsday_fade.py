# OVERREACT-846 measurement: fade-the-news-hour on the perp-less retail-fuel DAILY ladders (KXAAAGASD, KXDIESELD), scored on settled outcomes.
# Read-only on data/ (data/snaps, data/meta/settled.json). Run from the repo root: python3 -I research/notes/overreact_846_newsday_fade.py
# PRE-DECLARED (written before any outcome-conditioned number was printed; the only data-derived choice is none):
#  centre c_t   = 0.5 crossing of two-sided rung mids, adjacent rungs <= 0.0101 apart (OVERREACT-828 convention).
#  shock m_t    = c_t - c_{t-2 frames} (about 60 min), needs both centres, t-2..t inside one event, frame at least 90 min before close (<= 03:29Z).
#  trigger      = |m_t| >= THETA = 0.5 cents (one rung step; fixed here, not tuned).
#  fade trade   = buy the side AGAINST the shock (shock up -> buy NO) on the rung whose mid is nearest 0.50 (both sides quoted, spread <= 4c),
#                 at the ask, 1 contract, fee ceil(0.07*C*P*(1-P)) with C=100 per lot-of-100 / 100 (cents), hold to settlement. follow = the other side.
#  unit of inference = EVENT-DAY (first trigger of the day for the primary; all triggers reported as secondary). 7 settled events only.
#  slope test   = R_t = print_mid - c_t on m_t over ALL eligible frames; b<0 overshoot (fade), b>0 under-reaction (follow); jackknife over events.
import gzip,json,glob,datetime,collections,math,statistics as S,random
def utc(t): return datetime.datetime.fromtimestamp(t,datetime.UTC)
THETA=0.5; LAG=2; MINTTC_H=1.5
SET=json.load(open('data/meta/settled.json'))
def strike(i): return float(i.split('-')[-1].lstrip('T'))
FR=collections.defaultdict(dict)   # (series,event)-> ts -> {strike: row}
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f))
    for m in d['markets']:
        if m['series'] in ('KXAAAGASD','KXDIESELD'):
            FR[(m['series'],m['event'])].setdefault(d['ts'],{})[strike(m['id'])]=dict(id=m['id'],yb=m.get('yb'),ya=m.get('ya'),close=m['close'])
def centre(rows):
    pts=sorted((k,(r['yb']+r['ya'])/2) for k,r in rows.items() if r['yb'] is not None and r['ya'] is not None)
    c=None
    for (k1,p1),(k2,p2) in zip(pts,pts[1:]):
        if p1>=.5>=p2 and p1>p2 and k2-k1<=0.0101: c=(k1+(p1-.5)/(p1-p2)*(k2-k1),k1,k2)
    return c
def outcome_bracket(ev_rows):
    ys=[];ns=[]
    for k,r in ev_rows.items():
        v=SET.get(r['id'])
        if v: (ys if v[0]==1.0 else ns).append(k)
    if not ys or not ns: return None
    lo,hi=max(ys),min(ns)
    return (lo,hi) if lo<hi else None
def fee(p): return math.ceil(7*100*p*(1-p)-1e-6)/100.0/100.0   # taker fee for C=100 contracts = ceil(0.07*C*P*(1-P)) rounded UP to the cent, per contract in dollars
def settle_yes(k,br): return 1.0 if k<=br[0] else (0.0 if k>=br[1] else None)
EV=[]
for (ser,ev),fr in sorted(FR.items()):
    allrows={}
    for t,rows in fr.items():
        for k,r in rows.items(): allrows[k]=r
    br=outcome_bracket(allrows)
    if br is None: continue
    EV.append((ser,ev,fr,br))
print('settled events with a full bracket:',len(EV)); 
for ser,ev,fr,br in EV: print('  ',ser,ev.split('-')[-1],'print in (%.3f,%.3f] mid %.4f'%(br[0],br[1],(br[0]+br[1])/2),'frames',len(fr))
rows_slope=[]; trig=[]; allfr=0; cov=0
for ser,ev,fr,br in EV:
    pm=(br[0]+br[1])/2
    ts=sorted(fr); close=next(iter(fr[ts[0]].values()))['close']
    cs={t:centre(fr[t]) for t in ts}
    first=True
    for i,t in enumerate(ts):
        if i<LAG: continue
        allfr+=1
        if cs[t] is None or cs[ts[i-LAG]] is None: continue
        c=cs[t][0]; c0=cs[ts[i-LAG]][0]
        if (close-t)<MINTTC_H*3600: continue
        if t-ts[i-LAG]>75*60: continue
        cov+=1
        m=100*(c-c0); R=100*(pm-c)
        rows_slope.append((ev,m,R))
        if abs(m)>=THETA:
            # ATM rung
            cand=[(abs((r['yb']+r['ya'])/2-.5),k,r) for k,r in fr[t].items() if k in cs[t][1:] and r['ya']-r['yb']<=0.04+1e-9]  # ATM rung = one of the two rungs straddling the 0.5 crossing
            if not cand: continue
            _,k,r=min(cand,key=lambda x:x[0])
            y=settle_yes(k,br)
            if y is None: continue
            side_fade='NO' if m>0 else 'YES'
            def pnl(side):
                if side=='YES': p=r['ya']; win=y
                else: p=1-r['yb']; win=1-y
                return 100*(win-p-fee(p)),p
            pf,pff=pnl(side_fade); pw,pww=pnl('YES' if side_fade=='NO' else 'NO')
            trig.append(dict(ev=ev,ser=ser,t=utc(t).strftime('%m-%d %H:%MZ'),m=m,k=k,fade_px=pff,fade=pf,follow=pw,first=first,R=R))
            first=False
print('\nframes with lag>=2:',allfr,' eligible (centres, >=90min to close, lag<=75min):',cov)
print('\nTRIGGERS (|m|>=%.1fc over ~60 min):'%THETA,len(trig),'on',len({x["ev"] for x in trig}),'event-days')
for x in trig: print('  %s %s %s m=%+.2fc  ATM K=%.3f fade-px %.2f  R(print-c)=%+.2fc  fade net %+.1fc  follow net %+.1fc %s'%(x['ser'],x['ev'].split('-')[-1],x['t'],x['m'],x['k'],x['fade_px'],x['R'],x['fade'],x['follow'],'(first of day)' if x['first'] else ''))
def ci(v,B=4000,seed=1):
    rnd=random.Random(seed); n=len(v)
    if n<2: return (float('nan'),)*2
    ms=sorted(S.mean(rnd.choice(v) for _ in range(n)) for _ in range(B)); return ms[int(.05*B)],ms[int(.95*B)]
prim=[x for x in trig if x['first']]
for name,sel in (('PRIMARY first trigger per event-day',prim),('secondary all triggers (clustered mean by event-day)',None)):
    if sel is None:
        by=collections.defaultdict(list)
        for x in trig: by[x['ev']].append(x)
        fadev=[S.mean(y['fade'] for y in v) for v in by.values()]; folv=[S.mean(y['follow'] for y in v) for v in by.values()]
    else: fadev=[x['fade'] for x in sel]; folv=[x['follow'] for x in sel]
    if not fadev: print(name,': no trades'); continue
    print('\n%s: n=%d independent event-days'%(name,len(fadev)))
    print('  fade   mean net %+.2fc  90%% bootstrap [%+.1f,%+.1f]  wins %d/%d'%(S.mean(fadev),*ci(fadev),sum(v>0 for v in fadev),len(fadev)))
    print('  follow mean net %+.2fc  90%% bootstrap [%+.1f,%+.1f]'%(S.mean(folv),*ci(folv)))
# slope of R on m over all eligible frames, jackknife by event
def ols(pts):
    sxx=sum(m*m for _,m,_ in pts); sxy=sum(m*R for _,m,R in pts)
    return sxy/sxx if sxx>0 else float('nan')
evs=sorted({e for e,_,_ in rows_slope})
b=ols(rows_slope)
jk=[ols([p for p in rows_slope if p[0]!=e]) for e in evs]
n=len(evs); jm=S.mean(jk); se=math.sqrt((n-1)/n*sum((x-jm)**2 for x in jk))
print('\nSLOPE of R=(print_mid-c_t) on m=(c_t-c_{t-2}), through origin, all eligible frames: n frames=%d, events=%d'%(len(rows_slope),n))
print('  b = %+.3f   delete-one-event jackknife se %.3f  (90%% t-interval, df=%d: %+.3f .. %+.3f)'%(b,se,n-1,b-2.015*se if n==6 else b-1.943*se if n==7 else float('nan'),b+2.015*se if n==6 else b+1.943*se if n==7 else float('nan')))
print('  leave-one-event-out b:',['%s %+.2f'%(e.split('-')[-1][:5]+('G' if 'AAA' in e else 'D'),x) for e,x in zip(evs,jk)])
print('  frames with |m|>=THETA: %d; sd of m over eligible frames %.3fc; sd of R %.3fc'%(sum(abs(m)>=THETA for _,m,_ in rows_slope),S.pstdev([m for _,m,_ in rows_slope]),S.pstdev([R for _,_,R in rows_slope])))
# Fee arithmetic
print('\nFEE ARITHMETIC taker ceil(0.07*C*P*(1-P)), C=100 per lot-of-100, cents per contract:')
for p in (.5,.6,.7,.8,.9): print('  P=%.2f fee %.2fc'%(p,100*fee(p)))
print('  binary ATM P&L sd about %.0fc per contract; one-sided 5%% / 80%% power minimum detectable mean = 2.49*50/sqrt(n): n=2 -> %.0fc, n=7 -> %.0fc, n=30 -> %.0fc; n for a 3c edge = %d independent bets'%(50,2.49*50/2**.5,2.49*50/7**.5,2.49*50/30**.5,(2.49*50/3)**2))

# ---- EXPLORATORY (not pre-declared; 4 lags x 2 time-to-close buckets = 8 cells; the primary slope above is the only confirmatory one) ----
print('\nEXPLORATORY slope b of R on m by lag (frames) and time-to-close bucket (8 cells; read as a shape, not as 8 tests):')
def slope_cells(lag,lo_h,hi_h):
    pts=[]
    for ser,ev,fr,br in EV:
        pm=(br[0]+br[1])/2; ts=sorted(fr); close=next(iter(fr[ts[0]].values()))['close']
        cs={t:centre(fr[t]) for t in ts}
        for i,t in enumerate(ts):
            if i<lag or cs[t] is None or cs[ts[i-lag]] is None: continue
            h=(close-t)/3600
            if not (lo_h<=h<hi_h) or t-ts[i-lag]>(lag*30+15)*60: continue
            pts.append((ev,100*(cs[t][0]-cs[ts[i-lag]][0]),100*(pm-cs[t][0])))
    if len(pts)<10: return None
    evs=sorted({e for e,_,_ in pts}); b=ols(pts); jk=[ols([p for p in pts if p[0]!=e]) for e in evs]
    n=len(evs); jm=S.mean(jk); se=math.sqrt((n-1)/n*sum((x-jm)**2 for x in jk))
    return len(pts),n,b,se
for lag in (1,2,4,8):
    for lo,hi,name in ((1.5,8,'1.5-8h to close'),(8,30,'>8h to close')):
        r=slope_cells(lag,lo,hi)
        print('  lag %d frames, %-16s'%(lag,name),'n=%d frames, %d events, b=%+.2f (jackknife se %.2f)'%r if r else 'insufficient')
# which events carry the continuation: per-event slope and the net centre drift from first to last eligible frame
print('\nPer-event: centre at first frame, centre at last frame >=90 min before close, print mid (cents above 3.30 gas / 4.90 diesel):')
for ser,ev,fr,br in EV:
    pm=(br[0]+br[1])/2; ts=sorted(fr); close=next(iter(fr[ts[0]].values()))['close']; base=3.30 if ser=='KXAAAGASD' else 4.90
    cs=[(t,centre(fr[t])) for t in ts if (close-t)>=MINTTC_H*3600]; cs=[(t,c[0]) for t,c in cs if c]
    print('  %s %s: first %s c=%.2f  last %s c=%.2f  print %.2f  (centre error at first %+.2fc, at last %+.2fc)'%(ser,ev.split('-')[-1],utc(cs[0][0]).strftime('%m-%d %H:%MZ'),100*(cs[0][1]-base),utc(cs[-1][0]).strftime('%m-%d %H:%MZ'),100*(cs[-1][1]-base),100*(pm-base),100*(pm-cs[0][1]),100*(pm-cs[-1][1])))
