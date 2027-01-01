"""KXDIESELD only: buy NO on the cheap 'shoulder' rung about two hours before the daily AAA diesel close.

One measured cell and nothing else. Two hours before a daily diesel ladder closes, a rung priced 10-25c for YES on a
tight quote is bought on the NO side at the ask, as a taker, and held to the AAA print. At most one rung per event,
one bet per event, never added to, never sold. The 'fair' it logs is the claim shrunk from the rung's own mid, not a
forecast of the diesel price. If no rung is in the cell the bot logs why and does nothing; it does not widen the band."""
import math

from engine.sdk import Strategy


class DieselShoulderNo(Strategy):
    NAME = "Diesel daily shoulder NO, 2h out"
    POD = "P8"
    CADENCE = "slow"
    THESIS = ("Two hours before a KXDIESELD daily close the rungs priced 10-25c for YES on a tight quote are "
              "bought by retail takers as cheap shots at a move in the AAA diesel average, and they hit less often "
              "than they are priced; the bot sells that premium by buying NO at the ask, once per event, on the one "
              "rung nearest a 17.5c mid, and holds to the print. Evidence, stated plainly: the lead was measured on "
              "Kalshi HOURLY CANDLE closes of 40 close days, Aug-Nov 2026 (+10.38c a contract after fees, t 4.08, "
              "1 losing day of 40, worst day -85.9c, and the mirror side is flat); on those candles such rungs hit "
              "about 3% of the time against a 15% mid. NO recorded two-minute book has had a qualifying rung yet, so "
              "this bot may simply never trade, which is acceptable: the band is not loosened to make it trade. "
              "The fair it logs (shrink x mid) is a statement of that claim, not an independent forecast. "
              "Wrong if after 20 settled events the realised net per contract after fees is not above 0, OR 3 of "
              "any 10 consecutive settled events lose, OR the quote is not there in size: fills average under 5 "
              "contracts.")
    PARAMS = {"h_lo": 1.5, "h_hi": 2.5, "max_spread": 0.05, "mid_lo": 0.10, "mid_hi": 0.25,
              "shrink": 0.35, "event_cap_usd": 100.0, "fill_frac": 0.4}
    BANDS = {"h_lo": [1.0, 2.0], "h_hi": [2.0, 3.0], "max_spread": [0.02, 0.06], "mid_lo": [0.08, 0.15],
             "mid_hi": [0.18, 0.30], "shrink": [0.25, 0.6], "event_cap_usd": [0.0, 200.0],
             "fill_frac": [0.2, 0.5]}

    # EVOLVE-BLOCK-START
    TARGET_SERIES = "KXDIESELD"
    CENTRE = 0.175

    def qualifies(self, m):
        """(mid, spread) when this rung is inside the cell's price and spread test, else None."""
        yb, ya = m.yb, m.ya
        if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
            return None
        spread = round(ya - yb, 4)
        mid = 0.5 * (yb + ya)
        if spread > self.p.max_spread + 1e-9:
            return None
        if mid < self.p.mid_lo - 1e-9 or mid > self.p.mid_hi + 1e-9:
            return None
        return mid, spread

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        blocked = lim.get("blocked")

        by_event = {}
        owner = {}
        for m in ctx.markets:
            if m.series != self.TARGET_SERIES or not m.close or m.close <= ctx.now:
                continue
            by_event.setdefault(m.event, []).append(m)
            owner[m.id] = m.event

        already = set()
        for tok, pos in ctx.positions.items():
            if not tok.endswith(":N") or pos.q <= 0:
                continue
            body = tok.split(":", 2)[1] if tok.count(":") >= 2 else tok
            already.add(owner.get(body) or owner.get("K:" + body) or body.rsplit("-", 1)[0])
            already.add(body.rsplit("-", 1)[0])

        n_events = n_window = n_rungs = n_held = n_sent = 0
        for ev, rungs in by_event.items():
            n_events += 1
            hours = (rungs[0].close - ctx.now) / 3600.0
            if hours < p.h_lo - 1e-9 or hours > p.h_hi + 1e-9:
                continue
            n_window += 1
            if ev in already or ev.rsplit("-", 1)[0] in already or "K:" + ev in already:
                n_held += 1
                continue
            cands = []
            for m in rungs:
                q = self.qualifies(m)
                if q is not None:
                    cands.append((abs(q[0] - self.CENTRE), m, q[0]))
            n_rungs += len(cands)
            if not cands:
                continue
            cands.sort(key=lambda c: (c[0], c[1].id))
            _, m, mid = cands[0]
            if blocked:
                ctx.log(f"skip {m.id[-10:]}: blocked {blocked}")
                continue

            no_ask = round(1.0 - m.yb, 4)
            p_yes = p.shrink * mid
            unit = ctx.cost_per(m.id, no_ask)
            if unit <= 0:
                continue
            budget = p.event_cap_usd * (lim.get("size_mult") or 1.0)
            budget = min(budget, max(0.0, ctx.cash))
            if lim.get("subject_loss") is not None:
                budget = min(budget, lim.get("subject_loss"))
            if lim.get("market_loss") is not None:
                budget = min(budget, lim.get("market_loss"))
            qty = int(math.floor(budget / unit))
            shown = m.ybs or 0.0
            qty = min(qty, int(math.floor(shown * p.fill_frac)))
            if qty < 1:
                ctx.log(f"skip {m.id[-10:]} mid {mid:.3f} qty 0 (shown {shown:.0f}, budget {budget:.0f})")
                continue
            ctx.buy(m.token("N"), qty, p_yes, limit=no_ask, tag=f"dieseld shoulder mid {mid:.3f}")
            n_sent += 1
            ctx.log(f"NO {m.id[-10:]} x{qty} @ {no_ask:.2f} pYES {p_yes:.3f} mid {mid:.3f} h {hours:.2f}")
        ctx.log(f"dieseld events {n_events} in-window {n_window} held {n_held} rungs-in-cell {n_rungs} "
                f"orders {n_sent}" + (f" blocked: {blocked}" if blocked else ""))
    # EVOLVE-BLOCK-END
