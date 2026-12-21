"""Mutant m1 of the gold/silver ratio bot: the OU fit reads the 30-day hourly candles instead of the engine's 30-min bars, so it is not blind for its first 2 days. Gold/silver ratio mean reversion on the two perps: dollar-neutral, OU-fitted, flat before the weekend."""
import math

from engine.sdk import Strategy, mean, stdev


class GoldSilverRatio(Strategy):
    NAME = "Gold/silver ratio reversion"
    POD = "P6"
    CADENCE = "slow"
    THESIS = ("The gold/silver ratio is an OU-type spread: silver's industrial and retail flow and gold's "
              "central-bank and ETF flow push it away from its local mean, and cross-metal arbitrageurs and "
              "rebalancing allocators pull it back within days. We fit mean and half-life on hourly bars, "
              "and only trade dollar-neutral when the fit is mean-reverting and the reversion beats both legs' "
              "costs. Wrong if, after 40 round trips, net P&L after fees is negative or the average hold exceeds "
              "3 fitted half-lives.")
    PARAMS = {"n_bars": 480, "z_in": 2.0, "z_out": 0.4, "z_stop": 4.0, "hl_min": 3.0, "hl_max": 300.0,
              "hl_stop_mult": 3.0, "adf_t": -1.0, "hurdle_mult": 1.5, "notional": 2500.0,
              "flat_hours": 2.0, "no_entry_hours": 6.0, "min_bars": 96, "max_hold_bars": 336}
    BANDS = {"z_in": [1.5, 3.0], "notional": [0.0, 4000.0], "hurdle_mult": [1.0, 3.0]}

    # EVOLVE-BLOCK-START
    GOLD = "KXGOLDPERP"
    SILVER = "KXSILVERPERP"
    BAR_S = 3600.0          # one fit bar = one hourly candle (the parent used 1800 s engine bars)

    @staticmethod
    def hours_to_weekend(now):
        """Hours until the next Friday 22:00 UTC close (0 inside the closed window)."""
        wk = 7 * 86400.0
        mon0 = 4 * 86400.0
        w = math.floor((now - mon0) / wk)
        s = mon0 + w * wk + 4 * 86400 + 22 * 3600
        e = mon0 + w * wk + 6 * 86400 + 23 * 3600
        if now >= e:
            s += wk
        elif now >= s:
            return 0.0
        return (s - now) / 3600.0

    def fit(self, ctx, rg, rs):
        """OU fit of the ratio on hourly candles plus the live ratio: (mu, sd_stationary, half_life_bars, t_stat, r_now); a bar is BAR_S seconds."""
        hg = dict(ctx.perp_hist(self.GOLD, field="mid", res="hourly", n=self.p.n_bars, und=True))
        hs = dict(ctx.perp_hist(self.SILVER, field="mid", res="hourly", n=self.p.n_bars, und=True))
        ts = sorted(set(hg) & set(hs))
        ratio = [hg[t] / hs[t] for t in ts if hs[t] > 0]
        if len(ratio) < self.p.min_bars:
            return None
        x, dx = ratio[:-1], [b - a for a, b in zip(ratio, ratio[1:])]
        n = len(x)
        mx, md = mean(x), mean(dx)
        sxx = sum((a - mx) ** 2 for a in x)
        if sxx <= 0:
            return None
        b = sum((a - mx) * (d - md) for a, d in zip(x, dx)) / sxx
        a0 = md - b * mx
        res = [d - (a0 + b * a) for a, d in zip(x, dx)]
        s2 = sum(r * r for r in res) / max(n - 2, 1)
        se = math.sqrt(s2 / sxx)
        if b >= 0 or se <= 0 or 1.0 + b <= 0:
            return None
        phi = 1.0 + b
        hl = math.log(2.0) / -math.log(phi)
        mu = -a0 / b
        sd = math.sqrt(s2 / max(1.0 - phi * phi, 1e-9))
        return mu, sd, hl, b / se, rg / rs

    def on_tick(self, ctx):
        g, s = ctx.perp(self.GOLD), ctx.perp(self.SILVER)
        if not g or not s:
            return
        pg, ps = ctx.perp_pos(self.GOLD), ctx.perp_pos(self.SILVER)
        mem = ctx.memory
        both_open = bool(g.get("open")) and bool(s.get("open"))
        gm, sm_ = ctx.perp_mid(self.GOLD), ctx.perp_mid(self.SILVER)
        if not gm or not sm_:
            return
        ug, us = gm / (g.get("cs") or 1.0), sm_ / (s.get("cs") or 1.0)
        r_now = ug / us
        hrs = self.hours_to_weekend(ctx.now)
        # ---- manage the book: orphan leg, weekend flatten, then model exits
        if (pg == 0) != (ps == 0):
            mem.pop("trade", None)
            if both_open or (pg and g.get("open")) or (ps and s.get("open")):
                ctx.perp_close(self.GOLD)
                ctx.perp_close(self.SILVER)
            return
        if pg != 0 and ps != 0:
            if not both_open:
                return
            tr = mem.get("trade") or {}
            held_bars = (ctx.now - tr.get("ts", ctx.now)) / self.BAR_S
            z = (r_now - tr["mu"]) / tr["sd"] if tr.get("sd") else 0.0
            side = 1 if pg < 0 else -1                      # +1 = short gold / long silver (ratio rich)
            why = None
            if hrs < self.p.flat_hours:
                why = "weekend flat"
            elif not tr:
                why = "no model state"
            elif side * z <= self.p.z_out:
                why = "mean reached"
            elif side * z >= self.p.z_stop:
                why = "stop z"
            elif held_bars > min(self.p.hl_stop_mult * tr["hl"], self.p.max_hold_bars):
                why = "time stop"
            if why:
                ctx.perp_close(self.GOLD)
                ctx.perp_close(self.SILVER)
                ctx.log("exit %s z=%.2f" % (why, z))
                mem.pop("trade", None)
            return
        mem.pop("trade", None)
        # ---- entries (flat)
        if not both_open or hrs < self.p.no_entry_hours:
            return
        f = self.fit(ctx, ug, us)
        if f is None:
            ctx.log("ratio fit: none (history < min_bars or not mean-reverting)")
            return
        mu, sd, hl, tstat, _ = f
        if sd <= 0 or not (self.p.hl_min <= hl <= self.p.hl_max) or tstat > self.p.adf_t:
            return
        z = (r_now - mu) / sd
        if abs(z) < self.p.z_in:
            ctx.log("ratio z=%.2f hl=%.0f t=%.2f: inside z_in" % (z, hl, tstat))
            return
        cg, cs_ = ctx.perp_cost_bps(self.GOLD), ctx.perp_cost_bps(self.SILVER)
        if cg is None or cs_ is None:
            return
        gross_bps = (abs(z) - self.p.z_out) * sd / r_now * 1e4        # ratio move captured, bps of leg notional
        if gross_bps < self.p.hurdle_mult * (cg + cs_):
            return
        sz = ctx.limits.size_mult if ctx.limits.size_mult else 1.0
        n_usd = min(self.p.notional * sz, 0.45 * max(ctx.free_cash, 0.0))
        if n_usd < 100.0 or ctx.limits.blocked:
            return
        qg, qs = n_usd / gm, n_usd / sm_
        k = (mu / r_now) ** 0.5                                      # split the reversion across the two legs
        fair_g, fair_s = gm * k, sm_ / k
        if z > 0:        # gold rich vs silver: short gold, long silver
            ctx.perp_order(self.GOLD, -qg, fair=fair_g, tag="short rich gold")
            ctx.perp_order(self.SILVER, qs, fair=fair_s, tag="long cheap silver")
        else:
            ctx.perp_order(self.GOLD, qg, fair=fair_g, tag="long cheap gold")
            ctx.perp_order(self.SILVER, -qs, fair=fair_s, tag="short rich silver")
        mem["trade"] = {"mu": mu, "sd": sd, "hl": hl, "ts": ctx.now, "z": z}
        ctx.log("enter z=%.2f hl=%.0f bars" % (z, hl))
    # EVOLVE-BLOCK-END
