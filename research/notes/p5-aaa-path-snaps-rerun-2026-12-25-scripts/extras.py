"""Extra counts quoted in the note: level freshness of the fills' rows, and the 2x-LOO test on every row that cleared min_edge."""
import os, pickle, collections, sys
S = os.environ.get("P5_SCRATCH", "/tmp/p5_scratch")
r = pickle.load(open(sys.argv[1] if len(sys.argv) > 1 else S + "/base.pkl", "rb")); F = r["funnel"]
E = {"gas": 0.0645, "dsl": 0.1534}      # pooled bid+ask curve LOO MAE printed by loo.py
c = collections.Counter(); rows = []
for fr in F:
    for x in fr["rows"]:
        if x["why"] is None and x["B"]:
            c[("fresh" if x["B"]["fresh"] else "stale_level", x["und"])] += 1
            ey, en, by = x["edge_y"], x["edge_n"], x["bound_y"]
            if (ey is not None and ey >= 0.04) or (en is not None and en >= 0.04) or (by is not None and by >= 0.03):
                rows.append((x["und"], x["id"], max(v for v in (ey, en, by) if v is not None), x["B"]["fresh"]))
print("tradeable row-frames by level freshness", dict(c))
print("clearing row-frames", len(rows), "markets", sorted({x[1] for x in rows}), "stale-level", sum(1 for x in rows if not x[3]))
for u in E:
    q = [x for x in rows if x[0] == u]
    print(u, len(q), "max edge", round(max(x[2] for x in q), 3), "under 2x LOO:", sum(1 for x in q if x[2] < 2 * E[u]), "max edge/LOO", round(max(x[2] for x in q) / E[u], 2))
