"""Task 3 (P4-05, PAUSED since tick 228): what it would do per ledger frame from 2026-12-24 18:00Z to the newest if un-paused (live book = 13 YES >4.92 on KXDIESELW-26DEC28,
and a flat book), through the engine's own Context. Per frame: diesel perp open/closed, the field it reads (bars `mid`, never `ref`), the value used, its age,
model centre / sd, D-25 anchor, W-28 crossing, gap vs max_gap, `usable`, held-rung fair vs bid (exit rule fair <= bid + exit_gap), orders and exits."""
import copy, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from h import *
from engine.sdk import strike_prob, prob_above_normal

frames = load_frames()
iday = next(i for i, f in enumerate(frames) if f["ts"] >= DAY1224)
iS = next(i for i, f in enumerate(frames) if f["ts"] >= FIRST_TS)
f5 = fills_of("P4-05")
j0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC5["born"] - 1)
b5 = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0)
for i in range(j0, iday):
    b5.step(frames, i)


def diag(bot, rep, ctx, i):
    bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)               # exactly the bot's read (field defaults to 'mid')
    refb = ctx.perp_hist("KXDIESELFUTURE", field="ref", res="bars", und=True)
    ws = [m for m in ctx.markets if m.series == "KXDIESELW" and m.event.endswith("26DEC28") and m.strike and m.strike.get("floor") is not None]
    settle = ws[0].close
    cen = bot.centre(ctx, rep.mem["prints"], bars, settle)
    W = bot.ladder_centre([(m.strike["floor"], m) for m in ws])
    anc = bot.ladder_anchor(ctx)
    q = ctx.perp("KXDIESELFUTURE")
    lob = last_open_bar_ts(ctx, "KXDIESELFUTURE")
    r = dict(tick=frames[i]["tick"], t=T(ctx.now), ts=ctx.now, open=q.open, field="bars.mid", bar_mid=bars[-1][1], bar_ref=refb[-1][1],
             mid_minus_ref_c=round(100 * (bars[-1][1] - refb[-1][1]), 3), bar_age_min=round((ctx.now - bars[-1][0]) / 60, 1),
             last_open_bar_age_min=None if lob is None else round((ctx.now - lob) / 60, 1), nbars=len(bars), D=None if anc is None else anc[0], W=W,
             orders=[(o["inst"][-14:], o["qty"], o["limit"], round(o["fair"], 4)) for o in ctx.orders if o["side"] == "buy"],
             exits=[(o["inst"][-14:], o["qty"], o.get("tag")) for o in ctx.orders if o["side"] == "sell"])
    if cen is None or W is None:
        r.update(mu=None, sd=None, gap=None, usable=None, held=None, why="no centre" if cen is None else "no W crossing")
        return r
    mu, sd = cen
    gap = mu - W
    r.update(mu=mu, sd=sd, gap=gap, usable=abs(gap) <= bot.p.max_gap, why="")
    held = None
    for k, m in [(m.strike["floor"], m) for m in ws]:
        if k == 4.92:
            p = strike_prob(m, lambda x: prob_above_normal(mu, sd, x))
            held = dict(fair=p, bid=m.yb, ask=m.ya, margin_to_exit_c=None if m.yb is None else round(100 * (m.yb + bot.p.exit_gap - p), 2))
    r["held"] = held
    return r


out = {}
for book in (True, False):
    rep = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0)
    rep.mem = copy.deepcopy(b5.mem)
    rows = []
    for i in range(iday, len(frames)):
        kw = {} if book else {"positions": {}, "cash": 5000.0}
        bot, ctx = rep.step(frames, i, **kw)
        if i >= iS:
            rows.append(diag(bot, rep, ctx, i))
    out["live" if book else "flat"] = rows
f = lambda x, n=4: "  -   " if x is None else f"{x:.{n}f}"
for key, rows in out.items():
    print(f"\n=== P4-05 as if UNPAUSED, {key} book ({'13 YES >4.92 @0.44' if key == 'live' else 'no position, $5000 cash'}); the live account is PAUSED: engine/runner.py `if a['paused']: cancel_buys; continue` ===")
    print("tick  time  dslOpen field     barMid   bar-ref(c) barAge lastOpenBarAge  D-25 anchor  W-28 cross  centre   sd    gap_c  usable  >4.92 fair/bid  exit-margin(c)  orders / exits")
    for r in rows:
        h = r.get("held") or {}
        print(f"{r['tick']:4d} {r['t'][6:]}   {r['open']}    {r['field']}  {r['bar_mid']:.5f}  {r['mid_minus_ref_c']:+6.3f}  {r['bar_age_min']:5.1f}   {r['last_open_bar_age_min']:7.1f}     {f(r['D'])}      {f(r['W'])}     {f(r['mu'])}  {f(r['sd'])}  "
              + ("  -  " if r['gap'] is None else f"{100 * r['gap']:+5.2f}") + f"  {str(r['usable']):5s}  {f(h.get('fair'), 3)}/{h.get('bid')}  {h.get('margin_to_exit_c')}  {r['orders'] or '-'} {r['exits'] or '-'}  {r['why']}")
    nz = [r for r in rows if r["tick"] >= 226]
    print(f"  closed frames 226..{rows[-1]['tick']}: orders {sum(len(r['orders']) for r in nz)} in {sum(1 for r in nz if r['orders'])} frames; exits {sum(len(r['exits']) for r in nz)}; usable in {sum(1 for r in nz if r['usable'])} of {len(nz)}")
print("\nP4-05 as PAUSED (live): on_tick is not called from tick 228 (19:49Z): its memory stopped changing there (01_validate: last matching tick 227); nothing it reads can create an order or exit.")
json.dump(out, open(pathlib.Path(__file__).with_suffix(".json"), "w"), indent=1, default=str)
