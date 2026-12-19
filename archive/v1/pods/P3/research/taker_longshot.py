"""Who loses on crypto ladders? Taker-side calibration of KXBTC/KXETH(+D) trade prints vs settlement (read-only).

Question (P3-06 kill condition, P3-04's cheap-YES fills): do TAKERS who buy the cheap side of a crypto bracket or
threshold (pay <= 20c for YES or for NO) win less often than the price they pay? A maker that sells to them earns
price - win rate (maker fee 0); the unconditional snapshot calibration does not answer this, because a maker is
filled only by takers, so the conditional-on-taker sample is the right one.

Data: data/episodes/*/steps.jsonl.gz trade prints (taker side 'yes' = taker bought YES at yp; 'no' = taker bought NO
at 1 - yp), deduplicated on (ticker, ts, yp, n, side); outcomes from data/episodes/*/settlement.json. Only markets
with a recorded outcome are used. No look-ahead: each print is scored against its own market's settled result.
Outcomes missing from the ledger come from --outcomes (connector get_market). Inference is clustered by SUBJECT
(underlying x close): all prints on one ladder share one underlying path.

Usage: python3 pods/P3/research/taker_longshot.py [--series KXBTC,KXETH,KXBTCD,KXETHD] [--min-n 1]
"""
import argparse
import collections
import glob
import gzip
import json
import math
import os


def load(series, extra=None):
    outcome, meta, prints = {}, {}, {}
    if extra and os.path.exists(extra):
        for line in open(extra):
            if line.startswith("#") or "," not in line:
                continue
            t, r = line.strip().split(",")
            if r in ("yes", "no"):
                outcome[t] = 1.0 if r == "yes" else 0.0
    for d in sorted(glob.glob("data/episodes/*/")):
        if os.path.exists(d + "settlement.json"):
            for k, v in json.load(open(d + "settlement.json")).items():
                if v is not None:
                    outcome[k] = float(v)
        if os.path.exists(d + "metadata.json"):
            for k, v in json.load(open(d + "metadata.json")).get("markets", {}).items():
                meta[k] = v
        if not os.path.exists(d + "steps.jsonl.gz"):
            continue
        with gzip.open(d + "steps.jsonl.gz", "rt") as f:
            for line in f:
                for t in json.loads(line).get("trades", []):
                    if t["t"].split("-")[0] not in series:
                        continue
                    key = (t["t"], t["ts"], t["yp"], t["n"], t["side"])
                    prints[key] = t
    return outcome, meta, list(prints.values())


def clustered(rows):
    """rows: (subject, weight, value). Weighted mean and a cluster-robust SE over subjects."""
    w = sum(r[1] for r in rows)
    if w <= 0:
        return None
    mu = sum(r[1] * r[2] for r in rows) / w
    by = collections.defaultdict(float)
    for s, wt, v in rows:
        by[s] += wt * (v - mu)
    g = len(by)
    var = sum(x * x for x in by.values()) / (w * w) * (g / (g - 1) if g > 1 else float("nan"))
    return mu, math.sqrt(var) if var == var else float("nan"), g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", default="KXBTC,KXETH,KXBTCD,KXETHD")
    ap.add_argument("--min-n", type=float, default=1.0)
    ap.add_argument("--outcomes", default="pods/P3/research/taker_longshot_outcomes.csv",
                    help="ticker,result CSV from the connector's public get_market for closed markets missing from "
                         "settlement.json; ledger outcomes take precedence ('' to disable)")
    a = ap.parse_args()
    series = set(a.series.split(","))
    outcome, meta, prints = load(series, a.outcomes)
    rows = []
    for t in prints:
        o = outcome.get(t["t"])
        if o is None or t["n"] < a.min_n:
            continue
        m = meta.get(t["t"], {})
        kind = "B" if (m.get("strike") or {}).get("type") == "between" else "T"
        subj = t["t"][2:5] + "-" + t["t"].split("-")[1]          # underlying x close: KXBTC and KXBTCD share a path
        if t["side"] == "yes":
            paid, win = t["yp"], o
        else:
            paid, win = 1.0 - t["yp"], 1.0 - o
        tau_min = (m["close"] - t["ts"]) / 60.0 if m.get("close") else None
        rows.append(dict(subj=subj, kind=kind, ser=t["t"].split("-")[0], side=t["side"], paid=paid, win=win, n=t["n"],
                         tau=tau_min))
    print(f"prints with outcome: {len(rows)} (of {len(prints)} in series {sorted(series)}); "
          f"contracts {sum(r['n'] for r in rows):.0f}; subjects {len(set(r['subj'] for r in rows))}")
    print("taker edge = win - paid (negative = takers lose = a maker selling to them earns it, before adverse marks)")

    def report(label, sel):
        if not sel:
            print(f"  {label:34s} n=0")
            return
        c = clustered([(r["subj"], r["n"], r["win"] - r["paid"]) for r in sel])
        k = clustered([(r["subj"], 1.0, r["win"] - r["paid"]) for r in sel])
        paid = sum(r["n"] * r["paid"] for r in sel) / sum(r["n"] for r in sel)
        wins = sum(r["n"] * r["win"] for r in sel) / sum(r["n"] for r in sel)
        print(f"  {label:34s} prints {len(sel):5d} lots {sum(r['n'] for r in sel):8.0f} subj {c[2]:3d}  paid {paid*100:5.1f}c "
              f"won {wins*100:5.1f}%  lot-wtd {c[0]*100:+6.2f}c (SE {c[1]*100:4.2f}, t {c[0]/c[1] if c[1] else float('nan'):+5.2f})"
              f"  print-wtd {k[0]*100:+6.2f}c (t {k[0]/k[1] if k[1] else float('nan'):+5.2f})")

    bands = [(0.0, 0.05), (0.05, 0.10), (0.10, 0.20), (0.20, 0.50), (0.50, 0.80), (0.80, 0.90), (0.90, 0.95), (0.95, 1.0)]
    for kind in ("B", "T", None):
        print(f"\n[{'brackets' if kind == 'B' else 'thresholds' if kind == 'T' else 'all'}] by price the taker paid")
        for lo, hi in bands:
            report(f"paid {lo:.2f}-{hi:.2f}", [r for r in rows if (kind is None or r["kind"] == kind) and lo < r["paid"] <= hi])
    print("\n[all] cheap side (paid <= 0.20) by taker side and series")
    for side in ("yes", "no"):
        report(f"taker bought {side.upper()}", [r for r in rows if r["paid"] <= 0.20 and r["side"] == side])
    for ser in sorted(series):
        report(f"series {ser}", [r for r in rows if r["paid"] <= 0.20 and r["ser"] == ser])
    print("\n[all] cheap side (paid <= 0.20) by minutes to close")
    for lo, hi in [(0, 15), (15, 30), (30, 60), (60, 240), (240, 1e9)]:
        report(f"tau {lo}-{hi} min", [r for r in rows if r["paid"] <= 0.20 and r["tau"] is not None and lo <= r["tau"] < hi])
    print("\n[all] cheap side (paid <= 0.20) by settlement date")
    for day in sorted(set(r["subj"].split("-")[1][:7] for r in rows)):
        report(f"close {day}", [r for r in rows if r["paid"] <= 0.20 and r["subj"].split("-")[1][:7] == day])


if __name__ == "__main__":
    main()
