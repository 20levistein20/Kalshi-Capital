import pickle, json, datetime, collections, csv, sys
ROOT="/home/claude/kalshi-capital"; sys.path.insert(0,ROOT)
from strategies.p5_path.p5_aaa_path import AAAPathParity as A
S=__import__("os").environ.get("P5_SCRATCH", "/tmp/p5_scratch")
pk=sys.argv[1] if len(sys.argv)>1 else S+"/base.pkl"; csvout=sys.argv[2] if len(sys.argv)>2 else S+"/funnel.csv"
r=pickle.load(open(pk,"rb")); F=r["funnel"]; tsplit=r["tsplit"]
P=dict(A.PARAMS)
import re
if len(sys.argv)>3: P.update(json.loads(sys.argv[3]))
D=lambda t: datetime.datetime.fromtimestamp(t,datetime.UTC).strftime("%m-%d")
cols=["ts","utc","half","rows","few_anchors","other_pre_price_block","priced","blocked_after_pricing","tradeable","clear_min_edge","clear_with_px_size","orders_taker","orders_quote","orders_sell","fills_in_frame",
      "gas_rows","gas_few_anchors","gas_priced","dsl_rows","dsl_few_anchors","dsl_priced"]
W=csv.writer(open(csvout,"w")); W.writerow(cols)
tot=collections.Counter(); why_tot=collections.Counter(); by_half=collections.defaultdict(collections.Counter)
events=collections.defaultdict(set)   # stage -> set of (und,day)
ids=collections.defaultdict(set)
fts=[f["ts"] for f in F]
import bisect
fill_frames=collections.Counter(bisect.bisect_right(fts,f["ts"])-1 for f in r["fills"])
for i,fr in enumerate(F):
    h="in" if fr["ts"]<tsplit else "out"
    c=collections.Counter()
    for x in fr["rows"]:
        u=x["und"]; c["rows"]+=1; c[u+"_rows"]+=1
        w=x["why"]
        why_tot[(u,w or "ok")]+=1
        priced=x["p_lo"] is not None
        if w and w.startswith("few_anchors"): c["few_anchors"]+=1; c[u+"_few_anchors"]+=1
        elif not priced: c["other_pre_price_block"]+=1
        if priced:
            c["priced"]+=1; c[u+"_priced"]+=1
            if w: c["blocked_after_pricing"]+=1
        if priced: events["priced"].add((u,D(fr["ts"]))); ids["priced"].add(x["id"])
        if w is None:
            c["tradeable"]+=1; events["tradeable"].add((u,D(fr["ts"]))); ids["tradeable"].add(x["id"])
            ey,en,by=x["edge_y"],x["edge_n"],x["bound_y"]
            ok_e=(ey is not None and ey>=P["min_edge"]) or (en is not None and en>=P["min_edge"]) or (by is not None and by>=P["bound_edge"])
            if ok_e: c["clear_min_edge"]+=1; events["clear_min_edge"].add((u,D(fr["ts"]))); ids["clear_min_edge"].add(x["id"])
            cy=(x["ya"] is not None and P["px_lo"]<=x["ya"]<=P["px_hi"] and (x["yas"] or 0)>=P["min_ask_size"] and ((ey is not None and ey>=P["min_edge"]) or (by is not None and by>=P["bound_edge"])))
            cn=(x["na"] is not None and P["px_lo"]<=x["na"]<=P["px_hi"] and (x["ybs"] or 0)>=P["min_ask_size"] and en is not None and en>=P["min_edge"])
            if cy or cn:
                c["clear_with_px_size"]+=1; events["clear_with_px_size"].add((u,D(fr["ts"]))); ids["clear_with_px_size"].add(x["id"])
    for o in fr["orders"]:
        if o["op"]=="buy" and not o["post_only"]:
            c["orders_taker"]+=1; u=("dsl" if "DIESEL" in o["tok"] else "gas"); events["orders_taker"].add((u,D(fr["ts"]))); ids["orders_taker"].add(o["tok"])
        elif o["op"]=="buy": c["orders_quote"]+=1; u=("dsl" if "DIESEL" in o["tok"] else "gas"); events["orders_quote"].add((u,D(fr["ts"]))); ids["orders_quote"].add(o["tok"])
        else: c["orders_sell"]+=1
    c["fills_in_frame"]=fill_frames.get(i,0)
    W.writerow([fr["ts"],datetime.datetime.fromtimestamp(fr["ts"],datetime.UTC).strftime("%m-%d %H:%MZ"),h]+[c[k] for k in cols[3:]])
    tot.update(c); by_half[h].update(c)
    by_half[h]["frames"]+=1
print("frames",len(F))
keys=["rows","few_anchors","other_pre_price_block","priced","blocked_after_pricing","tradeable","clear_min_edge","clear_with_px_size","orders_taker","orders_quote","orders_sell"]
for h in ("in","out"): print(h, by_half[h]["frames"], {k:by_half[h][k] for k in keys})
print("all",{k:tot[k] for k in keys+["gas_rows","gas_few_anchors","gas_priced","dsl_rows","dsl_few_anchors","dsl_priced"]})
print("why totals",sorted(why_tot.items()))
for st in ("priced","tradeable","clear_min_edge","clear_with_px_size","orders_taker","orders_quote"):
    print(st,"distinct (und,UTC day) events",len(events[st]),sorted(events[st])[:20],"distinct market ids",len(ids[st]))
# frames with gas priced / tradeable
print("frames with >=1 gas priced row:",sum(1 for fr in F if any(x["und"]=="gas" and x["p_lo"] is not None for x in fr["rows"])), "frames with >=1 gas few_anchors:",sum(1 for fr in F if any(x["und"]=="gas" and (x["why"] or "").startswith("few_anchors") for x in fr["rows"])))
last_gas=[fr["ts"] for fr in F if any(x["und"]=="gas" and x["p_lo"] is not None for x in fr["rows"])]
print("last gas priced frame", datetime.datetime.fromtimestamp(last_gas[-1],datetime.UTC) if last_gas else None)
# per day table
bd=collections.defaultdict(collections.Counter)
for fr in F:
    d=D(fr["ts"]); bd[d]["frames"]+=1
    for x in fr["rows"]:
        bd[d]["rows"]+=1
        if (x["why"] or "").startswith("few_anchors"): bd[d]["few"]+=1
        if x["p_lo"] is not None: bd[d]["priced"]+=1
        if x["why"] is None:
            bd[d]["trade"]+=1
            ey,en,by=x["edge_y"],x["edge_n"],x["bound_y"]
            if (ey is not None and ey>=P["min_edge"]) or (en is not None and en>=P["min_edge"]) or (by is not None and by>=P["bound_edge"]): bd[d]["clear"]+=1
    for o in fr["orders"]:
        if o["op"]=="buy" and not o["post_only"]: bd[d]["taker"]+=1
        elif o["op"]=="buy": bd[d]["quote"]+=1
for d in sorted(bd): print(d,dict(bd[d]))
