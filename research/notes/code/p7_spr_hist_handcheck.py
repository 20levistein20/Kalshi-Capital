"""Hand recomputation of ONE week (26NOV11, R1, horizon 24 h) straight from the raw ledger files and the csv, without
engine.panel or p7_spr_hist_lib. Compare with the library's line printed by p7_spr_hist_ladder.py:
  R1 h= 24 26NOV11 K280 yes px 0.09 P_model 0.992 edge +89.6c win 0 net -9.6c ..."""
import csv, json, math, statistics as st, datetime as dt
from pathlib import Path
R = Path(__file__).resolve().parents[3]
H = R / "data/meta/panel/history"
mk = {}
for ln in open(H / "markets.jsonl"):
    r = json.loads(ln)
    if "KXSPRLVL-26NOV11" in r["id"] or "KXSPRLVL-26NOV04" in r["id"] or "KXSPRLVL-26OCT28" in r["id"]:
        mk[r["id"]] = r
ev = {k: v for k, v in mk.items() if "26NOV11" in k}
close = next(iter(ev.values()))["m"]["close"]
print("NOV11 close", dt.datetime.fromtimestamp(close, dt.timezone.utc), "rungs", sorted(int(v["m"]["strike"]["floor"]) for v in ev.values()))
res = {int(v["m"]["strike"]["floor"]): v["res"] for v in ev.values()}
print("results:", sorted(res.items()))
pr = {e: next(v["v"] for k, v in mk.items() if e in k and v.get("v") is not None) for e in ("26NOV04", "26OCT28")}
print("prints", pr)
# frame: last candle ts <= close - 24h
target = close - 24 * 3600
cand = {}
for day in ("2026-11-10", "2026-11-11"):
    p = H / "candles" / f"{day}.jsonl"
    for ln in open(p):
        r = json.loads(ln)
        if "KXSPRLVL-26NOV11" in r["id"]:
            cand[int(r["id"].split("-T")[1])] = r["c"]
best = max(row[0] for rows in cand.values() for row in rows if row[0] <= target)
print("target", dt.datetime.fromtimestamp(target, dt.timezone.utc), "last candle ts <=", dt.datetime.fromtimestamp(best, dt.timezone.utc))
q = {}
for K, rows in cand.items():
    for row in rows:
        if row[0] == best:
            q[K] = (row[1], row[2])
print("rung quotes (yb, ya) at that frame:", sorted(q.items()))
# model: R1 k=1: previous known print = NOV04 (release 11-04 15:29Z + 30 min) ; draw = OCT28 - NOV04
L1, L0 = pr["26NOV04"], pr["26OCT28"]
lhat = L1 - (L0 - L1)
print(f"L_m {L1} draw {L0-L1:.3f} L_hat {lhat:.3f}")
# s: sd of R1 1-step errors over last 12 weeks known (weeks ending <= 10-30), csv levels
lv = {dt.date.fromisoformat(r["week_ending"]): float(r["spr_mbbl"]) for r in csv.DictReader(open(R / "research/notes/storage-314-spr-weekly-2026.csv"))}
lv[dt.date(2026, 11, 13)] = 276.361   # panel print (thousand-bbl unit rule)
wk = sorted(lv)
e = []
for j in range(len(wk) - 1):                 # error of week j = L_j - (L_{j-1} - d_{j-1}) , d_{j-1} = L_{j-2} - L_{j-1}
    pass
errs = {}
for j in range(2, len(wk)):
    f = lv[wk[j-1]] - (lv[wk[j-2]] - lv[wk[j-1]])
    errs[wk[j]] = lv[wk[j]] - f
last = dt.date(2026, 10, 30)                  # latest week known at the 24 h frame
ks = [w for w in wk if w <= last][-12:]
es = [errs[w] for w in ks]
s = max(0.35, st.stdev(es))
print("errors used", [round(x, 2) for x in es], "s", round(s, 3))
phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
K = 280
yb, ya = q[K]
p_yes = 1 - phi((K - lhat) / s)
fee = 0.07 * ya * (1 - ya)
print(f"K{K}: ask {ya} P_yes {p_yes:.3f} edge {(p_yes-ya-fee)*100:+.1f}c; settled res {res[K]}; net {(res[K]-ya-fee)*100:+.1f}c")
