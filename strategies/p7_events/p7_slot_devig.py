"""P7 Events: K-slot designation de-vig (Research Bazaar idea EVENTS-002, its rules-parsing mechanism;
selection gate from EVENTS-003).

Multi-candidate culture designations are priced leg by leg by fans and name-recognition buyers, but
their rules cap how many legs can resolve YES: one Word of the Year, one Game of the Year, one Grammy or
Golden Globe winner per category (K = 1); exactly five Oscar nominees for Director or Actress, ten for
Best Picture, six Golden Globe film nominees (K = 5 / 10 / 6, the slot count read from each series'
rules). Then the sum of P(YES) over the listed legs is at most K. When the YES mids of an event add up to
more than K, the YES side is collectively overpriced (on 2026-12-01 the 27 Oscar Best Director legs
summed to about 5.4 for 5 slots). We remove the excess with the power method (fair_i = mid_i ** k, k >= 1
solved so that the fairs sum to K), which takes more off the longshots, as the favourite-longshot
literature says it should, and buy NO on legs whose NO price is below 1 - fair net of fees: as a taker
when the edge clears fee + buffer, else as a post-only NO bid inside the spread.

Hygiene (EVENTS-003 gate): only events whose outcome time (Kalshi's expected_expiration when present)
is >= min_hours away (no trading into announcement leaks) and whose legs are early in life
(progress <= max_progress); legs with mid in [mid_lo, mid_hi]; one event = one subject, capped; no
adding to a leg 8c+ against us. Positions resolving within hold_days are held to settlement; longer ones
are worked out with a post-only sell at the de-vigged fair. Non-exhaustive fields are fine: unlisted
candidates only lower the true sum, so the test Sum > K is conservative. Strategies cannot read the P7
forecasters' files, so this bot uses only market structure.
"""
import math

from engine.sdk import Strategy, kelly_binary


class SlotDevig(Strategy):
    NAME = "K-slot designation de-vig"
    POD = "P7"
    CADENCE = "slow"
    THESIS = ("EVENTS-002: in culture designations at most K legs can win (1 Word/Game of the Year or award "
              "winner, 5 Oscar nominees per category, 10 for Best Picture). Fans and name-recognition takers buy "
              "YES leg by leg, so the YES mids of an event can sum past K. They are on the other side: we de-vig "
              "the field with the power method and buy NO where its price is under 1 - fair net of fees. Wrong if, "
              "after 40 settled NO legs, the realised NO win rate is not above the average NO price paid plus "
              "fees, or edge at fill vs outcome is below +1c per contract.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "slots": {"KXWORDOFTHEYEAR": 1, "KXGAMEAWARDS": 1, "KXGRAMAOTY": 1, "KXGRAMMY": 1, "KXGGWINNER": 1,
                  "KXGGNOM": 6, "KXOSCARNOMPIC": 10, "KXOSCARNOMDIR": 5, "KXOSCARNOMACTR": 5,
                  "KXOSCARNOMSUPACTO": 5, "KXOSCARNOMSBANIMATEDF": 5, "KXOSCARNOMDOCU": 5,
                  "KXOSCARNOMINTERFILM": 5, "KXOSCARNOMCIN": 5, "KXSIMAWARD": 1},
        "min_legs": 3,
        "min_over": 0.02,
        "mid_lo": 0.10,
        "mid_hi": 0.85,
        "taker_edge": 0.025,
        "maker_edge": 0.03,
        "max_progress": 0.6,
        "min_hours": 72,
        "hold_days": 14,
        "kelly": 0.25,
        "bot_frac": 0.04,
        "mkt_share": 0.5,
        "subj_share": 0.4,
        "min_qty": 5,
        "max_new": 4,
        "no_add_drop": 0.08,
        "ttl": 2,
    }

    def est(self, m):
        if m.yb is not None and m.ya is not None:
            return m.mid
        if m.ya is not None:
            return m.ya / 2.0
        return m.yb

    def devig(self, legs, k_slots):
        """{market id: fair YES} if the field is overround for k_slots winners, else {}."""
        pts = [(m.id, self.est(m)) for m in legs]
        pts = [(i, min(0.995, max(0.0, e))) for i, e in pts if e is not None]
        if len(pts) < self.p.min_legs:
            return {}
        total = sum(e for _, e in pts)
        if total <= k_slots * (1.0 + self.p.min_over):
            return {}
        lo, hi = 1.0, 8.0
        if sum(e ** hi for _, e in pts) > k_slots:
            return {}
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            if sum(e ** mid for _, e in pts) > k_slots:
                lo = mid
            else:
                hi = mid
        return {i: e ** hi for i, e in pts}

    def horizon(self, m):
        c, e = m.close, m.get("exp")
        return min(c, e) if (c and e) else (e or c)

    def on_tick(self, ctx):
        p, now = self.p, ctx.now
        lim = ctx.limits
        slots = p.slots or {}
        mkt_cap = float(lim.market_loss or 0.0) * p.mkt_share
        subj_cap = float(lim.subject_loss or 0.0) * p.subj_share
        budget = max(0.0, ctx.equity) * p.bot_frac

        events = {}
        for m in sorted(ctx.series(*tuple(sorted(slots))), key=lambda x: x.id):
            if m.series in slots:
                events.setdefault(m.event, []).append(m)
        fairs, ks = {}, {}
        for ev in sorted(events):
            legs = events[ev]
            k = 1 if any(m.mx for m in legs) else int(slots[legs[0].series])
            f = self.devig(legs, k)
            if f:
                fairs.update(f)
                ks[ev] = (k, round(sum(self.est(m) or 0.0 for m in legs), 3))

        exp_m, exp_s = {}, {}
        for tok, pos in sorted(ctx.positions.items()):
            mk = ctx.get(tok[:-2])
            sj = ctx.subject(mk) if mk is not None else pos.subj
            exp_m[tok[:-2]] = exp_m.get(tok[:-2], 0.0) + pos.q * pos.avg
            exp_s[sj] = exp_s.get(sj, 0.0) + pos.q * pos.avg
        for o in ctx.resting:
            if o.side == "buy":
                exp_m[o.inst[:-2]] = exp_m.get(o.inst[:-2], 0.0) + o.qty * o.limit
                exp_s[o.subj] = exp_s.get(o.subj, 0.0) + o.qty * o.limit
        resting = list(ctx.resting)

        # ---- exits: hold what settles soon; work longer-dated NO out at the de-vigged fair
        for tok, pos in sorted(ctx.positions.items()):
            m = ctx.get(tok[:-2])
            if m is None or m.yb is None or m.ya is None or pos.q < 1:
                continue
            hz = self.horizon(m)
            if hz is not None and hz - now <= p.hold_days * 86400.0:
                continue
            side = tok[-1]
            fy = fairs.get(m.id, m.mid)
            fs = fy if side == "Y" else 1.0 - fy
            tick = m.tick or 0.01
            px = max(math.ceil(fs / tick - 1e-9) * tick, m.bid(side) + tick)
            px = round(px, 6)
            olds = [o for o in resting if o.inst == tok and o.side == "sell"]
            if olds and abs(olds[0].limit - px) < 1e-9:
                continue
            for o in olds:
                ctx.cancel(o.id)
            if px < 1.0:
                ctx.sell(tok, int(pos.q), limit=px, post_only=True, ttl=p.ttl, tag="devig exit", fair=fy)

        # ---- entries: NO on de-vigged legs, early in life, uncertain, far from the announcement
        cands = []
        for mid_id in sorted(fairs):
            m = ctx.get(mid_id)
            if m is None or m.yb is None or m.ya is None or m.na is None or m.nb is None:
                continue
            hz = self.horizon(m)
            if hz is None or (hz - now) / 3600.0 < p.min_hours:
                continue
            if m.open is not None and hz > m.open and (now - m.open) / (hz - m.open) > p.max_progress:
                continue
            if not (p.mid_lo <= m.mid <= p.mid_hi):
                continue
            fno = 1.0 - fairs[mid_id]
            cost = ctx.cost_per(mid_id, m.na)
            cands.append((-(fno - cost), mid_id, fno, cost))
        cands.sort()
        if lim.blocked:
            cands = []
        opened = 0
        for neg, mid_id, fno, cost in cands:
            if opened >= p.max_new:
                break
            m = ctx.get(mid_id)
            tok = m.token("N")
            tick = m.tick or 0.01
            if ctx.pos(m.token("Y")) >= 1:
                continue
            held = ctx.positions.get(tok)
            if held is not None and m.nb < held.avg - p.no_add_drop:
                continue
            sj = ctx.subject(m)
            olds = [o for o in resting if o.inst == tok and o.side == "buy"]
            room = min(mkt_cap, budget) - exp_m.get(mid_id, 0.0) + sum(o.qty * o.limit for o in olds)
            room = min(room, subj_cap - exp_s.get(sj, 0.0) + sum(o.qty * o.limit for o in olds))
            fy = 1.0 - fno
            if fno - cost >= p.taker_edge:
                stake = min(room, kelly_binary(fno, cost) * p.kelly * max(0.0, ctx.equity))
                q = int(max(0.0, stake) / cost)
                if q >= p.min_qty:
                    for o in olds:
                        ctx.cancel(o.id)
                    ctx.buy(tok, q, fy, limit=m.na, tag="devig take")
                    exp_s[sj] = exp_s.get(sj, 0.0) + q * cost
                    opened += 1
                    ev = m.event
                    ctx.log(f"take NO {mid_id[2:]} fair {fy:.3f} ask {1 - m.na:.2f} K,sum={ks.get(ev)}")
                continue
            px = round(min(math.floor((fno - p.maker_edge) / tick + 1e-9) * tick, m.na - tick), 6)
            if px < m.nb - 1e-9 or px < 0.02 or fno - ctx.cost_per(mid_id, px, maker=True) < p.maker_edge - 1e-9:
                for o in olds:
                    ctx.cancel(o.id)
                continue
            if olds and abs(olds[0].limit - px) < 1e-9:
                continue
            for o in olds:
                ctx.cancel(o.id)
            stake = min(room, kelly_binary(fno, px) * p.kelly * max(0.0, ctx.equity))
            q = int(max(0.0, stake) / px)
            if q >= p.min_qty:
                ctx.buy(tok, q, fy, limit=px, post_only=True, ttl=p.ttl, tag="devig quote")
                exp_s[sj] = exp_s.get(sj, 0.0) + q * px
                opened += 1
        # drop stale NO bids on legs that left the candidate set
        live = {c[1] for c in cands}
        for o in resting:
            if o.side == "buy" and o.inst[:-2] not in live and o.tag == "devig quote":
                ctx.cancel(o.id)
    # EVOLVE-BLOCK-END
