"""P8 Structural arb: mutually exclusive bucket-sum basket (Research Bazaar STRUCTARB-001).

Two identities, both taker, both only when the full basket clears fees at displayed size:
  * NO-basket. In an event where at most one market can resolve YES (Kalshi's mutually exclusive
    flag `mx`, or numeric strikes that are pairwise disjoint), NO on any subset S pays at least
    |S| - 1. Locked profit per set = sum(yes bid) - 1 - fees. Needs neither exhaustiveness nor
    every leg.
  * YES-basket. Only where at least one market MUST resolve YES, proven from the strikes (the
    intervals cover the whole outcome line; integer-settled series such as daily highs are checked
    on the integers) or from a pre-registered rule (PARAMS exhaustive_legs: the exact leg suffixes of
    the event, e.g. the Fed decision buckets H0, H25, H26, C25, C26, where a cancelled meeting resolves
    'maintains'; a count alone could pass with a sixth leg hidden). Locked profit = 1 - sum(yes ask) - fees.
    Events without a catch-all leg (Word of the Year) are never YES-basketed: the gap is the price
    of 'an unlisted outcome wins'.
Fair for every leg is the overround-stripped price mid_i / sum(mid). Legs priced in the sub-3c /
supra-97c tail are left out (penny levels do not persist). Holds to settlement, so only events whose
outcome is known within max_days (m.exp when Kalshi publishes it, else close). A basket the risk gate
trimmed is repaired next tick by selling the excess legs, never by adding directional risk. An event
whose recorded basket is still held is skipped: the paper broker does not deplete displayed size, so
re-taking one stale cross every tick books liquidity that is not there.

m1 (one change, inside the block): a basket fires only when every leg is priced and sized from the depth the
broker will fill against. Each leg is priced through a mirror of broker.levels (depth `lv` when the engine
attached it, else the summary quote; a NO leg at the NO ask, never 1 - YES bid). If any leg of a candidate
basket carries no depth this tick, the bot watches that basket's legs (best candidates first, inside the
20-market watch cap) and skips it; it can fire on a later tick once all its legs are on depth and the size fits
the top depth level of every leg. On 12-09 the parent bought one leg of two-leg NO baskets twice (06:59 UTC on a
BTC bracket event, 20:32 UTC on an NCAA game whose other leg another pod held, so only that leg was on depth):
the summary priced the missing leg, the depth ask was worse, the broker stopped with no fill and no reject, and
repair sold the naked leg at the bid (about -$43 with fees at 20:32, more than the bot's net loss for the day).

m2 (one change, inside the block): a persistence guard. A NO- or YES-basket fires only if the previous evaluation
of the same event (within 40 min, so the guard works on either clock) already cleared the net-of-fees test on
depth with the same leg set, and every leg's priced fill level then is within 1c of its level now. A first sighting
is recorded in ctx.memory and its legs are watched; it never fires. The engine fetches depth one GET per ticker in a fresh random order across a fast tick,
so legs of one basket can be tens of seconds apart; in a moving market that mixes vintages into crosses that never
existed (12-11 02:23Z: CHI:N 0.13 + ORL:N 0.83 = 0.96 late in a live game, when every print within 70 s put the ORL:N
ask near 0.87, sum 1.01; the 12-10 21:49Z probe found +10c gross on KXBTC legs from rounds 6-20 s apart, -2 to -5c
on same-instant rounds). A cross that survives two independent fetch orders at stable prices is real. Repair of a
partial basket is never guarded.
"""
import math

from engine.sdk import Strategy, worst_loss

INF = float("inf")


def horizon_ok(m, now, days):
    t = m.get("exp") or m.get("close")
    return t is not None and t > now and t - now <= days * 86400.0


def interval(m):
    """(lo, lo_closed, hi, hi_closed) of the YES set of a numeric-strike market, else None."""
    s = m.get("strike") or {}
    t, lo, hi = s.get("type"), s.get("floor"), s.get("cap")
    if t == "greater" and lo is not None:
        return (float(lo), False, INF, False)
    if t == "greater_or_equal" and lo is not None:
        return (float(lo), True, INF, False)
    if t == "less" and hi is not None:
        return (-INF, False, float(hi), False)
    if t == "less_or_equal" and hi is not None:
        return (-INF, False, float(hi), True)
    if t == "between" and lo is not None and hi is not None:
        return (float(lo), True, float(hi), True)
    return None


def int_range(iv):
    lo, lc, hi, hc = iv
    a = -INF if lo == -INF else (math.ceil(lo) if lc else math.floor(lo) + 1)
    b = INF if hi == INF else (math.floor(hi) if hc else math.ceil(hi) - 1)
    return a, b


def pairwise_disjoint(ivs):
    ivs = sorted(ivs, key=lambda v: (v[0], not v[1]))
    for a, b in zip(ivs, ivs[1:]):
        if a[2] > b[0] or (a[2] == b[0] and a[3] and b[1]):
            return False
    return True


def covers_line(ivs, integer):
    """True if the union of the YES sets is the whole line (or every integer)."""
    if integer:
        rs = sorted(int_range(v) for v in ivs)
        if not rs or rs[0][0] != -INF:
            return False
        reach = rs[0][1]
        for a, b in rs[1:]:
            if a > reach + 1:
                return False
            reach = max(reach, b)
        return reach == INF
    ivs = sorted(ivs, key=lambda v: (v[0], not v[1]))
    if not ivs or ivs[0][0] != -INF:
        return False
    hi, hc = ivs[0][2], ivs[0][3]
    for lo, lc, h2, c2 in ivs[1:]:
        if lo > hi or (lo == hi and not (lc or hc)):
            return False
        if h2 > hi or (h2 == hi and c2):
            hi, hc = h2, c2
    return hi == INF


class MxBucketBasket(Strategy):
    NAME = "ME bucket-sum basket m2"
    POD = "P8"
    CADENCE = "fast"
    THESIS = ("Kalshi lists each leg of a mutually exclusive event as its own book, so when one leg is lifted on news "
              "or quoted by a fixed-width liquidity provider the sum of YES bids can exceed 1 (or, in a provably "
              "exhaustive event, the YES asks sum below 1). We buy NO on the overpriced subset (or YES on every leg) "
              "only when the worst case clears fees by 1c at displayed size; the other side is the stale sibling "
              "quote and the taker who hit one leg. Wrong if after 21 days fewer than 5 baskets cleared the gate, or "
              "after 30 executed sets realised net is below +0.5c per set, or any set loses more than its computed "
              "worst case (a rules or exclusivity error: hard stop).")
    PARAMS = {
        "focus_series": ["KXFEDDECISION", "KXHIGH", "KXLOW", "KXNBAGAME", "KXNHLGAME", "KXNCAAFGAME", "KXCPICOMBO",
                         "KXGAMEAWARDS", "KXGRAMAOTY", "CONTROLH", "KXPRESNOMD", "KXSIMAWARD"],
        "exhaustive_legs": {"KXFEDDECISION": ["H0", "H25", "H26", "C25", "C26"]},
        "integer_series": ["KXHIGH", "KXLOW"],
        "max_days": 14,
        "min_net": 0.01,
        "min_leg_bid": 0.03,
        "max_leg_ask": 0.97,
        "max_legs": 12,
        "take_frac": 0.5,
        "max_qty": 400,
        "risk_frac": 0.5,
        "max_cash_frac": 0.3,
        "max_new_per_tick": 3,
    }

    # EVOLVE-BLOCK-START
    PERSIST_TOL = 0.01        # m2: max move of a leg's priced fill level between the two sightings
    PERSIST_MAX_AGE = 2400.0  # m2: seconds a sighting is remembered (> one 30-min slow tick, so either clock works)
    PERSIST_CAP = 200         # m2: max sightings kept in ctx.memory

    def on_tick(self, ctx):
        p = self.p
        held = ctx.positions
        book = ctx.memory.setdefault("baskets", {})
        self.repair(ctx, held, book)
        seen = self.prune_seen(ctx)                        # m2: after repair, which is never guarded
        if ctx.limits.blocked:
            return
        groups = {}
        for m in ctx.markets:
            if m.status not in (None, "active") or not horizon_ok(m, ctx.now, p.max_days):
                continue
            groups.setdefault(m.event or m.id, []).append(m)
        focus = tuple(p.focus_series)
        order = sorted(groups, key=lambda e: (0 if (groups[e][0].series or "").startswith(focus) else 1, e))
        done = 0
        wait = []
        for ev in order:
            legs = sorted(groups[ev], key=lambda m: m.id)
            if len(legs) < 2 or done >= p.max_new_per_tick:
                continue
            ivs = [interval(m) for m in legs]
            numeric = all(v is not None for v in ivs)
            fixed = book.get(ev)
            if fixed and any(ctx.pos(t) > 0 for t in fixed["t"]):
                continue                                   # still held: the same cross is not new liquidity
            plan = None
            if (fixed is None or fixed["s"] == "N") and (all(m.mx for m in legs) or (numeric and pairwise_disjoint(ivs))):
                plan = self.no_basket(ctx, legs, held, fixed)
            if plan is None and (fixed is None or fixed["s"] == "Y") and self.exhaustive(legs, ivs, numeric):
                plan = self.yes_basket(ctx, legs, held)
            if plan is None:
                seen.pop(ev, None)                         # m2: no cross now: the next one is a first sighting
                continue
            side, q, rows, net = plan
            if not all(m.get("lv") for m, _, _ in rows):
                seen.pop(ev, None)                         # m2: a cross on the summary quote is not a sighting
                wait.append((-net, ev, [m.id for m, _, _ in rows]))
                continue                                   # m1: a leg is off depth; watch the set, decide on depth
            if not self.persisted(ctx, seen, ev, side, rows):
                wait.append((-net, ev, [m.id for m, _, _ in rows]))
                continue                                   # m2: first sighting (or moved): record, watch, decide next tick
            for m, px, fair in rows:
                ctx.buy(m.token(side), q, fair, limit=px, tag=f"{side}-basket")
            seen.pop(ev, None)
            book[ev] = {"s": side, "t": sorted(m.token(side) for m, _, _ in rows), "c": max(m.close or 0 for m in legs)}
            done += 1
            ctx.log(f"{side}-basket {ev[2:40]} x{q} legs {len(rows)} net {net * 100:.1f}c/set")
        self.watch_sets(ctx, wait)

    def prune_seen(self, ctx):
        """m2: the remembered sightings {event: {'ts': ctx.now, 'k': {token: priced level}}}, minus any older than
        PERSIST_MAX_AGE (or malformed), and only the newest PERSIST_CAP."""
        seen = ctx.memory.setdefault("seen", {})
        for ev in [e for e, s in seen.items()
                   if not isinstance(s, dict) or not isinstance(s.get("k"), dict)
                   or not ctx.now - float(s.get("ts") or 0.0) <= self.PERSIST_MAX_AGE]:
            del seen[ev]
        if len(seen) > self.PERSIST_CAP:
            for ev in sorted(seen, key=lambda e: (float(seen[e]["ts"] or 0.0), e))[: len(seen) - self.PERSIST_CAP]:
                del seen[ev]
        return seen

    def persisted(self, ctx, seen, ev, side, rows):
        """m2: True only if the previous evaluation of this event, on an earlier tick within PERSIST_MAX_AGE, cleared
        the net test on depth with the same leg tokens, each priced within PERSIST_TOL of its level now. This
        sighting then replaces the stored one either way."""
        cur = {m.token(side): float(px) for m, px, _ in rows}
        prev = seen.get(ev)
        seen[ev] = {"ts": ctx.now, "k": cur}
        if not isinstance(prev, dict) or not 0.0 < ctx.now - float(prev.get("ts") or 0.0) <= self.PERSIST_MAX_AGE:
            return False
        k = prev.get("k") or {}
        return set(k) == set(cur) and all(abs(float(k[t]) - px) <= self.PERSIST_TOL + 1e-9 for t, px in cur.items())

    @staticmethod
    def ask_top(m, side):
        """m1: the first level broker.levels(m, side, 'ask') would take: depth `lv` when the engine attached it
        (a YES ask is a NO bid at 1 - p, and vice versa), else the summary ask; (None, 0.0) when it sees none."""
        lv = m.get("lv")
        if lv:
            for px, sz in lv.get("no" if side == "Y" else "yes") or []:
                if sz and sz > 0 and 0 < px < 1:
                    return round(1.0 - float(px), 6), float(sz)
            return None, 0.0
        px, sz = m.ask(side), m.ask_size(side)
        if px is None or px <= 0 or px >= 1 or not sz or sz <= 0:
            return None, 0.0
        return float(px), float(sz)

    def watch_sets(self, ctx, wait):
        """m1: ask for depth on the legs of the best waiting baskets (net per set), whole baskets only, inside the
        engine's 20-market watch cap. The best basket is appended last, so it is the last to roll off the list."""
        pick = []
        for _, _, ids in sorted(wait):
            new = [i for i in ids if i not in pick]
            if len(pick) + len(new) <= 20:
                pick += new
        if pick:
            ctx.watch(*reversed(pick))

    def exhaustive(self, legs, ivs, numeric):
        ser = legs[0].series or ""
        if numeric and covers_line(ivs, ser.startswith(tuple(self.p.integer_series))):
            return True
        need = (self.p.exhaustive_legs or {}).get(ser)
        if not need or len(legs) != len(need) or not all(m.mx and m.series == ser for m in legs):
            return False
        return sorted(str(m.id).rsplit("-", 1)[-1] for m in legs) == sorted(need)

    def fairs(self, legs):
        mids = {}
        for m in legs:
            v = m.mid if m.mid is not None else (m.yb or m.ya or m.last or 0.0)
            mids[m.id] = max(0.0, min(1.0, v))
        tot = sum(mids.values())
        return {k: (min(0.999, max(0.001, v / tot)) if tot > 0 else 0.5) for k, v in mids.items()}

    def budget(self, ctx, legs, held):
        """(per-market dollars by id, subject dollars) this bot may still add, inside its share of the gate."""
        lim = ctx.limits
        rf = self.p.risk_frac
        subj = ctx.subject(legs[0])
        mine = [(pp.mm, t[-1], pp.q, pp.q * pp.avg + (pp.fee or 0.0)) for t, pp in held.items()
                if pp.subj == subj and pp.mm]
        s_left = rf * (lim.subject_loss or 0.0) - (worst_loss(mine) if mine else 0.0)
        m_left = {}
        for m in legs:
            used = sum(pp.q * pp.avg + (pp.fee or 0.0) for t, pp in held.items() if t[:-2] == m.id)
            m_left[m.id] = rf * (lim.market_loss or 0.0) - used
        return m_left, s_left

    def size(self, ctx, rows, held, legs):
        """Largest q that fits displayed size, the risk share, cash and max_qty."""
        p = self.p
        m_left, s_left = self.budget(ctx, legs, held)
        q = p.max_qty
        for m, px, sz in rows:
            q = min(q, math.floor(p.take_frac * sz), math.floor(m_left[m.id] / max(ctx.cost_per(m.id, px), 1e-6)))
        first = max(ctx.cost_per(m.id, px) for m, px, _ in rows)
        total = sum(ctx.cost_per(m.id, px) for m, px, _ in rows)
        q = min(q, math.floor(s_left / max(first, 1e-6)), math.floor(p.max_cash_frac * max(0.0, ctx.cash) / max(total, 1e-6)))
        return int(max(0, q))

    def best_prefix(self, ctx, rows, q):
        """NO legs sorted by YES bid, the prefix with the best net per dollar of capital (net >= min_net)."""
        best, acc_net, acc_cost = None, -1.0, 0.0
        for k, (m, px, _) in enumerate(rows, 1):
            f = ctx.fee(m.id, px, q) / q
            acc_net += (1.0 - px) - f
            acc_cost += px + f
            if k >= 2 and acc_net >= self.p.min_net and (best is None or acc_net / acc_cost > best[1]):
                best = (k, acc_net / acc_cost, acc_net)
        return best

    def no_basket(self, ctx, legs, held, fixed):
        p = self.p
        want = set(fixed["t"]) if fixed else None
        rows = []
        for m in legs:
            if want is not None and m.token("N") not in want:
                continue
            px, sz = self.ask_top(m, "N")
            ok = px is not None and 1.0 - px >= p.min_leg_bid and px <= p.max_leg_ask
            if not ok:
                if want is not None:
                    return None
                continue
            rows.append((m, round(px, 4), sz))
        if want is not None and len(rows) != len(want):
            return None
        rows.sort(key=lambda r: (r[1], r[0].id))
        rows = rows[: p.max_legs]
        if len(rows) < 2 or sum(1.0 - px for _, px, _ in rows) <= 1.0 + p.min_net:
            return None
        q = self.size(ctx, rows, held, legs)
        if q < 1:
            return None
        best = self.best_prefix(ctx, rows, q)
        if best is None or (want is not None and best[0] != len(rows)):
            return None
        keep = rows[: best[0]]
        q = min(q, self.size(ctx, keep, held, legs))
        if q < 1:
            return None
        net = sum(1.0 - px for _, px, _ in keep) - 1.0 - sum(ctx.fee(m.id, px, q) for m, px, _ in keep) / q
        if net < p.min_net:
            return None
        fr = self.fairs(legs)
        return "N", q, [(m, px, fr[m.id]) for m, px, _ in keep], net

    def yes_basket(self, ctx, legs, held):
        p = self.p
        rows = []
        for m in legs:
            px, sz = self.ask_top(m, "Y")
            if px is None:
                return None
            rows.append((m, round(px, 4), sz))
        if sum(px for _, px, _ in rows) >= 1.0 - p.min_net:
            return None
        q = self.size(ctx, rows, held, legs)
        if q < 1:
            return None
        net = 1.0 - sum(px for _, px, _ in rows) - sum(ctx.fee(m.id, px, q) for m, px, _ in rows) / q
        if net < p.min_net:
            return None
        fr = self.fairs(legs)
        return "Y", q, [(m, px, fr[m.id]) for m, px, _ in rows], net

    def repair(self, ctx, held, book):
        """The legs of a recorded basket should be held in equal size: sell any excess the gate left."""
        for ev in sorted(book):
            b = book[ev]
            qs = [(tok, ctx.pos(tok)) for tok in b["t"]]
            if all(q <= 0 for _, q in qs):
                if ctx.now > b.get("c", 0) or ctx.get(b["t"][0]) is None:
                    del book[ev]
                continue
            lo = min(q for _, q in qs)
            for tok, q in qs:
                m = ctx.get(tok)
                if q - lo >= 1 and m is not None and m.status in (None, "active") and m.bid(tok[-1]):
                    ctx.sell(tok, math.floor(q - lo), tag="rebalance basket")
    # EVOLVE-BLOCK-END
