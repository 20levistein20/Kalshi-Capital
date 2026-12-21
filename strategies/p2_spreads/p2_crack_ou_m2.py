"""Diesel and RBOB crack spreads against WTI on the perps, traded as an Ornstein-Uhlenbeck mean reversion.

Crack = 42 x product ($/gal) - WTI ($/bbl), in $/bbl. For each product (diesel, RBOB) the bot refits
ds = a + b * s by OLS on the last n 30-minute bars, needs a mean-reverting fit (b < 0, t-stat bound,
half-life window) and trades the product whose live crack is furthest from its fitted mean, but only when
the expected reversion pays the round-trip cost of both legs with a margin. Legs are one barrel of product
against one barrel of crude (barrel-matched), exit near z = 0, stop on |z| or about three half-lives, and
the book is flat before the Friday close.

Mutant m2 of P2-04 (m1 keeps only open-book bars) with ONE behavioural change: a holiday and early-close
guard. The perp SDK quote exposes `open` and (only while closed) `next_open`, but no next-close field, so the
guard is a deterministic US-exchange-holiday calendar computed from ctx.now (new year, MLK, Presidents, Good
Friday, Memorial, Juneteenth, July 4, Labor, Thanksgiving and the day after, Christmas; weekend dates observed
on the Friday or Monday). On the eve of a holiday (and on the day after Thanksgiving) the bot assumes an early
close at hol_close_utc: no entries from hol_noentry_h before it, flat from hol_flat_h before it. On the holiday
itself it neither enters nor holds. Everything else (fit, gates, Friday flatten) is unchanged. The per-tick
funnel lines through ctx.log (joint open bars have/need, fit status, z, rejecting gate) are non-behavioural."""
import datetime
import math

from engine.sdk import Strategy


class CrackOUHolidayGuard(Strategy):
    NAME = "Diesel/RBOB crack holiday guard"
    POD = "P2"
    CADENCE = "slow"
    THESIS = ("Refiners and blenders arbitrage product margins back toward their seasonal-ish norm, so "
              "crack spreads that stretch on product-specific flow, rolls or a crude move the product has "
              "not yet followed revert; the other side is outright product and crude flow that ignores "
              "the margin. Wrong if, after 40 round trips, crack trades net of fees and funding lose "
              "money or realised half-lives exceed 3x the entry estimate, or if a position is still open "
              "at a product perp's early holiday close (the guard failed).")
    PARAMS = {"n": 336, "min_bars": 96, "z_in": 2.0, "z_out": 0.3, "z_stop": 4.0, "hl_min": 4.0,
              "hl_max": 240.0, "t_max": -1.5, "hold_hl": 3.0, "margin": 1.1, "notional": 2500.0,
              "close_h": 2.0, "noentry_h": 6.0, "cool_h": 8.0, "depth_frac": 0.4,
              "max_bar_sp_bps": 50.0, "hol_close_utc": 20.0, "hol_flat_h": 3.0, "hol_noentry_h": 8.0}
    BANDS = {"z_in": [1.5, 3.5], "notional": [0.0, 4000.0], "hl_max": [96.0, 480.0], "max_bar_sp_bps": [20.0, 100.0],
             "hol_close_utc": [16.0, 20.4], "hol_flat_h": [2.0, 6.0], "hol_noentry_h": [4.0, 14.0]}

    # EVOLVE-BLOCK-START
    PRODS = ("KXDIESELFUTURE", "KXRBOBFUTURE")     # product legs (1 contract = 1 gallon, $/gal)
    W = "KXWTIFUTURE"                              # crude leg
    GAL = 42.0
    SHORT = {"KXDIESELFUTURE": "DSL", "KXRBOBFUTURE": "RBOB"}

    @staticmethod
    def clock_(ts):
        days = int(ts // 86400)
        return (days + 3) % 7, (ts % 86400) / 3600.0       # Monday = 0, hour UTC

    # ---- holiday calendar (deterministic, from ctx.now only; the SDK quote has no next-close field)
    @staticmethod
    def nth_(y, m, wd, n):
        """n-th weekday wd (Monday = 0) of month m, or the last one when n = -1."""
        if n > 0:
            d = datetime.date(y, m, 1)
            return d + datetime.timedelta(days=(wd - d.weekday()) % 7 + 7 * (n - 1))
        last = datetime.date(y + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1)
        return last - datetime.timedelta(days=(last.weekday() - wd) % 7)

    @staticmethod
    def easter_(y):
        a, b, c = y % 19, y // 100, y % 100
        d, e, f = b // 4, b % 4, (b + 8) // 25
        g = (b - f + 1) // 3
        h = (19 * a + b - d - g + 15) % 30
        i, k = c // 4, c % 4
        l = (32 + 2 * e + 2 * i - h - k) % 7
        m = (a + 11 * h + 22 * l) // 451
        t = h + l - 7 * m + 114
        return datetime.date(y, t // 31, t % 31 + 1)

    def hols_(self, y):
        """{date: name} of the exchange holidays in year y; fixed dates on a weekend are observed Friday or Monday
        (new year on a Saturday is not observed on the Friday)."""
        out = {}
        one = datetime.timedelta(days=1)
        for mo, dy, name in ((1, 1, "New Year"), (6, 19, "Juneteenth"), (7, 4, "July 4"), (12, 25, "Christmas")):
            d = datetime.date(y, mo, dy)
            if d.weekday() == 5 and name != "New Year":
                d -= one
            elif d.weekday() == 6:
                d += one
            if not (name == "New Year" and d.weekday() == 5):
                out[d] = name
        out[self.nth_(y, 1, 0, 3)] = "MLK"
        out[self.nth_(y, 2, 0, 3)] = "Presidents"
        out[self.easter_(y) - 2 * one] = "Good Friday"
        out[self.nth_(y, 5, 0, -1)] = "Memorial"
        out[self.nth_(y, 9, 0, 1)] = "Labor"
        out[self.nth_(y, 11, 3, 4)] = "Thanksgiving"
        return out

    def cal_(self, ts):
        """(holiday today, holiday tomorrow, early-close day) as names or None, for the UTC date of ts."""
        d = datetime.date.fromordinal(719163 + int(ts // 86400))
        nx = d + datetime.timedelta(days=1)
        hs = self.hols_(d.year)
        hs.update(self.hols_(nx.year))
        early = "after Thanksgiving" if (d - datetime.timedelta(days=1)) in hs and \
            hs[d - datetime.timedelta(days=1)] == "Thanksgiving" else None
        return hs.get(d), (None if d in hs else hs.get(nx)), early

    def guard_(self, ts):
        """(flatten now, no new entries, label). Holiday: both, all day. Eve or day after Thanksgiving: an
        early close at hol_close_utc is assumed; no entries from hol_noentry_h before it, flat from hol_flat_h."""
        hol, eve, early = self.cal_(ts)
        hr = (ts % 86400) / 3600.0
        if hol:
            return True, True, "holiday " + hol
        if eve or early:
            lab = ("eve of " + eve) if eve else early
            return hr >= self.p.hol_close_utc - self.p.hol_flat_h, hr >= self.p.hol_close_utc - self.p.hol_noentry_h, lab
        return False, False, "-"

    # ---- non-behavioural funnel counters (ctx.log only)
    def funnel_(self, ctx, views, verdict):
        wd, hr = self.clock_(ctx.now)
        ctx.log("cal %s %04.1fZ guard=%s flat=%d noent=%d" % (("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[wd], hr,
                                                              self.gl_[2], self.gl_[0], self.gl_[1]))
        for prod in views:
            f = self.fun_.get(prod) or {}
            v = views[prod]
            ctx.log("%s joint %s/%d fit %s z=%s" % (self.SHORT[prod], f.get("jn", "?"), self.p.min_bars, f.get("fit", "-"),
                                                    ("%+.2f" % v["z"]) if v and v["z"] is not None else "-"))
        ctx.log("verdict %s" % verdict)

    def open_(self, ctx, tk):
        """{ts: underlying mid} for the bars of tk whose book was open (bar spread <= max_bar_sp_bps of mid)."""
        mid = ctx.perp_hist(tk, "mid", "bars", None, True)
        sp = dict(ctx.perp_hist(tk, "spread", "bars", None, True))
        lim = self.p.max_bar_sp_bps * 1e-4
        return {t: v for t, v in mid if v and sp.get(t) is not None and sp[t] <= lim * v}

    def series_(self, ctx, prod):
        ha, hb = self.open_(ctx, prod), self.open_(ctx, self.W)
        both = sorted(set(ha) & set(hb))
        self.fun_.setdefault(prod, {})["jn"] = len(both)
        ts = both[-self.p.n:]
        return [self.GAL * ha[t] - hb[t] for t in ts]

    def fit_(self, s):
        """OU fit on ds = a + b s. Returns dict or None when not a usable mean-reverting fit (self.why_ says why)."""
        m = len(s) - 1
        if m < self.p.min_bars:
            self.why_ = "short %d/%d" % (m, self.p.min_bars)
            return None
        x, y = s[:-1], [s[i + 1] - s[i] for i in range(m)]
        mx, my = sum(x) / m, sum(y) / m
        sxx = sum((v - mx) ** 2 for v in x)
        if sxx <= 1e-12:
            self.why_ = "flat"
            return None
        b = sum((x[i] - mx) * (y[i] - my) for i in range(m)) / sxx
        a = my - b * mx
        sse = sum((y[i] - a - b * x[i]) ** 2 for i in range(m))
        rv = sse / max(1, m - 2)
        if rv <= 0 or b >= 0:
            self.why_ = "b>=0"
            return None
        t = b / math.sqrt(rv / sxx)
        phi = 1.0 + b
        if not (0.0 < phi < 1.0) or t > self.p.t_max:
            self.why_ = "t=%.2f>tmax" % t
            return None
        hl = math.log(2.0) / -math.log(phi)
        mu = -a / b
        sd = math.sqrt(rv / (1.0 - phi * phi))
        ms = sum(s) / len(s)
        ssd = math.sqrt(sum((v - ms) ** 2 for v in s) / len(s))
        if abs(mu - ms) > 2.0 * ssd or sd <= 0:
            self.why_ = "mu off sample"
            return None
        self.why_ = "ok hl=%.0f t=%.2f mu=%.2f sd=%.2f" % (hl, t, mu, sd)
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
        fn = self.fun_.setdefault(prod, {})
        qa, qb = ctx.perp(prod), ctx.perp(self.W)
        if not qa or not qb or not qa.open or not qb.open or not qa.cs or not qb.cs:
            self.series_(ctx, prod)                           # joint-bar count for the funnel line
            fn["fit"] = "no live book"
            return None
        ma, mb = ctx.perp_mid(prod), ctx.perp_mid(self.W)
        if not ma or not mb:
            self.series_(ctx, prod)
            fn["fit"] = "no mid"
            return None
        sa, sb = ma / qa.cs, mb / qb.cs
        s_now = self.GAL * sa - sb
        fit = self.fit_(self.series_(ctx, prod) + [s_now])
        fn["fit"] = self.why_
        z = (s_now - fit["mu"]) / fit["sd"] if fit else None
        return {"qa": qa, "qb": qb, "ma": ma, "mb": mb, "sa": sa, "sb": sb, "s": s_now, "fit": fit, "z": z}

    def on_tick(self, ctx):
        wd, hr = self.clock_(ctx.now)
        self.fun_ = {}
        self.why_ = "-"
        h_flat, h_noent, h_lab = self.guard_(ctx.now)
        self.gl_ = (int(h_flat), int(h_noent), h_lab)
        near_close = (wd == 4 and hr >= 22.0 - self.p.close_h) or h_flat
        why_close = "holiday flatten" if h_flat else "weekend flatten"
        mem = ctx.memory
        held = [t for t in self.PRODS if ctx.perp_pos(t)]
        pw = ctx.perp_pos(self.W)

        # ---- manage an open position (legs repaired or flattened first)
        if held or pw:
            if near_close:
                self.funnel_(ctx, {}, "flatten (%s)" % why_close)
                return self.flat_(ctx, why_close)
            if mem.get("exiting"):                          # finish a partly filled exit
                self.funnel_(ctx, {}, "finish exit")
                return self.flat_(ctx, "finish exit")
            st = mem.get("st") or {}
            prod = held[0] if len(held) == 1 else None
            if prod is None:
                mem["cool"] = ctx.now + self.p.cool_h * 3600
                self.funnel_(ctx, {}, "broken legs held=%d" % len(held))
                return self.flat_(ctx, "broken legs")
            v = self.view_(ctx, prod)
            if v is None:
                self.funnel_(ctx, {prod: None}, "holding, no live view")
                return
            pa = ctx.perp_pos(prod)
            side = st.get("side") or (1 if pa > 0 else -1)
            if not (pa * side > 0 and pw * side < 0):
                mem["cool"] = ctx.now + self.p.cool_h * 3600
                self.funnel_(ctx, {prod: v}, "broken legs")
                return self.flat_(ctx, "broken legs")
            bbl_a, bbl_w = abs(pa) * v["qa"].cs / self.GAL, abs(pw) * v["qb"].cs     # barrels per leg
            if abs(bbl_a - bbl_w) > 0.25 * max(bbl_a, bbl_w):
                self.funnel_(ctx, {prod: v}, "rebalance")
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
            self.funnel_(ctx, {prod: v}, "holding %+d age=%.0f bars exit=%s" % (side, age, reason))
            if reason:
                if reason != "take profit":
                    mem["cool"] = ctx.now + self.p.cool_h * 3600
                self.flat_(ctx, reason)
                mem["st"] = {}
            return

        # ---- flat: look for the best qualifying crack
        mem["st"] = {}
        mem["exiting"] = False
        views = {prod: self.view_(ctx, prod) for prod in self.PRODS}
        if near_close or (wd == 4 and hr >= 22.0 - self.p.noentry_h) or h_noent or ctx.now < mem.get("cool", 0):
            blk = "holiday guard" if (h_flat or h_noent) else ("cooldown" if ctx.now < mem.get("cool", 0) else "friday")
            return self.funnel_(ctx, views, "blocked: " + blk)
        best = None
        rej = []
        for prod in self.PRODS:
            v = views[prod]
            if v is None or v["fit"] is None:
                rej.append("%s no fit" % self.SHORT[prod])
                continue
            fit, z = v["fit"], v["z"]
            if abs(z) < self.p.z_in or abs(z) >= self.p.z_stop or not (self.p.hl_min <= fit["hl"] <= self.p.hl_max):
                rej.append("%s %s" % (self.SHORT[prod], "hl" if abs(self.p.z_in) <= abs(z) < self.p.z_stop else "|z| gate"))
                continue
            ca, cb = ctx.perp_cost_bps(prod), ctx.perp_cost_bps(self.W)
            if ca is None or cb is None:
                rej.append("%s cost none" % self.SHORT[prod])
                continue
            dev = abs(v["s"] - fit["mu"])
            leg = 0.5 * (self.GAL * v["sa"] + v["sb"])                      # $ per barrel of one leg
            gain_bps = (1.0 - self.p.z_out / abs(z)) * dev / leg * 1e4
            if gain_bps < self.p.margin * (ca + cb):
                rej.append("%s margin %.0f<%.0fbps" % (self.SHORT[prod], gain_bps, self.p.margin * (ca + cb)))
                continue
            if best is None or abs(z) > abs(best[1]["z"]):
                best = (prod, v)
        if best is None:
            return self.funnel_(ctx, views, "no entry: " + "; ".join(rej))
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
            return self.funnel_(ctx, views, "qualified %s but size n=%.0f too small" % (self.SHORT[prod], n))
        half = 0.5 * (v["s"] - fit["mu"]) * (1.0 - self.p.z_out / abs(z))   # expected $/bbl move, split in two
        fa, fb = (v["sa"] - half / self.GAL) * v["qa"].cs, (v["sb"] + half) * v["qb"].cs
        ctx.perp_order(prod, side * qa_n, fair=fa, tag="crack %+d z=%.2f" % (side, z))
        ctx.perp_order(self.W, -side * qb_n, fair=fb, tag="crack leg z=%.2f" % z)
        mem["st"] = {"side": side, "t0": ctx.now, "hl": fit["hl"], "z0": z, "prod": prod}
        self.funnel_(ctx, views, "ENTER %s %+d" % (self.SHORT[prod], side))
        ctx.log("enter %s %+d z=%.2f hl=%.0f bars" % (prod, side, z, fit["hl"]))
    # EVOLVE-BLOCK-END
