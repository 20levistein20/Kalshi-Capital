"""(3) Hold-to-12-28 vs sell-now for the held 118 YES >3.34 (avg 0.56) and 14 YES >3.36 (avg 0.19). Quotes: the latest ledger frame (22:23Z).
Fees: engine/fees.py via the real ctx (taker 0.07*C*P*(1-P) rounded up to the cent, series multiplier). Settlement: YES pays 1 iff the print > strike, no settlement fee (engine/broker.py settle).
Three explicit probability sources: (1) the W-28 ladder's own curve, (2) the bot's model (its own fair; and a full-trust reading), (3) persistence + measured drift with its error sd.
No look-ahead: every input is what the 22:23Z ctx and the print history up to 12-24 show. Entry fees ($2.20) and avg prices are sunk: the decision depends on bid, fee and p only."""
import json, pathlib, sys, math
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *

HS = json.load(open(HERE / "02_history_stats.json"))
M = json.load(open(HERE / "03_model_mechanics.json"))
frames, fills = C.frames_fills()
i = len(frames) - 1
fr = frames[i]
bot = G.GasLadderDrift({})
ctx = H.Ctx(frames, i, {}, {})
w = bot.open_events(ctx, {})[W28]
rows = w["rows"]
by = {m.id: m for k, v, m in rows}
m34, m36 = by[R34], by[R36]
pos, cash = H.book_at(fills, fr["ts"] + 1)
q34, a34 = pos["K:KXAAAGASW-26DEC28-3.3400:Y"]
q36, a36 = pos["K:KXAAAGASW-26DEC28-3.3600:Y"]
print(f"frame {T(fr['ts'])}Z; ledger book: YES >3.34 x{q34:.0f} @ {a34:.4f}, YES >3.36 x{q36:.0f} @ {a36:.4f}; cash {cash:.2f}")
print("W-28 rungs (strike: bid/ask, bid size / ask size, mid used by the bot):")
for k, v, m in rows:
    print(f"  >{k:.2f}: {m.yb}/{m.ya}  {getattr(m,'ybs',None)}/{getattr(m,'yas',None)}  mid {v}")
bid34, ask34, bid36, ask36 = m34.yb, m34.ya, m36.yb, m36.ya
fee_sell = ctx.fee(R34, bid34, int(q34))
fee_pc = fee_sell / q34
print(f"\nSELL NOW 118 >3.34 at the bid {bid34}: proceeds {q34*bid34:.2f}, taker fee {fee_sell:.2f} (formula 0.07*118*{bid34}*{1-bid34:.2f} = {0.07*q34*bid34*(1-bid34):.4f} -> rounded up), net {q34*bid34 - fee_sell:.2f} = {bid34 - fee_pc:.4f}/contract")
print(f"  bid size {m34.ybs:.0f} >= 118 and the paper broker fills at most 50% of a displayed level per tick: {0.5*m34.ybs:.0f} available -> one tick fills it.")
print(f"  >3.36 x14: bid {bid36} (none) -> not sellable now; ask {ask36}. Held to settlement under either choice.")
pstar = bid34 - fee_pc
print(f"BREAK-EVEN: sell beats hold iff P(print > 3.34) < {pstar:.4f}  (= bid - fee/contract; a 1c rise in the bid lifts it ~1c). Hold-minus-sell = 118 x (p - {pstar:.4f}).")
print(f"  at the 17:47Z bid 0.13 the break-even was {0.13 - ctx.fee(R34, 0.13, 118)/118:.4f}; the desk's 0.13/0.25 marks are stale (bid now {bid34}).")

# ---- source 1: the ladder
f = G.survival(rows)
fit = fit_normal(rows)
p34_L = next(v for k, v, m in rows if abs(k - 3.34) < 1e-6)
p35_L = next(v for k, v, m in rows if abs(k - 3.35) < 1e-6)
p33_L = next(v for k, v, m in rows if abs(k - 3.33) < 1e-6)
p36_L = 0.5 * ask36            # ask-only rung: ask/2 as in p4-p406-d25 (upper bound ask 0.02, lower bound 0)
print(f"\nSOURCE 1 ladder (mids): P(>3.33)={p33_L:.3f} P(>3.34)={p34_L:.3f} (bid {bid34}/ask {ask34}) P(>3.35)={p35_L:.3f} P(>3.36)={p36_L:.3f} (ask-only {ask36}: in [0, {ask36}])")
print(f"  OLS normal fit over the {fit[2]} two-sided rungs in [0.03,0.97]: mean {fit[0]:.4f} sd {100*fit[1]:.2f}c")

# ---- source 2: the bot
shift = M["centre_075"] - M["w28_x"]
trust, cap = bot.p.trust, bot.p.fair_cap
fair34 = min(p34_L + cap, max(p34_L - cap, f(3.34 - trust * shift)))
print(f"\nSOURCE 2 bot: centre@0.75 {M['centre_075']:.4f}, W-28 crossing {M['w28_x']:.4f}, shift {100*shift:+.2f}c, trust {trust}, cap {cap}")
print(f"  (a) the bot's own fair for >3.34 = survival(3.34 - trust*shift) clipped to mid +-{cap}: {fair34:.4f}   [= candidates() expression]")
curve_a = lambda k: f(k - trust * shift)
curve_b = lambda k: f(k - 1.0 * shift)
print(f"  (b) full-trust reading: the ladder's own shape moved by the whole shift: P(>3.34)={curve_b(3.34):.4f}; 0.93 margin centre {M['centre_093']:.4f} -> P(>3.34)={f(3.34-(M['centre_093']-M['w28_x'])):.4f}")
print(f"  (a') uncapped trust-0.5 curve P(>3.34)={curve_a(3.34):.4f}; P(>3.36)={curve_a(3.36):.4f} (bot computes no value for a rung with no bid)")

# ---- source 3: persistence + drift
last = HS["last_mid"]
e = HS["errors"]
D = HS["drifts_c_per_day"]
h = 4
srcs3 = []
for lab, key, dr in (("persistence, zero drift", "4|persistence (zero drift)", 0.0), ("persistence + 7-day drift", "4|persistence + trailing 7-day drift", D["7"]),
                     ("persistence + 14-day drift", "4|persistence + trailing 14-day drift", D["14"]), ("persistence + 54-day drift [look-ahead]", "4|insample", None)):
    if dr is None:
        dr = e["4|insample"]["drift_c_per_day"]
        s = e["4|insample"]["sd"]
    else:
        s = e[key]["sd"]
    m = last + h * dr / 100.0
    srcs3.append((lab, m, s / 100.0))
# nonparametric: empirical 4-day errors of the 7-day-drift rule (needs the series again)
pr, _ = load_prints()
import datetime
mid = {d: sum(v) / 2 for d, v in pr.items()}
errs = []
for d in sorted(mid):
    t = d + datetime.timedelta(4); dd = d - datetime.timedelta(7)
    if d >= datetime.date(2026, 11, 1) and t in mid and dd in mid:
        errs.append(mid[t] - (mid[d] + 4 * (mid[d] - mid[dd]) / 7))
def emp_p(strike, m):
    need = strike - m
    return sum(1 for x in errs if x > need) / len(errs)
print(f"\nSOURCE 3 persistence + drift: last print {last:.4f} (12-24), h=4 d; normal with the rule's own 4-day error sd; n=50/48 overlapping windows, n_eff ~12-15, ONE falling regime")
for lab, m, s in srcs3:
    print(f"  {lab:42s} mean {m:.4f} sd {100*s:.2f}c  P(>3.34)={1-ncdf((3.34-m)/s):.3f}  P(>3.36)={1-ncdf((3.36-m)/s):.3f}")
m7 = srcs3[1][1]
print(f"  empirical (no normal): {len(errs)} 4-day errors of the 7-day-drift rule: share with print > 3.34 given mean {m7:.4f}: {emp_p(3.34, m7):.3f}; > 3.36: {emp_p(3.36, m7):.3f}")
print(f"  (bias of that rule over the sample: realised - forecast = {e['4|persistence + trailing 7-day drift']['bias']:+.2f}c; ignoring it)")

# ---- EV table
print(f"\n=== EV of holding vs selling the 118 lots now (forward-looking $, entry fees and avg price sunk) ===")
sell_net = q34 * bid34 - fee_sell
print("source                                    P(>3.34)  E[hold payoff]  sell net now  hold - sell   sd of hold payoff   P(>3.36)  14-lot EV vs cost 0.19")
srcs = [("1 ladder mid", p34_L, p36_L),
        ("1 ladder, ask end of 0.21/0.22 quote", ask34, ask36),
        ("2a bot's own fair (trust .5, cap .15)", fair34, curve_a(3.36)),
        ("2b bot full trust, margin 0.75", curve_b(3.34), curve_b(3.36)),
        ("2b bot full trust, margin 0.93 [counterfactual]", f(3.34 - (M["centre_093"] - M["w28_x"])), f(3.36 - (M["centre_093"] - M["w28_x"])))]
for lab, m, s in srcs3:
    srcs.append(("3 " + lab, 1 - ncdf((3.34 - m) / s), 1 - ncdf((3.36 - m) / s)))
srcs.append(("3 empirical, 7-day-drift errors", emp_p(3.34, m7), emp_p(3.36, m7)))
ev = {}
for lab, p, p36 in srcs:
    hold = q34 * p
    sdv = q34 * math.sqrt(p * (1 - p))
    print(f"{lab:42s} {p:7.3f}   {hold:9.2f}      {sell_net:9.2f}    {hold - sell_net:+8.2f}       {sdv:8.2f}        {p36:6.3f}   {q36*(p36-a36):+7.2f}")
    ev[lab] = {"p34": p, "p36": p36, "hold_minus_sell": hold - sell_net}
print("(row 'ladder at ask' only shows the 0.22 end of the 0.21/0.22 quote.)")

# ---- outcome by print bin
bins = [("x <= 3.330", -9, 3.330), ("3.330 < x <= 3.340", 3.330, 3.340), ("3.340 < x <= 3.350", 3.340, 3.350), ("3.350 < x <= 3.360", 3.350, 3.360), ("x > 3.360", 3.360, 9)]
def binp(surv, lo, hi):
    a = 1.0 if lo <= -9 else surv(lo)
    b = 0.0 if hi >= 9 else surv(hi)
    return a - b
S_lad = lambda k: {3.33: p33_L, 3.34: p34_L, 3.35: p35_L, 3.36: min(p35_L, p36_L)}[round(k, 2)]
S_bota = lambda k: {3.33: curve_a(3.33), 3.34: min(p34_L + cap, max(p34_L - cap, curve_a(3.34))), 3.35: curve_a(3.35), 3.36: curve_a(3.36)}[round(k, 2)]
S_botb = lambda k: curve_b(k)
m7, s7 = srcs3[1][1], srcs3[1][2]
S_p7 = lambda k: 1 - ncdf((k - m7) / s7)
m0, s0 = srcs3[0][1], srcs3[0][2]
S_p0 = lambda k: 1 - ncdf((k - m0) / s0)
print(f"\n=== Outcomes by 12-28 print bin (P&L vs cost basis, net of the $2.20 sunk entry fees; 118 x >3.34 and 14 x >3.36) ===")
print("bin                    | HOLD all | SELL 118 now, hold 14 | diff (hold-sell) | P ladder | P bot(a) | P bot full-trust | P persist+7d | P persist 0 drift")
for lab, lo, hi in bins:
    x = (lo + hi) / 2 if lo > -9 and hi < 9 else (hi - 0.0025 if lo <= -9 else lo + 0.0025)
    y34 = 1.0 if x > 3.34 else 0.0
    y36 = 1.0 if x > 3.36 else 0.0
    hold = q34 * (y34 - a34) + q36 * (y36 - a36) - 2.20
    sell = q34 * (bid34 - a34) - fee_sell + q36 * (y36 - a36) - 2.20
    print(f"{lab:22s} | {hold:+8.2f} | {sell:+8.2f}            | {hold - sell:+8.2f}         | {binp(S_lad,lo,hi):7.3f}  | {binp(S_bota,lo,hi):7.3f}  | {binp(S_botb,lo,hi):7.3f}          | {binp(S_p7,lo,hi):7.3f}      | {binp(S_p0,lo,hi):7.3f}")
print("bin edges: a print exactly on a strike is NOT above it (YES iff strictly greater). Bin (3.34,3.35] and (3.35,3.36] pay the same on >3.34; only >3.36 adds the 14 lots.")
print("Expected total P&L vs cost basis, by source (sum over bins of P x P&L):")
def pnl(x, sell):
    y34 = 1.0 if x > 3.34 else 0.0; y36 = 1.0 if x > 3.36 else 0.0
    return (q34 * (bid34 - a34) - fee_sell if sell else q34 * (y34 - a34)) + q36 * (y36 - a36) - 2.20
reps = [3.325, 3.335, 3.345, 3.355, 3.365]
for lab, S in (("ladder", S_lad), ("bot (a)", S_bota), ("bot full trust", S_botb), ("persist+7d drift", S_p7), ("persist zero drift", S_p0)):
    ps = [binp(S, lo, hi) for _l, lo, hi in bins]
    eh = sum(p * pnl(x, False) for p, x in zip(ps, reps)); es = sum(p * pnl(x, True) for p, x in zip(ps, reps))
    print(f"  {lab:20s} E[hold] {eh:+8.2f}   E[sell now] {es:+8.2f}   hold-sell {eh-es:+7.2f}   (probabilities sum {sum(ps):.3f})")
print("The 5 bins use the rung curves as given (for the bot (a) curve the >3.34 rung is the capped value, so its bins may not be monotone; see the column).")

# ---- how the W ladder did before (n = 1): W-21, the only other weekly in the ledger
S = json.load(open(HERE / "01_series.json"))
ev21 = []
for j, f_ in enumerate(frames):
    b = bot.open_events(H.Ctx(frames, j, {}, {}), {}).get("K:KXAAAGASW-26DEC21")
    if b:
        cx = G.crossing(b["rows"])
        if cx:
            ev21.append((f_["ts"], cx["x"]))
print(f"\n=== W-21 (the only previous weekly in the ledger): crossing vs print 3.3425 (bracket (3.340,3.345]) ===")
for ts, x in ev21[::6] + [ev21[-1]]:
    print(f"  {T(ts)}Z crossing {x:.4f}  error vs print mid {100*(x-0.5*(3.340+3.345)):+.2f}c   ({(datetime.datetime(2026,12,21,4,59,tzinfo=UTC).timestamp()-ts)/86400:.2f} d before the 04:59Z close)")
print("  n = 1 weekly, horizons <= 1.2 d here (W-21's listing is not in the frames); says nothing about the 4-day horizon of W-28.")
json.dump({"pstar": pstar, "bid": bid34, "fee_sell": fee_sell, "sell_net": sell_net, "ev": ev, "fair34": fair34}, open(HERE / "05_hold_vs_sell.json", "w"), indent=1)
