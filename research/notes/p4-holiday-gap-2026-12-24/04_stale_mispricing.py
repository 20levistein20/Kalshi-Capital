"""How large a mispricing could a frozen wholesale input create? (a) history: size of closure gaps and 1-day moves in the ledger/candles;
(b) what-if: the wholesale really moved by x% at the close and stayed (bars and quote shifted, nothing else) -> run the real bots at tick 233
and compare with the stale (as-recorded) result; (c) P4-06 events whose lookups read the frozen part."""
import bisect, copy, datetime, json, math
from h import *

frames = load_frames()
CLOSE = 1798137989
SLOT_CLOSE = int(CLOSE // 1800) * 1800
N = len(frames) - 1

print("== (a) history of the wholesale input (Kalshi perp hourly candles 12-10..12-24 00:00, and the engine's 30-min bars to 12-24 18:00)")
for t in ("KXRBOBFUTURE", "KXDIESELFUTURE"):
    c = CAND_ALL["candles"][t]
    gaps = []
    for a, b in zip(c, c[1:]):
        if b[0] - a[0] > 3600:
            gaps.append((T(a[0] + 3600), T(b[0]), (b[0] - a[0] - 3600) / 3600, 100 * (b[1] / a[4] - 1)))     # first open after the gap vs last close before it
    print(f" {t} closure gaps (last close -> next open), n={len(gaps)}:")
    for g in gaps:
        print(f"    closed {g[0]} .. {g[1]}  ({g[2]:.0f} h)  open vs previous close {g[3]:+.2f}%")
    cl = [(r[0], r[4]) for r in c if r[4]]
    for h_ in (6, 24, 48):
        rets = []
        for (t0, p0) in cl:
            j = bisect.bisect_left([x[0] for x in cl], t0 + h_ * 3600)
            if j < len(cl) and cl[j][0] == t0 + h_ * 3600:
                rets.append(abs(100 * (cl[j][1] / p0 - 1)))
        rets.sort()
        q = lambda p: rets[min(len(rets) - 1, int(p * len(rets)))]
        print(f"    |{h_}h return| over hourly closes: n={len(rets)} median {q(0.5):.2f}%  p90 {q(0.9):.2f}%  max {rets[-1]:.2f}%")
    bars = [r for r in BARS_ALL[t] if r[0] < SLOT_CLOSE and r[4]]
    mids = [r[1] for r in bars]
    print(f"    bars (open only) {T(bars[0][0])}..{T(bars[-1][0])}: min {min(mids):.4f} max {max(mids):.4f}; last 6 open bars {[round(m, 4) for m in mids[-6:]]}; move 15:30 bar -> 18:00 bar {100 * ([r for r in BARS_ALL[t] if r[0] == SLOT_CLOSE - 1800][0][1] / [r for r in BARS_ALL[t] if r[0] == SLOT_CLOSE - 5 * 1800][0][1] - 1):+.2f}%; 18:00 bar -> frozen close bar {100 * ([r for r in BARS_ALL[t] if r[0] == SLOT_CLOSE][0][1] / [r for r in BARS_ALL[t] if r[0] == SLOT_CLOSE - 1800][0][1] - 1):+.2f}%")
print(" NOTE: two weekend closures only (12-11 22:00 -> 12-14 00:00, 12-18 22:00 -> 12-21 00:00) plus one 2-h halt: n is tiny; no holiday precedent in the ledger.")

SHOCKS = [-0.10, -0.05, -0.03, -0.02, -0.01, 0.0, 0.01, 0.02, 0.03, 0.05, 0.10]

print("\n== (b1) P4-05 (diesel perp, tau 6 d EMA): wholesale moves by x% at the close and stays; real code at tick 233")
f5 = fills_of("P4-05")
j0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC5["born"] - 1)
base5 = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0)
for i in range(j0, N):
    base5.step(frames, i)                                   # memory up to tick 232
res5 = {}
print(" shock   centre   dCentre_c  W28cross  gap_c  | live book (13 YES >4.92): gate -> orders | empty book: gate -> orders (qty, limit, fair)")
for s in SHOCKS:
    out = {}
    for book in (True, False):
        rep = Rep(DM.DieselPassThroughM2, "P4-05", f5, 5000.0)
        rep.mem = copy.deepcopy(base5.mem)
        kw = {} if book else {"positions": {}, "cash": 5000.0}
        bot = DM.DieselPassThroughM2({})
        ctx = rep.ctx_at(frames, N, shock={"KXDIESELFUTURE": (SLOT_CLOSE, 1 + s)}, **kw)
        bot.on_tick(ctx)
        bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)
        ms = next(iter({m.event: 1 for m in ctx.markets if m.series == "KXDIESELW" and m.event.endswith("26DEC28")}))
        mk = [m for m in ctx.markets if m.event == ms]
        cen = bot.centre(ctx, rep.mem["prints"], bars, mk[0].close)
        W = bot.ladder_centre([(m.strike["floor"], m) for m in mk])
        out[book] = (cen, W, [(o["inst"][-6:], int(o["qty"]), o["limit"], round(o["fair"], 3)) for o in ctx.orders], [o for o in ctx.orders if o["side"] == "sell"])
    (cen, W, o_live, _), (_c2, _w2, o_emp, _) = out[True], out[False]
    res5[s] = dict(mu=None if cen is None else cen[0], W=W, live=o_live, empty=o_emp)
    if s == 0.0:
        mu0 = cen[0]
    mu = None if cen is None else cen[0]
    gap = None if mu is None else mu - W
    print(f" {100 * s:+5.0f}%  {('%.5f' % mu) if mu else '  none '}  {('%+.3f' % (100 * (mu - 4.95036))) if mu else '  -  '}   {W:.4f}  {('%+.2f' % (100 * gap)) if gap is not None else ' - '}  | live: {o_live or '-'} | empty: {o_emp or ('none' if mu else 'centre None (no trade)')}")
d = [(s, 100 * (res5[s]["mu"] - mu0)) for s in SHOCKS if res5[s]["mu"]]
print(f" sensitivity (centre change per 1% wholesale move that the bot does not see): {[(f'{100*s:+.0f}%', round(v, 3)) for s, v in d if s in (-0.01, 0.01, 0.05)]} c/gal; ratio per +1%: {100 * (res5[0.01]['mu'] - res5[-0.01]['mu']) / 2:.3f} c/gal; 1% of diesel = {100 * 3.17855 * 0.01:.2f} c/gal")

print("\n== (b2) P4-06 (RBOB perp, lag 6 d): same what-if at tick 233, real code, W-28 ladder")
f6 = fills_of("P4-06")
i0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC6["born"])
base6 = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
for i in range(i0, N):
    base6.step(frames, i, params={"margin": margin_at(frames[i]["ts"])})
print(" shock   W28 centre mu  shift_c  need_c | m0.75 live: gate | m0.75 empty: gate -> orders | m0.93 empty: gate -> orders")
res6 = {}
for s in (-0.10, -0.05, 0.0, 0.05, 0.10):
    cells = []
    for m, book in ((0.75, True), (0.75, False), (0.93, False)):
        rep = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
        rep.mem = copy.deepcopy(base6.mem)
        kw = {} if book else {"positions": {}, "cash": 1250.0}
        bot = G.GasLadderDrift({"margin": m})
        ctx = rep.ctx_at(frames, N, shock={"KXRBOBFUTURE": (SLOT_CLOSE, 1 + s)}, **kw)
        bot.on_tick(ctx)
        last = rep.mem["last"].get("SW-26DEC28")
        cells.append((m, book, rep.mem["cnt"]["gate"], last, [(o["inst"][-6:], int(o["qty"]), o["limit"]) for o in ctx.orders if o["side"] == "buy"]))
    res6[s] = cells
    l0 = cells[0][3]
    print(f" {100 * s:+5.0f}%   {l0[0]:.5f}      {100 * l0[2]:+.2f}   {100 * l0[3]:.2f}  | {cells[0][2]} | {cells[1][2]} -> {cells[1][4] or '-'} | {cells[2][2]} -> {len(cells[2][4])} orders")
print(f" W-28 centre is identical for every shock: {len({round(res6[s][0][3][0], 9) for s in res6}) == 1} (all lookups for 12-26..12-28 sit at 12-20..12-22, before the close)")

print("\n== (c) P4-06: events whose centre WOULD read the frozen wholesale (carry_forward with the real function, anchor 3.3481 from D25, margin 0.75)")
rep = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
ctx = rep.ctx_at(frames, N, positions={}, cash=1250.0)
bot = G.GasLadderDrift({"margin": 0.75})
anchor_x, d0 = 3.3481, datetime.date(2026, 12, 25).toordinal()
print(" event day   centre(stale)  centre if RBOB -5% / +5% at the close   d(centre) per 1% RBOB (c)   vs need ~0.85c and max_gap 4c")
for d1 in ("2026-12-28", "2026-12-30", "2026-12-31", "2027-01-02", "2027-01-04", "2027-01-05"):
    day = datetime.date.fromisoformat(d1).toordinal()
    cs = []
    for s in (0.0, -0.05, 0.05):
        ctx_s = rep.ctx_at(frames, N, positions={}, cash=1250.0, shock={"KXRBOBFUTURE": (SLOT_CLOSE, 1 + s)})
        cs.append(G.carry_forward(anchor_x, d0, day, G.wholesale_curve(ctx_s), bot.p, 0.75)[0])
    print(f" {d1}   {cs[0]:.5f}        {cs[1]:.5f} / {cs[2]:.5f}                {100 * (cs[2] - cs[1]) / 10:.3f}")
json.dump({"p405": {str(k): v for k, v in res5.items()}}, open("04_stale_mispricing.json", "w"), default=str)
