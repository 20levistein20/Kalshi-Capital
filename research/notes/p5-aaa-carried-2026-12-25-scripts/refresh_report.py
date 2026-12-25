"""What the carried clearing row-frames would have priced at with the next fresh level (look-forward, evaluation only).
python3 refresh_report.py par_refresh.pkl"""
import sys, pickle, datetime, collections, statistics as st
r = pickle.load(open(sys.argv[1], "rb")); F = r["funnel"]
UT = lambda t: datetime.datetime.fromtimestamp(t, datetime.UTC).strftime("%m-%d %H:%MZ")
P = {"min_edge": 0.04, "bound_edge": 0.03}
def side_of(x):
    ey, en, by = x["edge_y"], x["edge_n"], x["bound_y"]; c = []
    if ey is not None and (ey >= P["min_edge"] or (by is not None and by >= P["bound_edge"])): c.append((max(ey, by if by is not None else -9), "Y"))
    if en is not None and en >= P["min_edge"]: c.append((en, "N"))
    return max(c)[1] if c else None
def gross(x, s):
    fy = 0.5 * (x["p_lo"] + x["p_hi"]); return (fy - x["ya"]) if s == "Y" else ((1 - fy) - x["na"])
rows = []
for fr in F:
    for x in fr["rows"]:
        rf = x.get("refreshed")
        if rf is None or rf.get("p_lo") is None: continue
        s = side_of(x)
        d = {"utc": UT(fr["ts"]), "id": x["id"].split(":")[1], "und": x["und"], "S": x["B"]["S"], "N": x["B"]["N"], "S2": rf["B"]["S"], "N2": rf["B"]["N"], "side": s}
        if s:
            d["cons"] = x["edge_y"] if s == "Y" else x["edge_n"]; d["cons2"] = rf["edge_y"] if s == "Y" else rf["edge_n"]
            d["g"], d["g2"] = gross(x, s), gross(rf, s)
            d["still"] = d["cons2"] is not None and (d["cons2"] >= P["min_edge"] or (s == "Y" and rf["bound_y"] is not None and rf["bound_y"] >= P["bound_edge"]))
        rows.append(d)
print("carried tradeable row-frames re-priced with a later fresh level:", len(rows), "of which clear at the carried level:", sum(1 for d in rows if d["side"]))
for und in ("dsl", "gas"):
    cl = [d for d in rows if d["und"] == und and d["side"]]
    if not cl: print(und, "no clearing carried rows"); continue
    print(und, "clearing carried row-frames", len(cl), "still clear with the fresh level:", sum(1 for d in cl if d["still"]),
          "| mean cons edge carried %.4f -> fresh %.4f | mean gross %.4f -> %.4f" % (st.mean(d["cons"] for d in cl), st.mean(d["cons2"] for d in cl), st.mean(d["g"] for d in cl), st.mean(d["g2"] for d in cl)))
    for k, v in sorted(collections.Counter((d["id"], d["side"], d["S"], d["S2"], d["still"]) for d in cl).items()): print("   ", k, "row-frames", v)
print("the 12-24 07:34Z frame:", [d for d in rows if d["utc"] == "12-24 07:34Z"])
