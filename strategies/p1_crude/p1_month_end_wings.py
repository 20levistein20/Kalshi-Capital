"""Month-end WTI and Brent ladders: buy the NO side of the over-priced right wing against a fat-tailed perp fair.

The month-end crude ladders (WTI daily-settle month-end book and the Brent month-end book) are the desk's most
liquid terminal ladders, and their right wing is bid by lottery-ticket and headline flow. The matching perps
give an independent level (reference index) and a jump-trimmed realised vol. Fair P(S_T > K) is a fat-tailed
mixture of lognormals with a roll-basis variance term; the bot buys NO on rungs well above spot only when the
NO ask plus fee is below the NO fair by a margin, exits when the market has paid it, cuts when spot closes in
on the strike, and partly hedges the ladder delta in the perp. It does nothing while the perp is closed.
"""
import math

from engine.sdk import Strategy, prob_above, realized_vol, strike_prob, YEAR_S


class MonthEndWings(Strategy):
    NAME = "Month-end crude wings"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("Month-end WTI and Brent right-wing rungs are bid by lottery-ticket and headline flow at implied "
              "vols far above what the perps realise, while market makers leave a wide ask; I buy the NO side "
              "of rungs well above spot when its ask plus fee is under the NO fair of a fat-tailed, "
              "roll-aware mixture built from the perp, never in a stale or closed perp. Wrong if the "
              "month-end settles beyond 1.5 sigma above a held strike with more than a quarter of the "
              "ladder risk on it and realised edge over three settled cycles is under +1c per contract, "
              "or if net P&L after fees is negative after three settled month-ends.")
    PARAMS = {"margin": 0.02, "maker_margin": 0.02, "max_edge": 0.08, "max_no_px": 0.93, "min_sigma": 0.6,
              "cut_sigma": 0.35, "exit_buf": 0.01, "rung_usd": 50.0, "event_usd": 150.0, "book_usd": 300.0,
              "vol_floor": 0.25, "vol_long": 0.32, "w_rv": 0.5, "hourly_n": 480, "bars_n": 336,
              "jump_z": 4.0, "min_obs": 48, "roll_unc": 0.006,
              "mix_w": [0.7, 0.2, 0.1], "mix_m": [1.0, 1.5, 2.2],
              "min_hours": 24.0, "max_days": 21.0, "maker_spread": 0.03, "maker_ttl": 3,
              "max_perp_spread_bps": 60.0, "max_basis": 0.008,
              "hedge_ratio": 0.3, "hedge_band_usd": 300.0, "hedge_max_usd": 600.0}
    BANDS = {"margin": [0.015, 0.06], "min_sigma": [0.5, 1.2], "rung_usd": [0.0, 150.0],
             "event_usd": [0.0, 400.0], "book_usd": [0.0, 800.0], "hedge_ratio": [0.0, 0.6],
             "w_rv": [0.0, 1.0], "roll_unc": [0.003, 0.015]}

    # EVOLVE-BLOCK-START
    PERPS = {"KXWTIDIRY": "KXWTIFUTURE", "KXBRENTMON": "KXBRENTFUTURE"}

    def clean_vol(self, series):
        """Annualised realised vol with jump returns (|r| > jump_z sigma, e.g. a contract roll) set to zero."""
        rv = realized_vol(series)
        if rv is None:
            return None
        out, level, prev = [], 1.0, None
        for t, v in series:
            if not v or v <= 0:
                continue
            if prev is None:
                out.append((t, level))
            elif t > prev[0]:
                r = math.log(v / prev[1])
                if abs(r) <= self.p.jump_z * rv * math.sqrt((t - prev[0]) / YEAR_S):
                    level *= math.exp(r)
                out.append((t, level))
            prev = (t, v)
        return realized_vol(out)

    def level_vol(self, ctx, perp):
        """(spot, vol, quote) from an open, tight, non-stale perp, else None."""
        q = ctx.perp(perp)
        if not q or not q.open or not q.cs:
            return None
        b, a = q.bid, q.ask
        if not (b and a) or a <= b:
            return None
        mid = (a + b) / 2.0
        if (a - b) / mid * 1e4 > self.p.max_perp_spread_bps:
            return None
        ref = q.ref
        if not ref or abs(mid - ref) / ref > self.p.max_basis:
            return None
        spot = ref / q.cs
        ser = ctx.perp_hist(perp, "ref", "hourly", self.p.hourly_n, True)
        rv = self.clean_vol(ser) if len(ser) >= self.p.min_obs else None
        if rv is None:
            bars = ctx.perp_hist(perp, "ref", "bars", self.p.bars_n, True)
            rv = self.clean_vol(bars) if len(bars) >= self.p.min_obs else None
        base = self.p.vol_long if rv is None else self.p.w_rv * rv + (1.0 - self.p.w_rv) * self.p.vol_long
        return spot, max(self.p.vol_floor, base), q

    def p_above(self, spot, k, t, vol):
        """Fat-tailed mixture P(S_T > K) with a roll-basis variance term added to every component."""
        tot = 0.0
        for w, mu in zip(self.p.mix_w, self.p.mix_m):
            v = math.sqrt((mu * vol) ** 2 + self.p.roll_unc ** 2 / t)
            pa = prob_above(spot, k, t, v)
            if pa is None:
                return None
            tot += w * pa
        return tot / sum(self.p.mix_w)

    def fair_of(self, m, spot, vol, now):
        t = (m.close - now) / YEAR_S
        if t <= 0:
            return None, t
        p = strike_prob(m, lambda k: self.p_above(spot, k, t, vol))
        if p is None:
            return None, t
        return min(0.99, max(0.01, p)), t

    def sig_dist(self, m, spot, vol, t):
        """Strike distance above spot in terminal sigmas (lognormal, vol only)."""
        sd = vol * math.sqrt(t)
        return (m.strike["floor"] - spot) / (spot * sd) if sd > 0 else 0.0

    def event_cost(self, ctx, event):
        tot = 0.0
        for tok, pp in ctx.positions.items():
            mk = ctx.get(tok)
            if mk is not None and mk.series in self.PERPS and (event is None or mk.event == event):
                tot += pp.q * pp.avg
        for o in ctx.resting:
            mk = ctx.get(o.inst)
            if o.side == "buy" and mk is not None and mk.series in self.PERPS and (event is None or mk.event == event):
                tot += o.qty * o.limit
        return tot

    def on_tick(self, ctx):
        mult = (ctx.limits.size_mult or 1.0) if ctx.limits else 1.0
        cap = ctx.limits.market_loss if ctx.limits and ctx.limits.market_loss else 0.005 * ctx.equity
        room = ctx.limits.room if ctx.limits and ctx.limits.room else None
        book_cap = self.p.book_usd * mult if room is None else min(self.p.book_usd * mult, 0.25 * room)
        for series, perp in self.PERPS.items():
            rungs = [m for m in ctx.markets if m.series == series and m.strike and m.strike.get("type") == "greater"
                     and m.strike.get("floor") and m.close and m.close > ctx.now]
            window = [m for m in rungs if self.p.min_hours <= (m.close - ctx.now) / 3600.0 <= self.p.max_days * 24.0]
            lv = self.level_vol(ctx, perp)
            if lv is None:
                ctx.log("%s: %d rungs, %d in window, perp closed/stale: idle" % (series, len(rungs), len(window)))
                continue
            spot, vol, pq = lv
            delta, elig, bought, quoted, capped, held_n = 0.0, 0, 0, 0, 0, 0
            for m in window:
                fair, t = self.fair_of(m, spot, vol, ctx.now)
                if fair is None:
                    continue
                k = m.strike["floor"]
                ntok = m.token("N")
                held = ctx.pos(ntok)
                nfair = 1.0 - fair
                dist = self.sig_dist(m, spot, vol, t)
                if held > 0:
                    held_n += 1
                    if m.nb and m.nb >= nfair - self.p.exit_buf:
                        ctx.sell(ntok, held, limit=max(0.01, m.nb - 0.02), tag="edge gone")
                        continue
                    if dist < self.p.cut_sigma:
                        if m.nb:
                            ctx.sell(ntok, held, limit=max(0.01, m.nb - 0.03), tag="cut %.2f sigma" % dist)
                        continue
                    h = max(0.01 * spot, 1e-6)
                    pa_hi = strike_prob(m, lambda kk: self.p_above(spot + h, kk, t, vol))
                    pa_lo = strike_prob(m, lambda kk: self.p_above(spot - h, kk, t, vol))
                    if pa_hi is not None and pa_lo is not None:
                        delta -= held * (pa_hi - pa_lo) / (2.0 * h)      # long NO = short the call
                if dist < self.p.min_sigma or not (m.nb and m.na and m.yb and m.ya):
                    continue
                elig += 1
                cost = ctx.cost_per(m.id, m.na, False)
                edge = nfair - cost
                if edge > self.p.max_edge:
                    capped += 1                      # an edge this large is a stale input or a model bug
                    continue
                cands = []
                if m.na <= self.p.max_no_px and edge >= self.p.margin:
                    cands.append((edge, m.na, False))
                if (m.ya - m.yb) >= self.p.maker_spread:
                    mpx = round(m.nb + 0.01, 2)
                    if mpx < m.na - 0.009 and mpx <= self.p.max_no_px:
                        medge = nfair - ctx.cost_per(m.id, mpx, True)
                        if medge >= self.p.maker_margin:
                            cands.append((medge, mpx, True))
                if not cands:
                    continue
                edge, px, maker = max(cands, key=lambda c: (not c[2], c[0]))
                if ctx.pos(m.token("Y")) > 0:
                    continue
                if held > 0 and not (m.nb and m.nb >= ctx.positions[ntok].avg):
                    continue                         # never average down: no adds to a rung under water
                budget = min(self.p.rung_usd * mult, cap)
                avail = min(self.p.event_usd * mult - self.event_cost(ctx, m.event),
                            book_cap - self.event_cost(ctx, None))
                want = int(min(budget, avail) / max(px, 0.02)) - int(held)
                if want < 1:
                    continue
                if maker:
                    if any(o.inst == ntok and abs(o.limit - px) < 1e-9 for o in ctx.resting):
                        continue
                    ctx.cancel_all(m.id)
                    ctx.buy(ntok, want, fair, limit=px, post_only=True, ttl=self.p.maker_ttl, tag="NO maker %.3f" % edge)
                    quoted += 1
                else:
                    ctx.buy(ntok, want, fair, limit=px, tag="NO wing %.3f" % edge)
                    bought += 1
            ctx.log("%s: window %d eligible %d bought %d quoted %d edge-capped %d held %d S=%.2f vol=%.2f" % (
                series, len(window), elig, bought, quoted, capped, held_n, spot, vol))
            # partial perp hedge of the short-call delta (never required)
            if self.p.hedge_ratio > 0 and pq.cs and pq.open:
                px_c = ctx.perp_mid(perp)
                have = ctx.perp_pos(perp)
                target = -delta * self.p.hedge_ratio / pq.cs
                cap_q = self.p.hedge_max_usd * mult / px_c
                target = max(-cap_q, min(cap_q, target))
                small = abs(target) * px_c < 50
                if abs(target - have) * px_c >= self.p.hedge_band_usd or (small and have):
                    ctx.perp_target(perp, 0.0 if small else target, fair=px_c, tag="delta hedge")
    # EVOLVE-BLOCK-END
