import pickle, json, bisect, datetime, statistics as st
S=__import__("os").environ.get("P5_SCRATCH", "/tmp/p5_scratch")
import sys; pk=sys.argv[1] if len(sys.argv)>1 else S+"/base.pkl"
r=pickle.load(open(pk,"rb")); loo=pickle.load(open(S+"/loo.pkl","rb"))
tbl=json.load(open(S+"/fills_tbl.json"))
tsplit=r["tsplit"]; fts=[f["ts"] for f in r["funnel"]]
UT=lambda t: datetime.datetime.fromtimestamp(t, datetime.UTC).strftime("%m-%d %H:%MZ")
def pooled(und,half=None):
    xs=[x for rc in loo if rc["und"]==und and (half is None or (rc["ts"]<tsplit)==(half=="in")) for sd in "ab" for _,x in rc["errs"][sd]]
    return (sum(xs)/len(xs), len(xs)) if xs else (None,0)
E={}
for u in ("gas","dsl"):
    for h in (None,"in","out"):
        E[(u,h)]=pooled(u,h); print(u,h,E[(u,h)])
rows=[]
for b in tbl["buys"]:
    i=b["frame_i"]; rc=[x for x in loo if x["und"]==b["und"] and x["ts"]==fts[i]][0]
    xs=[x for sd in "ab" for _,x in rc["errs"][sd]]
    fr=sum(xs)/len(xs) if xs else None
    # strike
    row=[x for x in r["funnel"][i]["rows"] if x["id"]==b["id"]][0]; K=row["K"]
    near=[]
    for sd in "ab":
        ks=sorted(rc["errs"][sd],key=lambda t:abs(t[0]-K))[:2]; near+= [x for _,x in ks]
    nr=sum(near)/len(near) if near else None
    ser=E[(b["und"],None)][0]
    rows.append({**{k:b[k] for k in ("t","half","und","side","id","qty","px","booked_edge","tag_edge")},"K":K,"anchors_a":rc["n_a"],"anchors_b":rc["n_b"],"frame_loo":fr,"near_K_loo":nr,"series_loo":ser,
        "under2x_series_booked":b["booked_edge"]<2*ser,"under2x_series_tag":b["tag_edge"]<2*ser,
        "under2x_frame_booked":None if fr is None else b["booked_edge"]<2*fr,"under2x_frame_tag":None if fr is None else b["tag_edge"]<2*fr})
for x in rows: print({k:(round(v,4) if isinstance(v,float) else v) for k,v in x.items()})
for key in ("under2x_series_booked","under2x_series_tag","under2x_frame_booked","under2x_frame_tag"):
    vs=[x[key] for x in rows if x[key] is not None]
    print(key, sum(vs),"/",len(vs))
json.dump(rows,open(S+"/loo_fills.json","w"),indent=1,default=str)
# per-day LOO table
import collections
byday=collections.defaultdict(lambda: collections.defaultdict(list))
for rc in loo:
    d=datetime.datetime.fromtimestamp(rc["ts"],datetime.UTC).strftime("%m-%d")
    for sd in "ab":
        byday[(rc["und"],d)]["x"]+= [x for _,x in rc["errs"][sd]]
    byday[(rc["und"],d)]["nr"].append(rc["n_rungs"])
for k in sorted(byday):
    xs=byday[k]["x"]; nr=byday[k]["nr"]
    print(k, "LOO mean", None if not xs else round(sum(xs)/len(xs),3), "n",len(xs), "mean rungs", round(sum(nr)/len(nr),1), "frames", len(nr))
