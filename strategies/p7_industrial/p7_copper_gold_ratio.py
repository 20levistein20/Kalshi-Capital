"""Copper/gold ratio reversion on the two perps: macro growth leg against the haven leg, OU on 30-min bars."""
import math

from engine.sdk import Strategy, mean, stdev


class CopperGoldRatio(Strategy):
    NAME = "Copper/gold ratio reversion"
    POD = "P7"
    CADENCE = "slow"
    THESIS = ("Copper/gold (growth against haven) is pushed away from its recent equilibrium by one-sided macro "
              "headline flow and risk-on or risk-off rebalancing; the other side is directional traders who do not "
              "care about the ratio, and the gap closes over hours to days as the two legs are re-anchored by "
              "arbitrage. Wrong if, after 40 round trips, the ratio trades are net negative after fees, or the "
              "fitted OU half-life exceeds 7 days for two consecutive weeks.")
    PARAMS = {"n": 720, "z_in": 1.8, "z_out": 0.4, "z_stop": 4.0, "notional": 2000.0, "min_hl_h": 3.0,
              "max_hl_h": 168.0, "cost_mult": 1.5, "flat_hour": 19.5, "max_hold_hl": 3.0}
    BANDS = {"z_in": [1.5, 3.5], "notional": [0.0, 3500.0], "z_out": [0.1, 1.0]}

    # EVOLVE-BLOCK-START
    def fit(self, ctx):
        """OU fit of x = ln(copper/gold) on 30-min bars: (x_now, mu, sd_eq, half_life_h) or None."""
        hc = dict(ctx.perp_hist("KXCOPPERPERP", res="bars", n=self.p.n, und=True))
        hg = dict(ctx.perp_hist("KXGOLDPERP", res="bars", n=self.p.n, und=True))
        ts = sorted(set(hc) & set(hg))
        if len(ts) < 60:
            return None
        xs = [math.log(hc[t] / hg[t]) for t in ts if hc[t] > 0 and hg[t] > 0]
        if len(xs) < 60:
            return None
        x0, x1 = xs[:-1], xs[1:]
        dx = [b - a for a, b in zip(x0, x1)]
        mx, md = mean(x0), mean(dx)
        vx = sum((a - mx) ** 2 for a in x0)
        if vx <= 0:
            return None
        b = sum((a - mx) * (d - md) for a, d in zip(x0, dx)) / vx
        if b >= -1e-5 or b < -0.5:
            return None
        a0 = md - b * mx
        mu = -a0 / b
        res = [d - (a0 + b * a) for a, d in zip(x0, dx)]
        sd_eq = stdev(res) / math.sqrt(1.0 - (1.0 + b) ** 2)
        if sd_eq <= 0:
            return None
        hl = math.log(2.0) / -math.log(1.0 + b) * 0.5
        return xs[-1], mu, sd_eq, hl

    def on_tick(self, ctx):
        cu, au = ctx.perp("KXCOPPERPERP"), ctx.perp("KXGOLDPERP")
        if not cu or not au:
            return
        pc, pg = ctx.perp_pos("KXCOPPERPERP"), ctx.perp_pos("KXGOLDPERP")
        d = ctx.now % 86400.0 / 3600.0
        wd = int((ctx.now // 86400 + 3) % 7)          # Monday = 0
        near_close = (wd == 4 and d >= self.p.flat_hour) or wd == 5 or (wd == 6 and d < 23.0)
        mem = ctx.memory
        flat = (pc == 0 and pg == 0)
        mc, mg = ctx.perp_mid("KXCOPPERPERP"), ctx.perp_mid("KXGOLDPERP")
        if not mc or not mg:
            return
        if not (cu.open and au.open):
            return
        if flat:
            mem.pop("ent", None)
        # orphan leg or same-side legs: not a hedge, flatten
        if not flat and (pc * pg >= 0):
            ctx.perp_close("KXCOPPERPERP", tag="orphan")
            ctx.perp_close("KXGOLDPERP", tag="orphan")
            return
        if not flat and near_close:
            ctx.perp_close("KXCOPPERPERP", tag="weekend flat")
            ctx.perp_close("KXGOLDPERP", tag="weekend flat")
            return
        f = self.fit(ctx)
        if f is None:
            if not flat:
                ctx.perp_close("KXCOPPERPERP", tag="no fit")
                ctx.perp_close("KXGOLDPERP", tag="no fit")
            return
        x, mu, sd, hl = f
        z = (x - mu) / sd
        if not flat:
            held = ctx.now - mem.get("ent", ctx.now)
            if (abs(z) < self.p.z_out or abs(z) > self.p.z_stop or z * pc > 0
                    or held > self.p.max_hold_hl * hl * 3600.0):
                ctx.perp_close("KXCOPPERPERP", tag="exit z=%.2f" % z)
                ctx.perp_close("KXGOLDPERP", tag="exit z=%.2f" % z)
            return
        if near_close or abs(z) < self.p.z_in or abs(z) >= self.p.z_stop:
            return
        if not (self.p.min_hl_h <= hl <= self.p.max_hl_h):
            return
        if (wd == 4 and d >= self.p.flat_hour - 4.0):
            return
        # cost hurdle: expected log-ratio move to the exit band must beat both legs' round-trip cost
        cb_c, cb_g = ctx.perp_cost_bps("KXCOPPERPERP"), ctx.perp_cost_bps("KXGOLDPERP")
        if cb_c is None or cb_g is None:
            return
        gain_bps = (abs(z) - self.p.z_out) * sd * 1e4
        if gain_bps < self.p.cost_mult * (cb_c + cb_g):
            return
        mult = ctx.limits.get("size_mult") or 1.0
        notional = min(self.p.notional * mult, 0.4 * max(ctx.free_cash, 0.0))
        if notional < 200.0:
            return
        qc, qg = notional / mc, notional / mg
        gap = (abs(z) - self.p.z_out) * sd * (1 if z > 0 else -1)   # log gap to the exit band
        fair_c, fair_g = mc * math.exp(-0.5 * gap), mg * math.exp(0.5 * gap)
        if z > 0:        # copper rich to gold: short copper, long gold
            ctx.perp_order("KXCOPPERPERP", -qc, fair=fair_c, limit=mc * 0.997, tag="short Cu z=%.2f" % z)
            ctx.perp_order("KXGOLDPERP", qg, fair=fair_g, limit=mg * 1.003, tag="long Au")
        else:
            ctx.perp_order("KXCOPPERPERP", qc, fair=fair_c, limit=mc * 1.003, tag="long Cu z=%.2f" % z)
            ctx.perp_order("KXGOLDPERP", -qg, fair=fair_g, limit=mg * 0.997, tag="short Au")
        mem["ent"] = ctx.now
    # EVOLVE-BLOCK-END
