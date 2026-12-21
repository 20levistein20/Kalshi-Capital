"""Silver daily/weekly ladders priced off the silver perp's level and a trading-time vol that excludes the weekend."""
import math

from engine.sdk import Strategy, strike_prob, prob_above, kelly_binary, YEAR_S


class SilverLadderFair(Strategy):
    NAME = "Silver ladder vs perp, robust vol"
    POD = "P6"
    CADENCE = "slow"
    THESIS = ("Silver daily and weekly ladder rungs are priced by a few resting market makers and retail round-strike "
              "flow; the silver perp (same Pyth index, 1-2 bps book) gives the level and a trading-time vol from "
              "consecutive weekday hourly candles only. We buy a rung only when its edge survives vol x0.8 and x1.2, "
              "and refuse any fair more than 15c from the rung mid. The other side is the ladder's resting quotes "
              "and flow that do not re-price when silver's vol regime shifts. Wrong if, after 40 settled "
              "ladder trades, mean realised edge at fill is below +1c per contract or net P&L after fees is "
              "negative over 21 days.")
    PARAMS = {"edge_min": 0.04, "maker_edge": 0.03, "vol_bump": 0.2, "vol_blend": 0.5, "short_days": 7.0,
              "vol_lo": 0.15, "vol_hi": 1.2, "min_long": 120, "min_short": 40, "max_gap_c": 0.15,
              "edge_max": 0.12, "kelly_frac": 0.25, "event_cap": 500.0, "min_hours": 1.0, "max_days": 8.0,
              "max_perp_bps": 15.0, "max_basis_bps": 40.0, "exit_tol": 0.005, "px_lo": 0.05, "px_hi": 0.95,
              "maker_frac": 0.5, "hz_min_h": 12.0, "hz_min_n": 48}
    BANDS = {"edge_min": [0.03, 0.10], "maker_edge": [0.02, 0.08], "vol_bump": [0.1, 0.35],
             "vol_blend": [0.0, 1.0], "event_cap": [0.0, 800.0]}

    # EVOLVE-BLOCK-START
    SERIES = ("KXSILVERD", "KXSILVERW")
    PERP = "KXSILVERPERP"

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

    def vol_est(self, ctx):
        """(vol, n_long, n_short): annualised per trading hour from consecutive hourly steps only.
        Any step whose span touches the weekend closure is dropped under either timestamp convention."""
        s = ctx.perp_hist(self.PERP, field="mid", res="hourly", und=True)
        cut = ctx.now - self.p.short_days * 86400.0
        la = sa = 0.0
        ln = sn = 0
        for (t0, a), (t1, b) in zip(s, s[1:]):
            if abs((t1 - t0) - 3600.0) > 5.0 or not a or not b or a <= 0 or b <= 0:
                continue
            if self.closed_seconds(t0, t1 + 3600.0) > 0:
                continue
            r2 = math.log(b / a) ** 2
            la += r2
            ln += 1
            if t1 >= cut:
                sa += r2
                sn += 1
        if ln < self.p.min_long:
            return None, ln, sn
        v_long = math.sqrt(la / ln * 8760.0)
        v_short = math.sqrt(sa / sn * 8760.0) if sn >= self.p.min_short else v_long
        v = self.p.vol_blend * v_short + (1.0 - self.p.vol_blend) * v_long
        return min(self.p.vol_hi, max(self.p.vol_lo, v)), ln, sn

    def vol_h(self, ctx, hours):
        """Horizon-matched vol: log returns over `hours` consecutive trading hours (windows that touch the
        weekend closure are dropped), annualised per trading hour. None when fewer than hz_min_n windows."""
        s = ctx.perp_hist(self.PERP, field="mid", res="hourly", und=True)
        px = {int(t): v for t, v in s if v and v > 0}
        h = int(hours) * 3600
        acc, n = 0.0, 0
        for t0, a in px.items():
            b = px.get(t0 + h)
            if b is None or self.closed_seconds(t0, t0 + h + 3600.0) > 0:
                continue
            acc += math.log(b / a) ** 2
            n += 1
        if n < self.p.hz_min_n:
            return None
        return math.sqrt(acc / n / h * YEAR_S)

    def on_tick(self, ctx):
        q = ctx.perp(self.PERP)
        if not q or not q.get("open"):
            return
        if self.closed_seconds(ctx.now, ctx.now + 1.0) > 0:
            ctx.log("weekend closure: reference index stale, no orders")
            return
        b, a = q.get("bid"), q.get("ask")
        cs = q.get("cs") or 0.0
        ref = q.get("ref")
        if not (b and a and cs and ref) or (a - b) / ((a + b) / 2.0) * 1e4 > self.p.max_perp_bps:
            return
        if abs((a + b) / 2.0 - ref) / ref * 1e4 > self.p.max_basis_bps:
            ctx.log("perp mid vs ref basis too wide, skip")
            return
        spot = ref / cs
        vol, ln, sn = self.vol_est(ctx)
        if vol is None:
            ctx.log("vol history too short (%d steps)" % ln)
            return
        hz = {}
        sm = ctx.limits.size_mult if ctx.limits.size_mult else 1.0
        blocked = bool(ctx.limits.blocked)
        ladder = [m for m in ctx.markets if m.series in self.SERIES and m.close and m.strike]
        ev_cost = {}
        for tok, pos in ctx.positions.items():
            ev_cost[pos.ev] = ev_cost.get(pos.ev, 0.0) + pos.q * pos.avg
        rows, skipped = [], 0
        for m in ladder:
            trade_s = (m.close - ctx.now) - self.closed_seconds(ctx.now, m.close)
            if m.close - ctx.now > self.p.max_days * 86400 or trade_s <= 0:
                continue
            t_y = trade_s / YEAR_S
            vols = [vol]
            if trade_s >= self.p.hz_min_h * 3600.0:      # a second, horizon-matched estimate: both must agree
                hh = max(6, int(round(trade_s / 3600.0 / 6.0)) * 6)
                if hh not in hz:
                    hz[hh] = self.vol_h(ctx, hh)
                if hz[hh] is not None:
                    vols.append(min(self.p.vol_hi, max(self.p.vol_lo, hz[hh])))
            v_c = sum(vols) / len(vols)
            v_lo, v_hi = min(vols) * (1.0 - self.p.vol_bump), max(vols) * (1.0 + self.p.vol_bump)
            fp = lambda k, v: prob_above(spot, k, t_y, v)
            p0 = strike_prob(m, lambda k: fp(k, v_c))
            pl = strike_prob(m, lambda k: fp(k, v_lo))
            ph = strike_prob(m, lambda k: fp(k, v_hi))
            if p0 is None or pl is None or ph is None:
                continue
            if m.yb is None or m.ya is None:
                continue
            mid = (m.yb + m.ya) / 2.0
            if abs(p0 - mid) > self.p.max_gap_c:
                skipped += 1
                ctx.log("skip %s: fair %.2f vs mid %.2f gap over cap" % (m.id[-10:], p0, mid))
                continue
            rows.append((m, trade_s, p0, min(pl, ph, p0), max(pl, ph, p0)))

        # ---- exits first: sell when the bid already pays the fair value (edge gone)
        for m, trade_s, p0, p_lo, p_hi in rows:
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

        # ---- entries: the worst-case fair over vol x(1-bump) .. x(1+bump) must still clear cost
        n_el = 0
        for m, trade_s, p0, p_lo, p_hi in rows:
            if trade_s < self.p.min_hours * 3600.0:
                continue
            n_el += 1
            tick = m.tick or 0.01
            for side, ask, fair_c, fair_rep in (("Y", m.ya, p_lo, p0), ("N", m.na, 1.0 - p_hi, 1.0 - p0)):
                if ask is None or not (self.p.px_lo <= ask <= self.p.px_hi):
                    continue
                tok = m.token(side)
                cost = ctx.cost_per(m.id, ask)
                edge = fair_c - cost
                if edge > self.p.edge_max:
                    ctx.log("edge %.2f over cap on %s %s, skip" % (edge, m.id[-10:], side))
                    continue
                budget_ev = min(self.p.event_cap, 0.8 * (ctx.limits.subject_loss or self.p.event_cap)) * sm
                left_ev = budget_ev - ev_cost.get(m.event, 0.0)
                have = ctx.pos(tok) * cost
                cap = min(0.9 * (ctx.limits.market_loss or 1e9) * sm - have, left_ev,
                          kelly_binary(fair_c, cost) * self.p.kelly_frac * ctx.equity)
                if cap < cost:
                    continue
                if edge >= self.p.edge_min:
                    qty = int(cap / cost)
                    if qty >= 1:
                        ctx.buy(tok, qty, fair=p0, limit=ask, tag="rung cheap " + side)
                        ev_cost[m.event] = ev_cost.get(m.event, 0.0) + qty * cost
                    continue
                # maker bid at the robust fair less margin, never crossing the ask
                px = math.floor(min(fair_c - self.p.maker_edge, ask - tick) / tick + 1e-9) * tick
                px = round(px, 2)
                if px < self.p.px_lo:
                    continue
                mcost = ctx.cost_per(m.id, px, maker=True)
                if fair_c - mcost < self.p.maker_edge - 0.005:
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
        ctx.log("silver %.3f vol %.3f (n %d/%d) rungs %d elig %d skip %d" % (spot, vol, ln, sn, len(rows), n_el, skipped))
    # EVOLVE-BLOCK-END
