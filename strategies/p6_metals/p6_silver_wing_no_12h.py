"""Silver daily ladder, about 12 hours before the 5 PM ET print: buy NO on the cheap 'above' wing rungs, once per event.

One cell of the lead table (research/leads/latest.md row 2; 798 cells counted), re-scored by `scripts/cell.py`
(research/notes/p6-silverd-wing-no-12h-cell-2027-01-01.md): KXSILVERD rungs with a YES mid of 2-10c at 11.5-12.5 h
before the close, NO taken at the ask and held to settlement: +2.28c a contract net of the fee, t 3.53, 2 losing of
51 close days, worst day -22.8c, halves +1.83c / +2.70c, YES hit rate 1%. A LEAD, not evidence: the same cell on
copper scores +2.11c (t 3.93), so it is a property of cheap wings on the metals dailies and not of silver; the
neighbouring horizons disagree (1 h +3.08c, 2 h +1.52c, 3 h -0.95c, 6 h -0.21c), the mirror (YES 90-98c) is -0.26c,
and the recorded books hold 8 events with a displayed size median of 44 at the quote taken. The file exists to put
the cell on the forward board (books recorded after registration), never to be seated on its own numbers.

Design, written for this desk from the cell's definition and the SDK (not from another desk's file): one decision
per daily event, the first tick inside the window that has a qualifying rung, remembered in ctx.memory so it is
never repeated; nested wings are one bet, so the event carries ONE dollar budget split over at most three rungs
(the dearest NO bid first); no exits, no adds, no look at settled results. Its `fair` is the cell's own measured
hit-rate ratio (YES rungs in this band hit 1% against a 4.4% mid, ratio 0.23; 0.5 is used so the edge at fill is
a deliberately cautious claim), so edge at fill is a statement about the longshot premium and about nothing else.
"""
import math

from engine.sdk import Strategy


class SilverWingNo12h(Strategy):
    NAME = "Silver 12h wing NO"
    POD = "P6"
    CADENCE = "slow"
    THESIS = ("Twelve hours before a KXSILVERD close the 2-10c 'above' wing rungs still carry a lottery-ticket "
              "price (mean mid 4.4c) although they hit about 1 time in 100 on Kalshi's hourly candle closes (272 "
              "rungs, 51 close days, +2.28c a contract net of the taker fee, t 3.53, 2 losing days, worst "
              "-22.8c). The other side of the trade is takers who buy a cheap wing after an overnight move and "
              "round-strike buyers of a lottery ticket. I buy NO on up to 3 such rungs once per event inside the "
              "window and hold to settlement. The cell is one-sided (mirror -0.26c), shows the same size in "
              "copper (so it is a cheap-wing premium on the metals dailies, not a silver fact), is not positive "
              "at 3 and 6 h, and sits on quotes with no size behind it. Wrong if, after 20 forward close days, "
              "the mean net per contract is not above 0, OR two of any 10 consecutive settled events lose (a "
              "-95c day against a +2c book), OR the median displayed size at the NO ask is under 5 contracts "
              "in half of the bets.")
    PARAMS = {"h_lo": 11.5, "h_hi": 12.5, "max_spread": 0.05, "mid_lo": 0.02, "mid_hi": 0.10,
              "shrink": 0.5, "edge_min": 0.01, "event_budget_usd": 60.0, "max_rungs": 3,
              "fill_frac": 0.5}
    BANDS = {"h_lo": [11.0, 11.75], "h_hi": [12.25, 13.0], "max_spread": [0.02, 0.05],
             "shrink": [0.30, 0.80], "edge_min": [0.005, 0.05], "event_budget_usd": [0.0, 100.0]}

    # EVOLVE-BLOCK-START
    SERIES = "KXSILVERD"

    def wing_candidates(self, ctx, rungs):
        p = self.p
        out = []
        for m in rungs:
            yb, ya = m.yb, m.ya
            if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
                continue
            if round(ya - yb, 4) > p.max_spread + 1e-9:
                continue
            mid = 0.5 * (yb + ya)
            if not (p.mid_lo <= mid < p.mid_hi):
                continue
            if ctx.pos(m.token("N")) > 0:
                continue
            na = round(1.0 - yb, 4)                      # the NO ask is the complement of the YES bid
            fair_yes = p.shrink * mid                    # the cell's measured ratio, cautious (see the docstring)
            fee = ctx.cost_per(m.id, na) - na
            edge = (1.0 - fair_yes) - na - fee
            if edge < p.edge_min:
                continue
            out.append((na, edge, m, fair_yes, fee))
        out.sort(key=lambda c: (-c[0], -c[1]))            # dearest NO bid (deepest-in-the-money wing) first
        return out[:int(p.max_rungs)]

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        why = lim.get("blocked")
        done = ctx.memory.setdefault("done", {})          # event -> tick it was decided on
        by_event = {}
        for m in ctx.markets:
            if m.series == self.SERIES and m.close and m.close > ctx.now:
                by_event.setdefault(m.event, []).append(m)

        n_win = n_buy = 0
        for ev, rungs in by_event.items():
            h = (min(m.close for m in rungs) - ctx.now) / 3600.0
            if h < p.h_lo or h > p.h_hi or ev in done:
                continue
            n_win += 1
            cands = self.wing_candidates(ctx, rungs)
            if not cands or why:
                continue
            size_mult = min(1.0, lim.get("size_mult") or 1.0)
            budget = p.event_budget_usd * size_mult
            if lim.get("subject_loss") is not None:
                budget = min(budget, lim.subject_loss)
            budget = min(budget, max(0.0, ctx.cash))
            each = budget / len(cands)                    # nested wings: one bet, one budget
            placed = False
            for na, edge, m, fair_yes, fee in cands:
                cost = na + fee                           # worst case per contract: all of it
                cap = each
                if lim.get("market_loss"):
                    cap = min(cap, lim.market_loss)
                qty = int(math.floor(cap / cost))
                depth = m.ybs or 0.0                      # displayed size at the NO ask (the YES bid's size)
                qty = min(qty, int(math.floor(depth * p.fill_frac)))
                if qty < 1:
                    ctx.log(f"skip {m.id[-12:]} mid {0.5 * (m.yb + m.ya):.3f} qty 0 (depth {depth:.0f})")
                    continue
                ctx.buy(m.token("N"), qty, fair_yes, limit=na, tag=f"wing {edge:.3f}")
                placed = True
                n_buy += 1
                ctx.log(f"NO {m.id[-12:]} x{qty} @ {na:.3f} pYES {fair_yes:.3f} edge {edge:.3f} h {h:.2f}")
            if placed:
                done[ev] = ctx.tick                       # decided: never again on this event
        ctx.log(f"events {len(by_event)} in-window {n_win} orders {n_buy}" + (f" blocked: {why}" if why else ""))
    # EVOLVE-BLOCK-END
