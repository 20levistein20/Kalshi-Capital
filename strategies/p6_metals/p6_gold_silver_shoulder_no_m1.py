"""Gold and silver daily ladders, the last hour before the close: buy NO on the 10-25c 'above' rungs.

Written from the cell's definition (research/notes/last-hour-shoulder-2026-12-26.md, scripts/cell.py) and the SDK,
not from another desk's file. Cell: KXGOLDD and KXSILVERD rungs whose YES mid is 10-25c with a spread of at most
5c, in the last hourly quote before the 5 PM ET print. On Kalshi's hourly candle closes (about 28 events a series)
the cell has the right sign and is NOT told apart from luck (gold +6.6c t 1.19, silver +5.9c t 0.94, pool t 1.38),
so this is a small, capped test of a lead, not a proven edge.

It takes no view of the metal's level: the fair is a fixed shrink of the rung's own mid, so edge at fill is a
claim about the longshot premium and nothing else. Nested rungs on one close are one bet, so risk is capped per
event as well as per market. Taker only, held to settlement (no exits: settlement is free), no averaging down,
no look at settled results.
"""
import math

from engine.sdk import Strategy, strike_prob, prob_above, YEAR_S


class GoldSilverShoulderNo(Strategy):
    NAME = "Gold/silver last-hour shoulder NO"
    POD = "P6"
    CADENCE = "slow"
    THESIS = ("In the last hour before the 5 PM ET print the gold and silver daily ladders still price the "
              "remaining move like an ordinary hour, although that hour is among the quietest of the session, and "
              "takers pay up for the 10-25c 'above' rungs as lottery tickets: on Kalshi's hourly candles those "
              "rungs hit about 1 time in 10 events against a 16c mid. Buying NO inside the last hour and holding "
              "to settlement collects that premium, one capped bet per event, as a short-tail seller; the other "
              "side is retail flow buying round-strike longshots. Not yet told apart from luck (pool t 1.4 over 40 "
              "close days), so size is tiny. MUTANT m1: the fair is no longer 0.60 x the rung's own mid (circular: its "
              "edge at fill was a constant share of the quote) but the perp-implied lognormal P(YES) from the gold or "
              "silver perp's index and its own realised vol over the time left, and the bot buys only rungs that "
              "model also calls at most `ratio` of the quote, so edge at fill is measured against something the "
              "ladder did not set. Wrong if after 20 settled events the realised net per contract after "
              "fees is not above 0, OR 3 of any 10 consecutive settled events lose, OR after 10 settled events the "
              "fills average under 5 contracts a rung (the quote is not there in size).")
    PARAMS = {"h_lo": 0.4, "h_hi": 1.02, "max_spread": 0.05, "mid_lo": 0.10, "mid_hi": 0.25,
              "ratio": 0.75, "vol_bump": 0.10, "vol_floor_g": 0.10, "vol_floor_s": 0.20, "edge_min": 0.0, "px_cap": 0.93, "fill_frac": 0.5,
              "market_cap_usd": 6.0, "event_cap_usd": 10.0, "max_rungs": 2}
    BANDS = {"h_lo": [0.25, 0.6], "h_hi": [0.9, 1.1], "max_spread": [0.02, 0.05], "mid_hi": [0.20, 0.25],
             "ratio": [0.5, 0.9], "vol_bump": [0.0, 0.25], "market_cap_usd": [0.0, 8.0], "event_cap_usd": [0.0, 12.0]}

    # EVOLVE-BLOCK-START
    SERIES = ("KXGOLDD", "KXSILVERD")
    PERP = {"KXGOLDD": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP"}

    def model_p_yes(self, ctx, m, h):
        """Perp-implied P(YES) of a rung: the perp's index as spot, its realised vol (30-min bars, open and not
        stale) bumped by vol_bump, `h` hours left, driftless lognormal. None when any input is missing, so the
        bot then does not trade (no model, no bet)."""
        tkr = self.PERP.get(m.series)
        q = ctx.perp(tkr) if tkr else None
        if not q or not q.get("open"):
            return None
        cs = q.get("cs") or 0.0
        ref = q.get("ref")
        if not ref or not cs:
            return None
        age = ctx.perp_ref_age(tkr)
        if age is not None and age > 300:
            return None                                          # a frozen index is not a spot
        vol = ctx.perp_realized_vol(tkr, n=96)
        if not vol:
            return None
        floor = self.p.vol_floor_g if m.series == "KXGOLDD" else self.p.vol_floor_s
        vol = max(floor, vol) * (1.0 + self.p.vol_bump)
        spot = ref / cs
        return strike_prob(m, lambda k: prob_above(spot, k, h * 3600.0 / YEAR_S, vol))

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        why = lim.get("blocked")
        by_event = {}
        for m in ctx.markets:
            if m.series in self.SERIES and m.close and m.close > ctx.now:
                by_event.setdefault(m.event, []).append(m)

        held_cost = {}   # event -> cost already committed on NO rungs
        for tok, pos in ctx.positions.items():
            if tok.endswith(":N") and pos.q > 0:
                hm = ctx.get(tok)
                ev = hm.event if hm is not None else None
                if ev is not None:
                    held_cost[ev] = held_cost.get(ev, 0.0) + pos.q * (pos.avg or 0.0)

        size_mult = min(1.0, lim.get("size_mult") or 1.0)       # never above the declared caps
        n_win = n_elig = n_buy = 0
        for ev, rungs in by_event.items():
            h = (min(m.close for m in rungs) - ctx.now) / 3600.0
            if h < p.h_lo or h > p.h_hi:
                continue                                         # only the last hour before the close
            n_win += 1
            cands = []
            for m in rungs:
                yb, ya = m.yb, m.ya
                if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
                    continue
                if round(ya - yb, 4) > p.max_spread + 1e-9:
                    continue
                mid = 0.5 * (yb + ya)
                if not (p.mid_lo <= mid < p.mid_hi):
                    continue
                na = round(1.0 - yb, 4)                          # the NO ask
                if na > p.px_cap or ctx.pos(m.token("N")) > 0:
                    continue
                p_yes = self.model_p_yes(ctx, m, h)              # fair P(YES), SDK convention: the perp's, not the quote's
                if p_yes is None or p_yes > p.ratio * mid:
                    continue                                     # no model, or the model does not call it overpriced
                fee = ctx.cost_per(m.id, na) - na
                edge = (1.0 - p_yes) - na - fee
                if edge < p.edge_min:
                    continue
                cands.append((edge, m, na, p_yes, fee))
            n_elig += len(cands)
            cands.sort(key=lambda c: -c[0])
            cands = cands[:int(p.max_rungs)]
            if not cands or why:
                continue
            ev_left = p.event_cap_usd * size_mult - held_cost.get(ev, 0.0)
            if lim.get("subject_loss") is not None:
                ev_left = min(ev_left, lim.subject_loss - held_cost.get(ev, 0.0))
            if ev_left <= 0:
                continue
            for edge, m, na, p_yes, fee in cands:
                cost = na + fee                                   # worst-case loss per contract: all of it
                budget = min(p.market_cap_usd * size_mult, ev_left, max(0.0, ctx.cash))
                if lim.get("market_loss"):
                    budget = min(budget, lim.market_loss)
                qty = int(math.floor(budget / cost))
                depth = m.ybs or 0.0                              # displayed size at the NO ask
                qty = min(qty, int(math.floor(depth * p.fill_frac)))
                if qty < 1:
                    ctx.log(f"skip {m.id[-12:]} mid {0.5 * (m.yb + m.ya):.2f} qty 0 (depth {depth:.0f})")
                    continue
                ctx.buy(m.token("N"), qty, p_yes, limit=na, tag=f"shoulder {edge:.3f}")
                ev_left -= qty * cost
                n_buy += 1
                ctx.log(f"NO {m.id[-12:]} x{qty} @ {na:.2f} pYES {p_yes:.3f} edge {edge:.3f} h {h:.2f}")
        ctx.log(f"events {len(by_event)} in-window {n_win} eligible {n_elig} orders {n_buy}"
                + (f" blocked: {why}" if why else ""))
    # EVOLVE-BLOCK-END
