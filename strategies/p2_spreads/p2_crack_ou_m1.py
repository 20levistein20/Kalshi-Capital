"""Diesel and RBOB crack spreads against WTI on the perps, traded as an Ornstein-Uhlenbeck mean reversion.

Crack = 42 x product ($/gal) - WTI ($/bbl), in $/bbl. For each product (diesel, RBOB) the bot refits
ds = a + b * s by OLS on the last n 30-minute bars, needs a mean-reverting fit (b < 0, t-stat bound,
half-life window) and trades the product whose live crack is furthest from its fitted mean, but only when
the expected reversion pays the round-trip cost of both legs with a margin. Legs are one barrel of product
against one barrel of crude (barrel-matched), exit near z = 0, stop on |z| or about three half-lives, and
the book is flat before the Friday close.

Mutant m1 of P2-02 with ONE change: the crack series is built from open-book bars only. The engine's 30-minute
bars keep recording while the book is closed (weekend Fri ~22:00 to Sun 23:00 UTC) with a stale wide-book mid;
a bar is kept only when both legs' bar spread is at most max_bar_sp_bps of that leg's mid (open book: WTI ~3,
RBOB ~10, diesel ~17 bps)."""
import math

from engine.sdk import Strategy


class CrackOUOpenBook(Strategy):
    NAME = "Diesel/RBOB crack open-book"
    POD = "P2"
    CADENCE = "slow"
    THESIS = ("Refiners and blenders arbitrage product margins back toward their seasonal-ish norm, so "
              "crack spreads that stretch on product-specific flow, rolls or a crude move the product has "
              "not yet followed revert; the other side is outright product and crude flow that ignores "
              "the margin. Wrong if, after 40 round trips, crack trades net of fees and funding lose "
              "money or realised half-lives exceed 3x the entry estimate.")
    PARAMS = {"n": 336, "min_bars": 96, "z_in": 2.0, "z_out": 0.3, "z_stop": 4.0, "hl_min": 4.0,
              "hl_max": 240.0, "t_max": -1.5, "hold_hl": 3.0, "margin": 1.1, "notional": 2500.0,
              "close_h": 2.0, "noentry_h": 6.0, "cool_h": 8.0, "depth_frac": 0.4,
              "max_bar_sp_bps": 50.0}
    BANDS = {"z_in": [1.5, 3.5], "notional": [0.0, 4000.0], "hl_max": [96.0, 480.0], "max_bar_sp_bps": [20.0, 100.0]}

    # EVOLVE-BLOCK-START
    PRODS = ("KXDIESELFUTURE", "KXRBOBFUTURE")     # product legs (1 contract = 1 gallon, $/gal)
    W = "KXWTIFUTURE"                              # crude leg
    GAL = 42.0

    @staticmethod
    def clock_(ts):
        days = int(ts // 86400)
        return (days + 3) % 7, (ts % 86400) / 3600.0       # Monday = 0, hour UTC

    def open_(self, ctx, tk):
        """{ts: underlying mid} for the bars of tk whose book was open (bar spread <= max_bar_sp_bps of mid)."""
        mid = ctx.perp_hist(tk, "mid", "bars", None, True)
        sp = dict(ctx.perp_hist(tk, "spread", "bars", None, True))
        lim = self.p.max_bar_sp_bps * 1e-4
        return {t: v for t, v in mid if v and sp.get(t) is not None and sp[t] <= lim * v}

    def series_(self, ctx, prod):
        ha, hb = self.open_(ctx, prod), self.open_(ctx, self.W)
        ts = sorted(set(ha) & set(hb))[-self.p.n:]
        return [self.GAL * ha[t] - hb[t] for t in ts]

    def fit_(self, s):
        """OU fit on ds = a + b s. Returns dict or None when not a usable mean-reverting fit."""
        m = len(s) - 1
        if m < self.p.min_bars:
            return None
        x, y = s[:-1], [s[i + 1] - s[i] for i in range(m)]
        mx, my = sum(x) / m, sum(y) / m
        sxx = sum((v - mx) ** 2 for v in x)
        if sxx <= 1e-12:
            return None
        b = sum((x[i] - mx) * (y[i] - my) for i in range(m)) / sxx
        a = my - b * mx
        sse = sum((y[i] - a - b * x[i]) ** 2 for i in range(m))
        rv = sse / max(1, m - 2)
        if rv <= 0 or b >= 0:
            return None
        t = b / math.sqrt(rv / sxx)
        phi = 1.0 + b
        if not (0.0 < phi < 1.0) or t > self.p.t_max:
            return None
        hl = math.log(2.0) / -math.log(phi)
        mu = -a / b
        sd = math.sqrt(rv / (1.0 - phi * phi))
        ms = sum(s) / len(s)
        ssd = math.sqrt(sum((v - ms) ** 2 for v in s) / len(s))
        if abs(mu - ms) > 2.0 * ssd or sd <= 0:
            return None
        return {"hl": hl, "mu": mu, "sd": sd, "t": t}

    def depth_(self, q, side):
        """Dollar depth on the side we would hit (side>0 buying lifts asks)."""
        lv = (q.get("lv") or {})
        levels = lv.get("asks" if side > 0 else "bids") or []
        return sum(px * sz for px, sz in levels[:3])

    def flat_(self, ctx, why):
        ctx.memory["exiting"] = True
        for t in self.PRODS + (self.W,):
            if ctx.perp_pos(t):
                ctx.perp_close(t, tag=why)

    def view_(self, ctx, prod):
        """Live crack and fit for one product, or None."""
        qa, qb = ctx.perp(prod), ctx.perp(self.W)
        if not qa or not qb or not qa.open or not qb.open or not qa.cs or not qb.cs:
            return None
        ma, mb = ctx.perp_mid(prod), ctx.perp_mid(self.W)
        if not ma or not mb:
            return None
        sa, sb = ma / qa.cs, mb / qb.cs
        s_now = self.GAL * sa - sb
        fit = self.fit_(self.series_(ctx, prod) + [s_now])
        z = (s_now - fit["mu"]) / fit["sd"] if fit else None
        return {"qa": qa, "qb": qb, "ma": ma, "mb": mb, "sa": sa, "sb": sb, "s": s_now, "fit": fit, "z": z}

    def on_tick(self, ctx):
        wd, hr = self.clock_(ctx.now)
        near_close = wd == 4 and hr >= 22.0 - self.p.close_h
        mem = ctx.memory
        held = [t for t in self.PRODS if ctx.perp_pos(t)]
        pw = ctx.perp_pos(self.W)

        # ---- manage an open position (legs repaired or flattened first)
        if held or pw:
            if near_close:
                return self.flat_(ctx, "weekend flatten")
            if mem.get("exiting"):                          # finish a partly filled exit
                return self.flat_(ctx, "finish exit")
            st = mem.get("st") or {}
            prod = held[0] if len(held) == 1 else None
            if prod is None:
                mem["cool"] = ctx.now + self.p.cool_h * 3600
                return self.flat_(ctx, "broken legs")
            v = self.view_(ctx, prod)
            if v is None:
                return
            pa = ctx.perp_pos(prod)
            side = st.get("side") or (1 if pa > 0 else -1)
            if not (pa * side > 0 and pw * side < 0):
                mem["cool"] = ctx.now + self.p.cool_h * 3600
                return self.flat_(ctx, "broken legs")
            bbl_a, bbl_w = abs(pa) * v["qa"].cs / self.GAL, abs(pw) * v["qb"].cs     # barrels per leg
            if abs(bbl_a - bbl_w) > 0.25 * max(bbl_a, bbl_w):
                if bbl_a > bbl_w:
                    ctx.perp_order(prod, -(side) * (bbl_a - bbl_w) * self.GAL / v["qa"].cs, fair=v["ma"],
                                   tag="rebalance", reduce_only=True)
                else:
                    ctx.perp_order(self.W, side * (bbl_w - bbl_a) / v["qb"].cs, fair=v["mb"],
                                   tag="rebalance", reduce_only=True)
                return
            z, fit = v["z"], v["fit"]
            age = (ctx.now - st.get("t0", ctx.now)) / 1800.0
            reason = None
            if z is None:
                reason = "fit lost"
            elif side * z > -self.p.z_out:                 # back to the mean (or through it)
                reason = "take profit"
            elif -side * z > self.p.z_stop:
                reason = "stop z"
            elif age > self.p.hold_hl * st.get("hl", fit["hl"] if fit else 100.0):
                reason = "time stop"
            if reason:
                if reason != "take profit":
                    mem["cool"] = ctx.now + self.p.cool_h * 3600
                self.flat_(ctx, reason)
                mem["st"] = {}
            return

        # ---- flat: look for the best qualifying crack
        mem["st"] = {}
        mem["exiting"] = False
        if near_close or (wd == 4 and hr >= 22.0 - self.p.noentry_h) or ctx.now < mem.get("cool", 0):
            return
        best = None
        for prod in self.PRODS:
            v = self.view_(ctx, prod)
            if v is None or v["fit"] is None:
                continue
            fit, z = v["fit"], v["z"]
            if abs(z) < self.p.z_in or abs(z) >= self.p.z_stop or not (self.p.hl_min <= fit["hl"] <= self.p.hl_max):
                continue
            ca, cb = ctx.perp_cost_bps(prod), ctx.perp_cost_bps(self.W)
            if ca is None or cb is None:
                continue
            dev = abs(v["s"] - fit["mu"])
            leg = 0.5 * (self.GAL * v["sa"] + v["sb"])                      # $ per barrel of one leg
            gain_bps = (1.0 - self.p.z_out / abs(z)) * dev / leg * 1e4
            if gain_bps < self.p.margin * (ca + cb):
                continue
            if best is None or abs(z) > abs(best[1]["z"]):
                best = (prod, v)
        if best is None:
            return
        prod, v = best
        fit, z = v["fit"], v["z"]
        side = -1 if z > 0 else 1                                           # +1 = long product / short crude
        n = self.p.notional * (ctx.limits.size_mult or 1.0)
        n = min(n, 0.45 * ctx.free_cash, self.p.depth_frac * self.depth_(v["qa"], side),
                self.p.depth_frac * self.depth_(v["qb"], -side))
        leg = 0.5 * (self.GAL * v["sa"] + v["sb"])
        bbl = math.floor(n / leg * 100) / 100.0
        qa_n = math.floor(bbl * self.GAL / v["qa"].cs * 100) / 100.0
        qb_n = math.floor(bbl / v["qb"].cs * 100) / 100.0
        if n < 50 or qa_n <= 0 or qb_n <= 0:
            return
        half = 0.5 * (v["s"] - fit["mu"]) * (1.0 - self.p.z_out / abs(z))   # expected $/bbl move, split in two
        fa, fb = (v["sa"] - half / self.GAL) * v["qa"].cs, (v["sb"] + half) * v["qb"].cs
        ctx.perp_order(prod, side * qa_n, fair=fa, tag="crack %+d z=%.2f" % (side, z))
        ctx.perp_order(self.W, -side * qb_n, fair=fb, tag="crack leg z=%.2f" % z)
        mem["st"] = {"side": side, "t0": ctx.now, "hl": fit["hl"], "z0": z, "prod": prod}
        ctx.log("enter %s %+d z=%.2f hl=%.0f bars" % (prod, side, z, fit["hl"]))
    # EVOLVE-BLOCK-END
