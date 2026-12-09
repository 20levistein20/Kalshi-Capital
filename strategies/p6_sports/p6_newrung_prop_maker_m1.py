"""P6 Sports structure: post-only quotes on newly listed / untraded player-prop rungs at the fair their
own ladder's traded siblings imply (leave-one-out probit fit), never outside the monotone band.

Idea: NEWLIST-001 (Research Bazaar), applied to the P6 mandate's player ladders. New or never-traded
prop rungs are first quoted by fixed-width liquidity templates (wide and symmetric). The player's other
rungs already pin the rung: across one ladder the mids are close to a probit-linear curve in the
line, z(k) = norm_ppf(P(X >= k)) ~ a + b*k with b < 0, so a weighted fit on the OTHER rungs (tighter
books weigh more) gives a sibling-implied fair; the monotone band (max bid of stricter rungs, min ask
of looser rungs) clips it. We join or improve the template by one tick only where that price is at
least `edge` (plus any maker fee) better than the fair. A ladder is ONE player in ONE stat series.
Pauses: any sibling mid jump >= 5c (30 min), a poor fit, and the hours before tip (props expire hours
after the game, so the start is estimated as close - 48 h, the postponement window).
"""
import math
import re

from engine.sdk import Strategy, norm_cdf, norm_ppf, subject_key

_LAST_NUM = re.compile(r"^\d+(?:\.\d+)?$")


def prop_line(m):
    s = m.strike or {}
    if s:
        if s.get("type") in ("greater", "greater_or_equal") and s.get("floor") is not None:
            return float(s["floor"]), "strike"
        return None, None
    last = str(m.id or "").split("-")[-1]
    return (float(last), "ticker") if _LAST_NUM.match(last) else (None, None)


def probit_fit(points):
    """Weighted least squares of z on line. points: [(line, mid, weight)]. Returns (a, b) or None."""
    if len(points) < 2:
        return None
    sw = sum(w for _, _, w in points)
    xs = [(x, norm_ppf(min(0.98, max(0.02, y))), w) for x, y, w in points]
    mx = sum(x * w for x, _, w in xs) / sw
    mz = sum(z * w for _, z, w in xs) / sw
    sxx = sum(w * (x - mx) ** 2 for x, _, w in xs)
    if sxx <= 0:
        return None
    b = sum(w * (x - mx) * (z - mz) for x, z, w in xs) / sxx
    return (mz - b * mx, b) if b < 0 else None


class NewRungPropMaker(Strategy):
    NAME = "New prop rung sibling-fair maker"
    POD = "P6"
    CADENCE = "fast"
    THESIS = ("New and never-traded player-prop rungs are first quoted by fixed-width liquidity templates paid for "
              "presence, not sharp prices, while the same player's traded rungs already imply the rung's value. We "
              "rest post-only bids one tick inside the template only where the leave-one-out probit fit of the "
              "siblings, clipped to the monotone band, leaves >= 1c after maker fees; the retail taker arriving at a "
              "new number is on the other side. Wrong if after 30 days or 60 maker fills the mean markout (mid +24h, "
              "or settlement) is below +1c/contract net of fees, or fewer than 20 maker fills arrive in 30 days "
              "(NEWLIST-001 kill).")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLPASSYDS",
                   "KXNHLPTS", "KXWNBAPTS"],
        "max_vol": 250,            # 'untraded' = lifetime volume below this, or listed in the last 24 h
        "min_spread": 0.03,        # a template-wide book to step inside
        "edge": 0.01,
        "max_resid": 0.06,         # skip a ladder whose siblings do not fit the curve within 6c
        "jump": 0.05,              # sibling mid jump that pauses the ladder
        "pause_s": 1800,
        "exp_after_start_h": 3.0,  # props' expected exp ~ tip + 3 h; 7.0 made min(exp - 7h, close - 48h) always pick exp - 7h and stop quoting ~4 h before the real tip; with 3.0 close - 48 h (the scheduled start) binds
        "buffer_min": 30,          # stop quoting this long before the estimated start (pre-tip only)
        "max_days": 3,
        "qty": 10,
        "net_cap": 20,             # |YES - NO| contracts per rung
        "ladder_usd": 100.0,
        "max_rungs": 8,
        "ttl": 2,
        "min_rungs": 4,            # leave-one-out needs >= 3 siblings for the fit residual to mean anything
        "px_lo": 0.03,             # never quote in the sub-3c / supra-97c zone (phantom penny levels)
    }

    def start_of(self, m):
        """Estimated scheduled start: live props close 48 h after the scheduled start (postponement
        window); otherwise the expected expiration (or close) less a conservative game-plus-stats lag."""
        t = m.exp or m.close
        if t is None:
            return None
        est = t - self.p.exp_after_start_h * 3600.0
        if m.exp and m.close and m.close - m.exp >= 86400.0:
            est = min(est, m.close - 48 * 3600.0)
        return est

    def ladders(self, ctx):
        p = self.p
        lad = {}
        for m in sorted(ctx.series(*p.series), key=lambda x: x.id):
            if m.series not in p.series:
                continue
            start = self.start_of(m)
            if start is None or not (p.buffer_min * 60.0 < start - ctx.now <= p.max_days * 86400.0):
                continue
            line, src = prop_line(m)
            subj = subject_key(m)
            if line is None or "|" not in subj or m.mid is None:
                continue
            lad.setdefault(m.series + "/" + subj, []).append((line, src, m))
        out = {}
        for k, r in lad.items():
            if len(r) >= p.min_rungs and len({s for _, s, _ in r}) == 1:
                out[k] = sorted(((x, m) for x, _, m in r), key=lambda t: (t[0], t[1].id))
        return out

    def fair_for(self, rungs, i):
        """Sibling-implied P(YES) for rung i and its band, or None."""
        p = self.p
        line, m = rungs[i]
        pts = []
        for j, (x, o) in enumerate(rungs):
            if j == i or o.yb is None or o.ya is None:
                continue
            pts.append((x, o.mid, 1.0 / max(0.01, o.ya - o.yb)))
        fit = probit_fit(pts)
        if fit is None:
            return None
        a, b = fit
        if max(abs(norm_cdf(a + b * x) - y) for x, y, _ in pts) > p.max_resid:
            return None
        lo = max([o.yb for x, o in rungs if x > line and o.yb is not None] or [0.0])
        hi = min([o.ya for x, o in rungs if x < line and o.ya is not None] or [1.0])
        if lo >= hi:
            return None
        return min(hi, max(lo, norm_cdf(a + b * line))), lo, hi

    def on_tick(self, ctx):
        p = self.p
        mem = ctx.memory
        prev = mem.get("mid", {})
        paused = mem.setdefault("paused", {})
        for k in [k for k, ts in paused.items() if ctx.now - ts > p.pause_s]:
            del paused[k]
        cur = {}
        spent, sore = {}, set()
        for pos in ctx.positions.values():
            spent[pos.subj] = spent.get(pos.subj, 0.0) + pos.q * pos.avg
            if pos.mk is not None and pos.mk <= pos.avg - 0.10:
                sore.add(pos.subj)
        cands = []
        for key, rungs in sorted(self.ladders(ctx).items()):
            if not any(m.ya - m.yb >= p.min_spread - 1e-9 for _, m in rungs if m.yb is not None and m.ya is not None):
                continue
            mids = [round(m.mid, 3) for _, m in rungs]
            cur[key] = mids
            old = prev.get(key)
            jumped = bool(old) and len(old) == len(mids) and max(abs(a - b) for a, b in zip(old, mids)) >= p.jump - 1e-9
            if jumped:
                paused[key] = ctx.now
            if key in paused or ctx.limits.blocked:
                continue
            for i, (line, m) in enumerate(rungs):
                if m.yb is None or m.ya is None or m.ya - m.yb < p.min_spread - 1e-9:
                    continue
                if not (m.new or (m.vol or 0.0) < p.max_vol):
                    continue
                got = self.fair_for(rungs, i)
                if got is not None:
                    cands.append((-(m.ya - m.yb), m.id, m, got))
        mem["mid"] = cur
        cands.sort(key=lambda c: (c[0], c[1]))
        orders = {}

        def ok_px(px):
            return p.px_lo - 1e-9 <= px <= 1.0 - p.px_lo + 1e-9

        for _, _, m, (fair, lo, hi) in cands[: p.max_rungs]:
            subj = ctx.subject(m)
            if subj in sore or spent.get(subj, 0.0) > p.ladder_usd:
                continue
            ctx.watch(m.id)
            tick = m.tick or 0.01
            net = ctx.pos(m.token("Y")) - ctx.pos(m.token("N"))
            yes_bid = math.floor(min(m.yb + tick, fair - p.edge) / tick + 1e-9) * tick
            no_bid = math.floor(min(m.nb + tick, (1.0 - fair) - p.edge) / tick + 1e-9) * tick if m.nb is not None else 0.0
            if net < p.net_cap and ok_px(yes_bid) and m.yb - 1e-9 <= yes_bid < m.ya - 1e-9 and lo - 1e-9 <= yes_bid <= hi + 1e-9 \
                    and fair - yes_bid - ctx.fee(m.id, yes_bid, p.qty, True) / p.qty >= p.edge - 1e-9:
                orders[(m.token("Y"), round(yes_bid, 4))] = (m, fair)
            ya_implied = 1.0 - no_bid
            if -net < p.net_cap and m.nb is not None and ok_px(no_bid) and m.nb - 1e-9 <= no_bid < m.na - 1e-9 \
                    and lo - 1e-9 <= ya_implied <= hi + 1e-9 \
                    and (1.0 - fair) - no_bid - ctx.fee(m.id, no_bid, p.qty, True) / p.qty >= p.edge - 1e-9:
                orders[(m.token("N"), round(no_bid, 4))] = (m, fair)
        kept = set()
        for o in ctx.resting:
            k = (o.inst, round(o.limit, 4))
            if o.side == "buy" and k in orders and k not in kept:
                kept.add(k)
            else:
                ctx.cancel(o.id)
        for (tok, px), (m, fair) in sorted(orders.items()):
            if (tok, px) not in kept and px > 0:
                ctx.buy(tok, p.qty, round(fair, 4), limit=px, post_only=True, ttl=p.ttl, tag="new rung quote")
    # EVOLVE-BLOCK-END
