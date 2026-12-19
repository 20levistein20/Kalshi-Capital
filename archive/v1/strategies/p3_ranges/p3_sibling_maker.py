"""P3 Ranges - CRYPTOVOL-001: sibling-anchored maker quotes on thin KXBTC/KXETH brackets, plus the
3-leg lock scan (bracket = threshold difference).

A bracket [lo, hi] and the two threshold strikes of the same instant (same underlying, same close,
same 60 s BRTI average) are one random variable: 1{lo <= S <= hi} = 1{S > lo-} - 1{S > hi}. The
threshold ladder (KXBTCD/KXETHD) is deep and active; the bracket book (KXBTC/KXETH) is thin. So the
bracket's fair is read off Kalshi's own liquid sibling, with no external model:
    fair = mid(T_lo) - mid(T_hi),  band [bid(T_lo) - ask(T_hi), ask(T_lo) - bid(T_hi)].
(a) Lock: buy bracket YES + T_hi YES + T_lo NO (pays 1 in every state) or the mirror (pays 2) when the
    quotes clear all three taker fees. Zero model risk; expected to be rare.
(b) Maker (the main leg): post-only YES and NO bids around the sibling mid, only at or inside the
    bracket's own touch, re-anchored every tick; held inventory is offered back at mid + edge instead
    of building YES+NO boxes. Quotes fade for a cool-off after a sibling jump or a print against us.
    A resting quote whose price and side are unchanged (and size not larger) is kept, not cancelled and
    re-posted, so it keeps its place in the queue; it is re-posted only when it would lapse before the
    next slow tick.
All strikes of one underlying-close are one subject; the sizer counts them together.
Idea: research/ideas/CRYPTOVOL-001.md.
"""
import bisect
import math

from engine.sdk import Strategy

FEEDS = {"BTC": "coinbase_btc", "ETH": "coinbase_eth"}


def floor_tick(x, t):
    return round(math.floor(x / t + 1e-9) * t, 4)


def ceil_tick(x, t):
    return round(math.ceil(x / t - 1e-9) * t, 4)


def spot_of(ctx, und, max_age):
    feed = ctx.ext.get(FEEDS.get(und, "")) or {}
    try:
        px = float(((feed.get("data") or {}).get("price")))
    except (TypeError, ValueError):
        return None
    ts = feed.get("ts")
    if px <= 0 or (ts is not None and ctx.now - float(ts) > max_age):
        return None
    return px


def exposure(ctx):
    """Dollars at cost per market and per subject from positions. Every resting quote is re-decided this
    tick (kept or replaced by reconcile), so the quotes this tick wants are added as they are chosen."""
    em, es = {}, {}
    for tok, ps in ctx.positions.items():
        c = float(ps.q or 0.0) * float(ps.avg or 0.0)
        em[tok[:-2]] = em.get(tok[:-2], 0.0) + c
        es[ps.subj] = es.get(ps.subj, 0.0) + c
    return em, es


def reconcile(ctx, want):
    """want: {(token, side, price): (qty, fair, ttl, tag)}. Keep a resting order that matches a wanted quote
    (same token, side and price, size not larger) and will not lapse before the next slow tick; cancel
    every other resting order; post only the quotes not already resting. Returns the number kept."""
    kept = set()
    for o in ctx.resting:
        k = (o.inst, o.side, round(float(o.limit), 4))
        w = want.get(k)
        if w is not None and k not in kept and float(o.qty) <= w[0] and (o.exp or 0) - ctx.tick >= 2:
            kept.add(k)
        else:
            ctx.cancel(o.id)
    for k in sorted(want):
        if k in kept:
            continue
        tok, side, px = k
        q, fair, ttl, tag = want[k]
        if side == "buy":
            ctx.buy(tok, q, fair=fair, limit=px, post_only=True, ttl=ttl, tag=tag)
        else:
            ctx.sell(tok, q, limit=px, post_only=True, ttl=ttl, tag=tag)
    return len(kept)


class SiblingBracketMaker(Strategy):
    NAME = "Bracket sibling maker"
    POD = "P3"
    CADENCE = "fast"
    THESIS = ("CRYPTOVOL-001. A KXBTC/KXETH bracket equals the difference of two KXBTCD/KXETHD thresholds that settle on "
              "the same BRTI average, so its fair is the deep sibling ladder's mid difference, not a model. Market makers "
              "sit on the threshold ladder and leave the bracket book thin and stale; we quote the bracket post-only around "
              "the sibling mid (maker fee 0) and lift 3-leg locks when quotes cross by more than three taker fees. Who is "
              "on the other side: bracket takers crossing a wide spread and resting bracket orders left behind the ladder. "
              "Wrong if, after 400 maker fills or 14 days, mean signed edge versus the sibling mid is below +0.3c per "
              "contract or net P&L at settlement is below zero.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "bracket_series": ["KXBTC", "KXETH"],
        "threshold_series": ["KXBTCD", "KXETHD"],
        "sib_max_spread": 0.03,     # skip when the sibling itself is wide (stale sibling)
        "sib_min_size": 50,         # and when its touch is thin
        "tol_frac": 0.05,           # strike matching tolerance, fraction of the bracket width
        "min_fair": 0.04, "max_fair": 0.92,
        "near_widths": 3,           # quote brackets within this many widths of Coinbase spot
        "max_brackets": 4,          # per underlying-close
        "min_minutes": 10,          # stay out of the settlement-average window and last-minute pickoffs
        "max_hours": 48,
        "edge": 0.01,               # quote at sibling mid -/+ 1c
        "min_edge": 0.006,          # net of the maker fee, else no quote
        "qty": 40, "max_pos": 120,
        "mkt_frac": 0.4, "subj_frac": 0.25,
        "fade_move": 0.03, "cool_s": 300,
        "ttl": 2,
        "lock_min": 0.005, "lock_qty": 60,
        "spot_max_age": 900,
    }

    def on_tick(self, ctx):
        p = self.p
        want = {}                                 # every quote is re-anchored to this tick's sibling
        lim = ctx.limits
        blocked = bool(lim.blocked)
        cap_m = p.mkt_frac * float(lim.market_loss or 0.0)
        cap_s = p.subj_frac * float(lim.subject_loss or 0.0)
        em, es = exposure(ctx)
        bad = {ps.subj for ps in ctx.positions.values() if ps.mk is not None and ps.mk <= ps.avg - 0.0999}
        groups = self.collect(ctx)
        last_old = ctx.memory.get("last") or {}
        cool = {k: v for k, v in (ctx.memory.get("cool") or {}).items() if v > ctx.now}
        last_new, watch = {}, []
        for key in sorted(groups):
            ladder, brackets = groups[key]
            floors = [r[0] for r in ladder]
            spot = spot_of(ctx, key[0], p.spot_max_age)
            cands = []
            for b in brackets:
                lo, hi = float(b.strike["floor"]), float(b.strike["cap"])
                w = hi - lo
                if w <= 0:
                    continue
                if spot is not None and abs((lo + hi) / 2.0 - spot) > p.near_widths * w:
                    continue
                L = self.sibling(ladder, floors, lo, p.tol_frac * w)
                H = self.sibling(ladder, floors, hi, p.tol_frac * w)
                if L is None or H is None or L.id == H.id or not self.good(L) or not self.good(H):
                    continue
                ms = (L.yb + L.ya) / 2.0 - (H.yb + H.ya) / 2.0
                if not (p.min_fair <= ms <= p.max_fair):
                    continue
                cands.append((-ms, b.id, b, L, H, ms))
            cands.sort(key=lambda r: (r[0], r[1]))
            for _, bid, b, L, H, ms in cands[: p.max_brackets]:
                prev = last_old.get(bid)
                last_new[bid] = round(ms, 4)
                if prev is not None and abs(ms - prev) >= p.fade_move:
                    cool[bid] = ctx.now + p.cool_s          # the sibling jumped: our anchor is suspect
                for pr in ctx.trades(bid):
                    if (pr.get("side") == "no" and pr["yp"] <= ms - p.fade_move) or \
                            (pr.get("side") == "yes" and pr["yp"] >= ms + p.fade_move):
                        cool[bid] = ctx.now + p.cool_s      # someone traded far through our fair
                watch.append(bid)
                stop = blocked or ctx.subject(b) in bad          # never add into an adverse move
                if not stop and self.lock(ctx, b, L, H, ms, cap_m, em):
                    continue
                self.quote(ctx, b, ms, stop or bid in cool, cap_m, cap_s, em, es, want)
        reconcile(ctx, want)
        ctx.memory["last"] = last_new
        ctx.memory["cool"] = cool
        if watch:
            ctx.watch(*watch[:20])

    def collect(self, ctx):
        """{(und, close): (sorted threshold ladder [(floor, id, m)], [brackets])} for the open window."""
        p = self.p
        bset, tset = set(p.bracket_series), set(p.threshold_series)
        lo_t, hi_t = ctx.now + 60.0 * p.min_minutes, ctx.now + 3600.0 * p.max_hours
        spots = {u: spot_of(ctx, u, p.spot_max_age) for u in FEEDS}
        ths, brs = {}, {}
        for m in ctx.markets:
            s = m.get("series")
            if s not in bset and s not in tset:
                continue
            st, c = m.get("strike"), m.get("close")
            if not st or not m.get("und") or c is None or not (lo_t <= c <= hi_t):
                continue
            typ, fl, cp = st.get("type"), st.get("floor"), st.get("cap")
            key = (m.get("und"), c)
            if s in tset and typ in ("greater", "greater_or_equal") and fl is not None:
                ths.setdefault(key, []).append((float(fl), m.get("id"), m))
            elif s in bset and typ == "between" and fl is not None and cp is not None:
                sp = spots.get(m.get("und"))
                if sp is None or abs((fl + cp) / 2.0 - sp) <= (p.near_widths + 1) * (cp - fl):
                    brs.setdefault(key, []).append(m)
        out = {}
        for key, bl in brs.items():
            lad = ths.get(key)
            if lad:
                lad.sort(key=lambda r: (r[0], r[1]))
                out[key] = (lad, sorted(bl, key=lambda m: m.get("id")))
        return out

    @staticmethod
    def sibling(ladder, floors, x, tol):
        i = bisect.bisect_left(floors, x - tol)
        best = None
        while i < len(ladder) and floors[i] <= x + tol:
            if best is None or abs(floors[i] - x) < abs(best[0] - x):
                best = ladder[i]
            i += 1
        return None if best is None else best[2]

    def good(self, m):
        if m.yb is None or m.ya is None or m.ya - m.yb > self.p.sib_max_spread + 1e-9:
            return False
        return (m.ybs or 0.0) >= self.p.sib_min_size and (m.yas or 0.0) >= self.p.sib_min_size

    def lock(self, ctx, b, L, H, ms, cap_m, em):
        """Fire a fee-clearing 3-leg lock if one exists. Returns True if orders were sent."""
        p = self.p
        mid_l, mid_h = (L.yb + L.ya) / 2.0, (H.yb + H.ya) / 2.0
        sets = ((1.0, [(b, "Y", b.ya, b.yas, ms), (H, "Y", H.ya, H.yas, mid_h), (L, "N", L.na, L.nas, mid_l)]),
                (2.0, [(b, "N", b.na, b.nas, ms), (L, "Y", L.ya, L.yas, mid_l), (H, "N", H.na, H.nas, mid_h)]))
        for payout, legs in sets:
            if any(px is None or not (0.02 <= px <= 0.98) or not sz for _, _, px, sz, _ in legs):
                continue
            gross = payout - sum(px for _, _, px, _, _ in legs)
            if gross <= p.lock_min:
                continue
            q = min(p.lock_qty, min(math.floor(0.5 * sz) for _, _, _, sz, _ in legs))
            for m, _, px, _, _ in legs:
                q = min(q, math.floor(max(0.0, cap_m - em.get(m.id, 0.0)) / px))
            if q < 1:
                continue
            net = q * gross - sum(ctx.fee(m.id, px, q) for m, _, px, _, _ in legs)
            if net < q * p.lock_min:
                continue
            for m, side, px, _, fair in legs:
                ctx.buy(m.token(side), q, fair=round(min(1.0, max(0.0, fair)), 4), limit=px, tag="lock")
            ctx.log(f"lock {b.id} x{q} net {net / q:.3f}")
            return True
        return False

    def quote(self, ctx, b, ms, no_new, cap_m, cap_s, em, es, want):
        p = self.p
        t = b.tick or 0.01
        subj = ctx.subject(b)
        for side, fair_s in (("Y", ms), ("N", 1.0 - ms)):
            tok, other = b.token(side), b.token("N" if side == "Y" else "Y")
            held, held_o = ctx.pos(tok), ctx.pos(other)
            bid_s, ask_s = b.bid(side), b.ask(side)
            if held >= 1:                                       # offer inventory back at fair + edge
                px = ceil_tick(fair_s + p.edge, t)
                if px < 0.99 and (bid_s is None or px > bid_s + 1e-9):
                    want[(tok, "sell", round(px, 4))] = (int(held), None, p.ttl, "offer")
            if no_new or held_o >= 1 or held >= p.max_pos:
                continue
            px = floor_tick(fair_s - p.edge, t)
            if px < 0.02 or (ask_s is not None and px >= ask_s - 1e-9) or (bid_s is not None and px < bid_s - 1e-9):
                continue
            if fair_s - ctx.cost_per(b.id, px, maker=True) < p.min_edge:
                continue
            room = min(cap_m - em.get(b.id, 0.0), cap_s - es.get(subj, 0.0))
            q = int(min(p.qty, p.max_pos - held, math.floor(max(0.0, room) / px)))
            if q < 1:
                continue
            want[(tok, "buy", round(px, 4))] = (q, round(ms, 4), p.ttl, "quote")
            em[b.id] = em.get(b.id, 0.0) + q * px
            es[subj] = es.get(subj, 0.0) + q * px
    # EVOLVE-BLOCK-END
