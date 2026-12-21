"""AAA regular gasoline daily and weekly ladders priced from the RBOB perp with a measured pass-through lag.

The bot never sees AAA directly. It reads the public results of ladders that already settled, brackets the last
AAA print between the highest rung that paid and the lowest rung that did not, and keeps that level (and a
history of the retail margin over lagged wholesale RBOB) in memory. It then walks AAA forward to each open
market's settlement with a partial-adjustment model (faster up than down) toward lagged RBOB plus margin, and
prices every rung from a normal around that forecast. It also watches the bracketing rungs of the nearest-closing
daily and weekly ladders so that their settled prints reach it.

M2 (one change, parent P4-03): the walk starts from the level the nearest-closing open daily ladder prices
(its own 0.5 crossing, which tracks the live AAA page to about half a cent) instead of the last settled print,
which is a day or more stale. The daily anchor event itself therefore shows no shift and is never traded; the
bot trades only the pass-through drift between that anchor and a later settlement (mostly the weekly ladder).
Settled prints still supply the margin and the hindcast error model and gate."""
from engine.sdk import Strategy, prob_above_normal, realized_vol, strike_prob, mean, stdev
import re
import math


class AaaGasPassThroughM2(Strategy):
    NAME = "AAA gas pass-through M2"
    POD = "P4"
    CADENCE = "slow"
    THESIS = ("AAA retail gasoline follows wholesale RBOB with a lag of days, faster up than down, while the daily "
              "and weekly AAA ladders are bought by retail traders anchored on the last posted price and the "
              "headline pump price, not on futures that have already moved. We bracket the last AAA print from "
              "settled rungs to learn the margin and the model error, start the walk from the level the nearest daily ladder prices, add the lagged RBOB plus that margin, and trade rungs whose price is off our "
              "normal forecast by more than fee plus margin. Wrong if, after 40 settled trades, realised edge at "
              "fill is below +1c per contract or net P&L is negative after fees.")
    PARAMS = {"lag_days": 5.0, "k_up": 0.10, "k_down": 0.05, "margin_prior": 0.95, "prior_w": 3.0,
              "sd_day": 0.006, "edge_min": 0.08, "exit_gap": 0.01, "max_gap": 0.04, "max_rungs": 2,
              "max_age": 6.0, "daily_days": 3.0, "weekly_days": 9.0, "notional": 400.0, "kill_rmse": 0.04, "min_err": 2, "min_shift": 0.02, "px_lo": 0.2, "px_hi": 0.8, "book_frac": 0.15}
    BANDS = {"edge_min": [0.05, 0.15], "notional": [0.0, 800.0], "max_gap": [0.025, 0.08]}

    # EVOLVE-BLOCK-START
    MONTHS = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
              "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
    ID_RE = re.compile(r"^(?:K:)?([A-Z0-9]+)-(\d{2})([A-Z]{3})(\d{2})\d*-T(\d+(?:\.\d+)?)$")
    SERIES = ("KXAAAGASD", "KXAAAGASW")

    def day_ts(self, yy, mon, dd):
        """Midnight UTC of a civil date as a unix timestamp (days-from-civil)."""
        y = 2000 + yy - (1 if mon <= 2 else 0)
        era = y // 400
        yoe = y - era * 400
        doy = (153 * (mon + (-3 if mon > 2 else 9)) + 2) // 5 + dd - 1
        doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
        return float((era * 146097 + doe - 719468) * 86400)

    def parse(self, mid):
        mt = self.ID_RE.match(mid)
        if not mt or mt.group(1) not in self.SERIES or mt.group(3) not in self.MONTHS:
            return None
        return mt.group(1), self.day_ts(int(mt.group(2)), self.MONTHS[mt.group(3)], int(mt.group(4))), float(mt.group(5))

    def rbob_at(self, bars, ts, now, last):
        """Mean RBOB $/gal near ts from the 30-min bars; the latest level for any time after the data."""
        if ts >= now:
            return last
        vals = [v for t, v in bars if abs(t - ts) <= 43200]
        if vals:
            return mean(vals)
        if bars and ts > bars[-1][0]:
            return last
        return None

    def read_prints(self, ctx):
        """{date_ts: (lo, hi)} AAA brackets from settled rungs of the daily and weekly series."""
        br = {}
        for mid, pay in ctx.settled.items():
            r = self.parse(mid)
            if r is None:
                continue
            _s, dts, k = r
            lo, hi = br.get(dts, (None, None))
            if pay is not None and float(pay) >= 0.5:
                lo = k if lo is None else max(lo, k)
            else:
                hi = k if hi is None else min(hi, k)
            br[dts] = (lo, hi)
        return {d: b for d, b in br.items() if b[0] is not None and b[1] is not None and b[1] > b[0]}

    def update_memory(self, ctx, bars, last):
        mem = ctx.memory
        off = mem.setdefault("off", 18000.0)
        for m in ctx.markets:
            if m.series in self.SERIES and m.close:
                r = self.parse(m.id)
                if r:
                    mem["off"] = off = float(m.close) - r[1]
        st = mem.setdefault("lvl", {})            # str(date_ts) -> [level, bracket width, margin obs]
        for dts, (lo, hi) in self.read_prints(ctx).items():
            key = str(int(dts))
            if key in st and st[key][1] <= hi - lo:
                continue
            lvl = 0.5 * (lo + hi)
            rb = self.rbob_at(bars, dts + off - self.p.lag_days * 86400.0, ctx.now, last)
            st[key] = [lvl, hi - lo, None if rb is None else lvl - rb]
        for key in sorted(st)[:-45]:
            del st[key]
        return st

    def margin(self, st):
        obs = [v[2] for k, v in sorted(st.items())[-20:] if v[2] is not None]
        n = len(obs)
        if n == 0:
            return self.p.margin_prior, 0.05
        s = sorted(obs)
        med = s[n // 2] if n % 2 else 0.5 * (s[n // 2 - 1] + s[n // 2])
        mg = (n * med + self.p.prior_w * self.p.margin_prior) / (n + self.p.prior_w)
        return mg, min(0.08, max(0.015, stdev(obs))) if n >= 4 else 0.04

    def walk(self, lvl, t0, t1, now, bars, last, mg):
        """Partial adjustment of AAA from t0 to t1 toward lagged RBOB + margin, faster up than down."""
        a, t, steps = lvl, t0, 0
        while t < t1 and steps < 60:
            tn = min(t + 86400.0, t1)
            rb = self.rbob_at(bars, tn - self.p.lag_days * 86400.0, now, last)
            tgt = (last if rb is None else rb) + mg
            k = self.p.k_up if tgt > a else self.p.k_down
            a += (1.0 - (1.0 - k) ** ((tn - t) / 86400.0)) * (tgt - a)
            t, steps = tn, steps + 1
        return a

    def hindcast(self, ctx, st, bars, mg):
        """Errors (actual - model) of one-step forecasts between consecutive inferred prints."""
        off = ctx.memory.get("off", 18000.0)
        keys = sorted(st, key=float)
        errs = []
        for k0, k1 in zip(keys, keys[1:]):
            d = float(k1) - float(k0)
            if 0 < d <= 4 * 86400.0:
                t0 = float(k0) + off
                lastp = self.rbob_at(bars, t0, t0 + 1.0, None)
                lastp = lastp if lastp is not None else self.rbob_at(bars, t0, ctx.now, None)
                if lastp is None:
                    continue
                errs.append((st[k1][0] - self.walk(st[k0][0], t0, float(k1) + off, t0, bars, lastp, mg), d / 86400.0))
        return errs[-20:]

    def ladder_anchor(self, ctx):
        """(level, close_ts) priced by the nearest-closing open KXAAAGASD ladder (its 0.5 crossing), or None."""
        evs = {}
        for m in ctx.markets:
            if m.series == "KXAAAGASD" and m.close and m.close - ctx.now > 900 and m.strike and m.strike.get("floor") is not None:
                evs.setdefault(m.event, []).append(m)
        if not evs:
            return None
        ms = min(evs.values(), key=lambda g: g[0].close)
        imp = self.implied_median([(m.strike["floor"], m) for m in ms])
        return None if imp is None else (imp, float(ms[0].close))

    def forecast(self, ctx, st, bars, last, vol, settle_ts):
        if not st:
            return None
        key = max(st, key=lambda k: float(k))
        lvl, width, _o = st[key]
        t0 = float(key) + ctx.memory.get("off", 18000.0)
        anc = self.ladder_anchor(ctx)
        if anc is not None and anc[1] > t0 and anc[1] <= settle_ts:
            lvl, t0, width = anc[0], anc[1], 0.005          # live-priced level, one daily strike step wide
        if ctx.now - t0 > self.p.max_age * 86400.0 or settle_ts <= t0:
            return None
        mg, msd = self.margin(st)
        a = self.walk(lvl, t0, settle_ts, ctx.now, bars, last, mg)
        h = (settle_ts - t0) / 86400.0
        u = max(0.0, (settle_ts - ctx.now) / 86400.0 - self.p.lag_days)
        sd_rb = 0.07 * (vol * last / math.sqrt(365.0)) * u * math.sqrt(u / 3.0)
        sd = math.sqrt((width * 0.29) ** 2 + msd ** 2 + self.p.sd_day ** 2 * h + sd_rb ** 2)
        er = self.hindcast(ctx, st, bars, mg)
        if len(er) < self.p.min_err:
            return None
        rmse = math.sqrt(mean([e * e for e, _d in er]))
        if rmse > self.p.kill_rmse:
            return None
        per_day = math.sqrt(mean([e * e / d for e, d in er]))          # random-walk scaling of the model error
        bias = mean([e / d for e, d in er]) * min(h, 3.0)
        return a + 0.5 * bias, max(sd, 1.2 * per_day * math.sqrt(h))

    def implied_median(self, rungs):
        """Strike where the ladder's own mids cross 0.5 (sanity check only, never a fair)."""
        pts = sorted((k, (m.yb + m.ya) / 2.0) for k, m in rungs if m.yb is not None and m.ya is not None)
        for (k1, p1), (k2, p2) in zip(pts, pts[1:]):
            if p1 >= 0.5 >= p2 and p1 > p2:
                return k1 + (k2 - k1) * (p1 - 0.5) / (p1 - p2)
        return None

    def watch_rungs(self, ctx):
        """Watch the rungs bracketing the 0.5 crossing of the nearest-closing daily and weekly ladder (and keep
        watching them after close until they appear in ctx.settled) so the engine fetches their results."""
        keep = [i for i in (ctx.memory.get("wat") or []) if i not in ctx.settled]
        for series in self.SERIES:
            evs = {}
            for m in ctx.markets:
                if m.series == series and m.close and m.strike and m.strike.get("floor") is not None:
                    evs.setdefault(m.event, []).append(m)
            if not evs:
                continue
            ms = sorted(min(evs.values(), key=lambda g: g[0].close), key=lambda m: m.strike["floor"])
            mids = [None if m.yb is None or m.ya is None else (m.yb + m.ya) / 2.0 for m in ms]
            up = [i for i, v in enumerate(mids) if v is not None and v >= 0.5]
            dn = [i for i, v in enumerate(mids) if v is not None and v < 0.5]
            a = max(up) if up else -1
            b = min(dn) if dn else len(ms)
            for i in sorted({a - 1, a, b, b + 1}):
                if 0 <= i < len(ms) and ms[i].id not in keep:
                    keep.append(ms[i].id)
        keep = keep[-16:]
        ctx.memory["wat"] = keep
        if keep:
            ctx.watch(*keep)

    def on_tick(self, ctx):
        self.watch_rungs(ctx)
        q = ctx.perp("KXRBOBFUTURE")
        if not q:
            return
        bars = ctx.perp_hist("KXRBOBFUTURE", res="bars", und=True)
        last = ctx.perp_mid("KXRBOBFUTURE", und=True)
        if len(bars) < 48 or not last or last <= 0:
            return
        vol = realized_vol(bars[-480:]) or 0.35
        st = self.update_memory(ctx, bars, last)
        if not st or ctx.limits.blocked:
            return
        events = {}
        for m in ctx.markets:
            if m.series in self.SERIES and m.close and m.strike and m.strike.get("floor") is not None:
                events.setdefault(m.event, []).append(m)
        held_ev = {}
        for tok, pos in ctx.positions.items():
            m = ctx.get(tok)
            if m is not None and m.series in self.SERIES and pos.q > 0:
                held_ev[m.event] = tok.endswith(":Y")
        spent = sum(p.q * (p.avg or 0.0) for t, p in ctx.positions.items()
                    if (ctx.get(t) is not None and ctx.get(t).series in self.SERIES))
        room_usd = self.p.book_frac * ctx.equity - spent
        mult = ctx.limits.size_mult if ctx.limits.size_mult is not None else 1.0
        for ev, ms in events.items():
            close = ms[0].close
            horizon = self.p.weekly_days if ms[0].series == "KXAAAGASW" else self.p.daily_days
            fc = self.forecast(ctx, st, bars, last, vol, close)
            if fc is None:
                continue
            mu, sd = fc
            rungs = [(m.strike["floor"], m) for m in ms]
            imp = self.implied_median(rungs)
            insane = imp is None or abs(imp - mu) > self.p.max_gap
            ctx.log(f"{ms[0].series} mu {mu:.3f} sd {sd:.3f} mkt {imp if imp is None else round(imp, 3)}")
            cands = []
            for k, m in rungs:
                p = strike_prob(m, lambda x: prob_above_normal(mu, sd, x))
                if p is None:
                    continue
                for side, bid, ask, fair in (("Y", m.yb, m.ya, p), ("N", m.nb, m.na, 1.0 - p)):
                    tok = m.token(side)
                    if ctx.pos(tok) > 0:                      # exit: the market caught up with our fair
                        if bid is not None and fair <= bid + self.p.exit_gap:
                            ctx.sell(tok, ctx.pos(tok), tag="edge gone")
                        continue
                    if insane or close - ctx.now < 900 or close - ctx.now > horizon * 86400.0:
                        continue
                    if ask is None or ask < self.p.px_lo or ask > self.p.px_hi:
                        continue
                    edge = fair - ctx.cost_per(m.id, ask)
                    shift = 0.0 if imp is None else (mu - imp) * (1.0 if side == "Y" else -1.0)
                    if shift >= self.p.min_shift and edge >= self.p.edge_min and held_ev.get(ev, side == "Y") == (side == "Y"):
                        cands.append((edge, tok, m, ask, fair))
            cands.sort(key=lambda c: -c[0])
            for edge, tok, m, ask, fair in cands[:int(self.p.max_rungs)]:
                cost = ctx.cost_per(m.id, ask)
                usd = self.p.notional * mult * min(1.0, max(0.25, edge / 0.08))
                if ctx.limits.market_loss:
                    usd = min(usd, ctx.limits.market_loss * 0.9)
                usd = min(usd, room_usd)
                qty = int(usd / cost)
                if qty >= 1 and ctx.cash > qty * cost:
                    room_usd -= qty * cost
                    ctx.buy(tok, qty, fair=fair if tok.endswith(":Y") else 1.0 - fair, limit=ask, tag="passthrough")
    # EVOLVE-BLOCK-END
