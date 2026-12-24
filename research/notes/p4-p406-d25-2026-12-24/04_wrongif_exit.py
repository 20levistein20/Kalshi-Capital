"""(3)+(4): wrong-if check, centre-vs-ladder distance, what the thesis-flip exit needs, margin sweep on the newest frame."""
import copy, json, glob, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *

frames, fills = frames_fills()
rows = json.load(open(HERE / "03_replay_1224.json"))
d25 = [r for r in rows if r["ts"] >= next(f["ts"] for f in frames if ladder(f, D25))]
print("== wrong-if: first D-25 tick on which the bot left no_anchor")
r = d25[0]["live_0.75"]
print(d25[0]["t"], "gate", r["gate"], "orders", r["orders"], "closes", r["closes"])
print("orders+closes over all D-25 frames (live margin):", sum(len(x["live_0.75"]["orders"]) + len(x["live_0.75"]["closes"]) for x in d25), "of", len(d25), "frames")
allf = [json.loads(l) for p in sorted(glob.glob(str(ROOT / "data" / "fills" / "*.jsonl"))) for l in open(p)]
print("data/fills records with ts >= 12-24 00:00Z: all bots", sum(x["ts"] >= DAY for x in allf), "| P4-06", sum(x["ts"] >= DAY and x["bot"] == "P4-06" for x in allf))
print("account: n_fills", ACC["n_fills"], "last_fill", T(ACC["last_fill"]), "resting orders", ACC["orders"])

print("\n== centre vs W-28 crossing on D-25 frames (c)")
for m in ("0.75", "0.93"):
    s = [100 * x[f"live_{m}"]["shift"] for x in d25]
    print(f"margin {m}: n={len(s)} shift min {min(s):+.2f} max {max(s):+.2f} last {s[-1]:+.2f}; frames with |shift|<=0.5c: {sum(abs(v) <= .5 for v in s)}")
r = d25[-1]["live_0.75"]
mu, x, sh, need = r["mu"], r["x"], r["shift"], r["need"]
print(f"\n== exit rule on YES legs: close only if shift <= -need (shift = centre - crossing). newest {d25[-1]['t']}")
print(f"centre {mu:.4f} crossing {x:.4f} shift {100*sh:+.2f}c need {100*need:.2f}c -> exit needs shift lower by {100*(sh+need):.2f}c")
print(f"  route A: ladder crossing up to >= {mu+need:.4f} (centre fixed)")
e = ladder(frames[-1], W28)
f = G.survival(e["rows"])
for k in (3.34, 3.36):
    print(f"    approx P(>{k}) on today's curve translated up by that much: now {f(k):.3f} -> {f(k-(sh+need)):.3f}")
i = len(frames) - 1
bot = G.GasLadderDrift({"margin": ACC["mem"]["cnt"]["margin"]})
ctx = H.Ctx(frames, i, {})
evs = bot.open_events(ctx, {})
curve = G.wholesale_curve(ctx)
d = {k: v for k, v in evs.items() if v["ser"] == G.DAILY and v["close"] > ctx.now}
a = d[min(d, key=lambda k: d[k]["close"])]
ax = G.crossing(a["rows"])["x"]
for drop in (x * 0 + j / 1000.0 for j in range(1, 60)):
    m2 = G.carry_forward(ax - drop / 1.0, a["day"], evs[W28]["day"], curve, bot.p, ACC["mem"]["cnt"]["margin"])[0]
    if m2 - x <= -need:
        print(f"  route B: D anchor down by about {100*drop:.1f}c from {ax:.4f} (ladder W-28 fixed)")
        break

print("\n== margin sweep, newest frame, live book, fresh memory seeded from the account's prints (real on_tick)")
print("override gate          shift_c need_c closes")
for m in (0.65, 0.68, 0.70, 0.72, 0.74, 0.75, 0.80, 0.85, 0.93, 1.00):
    mem = copy.deepcopy(ACC["mem"]) if isinstance(ACC["mem"], dict) else {}
    mem = {k: copy.deepcopy(mem[k]) for k in ("prt", "need", "wat")}
    _b, c = step(frames, i, mem, fills, m)
    l = mem["last"]["SW-26DEC28"]
    print(f"{m:8.2f} {mem['cnt']['gate']:13s} {100*l[2]:+6.2f} {100*l[3]:6.2f} {[t[-8:] for t, _ in c.closes] or '-'}")
q = {mk.id[-6:]: (mk.yb, mk.ya, mk.ybs, mk.yas) for mk in e["ms"] if mk.id in (R34, R36)}
print("\nnewest quotes (bid, ask, bid size, ask size):", q)
