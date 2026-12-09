"""CRO post-mortem P6-05 (2026-12-09), read-only replay. Runs P6-05 (p6_newrung_prop_maker) and P6-07 (its m1) start_of /
ladders / on_tick on every ledger snapshot with flat books and empty memory; counts which start_of branch binds,
in-window rungs, ladders and orders, then checks P6-05 in-window set and orders are subsets of P6-07s. See LESSONS.md ## P6-05."""
import glob, gzip, json, sys, collections, datetime as dt
sys.path.insert(0, "/home/claude/kalshi-capital")
from engine.model import Market
from engine.sdk import Context, History
from strategies.p6_sports import p6_newrung_prop_maker as A
from strategies.p6_sports import p6_newrung_prop_maker_m1 as B
ROOT="/home/claude/kalshi-capital"
f=lambda t: dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime('%m-%d %H:%M')
clsA=[c for c in vars(A).values() if isinstance(c,type) and c.__module__==A.__name__ and hasattr(c,'on_tick')][0]
clsB=[c for c in vars(B).values() if isinstance(c,type) and c.__module__==B.__name__ and hasattr(c,'on_tick')][0]
BOTS={"P6-05":clsA,"P6-07":clsB}
tot={b:collections.Counter() for b in BOTS}
quotes={b:{} for b in BOTS}
for fn in sorted(glob.glob(f"{ROOT}/data/snaps/*/*.json.gz")):
    s=json.load(gzip.open(fn)); now=s["ts"]
    line=[fn[-23:-8]]
    for bid,cls in BOTS.items():
        bot=cls(None); p=bot.p
        ms=[Market(d) for d in s["markets"]]
        view={"markets":ms,"by_id":{m["id"]:m for m in ms},"trades":{},"ext":{},"settled":{}}
        acct={"mem":{},"pos":{},"orders":[],"cash":2500.0,"watch":[]}
        ctx=Context(now=now,tick=1,bot=bid,pod="P6",cfg={},acct=acct,equity=2500.0,view=view,history=History([]),limits=None)
        c=collections.Counter()
        for m in ms:
            if m.series in p.series:
                c['rungs']+=1
                st=bot.start_of(m)
                if st is None: continue
                # which branch binds
                if m.exp and m.close and m.close-m.exp>=86400:
                    c['bind_exp' if m.exp-p.exp_after_start_h*3600 < m.close-48*3600 else 'bind_close']+=1
                if st-now<=p.buffer_min*60: c['past_stop']+=1
                elif st-now>p.max_days*86400: c['too_far']+=1
                else: c['in_window']+=1
        lad=bot.ladders(ctx); c['ladders']=len(lad)
        bot.on_tick(ctx)
        orders=[o for o in (getattr(ctx,'_orders',None) or getattr(ctx,'orders',None) or [])]
        c['orders']=len(orders)
        tot[bid]+=c
        line.append(f"{bid}: " + " ".join(f"{k}={v}" for k,v in sorted(c.items())))
    print(" | ".join(line))
for b in BOTS: print(b, dict(tot[b]))

print("--- subset check")
for fn in sorted(glob.glob(f"{ROOT}/data/snaps/*/*.json.gz")):
    s=json.load(gzip.open(fn)); now=s["ts"]; got={}
    for bid,cls in BOTS.items():
        bot=cls(None)
        ms=[Market(d) for d in s["markets"]]
        view={"markets":ms,"by_id":{m["id"]:m for m in ms},"trades":{},"ext":{},"settled":{}}
        acct={"mem":{},"pos":{},"orders":[],"cash":2500.0,"watch":[]}
        ctx=Context(now=now,tick=1,bot=bid,pod="P6",cfg={},acct=acct,equity=2500.0,view=view,history=History([]),limits=None)
        inw={m.id for m in ms if m.series in bot.p.series and bot.start_of(m) is not None and bot.p.buffer_min*60<bot.start_of(m)-now<=bot.p.max_days*86400}
        bot.on_tick(ctx)
        od=getattr(ctx,'_orders',None) or getattr(ctx,'orders',None) or []
        got[bid]=(inw,{json.dumps(o,sort_keys=True,default=str) if isinstance(o,dict) else repr(o) for o in od})
    a,b=got["P6-05"],got["P6-07"]
    if a[1] or a[0]:
        print(fn[-23:-8],"inwin 05⊆07:",a[0]<=b[0],"orders 05:",len(a[1]),"05⊆07:",a[1]<=b[1], list(a[1])[:1])
