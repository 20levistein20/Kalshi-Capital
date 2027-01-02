"""Diesel retail daily, the last two hours: sell the deep longshot 'above' rung (HO-FUND-003, the diesel part).

A MUTANT of p4_aaa_deepfav_no.py (P4-08) with one change in the EVOLVE-BLOCK: SERIES = ("KXDIESELD",). Same PARAMS, same
BANDS, same logic: one capped NO bet per event on the last hourly quote inside the final 2 h, taker at the ask, held to
the print. HO-FUND-003 read CONFIRMED out of sample on the nine dailies pooled (+2.03c a close day, t 7.72, 146 hold-out
close days); the diesel cell ALONE is not proven: in sample +1.13c over 87 close days, t 0.99, one loss of -96.3c; in the
hold-out 10 events, +3.29c. It is a TAIL BET: about 1c a contract net of the fee, a lost event costs about 95c, so one
loss erases about 48 wins. The PM seats it only if it passes the gate; this file is a candidate, not an edge."""
import math

from engine.sdk import Strategy


class DieselDeepFavNo(Strategy):
    NAME = "Diesel deep-favourite NO"
    POD = "P4"
    CADENCE = "slow"
    THESIS = ("On the last hourly quote inside the final 2 h before a daily retail diesel close, a rung priced under "
              "10c for YES may still carry a longshot premium: HO-FUND-003 confirmed it out of sample on nine dailies "
              "pooled (146 close days, t 7.72), but for KXDIESELD alone it is only +1.13c an event over 87 close "
              "days in sample (t 0.99, one loss of -96.3c) and +3.29c on 10 hold-out events. The bot sells the NO: one "
              "capped bet per event, taker at the ask, held to the print, no view of the level. It is a tail bet: "
              "about +1c a contract net and a lost event costs about 95c, so one loss erases about 48 wins and the "
              "per-event cap is set by the worst event. "
              "Wrong if 2 of the first 10 settled events lose (a true loss rate near 2% is break-even), OR "
              "after 30 settled events the realised net per contract after fees is not above 0, OR after 10 settled "
              "events the fills average under 20 contracts (the quote is not there in size); one loss alone is the "
              "price of the bet, not the kill.")
    PARAMS = {"h_lo": 0.25, "h_hi": 1.9, "max_spread": 0.05, "mid_lo": 0.01, "mid_hi": 0.10,
              "shrink": 0.30, "floor": 0.01, "edge_min": 0.004, "event_cap_usd": 75.0, "max_rungs": 1,
              "px_cap": 0.99, "fill_frac": 0.3}
    BANDS = {"h_lo": [0.2, 0.6], "h_hi": [1.5, 2.0], "max_spread": [0.02, 0.06], "mid_lo": [0.005, 0.03],
             "mid_hi": [0.07, 0.10], "shrink": [0.2, 0.5], "floor": [0.008, 0.02], "edge_min": [0.003, 0.01],
             "event_cap_usd": [0.0, 150.0], "max_rungs": [1, 2], "fill_frac": [0.2, 0.4]}

    # EVOLVE-BLOCK-START
    SERIES = ("KXDIESELD",)

    def event_of(self, ctx, token):
        mid = token.split(":", 2)[1] if token.count(":") >= 2 else token
        mk = ctx.get("K:" + mid) or ctx.get(mid)
        if mk is not None and mk.event:
            return mk.event
        return "K:" + mid.rsplit("-", 1)[0]

    def rung_row(self, ctx, m):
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
        p_yes = max(p.floor, p.shrink * mid)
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
                shown = m.ybs or 0.0
                qty = min(qty, int(math.floor(shown * p.fill_frac)))
                if qty < 1:
                    ctx.log(f"skip {m.id[-10:]} edge {edge:.3f} qty 0 (shown {shown:.0f})")
                    continue
                ctx.buy(m.token("N"), qty, p_yes, limit=no_ask, tag=f"deepfav {edge:.3f}")
                budget -= qty * unit
                sent += 1
                ctx.log(f"NO {m.id[-10:]} x{qty} @ {no_ask:.2f} pYES {p_yes:.3f} edge {edge:.3f} h {hours:.2f}")
        ctx.log(f"events {len(ladders)} in-window {seen} in-band {inband} pass {passed} orders {sent}"
                + (f" blocked: {blocked}" if blocked else ""))
    # EVOLVE-BLOCK-END
