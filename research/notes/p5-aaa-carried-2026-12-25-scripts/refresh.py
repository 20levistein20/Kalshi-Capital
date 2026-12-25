"""Pass 2 (evaluation only): re-price every carried tradeable row-frame of the parent with the level of the next FRESH frame (look-forward).
python3 refresh.py parent_pass1.pkl out.pkl"""
import sys, pickle
sys.path.insert(0, "/home/claude/kalshi-capital/research/notes/p5-aaa-carried-2026-12-25-scripts")
import harness
r1 = pickle.load(open(sys.argv[1], "rb")); F = r1["funnel"]
S_by = {}
for i, fr in enumerate(F):
    for x in fr["rows"]:
        if x.get("B"): S_by.setdefault((i, x["und"]), (x["B"]["S"], x["B"]["N"], x["B"]["fresh"]))
ov = {}
for (i, und), (S, N, fresh) in S_by.items():
    if fresh: continue
    for j in range(i + 1, len(F)):
        v = S_by.get((j, und))
        if v and v[2]:
            ov[(i, und)] = (v[0], v[1]); break
print("carried (frame, und) with a later fresh level:", len(ov))
r2 = harness.replay(r1["path"], r1["params"], None, loo=False, override=ov)
pickle.dump(r2, open(sys.argv[2], "wb")); print(len(r2["fills"]), "fills")
