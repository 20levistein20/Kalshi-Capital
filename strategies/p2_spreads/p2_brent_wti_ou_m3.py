"""Brent-WTI spread on the two crude perps, traded as an Ornstein-Uhlenbeck mean reversion.

Spread s = Brent - WTI in $/bbl (underlying units, perp price / contract size). Every tick the bot
refits ds = a + b * s on the last n 30-minute bars (OLS), reads kappa/half-life/long-run mean/stationary
sd from the fit and refuses to trade unless the fit is mean reverting (b < 0, t-stat below a bound,
half-life inside a window). It enters dollar-neutral legs when the live spread is |z| away from the fitted
mean AND the expected reversion pays the round-trip cost of both legs with a margin, exits near z = 0,
stops on a large |z| or after about three half-lives, and is flat before the Friday close.

Mutant m2 of P2-01 with ONE change: the spread series is built from open-book bars only. The engine's 30-minute
bars keep recording while the book is closed (weekend: Fri ~22:00 to Sun 23:00 UTC), with a stale wide-book
mid: on 2026-12-19/20 every closed bar read Brent-WTI 9.80 $/bbl against 7.79-7.89 on the open book, a fake
level about 6 within-week sd away, filling 46 of the first 52 bars and about 98 (Fri 22:00 to Sun 23:00) of every
week of bars. A bar
is kept only when both legs' bar spread is at most max_bar_sp_bps of that leg's mid (open book ~5 bps; closed
Brent ~1000 bps, WTI ~175 bps).

Mutant m3 of P2-03 (m2) with ONE behavioural change: a holiday / early-close guard. The engine's quote carries
no next_close field (only next_open, engine/adapters/perps.py), so the guard is a deterministic US-exchange
holiday calendar computed from ctx.now: full-closure days (New Year's Day, MLK, Presidents, Good Friday,
Memorial, Juneteenth, July 4, Labor, Thanksgiving, Christmas; a Saturday date also closes the Friday, a Sunday
date the Monday) and early-close days (Dec 24, July 3, the day after Thanksgiving). The bot is flattened from
hol_flat_h UTC on the last trading day before a closure and on early-close days, stays flat through the closure
session, and opens nothing within hol_noentry_h hours of the next such flatten time. Calendar rules are an
assumption about the venue, not read from it. Funnel log lines are non-behavioural."""
import math

from engine.sdk import Strategy


class BrentWtiOUOpenBook(Strategy):
    NAME = "Brent-WTI OU open-book"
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
              "max_bar_sp_bps": 50.0,
              "hol_flat_h": 15.0, "hol_noentry_h": 18.0}
    BANDS = {"z_in": [1.5, 3.5], "notional": [0.0, 4000.0], "hl_max": [96.0, 480.0], "max_bar_sp_bps": [20.0, 100.0],
             "hol_flat_h": [11.0, 19.0], "hol_noentry_h": [6.0, 36.0]}

    # EVOLVE-BLOCK-START
    A = "KXBRENTFUTURE"      # long-spread leg (long Brent = long spread)
    B = "KXWTIFUTURE"       # short-spread leg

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

    def series_(self, ctx):
        ha, hb = self.open_(ctx, self.A), self.open_(ctx, self.B)
        both = sorted(set(ha) & set(hb))
        self.cnt = (len(ha), len(hb), len(both))       # funnel counters (log only)
        ts = both[-self.p.n:]
        return [ha[t] - hb[t] for t in ts]

    def fit_(self, s):
        """OU fit on ds = a + b s. Returns dict or None when not a usable mean-reverting fit."""
        self.why = "ok"
        m = len(s) - 1
        if m < self.p.min_bars:
            self.why = "bars"
            return None
        x, y = s[:-1], [s[i + 1] - s[i] for i in range(m)]
        mx, my = sum(x) / m, sum(y) / m
        sxx = sum((v - mx) ** 2 for v in x)
        if sxx <= 1e-12:
            self.why = "flat"
            return None
        b = sum((x[i] - mx) * (y[i] - my) for i in range(m)) / sxx
        a = my - b * mx
        sse = sum((y[i] - a - b * x[i]) ** 2 for i in range(m))
        rv = sse / max(1, m - 2)
        if rv <= 0 or b >= 0:
            self.why = "b>=0"
            return None
        t = b / math.sqrt(rv / sxx)
        phi = 1.0 + b
        if not (0.0 < phi < 1.0) or t > self.p.t_max:
            self.why = "t=%.2f" % t
            return None
        hl = math.log(2.0) / -math.log(phi)
        mu = -a / b
        sd = math.sqrt(rv / (1.0 - phi * phi))
        ms = sum(s) / len(s)
        ssd = math.sqrt(sum((v - ms) ** 2 for v in s) / len(s))
        if abs(mu - ms) > 2.0 * ssd or sd <= 0:
            self.why = "mu far"
            return None
        return {"hl": hl, "mu": mu, "sd": sd, "t": t}

    @staticmethod
    def civil_(dn):
        """Day number since 1970-01-01 -> (year, month, day), proleptic Gregorian."""
        z = dn + 719468
        era = z // 146097
        doe = z - era * 146097
        yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
        doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
        mp = (5 * doy + 2) // 153
        d = doy - (153 * mp + 2) // 5 + 1
        m = mp + 3 if mp < 10 else mp - 9
        return yoe + era * 400 + (1 if m <= 2 else 0), m, d

    @staticmethod
    def dnum_(y, m, d):
        y -= 1 if m <= 2 else 0
        era = y // 400
        yoe = y - era * 400
        doy = (153 * (m - 3 if m > 2 else m + 9) + 2) // 5 + d - 1
        return era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy - 719468

    def nth_(self, y, m, wd, n):
        """n-th weekday wd (Monday = 0) of the month; n = -1 is the last one."""
        if n > 0:
            first = self.dnum_(y, m, 1)
            return first + (wd - (first + 3) % 7) % 7 + 7 * (n - 1)
        last = self.dnum_(y + (1 if m == 12 else 0), 1 if m == 12 else m + 1, 1) - 1
        return last - ((last + 3) % 7 - wd) % 7

    def holidays_(self, y):
        """(closure days, early-close days) of year y as day numbers; rule based, no hard-coded dates per year."""
        a, b, c = y % 19, y // 100, y % 100
        f = (b + 8) // 25
        g = (b - f + 1) // 3
        h = (19 * a + b - b // 4 - g + 15) % 30
        l = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
        k = (a + 11 * h + 22 * l) // 451
        easter = self.dnum_(y, (h + l - 7 * k + 114) // 31, (h + l - 7 * k + 114) % 31 + 1)
        closed = {easter - 2, self.nth_(y, 1, 0, 3), self.nth_(y, 2, 0, 3), self.nth_(y, 5, 0, -1),
                  self.nth_(y, 9, 0, 1)}
        thx = self.nth_(y, 11, 3, 4)
        closed.add(thx)
        for m, d in ((1, 1), (6, 19), (7, 4), (12, 25)):
            dn = self.dnum_(y, m, d)
            closed.add(dn)
            wd = (dn + 3) % 7
            if wd == 5:
                closed.add(dn - 1)                          # Saturday holiday: the Friday is observed
            elif wd == 6:
                closed.add(dn + 1)                          # Sunday holiday: the Monday is observed
        early = {thx + 1, self.dnum_(y, 12, 24), self.dnum_(y, 7, 3)}
        return closed, early

    def hol_(self, ts):
        """(flat_now, hours to the next holiday flatten start or None). Starts are: hol_flat_h UTC on the last
        trading day before a closure and on early-close days; one hour before 00:00 UTC of a closure day (the
        closure session runs 23:00 UTC to 23:00 UTC)."""
        dn = int(ts // 86400)
        closed, early = set(), set()
        for yy in (self.civil_(dn)[0], self.civil_(dn)[0] + 1):
            c_, e_ = self.holidays_(yy)
            closed |= c_
            early |= e_
        flat, nxt = False, None
        for dd in range(dn, dn + 8):
            wd = (dd + 3) % 7
            wins = []
            if dd in closed and wd < 5:
                wins.append((dd * 86400 - 3600, dd * 86400 + 82800))
            if wd < 5 and dd not in closed:
                nd = dd + (1 if wd < 4 else 7 - wd)         # next weekday
                if dd in early or nd in closed:
                    wins.append((dd * 86400 + self.p.hol_flat_h * 3600, dd * 86400 + 86400))
            for lo, hi in wins:
                if lo <= ts < hi:
                    flat = True
                elif lo > ts and (nxt is None or lo - ts < nxt):
                    nxt = lo - ts
        return flat, (None if nxt is None else nxt / 3600.0)

    def depth_(self, q, side):
        """Dollar depth on the side we would hit (side>0 buying lifts asks)."""
        lv = (q.get("lv") or {})
        levels = lv.get("asks" if side > 0 else "bids") or []
        return sum(px * sz for px, sz in levels[:3])

    def gate_(self, ctx, name):
        """Log which gate rejected (non-behavioural) and return None."""
        ctx.log("gate: " + name)

    def flat_(self, ctx, why):
        ctx.memory["exiting"] = True
        for t in (self.A, self.B):
            if ctx.perp_pos(t):
                ctx.perp_close(t, tag=why)

    def on_tick(self, ctx):
        qa, qb = ctx.perp(self.A), ctx.perp(self.B)
        if not qa or not qb or not qa.open or not qb.open:
            return ctx.log("book closed: A=%s B=%s" % (qa.open if qa else None, qb.open if qb else None))
        ma, mb = ctx.perp_mid(self.A), ctx.perp_mid(self.B)
        if not ma or not mb or not qa.cs or not qb.cs:
            return
        sa, sb = ma / qa.cs, mb / qb.cs
        s_now = sa - sb
        wd, hr = self.clock_(ctx.now)
        near_wk = wd == 4 and hr >= 22.0 - self.p.close_h
        hol_flat, hol_hrs = self.hol_(ctx.now)
        near_close = near_wk or hol_flat
        mem = ctx.memory
        pa, pb = ctx.perp_pos(self.A), ctx.perp_pos(self.B)
        fit = self.fit_(self.series_(ctx) + [s_now])
        z = (s_now - fit["mu"]) / fit["sd"] if fit else None
        na_, nb_, nj_ = self.cnt
        ctx.log("funnel bars A=%d B=%d joint=%d need=%d fit=%s z=%s s=%.2f" % (
            na_, nb_, nj_, self.p.min_bars, ("hl=%.0f" % fit["hl"]) if fit else self.why,
            ("%.2f" % z) if z is not None else "na", s_now))
        if hol_flat or (hol_hrs is not None and hol_hrs < self.p.hol_noentry_h):
            ctx.log("holiday guard: flat=%d hours_to_flat=%s" % (hol_flat, "na" if hol_hrs is None else "%.1f" % hol_hrs))

        # ---- manage an open position (legs repaired or flattened first)
        if pa or pb:
            if mem.get("exiting"):                          # finish a partly filled exit, no new view
                return self.flat_(ctx, "finish exit")
            st = mem.get("st") or {}
            side = st.get("side") or (1 if pa > 0 else -1)
            if near_close:
                return self.flat_(ctx, "weekend flatten" if near_wk else "holiday flatten")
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
            elif -side * z > self.p.z_stop:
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
        if fit is None or z is None:
            return self.gate_(ctx, "no fit (%s)" % self.why)
        if near_close:
            return self.gate_(ctx, "near close (%s)" % ("holiday" if hol_flat else "weekend"))
        if wd == 4 and hr >= 22.0 - self.p.noentry_h:
            return self.gate_(ctx, "friday no-entry")
        if hol_hrs is not None and hol_hrs < self.p.hol_noentry_h:
            return self.gate_(ctx, "holiday no-entry (%.1f h to flatten)" % hol_hrs)
        if ctx.now < mem.get("cool", 0):
            return self.gate_(ctx, "cooldown")
        if abs(z) < self.p.z_in or abs(z) >= self.p.z_stop or not (self.p.hl_min <= fit["hl"] <= self.p.hl_max):
            return self.gate_(ctx, "z/hl |z|=%.2f hl=%.0f" % (abs(z), fit["hl"]))
        ca, cb = ctx.perp_cost_bps(self.A), ctx.perp_cost_bps(self.B)
        if ca is None or cb is None:
            return self.gate_(ctx, "no cost")
        dev = abs(s_now - fit["mu"])
        gain_bps = (1.0 - self.p.z_out / abs(z)) * dev / (0.5 * (sa + sb)) * 1e4      # per $ of notional in each leg
        if gain_bps < self.p.margin * (ca + cb):
            return self.gate_(ctx, "margin gain %.0f < %.0f bps" % (gain_bps, self.p.margin * (ca + cb)))
        side = -1 if z > 0 else 1                                       # +1 = long Brent / short WTI
        n = self.p.notional * (ctx.limits.size_mult or 1.0)
        n = min(n, 0.45 * ctx.free_cash, self.p.depth_frac * self.depth_(qa, side),
                self.p.depth_frac * self.depth_(qb, -side))
        if n < 50:
            return self.gate_(ctx, "size %.0f" % n)
        qa_n, qb_n = math.floor(n / ma * 100) / 100.0, math.floor(n / mb * 100) / 100.0
        if qa_n <= 0 or qb_n <= 0:
            return self.gate_(ctx, "qty")
        half = 0.5 * (s_now - fit["mu"]) 
        fa, fb = (sa - half) * qa.cs, (sb + half) * qb.cs        # fair per contract after the expected move
        ctx.perp_order(self.A, side * qa_n, fair=fa, tag="spread %+d z=%.2f" % (side, z))
        ctx.perp_order(self.B, -side * qb_n, fair=fb, tag="spread leg z=%.2f" % z)
        mem["st"] = {"side": side, "t0": ctx.now, "hl": fit["hl"], "z0": z}
        ctx.log("enter %+d z=%.2f hl=%.0f bars" % (side, z, fit["hl"]))
    # EVOLVE-BLOCK-END
