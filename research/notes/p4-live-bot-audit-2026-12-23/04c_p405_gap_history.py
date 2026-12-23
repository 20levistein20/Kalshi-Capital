"""P4-05: if the min_err gate were not there (min_err=0, HYPOTHETICAL), what would max_gap (0.05) and the side have been on each frame?
Uses the bot's own centre()/ladder_centre(); memory (prints, off) from the real bot run."""
import json, sys, collections
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
frames = load_frames()
live = json.load(open(ROOT / "data/accounts/P4-05.json"))
start = next(i for i, f in enumerate(frames) if f["ts"] >= live["born"] - 1)
bot = DM.DieselPassThroughM2({"min_err": 0}); mem = {}
rows = []
for i in range(start, len(frames)):
    f = frames[i]; ctx = Ctx(frames, i, mem, {}, equity=5000.0, cash=5000.0, settled=settled_at(f["ts"]))
    bot.on_tick(ctx)
    bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)
    if len(bars) < 48 or not mem.get("prints"): continue
    ev = {}
    for m in ctx.markets:
        if m.series == "KXDIESELW" and m.strike and m.strike.get("floor") is not None: ev.setdefault(m.event, []).append(m)
    for e, ms in ev.items():
        cen = bot.centre(ctx, mem["prints"], bars, ms[0].close)
        anc = bot.ladder_centre([(m.strike["floor"], m) for m in ms])
        if cen and anc:
            rows.append((T(f["ts"]), e[-9:], round(cen[0], 4), round(anc, 4), round(100 * (cen[0] - anc), 2), len(mem["prints"]), len(ctx.orders)))
print("t, event, mu, ladder centre, gap(c) [+ = model above ladder], n_prints, orders (with min_err=0)")
for r in rows[::4] + rows[-3:]: print(r)
g = [r[4] for r in rows]
print("n ticks with a W gap", len(g), "| |gap| > 5.0c on", sum(abs(x) > 5.0 for x in g), "| gap range", min(g), max(g), "| orders sent with min_err=0:", sum(r[6] for r in rows))
json.dump(rows, open("04c_p405_gap_history.json", "w"))
