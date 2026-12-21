"""Mutant m1: vol from 7-day hourly candles (weekend excluded), +-30% band, daily ladder only. Gold daily ladder priced off the gold perp's level and realised vol (trading-time clock)."""
import math

from engine.sdk import Strategy, strike_prob, prob_above, kelly_binary, YEAR_S


class GoldLadderFair(Strategy):
    NAME = "Gold ladder vs perp"
    POD = "P6"
    CADENCE = "slow"
    THESIS = ("KXGOLDD/KXGOLDW rungs are priced by retail anchoring on round strikes and stale vol, while the gold "
              "perp (same Pyth index, 1-2 bps book) gives the level and a trading-time realised vol that price every "
              "rung as a lognormal. The other side is retail flow that buys the lottery rungs and sells the sure "
              "ones regardless of time left. Wrong if, after 60 settled ladder trades, mean realised edge at fill is "
              "below +1c per contract or net P&L after fees is negative over 21 days.")
    PARAMS = {"edge_min": 0.05, "maker_edge": 0.07, "vol_floor": 0.12, "vol_long": 0.15, "vol_blend": 0.5,
              "vol_bump": 0.30, "kelly_frac": 0.25, "event_cap": 500.0, "min_hours": 0.75, "max_days": 8.0,
              "max_perp_bps": 12.0, "exit_tol": 0.005, "px_lo": 0.04, "px_hi": 0.96, "maker_min_spread": 0.04,
              "maker_frac": 0.5}
    BANDS = {"edge_min": [0.03, 0.10], "event_cap": [0.0, 1200.0], "vol_blend": [0.0, 1.0]}

    # EVOLVE-BLOCK-START
    SERIES = ("KXGOLDD",)
    PERP = "KXGOLDPERP"

    @staticmethod
    def closed_seconds(a, b):
        """Seconds in [a, b] when the perp is shut for the weekend (Fri 22:00 to Sun 23:00 UTC)."""
        if b <= a:
            return 0.0
        wk = 7 * 86400.0
        mon0 = 4 * 86400.0                     # first Monday 00:00 UTC after the epoch
        w = math.floor((a - mon0) / wk) - 1
        total = 0.0
        for _ in range(60):
            s = mon0 + w * wk + 4 * 86400 + 22 * 3600
            e = mon0 + w * wk + 6 * 86400 + 23 * 3600
            if s >= b:
                break
            total += max(0.0, min(b, e) - max(a, s))
            w += 1
        return total

    def vol_est(self, ctx, q):
        """Annualised vol from 30 days of HOURLY candles: consecutive 1h steps only, weekend-closure steps dropped,
        last 7 days, blended with the long-run vol and floored. Returns None when history is too thin (stand aside)."""
        bars = ctx.perp_hist(self.PERP, field="mid", res="hourly", n=720, und=True)
        if not bars:
            return None
        t_end = bars[-1][0]
        acc, span = 0.0, 0.0
        for (t0, a), (t1, b) in zip(bars, bars[1:]):
            if t1 - t0 != 3600 or t1 < t_end - 7 * 86400 or not (a and b and a > 0 and b > 0):
                continue
            if self.closed_seconds(t0, t1) > 0:
                continue
            acc += math.log(b / a) ** 2
            span += 3600.0
        if span < 60 * 3600:
            return None
        rv = math.sqrt(acc / span * YEAR_S)
        return max(self.p.vol_floor, self.p.vol_blend * rv + (1.0 - self.p.vol_blend) * self.p.vol_long)

    def fair_p(self, spot, m, t_yrs, vol):
        return strike_prob(m, lambda k: prob_above(spot, k, t_yrs, vol))

    def on_tick(self, ctx):
        q = ctx.perp(self.PERP)
        if not q or not q.get("open"):
            return
        b, a = q.get("bid"), q.get("ask")
        cs = q.get("cs") or 0.0
        if not (b and a and cs) or (a - b) / ((a + b) / 2.0) * 1e4 > self.p.max_perp_bps:
            return
        spot = (q.get("ref") or (a + b) / 2.0) / cs
        vol = self.vol_est(ctx, q)
        if vol is None:
            ctx.log("gold vol: too little hourly history, standing aside")
            return
        v_lo, v_hi = vol * (1.0 - self.p.vol_bump), vol * (1.0 + self.p.vol_bump)
        sm = ctx.limits.size_mult if ctx.limits.size_mult else 1.0
        blocked = bool(ctx.limits.blocked)
        ladder = [m for m in ctx.markets if m.series in self.SERIES and m.close and m.strike]
        ev_cost = {}
        for tok, pos in ctx.positions.items():
            ev_cost[pos.ev] = ev_cost.get(pos.ev, 0.0) + pos.q * pos.avg
        rows = []
        for m in ladder:
            trade_s = (m.close - ctx.now) - self.closed_seconds(ctx.now, m.close)
            if m.close - ctx.now > self.p.max_days * 86400 or trade_s <= 0:
                continue
            t_y = trade_s / YEAR_S
            p0 = self.fair_p(spot, m, t_y, vol)
            if p0 is None:
                continue
            ps = [self.fair_p(spot, m, t_y, v) for v in (v_lo, v_hi)]
            rows.append((m, t_y, trade_s, p0, min(ps + [p0]), max(ps + [p0])))

        # ---- exits first: sell when the bid already pays the fair value (edge gone) or no time/data left
        for m, t_y, trade_s, p0, p_lo, p_hi in rows:
            for side in ("Y", "N"):
                tok = m.token(side)
                held = ctx.pos(tok)
                if held <= 0:
                    continue
                bid = m.bid(side)
                if bid is None or bid <= 0:
                    continue
                f_side = p0 if side == "Y" else 1.0 - p0
                fee_px = ctx.fee(m.id, bid, 100) / 100.0
                if bid - fee_px >= f_side - self.p.exit_tol:
                    ctx.sell(tok, held, tag="edge gone", fair=p0)
        if blocked:
            return

        # ---- entries
        edge_cap = {}
        for m, t_y, trade_s, p0, p_lo, p_hi in rows:
            if trade_s < self.p.min_hours * 3600.0:
                continue
            ya, na = m.ya, m.na
            tick = m.tick or 0.01
            for side, ask, fair_c, fair_rep in (("Y", ya, p_lo, p0), ("N", na, 1.0 - p_hi, 1.0 - p0)):
                if ask is None or not (self.p.px_lo <= ask <= self.p.px_hi):
                    continue
                tok = m.token(side)
                cost = ctx.cost_per(m.id, ask)
                edge = fair_c - cost
                budget_ev = min(self.p.event_cap, 0.8 * (ctx.limits.subject_loss or self.p.event_cap)) * sm
                left_ev = budget_ev - ev_cost.get(m.event, 0.0)
                have = ctx.pos(tok) * cost
                cap = min(0.9 * (ctx.limits.market_loss or 1e9) * sm - have, left_ev,
                          kelly_binary(fair_c, cost) * self.p.kelly_frac * ctx.equity)
                if cap < cost:
                    continue
                if edge >= self.p.edge_min:
                    qty = int(cap / cost)
                    p_yes = p0 if side == "Y" else p0
                    if qty >= 1:
                        ctx.buy(tok, qty, fair=p_yes, limit=ask, tag="rung cheap " + side)
                        ev_cost[m.event] = ev_cost.get(m.event, 0.0) + qty * cost
                    continue
                # maker bid inside a wide spread
                bid = m.bid(side)
                spread = (ask - bid) if bid is not None else None
                if spread is None or spread < self.p.maker_min_spread:
                    continue
                px = round(min(fair_c - self.p.maker_edge, ask - tick), 2)
                if bid is not None and px <= bid:
                    px = round(bid, 2) if bid + self.p.maker_edge <= fair_c else None
                if px is None or px < self.p.px_lo:
                    continue
                mcost = ctx.cost_per(m.id, px, maker=True)
                if fair_c - mcost < self.p.maker_edge - 0.01:
                    continue
                keep = [o for o in ctx.resting if o.inst == tok and abs(o.limit - px) < 0.005]
                for o in ctx.resting:
                    if o.inst == tok and o not in keep:
                        ctx.cancel(o.id)
                if keep:
                    continue
                qty = int(min(cap * self.p.maker_frac, left_ev) / mcost)
                if qty >= 1:
                    ctx.buy(tok, qty, fair=p0, limit=px, post_only=True, ttl=1, tag="maker bid " + side)
        ctx.log("gold %.1f vol %.3f rungs %d" % (spot, vol, len(rows)))
    # EVOLVE-BLOCK-END
