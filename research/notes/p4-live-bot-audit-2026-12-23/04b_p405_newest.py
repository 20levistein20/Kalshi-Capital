"""P4-05 at the newest frame: hindcast errors, what max_gap would have to be, and what orders (side, rung, qty, fair) the bot WOULD send if only
max_gap were widened (HYPOTHETICAL: max_gap is not in BANDS, so no trader can do this; used only to see the side and size)."""
import json, sys, csv
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *

frames = load_frames(); i = len(frames) - 1
mem = {}
bot0 = DM.DieselPassThroughM2({})
# warm the memory through every frame exactly as live
for k in range(next(j for j, f in enumerate(frames) if f["ts"] >= 1797820001 - 1), len(frames)):
    c = Ctx(frames, k, mem, {}, equity=5000.0, cash=5000.0, settled=settled_at(frames[k]["ts"]))
    bot0.on_tick(c)
ctx = Ctx(frames, i, mem, {}, equity=5000.0, cash=5000.0, settled=settled_at(frames[i]["ts"]))
bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)
book = mem["prints"]
mg, msd = bot0.retail_margin(book)
errs = bot0.model_errors(ctx, book, bars, mg)
print("margin", round(mg, 4), "msd", msd)
print("hindcast errors (actual - one-step forecast, days):", [(round(e, 4), g) for e, g in errs])
print("diesel perp bars: last", bars[-1], " 24h ago", bars[-49] if len(bars) >= 49 else None)
for mgap in (0.05, 0.06, 0.07):
    b = DM.DieselPassThroughM2({"max_gap": mgap})
    m2 = json.loads(json.dumps(mem)); c = Ctx(frames, i, m2, {}, equity=5000.0, cash=5000.0, settled=settled_at(frames[i]["ts"]))
    b.on_tick(c)
    print(f"max_gap {mgap}: orders", [(o[0][-14:], o[1], o[2], o[3]) for o in c.orders])
# W-28 diesel ladder around the crossing
evs = {}
for m in ctx.markets:
    if m.series == "KXDIESELW": evs.setdefault(m.event, []).append(m)
for ev, ms in evs.items():
    print(ev, [(m.strike["floor"], m.yb, m.ya) for m in sorted(ms, key=lambda m: m.strike["floor"])])
D = ROOT / "research/notes/p4-aaa-history-2026-12-22/"
rows = list(csv.DictReader(open(D / "diesel_prints.csv")))
print("diesel prints tail (history file):", [(r["date"], r["mid"]) for r in rows[-5:]])
json.dump({"errs": errs, "margin": mg}, open("04b_p405_newest.json", "w"))
