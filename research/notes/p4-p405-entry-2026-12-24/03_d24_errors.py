"""(b) The bot's own one-step errors (bot.model_errors, study-03 section B1) with D24 in the book, at the mid and both bin edges,
plus the point-in-time variant (margin learned before the print); (c) kill rule of the 12-24 bias study, section (d)."""
from h import *
bot = DM.DieselPassThroughM2({}); mem = {}; cen = []
for i in range(START, len(frames)):
    ctx = make_ctx(ECtx, i, mem); bot.on_tick(ctx)
    bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True); book = mem.get("prints") or {}
    ms = weekly(ctx)
    if not ms or not book or len(bars) < 48: continue
    c = bot.centre(ctx, book, bars, ms[0].close); W = bot.ladder_centre([(m.strike["floor"], m) for m in ms])
    if c is None or W is None: continue
    n = len(bot.model_errors(ctx, book, bars, bot.retail_margin(book)[0]))
    cen.append((ctx.now, c[0] - W, n))
keys = sorted(book, key=float)
assert T(float(keys[-1]), "%m-%d") == "12-24"
def show(bk, mgfix=None):
    mg = bot.retail_margin(bk)[0] if mgfix is None else mgfix
    e = bot.model_errors(ctx, bk, bars, mg)
    return mg, {T(float(k), "%m-%d"): 100 * x for k, (x, g) in zip(keys[1:], e)}
print("B1 as written in study 03 (current book, current learned margin), error = actual - one-step forecast, cents")
tg24 = book[keys[-1]][0] - book[keys[-1]][2]
res = {}
for v in (4.9850, 4.9875, 4.9900):
    bk = {k: list(x) for k, x in book.items()}; bk[keys[-1]] = [v, 0.005, v - tg24]
    mg, e = show(bk); errs = list(e.values()); res[v] = e
    print(f"  D24={v:.4f}: margin {mg:.4f}  " + "  ".join(f"{k} {x:+.3f}" for k, x in e.items()) + f"   n={len(errs)} mean {mean(errs):+.3f} RMSE {math.sqrt(mean([x*x for x in errs])):.3f}; forecast D24 {v - e['12-24']/100:.5f}")
    k3 = bk
prior = {k: book[k] for k in keys[:-1]}
mg3 = bot.retail_margin(prior)[0]
print(f"point-in-time variant (margin learned before D24, {mg3:.4f}, n_obs=3):")
for v in (4.9850, 4.9875, 4.9900):
    bk = {k: list(x) for k, x in book.items()}; bk[keys[-1]] = [v, 0.005, v - tg24]
    print(f"  D24={v:.4f}: D24 error {show(bk, mg3)[1]['12-24']:+.3f}c")
print(f"previous study (margin 1.6780, D24 absent): D22 {show(prior)[1]['12-22']:+.3f}c  D23 {show(prior)[1]['12-23']:+.3f}c  (published -0.65, -1.68)")
d24 = [res[v]["12-24"] for v in res]
print("\n(c) kill rule (study findings section d), evaluated on data through", T(frames[-1]["ts"]))
print(f"  (i) D24 and D25 errors both >= -0.5c: D24 = {res[4.9875]['12-24']:+.3f}c (range {min(d24):+.3f}..{max(d24):+.3f} over the bin) -> " +
      ("IMPOSSIBLE whatever D25 prints: D24 fails at every point of its bin" if max(d24) < -0.5 else "D24 passes at some point of the bin"))
inside = [(t, g, n) for t, g, n in cen if abs(g) <= 0.05 and n >= 2]
print(f"  (ii) unmodified bot inside max_gap on a live frame with n_errs>=2: {len(inside)} frames: " + ", ".join(f"{T(t)} ({100*g:+.2f}c, n_errs {n})" for t, g, n in inside))
print("  kill trigger 'one-step error <= -2.0c on any print' (B1 convention = bin mid):")
for k in res[4.9875]:
    print(f"     {k}: mid {res[4.9875][k]:+.3f}c")
bk = {k: list(x) for k, x in book.items()}; bk[keys[-1]] = [4.986, 0.005, 4.986 - tg24]
print(f"     D24 over the 3-decimal values the bin allows (4.986..4.990, AAA publishes 3 decimals; >4.985 is strict): {show(bk)[1]['12-24']:+.3f}c .. {res[4.9900]['12-24']:+.3f}c -> not fired; margin to trigger {res[4.9875]["12-24"]+2:.2f}c at mid")
print(f"     caveats: the excluded edge 4.9850 gives {res[4.9850]['12-24']:+.3f}c, and the point-in-time variant gives {show(bk, mg3)[1]['12-24']:+.3f}c at 4.986 (both past -2.0c); the rule names study-03 B1, not the point-in-time variant")
a = json.load(open(ROOT / "data/accounts/P4-05.json"))
pos = a["pos"][TOK]; pnl = a["cash"] + pos["q"] * pos["mk"] - a["start"]
print(f"  kill trigger 'net P&L < -$100': marked P&L {pnl:+.2f} (cash {a['cash']} + {pos['q']} x mark {pos['mk']} - {a['start']}); worst case on the held position -{pos['q']*pos['avg']+pos['fee']:.2f} -> cannot fire on this position alone")
print(f"  kill trigger 'settled W/D print lost': n_settled {a['n_settled']} -> undecided (W-28 closes {T(pos['close'])})")
print(f"  trigger 'no settled trade by 12-31': undecided; the held W-28 position settles before then")
