"""P8 Structural arb: maker quotes on newly listed ladder strikes at the sibling-implied fair
(Research Bazaar NEWLIST-001).

When Kalshi lists a ladder or adds a strike, the first quotes come from presence-paid liquidity
providers who post every strike at a fixed width and size (10c wide, 200 lots on the live examples),
ignoring what the neighbouring strikes already say. For a threshold strike T between two quoted
neighbours L < T < U of the same subject, P(X > T) must lie between P(X > U) and P(X > L); linear
interpolation in the strike gives a fair the provider's template does not use. We post post-only bids
on YES and/or NO inside the provider's spread at least min_edge (after maker fee) through that fair,
only on markets listed in the last 24 h (engine flag `new`) or never traded, only while the band is
wide (min_spread) and the neighbours are consistent (monotone, at most max_gap apart; never across a
cliff). Inventory is capped per market; quotes are cancelled and the market paused after a large
print through our fair or a jump in the neighbour-implied fair (first takers in a new market may hold
news). Strike types are read from strike_type/floor/cap, never from tickers. Positions settle inside
max_days. Scope is the template-quoted ladders the mechanism is about: an exact list of non-sports
ladders without an underlying (shutdown counts and lengths, gas, Fed, CPI, payrolls, unemployment).
Crypto and index ladders (an underlying: HFT-quoted, P3's book) and sports lines (both teams' spread
strikes share one game subject, so interpolation could cross teams) are never quoted.
"""
import math

from engine.sdk import Strategy


def horizon_ok(m, now, days):
    t = m.get("exp") or m.get("close")
    return t is not None and t > now and t - now <= days * 86400.0


def up_point(m):
    """(threshold, +1 if YES = above it, -1 if YES = below it) for a one-sided numeric strike, else None."""
    s = m.get("strike") or {}
    t = s.get("type")
    if t in ("greater", "greater_or_equal") and s.get("floor") is not None:
        return float(s["floor"]), 1
    if t in ("less", "less_or_equal") and s.get("cap") is not None:
        return float(s["cap"]), -1
    return None


class NewListMaker(Strategy):
    NAME = "New-listing ladder maker"
    POD = "P8"
    CADENCE = "fast"
    THESIS = ("New ladder strikes are first quoted by presence-paid liquidity providers at a fixed width around a "
              "template price, ignoring what the traded neighbouring strikes already imply. We rest post-only bids "
              "1-3c inside that band on whichever side the neighbour-interpolated fair favours, so early takers "
              "(often retail drawn by a fresh headline) trade with us instead of paying the provider's full half "
              "spread. Wrong if after 30 days or 60 maker fills the mean markout (mid at fill+24h, or settlement if "
              "sooner) is below +1c per contract net of fees, or there are fewer than 20 maker fills in 30 days.")
    PARAMS = {
        "series": ["KXNUMSHUTDOWNS", "KXSTOPGAPLEN", "KXAAAGASW", "KXAAAGASM", "KXFED", "KXCPI", "KXPAYROLLS",
                   "KXU3"],
        "any_series": False,
        "max_days": 14,
        "min_spread": 0.03,
        "min_edge": 0.015,
        "max_gap": 0.25,
        "max_sib_spread": 0.12,
        "band": [0.06, 0.94],
        "quote_qty": 30,
        "max_inv": 60,
        "risk_frac": 0.4,
        "max_markets": 8,
        "ttl": 3,
        "fade": 0.03,
        "big_print": 60,
        "jump": 0.05,
        "pause_s": 1800,
    }

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        p = self.p
        mem = ctx.memory
        pause = mem.setdefault("pause", {})
        last_fair = mem.setdefault("fair", {})
        for mid in sorted(pause):
            if pause[mid] <= ctx.now:
                del pause[mid]
        targets = self.targets(ctx)
        resting = {}
        for o in ctx.resting:
            if o.side == "buy":
                resting.setdefault(o.inst[:-2], []).append(o)
        for mid in sorted(resting):
            if mid not in targets or mid in pause or ctx.limits.blocked:
                ctx.cancel_all(mid)
        if ctx.limits.blocked:
            return
        ctx.watch(*sorted(targets))
        new_fair = {}
        for mid in sorted(targets):
            m, fair = targets[mid]
            prev = last_fair.get(mid)
            new_fair[mid] = round(fair, 4)
            if mid in pause:
                continue
            if self.adverse(ctx, m, fair, prev):
                ctx.cancel_all(mid)
                pause[mid] = ctx.now + p.pause_s
                ctx.log(f"pause {mid[2:40]}: adverse print or fair jump")
                continue
            self.quote(ctx, m, fair, resting.get(mid, []))
        mem["fair"] = new_fair

    def targets(self, ctx):
        """{market id: (market, fair)} for new or untraded one-sided strikes with consistent neighbours."""
        p = self.p
        sset = set(p.series)
        ladders = {}
        for m in ctx.markets:
            if m.status not in (None, "active") or not horizon_ok(m, ctx.now, p.max_days):
                continue
            if not p.any_series and m.series not in sset:
                continue                                   # exact series: KXFED is not KXFEDDECISION
            if m.und or str(ctx.subject(m)).startswith("G:"):
                continue                                   # no underlying ladders, no sports lines
            pt = up_point(m)
            if pt is None:
                continue
            ladders.setdefault((m.event or m.id, ctx.subject(m)), []).append((pt[0], pt[1], m))
        cands = []
        for key in sorted(ladders):
            rows = sorted(ladders[key], key=lambda r: (r[0], r[2].id))
            known = []
            for t, sgn, m in rows:
                if m.yb is None or m.ya is None or m.ya - m.yb > p.max_sib_spread or not (m.vol or 0) > 0:
                    continue
                known.append((t, m.mid if sgn > 0 else 1.0 - m.mid, m.id))
            for t, sgn, m in rows:
                if not (m.new or not (m.vol or 0) > 0) or m.yb is None or m.ya is None:
                    continue
                if m.ya - m.yb < p.min_spread or not (p.band[0] <= m.mid <= p.band[1]):
                    continue
                lo = [k for k in known if k[0] < t and k[2] != m.id]
                hi = [k for k in known if k[0] > t and k[2] != m.id]
                if not lo or not hi:
                    continue
                (tl, pl, _), (tu, pu, _) = lo[-1], hi[0]
                if pl < pu or pl - pu > p.max_gap:
                    continue
                f = pl + (pu - pl) * (t - tl) / (tu - tl)
                fair = f if sgn > 0 else 1.0 - f
                cands.append((-(m.ya - m.yb), m.id, m, min(0.98, max(0.02, fair))))
        cands.sort(key=lambda c: (c[0], c[1]))
        return {c[1]: (c[2], c[3]) for c in cands[: p.max_markets]}

    def adverse(self, ctx, m, fair, prev):
        p = self.p
        if prev is not None and abs(fair - prev) >= p.jump:
            return True
        for pr in ctx.trades(m.id):
            if (pr.get("n") or 0) >= p.big_print and abs((pr.get("yp") or fair) - fair) >= p.fade:
                return True
        return False

    def quote(self, ctx, m, fair, mine):
        p = self.p
        tick = m.tick or 0.01
        net = ctx.pos(m.token("Y")) - ctx.pos(m.token("N"))
        used = sum(pp.q * pp.avg for t, pp in ctx.positions.items() if t[:-2] == m.id)
        room = p.risk_frac * (ctx.limits.market_loss or 0.0) - used
        want = {}
        for side, fs, bid, ask, inv in (("Y", fair, m.yb, m.ya, net), ("N", 1.0 - fair, m.nb, m.na, -net)):
            if bid is None or ask is None or inv >= p.max_inv:
                continue
            px = math.floor((fs - p.min_edge) / tick + 1e-9) * tick
            px = min(px, ask - tick)
            px -= tick * math.ceil(ctx.fee(m.id, px, 100, maker=True) / 100.0 / tick - 1e-9)
            px = round(px, 4)
            if px < bid - 1e-9 or px <= 0.0 or fs - px - ctx.fee(m.id, px, 100, maker=True) / 100.0 < p.min_edge - 1e-9:
                continue
            q = int(min(p.quote_qty, p.max_inv - inv, math.floor(room / max(px, 0.01))))
            if q >= 1:
                want[m.token(side)] = (px, q)
        for o in mine:
            w = want.get(o.inst)
            if w is not None and abs(o.limit - w[0]) < 1e-9:
                del want[o.inst]
            else:
                ctx.cancel(o.id)
        for tok in sorted(want):
            px, q = want[tok]
            ctx.buy(tok, q, fair, limit=px, post_only=True, ttl=p.ttl, tag="newlist quote")
    # EVOLVE-BLOCK-END
