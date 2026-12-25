"""Task 1 (P4-06): for every ledger frame from 2026-12-24 18:00Z to the newest, replay on_tick through the engine's own Context at margin 0.75 and 0.93
(live book = YES 118 of >3.34 + 14 of >3.36 on W-28; and a flat book to show what the closed input could have opened).
Per frame: RBOB open/closed, which perp field the bot reads, the perp value it uses, ages, model centre, D-25 anchor and W-28 crossing, gate, order/exit."""
import bisect, copy, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from h import *

frames = load_frames()
iday = next(i for i, f in enumerate(frames) if f["ts"] >= DAY1224)
iS = next(i for i, f in enumerate(frames) if f["ts"] >= FIRST_TS)
f6 = fills_of("P4-06")
i0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC6["born"])
base = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
for i in range(i0, iday):
    base.step(frames, i, params={"margin": margin_at(frames[i]["ts"])})
out = {}
for m in (0.75, 0.93):
    for book in (True, False):
        rep = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
        rep.mem = copy.deepcopy(base.mem)
        rows = []
        for i in range(iday, len(frames)):
            kw = {} if book else {"positions": {}, "cash": 1250.0}
            bot, ctx = rep.step(frames, i, params={"margin": m}, **kw)
            if i < iS:
                continue
            cnt, last = rep.mem["cnt"], rep.mem["last"].get("SW-26DEC28")
            q = ctx.perp("KXRBOBFUTURE")
            bars_ref = ctx.perp_hist("KXRBOBFUTURE", field="ref", res="bars", und=True)
            bars_mid = ctx.perp_hist("KXRBOBFUTURE", field="mid", res="bars", und=True)
            bflag = ctx.perp_hist("KXRBOBFUTURE", field="open", res="bars")
            lob = last_open_bar_ts(ctx, "KXRBOBFUTURE")
            curve = G.wholesale_curve(ctx)
            # W-28 lookups: which curve points feed the centre (anchor day -> 12-28)
            lk = []
            if cnt["anchor"] is not None:
                d0 = next(e["day"] for e in bot.open_events(ctx, {}).values() if e["ser"] == G.DAILY and e["close"] > ctx.now)
                d1 = next(e["day"] for e in bot.open_events(ctx, {}).values() if e["ser"] == G.WEEKLY)
                for day in range(d0 + 1, d1 + 1):
                    t = G.day_ts(day) - bot.p.lag_days * 86400.0
                    j = bisect.bisect_right(curve[0], t) - 1
                    lk.append((T(t, "%m-%d %H:%M"), round(curve[1][j], 4), T(curve[0][j], "%m-%d %H:%M"), curve[0][j] > lob if lob else None))
            rows.append(dict(
                tick=frames[i]["tick"], t=T(ctx.now), ts=ctx.now, open=q.open, last_bar_open_flag=bflag[-1][1],
                field_read="ref", ref_used=round(curve[1][-1] * (q.cs or 1.0) / (q.cs or 1.0), 4), live_ref=q.ref, bar_ref=bars_ref[-1][1], bar_mid=bars_mid[-1][1],
                mid_minus_ref_c=round(100 * (bars_mid[-1][1] - bars_ref[-1][1]), 2), quote_mid=round((q.bid + q.ask) / 2, 4),
                curve_age_min=round((ctx.now - curve[0][-1]) / 60, 1), last_open_bar=None if lob is None else T(lob, "%m-%d %H:%M"),
                open_bar_age_min=None if lob is None else round((ctx.now - lob) / 60, 1), perp_ref_age=ctx.perp_ref_age("KXRBOBFUTURE"),
                anchor=cnt["anchor"], gate=cnt["gate"], ev=cnt["ev"], mu=None if not last else last[0], cross=None if not last else last[1],
                shift_c=None if not last else round(100 * last[2], 2), need_c=None if not last else round(100 * last[3], 2), ncand=None if not last else last[4],
                margin=cnt["margin"], lookups=lk,
                orders=[(o["inst"][-12:], o["qty"], o["limit"], round(o["fair"], 4)) for o in ctx.orders if o["side"] == "buy"],
                exits=[(o["inst"][-12:], o["qty"], o.get("tag")) for o in ctx.orders if o["side"] == "sell"]))
        out[f"{m}_{'live' if book else 'flat'}"] = rows

for key, rows in out.items():
    m, book = key.split("_")
    print(f"\n=== P4-06 margin {m}, {'LIVE book (YES 118 >3.34 @0.56 + 14 >3.36 @0.19, W-28)' if book == 'live' else 'FLAT book (no position, 1250 cash): what the closed input could have opened'} ===")
    print("tick  time  RBOB bar  field   ref_used  barMid-ref  barAge/ lastOpenBar   perp_ref  anchor   W28x    centre  shift need  ncand gate          W-28 gate     orders / exits")
    print("            open open read              (c)        curveAge(min)   (age min)  _age      D-25    cross")
    for r in rows:
        print(f"{r['tick']:4d} {r['t'][6:]}  {r['open']}    {r['last_bar_open_flag']}    ref    {r['ref_used']:.4f}  {r['mid_minus_ref_c']:+6.2f}   {r['curve_age_min']:5.1f}  {r['last_open_bar'][6:]}({r['open_bar_age_min']:6.1f})  {r['perp_ref_age']}  "
              f"{r['anchor']}  {r['cross']:.4f}  {r['mu']:.4f}  {r['shift_c']:+5.2f} {r['need_c']:5.2f}  {r['ncand']}   {r['gate']:12s} {list(r['ev'].values())[0]:12s} {r['orders'] or '-'} {r['exits'] or '-'}")
    g = {}
    for r in rows:
        if r["tick"] >= 226:
            g[r["gate"]] = g.get(r["gate"], 0) + 1
    print(f"  closed frames 226..{rows[-1]['tick']}: gate counts {g}; buy orders {sum(len(r['orders']) for r in rows if r['tick'] >= 226)}; exits {sum(len(r['exits']) for r in rows if r['tick'] >= 226)}")
print("\nW-28 centre lookups (lag 6 d; day-6d 00:00Z) -> value, ts of the curve point read, read from a point NEWER than the last open bar? (live book m0.75, newest frame):")
r = out["0.75_live"][-1]
for x in r["lookups"]:
    print("  ", x)
json.dump(out, open(pathlib.Path(__file__).with_suffix(".json"), "w"), indent=1, default=str)
