"""WTI daily threshold ladder priced against the distribution implied by the WTI perp (mutant m2: settle clock).

The KXWTI (daily) rungs are a lognormal terminal distribution of the ICE front-month DAILY SETTLEMENT PRICE,
which is fixed at 2:30 pm US Eastern; the market's `close` field is 4 hours later (the weekly series' close is
the settle itself). The WTI perp gives the level (its reference index, a front-month index) and 30-min bars give
a trading-time realised vol that is floored and blended toward a long-run vol; a small vol-uncertainty mixture
fattens the tails. Time to expiry is measured to the SETTLE, never to the close: no position is opened inside
`no_entry_min` minutes of the settle, and exits (and the hedge unwind) keep running after it until the market
closes. Rungs whose ask sits below fair by more than fee + margin are bought (taker, or a maker bid a tick inside
when the spread is wide); positions are sold once the market has come to fair, and the ladder's net delta is
partly hedged in the perp. Funnel counters are kept in ctx.memory every tick.
"""
import math

from engine.sdk import Strategy, prob_above, realized_vol, strike_prob, YEAR_S


class WtiLadderVsPerp(Strategy):
    NAME = "WTI ladder vs perp m2"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("Retail and casual takers set KXWTI rungs off the last print and a round-number vol, while the "
              "WTI perp carries the live front-month level and its trading-time realised vol; I buy the side "
              "whose ask is below the perp-implied P(settle > K) by more than fee plus margin, and never inside "
              "the last no_entry_min (default 90) minutes before the ICE daily settle. The other side is stale or anchored "
              "quotes and longshot-loving flow. Mutant m2 of P1-03: time to expiry runs to the SETTLE (2:30 pm "
              "US Eastern, 4 h before the market's close field) because the ladder freezes at the settle, so "
              "m1's edge was priced on 4 h of variance that did not exist. Wrong if, after 60 settled rung "
              "trades or 30 days, realised edge at settlement is below +1c per contract or the book is net "
              "negative after fees, or it has fewer than 10 fills in its first 14 days, or a daily ladder keeps "
              "moving after its settle (then the settle lag is wrong).")
    PARAMS = {"margin": 0.03, "maker_margin": 0.02, "rung_usd": 60.0, "event_usd": 180.0, "book_usd": 450.0,
              "vol_floor": 0.25, "vol_long": 0.32, "w_rv": 0.5, "vol_unc": 0.15, "bars_n": 96,
              "daily_settle_lag_s": 14400.0, "no_entry_min": 90.0, "max_gap": 0.30, "exit_buf": 0.01,
              "hedge_ratio": 0.5, "hedge_band_usd": 300.0, "hedge_max_usd": 800.0, "max_perp_spread_bps": 60.0,
              "max_basis": 0.01}
    BANDS = {"margin": [0.015, 0.08], "rung_usd": [0.0, 500.0], "hedge_ratio": [0.0, 1.0],
             "no_entry_min": [90.0, 360.0]}

    # EVOLVE-BLOCK-START
    PERP = "KXWTIFUTURE"
    SERIES = ("KXWTI", "KXWTIW")
    DAILY = "KXWTI"
    T_FLOOR = 60.0 / YEAR_S      # pricing floor (one minute) so a held rung can still be priced after its settle

    def bump(self, f, key, n=1):
        f[key] = f.get(key, 0) + n

    def settle_ts(self, m):
        # m2: the KXWTI daily resolves on the ICE front-month settle (2:30 pm US Eastern), 4 h before its close
        # field (18:30 ET); the weekly's close IS the settle. Both are Eastern-time anchored, so the lag is the
        # same in standard and daylight time. Rules text: "the daily settlement price for WTI crude oil".
        if not m.close:
            return None
        return m.close - (self.p.daily_settle_lag_s if m.series == self.DAILY else 0.0)

    def drop_bids(self, ctx, m, f):
        # a resting maker bid must not fill inside the no-entry window: pull it on the first tick that is inside it
        # (the floor of no_entry_min is the last hour plus one 30-minute tick, so that tick is still outside the hour)
        if any(o.side == "buy" and o.inst in (m.token("Y"), m.token("N")) for o in ctx.resting):
            ctx.cancel_all(m.id)
            self.bump(f, "bids_pulled")

    def level_vol(self, ctx, f):
        q = ctx.perp(self.PERP)
        if not q or not q.open or not q.cs:
            self.bump(f, "lv_perp")
            return None
        b, a = q.bid, q.ask
        if not (b and a) or a <= b:
            self.bump(f, "lv_quote")
            return None
        if (a - b) / ((a + b) / 2.0) * 1e4 > self.p.max_perp_spread_bps:
            self.bump(f, "lv_spread")
            return None
        mid = (a + b) / 2.0
        ref = q.ref or mid
        if abs(mid - ref) / ref > self.p.max_basis:
            self.bump(f, "lv_basis")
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
        self.bump(f, "vol_fallback" if rv is None else "vol_measured")
        base = self.p.vol_long if rv is None else self.p.w_rv * rv + (1 - self.p.w_rv) * self.p.vol_long
        return spot, max(self.p.vol_floor, base), q

    def p_above(self, spot, vol, t):
        u = self.p.vol_unc
        lo = lambda k: prob_above(spot, k, t, vol * (1 - u))   # noqa: E731
        hi = lambda k: prob_above(spot, k, t, vol * (1 + u))   # noqa: E731
        return lambda k: 0.5 * (lo(k) + hi(k))

    def fair_of(self, m, spot, vol, now):
        # t is years to the SETTLE and goes negative once it has passed; pricing uses max(t, T_FLOOR) so a held
        # rung still gets a (near-step) fair for exits after the settle, and nothing divides by zero.
        ts = self.settle_ts(m)
        if ts is None:
            return None, None
        t = (ts - now) / YEAR_S
        p = strike_prob(m, self.p_above(spot, vol, max(t, self.T_FLOOR)))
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

    def tally(self, ctx, f):
        # funnel counters: the last tick and the running total, small JSON, so a trader can see why it is idle
        nxt = f.pop("next_settle_min", None)
        mem = ctx.memory
        cum = mem.setdefault("cum", {})
        for k, v in f.items():
            cum[k] = cum.get(k, 0) + v
        mem["last"] = f
        mem["tick"] = ctx.tick
        mem["next_settle_min"] = nxt
        ctx.log("funnel seen %d guard %d post %d gap %d noedge %d cand %d orders %d exits %d next_settle_min %s" % (
            f.get("seen", 0), f.get("guard", 0), f.get("post_settle", 0), f.get("gap", 0), f.get("no_edge", 0),
            f.get("cand", 0), f.get("order_taker", 0) + f.get("order_maker", 0), f.get("exit_sells", 0), nxt))

    def on_tick(self, ctx):
        f = {"ticks": 1}
        try:
            self.step(ctx, f)
        finally:
            self.tally(ctx, f)

    def step(self, ctx, f):
        lv = self.level_vol(ctx, f)
        if lv is None:
            return
        spot, vol, pq = lv
        mult = (ctx.limits.size_mult or 1.0) if ctx.limits else 1.0
        cap = ctx.limits.market_loss if ctx.limits and ctx.limits.market_loss else 0.005 * ctx.equity
        delta = 0.0
        mkts = [m for m in ctx.markets if m.series in self.SERIES and m.strike and m.strike.get("type") == "greater"]
        self.bump(f, "mkts", len(mkts))
        # exits first: sell what the market has already paid us for
        for m in mkts:
            fair, t = self.fair_of(m, spot, vol, ctx.now)
            if fair is None:
                self.bump(f, "no_fair")
                continue
            for side, tok, bid in (("Y", m.token("Y"), m.yb), ("N", m.token("N"), m.nb)):
                q = ctx.pos(tok)
                if q <= 0:
                    continue
                self.bump(f, "held_post_settle" if t <= 0 else "held")
                v = fair if side == "Y" else 1.0 - fair
                if bid and bid >= v - self.p.exit_buf:
                    ctx.sell(tok, q, limit=max(0.01, bid - 0.02), tag="edge gone")
                    self.bump(f, "exit_sells")
                    if t <= 0:
                        self.bump(f, "exit_post_settle")
                    continue
                if t * 365.0 * 24.0 > 1.0:
                    sd = vol * math.sqrt(t)
                    d = (math.log(spot / m.strike["floor"]) - 0.5 * sd * sd) / sd
                    dens = math.exp(-0.5 * d * d) / math.sqrt(2.0 * math.pi) / (spot * sd)
                    delta += q * dens * (1.0 if side == "Y" else -1.0)
        # entries
        for m in sorted(mkts, key=lambda x: x.close):
            fair, t = self.fair_of(m, spot, vol, ctx.now)
            if fair is None:
                continue
            self.bump(f, "seen")
            if t <= 0:
                self.bump(f, "post_settle")
                self.drop_bids(ctx, m, f)
                continue
            mins = t * YEAR_S / 60.0
            if f.get("next_settle_min") is None or mins < f["next_settle_min"]:
                f["next_settle_min"] = int(mins)
            if mins < self.p.no_entry_min:
                self.bump(f, "guard")
                self.drop_bids(ctx, m, f)
                continue
            self.bump(f, "eligible")
            if not (m.yb and m.ya and m.nb and m.na):
                self.bump(f, "no_quote")
                continue
            mid = (m.yb + m.ya) / 2.0
            if abs(fair - mid) > self.p.max_gap:
                self.bump(f, "gap")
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
                self.bump(f, "no_edge")
                continue
            edge, side, px, pf, maker = max(cands)
            self.bump(f, "cand")
            tok = m.token(side)
            budget = min(self.p.rung_usd * mult, cap)
            room = min(self.p.event_usd * mult - self.event_cost(ctx, m.event),
                       self.p.book_usd * mult - self.event_cost(ctx, None))
            want = int(min(budget, room) / max(px, 0.02)) - int(ctx.pos(tok))
            if ctx.pos(m.token("N" if side == "Y" else "Y")) > 0:
                self.bump(f, "opposite_held")
                continue
            if want < 1:
                self.bump(f, "no_room")
                continue
            if maker:
                same = [o for o in ctx.resting if o.inst == tok and abs(o.limit - px) < 1e-9]
                if same:
                    self.bump(f, "maker_dup")
                    continue
                ctx.cancel_all(m.id)
                ctx.buy(tok, want, fair, limit=px, post_only=True, ttl=2, tag="maker bid")
                self.bump(f, "order_maker")
            else:
                ctx.buy(tok, want, fair, limit=px, tag="rung edge %.3f" % edge)
                self.bump(f, "order_taker")
        # hedge the ladder delta in the perp (partial: the perp costs ~20 bps a round trip)
        if self.p.hedge_ratio > 0 and pq.cs:
            px_c = ctx.perp_mid(self.PERP)
            target = -delta * self.p.hedge_ratio / pq.cs
            cap_q = self.p.hedge_max_usd * mult / px_c
            target = max(-cap_q, min(cap_q, target))
            if abs(target - ctx.perp_pos(self.PERP)) * px_c >= self.p.hedge_band_usd or (abs(target) * px_c < 50 and ctx.perp_pos(self.PERP)):
                ctx.perp_target(self.PERP, target if abs(target) * px_c >= 50 else 0.0, fair=px_c, tag="delta hedge")
                self.bump(f, "hedge_orders")
    # EVOLVE-BLOCK-END
