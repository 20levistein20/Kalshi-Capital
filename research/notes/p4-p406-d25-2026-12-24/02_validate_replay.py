"""Replay the real bot from seating to the newest frame with the live book and margin schedule; compare with the account."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *

frames, fills = frames_fills()
i0 = live_start(frames)
mem, orders, closes = {}, [], []
for i in range(i0, len(frames)):
    _b, ctx = step(frames, i, mem, fills, H.margin_at(frames[i]["ts"]))
    orders += [(ctx.now, o) for o in ctx.orders]
    closes += [(ctx.now, c) for c in ctx.closes]
live = ACC["mem"]
print(f"replayed frames n={len(frames) - i0}: {T(frames[i0]['ts'])} .. {T(frames[-1]['ts'])}")
print("margin schedule: 0.75 to 12-22 11:10Z, 0.93 to 12-23 17:20Z, 0.75 after")
bad = 0
for k in ("fn", "efn", "why", "last", "ids", "need", "wat", "want", "prt"):
    ok = mem.get(k) == live.get(k)
    bad += not ok
    print(f"mem[{k}] match={ok}" + ("" if ok else f"\n  replay={mem.get(k)}\n  live  ={live.get(k)}"))
for k in sorted(live["cnt"]):
    ok = mem["cnt"].get(k) == live["cnt"][k]
    bad += not ok
    print(f"mem[cnt][{k}] match={ok} replay={mem['cnt'].get(k)} live={live['cnt'][k]}")
print("replay gate counts:", mem["fn"])
buys = [f for f in fills if f["side"] == "buy"]
print(f"\nbuys: replay orders n={len(orders)}, live buy fills n={len(buys)}")
for (ts, o), f in zip(orders, buys):
    ok = o[0] == f["inst"] and o[1] == f["qty"] and abs(o[3] - f["px"]) < 1e-9 and abs(o[2] - f["fair"]) < 1e-9
    bad += not ok
    print(f"  {T(ts)} {o[0]} x{o[1]} @{o[3]} fair {o[2]} | fill {T(f['ts'])} x{f['qty']} @{f['px']} fair {f['fair']} match={ok}")
sells = [f for f in fills if f["side"] == "sell"]
print(f"closes: replay n={len(closes)}, live sell fills n={len(sells)}; same tokens={sorted(c[1][0] for c in closes) == sorted(f['inst'] for f in sells)}")
pos, cash = H.book_at(fills, frames[-1]["ts"] + 1)
apos = {k: (v["q"], v["avg"]) for k, v in ACC["pos"].items()}
print("book from fills:", pos, "cash", round(cash, 2))
print("account book   :", apos, "cash", round(ACC["cash"], 2))
bad += (len(orders) != len(buys)) + (len(closes) != len(sells))
print("\nMISMATCHES:", bad)
