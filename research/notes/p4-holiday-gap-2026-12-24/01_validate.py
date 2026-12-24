"""Re-validate the replay (engine Context + engine perp history) against the live counters/fills, before trusting it after 18:45Z."""
import copy, json
from h import *

frames = load_frames()
CLOSE_TICK = next(f["tick"] for f in frames if f["ts"] > 1798137989 - 1 and not f["perps"]["P:KXDIESELFUTURE"].get("open"))
print(f"frames {len(frames)} ticks 1..{frames[-1]['tick']}; first tick with perps closed in the ledger: tick {CLOSE_TICK} = {T(frames[CLOSE_TICK-1]['ts'], '%m-%d %H:%M:%SZ')}; last open tick {CLOSE_TICK-1} = {T(frames[CLOSE_TICK-2]['ts'], '%m-%d %H:%M:%SZ')}")

# ---------------- P4-06 ----------------
f6 = fills_of("P4-06")
i0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC6["born"])
rep = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
orders, closes, mem_pre = [], [], None
for i in range(i0, len(frames)):
    _b, ctx = rep.step(frames, i, params={"margin": margin_at(frames[i]["ts"])})
    orders += [(ctx.now, o) for o in ctx.orders if o["side"] == "buy"]
    closes += [(ctx.now, o) for o in ctx.orders if o["side"] == "sell"]
    if frames[i]["tick"] == CLOSE_TICK - 1:
        mem_pre = copy.deepcopy(rep.mem)
live = ACC6["mem"]
mem = rep.mem
print(f"\nP4-06 replay: frames {frames[i0]['tick']}..{frames[-1]['tick']} ({T(frames[i0]['ts'])}..{T(frames[-1]['ts'])}), margin 0.75/0.93/0.75 schedule")
bad = 0
for k in ("fn", "efn", "why", "last", "need", "wat", "want", "prt", "ids"):
    ok = mem.get(k) == live.get(k)
    bad += (not ok) and k != "ids"
    print(f"  mem[{k}] match={ok}" + ("" if ok else f"  replay={mem.get(k)}  live={live.get(k)}"))
for k in sorted(live["cnt"]):
    ok = mem["cnt"].get(k) == live["cnt"][k]
    bad += (not ok) and k != "ids"
    print(f"  cnt[{k}] match={ok} replay={mem['cnt'].get(k)} live={live['cnt'][k]}")
buys = [f for f in f6 if f["side"] == "buy"]
sells = [f for f in f6 if f["side"] == "sell"]
print(f"  buy orders replay {len(orders)} vs live buy fills {len(buys)}; sell orders replay {len(closes)} vs live sell fills {len(sells)}, same tokens: {sorted(o['inst'] for _t, o in closes) == sorted(f['inst'] for f in sells)}")
bad += (len(orders) != len(buys)) + (len(closes) != len(sells))
for (ts, o), f in zip(orders, buys):
    ok = o["inst"] == f["inst"] and o["qty"] == f["qty"] and abs(o["limit"] - f["px"]) < 1e-9 and abs(o["fair"] - f["fair"]) < 1e-9 and abs(ts - f["ts"]) < 60
    bad += not ok
    print(f"    tick {frames[[x['ts'] for x in frames].index(ts)]['tick']} {T(ts)} {o['inst']} x{o['qty']} @{o['limit']} fair {o['fair']} | fill {T(f['ts'])} x{f['qty']} @{f['px']} fair {f['fair']} match={ok}")
print("  gate counts at tick", CLOSE_TICK - 1, "(last open tick):", mem_pre["fn"], "| at tick 233:", mem["fn"])
post = {k: mem["fn"].get(k, 0) - mem_pre["fn"].get(k, 0) for k in mem["fn"]}
print("  => gate counts of the 8 post-close ticks (replay):", {k: v for k, v in post.items() if v})
print("  MISMATCHES (excluding the known ids counter):", bad)
json.dump({"p406_mem_final": mem, "p406_mem_preclose": mem_pre}, open("01_p406_mem.json", "w"), default=str)

# ---------------- P4-05 ----------------
f5 = fills_of("P4-05")
j0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC5["born"] - 1)
rep5 = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0)
live5 = ACC5["mem"]
last_match, rows = None, []
for i in range(j0, len(frames)):
    _b, ctx = rep5.step(frames, i)
    m = rep5.mem
    same = all(m.get(k) == live5.get(k) for k in ("prints", "off", "wl"))
    rows.append((frames[i]["tick"], T(frames[i]["ts"]), same, [(o["inst"], o["qty"], o["limit"], o["fair"]) for o in ctx.orders]))
    if same:
        last_match = frames[i]["tick"]
print(f"\nP4-05 replay (unpaused) from tick {frames[j0]['tick']}: live account is paused=True, mem keys {list(live5)}")
print("  ticks where replayed mem[prints,off,wl] == live mem:", [r[0] for r in rows if r[2]][:3], "...", [r[0] for r in rows if r[2]][-3:], "| last match tick", last_match)
print("  (live memory stops changing when the bot was paused; the last matching tick bounds the pause time from below)")
k = next(i for i in range(j0, len(frames)) if frames[i]["tick"] == last_match + 1)
rep5b = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0)
for i in range(j0, k + 1):
    rep5b.step(frames, i)
print("  first differing key at tick", last_match + 1, T(frames[k]["ts"]), ":", [kk for kk in ("prints", "off", "wl") if rep5b.mem.get(kk) != live5.get(kk)])
print("  (wl = list of watched bracket rungs; it is rewritten on every on_tick, so live wl frozen at tick", last_match, "means on_tick did not run from tick", last_match + 1, "on)")
print("  replay orders:", [(r[0], r[1], r[3]) for r in rows if r[3]])
for fl in f5:
    print("  live fill:", T(fl["ts"]), fl["inst"], fl["side"], fl["qty"], "@", fl["px"], "fair", fl["fair"])
import hashlib
for nm, p, a in (("P4-05", "strategies/p4_fuel/p4_diesel_passthrough_m2.py", ACC5), ("P4-06", "strategies/p4_fuel/p4_gas_ladder_drift.py", ACC6)):
    h = hashlib.sha256((ROOT / p).read_bytes()).hexdigest()[:16]
    print(f"  {nm} file hash {h} account hash {a['hash']} -> {'unmodified' if h == a['hash'] else 'CHANGED'}")
