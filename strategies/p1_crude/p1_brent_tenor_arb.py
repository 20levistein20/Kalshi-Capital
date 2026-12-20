"""Brent daily and weekly ladders: perp-implied fair value plus a cross-tenor coherence scan.

KXBRENTD and KXBRENTW settle on the same Pyth Brent 1-minute close whenever their close times coincide, so
rungs with the same close are one random variable: YES at a lower strike plus NO at a higher (or equal)
strike always pays at least one dollar. When the two asks cost less than a dollar after fees that is locked
in. Outside that identity, rungs are priced from the Brent perp level and an EWMA vol, ranked by Kelly edge,
and the ladder delta is hedged with the Brent perp.
"""
import math

from engine.sdk import Strategy, prob_above, kelly_binary, strike_prob, YEAR_S


class BrentTenorArb(Strategy):
    NAME = "Brent ladders: perp fair + tenor arb"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("Brent daily and weekly ladders are quoted by different flow on the same Pyth close, so their "
              "rungs drift out of coherence, and both lag the Brent perp's live level and EWMA vol. I lock "
              "any YES-low plus NO-high pair costing under a dollar after fees, and buy rungs priced below "
              "the perp-implied probability. The other side is stale quotes from the sibling tenor and "
              "anchored retail. Wrong if, after 50 settled trades, arb legs ever lose, or model rungs show "
              "realised edge below +1c per contract.")
    PARAMS = {"arb_margin": 0.01, "arb_qty": 150, "margin": 0.035, "kelly_frac": 0.25, "rung_usd": 80.0, "book_usd": 600.0,
              "top_n": 3, "vol_floor": 0.25, "vol_long": 0.30, "w_ewma": 0.5, "ewma_hl": 16, "vol_unc": 0.15,
              "bars_n": 120, "min_hours": 0.75, "max_gap": 0.30, "exit_buf": 0.012, "hedge_ratio": 0.4,
              "hedge_band_usd": 300.0, "hedge_max_usd": 800.0, "max_perp_spread_bps": 80.0, "max_basis": 0.012}
    BANDS = {"margin": [0.02, 0.08], "rung_usd": [0.0, 500.0], "arb_margin": [0.005, 0.03]}

    # EVOLVE-BLOCK-START
    PERP = "KXBRENTFUTURE"
    SERIES = ("KXBRENTD", "KXBRENTW")

    def ewma_vol(self, ctx):
        bars = ctx.perp_hist(self.PERP, "ref", "bars", self.p.bars_n, True)
        lam = 0.5 ** (1.0 / self.p.ewma_hl)
        acc, wsum, n = 0.0, 0.0, 0
        for (t0, a), (t1, b) in zip(bars, bars[1:]):
            if a > 0 and b > 0 and t1 > t0:
                r2 = math.log(b / a) ** 2 / (t1 - t0) * YEAR_S
                acc = lam * acc + (1 - lam) * r2
                wsum = lam * wsum + (1 - lam)
                n += 1
        if n < 5 or wsum <= 0:
            return self.p.vol_long
        base = math.sqrt(acc / wsum)
        return max(self.p.vol_floor, self.p.w_ewma * base + (1 - self.p.w_ewma) * self.p.vol_long)

    def prob(self, spot, vol, k, t):
        u = self.p.vol_unc
        return 0.5 * (prob_above(spot, k, t, vol * (1 - u)) + prob_above(spot, k, t, vol * (1 + u)))

    def model_fair(self, m, spot, vol, now):
        t = max((m.close - now) / YEAR_S, 1e-6)
        return min(0.99, max(0.01, self.prob(spot, vol, m.strike["floor"], t)))

    def arb_scan(self, ctx, rungs, spot, vol):
        by_close = {}
        for m in rungs:
            by_close.setdefault(int(m.close // 120), []).append(m)
        done = set()
        for grp in by_close.values():
            for lo in grp:
                for hi in grp:
                    if lo.id == hi.id or lo.strike["floor"] > hi.strike["floor"]:
                        continue
                    if not (lo.ya and hi.na) or (lo.id, hi.id) in done:
                        continue
                    cost = ctx.cost_per(lo.id, lo.ya, False) + ctx.cost_per(hi.id, hi.na, False)
                    if 1.0 - cost < self.p.arb_margin:
                        continue
                    qty = int(min(self.p.arb_qty, 0.4 * (lo.yas or 0), 0.4 * (hi.nas or 0)))
                    if qty < 1:
                        continue
                    done.add((lo.id, hi.id))
                    ctx.buy(lo.token("Y"), qty, fair=self.model_fair(lo, spot, vol, ctx.now), limit=lo.ya, tag="arb yes-low")
                    ctx.buy(hi.token("N"), qty, fair=self.model_fair(hi, spot, vol, ctx.now), limit=hi.na, tag="arb no-high")
                    ctx.log("tenor arb %.3f" % (1.0 - cost))

    def on_tick(self, ctx):
        q = ctx.perp(self.PERP)
        if not q or not q.open or not q.cs or not (q.bid and q.ask) or q.ask <= q.bid:
            return
        mid = (q.bid + q.ask) / 2.0
        if (q.ask - q.bid) / mid * 1e4 > self.p.max_perp_spread_bps:
            return
        if q.ref and abs(mid - q.ref) / q.ref > self.p.max_basis:
            return
        spot = (q.ref or mid) / q.cs
        vol = self.ewma_vol(ctx)
        mult = (ctx.limits.size_mult or 1.0) if ctx.limits else 1.0
        rungs = [m for m in ctx.markets if m.series in self.SERIES and m.strike and m.strike.get("type") == "greater"
                 and m.strike.get("floor") and m.close and m.close > ctx.now]
        self.arb_scan(ctx, [m for m in rungs if (m.close - ctx.now) / 3600.0 >= 0.25], spot, vol)
        delta, ranked = 0.0, []
        for m in rungs:
            t = (m.close - ctx.now) / YEAR_S
            hours = t * 365.0 * 24.0
            k = m.strike["floor"]
            fair = min(0.99, max(0.01, self.prob(spot, vol, k, t)))
            for side, tok, bid, ask in (("Y", m.token("Y"), m.yb, m.ya), ("N", m.token("N"), m.nb, m.na)):
                held = ctx.pos(tok)
                pf = fair if side == "Y" else 1.0 - fair
                if held > 0:
                    if bid and bid >= pf - self.p.exit_buf:
                        ctx.sell(tok, held, limit=max(0.01, bid - 0.02), tag="converged")
                    elif hours > 1.0:
                        sd = vol * math.sqrt(t)
                        d = (math.log(spot / k) - 0.5 * sd * sd) / sd
                        dens = math.exp(-0.5 * d * d) / math.sqrt(2.0 * math.pi) / (spot * sd)
                        delta += held * dens * (1.0 if side == "Y" else -1.0)
                    continue
                if hours < self.p.min_hours or not ask or not (m.yb and m.ya):
                    continue
                if abs(fair - (m.yb + m.ya) / 2.0) > self.p.max_gap:
                    continue
                cost = ctx.cost_per(m.id, ask, False)
                edge = pf - cost
                if edge >= self.p.margin:
                    ranked.append((kelly_binary(pf, cost), edge, m, side, tok, ask, fair))
        ranked.sort(key=lambda r: -r[0])
        used = {}
        gross = sum(pp.q * pp.avg for pp in ctx.positions.values())
        for kf, edge, m, side, tok, ask, fair in ranked:
            if used.get(m.event, 0) >= self.p.top_n or ctx.pos(m.token("N" if side == "Y" else "Y")) > 0:
                continue
            usd = min(self.p.rung_usd * mult, self.p.kelly_frac * kf * ctx.equity, self.p.book_usd * mult - gross)
            qty = int(usd / max(ask, 0.02))
            if qty < 1:
                continue
            used[m.event] = used.get(m.event, 0) + 1
            gross += qty * ask
            ctx.buy(tok, qty, fair, limit=ask, tag="perp fair edge %.3f" % edge)
        if self.p.hedge_ratio > 0:
            target = -delta * self.p.hedge_ratio / q.cs
            cap_q = self.p.hedge_max_usd * mult / mid
            target = max(-cap_q, min(cap_q, target))
            have = ctx.perp_pos(self.PERP)
            small = abs(target) * mid < 50
            if abs(target - have) * mid >= self.p.hedge_band_usd or (small and have):
                ctx.perp_target(self.PERP, 0.0 if small else target, fair=mid, tag="delta hedge")
    # EVOLVE-BLOCK-END
