"""Copper ladders priced at the ladder's own centre and a horizon-matched perp vol, bought only on agreement.

Each daily / weekly copper rung is priced two ways from information the rung's own quote does not touch:
the leave-one-out ladder fair (a centre and vol fitted to the OTHER rungs of the same event) and a model fair
at that same fitted centre with the copper index's realised vol over a window matched to the time to close.
The order's fair is the less favourable of the two over a vol and centre band, so a rung is bought only when
the ladder's own curve and the perp's current vol both say it is cheap by more than ask plus the exact fee plus
a margin. It will usually do nothing; that is the price of not trading a vol disagreement.
"""
import math

from engine.sdk import Strategy, strike_prob, YEAR_S


class CopperHorizonFair(Strategy):
    NAME = "Copper horizon-vol ladder fair"
    POD = "P7"
    CADENCE = "slow"
    THESIS = ("Thin copper ladders imply a vol that falls toward the close and tracks the copper index's realised "
              "vol over a window equal to the time left, while a rung quoted off its own ladder's smooth curve is "
              "left behind by slow re-quoting. We price each rung at the centre and vol fitted to the OTHER rungs "
              "and at a horizon-matched perp vol, take the less favourable fair over a band, and buy only when it "
              "beats ask plus exact fee by a margin. Wrong if, after 10 fresh closes, the horizon vol does not beat "
              "the ladder's own leave-one-out vol on log loss by 0.005, or net P&L after fees is negative over 10 "
              "entries on 6 closes.")
    PARAMS = {"min_edge": 0.03, "maker_edge": 0.03, "exit_margin": 0.01, "refuse_ratio": 1.0,
              "vol_band": 0.15, "vol_bound": 0.25, "centre_band_bp": 2.0, "vol_prior_bars": 6.0,
              "short_min_h": 1.5, "short_max_h": 24.0, "long_bars": 96, "min_long_bars": 24,
              "fit_min_rungs": 4, "fit_max_spread": 0.05, "fit_p_lo": 0.04, "fit_p_hi": 0.96,
              "fit_delta_bp": 60, "fit_max_rms": 0.03, "p_lo": 0.06, "p_hi": 0.94, "max_trade_spread": 0.08,
              "min_h": 0.5, "max_h": 120.0, "max_ref_age_s": 900.0, "max_basis": 0.015,
              "risk": 100.0, "close_risk": 250.0, "max_qty": 300, "ttl": 2}
    BANDS = {"min_edge": [0.02, 0.08], "maker_edge": [0.02, 0.08], "exit_margin": [0.0, 0.05],
             "vol_band": [0.05, 0.30], "vol_bound": [0.10, 0.50], "centre_band_bp": [0.0, 6.0],
             "vol_prior_bars": [0.0, 12.0], "risk": [0.0, 200.0], "close_risk": [0.0, 500.0]}

    PERP = "KXCOPPERPERP"
    SERIES = ("KXCOPPERD", "KXCOPPERW")
    ROUND = 0.005          # a 2-dp settle strictly above K is at least K + one half cent
    VGRID = [0.08 + 0.02 * i for i in range(27)]

    # EVOLVE-BLOCK-START
    # ---- clock helpers -------------------------------------------------------------------------
    @staticmethod
    def cdf(x):
        return 0.5 * (1.0 + math.erf(x / 1.4142135623730951))

    @staticmethod
    def maintenance(now):
        """Thursday 07:55Z-10:10Z: every perp book freezes wide while open reads 1; ladders go dead."""
        day = int(now // 86400)
        if (day + 3) % 7 != 3:
            return False
        sec = now - day * 86400
        return 7 * 3600 + 55 * 60 <= sec < 10 * 3600 + 10 * 60

    @staticmethod
    def closed_hours(a, b):
        """Hours of the weekly closure (Fri 22:00Z to Sun 23:00Z) inside [a, b]."""
        week, mon = 7 * 86400.0, -3 * 86400.0           # 1969-12-29 00:00Z was a Monday
        k0 = int(math.floor((a - mon) / week))
        tot = 0.0
        for k in range(k0, k0 + 60):
            s = mon + k * week + 4 * 86400 + 22 * 3600
            if s >= b:
                break
            e = mon + k * week + 6 * 86400 + 23 * 3600
            tot += max(0.0, min(e, b) - max(s, a))
        return tot / 3600.0

    def trading_hours(self, now, close):
        return (close - now) / 3600.0 - self.closed_hours(now, close)

    # ---- the perp: level and horizon vol --------------------------------------------------------
    def perp_ref(self, ctx):
        """The index level per unit, or None when the perp is closed, stale, frozen or off its index."""
        q = ctx.perp(self.PERP)
        if not q or not q.open or not q.ref:
            return None
        age = ctx.perp_ref_age(self.PERP)
        if age is not None and age > self.p.max_ref_age_s:
            return None
        bid, ask, ref = q.bid, q.ask, q.ref
        if bid and ask and abs((bid + ask) / 2.0 - ref) / ref > self.p.max_basis:
            return None
        flag = ctx.perp_hist(self.PERP, "stale", "bars", n=1)
        if flag and flag[-1][1]:
            return None
        return ref / (q.cs or 1.0)

    def horizon_vol(self, ctx, hours):
        """Index vol over a window matched to `hours` of trading, shrunk to a long window by a precision weight."""
        p = self.p
        n_long = len(ctx.perp_hist(self.PERP, "ref", "bars", n=int(p.long_bars), open_only=True))
        if n_long < p.min_long_bars:
            return None
        v_l = ctx.perp_realized_vol(self.PERP, int(p.long_bars), field="ref")
        if not v_l:
            return None
        n_s = max(4, int(round(2.0 * min(max(hours, p.short_min_h), p.short_max_h))) + 1)
        v_s = ctx.perp_realized_vol(self.PERP, n_s, field="ref")
        if not v_s:
            return v_l
        k, w = p.vol_prior_bars, float(n_s - 1)
        return math.sqrt((w * v_s * v_s + k * v_l * v_l) / (w + k))

    # ---- the ladder fit (leave one out) ---------------------------------------------------------
    def rungs(self, markets):
        """Fit rows (id, effective strike, mid) for the quotable rungs of one event."""
        p, rows = self.p, []
        for m in markets:
            s = m.strike or {}
            if s.get("type") != "greater" or s.get("floor") is None:
                continue
            if m.yb is None or m.ya is None or (m.ybs or 0) < 1 or (m.yas or 0) < 1:
                continue
            if m.ya - m.yb > p.fit_max_spread + 1e-9:
                continue
            mid = (m.yb + m.ya) / 2.0
            if p.fit_p_lo <= mid <= p.fit_p_hi:
                rows.append((m.id, s["floor"] + self.ROUND, mid))
        return rows

    def table(self, rows, ref, t):
        """Squared price error of every (offset bp, vol) cell against every rung's mid, once per event."""
        sq = math.sqrt(t)
        dmax = int(self.p.fit_delta_bp)
        cells = [(d, v) for d in range(-dmax, dmax + 1, 4) for v in self.VGRID]
        err, tot = {}, [0.0] * len(cells)
        for rid, k, mid in rows:
            base = math.log(ref / k)
            e = []
            for d, v in cells:
                sd = v * sq
                e.append((self.cdf((base + d * 1e-4 - 0.5 * sd * sd) / sd) - mid) ** 2)
            err[rid] = e
            tot = [a + b for a, b in zip(tot, e)]
        return cells, err, tot

    def loo_fit(self, rid, rows, ref, t, table):
        """(offset_bp, vol, rms) fitted to every rung except `rid`, or None (too few rungs, grid edge, bad rms)."""
        p = self.p
        cells, err, tot = table
        rest = [r for r in rows if r[0] != rid]
        if len(rest) < p.fit_min_rungs:
            return None
        e = err.get(rid)
        scores = tot if e is None else [a - b for a, b in zip(tot, e)]
        i = min(range(len(cells)), key=lambda j: scores[j])
        d0, v0 = cells[i]
        if abs(d0) >= p.fit_delta_bp or v0 <= self.VGRID[0] + 1e-9 or v0 >= self.VGRID[-1] - 1e-9:
            return None
        sq, best = math.sqrt(t), None
        for dd in range(-4, 5):
            for dv in range(-4, 5):
                d, v = d0 + dd, v0 + 0.005 * dv
                sd = v * sq
                sse = 0.0
                for _, k, mid in rest:
                    sse += (self.cdf((math.log(ref / k) + d * 1e-4 - 0.5 * sd * sd) / sd) - mid) ** 2
                if best is None or sse < best[0]:
                    best = (sse, d, v)
        rms = math.sqrt(best[0] / len(rest))
        if rms > p.fit_max_rms:
            return None
        return best[1], best[2], rms

    # ---- fairs ----------------------------------------------------------------------------------
    def p_yes(self, m, ref, off_bp, vol, t):
        centre = ref * math.exp(off_bp * 1e-4)
        return strike_prob(m, lambda k: self.pa(centre, k + self.ROUND, t, vol))

    def pa(self, centre, k, t, vol):
        sd = vol * math.sqrt(t)
        return self.cdf((math.log(centre / k) - 0.5 * sd * sd) / sd)

    def assess(self, m, ref, t, fit, hv):
        """(p_min, p_max, p_ladder, v_ladder, v_used): min / max P(YES) over the model grid (vol_used x vol band,
        centre +- band) and the ladder's own grid (fitted vol x band, same centres). Not monotone in vol, so both
        extremes are taken over the evaluated points."""
        p = self.p
        off, v_l, _ = fit
        v_used = min(max(hv, v_l * (1 - p.vol_bound)), v_l * (1 + p.vol_bound))
        pts = []
        for v0 in (v_used, v_l):
            for dv in (-p.vol_band, 0.0, p.vol_band):
                for dc in (-p.centre_band_bp, 0.0, p.centre_band_bp):
                    q = self.p_yes(m, ref, off + dc, v0 * (1 + dv), t)
                    if q is None:
                        return None
                    pts.append(q)
        p_ladder = self.p_yes(m, ref, off, v_l, t)
        return min(pts), max(pts), p_ladder, v_l, v_used

    # ---- exposure ---------------------------------------------------------------------------------
    def close_cost(self, ctx, close, skip_mid=None):
        """Dollars at risk on everything that settles on one close (daily + weekly, every strike, held and resting)."""
        tot = 0.0
        for tok, pos in ctx.positions.items():
            m = ctx.get(tok)
            if m is not None and m.close == close and m.series in self.SERIES and pos.q > 0:
                tot += pos.q * (pos.avg or 0.0)
        for o in ctx.resting:
            m = ctx.get(o.inst)
            if o.side == "buy" and m is not None and m.close == close and m.id != skip_mid:
                tot += (o.qty or 0.0) * (o.limit or 0.0)
        return tot

    def count(self, ctx, key, n=1):
        d = ctx.memory.setdefault("fn", {})
        d[key] = d.get(key, 0) + n

    # ---- the tick ---------------------------------------------------------------------------------
    def on_tick(self, ctx):
        p, lim = self.p, ctx.limits
        mine = [m for m in ctx.markets if m.series in self.SERIES and m.close and m.close > ctx.now]
        ref = None if self.maintenance(ctx.now) else self.perp_ref(ctx)
        if ref is None or lim.get("blocked"):
            self.count(ctx, "skip_perp")
            for m in mine:
                ctx.cancel_all(m.id)             # no stale resting quote while the perp or ladder is not trustworthy
            return
        self.count(ctx, "ticks")
        mult = lim.get("size_mult") or 1.0
        events = {}
        for m in mine:
            events.setdefault(m.event, []).append(m)
        for ev, ms in events.items():
            close = ms[0].close
            h = self.trading_hours(ctx.now, close)
            if h < p.min_h or h > p.max_h:
                continue
            t = h / (365.0 * 24.0)
            hv = self.horizon_vol(ctx, h)
            rows = self.rungs(ms)
            if hv is None or len(rows) < p.fit_min_rungs + 1:
                self.count(ctx, "no_fit_inputs")
                for m in ms:
                    ctx.cancel_all(m.id)
                continue
            table = self.table(rows, ref, t)
            for m in ms:
                self.rung(ctx, m, rows, ref, t, hv, table, mult, close)

    def rung(self, ctx, m, rows, ref, t, hv, table, mult, close):
        p, lim = self.p, ctx.limits
        held = {"Y": ctx.pos(m.token("Y")) or 0.0, "N": ctx.pos(m.token("N")) or 0.0}
        s = m.strike or {}
        if s.get("type") != "greater" or s.get("floor") is None or m.yb is None or m.ya is None:
            return
        k = s["floor"] + self.ROUND
        fit = self.loo_fit(m.id, rows, ref, t, table)
        if fit is None:
            self.count(ctx, "no_fit")
            ctx.cancel_all(m.id)
            return
        # interpolation only: the other rungs must bracket this strike
        others = sorted(r[1] for r in rows if r[0] != m.id)
        if not (others[0] <= k <= others[-1]):
            self.count(ctx, "extrapolated")
            ctx.cancel_all(m.id)
            return
        a = self.assess(m, ref, t, fit, hv)
        if a is None:
            return
        p_min, p_max, p_ladder, v_l, v_used = a
        self.count(ctx, "assessed")
        # exit first: hold to settlement unless the bid beats the conservative fair of the held side by the fee and a margin
        for side, ptok in (("Y", p_min), ("N", 1.0 - p_max)):
            q = held[side]
            bid = m.yb if side == "Y" else m.nb
            if q > 0 and bid:
                fee = ctx.fee(m.id, bid, q, False) / q
                if bid - fee - ptok >= p.exit_margin:
                    ctx.sell(m.token(side), q, limit=bid, tag="bid beats conservative fair")
                    ctx.cancel_all(m.id)
                    self.count(ctx, "exits")
                    return
        if not (p.p_lo <= p_ladder <= p.p_hi) or m.ya - m.yb > p.max_trade_spread + 1e-9:
            ctx.cancel_all(m.id)
            return
        if lim.get("market_loss") is not None and lim.get("market_loss") <= 0:
            return
        risk = p.risk * mult
        room_close = p.close_risk * mult - self.close_cost(ctx, close, skip_mid=m.id)
        caps = [x for x in (lim.get("market_loss"), lim.get("subject_loss")) if x]
        cap = min(caps) if caps else 1e9
        tick = m.tick or 0.01
        mem = ctx.memory.setdefault("fn", {})
        takers, makers = [], []
        for side, fair_side, ask, bid in (("Y", p_min, m.ya, m.yb), ("N", 1.0 - p_max, m.na, m.nb)):
            if ask is None or bid is None or held["N" if side == "Y" else "Y"] > 0:
                continue
            claimed = fair_side - ctx.cost_per(m.id, ask)
            mem["best_edge"] = max(mem.get("best_edge", -1.0), round(claimed, 4))
            if claimed >= p.min_edge:
                if v_l - hv > claimed * p.refuse_ratio:
                    self.count(ctx, "refused_vol")        # (d) the model's vol is under the ladder's by more than the edge
                else:
                    takers.append((claimed, side, fair_side, ask))
                    continue
            px = round(bid + tick, 4)                     # post-only bid: the same conservative fair, never looser
            if px < ask - 1e-9 and ask - bid >= 2 * tick - 1e-9:
                me = fair_side - ctx.cost_per(m.id, px, maker=True)
                if me >= p.maker_edge:
                    if v_l - hv > me * p.refuse_ratio:
                        self.count(ctx, "refused_vol")
                    else:
                        makers.append((me, side, fair_side, px))
        self.count(ctx, "taker_ok", len(takers))
        if takers:
            claimed, side, fair_side, ask = max(takers)
            tok = m.token(side)
            have = held[side] * ask
            room = min(risk - have, room_close, cap - have)
            qty = int(min(room / ask, p.max_qty)) if room > 0 else 0
            while qty >= 1 and fair_side - (ask + ctx.fee(m.id, ask, qty, False) / qty) < p.min_edge:
                qty = qty // 2                            # the exact fee at this size must still clear the margin
            if qty >= 1:
                ctx.buy(tok, qty, fair=fair_side if side == "Y" else 1.0 - fair_side, limit=ask,
                        tag="agree: model and ladder both above ask + fee")
                ctx.cancel_all(m.id)
                self.count(ctx, "taker")
                return
        if makers:
            me, side, fair_side, px = max(makers)
            tok = m.token(side)
            if any(o.inst == tok and abs((o.limit or 0.0) - px) < 1e-9 for o in ctx.resting):
                return
            ctx.cancel_all(m.id)
            have = held[side] * px
            room = min(risk * 0.5 - have, room_close, cap - have)
            qty = int(min(room / px, p.max_qty // 2)) if room > 0 else 0
            if qty >= 1:
                ctx.buy(tok, qty, fair=fair_side if side == "Y" else 1.0 - fair_side, limit=px, post_only=True,
                        ttl=int(p.ttl), tag="agree: post-only bid")
                self.count(ctx, "maker")
            return
        ctx.cancel_all(m.id)
    # EVOLVE-BLOCK-END
