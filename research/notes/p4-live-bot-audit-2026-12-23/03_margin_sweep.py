"""Margin sweep on P4-06's own model: sign of the edge vs the margin (0.75, 0.93, 1.00, 1.09), newest frame and every frame
since 12-22 13:00Z when a daily anchor exists. Empty book each frame (pure signal). BANDS clamp margin to [0.65, 1.0]: 1.09 is offline only."""
import json, sys, collections
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *

frames = load_frames()
MARGINS = [0.75, 0.93, 1.00, 1.09]
last = len(frames) - 1
out = {"newest_frame": T(frames[last]["ts"], "%m-%d %H:%M:%SZ"), "margins": {}}
print("newest frame", out["newest_frame"], "BANDS margin", G.GasLadderDrift.BANDS["margin"])

def detail(margin):
    mem = {}
    bot = G.GasLadderDrift({"margin": margin})
    ctx = Ctx(frames, last, mem, {}, equity=1250.0, cash=1250.0, settled=settled_at(frames[last]["ts"]))
    bot.on_tick(ctx)
    ev = "K:KXAAAGASW-26DEC28"
    mu, cx, shift, need, ncand, days = mem["last"]["SW-26DEC28"]
    evs = bot.open_events(ctx, {})
    e = evs[ev]; p = bot.p
    f = G.survival(e["rows"])
    rungs = []
    for k, v, m in e["rows"]:
        if v is None:
            continue
        fy = min(v + p.fair_cap, max(v - p.fair_cap, f(k - p.trust * shift)))
        fy_unc = f(k - p.trust * shift)
        cy = (m.ya or 0) + ctx.fee(m.id, m.ya or 0.5, 100) / 100 if m.ya is not None else None
        cn = (m.na or 0) + ctx.fee(m.id, m.na or 0.5, 100) / 100 if m.na is not None else None
        rungs.append({"k": k, "mid": round(v, 3), "yb": m.yb, "ya": m.ya, "fair_yes_capped": round(fy, 3), "fair_yes_uncapped": round(fy_unc, 3),
                      "edge_yes_net": None if cy is None else round(fy - cy, 3), "edge_no_net": None if cn is None else round((1 - fy) - cn, 3)})
    return {"anchor": mem["cnt"]["anchor"], "gate": mem["cnt"]["gate"], "mu": mu, "cx": cx, "shift": shift, "need": need, "margin_shrunk": mem["cnt"]["margin"],
            "orders": [list(o) for o in ctx.orders], "rungs": rungs}

for mg in MARGINS:
    d = detail(mg)
    out["margins"][str(mg)] = {"newest": d}
    print(f"\n=== margin {mg}: gate {d['gate']} anchor {d['anchor']} model centre {d['mu']} ladder centre {d['cx']} shift {d['shift']*100:+.2f}c need {d['need']*100:.2f}c")
    for r in d["rungs"]:
        if 3.30 <= r["k"] <= 3.40:
            print("   K", r["k"], "mid", r["mid"], "bid/ask", r["yb"], r["ya"], "fairY(cap/unc)", r["fair_yes_capped"], r["fair_yes_uncapped"], "net edge YES", r["edge_yes_net"], "NO", r["edge_no_net"])
    print("   orders:", d["orders"])

# zero-shift margin and entry thresholds at the newest frame (bisection on the bot's own carry_forward)
mem = {}
bot = G.GasLadderDrift({})
ctx = Ctx(frames, last, mem, {}, settled=settled_at(frames[last]["ts"]))
evs = bot.open_events(ctx, {})
curve = G.wholesale_curve(ctx)
dly = sorted((e["close"], ev) for ev, e in evs.items() if e["ser"] == G.DAILY and e["close"] > ctx.now)
anc = G.crossing(evs[dly[0][1]]["rows"])["x"]; aday = evs[dly[0][1]]["day"]
w = evs["K:KXAAAGASW-26DEC28"]; cxw = G.crossing(w["rows"])["x"]
def shift_at(mg):
    return G.carry_forward(anc, aday, w["day"], curve, bot.p, mg)[0] - cxw
lo, hi = 0.0, 3.0
for _ in range(60):
    mid = 0.5 * (lo + hi)
    if shift_at(mid) > 0: hi = mid
    else: lo = mid
out["zero_shift_margin_newest"] = round(lo, 4)
out["shift_per_margin_unit"] = round(shift_at(1.0) - shift_at(0.0), 4)
print("\nnewest frame: margin that zeroes W-28 shift =", out["zero_shift_margin_newest"], "; d(centre)/d(margin) over 4 days =", out["shift_per_margin_unit"], "(model-centre sensitivity)")

# per-frame empty-book signal since 12-22 13:00Z (first frame with a daily anchor after seating)
print("\nper-frame empty-book signal 12-22 13:08 -> newest; gate counts and direction of the orders it would send")
tbl = {}
for mg in MARGINS:
    rows = run_gas(frames, [], lambda ts, mg=mg: mg, start=next(i for i, f in enumerate(frames) if f["ts"] > 1797944000), follow_fills=True)
    g = collections.Counter(r["gate"] for r in rows)
    sh = [r["last"]["SW-26DEC28"][2] for r in rows if "SW-26DEC28" in r["last"]]
    dirs = collections.Counter()
    for r in rows:
        for o in r["orders"]:
            if "W-" in o[0] or "GASW" in o[0]:
                dirs[o[0][-1]] += 1
    nrows = len(rows)
    tbl[mg] = {"frames": nrows, "gates": dict(g), "anchored_frames": len(sh), "shift_c_mean": round(100 * sum(sh) / len(sh), 2), "shift_c_min": round(100 * min(sh), 2),
               "shift_c_max": round(100 * max(sh), 2), "frames_with_order_YES": dirs["Y"], "frames_order_NO": dirs["N"],
               "first_order": next((r["t"] + " " + str([(o[0][-12:], o[1], o[3]) for o in r["orders"]]) for r in rows if r["orders"]), None)}
    out["margins"][str(mg)]["since_12_22_1300"] = tbl[mg]
    print(mg, tbl[mg])

# free-book simulation per margin from seating (taker at the displayed ask the bot passes as limit; closes at the bid), marked at newest bid
print("\nfree-book simulation from seating (indicative: no depth cap, bot's own sizes), P&L marked at newest-frame bid, net of fees")
start = next(i for i, f in enumerate(frames) if f["ts"] >= 1797895440.76 - 1)
sim = {}
for mg in MARGINS:
    rows = run_gas(frames, [], lambda ts, mg=mg: mg, start=start, follow_fills=False)
    ev = [(r["t"], [(o[0][-12:], o[1], o[3]) for o in r["orders"]], [c[0][-12:] for c in r["closes"]]) for r in rows if r["orders"] or r["closes"]]
    sim[mg] = ev
    out["margins"][str(mg)]["sim_actions"] = ev
    print(mg, "n action ticks", len(ev))
    for e in ev[:8]:
        print("   ", e)
json.dump(out, open("03_margin_sweep.json", "w"), indent=1, default=str)
