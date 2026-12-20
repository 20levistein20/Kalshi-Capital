"""Henry Hub threshold ladders (daily and weekly) priced off the Henry Hub perp.

The perp's index (price / contract size, $/MMBtu) is the underlying level; its own 30-minute bars give gas's
realised vol (floored); the Thursday EIA storage release adds a jump; a variance-matched fat-tailed mixture
turns that into P(YES) for every rung. We buy the cheap side when the edge clears the fee and the spread, post
maker bids when the book is wide, and sell a held side when the model value falls to its bid.
"""
import math

from engine.sdk import Strategy, strike_prob, norm_cdf, realized_vol, YEAR_S


class HHLadderFair(Strategy):
    NAME = "HH ladder vs perp fair"
    POD = "P3"
    CADENCE = "slow"
    THESIS = ("Daily and weekly Henry Hub ladders are quoted by retail flow that anchors to the last print and "
              "underprices gas's ~50%+ vol and the Thursday storage jump, so tails are too cheap and the body "
              "too rich versus a perp-implied fat-tailed distribution; the other side is price-insensitive "
              "directional traders. Wrong if, after 60 settled ladder fills, realised edge vs outcome is "
              "below +1c per contract or net P&L is negative after fees.")
    PARAMS = {"vol_floor": 0.50, "min_edge": 0.08, "notional": 400.0, "event_budget": 900.0, "total_budget": 2500.0,
              "storage_jump": 0.025, "basis_sd": 0.004, "tail_w": 0.2, "tail_k": 1.45,
              "maker_edge": 0.04, "exit_margin": 0.01, "min_hours": 1.0, "max_rungs": 3,
              "release_utc": 15.5, "px_lo": 0.06, "px_hi": 0.94, "bars_short": 96, "bars_long": 480}
    BANDS = {"min_edge": [0.04, 0.14], "vol_floor": [0.40, 0.70], "notional": [0.0, 800.0]}

    # EVOLVE-BLOCK-START
    def vol_est(self, ctx, tkr):
        v = []
        for n in (self.p.bars_short, self.p.bars_long):
            h = ctx.perp_hist(tkr, "ref", res="bars", n=n, und=True)
            r = realized_vol(h) if len(h) >= 8 else None
            if r:
                v.append(r)
        est = sum(v) / len(v) if v else 0.0
        return max(self.p.vol_floor, est)

    def storage_in_window(self, now, close):
        """True if a Thursday storage release falls between now and close."""
        day0 = math.floor(now / 86400.0) * 86400.0
        for d in range(0, 9):
            t = day0 + d * 86400.0 + self.p.release_utc * 3600.0
            if (int(t // 86400) + 3) % 7 == 3 and now < t <= close:   # 1970-01-01 was a Thursday -> (days+3)%7==3
                return True
        return False

    def p_above_mix(self, S, K, sd):
        """P(S_T > K) with log-return sd `sd`: variance-matched two-component normal mixture (fat tails)."""
        if S <= 0 or K <= 0:
            return None
        w, k = self.p.tail_w, self.p.tail_k
        s_in = math.sqrt(max(1e-9, (1.0 - w * k * k))) / math.sqrt(1.0 - w) * sd
        z = math.log(S / K)
        p = 0.0
        for wt, s in ((1.0 - w, s_in), (w, k * sd)):
            p += wt * norm_cdf((z - 0.5 * s * s) / s)
        return p

    def on_tick(self, ctx):
        tkr = "KXHHGASFUTURE"
        q = ctx.perp(tkr)
        if not q or not q.open or not q.cs:
            return
        lvl = q.ref if q.ref else ctx.perp_mid(tkr)
        if not lvl:
            return
        S = lvl / q.cs
        vol = self.vol_est(ctx, tkr)
        ms = [m for m in ctx.markets if m.series in ("KXNATGASD", "KXNATGASW") and m.strike and m.close]
        held = {}
        for tok, pos in ctx.positions.items():
            m = ctx.get(tok)
            if m is not None and m.series in ("KXNATGASD", "KXNATGASW") and pos.q > 0:
                held[tok] = (m, pos.q)
        by_event = {}
        for m in ms:
            by_event.setdefault(m.event, []).append(m)
        cache = {}

        def fair_of(m):
            if m.id in cache:
                return cache[m.id]
            T = (m.close - ctx.now) / YEAR_S
            p = None
            if T * YEAR_S >= self.p.min_hours * 3600.0 * 0.5:
                var = vol * vol * T + self.p.basis_sd ** 2
                if self.storage_in_window(ctx.now, m.close):
                    var += self.p.storage_jump ** 2
                sd = math.sqrt(var)
                p = strike_prob(m, lambda K: self.p_above_mix(S, K, sd))
            cache[m.id] = p
            return p

        # exits first: sell a held side once the model value no longer beats its bid
        for tok, (m, qty) in held.items():
            p = fair_of(m)
            if p is None:
                continue
            side = tok.rsplit(":", 1)[1]
            pv = p if side == "Y" else 1.0 - p
            bid = m.bid(side)
            if bid and bid > 0 and bid - ctx.fee(m.id, bid, qty) / max(qty, 1.0) >= pv - self.p.exit_margin:
                ctx.cancel_all(m.id)
                ctx.sell(tok, qty, tag="edge gone", fair=p)

        book = sum(qty * (ctx.positions[tok].avg or 0.5) for tok, (m, qty) in held.items())
        for ev, rungs in by_event.items():
            spent = 0.0
            for tok, (m, qty) in held.items():
                if m.event == ev:
                    spent += qty * (ctx.positions[tok].avg or 0.5)
            cands = []
            for m in rungs:
                p = fair_of(m)
                if p is None or m.ya is None or m.yb is None:
                    continue
                if (m.close - ctx.now) < self.p.min_hours * 3600.0:
                    continue
                for side, ask, bid, pv in (("Y", m.ya, m.yb, p), ("N", m.na, m.nb, 1.0 - p)):
                    if ask is None or bid is None or not (self.p.px_lo <= ask <= self.p.px_hi):
                        continue
                    edge = pv - ctx.cost_per(m.id, ask)
                    cands.append((edge, m, side, ask, bid, pv, p))
            cands.sort(key=lambda c: -c[0])
            n_used = 0
            for edge, m, side, ask, bid, pv, p in cands:
                if n_used >= self.p.max_rungs or spent >= self.p.event_budget or book >= self.p.total_budget:
                    break
                tok = m.token(side) if hasattr(m, "token") else f"{m.id}:{side}"
                if ctx.pos(tok) > 0:
                    continue
                budget = min(self.p.notional * ctx.limits.size_mult if ctx.limits.size_mult else self.p.notional,
                             self.p.event_budget - spent)
                if ctx.limits.market_loss:
                    budget = min(budget, ctx.limits.market_loss)
                budget = min(budget, max(0.0, ctx.cash))
                if budget < 5.0:
                    break
                if edge >= self.p.min_edge:
                    cost = ctx.cost_per(m.id, ask)
                    qty = int(budget / cost)
                    depth = (m.yas if side == "Y" else m.nas) or 0
                    qty = int(min(qty, max(0, depth * 0.5)))
                    if qty >= 1:
                        ctx.cancel_all(m.id)
                        ctx.buy(tok, qty, p, limit=ask, tag=f"edge {edge:.3f}")
                        spent += qty * cost
                        book += qty * cost
                        n_used += 1
                elif m.spread is not None and m.spread >= 0.04:
                    tick = m.tick or 0.01
                    px = round(min(ask - tick, bid + tick), 2)
                    cost = ctx.cost_per(m.id, px, maker=True)
                    if px > 0.02 and pv - cost >= self.p.maker_edge:
                        qty = int(budget / cost)
                        if qty >= 1:
                            ctx.cancel_all(m.id)
                            ctx.buy(tok, qty, p, limit=px, post_only=True, ttl=2, tag="maker bid")
                            spent += qty * cost
                            book += qty * cost
                            n_used += 1
        ctx.log(f"S={S:.3f} vol={vol:.2f} rungs={len(ms)} held={len(held)}")
    # EVOLVE-BLOCK-END
