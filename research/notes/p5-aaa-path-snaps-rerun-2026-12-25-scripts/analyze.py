import sys, pickle, json, math, bisect, datetime, re, statistics as st, gzip, glob
ROOT="/home/claude/kalshi-capital"; sys.path.insert(0,ROOT); sys.path.insert(0,ROOT+"/scripts")
import backtest as bt
from engine.model import wrap
from engine.sdk import norm_cdf
from strategies.p5_path.p5_aaa_path import AAAPathParity as A
S=__import__("os").environ.get("P5_SCRATCH", "/tmp/p5_scratch")
pk = sys.argv[1] if len(sys.argv)>1 else S+"/base.pkl"
r=pickle.load(open(pk,"rb"))
F=r["funnel"]; fills=r["fills"]; tsplit=r["tsplit"]
fts=[f["ts"] for f in F]
UT=lambda t: datetime.datetime.fromtimestamp(t, datetime.UTC).strftime("%m-%d %H:%MZ")
half=lambda t: "in" if t<tsplit else "out"
und_of=lambda tok: "dsl" if "DIESEL" in tok else "gas"
def frame_idx(t): return bisect.bisect_right(fts,t)-1
P=dict(A.PARAMS)
# ---------- fills table
buys=[f for f in fills if f["side"]=="buy"]; sells=[f for f in fills if f["side"]=="sell"]
def rowfor(i,mid):
    for x in F[i]["rows"]:
        if x["id"]==mid: return x
def bid_at(i, tok):
    mid=tok.rsplit(":",1)[0]; x=rowfor(i,mid)
    if x is None: return None
    return x["yb"] if tok.endswith(":Y") else x["nb"]
out={"fills":[]}
# FIFO per token
open_lots={}
trips=[]
for f in sorted(fills,key=lambda f:f["ts"]):
    tok=f["inst"]
    if f["side"]=="buy": open_lots.setdefault(tok,[]).append(dict(f))
    else:
        q=f["qty"]
        while q>0 and open_lots.get(tok):
            l=open_lots[tok][0]; take=min(q,l["qty"])
            trips.append({"tok":tok,"qty":take,"entry":l["px"],"exit":f["px"],"t_in":l["ts"],"t_out":f["ts"],"fee":l["fee"]*take/l["qty"]+f["fee"]*take/f["qty"],"l":l})
            l["qty"]-=take; q-=take
            if l["qty"]==0: open_lots[tok].pop(0)
last=len(F)-1
open_pos=[]
for tok,ls in open_lots.items():
    for l in ls:
        if l["qty"]>0:
            mk=bid_at(last,tok)
            open_pos.append({"tok":tok,"qty":l["qty"],"entry":l["px"],"mark":mk,"t_in":l["ts"],"fee":l["fee"]*l["qty"]/ l["qty"],"l":l})
print("round trips",len(trips),"open",len(open_pos))
# per buy fill markouts
rows=[]
for f in buys:
    tok=f["inst"]; i=frame_idx(f["ts"]); x=rowfor(i,tok.rsplit(":",1)[0])
    m={}
    for lab,k in (("+1f",1),("+6f",6),("+48f",48)):
        j=min(i+k,last); m[lab]=bid_at(j,tok)
    m["final"]=bid_at(last,tok)
    tag=float(re.search(r"edge ([0-9.]+)",f["tag"]).group(1))
    rows.append({"ts":f["ts"],"t":UT(f["ts"]),"half":half(f["ts"]),"und":und_of(tok),"side":tok[-1],"id":tok.rsplit(":",1)[0],"qty":f["qty"],"px":f["px"],"fee":f["fee"],
                 "booked_edge":f["edge"],"tag_edge":tag,"fair_yes":f["fair"],"p_lo":x and x["p_lo"],"p_hi":x and x["p_hi"],"frame_i":i,"marks":m})
out["buys"]=rows
for x in rows:
    print(x["t"],x["half"],x["und"],x["side"],x["id"][-22:],x["qty"],"@",x["px"],"booked",round(x["booked_edge"],4),"tag",x["tag_edge"],"fairYes",x["fair_yes"],"bracket",None if x["p_lo"] is None else (round(x["p_lo"],3),round(x["p_hi"],3)),"marks",x["marks"])
# P&L attribution by lot: realised by trips, open by final mark; fees: entry fee always, exit fee on sell
def lots():
    L=[]
    for t in trips:
        L.append({"tok":t["tok"],"t_in":t["t_in"],"qty":t["qty"],"gross":(t["exit"]-t["entry"])*t["qty"],"fee":t["fee"],"kind":"closed"})
    for o in open_pos:
        L.append({"tok":o["tok"],"t_in":o["t_in"],"qty":o["qty"],"gross":((o["mark"] if o["mark"] is not None else o["entry"])-o["entry"])*o["qty"],"fee":o["l"]["fee"],"kind":"open"})
    return L
L=lots()
def agg(filt,label):
    ls=[l for l in L if filt(l)]
    g=sum(l["gross"] for l in ls); fe=sum(l["fee"] for l in ls)
    print(f"{label:28s} lots {len(ls)} gross {g:+.3f} fees {fe:.3f} net {g-fe:+.3f}")
    return {"lots":len(ls),"gross":round(g,3),"fees":round(fe,3),"net":round(g-fe,3)}
out["pnl"]={}
for hf in ("in","out","all"):
    for u in ("gas","dsl","all"):
        for sd in ("Y","N","all"):
            k=f"{hf}/{u}/{sd}"
            out["pnl"][k]=agg(lambda l,hf=hf,u=u,sd=sd:(hf=="all" or half(l["t_in"])==hf) and (u=="all" or und_of(l["tok"])==u) and (sd=="all" or l["tok"][-1]==sd),k)
out["trips"]=[{k:v for k,v in t.items() if k!="l"} for t in trips]
# order-level
orders=[o for fr in F for o in fr["orders"]]
print("orders",len(orders),"taker buys",sum(1 for o in orders if o["op"]=="buy" and not o["post_only"]),"quotes",sum(1 for o in orders if o["op"]=="buy" and o["post_only"]),"sells",sum(1 for o in orders if o["op"]=="sell"))
json.dump(out,open(S+"/fills_tbl.json","w"),indent=1,default=str)
