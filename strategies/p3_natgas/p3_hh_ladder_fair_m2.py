"""Henry Hub threshold ladders (daily and weekly) priced off the Henry Hub perp, centred on the ladder's own median,
with a dated EIA storage-release calendar.

The perp's index (price / contract size, $/MMBtu) gives the underlying level S; its own 30-minute bars give gas's
realised vol (floored); the Thursday EIA storage release adds a jump; a variance-matched fat-tailed mixture
turns that into P(YES) for every rung. We buy the cheap side when the edge clears the fee and the spread, post
maker bids when the book is wide, and sell a held side when the model value falls to its bid.

Mutant m2 = m1 plus ONE fix. m1 is the parent (P3-01) with ONE change: the centre of the distribution is no
longer the raw perp level S but a basis-corrected centre. Per event (one close) the ladder-implied median is read off
that event's own two-sided, tight rung mids (where P(above K) crosses one half); the centre is S + shrink * (median - S).
The perp-versus-settlement-source level gap (basis) is therefore not traded; only the rung SHAPE around the ladder's
own centre is (width, fat tails, storage jump). An event whose ladder cannot give a trustworthy median is skipped.

m2 changes only storage_in_window: the EIA release is no longer assumed to be every Thursday at release_utc. A small
dated table (RELEASE_OVERRIDES) holds the one exception verified on the EIA schedule page: the December 2026 holiday
week, release Wednesday 2026-12-23 12:00 ET (17:00 UTC) and NO release on Thursday 2026-12-24. Every other Thursday
keeps 15:30 UTC. Every parameter and band is m1's, unchanged; nothing is re-tuned.
"""
import math

from engine.sdk import Strategy, strike_prob, norm_cdf, realized_vol, YEAR_S


class HHLadderFairM2(Strategy):
    NAME = "HH ladder fair, centre + EIA calendar"
    POD = "P3"
    CADENCE = "slow"
    THESIS = ("The perp-versus-Pyth settle basis is unverified and the Henry Hub ladders' own median can sit well "
              "away from the perp level, so the parent's headline edge is a level gap, not rung shape. Centring "
              "the fat-tailed, storage-jump distribution on the ladder's own leave-one-out median (shrunk toward "
              "the perp) isolates shape: rungs where width, tails or the Thursday jump are mis-priced, with "
              "price-insensitive retail tail buyers on the other side. The vol floor is raised from the parent's "
              "0.50 to 0.60, the low end of measured realised and ladder-implied vol, because a narrower floor "
              "makes every shape trade a bet that the bot's own vol is right. Wrong if, after 60 settled fills, "
              "realised edge vs outcome is below +1c per contract, or if the ladder-implied centre is itself "
              "systematically biased against the settled value. m2 = m1 (ladder-median centre, vol_floor 0.60) plus a "
              "dated storage calendar: the December 2026 holiday release is Wednesday 12-23 17:00 UTC with none on "
              "12-24, which m1's every-Thursday rule got backwards (no jump on the ladders holding the print, a jump "
              "on ladders with none); nothing else is re-tuned.")
    PARAMS = {"vol_floor": 0.60, "min_edge": 0.08, "notional": 400.0, "event_budget": 900.0, "total_budget": 2500.0,
              "storage_jump": 0.025, "basis_sd": 0.004, "tail_w": 0.2, "tail_k": 1.45,
              "maker_edge": 0.04, "exit_margin": 0.01, "min_hours": 1.0, "max_rungs": 3,
              "release_utc": 15.5, "px_lo": 0.06, "px_hi": 0.94, "bars_short": 96, "bars_long": 480,
              "shrink": 1.0, "centre_spread": 0.04, "centre_rungs": 4}
    BANDS = {"min_edge": [0.04, 0.14], "vol_floor": [0.40, 0.70], "notional": [0.0, 800.0], "shrink": [0.5, 1.0]}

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

    # Dated exceptions to the default rule (Thursday at release_utc): UTC date "YYYY-MM-DD" -> release time as UTC
    # hours on that same date (17.0 = 17:00Z), or None for "no release that day". Source:
    # https://ir.eia.gov/ngs/schedule.html, row "December 23, 2026 (Updated) | Wednesday | 12:00 p.m. | Christmas Eve
    # and Christmas Day" (opened by the Head of Research, STORAGE-305 review); 12:00 ET = 17:00 UTC (EST), and the
    # Dec 24 Thursday has no release. Dates beyond this table (2026-12-31, January 2027 onward) were NOT verified:
    # re-check them against the EIA schedule page before use and add only dates read there.
    RELEASE_OVERRIDES = {
        "2026-12-23": 17.0,
        "2026-12-24": None,
    }

    @staticmethod
    def utc_date(day_index):
        """'YYYY-MM-DD' of a count of days since 1970-01-01 (proleptic Gregorian civil-from-days)."""
        z = int(day_index) + 719468
        era = z // 146097
        doe = z - era * 146097
        yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
        doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
        mp = (5 * doy + 2) // 153
        dd = doy - (153 * mp + 2) // 5 + 1
        mm = mp + 3 if mp < 10 else mp - 9
        return "%04d-%02d-%02d" % (yoe + era * 400 + (1 if mm <= 2 else 0), mm, dd)

    def storage_in_window(self, now, close):
        """True if an EIA storage release falls between now and close: the dated RELEASE_OVERRIDES first, otherwise
        the default Thursday release at release_utc."""
        day0 = math.floor(now / 86400.0) * 86400.0
        for d in range(0, 9):
            day = day0 + d * 86400.0
            key = self.utc_date(day // 86400)
            if key in self.RELEASE_OVERRIDES:
                hr = self.RELEASE_OVERRIDES[key]
                if hr is None:
                    continue
                t = day + hr * 3600.0
            elif (int(day // 86400) + 3) % 7 == 3:   # 1970-01-01 was a Thursday -> (days+3)%7==3
                t = day + self.p.release_utc * 3600.0
            else:
                continue
            if now < t <= close:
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

    def ladder_points(self, rungs):
        """[(K, P(above K), id)] sorted by K from the rungs that quote two-sided and tight (mid of bid and ask)."""
        pts = {}
        for m in rungs:
            if m.yb is None or m.ya is None or round(m.ya - m.yb, 4) > self.p.centre_spread + 1e-9:
                continue
            if m.ya <= m.yb:
                continue
            st = m.strike or {}
            mid = 0.5 * (m.yb + m.ya)
            if st.get("type") in ("greater", "greater_or_equal") and st.get("floor") is not None:
                pts[st["floor"]] = (mid, m.id)
            elif st.get("type") in ("less", "less_or_equal") and st.get("cap") is not None:
                pts[st["cap"]] = (1.0 - mid, m.id)
        return [(k, v[0], v[1]) for k, v in sorted(pts.items())]

    def ladder_median(self, pts, skip=None):
        """(median, reason): where P(above K) crosses one half, linear between the two bracketing rungs; `skip` drops
        one rung id first. reason is None on success, else 'few' (under centre_rungs), 'nocross' (not bracketed) or
        'nonmono' (more than one crossing)."""
        use = [p for p in pts if p[2] != skip]
        if len(use) < self.p.centre_rungs:
            return None, "few"
        down = [(a, b) for a, b in zip(use, use[1:]) if a[1] >= 0.5 > b[1]]
        up = [(a, b) for a, b in zip(use, use[1:]) if a[1] < 0.5 <= b[1]]
        if len(down) > 1 or up:
            return None, "nonmono"
        if not down:
            return None, "nocross"
        (k0, p0, _), (k1, p1, _) = down[0]
        return k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0), None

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
        pts_of = {ev: self.ladder_points(rungs) for ev, rungs in by_event.items()}
        stat = {"loo": 0}

        def fair_of(m):
            if m.id in cache:
                return cache[m.id]
            T = (m.close - ctx.now) / YEAR_S
            p = None
            if T * YEAR_S >= self.p.min_hours * 3600.0 * 0.5:
                # Leave-one-out: the centre is estimated from the whole ladder's mids, so this rung's own mid
                # (a function of the price we would pay) is left out of its own fair; same fair for entry and exit.
                med, why = self.ladder_median(pts_of.get(m.event, []), skip=m.id)
                if med is None:
                    stat["loo"] += 1
                else:
                    centre = S + self.p.shrink * (med - S)
                    var = vol * vol * T + self.p.basis_sd ** 2
                    if self.storage_in_window(ctx.now, m.close):
                        var += self.p.storage_jump ** 2
                    sd = math.sqrt(var)
                    # the centre is a MEDIAN; the mixture is mean-matched at its first argument, whose median sits
                    # about sd^2/2 lower, so lift the argument by that so the model median equals the centre
                    p = strike_prob(m, lambda K: self.p_above_mix(centre * math.exp(0.5 * sd * sd), K, sd))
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
        used, skipped, gaps = 0, {}, []
        for ev, rungs in by_event.items():
            if (rungs[0].close - ctx.now) < self.p.min_hours * 3600.0:
                continue
            med, why = self.ladder_median(pts_of[ev])
            if med is None:
                skipped[why] = skipped.get(why, 0) + 1
            else:
                used += 1
                gaps.append(med - S)
        gap = sum(gaps) / len(gaps) if gaps else 0.0
        ctx.log(f"centre: events used={used} skipped={sum(skipped.values())} {skipped} loo_rung_skips={stat['loo']} "
                f"mean_ladder_median_gap={gap:+.3f} shrink={self.p.shrink}")
        if not used and by_event:
            ctx.log("centre: no event has a tight two-sided ladder bracketing one half; failing closed, no trades")
    # EVOLVE-BLOCK-END
