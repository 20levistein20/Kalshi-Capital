"""P5 Macro: post-only quotes on thin rungs of macro ladders, inside the band their liquid siblings set
(idea NEWLIST-001, sibling-implied fair on ladders; quote band from SPORTS-003).

A macro ladder (Fed upper bound, monthly AAA gas level / high / low, CPI) is one number: P(X > K) must
fall as K rises. Liquid rungs trade at 1-2c; rungs added later or far from the action are quoted by
fixed-width liquidity providers 3-10c wide, and takers who want that exact number pay the width. For a
thin rung whose two direct neighbours are tight we take the fair by interpolating them in probit
space (exact for a normal number), stand aside unless it lies inside the rung's own quotes, and take the
no-arbitrage band from every sibling: its YES must lie between the best bid of any stricter rung and
the best ask of any looser rung. We rest a bid at fair - 1.5c and an ask at fair + 1.5c, only where
each improves the rung's own quote and stays inside the band; held inventory is offered back with
post-only sells rather than new buys. A rung whose quote has filled is re-planned on the next tick
(re-quoted, and its inventory offered back at fair +/- 1.5c even where that does not improve the rung).
Resting buys count toward the per-market and per-subject caps.

Quotes are cancelled when the sibling-implied fair moves 2c, after any print that trades through our
level (the rung is then left for an hour), and 6 hours before close. Tails (fair below 10c or above
90c) are left to the tail sellers. Only ladders closing within 14 days are quoted; any residual
inventory is held to settlement.
"""
import math

from engine.sdk import Strategy, norm_cdf, norm_ppf

DOWN = ("greater", "greater_or_equal")
UP = ("less", "less_or_equal")


class LadderBandMaker(Strategy):
    NAME = "Macro ladder band maker"
    POD = "P5"
    CADENCE = "fast"
    THESIS = ("NEWLIST-001 on P5 ladders. Thin rungs of the Fed, monthly AAA gas and CPI ladders are quoted "
              "wide by fixed-width liquidity providers while their siblings trade at 1-2c; takers who want "
              "that exact strike pay the width. We quote post-only at the sibling-interpolated fair +/- 1.5c, "
              "inside the rung's spread and inside the no-arbitrage band of its siblings, so the other side is "
              "the strike-specific taker. Wrong if, after 60 fills, the markout to settlement (settlement value "
              "minus fill price, signed by side) averages below +1c per contract, or quotes inside the band fill "
              "fewer than 20 times in 30 days.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXFED", "KXAAAGASM", "KXAAAGASMAXM", "KXAAAGASMINM", "KXCPI"],
        "max_days": 14,
        "stop_h": 6,
        "anchor_spread": 0.02,     # a rung this tight is a sibling anchor
        "thin_spread": 0.03,       # a rung at least this wide is quoted
        "edge": 0.015,
        "min_edge": 0.01,          # net of the maker fee, against fair
        "min_fair": 0.10,
        "max_fair": 0.90,
        "qty": 25,
        "mkt_frac": 0.004,
        "subj_frac": 0.012,
        "anchor_move": 0.02,
        "cool_s": 3600,
        "max_quotes": 10,
        "ttl": 4,
    }

    def on_tick(self, ctx):
        mem = ctx.memory
        quotes = mem.setdefault("q", {})
        cool = mem.setdefault("cool", {})
        for k in sorted(cool):
            if cool[k] <= ctx.now:
                del cool[k]
        series = set(self.p.series)
        events = {}
        for m in sorted(ctx.markets, key=lambda x: x.id):
            if m.series in series and m.close is not None and self.threshold(m) is not None:
                events.setdefault(m.event, []).append(m)
        plans = {}
        for ev in sorted(events):
            for mid, plan in self.plan_event(ctx, events[ev]).items():
                plans[mid] = plan
        orders = {}
        for o in ctx.resting:
            orders.setdefault(o.inst[:-2], []).append(o)
        # pull quotes that are stale, swept, filled, or no longer planned
        for mid in sorted(set(quotes) | set(orders)):
            q, plan = quotes.get(mid), plans.get(mid)
            swept = q is not None and self.swept(ctx, mid, q)
            if swept:
                cool[mid] = ctx.now + self.p.cool_s
            moved = q is not None and plan is not None and abs(plan[0] - q["f"]) >= self.p.anchor_move
            mine = orders.get(mid, [])
            # a quote whose orders have all filled (or lapsed) must be re-planned, else the rung goes dark
            expiring = (q is not None and not mine) or any((o.exp or 0) - ctx.tick <= 1 for o in mine)
            # inventory that is not on offer: re-plan so the unwind sell is actually posted
            unoffered = plan is not None and any(
                px is not None and ctx.pos(mid + ":" + sd) >= 1 and not any(o.side == "sell" and o.inst == mid + ":" + sd for o in mine)
                for sd, px in (("Y", plan[4]), ("N", plan[3])))
            if plan is None or swept or moved or expiring or unoffered or mid in cool:
                ctx.cancel_all(mid)
                quotes.pop(mid, None)
                orders.pop(mid, None)
        eq = max(0.0, ctx.equity or 0.0)
        cap_m = min(ctx.limits.market_loss or 0.0, self.p.mkt_frac * eq)
        cap_s = min(ctx.limits.subject_loss or 0.0, self.p.subj_frac * eq)
        spent_m, spent_s = {}, {}
        for tok, pos in ctx.positions.items():
            spent_m[tok[:-2]] = spent_m.get(tok[:-2], 0.0) + pos.q * pos.avg
            spent_s[pos.subj] = spent_s.get(pos.subj, 0.0) + pos.q * pos.avg
        for o in ctx.resting:
            if o.side == "buy":
                spent_m[o.inst[:-2]] = spent_m.get(o.inst[:-2], 0.0) + o.qty * o.limit
                spent_s[o.subj] = spent_s.get(o.subj, 0.0) + o.qty * o.limit
        n, watch = 0, []
        for mid in sorted(plans):
            if n >= self.p.max_quotes or mid in cool:
                continue
            if mid in quotes:
                watch.append(mid)
                continue
            fair, bid, ask, ubid, uask = plans[mid]
            m = ctx.get(mid)
            subj = ctx.subject(m)
            yq, nq = ctx.pos(m.token("Y")), ctx.pos(m.token("N"))
            placed = False
            # unwind first: held inventory is always offered back at fair +/- edge (post-only, inside the
            # spread when possible), whether or not the entry quote on that side would improve the rung
            if nq >= 1 and ubid is not None:
                ctx.sell(m.token("N"), nq, limit=round(1.0 - ubid, 2), post_only=True, ttl=self.p.ttl, tag="band unwind")
                placed = True
            if yq >= 1 and uask is not None:
                ctx.sell(m.token("Y"), yq, limit=uask, post_only=True, ttl=self.p.ttl, tag="band unwind")
                placed = True
            if bid is not None and nq < 1:
                if not ctx.limits.blocked:
                    qty = int(min(self.p.qty, (cap_m - spent_m.get(mid, 0.0)) / bid, (cap_s - spent_s.get(subj, 0.0)) / bid))
                    if qty >= 1:
                        ctx.buy(m.token("Y"), qty, fair, limit=bid, post_only=True, ttl=self.p.ttl, tag="band bid")
                        spent_m[mid] = spent_m.get(mid, 0.0) + qty * bid
                        spent_s[subj] = spent_s.get(subj, 0.0) + qty * bid
                        placed = True
            if ask is not None and yq < 1:
                no_px = round(1.0 - ask, 2)
                if not ctx.limits.blocked:
                    qty = int(min(self.p.qty, (cap_m - spent_m.get(mid, 0.0)) / no_px, (cap_s - spent_s.get(subj, 0.0)) / no_px))
                    if qty >= 1:
                        ctx.buy(m.token("N"), qty, fair, limit=no_px, post_only=True, ttl=self.p.ttl, tag="band ask")
                        spent_m[mid] = spent_m.get(mid, 0.0) + qty * no_px
                        spent_s[subj] = spent_s.get(subj, 0.0) + qty * no_px
                        placed = True
            if placed:
                quotes[mid] = {"f": round(fair, 4), "b": bid if bid is not None else (ubid if nq >= 1 else None),
                               "a": ask if ask is not None else (uask if yq >= 1 else None)}
                watch.append(mid)
                n += 1
        if watch:
            ctx.watch(*watch[:20])

    # ------------------------------------------------------------------ ladder arithmetic
    def threshold(self, m):
        s = m.strike or {}
        if s.get("type") in DOWN:
            return s.get("floor")
        if s.get("type") in UP:
            return s.get("cap")
        return None

    def plan_event(self, ctx, ms):
        """{market id: (fair, bid, ask, unwind bid, unwind ask)} for the thin rungs of one ladder. bid/ask are
        entry quotes (None unless they improve the rung inside the band); the unwind prices (fair -/+ edge,
        never crossing the book) are used only to offer back inventory already held."""
        kinds = {(m.strike or {}).get("type") in DOWN for m in ms}
        if len(kinds) != 1 or len(ms) < 3:
            return {}
        down = kinds.pop()
        close = min(m.close for m in ms)
        left = close - ctx.now
        if left < self.p.stop_h * 3600 or left > self.p.max_days * 86400:
            return {}
        lad = sorted(ms, key=lambda x: self.threshold(x))
        anchors = {m.id: min(0.99, max(0.01, 0.5 * (m.yb + m.ya))) for m in lad
                   if m.yb is not None and m.ya is not None and m.ya - m.yb <= self.p.anchor_spread}
        out = {}
        for i, m in enumerate(lad):
            yb, ya = m.yb or 0.0, m.ya or 1.0
            if ya - yb < self.p.thin_spread:
                continue
            if i == 0 or i == len(lad) - 1 or lad[i - 1].id not in anchors or lad[i + 1].id not in anchors:
                continue                   # only a rung whose two direct neighbours are both tight
            k, k0, k1 = self.threshold(m), self.threshold(lad[i - 1]), self.threshold(lad[i + 1])
            if not k0 < k < k1:
                continue
            z0, z1 = norm_ppf(anchors[lad[i - 1].id]), norm_ppf(anchors[lad[i + 1].id])
            fair = norm_cdf(z0 + (z1 - z0) * (k - k0) / (k1 - k0))     # interpolate in probit space
            if not (self.p.min_fair <= fair <= self.p.max_fair) or not (yb < fair < ya):
                continue                   # the rung's own quotes disagree with its siblings: stand aside
            # stricter rungs (smaller YES) bound us from below, looser rungs from above
            stricter = lad[i + 1:] if down else lad[:i]
            looser = lad[:i] if down else lad[i + 1:]
            lo = max([x.yb for x in stricter if x.yb is not None] or [0.01])
            hi = min([x.ya for x in looser if x.ya is not None] or [0.99])
            if not (lo <= fair <= hi):
                continue
            bid = min(math.floor((fair - self.p.edge) * 100 + 1e-9) / 100.0, round(ya - 0.01, 2))
            if not (bid > yb + 1e-9 and bid >= lo and bid >= 0.02
                    and fair - ctx.cost_per(m.id, bid, maker=True) >= self.p.min_edge):
                bid = None
            ask = max(math.ceil((fair + self.p.edge) * 100 - 1e-9) / 100.0, round(yb + 0.01, 2))
            if not (ask < ya - 1e-9 and ask <= hi and ask <= 0.98
                    and (1.0 - fair) - ctx.cost_per(m.id, round(1.0 - ask, 2), maker=True) >= self.p.min_edge):
                ask = None
            ubid = math.floor((fair - self.p.edge) * 100 + 1e-9) / 100.0
            ubid = ubid if (0.01 <= ubid < ya - 1e-9) else None
            uask = math.ceil((fair + self.p.edge) * 100 - 1e-9) / 100.0
            uask = uask if (yb + 1e-9 < uask <= 0.99) else None
            out[m.id] = (fair, bid, ask, ubid, uask)
        return out

    def swept(self, ctx, mid, q):
        for pr in ctx.trades(mid):
            yp = pr.get("yp")
            if yp is None:
                continue
            if q.get("a") is not None and pr.get("side") == "yes" and yp > q["a"] + 1e-9:
                return True
            if q.get("b") is not None and pr.get("side") == "no" and yp < q["b"] - 1e-9:
                return True
        return False
    # EVOLVE-BLOCK-END
