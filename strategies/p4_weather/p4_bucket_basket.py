"""P4 Weather - STRUCTARB-001 scoped to KXHIGH city-day ladders: fee-exact bucket-sum baskets.

A KXHIGH event is mutually exclusive (MECNET, mx=1): at most one bucket settles YES. Two identities:
* NO-basket: NO on any subset S pays at least |S| - 1. If sum(YES bid_i) - 1 > sum(taker fee_i) over
  S, buying NO at each NO ask (= 1 - YES bid) locks a profit whatever the temperature.
* YES-basket: YES on every bucket pays exactly 1, but only if the ladder is exhaustive. We check that
  from the strike fields themselves (two open tails, brackets contiguous in whole degrees), never
  from titles: if 1 - sum(YES ask_i) > sum(fee_i) the basket locks a profit.
Violations appear when one bucket reprices (forecast update, a sweep) before its siblings are
requoted; the other side is the taker who hit one leg and the quoter who left the siblings stale.

Execution: taker, one quantity for every leg, sized to at most half the displayed size of the
thinnest leg (the paper broker fills 50% of each level), to the bot's per-market and per-subject loss
budgets for the FIRST legs (the gate checks legs one by one), and to free cash. Fees are computed
exactly for that quantity (cent ceilings) before deciding. Hold to settlement (<= 2 days). No
forecast is used: this bot is uncorrelated with the pod's weather views. It starts as measurement and
does not force trades: legs priced under 2c are never used.
"""
import math

from engine.sdk import Strategy, worst_loss


def whole(m):
    s = m.strike or {}
    k, f, c = s.get("type"), s.get("floor"), s.get("cap")
    try:
        if k == "between":
            return math.ceil(f - 1e-6), math.floor(c + 1e-6)
        if k == "greater":
            return math.floor(f + 1e-6) + 1, None
        if k == "greater_or_equal":
            return math.ceil(f - 1e-6), None
        if k == "less":
            return None, math.ceil(c - 1e-6) - 1
        if k == "less_or_equal":
            return None, math.floor(c + 1e-6)
    except TypeError:
        return None
    return None


def exhaustive(ms):
    """True only if the strikes tile the whole real line in whole degrees: one open low tail,
    contiguous brackets, one open high tail."""
    rs = [whole(m) for m in ms]
    if any(r is None for r in rs) or len(rs) < 2:
        return False
    lows = [r for r in rs if r[0] is None]
    highs = [r for r in rs if r[1] is None]
    mids = sorted(r for r in rs if r[0] is not None and r[1] is not None)
    if len(lows) != 1 or len(highs) != 1:
        return False
    chain = [lows[0]] + mids + [highs[0]]
    return all(b[0] == a[1] + 1 for a, b in zip(chain, chain[1:]))


class P4BucketBasket(Strategy):
    NAME = "P4 ladder bucket-sum basket"
    POD = "P4"
    CADENCE = "fast"
    THESIS = ("STRUCTARB-001 on KXHIGH ladders. A city-day ladder is mutually exclusive, so NO on any subset pays "
              "at least |S|-1 and, when the strikes tile the line, YES on every bucket pays exactly 1. When a leg "
              "reprices before its siblings and the bucket sums break by more than the exact taker fees, we buy the "
              "whole basket and hold to settlement. On the other side: the taker who hit one leg and quoters who "
              "left the siblings stale. Wrong if any completed basket settles below its cost, or if after 30 days "
              "realised basket P&L net of fees is <= 0.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "prefixes": ["KXHIGH", "KXSIMAWARD"],   # live KXHIGH*; KXSIMAWARD is the sim's exclusive-bucket stand-in
        "min_profit": 0.005,      # per basket unit, after exact fees
        "min_px": 0.02,           # never use a leg priced under 2c
        "mkt_frac": 0.005,
        "subj_frac": 0.015,
        "max_qty": 200,
        "max_baskets": 2,         # per tick
    }

    def fees(self, ctx, legs, q):
        return sum(ctx.fee(m.id, px, q) for m, px in legs)

    def size(self, ctx, legs, sizes, subj, first_cost):
        lim = ctx.limits
        cap_m = min(self.p.mkt_frac * ctx.equity, lim.market_loss if lim.market_loss is not None else 1e9)
        cap_s = min(self.p.subj_frac * ctx.equity, lim.subject_loss if lim.subject_loss is not None else 1e9)
        held = [((p.mm or {}).get("id"), (p.mm or {}, t[-1], p.q, p.q * p.avg + (p.fee or 0.0)))
                for t, p in sorted(ctx.positions.items()) if p.subj == subj]
        used = worst_loss([h for _, h in held]) if held else 0.0
        q = min(int(self.p.max_qty), min(int(0.5 * s) for s in sizes))
        q = min(q, int(max(0.0, cap_s - used) / max(first_cost, 1e-9)))
        for m, px in legs:                       # the gate checks every leg against its own market cap
            mine = [h for i, h in held if i == m.id]
            q = min(q, int(max(0.0, cap_m - (worst_loss(mine) if mine else 0.0)) / px))
        cash = ctx.cash
        while q >= 1 and q * sum(px for _, px in legs) + self.fees(ctx, legs, q) > cash:
            q -= 1
        return q

    def on_tick(self, ctx):
        p = self.p
        if ctx.limits.blocked:
            return
        events = {}
        for m in ctx.series(*p.prefixes):
            events.setdefault(m.event, []).append(m)
        done = 0
        for ev in sorted(events):
            if done >= p.max_baskets:
                break
            ms = sorted(events[ev], key=lambda x: x.id)
            if len(ms) < 2 or not all(m.mx == 1 for m in ms):
                continue
            mids = [(m.yb + m.ya) / 2.0 if m.yb is not None and m.ya is not None else (m.yb or m.ya or 0.0) for m in ms]
            tot = sum(mids) or 1.0
            fair = {m.id: x / tot for m, x in zip(ms, mids)}
            subj = ctx.subject(ms[0])
            best = None
            # NO-basket on the best subset: legs by YES bid, richest first (cheapest NO first)
            cand = sorted([m for m in ms if m.yb is not None and m.yb >= p.min_px and (m.ybs or 0) >= 2],
                          key=lambda m: (-m.yb, m.id))
            for k in range(2, len(cand) + 1):
                legs = [(m, round(1.0 - m.yb, 6)) for m in cand[:k]]
                q = self.size(ctx, legs, [m.ybs for m in cand[:k]], subj, legs[0][1])
                if q < 1:
                    continue
                gain = (sum(m.yb for m in cand[:k]) - 1.0) * q - self.fees(ctx, legs, q)
                if gain / q >= p.min_profit and (best is None or gain > best[0]):
                    best = (gain, "N", legs, q)
            # YES-basket only on a ladder whose strikes provably tile the line
            if exhaustive(ms) and all(m.ya is not None and m.ya >= p.min_px and (m.yas or 0) >= 2 for m in ms):
                legs = [(m, m.ya) for m in sorted(ms, key=lambda m: (m.ya, m.id))]
                q = self.size(ctx, legs, [m.yas for m in ms], subj, sum(px for _, px in legs[:-1]))
                if q >= 1:
                    gain = (1.0 - sum(m.ya for m in ms)) * q - self.fees(ctx, legs, q)
                    if gain / q >= p.min_profit and (best is None or gain > best[0]):
                        best = (gain, "Y", legs, q)
            if best is None:
                continue
            gain, side, legs, q = best
            for m, px in legs:
                ctx.buy(m.token(side), q, fair[m.id], limit=px, tag=f"{side}-basket {len(legs)} legs")
            done += 1
            ctx.log(f"{ev} {side}-basket x{q} over {len(legs)} legs: locked {gain:.2f} after fees")
    # EVOLVE-BLOCK-END
