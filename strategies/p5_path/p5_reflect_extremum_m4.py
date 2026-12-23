"""M4 of P5-03: identical to M3 except a market-contradiction guard on hit mode (a touch the market bid does not corroborate is not priced).

M3: identical to M1 except the running-extreme window (start parsed from the rules text, memory seeded from hourly closes).

Running max / min markets priced by the reflection principle on the matching perp's level and vol.

Monthly and yearly high/low markets (the HIGHM / LOWM / MAX / MIN families) ask whether the path of an
underlying will touch a barrier before the window ends. The matching perp supplies the level and the
realised vol, a per-day log of the perp's own extremes supplies the running max / min, and the closed form
P(max > B) = N(-(b + s2/2)/s) + (S/B) N((-b + s2/2)/s) (b = ln(B/S), s = vol sqrt(T)) prices every rung.
Entries are only clear gaps after fees; far-barrier YES longshots are the usual overpriced side.
"""
import math
import re

from engine.sdk import Strategy, realized_vol, norm_cdf, YEAR_S


class ReflectExtremumM4(Strategy):
    NAME = "Reflection max/min, hit-guard"
    POD = "P5"
    CADENCE = "slow"
    THESIS = ("Path markets (monthly high/low, yearly max/min) are bought by retail as lottery tickets on far "
              "barriers and priced off gut feel, while the barrier-hit probability is a closed form of the "
              "perp's level, its realised vol and the running extreme already printed; the other side is the "
              "retail longshot buyer. Wrong if, after 30 settled path trades, the realised hit rate of the "
              "barriers we sold is more than 5 points above the model's average P(YES), or net P&L after fees "
              "is negative.")
    PARAMS = {"vol_mult": 1.15, "vol_floor": 0.12, "vol_unc": 0.2, "min_edge": 0.05, "size_usd": 40.0,
              "yes_cap": 0.6, "max_spread": 0.15, "hit_buf": 0.004, "p_hit": 0.97, "take_gap": 0.01,
              "stop_gap": 0.15, "max_open": 4, "n_bars": 336, "n_hourly": 336, "min_bars": 100, "n_seed": 720, "hit_guard": 0.30}
    BANDS = {"min_edge": [0.03, 0.12], "size_usd": [0.0, 80.0], "vol_mult": [1.0, 1.4]}

    # EVOLVE-BLOCK-START
    # series -> (perp ticker, kind 'hi' or 'lo', discretisation seconds of the settlement observations)
    MAP = {"KXWTIHIGHM": ("KXWTIFUTURE", "hi", 60), "KXWTILOWM": ("KXWTIFUTURE", "lo", 60),
           "KXWTIMAX": ("KXWTIFUTURE", "hi", 86400), "KXWTIMIN": ("KXWTIFUTURE", "lo", 86400),
           "KXBRENTHIGHM": ("KXBRENTFUTURE", "hi", 60), "KXBRENTLOWM": ("KXBRENTFUTURE", "lo", 60),
           "KXGOLDHIGHM": ("KXGOLDPERP", "hi", 60), "KXGOLDLOWM": ("KXGOLDPERP", "lo", 60),
           "KXSILVERHIGHM": ("KXSILVERPERP", "hi", 60), "KXSILVERLOWM": ("KXSILVERPERP", "lo", 60),
           "KXCOPPERHIGHM": ("KXCOPPERPERP", "hi", 60), "KXCOPPERLOWM": ("KXCOPPERPERP", "lo", 60),
           "KXNATGASHIGHM": ("KXHHGASFUTURE", "hi", 60), "KXNATGASLOWM": ("KXHHGASFUTURE", "lo", 60)}

    @staticmethod
    def reflect(S, B, T, vol, kind, shift):
        """P(path touches B before T) for a martingale lognormal; shift = discrete-monitoring correction."""
        if S <= 0 or B <= 0 or T <= 0 or vol <= 0:
            return None
        Be = B * math.exp(shift if kind == "hi" else -shift)
        s = vol * math.sqrt(T)
        v2 = 0.5 * s * s
        if kind == "hi":
            if S >= Be:
                return 1.0
            b = math.log(Be / S)
            return min(1.0, norm_cdf((-b - v2) / s) + (S / Be) * norm_cdf((-b + v2) / s))
        if S <= Be:
            return 1.0
        a = math.log(S / Be)
        return min(1.0, norm_cdf((-a + v2) / s) + (S / Be) * norm_cdf((-a - v2) / s))

    @staticmethod
    def month_start_day(ts):
        """Day number (days since epoch) of the first day of the month containing unix time ts."""
        z = int(ts // 86400) + 719468
        era = z // 146097
        doe = z - era * 146097
        yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
        doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
        mp = (5 * doy + 2) // 153
        d = doy - (153 * mp + 2) // 5 + 1
        return int(ts // 86400) - (d - 1)

    MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10,
              "nov": 11, "dec": 12}

    @staticmethod
    def day_number(y, mo, d):
        """Days since 1970-01-01 of the civil date (proleptic Gregorian)."""
        y -= 1 if mo <= 2 else 0
        era = y // 400
        yoe = y - era * 400
        doy = (153 * (mo + (-3 if mo > 2 else 9)) + 2) // 5 + d - 1
        return era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy - 719468

    @classmethod
    def window_start_day(cls, text):
        """UTC day number holding the instant of 'after H:MM AM/PM ET on Mon D, YYYY' in a rules text, else None.
        US Eastern: UTC-4 from the second Sunday of March to the first Sunday of November, else UTC-5."""
        mt = re.search(r"after\s+(\d{1,2})(?::(\d{2}))?\s*([AaPp])\.?[Mm]\.?\s+ET\s+on\s+([A-Za-z]{3})[A-Za-z]*\.?\s+(\d{1,2}),?\s+(\d{4})",
                       text or "")
        if mt is None:
            return None
        hh, mi, ap, mon, dd, yy = int(mt.group(1)), int(mt.group(2) or 0), mt.group(3).lower(), mt.group(4).lower(), int(mt.group(5)), int(mt.group(6))
        mo = cls.MONTHS.get(mon)
        if mo is None or not (1 <= hh <= 12) or mi > 59 or not (1 <= dd <= 31):
            return None
        local = cls.day_number(yy, mo, dd)
        mar1 = cls.day_number(yy, 3, 1)
        nov1 = cls.day_number(yy, 11, 1)
        dst_on = mar1 + (7 - (mar1 + 4) % 7) % 7 + 7
        dst_off = nov1 + (7 - (nov1 + 4) % 7) % 7
        off = 4 if dst_on <= local < dst_off else 5
        h24 = hh % 12 + (12 if ap == "p" else 0)
        return (local * 86400 + h24 * 3600 + mi * 60 + off * 3600) // 86400

    def track(self, ctx, pk, bars, seed=()):
        """Per-day [hi, lo] of the perp's underlying (index) from hourly closes, bars and live ticks, kept in memory."""
        days = ctx.memory.setdefault("days_" + pk, {})
        for ts, v in list(seed) + list(bars):
            k = str(int(ts // 86400))
            e = days.get(k)
            if e is None:
                days[k] = [v, v]
            else:
                e[0], e[1] = max(e[0], v), min(e[1], v)
        q = ctx.perp(pk)
        cs = q.get("cs") or 1.0
        px = (q.get("ref") or ctx.perp_mid(pk) or 0.0) / cs
        if px > 0:
            k = str(int(ctx.now // 86400))
            e = days.get(k)
            if e is None:
                days[k] = [px, px]
            else:
                e[0], e[1] = max(e[0], px), min(e[1], px)
        if len(days) > 80:
            for k in sorted(days, key=int)[:-60]:
                del days[k]
        return days, px

    @staticmethod
    def extreme(days, d0, kind):
        vals = [(e[0] if kind == "hi" else e[1]) for k, e in days.items() if int(k) >= d0]
        if not vals:
            return None
        return max(vals) if kind == "hi" else min(vals)

    def model(self, ctx, m, days, px, bars_vol):
        """-> (p_lo, p_hi, mode) for P(YES); None when the market cannot be priced."""
        p = self.p
        pk, kind, dt_s = self.MAP[m.series]
        st = m.get("strike") or {}
        B = st.get("floor") if kind == "hi" else st.get("cap")
        if B is None or B <= 0 or not m.close or px <= 0:
            return None
        T = (m.close - ctx.now) / YEAR_S
        if T <= 0:
            return None
        monthly = m.series.endswith("M")
        d_close = int((m.close - 1) // 86400)
        # M3 (the one change): the window opens at the time the market's own rules text gives ('after 5:20 PM ET on
        # <day>'), not at the first day of the close month; an unparseable monthly market is not priced
        ws = self.window_start_day(ctx.rules(m.id)) if monthly else d_close - 400
        if ws is None or (monthly and not d_close - 45 <= ws <= d_close):
            return None
        # the first (partial) UTC day of the window is ambiguous: stand aside from it on, call a hit only after it
        wide = self.extreme(days, ws, kind)
        strict = self.extreme(days, ws + 1, kind)
        vol = max(bars_vol * p.vol_mult, p.vol_floor)
        # already touched with a buffer for the Pyth / ICE vs perp-index basis: near-certain YES
        if strict is not None:
            if (kind == "hi" and strict >= B * (1 + p.hit_buf)) or (kind == "lo" and strict <= B * (1 - p.hit_buf)):
                # M4 (the one change): the perp touching is not Pyth touching (HH perp sits 2-7% above the Pyth natgas
                # settle); price a hit only when the market's own YES bid corroborates it, else stand aside
                if m.yb is None or m.yb < p.p_hit - p.hit_guard:
                    return None
                return (p.p_hit, 1.0, "hit")
        # touched by the wide window but not clearly: ambiguous, stand aside
        if wide is not None:
            if (kind == "hi" and wide >= B * (1 - p.hit_buf)) or (kind == "lo" and wide <= B * (1 + p.hit_buf)):
                return None
        shift = 0.5826 * vol * math.sqrt(dt_s / YEAR_S)
        lo = self.reflect(px, B, T, vol * (1 - p.vol_unc), kind, shift)
        hi = self.reflect(px, B, T, vol * (1 + p.vol_unc), kind, shift)
        if lo is None or hi is None:
            return None
        return (lo, hi, "model")

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        mem = ctx.memory
        cache = {}
        mine = [m for m in ctx.markets if m.series in self.MAP]
        held = {}
        for tok, pos in ctx.positions.items():
            mk = ctx.get(tok)
            if mk is not None and mk.series in self.MAP and pos.q > 0:
                held[tok] = (mk, pos)
        for pk in {self.MAP[m.series][0] for m in mine} | {self.MAP[mk.series][0] for mk, _ in held.values()}:
            q = ctx.perp(pk)
            if not q or not q.get("open"):
                continue
            bars = ctx.perp_hist(pk, "ref", "bars", n=p.n_bars, und=True) or ctx.perp_hist(pk, "mid", "bars", n=p.n_bars, und=True)
            # M1 (the one change): vol from ~14 days of hourly closes, not the 30-minute bars since launch, which
            # start at the relaunch and read a quiet weekend as 3-6% against 26-47% realised over 14 days
            hourly = ctx.perp_hist(pk, "mid", "hourly", n=p.n_hourly, und=True)
            vol = realized_vol(hourly) if len(hourly) >= p.min_bars else None
            seed = ctx.perp_hist(pk, "mid", "hourly", n=p.n_seed, und=True)
            days, px = self.track(ctx, pk, bars, seed)
            if vol:
                cache[pk] = (days, px, vol)
        # plumbing diagnostic in worlds without path markets: reflection vs terminal on the daily ladder
        if not mine and ctx.tick % 8 == 0:
            q = ctx.perp("KXWTIFUTURE")
            lad = [m for m in ctx.markets if m.series == "KXWTI" and (m.get("strike") or {}).get("floor")]
            if q and q.get("open") and lad:
                S = ctx.perp_mid("KXWTIFUTURE", und=True)
                m0 = lad[len(lad) // 2]
                T0 = max((m0.close - ctx.now) / YEAR_S, 1e-6)
                pr = self.reflect(S, m0.strike["floor"], T0, 0.3, "hi", 0.0)
                if pr is not None:
                    ctx.log("diag reflect %.3f" % pr)
        if lim.blocked or lim.state in ("halt", "frozen"):
            return
        # ---- exits: edge gone, stop, or a barrier that decided the market
        for tok, (mk, pos) in held.items():
            pk = self.MAP[mk.series][0]
            if pk not in cache:
                continue            # perp closed or no vol: hold, nothing to judge
            days, px, vol = cache[pk]
            r = self.model(ctx, mk, days, px, vol)
            side = tok.rsplit(":", 1)[-1]
            bid = mk.yb if side == "Y" else mk.nb
            if r is None or not bid:
                continue
            p_yes = 0.5 * (r[0] + r[1])
            fair = p_yes if side == "Y" else 1.0 - p_yes
            if fair < bid - p.take_gap or fair < (pos.avg or 0.0) - p.stop_gap:
                ctx.sell(tok, pos.q, tag="exit edge gone/stop")
        # ---- entries
        if len(held) >= p.max_open:
            return
        mult = lim.size_mult if lim.size_mult is not None else 1.0
        best = []
        for m in mine:
            pk = self.MAP[m.series][0]
            if pk not in cache or ctx.pos(m.token("Y")) > 0 or ctx.pos(m.token("N")) > 0:
                continue
            if m.ya is None or m.yb is None or m.na is None or m.ya - m.yb > p.max_spread:
                continue
            days, px, vol = cache[pk]
            r = self.model(ctx, m, days, px, vol)
            if r is None:
                continue
            lo, hi, mode = r
            cy = ctx.cost_per(m.id, m.ya)
            cn = ctx.cost_per(m.id, m.na)
            ey = lo - cy if 0.03 <= m.ya <= 0.97 else -1.0
            en = (1.0 - hi) - cn if (0.03 <= m.na <= 0.97 and m.yb <= p.yes_cap and mode == "model") else -1.0
            if ey >= p.min_edge:
                best.append((ey, m, "Y", cy, m.ya, 0.5 * (lo + hi)))
            elif en >= p.min_edge:
                best.append((en, m, "N", cn, m.na, 0.5 * (lo + hi)))
        best.sort(key=lambda x: -x[0])
        for e, m, side, cost, px_, p_yes in best[: max(0, p.max_open - len(held))]:
            qty = int(p.size_usd * mult / cost)
            if qty < 1 or cost * qty > ctx.cash:
                continue
            ctx.buy(m.token(side), qty, fair=p_yes, limit=px_, tag="reflect %s edge %.3f" % (side, e))
    # EVOLVE-BLOCK-END
