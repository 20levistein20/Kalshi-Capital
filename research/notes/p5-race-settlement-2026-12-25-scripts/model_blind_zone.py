"""APPENDIX (trader request 4). Exact behaviour of TouchRace.model() near a barrier and the exit logic's blind zone, exercised on the
live bot's own code (no edits) for the live position: 10 NO on K:KXGOLDHIT-30DEC272359-3500V3850-YES at 0.38 (YES = 3,500 first).
Uses the latest recorded frame for the market object, the real PerpHistory for the bot's vol, and bisection on model()."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import *   # noqa

snaps = frames()
snap = snaps[-1]
bot = TouchRace()
P = bot.p
hist = load_hist()
ctx = make_ctx(snap, only_ids={GOLD}, hist=hist)
m = ctx.get(GOLD)
pk = "KXGOLDPERP"
q = ctx.perp(pk)
cs = q["cs"]
bars = ctx.perp_hist(pk, "ref", "bars", n=P.n_bars, und=True)
vol0 = realized_vol(bars)
S_now = q["ref"] / cs
print("latest frame %s | gold ref %.2f | bot's vol0 (realised, %d bars) %.4f | T = %.3f y | market YES %s/%s NO %s/%s" % (
    utc(snap["ts"]), S_now, len(bars), vol0, (m.close - ctx.now) / YEAR_S, m.yb, m.ya, m.nb, m.na))
L, U = 3500.0, 3850.0
print("barriers L=%.0f U=%.0f, band_buf %.2f -> model() is defined only for %.2f < S < %.2f" % (L, U, P.band_buf, L * (1 + P.band_buf), U * (1 - P.band_buf)))


def pyes(S, v0=None):
    r = bot.model(ctx, m, S, vol0 if v0 is None else v0)
    return None if r is None else 0.5 * (r[0] + r[1]), r


# 1. where model() returns None: probe
print("\n1. model() on a price grid (bot's vol0): None / (lo, hi) of P(YES = 3,500 first)")
for S in (3850.0, 3812.0, 3811.5, 3811.4, 3700.0, 3639.0, 3600.0, 3578.0, 3550.0, 3536.0, 3535.1, 3535.0, 3534.9, 3520.0, 3500.0, 3499.0):
    p_, r = pyes(S)
    print("   S=%8.1f  %s" % (S, "None" if r is None else "(%.4f, %.4f)  NO fair %.4f" % (r[0], r[1], 1 - p_)))
# sensitivity to vol: bracket collapses at T ~ 1y
for v in (0.05, 0.17, 0.4, 1.0):
    _, r = pyes(3639.0, v)
    print("   vol0=%.2f at S=3639: %s" % (v, r))
print("   other None branches in model(): T<=0 or S<=0; race(): parse_race(m.id) is None; any of the three vol-bracket values None.")


def bisect(f, a, b, n=60):
    fa = f(a)
    for _ in range(n):
        mid = 0.5 * (a + b)
        if f(mid) == fa:
            a = mid
        else:
            b = mid
    return 0.5 * (a + b)


# 2. exit logic thresholds for a held NO (copied from on_tick): sell if fair < bid - take_gap or fair < avg - stop_gap, fair = 1 - p_yes
avg = 0.38
print("\n2. exit rule for held NO (avg %.2f): sell if NO fair < NO bid - %.2f  OR  NO fair < avg - %.2f = %.2f ; only if model() is not None and bid exists" % (
    avg, P.take_gap, P.stop_gap, avg - P.stop_gap))


def nofair(S):
    p_, r = pyes(S)
    return None if r is None else 1.0 - p_


def S_for_fair(x, lo=3536.0, hi=3810.0):
    # NO fair is increasing in S; find S with nofair = x
    a, b = lo, hi
    for _ in range(80):
        mid = 0.5 * (a + b)
        if nofair(mid) < x:
            a = mid
        else:
            b = mid
    return 0.5 * (a + b)


print("   stop-loss trigger (NO fair < %.2f): gold below %.1f" % (avg - P.stop_gap, S_for_fair(avg - P.stop_gap)))
print("   take-gap trigger depends on the market's NO bid at that tick: gold below S where NO fair = bid - 0.01")
for bid in (0.36, 0.32, 0.28, 0.24, 0.20, 0.16, 0.12):
    print("     NO bid %.2f -> exit when NO fair < %.2f -> gold < %.1f" % (bid, bid - P.take_gap, S_for_fair(bid - P.take_gap)))
print("   (these S levels are on the perp 'ref' the bot reads; the market's own NO bid is what gets hit, so the take-gap exit is tick- and book-dependent)")

# 3. blind zone and worked P&L
Sb_lo, Sb_hi = L * (1 + P.band_buf), U * (1 - P.band_buf)
print("\n3. blind zone for the held NO: model() is None at gold <= %.2f (losing side: toward 3,500) and >= %.2f (winning side: toward 3,850)" % (Sb_lo, Sb_hi))
fl = nofair(Sb_lo + 0.01)
fh = nofair(Sb_hi - 0.01)
print("   NO fair just above the lower blind edge (S=%.2f): %.4f ; just below the upper blind edge (S=%.2f): %.4f" % (Sb_lo + 0.01, fl, Sb_hi - 0.01, fh))
print("   stop-loss region (last chance to exit on the model): %.1f < S < %.1f, i.e. %.1f gold points wide; below %.0f the bot holds blind." % (
    Sb_lo, S_for_fair(avg - P.stop_gap), S_for_fair(avg - P.stop_gap) - Sb_lo, Sb_lo))
print("   distance from now (%.2f): to the blind edge %.1f pts (%.2f%%), to the stop %.1f pts (%.2f%%), to the 3,500 barrier %.1f pts (%.2f%%)" % (
    S_now, S_now - Sb_lo, (S_now / Sb_lo - 1) * 100, S_now - S_for_fair(avg - P.stop_gap), (S_now / S_for_fair(avg - P.stop_gap) - 1) * 100, S_now - L, (S_now / L - 1) * 100))
qty, fee_in = 10, 0.17
pnl_lose = -fee_in - qty * avg
pnl_win = -fee_in + qty * (1.0 - avg)
print("\n   Settlement P&L (engine broker.settle: payout NO = 1 - yes_payout, no settlement fee; entry fee %.2f already paid):" % fee_in)
print("     gold hits 3,500 first (YES wins, NO pays 0): %+.2f   (10 x %.2f cost + %.2f fee)" % (pnl_lose, avg, fee_in))
print("     gold hits 3,850 first (NO wins, pays 1.00):  %+.2f" % pnl_win)
print("   Value left to protect when the bot goes blind: NO fair ~%.3f x 10 = $%.2f at S=%.2f, less the exit taker fee %.2f -> best-case recovery by exiting there ~ $%.2f of the $%.2f at risk" % (
    fl, fl * qty, Sb_lo + 0.01, ctx.fee(GOLD, fl, qty), fl * qty - ctx.fee(GOLD, fl, qty), qty * avg))
for S in (3600.0, 3578.0, 3560.0, 3540.0):
    f_ = nofair(S)
    print("   if the bot sells at a NO bid equal to model fair at S=%.0f (%.3f): P&L %+.2f (fee %.2f)" % (S, f_, qty * (f_ - avg) - fee_in - ctx.fee(GOLD, f_, qty), ctx.fee(GOLD, f_, qty)))
print("   (the bid it would actually hit is the market's; the book was 0.32 bid when fair was ~0.40 on 12-25, i.e. the bid sits ~8c under fair)")
print("\n   exits are only evaluated when: perp open, >= %d bars, ref > 0 (cache), lim not blocked/halt/frozen, and every slow tick (30 min): a move through 3,578 -> 3,535 inside one tick is never seen." % P.min_bars)

# 4. what the exit code does for each case (documentation of the branches)
print("""
4. Branches (strategies/p5_path/p5_touch_race.py, on_tick):
   held token -> pk = MAP[series][0]; `if pk not in cache: continue`  (no exit if the perp is closed, bars < min_bars, vol None, or ref <= 0)
   r = self.model(ctx, mk, S, vol); `if r is None or not bid: continue`    (no exit if model() is None -- inside band_buf, beyond a barrier -- or no bid)
   p_yes = mean(r); fair = p_yes (YES held) or 1 - p_yes (NO held)
   sell the WHOLE position at the taker bid if fair < bid - take_gap(0.01)  or  fair < avg - stop_gap(0.15)
   `if lim.blocked or lim.state in ('halt','frozen'): return` runs BEFORE the exit loop: a frozen/halted bot also cannot exit.
   Entries are never opened inside the band either (model() None -> `continue`).""")
