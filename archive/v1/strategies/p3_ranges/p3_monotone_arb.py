"""P3 Ranges - STRUCTARB-002 on the pod's ladders: monotone threshold violations inside one subject.

For one underlying settling at one instant (one subject: every KXBTCD hourly/daily strike and every
KXBTC tail of that close, likewise ETH, S&P 500 and Nasdaq-100), P(S > a) >= P(S > b) whenever a < b.
If the stricter strike's YES bid exceeds the looser strike's YES ask, buying YES on the looser strike
and NO on the stricter one pays at least $1 in every outcome (2 between the strikes):
    profit per set >= bid(strict) - ask(loose) - fee(ask(loose)) - fee(1 - bid(strict)).
The same holds for 'below' ladders (P(S < c) rises with c). Strikes are separate books, quoted by
independent liquidity providers at different speeds, and markets of different events (hourly vs daily
ladders, bracket-series tails vs threshold strikes) share one settlement value without sharing a book;
a taker who sweeps one strike can push it through a neighbour's stale quote. That taker, and the
stale quote, are the other side. The edge exists only while the ordering is violated by more than the
exact taker fees (ceil to the cent at the actual size), so this bot is measurement most days and must
not force trades. Each subject is scanned in O(n) with a running best ask, both legs are sized to the
thinner displayed touch and to the risk limits, and only prices in [2c, 98c] are used (no phantom
sub-2c levels). Held to settlement. If the risk gate trimmed one leg, the next tick evens the set out
by selling the excess of the larger leg at the bid (never by adding risk). A leg already held is never
taken again: the paper broker does not deplete displayed size, so re-taking the same cross every tick
would book liquidity that is not there.
Idea: research/ideas/STRUCTARB-002.md (mandated to P8; applied here to P3's threshold ladders).
"""
import math

from engine.sdk import Strategy

ABOVE = ("greater", "greater_or_equal")
BELOW = ("less", "less_or_equal")


class ThresholdMonotoneArb(Strategy):
    NAME = "Threshold monotone arb"
    POD = "P3"
    CADENCE = "fast"
    THESIS = ("STRUCTARB-002 on P3 ladders. Within one underlying-close every 'above K' probability must fall as K rises "
              "(and every 'below K' rise), across hourly and daily KXBTCD/KXETHD/KXINXU/KXNASDAQ100U strikes and the "
              "KXBTC/KXETH/KXINX/KXNASDAQ100 tails. Strikes are separate books refreshed at different speeds, so a taker "
              "sweeping one strike can leave it through a neighbour's stale quote; we buy YES loose plus NO strict, which "
              "pays at least $1 in every outcome, only when the gap clears exact taker fees. Wrong if, over 7 days of fast "
              "ticks, no violation clears fees by 0.5c (measurement only, no P&L budgeted), or any filled set settles for "
              "less than its cost, which would mean the strike reading or the legging is broken.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXBTCD", "KXETHD", "KXINXU", "KXNASDAQ100U", "KXBTC", "KXETH", "KXINX", "KXNASDAQ100"],
        "min_net": 0.005,          # per set, after both taker fees at the actual size
        "px_lo": 0.02, "px_hi": 0.98,
        "qty": 60, "mkt_frac": 0.4,
        "max_sets": 4,             # per tick
        "min_minutes": 3,
    }

    def on_tick(self, ctx):
        p = self.p
        pairs = ctx.memory.setdefault("pairs", {})
        self.even_out(ctx, pairs)
        if ctx.limits.blocked:
            return
        groups = self.ladders(ctx)
        cap_m = p.mkt_frac * float(ctx.limits.market_loss or 0.0)
        used = {}
        for tok, ps in ctx.positions.items():
            used[tok[:-2]] = used.get(tok[:-2], 0.0) + ps.q * ps.avg
        found = []
        for key in sorted(groups):
            best = self.scan(ctx, groups[key])
            if best is not None:
                found.append(best)
        found.sort(key=lambda r: (-r[0], r[1].id, r[2].id))
        sets = 0
        for gross, loose, strict in found:
            if sets >= p.max_sets:
                break
            a, nb = loose.ya, strict.na
            if ctx.pos(loose.token("Y")) > 0 or ctx.pos(strict.token("N")) > 0 or ctx.pos(loose.token("N")) > 0 \
                    or ctx.pos(strict.token("Y")) > 0:
                continue                                    # still held: the same cross is not new liquidity
            q = min(p.qty, math.floor(0.5 * (loose.yas or 0.0)), math.floor(0.5 * (strict.nas or 0.0)),
                    math.floor(max(0.0, cap_m - used.get(loose.id, 0.0)) / a),
                    math.floor(max(0.0, cap_m - used.get(strict.id, 0.0)) / nb))
            if q < 1:
                continue
            net = q * gross - ctx.fee(loose.id, a, q) - ctx.fee(strict.id, nb, q)
            if net < q * p.min_net:
                continue
            p_star = round((a + strict.yb) / 2.0, 4)      # the common value both strikes must share
            thin_first = sorted(((loose.yas or 0.0, loose, "Y", a), (strict.nas or 0.0, strict, "N", nb)),
                                key=lambda r: (r[0], r[1].id))
            for _, m, side, px in thin_first:
                ctx.buy(m.token(side), q, fair=p_star, limit=px, tag="monotone")
                used[m.id] = used.get(m.id, 0.0) + q * px
            pairs[loose.token("Y") + "|" + strict.token("N")] = max(loose.close or 0, strict.close or 0)
            ctx.log(f"set {loose.id} Y / {strict.id} N x{q} net {net / q:.3f}")
            sets += 1

    def ladders(self, ctx):
        """{(subject, 'A'|'B'): [(order key, id, m)]} sorted loosest first."""
        p = self.p
        sset = set(p.series)
        t_min = ctx.now + 60.0 * p.min_minutes
        out = {}
        for m in ctx.markets:
            if m.get("series") not in sset or m.get("close") is None or m.get("close") < t_min:
                continue
            st = m.get("strike") or {}
            typ = st.get("type")
            und = m.get("und")
            subj = "U:%s@%d" % (und, int(m.get("close"))) if und else None     # what subject_key gives a strike
            if typ in ABOVE and st.get("floor") is not None:
                out.setdefault((subj or ctx.subject(m), "A"), []).append((float(st["floor"]), m.get("id"), m))
            elif typ in BELOW and st.get("cap") is not None:
                out.setdefault((subj or ctx.subject(m), "B"), []).append((-float(st["cap"]), m.get("id"), m))
        for rows in out.values():
            rows.sort(key=lambda r: (r[0], r[1]))
        return out

    def scan(self, ctx, rows):
        """Best (gross, loose, strict) with bid(strict) > ask(loose), loose strictly looser. O(n)."""
        p = self.p
        best, cheapest, i = None, None, 0
        for j in range(len(rows)):
            kj, _, mj = rows[j]
            while i < j and rows[i][0] < kj - 1e-9:      # strikes strictly looser than j become eligible
                mi = rows[i][2]
                if mi.get("ya") is not None and p.px_lo <= mi.get("ya") <= p.px_hi and (mi.get("yas") or 0.0) >= 2:
                    if cheapest is None or mi.get("ya") < cheapest.ya:
                        cheapest = mi
                i += 1
            if cheapest is None or mj.get("yb") is None or mj.get("na") is None or not (p.px_lo <= mj.get("na") <= p.px_hi):
                continue
            if (mj.get("nas") or 0.0) < 2:
                continue
            gross = mj.get("yb") - cheapest.ya
            if gross > 0 and (best is None or gross > best[0]):
                best = (gross, cheapest, mj)
        return best

    def even_out(self, ctx, pairs):
        """A set the gate trimmed holds unequal legs: sell the excess of the larger leg at the bid."""
        for key in sorted(pairs):
            toks = key.split("|")
            qs = [ctx.pos(t) for t in toks]
            if all(q <= 0 for q in qs):
                if ctx.now > pairs[key] or ctx.get(toks[0]) is None:
                    del pairs[key]
                continue
            lo = min(qs)
            for t, q in zip(toks, qs):
                m = ctx.get(t)
                if q - lo >= 1 and m is not None and m.status in (None, "active") and m.bid(t[-1]):
                    ctx.sell(t, math.floor(q - lo), tag="even out set")
                    ctx.log(f"even out {t[2:40]} -{math.floor(q - lo)}")
    # EVOLVE-BLOCK-END
