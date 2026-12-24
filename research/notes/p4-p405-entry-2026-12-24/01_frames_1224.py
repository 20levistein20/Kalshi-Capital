"""(a) Real P4-05 code on every recorded 12-24 frame (memory replayed from seating; positions from the fill file)."""
from h import *
res = {}
for label, cls in (("engine_bars", ECtx), ("harness_frame_bars", Ctx)):
    bot = DM.DieselPassThroughM2({}); mem = {}; rows = []
    for i in range(START, len(frames)):
        ctx = make_ctx(cls, i, mem)
        bot.on_tick(ctx)                      # unmodified bot, real min_err=2
        if T(ctx.now, "%m-%d") != "12-24":
            continue
        bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)
        book = mem["prints"]; ms = weekly(ctx); settle = ms[0].close
        cen = bot.centre(ctx, book, bars, settle)
        W = bot.ladder_centre([(m.strike["floor"], m) for m in ms])
        anc = bot.ladder_anchor(ctx)
        d = parts(bot, ctx, book, bars, settle)
        n_errs = len(bot.model_errors(ctx, book, bars, bot.retail_margin(book)[0]))
        r = dict(t=T(ctx.now), ts=ctx.now, n_prints=len(book), n_errs=n_errs, W=W, D=None if anc is None else anc[0],
                 D_close=None if anc is None else T(anc[1]), parts=d, orders=ctx.orders)
        if cen is None or W is None:
            r.update(mu=None, sd=None, gap=None, reason="no centre (n_errs<min_err or stale)" if cen is None else "no W crossing")
        else:
            mu, sd = cen
            assert abs(mu - d["mu"]) < 1e-9
            gap = mu - W
            m492 = ctx.get("K:KXDIESELW-26DEC28-T4.92")
            p = prob_above_normal(mu, sd, 4.92)
            reason = "max_gap" if abs(gap) > bot.p.max_gap else ("orders" if ctx.orders else "inside max_gap, no rung passes shift/edge/price/side/held")
            r.update(mu=mu, sd=sd, gap=gap, p492=p, ya492=m492.ya, yas492=m492.yas, yb492=m492.yb, reason=reason)
        rows.append(r)
    res[label] = rows
    print(f"== {label}: {len(rows)} frames on 12-24")
    print("time   np ne  Dcross  Dclose       mu      sd     Wcross  gap_c   P>4.92  yb/ya(size)     gate -> orders")
    for r in rows:
        f = lambda x, n=4: "  -   " if x is None else f"{x:.{n}f}"
        q = "" if r["gap"] is None else f"{r['yb492']}/{r['ya492']}({r['yas492']})"
        print(f"{r['t'][6:]} {r['n_prints']} {r['n_errs']}  {f(r['D'])}  {r['D_close'] or '-':11s} {f(r['mu'])}  {f(r['sd'],5)}  {f(r['W'])}  "
              + ("  -  " if r['gap'] is None else f"{100*r['gap']:+5.2f}") + f"  {f(r.get('p492'))}  {q:15s} {r['reason']} "
              + "; ".join(f"{o[0].split('-')[-1]} q={o[1]} fair={o[2]} lim={o[3]}" for o in r["orders"]))
    e = next(r for r in rows if r["t"] == "12-24 13:11")
    print(f"at 13:11: replay P(>4.92) = {e['p492']:.4f}; logged fill fair = {FILLS[0]['fair']}; mu={e['mu']:.5f} sd={e['sd']:.5f}")
    print(f"   inputs: ask size {e['yas492']}, engine fill_fraction {CFG['execution']['fill_fraction']} -> max fill {int(e['yas492']*CFG['execution']['fill_fraction'])}; filled {FILLS[0]['qty']}")
    last = mem["prints"]
print("live bot memory prints:", {T(float(k), '%m-%d'): [round(v[0], 4), round(v[2], 5)] for k, v in ACC["mem"]["prints"].items()})
print("replay memory prints  :", {T(float(k), '%m-%d'): [round(v[0], 4), round(v[2], 5)] for k, v in last.items()})
h = hashlib.sha256((ROOT / "strategies/p4_fuel/p4_diesel_passthrough_m2.py").read_bytes()).hexdigest()[:16]
print("strategy file hash", h, "account hash", ACC["hash"], "unmodified" if h == ACC["hash"] else "CHANGED")
json.dump(res, open(OUT / "01_frames_1224.json", "w"), default=str)
