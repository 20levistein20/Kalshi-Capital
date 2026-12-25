"""Validate the replay (engine Context + engine perp history, CURRENT engine code) against the live account memory and fills, before trusting it on the post-close frames."""
import copy, hashlib, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from h import *

frames = load_frames()
print(f"frames {len(frames)} ticks 1..{frames[-1]['tick']}, last {T(frames[-1]['ts'], '%m-%d %H:%M:%SZ')}; health.json tick = {json.load(open(ROOT / 'data/health.json'))['tick']}")
CLOSE_TICK = next(f["tick"] for f in frames if f["ts"] >= CLOSE_TS - 1 and not f["perps"]["P:KXDIESELFUTURE"].get("open"))
print(f"first closed frame: tick {CLOSE_TICK} {T(frames[CLOSE_TICK - 1]['ts'], '%m-%d %H:%M:%SZ')}; last open frame tick {CLOSE_TICK - 1} {T(frames[CLOSE_TICK - 2]['ts'], '%m-%d %H:%M:%SZ')}")

f6 = fills_of("P4-06")
i0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC6["born"])
rep = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
orders, closes = [], []
for i in range(i0, len(frames)):
    _b, ctx = rep.step(frames, i, params={"margin": margin_at(frames[i]["ts"])})
    orders += [(ctx.now, o) for o in ctx.orders if o["side"] == "buy"]
    closes += [(ctx.now, o) for o in ctx.orders if o["side"] == "sell"]
live, mem = ACC6["mem"], rep.mem
print(f"\nP4-06 replay ticks {frames[i0]['tick']}..{frames[-1]['tick']} (margin 0.75 / 0.93 12-22 11:10..12-23 17:20 / 0.75). Live account saved at ts {ACC6.get('ts')}, live mem cnt gate={live['cnt'].get('gate')}")
bad = 0
for k in ("fn", "efn", "why", "last", "need", "wat", "want", "prt"):
    ok = mem.get(k) == live.get(k)
    bad += not ok
    print(f"  mem[{k}] match={ok}" + ("" if ok else f"  replay={mem.get(k)}  live={live.get(k)}"))
for k in sorted(live["cnt"]):
    ok = mem["cnt"].get(k) == live["cnt"][k]
    bad += (not ok) and k != "ids"
    print(f"  cnt[{k}] match={ok} replay={mem['cnt'].get(k)} live={live['cnt'][k]}")
buys = [f for f in f6 if f["side"] == "buy"]
sells = [f for f in f6 if f["side"] == "sell"]
print(f"  buy orders replay {len(orders)} vs live buy fills {len(buys)}; sell orders replay {len(closes)} vs live sell fills {len(sells)}")
bad += (len(orders) != len(buys)) + (len(closes) != len(sells))
for (ts, o), f in zip(orders, buys):
    ok = o["inst"] == f["inst"] and o["qty"] == f["qty"] and abs(o["limit"] - f["px"]) < 1e-9 and abs(o["fair"] - f["fair"]) < 1e-9 and abs(ts - f["ts"]) < 60
    bad += not ok
    print(f"    {T(ts)} {o['inst']} x{o['qty']} @{o['limit']} fair {o['fair']:.4f} | fill {T(f['ts'])} x{f['qty']} @{f['px']} fair {f['fair']:.4f} match={ok}")
print("  P4-06 MISMATCHES (the 'ids' counter is excluded: snaps keep fewer markets than the live view):", bad)

f5 = fills_of("P4-05")
j0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC5["born"] - 1)
rep5 = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0)
live5 = ACC5["mem"]
rows = []
for i in range(j0, len(frames)):
    _b, ctx = rep5.step(frames, i)
    same = all(rep5.mem.get(k) == live5.get(k) for k in ("prints", "off", "wl"))
    rows.append((frames[i]["tick"], T(frames[i]["ts"]), same, [(o["inst"], o["qty"], o["limit"], round(o["fair"], 4)) for o in ctx.orders]))
last = [r[0] for r in rows if r[2]]
print(f"\nP4-05 replay (unpaused) from tick {frames[j0]['tick']}: ticks where replayed mem[prints,off,wl] == live mem: last match tick {last[-1]} (live account is paused={ACC5.get('paused')}; live memory stops changing when on_tick stops being called)")
print("  replay orders:", [(r[0], r[1], r[3]) for r in rows if r[3]])
for fl in f5:
    print("  live fill:", T(fl["ts"]), fl["inst"], fl["side"], fl["qty"], "@", fl["px"], "fair", round(fl["fair"], 4))
for nm, p, a in (("P4-05", "strategies/p4_fuel/p4_diesel_passthrough_m2.py", ACC5), ("P4-06", "strategies/p4_fuel/p4_gas_ladder_drift.py", ACC6)):
    h = hashlib.sha256((ROOT / p).read_bytes()).hexdigest()[:16]
    print(f"  {nm} file hash {h} account hash {a['hash']} -> {'unmodified' if h == a['hash'] else 'CHANGED'}")
