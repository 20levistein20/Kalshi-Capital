"""'When will X hit $B' monthly-deadline touch markets (WTI, gold, silver) priced from the perp's hourly-candle vol.

One YES market per deadline, one barrier per event. The rung asks whether any one-minute close prints at or above
B before the deadline, an up-touch of a lognormal martingale: the reflection formula with the barrier shifted for
one-minute monitoring. The level is the perp's index (ref), the vol is realised vol of ~14 days of hourly candles
(trading hours only, shrunk toward a long-run prior), and the same underlying's terminal ladder is read for its own
implied vol: the model band always contains that vol, and a model vol far under it is refused, never floored.
The bot stands aside when the perp is closed, its index is stale, history is short, the barrier is inside the
buffer or already seen on the perp, or the book is wide. It takes the gap only after fees and the whole band.
"""
import math
import re

from engine.sdk import Strategy, norm_cdf, norm_ppf, realized_vol_bars, YEAR_S


class WhenTouch(Strategy):
    NAME = "When-touch hourly vol, ladder-checked"
    POD = "P5"
    CADENCE = "slow"
    THESIS = ("'When will X hit $B' deadline markets are bought as round-number stories (oil to a headline price, gold "
              "to a milestone) one deadline at a time, while a barrier's hit probability is fixed by the distance "
              "to the perp's index and the vol to the deadline; the other side is narrative retail paying for far "
              "or near barriers on thin books. The vol is measured on trading-hour candles and checked against the "
              "ladder of the same underlying, so a floor under the market's vol cannot pass as edge. Wrong if, "
              "after 30 settled touch trades, the hit rate of what we sold exceeds the model's mean P(YES) by "
              "more than 5 points, or net P&L after fees is negative.")
    PARAMS = {"vol_mult": 1.0, "vol_w": 0.3, "vol_unc": 0.2, "min_edge": 0.06, "size_usd": 25.0, "yes_cap": 0.7,
              "max_spread": 0.12, "band_buf": 0.01, "take_gap": 0.03, "stop_gap": 0.15, "max_open": 3,
              "max_per_und": 1, "n_hourly": 336, "min_pts": 100, "min_span_d": 5.0, "vol_min": 0.08,
              "max_ref_age": 1800.0, "max_basis": 0.015, "min_days": 5.0, "min_depth": 5.0, "n_hi": 720,
              "lad_min_days": 1.5, "lad_spread": 0.08, "lad_lo": 0.08, "lad_hi": 0.92, "lad_min_rungs": 4,
              "lad_r2": 0.9, "lad_min_ratio": 0.75, "need_ladder": 1, "mon_s": 60.0, "p_hit": 0.9, "trace": 0}
    BANDS = {"min_edge": [0.04, 0.12], "size_usd": [0.0, 30.0], "vol_w": [0.0, 0.6], "vol_unc": [0.1, 0.35],
             "take_gap": [0.02, 0.08]}

    # EVOLVE-BLOCK-START
    # series -> (perp ticker, underlying label, long-run vol prior used to shrink the 14-day window)
    MAP = {"KXWHENWTIHIT": ("KXWTIFUTURE", "WTI", 0.35), "KXWHENGOLDHIT": ("KXGOLDPERP", "GOLD", 0.17),
           "KXWHENSILVERHIT": ("KXSILVERPERP", "SILVER", 0.33)}
    # terminal ladders of the same underlying (their rungs give a market-implied vol)
    LADDERS = {"WTI": ("KXWTI", "KXWTIW", "KXWTIDIRY"), "GOLD": ("KXGOLDD", "KXGOLDW", "KXGOLDMON", "KXGOLDDIRY"),
               "SILVER": ("KXSILVERD", "KXSILVERW", "KXSILVERMON")}
    MONTHS = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10,
              "NOV": 11, "DEC": 12}
    NUM_RE = re.compile(r"^\d+(?:\.\d+)?$")
    WIN_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})(\d{2})(\d{2})$")

    # ---- parsing -----------------------------------------------------------------------------------
    @classmethod
    def split_id(cls, text, series):
        """'K:<SERIES>-<barrier>-<window>[-<deadline>]' -> (barrier, window token) or None. The barrier is the THIRD
        piece when the id is split on ':' and '-' (K, series, barrier, window, deadline); 'P' stands for a decimal
        point as in Kalshi's other tickers. Anything that does not fit returns None: the bot never guesses."""
        segs = str(text or "").replace(":", "-").split("-")
        if len(segs) < 4 or segs[1] != series:
            return None
        raw = segs[2].upper().replace("P", ".", 1)
        if not cls.NUM_RE.match(raw):
            return None
        b = float(raw)
        return (b, segs[3]) if b > 0 else None

    @classmethod
    def parse_when(cls, m):
        """Barrier of a KXWHEN market from its id and its event ticker, which must agree."""
        a = cls.split_id(m.id, m.series)
        e = cls.split_id(m.event, m.series) if m.event else a
        if a is None or e is None or abs(a[0] - e[0]) > 1e-9 or a[1] != e[1]:
            return None
        return a

    @classmethod
    def window_start(cls, token):
        """UTC unix time of 'DDMONYYHHMM' (US Eastern wall clock; UTC-4 from the second Sunday of March to the
        first Sunday of November, else UTC-5), or None."""
        g = cls.WIN_RE.match(token or "")
        if g is None or g.group(2) not in cls.MONTHS:
            return None
        d, mo, yy, hh, mi = int(g.group(1)), cls.MONTHS[g.group(2)], 2000 + int(g.group(3)), int(g.group(4)), int(g.group(5))
        if not (1 <= d <= 31 and hh < 24 and mi < 60):
            return None
        dn = cls.day_number(yy, mo, d)
        mar1, nov1 = cls.day_number(yy, 3, 1), cls.day_number(yy, 11, 1)
        dst_on = mar1 + (7 - (mar1 + 4) % 7) % 7 + 7
        dst_off = nov1 + (7 - (nov1 + 4) % 7) % 7
        off = 4 if dst_on <= dn < dst_off else 5
        return float(dn * 86400 + (hh + off) * 3600 + mi * 60)

    @staticmethod
    def day_number(y, mo, d):
        """Days since 1970-01-01 of a civil date."""
        y -= 1 if mo <= 2 else 0
        era = y // 400
        yoe = y - era * 400
        doy = (153 * (mo + (-3 if mo > 2 else 9)) + 2) // 5 + d - 1
        return era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy - 719468

    # ---- the maths ---------------------------------------------------------------------------------
    @staticmethod
    def p_touch(S, B, T, vol, mon_s):
        """P(a one-minute close at or above B before T) for a martingale lognormal started at S < B: reflection
        with B lifted by the discrete-monitoring shift 0.5826 vol sqrt(dt). None when an input is unusable."""
        if S <= 0 or B <= S or T <= 0 or vol <= 0:
            return None
        Be = B * math.exp(0.5826 * vol * math.sqrt(mon_s / YEAR_S))
        s = vol * math.sqrt(T)
        b = math.log(Be / S)
        h = 0.5 * s * s
        return max(0.0, min(1.0, norm_cdf((h - b) / s) * (S / Be) + norm_cdf(-(b + h) / s)))

    @staticmethod
    def ladder_vol(rungs):
        """Implied vol of one terminal ladder: probit(P(above K)) is linear in ln K with slope -1/(vol sqrt(T)).
        rungs = [(K, mid, T_years)] -> (vol, r2) or None."""
        xs = [math.log(k) for k, _, _ in rungs]
        zs = [norm_ppf(q) for _, q, _ in rungs]
        n = len(xs)
        mx, mz = sum(xs) / n, sum(zs) / n
        sxx = sum((x - mx) ** 2 for x in xs)
        if sxx <= 0:
            return None
        sxz = sum((x - mx) * (z - mz) for x, z in zip(xs, zs))
        szz = sum((z - mz) ** 2 for z in zs)
        slope = sxz / sxx
        if slope >= 0 or szz <= 0:
            return None
        T = sum(t for _, _, t in rungs) / n
        return (-1.0 / (slope * math.sqrt(T)), (sxz * sxz) / (sxx * szz))

    # ---- inputs per underlying -----------------------------------------------------------------------
    def read_ladder(self, ctx, und):
        """-> (vol, note) of the best terminal ladder of this underlying in the frame, else (None, why)."""
        p = self.p
        groups = {}
        for m in ctx.markets:
            if m.series not in self.LADDERS[und] or m.yb is None or m.ya is None or not m.close:
                continue
            st = m.get("strike") or {}
            T = (m.close - ctx.now) / YEAR_S
            if st.get("type") != "greater" or not st.get("floor") or T * 365.0 < p.lad_min_days:
                continue
            q = 0.5 * (m.yb + m.ya)
            if m.ya - m.yb <= p.lad_spread and p.lad_lo <= q <= p.lad_hi:
                groups.setdefault((m.series, m.close), []).append((st["floor"], q, T))
        # the farthest ladder that fits: its horizon is the closest to a touch deadline months out
        for key in sorted(groups, key=lambda k: -k[1]):
            rungs = groups[key]
            if len(rungs) < p.lad_min_rungs:
                continue
            fit = self.ladder_vol(rungs)
            if fit is not None and fit[1] >= p.lad_r2:
                return fit[0], "%s n%d T%.1fd r2 %.2f" % (key[0], len(rungs), rungs[0][2] * 365.0, fit[1])
        return None, "no ladder"

    def read_perp(self, ctx, pk, und):
        """-> dict(S, vol0, vol_bars, lad, ...) or the reason the perp cannot be used this tick."""
        p = self.p
        q = ctx.perp(pk)
        if not q or not q.get("open"):
            return "perp_closed"
        age = ctx.perp_ref_age(pk)
        if age is not None and age > p.max_ref_age:
            return "ref_stale"
        cs = q.get("cs") or 1.0
        ref = q.get("ref")
        mid = ctx.perp_mid(pk)
        if not ref or ref <= 0 or not mid:
            return "no_ref"
        if abs(mid / ref - 1.0) > p.max_basis:
            return "basis"                                     # a frozen index against a moving book, or the reverse
        hr = ctx.perp_hist(pk, "mid", "hourly", n=p.n_hourly, und=True, open_only=True)
        if len(hr) < p.min_pts or (hr[-1][0] - hr[0][0]) < p.min_span_d * 86400.0:
            return "short_history"
        v0 = realized_vol_bars(hr, 3600.0)
        if not v0:
            return "short_history"
        lad, lnote = self.read_ladder(ctx, und)
        hi = ctx.perp_hist(pk, "high", "hourly", n=p.n_hi, und=True)
        return {"S": ref / cs, "vol0": v0, "vol_bars": ctx.perp_realized_vol(pk, n=p.n_hourly), "lad": lad,
                "lnote": lnote, "hi": hi, "npts": len(hr), "age": age}

    @staticmethod
    def hit_price(p, why):
        """Valuation of a held rung whose barrier the perp has printed (or nearly): near-certain YES, never an entry."""
        return {"lo": p.p_hit, "hi": p.p_hit, "p": p.p_hit, "vol": 0.0, "pts": [p.p_hit] * 3, "B": 0.0, "S": 0.0, "T": 0.0, "why": why}

    def price(self, ctx, m, inp, prior, for_exit=False):
        """-> dict(lo, hi, p, vol, pts) for P(YES) or a reason string. lo and hi are the MIN and MAX of P over every
        vol evaluated (model band and the ladder's vol), taken from the numbers, not assumed from monotonicity."""
        p = self.p
        parsed = self.parse_when(m)
        if parsed is None:
            return "parse"
        B, token = parsed
        S = inp["S"]
        T = (m.close - ctx.now) / YEAR_S if m.close else 0.0
        if T * 365.0 < p.min_days:
            return "too_near"
        if not 0.2 < B / S < 5.0:
            return "barrier_range"
        if B <= S:
            return self.hit_price(p, "through") if for_exit else "through"   # printed: the market would have settled
        if not for_exit and math.log(B / S) < p.band_buf:
            return "band"
        t0 = self.window_start(token)
        if t0 is not None and inp["hi"]:
            seen = max((v for ts, v in inp["hi"] if ts >= t0), default=None)
            if seen is not None and seen >= B * (1.0 - p.band_buf):
                # the perp touched or nearly did: the Pyth feed decides. No entry; a held position is valued near-hit
                return self.hit_price(p, "hit_seen") if for_exit else "hit_seen"
        w = p.vol_w if T > 0.25 else 0.5 * p.vol_w
        vol = ((1.0 - w) * inp["vol0"] + w * prior) * p.vol_mult
        if vol < p.vol_min:
            return "vol_low"                                   # refuse, never clamp to a floor
        lad = inp["lad"]
        if lad is None and p.need_ladder:
            return "no_ladder"
        if lad is not None and vol < p.lad_min_ratio * lad:
            return "under_ladder"
        vols = [vol * (1.0 - p.vol_unc), vol, vol * (1.0 + p.vol_unc)] + ([lad] if lad is not None else [])
        pts = [self.p_touch(S, B, T, v, p.mon_s) for v in vols]
        if any(x is None for x in pts):
            return "model"
        return {"lo": min(pts), "hi": max(pts), "p": pts[1], "vol": vol, "pts": pts, "B": B, "S": S, "T": T}

    # ---- the bot -----------------------------------------------------------------------------------
    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        fn = ctx.memory.setdefault("fn", {})

        def bump(k, n=1):
            fn[k] = fn.get(k, 0) + n

        mine = [m for m in ctx.markets if m.series in self.MAP]
        held = {}
        for tok, pos in ctx.positions.items():
            mk = ctx.get(tok)
            if mk is not None and mk.series in self.MAP and pos.q > 0:
                held[tok] = (mk, pos)
        if not mine and not held:
            return
        bump("frames")
        inputs = {}
        for pk, und, _prior in {self.MAP[m.series] for m in mine} | {self.MAP[mk.series] for mk, _ in held.values()}:
            r = self.read_perp(ctx, pk, und)
            inputs[und] = r
            if isinstance(r, str):
                bump("perp_" + r)
                ctx.log("%s: aside (%s)" % (und, r))
            else:
                ctx.log("%s S %.4g vol: hourly %.3f 30m %s ladder %s -> %s; %s" % (
                    und, r["S"], r["vol0"], "%.3f" % r["vol_bars"] if r["vol_bars"] else "-",
                    "%.3f" % r["lad"] if r["lad"] else "-", "ladder-checked" if r["lad"] else "model only", r["lnote"]))
        if lim.blocked or lim.state in ("halt", "frozen"):
            return
        # ---- exits: the fair has fallen under the bid by take_gap, or a stop; a closed perp or a hit is not judged
        for tok, (mk, pos) in held.items():
            _pk, und, prior = self.MAP[mk.series]
            inp = inputs.get(und)
            if not isinstance(inp, dict):
                continue
            r = self.price(ctx, mk, inp, prior, for_exit=True)
            side = tok.rsplit(":", 1)[-1]
            bid = mk.yb if side == "Y" else mk.nb
            if isinstance(r, str) or not bid:
                continue
            fair = r["p"] if side == "Y" else 1.0 - r["p"]
            if fair < bid - p.take_gap or fair < (pos.avg or 0.0) - p.stop_gap:
                ctx.sell(tok, pos.q, limit=max(0.01, bid - 0.02), tag="wt exit fair %.2f bid %.2f" % (fair, bid))
                bump("exits")
        # ---- entries
        n_und = {}
        for _tok, (mk, _pos) in held.items():
            u = self.MAP[mk.series][1]
            n_und[u] = n_und.get(u, 0) + 1
        mult = lim.size_mult if lim.size_mult is not None else 1.0
        cands = []
        for m in mine:
            _pk, und, prior = self.MAP[m.series]
            bump("rungs")
            inp = inputs.get(und)
            if not isinstance(inp, dict):
                continue
            if ctx.pos(m.token("Y")) > 0 or ctx.pos(m.token("N")) > 0:
                bump("held")
                continue
            if m.ya is None or m.yb is None or m.na is None or m.ya - m.yb > p.max_spread:
                bump("wide_or_empty")
                continue
            r = self.price(ctx, m, inp, prior)
            if isinstance(r, str):
                bump("aside_" + r)
                continue
            bump("priced")
            lo, hi = r["lo"], r["hi"]
            cy, cn = ctx.cost_per(m.id, m.ya), ctx.cost_per(m.id, m.na)
            ey = lo - cy if 0.03 <= m.ya <= 0.97 else -1.0
            en = (1.0 - hi) - cn if (0.03 <= m.na <= 0.97 and m.yb <= p.yes_cap) else -1.0
            if p.trace:                                         # replay diagnostics only; off in live
                tr = ctx.memory.setdefault("tr", [])
                if len(tr) < 900:
                    tr.append([int(ctx.now), m.id[-17:], round(r["S"], 4), round(r["B"], 4), round(r["T"] * 365.0, 1),
                               round(r["vol"], 3), inp["lad"] and round(inp["lad"], 3), round(inp["vol0"], 3),
                               [round(x, 4) for x in r["pts"]], m.yb, m.ya, round(ey, 4), round(en, 4)])
            fn["best_y"] = max(fn.get("best_y", -9.0), round(ey, 4))
            fn["best_n"] = max(fn.get("best_n", -9.0), round(en, 4))
            if ey >= p.min_edge:
                cands.append((ey, m, "Y", cy, m.ya, m.yas, r, und))
            elif en >= p.min_edge:
                cands.append((en, m, "N", cn, m.na, m.get("nas") if m.get("nas") is not None else m.ybs, r, und))
        cands.sort(key=lambda x: -x[0])
        placed = 0
        for e, m, side, cost, px_, size, r, und in cands:
            if len(held) + placed >= p.max_open or n_und.get(und, 0) >= p.max_per_und:
                bump("cap_skip")
                continue
            if not size or size < p.min_depth:
                bump("thin_skip")
                continue
            mkt = lim.market_loss if lim.market_loss else 0.005 * ctx.equity
            subj = lim.subject_loss if lim.subject_loss else 3.0 * mkt
            held_subj = sum(pp.q * (pp.avg or 0.0) for tk, pp in ctx.positions.items()
                            if ctx.get(tk) is not None and ctx.subject(ctx.get(tk)) == ctx.subject(m))
            usd = min(p.size_usd * mult, 0.9 * mkt, 0.9 * subj - held_subj)
            qty = min(int(usd / cost), int(0.5 * size))
            if qty < 1 or cost * qty > ctx.cash:
                bump("size_skip")
                continue
            lad = inputs[und]["lad"]
            ctx.buy(m.token(side), qty, fair=r["p"], limit=px_,
                    tag="wt %s e%.3f v%.2f l%s" % (side, e, r["vol"], "%.2f" % lad if lad else "-"))
            fn["last_order"] = [m.id, side, qty, px_, round(r["p"], 4), round(e, 4), round(r["lo"], 4), round(r["hi"], 4)]
            bump("orders")
            n_und[und] = n_und.get(und, 0) + 1
            placed += 1
    # EVOLVE-BLOCK-END
