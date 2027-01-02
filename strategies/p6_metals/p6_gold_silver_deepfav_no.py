"""Gold and silver daily ladders, the last two hours: sell the cheap 'above' rung, sized by the worst event.

Written from the cell HO-FUND-003 (research/holdout/results/HO-FUND-003.md, CONFIRMED out of sample on nine dailies
pooled: +2.03c a close day, t 7.72, 146 hold-out close days) and from this desk's size card
(research/size/ for KXGOLDD+KXSILVERD), not from another desk's file. The pool is the claim, this slice is not:
gold+silver alone read 0 lost of 121 events in sample and 2 lost of 129 out of sample (1.6%), which at a 97.6c stake
and a 2.4c win is a break-even of 2.4% lost. The card's plan rate (the pool's 2.8% bound) makes the cell LOSE 0.38c a
contract, so this is a PROBE: a tail bet whose stake is set by the worst event, run to put recorded books under a
confirmed cell, not to make money on its own.

The fair is NOT a shrink of the quote. It is the pool's realised YES rate (YES_RATE, 1.5%: 16 lost of 1,074 events
in and out of sample), the same number for every rung; a rung is bought only when the market's NO ask plus the
taker fee sits below 1 - YES_RATE by EDGE_MIN, i.e. when the quote still carries a longshot premium over what these
rungs really hit. The fee rounds up to a cent, so rungs with a YES bid under about 3c fail that test and are never
bought. One rung an event (nested rungs of one close are one bet), the lowest-priced rung that passes (the one that
loses least often), taker at the ask, held to the print, never averaged down.
"""
import math

from engine.sdk import Strategy


class GoldSilverDeepFavNo(Strategy):
    NAME = "Gold/silver deep-favourite NO (tail bet)"
    POD = "P6"
    CADENCE = "slow"
    THESIS = ("In the last two hours before the 5 PM ET print the gold and silver daily ladders still quote the far "
              "'above' rungs at 2-10c for YES, and the pool of nine daily ladders shows those rungs hit 1.5% of the "
              "time (16 lost of 1,074 events, HO-FUND-003 CONFIRMED out of sample, t 7.72 on 146 close days), so a NO "
              "bought at 90c+ and held to the print collects a small premium from retail longshot buyers. It is a "
              "TAIL BET: about +1c a contract net of the fee, a lost event costs about 97c, so one loss erases about 40 "
              "wins and the cap per event is set by the worst event, not the mean. Gold and silver alone are not "
              "proven (0 of 121 lost in sample, 2 of 129 out of sample, break-even 2.4%). "
              "Wrong if 2 of the first 10 settled events lose (a true loss rate of 2.4% is break-even), OR after 30 "
              "settled events the realised net per contract after fees is not above 0, OR after 10 settled events "
              "the fills average under 5 contracts (the quote is not there in size); one loss alone is the price of "
              "the bet, not the kill.")
    PARAMS = {"h_lo": 0.25, "h_hi": 1.95, "max_spread": 0.05, "mid_lo": 0.02, "mid_hi": 0.10,
              "yes_rate": 0.015, "edge_min": 0.004, "px_cap": 0.985, "min_shown": 40.0, "fill_frac": 0.3,
              "market_cap_usd": 15.0, "event_cap_usd": 15.0}
    BANDS = {"h_lo": [0.2, 0.6], "h_hi": [1.5, 2.0], "max_spread": [0.02, 0.05], "mid_hi": [0.07, 0.10],
             "yes_rate": [0.012, 0.028], "edge_min": [0.003, 0.012], "min_shown": [20.0, 200.0],
             "fill_frac": [0.2, 0.4], "market_cap_usd": [0.0, 20.0], "event_cap_usd": [0.0, 20.0]}

    # EVOLVE-BLOCK-START
    SERIES = ("KXGOLDD", "KXSILVERD")

    def held_events(self, ctx):
        """Events in which this bot already holds NO contracts: one bet an event, never add."""
        out = set()
        for tok, pos in ctx.positions.items():
            if tok.endswith(":N") and pos.q > 0:
                hm = ctx.get(tok)
                if hm is not None and hm.event:
                    out.add(hm.event)
                else:
                    core = tok.split(":", 2)[1] if tok.count(":") >= 2 else tok
                    out.add("K:" + core.rsplit("-", 1)[0])
        return out

    def candidate(self, ctx, m):
        """(edge, market, no_ask, fee) when the rung is a cheap 'above' rung that still carries a premium."""
        p = self.p
        yb, ya = m.yb, m.ya
        if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
            return None
        if (m.strike or {}).get("type") != "greater":
            return None
        if round(ya - yb, 4) > p.max_spread + 1e-9:
            return None
        mid = 0.5 * (yb + ya)
        if not (p.mid_lo <= mid <= p.mid_hi):
            return None
        no_ask = round(1.0 - yb, 4)
        if no_ask > p.px_cap or (m.ybs or 0.0) < p.min_shown:
            return None
        fee = ctx.cost_per(m.id, no_ask) - no_ask
        edge = (1.0 - p.yes_rate) - no_ask - fee          # fair NO is 1 - the pool's realised YES rate
        if edge < p.edge_min:
            return None
        return edge, m, no_ask, fee

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        blocked = lim.get("blocked")
        ladders = {}
        for m in ctx.markets:
            if m.series in self.SERIES and m.close and m.close > ctx.now:
                ladders.setdefault(m.event, []).append(m)
        held = self.held_events(ctx)
        n_win = n_cand = n_buy = 0
        for ev, rungs in ladders.items():
            hours = (min(m.close for m in rungs) - ctx.now) / 3600.0
            if hours < p.h_lo or hours > p.h_hi:
                continue
            n_win += 1
            if ev in held:
                continue
            cands = [c for c in (self.candidate(ctx, m) for m in rungs) if c is not None]
            n_cand += len(cands)
            if not cands or blocked:
                continue
            cands.sort(key=lambda c: c[1].yb)                    # the cheapest rung that passes: it loses least often
            edge, m, no_ask, fee = cands[0]
            unit = no_ask + fee                                  # the whole stake is the worst case
            budget = min(p.event_cap_usd, p.market_cap_usd, max(0.0, ctx.cash))   # the gate applies the Amber size_mult itself
            if lim.get("subject_loss") is not None:
                budget = min(budget, lim.subject_loss)
            if lim.get("market_loss"):
                budget = min(budget, lim.market_loss)
            qty = int(math.floor(budget / unit))
            shown = m.ybs or 0.0                                 # displayed size at the NO ask (P8's resting lots are in it)
            qty = min(qty, int(math.floor(shown * p.fill_frac)))
            if qty >= 1:                                         # the broker rounds the fee up to a cent on the WHOLE order
                real_fee = math.ceil(0.07 * qty * no_ask * (1.0 - no_ask) * 100.0 - 1e-9) / 100.0 / qty
                edge = (1.0 - p.yes_rate) - no_ask - real_fee
                if edge < p.edge_min:
                    ctx.log(f"skip {m.id[-12:]} edge {edge:.3f} after the fee on {qty} lots")
                    continue
            if qty < 1:
                ctx.log(f"skip {m.id[-12:]} edge {edge:.3f} qty 0 (shown {shown:.0f})")
                continue
            ctx.buy(m.token("N"), qty, p.yes_rate, limit=no_ask, tag=f"deepfav {edge:.3f}")
            n_buy += 1
            ctx.log(f"NO {m.id[-12:]} x{qty} @ {no_ask:.2f} fee {fee:.3f} edge {edge:.3f} h {hours:.2f} shown {shown:.0f}")
        ctx.log(f"events {len(ladders)} in-window {n_win} candidates {n_cand} orders {n_buy}"
                + (f" blocked: {blocked}" if blocked else ""))
    # EVOLVE-BLOCK-END
