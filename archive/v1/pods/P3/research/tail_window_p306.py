"""P3-06's own thesis window: do takers who BUY YES on a crypto/index bracket tail at 3-12c, >= 4 h before close,
win less often than they pay? (read-only; extends taker_longshot.py, whose >=4 h cells had 2 subjects on 12-10.)

A tail-NO maker (P3-06: KXBTC/KXETH/KXINX/KXNASDAQ100 brackets, YES 3-12c, close 4 h..7 d away) is filled only when a
taker buys YES (or sells NO into its bid). Its gross edge per lot = paid - win rate of those takers.

Outcomes: data/episodes/*/settlement.json, then the connector CSVs (taker_longshot_outcomes.csv, p306_tail_outcomes.csv),
then BRACKET-EVENT INFERENCE: a bracket event has exactly one YES (mutually exclusive, exhaustive ladder), so once any
bracket of an event is known YES, every other bracket of that event is NO. Nothing else is inferred.
Prints of markets that have not closed yet are skipped (no look-ahead). Clustering: underlying x close.

Usage: python3 pods/P3/research/tail_window_p306.py [--missing]   (--missing lists closed tickers with no outcome)
"""
import argparse
import collections
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from taker_longshot import load, clustered  # noqa: E402

SERIES = {"KXBTC", "KXETH", "KXINX", "KXNASDAQ100"}
CSVS = ["pods/P3/research/taker_longshot_outcomes.csv", "pods/P3/research/p306_tail_outcomes.csv"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--missing", action="store_true")
    ap.add_argument("--y-lo", type=float, default=0.03)
    ap.add_argument("--y-hi", type=float, default=0.12)
    ap.add_argument("--min-hours", type=float, default=4.0)
    a = ap.parse_args()
    outcome, meta, prints = {}, {}, []
    for c in CSVS:
        o, m, p = load(SERIES, c)
        outcome.update(o); meta.update(m)
        prints = p
    # bracket-event inference
    ev_yes = {}
    for t, v in outcome.items():
        if v == 1.0 and (meta.get(t, {}).get("strike") or {}).get("type") == "between":
            ev_yes[t.rsplit("-", 1)[0]] = t
    inferred = 0
    for t, m in meta.items():
        if t in outcome or (m.get("strike") or {}).get("type") != "between":
            continue
        ev = t.rsplit("-", 1)[0]
        if ev in ev_yes and ev_yes[ev] != t:
            outcome[t] = 0.0
            inferred += 1
    now = time.time()
    rows, missing = [], collections.Counter()
    for t in prints:
        m = meta.get(t["t"], {})
        if (m.get("strike") or {}).get("type") != "between" or not m.get("close"):
            continue
        tau_h = (m["close"] - t["ts"]) / 3600.0
        if t["side"] != "yes" or not (a.y_lo <= t["yp"] <= a.y_hi) or tau_h < a.min_hours:
            continue
        if m["close"] > now:
            continue
        o = outcome.get(t["t"])
        if o is None:
            missing[t["t"]] += t["n"]
            continue
        subj = t["t"][2:5] + "-" + t["t"].split("-")[1]
        rows.append(dict(subj=subj, ser=t["t"].split("-")[0], paid=t["yp"], win=o, n=t["n"], tau=tau_h, t=t["t"]))
    print(f"inferred NO from a known-YES sibling: {inferred}; window prints with outcome {len(rows)}; "
          f"closed window tickers still missing {len(missing)} ({sum(missing.values()):.0f} lots)")
    if a.missing:
        for t, n in sorted(missing.items()):
            print("MISSING", t, n)

    def rep(label, sel):
        if not sel:
            print(f"  {label:28s} n=0"); return
        c = clustered([(r["subj"], r["n"], r["win"] - r["paid"]) for r in sel])
        k = clustered([(r["subj"], 1.0, r["win"] - r["paid"]) for r in sel])
        lots = sum(r["n"] for r in sel)
        paid = sum(r["n"] * r["paid"] for r in sel) / lots
        won = sum(r["n"] * r["win"] for r in sel) / lots
        tt = lambda x: x[0] / x[1] if x[1] and x[1] == x[1] else float("nan")
        print(f"  {label:28s} prints {len(sel):4d} lots {lots:7.0f} subj {c[2]:3d} mkts {len(set(r['t'] for r in sel)):3d} "
              f"paid {paid*100:5.1f}c won {won*100:5.1f}%  taker edge lot-wtd {c[0]*100:+6.2f}c (t {tt(c):+5.2f})  "
              f"print-wtd {k[0]*100:+6.2f}c (t {tt(k):+5.2f})")
        mk = collections.defaultdict(list)
        for r in sel:
            mk[r["t"]].append(r)
        won_m = sum(v[0]["win"] for v in mk.values())
        exp_m = sum(sum(x["paid"] for x in v) / len(v) for v in mk.values())
        print(f"  {'':28s} market level: {won_m:.0f} of {len(mk)} markets won YES vs {exp_m:.1f} implied by the mean price paid")
    print(f"\nTakers buying bracket YES at {a.y_lo:.2f}-{a.y_hi:.2f}, >= {a.min_hours:g} h before close "
          "(negative = a tail-NO maker earns it)")
    rep("all", rows)
    for s in sorted(SERIES):
        rep(f"series {s}", [r for r in rows if r["ser"] == s])
    for lo, hi in [(4, 8), (8, 24), (24, 1e9)]:
        rep(f"tau {lo}-{hi:g} h", [r for r in rows if lo <= r["tau"] < hi])
    for day in sorted(set(r["subj"].split("-")[1][:7] for r in rows)):
        rep(f"close {day}", [r for r in rows if r["subj"].split("-")[1][:7] == day])


if __name__ == "__main__":
    main()
