"""Copper daily ladder, 11 h before the 5 PM ET print: buy NO on the lowest-strike upper-wing rung priced 2-10c.

Half a day before a KXCOPPERD close, the 'greater than K' rungs whose YES mid is 2-10c are the upper wing. In Kalshi's
candle quotes (scripts/cell.py --series KXCOPPERD --band 2-10 --side no --h 11-13, 798 cells counted in the lead table)
no such rung paid YES on 61 close days (0 of 368), +2.99c a contract net of the taker fee, 0 losing days; that is
UNPROVEN ('no loss yet', a t on zero variance): one wing rung that pays costs about -96c and takes the mean to about
+1.4c. The mirror wing (YES 90-98c) is -2.34c with 4 losing of 54 days and the same cell at 1 h is -0.32c, so this is
one horizon on one side of one ladder, not a width error. On recorded books the displayed size at this horizon has a
median near 1 contract, so the file sizes off the displayed NO size and takes at most half of it.
The cell scores the NEWEST hourly quote inside its 11-13 h window, which is the quote 11 h out, so the entry window is
the first half hour at or under 11.5 h (h_lo 11, h_hi 11.5). The same rule entered at 13 h lost on 4 of 46 close days and
at 12 h on 2 of 45 (first version of this file, window 11-13 h: 61 bets, 4 lost, -0.06c a day): the claim is an 11 h claim.
This file exists to be put on the forward board (recorded books after registration) and for nothing else.

Nested rungs: if a higher 'greater' rung pays, every lower one pays. So one entry per event, on the LOWEST strike in
the band (the rung that carries the risk); never a second rung, never an add.
Fair: P(YES) is the rung's leave-one-out monotone ladder fit (the OTHER rungs' mids, interpolated at this strike)
where both neighbours are quoted, else the rung's own YES mid. No new fair model: the stated edge is then about minus
the fee, and the claim lives in the held-to-settlement outcome alone.
"""
import math

from engine.sdk import Strategy


# EVOLVE-BLOCK-START
def pav_down(ys):
    """Pool-adjacent-violators: the non-increasing sequence closest to ys (rungs in order of rising strike)."""
    blocks = []                                       # [mean, weight, count]
    for y in ys:
        blocks.append([y, 1.0, 1])
        while len(blocks) > 1 and blocks[-2][0] < blocks[-1][0]:
            b = blocks.pop()
            a = blocks[-1]
            tw = a[1] + b[1]
            a[0] = (a[0] * a[1] + b[0] * b[1]) / tw
            a[1] = tw
            a[2] += b[2]
    out = []
    for mean, _, n in blocks:
        out.extend([mean] * n)
    return out


def loo_yes(ks, ps, i):
    """P(close > K_i) from a monotone fit to the other rungs' mids; None unless both neighbours are quoted."""
    idx = [j for j in range(len(ks)) if j != i]
    if len(idx) < 2 or not (ks[idx[0]] < ks[i] < ks[idx[-1]]):
        return None
    fit = pav_down([ps[j] for j in idx])
    lo = max(t for t, j in enumerate(idx) if ks[j] < ks[i])
    hi = min(t for t, j in enumerate(idx) if ks[j] > ks[i])
    k0, k1 = ks[idx[lo]], ks[idx[hi]]
    f = fit[lo] + (fit[hi] - fit[lo]) * (ks[i] - k0) / (k1 - k0)
    return min(0.99, max(0.005, f))


class CopperWing12hNo(Strategy):
    NAME = "Copper 12h upper-wing NO"
    POD = "P7"
    CADENCE = "slow"
    THESIS = ("Eleven hours before the KXCOPPERD close (the newest hourly quote of the 11-13 h window) the upper-wing "
              "'greater than K' rungs priced 2-10c have not paid: on Kalshi's candle quotes 0 of 368 rungs on 61 "
              "close days finished YES, +2.99c "
              "a contract net of the taker fee at the NO ask, no losing day, but not at 1 h (-0.32c) and the mirror "
              "wing (YES 90-98c) is -2.34c with 4 losing days of 54. The other side would be takers who buy a "
              "cheap far-from-the-money lottery ticket half a day out. I buy NO at the ask on the lowest-strike "
              "rung in the band once per event (the nested rung that carries the risk) and hold to settlement, at "
              "most half the displayed size. Fair is the rung's leave-one-out monotone ladder fit, else its own "
              "mid. UNPROVEN: no loss yet, a t on zero variance; one paying rung (about -96c) takes +2.99c to about "
              "+1.4c, and 0 of 61 days cannot exclude a 3-5% loss rate, which breaks even at about 3%. Wrong if "
              "the first event in which a band rung finishes YES on any board close day, or the median displayed "
              "size at the NO ask is under 5 contracts in half of the bets, or 40 forward close days pass with no "
              "loss and t under 3.12.")
    PARAMS = {"h_lo": 11.0, "h_hi": 11.5, "mid_lo": 0.02, "mid_hi": 0.10, "max_spread": 0.05,
              "max_quote_spread": 0.30, "min_rungs": 3, "max_contracts": 50, "loss_budget_usd": 100.0,
              "fill_frac": 0.5}
    BANDS = {"h_lo": [10.75, 11.25], "h_hi": [11.25, 11.75], "mid_lo": [0.02, 0.04], "mid_hi": [0.08, 0.10],
             "max_spread": [0.01, 0.05], "max_contracts": [0, 50], "loss_budget_usd": [0.0, 100.0]}

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        if lim and lim.get("blocked"):
            return
        mult = (lim.get("size_mult") or 1.0) if lim else 1.0
        done = ctx.memory.setdefault("done", {})        # event -> entry time: one rung per event, never an add
        by_event = {}
        for m in ctx.markets:
            if m.series == "KXCOPPERD" and m.close and m.close > ctx.now and m.strike \
                    and m.strike.get("type") == "greater" and m.strike.get("floor") is not None:
                by_event.setdefault(m.event, []).append(m)
        for ev, rungs in by_event.items():
            h = (rungs[0].close - ctx.now) / 3600.0
            if ev in done or not (p.h_lo <= h <= p.h_hi):
                continue
            if any(ctx.pos(m.token("N")) > 0 or ctx.pos(m.token("Y")) > 0 for m in rungs):
                done[ev] = ctx.now
                continue
            two = sorted(((float(m.strike["floor"]), m, 0.5 * (m.yb + m.ya)) for m in rungs
                          if m.yb and m.ya and m.ya > m.yb and m.ya - m.yb <= p.max_quote_spread + 1e-9),
                         key=lambda x: x[0])
            if len(two) < p.min_rungs:
                continue
            ks, ps = [x[0] for x in two], [x[2] for x in two]
            band = [(i, x) for i, x in enumerate(two)
                    if p.mid_lo - 1e-9 <= x[2] < p.mid_hi - 1e-9 and x[1].ya - x[1].yb <= p.max_spread + 1e-9]
            if not band:
                continue
            i, (k, m, mid) = min(band, key=lambda b: b[1][0])      # the lowest strike in the band carries the risk
            ask = round(1.0 - m.yb, 4)                           # the NO ask
            size = m.nas or m.ybs or 0.0                         # displayed size at the NO ask
            f = loo_yes(ks, ps, i)
            if f is None:                                        # an end rung: no extrapolation, the quote itself
                f = mid
            cost = ctx.cost_per(m.id, ask)                       # NO price plus the taker fee: the loss if YES
            budget = p.loss_budget_usd * mult
            if lim and lim.get("market_loss"):
                budget = min(budget, 0.9 * lim.market_loss)
            qty = int(min(math.floor(budget / cost), p.max_contracts * mult, math.floor(size * p.fill_frac)))
            if qty < 1:
                ctx.log("copper wing skip %s mid %.3f NO ask %.2f displayed %.0f h %.2f" % (m.id[-10:], mid, ask, size, h))
                continue                                         # not marked done: a later tick may show size
            net = (1.0 - f) - cost                               # stated edge after the fee: about zero by design
            ctx.buy(m.token("N"), qty, f, limit=ask, tag="cu wing12 h%.2f net %.3f" % (h, net))
            ctx.cancel_all(m.id)
            done[ev] = ctx.now
            ctx.log("copper wing NO %s x%d @ %.2f pYES %.3f h %.2f" % (m.id[-10:], qty, ask, f, h))
    # EVOLVE-BLOCK-END
