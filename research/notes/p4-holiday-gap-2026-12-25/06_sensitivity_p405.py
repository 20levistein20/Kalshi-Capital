"""Task 3 (P4-05): how far can a closed / mid-biased diesel input move the model centre, and what would it take to emit an order or an exit?  Newest frame (tick 239),
the bot's own code on the engine's Context.  The bot reads bars `mid` (the book mid), so a closed-book bid drop like RBOB's (12-25 00:00Z: bid 2.4166 -> 2.27, mid -7.39c vs ref)
WOULD enter its centre.  Diesel's own closed book has not done that (mid-ref +0.015c); the drops below are what-ifs, not data."""
import copy, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from h import *
from engine.sdk import strike_prob, prob_above_normal

frames = load_frames(); N = len(frames) - 1
iday = next(i for i, f in enumerate(frames) if f["ts"] >= DAY1224)
f5 = fills_of("P4-05")
j0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC5["born"] - 1)
b5 = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0)
for i in range(j0, N):
    b5.step(frames, i)
CLOSE_SLOT = int(CLOSE_TS // 1800) * 1800
T0 = 1798156800.0           # 12-25 00:00Z: when RBOB's closed bid dropped


def run(live=True, **kw):
    rep = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0)
    rep.mem = copy.deepcopy(b5.mem)
    k2 = {} if live else {"positions": {}, "cash": 5000.0}
    bot, ctx = rep.step(frames, N, **k2, **kw)
    bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)
    ws = [m for m in ctx.markets if m.series == "KXDIESELW" and m.event.endswith("26DEC28") and m.strike.get("floor") is not None]
    cen = bot.centre(ctx, rep.mem["prints"], bars, ws[0].close)
    W = bot.ladder_centre([(m.strike["floor"], m) for m in ws])
    mu, sd = cen
    h = [m for m in ws if m.strike["floor"] == 4.92][0]
    fair = strike_prob(h, lambda x: prob_above_normal(mu, sd, x))
    return dict(mu=mu, sd=sd, W=W, gap=mu - W, bar=bars[-1][1], fair=fair, bid=h.yb, orders=[o for o in ctx.orders if o["side"] == "buy"], exits=[o for o in ctx.orders if o["side"] == "sell"])


base = run()
print(f"newest frame tick {frames[N]['tick']} {T(frames[N]['ts'])}Z: diesel open={frames[N]['perps']['P:KXDIESELFUTURE']['open']} bid/ask {frames[N]['perps']['P:KXDIESELFUTURE']['bid']}/{frames[N]['perps']['P:KXDIESELFUTURE']['ask']} ref {frames[N]['perps']['P:KXDIESELFUTURE']['ref']}; last bar mid {base['bar']}")
print(f"as recorded: centre {base['mu']:.5f} sd {base['sd']:.4f} W-28 crossing {base['W']:.4f} gap {100*base['gap']:+.2f}c (max_gap 5.00c, min_shift 2.50c); held >4.92 fair {base['fair']:.3f} vs bid {base['bid']} (exit if fair <= bid + 0.01)")

print("\n== A. hidden move of the diesel level at the close (bars + tape + quote x factor from 12-24 18:30; what-if)")
print("   move   centre      d(centre)   gap_c   usable  >4.92 fair  exit(live)  flat-book orders")
for pct in (-10, -5, -2, -1, -0.5, 0, 0.5, 1, 2, 5, 10):
    fac = 1 + pct / 100.0
    lv, fl = run(True, shock={"KXDIESELFUTURE": (CLOSE_SLOT, fac)}), run(False, shock={"KXDIESELFUTURE": (CLOSE_SLOT, fac)})
    print(f"  {pct:+5.1f}%  {lv['mu']:.5f}  {100*(lv['mu']-base['mu']):+7.3f}c  {100*lv['gap']:+6.2f}  {str(abs(lv['gap'])<=0.05):5s}  {lv['fair']:.3f}      {len(lv['exits'])}           {len(fl['orders'])}")
print("   per 1% (= 3.18c of diesel): d(centre) =", f"{100*(run(True, shock={'KXDIESELFUTURE': (CLOSE_SLOT, 1.01)})['mu']-run(True, shock={'KXDIESELFUTURE': (CLOSE_SLOT, 0.99)})['mu'])/2:+.4f}c")
print("   (closed-bar flat copies alone: the 12-24 note measured -0.68c over 96 h at constant quote; the EMA is continuous-time)")

print("\n== B. the RBOB-style closed-book BID drop applied to DIESEL from 12-25 00:00Z (ref and ask untouched; bars mid -= drop/2). RBOB's actual drop: 14.66c = mid 7.33c, mid-ref -7.39c")
print("   bid drop   barMid     centre      d(centre)   gap_c   usable  exit(live)  flat-book orders")
for d in (0.0, 0.1466, 0.30, 0.60):
    lv, fl = run(True, bid_drop={"KXDIESELFUTURE": (T0, d)}), run(False, bid_drop={"KXDIESELFUTURE": (T0, d)})
    print(f"   {100*d:5.1f}c   {lv['bar']:.5f}  {lv['mu']:.5f}  {100*(lv['mu']-base['mu']):+7.3f}c  {100*lv['gap']:+6.2f}  {str(abs(lv['gap'])<=0.05):5s}  {len(lv['exits'])}           {len(fl['orders'])}")

print("\n== C. first uniform hidden move (0.1% steps) that changes what the bot does at tick 239")
def first(pred, sign):
    for j in range(1, 400):
        pct = sign * 0.1 * j
        if pred(run(True, shock={"KXDIESELFUTURE": (CLOSE_SLOT, 1 + pct / 100)}), run(False, shock={"KXDIESELFUTURE": (CLOSE_SLOT, 1 + pct / 100)})):
            return pct
    return None
cases = [("live book: an 'edge gone' EXIT of the 13 YES >4.92", lambda lv, fl: len(lv["exits"]) > 0),
         ("flat book: entries switched OFF by max_gap (|gap| > 5c)", lambda lv, fl: abs(fl["gap"]) > 0.05),
         ("flat book: entries switched OFF by min_shift (gap < 2.5c) / no pick", lambda lv, fl: len(fl["orders"]) == 0)]
for name, pred in cases:
    up, dn = first(pred, +1), first(pred, -1)
    print(f"   {name}: first up-move {up}% , first down-move {dn}%")
