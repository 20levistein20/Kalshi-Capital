"""AAA diesel daily and weekly ladders priced from the diesel perp through an EMA-lag retail model.

Retail diesel is modelled as a margin over an exponentially smoothed wholesale price; the pump price closes the
gap to that target at an asymmetric daily speed. The last AAA level is bracketed from the public results of rungs
that already settled and kept in memory, together with the realised retail margin; one-step hindcasts of the same
model on past prints give its honest error, which sizes the forecast spread and switches the bot off when the
model is not tracking. It also watches the bracketing rungs of the nearest-closing diesel events, so the settled
prints reach it.

M2 (one change, parent P4-04): the walk starts from the level the nearest-closing open daily ladder prices
(its own 0.5 crossing, which tracks the live AAA page to about half a cent) instead of the last settled print,
which is a day or more stale. The daily anchor event itself therefore shows no shift and is never traded; the
bot trades only the pass-through drift between that anchor and a later settlement (mostly the weekly ladder).
Settled prints still supply the margin and the hindcast error model and gate."""
from engine.sdk import Strategy, prob_above_normal, strike_prob, mean, stdev
import math
import re


class DieselPassThroughM2(Strategy):
    NAME = "AAA diesel pass-through M2"
    POD = "P4"
    CADENCE = "slow"
    THESIS = ("Pump diesel chases wholesale ULSD with a smoothing lag measured in days while AAA daily and weekly "
              "diesel ladders are traded by retail participants anchored on the headline price, so a lagged "
              "wholesale move that has not reached the pump is not yet in the rungs. We learn the margin and the model error "
              "from settled rungs, start the walk from the level the nearest daily ladder prices, model retail as margin plus smoothed wholesale diesel, and trade only when our "
              "centre differs from the ladder's own centre by a clear shift. The bot watches the bracketing rungs of the nearest-closing diesel events so that their settled prints reach it. Wrong if, after 40 settled trades, "
              "realised edge at fill is under +1c per contract or net P&L is negative after fees.")
    PARAMS = {"tau_days": 6.0, "k_up": 0.08, "k_down": 0.04, "margin_prior": 1.70, "prior_w": 3.0,
              "sd_day": 0.008, "edge_min": 0.08, "exit_gap": 0.01, "max_gap": 0.05, "min_shift": 0.025,
              "max_rungs": 2, "max_age": 6.0, "daily_days": 3.0, "weekly_days": 9.0, "notional": 400.0,
              "kill_rmse": 0.06, "min_err": 2, "px_lo": 0.2, "px_hi": 0.8, "book_frac": 0.15}
    BANDS = {"edge_min": [0.05, 0.15], "notional": [0.0, 800.0], "min_shift": [0.015, 0.06]}

    # EVOLVE-BLOCK-START
    MON = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
    PAT = re.compile(r"^(?:K:)?(KXDIESEL[DW])-(\d{2})([A-Z]{3})(\d{2})\d*-T(\d+(?:\.\d+)?)$")

    def civil(self, yy, mo, dd):
        """Unix midnight of a civil date."""
        y = 2000 + yy - (mo <= 2)
        era = y // 400
        yoe = y - era * 400
        doy = (153 * (mo - 3 if mo > 2 else mo + 9) + 2) // 5 + dd - 1
        return float((era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy - 719468) * 86400)

    def split(self, mid):
        mt = self.PAT.match(mid)
        if mt is None or mt.group(3) not in self.MON:
            return None
        return self.civil(int(mt.group(2)), self.MON.index(mt.group(3)) + 1, int(mt.group(4))), float(mt.group(5))

    def target(self, bars, now, settle):
        """Smoothed wholesale diesel expected to apply by `settle`, using only bars up to `now`."""
        tau = self.p.tau_days * 86400.0
        e, tp = None, None
        for t, v in bars:
            if t > now:
                break
            e = v if e is None else v + (e - v) * math.exp(-(t - tp) / tau)
            tp = t
        if e is None:
            return None
        last = bars[[t for t, _ in bars].index(tp)][1]
        e = last + (e - last) * math.exp(-max(0.0, now - tp) / tau)
        far = last + (e - last) * math.exp(-max(0.0, settle - now) / tau)
        return 0.5 * (e + far)

    def reach(self, a0, tgt, days):
        k = self.p.k_up if tgt > a0 else self.p.k_down
        return tgt + (a0 - tgt) * (1.0 - k) ** days

    def brackets(self, ctx):
        out = {}
        for mid, pay in ctx.settled.items():
            r = self.split(mid)
            if r is None:
                continue
            lo, hi = out.get(r[0], (None, None))
            if float(pay) >= 0.5:
                lo = r[1] if lo is None else max(lo, r[1])
            else:
                hi = r[1] if hi is None else min(hi, r[1])
            out[r[0]] = (lo, hi)
        return {d: v for d, v in out.items() if v[0] is not None and v[1] is not None and v[1] > v[0]}

    def refresh(self, ctx, bars):
        mem = ctx.memory
        for m in ctx.markets:
            if m.series in ("KXDIESELD", "KXDIESELW") and m.close:
                r = self.split(m.id)
                if r:
                    mem["off"] = float(m.close) - r[0]
        off = mem.get("off", 18000.0)
        book = mem.setdefault("prints", {})
        for d, (lo, hi) in self.brackets(ctx).items():
            key = str(int(d))
            if key in book and book[key][1] <= hi - lo:
                continue
            tg = self.target(bars, d + off, d + off)
            book[key] = [0.5 * (lo + hi), hi - lo, None if tg is None else 0.5 * (lo + hi) - tg]
        for key in sorted(book)[:-45]:
            del book[key]
        return book

    def retail_margin(self, book):
        obs = sorted(v[2] for _k, v in sorted(book.items())[-20:] if v[2] is not None)
        n = len(obs)
        if n == 0:
            return self.p.margin_prior, 0.08
        med = obs[n // 2] if n % 2 else 0.5 * (obs[n // 2 - 1] + obs[n // 2])
        return ((n * med + self.p.prior_w * self.p.margin_prior) / (n + self.p.prior_w),
                min(0.12, max(0.02, stdev(obs))) if n >= 4 else 0.06)

    def model_errors(self, ctx, book, bars, mg):
        """(actual - one-step forecast, days) between consecutive inferred prints."""
        off = ctx.memory.get("off", 18000.0)
        ks = sorted(book, key=float)
        res = []
        for a, b in zip(ks, ks[1:]):
            gap = (float(b) - float(a)) / 86400.0
            if 0 < gap <= 4.0:
                t0, t1 = float(a) + off, float(b) + off
                tg = self.target(bars, t0, t1)
                if tg is not None:
                    res.append((book[b][0] - self.reach(book[a][0], tg + mg, gap), gap))
        return res[-20:]

    def centre(self, ctx, book, bars, settle):
        if not book:
            return None
        key = max(book, key=float)
        lvl, width, _o = book[key]
        t0 = float(key) + ctx.memory.get("off", 18000.0)
        anc = self.ladder_anchor(ctx)
        if anc is not None and anc[1] > t0 and anc[1] <= settle:
            lvl, t0, width = anc[0], anc[1], 0.005          # live-priced level, one daily strike step wide
        if ctx.now - t0 > self.p.max_age * 86400.0 or settle <= t0:
            return None
        mg, msd = self.retail_margin(book)
        tg = self.target(bars, ctx.now, settle)
        if tg is None:
            return None
        days = (settle - t0) / 86400.0
        mu = self.reach(lvl, tg + mg, days)
        errs = self.model_errors(ctx, book, bars, mg)
        if len(errs) < self.p.min_err:
            return None
        rmse = math.sqrt(mean([e * e for e, _g in errs]))
        if rmse > self.p.kill_rmse:
            return None
        per_day = math.sqrt(mean([e * e / g for e, g in errs]))
        mu += 0.5 * mean([e / g for e, g in errs]) * min(days, 3.0)
        sd = math.sqrt((0.29 * width) ** 2 + msd ** 2 + self.p.sd_day ** 2 * days)
        return mu, max(sd, 1.2 * per_day * math.sqrt(days))

    def ladder_centre(self, rungs):
        """Strike where the rung mids cross one half: a sanity anchor, never a fair."""
        pts = sorted((k, 0.5 * (m.yb + m.ya)) for k, m in rungs if m.yb is not None and m.ya is not None)
        for (k1, p1), (k2, p2) in zip(pts, pts[1:]):
            if p1 > p2 and p1 >= 0.5 >= p2:
                return k1 + (k2 - k1) * (p1 - 0.5) / (p1 - p2)
        return None

    def ladder_anchor(self, ctx):
        """(level, close_ts) priced by the nearest-closing open KXDIESELD ladder (its 0.5 crossing), or None."""
        evs = {}
        for m in ctx.markets:
            if m.series == "KXDIESELD" and m.close and m.close - ctx.now > 900 and m.strike and m.strike.get("floor") is not None:
                evs.setdefault(m.event, []).append(m)
        if not evs:
            return None
        ms = min(evs.values(), key=lambda g: g[0].close)
        imp = self.ladder_centre([(m.strike["floor"], m) for m in ms])
        return None if imp is None else (imp, float(ms[0].close))

    def watch_brackets(self, ctx):
        """Watch the rungs bracketing the 0.5 crossing of the nearest-closing event of each diesel series, and keep
        watching a closed event's rungs (no longer in ctx.markets) until they show in ctx.settled."""
        mem = ctx.memory
        wl = mem.setdefault("wl", {})
        for ev in list(wl):
            close, ids = wl[ev]
            ids = [i for i in ids if i not in ctx.settled]
            if not ids or ctx.now - close > 4 * 86400.0:
                del wl[ev]
            else:
                wl[ev] = [close, ids]
        for series in ("KXDIESELD", "KXDIESELW"):
            evs = {}
            for m in ctx.markets:
                if m.series == series and m.close and m.strike and m.strike.get("floor") is not None:
                    evs.setdefault(m.event, []).append(m)
            if not evs:
                continue
            ev = min(evs, key=lambda e: evs[e][0].close)
            pts = sorted((m.strike["floor"], 0.5 * (m.yb + m.ya), m.id) for m in evs[ev]
                         if m.yb is not None and m.ya is not None)
            if not pts:
                continue
            hi = [i for i, p in enumerate(pts) if p[1] >= 0.5]
            lo = [i for i, p in enumerate(pts) if p[1] < 0.5]
            idx = set()
            if hi:
                idx.update((max(hi) - 1, max(hi)))
            if lo:
                idx.update((min(lo), min(lo) + 1))
            ids = [pts[i][2] for i in sorted(idx) if 0 <= i < len(pts)]
            wl[ev] = [float(evs[ev][0].close), ids]
        for ev in sorted(wl, key=lambda e: wl[e][0]):
            ctx.watch(*wl[ev][1])

    def on_tick(self, ctx):
        self.watch_brackets(ctx)
        if not ctx.perp("KXDIESELFUTURE") or ctx.limits.blocked:
            return
        bars = ctx.perp_hist("KXDIESELFUTURE", res="bars", und=True)
        if len(bars) < 48:
            return
        book = self.refresh(ctx, bars)
        by_event = {}
        for m in ctx.markets:
            if m.series in ("KXDIESELD", "KXDIESELW") and m.close and m.strike and m.strike.get("floor") is not None:
                by_event.setdefault(m.event, []).append(m)
        if not by_event and not ctx.positions:
            return
        side_held = {}
        used = 0.0
        for tok, pos in ctx.positions.items():
            m = ctx.get(tok)
            if m is not None and m.series in ("KXDIESELD", "KXDIESELW") and pos.q > 0:
                side_held[m.event] = tok.endswith(":Y")
                used += pos.q * (pos.avg or 0.0)
        budget = self.p.book_frac * ctx.equity - used
        mult = ctx.limits.size_mult if ctx.limits.size_mult is not None else 1.0
        for ev, ms in by_event.items():
            settle = ms[0].close
            span = self.p.weekly_days if ms[0].series == "KXDIESELW" else self.p.daily_days
            cen = self.centre(ctx, book, bars, settle)
            if cen is None:
                continue
            mu, sd = cen
            rungs = [(m.strike["floor"], m) for m in ms]
            anchor = self.ladder_centre(rungs)
            usable = anchor is not None and abs(mu - anchor) <= self.p.max_gap and 900 < settle - ctx.now <= span * 86400.0
            picks = []
            for k, m in rungs:
                p = strike_prob(m, lambda x: prob_above_normal(mu, sd, x))
                if p is None:
                    continue
                for yes, bid, ask in ((True, m.yb, m.ya), (False, m.nb, m.na)):
                    tok = m.token("Y" if yes else "N")
                    fair = p if yes else 1.0 - p
                    if ctx.pos(tok) > 0:
                        if bid is not None and fair <= bid + self.p.exit_gap:
                            ctx.sell(tok, ctx.pos(tok), tag="edge gone")
                        continue
                    if not usable or ask is None or not (self.p.px_lo <= ask <= self.p.px_hi):
                        continue
                    if side_held.get(ev, yes) != yes:
                        continue
                    shift = (mu - anchor) * (1.0 if yes else -1.0)
                    edge = fair - ctx.cost_per(m.id, ask)
                    if shift >= self.p.min_shift and edge >= self.p.edge_min:
                        picks.append((edge, tok, m, ask, p))
            picks.sort(key=lambda c: -c[0])
            for edge, tok, m, ask, p in picks[:int(self.p.max_rungs)]:
                cost = ctx.cost_per(m.id, ask)
                usd = self.p.notional * mult * min(1.0, max(0.25, edge / 0.08))
                if ctx.limits.market_loss:
                    usd = min(usd, 0.9 * ctx.limits.market_loss)
                qty = int(min(usd, budget) / cost)
                if qty >= 1 and ctx.cash > qty * cost:
                    budget -= qty * cost
                    ctx.buy(tok, qty, fair=p, limit=ask, tag="diesel pass-through")
    # EVOLVE-BLOCK-END
