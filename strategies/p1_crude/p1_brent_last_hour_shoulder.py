"""Brent daily ladder, the hour before the 5:00 PM ET print: buy NO on the cheap 'above' rungs, one capped bet per event.

A pre-registered bot with a fixed spec; nothing in it is fitted. The lead behind it (scripts/cell.py on Kalshi's
hourly candle closes for the Brent daily ladder, YES mid 10-25c, 0.5-1.5 h before the close) is a measured cell
with one losing event in thirty, a WTI placebo that shows nothing, and a mirror cell (YES 75-90c) that is only
mildly positive, so part of it may be a width error rather than a longshot premium. The bot takes no view of the
oil price: P(YES) is a fixed shrink of the rung's own mid. It buys the NO ask as a taker inside a short window
before the close and holds to settlement, which is free, so there are no exits. Rungs nested on one close are one
bet, so risk is capped per EVENT, not per rung. No averaging down, no second buy on a rung, and it never looks at
settled results.
"""
import math

from engine.sdk import Strategy


class BrentLastHourShoulder(Strategy):
    NAME = "Brent last-hour shoulder NO"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("Takers pay a lottery-ticket premium for the 10-25c 'above' rungs of the Brent daily ladder while "
              "the last hour before the 5 PM ET print is one of the quietest of the session (LADDERFAIR-111: "
              "hourly vol 0.4-0.6x average at 21-22Z), and a daily ladder still carries an ordinary-hour "
              "width; buying NO at the ask in that last hour and holding to settlement sells the premium, one "
              "capped bet per event. Wrong if after 15 settled events the realised net per contract after "
              "fees is not above 0, OR 2 of any 10 consecutive settled events lose, OR after 8 settled "
              "events the fills average under 5 contracts a rung, OR the event P&L of any single event is "
              "worse than -$100*size_mult (it cannot be, by the cap; the cap is the guard).")
    PARAMS = {"h_lo": 0.6, "h_hi": 1.25, "max_spread": 0.05, "mid_lo": 0.10, "mid_hi": 0.25,
              "shrink": 0.60, "edge_min": 0.04, "px_cap": 0.92, "event_cap_usd": 100.0,
              "max_rungs": 2, "fill_frac": 0.5, "watch_extra_h": 0.5}
    BANDS = {"h_lo": [0.4, 0.8], "h_hi": [1.0, 1.5], "max_spread": [0.02, 0.08], "mid_hi": [0.20, 0.30],
             "shrink": [0.40, 0.80], "event_cap_usd": [0.0, 200.0]}

    # EVOLVE-BLOCK-START
    SERIES = "KXBRENTD"

    def candidates(self, ctx, rungs):
        """Rungs of one event that pass the quote tests, as dicts sorted best edge first (edge not yet filtered)."""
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
            no_ask = round(1.0 - yb, 4)
            fair = p.shrink * mid                       # P(YES), SDK convention
            fee = ctx.cost_per(m.id, no_ask) - no_ask
            out.append({"m": m, "mid": mid, "no_ask": no_ask, "fair": fair, "fee": fee,
                        "edge": (1.0 - fair) - no_ask - fee})
        out.sort(key=lambda c: -c["edge"])
        return out

    def held_by_event(self, ctx):
        """{event: (cost committed on NO positions incl. fees, rungs held)} from ctx.positions, keyed by event."""
        out = {}
        for tok, pos in ctx.positions.items():
            if not tok.endswith(":N") or pos.q <= 0:
                continue
            mm = pos.get("mm") or {}
            if mm.get("series") not in (None, self.SERIES):
                continue
            ev = mm.get("event")
            if ev is None:
                mk = ctx.get(tok)
                ev = mk.event if mk is not None else None
            if ev is None:
                continue
            cost, n = out.get(ev, (0.0, 0))
            out[ev] = (cost + pos.q * (pos.avg or 0.0) + (pos.get("fee") or 0.0), n + 1)
        return out

    def event_cap(self, ctx):
        """Dollar cap on one event's cost: the desk size cap, trimmed to the subject limit when the gate gives one."""
        lim = ctx.limits
        cap = self.p.event_cap_usd * (lim.get("size_mult") or 1.0)
        if lim.get("subject_loss") is not None:
            cap = min(cap, lim.get("subject_loss"))
        return cap

    def size_rung(self, ctx, c, budget):
        """Contracts for one candidate: the budget, the market loss limit, cash, and a fraction of displayed size."""
        m = c["m"]
        cost = c["no_ask"] + c["fee"]
        if lim_ml := ctx.limits.get("market_loss"):
            budget = min(budget, lim_ml)
        budget = min(budget, max(0.0, ctx.cash))
        qty = int(math.floor(budget / cost)) if cost > 0 else 0
        depth = m.nas or m.ybs or 0.0
        if depth > 0:
            qty = min(qty, int(math.floor(depth * self.p.fill_frac)))
        return qty, depth

    def on_tick(self, ctx):
        p = self.p
        why = ctx.limits.get("blocked")
        by_event = {}
        for m in ctx.markets:
            if m.series == self.SERIES and m.close and m.close > ctx.now:
                by_event.setdefault(m.event, []).append(m)

        held = self.held_by_event(ctx)
        cap = self.event_cap(ctx)
        n_win = n_elig = n_pass = n_orders = 0
        watch, notes = [], []
        for ev, rungs in by_event.items():
            h = (rungs[0].close - ctx.now) / 3600.0
            if h < p.h_lo or h > p.h_hi + p.watch_extra_h:
                continue
            cands = self.candidates(ctx, rungs)
            watch.extend((c["edge"], c["m"].id) for c in cands)
            if h > p.h_hi:
                continue                      # watched only, so depth and prints are there for the buy frame
            n_win += 1
            n_elig += len(cands)
            spent, n_held = held.get(ev, (0.0, 0))
            picks = [c for c in cands if c["edge"] >= p.edge_min and c["no_ask"] <= p.px_cap
                     and ctx.pos(c["m"].token("N")) <= 0][:max(0, int(p.max_rungs) - n_held)]
            n_pass += len(picks)
            if not picks or why:
                continue
            left = cap - spent
            for i, c in enumerate(picks):
                if left <= 0:
                    break
                qty, depth = self.size_rung(ctx, c, left / (len(picks) - i))
                if qty < 1:
                    notes.append(f"skip {c['m'].id[-10:]} mid {c['mid']:.2f} edge {c['edge']:.3f} qty 0 depth {depth:.0f}")
                    continue
                ctx.buy(c["m"].token("N"), qty, c["fair"], limit=c["no_ask"], tag=f"shoulder {c['edge']:.3f}")
                left -= qty * (c["no_ask"] + c["fee"])
                n_orders += 1
                notes.append(f"NO {c['m'].id[-10:]} x{qty} @ {c['no_ask']:.2f} pYES {c['fair']:.3f} "
                             f"edge {c['edge']:.3f} h {h:.2f}")
        ctx.log(f"events {len(by_event)} in-window {n_win} eligible {n_elig} passed {n_pass} orders {n_orders}"
                + (f" blocked: {why}" if why else ""))
        for line in notes:
            ctx.log(line)
        if watch:
            watch.sort(key=lambda w: -w[0])
            ctx.watch(*[w[1] for w in watch[:20]])
    # EVOLVE-BLOCK-END
