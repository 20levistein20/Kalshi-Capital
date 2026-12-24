"""(d) Held position at the 12-28 W-28 print: settlement P&L, latest ladder probability, frozen record, add-more check."""
from h import *
a = json.load(open(ROOT / "data/accounts/P4-05.json")); pos = a["pos"][TOK]; q, px, fee = pos["q"], pos["avg"], pos["fee"]
print("fill:", {k: FILLS[0][k] for k in ("qty", "px", "fee", "fair", "edge", "maker")}, T(FILLS[0]["ts"]), f"(fills for P4-05: {len(FILLS)})")
print(f"cost incl fee {q*px+fee:.2f}; settle > 4.92 (YES): {q*1.0 - q*px - fee:+.2f}; settle <= 4.92: {-(q*px+fee):+.2f}; break-even P(>4.92) = {(q*px+fee)/q:.4f}")
bot = DM.DieselPassThroughM2({}); mem = {}
for i in range(START, len(frames)):
    ctx = make_ctx(ECtx, i, mem); bot.on_tick(ctx)
m = ctx.get("K:KXDIESELW-26DEC28-T4.92"); ms = weekly(ctx)
W = bot.ladder_centre([(x.strike["floor"], x) for x in ms]); mid = 0.5 * (m.yb + m.ya)
bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True); mu, sd = bot.centre(ctx, mem["prints"], bars, ms[0].close)
print(f"latest frame {T(ctx.now)}: >4.92 yb/ya {m.yb}/{m.ya} (size {m.ybs}/{m.yas}), mid {mid:.3f}; W-28 0.5 crossing {W:.4f}; model mu {mu:.4f} sd {sd:.4f} P(>4.92) {prob_above_normal(mu, sd, 4.92):.3f}")
print(f"  P&L at ladder mid {mid:.3f}: expected {q*mid - q*px - fee:+.2f}; marked at bid {m.yb}: {q*m.yb - q*px - fee:+.2f}")
print("  all 12-24 range of >4.92 mid:", end=" ")
mids = [(T(f['ts']), 0.5*(x.yb+x.ya)) for f in frames if T(f['ts'], '%m-%d') == '12-24' for x in f['markets'] if x.id == "K:KXDIESELW-26DEC28-T4.92" and x.yb is not None and x.ya is not None]
print(f"min {min(mids, key=lambda r: r[1])}, max {max(mids, key=lambda r: r[1])}, n={len(mids)}")
S, Wf = 4.9804, 4.9172
print(f"frozen record (00:55): seated centre {S}, ladder {Wf}, midpoint {(S+Wf)/2:.4f}: model closer iff 12-28 print > midpoint. Entry-frame centre 4.9647, ladder 4.9174, midpoint {(4.9647+4.9174)/2:.4f}; latest centre {mu:.4f}, ladder {W:.4f}, midpoint {(mu+W)/2:.4f}")
print(f"  position wins iff print > 4.92 (not the midpoint): {100*(S-4.92):.2f}c below the frozen centre, {100*(Wf-4.92):+.2f}c vs the 00:55 ladder crossing, {100*(W-4.92):+.2f}c vs the latest crossing")
print(f"  desk marks (pods/P4/NOTES.md 12-22): <=4.90 supports persistence (position loses), >4.95 falsifies it (position wins); 4.90..4.95 straddles the strike")
print("\nadd-more check at the latest frame: orders =", ctx.orders, "; positions =", {k: (v.q, v.avg) for k, v in ctx.positions.items()})
acc = [json.load(open(f)) for f in glob.glob(str(ROOT / "data/accounts/*.json"))]
p4 = json.load(open(ROOT / "data/fund/state.json"))["pods"]["P4"]
eq = p4["cash"] + sum(x["cash"] + sum(v["q"] * v.get("mk", 0) for v in x["pos"].values()) for x in acc if x.get("pod") == "P4" and x.get("status") == "active")
lim = 0.005 * eq
print(f"per-market worst-case limit 0.5% x P4 capital ~{eq:,.0f} = ${lim:.0f} (held worst case {q*px+fee:.2f}); bot's own per-order cap min(notional {bot.p.notional:.0f}, 0.9 x {lim:.0f}) = ${min(bot.p.notional, 0.9*lim):.0f}; book budget {bot.p.book_frac} x equity {ctx.equity:.0f} - cost held {q*px:.2f} = ${bot.p.book_frac*ctx.equity - q*px:.0f}")
print("  the bot never adds to a held token (on_tick `continue`); further buys can only be another rung of side Y (max_rungs 2 per tick).")
o = ctx.cost_per("K:KXDIESELW-26DEC28-T4.92", 0.44)
print(f"  entry order requested: qty {int(min(bot.p.notional, 0.9*500)/o)} (${bot.p.notional:.0f} / {o:.4f}); filled {q:.0f} (50% of displayed ask size)")

from engine.fees import fee as _fee
f_exit = _fee(CFG, m, m.yb, q)
print(f"exit alternative: retire now liquidates {q:.0f} at bid {m.yb} (engine liquidate takes the mark, no depth limit), fee {f_exit:.2f}: realised {q*m.yb - q*px - fee - f_exit:+.2f}")
r = [x for x in ms if abs(x.strike["floor"] - 4.94) < 1e-9][0]
p94 = prob_above_normal(mu, sd, 4.94)
print(f"next rung >4.94 at latest frame: yb/ya {r.yb}/{r.ya}, model P {p94:.3f}; it would pass price/edge if ask were in [{bot.p.px_lo}, {min(bot.p.px_hi, p94-bot.p.edge_min-0.02):.2f}] (approx, fee ~0.02) while 2.5c <= gap <= 5c (gap now {100*(mu-W):.2f}c)")
