"""(a) What changed between the last blocked frame (12-24 12:40) and the entry frame (13:11); where sigma comes from;
rung-by-rung gate table at the entry and later frames. Real bot code, engine bars."""
from h import *
bot = DM.DieselPassThroughM2({}); mem = {}; S = {}
for i in range(START, len(frames)):
    ctx = make_ctx(ECtx, i, mem); bot.on_tick(ctx)
    if T(ctx.now, "%m-%d") != "12-24" or T(ctx.now, "%H:%M") not in ("12:40", "13:11", "14:12", "15:13"):
        continue
    bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)
    book = json.loads(json.dumps(mem["prints"])); ms = weekly(ctx)
    W = bot.ladder_centre([(m.strike["floor"], m) for m in ms])
    d = parts(bot, ctx, book, bars, ms[0].close)
    mu, sd = bot.centre(ctx, book, bars, ms[0].close); assert abs(mu - d["mu"]) < 1e-9
    S[T(ctx.now, "%H:%M")] = dict(ctx=ctx, bars=bars, book=book, settle=ms[0].close, ms=ms, W=W, d=d, mu=mu, sd=sd)
A, B = S["12:40"], S["13:11"]
a, b = A["d"], B["d"]
print("A = 12:40 (last blocked)   B = 13:11 (entry)")
for k in ("src", "lvl", "t0", "days", "tg", "mg", "base", "corr", "mu", "n_errs"):
    f = lambda v: T(v) if k == "t0" else v
    print(f"  {k:7s} {f(a[k])!s:22s} {f(b[k])!s}")
print(f"  W cross {A['W']:.5f}              {B['W']:.5f}")
print(f"  gap(c)  {100*(A['mu']-A['W']):+.2f}                 {100*(B['mu']-B['W']):+.2f}")
dm, dw = 100 * (B["mu"] - A["mu"]), 100 * (B["W"] - A["W"])
print(f"change in gap = model move {dm:+.2f}c - ladder move {dw:+.2f}c = {dm-dw:+.2f}c")
def mu_of(src):
    bb = bot.reach(src["lvl"], src["tg"] + src["mg"], src["days"])
    errs = bot.model_errors(B["ctx"], A["book"] if src["bk"] == "A" else B["book"], A["bars"] if src["bk"] == "A" else B["bars"], src["mg"])
    return bb, 0.5 * mean([e / g for e, g in errs]) * min(src["days"], 3.0)
cur = dict(lvl=a["lvl"], days=a["days"], tg=a["tg"], mg=a["mg"], bk="A"); prev = sum(mu_of(cur))
print("model move, swapping one input at a time from A to B (order as listed):")
for name, upd in (("start level+time (last print 5.0025 -> D25 ladder crossing)", dict(lvl=b["lvl"], days=b["days"])),
                  ("perp target tg (wholesale)", dict(tg=b["tg"])), ("learned margin", dict(mg=b["mg"])), ("hindcast errors (bars/book)", dict(bk="B"))):
    cur.update(upd); new = sum(mu_of(cur)); print(f"   {name:62s} {100*(new-prev):+.3f}c"); prev = new
print(f"   check: end value {prev:.5f} vs bot mu {B['mu']:.5f}")
print("   hindcast-correction term: A %+.3fc  B %+.3fc (it is capped at min(days,3), days %.2f -> %.2f)" % (100*a["corr"], 100*b["corr"], a["days"], b["days"]))
# counterfactual: entry frame without the D25 ladder
o = bot.ladder_anchor
bot.ladder_anchor = lambda ctx: None
mu0, _ = bot.centre(B["ctx"], B["book"], B["bars"], B["settle"]); bot.ladder_anchor = o
print(f"counterfactual, 13:11 with NO D ladder (walk from last print): mu {mu0:.5f}, gap {100*(mu0-B['W']):+.2f}c -> {'blocked' if abs(mu0-B['W'])>0.05 else 'passes'}")
print(f"gate needs mu <= W+5c = {B['W']+0.05:.5f}; bot mu {B['mu']:.5f}: inside by {100*(B['W']+0.05-B['mu']):.2f}c")
dmu_da = (1 - (bot.p.k_up if b["tg"] + b["mg"] > b["lvl"] else bot.p.k_down)) ** b["days"]
print(f"d(mu)/d(D anchor) = {dmu_da:.3f}: a D25 crossing higher by {100*(B['W']+0.05-B['mu'])/dmu_da:.2f}c would have blocked it")
print("\nD25 ladder rungs that set the anchor at 13:11 (strike yb/ya mid, displayed yb size/ya size):")
for m in sorted((m for m in B["ctx"].markets if m.series == "KXDIESELD" and m.event.endswith("26DEC25")), key=lambda m: m.strike["floor"]):
    if 4.964 <= m.strike["floor"] <= 4.981:
        print(f"   {m.strike['floor']:.3f}  {m.yb}/{m.ya}  mid {0.5*(m.yb+m.ya):.3f}  size {m.ybs}/{m.yas}")
print("\nsigma = max( sqrt((0.29*width)^2 + msd^2 + 0.008^2*days), 1.2*per_day*sqrt(days) );  msd is a fixed 0.06 while n_prints<4")
for k in ("12:40", "13:11", "14:12", "15:13"):
    x = S[k]; d = x["d"]; mg, msd = bot.retail_margin(x["book"])
    errs = bot.model_errors(x["ctx"], x["book"], x["bars"], mg)
    per = math.sqrt(mean([e * e / g for e, g in errs])); w = 0.005 if d["src"] == "D_ladder" else x["book"][max(x["book"], key=float)][1]
    s1 = math.sqrt((0.29 * w) ** 2 + msd ** 2 + bot.p.sd_day ** 2 * d["days"]); s2 = 1.2 * per * math.sqrt(d["days"])
    z = (4.92 - x["mu"]) / x["sd"]
    print(f"  {k}: n_prints {len(x['book'])} msd {msd:.4f} term1 {s1:.5f} term2 {s2:.5f} sd {x['sd']:.5f}; mu {x['mu']:.5f}; P(>4.92) = 1-Phi({z:+.3f}) = {prob_above_normal(x['mu'], x['sd'], 4.92):.4f}")
x = S["13:11"]
print(f"  at 13:11 with sd={S['14:12']['sd']:.4f} P(>4.92) would be {prob_above_normal(x['mu'], S['14:12']['sd'], 4.92):.4f}")
cost = x["ctx"].cost_per("K:KXDIESELW-26DEC28-T4.92", 0.44)
print(f"  edge = P - cost_per = {prob_above_normal(x['mu'], x['sd'], 4.92):.4f} - {cost:.4f} = {prob_above_normal(x['mu'], x['sd'], 4.92)-cost:.4f} (logged 0.3262)")
print("\nrung table (side Y and N) for rungs with an ask in [0.20,0.80]; shift>=2.5c, edge>=0.08, held side only")
for k in ("13:11", "14:12", "15:13"):
    x = S[k]; print(f"  {k} gap {100*(x['mu']-x['W']):+.2f}c")
    for m in sorted(x["ms"], key=lambda m: m.strike["floor"]):
        p = strike_prob(m, lambda s: prob_above_normal(x["mu"], x["sd"], s))
        for yes, ask in ((True, m.ya), (False, m.na)):
            if ask is None or not 0.2 <= ask <= 0.8: continue
            fair = p if yes else 1 - p
            edge = fair - x["ctx"].cost_per(m.id, ask); shift = (x["mu"] - x["W"]) * (1 if yes else -1)
            why = [] 
            if x["ctx"].pos(m.token("Y" if yes else "N")) > 0: why.append("already held (bot never adds)")
            if not yes: why.append("opposite side to held Y" if x["ctx"].positions else "")
            if shift < 0.025: why.append(f"shift {100*shift:+.2f}c")
            if edge < 0.08: why.append(f"edge {edge:+.3f}")
            print(f"     >{m.strike['floor']:.2f} {'Y' if yes else 'N'} ask {ask} fair {fair:.3f} edge {edge:+.3f}: " + (", ".join(w for w in why if w) or "PASSES"))
