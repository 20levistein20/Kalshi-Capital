"""Brent-WTI spread on the two crude perps, traded as an Ornstein-Uhlenbeck mean reversion, robust to a bad print.

Spread s = Brent - WTI in $/bbl (underlying units, perp price / contract size). Every tick the bot
refits ds = a + b * s on the last n 30-minute bars (OLS), reads kappa/half-life/long-run mean/stationary
sd from the fit and refuses to trade unless the fit is mean reverting (b < 0, t-stat below a bound,
half-life inside a window). It enters dollar-neutral legs when the live spread is |z| away from the fitted
mean AND the expected reversion pays the round-trip cost of both legs with a margin, exits near z = 0,
stops on a large |z| or after about three half-lives, and is flat before the Friday close.

Mutant of the parent with ONE change: a single bad print (a one-bar jump of the spread and an equally fast
snap back) must not poison the OU fit nor trigger an entry or a stop. The fit drops every step whose
|ds| exceeds k_mad times the median absolute deviation of the steps, together with the points after it
until the series is back within that threshold of its pre-jump level; a live spread that jumped more than
that threshold from the previous bar is a print-versus-book disagreement, so no entry is opened on it and
the z stop is not triggered by it."""
import math

from engine.sdk import Strategy


class BrentWtiOURobust(Strategy):
    NAME = "Brent-WTI OU robust"
    POD = "P2"
    CADENCE = "slow"
    THESIS = ("Brent-WTI is pulled back by arbitrage through shipping, export and refinery flows, so rolls, "
              "outright flow and venue-specific shocks push it off its mean and the physical arbitrage "
              "closes it; the other side is directional crude flow that does not care about the spread. "
              "Wrong if, after 40 round trips, spread trades net of fees and funding lose money or the "
              "fitted half-life of live trades exceeds 3x its entry estimate.")
    PARAMS = {"n": 336, "min_bars": 96, "z_in": 2.0, "z_out": 0.3, "z_stop": 4.0, "hl_min": 4.0,
              "hl_max": 240.0, "t_max": -1.5, "hold_hl": 3.0, "margin": 1.1,
              "notional": 2500.0, "close_h": 2.0, "noentry_h": 6.0, "cool_h": 8.0, "depth_frac": 0.4,
              "k_mad": 6.0}
    BANDS = {"z_in": [1.5, 3.5], "notional": [0.0, 4000.0], "hl_max": [96.0, 480.0], "k_mad": [4.0, 10.0]}

    # EVOLVE-BLOCK-START
    A = "KXBRENTFUTURE"      # long-spread leg (long Brent = long spread)
    B = "KXWTIFUTURE"       # short-spread leg

    @staticmethod
    def clock_(ts):
        days = int(ts // 86400)
        return (days + 3) % 7, (ts % 86400) / 3600.0       # Monday = 0, hour UTC

    def series_(self, ctx):
        ha = dict(ctx.perp_hist(self.A, "mid", "bars", self.p.n, True))
        hb = dict(ctx.perp_hist(self.B, "mid", "bars", self.p.n, True))
        ts = sorted(set(ha) & set(hb))
        return [ha[t] - hb[t] for t in ts]

    @staticmethod
    def median_(v):
        w = sorted(v)
        k = len(w)
        return 0.0 if k == 0 else (w[k // 2] if k % 2 else 0.5 * (w[k // 2 - 1] + w[k // 2]))

    def thr_(self, s):
        """Jump threshold k_mad x MAD of the one-bar steps of s; None when the steps carry no scale."""
        if len(s) < 3:
            return None
        d = [s[i + 1] - s[i] for i in range(len(s) - 1)]
        md = self.median_(d)
        mad = self.median_([abs(v - md) for v in d])
        return self.p.k_mad * mad if mad > 1e-9 else None

    def clean_(self, s):
        """Masks (step_ok, point_ok): a step beyond the threshold is dropped, and when the series comes back
        within the threshold of its pre-jump level the whole excursion (steps and points) is dropped too."""
        n = len(s)
        step_ok, pt_ok = [True] * max(0, n - 1), [True] * n
        thr = self.thr_(s)
        if thr is None:
            return step_ok, pt_ok
        i = 0
        while i < n - 1:
            if abs(s[i + 1] - s[i]) > thr:
                step_ok[i] = False
                j = i + 1
                while j < n and abs(s[j] - s[i]) > thr:
                    j += 1
                if j < n:                                   # reverted: the excursion was a bad print
                    for q in range(i, j):
                        step_ok[q] = False
                    for q in range(i + 1, j):
                        pt_ok[q] = False
                    i = j
                    continue
            i += 1
        return step_ok, pt_ok

    def jump_(self, hist, s_now):
        """True when the live spread jumped from the previous bar by more than the threshold."""
        thr = self.thr_(hist)
        return bool(thr is not None and hist and abs(s_now - hist[-1]) > thr)

    def fit_(self, s):
        """OU fit on ds = a + b s over the clean steps. Returns dict or None when not a usable mean-reverting fit."""
        step_ok, pt_ok = self.clean_(s)
        idx = [i for i in range(len(s) - 1) if step_ok[i] and pt_ok[i] and pt_ok[i + 1]]
        m = len(idx)
        if m < self.p.min_bars:
            return None
        x, y = [s[i] for i in idx], [s[i + 1] - s[i] for i in idx]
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
        sc = [v for v, ok in zip(s, pt_ok) if ok]
        ms = sum(sc) / len(sc)
        ssd = math.sqrt(sum((v - ms) ** 2 for v in sc) / len(sc))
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
        for t in (self.A, self.B):
            if ctx.perp_pos(t):
                ctx.perp_close(t, tag=why)

    def on_tick(self, ctx):
        qa, qb = ctx.perp(self.A), ctx.perp(self.B)
        if not qa or not qb or not qa.open or not qb.open:
            return
        ma, mb = ctx.perp_mid(self.A), ctx.perp_mid(self.B)
        if not ma or not mb or not qa.cs or not qb.cs:
            return
        sa, sb = ma / qa.cs, mb / qb.cs
        s_now = sa - sb
        wd, hr = self.clock_(ctx.now)
        near_close = wd == 4 and hr >= 22.0 - self.p.close_h
        mem = ctx.memory
        pa, pb = ctx.perp_pos(self.A), ctx.perp_pos(self.B)
        hist = self.series_(ctx)
        fit = self.fit_(hist + [s_now])
        jump = self.jump_(hist, s_now)                     # live spread vs previous bar: print-vs-book disagreement
        z = (s_now - fit["mu"]) / fit["sd"] if fit else None

        # ---- manage an open position (legs repaired or flattened first)
        if pa or pb:
            if mem.get("exiting"):                          # finish a partly filled exit, no new view
                return self.flat_(ctx, "finish exit")
            st = mem.get("st") or {}
            side = st.get("side") or (1 if pa > 0 else -1)
            if near_close:
                return self.flat_(ctx, "weekend flatten")
            ok = pa * side > 0 and pb * side < 0
            if not ok:
                mem["cool"] = ctx.now + self.p.cool_h * 3600
                return self.flat_(ctx, "broken legs")
            na, nb = abs(pa) * ma, abs(pb) * mb
            if abs(na - nb) > 0.25 * max(na, nb):
                big, mid_big, tgt = (self.A, ma, nb) if na > nb else (self.B, mb, na)
                ctx.perp_order(big, (tgt / mid_big - abs(ctx.perp_pos(big))) * (1 if ctx.perp_pos(big) > 0 else -1),
                               fair=mid_big, tag="rebalance", reduce_only=True)
                return
            held = (ctx.now - st.get("t0", ctx.now)) / 1800.0
            reason = None
            if z is None:
                reason = "fit lost"
            elif side * z > -self.p.z_out:                 # back to the mean (or through it)
                reason = "take profit"
            elif -side * z > self.p.z_stop and not jump:   # a one-bar jump is not a stop signal
                reason = "stop z"
            elif held > self.p.hold_hl * st.get("hl", fit["hl"] if fit else 100.0):
                reason = "time stop"
            if reason:
                if reason != "take profit":
                    mem["cool"] = ctx.now + self.p.cool_h * 3600
                self.flat_(ctx, reason)
                mem["st"] = {}
            return

        # ---- flat: look for an entry
        mem["st"] = {}
        mem["exiting"] = False
        if fit is None or z is None or near_close or jump:
            return
        if wd == 4 and hr >= 22.0 - self.p.noentry_h:
            return
        if ctx.now < mem.get("cool", 0):
            return
        if abs(z) < self.p.z_in or abs(z) >= self.p.z_stop or not (self.p.hl_min <= fit["hl"] <= self.p.hl_max):
            return
        ca, cb = ctx.perp_cost_bps(self.A), ctx.perp_cost_bps(self.B)
        if ca is None or cb is None:
            return
        dev = abs(s_now - fit["mu"])
        gain_bps = (1.0 - self.p.z_out / abs(z)) * dev / (0.5 * (sa + sb)) * 1e4      # per $ of notional in each leg
        if gain_bps < self.p.margin * (ca + cb):
            return
        side = -1 if z > 0 else 1                                       # +1 = long Brent / short WTI
        n = self.p.notional * (ctx.limits.size_mult or 1.0)
        n = min(n, 0.45 * ctx.free_cash, self.p.depth_frac * self.depth_(qa, side),
                self.p.depth_frac * self.depth_(qb, -side))
        if n < 50:
            return
        qa_n, qb_n = math.floor(n / ma * 100) / 100.0, math.floor(n / mb * 100) / 100.0
        if qa_n <= 0 or qb_n <= 0:
            return
        half = 0.5 * (s_now - fit["mu"]) 
        fa, fb = (sa - half) * qa.cs, (sb + half) * qb.cs        # fair per contract after the expected move
        ctx.perp_order(self.A, side * qa_n, fair=fa, tag="spread %+d z=%.2f" % (side, z))
        ctx.perp_order(self.B, -side * qb_n, fair=fb, tag="spread leg z=%.2f" % z)
        mem["st"] = {"side": side, "t0": ctx.now, "hl": fit["hl"], "z0": z}
        ctx.log("enter %+d z=%.2f hl=%.0f bars" % (side, z, fit["hl"]))
    # EVOLVE-BLOCK-END
