"""P7 Events: settlement-week wing maker on Rotten Tomatoes score ladders (Research Bazaar idea EVENTS-004,
its settlement-window half; the pre-embargo half is the film-reception forecaster's beat).

A KXRT film ladder ("Tomatometer above N on the Monday after wide release, 10:00 AM ET") changes character in
its last week: reviews are posting, the score is visible on the settlement page, and the strikes near the
score become deep, one-cent books that reprice as each review lands. The strikes a few points away (the
wings) are left to thin, wide quotes - 5 to 12 cents wide - and still print, because takers buy and sell the
whole ladder as the score moves. All strikes are one CDF of one number, so the tight strikes pin every wing
between them: P(above N) is non-increasing in N, and between two tight neighbours a wing's fair is
interpolated linearly in strike on the log-odds scale. This bot rests post-only YES and NO bids inside a
wing's spread at that anchored fair minus an edge, and earns part of the spread the wing takers pay.
Mutant m1 (weekly evolution of P7-02, one change): the entry edge scales with dv, the drop in probability
between the two bracketing anchors, as max(edge, dv_k * dv) with dv_k = 0.25 (the in-window p90 of
|leave-one-out error| / dv in pods/P7/research/2026-12-13-p7-02-loo/report.md); exits are unchanged.

Scope and hygiene:
  * series KXRT exactly (never the per-film KXRT<FILM> series a prefix match also returns);
  * only the settlement window: outcome within max_days and life progress at least min_progress - the
    complement of p7_deadline_ladder_maker, which quotes KXRT only at progress <= 0.5;
  * only wings: spread >= min_spread and strictly between two anchors (spread <= anchor_spread) of the same
    ladder; no extrapolation into a tail; an event whose anchors are not monotone is skipped (fail closed);
  * each known rules text must state the Tomatometer "above" its own strike; strikes are interpolated only
    within a group sharing the same settlement wording (one ladder can carry two wordings), and a ladder
    with a rules text that contradicts its strike is skipped;
  * quotes are pulled min_hours before the outcome (the score is final by then), after a sweep print, or when
    the anchored fair jumps; resting buys are cancelled the moment either side of a book disappears;
  * never quotes against its own inventory; works inventory out with post-only sells at fair + exit_edge and
    holds the rest to settlement (at most max_days away); the budget is per bot, per market and per subject.
"""
import math
import re

from engine.sdk import Strategy

TAIL = re.compile(r"^(\d+(?:\.\d+)?)$")
ABOVE = re.compile(r"tomatometer score of above (\d+(?:\.\d+)?)", re.I)


def logit(p):
    p = min(0.995, max(0.005, p))
    return math.log(p / (1.0 - p))


def expit(x):
    return 1.0 / (1.0 + math.exp(-x))


class RtWingMaker(Strategy):
    NAME = "RT wing maker m1 (dv-scaled edge)"
    POD = "P7"
    CADENCE = "fast"
    THESIS = ("EVENTS-004, settlement window. In a Rotten Tomatoes ladder's last week the strikes near the visible "
              "score are 1c-wide and deep while the wings a few points away stay 5-12c wide and still print. All "
              "strikes are one CDF, so the tight neighbours pin each wing: we interpolate its fair between them on "
              "the log-odds scale and rest post-only YES and NO bids inside the wing's spread. The other side is the "
              "wing taker who crosses a wide spread instead of trading the tight strike next door. Mutant m1 requires "
              "an entry edge of max(edge, 0.25 x dv), dv the probability drop between the two anchors, because the "
              "interpolation error grows with dv (P7-02 leave-one-out test). Wrong if, after 60 "
              "maker fills, the average fill is not at least 1c better than the anchored fair 30 minutes later "
              "(the wing quote was stale, not wide), or net P&L after 30 days or 6 settled films is below 0.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "max_anchor_gap": 10.0,
        "series": ["KXRT"],
        "max_days": 7,
        "min_progress": 0.5,
        "min_hours": 6,
        "anchor_spread": 0.05,
        "min_spread": 0.06,
        "edge": 0.02,
        "dv_k": 0.25,
        "exit_edge": 0.02,
        "min_px": 0.04,
        "max_px": 0.96,
        "qty": 40,
        "min_qty": 5,
        "bot_frac": 0.04,
        "mkt_share": 0.5,
        "subj_share": 0.3,
        "max_wings": 8,
        "sweep_n": 500,
        "jump": 0.05,
        "cool_s": 1800,
        "ttl": 2,
    }

    def strike_of(self, m):
        s = m.strike or {}
        if s.get("type") == "greater" and s.get("floor") is not None:
            return float(s["floor"])
        if s.get("type"):
            return None                       # not an "above N" strike: never guess
        g = TAIL.match((m.id or "").split("-")[-1])
        return float(g.group(1)) if g else None

    def rules_groups(self, ctx, legs):
        """Split one film's strikes by settlement wording: each strike's rules must say 'Tomatometer score of
        above <its strike>'; strikes whose wording after the number differs are separate CDFs. None if any
        known rules text contradicts its strike (fail closed)."""
        groups = {}
        for k, m in legs:
            text = ctx.rules(m.id) or ""
            tail = ""
            if text:
                g = ABOVE.search(text)
                if not g or abs(float(g.group(1)) - k) > 1e-9:
                    return None
                tail = " ".join(text[g.end():].lower().split())
            groups.setdefault(tail, []).append((k, m))
        return [groups[t] for t in sorted(groups)]

    def wing_fairs(self, ctx, legs):
        """{market id: (fair, lo anchor, hi anchor, dv)} for the wings of one film's ladder."""
        pts = []
        for m in legs:
            if m.yb is None or m.ya is None:
                continue
            k = self.strike_of(m)
            if k is not None:
                pts.append((k, m))
        pts.sort(key=lambda t: (t[0], t[1].id))
        if len({k for k, _ in pts}) != len(pts):
            return {}
        groups = self.rules_groups(ctx, pts)
        out = {}
        for grp in groups or []:
            out.update(self.group_fairs(grp))
        return out

    def group_fairs(self, pts):
        p = self.p
        if len(pts) < 3:
            return {}
        anchors = [(k, m.mid) for k, m in pts if m.spread <= p.anchor_spread + 1e-9 and 0.0 < m.mid < 1.0]
        if len(anchors) < 2:
            return {}
        for (k1, v1), (k2, v2) in zip(anchors, anchors[1:]):
            if v2 > v1 + 1e-9:
                return {}                     # anchors not monotone: the ladder is being swept, stay out
        out = {}
        for k, m in pts:
            if m.spread < p.min_spread - 1e-9:
                continue
            lo = [a for a in anchors if a[0] < k]
            hi = [a for a in anchors if a[0] > k]
            if not lo or not hi:
                continue                      # interpolate only, never extrapolate into a tail
            (k1, v1), (k2, v2) = lo[-1], hi[0]
            if k2 - k1 > p.max_anchor_gap + 1e-9:
                continue                      # anchors too far apart for a straight log-odds line
            w = (k - k1) / (k2 - k1)
            f = expit((1.0 - w) * logit(v1) + w * logit(v2))
            f = min(v1, max(v2, f))           # monotone bound from the two anchors
            out[m.id] = (round(f, 4), k1, k2, round(v1 - v2, 4))
        return out

    def horizon(self, m):
        c, e = m.close, m.get("exp")
        return min(c, e) if (c and e) else (e or c)

    def in_window(self, m, now):
        hz = self.horizon(m)
        if hz is None or m.open is None or hz <= m.open:
            return False
        left = hz - now
        prog = (now - m.open) / (hz - m.open)
        return prog >= self.p.min_progress and self.p.min_hours * 3600.0 <= left <= self.p.max_days * 86400.0

    def on_tick(self, ctx):
        p, now, mem = self.p, ctx.now, ctx.memory
        cool = {k: v for k, v in (mem.get("cool") or {}).items() if v > now}
        prev_fair = mem.get("fair") or {}
        lim = ctx.limits
        blocked = bool(lim.blocked)
        mkt_cap = float(lim.market_loss or 0.0) * p.mkt_share
        subj_cap = float(lim.subject_loss or 0.0) * p.subj_share
        budget = max(0.0, ctx.equity) * p.bot_frac

        wanted = set(p.series)
        by_event = {}
        for m in ctx.series(*tuple(p.series)):
            if m.series in wanted and not m.mx and self.in_window(m, now):
                by_event.setdefault(m.event, []).append(m)
        fairs = {}
        for ev in sorted(by_event):
            fairs.update(self.wing_fairs(ctx, by_event[ev]))

        # exposure in dollars at risk: positions plus resting buys
        risk_m, risk_s, risk_bot = {}, {}, 0.0
        for tok, pos in sorted(ctx.positions.items()):
            mk = ctx.get(tok[:-2])
            sj = ctx.subject(mk) if mk is not None else pos.subj
            usd = pos.q * pos.avg
            risk_m[tok[:-2]] = risk_m.get(tok[:-2], 0.0) + usd
            risk_s[sj] = risk_s.get(sj, 0.0) + usd
            risk_bot += usd
        for o in ctx.resting:
            if o.side == "buy":
                usd = o.qty * o.limit
                risk_m[o.inst[:-2]] = risk_m.get(o.inst[:-2], 0.0) + usd
                risk_s[o.subj] = risk_s.get(o.subj, 0.0) + usd
                risk_bot += usd

        ranked = sorted(fairs, key=lambda i: (-(ctx.get(i).vol24 or 0.0), i))
        quote_ids = ranked[: p.max_wings]
        if quote_ids:
            ctx.watch(*quote_ids)

        # adverse selection: a sweep print or an anchored-fair jump pulls the quotes for cool_s
        for mid_id in quote_ids:
            n = sum(t.get("n") or 0 for t in ctx.trades(mid_id))
            old = prev_fair.get(mid_id)
            if n >= p.sweep_n or (old is not None and abs(fairs[mid_id][0] - old) >= p.jump):
                if mid_id not in cool:
                    ctx.log(f"fade {mid_id[2:]}: prints {n:.0f}, fair {old} -> {fairs[mid_id][0]:.3f}")
                cool[mid_id] = now + p.cool_s

        scope = sorted(set(quote_ids) | {t[:-2] for t in ctx.positions} | {o.inst[:-2] for o in ctx.resting})
        orders = list(ctx.resting)
        for mid_id in scope:
            m = ctx.get(mid_id)
            mine = [o for o in orders if o.inst[:-2] == mid_id]
            if m is None or m.yb is None or m.ya is None or m.nb is None or m.na is None:
                for o in mine:
                    if o.side == "buy":
                        ctx.cancel(o.id)          # a book side vanished: never leave bids behind
                continue
            tick = m.tick or 0.01
            hz = self.horizon(m)
            live = hz is not None and hz - now >= p.min_hours * 3600.0
            f = fairs[mid_id][0] if mid_id in fairs else None
            plan = []
            if f is not None and not (m.yb is not None and m.ya is not None and m.yb < f < m.ya):
                f = None                      # fair outside the wing's own spread: the book disagrees, no quote
            if live and f is not None and mid_id not in cool:
                qy, qn = ctx.pos(m.token("Y")), ctx.pos(m.token("N"))
                for side, held, fs, bid in (("Y", qy, f, m.yb), ("N", qn, 1.0 - f, m.nb)):
                    if held >= 1:
                        px = max(self.ceil_tick(fs + p.exit_edge, tick), round(bid + tick, 6))
                        if px < 1.0:
                            plan.append((m.token(side), "sell", px, int(held)))
                if mid_id in quote_ids and not blocked:
                    sj = ctx.subject(m)
                    room = min(mkt_cap, budget) - risk_m.get(mid_id, 0.0)
                    room = min(room, subj_cap - risk_s.get(sj, 0.0), budget - risk_bot)
                    e = max(p.edge, p.dv_k * fairs[mid_id][3])   # m1: required entry edge scales with dv
                    for side, fs, bid, ask, against in (("Y", f, m.yb, m.ya, qn), ("N", 1.0 - f, m.nb, m.na, qy)):
                        if against >= 1:
                            continue              # never quote against our own inventory
                        px = min(self.floor_tick(fs - e, tick), round(ask - tick, 6))
                        if px < bid - 1e-9 or px < p.min_px or px > p.max_px:
                            continue
                        if fs - ctx.cost_per(mid_id, px, maker=True) < e - 1e-9:
                            continue              # exact maker fee (0 on KXRT today) must leave the edge
                        same = [o for o in mine if o.inst == m.token(side) and o.side == "buy"
                                and abs(o.limit - px) < 1e-9]
                        if same:
                            plan.append((m.token(side), "buy", px, int(same[0].qty)))
                            continue
                        freed = sum(o.qty * o.limit for o in mine if o.inst == m.token(side) and o.side == "buy")
                        q = int(min(p.qty, max(0.0, room + freed) / px))
                        if q >= p.min_qty:
                            plan.append((m.token(side), "buy", px, q))
                            room -= q * px
                            risk_bot += q * px - freed
            keep = set()
            for tok, side, px, q in plan:
                hit = [o for o in mine if o.inst == tok and o.side == side and abs(o.limit - px) < 1e-9]
                if hit:
                    keep.add(hit[0].id)
                elif side == "buy":
                    ctx.buy(tok, q, f, limit=px, post_only=True, ttl=p.ttl, tag="wing quote")
                else:
                    ctx.sell(tok, q, limit=px, post_only=True, ttl=p.ttl, tag="wing exit", fair=f)
            for o in mine:
                if o.id not in keep:
                    ctx.cancel(o.id)
        mem["cool"] = cool
        mem["fair"] = {k: v[0] for k, v in sorted(fairs.items())}

    def ceil_tick(self, x, tick):
        return round(math.ceil(x / tick - 1e-9) * tick, 6)

    def floor_tick(self, x, tick):
        return round(math.floor(x / tick + 1e-9) * tick, 6)
    # EVOLVE-BLOCK-END
