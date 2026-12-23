"""Shift (model centre minus W-28 ladder crossing, in cents) and the bot's gate at four reference frames x four margins.
Empty book, real P4-06 code, single-frame runs (prints from settled.json by first-seen time)."""
import json, sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *

frames = load_frames()
def idx(hhmm_ts):
    return min(range(len(frames)), key=lambda i: abs(frames[i]["ts"] - hhmm_ts))
ref = {"entry 12-21 23:50": 1797897035.0, "12-22 13:08 (D-23 listed)": 1797945000.0, "12-23 04:31 (last D anchor)": 1797998000.0,
       "12-23 13:11 (flip tick)": 1798031479.0, "newest 12-23 16:14": frames[-1]["ts"]}
res = {}
for name, ts in ref.items():
    i = idx(ts)
    res[name] = {"frame": T(frames[i]["ts"])}
    for mg in (0.75, 0.93, 1.00, 1.09):
        mem = {}
        ctx = Ctx(frames, i, mem, {}, settled=settled_at(frames[i]["ts"]))
        G.GasLadderDrift({"margin": mg}).on_tick(ctx)
        l = mem["last"].get("SW-26DEC28")
        sides = sorted({o[0][-1] for o in ctx.orders})
        res[name][str(mg)] = None if l is None else {"mu": l[0], "cx": l[1], "shift_c": round(100 * l[2], 2), "need_c": round(100 * l[3], 2),
                                                      "gate": mem["cnt"]["gate"], "order_sides": sides}
print(f'{"frame":30s} | ' + " | ".join(f"m={m}" for m in (0.75, 0.93, 1.00, 1.09)))
for name, d in res.items():
    cells = []
    for mg in ("0.75", "0.93", "1.0", "1.09"):
        c = d.get(mg)
        cells.append("no anchor" if c is None else f'{c["shift_c"]:+.2f}c/{c["need_c"]:.1f} {c["gate"]} {"".join(c["order_sides"])}')
    print(f'{name:30s} ({d["frame"]}) | ' + " | ".join(cells))
json.dump(res, open("03b_sign_flip_table.json", "w"), indent=1)
