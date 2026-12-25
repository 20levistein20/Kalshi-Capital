"""M1 of P5-02: identical to p5_touch_race except the race's ruin probability is a price martingale.

Touch and first-passage markets (hit a price before a deadline, or hit A before B) priced from the perp.

Two shapes trade here. "When will X hit B" markets (one YES per deadline) are a single-barrier touch problem:
the reflection formula on the perp's level and vol. "Hit A before B" races are gambler's ruin for the price
martingale the settlement feed follows (log drift -vol^2/2), P(lower first) = (U - S) / (U - L) with no deadline,
multiplied out by the probability that the walk leaves the band before the deadline (a Fourier series with drift).
An open market means no barrier has printed yet, so no path history is needed. Entries need a gap larger than
fees plus a model-risk margin; exits take the edge back.
"""
import math

from engine.sdk import Strategy, realized_vol, norm_cdf, YEAR_S


class TouchRaceM1(Strategy):
    NAME = "Touch and first-passage race, martingale"
    POD = "P5"
    CADENCE = "slow"
    THESIS = ("Touch and race markets are bought as round-number stories (oil to a headline price, gold to a "
              "milestone) by retail who ignore that a barrier's hit probability is fixed by distance and vol; "
              "the perp's level and realised vol give the closed form (reflection, or gambler's ruin with a "
              "deadline), so the other side is narrative-driven retail paying for far or near barriers. Wrong "
              "if, after 30 settled touch trades, realised hit frequency of what we sold exceeds the model's "
              "average P(YES) by more than 5 points, or net P&L after fees is negative.")
    PARAMS = {"vol_mult": 1.1, "vol_w": 0.3, "vol_unc": 0.25, "min_edge": 0.06, "size_usd": 30.0,
              "yes_cap": 0.7, "max_spread": 0.15, "band_buf": 0.01, "take_gap": 0.01, "stop_gap": 0.15,
              "max_open": 4, "n_bars": 336, "min_bars": 48, "vol_floor": 0.12}
    BANDS = {"min_edge": [0.04, 0.12], "size_usd": [0.0, 60.0], "vol_w": [0.0, 0.6]}

    # EVOLVE-BLOCK-START
    # series -> (perp ticker, shape 'when' | 'race', long-run vol prior used to shrink short-window vol)
    MAP = {"KXWHENWTIHIT": ("KXWTIFUTURE", "when", 0.35), "KXWTIHIT": ("KXWTIFUTURE", "race", 0.35),
           "KXWHENGOLDHIT": ("KXGOLDPERP", "when", 0.17), "KXGOLDHIT": ("KXGOLDPERP", "race", 0.17),
           "KXWHENSILVERHIT": ("KXSILVERPERP", "when", 0.33), "KXSILVERHIT": ("KXSILVERPERP", "race", 0.33)}

    @staticmethod
    def touch(S, B, T, vol):
        """P(max (or min) of a martingale lognormal touches B before T): reflection principle."""
        if S <= 0 or B <= 0 or T <= 0 or vol <= 0:
            return None
        s = vol * math.sqrt(T)
        v2 = 0.5 * s * s
        if B > S:
            b = math.log(B / S)
            return min(1.0, norm_cdf((-b - v2) / s) + (S / B) * norm_cdf((-b + v2) / s))
        a = math.log(S / B)
        return min(1.0, norm_cdf((-a + v2) / s) + (S / B) * norm_cdf((-a - v2) / s))

    @staticmethod
    def exit_up(x, w, tau, nu=0.0):
        """P(BM with drift nu (per unit tau = vol^2 T, unit vol) started at x in (0, w) exits at w before tau).
        M1: the race passes nu = -1/2 for the way up (the price is a martingale, log drift -vol^2/2) and +1/2 for
        the mirrored way down. Infinite-horizon ruin value (1 - e^{-2 nu x}) / (1 - e^{-2 nu w}), minus the Fourier
        tail of the exit-time density that has not happened by tau. nu = 0 returns the driftless log-space value."""
        if tau <= 0:
            return 0.0
        if nu == 0.0:
            tot = x / w
            pref = 1.0
        else:
            tot = math.expm1(-2.0 * nu * x) / math.expm1(-2.0 * nu * w)
            pref = math.exp(nu * (w - x))
        c = 0.5 * nu * nu
        for n in range(1, 400):
            lam = 0.5 * n * n * math.pi ** 2 / (w * w) + c
            term = pref * ((-1) ** n) * (n * math.pi / (w * w)) * math.sin(n * math.pi * x / w) * math.exp(-lam * tau) / lam
            tot += term
            if abs(term) < 1e-7 and n > 3:
                break
        return min(1.0, max(0.0, tot))

    def race(self, S, A, Bb, T, vol):
        """P(A hit first, before the deadline). A and Bb are the two barriers; S between them."""
        L, U = min(A, Bb), max(A, Bb)
        if not (L < S < U) or T <= 0 or vol <= 0:
            return None
        w = math.log(U / L)
        x = math.log(S / L)
        tau = vol * vol * T
        up = self.exit_up(x, w, tau, -0.5)        # the price is a martingale: log drift -vol^2/2 (M1, the one change)
        dn = self.exit_up(w - x, w, tau, 0.5)     # the lower exit is the mirror image, so the drift flips sign
        return up if A == U else dn

    @staticmethod
    def parse_race(mid):
        for seg in mid.replace(":", "-").split("-"):
            if "V" in seg:
                a, _, b = seg.partition("V")
                try:
                    return float(a), float(b)
                except ValueError:
                    continue
        return None

    @staticmethod
    def parse_when(ev):
        segs = (ev or "").replace(":", "-").split("-")
        if len(segs) > 2:
            try:
                return float(segs[1])
            except ValueError:
                return None
        return None

    def model(self, ctx, m, S, vol0):
        """-> (p_lo, p_hi) for P(YES) or None."""
        p = self.p
        pk, shape, prior = self.MAP[m.series]
        T = (m.close - ctx.now) / YEAR_S if m.close else 0.0
        if T <= 0 or S <= 0:
            return None
        w = p.vol_w if T > 0.25 else 0.5 * p.vol_w
        vol = max(((1 - w) * vol0 + w * prior) * p.vol_mult, p.vol_floor)
        if shape == "when":
            B = self.parse_when(m.event or m.id)
            if B is None or B <= 0:
                return None
            if abs(math.log(S / B)) < p.band_buf or (B < S):     # touched (or about to be) / wrong side: stand aside
                return None
            fn = lambda v: self.touch(S, B, T, v)
        else:
            ab = self.parse_race(m.id)
            if ab is None:
                return None
            A, Bb = ab
            L, U = min(A, Bb), max(A, Bb)
            if not (L * (1 + p.band_buf) < S < U * (1 - p.band_buf)):
                return None
            fn = lambda v: self.race(S, A, Bb, T, v)
        vals = [fn(vol * (1 - p.vol_unc)), fn(vol), fn(vol * (1 + p.vol_unc))]
        if any(v is None for v in vals):
            return None
        return (min(vals), max(vals))

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        mine = [m for m in ctx.markets if m.series in self.MAP]
        held = {}
        for tok, pos in ctx.positions.items():
            mk = ctx.get(tok)
            if mk is not None and mk.series in self.MAP and pos.q > 0:
                held[tok] = (mk, pos)
        cache = {}
        for pk in {self.MAP[m.series][0] for m in mine} | {self.MAP[mk.series][0] for mk, _ in held.values()}:
            q = ctx.perp(pk)
            if not q or not q.get("open"):
                continue
            bars = ctx.perp_hist(pk, "ref", "bars", n=p.n_bars, und=True) or ctx.perp_hist(pk, "mid", "bars", n=p.n_bars, und=True)
            vol = realized_vol(bars) if len(bars) >= p.min_bars else None
            cs = q.get("cs") or 1.0
            S = (q.get("ref") or ctx.perp_mid(pk) or 0.0) / cs
            if vol and S > 0:
                cache[pk] = (S, vol)
        if lim.blocked or lim.state in ("halt", "frozen"):
            return
        for tok, (mk, pos) in held.items():
            pk = self.MAP[mk.series][0]
            if pk not in cache:
                continue
            S, vol = cache[pk]
            r = self.model(ctx, mk, S, vol)
            side = tok.rsplit(":", 1)[-1]
            bid = mk.yb if side == "Y" else mk.nb
            if r is None or not bid:
                continue
            p_yes = 0.5 * (r[0] + r[1])
            fair = p_yes if side == "Y" else 1.0 - p_yes
            if fair < bid - p.take_gap or fair < (pos.avg or 0.0) - p.stop_gap:
                ctx.sell(tok, pos.q, tag="exit edge gone/stop")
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
            S, vol = cache[pk]
            r = self.model(ctx, m, S, vol)
            if r is None:
                continue
            lo, hi = r
            cy = ctx.cost_per(m.id, m.ya)
            cn = ctx.cost_per(m.id, m.na)
            ey = lo - cy if 0.03 <= m.ya <= 0.97 else -1.0
            en = (1.0 - hi) - cn if (0.03 <= m.na <= 0.97 and m.yb <= p.yes_cap) else -1.0
            if ey >= p.min_edge:
                best.append((ey, m, "Y", cy, m.ya, 0.5 * (lo + hi)))
            elif en >= p.min_edge:
                best.append((en, m, "N", cn, m.na, 0.5 * (lo + hi)))
        best.sort(key=lambda x: -x[0])
        for e, m, side, cost, px_, p_yes in best[: max(0, p.max_open - len(held))]:
            qty = int(p.size_usd * mult / cost)
            if qty < 1 or cost * qty > ctx.cash:
                continue
            ctx.buy(m.token(side), qty, fair=p_yes, limit=px_, tag="touch %s edge %.3f" % (side, e))
    # EVOLVE-BLOCK-END
