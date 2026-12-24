"""Per-tick gate of P4-06 (margin 0.75 live, and 0.93) and P4-05 (paused as live, and as if unpaused) for every ledger frame
from the last open tick (225) to tick 233, with the perp's open flag, last-bar age, frozen age and the model centre."""
import copy, json
from h import *

frames = load_frames()
DAY = 1798070400.0                                 # 12-24 00:00Z
iday = next(i for i, f in enumerate(frames) if f["ts"] >= DAY)
SHOW = 224                                          # tick printed from (two open ticks for reference)
iS = next(i for i, f in enumerate(frames) if f["tick"] == SHOW)
CLOSE = 1798137989

# ---------------- P4-06 ----------------
f6 = fills_of("P4-06")
i0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC6["born"])
base = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
for i in range(i0, iday):
    base.step(frames, i, params={"margin": margin_at(frames[i]["ts"])})
runs = {(m, b): (copy.deepcopy(base.mem), Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)) for m in (0.75, 0.93) for b in (True, False)}
out6 = {}
for (m, book), (mem, rep) in runs.items():
    rep.mem = mem
    rows = []
    for i in range(iday, len(frames)):
        kw = {} if book else {"positions": {}, "cash": 1250.0}
        bot, ctx = rep.step(frames, i, params={"margin": m}, **kw)
        if frames[i]["tick"] < SHOW:
            continue
        cnt, last = mem["cnt"], mem["last"].get("SW-26DEC28")
        rq = ctx.perp("KXRBOBFUTURE")
        ba = bar_info(ctx, "KXRBOBFUTURE")
        curve = G.wholesale_curve(ctx)
        rows.append(dict(tick=frames[i]["tick"], t=T(ctx.now), ts=ctx.now, open=rq.open, bar_ts=T(ba[0], "%H:%M"), bar_age_min=round(ba[1], 1),
                         frozen_min=round((ctx.now - frozen_since(ctx, "KXRBOBFUTURE")) / 60, 1), curve_last_age_min=round((ctx.now - curve[0][-1]) / 60, 1),
                         ref=rq.ref, anchor=cnt["anchor"], gate=cnt["gate"], ev=cnt["ev"], mu=None if not last else last[0],
                         cross=None if not last else last[1], shift=None if not last else last[2], need=None if not last else last[3],
                         ncand=None if not last else last[4], margin=cnt["margin"],
                         orders=[(o["inst"][-12:], o["qty"], o["limit"], o["fair"]) for o in ctx.orders if o["side"] == "buy"],
                         closes=[o["inst"][-12:] for o in ctx.orders if o["side"] == "sell"]))
    out6[f"{m}_{'live' if book else 'empty'}"] = rows

c = lambda v: "   -  " if v is None else f"{100 * v:+6.2f}"
for key, rows in out6.items():
    m, book = key.split("_")
    print(f"\n=== P4-06 margin {m}, {book} book (live book = YES 118 of >3.34 + 14 of >3.36 on W-28) ===")
    print("tick time  RBOBopen barTs barAge frozen curveAge   ref    anchor  W28cross  centre  shift_c need_c ncand  gate        per-event gate        orders / closes")
    for r in rows:
        print(f"{r['tick']:4d} {r['t'][6:]}  {r['open']}     {r['bar_ts']}  {r['bar_age_min']:5.1f}  {r['frozen_min']:6.1f} {r['curve_last_age_min']:6.1f}   {r['ref']}  {r['anchor'] if r['anchor'] else '  -  '}  "
              f"{('%.4f' % r['cross']) if r['cross'] else '  -   '}  {('%.4f' % r['mu']) if r['mu'] else '  -   '}  {c(r['shift'])} {c(r['need'])}  {r['ncand']}   {r['gate']:12s} {list(r['ev'].values())}  {r['orders'] or '-'} {r['closes'] or '-'}")
    n_ord = sum(len(r["orders"]) for r in rows if r["tick"] >= 226)
    n_cl = sum(len(r["closes"]) for r in rows if r["tick"] >= 226)
    g = {}
    for r in rows:
        if r["tick"] >= 226:
            g[r["gate"]] = g.get(r["gate"], 0) + 1
    print(f"ticks 226..233 gate counts {g}; orders {n_ord}; closes {n_cl}")

# ---------------- P4-05 ----------------
f5 = fills_of("P4-05")
j0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC5["born"] - 1)
b5 = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0)
for i in range(j0, iday):
    b5.step(frames, i)
out5 = {}
for book in (True, False):
    rep = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0)
    rep.mem = copy.deepcopy(b5.mem)
    rows = []
    for i in range(iday, len(frames)):
        kw = {} if book else {"positions": {}, "cash": 5000.0}
        bot, ctx = rep.step(frames, i, **kw)
        if frames[i]["tick"] < SHOW:
            continue
        bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)
        ws = {}
        for m in ctx.markets:
            if m.series == "KXDIESELW" and m.event.endswith("26DEC28") and m.strike and m.strike.get("floor") is not None:
                ws.setdefault(m.event, []).append(m)
        ms = next(iter(ws.values()))
        settle = ms[0].close
        cen = bot.centre(ctx, rep.mem["prints"], bars, settle)
        W = bot.ladder_centre([(m.strike["floor"], m) for m in ms])
        anc = bot.ladder_anchor(ctx)
        dq = ctx.perp("KXDIESELFUTURE")
        ba = bar_info(ctx, "KXDIESELFUTURE")
        r = dict(tick=frames[i]["tick"], t=T(ctx.now), ts=ctx.now, open=dq.open, bar_age_min=round(ba[1], 1), frozen_min=round((ctx.now - frozen_since(ctx, "KXDIESELFUTURE")) / 60, 1),
                 nbars=len(bars), last_bar=bars[-1][1], D=None if anc is None else anc[0], W=W,
                 orders=[(o["inst"][-14:], o["qty"], o["limit"], round(o["fair"], 4)) for o in ctx.orders if o["side"] == "buy"],
                 closes=[o["inst"][-14:] for o in ctx.orders if o["side"] == "sell"])
        if cen is None or W is None:
            r.update(mu=None, sd=None, gap=None, reason="no centre" if cen is None else "no W crossing")
        else:
            mu, sd = cen
            gap = mu - W
            r.update(mu=mu, sd=sd, gap=gap,
                     reason="max_gap(blocked)" if abs(gap) > bot.p.max_gap else ("orders" if ctx.orders else "inside max_gap: no rung passes shift/edge/price/side/held"))
        rows.append(r)
    out5["live" if book else "empty"] = rows
for key, rows in out5.items():
    print(f"\n=== P4-05 as if UNPAUSED, {key} book (live book = 13 YES >4.92 on KXDIESELW-26DEC28); live account is PAUSED, engine skips on_tick (runner.py:425-428) ===")
    print("tick time  dieselOpen barAge frozen   lastBar  Dladder  Wcross   centre    sd    gap_c  gate/reason -> orders / closes")
    for r in rows:
        f = lambda x, n=4: "  -   " if x is None else f"{x:.{n}f}"
        print(f"{r['tick']:4d} {r['t'][6:]}  {r['open']}       {r['bar_age_min']:5.1f}  {r['frozen_min']:6.1f}   {r['last_bar']:.5f}  {f(r['D'])}   {f(r['W'])}   {f(r['mu'])}  {f(r['sd'], 4)}  "
              + ("  -  " if r['gap'] is None else f"{100 * r['gap']:+5.2f}") + f"  {r['reason']} -> {r['orders'] or '-'} {r['closes'] or '-'}")
    print("ticks 226..233 orders:", sum(len(r["orders"]) for r in rows if r["tick"] >= 226), "closes:", sum(len(r["closes"]) for r in rows if r["tick"] >= 226))
print("\nP4-05 AS PAUSED (live): on_tick is not called at ticks 228..233 (6 ticks); ticks 226, 227 ran live: the replay above shows no order at either (live: no fill after 13:11).")
json.dump({"p406": out6, "p405": out5}, open("02_replay_postclose.json", "w"), indent=1, default=str)
