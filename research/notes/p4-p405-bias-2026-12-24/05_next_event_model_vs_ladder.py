"""Supplement to (c): on every recorded frame where a LATER D event is listed beside the nearest one, the bot (min_err=0 hypothetical, so the
hindcast-correction is partly missing early on) has a centre for that later event (walk from the nearest D ladder's crossing) AND the ladder has its
own crossing; both are scored against the event's settled print.  Only events whose print is in settled.json can be scored (D22, D23; D24 pending).
No look-ahead: each frame uses only what the ctx shows then.  Read-only."""
import json, sys, collections
sys.path.insert(0, "/home/claude/kalshi-capital/research/notes/p4-live-bot-audit-2026-12-23")
from common import *
from engine.sdk import mean
OUT = pathlib.Path(__file__).resolve().parent
frames = load_frames(); live = json.load(open(ROOT / "data/accounts/P4-05.json"))
start = next(i for i, f in enumerate(frames) if f["ts"] >= live["born"] - 1)
bot = DM.DieselPassThroughM2({"min_err": 0}); mem = {}
sett = {k: v[0] for k, v in SETTLED.items()}
class C0: pass
c0 = C0(); c0.settled = sett; br = bot.brackets(c0)
print_by_close = {d: 0.5 * (lo + hi) for d, (lo, hi) in br.items() if True}
rows = []
n_two = 0; n_frames = 0
for i in range(start, len(frames)):
    f = frames[i]; ctx = Ctx(frames, i, mem, {}, equity=5000.0, cash=5000.0, settled=settled_at(f["ts"])); bot.on_tick(ctx)
    bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)
    if len(bars) < 48 or not mem.get("prints"): continue
    evs = {}
    for m in ctx.markets:
        if m.series == "KXDIESELD" and m.close and m.strike and m.strike.get("floor") is not None: evs.setdefault(m.event, []).append(m)
    n_frames += 1
    if len(evs) >= 2: n_two += 1
    if len(evs) < 2: continue
    order = sorted(evs, key=lambda e: evs[e][0].close)
    for e in order[1:]:
        ms = evs[e]; cl = ms[0].close
        d = cl - mem["off"]                      # civil midnight of the print date
        if d not in print_by_close and int(d) not in {int(k) for k in print_by_close}: continue
        pv = print_by_close.get(d)
        cen = bot.centre(ctx, mem["prints"], bars, cl); lad = bot.ladder_centre([(m.strike["floor"], m) for m in ms])
        if cen is None or lad is None or pv is None: continue
        rows.append((T(f["ts"]), e[-9:], round((cl - ctx.now) / 3600, 1), cen[0], lad, pv))
by = collections.defaultdict(list)
for r in rows: by[r[1]].append(r)
print(f"frames with a book and bars: {n_frames}; frames with TWO OR MORE open D events listed: {n_two}")
print("later-D-event frames with a model centre, ladder crossing and a settled print:")
for e, rs in by.items():
    print(f"  {e}: frames {len(rs)}, print {rs[0][5]:.4f}, lead {rs[0][2]:.1f}h -> {rs[-1][2]:.1f}h")
    print(f"     model centre error mean {100*mean([r[5]-r[3] for r in rs]):+.2f}c (MAE {100*mean([abs(r[5]-r[3]) for r in rs]):.2f}c); ladder crossing error mean {100*mean([r[5]-r[4] for r in rs]):+.2f}c (MAE {100*mean([abs(r[5]-r[4]) for r in rs]):.2f}c); model above ladder on {sum(r[3]>r[4] for r in rs)} of {len(rs)}")
    for r in rs[::6]: print(f"       {r[0]} lead {r[2]:5.1f}h model {r[3]:.4f} ladder {r[4]:.4f} print {r[5]:.4f}")
print("n events scorable:", len(by), "(one event is not a sample: this is a datum, not evidence)")
json.dump(rows, open(OUT / "05_next_event_model_vs_ladder.json", "w"))
