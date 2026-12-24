"""Tables for the findings, computed only from trace_p4.csv (written by 01_trace_p4.py) and the ledger equity.
Run: python3 06_summary_tables.py > 06_summary_tables.txt
"""
import csv, statistics, itertools
from collections import Counter, defaultdict
from mark_lib import *

R = list(csv.DictReader(open("trace_p4.csv")))
print(f"trace rows (bot x slow tick x token): {len(R)}")
print("\n(a) What the engine marks when the held contract has no bid (P4-06, YES >3.36 x14; snapshot yb absent):")
c = Counter((r["token"][-12:], r["source"], r["snap_bid"], r["snap_last"], r["engine_mark"][:6]) for r in R if r["source"] != "bid")
for k, v in sorted(c.items()):
    print(f"  token ..{k[0]}  source={k[1]:8} snapshot bid={k[2] or 'none':5} last={k[3]}  -> mark {k[4]}   x {v} slow ticks")
nb = [r for r in R if r["source"] != "bid"]
if nb:
    print(f"  first/last no-bid slow tick: {nb[0]['tick_utc']} .. {nb[-1]['tick_utc']}; no-bid at "
          f"{len(nb)} of {len({r['tick_ts'] for r in R if r['token'].endswith('3.3600:Y')})} slow ticks at which the >3.36 YES leg was held "
          f"({len({r['tick_ts'] for r in R if r['bot']=='P4-06'})} slow ticks with any P4-06 position since seating)")
print("  every one of them equals 0.9 x last (side-adjusted): all(abs(mark-0.9*last)<1e-9) =",
      all(abs(float(r["engine_mark"]) - 0.9 * float(r["snap_last"])) < 1e-9 for r in nb))
print("  same-tick snapshot row at 17:47Z for that leg: yb none, ya 0.02, last 0.02 -> 0.018 = last x 0.9 (not a bid, not an interpolation)")

print("\n(b) mark lag vs same-tick snapshot (minutes) -- all slow ticks with a position:")
for bot in ("P4-06", "P4-05"):
    rr = [r for r in R if r["bot"] == bot]
    ticks = {r["tick_ts"] for r in rr}
    lag = {r["tick_ts"]: float(r["snap_age_s"]) for r in rr}
    resid = {r["tick_ts"]: float(r["recon_minus_csv"]) for r in rr}
    print(f"  {bot}: {len(ticks)} slow ticks; equity-row ts minus snapshot ts: {min(lag.values()):.2f}..{max(lag.values()):.2f} s (the row's ts is int(now): same tick, same fetch, lag 0 min); "
          f"max |rebuilt equity - ledger equity| = ${max(abs(x) for x in resid.values()):.2f}")

print("\n(c) marks off the market's tick grid (tick from the snapshot; all these markets tick 0.01):")
og = [r for r in R if r["mark_on_tick_grid"] == "0"]
print(f"  off-grid observations: {len(og)} of {len(R)}; values {sorted({r['engine_mark'][:6] for r in og})}; token {sorted({r['token'] for r in og})}")
for lab, f in (("vs strict best-bid, no bid = 0", lambda r: float(r["delta_vs_strict"])),
               ("vs rounding to nearest 1c", lambda r: float(r["q"]) * (float(r["engine_mark"]) - round(float(r["engine_mark"]) / 0.01) * 0.01)),
               ("vs flooring to 1c", lambda r: float(r["q"]) * (float(r["engine_mark"]) - int(float(r["engine_mark"]) / 0.01 + 1e-9) * 0.01))):
    xs = [f(r) for r in og]
    print(f"  equity effect {lab}: per tick min ${min(xs):+.4f} mean ${statistics.mean(xs):+.4f} max ${max(xs):+.4f}")

print("\n(d) engine equity minus strict-bid (no bid = 0) equity, $ per slow tick (positive = engine higher):")
tot = defaultdict(float)
for r in R:
    tot[(r["bot"], r["tick_ts"])] += float(r["delta_vs_strict"])
for bot in ("P4-06", "P4-05"):
    xs = [v for (b, t), v in tot.items() if b == bot]
    print(f"  {bot}: ticks {len(xs)}, ticks with gap>0 {sum(1 for x in xs if x>1e-9)}, min {min(xs):+.4f} mean {statistics.mean(xs):+.4f} max {max(xs):+.4f}; "
          f"never negative: {all(x>=-1e-12 for x in xs)}")
both = defaultdict(float)
for (b, t), v in tot.items():
    both[t] += v
xs = list(both.values())
print(f"  both bots per slow tick: mean {statistics.mean(xs):+.4f} max {max(xs):+.4f}; last-3-days slow ticks with a position: {len(xs)}")
last = max(both)
print(f"  at the latest slow tick ({utc(int(last))}): ${both[last]:+.4f}  (14 x (0.009 - 0))")
# size vs bot / pod equity and vs the bot's reported life P&L
print(f"  largest gap ${max(xs):.3f} = {100*max(xs)/1250:.4f}% of P4-06's $1,250 and {100*max(xs)/100000:.5f}% of P4 pod capital ($100,000)")
# direction vs the other plausible rules
print("  note: no rule that marks a leg with no bid ABOVE 0 can give lower equity than 'no bid = 0'; the engine rule is 0.9 x last >= 0.")
