"""Six daily ladders, one hour before the settle: buy NO on the cheap 'above' rungs, one capped book.

A declared mutant of this desk's own p8_dieseld_shoulder_no (one measured cell, NO at the ask, held to the print),
moved to the cell the fund's lead table pools: rungs with a YES mid of 10-25c on a quote at most 5c wide, 0.5 to
1.25 h before the outcome is fixed, on KXAAAGASD, KXBRENTD, KXDIESELD, KXGOLDD, KXSILVERD and KXWTI together.
Measured on Kalshi's hourly candle closes, in sample only (research/notes/p8-pooled-daily-shoulder-six-2027-01-01.md):
+6.99c a contract after the taker fee, t 3.21, 11 losing of 86 close days, both halves positive, the mirror side
flat, half as much two hours out. That is under the bar of the scan that found it (t 3.84 of 798 cells): a lead.
Natural gas is left out on purpose: P3 trades it, and the claim here is that the effect is not natural gas's.

What changes against the parent, and nothing else: six series instead of one; the hour counted to the SETTLE
instant (the WTI daily is decided four hours before its stated close); up to two rungs an event; three caps
(event, correlated group, everything open), because six ladders on one afternoon are at most three bets.
It takes no view of any price: the fair is a fixed shrink of the rung's own mid. No exits, no adding to a rung,
no read of settled results, no perp.
"""
import math

from engine.sdk import Strategy


class DailyShoulderPool(Strategy):
    NAME = "Pooled daily last-hour shoulder NO"
    POD = "P8"
    CADENCE = "slow"
    THESIS = ("In the last hour before a daily commodity ladder's outcome is fixed (AAA gasoline and diesel, "
              "Brent, WTI, gold, silver), the rungs priced 10-25c for YES still carry an ordinary hour's width "
              "although little of the move is left, and retail takers buy them as cheap shots; on Kalshi's hourly "
              "candles they hit about 7% of the time against a 16c mid on these six ladders (+6.99c a contract "
              "after fees, t 3.21, 11 losing of 86 close days: a lead under the scan's own bar, not a result). The "
              "bot sells that premium by buying NO at the ask and holding to the print; the other side is the "
              "longshot buyer. It is a short-tail book (wins 6 to 14c, loses about 85c), so nested rungs, "
              "correlated ladders and the whole open book are each capped. Wrong if after 20 settled close days "
              "the realised net per contract after fees is not above 0, OR 4 of any 10 consecutive settled close "
              "days lose, OR after 10 close days the fills average under 5 contracts a rung (the quote is not "
              "there in size).")
    PARAMS = {"h_lo": 0.5, "h_hi": 1.25, "watch_extra_h": 0.5, "max_spread": 0.05, "mid_lo": 0.10, "mid_hi": 0.25,
              "shrink": 0.55, "edge_min": 0.01, "px_cap": 0.93, "max_rungs": 2, "fill_frac": 0.5,
              "event_cap_usd": 150.0, "group_cap_usd": 200.0, "open_cap_usd": 450.0,
              "settle_lag_s": {"KXWTI": 14400.0}, "settle_lag_since": {"KXWTI": 1797636600.0}}
    BANDS = {"h_lo": [0.4, 0.6], "h_hi": [1.0, 1.5], "max_spread": [0.02, 0.05], "mid_hi": [0.20, 0.25],
             "shrink": [0.45, 0.70], "edge_min": [0.0, 0.03], "event_cap_usd": [0.0, 300.0],
             "group_cap_usd": [0.0, 400.0], "open_cap_usd": [0.0, 900.0], "fill_frac": [0.2, 0.5]}

    # EVOLVE-BLOCK-START
    GROUPS = {"KXWTI": "crude", "KXBRENTD": "crude", "KXAAAGASD": "fuel", "KXDIESELD": "fuel",
              "KXGOLDD": "metals", "KXSILVERD": "metals"}

    def settle_at(self, m):
        """The instant the rung's outcome is fixed: the record's own stamp, else the close less the series' lag."""
        st = m.get("st")
        if isinstance(st, (int, float)) and st > 0:
            return float(st)
        lag = (self.p.get("settle_lag_s") or {}).get(m.series) or 0.0
        since = (self.p.get("settle_lag_since") or {}).get(m.series) or 0.0
        return m.close - lag if lag and m.close >= since else m.close

    def in_cell(self, m):
        """The rung's YES mid when it is inside the cell (an 'above' rung, two-sided, tight, 10-25c), else None."""
        if ((m.get("strike") or {}).get("type")) != "greater":
            return None
        yb, ya = m.yb, m.ya
        if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
            return None
        if round(ya - yb, 4) > self.p.max_spread + 1e-9:
            return None
        mid = 0.5 * (yb + ya)
        return mid if self.p.mid_lo - 1e-9 <= mid < self.p.mid_hi - 1e-9 else None

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        blocked = lim.get("blocked")
        mult = min(1.0, lim.get("size_mult") or 1.0)           # a bonus never lifts the declared caps

        events = {}
        for m in ctx.markets:
            if m.series not in self.GROUPS or not m.close or m.close <= ctx.now:
                continue
            settle = self.settle_at(m)
            if settle <= ctx.now:
                continue                                        # decided already: nothing left to sell
            events.setdefault((settle, m.event, m.series), []).append(m)

        held_ev, held_grp, held_all = {}, {}, 0.0               # dollars already committed on NO rungs still open
        for tok, pos in ctx.positions.items():
            if not tok.endswith(":N") or pos.q <= 0:
                continue
            hm = ctx.get(tok)
            ev = (pos.get("mm") or {}).get("event") or (hm.event if hm is not None else None) \
                or tok[:-2].rsplit("-", 1)[0]
            grp = self.GROUPS.get(ev.split(":")[-1].split("-")[0])
            cost = pos.q * (pos.avg or 0.0)
            held_ev[ev] = held_ev.get(ev, 0.0) + cost
            if grp:
                held_grp[grp] = held_grp.get(grp, 0.0) + cost
            held_all += cost

        n_win = n_cell = n_buy = 0
        watch = []
        for (settle, ev, series), rungs in sorted(events.items(), key=lambda kv: kv[0]):
            h = (settle - ctx.now) / 3600.0
            if h < p.h_lo - 1e-9 or h > p.h_hi + p.watch_extra_h + 1e-9:
                continue
            cands = []
            for m in rungs:
                mid = self.in_cell(m)
                if mid is None:
                    continue
                no_ask = round(1.0 - m.yb, 4)
                p_yes = p.shrink * mid                          # fair P(YES), the SDK's convention for a NO buy too
                unit = ctx.cost_per(m.id, no_ask)               # the NO ask plus the taker fee: all of it is at risk
                edge = (1.0 - p_yes) - unit
                watch.append((-edge, m.id))
                if edge >= p.edge_min - 1e-9 and no_ask <= p.px_cap + 1e-9 and ctx.pos(m.token("N")) <= 0:
                    cands.append((-edge, m.id, m, mid, no_ask, p_yes, unit))
            if h > p.h_hi + 1e-9:
                continue                                        # watched only: depth arrives for the next tick
            n_win += 1
            n_cell += len(cands)
            cands.sort(key=lambda c: (c[0], c[1]))
            cands = cands[:int(p.max_rungs)]
            if not cands:
                continue
            if blocked:
                ctx.log(f"skip {ev[-16:]}: blocked {blocked}")
                continue
            grp = self.GROUPS[series]
            room = min(p.event_cap_usd * mult - held_ev.get(ev, 0.0),
                       p.group_cap_usd * mult - held_grp.get(grp, 0.0),
                       p.open_cap_usd * mult - held_all)
            if lim.get("subject_loss") is not None:
                room = min(room, lim.get("subject_loss") - held_ev.get(ev, 0.0))
            if room <= 0:
                ctx.log(f"skip {ev[-16:]}: a cap is full (event {held_ev.get(ev, 0.0):.0f}, "
                        f"{grp} {held_grp.get(grp, 0.0):.0f}, open {held_all:.0f})")
                continue
            share = room / len(cands)
            for _, _, m, mid, no_ask, p_yes, unit in cands:
                budget = min(share, max(0.0, ctx.cash))
                if lim.get("market_loss") is not None:
                    budget = min(budget, lim.get("market_loss"))
                shown = m.ybs or 0.0                             # a YES bid is the NO ask: its size is what can be taken
                qty = min(int(math.floor(budget / unit)) if unit > 0 else 0, int(math.floor(shown * p.fill_frac)))
                if qty < 1:
                    ctx.log(f"skip {m.id[-14:]} mid {mid:.3f} qty 0 (shown {shown:.0f}, budget {budget:.0f})")
                    continue
                ctx.buy(m.token("N"), qty, p_yes, limit=no_ask, tag=f"pool shoulder {series[2:]} {mid:.3f}")
                spent = qty * unit
                held_ev[ev] = held_ev.get(ev, 0.0) + spent
                held_grp[grp] = held_grp.get(grp, 0.0) + spent
                held_all += spent
                n_buy += 1
                ctx.log(f"NO {m.id[-14:]} x{qty} @ {no_ask:.2f} pYES {p_yes:.3f} mid {mid:.3f} h {h:.2f} {grp}")
        watch.sort()
        if watch:
            ctx.watch(*[w[1] for w in watch[:20]])
        ctx.log(f"pool events {len(events)} in-window {n_win} rungs-in-cell {n_cell} orders {n_buy} "
                f"open ${held_all:.0f}" + (f" blocked: {blocked}" if blocked else ""))
    # EVOLVE-BLOCK-END
