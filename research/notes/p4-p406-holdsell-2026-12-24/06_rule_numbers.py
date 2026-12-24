"""(4) Numbers behind the pre-registered flatten/hold line for the next trader shift. Everything here is a JUDGEMENT built from the tables above, not an edge test.
Inputs: the 12-24 22:23Z quotes, the bot's fair formula, the AAA history (to 12-24 only)."""
import json, pathlib, sys, datetime, math
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *

F = json.load(open(HERE / "05_hold_vs_sell.json"))
M = json.load(open(HERE / "03_model_mechanics.json"))
pr, _ = load_prints()
mid = {d: sum(v) / 2 for d, v in pr.items()}
days = sorted(mid)
frames, fills = C.frames_fills()
i = len(frames) - 1
ctx = H.Ctx(frames, i, {}, {})
bot = G.GasLadderDrift({})
rows = bot.open_events(ctx, {})[W28]["rows"]
f = G.survival(rows)
trust = bot.p.trust

print("=== (a) break-even p* = bid - fee/contract for a range of >3.34 bids (118 lots; fee rounded up per order) ===")
print("bid   fee_pc   p*")
for b in (0.05, 0.10, 0.13, 0.15, 0.21, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55):
    fe = ctx.fee(R34, b, 118) / 118
    print(f"{b:.2f}  {fe:.4f}  {b-fe:.4f}")

print("\n=== (b) the bot's own fair for >3.34 as a function of its shift (centre - W-28 crossing), ladder as of 22:23Z (trust 0.5, cap +-0.15 around mid 0.215) ===")
print("shift_c  fair")
mid34 = 0.215
sh_star = None
for s in (-1.5, -1.0, -0.5, -0.25, -0.1, 0.0, 0.25, 0.5, 0.67, 1.0, 1.5, 2.0):
    fair = min(mid34 + 0.15, max(mid34 - 0.15, f(3.34 - trust * s / 100)))
    print(f"{s:+6.2f}  {fair:.4f}")
pst = F["pstar"]
lo, hi = -3.0, 3.0
for _ in range(60):
    m_ = 0.5 * (lo + hi)
    if min(mid34 + 0.15, max(mid34 - 0.15, f(3.34 - trust * m_ / 100))) > pst:
        hi = m_
    else:
        lo = m_
print(f"the bot's fair equals today's break-even {pst:.4f} at shift {0.5*(lo+hi):+.2f}c (below that the bot's own number says SELL; the bot itself closes only at shift <= -need = -0.84c)")
# bid at which selling beats the bot's own fair
fair_now = F["fair34"]
b = 0.20
while b - ctx.fee(R34, b, 118) / 118 < fair_now and b < 0.95:
    b += 0.005
print(f"bid at which sell-now (net of fee) >= the bot's own fair {fair_now:.4f} (22:23Z): {b:.3f}  (bid now {F['bid']})")
p_lad = 0.215
b2 = 0.20
while b2 - ctx.fee(R34, b2, 118) / 118 < 0.5348 and b2 < 0.95:
    b2 += 0.005
print(f"bid at which sell-now beats persistence+7d drift (P 0.533): {b2:.3f}")

print("\n=== (c) persistence+7d-drift reading for 12-28 after the 12-25 print posts (h = 3 d), vs break-even ===")
def errs(h, win=7):
    out = []
    for d in days:
        t = d + datetime.timedelta(h); dd = d - datetime.timedelta(win)
        if d >= datetime.date(2026, 11, 1) and t in mid and dd in mid:
            out.append(100 * (mid[t] - (mid[d] + h * (mid[d] - mid[dd]) / win)))
    return out
e3 = errs(3)
s3 = sd(e3, 1)
print(f"3-day-ahead error of persistence+7d drift: n={len(e3)} overlapping (n_eff ~ 14), bias {mean(e3):+.2f}c sd {s3:.2f}c")
p18 = mid[datetime.date(2026, 12, 18)]
print("12-25 print mid P25 | 7d drift (c/d, window 12-18..12-25) | 12-28 mean | P(>3.34) normal sd %.2fc | bot carry-from-print centre (margin 0.75, then 0.93)" % s3)
frames_c = G.wholesale_curve(ctx)
pp = bot.p
for P25 in (3.3275, 3.3300, 3.3325, 3.3350, 3.3375, 3.3400, 3.3425, 3.3450, 3.3475, 3.3500, 3.3525, 3.3550):
    dr = (P25 - p18) / 7
    m = P25 + 3 * dr
    p = 1 - ncdf((3.34 - m) / (s3 / 100))
    c75 = G.carry_forward(P25, datetime.date(2026, 12, 25).toordinal(), datetime.date(2026, 12, 28).toordinal(), frames_c, pp, M["margin_075"])[0]
    c93 = G.carry_forward(P25, datetime.date(2026, 12, 25).toordinal(), datetime.date(2026, 12, 28).toordinal(), frames_c, pp, 0.9304)[0]
    print(f"{P25:.4f}            {100*dr:+6.2f}                    {m:.4f}     {p:.3f}       {c75:.4f}  {c93:.4f}")
print("(RBOB curve as of 22:23Z; the real 12-25 frame will add RBOB bars after 12-24 22:23Z, which cannot enter a 12-28 centre at lag 6 anyway.)")
ps = 0.0
lo, hi = 3.30, 3.36
for _ in range(60):
    P = 0.5 * (lo + hi)
    m = P + 3 * (P - p18) / 7
    if 1 - ncdf((3.34 - m) / (s3 / 100)) > pst:
        hi = P
    else:
        lo = P
print(f"12-25 print mid at which persistence+7d-drift P(>3.34) equals break-even {pst:.3f}: {0.5*(lo+hi):.4f}  (= {100*(0.5*(lo+hi)-3.3525):+.1f}c from the 12-24 print)")

print("\n=== (d) how rare are such one-day falls in the 11-01..12-24 sample (daily changes, n printed per line) ===")
d1 = [100 * (mid[d] - mid[d - datetime.timedelta(1)]) for d in days if d >= datetime.date(2026, 11, 1)]
for t in (-1.0, -1.5, -2.0, -2.2, -3.0):
    print(f"1-day change <= {t:+.1f}c: {sum(1 for v in d1 if v <= t + 1e-9)} of {len(d1)}   (last 10 days: {sum(1 for v in d1[-10:] if v <= t + 1e-9)} of 10; last 5 days: {sum(1 for v in d1[-5:] if v <= t + 1e-9)} of 5)")
print("last 5 daily changes (c):", ", ".join(f"{v:+.2f}" for v in d1[-5:]))
print("\nsummary numbers for the rule are quoted from (a)-(c); all thresholds are judgement and not validated out of sample (n = one weekly event).")
