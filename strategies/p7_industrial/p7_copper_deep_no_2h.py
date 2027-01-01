"""Copper daily ladder, the last two hours: buy NO on the one deep-longshot rung with the most size shown at its NO ask.

Cell (hold-out look HO-FUND-003, CONFIRMED on the pooled nine dailies; the CIO allocated this series to P7): NO on a
daily-ladder rung whose YES mid is under 10c, at the last hourly quote 0-2 h before the close, spread at most 5c,
held to settlement. On copper the hold-out read +2.30c an event with no loser in 41; in sample the same cell is
-0.32c a contract, t -0.17, 2 losing of 55 close days (worst -98c), and on recorded books it showed a NO ask size of
a median 12 contracts (10th percentile 0) on 6 events, with one loss of -99.1c. A winning NO at 90c or more earns
1 to 3c and a losing one costs 95 to 99c, so this file is sized by its WORST event: a dollar loss budget per event
buys the quantity, and half of the displayed size caps it.

Every order carries fair = the rung's own YES mid (the SDK's P(YES) for a NO buy too), so the stated edge is about
minus the fee, by design: the claim lives in the held-to-settlement outcome alone, not in a model.
One rung per daily event (the largest displayed NO ask size inside the band), a taker at the ask, held to
settlement, never added to. Entry window 0.5 to 2 h before the close.
"""
import math

from engine.sdk import Strategy


# EVOLVE-BLOCK-START
class CopperDeepNo2h(Strategy):
    NAME = "Copper deep-longshot NO, last two hours"
    POD = "P7"
    CADENCE = "slow"
    THESIS = ("Two hours or less before a KXCOPPERD close the rungs the perp has left far out of the money (YES "
              "mid under 10c) mostly expire worthless, and the pooled nine-ladder hold-out confirmed a small "
              "premium for selling them (NO, held to settlement). On copper alone the hold-out read +2.30c an "
              "event with 0 losers in 41, but in sample the cell is -0.32c a contract (t -0.17, 2 losing of 55 "
              "close days, worst -98c) and on recorded books the NO ask shows a median of 12 contracts. The "
              "other side is takers who buy a cheap rung as a lottery ticket. I buy NO at the ask on the one "
              "rung with the most displayed NO size, once per event, and hold to settlement. Fair is the rung's "
              "own YES mid, so the stated edge is about minus the fee; a 2c win against a -97c loss needs a YES "
              "hit rate under about 2%. Sized by the worst event: a loss budget per event, quantity capped at "
              "half the displayed size. Wrong if ANY event loses (a single -97c day is 40 wins of 2c), or if "
              "the median displayed NO size at the ask is under 10 contracts in half of the bets.")
    PARAMS = {"h_lo": 0.5, "h_hi": 2.0, "mid_lo": 0.0, "mid_hi": 0.10, "max_spread": 0.05, "max_ask": 0.99,
              "max_contracts": 100, "loss_budget_usd": 30.0, "fill_frac": 0.5}
    BANDS = {"h_lo": [0.4, 0.8], "h_hi": [1.5, 2.0], "mid_hi": [0.05, 0.10], "max_spread": [0.01, 0.05],
             "max_contracts": [0, 100], "loss_budget_usd": [0.0, 30.0], "fill_frac": [0.25, 0.5]}

    def band_rungs(self, rungs):
        """Rungs of one event whose YES mid is in the deep band and whose NO side is quoted tightly enough."""
        p = self.p
        out = []
        for m in rungs:
            if not (m.yb and m.ya and 0.0 < m.yb < m.ya < 1.0):
                continue
            if m.ya - m.yb > p.max_spread + 1e-9:
                continue
            mid = 0.5 * (m.yb + m.ya)
            if not (p.mid_lo <= mid < p.mid_hi):
                continue
            no_ask = round(1.0 - m.yb, 4)               # the NO ask is the mirror of the YES bid
            if no_ask > p.max_ask + 1e-9:
                continue
            out.append((m.nas or 0.0, -mid, no_ask, mid, m))
        out.sort(key=lambda c: (c[0], c[1]), reverse=True)   # most displayed NO size first, then the lower mid
        return out

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        if lim and lim.get("blocked"):
            return
        mult = (lim.get("size_mult") or 1.0) if lim else 1.0
        done = ctx.memory.setdefault("done", {})        # event -> time of its one entry: never an add
        events = {}
        for m in ctx.markets:
            if m.series == "KXCOPPERD" and m.close and m.close > ctx.now:
                events.setdefault(m.event, []).append(m)
        near = []
        for ev, rungs in events.items():
            h = (rungs[0].close - ctx.now) / 3600.0
            if ev in done or h > p.h_hi + 0.6 or h < p.h_lo - 0.5:
                continue
            cands = self.band_rungs(rungs)
            near.extend(c[4].id for c in cands[:4])     # watched a tick early so the book is fresh in the window
            if not (p.h_lo <= h <= p.h_hi) or not cands:
                continue
            if any(ctx.pos(m.token("N")) > 0 for m in rungs):
                done[ev] = ctx.now
                continue
            shown, _, no_ask, mid, m = cands[0]
            cost = ctx.cost_per(m.id, no_ask)           # what a lost contract costs: price plus fee
            budget = p.loss_budget_usd * mult
            if lim and lim.get("market_loss"):
                budget = min(budget, 0.9 * lim.market_loss)
            if lim and lim.get("subject_loss") is not None:
                budget = min(budget, lim.subject_loss)
            budget = min(budget, max(0.0, ctx.cash))
            qty = int(min(math.floor(budget / cost), p.max_contracts * mult, math.floor(shown * p.fill_frac)))
            if qty < 1:
                ctx.log("deep NO %s skipped: shown %.0f budget %.0f" % (m.id[-10:], shown, budget))
                continue
            net = (1.0 - mid) - cost                    # stated edge after the fee: about minus the fee, by design
            ctx.buy(m.token("N"), qty, mid, limit=no_ask, tag="cu deepNO h%.2f net %.3f" % (h, net))
            ctx.cancel_all(m.id)
            done[ev] = ctx.now
            ctx.log("deep NO %s x%d @ %.2f yes mid %.3f shown %.0f h %.2f" % (m.id[-10:], qty, no_ask, mid, shown, h))
        if near:
            ctx.watch(*near[:20])
    # EVOLVE-BLOCK-END
