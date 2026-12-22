"""Copper daily and weekly ladders priced off the copper perp's index level and its trading-hour realised vol.

The ladders (Pyth 1-minute copper close at the stated time) are thin; their quotes lag the perp, which
trades continuously. Each rung gets a lognormal P(YES) from the perp index and the perp's realised vol over
the trailing 7 days, measured only on consecutive one-hour steps that lie wholly outside the weekend
closure, evaluated at a low and a high vol so that only edge that survives both counts. Takers hit clear
mispricings; otherwise a patient post-only bid improves the best bid by one tick only when fair is far
above it.

Lineage: m2 of p7_copper_ladder_fair_m1 (m1 of p7_copper_ladder_fair, seated as P7-01). m1 fixed the
direction of the vol-band worst case; m2 changes only where level() gets its vol (30-minute bars, whose
weekend-closed rows pushed it onto the floor, replaced by the hourly candle series, trading hours only).
"""
import math

from engine.sdk import Strategy, strike_prob, prob_above, YEAR_S


class CopperLadderFair(Strategy):
    NAME = "Copper ladder vs perp"
    POD = "P7"
    CADENCE = "slow"
    THESIS = ("Copper's daily and weekly Pyth-settled ladders are thin and re-quoted slowly by retail flow that "
              "anchors to the last print, while the copper perp trades continuously and gives the index level and "
              "its trading-hour realised vol (7 days of hourly steps outside the weekend closure). We buy rungs "
              "whose perp-implied P(YES), robust to +-15% vol, beats cost plus a margin, and exit when the edge "
              "is gone. Wrong if, at 30 fills, the mean fill edge measured at the ladder-implied vol of the same "
              "snapshot is below +1.0c per contract, or net P&L after fees is negative after 6 settled closes.")
    PARAMS = {"vol_floor": 0.22, "vol_days": 7.0, "min_steps": 48, "vol_band": 0.15, "min_edge": 0.05, "maker_edge": 0.04, "exit_edge": 0.01,
              "risk": 120.0, "event_risk": 400.0, "p_lo": 0.06, "p_hi": 0.94, "min_h": 0.5, "max_h": 200.0,
              "max_basis": 0.015, "ttl": 2}
    BANDS = {"min_edge": [0.03, 0.10], "vol_floor": [0.15, 0.30], "risk": [0.0, 250.0]}

    # EVOLVE-BLOCK-START
    def closed_hours(self, t0, t1):
        """Hours of the weekend perp closure (Fri 22:00 to Sun 23:00 UTC) inside [t0, t1]."""
        wk = 7 * 86400.0
        mon0 = (math.floor((t0 / 86400.0 + 3) / 7.0) * 7 - 3) * 86400.0   # Monday 00:00 UTC on or before t0
        tot = 0.0
        while mon0 < t1:
            a, b = mon0 + 4 * 86400 + 22 * 3600, mon0 + 6 * 86400 + 23 * 3600
            tot += max(0.0, min(b, t1) - max(a, t0))
            mon0 += wk
        return tot / 3600.0

    def level(self, ctx):
        q = ctx.perp("KXCOPPERPERP")
        if not q or not q.open:
            return None
        cs = q.cs or 1.0
        mid = ctx.perp_mid("KXCOPPERPERP", und=True)
        ref = (q.ref / cs) if q.ref else None
        if mid is None:
            return None
        s = ref if ref else mid
        if abs(mid - s) / s > self.p.max_basis:
            return None
        # vol: RMS of consecutive one-hour log steps over the trailing vol_days of calendar time, keeping a step
        # only if its whole hour lies outside the weekend closure (so frozen closed-market rows, the reopening
        # gap and any multi-hour gap in the stitched candle+bar series never enter). Fewer than min_steps such
        # steps means no vol estimate: stand aside rather than price off the floor.
        h = ctx.perp_hist("KXCOPPERPERP", res="hourly", n=int(self.p.vol_days * 24) + 24, und=True)
        lo_t = ctx.now - self.p.vol_days * 86400.0
        acc, n_st = 0.0, 0
        for (t0, a), (t1, b) in zip(h, h[1:]):
            if t0 < lo_t or t1 > ctx.now or abs(t1 - t0 - 3600.0) > 60.0 or not (a and b) or a <= 0 or b <= 0:
                continue
            if self.closed_hours(t0, t1) > 1e-9:
                continue
            acc += math.log(b / a) ** 2
            n_st += 1
        if n_st < self.p.min_steps:
            ctx.log("copper vol: %d trading-hour steps < %d, standing aside" % (n_st, self.p.min_steps))
            return None
        rv = math.sqrt(acc / (n_st * 3600.0) * YEAR_S)
        ctx.log("copper vol %.3f (%d trading-hour steps), floor %.2f" % (rv, n_st, self.p.vol_floor))
        return s, max(self.p.vol_floor, rv)

    def rung_fairs(self, ctx, m, s, vol):
        """(p_low_vol, p_base, p_high_vol) for the rung, or None."""
        t_h = (m.close - ctx.now) / 3600.0
        if t_h < self.p.min_h or t_h > self.p.max_h:
            return None
        t_eff = max(t_h - self.closed_hours(ctx.now, m.close), 0.05) * 3600.0 / YEAR_S
        out = []
        for v in (vol * (1 - self.p.vol_band), vol, vol * (1 + self.p.vol_band)):
            p = strike_prob(m, lambda k, v=v: prob_above(s, k, t_eff, v))
            if p is None:
                return None
            out.append(p)
        return out

    def on_tick(self, ctx):
        lv = self.level(ctx)
        if lv is None:
            return
        s, vol = lv
        lim = ctx.limits
        mult = lim.get("size_mult") or 1.0
        if lim.get("blocked"):
            return
        risk = self.p.risk * mult
        rungs = [m for m in ctx.markets if m.series in ("KXCOPPERD", "KXCOPPERW") and m.strike]
        ev_cost = {}
        for tok, pos in ctx.positions.items():
            m = ctx.get(tok)
            if m is not None and pos.q > 0:
                ev_cost[m.event] = ev_cost.get(m.event, 0.0) + pos.q * (pos.avg or 0.0)
        fairs = {}
        for m in rungs:
            f = self.rung_fairs(ctx, m, s, vol)
            if f is not None:
                fairs[m.id] = f
        # exits: sell when the remaining edge to hold is gone (also covers an edge flip)
        for tok, pos in ctx.positions.items():
            m = ctx.get(tok)
            if m is None or m.series not in ("KXCOPPERD", "KXCOPPERW") or pos.q <= 0 or m.id not in fairs:
                continue
            yes = tok.endswith(":Y")
            p = fairs[m.id][1]
            hold = p if yes else 1.0 - p
            bid = m.yb if yes else m.nb
            if not bid:
                continue
            net = bid - ctx.fee(m.id, bid, 100, False) / 100.0
            if hold - net < self.p.exit_edge:
                ctx.sell(tok, pos.q, limit=bid, tag="edge gone")
                ctx.cancel_all(m.id)
        # entries
        for m in rungs:
            f = fairs.get(m.id)
            if f is None or m.ya is None or m.yb is None:
                continue
            lo, base, hi = f
            if not (self.p.p_lo <= base <= self.p.p_hi):
                continue
            room_ev = self.p.event_risk * mult - ev_cost.get(m.event, 0.0)
            if room_ev <= 5.0:
                continue
            held_y, held_n = ctx.pos(m.token("Y")), ctx.pos(m.token("N"))
            # side choice: worst-case fair across the vol band. P(YES) is not monotone in vol: it rises with
            # vol for a rung above spot and falls with vol for a rung below spot, so the worst YES is the
            # minimum of the three fairs and the worst NO is one minus their maximum (parent used lo/hi blindly)
            p_min, p_max = min(lo, base, hi), max(lo, base, hi)
            sides = (("Y", p_min, m.ya, m.yb, m.ybs), ("N", 1.0 - p_max, m.na, m.nb, m.nbs))
            for side, pw, ask, bid, bsz in sides:
                if ask is None or bid is None or (side == "Y" and held_n) or (side == "N" and held_y):
                    continue
                tok = m.token(side)
                cost = ctx.cost_per(m.id, ask)
                edge = pw - cost
                if edge >= self.p.min_edge:
                    held = ctx.pos(tok) or 0.0
                    qty = min(math.floor(min(risk - held * cost, room_ev) / cost), 400)
                    if qty >= 1:
                        ctx.buy(tok, qty, fair=base, limit=ask, tag="rung edge")
                        ctx.cancel_all(m.id)
                    break
                # patient maker: improve the best bid by one tick only when fair is far above it
                tick = m.tick or 0.01
                px = round(bid + tick, 4)
                if px >= ask - 1e-9 or ask - bid < 3 * tick - 1e-9:
                    continue
                mc = ctx.cost_per(m.id, px, maker=True)
                if pw - mc >= self.p.maker_edge and (ctx.pos(tok) or 0) < risk / max(px, 0.05):
                    mine = [o for o in ctx.resting if o.inst == tok]
                    if any(abs((o.limit or 0) - px) < 1e-9 for o in mine):
                        break
                    ctx.cancel_all(m.id)
                    held = ctx.pos(tok) or 0.0
                    qty = min(math.floor(min(risk * 0.5 - held * px, room_ev) / px), 200)
                    if qty >= 1:
                        ctx.buy(tok, qty, fair=base, limit=px, post_only=True, ttl=self.p.ttl, tag="maker bid")
                    break
    # EVOLVE-BLOCK-END
