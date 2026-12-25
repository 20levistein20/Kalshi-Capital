"""AAA retail-fuel path markets (running max / min) against the terminal ladder on the same underlying.

KXAAAGASMAXM / MINM (within the month) and KXAAAGASMAX / MIN (within the year) ask whether the AAA national
average ever prints beyond a barrier before the window ends; the diesel yearly MAXY / MINY do the same for
diesel. The month-end ladder (KXAAAGASM, diesel MON / YE) on the SAME number is the deep, liquid price of where
the level will be at the close. Two relations hold for any process: P(max >= K) >= P(terminal > K) and
P(min <= K) >= P(terminal < K); and AAA posts ONE value per day, so the path is a daily walk, not a continuous
one. The model reads the terminal distribution from the two-sided rungs, anchors the start at the next-day
ladder's median, and integrates a discrete-monitoring Brownian bridge (Broadie-Glasserman barrier shift) from
that start to every terminal value: drift is already inside the terminal ladder. Daily sigma is bracketed, not
assumed (lower: width of the next-day ladder; upper: iid walk implied by the terminal spread; narrowed by the
bot's own log of daily levels once it has one). It buys only where the whole bracket, net of fee, still clears
the ask (or the NO ask), and stands aside whenever the state is ambiguous.
"""
import math
import re

from engine.sdk import Strategy, norm_cdf, norm_ppf

BETA = 0.5826        # Broadie-Glasserman shift for discrete monitoring: barrier moved BETA * sigma away
MONTHS = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10,
          "NOV": 11, "DEC": 12}


class AAAPathParity(Strategy):
    NAME = "AAA path vs terminal parity"
    POD = "P5"
    CADENCE = "slow"
    THESIS = ("AAA running max/min markets are thin retail books (spreads 1-8c) priced on a narrative, while the "
              "month-end AAA ladder on the same number is deep and well arbitraged; a path market can never be "
              "worth less than the terminal ladder beyond the same strike, and with one AAA print a day its "
              "price is a discrete-monitoring bridge from the next-day level to the terminal distribution, so "
              "the other side is retail paying for barrier stories. Wrong if, after 25 settled path trades, "
              "the realised hit rate of what we bought NO on is more than 6 points above the model's mean "
              "P(YES), or net P&L after fees is negative after 21 days.")
    PARAMS = {"min_edge": 0.04, "bound_edge": 0.03, "model_pad": 0.01, "size_usd": 30.0, "max_open": 4,
              "max_per_cluster": 2, "max_spread": 0.08, "max_term_spread": 0.03, "min_anchors": 3,
              "min_gap": 0.01, "max_level_w": 0.012, "min_ask_size": 5.0, "sig_floor": 0.002, "px_lo": 0.03,
              "px_hi": 0.97, "max_dev": 0.2, "seg_frac": 0.045, "take_gap": 0.03, "meas_n": 6, "level_age_h": 18.0, "quote": 1, "max_quotes": 2,
              "quote_ttl": 1}
    BANDS = {"min_edge": [0.03, 0.10], "size_usd": [0.0, 60.0], "model_pad": [0.005, 0.03], "max_open": [0, 6]}

    # EVOLVE-BLOCK-START
    # path series -> (underlying key, 'hi' = max / 'lo' = min); exact series match only (prefixes collide)
    MAP = {"KXAAAGASMAXM": ("gas", "hi"), "KXAAAGASMINM": ("gas", "lo"),
           "KXAAAGASMAX": ("gas", "hi"), "KXAAAGASMIN": ("gas", "lo"),
           "KXDIESELMAXY": ("dsl", "hi"), "KXDIESELMINY": ("dsl", "lo")}
    # underlying -> (terminal ladder series, next-day / weekly level ladders in order of preference)
    UND = {"gas": (("KXAAAGASM",), ("KXAAAGASD", "KXAAAGASW")),
           "dsl": (("KXDIESELMON", "KXDIESELYE"), ("KXDIESELD", "KXDIESELW"))}

    @staticmethod
    def tday(mid):
        """Day number (days since the epoch) of the date code in a ticker's second segment, else None."""
        parts = str(mid or "").split(":", 1)[-1].split("-")
        g = re.match(r"^(\d\d)([A-Z]{3})(\d\d)", parts[1]) if len(parts) > 2 else None
        if not g or g.group(2) not in MONTHS:
            return None
        y, mo, d = 2000 + int(g.group(1)), MONTHS[g.group(2)], int(g.group(3))
        y -= 1 if mo <= 2 else 0
        era = y // 400
        yoe = y - era * 400
        doy = (153 * (mo + (-3 if mo > 2 else 9)) + 2) // 5 + d - 1
        return era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy - 719468

    @staticmethod
    def rung(m):
        st = m.get("strike") or {}
        return st.get("floor") if st.get("type") == "greater" else None

    def terminal(self, ctx, series, end):
        """Two-sided rungs of the terminal ladders closing on the window's last day -> [(K, yb, ya)], notes."""
        p, by_k, notes = self.p, {}, []
        for m in ctx.markets:
            K = self.rung(m)
            if m.series not in series or K is None or self.tday(m.id) != end:
                continue
            if m.yb is None or m.ya is None or m.ya - m.yb > p.max_term_spread or not 0.01 <= 0.5 * (m.yb + m.ya) <= 0.99:
                notes.append("%.3f" % K)
                continue
            b = by_k.setdefault(K, [m.yb, m.ya])
            b[0], b[1] = max(b[0], m.yb), min(b[1], m.ya)
        out = [(K, b[0], b[1]) for K, b in sorted(by_k.items()) if b[0] <= b[1]]
        return out, notes

    @staticmethod
    def curve(rungs, side):
        """Piecewise (K, z) anchors, z = probit of the CDF read at the bid ('b', larger CDF) or ask ('a')."""
        pts, last = [], -9.0
        for K, yb, ya in rungs:
            sv = ya if side == "a" else yb                  # P(X > K) read at this side of the book
            z = norm_ppf(min(0.995, max(0.005, 1.0 - sv)))
            if z > last + 0.02:
                pts.append((K, z))
                last = z
            elif z < 0.0 and pts:                           # tied probability in the lower tail: keep the rung nearer the middle
                pts[-1] = (K, pts[-1][1])
        return pts

    @staticmethod
    def z_of(pts, x):
        i = 1
        while i < len(pts) - 1 and x > pts[i][0]:
            i += 1
        (k0, z0), (k1, z1) = pts[i - 1], pts[i]
        return z0 + (z1 - z0) * (x - k0) / (k1 - k0)

    @staticmethod
    def x_of(pts, z):
        """Terminal level at probit z (inverse of z_of; the end slopes extend the tails)."""
        j = 1
        while j < len(pts) - 1 and z > pts[j][1]:
            j += 1
        (k0, z0), (k1, z1) = pts[j - 1], pts[j]
        return k0 + (k1 - k0) * (z - z0) / (z1 - z0)

    def grid(self, pts, n=140, zmax=4.0):
        """[(x, weight)] quantile grid of the interpolated terminal law."""
        zb = [-zmax + 2.0 * zmax * i / n for i in range(n + 1)]
        out = []
        for i in range(n):
            lo_c = 0.0 if i == 0 else norm_cdf(zb[i])
            hi_c = 1.0 if i == n - 1 else norm_cdf(zb[i + 1])
            out.append((self.x_of(pts, 0.5 * (zb[i] + zb[i + 1])), hi_c - lo_c))
        return out

    @staticmethod
    def bridge(kind, K, S, N, sig, grid):
        """P(a daily walk from S (N steps left) touches K | the terminal law): terminal beyond K counts as 1,
        otherwise the Brownian-bridge touch probability with the barrier moved BETA*sig away."""
        Kc = K - BETA * sig if kind == "lo" else K + BETA * sig
        d0 = (S - Kc) if kind == "lo" else (Kc - S)
        tot, den = 0.0, sig * sig * N
        for x, w in grid:
            if (kind == "lo" and x <= K) or (kind == "hi" and x >= K):
                tot += w
            else:
                tot += w * math.exp(-2.0 * d0 * abs(x - Kc) / den)
        return min(1.0, tot)

    def level(self, ctx, series):
        """(S, width, day, sd, series) from the earliest next-day / weekly ladder: S is the middle of the rung pair that
        brackets the median using bids >= 0.5 and asks <= 0.5, sd the width read off two-sided rungs."""
        for sr in series:
            ms = [m for m in ctx.markets if m.series == sr and self.rung(m) is not None and self.tday(m.id) is not None]
            if not ms:
                continue
            day = min(self.tday(m.id) for m in ms)
            ms = sorted([m for m in ms if self.tday(m.id) == day], key=lambda m: self.rung(m))
            lo = [self.rung(m) for m in ms if m.yb is not None and m.yb >= 0.5]
            hi = [self.rung(m) for m in ms if m.ya is not None and m.ya <= 0.5]
            if not lo or not hi or max(lo) >= min(hi) or min(hi) - max(lo) > self.p.max_level_w:
                continue
            two = [(self.rung(m), norm_ppf(1.0 - 0.5 * (m.yb + m.ya))) for m in ms
                   if m.yb is not None and m.ya is not None and 0.03 <= 0.5 * (m.yb + m.ya) <= 0.97]
            sd = None
            if len(two) >= 2:
                two.sort(key=lambda t: abs(t[1]))
                (k1, z1), (k2, z2) = two[0], two[1]
                sd = abs((k2 - k1) / (z2 - z1)) if abs(z2 - z1) > 0.05 else None
            return 0.5 * (max(lo) + min(hi)), min(hi) - max(lo), day, sd, sr
        return None

    def measured(self, mem, und, day, S):
        """Log the next-day level by date; RMS of consecutive daily changes once meas_n of them exist."""
        lv = mem.setdefault("lv_" + und, {})
        lv[str(day)] = round(S, 5)
        for k in sorted(lv, key=int)[:-40]:
            del lv[k]
        ds = sorted(int(k) for k in lv)
        ch = [lv[str(b)] - lv[str(a)] for a, b in zip(ds, ds[1:]) if b - a == 1]
        if len(ch) < self.p.meas_n:
            return None
        return math.sqrt(sum(c * c for c in ch) / len(ch))

    def build(self, ctx, und, end):
        """Everything one (underlying, window end) needs; a string when the state cannot be priced."""
        p, mem = self.p, ctx.memory
        tser, lser = self.UND[und]
        rungs, dropped = self.terminal(ctx, tser, end)
        pa, pb = self.curve(rungs, "a"), self.curve(rungs, "b")
        if len(pa) < p.min_anchors or len(pb) < p.min_anchors:
            return "few_anchors(%d)" % len(rungs)
        lv = self.level(ctx, lser)
        key = "last_" + und
        if lv is not None:
            S, w, day, sdD, sr = lv
            sm = self.measured(mem, und, day, S) if sr == lser[0] else None
            mem[key] = [day, S, ctx.now]
        else:
            last = mem.get(key)
            if not last or ctx.now - last[2] > p.level_age_h * 3600.0:
                return "no_level"
            day, S, w, sdD, sm = last[0], last[1], p.max_level_w, None, None
        N = end - day
        if N < 1:
            return "no_steps"
        ga, gb = self.grid(pa), self.grid(pb)
        sd_t = max(0.5 * (self.x_of(c, 1.0) - self.x_of(c, -1.0)) for c in (pa, pb))   # 16-84% half-width: tail-proof
        s_hi = sd_t / math.sqrt(N)
        s_lo = max(p.sig_floor, sdD or 0.0)
        if sm:      # measured RMS of daily changes: narrows the bracket, and lifts the top if changes are noisier than iid
            s_lo, s_hi = max(s_lo, 0.5 * sm), max(sm, min(s_hi, 1.5 * sm))
        s_hi = max(s_hi, s_lo)
        return {"pts": {"a": pa, "b": pb}, "grid": {"a": ga, "b": gb}, "S": S, "w": w, "N": N, "day": day,
                "s_lo": s_lo, "s_hi": s_hi, "sd_t": sd_t, "lo_k": pa[0][0], "hi_k": pa[-1][0], "n_r": len(rungs),
                "measured": sm, "fresh": lv is not None}

    @staticmethod
    def interp_gap(pts, K):
        """Held-out-error proxy: |CDF at K read linear in probit - read linear in probability| between its two
        anchors (0 at an anchor). Leave-one-out on the recorded ladders gave 6c (gas) to 21c (diesel) of MAE."""
        i = 1
        while i < len(pts) - 1 and K > pts[i][0]:
            i += 1
        (k0, z0), (k1, z1) = pts[i - 1], pts[i]
        if not k0 <= K <= k1:
            return 0.0
        w = (K - k0) / (k1 - k0)
        return abs(norm_cdf(z0 + w * (z1 - z0)) - ((1 - w) * norm_cdf(z0) + w * norm_cdf(z1)))

    def price(self, kind, K, B):
        """(p_lo, p_hi, p_term_lo, p_term_hi, outside) for P(YES) of one barrier, padded; a string when the level
        is on the wrong side of, or too close to, the barrier. outside = the strike lies beyond the terminal
        anchors (tails extrapolated: shown, never traded)."""
        p = self.p
        gap = (B["S"] - K) if kind == "lo" else (K - B["S"])
        if gap < p.min_gap + 0.5 * B["w"]:
            return "level_gap"
        lo_x, hi_x = min(K, B["S"]), max(K, B["S"])     # interpolating across a wide anchor gap invents tail mass
        for (k0, _), (k1, _) in zip(B["pts"]["a"], B["pts"]["a"][1:]):
            if k1 - k0 > p.seg_frac * B["S"] and min(k1, hi_x) - max(k0, lo_x) > 0.25 * (k1 - k0):
                return "anchor_gap"
        far, near = (0.5 * B["w"], -0.5 * B["w"]) if kind == "lo" else (-0.5 * B["w"], 0.5 * B["w"])
        cl, ch = ("a", "b") if kind == "lo" else ("b", "a")      # curve that gives the lower / higher path prob
        p_lo = self.bridge(kind, K, B["S"] + far, B["N"], B["s_lo"], B["grid"][cl])
        p_hi = self.bridge(kind, K, B["S"] + near, B["N"], B["s_hi"], B["grid"][ch])

        def term(side):
            c = norm_cdf(self.z_of(B["pts"][side], K))
            return c if kind == "lo" else 1.0 - c
        t_lo, t_hi = term(cl), term(ch)
        pad = p.model_pad + max(self.interp_gap(B["pts"]["a"], K), self.interp_gap(B["pts"]["b"], K))
        return (max(0.0, p_lo - pad), min(1.0, p_hi + pad), max(0.0, t_lo - pad), min(1.0, t_hi + pad),
                not B["lo_k"] <= K <= B["hi_k"])

    def scan(self, ctx):
        """One row per AAA path market in the window: quotes, the model bracket, edges net of fee, and why not."""
        p, rows, cache = self.p, [], {}
        for m in ctx.markets:
            if m.series not in self.MAP:
                continue
            und, kind = self.MAP[m.series]
            st = m.get("strike") or {}
            K = st.get("floor") if kind == "hi" else st.get("cap")
            end = self.tday(m.id)
            r = {"id": m.id, "series": m.series, "und": und, "kind": kind, "K": K, "yb": m.yb, "ya": m.ya,
                 "nb": m.nb, "na": m.na, "yas": m.yas, "ybs": m.ybs, "why": None}
            rows.append(r)
            if K is None or end is None:
                r["why"] = "no_strike_or_date"
                continue
            if (und, end) not in cache:
                cache[(und, end)] = self.build(ctx, und, end)
            B = cache[(und, end)]
            if isinstance(B, str):
                r["why"] = B
                continue
            r["B"] = {k: B[k] for k in ("S", "N", "s_lo", "s_hi", "sd_t", "n_r", "measured", "fresh")}
            res = self.price(kind, K, B)
            if isinstance(res, str):
                r["why"] = res
                continue
            r["p_lo"], r["p_hi"], r["t_lo"], r["t_hi"], out = res
            cy = ctx.cost_per(m.id, m.ya) if m.ya is not None else None
            cn = ctx.cost_per(m.id, m.na) if m.na is not None else None
            r["edge_y"] = (r["p_lo"] - cy) if cy is not None else None
            r["edge_n"] = (1.0 - r["p_hi"] - cn) if cn is not None else None
            r["bound_y"] = (r["t_lo"] - cy) if cy is not None else None   # relation 1: terminal ladder alone
            if m.ya is None and m.na is None:
                r["why"] = "no_quote"
            elif m.yb is None or m.ya is None or m.ya - m.yb > p.max_spread:
                r["why"] = "one_sided_or_wide"
            elif out:
                r["why"] = "outside_anchors"
            elif not r["p_lo"] - p.max_dev <= 0.5 * (m.yb + m.ya) <= r["p_hi"] + p.max_dev:
                r["why"] = "state_conflict"          # market far outside the bracket: we are missing state (a crossed rung?)
        return rows

    def on_tick(self, ctx):
        p, lim, mem = self.p, ctx.limits, ctx.memory
        rows = self.scan(ctx)
        by_id = {r["id"]: r for r in rows}
        ok = [r for r in rows if r["why"] is None]
        ctx.log("aaa path: %d in window, %d priced, %d with edge>=%.2f" % (
            len(rows), len(ok), sum(1 for r in ok if max(r["edge_y"], r["edge_n"] or -1) >= p.min_edge), p.min_edge))
        if lim.blocked or lim.state in ("halt", "frozen"):
            return
        mult = lim.size_mult if lim.size_mult is not None else 1.0
        held = {}
        for tok, pos in ctx.positions.items():
            mk = ctx.get(tok)
            if mk is not None and mk.series in self.MAP and pos.q > 0:
                held[tok] = (mk, pos)
        # exits: only when the market bid is above even our upper fair for the side we hold
        for tok, (mk, pos) in held.items():
            r = by_id.get(mk.id)
            if r is None or r["why"] is not None:
                continue
            yes = tok.endswith(":Y")
            own_hi, bid = (r["p_hi"], mk.yb) if yes else (1.0 - r["p_lo"], mk.nb)
            if bid and own_hi < bid - p.take_gap:
                ctx.sell(tok, pos.q, tag="exit bid above upper fair")
        # entries and resting quotes
        n_cl = {}
        for tok, (mk, _) in held.items():
            k = self.MAP[mk.series]
            n_cl[k] = n_cl.get(k, 0) + 1
        cands, quotes = [], []
        for r in ok:
            if not r["B"]["fresh"]:      # level carried forward: no new entry and no resting quote
                continue
            m = ctx.get(r["id"])
            if m is None or ctx.pos(m.token("Y")) > 0 or ctx.pos(m.token("N")) > 0:
                continue
            mid_p = 0.5 * (r["p_lo"] + r["p_hi"])
            if p.px_lo <= m.ya <= p.px_hi and (m.yas or 0) >= p.min_ask_size:
                if r["edge_y"] >= p.min_edge or r["bound_y"] >= p.bound_edge:
                    cands.append((max(r["edge_y"], r["bound_y"]), m, "Y", m.ya, m.yas, mid_p, r))
            if m.na is not None and p.px_lo <= m.na <= p.px_hi and (m.ybs or 0) >= p.min_ask_size and r["edge_n"] >= p.min_edge:
                cands.append((r["edge_n"], m, "N", m.na, m.ybs, mid_p, r))      # a NO ask is the YES bid: same size
            if p.quote:
                qy = math.floor((r["p_lo"] - p.min_edge) * 100.0) / 100.0
                qn = math.floor((1.0 - r["p_hi"] - p.min_edge) * 100.0) / 100.0
                if m.yb is not None and qy >= m.yb and qy < m.ya and qy >= p.px_lo:
                    quotes.append((p.min_edge, m, "Y", qy, mid_p))
                if m.nb is not None and qn >= m.nb and m.na is not None and qn < m.na and qn >= p.px_lo:
                    quotes.append((p.min_edge, m, "N", qn, mid_p))
        cands.sort(key=lambda c: -c[0])
        used = set()
        for e, m, side, px, sz, mid_p, r in cands:
            k = self.MAP[m.series]
            if len(held) + len(used) >= p.max_open or n_cl.get(k, 0) >= p.max_per_cluster or (k, r["K"]) in used:
                continue
            cost = ctx.cost_per(m.id, px)
            usd = p.size_usd * mult
            if lim.market_loss:
                usd = min(usd, 0.9 * lim.market_loss)
            qty = min(int(usd / cost), int(0.5 * sz))
            if qty < 1 or cost * qty > ctx.cash:
                continue
            ctx.buy(m.token(side), qty, fair=mid_p, limit=px, tag="%s %s edge %.3f" % (m.series[5:], side, e))
            used.add((k, r["K"]))
            n_cl[k] = n_cl.get(k, 0) + 1
        if p.quote:
            for o in ctx.resting:
                ctx.cancel(o.id)
            n_q = 0
            for e, m, side, px, mid_p in quotes:
                if n_q >= p.max_quotes or len(held) + len(used) >= p.max_open or m.id in {c[1].id for c in cands}:
                    continue
                qty = int(0.5 * p.size_usd * mult / px)
                if qty >= 1 and px * qty <= ctx.cash:
                    ctx.buy(m.token(side), qty, fair=mid_p, limit=px, post_only=True, ttl=p.quote_ttl, tag="quote %s" % side)
                    n_q += 1
    # EVOLVE-BLOCK-END
