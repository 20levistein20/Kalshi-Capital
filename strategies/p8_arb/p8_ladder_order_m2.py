"""P8 Structural arb: monotone-ladder ordering inside one subject (Research Bazaar STRUCTARB-002).

Within ONE event and ONE subject (one number, one player, one city-day: never across players, the
lesson of the -4.3% 'monotone arb'), the YES sets that Kalshi publishes as strike_type/floor/cap are
intervals of the same real line, so three pairwise identities must hold:
  A inside B          P(A) <= P(B)       violated when bid(A) > ask(B):  buy YES B + NO A, pays >= 1
  A, B disjoint       P(A) + P(B) <= 1   violated when bid(A) + bid(B) > 1:  NO A + NO B, pays >= 1
  A, B cover the line P(A) + P(B) >= 1   violated when ask(A) + ask(B) < 1:  YES A + YES B, pays >= 1
The relation is read from the strike fields with their open/closed ends (never inferred from tickers
or titles), so the payout floor is exact. Count ladders ('at least k'), threshold ladders ('above x')
and bracket ladders all qualify. Taker only, both legs in the same tick at displayed size, and only when
the pair clears fees by min_net per contract at the size actually taken; legs in the sub-3c / supra-97c
tail are ignored. Fair for each leg is the nearest price that satisfies the identity (the violation is
split evenly). Holds to settlement inside max_days. A pair the risk gate trimmed is evened out the next
tick by selling the excess leg.
Never across teams: a game line whose subject is the bare game (G:<game>, no '|<entity>') holds both
teams' spread strikes, and 'HOU by over 1.5' and 'TOR by over 1.5' read as the same interval though
they are different numbers, so such ladders are skipped (per-player props, G:<game>|<player>, stay).
Never the same cross twice: a pair with a leg still held is skipped, because the paper broker does not
deplete displayed size and re-taking one stale cross every tick books liquidity that is not there.
m2 of P8-07 (one change, inside the block): summary-only legs. A pair fires only when NEITHER leg's market
carries depth `lv` this tick, so both legs are decided, priced and filled from the same summary quote
(light re-quote, ~1 s apart for one event). A leg on depth is fetched by its own GET seconds later and can
fill a different book than the one the cross was read from; such pairs are skipped and counted in the log.
"""
import math

from engine.sdk import Strategy

INF = float("inf")


def horizon_ok(m, now, days):
    t = m.get("exp") or m.get("close")
    return t is not None and t > now and t - now <= days * 86400.0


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


def inside(a, b):
    """Every x in a is in b."""
    lo_ok = a[0] > b[0] or (a[0] == b[0] and (b[1] or not a[1]))
    hi_ok = a[2] < b[2] or (a[2] == b[2] and (b[3] or not a[3]))
    return lo_ok and hi_ok


def disjoint(a, b):
    if a[0] > b[0] or (a[0] == b[0] and not a[1]):
        a, b = b, a
    return a[2] < b[0] or (a[2] == b[0] and not (a[3] and b[1]))


def cover(a, b):
    if a[0] != -INF:
        a, b = b, a
    if a[0] != -INF or b[2] != INF:
        return False
    return a[2] > b[0] or (a[2] == b[0] and (a[3] or b[1]))


class LadderOrder(Strategy):
    NAME = "Monotone ladder ordering m2"
    POD = "P8"
    CADENCE = "fast"
    THESIS = ("Strikes of one ladder are separate books quoted by independent fixed-width providers and repriced at "
              "different speeds, so a taker who lifts one strike on news can push it through a neighbour's stale "
              "quote: bid(stricter) > ask(looser), or two disjoint strikes bid above 1 together. We take both legs "
              "of the violated identity in one tick, which pays at least 1 in every outcome, only when it clears "
              "fees by 1c per contract at displayed size, both legs from the summary quote (no depth leg). The other "
              "side is the stale strike quote. Wrong if after "
              "21 days the scan logs fewer than 5 violations clearing 1c net at displayed size, or after 30 executed "
              "pairs realised net per pair is below +0.5c, or any pair loses money at settlement (ordering or rules "
              "error: hard stop).")
    PARAMS = {
        "series": ["KXFED", "KXCPI", "KXPAYROLLS", "KXU3", "KXGDP", "KXAAAGAS", "KXNUMSHUTDOWNS", "KXSTOPGAPLEN",
                   "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNFLRECYDS", "KXNFLRUSHYDS", "KXNFLPASSYDS", "KXHIGH",
                   "KXBTCD", "KXETHD", "KXINXU", "KXNASDAQ100U", "KXBTC", "KXETH"],
        "any_series": True,
        "max_days": 14,
        "min_net": 0.01,
        "min_px": 0.03,
        "max_px": 0.97,
        "take_frac": 0.5,
        "max_qty": 300,
        "risk_frac": 0.5,
        "max_cash_frac": 0.2,
        "max_pairs_per_tick": 4,
        "max_legs_per_ladder": 60,
    }

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        p = self.p
        pairs = ctx.memory.setdefault("pairs", {})
        self.even_out(ctx, pairs)
        if ctx.limits.blocked:
            return
        pre = tuple(p.series)
        ladders = {}
        for m in ctx.markets:
            if m.status not in (None, "active") or not horizon_ok(m, ctx.now, p.max_days):
                continue
            if not p.any_series and not (m.series or "").startswith(pre):
                continue
            iv = yes_set(m)
            if iv is None or not (self.ok_px(m.ya) or self.ok_px(m.yb)):
                continue
            subj = ctx.subject(m)
            if subj.startswith("G:") and "|" not in subj:
                continue                                   # both teams' lines share G:<game>: never one ladder
            ladders.setdefault((m.event or m.id, subj), []).append((m, iv))
        found = []
        for key in sorted(ladders):
            ivs = [iv for _, iv in ladders[key]]
            if len(set(ivs)) < len(ivs):
                # two markets with the identical YES interval are different quantities (one market per city or
                # entity under one event key, e.g. a rain event per city): not one number line, drop the whole ladder
                continue
            legs = sorted(ladders[key], key=lambda r: r[0].id)[: p.max_legs_per_ladder]
            for i in range(len(legs)):
                for j in range(i + 1, len(legs)):
                    c = self.check(ctx, legs[i], legs[j])
                    if c is not None:
                        found.append(c)
        found.sort(key=lambda c: (-c[0], c[1][0][0].id, c[1][1][0].id))
        owner = {t: k for k in pairs for t in k.split("|")}
        used, n, lv_skip = set(), 0, 0
        for gross, legs, kind in found:
            if n >= p.max_pairs_per_tick:
                break
            ids = {legs[0][0].id, legs[1][0].id}
            key = "|".join(sorted(m.token(side) for m, side, _, _, _ in legs))
            if ids & used or any(owner.get(m.token(side), key) != key for m, side, _, _, _ in legs):
                continue
            if any(ctx.pos(m.token(s)) > 0 for m, _, _, _, _ in legs for s in ("Y", "N")):
                continue                                   # still held: the same cross is not new liquidity
            if any(m.get("lv") for m, *_ in legs):
                lv_skip += 1                               # m2: a depth leg fills a book the decision never read
                continue
            q = self.size(ctx, legs)
            if q < 1:
                continue
            fees = sum(ctx.fee(m.id, px, q) for m, side, px, sz, fair in legs) / q
            net = gross - fees
            if net < p.min_net:
                continue
            for m, side, px, sz, fair in legs:
                ctx.buy(m.token(side), q, fair, limit=px, tag=kind)
            pairs[key] = max(m.close or 0 for m, *_ in legs)
            used |= ids
            n += 1
            ctx.log(f"{kind} {legs[0][0].id[2:34]} / {legs[1][0].id[-10:]} x{q} net {net * 100:.1f}c")
        if lv_skip:
            ctx.log(f"skipped {lv_skip} of {len(found)} crosses: a leg on depth lv")

    def ok_px(self, px):
        return px is not None and self.p.min_px <= px <= self.p.max_px

    def check(self, ctx, a, b):
        """(gross per contract, [(m, side, px, size, fair) x2], kind) for a violated identity, else None."""
        (ma, ia), (mb, ib) = a, b
        out = []
        for (ms, iss), (ml, il) in (((ma, ia), (mb, ib)), ((mb, ib), (ma, ia))):
            if ms.yb is not None and ml.ya is not None and ms.yb > ml.ya and inside(iss, il):
                g = ms.yb - ml.ya
                mid = (ms.yb + ml.ya) / 2.0
                out.append((g, [(ml, "Y", ml.ya, ml.yas, mid), (ms, "N", round(1.0 - ms.yb, 4), ms.ybs, mid)], "order"))
        if ma.yb is not None and mb.yb is not None and ma.yb + mb.yb > 1.0 and disjoint(ia, ib):
            g = ma.yb + mb.yb - 1.0
            out.append((g, [(ma, "N", round(1.0 - ma.yb, 4), ma.ybs, ma.yb - g / 2.0),
                            (mb, "N", round(1.0 - mb.yb, 4), mb.ybs, mb.yb - g / 2.0)], "disjoint"))
        if ma.ya is not None and mb.ya is not None and ma.ya + mb.ya < 1.0 and cover(ia, ib):
            g = 1.0 - ma.ya - mb.ya
            out.append((g, [(ma, "Y", ma.ya, ma.yas, ma.ya + g / 2.0), (mb, "Y", mb.ya, mb.yas, mb.ya + g / 2.0)], "cover"))
        out = [o for o in out if all(self.ok_px(px) and sz and sz > 0 for _, _, px, sz, _ in o[1])
               and o[0] > self.p.min_net]
        if not out:
            return None
        out.sort(key=lambda o: -o[0])
        g, legs, kind = out[0]
        legs = [(m, s, px, sz, min(0.999, max(0.001, f))) for m, s, px, sz, f in legs]
        return g, legs, kind

    def size(self, ctx, legs):
        p = self.p
        lim = ctx.limits
        q = p.max_qty
        costs = []
        held = ctx.positions
        for m, side, px, sz, fair in legs:
            c = ctx.cost_per(m.id, px)
            used = sum(pp.q * pp.avg for t, pp in held.items() if t[:-2] == m.id)
            room = p.risk_frac * (lim.market_loss or 0.0) - used
            q = min(q, math.floor(p.take_frac * sz), math.floor(room / max(c, 1e-6)))
            costs.append(c)
        q = min(q, math.floor(p.risk_frac * (lim.subject_loss or 0.0) / max(max(costs), 1e-6)),
                math.floor(p.max_cash_frac * max(0.0, ctx.cash) / max(sum(costs), 1e-6)))
        return int(max(0, q))

    def even_out(self, ctx, pairs):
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
                    ctx.sell(t, math.floor(q - lo), tag="even out pair")
    # EVOLVE-BLOCK-END
