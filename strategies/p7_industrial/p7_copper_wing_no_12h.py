"""Copper daily ladder, about 12 hours before the 5 PM ET print: buy NO on the cheap 'above' wing rungs, once per event.

One cell of the lead table (research/leads/latest.md row 5; 798 cells counted), re-scored by `scripts/cell.py`
(research/notes/p7-copperd-wing-no-12h-cell-2027-01-01.md): KXCOPPERD rungs with a YES mid of 2-10c at 11.5-12.5 h
before the close, NO taken at the ask and held to settlement: +2.11c a contract net of the fee, t 3.93, 2 losing of
45 close days, worst day -17.8c, halves +1.41c / +2.77c, YES hit rate 1%. A LEAD, not evidence: the neighbouring
horizons disagree (1 h -0.32c, 2 h +0.61c, 3 h -0.91c, 6 h +1.69c), the mirror (YES 90-98c) is +0.53c at t 0.26, and
on the four recorded events the displayed size at the quote is a median of 1 contract. The file exists to put the
cell on the forward board (books recorded after registration) and for nothing else.

Design, written for this desk: one decision per daily event, the first tick inside the window that has a
qualifying rung; the event's budget is split evenly over the cheapest-to-lose rungs (highest NO bid first, because
the nested wings are one bet and the deeper wing is the one most likely to be worth its premium); no exits, no adds.
"""
import math

from engine.sdk import Strategy


class CopperWingNo12h(Strategy):
    NAME = "Copper 12h wing NO"
    POD = "P7"
    CADENCE = "slow"
    THESIS = ("Twelve hours before a KXCOPPERD close the 2-10c 'above' wing rungs still carry a lottery-ticket "
              "price (mean mid 4.5c) although they hit about 1 time in 100 on Kalshi's hourly candle closes (287 "
              "rungs, 45 close days, +2.11c a contract net of the taker fee, t 3.93, 2 losing days, worst "
              "-17.8c). The other side is takers who buy a cheap wing after an overnight move. I buy NO on up to "
              "3 such rungs once per event inside the window and hold to settlement. The cell is one-sided "
              "(mirror +0.53c, t 0.26) and not positive at 1 to 3 h: a lead on quotes with no size behind it. "
              "Wrong if, after 20 forward close days, the mean net per contract is not above 0, OR two of any 10 "
              "consecutive settled events lose (a -95c day against a +2c book), OR the median displayed size at "
              "the NO ask is under 5 contracts in half of the bets.")
    PARAMS = {"h_lo": 11.5, "h_hi": 12.5, "max_spread": 0.05, "mid_lo": 0.02, "mid_hi": 0.10,
              "shrink": 0.5, "edge_min": 0.01, "event_budget_usd": 60.0, "max_rungs": 3,
              "fill_frac": 0.5}
    BANDS = {"h_lo": [11.0, 11.75], "h_hi": [12.25, 13.0], "max_spread": [0.02, 0.05],
             "shrink": [0.30, 0.80], "edge_min": [0.005, 0.05], "event_budget_usd": [0.0, 100.0]}

    # EVOLVE-BLOCK-START
    def wing_rungs(self, ctx, rungs):
        """Rungs of one event whose YES mid is in the wing band and whose NO ask still pays after the fee."""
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
            no_ask = round(1.0 - m.yb, 4)
            p_yes = p.shrink * mid                      # the bot's P(YES), SDK convention for a NO buy too
            edge = (1.0 - p_yes) - ctx.cost_per(m.id, no_ask)
            if edge >= p.edge_min:
                out.append((m.yb, edge, no_ask, p_yes, m))
        out.sort(key=lambda c: -c[0])                   # highest YES bid first = the wing closest to the money
        return out[:int(p.max_rungs)]

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        if lim and lim.get("blocked"):
            return
        mult = (lim.get("size_mult") or 1.0) if lim else 1.0
        done = ctx.memory.setdefault("done", {})        # event -> time of its one entry
        events = {}
        for m in ctx.markets:
            if m.series == "KXCOPPERD" and m.close and m.close > ctx.now:
                events.setdefault(m.event, []).append(m)
        near = []
        for ev, rungs in events.items():
            h = (rungs[0].close - ctx.now) / 3600.0
            if ev in done or h > p.h_hi + 1.0 or h < p.h_lo - 0.5:
                continue
            cands = self.wing_rungs(ctx, rungs)
            near.extend(c[4].id for c in cands)         # watched one tick early so the book is fresh at the window
            if not (p.h_lo <= h <= p.h_hi) or not cands:
                continue
            if any(ctx.pos(c[4].token("N")) > 0 for c in cands):
                done[ev] = ctx.now
                continue
            budget = p.event_budget_usd * mult
            if lim and lim.get("subject_loss") is not None:
                budget = min(budget, lim.subject_loss)
            if lim and lim.get("market_loss"):
                budget = min(budget, lim.market_loss * len(cands))
            share = min(budget, max(0.0, ctx.cash)) / len(cands)
            placed = 0
            for _, edge, no_ask, p_yes, m in cands:
                shown = m.nas or 0.0                    # displayed size at the NO ask
                qty = min(int(math.floor(share / (no_ask + 0.01))), int(math.floor(shown * p.fill_frac)))
                if qty < 1:
                    ctx.log("wing %s skipped: depth %.0f" % (m.id[-10:], shown))
                    continue
                ctx.buy(m.token("N"), qty, p_yes, limit=no_ask, tag="cu wing h%.2f edge %.3f" % (h, edge))
                ctx.log("wing NO %s x%d @ %.2f pYES %.3f edge %.3f h %.2f" % (m.id[-10:], qty, no_ask, p_yes, edge, h))
                placed += 1
            if placed:
                done[ev] = ctx.now
        if near:
            ctx.watch(*near[:20])
    # EVOLVE-BLOCK-END
