"""Brent daily ladder, two hours before the 5:00 PM ET print: a 'width error' lead on BOTH sides of the ladder.

A pre-registered bot with a fixed spec; nothing in it is fitted. Two hours before the close, per event of KXBRENTD, it
looks at every rung with a two-sided quote and a spread of at most 5c. Row A (favourite, YES mid 0.75-0.90): buy YES at
the ask, fair P(YES) = 1 - shrink*(1 - mid). Row B (shoulder, YES mid 0.10-0.25): buy NO at the NO ask (1 - yes bid),
fair P(YES) = shrink*mid. Shrink is 0.60 on both rows (the thin tail of each rung is read as overpriced by 40%). The bot
takes no view of the oil price. It buys as a taker inside a short window and holds to settlement, which is free, so
there are no exits. Rungs nested on one close are one bet, so risk is capped per EVENT (one rung per row, two rungs at
most), not per rung. No averaging down, no second buy on a rung, and it never looks at settled results.
"""
import math

from engine.sdk import Strategy


class BrentWidth2h(Strategy):
    NAME = "Brent width error 2h"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("A daily Brent ladder two hours before the 5 PM ET print may price its tails of each rung too wide: "
              "the cheap NO tail of a 75-90c favourite and the cheap YES tail of a 10-25c shoulder both look "
              "overpriced by about 40%, so the bot buys YES on the favourite and NO on the shoulder at the ask, one "
              "capped bet per row per event, and holds to settlement. This is a LEAD, not a result: scripts/cell.py "
              "on KXBRENTD at 2 h shows row B (NO, YES mid 10-25c) +8.53c a day, t 2.47 on 49 days, and row A (YES, "
              "75-90c) +6.36c a day, t 1.66 on 50 days, out of 70 cells tried; the placebos WTI, natgas and gold "
              "share the sign, so part of it may be a common width effect rather than a Brent one, and it is gone "
              "at 3-4 h. Wrong if after 20 forward close days the pooled mean is <= +2c a day, OR the event P&L of "
              "any single event is worse than -$100*size_mult (it cannot be, by the cap; the cap is the guard).")
    PARAMS = {"h_lo": 1.5, "h_hi": 2.5, "max_spread": 0.05,
              "fav_lo": 0.75, "fav_hi": 0.90, "sho_lo": 0.10, "sho_hi": 0.25,
              "shrink": 0.60, "edge_min": 0.04, "px_cap": 0.92, "event_cap_usd": 100.0,
              "max_rungs": 2, "fill_frac": 0.5, "watch_extra_h": 0.5}
    BANDS = {"h_lo": [1.25, 1.75], "h_hi": [2.25, 2.75], "max_spread": [0.02, 0.08], "fav_lo": [0.70, 0.80],
             "sho_hi": [0.20, 0.30], "shrink": [0.40, 0.80], "event_cap_usd": [0.0, 200.0]}

    # EVOLVE-BLOCK-START
    SERIES = "KXBRENTD"

    def candidates(self, ctx, rungs):
        """Rungs of one event that pass the quote tests, as dicts sorted best edge first (edge not yet filtered).
        side 'Y' = row A (buy YES at the ask), side 'N' = row B (buy NO at 1 - yes bid)."""
        p = self.p
        out = []
        for m in rungs:
            yb, ya = m.yb, m.ya
            if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
                continue
            if round(ya - yb, 4) > p.max_spread + 1e-9:
                continue
            mid = 0.5 * (yb + ya)
            if p.fav_lo <= mid <= p.fav_hi:
                side, px = "Y", round(ya, 4)
                fair = 1.0 - p.shrink * (1.0 - mid)                 # P(YES), SDK convention
                win = fair
            elif p.sho_lo <= mid < p.sho_hi:
                side, px = "N", round(1.0 - yb, 4)
                fair = p.shrink * mid                               # P(YES), SDK convention
                win = 1.0 - fair
            else:
                continue
            fee = ctx.cost_per(m.id, px) - px
            out.append({"m": m, "mid": mid, "side": side, "px": px, "fair": fair, "fee": fee,
                        "edge": win - px - fee})
        out.sort(key=lambda c: -c["edge"])
        return out

    def held_by_event(self, ctx):
        """{event: (cost committed incl. fees, rungs held, sides held)} from ctx.positions, YES and NO tokens."""
        out = {}
        for tok, pos in ctx.positions.items():
            if not (tok.endswith(":N") or tok.endswith(":Y")) or pos.q <= 0:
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
            cost, n, sides = out.get(ev, (0.0, 0, frozenset()))
            out[ev] = (cost + pos.q * (pos.avg or 0.0) + (pos.get("fee") or 0.0), n + 1, sides | {tok[-1]})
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
        cost = c["px"] + c["fee"]
        if lim_ml := ctx.limits.get("market_loss"):
            budget = min(budget, lim_ml)
        budget = min(budget, max(0.0, ctx.cash))
        qty = int(math.floor(budget / cost)) if cost > 0 else 0
        if c["side"] == "Y":
            depth = m.yas or m.nbs or 0.0
        else:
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
            spent, n_held, sides = held.get(ev, (0.0, 0, frozenset()))
            picks, used = [], set(sides)      # one rung per row per event, best edge first
            for c in cands:
                if len(picks) >= max(0, int(p.max_rungs) - n_held):
                    break
                if c["side"] in used or c["edge"] < p.edge_min or c["px"] > p.px_cap:
                    continue
                if ctx.pos(c["m"].token("Y")) > 0 or ctx.pos(c["m"].token("N")) > 0:
                    continue                  # no second buy on a rung, either side
                picks.append(c)
                used.add(c["side"])
            n_pass += len(picks)
            if not picks or why:
                continue
            left = cap - spent
            for i, c in enumerate(picks):
                if left <= 0:
                    break
                qty, depth = self.size_rung(ctx, c, left / (len(picks) - i))
                if qty < 1:
                    notes.append(f"skip {c['m'].id[-10:]} {c['side']} mid {c['mid']:.2f} edge {c['edge']:.3f} "
                                 f"qty 0 depth {depth:.0f}")
                    continue
                row = "fav" if c["side"] == "Y" else "shoulder"
                ctx.buy(c["m"].token(c["side"]), qty, c["fair"], limit=c["px"], tag=f"{row} {c['edge']:.3f}")
                left -= qty * (c["px"] + c["fee"])
                n_orders += 1
                notes.append(f"{c['side']} {c['m'].id[-10:]} x{qty} @ {c['px']:.2f} pYES {c['fair']:.3f} "
                             f"edge {c['edge']:.3f} h {h:.2f}")
        ctx.log(f"events {len(by_event)} in-window {n_win} eligible {n_elig} passed {n_pass} orders {n_orders}"
                + (f" blocked: {why}" if why else ""))
        for line in notes:
            ctx.log(line)
        if watch:
            watch.sort(key=lambda w: -w[0])
            ctx.watch(*[w[1] for w in watch[:20]])
    # EVOLVE-BLOCK-END
