"""Henry Hub perp basis reversion: fade the perp's premium or discount to its reference index.

Basis = (perp mid - reference index) / index. It mean-reverts (funding pulls the perp to the index), so a
deviation from its own rolling centre larger than round-trip costs plus expected funding is faded and closed
as it converges. NWS heating-degree-day forecasts (colder than trailing normal) tilt size: do not fade a
premium into cold weather, lean into fading a discount. Flat before the weekend close.
"""
import math

from engine.sdk import Strategy, mean, stdev


class HHBasisMR(Strategy):
    NAME = "HH perp basis reversion"
    POD = "P3"
    CADENCE = "slow"
    THESIS = ("The Henry Hub perp drifts to a premium or discount to its reference index when one-sided flow "
              "takes the thin book; funding and arbitrageurs pull it back, and the other side is that "
              "impatient taker flow paying the spread. Fade deviations beyond costs plus funding and exit on "
              "convergence. Wrong if, after 40 round trips, net P&L after fees and funding is negative or "
              "the basis half-life exceeds 3 days.")
    PARAMS = {"n": 96, "z_in": 1.5, "z_out": 0.4, "z_stop": 4.0, "margin_bps": 8.0, "fund_bps": 2.0,
              "notional": 2500.0, "max_hold_h": 36.0, "hdd_tilt": 1.5, "hdd_days": 5,
              "fri_open_cut": 16.0, "fri_flat": 19.5, "min_bars": 24}
    BANDS = {"z_in": [1.0, 3.0], "margin_bps": [3.0, 25.0], "notional": [0.0, 4000.0]}

    # EVOLVE-BLOCK-START
    def hdd_anomaly(self, ctx):
        """Forecast HDD per day (NYC and Chicago, next hdd_days) vs its slow trailing mean. 0 if no data."""
        vals = []
        for key in ("nws_nyc", "nws_chi"):
            try:
                per = ((ctx.ext.get(key) or {}).get("data") or {}).get("properties", {}).get("periods") or []
                n = int(self.p.hdd_days * 24)
                tot, cnt = 0.0, 0
                for r in per[:n]:
                    t = r.get("temperature")
                    if t is None:
                        continue
                    if str(r.get("temperatureUnit", "F")).upper() == "C":
                        t = t * 1.8 + 32.0
                    tot += max(0.0, 65.0 - float(t)) / 24.0
                    cnt += 1
                if cnt >= 48:
                    vals.append(tot / (cnt / 24.0))
            except (AttributeError, TypeError, ValueError):
                continue
        if not vals:
            return 0.0
        x = sum(vals) / len(vals)
        ema = ctx.memory.get("hdd_ema")
        ema = x if ema is None else ema + (x - ema) / 336.0
        ctx.memory["hdd_ema"] = ema
        return (x - ema) / max(ema, 3.0)

    def on_tick(self, ctx):
        tkr = "KXHHGASFUTURE"
        q = ctx.perp(tkr)
        if not q or not q.open or not q.ref or not q.bid or not q.ask:
            return
        mid = (q.bid + q.ask) / 2.0
        b_now = (mid - q.ref) / q.ref
        hist = [v for _, v in ctx.perp_hist(tkr, "basis", res="bars", n=self.p.n) if v is not None]
        pos = ctx.perp_pos(tkr)
        anom = self.hdd_anomaly(ctx)
        d = ctx.now / 86400.0
        wd, hr = int(d + 3) % 7, (ctx.now % 86400.0) / 3600.0      # Monday=0 ... Friday=4
        late_fri = (wd == 4 and hr >= self.p.fri_flat) or wd >= 5
        if len(hist) < self.p.min_bars:
            if pos and late_fri:
                ctx.perp_close(tkr, tag="weekend flat")
            return
        c, sd = mean(hist), stdev(hist)
        if sd <= 0:
            return
        z = (b_now - c) / sd
        fair = q.ref * (1.0 + c)                      # perp price where the basis sits at its centre
        mem = ctx.memory
        if pos:
            held_h = (ctx.now - mem.get("t_in", ctx.now)) / 3600.0
            side = 1 if pos > 0 else -1
            zs = z * side                              # >0: basis rich in the direction of our position
            if late_fri:
                why = "weekend flat"
            elif zs >= -self.p.z_out:
                why = "converged"
            elif zs <= -self.p.z_stop:
                why = "stop"
            elif held_h > self.p.max_hold_h:
                why = "time stop"
            else:
                return
            ctx.perp_close(tkr, tag=why)
            return
        if late_fri or (wd == 4 and hr >= self.p.fri_open_cut) or abs(z) < self.p.z_in:
            return
        cost = ctx.perp_cost_bps(tkr)
        if cost is None:
            return
        dev_bps = abs(b_now - c) * 1e4
        fr = (q.fr or 0.0) * 1e4
        side = -1 if z > 0 else 1                      # premium -> short, discount -> long
        fund_cost = max(self.p.fund_bps, side * fr)    # longs pay positive funding; never credit it
        if dev_bps < cost + fund_cost + self.p.margin_bps:
            return
        mult = max(0.0, min(1.5, 1.0 + side * self.p.hdd_tilt * anom))
        size = self.p.notional * mult * (ctx.limits.size_mult or 1.0)
        size = min(size, max(0.0, ctx.free_cash) * 0.9)
        px = q.ask if side > 0 else q.bid
        qty = round(size / px, 2)
        if qty < 0.01:
            return
        mem["t_in"] = ctx.now
        ctx.perp_order(tkr, side * qty, fair=fair, limit=None,
                       tag=f"z={z:.1f} dev={dev_bps:.0f}bp hdd={anom:+.2f}")
    # EVOLVE-BLOCK-END
