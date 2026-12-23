"""P4-05 (diesel M2): run the REAL bot on every frame since seating (on_tick, so prints/watch plumbing are exactly the bot's) and, beside it,
decompose the decision for each open D/W event with the bot's own methods, naming the FIRST gate that stops it.
Gates in code order: perp/limits/bars>=48 -> event listed -> centre(): print book empty, stale (max_age) / settle<=t0, no wholesale target,
min_err hindcast count, kill_rmse -> ladder_centre None -> |mu-anchor|>max_gap -> window (900 s < settle-now <= span) -> shift<min_shift -> edge<edge_min -> px band."""
import json, sys, math, collections
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *

frames = load_frames()
live = json.load(open(ROOT / "data/accounts/P4-05.json"))
born = live["born"]
start = next(i for i, f in enumerate(frames) if f["ts"] >= born - 1)
bot = DM.DieselPassThroughM2({})
p = bot.p
mem, rows, fn = {}, [], collections.Counter()
evfn = collections.Counter()

def diagnose(ctx, bars):
    book = ctx.memory.get("prints", {})
    out = {}
    by = {}
    for m in ctx.markets:
        if m.series in ("KXDIESELD", "KXDIESELW") and m.close and m.strike and m.strike.get("floor") is not None:
            by.setdefault(m.event, []).append(m)
    for ev, ms in by.items():
        settle, span = ms[0].close, (p.weekly_days if ms[0].series == "KXDIESELW" else p.daily_days)
        d = {"series": ms[0].series, "settle": T(settle), "hours_to_close": round((settle - ctx.now) / 3600, 1)}
        if not book:
            d["gate"] = "no_prints"; out[ev] = d; continue
        key = max(book, key=float); lvl, width, _o = book[key]
        t0 = float(key) + ctx.memory.get("off", 18000.0)
        anc = bot.ladder_anchor(ctx)
        d["last_print"] = round(lvl, 4)
        if anc is not None and anc[1] > t0 and anc[1] <= settle:
            lvl, t0, width = anc[0], anc[1], 0.005
        d["start_level"] = round(lvl, 4)
        if ctx.now - t0 > p.max_age * 86400.0 or settle <= t0:
            d["gate"] = "stale_or_settle<=t0"; out[ev] = d; continue
        mg, msd = bot.retail_margin(book)
        d["margin"] = round(mg, 4)
        tg = bot.target(bars, ctx.now, settle)
        if tg is None:
            d["gate"] = "no_target"; out[ev] = d; continue
        days = (settle - t0) / 86400.0
        mu = bot.reach(lvl, tg + mg, days)
        errs = bot.model_errors(ctx, book, bars, mg)
        d["n_errs"] = len(errs)
        if len(errs) < p.min_err:
            d["gate"] = "min_err"; out[ev] = d; continue
        rmse = math.sqrt(sum(e * e for e, _g in errs) / len(errs))
        d["rmse"] = round(rmse, 4)
        if rmse > p.kill_rmse:
            d["gate"] = "kill_rmse"; out[ev] = d; continue
        per_day = math.sqrt(sum(e * e / g for e, g in errs) / len(errs))
        mu += 0.5 * (sum(e / g for e, g in errs) / len(errs)) * min(days, 3.0)
        d["mu"] = round(mu, 4)
        anchor = bot.ladder_centre([(m.strike["floor"], m) for m in ms])
        d["ladder_centre"] = None if anchor is None else round(anchor, 4)
        if anchor is None:
            d["gate"] = "no_ladder_centre"; out[ev] = d; continue
        d["gap_c"] = round(100 * (mu - anchor), 2)
        d["side_if_traded"] = "YES" if mu > anchor else "NO"
        if abs(mu - anchor) > p.max_gap:
            d["gate"] = "max_gap"; out[ev] = d; continue
        if not (900 < settle - ctx.now <= span * 86400.0):
            d["gate"] = "window"; out[ev] = d; continue
        if abs(mu - anchor) < p.min_shift:
            d["gate"] = "min_shift"; out[ev] = d; continue
        d["gate"] = "edge_or_px_stage"; out[ev] = d
    return out

for i in range(start, len(frames)):
    f = frames[i]
    ctx = Ctx(frames, i, mem, {}, equity=5000.0, cash=5000.0, settled=settled_at(f["ts"]))
    bot.on_tick(ctx)
    bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)
    dg = diagnose(ctx, bars) if len(bars) >= 48 else {}
    stage = "bars<48" if len(bars) < 48 else ("no_event_listed" if not dg else "events")
    for ev, d in dg.items():
        evfn[d["gate"]] += 1
    gate_set = sorted({d["gate"] for d in dg.values()})
    rows.append({"t": T(f["ts"]), "ts": f["ts"], "stage": stage, "n_bars": len(bars), "n_prints": len(mem.get("prints", {})), "orders": list(ctx.orders), "events": dg})
    fn[stage if stage != "events" else "|".join(gate_set)] += 1

print("frames", len(rows), rows[0]["t"], "->", rows[-1]["t"])
print("replay prints", {k: [round(v[0], 4), round(v[1], 4), None if v[2] is None else round(v[2], 3)] for k, v in mem["prints"].items()})
print("live   prints", {k: [round(v[0], 4), round(v[1], 4), round(v[2], 3)] for k, v in live["mem"]["prints"].items()})
print("orders sent by the real on_tick over all frames:", sum(len(r["orders"]) for r in rows), " (live n_fills", live["n_fills"], ")")
print("\ntick-level funnel (first-gate sets per tick):")
for k, v in fn.most_common(): print(f"  {v:3d}  {k}")
print("\nevent-level first-failing gate counts:")
for k, v in evfn.most_common(): print(f"  {v:4d}  {k}")
# print-count timeline
print("\nprint count by tick: first tick with n_prints >= 1,2,3:")
for n in (1, 2, 3):
    r = next((r for r in rows if r["n_prints"] >= n), None)
    print("  n_prints>=%d first at %s" % (n, r["t"] if r else None))
r_first_err = next((r for r in rows if any(d.get("n_errs", 0) >= p.min_err for d in r["events"].values())), None)
print("first tick where model_errors >= min_err (%d): %s" % (p.min_err, r_first_err["t"] if r_first_err else None))
print("\nlast 8 ticks, per event:")
for r in rows[-8:]:
    print(r["t"], "n_prints", r["n_prints"])
    for ev, d in r["events"].items():
        print("    ", ev[-18:], {k: v for k, v in d.items() if k not in ("series",)})
# right-side check at newest frame vs the ladders
last = rows[-1]
print("\nNEWEST FRAME", last["t"])
for ev, d in last["events"].items():
    print("  ", ev, d)
json.dump({"tick_funnel": dict(fn), "event_funnel": dict(evfn), "rows": rows}, open("04_p405_funnel.json", "w"), indent=1, default=str)
