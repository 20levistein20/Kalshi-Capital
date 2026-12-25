import sys, importlib.util, json, copy, collections
ROOT="/home/claude/kalshi-capital"
sys.path.insert(0, ROOT); sys.path.insert(0, ROOT+"/research/notes")
spec=importlib.util.spec_from_file_location("fun", ROOT+"/research/notes/maker811_funnel.py")
fun=importlib.util.module_from_spec(spec); spec.loader.exec_module(fun)
from strategies.p8_flow.p8_fastclock_flat_maker import FastClockFlatMaker as B
SER=B.PARAMS["series"]
frames=fun.load_frames()
tape=json.load(open(ROOT+"/data/meta/perp_tape.json")); bars=json.load(open(ROOT+"/data/meta/perp_bars.json"))

def mk(snap, pos=None, orders=None):
    hist=fun.slice_hist(tape,bars,snap["ts"])
    acct={"mem":{"fl":{p:99 for p in SER.values()}},"orders":list(orders or []),"pos":dict(pos or {}),"cash":10000.0,"watch":[],"perp":{}}
    ctx,view,acct=fun.make_ctx(snap,hist,1,acct=acct)
    bot=B(); bot.perp_state=lambda c,p:"flat"
    return ctx,bot,acct
def run(snap,pos=None,orders=None):
    ctx,bot,acct=mk(snap,pos,orders)
    bot.on_tick(ctx)
    return ctx,bot,acct

def P(q): return {"q":q,"avg":0.5,"fee":0.0,"open":0,"real":0.0,"mk":0.5,"bq":0.0,"fsum":0.0}

# pick the frame with most wanted buys under forced flat and empty positions
best=None
for sn in frames[-40:]:
    ctx,bot,acct=run(sn)
    n=collections.Counter(fun.series_of_tok(ctx,o["inst"]) for o in ctx.orders)
    if best is None or sum(n.values())>best[0]: best=(sum(n.values()),sn,n)
print("baseline frame ts",best[1]["ts"],"orders per series (no positions):",dict(best[2]))
snap=best[1]
ctx0,_,_=run(snap)
ids=lambda s:[m.id for m in ctx0.markets if m.series==s][:3]
print("sample ids KXWTI:",ids("KXWTI"))
H=B.held

print("\n== (1) prefix collisions")
ctx,bot,acct=mk(snap,{"K:KXWTIW-26DEC2918-T70:Y":P(40),"K:KXWTIDIRY-26DEC31-T1:N":P(30),"K:KXWTIMAX-26-T1:Y":P(20),"K:KXWTI-26DEC2918-T78.49:Y":P(7)})
for s in ["KXWTI","KXWTIW","KXWTIDIRY","KXWTIMAX","KXGOLDD","KXBRENTD"]: print(" held(%s)="%s,H(ctx,s))
ctx,bot,acct=mk(snap,{"K:KXWTIW-26DEC2918-T70:Y":P(40),"K:KXWTIDIRY-26DEC31-T1:N":P(30),"K:KXWTIMAX-26-T1:Y":P(20)})
print(" KXWTI held with only look-alike positions:",H(ctx,"KXWTI"))
bot.on_tick(ctx); print(" on_tick KXWTI wanted orders with look-alike pos:",sum(1 for o in ctx.orders if fun.series_of_tok(ctx,o["inst"])=="KXWTI"),"(baseline",best[2].get("KXWTI",0),")")
# reverse: KXWTI position must not count against KXWTIW / KXGOLDD style
ctx,bot,acct=mk(snap,{"K:KXWTI-26DEC2918-T78.49:Y":P(60)})
print(" held(KXWTIW) with only KXWTI pos:",H(ctx,"KXWTIW"),"; held(KXWTI):",H(ctx,"KXWTI"))
# Old-version prefix-sensitivity not applicable.

print("\n== (2) YES and NO both counted")
ctx,bot,acct=mk(snap,{"K:KXWTI-26DEC2918-T78.49:Y":P(10),"K:KXWTI-26DEC2918-T78.49:N":P(15)})
print(" held(KXWTI) Y10+N15 =",H(ctx,"KXWTI"))
ctx,bot,acct=mk(snap,{"K:KXWTI-26DEC2918-T78.49:Y":P(10),"K:KXWTI-26DEC2918-T78.49:N":P(-4)})
print(" Y10 + N(-4) (short) =",H(ctx,"KXWTI"))

print("\n== (3) market not in ctx.markets still counted")
ctx,bot,acct=mk(snap,{"K:KXWTI-20DEC0101-T55:Y":P(33)})
print(" id in ctx.markets:",any(m.id=="K:KXWTI-20DEC0101-T55" for m in ctx.markets),"; held =",H(ctx,"KXWTI"),"; old formula =",sum(ctx.pos(m.token('Y'))+ctx.pos(m.token('N')) for m in ctx.markets if m.series=="KXWTI"))

print("\n== (4) odd token shapes")
odd={"garbage":P(1),"K:":P(1),"K::Y":P(1),"K:-:Y":P(1),"P:KXWTIFUTURE":P(5),"K:KXWTI:Y":P(2),"K:KXWTI-A:B-C:Y":P(3),"K::":P(1),"":P(1),"K:KXWTI-26-T1:Y":{"avg":1},"K:KXWTI-26-T2:N":{"q":None}, "K:KXWTI-26-T3:N":{"q":"abc"}}
for k,v in odd.items():
    ctx,bot,acct=mk(snap,{k:v})
    try:
        bot.on_tick(ctx); print(" %-18r ok  held(KXWTI)=%s"%(k,H(ctx,"KXWTI")))
    except Exception as e: print(" %-18r CRASH %s: %s"%(k,type(e).__name__,e))
ctx,bot,acct=mk(snap,odd)
try: bot.on_tick(ctx); print(" all together: ok")
except Exception as e: print(" all together CRASH",type(e).__name__,e)

print("\n== (5) ctx.positions shape")
ctx,bot,acct=mk(snap,{"K:KXWTI-26DEC2918-T78.49:Y":P(12.5)})
v=ctx.positions["K:KXWTI-26DEC2918-T78.49:Y"]; print(" type",type(v).__name__,"repr",dict(v),"| .q =",v.q,type(v.q).__name__)
ctx,bot,acct=mk(snap,{"K:KXWTI-26DEC2918-T78.49:Y":P(0.0)}); print(" q=0.0 ->",H(ctx,"KXWTI"))

print("\n== (6) cap behaviour")
SR="KXWTI"
for held_q in (49,50,51,120):
    ctx0,_,_=mk(snap); 
    # resting orders: those the bot wanted at baseline, injected as resting, so a stale one must be cancelled
    cb,bb,ab=run(snap); wanted=[o for o in cb.orders if fun.series_of_tok(cb,o["inst"])==SR]
    rest=[{"id":100+i,"inst":o["inst"],"side":"buy","qty":o["qty"],"limit":o["limit"]-0.01,"exp":9,"ts":0,"tag":"x"} for i,o in enumerate(wanted)]
    ctx,bot,acct=mk(snap,{"K:KXWTI-26DEC2918-T78.49:Y":P(held_q)},rest)
    n_rest=len(ctx.resting)
    bot.on_tick(ctx)
    new=[o for o in ctx.orders if fun.series_of_tok(ctx,o["inst"])==SR]
    other=[o for o in ctx.orders if fun.series_of_tok(ctx,o["inst"])!=SR]
    print(" held=%d: held()=%s baseline_wants=%d resting_before=%d resting_after_cancel=%d new_buys_KXWTI=%d new_buys_other_series=%d"%(held_q,H(ctx,SR),len(wanted),n_rest,len([o for o in ctx.resting if fun.series_of_tok(ctx,o['inst'])==SR]),len(new),len(other)))
