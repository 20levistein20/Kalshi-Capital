"""Natural gas daily ladders, last hours before the close: sell the overpriced shoulder rungs by buying NO.

In the final hours the ladder prices the remaining move with a width wider than the settlement feed (a Pyth
print) actually travels, and the buyers of the 'above' rungs priced 10-50c are takers treating them as cheap
lottery tickets. The bot buys NO on those rungs at the NO ask and holds to settlement. It takes no view of the
underlying level: P(YES) is a fixed shrink of the rung's own mid, so the only claim is that the shoulder mid
overstates the chance, measured on hourly candle closes (a lead, not yet a result on recorded frames).

Nested rungs on one close are one bet, so risk is capped per EVENT (a shared cost budget, at most a few rungs,
ranked by edge), never per rung. No exits (settlement is free), no averaging down, no look at settled results.
"""
import math

from engine.sdk import Strategy


class NatgasShoulderSell(Strategy):
    NAME = "Natgas shoulder NO seller"
    POD = "P3"
    CADENCE = "slow"
    THESIS = ("In the last two hours before a daily natural gas close the KXNATGASD ladder prices the remaining "
              "move wider than the Pyth print actually travels, and takers buy the 10-50c 'above' shoulder rungs "
              "as cheap lottery tickets, so those YES rungs hit far less often than their mid; buying NO and "
              "holding to settlement collects that premium, one capped bet per event, as a short-tail seller. "
              "Dailies are not listed every day, so the 5-day idle rule can bite and is accepted. Wrong if after "
              "20 settled events the realised net per contract after fees is not above 0, OR any single event's "
              "loss exceeds 3x the average event gain, OR the leave-one-out ladder-fit edge on its fills is not "
              "positive.")
    PARAMS = {"h_lo": 0.6, "h_hi": 1.6, "max_spread": 0.05, "mid_lo": 0.10, "mid_hi": 0.50,
              "shrink": 0.55, "edge_min": 0.04, "event_cap_usd": 150.0, "max_rungs": 3,
              "px_cap": 0.92, "fill_frac": 0.5, "watch_extra_h": 0.5}
    BANDS = {"h_lo": [0.4, 0.8], "h_hi": [1.2, 2.0], "max_spread": [0.02, 0.08],
             "shrink": [0.40, 0.80], "edge_min": [0.03, 0.10], "event_cap_usd": [0.0, 300.0]}

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        why = lim.get("blocked")
        by_event = {}
        for m in ctx.markets:
            if m.series == "KXNATGASD" and m.close and m.close > ctx.now:
                by_event.setdefault(m.event, []).append(m)

        held_cost = {}   # event -> cost already committed on NO rungs
        for tok, pos in ctx.positions.items():
            if tok.endswith(":N") and pos.q > 0:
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
                if not (p.mid_lo <= mid < p.mid_hi):
                    continue
                na = round(1.0 - yb, 4)            # the NO ask
                p_yes = p.shrink * mid            # P(YES) in the SDK convention, also for a NO buy
                fee = ctx.cost_per(m.id, na) - na
                edge = (1.0 - p_yes) - na - fee
                cands.append((edge, m, na, p_yes, fee))
                watch.append((edge, m.id))
            if h > p.h_hi:
                continue            # only watched, so depth and prints arrive for the next tick
            n_win += 1
            n_elig += len(cands)
            cands = [c for c in cands if c[0] >= p.edge_min and c[2] <= p.px_cap
                     and ctx.pos(c[1].token("N")) <= 0]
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
            for edge, m, na, p_yes, fee in cands:
                cost = na + fee
                budget = min(share, max(0.0, ctx.cash))
                if lim.get("market_loss"):
                    budget = min(budget, lim.market_loss)
                qty = int(math.floor(budget / cost))
                depth = m.nas or m.ybs or 0.0                # displayed size at the NO ask
                qty = min(qty, int(math.floor(depth * p.fill_frac)))
                if qty < 1:
                    ctx.log(f"skip {m.id[-12:]} mid {0.5 * (m.yb + m.ya):.2f} edge {edge:.3f} qty 0 (depth {depth:.0f})")
                    continue
                ctx.buy(m.token("N"), qty, p_yes, limit=na, tag=f"shoulder {edge:.3f}")
                n_buy += 1
                ctx.log(f"NO {m.id[-12:]} x{qty} @ {na:.2f} pYES {p_yes:.3f} edge {edge:.3f} h {h:.2f}")
        watch.sort(key=lambda w: -w[0])
        if watch:
            ctx.watch(*[w[1] for w in watch[:20]])
        ctx.log(f"events {len(by_event)} in-window {n_win} eligible {n_elig} pass {n_pass} orders {n_buy}"
                + (f" blocked: {why}" if why else ""))
    # EVOLVE-BLOCK-END
