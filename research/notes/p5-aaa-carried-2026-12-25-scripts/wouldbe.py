"""Counterfactual entries: every clearing row-frame of the PARENT (position limits ignored) bought at the ask, marked at the bid of the
same token +3 h and +24 h later (clipped to the last frame, flagged), gross of fees. Clusters = (market, side, UTC day, fresh/carried);
the first row-frame of a cluster is the entry. Evaluation only. python3 wouldbe.py parent.pkl [csv]"""
import sys, pickle, bisect, datetime, collections, csv, statistics as st
r = pickle.load(open(sys.argv[1], "rb")); F = r["funnel"]; fts = [f["ts"] for f in F]
UT = lambda t: datetime.datetime.fromtimestamp(t, datetime.UTC).strftime("%m-%d %H:%MZ")
DAY = lambda t: datetime.datetime.fromtimestamp(t, datetime.UTC).strftime("%m-%d")
P = {"min_edge": 0.04, "bound_edge": 0.03}
def tokbid(j, mid, side):
    for x in F[j]["rows"]:
        if x["id"] == mid: return x["yb"] if side == "Y" else x["nb"]
def mark(i, mid, side, dt):
    j = bisect.bisect_left(fts, fts[i] + dt - 1e-6); clip = j >= len(F); j = min(j, len(F) - 1)
    return tokbid(j, mid, side), clip
cl = {}
for i, fr in enumerate(F):
    for x in fr["rows"]:
        if x["why"] is not None or not x.get("B"): continue
        ey, en, by = x["edge_y"], x["edge_n"], x["bound_y"]
        sides = []
        if ey is not None and (ey >= P["min_edge"] or (by is not None and by >= P["bound_edge"])): sides.append("Y")
        if en is not None and en >= P["min_edge"]: sides.append("N")
        for s in sides:
            px = x["ya"] if s == "Y" else x["na"]
            if px is None: continue
            key = (x["id"].split(":")[1], s, DAY(fr["ts"]), bool(x["B"]["fresh"]))
            if key in cl: cl[key]["n"] += 1; continue
            m3, c3 = mark(i, x["id"], s, 3 * 3600); m24, c24 = mark(i, x["id"], s, 24 * 3600)
            cl[key] = {"utc": UT(fr["ts"]), "und": x["und"], "px": px, "n": 1, "m3": None if m3 is None else m3 - px, "m24": None if m24 is None else m24 - px, "c24": c24, "cons": ey if s == "Y" else en}
print("cluster entries (market, side, UTC day, fresh):", len(cl))
for k, v in sorted(cl.items(), key=lambda kv: kv[1]["utc"]):
    print(" ", v["utc"], k[0], k[1], "fresh" if k[3] else "CARRIED", "px %.2f" % v["px"], "row-frames", v["n"], "cons edge %.3f" % v["cons"], "mk+3h", None if v["m3"] is None else round(v["m3"], 3), "mk+24h", None if v["m24"] is None else round(v["m24"], 3), "(clipped)" if v["c24"] else "")
for g, lab in ((True, "fresh"), (False, "carried")):
    for und in ("all", "gas", "dsl"):
        v = [c for k, c in cl.items() if k[3] == g and (und == "all" or c["und"] == und)]
        a3 = [c["m3"] for c in v if c["m3"] is not None]; a24 = [c["m24"] for c in v if c["m24"] is not None and not c["c24"]]
        print(lab, und, "clusters", len(v), "mean mk+3h", None if not a3 else round(st.mean(a3), 4), "mean mk+24h (unclipped, n %d)" % len(a24), None if not a24 else round(st.mean(a24), 4))
if len(sys.argv) > 2:
    w = csv.writer(open(sys.argv[2], "w")); w.writerow(["utc", "market", "side", "day", "fresh", "px", "row_frames", "cons_edge", "mk_3h", "mk_24h", "mk24_clipped"])
    for k, v in sorted(cl.items(), key=lambda kv: kv[1]["utc"]): w.writerow([v["utc"], k[0], k[1], k[2], k[3], v["px"], v["n"], round(v["cons"], 4), v["m3"], v["m24"], v["c24"]])
