"""Brent daily and weekly ladders: basis-calibrated perp fair value plus a cross-tenor coherence scan (mutant m2).

Mutant m2 of the Brent ladder bot is m1 plus one more change. m1 changes the LEVEL the fair is built on. The perp's reference index
and the Pyth Brent feed the ladders settle on are not the same series, so the perp ref sits a persistent distance
away from where the ladder is centred. The level is now the perp ref minus the trailing median of (perp ref minus
the ladder-implied centre), learned only from past ticks on which the perp was open, and the bot idles until it
has that history. m2 additionally measures the EWMA vol in trading time only (flat bars from a closed or idle
book, and the step after them, are dropped). Everything else (sizing, exits, arb scan, hedge) is the parent's.

KXBRENTD and KXBRENTW settle on the same Pyth Brent 1-minute close whenever their close times coincide, so
rungs with the same close are one random variable: YES at a lower strike plus NO at a higher (or equal)
strike always pays at least one dollar. When the two asks cost less than a dollar after fees that is locked
in. Outside that identity, rungs are priced from the Brent perp level and an EWMA vol, ranked by Kelly edge,
and the ladder delta is hedged with the Brent perp.
"""
import math

from engine.sdk import Strategy, prob_above, kelly_binary, strike_prob, YEAR_S


class BrentTenorArb(Strategy):
    NAME = "Brent ladders: basis fair, trading vol"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("The Brent perp's reference index sits a persistent distance from the Pyth Brent feed the ladders "
              "settle on (probably a different contract month), so a fair centred on the perp ref bought that basis "
              "as edge. This mutant centres fair on the perp ref minus the trailing median of (perp ref minus the "
              "ladder-implied centre), learned only from earlier ticks with the perp open, and idles until it has "
              "that history. Its vol is measured on trading-time bars only, since flat weekend bars pinned the "
              "parent on its vol floor. The only edge left is a ladder that has not repriced since the perp moved, "
              "or a vol and term-structure gap. Wrong if, after 30 fills or 14 days, edge at settlement is below "
              "+1c per contract, or it makes fewer than 10 fills in 14 days (then it is only a filter), or the "
              "basis drifts by more than the margin inside a day.")
    PARAMS = {"arb_margin": 0.01, "arb_qty": 150, "margin": 0.035, "kelly_frac": 0.25, "rung_usd": 80.0, "book_usd": 600.0,
              "top_n": 3, "vol_floor": 0.25, "vol_long": 0.30, "w_ewma": 0.5, "ewma_hl": 16, "vol_unc": 0.15,
              "bars_n": 120, "min_hours": 0.75, "max_gap": 0.30, "exit_buf": 0.012, "hedge_ratio": 0.4,
              "hedge_band_usd": 300.0, "hedge_max_usd": 800.0, "max_perp_spread_bps": 80.0, "max_basis": 0.012,
              "basis_n": 12, "basis_min": 6, "basis_age_h": 36.0, "basis_dev_max": 1.0, "basis_min_hours": 0.5,
              "centre_spread": 0.08, "centre_gap": 2.0}
    BANDS = {"margin": [0.02, 0.08], "rung_usd": [0.0, 500.0], "arb_margin": [0.005, 0.03],
             "basis_n": [6, 48], "basis_min": [4, 24], "basis_dev_max": [0.3, 1.5]}

    # EVOLVE-BLOCK-START
    PERP = "KXBRENTFUTURE"
    SERIES = ("KXBRENTD", "KXBRENTW")

    def ewma_vol(self, ctx):
        bars = ctx.perp_hist(self.PERP, "ref", "bars", self.p.bars_n, True)
        lam = 0.5 ** (1.0 / self.p.ewma_hl)
        acc, wsum, n = 0.0, 0.0, 0
        prev_flat = False
        for (t0, a), (t1, b) in zip(bars, bars[1:]):
            if a > 0 and b > 0 and t1 > t0:
                if a == b:                       # closed or idle book: the bar repeats the last ref
                    prev_flat = True
                    continue
                if prev_flat:                    # the step after a flat run is the reopen gap, not a 30-min move
                    prev_flat = False
                    continue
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

    def med(self, v):
        s = sorted(v)
        n = len(s)
        return s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])

    def ladder_centre(self, ms):
        """Strike where the YES mid crosses 0.5 (linear between adjacent rungs): the ladder's median."""
        pts = sorted((m.strike["floor"], (m.yb + m.ya) / 2.0) for m in ms
                     if m.yb and m.ya and m.ya - m.yb <= self.p.centre_spread)
        for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
            if p0 >= 0.5 > p1 and k1 - k0 <= self.p.centre_gap + 1e-9:
                return k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0)
        return None

    def basis_obs(self, ctx, rungs, ref_u):
        """This tick's (perp ref - ladder centre), median over the events that have a centre; None if none do."""
        by_ev = {}
        for m in rungs:
            if (m.close - ctx.now) / 3600.0 >= self.p.basis_min_hours:
                by_ev.setdefault(m.event, []).append(m)
        vals = []
        for ms in by_ev.values():
            c = self.ladder_centre(ms)
            if c is not None:
                vals.append(ref_u - c)
        return self.med(vals) if vals else None

    def perp_stale(self, ctx):
        rows = [v for t, v in ctx.perp_hist(self.PERP, "ref", "tape", 24) if t >= ctx.now - 1500]
        return len(rows) >= 6 and max(rows) == min(rows)

    def idle(self, ctx, fn, why, **kw):
        sk = fn.setdefault("skip", {})
        sk[why] = sk.get(why, 0) + 1
        ctx.memory["last"] = dict(kw, ts=int(ctx.now), why=why, cand=0, orders=0)
        ctx.log("idle: %s" % why)

    def on_tick(self, ctx):
        mem = ctx.memory
        fn = mem.setdefault("f", {})
        fn["ticks"] = fn.get("ticks", 0) + 1
        q = ctx.perp(self.PERP)
        if not q or not q.open or not q.cs:
            return self.idle(ctx, fn, "perp_closed")
        if not q.ref:
            return self.idle(ctx, fn, "perp_noref")
        if not (q.bid and q.ask) or q.ask <= q.bid:
            return self.idle(ctx, fn, "perp_nobook")
        mid = (q.bid + q.ask) / 2.0
        if (q.ask - q.bid) / mid * 1e4 > self.p.max_perp_spread_bps:
            return self.idle(ctx, fn, "perp_spread")
        if abs(mid - q.ref) / q.ref > self.p.max_basis:
            return self.idle(ctx, fn, "perp_ref_gap")
        if self.perp_stale(ctx):
            return self.idle(ctx, fn, "perp_stale")
        fn["open"] = fn.get("open", 0) + 1
        ref_u = q.ref / q.cs
        rungs = [m for m in ctx.markets if m.series in self.SERIES and m.strike and m.strike.get("type") == "greater"
                 and m.strike.get("floor") and m.close and m.close > ctx.now]
        # basis: learned from PAST open ticks only; this tick's reading is stored after the trailing median is taken
        obs = self.basis_obs(ctx, rungs, ref_u)
        keep = [r for r in mem.get("b", []) if 0 <= ctx.now - r[0] <= self.p.basis_age_h * 3600.0]
        trail = self.med([r[1] for r in keep]) if len(keep) >= self.p.basis_min else None
        if obs is not None:
            mem["b"] = (keep + [[int(ctx.now), round(obs, 4)]])[-int(self.p.basis_n):]
            fn["learned"] = fn.get("learned", 0) + 1
        else:
            mem["b"] = keep
        info = {"ref": round(ref_u, 3), "obs": None if obs is None else round(obs, 3),
                "trail": None if trail is None else round(trail, 3), "n": len(keep)}
        if trail is None:
            return self.idle(ctx, fn, "warmup", **info)
        if obs is None:
            return self.idle(ctx, fn, "no_centre", **info)
        if abs(obs - trail) > self.p.basis_dev_max:
            return self.idle(ctx, fn, "basis_jump", **info)
        spot = ref_u - trail
        vol = self.ewma_vol(ctx)
        mult = (ctx.limits.size_mult or 1.0) if ctx.limits else 1.0
        self.arb_scan(ctx, [m for m in rungs if (m.close - ctx.now) / 3600.0 >= 0.25], spot, vol)
        n_arb = len(ctx.orders)
        rx = fn.setdefault("rx", {})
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
                    rx["time_quote"] = rx.get("time_quote", 0) + 1
                    continue
                if abs(fair - (m.yb + m.ya) / 2.0) > self.p.max_gap:
                    rx["gap"] = rx.get("gap", 0) + 1
                    continue
                cost = ctx.cost_per(m.id, ask, False)
                edge = pf - cost
                if edge >= self.p.margin:
                    ranked.append((kelly_binary(pf, cost), edge, m, side, tok, ask, fair))
                else:
                    rx["no_edge"] = rx.get("no_edge", 0) + 1
        ranked.sort(key=lambda r: -r[0])
        used = {}
        gross = sum(pp.q * pp.avg for pp in ctx.positions.values())
        for kf, edge, m, side, tok, ask, fair in ranked:
            if used.get(m.event, 0) >= self.p.top_n or ctx.pos(m.token("N" if side == "Y" else "Y")) > 0:
                rx["capped"] = rx.get("capped", 0) + 1
                continue
            usd = min(self.p.rung_usd * mult, self.p.kelly_frac * kf * ctx.equity, self.p.book_usd * mult - gross)
            qty = int(usd / max(ask, 0.02))
            if qty < 1:
                rx["size0"] = rx.get("size0", 0) + 1
                continue
            used[m.event] = used.get(m.event, 0) + 1
            gross += qty * ask
            ctx.buy(tok, qty, fair, limit=ask, tag="perp fair edge %.3f" % edge)
        n_buys = len([o for o in ctx.orders if o["side"] == "buy"])
        fn["cand"] = fn.get("cand", 0) + len(ranked)
        fn["orders"] = fn.get("orders", 0) + n_buys
        mem["last"] = dict(info, ts=int(ctx.now), why="trade" if n_buys else "no_edge", cand=len(ranked), orders=n_buys,
                           arb=n_arb)
        ctx.log("basis %.2f trail %.2f cand %d orders %d" % (obs, trail, len(ranked), n_buys))
        if self.p.hedge_ratio > 0:
            target = -delta * self.p.hedge_ratio / q.cs
            cap_q = self.p.hedge_max_usd * mult / mid
            target = max(-cap_q, min(cap_q, target))
            have = ctx.perp_pos(self.PERP)
            small = abs(target) * mid < 50
            if abs(target - have) * mid >= self.p.hedge_band_usd or (small and have):
                ctx.perp_target(self.PERP, 0.0 if small else target, fair=mid, tag="delta hedge")
    # EVOLVE-BLOCK-END
