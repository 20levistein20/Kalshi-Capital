"""Brent daily ladder, the last 1.5 hours: buy NO on the deep 'above' rungs (YES mid under 10c), held to settlement.

P1's slice of HO-FUND-003, the fund's pooled deep-favourite cell (scripts/holdout.py, CONFIRMED out of sample
2027-01-01: NO on rungs whose YES mid is under 10c in the last two hours of the nine daily ladders, +2.03c a close
day, t 7.72 on 146 hold-out close days, 10 losing days). Written from the cell's definition (scripts/cell.py), the SDK
and this desk's own p1_brent_width_2h.py (same desk, declared with --parent), not from another desk's file.

What it is NOT: the pooled cell is carried by gold, copper and natgas (hold-out per series: gold +2.41c, 0 losing
events; copper +2.30c, 0; KXBRENTD +1.35c, t 0.98, 2 of 74 events lost; KXWTI -0.03c, t -0.02, 4 of 110 lost). So
this file trades KXBRENTD only (the one P1 series with the right sign in sample AND in the hold-out) and leaves
KXWTI out: its ICE settle is 19:30Z, four hours before its stated close, and its hold-out line is zero. A Brent
slice alone is NOT told apart from luck (in sample +2.82c an event, 0 of 53 lost; hold-out +1.35c, 2 of 74 lost),
so this is a small capped seat on recorded books, the step the registration asks for, not a proven edge.

It takes no view of the oil price: the fair is a fixed shrink of the rung's own mid. It is a tail bet sized by its
worst day: a win pays about 2c a contract and a loss costs about 97c, so one losing event erases some 45 wins.
Risk is capped per EVENT, not per rung, because nested rungs lose together when Brent spikes through the lowest
strike. Taker only, held to settlement (settlement is free, so no exits), no averaging down, no look at results.
"""
import math

from engine.sdk import Strategy


class BrentDeepNo(Strategy):
    NAME = "Brent deep-rung NO, last 1.5 h"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("In the last 90 minutes before the 5 PM ET print the Brent daily ladder still prices the far 'above' "
              "rungs (YES mid under 10c) for a tail the clock has mostly removed: takers pay 3 to 6c for a YES "
              "that hits about 1 time in 100 events, so buying NO at 0.94-0.98 and holding to settlement collects "
              "about 2c a contract after the fee, one capped bet per event. Mechanism: round-strike longshot "
              "demand against a clock that has run; the same cell pooled over nine daily ladders is CONFIRMED out "
              "of sample (HO-FUND-003, t 7.7 on 146 days), but the Brent leg alone is not told apart from luck "
              "(in sample +2.82c, 0 of 53 lost; hold-out +1.35c, t 0.98, 2 of 74 lost) and the tail is fat: a "
              "spike day (Brent 90.12 against an 85.4 median on 12-31) costs the whole cap. Wrong if after 40 "
              "settled Brent events the realised net per contract after fees is not above 0, OR two events in "
              "any 30 lose, OR any single event loses more than its declared cap (it cannot, by the cap), OR "
              "after 10 settled events the fills average under 5 contracts a rung (the quote is not there in size).")
    PARAMS = {"h_lo": 0.30, "h_hi": 1.50, "max_spread": 0.05, "mid_lo": 0.02, "mid_hi": 0.10,
              "shrink": 0.35, "edge_min": 0.005, "px_cap": 0.985, "event_cap_usd": 20.0,
              "max_rungs": 3, "fill_frac": 0.5, "watch_extra_h": 0.5}
    BANDS = {"h_lo": [0.2, 0.6], "h_hi": [1.0, 2.0], "max_spread": [0.02, 0.05], "mid_lo": [0.01, 0.04],
             "mid_hi": [0.08, 0.10], "shrink": [0.25, 0.60], "event_cap_usd": [0.0, 30.0]}

    # EVOLVE-BLOCK-START
    SERIES = "KXBRENTD"

    def deep_rungs(self, ctx, rungs):
        """Rungs of one event that pass the quote tests, as dicts sorted best edge first.
        Each is a NO buy at the NO ask (1 - yes bid); fair P(YES) is a fixed shrink of the rung's own mid."""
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
            px = round(1.0 - yb, 4)
            if px > p.px_cap:
                continue
            fair = p.shrink * mid                                    # P(YES), SDK convention
            fee = ctx.cost_per(m.id, px) - px
            out.append({"m": m, "mid": mid, "px": px, "fair": fair, "fee": fee,
                        "edge": (1.0 - fair) - px - fee})
        out.sort(key=lambda c: -c["edge"])
        return out

    def committed(self, ctx):
        """{event: (dollars committed incl. fees, rungs held)} from ctx.positions, NO and YES tokens alike.
        The worst case of a held NO is the whole cost, so this IS the loss the event cap has to bound."""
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
            cost, n = out.get(ev, (0.0, 0))
            out[ev] = (cost + pos.q * (pos.avg or 0.0) + (pos.get("fee") or 0.0), n + 1)
        return out

    def event_cap(self, ctx):
        """Dollar cap on one event's cost: the declared cap, trimmed to the gate's subject limit when it gives one."""
        lim = ctx.limits
        cap = self.p.event_cap_usd * min(1.0, lim.get("size_mult") or 1.0)
        if lim.get("subject_loss") is not None:
            cap = min(cap, lim.get("subject_loss"))
        return cap

    def on_tick(self, ctx):
        p = self.p
        why = ctx.limits.get("blocked")
        by_event = {}
        for m in ctx.markets:
            if m.series == self.SERIES and m.close and m.close > ctx.now:
                by_event.setdefault(m.event, []).append(m)

        held = self.committed(ctx)
        cap = self.event_cap(ctx)
        n_win = n_elig = n_orders = 0
        watch, notes = [], []
        for ev, rungs in by_event.items():
            h = (rungs[0].close - ctx.now) / 3600.0
            if h < p.h_lo or h > p.h_hi + p.watch_extra_h:
                continue
            cands = [c for c in self.deep_rungs(ctx, rungs) if c["edge"] >= p.edge_min]
            watch.extend((c["edge"], c["m"].id) for c in cands)
            if h > p.h_hi:
                continue                      # watched one tick early, bought inside h_hi
            n_win += 1
            n_elig += len(cands)
            spent, n_held = held.get(ev, (0.0, 0))
            picks = [c for c in cands if ctx.pos(c["m"].token("N")) <= 0 and ctx.pos(c["m"].token("Y")) <= 0]
            picks = picks[:max(0, int(p.max_rungs) - n_held)]
            if not picks or why:
                continue
            left = cap - spent
            for i, c in enumerate(picks):
                if left <= 0:
                    break
                m = c["m"]
                cost = c["px"] + c["fee"]                   # the worst case of one contract: all of it
                budget = min(left / (len(picks) - i), max(0.0, ctx.cash))
                if lim_ml := ctx.limits.get("market_loss"):
                    budget = min(budget, lim_ml)
                qty = int(math.floor(budget / cost)) if cost > 0 else 0
                depth = m.ybs or m.nas or 0.0               # displayed size at the NO ask
                if depth > 0:
                    qty = min(qty, int(math.floor(depth * p.fill_frac)))
                if qty < 1:
                    notes.append(f"skip {m.id[-10:]} mid {c['mid']:.3f} edge {c['edge']:.3f} qty 0 depth {depth:.0f}")
                    continue
                ctx.buy(m.token("N"), qty, c["fair"], limit=c["px"], tag=f"deep {c['edge']:.3f}")
                left -= qty * cost
                n_orders += 1
                notes.append(f"NO {m.id[-10:]} x{qty} @ {c['px']:.3f} pYES {c['fair']:.3f} "
                             f"edge {c['edge']:.3f} h {h:.2f}")
        ctx.log(f"events {len(by_event)} in-window {n_win} eligible {n_elig} orders {n_orders}"
                + (f" blocked: {why}" if why else ""))
        for line in notes:
            ctx.log(line)
        if watch:
            watch.sort(key=lambda w: -w[0])
            ctx.watch(*[w[1] for w in watch[:12]])
    # EVOLVE-BLOCK-END
