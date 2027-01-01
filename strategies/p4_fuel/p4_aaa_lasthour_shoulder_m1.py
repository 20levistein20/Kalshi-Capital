"""AAA retail gasoline and diesel dailies, the last hourly quote before the close: sell the longshot 'above' rung.

A daily AAA ladder lists only 16-18 h before its close, so there is no multi-day lead to model and this bot does
not model one. It takes no view of the national average. Once per event, inside the last ~1.25 h, it looks for the
rung whose YES mid sits in a thin band (10-25c) on a tight two-sided quote, and buys the NO side at the ask, as a
taker, to hold to the AAA print. Its P(YES) is a fixed fraction of that rung's own mid, so the number it logs as
'fair' is a statement of the claim (the shoulder hits less often than it is priced), never an independent forecast
of the level. Same mechanism as the desk-3 natural gas file, on a different subject and a different settlement
source; written separately.

Risk: one bet per event (a ladder's nested rungs share one dollar cap, and an event already held is skipped),
no exits, no adding, no look at settled results. Worst case per event is the cap, in dollars, because a NO buy can
only lose what it cost."""
import math

from engine.sdk import Strategy


class AaaLastHourShoulder(Strategy):
    NAME = "AAA last-hour shoulder NO"
    POD = "P4"
    CADENCE = "fast"   # m1, the one change: tick every 2 min (the parent ticks every 30 min and sees 1 to 2 in-window ticks an event)
    THESIS = ("At the last hourly quote before a daily AAA gasoline or diesel close the ladder still prices its "
              "10-25c 'above' rungs like lottery tickets, and retail takers who want a cheap shot at a "
              "move in the national average pay up for them; on Kalshi's hourly candles those rungs hit about 1 time in "
              "20 against a 16c mid, and the mirror side (YES on 75-90c rungs) does not pay, so this is a "
              "one-sided longshot premium, not a width error. The bot sells it: one capped NO bet per event, taker at the "
              "ask, held to the AAA print, no view of the level. Daily AAA markets list only 16-18 h before the close, "
              "so there is nothing to do on most hours of a day and the 5-day idle rule is handled by NOT "
              "forcing trades: a day with no rung in the band makes no order, a filled event stays open until "
              "the next day's AAA print, and retirement for idleness is accepted rather than loosening the band "
              "to dodge it. Wrong if after 20 settled events the realised net per contract after fees is not "
              "above 0, OR 3 of any 10 consecutive settled events lose, OR after 10 settled events the fills "
              "average under 5 contracts a rung (the quote is not there in size).")
    PARAMS = {"h_lo": 0.5, "h_hi": 1.25, "max_spread": 0.05, "mid_lo": 0.10, "mid_hi": 0.25,
              "shrink": 0.5, "edge_min": 0.03, "event_cap_usd": 100.0, "max_rungs": 1,
              "px_cap": 0.92, "fill_frac": 0.4}
    BANDS = {"h_lo": [0.3, 0.8], "h_hi": [1.0, 1.5], "max_spread": [0.02, 0.06], "mid_lo": [0.08, 0.15],
             "mid_hi": [0.18, 0.30], "shrink": [0.35, 0.80], "edge_min": [0.02, 0.08],
             "event_cap_usd": [0.0, 200.0], "max_rungs": [1, 2], "fill_frac": [0.2, 0.5]}

    # EVOLVE-BLOCK-START
    SERIES = ("KXAAAGASD", "KXDIESELD")

    def event_of(self, ctx, token):
        """The event a held token belongs to (market lookup first, then the id with its strike suffix cut)."""
        mid = token.split(":", 2)[1] if token.count(":") >= 2 else token
        mk = ctx.get("K:" + mid) or ctx.get(mid)
        if mk is not None and mk.event:
            return mk.event
        return "K:" + mid.rsplit("-", 1)[0]

    def rung_row(self, ctx, m):
        """(edge, market, no_ask, p_yes, fee) for a rung that passes the band and spread tests, else None."""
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
        p_yes = p.shrink * mid
        fee = ctx.cost_per(m.id, no_ask) - no_ask
        edge = (1.0 - p_yes) - no_ask - fee
        return edge, m, no_ask, p_yes, fee

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        blocked = lim.get("blocked")

        ladders = {}
        for m in ctx.markets:
            if m.series in self.SERIES and m.close and m.close > ctx.now:
                ladders.setdefault(m.event, []).append(m)

        held = set()
        for tok, pos in ctx.positions.items():
            if tok.endswith(":N") and pos.q > 0:
                held.add(self.event_of(ctx, tok))

        seen = inband = passed = sent = 0
        for ev, rungs in ladders.items():
            hours = (rungs[0].close - ctx.now) / 3600.0
            if hours < p.h_lo or hours > p.h_hi:
                continue
            seen += 1
            if ev in held:
                continue
            rows = [r for r in (self.rung_row(ctx, m) for m in rungs) if r is not None]
            inband += len(rows)
            rows = [r for r in rows if r[0] >= p.edge_min and r[2] <= p.px_cap]
            rows.sort(key=lambda r: -r[0])
            rows = rows[:int(p.max_rungs)]
            passed += len(rows)
            if not rows or blocked:
                continue

            budget = p.event_cap_usd * (lim.get("size_mult") or 1.0)
            if lim.get("subject_loss") is not None:
                budget = min(budget, lim.subject_loss)
            budget = min(budget, max(0.0, ctx.cash))

            for i, (edge, m, no_ask, p_yes, fee) in enumerate(rows):
                share = budget / (len(rows) - i)
                if lim.get("market_loss"):
                    share = min(share, lim.market_loss)
                unit = no_ask + fee
                qty = int(math.floor(share / unit))
                shown = m.ybs or 0.0                       # contracts bid for YES = contracts offered as NO
                qty = min(qty, int(math.floor(shown * p.fill_frac)))
                if qty < 1:
                    ctx.log(f"skip {m.id[-10:]} edge {edge:.3f} qty 0 (shown {shown:.0f})")
                    continue
                ctx.buy(m.token("N"), qty, p_yes, limit=no_ask, tag=f"shoulder {edge:.3f}")
                budget -= qty * unit
                sent += 1
                ctx.log(f"NO {m.id[-10:]} x{qty} @ {no_ask:.2f} pYES {p_yes:.3f} edge {edge:.3f} h {hours:.2f}")
        ctx.log(f"events {len(ladders)} in-window {seen} in-band {inband} pass {passed} orders {sent}"
                + (f" blocked: {blocked}" if blocked else ""))
    # EVOLVE-BLOCK-END
