"""Eight daily ladders, the last two hours: buy NO on the deep longshot rungs, one rung an event, a tail bet.

A declared mutant of the fund's own p8_daily_shoulder_pool (same engine skeleton, same caps logic), moved to the
cell HO-FUND-003 confirmed out of sample (research/holdout/results/HO-FUND-003.md, CONFIRMED +2.03c a close day, t 7.72
on 146 hold-out close days, 10 losing, worst -21.3c): rungs with a YES mid UNDER 10c on a quote at most 5c wide, inside
the last 2 h before the outcome is fixed, on KXWTI, KXBRENTD, KXNATGASD, KXGOLDD, KXSILVERD, KXCOPPERD, KXAAAGASD and
KXDIESELD together. The file is housed in the P8 folder only because the gate wants a desk folder; it belongs to no
desk and is registered as a FUND forward-board row (FW-FUND-002): nobody seats it, the eight series have eight owners.

What changes against the parent, and nothing else: the band (YES mid under 10c, not 10-25c); the window (0.5 to 2.0 h
to the settle, the claim holds at 1, 2 and 3 h alike); natural gas and copper are in the pool; ONE rung an event (the
best edge) and never a second buy in an event already held; the fair is a fixed shrink of the rung's mid (0.35: the
hit rate was 0 to 2% against a 3 to 4c mid); the caps are sized by the WORST event (about -95c a contract against a
+2c mean), not by the mean: an event cap of $100, a correlated-group cap of $150, everything open $300. It takes no
view of any price, no exits, no adding, no read of settled results, no perp.
"""
import math

from engine.sdk import Strategy


class DailyDeepFavouriteNo(Strategy):
    NAME = "Pooled daily deep-favourite NO"
    POD = "P8"
    CADENCE = "slow"
    THESIS = ("On a daily commodity ladder in the last two hours before its outcome is fixed, a rung priced under "
              "10c for YES is still a little overpriced: retail takers pay 3 to 4c for a one-in-a-hundred finish, "
              "and the other side of our NO buy is that longshot buyer. Pooled over eight ladders (crude, Brent, "
              "natural gas, gold, silver, copper, AAA gasoline, diesel) buying NO at 90c or more and holding to the "
              "print earned +2.03c a contract after the taker fee, t 7.72 on 146 hold-out close days (HO-FUND-003, "
              "CONFIRMED on quotes and outcomes; +1.68c, t 3.64 in sample). It is one fat-tailed bet, a win of 1 to "
              "5c against a loss of 90 to 99c, so one rung an event and every cap is set by the worst event, not the "
              "mean. Wrong if after 20 forward close days with a bet the mean per close day is not above 0, OR 4 "
              "of any 10 consecutive close days lose, OR after 10 close days the fills average under 5 contracts a "
              "rung (the quote is not there in size).")
    PARAMS = {"h_lo": 0.5, "h_hi": 2.0, "watch_extra_h": 0.5, "max_spread": 0.05, "mid_lo": 0.0, "mid_hi": 0.10,
              "shrink": 0.35, "edge_min": 0.005, "px_cap": 0.99, "max_rungs": 1, "fill_frac": 0.5,
              "event_cap_usd": 100.0, "group_cap_usd": 150.0, "open_cap_usd": 300.0,
              "settle_lag_s": {"KXWTI": 14400.0}, "settle_lag_since": {"KXWTI": 1797636600.0}}
    BANDS = {"h_lo": [0.25, 0.75], "h_hi": [1.5, 3.0], "max_spread": [0.02, 0.05], "mid_hi": [0.08, 0.10],
             "shrink": [0.25, 0.60], "edge_min": [0.0, 0.02], "event_cap_usd": [0.0, 200.0],
             "group_cap_usd": [0.0, 300.0], "open_cap_usd": [0.0, 600.0], "fill_frac": [0.2, 0.5]}

    # EVOLVE-BLOCK-START
    GROUPS = {"KXWTI": "crude", "KXBRENTD": "crude", "KXNATGASD": "gas", "KXAAAGASD": "fuel", "KXDIESELD": "fuel",
              "KXGOLDD": "metals", "KXSILVERD": "metals", "KXCOPPERD": "metals"}

    def settle_at(self, m):
        """The instant the rung's outcome is fixed: the record's own stamp, else the close less the series' lag."""
        st = m.get("st")
        if isinstance(st, (int, float)) and st > 0:
            return float(st)
        lag = (self.p.get("settle_lag_s") or {}).get(m.series) or 0.0
        since = (self.p.get("settle_lag_since") or {}).get(m.series) or 0.0
        return m.close - lag if lag and m.close >= since else m.close

    def in_cell(self, m):
        """The rung's YES mid when it is inside the cell (an 'above' rung, two-sided, tight, under 10c), else None."""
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
            if held_ev.get(ev, 0.0) > 0.0:
                continue                                        # one bet an event: a rung of it is already held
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
                ctx.buy(m.token("N"), qty, p_yes, limit=no_ask, tag=f"deep fav {series[2:]} {mid:.3f}")
                spent = qty * unit
                held_ev[ev] = held_ev.get(ev, 0.0) + spent
                held_grp[grp] = held_grp.get(grp, 0.0) + spent
                held_all += spent
                n_buy += 1
                ctx.log(f"NO {m.id[-14:]} x{qty} @ {no_ask:.2f} pYES {p_yes:.3f} mid {mid:.3f} h {h:.2f} {grp}")
        watch.sort()
        if watch:
            ctx.watch(*[w[1] for w in watch[:20]])
        ctx.log(f"deep-fav events {len(events)} in-window {n_win} rungs-in-cell {n_cell} orders {n_buy} "
                f"open ${held_all:.0f}" + (f" blocked: {blocked}" if blocked else ""))
    # EVOLVE-BLOCK-END
