"""P2-03 kill-rule tally from its own fills (READ-ONLY: reads data/fills and a results JSON, writes nothing).

  python3 pods/P2/research/mention_tally.py [--results pods/P2/research/mention_results_provisional.json]

Pre-registered kill rule (P2-03 card): after 20 calls AND 800 filled contracts, retire if the mean signed
settlement markout per filled contract < +0.25c, or net P&L < -$300.

Per fill: payout = result for a :Y instrument, 1 - result for :N. Signed markout per contract =
(payout - px) for a buy, (px - payout) for a sell (inventory exits). P&L = sum(markout x qty). Fees are 0
on these maker fills (checked: every row's fee field is printed if non-zero). Events whose strikes are not
all in the results file are reported as open.
"""
import argparse
import collections
import glob
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ap = argparse.ArgumentParser()
ap.add_argument("--results", default=os.path.join(ROOT, "pods/P2/research/mention_results_provisional.json"))
ap.add_argument("--bot", default="P2-03")
a = ap.parse_args()

res = {k: v for k, v in json.load(open(a.results)).items() if k.startswith("KX") and v in ("yes", "no")}
rows = []
for f in sorted(glob.glob(os.path.join(ROOT, "data/fills/*.jsonl"))):
    for line in open(f):
        r = json.loads(line)
        if r.get("bot") == a.bot and r.get("side") in ("buy", "sell") and "KXEARNINGSMENTION" in r.get("inst", ""):
            rows.append(r)

ev = collections.defaultdict(lambda: {"q": 0.0, "pnl": 0.0, "open": 0.0, "n": 0, "fee": 0.0})
for r in rows:
    tick, side = r["inst"][2:].rsplit(":", 1)
    e = ev[tick.rsplit("-", 1)[0]]
    e["n"] += 1
    e["fee"] += r.get("fee") or 0.0
    if tick not in res:
        e["open"] += r["qty"]
        continue
    y = 1.0 if res[tick] == "yes" else 0.0
    pay = y if side == "Y" else 1.0 - y
    e["q"] += r["qty"]
    e["pnl"] += (pay - r["px"]) * r["qty"] * (1 if r["side"] == "buy" else -1) - (r.get("fee") or 0.0)

print(f"results: {os.path.relpath(a.results, ROOT)}   fills scanned: {len(rows)}")
print(f"{'event':42s} {'fills':>5s} {'contracts':>9s} {'P&L $':>8s} {'c/ct':>7s} {'unresolved ct':>13s}")
tq = tp = 0.0
calls = 0
for k in sorted(ev):
    e = ev[k]
    cpc = 100 * e["pnl"] / e["q"] if e["q"] else float("nan")
    print(f"{k:42s} {e['n']:5d} {e['q']:9.0f} {e['pnl']:+8.2f} {cpc:+7.1f} {e['open']:13.0f}"
          + (f"  fee {e['fee']:.2f}" if e["fee"] else ""))
    if e["q"] and not e["open"]:
        calls += 1
        tq += e["q"]
        tp += e["pnl"]
print(f"\nresolved calls {calls} / 20, contracts {tq:.0f} / 800, net ${tp:+.2f} (kill < -$300), "
      f"mean signed markout {100 * tp / tq if tq else float('nan'):+.2f}c/ct (kill < +0.25c once both counts are met)")
