"""Independent events and what has settled. An event = (underlying, settlement date of the market ticker). python3 events.py parent.pkl v1.pkl"""
import sys, pickle, json, re, collections, datetime
ROOT = "/home/claude/kalshi-capital"
S = json.load(open(ROOT + "/data/meta/settled.json"))
PATH = ("KXAAAGASMAXM", "KXAAAGASMINM", "KXAAAGASMAX", "KXAAAGASMIN", "KXDIESELMAXY", "KXDIESELMINY")
paths_settled = {k: v for k, v in S.items() if k.split(":")[1].split("-")[0] in PATH}
print("settled.json entries:", len(S), "| path-series entries (any):", len(paths_settled), paths_settled)
ev = lambda mid: ("diesel" if "DIESEL" in mid else "gas", mid.split(":")[1].split("-")[1])
for p in sys.argv[1:]:
    r = pickle.load(open(p, "rb")); F = r["funnel"]
    tr, cl = set(), set()
    for fr in F:
        for x in fr["rows"]:
            if x["why"] is None: tr.add(x["id"])
    fills = {f["inst"].rsplit(":", 1)[0] for f in r["fills"]}
    print(p.split("/")[-1], "| tradeable markets", len(tr), "events", len({ev(i) for i in tr}), "| traded markets", sorted(fills),
          "| events traded", sorted({ev(i) for i in fills}), "| settled among traded:", [S.get(i) for i in fills])
