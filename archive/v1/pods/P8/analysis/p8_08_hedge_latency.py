"""P8-08 hedge latency: how many maker ("sweep bid") contracts were hedged within two fast ticks?

Thesis premise (STRUCTARB-002 maker side): a resting boundary bid fills when a taker sweeps ONE strike, so the
neighbour leg is still there to take next tick. Pre-declared kill: < 70% of filled contracts hedged within two
ticks (judged at 30 days). This script measures it from the ledger's fills only (read-only on data/).

Matching: each sweep-bid fill is paired FIFO with later sweep-hedge fills on the same event (the hedge is a
different strike of the same event). Latency = hedge ts - bid ts. Unmatched quantity = naked leg.
Usage: python3 pods/P8/analysis/p8_08_hedge_latency.py [--data data] [--bot P8-08]
"""
import argparse, glob, json, os, datetime as D

FAST = 120.0  # config/fund.json fast_seconds


def event_of(inst):
    tick = inst.split(":", 2)[1]
    return tick.rsplit("-", 1)[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--bot", default="P8-08")
    a = ap.parse_args()
    fills = []
    for f in sorted(glob.glob(os.path.join(a.data, "fills", "*.jsonl"))):
        for ln in open(f):
            r = json.loads(ln)
            if r.get("bot") == a.bot and r.get("side") == "buy":
                fills.append(r)
    fills.sort(key=lambda r: r["ts"])
    bids = [dict(r, left=float(r["qty"])) for r in fills if r.get("tag") == "sweep bid"]
    hedges = [dict(r, left=float(r["qty"])) for r in fills if r.get("tag") == "sweep hedge"]
    tot = fast2 = 0.0
    print(f"{'bid fill (UTC)':15} {'maker leg':44} {'qty':>4}  hedged@latency")
    for b in bids:
        tot += b["qty"]
        parts = []
        for h in hedges:
            if b["left"] <= 0:
                break
            if h["left"] <= 0 or h["ts"] < b["ts"] - 1 or event_of(h["inst"]) != event_of(b["inst"]):
                continue
            q = min(b["left"], h["left"])
            b["left"] -= q
            h["left"] -= q
            lat = h["ts"] - b["ts"]
            if lat <= 2 * FAST:
                fast2 += q
            parts.append(f"{q:g}@{lat/60:.1f}min")
        if b["left"] > 0:
            parts.append(f"{b['left']:g} NAKED")
        t = D.datetime.fromtimestamp(b["ts"], D.timezone.utc).strftime("%m-%d %H:%M:%S")
        print(f"{t:15} {b['inst'][2:46]:44} {b['qty']:>4g}  {', '.join(parts)}")
    print(f"\nsets (bid fills): {len(bids)}; maker contracts: {tot:g}; hedged within 2 fast ticks: {fast2:g} "
          f"({(fast2 / tot if tot else 0):.0%}); pre-declared kill threshold 70%")


if __name__ == "__main__":
    main()
