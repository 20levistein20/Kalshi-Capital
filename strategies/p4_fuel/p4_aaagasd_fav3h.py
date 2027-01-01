"""AAA national-average gasoline DAILY ladder, about three hours before the close: buy the favourite rung YES.

The daily AAA gasoline ladder lists some 16-18 h before its close (about 04:59Z) and settles on AAA's published print.
About three hours out, one or more rungs sit far enough inside the money that their YES mid is 90-98c. This bot takes
no view of the national average and builds no forecast of the level. Once per event, on the last slow tick that
falls inside a 2.5-3.5 h window before the close, it picks the rung in that mid band with the tightest two-sided
quote (then the lowest ask), and buys YES at the ask as a taker, to hold to the AAA print. Its P(YES) is that rung's own
mid plus a small shrunk premium, so the number it logs as 'fair' is a fixed statement of the claim (the favourite
hits slightly more often than it is priced), never an independent forecast of the level.

Risk: one bet per event (nested rungs of a ladder share one dollar cap; an event already held is skipped), no exits,
no adding, no look at settled results. A favourite can lose its whole cost on one AAA print, so the cap is in dollars
per event and the size is cut to a fraction of the displayed ask size."""
import math

from engine.sdk import Strategy


class AaaGasDailyFavourite3h(Strategy):
    NAME = "AAA gas daily favourite YES 3h"
    POD = "P4"
    CADENCE = "slow"
    THESIS = ("On the AAA national-average gasoline DAILY ladder the rungs that are already far in the money about "
              "three hours before the close (YES mid 90-98c) are priced a few cents under how often they win: on Kalshi's "
              "hourly candle closes that cell paid +3.0c a contract net of the taker fee, t 3.65, 1 losing close day "
              "of 64 (worst day -46.7c), while the mirror (NO at 2-10c) is flat, so it reads as a one-sided favourite "
              "premium and not a width error. Mechanism (a claim, not proven): retail takers who short or dump a near-"
              "certain rung to lock in cents demand a premium of a few cents from whoever holds it, and the bot is the "
              "other side of that, one capped taker YES buy per event at the ask, held to the AAA print, with no view of "
              "the level. Honest limits: it is ONE horizon (the neighbours are weaker: 2 h t 1.09, 6 h t 0.61), ONE "
              "series (the diesel daily is a placebo at t 1.44), and a lead that is UNDER the scan's own Bonferroni bar "
              "(t 3.84 over 798 cells counted); the recorded books so far are 4 events. A premium this size is also what a "
              "short-tail book earns between its rare losses, so no losing day in a sample says little: the loss is "
              "about -95c on the rung in a day the print moves against it. Wrong if after 20 settled events the "
              "realised net per contract after fees is not above 0, OR 3 of any 10 consecutive settled events lose, OR "
              "the displayed YES ask is under 100 contracts deep on median over 10 bets, OR the fills average under 5 "
              "contracts a bet.")
    PARAMS = {"h_lo": 2.5, "h_hi": 3.5, "mid_lo": 0.90, "mid_hi": 0.98, "max_spread": 0.03,
              "premium": 0.04, "shrink": 0.5, "edge_min": 0.0, "px_cap": 0.99,
              "event_cap_usd": 100.0, "fill_frac": 0.4}
    BANDS = {"h_lo": [2.0, 3.0], "h_hi": [3.0, 4.0], "mid_lo": [0.88, 0.94], "mid_hi": [0.96, 0.99],
             "max_spread": [0.01, 0.04], "premium": [0.0, 0.05], "shrink": [0.25, 0.75],
             "edge_min": [0.0, 0.02], "event_cap_usd": [0.0, 200.0], "fill_frac": [0.2, 0.5]}

    # EVOLVE-BLOCK-START
    SERIES = ("KXAAAGASD",)
    TICK_H = 0.5 + 0.02            # a slow tick is 30 min; the slack keeps a tick a few seconds late in the window

    def event_of(self, ctx, token):
        """The event a held token belongs to (market lookup first, then the id with its strike suffix cut)."""
        mid = token.split(":", 2)[1] if token.count(":") >= 2 else token
        mk = ctx.get("K:" + mid) or ctx.get(mid)
        if mk is not None and mk.event:
            return mk.event
        return "K:" + mid.rsplit("-", 1)[0]

    def rung_row(self, ctx, m):
        """(spread, ask, market, fair, fee, mid) for a rung that passes the band and spread tests, else None."""
        p = self.p
        yb, ya = m.yb, m.ya
        if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
            return None                                   # no YES ask (deep in-the-money rungs often have none)
        spread = round(ya - yb, 4)
        if spread > p.max_spread + 1e-9:
            return None
        mid = 0.5 * (yb + ya)
        if not (p.mid_lo <= mid <= p.mid_hi):
            return None
        if ya > p.px_cap:
            return None
        fair = min(0.995, mid + p.shrink * p.premium)     # a fixed claim off the rung's own mid, never a level forecast
        fee = ctx.cost_per(m.id, ya) - ya
        if fair - ya - fee < p.edge_min:
            return None
        return spread, ya, m, fair, fee, mid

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
            if tok.endswith(":Y") and pos.q > 0:
                held.add(self.event_of(ctx, tok))

        # look a tick early: a watched market's quote is seconds old, an unwatched one's is the scan's
        watch = []
        for ev, rungs in ladders.items():
            hours = (rungs[0].close - ctx.now) / 3600.0
            if ev in held or hours < p.h_lo or hours > p.h_hi + self.TICK_H:
                continue
            cand = [m for m in rungs if m.yb is not None and p.mid_lo - 0.03 <= m.yb <= 0.995]
            cand.sort(key=lambda m: -(m.yb or 0.0))
            watch += [m.id for m in cand[:6]]
        if watch:
            ctx.watch(*watch[:20])

        seen = inband = sent = 0
        for ev, rungs in ladders.items():
            hours = (rungs[0].close - ctx.now) / 3600.0
            if hours < p.h_lo or hours > p.h_hi:
                continue
            if hours > p.h_lo + self.TICK_H:
                continue                                  # another slow tick still falls in the window: use the last one
            seen += 1
            if ev in held:
                continue
            rows = [r for r in (self.rung_row(ctx, m) for m in rungs) if r is not None]
            inband += len(rows)
            if not rows or blocked:
                continue
            rows.sort(key=lambda r: (r[0], r[1]))         # tightest spread, then the lowest ask
            spread, ask, m, fair, fee, mid = rows[0]

            budget = p.event_cap_usd * (lim.get("size_mult") or 1.0)
            if lim.get("subject_loss") is not None:
                budget = min(budget, lim.subject_loss)
            if lim.get("market_loss"):
                budget = min(budget, lim.market_loss)
            budget = min(budget, max(0.0, ctx.cash))

            unit = ask + fee
            qty = int(math.floor(budget / unit))
            shown = m.yas or 0.0                          # contracts offered at the YES ask
            qty = min(qty, int(math.floor(shown * p.fill_frac)))
            if qty < 1:
                ctx.log(f"skip {m.id[-10:]} ask {ask:.2f} qty 0 (shown {shown:.0f})")
                continue
            ctx.buy(m.token("Y"), qty, fair, limit=ask, tag=f"fav3h {fair - ask - fee:.3f}")
            sent += 1
            ctx.log(f"YES {m.id[-10:]} x{qty} @ {ask:.2f} mid {mid:.3f} fair {fair:.3f} sp {spread:.2f} h {hours:.2f}")
        ctx.log(f"events {len(ladders)} in-window {seen} in-band {inband} orders {sent}"
                + (f" blocked: {blocked}" if blocked else ""))
    # EVOLVE-BLOCK-END
