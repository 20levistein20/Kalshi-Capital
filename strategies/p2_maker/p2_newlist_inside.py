"""P2 Maker / NEWLIST-001: quote inside the liquidity provider's fixed-width band on newly listed strikes,
at the fair the traded siblings imply, plus a taker check of the monotone identity at listing.

Idea: research/ideas/NEWLIST-001.md. When Kalshi lists an event or adds a strike, the first quotes usually come
from a programme liquidity provider paid for uptime, not for sharp prices: every strike quoted at the same
width and size. Its siblings that already trade narrow the fair down. Scope: markets listed in the last 24h
(m.new) or strikes with no volume in an event whose other strikes trade.

Fair (never a model of the outcome):
  * monotone ladders (strike type greater / less, read from m.strike): linear interpolation in the strike
    between the nearest traded siblings on each side; never extrapolated, never across a 20c+ cliff;
  * mutually exclusive events (m.mx): 1 minus the other legs' mids, capped inside the band;
  * otherwise no quote.
Maker leg: post-only bid/ask 1c+ inside the provider's spread, at least `edge` from the fair net of the maker
fee, on series that charge no maker fee. Taker leg: on a monotone ladder, if a new strike and its neighbour
violate P(above k1) >= P(above k2) by more than both taker fees plus a margin, buy the cheap YES and the cheap
NO together (payout >= 1 in every state; the risk gate sees the pair as one hedged subject).
Guards: pause a market for 30 min when its sibling-implied fair jumps 5c+ in one tick (news in a new market);
1c fade on the swept side; hold to settlement only when the market resolves within 14 days.
"""
import bisect
import math

from engine.sdk import Strategy, worst_loss


def two_sided(m):
    return m.yb is not None and m.ya is not None and m.ya > m.yb


def strike_x(m):
    """(direction, x): +1 for 'above x' ladders (P falls as x rises), -1 for 'below x' ladders."""
    s = m.strike or {}
    t = s.get("type")
    if t in ("greater", "greater_or_equal") and s.get("floor") is not None:
        return 1, float(s["floor"])
    if t in ("less", "less_or_equal") and s.get("cap") is not None:
        return -1, float(s["cap"])
    return None


class NewListingInsideQuoter(Strategy):
    NAME = "New-listing inside quoter"
    POD = "P2"
    CADENCE = "fast"
    THESIS = ("A programme liquidity provider paid for uptime quotes every new strike at one fixed width and size; "
              "takers arriving in a new market pay its full half-spread. We post 1c+ inside it at the fair the "
              "traded siblings imply (ladder interpolation or mutually exclusive remainder), and take monotone "
              "violations at listing net of fees. Wrong if, after 60 maker fills or 30 days, the mean markout "
              "(mid 24h after fill, or settlement if sooner) is below +1c per contract net of fees, or fewer than "
              "20 maker fills arrive in 30 days.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "min_spread": 0.04,
        "anchor_spread": 0.06,
        "edge": 0.015,
        "min_net": 0.01,
        "max_cliff": 0.20,
        "jump": 0.05,
        "pause_ticks": 15,
        "fade": 0.01,
        "fade_ticks": 5,
        "size": 50,
        "max_quotes": 8,
        "max_days": 14,
        "arb_margin": 0.01,
        "arb_max": 40,
        "subj_frac": 0.015,
        "mkt_frac": 0.005,
        "ttl": 20,
    }

    def ladder(self, sibs):
        """Per event, once: {direction: (xs, markets)} for every strike and for the traded anchors only."""
        p = self.p
        full, anch = {}, {}
        for s in sibs:
            sx = strike_x(s)
            if sx is None or not two_sided(s):
                continue
            full.setdefault(sx[0], []).append((sx[1], s.id, s))
            if (s.vol or 0) > 0 and s.ya - s.yb <= p.anchor_spread + 1e-9:
                anch.setdefault(sx[0], []).append((sx[1], s.id, s))
        out = {}
        for d in set(full) | set(anch):
            a, b = sorted(full.get(d, [])), sorted(anch.get(d, []))
            out[d] = ([x[0] for x in a], [x[2] for x in a], [x[0] for x in b], [x[2] for x in b])
        return out

    def fair_of(self, m, sibs, lad, mx_sum):
        if m.mx:
            if mx_sum is None:
                return None
            f = 1.0 - (mx_sum - (m.yb + m.ya) / 2.0)
            return min(max(f, m.yb), m.ya)
        me = strike_x(m)
        if me is None or me[0] not in lad:
            return None
        xs, ms = lad[me[0]][2], lad[me[0]][3]
        i = bisect.bisect_left(xs, me[1])
        j = bisect.bisect_right(xs, me[1])
        if i == 0 or j >= len(xs):
            return None                         # never extrapolate past the traded strikes
        lo, hi = ms[i - 1], ms[j]
        mlo, mhi = (lo.yb + lo.ya) / 2.0, (hi.yb + hi.ya) / 2.0
        if abs(mlo - mhi) > self.p.max_cliff:
            return None
        return mlo + (mhi - mlo) * (me[1] - xs[i - 1]) / (xs[j] - xs[i - 1])

    def arb(self, ctx, m, lad, orders):
        """Monotone violation between a new strike and its nearest neighbour: take both cheap legs."""
        me = strike_x(m)
        if me is None or me[0] not in lad or not two_sided(m):
            return
        xs, ms = lad[me[0]][0], lad[me[0]][1]
        i = bisect.bisect_left(xs, me[1])
        near = [k for k in (i - 1, i, i + 1) if 0 <= k < len(xs) and ms[k].id != m.id]
        if not near:
            return
        k = min(near, key=lambda n: (abs(xs[n] - me[1]), ms[n].id))
        other = ms[k]
        # the market that must be worth MORE (lower 'above' strike / higher 'below' strike)
        rich, cheap = (m, other) if (xs[k] - me[1]) * me[0] > 0 else (other, m)
        ya, nb_px = rich.ya, round(1.0 - cheap.yb, 4)
        q = int(min(self.p.arb_max, 0.5 * (rich.yas or 0.0), 0.5 * (cheap.ybs or 0.0)))
        if q < 1:
            return
        cost = ya + nb_px + (ctx.fee(rich.id, ya, q) + ctx.fee(cheap.id, nb_px, q)) / q
        if 1.0 - cost < self.p.arb_margin:
            return
        f = 0.5 * (ya + cheap.yb)              # the monotone-consistent level between the two books
        orders.append(("take", rich.token("Y"), ya, q, f))
        orders.append(("take", cheap.token("N"), nb_px, q, f))

    def on_tick(self, ctx):
        p, tick, now = self.p, ctx.tick, ctx.now
        mem = ctx.memory
        pause = {k: v for k, v in (mem.get("pause") or {}).items() if v > tick}
        fade = {k: v for k, v in (mem.get("fade") or {}).items() if v > tick}
        lastf = mem.get("lastf") or {}
        shown = mem.get("shown") or {}
        for mid in sorted(shown):
            b, a = shown[mid]
            for pr in ctx.trades(mid):
                if pr.get("side") == "no" and b is not None and pr["yp"] <= b + 1e-9:
                    fade[mid + "|b"] = tick + p.fade_ticks
                elif pr.get("side") == "yes" and a is not None and pr["yp"] >= a - 1e-9:
                    fade[mid + "|a"] = tick + p.fade_ticks

        events = {}
        for m in ctx.markets:
            if m.event:
                events.setdefault(m.event, []).append(m)
        cands, orders, fair_now = [], [], {}
        for ev in sorted(events):
            sibs = sorted(events[ev], key=lambda x: x.id)
            if len(sibs) < 2 or not any((s.vol or 0) > 0 for s in sibs):
                continue
            targets = [m for m in sibs if (m.new or (m.vol or 0) <= 0) and two_sided(m)]
            if not targets:
                continue
            lad = self.ladder(sibs)
            mx_sum = sum((s.yb + s.ya) / 2.0 for s in sibs) if all(two_sided(s) for s in sibs) else None
            for m in targets:
                end = m.exp or m.close
                if end is None or end - now > p.max_days * 86400.0:
                    continue
                if m.new and not m.mx:
                    self.arb(ctx, m, lad, orders)
                if (m.fee or [0, 0, 0])[2] or m.ya - m.yb < p.min_spread - 1e-9:
                    continue
                f = self.fair_of(m, sibs, lad, mx_sum)
                if f is None:
                    continue
                fair_now[m.id] = round(f, 4)
                if m.id in lastf and abs(f - lastf[m.id]) >= p.jump:
                    pause[m.id] = tick + p.pause_ticks
                if m.id not in pause:
                    cands.append((-(m.ya - m.yb), m.id, m, f))
        cands.sort(key=lambda c: (c[0], c[1]))

        shown_now, legs_by = {}, {}
        for _, _, m, f in cands[: p.max_quotes]:
            tk = m.tick or 0.01
            bid = math.floor((f - p.edge - (p.fade if (m.id + "|b") in fade else 0.0)) / tk + 1e-9) * tk
            ask = math.ceil((f + p.edge + (p.fade if (m.id + "|a") in fade else 0.0)) / tk - 1e-9) * tk
            bid = round(min(bid, m.ya - tk), 4) if bid >= m.yb + tk - 1e-9 else None
            ask = round(max(ask, m.yb + tk), 4) if ask <= m.ya - tk + 1e-9 else None
            subj = ctx.subject(m)
            legs = legs_by.setdefault(subj, [(z.mm, t[-1], z.q, z.q * z.avg + (z.fee or 0.0))
                                             for t, z in sorted(ctx.positions.items()) if z.subj == subj])
            for px, tok, held_tok, fs in ((bid, m.token("Y"), m.token("N"), f), (ask, m.token("N"), m.token("Y"), 1.0 - f)):
                if px is None:
                    continue
                held = ctx.pos(held_tok)
                if held >= 1:
                    orders.append(("sell", held_tok, round(1.0 - px if held_tok.endswith(":N") else px, 4), int(min(held, p.size)), f))
                    continue
                bp = round(px if tok.endswith(":Y") else 1.0 - px, 4)
                cost = ctx.cost_per(m.id, bp, maker=True)
                if fs - cost < p.min_net:
                    continue
                cap_s = min(p.subj_frac * ctx.equity, 1e9 if ctx.limits.subject_loss is None else ctx.limits.subject_loss)
                cap_m = min(p.mkt_frac * ctx.equity, 1e9 if ctx.limits.market_loss is None else ctx.limits.market_loss)
                q = int(min(p.size, (cap_s - worst_loss(legs)) / cost,
                            (cap_m - worst_loss([l for l in legs if l[0]["id"] == m.id])) / cost))
                if q >= 1:
                    legs.append(({"id": m.id, "event": m.event, "mx": m.mx, "strike": m.strike}, tok[-1], q, q * cost))
                    orders.append(("buy", tok, bp, q, f))
            shown_now[m.id] = [bid, ask]

        rest = {(o[0], o[1]): o for o in orders if o[0] != "take"}
        for r in ctx.resting:
            o = rest.get((r.side, r.inst))
            if o is not None and abs(r.limit - o[2]) < 1e-9 and r.qty <= o[3]:
                rest.pop((r.side, r.inst))
            else:
                ctx.cancel(r.id)
        for o in orders:
            if o[0] == "take" and ctx.pos(o[1]) < 1:
                ctx.buy(o[1], o[3], o[4], limit=o[2], tag="newlist-arb")
        for k in sorted(rest):
            side, tok, px, q, f = rest[k]
            if side == "buy":
                ctx.buy(tok, q, f, limit=px, post_only=True, ttl=p.ttl, tag="newlist-mm")
            else:
                ctx.sell(tok, q, limit=px, post_only=True, ttl=p.ttl, tag="newlist-inv", fair=f)
        ctx.watch(*sorted(shown_now))
        mem.update(pause=pause, fade=fade, lastf=fair_now, shown=shown_now)
        if shown_now or any(o[0] == "take" for o in orders):
            ctx.log(f"{len(shown_now)} new strikes quoted, {sum(1 for o in orders if o[0] == 'take') // 2} arbs")
    # EVOLVE-BLOCK-END
