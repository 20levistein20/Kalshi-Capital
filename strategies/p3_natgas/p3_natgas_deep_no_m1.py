"""Natural gas daily ladder, the last hour and a quarter, BOTH deep wings: NO on the far 'above' rungs (YES mid under
10c, P3-05's cell) and YES on the deep in-the-money rungs (YES mid 90-97c, the mirror wing).

Mutant m1 of p3_natgas_deep_no.py (P3-05), same desk, same family: the only change is the YES wing. Evidence for the wing
(2027-01-02, research/notes/p3-deep-yes-wing-2027-01-02.md): KXNATGASD YES 90-98c one hour out +1.73c a close day,
t 2.59, 2 losing of 54 days in sample (under the lead table's scan bar 3.84, so a LEAD, not evidence); a blind
re-derivation gets +1.67c, t 2.51; the same cell on recorded books is -1.31c on 7 events (1 loss); the mirror is
+1.79c, t 1.88, so the ladder being too wide for the move left pays on both wings. NOT seated: forward board only.

Original docstring of P3-05:

P3's slice of HO-FUND-003, the fund's pooled deep-favourite cell (scripts/holdout.py, CONFIRMED out of sample
2027-01-01: NO on rungs whose YES mid is under 10c in the last two hours of the nine daily ladders, +2.03c a close
day, t 7.72 on 146 hold-out close days, 10 losing days). The CIO gave KXNATGASD to this desk for that cell.
Written from this desk's own p3_natgas_shoulder_sell_m1.py (same desk, same series, 10-25c rungs) and the cell's
definition (scripts/cell.py), not from another desk's file.

What it is NOT: a proven natgas edge. KXNATGASD alone is +1.90c an event, t 2.91, 1 losing of 52 close days in
sample (worst -30.5c) and +2.14c, t 2.58, 1 losing of 62 in the hold-out (worst -47.4c): the two samples agree,
but each holds one loss, and a YES hit rate of 1 to 2% is also the break-even of a 2c win against a 97c loss. The
cell exists at the one-hour mark only (two hours out it is +0.59c, t 0.28). This is a small capped seat on recorded
books, the step the registration asks for.

It takes no view of the gas price: the fair is a fixed shrink of the rung's own mid. It is a tail bet sized by its
worst event, not its mean, and the cap is per EVENT because nested rungs lose together when gas spikes through
the lowest strike. It never sits beside P3-03/P3-04 on the same rung (they take 10-25c rungs; this takes under
10c), but the same spike loses on both, so they are ONE event's risk and the desk counts them so. Taker only,
held to settlement (settlement is free, so no exits), no averaging down, no look at results.
"""
import math

from engine.sdk import Strategy


class NatgasDeepBoth(Strategy):
    NAME = "Natgas deep rungs, both wings"
    POD = "P3"
    CADENCE = "slow"
    THESIS = ("In the last hour or so before the 5 PM ET print the Henry Hub daily ladder still prices the far "
              "'above' rungs (YES mid under 10c) for a tail the clock has mostly removed: takers pay 3 to 8c for "
              "a YES that hit about 1 time in 55 events on Kalshi's hourly candles, so buying NO at 0.92-0.97 and "
              "holding to settlement collects about 2c a contract after the fee, one capped bet per event. "
              "Mechanism: round-strike longshot demand against a clock that has run. The cell pooled over nine "
              "daily ladders is CONFIRMED out of sample (HO-FUND-003, t 7.7 on 146 days), but the natgas leg "
              "alone is not told apart from luck (in sample +1.90c, 1 of 52 lost; hold-out +2.14c, t 2.58, 1 of "
              "62 lost) and the tail is fat: one event costs about 48 wins. Wrong if after 40 settled natgas "
              "events the realised net per contract after fees is not above 0, OR two events in any 30 lose, "
              "OR any single event loses more than its declared cap (it cannot, by the cap), OR after 10 "
              "settled events the median displayed NO size at the quotes taken is under 50 contracts (the quote "
              "is not there in size; the cap, not the book, sets the fill).")
    PARAMS = {"h_lo": 0.30, "h_hi": 1.25, "max_spread": 0.05, "mid_lo": 0.03, "mid_hi": 0.10,
              "shrink": 0.40, "edge_min": 0.005, "px_cap": 0.975, "event_cap_usd": 20.0,
              "max_rungs": 3, "fill_frac": 0.5, "watch_extra_h": 0.5,
              "ymid_lo": 0.90, "ymid_hi": 0.97, "ypx_cap": 0.975}
    BANDS = {"h_lo": [0.2, 0.6], "h_hi": [1.0, 1.6], "max_spread": [0.02, 0.05], "mid_lo": [0.02, 0.05],
             "mid_hi": [0.08, 0.10], "shrink": [0.30, 0.60], "edge_min": [0.003, 0.02],
             "event_cap_usd": [0.0, 30.0], "ymid_lo": [0.88, 0.93], "ymid_hi": [0.95, 0.98]}

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        why = lim.get("blocked")
        by_event = {}
        for m in ctx.markets:
            if m.series == "KXNATGASD" and m.close and m.close > ctx.now:
                by_event.setdefault(m.event, []).append(m)

        held_cost = {}   # event -> cost already committed on NO rungs (the worst case of a held NO is its cost)
        for tok, pos in ctx.positions.items():
            if (tok.endswith(":N") or tok.endswith(":Y")) and pos.q > 0:
                hm = ctx.get(tok)
                ev = (pos.get("mm") or {}).get("event") or (hm.event if hm is not None else None)
                if ev is not None:
                    held_cost[ev] = held_cost.get(ev, 0.0) + pos.q * (pos.avg or 0.0)

        n_win = n_elig = n_pass = n_buy = 0
        watch = []
        for ev, rungs in by_event.items():
            h = (rungs[0].close - ctx.now) / 3600.0
            if h < p.h_lo or h > p.h_hi + p.watch_extra_h:
                continue
            cands = []
            for m in rungs:
                yb, ya = m.yb, m.ya
                if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
                    continue
                if round(ya - yb, 4) > p.max_spread + 1e-9:
                    continue
                mid = 0.5 * (yb + ya)
                if p.mid_lo <= mid < p.mid_hi:
                    side, px = "N", round(1.0 - yb, 4)            # the NO ask
                    p_yes = p.shrink * mid                        # P(YES) in the SDK convention, also for a NO buy
                    fee = ctx.cost_per(m.id, px) - px
                    edge = (1.0 - p_yes) - px - fee
                elif p.ymid_lo < mid <= p.ymid_hi:
                    side, px = "Y", ya                            # the YES ask
                    p_yes = 1.0 - p.shrink * (1.0 - mid)
                    fee = ctx.cost_per(m.id, px) - px
                    edge = p_yes - px - fee
                else:
                    continue
                cands.append((edge, m, px, p_yes, fee, side))
                watch.append((edge, m.id))
            if h > p.h_hi:
                continue            # only watched, so depth and prints arrive for the next tick
            n_win += 1
            n_elig += len(cands)
            cands = [c for c in cands if c[0] >= p.edge_min and c[2] <= (p.px_cap if c[5] == "N" else p.ypx_cap)
                     and ctx.pos(c[1].token(c[5])) <= 0]
            cands.sort(key=lambda c: -c[0])
            cands = cands[:int(p.max_rungs)]
            n_pass += len(cands)
            if not cands or why:
                continue
            cap = p.event_cap_usd * (lim.get("size_mult") or 1.0)
            if lim.get("subject_loss") is not None:
                cap = min(cap, lim.subject_loss)
            remaining = cap - held_cost.get(ev, 0.0)
            if remaining <= 0:
                continue
            share = remaining / len(cands)
            for edge, m, na, p_yes, fee, side in cands:
                cost = na + fee
                budget = min(share, max(0.0, ctx.cash))
                if lim.get("market_loss"):
                    budget = min(budget, lim.market_loss)
                qty = int(math.floor(budget / cost))
                depth = (m.nas or m.ybs or 0.0) if side == "N" else (m.yas or 0.0)   # displayed size at the ask taken
                qty = min(qty, int(math.floor(depth * p.fill_frac)))
                if qty < 1:
                    ctx.log(f"skip {m.id[-12:]} mid {0.5 * (m.yb + m.ya):.2f} edge {edge:.3f} qty 0 (depth {depth:.0f})")
                    continue
                ctx.buy(m.token(side), qty, p_yes, limit=na, tag=f"deep{side} {edge:.3f}")
                n_buy += 1
                ctx.log(f"{side} {m.id[-12:]} x{qty} @ {na:.2f} pYES {p_yes:.3f} edge {edge:.3f} h {h:.2f}")
        watch.sort(key=lambda w: -w[0])
        if watch:
            ctx.watch(*[w[1] for w in watch[:20]])
        ctx.log(f"events {len(by_event)} in-window {n_win} eligible {n_elig} pass {n_pass} orders {n_buy}"
                + (f" blocked: {why}" if why else ""))
    # EVOLVE-BLOCK-END
