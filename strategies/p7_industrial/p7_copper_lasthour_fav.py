"""Copper daily ladder, the last hour before the 5 PM ET print: buy YES on the 90-100c 'above' rungs the perp has cleared.

One hour before the KXCOPPERD close a rung priced 90c or more is a rung the perp already sits well above. In
Kalshi's candle quotes (research/notes/p7-coplh-summary-2026-12-29.md, cell b2) those rungs paid +1.76c a contract net
of the taker fee on 55 close days with NO losing day, positive at 0.5-1.5 h only (2 h +0.52c, 3 h -0.71c, 6 h +0.64c);
the mirror (NO 0-10c) was -0.26c with two losing days and an earlier pooled history read gave -0.5c on 316 events.
That is UNPROVEN, not a lead: the t is the absence of variance, and one loss (about -97c) takes the mean to -0.04c.
This file exists to put that cell on the forward board (recorded books after registration) and for nothing else.

Fair is the rung's leave-one-out ladder read (a monotone fit to the OTHER rungs' mids, interpolated at this strike)
where the rung has quoted neighbours on both sides, else the rung's own mid. The last hour of a live copper ladder
quotes only 2 to 4 rungs two-sided and the favourites are its end rungs, so most orders carry fair = mid: the stated
edge is then minus the fee, by design, and the claim lives in the held-to-settlement outcome alone.
Once per daily event, one rung (the tightest spread), held to settlement, never added to.
"""
import math

from engine.sdk import Strategy


# EVOLVE-BLOCK-START
def pav_down(ys):
    """Pool-adjacent-violators: the non-increasing sequence closest to ys (rungs in order of rising strike)."""
    blocks = []                                       # [mean, weight]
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


def loo_fair(ks, ps, i):
    """P(close > K_i) from a monotone fit to the other rungs; None at the ends of the ladder (no extrapolation)."""
    idx = [j for j in range(len(ks)) if j != i]
    if len(idx) < 4 or not (ks[idx[0]] < ks[i] < ks[idx[-1]]):
        return None
    fit = pav_down([ps[j] for j in idx])
    lo = max(t for t, j in enumerate(idx) if ks[j] < ks[i])
    hi = min(t for t, j in enumerate(idx) if ks[j] > ks[i])
    k0, k1 = ks[idx[lo]], ks[idx[hi]]
    f = fit[lo] + (fit[hi] - fit[lo]) * (ks[i] - k0) / (k1 - k0)
    return min(0.995, max(0.01, f))


class CopperLastHourFav(Strategy):
    NAME = "Copper last-hour cleared favourite"
    POD = "P7"
    CADENCE = "slow"
    THESIS = ("In the last hour before the 5 PM ET print the KXCOPPERD ladder's rungs the perp has already cleared "
              "(YES mid 90-100c) still pay a small premium over their cost: on Kalshi's candle quotes +1.76c a "
              "contract net of fees on 55 close days with no losing day, at 0.5-1.5 h and not at 2, 3 or 6 h. The "
              "other side is takers who sell a nearly certain rung to lock in cents. I buy YES at the ask on the "
              "tightest such rung once per event and hold to settlement. Fair is the rung's leave-one-out monotone "
              "ladder fit. UNPROVEN: no loss yet, so the claim is untested; break-even is a loss rate near 1.8% "
              "and 0 of 55 cannot exclude 5%. Wrong if the first live or forward close day loses a favourite "
              "(then this is a -97c book against +1.8c wins), or if the median displayed size at the ask is "
              "under 10 contracts in half of the bets.")
    PARAMS = {"h_lo": 0.5, "h_hi": 1.5, "mid_lo": 0.90, "mid_hi": 0.995, "max_spread": 0.03, "max_ask": 0.99,
              "max_contracts": 200, "loss_budget_usd": 150.0, "min_rungs": 2, "max_quote_spread": 0.30,
              "fill_frac": 0.5}
    BANDS = {"h_lo": [0.4, 0.8], "h_hi": [1.0, 1.6], "mid_lo": [0.90, 0.95], "max_spread": [0.01, 0.04],
             "max_ask": [0.96, 0.99], "max_contracts": [0, 200], "loss_budget_usd": [0.0, 150.0]}

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        if lim and lim.get("blocked"):
            return
        mult = (lim.get("size_mult") or 1.0) if lim else 1.0
        done = ctx.memory.setdefault("done", {})        # event -> entry time: one entry per event, never an add
        by_event = {}
        for m in ctx.markets:
            if m.series == "KXCOPPERD" and m.close and m.close > ctx.now and m.strike \
                    and m.strike.get("type") == "greater" and m.strike.get("floor") is not None:
                by_event.setdefault(m.event, []).append(m)
        for ev, rungs in by_event.items():
            h = (rungs[0].close - ctx.now) / 3600.0
            if ev in done or not (p.h_lo <= h <= p.h_hi):
                continue
            if any(ctx.pos(m.token("Y")) > 0 for m in rungs):
                done[ev] = ctx.now
                continue
            two = sorted(((float(m.strike["floor"]), m, 0.5 * (m.yb + m.ya)) for m in rungs
                          if m.yb and m.ya and m.ya > m.yb and m.ya - m.yb <= p.max_quote_spread + 1e-9),
                         key=lambda x: x[0])
            if len(two) < p.min_rungs:
                continue
            ks, ps = [x[0] for x in two], [x[2] for x in two]
            cands = []
            for i, (k, m, mid) in enumerate(two):
                if not (p.mid_lo <= mid <= p.mid_hi):
                    continue
                if m.ya - m.yb > p.max_spread + 1e-9 or m.ya > p.max_ask + 1e-9 or not m.yas:
                    continue
                f = loo_fair(ks, ps, i)
                if f is None:                           # an end rung (the favourites usually are): no extrapolation, the quote itself
                    f = min(0.995, mid)
                cands.append((m.ya - m.yb, m.ya, m, f))
            if not cands:
                continue
            cands.sort(key=lambda c: (c[0], c[1]))
            spread, ask, m, f = cands[0]
            budget = p.loss_budget_usd * mult
            if lim and lim.get("market_loss"):
                budget = min(budget, 0.9 * lim.market_loss)
            qty = int(min(math.floor(budget / ask), p.max_contracts * mult, math.floor(m.yas * p.fill_frac)))
            if qty < 1:
                continue
            net = f - ctx.cost_per(m.id, ask)             # stated edge after the fee: about zero by design
            ctx.buy(m.token("Y"), qty, f, limit=ask, tag="cu fav h%.2f net %.3f" % (h, net))
            ctx.cancel_all(m.id)
            done[ev] = ctx.now
            ctx.log("copper fav %s x%d @ %.2f fair %.3f h %.2f" % (m.id[-10:], qty, ask, f, h))
    # EVOLVE-BLOCK-END
