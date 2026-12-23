"""Replay the REAL P4-06 on every recorded frame since seating (12-21 23:50Z), live configuration (margin 0.75 until the
12-22 11:10Z override, 0.93 after; book = the real fill timeline), and compare funnel counters, orders and exits with the
live account (data/accounts/P4-06.json mem.fn / efn / why)."""
import json, sys, collections
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *

frames = load_frames()
fills = p4_06_fills()
start = next(i for i, f in enumerate(frames) if f["ts"] >= 1797895440.76 - 1)         # born
rows = run_gas(frames, fills, lambda ts: margin_at(ts), start=start)
live = json.load(open(ROOT / "data/accounts/P4-06.json"))["mem"]

fn = collections.Counter(r["gate"] for r in rows)
efn = collections.Counter(g for r in rows for g in r["ev"].values())
print("frames replayed", len(rows), T(rows[0]["ts"]), "->", T(rows[-1]["ts"]))
print("replay fn ", dict(fn)); print("live   fn ", live["fn"])
print("replay efn", dict(efn)); print("live   efn", live["efn"])
print("replay why", rows[-1]["why"]); print("live   why", live["why"])
print("\nreal fills vs replay orders/closes")
for r in rows:
    if r["orders"] or r["closes"]:
        print(r["t"], "orders", r["orders"], "closes", r["closes"], "gate", r["gate"], "margin", r["margin_used"])
print("\nper-tick table (t, gate, anchor, margin, [mu, cx, shift, need, ncand, days] for W-28, held)")
for r in rows:
    print(r["t"], f'{r["gate"]:11s}', r["anchor"], r["margin_used"], r["last"].get("SW-26DEC28"), len(r["held"]))
json.dump({"fn_replay": dict(fn), "fn_live": live["fn"], "efn_replay": dict(efn), "efn_live": live["efn"], "rows": rows},
          open("02_replay_p406.json", "w"), indent=1, default=str)
