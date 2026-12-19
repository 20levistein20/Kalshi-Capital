"""P2 maker fill-vintage audit (read-only on data/). Maker analog of the CRO's P8-10 lesson (LESSONS.md, 12-11).

Mechanism (engine/broker.py `_rest`, `process_resting`; engine/fetch.py): a resting order is stamped o.ts = tick `now`
(set BEFORE the fetch), but the book that priced it was fetched up to `ms` later. At the next tick it fills on prints
with ts > o.ts. A print in (now_prev, now_prev + ms_prev] may predate the book the quote was priced from: the quote is
effectively back-dated. Prints already delivered in the previous tick are deduped by trade id, so this window can only
be hit by prints the previous tick did not deliver (market not yet a trade target, the 150-market cap, API lag).

For each P2 maker fill (data/fills), take the recorder's prints for that tick (data/episodes/*/steps.jsonl.gz) on the
same ticker that reach the fill price in the order's token. Classify the fill:
  CLEAN      every reaching print is after now_prev + ms_prev (after the quote's information could exist)
  AMBIGUOUS  some reaching print lies in (now_prev, now_prev + ms_prev]  (upper bound: the order may be older)
  NOPRINT    no reaching print found in the step (recorder gap) -> reported, not classified
Usage: python3 pods/P2/research/maker_vintage_audit.py
"""
import glob
import gzip
import json
from collections import defaultdict

EPS = 1e-6

ticks = [json.loads(l) for l in open("data/ticks.jsonl")]
ticks.sort(key=lambda t: t["ts"])
tick_ts = [t["ts"] for t in ticks]

fills = []
for f in sorted(glob.glob("data/fills/*.jsonl")):
    for l in open(f):
        r = json.loads(l)
        if r.get("pod") == "P2" and r.get("maker"):
            fills.append(r)

want = {r["inst"].split(":")[1] for r in fills}
# The recorder accumulates every fast tick's prints (carry rec_tape) and flushes them at the next slow step for markets
# we hold or rest in (engine/recorder.py record_step), so the union over steps is the delivered tape per ticker.
prints = defaultdict(dict)  # ticker -> {(ts, yp, n, side): print}
for f in sorted(glob.glob("data/episodes/*/steps.jsonl.gz")):
    with gzip.open(f, "rt") as fh:
        for line in fh:
            for t in json.loads(line).get("trades") or []:
                if t["t"] in want:
                    prints[t["t"]][(t["ts"], t["yp"], t["n"], t["side"])] = t
tick_by_ts = {round(t["ts"]): t for t in ticks}


def prev_tick(ts):
    best = None
    for t in ticks:
        if t["ts"] < ts - 1:
            best = t
        else:
            break
    return best


rows = []
for r in fills:
    _, tk, tok = r["inst"].split(":")
    pv = prev_tick(r["ts"])
    reach = []
    cur = tick_by_ts.get(round(r["ts"])) or {"ts": r["ts"], "ms": 0}
    hi_k = cur["ts"] + cur.get("ms", 0) / 1000.0
    for p in prints.get(tk, {}).values():
        if pv is None or not (pv["ts"] < p["ts"] <= hi_k):
            continue
        px = p["yp"] if tok == "Y" else round(1 - p["yp"], 6)
        if (r["side"] == "buy" and px <= r["px"] + EPS) or (r["side"] == "sell" and px >= r["px"] - EPS):
            reach.append(p)
    if not reach or pv is None:
        cls = "NOPRINT"
        lag = None
    else:
        lo, hi = pv["ts"], pv["ts"] + pv.get("ms", 0) / 1000.0
        cls = "AMBIGUOUS" if any(lo < p["ts"] <= hi for p in reach) else "CLEAN"
        lag = round(min(p["ts"] for p in reach) - hi, 1)
    fair = r.get("fair")
    if fair is not None and tok == "N":
        fair = 1.0 - fair                      # `fair` is the YES probability (CHWY MEMB:N 0.53 vs fair .45 -> edge .02)
    edge = None if fair is None else ((fair - r["px"]) if r["side"] == "buy" else (r["px"] - fair))
    rows.append((r["bot"], r["inst"], r["side"], r["qty"], r["px"], cls, lag, edge, r["ts"]))

agg = defaultdict(lambda: [0, 0.0, 0.0, 0])
for b, inst, side, q, px, cls, lag, edge, ts in rows:
    a = agg[(b, cls)]
    a[0] += 1
    a[1] += q
    if edge is not None:
        a[2] += edge * q
        a[3] += q
print(f"P2 maker fills: {len(rows)}  (ticks {len(ticks)}, tickers with prints {len(prints)}/{len(want)})")
print(f"{'bot':6} {'class':10} {'fills':>5} {'contracts':>9} {'edge@fill c/ct':>14}")
for (b, cls), (n, q, e, qe) in sorted(agg.items()):
    print(f"{b:6} {cls:10} {n:5d} {q:9.0f} {(100 * e / qe if qe else float('nan')):14.2f}")
tot = defaultdict(lambda: [0, 0.0])
for b, inst, side, q, px, cls, lag, edge, ts in rows:
    tot[cls][0] += 1
    tot[cls][1] += q
print("totals:", {k: (v[0], round(v[1])) for k, v in tot.items()})
print("\nAMBIGUOUS / NOPRINT fills (lag = first reaching print minus end of previous tick's fetch, s):")
for row in rows:
    if row[5] != "CLEAN":
        b, inst, side, q, px, cls, lag, edge, ts = row
        print(f"  {b} {inst} {side} {q:g}@{px} {cls} lag={lag} edge={None if edge is None else round(edge, 3)} ts={ts:.0f}")

# NOPRINT diagnosis: where is the nearest reaching print, relative to the fill tick's `now`?
print("\nNOPRINT: age of the latest reaching print at or before the fill tick's fetch end (s, negative = before fill now):")
ages = []
for r in fills:
    _, tk, tok = r["inst"].split(":")
    cur = tick_by_ts.get(round(r["ts"])) or {"ts": r["ts"], "ms": 0}
    hi_k = cur["ts"] + cur.get("ms", 0) / 1000.0
    pv = prev_tick(r["ts"])
    reach = []
    for p in prints.get(tk, {}).values():
        px = p["yp"] if tok == "Y" else round(1 - p["yp"], 6)
        if (r["side"] == "buy" and px <= r["px"] + EPS) or (r["side"] == "sell" and px >= r["px"] - EPS):
            reach.append(p["ts"])
    inwin = [t for t in reach if pv is not None and pv["ts"] < t <= hi_k]
    if inwin:
        continue
    before = [t for t in reach if t <= hi_k]
    ages.append(None if not before else round(max(before) - r["ts"]))
print("  ", sorted(ages, key=lambda a: (a is None, a)))
