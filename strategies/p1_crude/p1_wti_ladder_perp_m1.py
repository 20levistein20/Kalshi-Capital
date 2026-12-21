"""WTI daily and weekly threshold ladders priced against the distribution implied by the WTI perp.

The KXWTI (daily) and KXWTIW (weekly) rungs are a lognormal terminal distribution of the ICE front-month
settle. The WTI perp gives the level (its reference index, a front-month index) and 30-min bars give a
realised vol that is floored and blended toward a long-run vol; a small vol-uncertainty mixture fattens the
tails. Rungs whose ask sits below fair by more than fee + margin are bought (taker, or a maker bid a tick
inside when the spread is wide); positions are sold once the market has come to fair, and the ladder's net
delta is partly hedged in the perp.
"""
import math

from engine.sdk import Strategy, prob_above, realized_vol, strike_prob, YEAR_S


class WtiLadderVsPerp(Strategy):
    NAME = "WTI ladder vs perp m1"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("Retail and casual takers set KXWTI/KXWTIW rungs off the last print and a round-number vol, "
              "while the WTI perp carries the live front-month level and its realised vol; I buy the side "
              "whose ask is below the perp-implied P(settle > K) by more than fee plus margin. The other "
              "side is stale or anchored quotes and longshot-loving flow. Wrong if, after 60 settled rung "
              "trades or 30 days, realised edge at settlement is below +1c per contract or the book is net negative "
              "after fees, or it has fewer than 10 fills in its first 14 days (then it is only a vol floor). Mutant m1 of P1-01: realised vol is measured in trading time only (closed-market "
              "bars and the reopen gap dropped), so the model no longer sells vol the market is right to charge for.")
    PARAMS = {"margin": 0.03, "maker_margin": 0.02, "rung_usd": 60.0, "event_usd": 180.0, "book_usd": 450.0,
              "vol_floor": 0.25, "vol_long": 0.32, "w_rv": 0.5, "vol_unc": 0.15, "bars_n": 96,
              "min_hours": 0.75, "max_gap": 0.30, "exit_buf": 0.01, "hedge_ratio": 0.5,
              "hedge_band_usd": 300.0, "hedge_max_usd": 800.0, "max_perp_spread_bps": 60.0,
              "max_basis": 0.01}
    BANDS = {"margin": [0.015, 0.08], "rung_usd": [0.0, 500.0], "hedge_ratio": [0.0, 1.0]}

    # EVOLVE-BLOCK-START
    PERP = "KXWTIFUTURE"
    SERIES = ("KXWTI", "KXWTIW")

    def level_vol(self, ctx):
        q = ctx.perp(self.PERP)
        if not q or not q.open or not q.cs:
            return None
        b, a = q.bid, q.ask
        if not (b and a) or a <= b:
            return None
        if (a - b) / ((a + b) / 2.0) * 1e4 > self.p.max_perp_spread_bps:
            return None
        mid = (a + b) / 2.0
        ref = q.ref or mid
        if abs(mid - ref) / ref > self.p.max_basis:
            return None
        spot = ref / q.cs
        bars = ctx.perp_hist(self.PERP, "ref", "bars", self.p.bars_n, True)
        # m1: realised vol in TRADING time. Closed-market bars repeat the last ref (zero return) but still count
        # as wall-clock span, and the reopen gap is booked as a 30-min move, so the parent read ~8% after a weekend
        # (ladders imply ~33%, perp 30-day realised ~43%). Skip flat steps and the step right after a flat run.
        acc, span, n_act, prev_flat = 0.0, 0.0, 0, False
        for (t0, a), (t1, b) in zip(bars, bars[1:]):
            if not (a and b and a > 0 and b > 0 and t1 > t0):
                continue
            if a == b:
                prev_flat = True
                continue
            if prev_flat:
                prev_flat = False
                continue
            acc += math.log(b / a) ** 2
            span += t1 - t0
            n_act += 1
        rv = math.sqrt(acc / span * YEAR_S) if n_act >= 12 and span > 0 else None
        base = self.p.vol_long if rv is None else self.p.w_rv * rv + (1 - self.p.w_rv) * self.p.vol_long
        return spot, max(self.p.vol_floor, base), q

    def p_above(self, spot, vol, t):
        u = self.p.vol_unc
        lo = lambda k: prob_above(spot, k, t, vol * (1 - u))   # noqa: E731
        hi = lambda k: prob_above(spot, k, t, vol * (1 + u))   # noqa: E731
        return lambda k: 0.5 * (lo(k) + hi(k))

    def fair_of(self, m, spot, vol, now):
        t = (m.close - now) / YEAR_S
        if t <= 0:
            return None, t
        p = strike_prob(m, self.p_above(spot, vol, t))
        if p is None:
            return None, t
        return min(0.99, max(0.01, p)), t

    def event_cost(self, ctx, event):
        tot = 0.0
        for tok, pp in ctx.positions.items():
            mk = ctx.get(tok)
            if mk is not None and (event is None or mk.event == event):
                tot += pp.q * pp.avg
        for o in ctx.resting:
            mk = ctx.get(o.inst)
            if o.side == "buy" and mk is not None and (event is None or mk.event == event):
                tot += o.qty * o.limit
        return tot

    def on_tick(self, ctx):
        lv = self.level_vol(ctx)
        if lv is None:
            return
        spot, vol, pq = lv
        mult = (ctx.limits.size_mult or 1.0) if ctx.limits else 1.0
        cap = ctx.limits.market_loss if ctx.limits and ctx.limits.market_loss else 0.005 * ctx.equity
        delta = 0.0
        mkts = [m for m in ctx.markets if m.series in self.SERIES and m.strike and m.strike.get("type") == "greater"]
        # exits first: sell what the market has already paid us for
        for m in mkts:
            fair, t = self.fair_of(m, spot, vol, ctx.now)
            if fair is None:
                continue
            for side, tok, bid in (("Y", m.token("Y"), m.yb), ("N", m.token("N"), m.nb)):
                q = ctx.pos(tok)
                if q <= 0:
                    continue
                v = fair if side == "Y" else 1.0 - fair
                if bid and bid >= v - self.p.exit_buf:
                    ctx.sell(tok, q, limit=max(0.01, bid - 0.02), tag="edge gone")
                    continue
                if t * 365.0 * 24.0 > 1.0:
                    sd = vol * math.sqrt(t)
                    d = (math.log(spot / m.strike["floor"]) - 0.5 * sd * sd) / sd
                    dens = math.exp(-0.5 * d * d) / math.sqrt(2.0 * math.pi) / (spot * sd)
                    delta += q * dens * (1.0 if side == "Y" else -1.0)
        # entries
        for m in sorted(mkts, key=lambda x: x.close):
            fair, t = self.fair_of(m, spot, vol, ctx.now)
            if fair is None or t * 365.0 * 24.0 < self.p.min_hours:
                continue
            if not (m.yb and m.ya and m.nb and m.na):
                continue
            mid = (m.yb + m.ya) / 2.0
            if abs(fair - mid) > self.p.max_gap:
                continue
            cands = []
            for side, px, pf in (("Y", m.ya, fair), ("N", m.na, 1.0 - fair)):
                edge = pf - ctx.cost_per(m.id, px, False)
                if edge >= self.p.margin:
                    cands.append((edge, side, px, pf, False))
                elif (m.ya - m.yb) >= 0.03:
                    mpx = round((m.yb if side == "Y" else m.nb) + 0.01, 2)
                    if mpx < px - 0.009:
                        medge = pf - ctx.cost_per(m.id, mpx, True)
                        if medge >= self.p.maker_margin:
                            cands.append((medge, side, mpx, pf, True))
            if not cands:
                continue
            edge, side, px, pf, maker = max(cands)
            tok = m.token(side)
            budget = min(self.p.rung_usd * mult, cap)
            room = min(self.p.event_usd * mult - self.event_cost(ctx, m.event),
                       self.p.book_usd * mult - self.event_cost(ctx, None))
            want = int(min(budget, room) / max(px, 0.02)) - int(ctx.pos(tok))
            if want < 1 or ctx.pos(m.token("N" if side == "Y" else "Y")) > 0:
                continue
            if maker:
                same = [o for o in ctx.resting if o.inst == tok and abs(o.limit - px) < 1e-9]
                if same:
                    continue
                ctx.cancel_all(m.id)
                ctx.buy(tok, want, fair, limit=px, post_only=True, ttl=2, tag="maker bid")
            else:
                ctx.buy(tok, want, fair, limit=px, tag="rung edge %.3f" % edge)
        # hedge the ladder delta in the perp (partial: the perp costs ~20 bps a round trip)
        if self.p.hedge_ratio > 0 and pq.cs:
            px_c = ctx.perp_mid(self.PERP)
            target = -delta * self.p.hedge_ratio / pq.cs
            cap_q = self.p.hedge_max_usd * mult / px_c
            target = max(-cap_q, min(cap_q, target))
            if abs(target - ctx.perp_pos(self.PERP)) * px_c >= self.p.hedge_band_usd or (abs(target) * px_c < 50 and ctx.perp_pos(self.PERP)):
                ctx.perp_target(self.PERP, target if abs(target) * px_c >= 50 else 0.0, fair=px_c, tag="delta hedge")
    # EVOLVE-BLOCK-END
