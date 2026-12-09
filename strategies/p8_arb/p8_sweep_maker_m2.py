"""P8 Structural arb: the maker side of the monotone-ladder identity (Research Bazaar STRUCTARB-002).
Replaces p8_settle_lag, whose triggers could not fire on what the engine shows (committee: DO NOT SEAT).

Inside one event and one subject (one number), the YES sets Kalshi publishes as strike_type/floor/cap
are intervals of one real line. If A's YES set lies inside B's (A stricter), P(A) <= P(B), and
YES B + NO A pays at least $1 in every outcome. p8_ladder_order takes such a violation as a taker, but
only if it is still displayed at the next scan; the violation is made by a taker who sweeps one strike
through its neighbour's standing quote, and is usually gone within seconds. This bot is resting
liquidity at the identity's boundary instead:
  * a post-only bid on YES B at most 1 - ask(NO A) - fees - min_net, or on NO A at most
    1 - ask(YES B) - fees - min_net (maker fee and the hedge's taker fee priced in at the real size).
    Normally that price sits behind B's (or A's) own bid, so it fills only when a seller sweeps through
    it - exactly the violation. When the books are already inverted it improves the bid by one tick.
  * the tick after a fill it buys the other leg as a taker at no more than the break-even price, which
    locks the set; until then the filled leg is held, bought below the identity's bound, and no new
    quote is posted on it. Unchanged quotes are kept (queue priority).
Scope: numeric ladders without an underlying (crypto and index ladders are P3's book) and no sports
lines (in-play flow; both teams' spread strikes share one game subject). Exact strike ends, never
tickers or titles. Fair on every leg is its identity-consistent P(YES): the looser leg is worth at
least the stricter leg's mid, the stricter at most the looser's.
"""
import math

from engine.sdk import Strategy

INF = float("inf")


def yes_set(m):
    s = m.get("strike") or {}
    t, lo, hi = s.get("type"), s.get("floor"), s.get("cap")
    if t in ("greater", "greater_or_equal") and lo is not None:
        return (float(lo), t == "greater_or_equal", INF, False)
    if t in ("less", "less_or_equal") and hi is not None:
        return (-INF, False, float(hi), t == "less_or_equal")
    if t == "between" and lo is not None and hi is not None and lo <= hi:
        return (float(lo), True, float(hi), True)
    return None


def within(a, b):
    """Every x in a is in b, and the sets differ."""
    lo_ok = a[0] > b[0] or (a[0] == b[0] and (b[1] or not a[1]))
    hi_ok = a[2] < b[2] or (a[2] == b[2] and (b[3] or not a[3]))
    return lo_ok and hi_ok and a != b


def clip(x):
    return min(0.99, max(0.01, x))


class MonotoneSweepMaker(Strategy):
    NAME = "Monotone sweep maker"
    POD = "P8"
    CADENCE = "fast"
    THESIS = ("STRUCTARB-002, maker side. Strikes of one ladder are separate books, so a taker who sweeps one strike "
              "can trade it through a neighbour's standing quote (stricter bid above looser price); the taker bot "
              "rarely sees it because the cross is gone within seconds. We rest post-only bids at the identity's "
              "boundary, priced so that a fill plus the neighbour leg taken next tick pays at least $1 net of both "
              "fees. The other side is the sweeping taker. Wrong if after 30 days fewer than 5 sets were filled, or "
              "fewer than 70% of filled contracts were hedged within two ticks, or after 20 completed sets realised "
              "net per set is below +0.5c, or any completed set settles below its locked payout (hard stop).")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "max_days": 14, "min_hours": 2,
        "min_net": 0.01, "min_px": 0.03, "max_px": 0.97,
        "quote_qty": 20, "take_frac": 0.5, "risk_frac": 0.3,
        "max_quotes": 12, "per_event": 2, "max_legs": 40, "ttl": 4,
        "skip_prefixes": ["KXRT"],
    }

    def on_tick(self, ctx):
        p = self.p
        hmap = ctx.memory.setdefault("map", {})        # maker token -> [hedge token, close]
        busy = self.hedge(ctx, hmap)
        want = {} if ctx.limits.blocked else self.plan(ctx, hmap, busy)
        kept = set()
        for o in ctx.resting:
            k = (o.inst, round(float(o.limit), 4))
            if o.side == "buy" and k in want and k not in kept and float(o.qty) <= want[k][0]:
                kept.add(k)
            else:
                ctx.cancel(o.id)
        for k in sorted(want):
            q, fair, hedge, close = want[k]
            hmap[k[0]] = [hedge, close]
            if k not in kept:
                ctx.buy(k[0], q, fair=fair, limit=k[1], post_only=True, ttl=p.ttl, tag="sweep bid")
        live = {k[0] for k in want}
        for tok in sorted(hmap):
            if tok not in live and tok not in busy and ctx.pos(tok) <= 0 and ctx.pos(hmap[tok][0]) <= 0:
                del hmap[tok]

    def hedge(self, ctx, hmap):
        """Complete filled sets: buy the other leg at no more than break-even. Returns tokens in use."""
        busy = set()
        for tok in sorted(hmap):
            htok, close = hmap[tok]
            qm, qh = ctx.pos(tok), ctx.pos(htok)
            if qm <= 0 and qh <= 0:
                continue
            busy |= {tok, htok}
            dq = math.floor(qm - qh + 1e-9)
            m, h = ctx.get(tok), ctx.get(htok)
            if dq < 1 or m is None or h is None or ctx.limits.blocked:
                continue
            ps = ctx.positions.get(tok)
            avg = float(ps.avg or 0.0) + float(ps.fee or 0.0) / max(qm, 1.0)
            t = h.tick or 0.01
            hx = math.floor((1.0 - avg) / t + 1e-9) * t
            while hx > 0.0 and hx + ctx.fee(htok, hx, dq) / dq > 1.0 - avg + 1e-9:
                hx = round(hx - t, 4)
            if hx < t:
                continue
            fair = self.leg_fair(m, h, tok, htok)
            ctx.buy(htok, dq, fair=fair, limit=round(hx, 4), tag="sweep hedge")
            ctx.log(f"hedge {htok[2:40]} x{dq} <= {hx:.2f}")
        return busy

    @staticmethod
    def leg_fair(m, h, tok, htok):
        """P(YES) of the hedge market: looser leg >= stricter leg's mid, stricter leg <= looser leg's mid."""
        mm = m.mid if m.mid is not None else 0.5
        mh = h.mid if h.mid is not None else 0.5
        return round(clip(max(mh, mm) if htok.endswith(":Y") else min(mh, mm)), 4)

    def plan(self, ctx, hmap, busy):
        """{(maker token, price): (qty, fair, hedge token, close)} - the boundary bid for each maker token."""
        p = self.p
        ladders = {}
        for m in ctx.markets:
            end = m.exp or m.close
            if m.status not in (None, "active") or m.und or end is None or m.close is None:
                continue
            tk = m.id.split(":", 1)[-1]                    # ids are "K:<ticker>"; m1 tested the raw id, so it skipped nothing
            if any(tk.startswith(x) or (m.series or "").startswith(x) for x in p.skip_prefixes):
                continue                                   # KXRT: two settlement groups in one event (Dec 21 vs release)
            if end - ctx.now > p.max_days * 86400.0 or m.close - ctx.now < p.min_hours * 3600.0:
                continue
            subj = ctx.subject(m)
            iv = yes_set(m)
            if iv is None or subj.startswith("G:") or (m.cat == "sports" and subj.startswith("E:")):
                continue                                   # a sports event with no game code (UTRGVTXST, 100TFAL) falls
                                                           # back to E:<event>: both teams' lines, never one number line
            ladders.setdefault((m.event or m.id, subj), []).append((m, iv))
        cands = []
        for key in sorted(ladders):
            legs = sorted(ladders[key], key=lambda r: r[0].id)[: p.max_legs]
            for a, ia in legs:
                for b, ib in legs:
                    if a.id != b.id and within(ia, ib):
                        cands += self.boundary(ctx, a, b)
        cands.sort(key=lambda c: (c[6], c[0], c[1]))      # nearest the touch first: the likeliest to measure
        lim = ctx.limits
        cap_m = p.risk_frac * float(lim.market_loss or 0.0)
        cap_s = p.risk_frac * float(lim.subject_loss or 0.0)
        subj_used = {}
        for tok, ps in ctx.positions.items():
            subj_used[ps.subj] = subj_used.get(ps.subj, 0.0) + float(ps.q or 0.0) * float(ps.avg or 0.0)
        want, makers, hedges, per_ev = {}, set(), set(), {}
        for tok, px, sz, fair, htok, m, _dist in cands:
            if len(want) >= p.max_quotes:
                break
            if tok in makers or tok in hedges or htok in makers or tok in busy or htok in busy:
                continue
            if per_ev.get(m.event, 0) >= p.per_event:
                continue
            if ctx.pos(tok) > 0 or ctx.pos(tok[:-1] + ("N" if tok.endswith("Y") else "Y")) > 0:
                continue
            subj = ctx.subject(m)
            q = int(min(p.quote_qty, math.floor(p.take_frac * sz), math.floor(cap_m / px),
                        math.floor(max(0.0, cap_s - subj_used.get(subj, 0.0)) / px)))
            if q < 1:
                continue
            want[(tok, px)] = (q, fair, htok, m.close)
            per_ev[m.event] = per_ev.get(m.event, 0) + 1
            makers.add(tok)
            hedges.add(htok)
            subj_used[subj] = subj_used.get(subj, 0.0) + q * px
        return want

    def boundary(self, ctx, a, b):
        """A stricter than B. The two boundary bids: YES B (hedge NO A) and NO A (hedge YES B)."""
        p = self.p
        out = []
        fa, fb = a.mid, b.mid
        if fa is None or fb is None:
            return out
        for mk, side, hg, hside, hpx, hsz, fair in (
                (b, "Y", a, "N", a.na, a.nas, clip(max(fa, fb))),
                (a, "N", b, "Y", b.ya, b.yas, clip(min(fa, fb)))):
            bid, ask, t = mk.bid(side), mk.ask(side), mk.tick or 0.01
            if hpx is None or not hsz or ask is None or not (p.min_px <= hpx <= p.max_px):
                continue
            qq = max(1, int(p.quote_qty))
            room = 1.0 - hpx - ctx.fee(hg.id, hpx, qq) / qq - p.min_net
            px = math.floor(room / t + 1e-9) * t
            while px >= p.min_px and px + ctx.fee(mk.id, px, qq, maker=True) / qq > room + 1e-9:
                px -= t
            if bid is not None:
                px = min(px, bid + t)                     # inverted books: improve by one tick, no more
            px = round(min(px, ask - t), 4)
            if not (p.min_px <= px <= p.max_px):
                continue
            dist = round(bid - px, 4) if bid is not None else 1.0
            out.append((mk.token(side), px, hsz, round(fair, 4), hg.token(hside), mk, dist))
        return out
    # EVOLVE-BLOCK-END
