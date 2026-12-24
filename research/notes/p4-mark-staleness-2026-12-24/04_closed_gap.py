"""Closed-but-unsettled legs: what does the engine mark between a market's close and Kalshi's result?
For every bot-tick (any equity row) where EVERY held leg's market has already closed (close <= tick) and the position is
later settled by a 'settle' fill, implied position value = ledger equity - replayed cash; compare it with the eventual
payout value.  (Legs in closed markets are absent from the persisted snapshots: runner._compact drops stale markets.)
Run: python3 04_closed_gap.py > 04_closed_gap.txt
"""
import json, glob
from mark_lib import *

snaps = load_snaps(); fills = load_fills(); eq = load_equity()
close = {}
for p in glob.glob(D + "/episodes/*/metadata.json"):
    for t, v in json.load(open(p)).get("markets", {}).items():
        if v.get("close"):
            close["K:" + t] = v["close"]
for ts, mk in snaps:
    for i, m in mk.items():
        if m.get("close"):
            close[i] = m["close"]
settle = {}   # (bot, token) -> (ts, px, qty)
for f in fills:
    if f["side"] == "settle":
        settle[(f["bot"], f["inst"])] = (f["ts"], f["px"], f["qty"])

print(f"settle fills: {len(settle)}; markets with a known close time: {len(close)}")
tot_rows = 0
for bot, rows in sorted(eq.items()):
    if bot.startswith("POD:") or bot == "FUND":
        continue
    rp = Replay(bot, fills, rows[0][1])
    last_group = None
    for (T, e, fl, n) in rows:
        rp.advance(T)
        if not rp.pos:
            continue
        if all(close.get(t[:-2], 1e18) <= T for t in rp.pos) and all((bot, t) in settle for t in rp.pos):
            implied = e - rp.cash
            payout = sum(p["q"] * settle[(bot, t)][1] for t, p in rp.pos.items())
            first_close = max(close[t[:-2]] for t in rp.pos)
            tot_rows += 1
            print(f"{bot} {utc(T)} closed {(T-first_close)/60:5.1f} min ago, settles in {(min(settle[(bot,t)][0] for t in rp.pos)-T)/60:5.1f} min: "
                  f"{len(rp.pos)} legs q={sum(p['q'] for p in rp.pos.values()):g}  ledger position value ${implied:,.2f} vs payout ${payout:,.2f} "
                  f"(mark - payout = {implied-payout:+,.2f}; {(100*(implied/payout-1)) if payout else float("nan"):+.2f}%)")
print(f"\nrows listed: {tot_rows}")
