"""KXDIESELD only: buy YES on the mid-priced rung about three hours before the AAA diesel daily closes.

One measured cell and nothing else. Three hours before a daily AAA diesel ladder closes, the rung whose YES mid sits
nearest 62.5c (inside 50-75c) on a tight two-sided quote is bought YES at the ask, once per event, and held to the AAA
print. It never adds, never sells, and takes no view of the diesel price: the 'fair' it logs is the claim (the rung hits
more often than its mid), not a forecast. When no rung is in the cell it logs why and does nothing, and the band is not
widened to make it trade."""
import math

from engine.sdk import Strategy


class DieselMidYes3h(Strategy):
    NAME = "Diesel daily mid-rung YES, 3h out"
    POD = "P2"
    CADENCE = "slow"
    THESIS = ("About three hours before a KXDIESELD daily closes, the AAA national average has moved a fraction of a "
              "cent all day and the rung priced 50-75c for YES is nearly decided by the published average, yet the "
              "ladder still prices it as if the last three hours could carry the level across the strike; the bot buys "
              "that rung YES at the ask, one per event, held to the print. Evidence, stated plainly: on Kalshi HOURLY "
              "CANDLE closes of 23 close days (Aug-Dec 2026) the cell nets +18.6c a contract after the taker fee, t 2.75, "
              "3 losing days of 23 (worst -69.5c), YES hit 0.88 against a 65.4c mean mid; a blind replication from the "
              "spec alone gives +18.4c, t 2.73. Limits: ONE horizon (1 h t 0.47, 2 h t 1.21, 6 h t 0.44 are weaker), ONE "
              "series (KXAAAGASD placebo -2.6c), a lead UNDER the scan's own bar (t 3.84 over 798 cells counted), the "
              "mirror (NO 25-50c) is negative, the hold-out has only about 3 expected bet days (CANNOT PASS) and NO "
              "recorded two-sided book has yet had a qualifying rung, so the bot may never trade, which is acceptable. "
              "The fair it logs (shrink x a fixed premium over the mid) states that claim and is not an independent "
              "forecast. Wrong if after 20 settled events the realised net per contract after fees is not above 0, OR "
              "3 of any 10 consecutive settled events lose, OR fills average under 5 contracts.")
    PARAMS = {"h_lo": 2.5, "h_hi": 3.5, "mid_lo": 0.50, "mid_hi": 0.75, "max_spread": 0.05,
              "premium": 0.10, "shrink": 0.5, "event_cap_usd": 100.0, "fill_frac": 0.4}
    BANDS = {"h_lo": [2.0, 3.0], "h_hi": [3.0, 4.0], "mid_lo": [0.45, 0.55], "mid_hi": [0.70, 0.80],
             "max_spread": [0.02, 0.06], "premium": [0.0, 0.15], "shrink": [0.25, 0.75],
             "event_cap_usd": [0.0, 200.0], "fill_frac": [0.2, 0.5]}

    # EVOLVE-BLOCK-START
    TARGET_SERIES = "KXDIESELD"
    CENTRE = 0.625
    SLOW_H = 0.52                        # one slow tick is 30 min; a little slack for a late tick

    def cell_row(self, ctx, m):
        """(mid, spread, fair, fee) when this rung is inside the cell's price and spread test, else None."""
        p = self.p
        yb, ya = m.yb, m.ya
        if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
            return None
        spread = round(ya - yb, 4)
        mid = 0.5 * (yb + ya)
        if spread > p.max_spread + 1e-9 or not (p.mid_lo - 1e-9 <= mid <= p.mid_hi + 1e-9):
            return None
        fair = min(0.99, mid + p.shrink * p.premium)
        fee = ctx.cost_per(m.id, ya) - ya
        if fair - ya - fee <= 0.0:
            return None
        return mid, spread, fair, fee

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        blocked = lim.get("blocked")

        events = {}
        owner = {}
        for m in ctx.markets:
            if m.series != self.TARGET_SERIES or not m.close or m.close <= ctx.now:
                continue
            events.setdefault(m.event, []).append(m)
            owner[m.id] = m.event

        held = set()
        for tok, pos in ctx.positions.items():
            if not tok.endswith(":Y") or pos.q <= 0:
                continue
            body = tok.split(":", 2)[1] if tok.count(":") >= 2 else tok
            held.add(owner.get(body) or owner.get("K:" + body) or "K:" + body.rsplit("-", 1)[0])

        watch = []
        for ev, rungs in events.items():
            hours = (rungs[0].close - ctx.now) / 3600.0
            if ev in held or hours < p.h_lo or hours > p.h_hi + self.SLOW_H:
                continue
            near = sorted(rungs, key=lambda m: abs(0.5 * ((m.yb or 0.0) + (m.ya or 1.0)) - self.CENTRE))
            watch += [m.id for m in near[:5]]
        if watch:
            ctx.watch(*watch[:20])

        seen = inband = sent = 0
        for ev, rungs in events.items():
            hours = (rungs[0].close - ctx.now) / 3600.0
            if hours < p.h_lo or hours > p.h_hi or hours > p.h_lo + self.SLOW_H:
                continue                                   # outside the window, or a later tick still falls inside it
            seen += 1
            if ev in held:
                continue
            rows = []
            for m in rungs:
                r = self.cell_row(ctx, m)
                if r is not None:
                    rows.append((abs(r[0] - self.CENTRE), r[1], m, r))
            inband += len(rows)
            if not rows or blocked:
                continue
            rows.sort(key=lambda x: (x[0], x[1]))          # the rung nearest the centre, then the tighter quote
            _, _, m, (mid, spread, fair, fee) = rows[0]

            budget = p.event_cap_usd * (lim.get("size_mult") or 1.0)
            if lim.get("subject_loss") is not None:
                budget = min(budget, lim.subject_loss)
            if lim.get("market_loss"):
                budget = min(budget, lim.market_loss)
            budget = min(budget, max(0.0, ctx.cash))

            ask = m.ya
            qty = int(math.floor(budget / (ask + fee)))
            qty = min(qty, int(math.floor((m.yas or 0.0) * p.fill_frac)))
            if qty < 1:
                ctx.log(f"skip {m.id[-10:]} ask {ask:.2f} qty 0 (shown {(m.yas or 0.0):.0f})")
                continue
            ctx.buy(m.token("Y"), qty, fair, limit=ask, tag=f"mid3h {fair - ask - fee:.3f}")
            sent += 1
            ctx.log(f"YES {m.id[-10:]} x{qty} @ {ask:.2f} mid {mid:.3f} fair {fair:.3f} sp {spread:.2f} h {hours:.2f}")
        ctx.log(f"events {len(events)} in-window {seen} in-band {inband} orders {sent}"
                + (f" blocked: {blocked}" if blocked else ""))
    # EVOLVE-BLOCK-END
