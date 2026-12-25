"""How wrong is the carried level? For each tradeable carried row-frame: S_carried minus S at the first FRESH frame after it
(look-forward, evaluation only: no decision uses it) for the same underlying and window end; by UTC hour; clearing rows flagged.
python3 carried_error.py parent.pkl"""
import sys, pickle, datetime, collections, statistics as st
r = pickle.load(open(sys.argv[1], "rb")); F = r["funnel"]
H = lambda t: datetime.datetime.fromtimestamp(t, datetime.UTC).hour
UT = lambda t: datetime.datetime.fromtimestamp(t, datetime.UTC).strftime("%m-%d %H:%MZ")
P = {"min_edge": 0.04, "bound_edge": 0.03}
# per (und): list of (frame idx, S, fresh, N) from any tradeable row of that und
S_by = collections.defaultdict(dict)       # und -> i -> (S, fresh, N)
for i, fr in enumerate(F):
    for x in fr["rows"]:
        if x.get("B"):
            S_by[x["und"]].setdefault(i, (x["B"]["S"], x["B"]["fresh"], x["B"]["N"]))
def next_fresh(und, i):
    for j in range(i + 1, len(F)):
        v = S_by[und].get(j)
        if v and v[1]:
            return j, v
    return None, None
errs = collections.defaultdict(list); byhour = collections.Counter(); clr = []
seen = set()
for i, fr in enumerate(F):
    for x in fr["rows"]:
        if x["why"] is None and x.get("B") and not x["B"]["fresh"]:
            byhour[(x["und"], H(fr["ts"]))] += 1
            j, v = next_fresh(x["und"], i)
            if v is None: continue
            e = x["B"]["S"] - v[0]
            if (x["und"], i) not in seen:
                seen.add((x["und"], i)); errs[x["und"]].append(e)
            ey, en, by = x["edge_y"], x["edge_n"], x["bound_y"]
            if (ey is not None and (ey >= P["min_edge"] or (by is not None and by >= P["bound_edge"]))) or (en is not None and en >= P["min_edge"]):
                clr.append((UT(fr["ts"]), x["id"].split(":")[1], round(x["B"]["S"], 4), round(v[0], 4), round(e, 4), UT(F[j]["ts"])))
print("carried tradeable row-frames by (und, UTC hour):", sorted(byhour.items()))
for u, e in errs.items():
    a = [abs(z) for z in e]
    print(u, "carried frames with a later fresh level:", len(e), "mean |S carried - S next fresh| %.4f median %.4f max %.4f; share > 1c: %.0f%%; signed mean %+.4f" % (st.mean(a), st.median(a), max(a), 100 * sum(1 for z in a if z > 0.01) / len(a), st.mean(e)))
print("clearing carried row-frames (utc, id, S carried, S next fresh, diff, next fresh frame):", len(clr))
c = collections.Counter((x[1], x[2], x[3]) for x in clr)
for k, v in sorted(c.items()): print("  ", k, "row-frames", v)
print("share of clearing carried row-frames with |diff| > 1c:", sum(1 for x in clr if abs(x[4]) > 0.01), "/", len(clr))
