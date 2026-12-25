"""LADDERFAIR-110 build: funnel counts and hindsight diagnostics on the ledger snaps, then unit tests of stop, window and
stand-aside logic on a synthetic ladder (research only; the hindsight block is NOT strategy input).
Run: python3 -I research/notes/ladderfair-110-build-funnel.py"""
import gzip, json, glob, collections
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'scripts'))
from engine.model import Obj, Market
from engine.sdk import Strategy
from strategies.p1_crude.p1_ladder_loo_rv import LadderLooRv as L
from fund.subjects import subject_key
import engine.fees as F
cfg=json.load(open(str(ROOT/'config/fund.json')))
class FakeCtx:
    def __init__(s, now, mkts, memory):
        s.now=now; s.markets=mkts; s.memory=memory; s.orders=[]; s.logs=[]; s.limits=Obj({"market_loss":500.0,"subject_loss":1500.0,"size_mult":1.0}); s.equity=10000.0; s.positions={}
        s.by={m.id:m for m in mkts}
    def get(s,i): return s.by.get(i.rsplit(':',1)[0] if i.endswith((':Y',':N')) else i)
    def pos(s,t): return 0.0
    def subject(s,m): return subject_key(m)
    def cost_per(s,mid,px,maker=False): return px+F.fee(cfg,s.by[mid],px,100,maker)/100.0
    def buy(s,tok,qty,fair,limit=None,**k): s.orders.append((tok,qty,fair,limit,k.get('tag')))
    def sell(s,*a,**k): pass
    def log(s,m): s.logs.append(m)
b=L(); tot=collections.Counter(); rows=[]; devs=[]
for f in sorted(glob.glob(str(ROOT/'data/snaps/*/*.json.gz'))):
    d=json.load(gzip.open(f))
    mk=[Market(m) for m in d['markets']]
    ctx=FakeCtx(d['ts'],mk,{})
    b.on_tick(ctx)
    for k,v in ctx.memory['last'].items(): tot[k]+=v
    if ctx.orders: rows.append((f[-20:],ctx.orders))
    # deviations for report
print(dict(tot)); 
for r in rows: print(r)

# diagnostics: |fair-mid| distribution and (edge before margin) distribution over assessed rungs
import statistics
sett=json.load(open(str(ROOT/'data/meta/settled.json')))
devs=[];edges=[];per_series=collections.Counter(); ev_live=collections.Counter()
for f in sorted(glob.glob(str(ROOT/'data/snaps/*/*.json.gz'))):
    d=json.load(gzip.open(f)); mk=[Market(m) for m in d['markets']]
    ctx=FakeCtx(d['ts'],mk,{})
    evs={}
    for m in mk:
        if m.series in b.SERIES and m.strike and m.strike.get('type')=='greater' and m.close and m.close>ctx.now:
            evs.setdefault(m.event,[]).append(m)
    for ev,rungs in evs.items():
        ms,ks,mids=b.clean_rungs(rungs)
        inband=sum(1 for p in mids if .08<=p<=.92)
        if len(ms)<8 or inband<4 or b.stand_aside(ctx,ev,rungs,{}): continue
        ev_live[(rungs[0].series,ev)]+=1
        for m,mid,(fair,c,w,rms,why) in zip(ms,mids,b.loo(ks,mids,.03,1.0,8)):
            if fair is None or rms>.03 or not .1<=fair<=.9: continue
            dev=fair-mid; devs.append(abs(dev))
            ey=fair-ctx.cost_per(m.id,m.ya); en=(1-fair)-ctx.cost_per(m.id,m.na or 1-m.yb)
            edges.append(max(ey,en))
print('assessed',len(devs),'mean|dev| %.4f median %.4f p90 %.4f max %.4f'%(statistics.mean(devs),statistics.median(devs),sorted(devs)[int(.9*len(devs))],max(devs)))
es=sorted(edges); print('best edge after fee: median %.4f p90 %.4f p99 %.4f max %.4f ; n>=0.04: %d  n>=0.03: %d n>=0.02: %d'%(statistics.median(es),es[int(.9*len(es))],es[int(.99*len(es))],es[-1],sum(e>=.04 for e in es),sum(e>=.03 for e in es),sum(e>=.02 for e in es)))
print('live event-ticks by event:',dict(ev_live))

# hindsight diagnostic (NOT in the strategy): Brier of LOO fair vs the rung's own mid, on rungs with |dev|>=thr
def outcome(mid_id):
    v=sett.get(mid_id); 
    return None if v is None else (v[0] if isinstance(v,list) else v)
import math
rows=[]
for f in sorted(glob.glob(str(ROOT/'data/snaps/*/*.json.gz'))):
    d=json.load(gzip.open(f)); mk=[Market(m) for m in d['markets']]
    ctx=FakeCtx(d['ts'],mk,{})
    evs={}
    for m in mk:
        if m.series in b.SERIES and m.strike and m.strike.get('type')=='greater' and m.close and m.close>ctx.now:
            evs.setdefault(m.event,[]).append(m)
    for ev,rungs in evs.items():
        ms,ks,mids=b.clean_rungs(rungs)
        inband=sum(1 for p in mids if .08<=p<=.92)
        if len(ms)<8 or inband<4 or b.stand_aside(ctx,ev,rungs,{}): continue
        for m,mid,(fair,c,w,rms,why) in zip(ms,mids,b.loo(ks,mids,.03,1.0,8)):
            if fair is None or rms>.03 or not .1<=fair<=.9: continue
            y=outcome(m.id)
            if y is None: continue
            rows.append((fair-mid,fair,mid,y,ev))
print('rows with outcome',len(rows))
for thr in (0.0,0.02,0.03,0.04,0.05):
    sel=[r for r in rows if abs(r[0])>=thr]
    if not sel: continue
    bf=sum((r[1]-r[3])**2 for r in sel)/len(sel); bm=sum((r[2]-r[3])**2 for r in sel)/len(sel)
    # signed: realised outcome minus mid, signed by dev direction
    sg=sum((r[3]-r[2])*(1 if r[0]>0 else -1) for r in sel)/len(sel)
    print('thr %.2f n %d events %d Brier fair %.4f mid %.4f  mean signed (y-mid)*sign(dev) %.4f'%(thr,len(sel),len({r[4] for r in sel}),bf,bm,sg))

# signed bias of fair-mid by fair bucket
bk=collections.defaultdict(list)
for r in rows:
    pass


# ---- unit tests of the order logic on a synthetic ladder
from engine.sdk import norm_cdf
now=1_800_000_000.0
def mkt(k,p,ser='KXBRENTD',ev='K:EV1'):
    yb=round(p-0.005,3); ya=round(p+0.005,3)
    return Market({'id':'K:%s-X-T%s'%(ser,k),'event':ev,'series':ser,'close':now+6*3600,'yb':yb,'ya':ya,'ybs':400.0,'yas':400.0,'nb':round(1-ya,3),'na':round(1-yb,3),'nbs':400.0,'nas':400.0,'fee':['k',1.0,0],'strike':{'type':'greater','floor':k,'cap':None}})
ks=[86+0.5*i for i in range(13)]
ps=[min(0.99,max(0.01,1-norm_cdf((k-88.4)/0.9))) for k in ks]
def run(held=None, entry=None, tweak=None):
    mk=[mkt(k,p) for k,p in zip(ks,ps)]
    if tweak: tweak(mk)
    ctx=FakeCtx(now,mk,{"ef":{}} if entry is None else {"ef":{entry[0]:[entry[1],now-100]}})
    if held:
        tok,q,avg=held
        ctx.positions={tok:Obj(q=q,avg=avg,ev='K:EV1')}
        ctx.pos=lambda t,q=q,tok=tok: q if t==tok else 0.0
    sells=[]; ctx.sell=lambda tok,q,limit=None,**k: sells.append((tok,q,limit,k.get('tag')))
    L().on_tick(ctx); return ctx,sells
mid_k=88.5; tokY='K:KXBRENTD-X-T88.5:Y'; tokN='K:KXBRENTD-X-T88.5:N'
c,s=run(held=(tokY,10,0.45),entry=(tokY,0.60)); print('YES held entry fair .60, now ~.456, bid>=avg-.01 ->',s, c.memory['last'].get('stops'))
c,s=run(held=(tokY,10,0.60),entry=(tokY,0.60)); print('same but bid .451 < avg .60-.01 (underwater) ->',s)
c,s=run(held=(tokY,10,0.45),entry=(tokY,0.50)); print('move only 0.044 ->',s)
c,s=run(held=(tokN,10,0.53),entry=(tokN,0.30)); print('NO held entry fair(YES) .30, now .456 move .156, NO bid .544>=.54 ->',s)
# entry on a displaced rung, both sides, one per event, 2-rung cap
def disp(mk):
    for m in mk:
        if m.strike['floor']==88.5: m.yb-=0.09; m.ya-=0.09; m.nb=round(1-m.ya,3); m.na=round(1-m.yb,3)
c,s=run(tweak=disp); print('displaced -9c rung orders:',c.orders, c.logs)
# late window: close in 30 min
def late(mk):
    for m in mk: m.close=now+30*60
c,s=run(tweak=lambda mk:(disp(mk),late(mk))); print('late orders',c.orders,c.logs)
# KXWTI pre-settle: close-14400 within 60min -> stand aside
def wti(mk):
    for m in mk: m.close=now+4*3600+30*60; m.series='KXWTI'
c,s=run(tweak=lambda mk:(disp(mk),wti(mk))); print('WTI 30min before settle orders',c.orders,c.logs)
def wti2(mk):
    for m in mk: m.close=now+6*3600; m.series='KXWTI'
c,s=run(tweak=lambda mk:(disp(mk),wti2(mk))); print('WTI 2h before settle orders',c.orders,c.logs)
# opposite side held -> no buy
c,s=run(held=(tokN,10,0.5),entry=(tokN,0.5),tweak=disp); print('opposite held ->',c.orders)
# decided ladder
def decided(mk):
    for m in mk:
        p=0.99 if m.strike['floor']<88.4 else 0.01
        m.yb=p-0.005 if p>0.5 else 0.005; m.ya=p+0.005 if p<0.5 else 0.995
c,s=run(tweak=decided); print('decided ->',c.orders,c.logs)
