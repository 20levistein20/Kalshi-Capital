"""P1 Tail - LONGSHOT-001 mechanism on a disjoint subject set: maker NO on the 3-15c legs of mutually
exclusive bucket events outside weather and macro (awards, rankings, counts, box-office style buckets).

In a mutually exclusive event the YES prices should sum to 1; on Kalshi they usually sum to more, and the
favourite-longshot bias puts that overround mostly in the cheap legs, where lottery-minded takers buy. We
rest NO bids on those legs at a fair that removes the overround AND the longshot premium:
    fair_yes = y * (1 - m) / max(1, S),   S = sum of YES mids over the event's quoted legs
(S < 1 usually means legs missing from our universe or no catch-all, so we never scale UP). The event is
one subject and its worst case is computed exactly: at most one leg wins, so NO on several tails cannot
all lose (fund.subjects.worst_loss through the SDK). Hold to settlement inside 14 days.

Overlap: STRUCTARB-001 (P8) takes whole NO baskets as a taker when the overround clears fees; we only rest
single-leg maker bids and never force a basket. Weather ladders (the calibrated KXHIGH bot), macro series
(LONGSHOT-003), sports (no BDW evidence) and politics (BDW slope not significant) are excluded. So are
crypto and index range brackets (any market with an underlying, categories crypto/finance, KXBTC/KXETH/
KXINX/KXNASDAQ prefixes): many of those events are mutually exclusive, but they are spot-driven, belong to
P3's mandate and sit on the U:<coin>@<close> subject; a slow NO quote there is filled when spot moves in.
Every "weather" category market (not only KXHIGH/KXLOW: P4's mandate) and every KXAAAGAS* gas bucket
(P5's mandate) is out too.

Mutant m1 of P1-01 (parent strategies/p1_tail/p1_bucket_tail_no.py, hash 74f5e9a4efbaef15). One change
inside the EVOLVE-BLOCK: PARAMS min_hours 6.0 -> 30.0, so quotes are pulled (and no new ones posted) 30 h
before the market's expected expiration instead of 6 h. Scope fix (not a strategy change, CRO post-mortem
2026-12-09): KXECONSTAT and KXPCE added to skip_prefixes so the mutant cannot inherit the parent's macro leak. Why: for non-sports events Kalshi sets the expected
expiration several hours to a day AFTER the real-world event, so 6 h before it is not "before the event".
P1-01's whole live book sits on Game Awards category legs (KXGAMEAWARDS series) whose expected expiration is
2026-12-11 15:00 UTC; at 6 h the bot pulls at 09:00 UTC on Dec 11, but winners are announced live on the
evening of Dec 10 US time (about Dec 11 00:00-03:00 UTC). A NO bid is a YES ask: when a longshot is named
winner, takers lift it, so the resting bids fill exactly on the legs that win and not on those that lose.
30 h pulls these quotes around 2026-12-10 09:00 UTC, before any pre-show or main-show announcement
(shifted-clock check on snap 2026-12-09/0540: 39 -> 0 candidates at Dec 10 09:30 UTC, while P1-01 still has
39 at Dec 11 00:30). This is NOT a general announcement guard: the Dec-31-exp Game Awards categories (GOTY etc.)
are decided at the same show and are kept out only by max_days; series whose exp lags the event by days need a
per-series event-time guard, and series whose exp is near the event lose their last 24 h of quoting.
Filled positions are still held to settlement.
"""
import math

from engine.sdk import Strategy, group_by_event, worst_loss


class BucketTailNo(Strategy):
    NAME = "Exclusive-bucket tail NO (m1, 30h pull)"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("Mutually exclusive bucket events are overround and the excess sits in the cheap legs that "
              "lottery-minded takers buy (FLB: buyers at <=10c lose >60%, BDW; single-name YES optimism, Bartlett & "
              "O'Hara). We rest NO bids on 3-15c legs at an overround-normalised, FLB-shaded fair, sized on the "
              "event's exact worst case. Wrong if, after >=300 settled fills over >=40 events, realised YES "
              "frequency is at or above our mean fill YES price (z<0), or cumulative net P&L < -3% of capital.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "skip_prefixes": ["KXHIGH", "KXLOW", "KXFED", "KXCPI", "KXPAYROLLS", "KXU3", "KXGDP", "KXJOBREVISIONS",
                          "KXADP", "KXMVE", "KXBTC", "KXETH", "KXSOL", "KXXRP", "KXDOGE", "KXINX", "KXNASDAQ",
                          "KXAAAGAS", "KXPCE", "KXECONSTAT"],  # KXAAAGAS*/KXPCE*: P5's; KXECONSTAT* = CPI/core-CPI YoY
                                                 # releases (P1-04/P5 macro), the leak the CRO found in P1-01's book
        "skip_cats": ["sports", "politics", "mentions", "crypto", "finance", "weather"],
        "lo": 0.03, "hi": 0.15,
        "flb_m": 0.20, "haircut": 0.005, "min_edge": 0.003,
        "min_legs": 3, "s_max": 1.30,
        "join_max_queue": 300,
        "min_hours": 30.0, "max_days": 14.0,
        "mkt_frac": 0.005, "subj_frac": 0.015,
        "min_qty": 5, "ttl": 4, "max_new": 10,
        "fade_move": 0.03, "fade_n": 600, "freeze_h": 6.0,
    }

    def eligible(self, m):
        s = m.series or ""
        if m.und or m.cat in self.p.skip_cats:
            return False                         # spot-driven brackets are P3's, not ours
        return m.mx == 1 and not s.startswith(tuple(self.p.skip_prefixes))

    def on_tick(self, ctx):
        p, now, mem = self.p, ctx.now, ctx.memory
        frz = {k: v for k, v in (mem.get("frz") or {}).items() if v > now}
        base = mem.get("base") or {}
        events = group_by_event(sorted((m for m in ctx.markets if self.eligible(m)), key=lambda x: x.id))
        # ---- adverse prints / moves on legs we quote: off the event for a while
        for o in ctx.resting:
            m = ctx.get(o.inst)
            if m is None or o.side != "buy":
                continue
            yes_flow = sum(t["n"] for t in ctx.trades(m.id) if t.get("side") == "yes")
            b0 = base.get(m.id)
            if yes_flow >= p.fade_n or (b0 is not None and m.mid is not None and m.mid - b0 >= p.fade_move):
                frz[o.subj] = now + p.freeze_h * 3600.0
        cands = {}
        for ev in sorted(k for k in events if k):
            legs = [m for m in events[ev] if m.yb is not None and m.ya is not None]
            if len(legs) < p.min_legs:
                continue
            S = sum((m.yb + m.ya) / 2.0 for m in legs)
            if S > p.s_max:
                continue                          # too much overround to be a clean exclusive event
            for m in legs:
                subj = ctx.subject(m)
                res = m.exp or m.close
                if subj in frz or res is None or not (p.min_hours * 3600 <= res - now <= p.max_days * 86400):
                    continue
                if m.close is not None and m.close - now < p.min_hours * 3600:
                    continue
                tick = m.tick or 0.01
                L = m.nb if m.nb is not None else round(1.0 - m.ya, 4)
                if (m.nbs or 0) > p.join_max_queue and m.ya - m.yb >= 2 * tick - 1e-9:
                    L = round(L + tick, 4)
                y = 1.0 - L
                if not (p.lo <= y <= p.hi):
                    continue
                fair = max(0.5 * y, y * (1.0 - p.flb_m) / max(1.0, S))
                cost = ctx.cost_per(m.id, L, maker=True)
                edge = 1.0 - fair - cost - p.haircut
                if edge >= p.min_edge:
                    cands[m.token("N")] = (edge, m, L, fair, cost, subj)
        kept = set()
        for o in ctx.resting:
            if o.side != "buy":
                continue
            c = cands.get(o.inst)
            if c is None or o.subj in frz or abs(c[2] - o.limit) > 1e-6:
                ctx.cancel(o.id)
            else:
                kept.add(o.inst)
        # ---- exact worst case per event from our own legs
        legs_by = {}
        mk_cost = {}
        for tok, x in ctx.positions.items():
            c = x.q * x.avg + (x.fee or 0.0)
            legs_by.setdefault(x.subj, []).append((x.mm, tok[-1], x.q, c))
            mk_cost[tok[:-2]] = mk_cost.get(tok[:-2], 0.0) + c
        for o in ctx.resting:
            if o.side == "buy":
                c = o.qty * o.limit + (o.fee_est or 0.0)
                legs_by.setdefault(o.subj, []).append((o.mm, o.inst[-1], o.qty, c))
                mk_cost[o.inst[:-2]] = mk_cost.get(o.inst[:-2], 0.0) + c
        eq = max(0.0, ctx.equity)
        cap_m = min(ctx.limits.market_loss or 0.0, p.mkt_frac * eq)
        cap_s = min(ctx.limits.subject_loss or 0.0, p.subj_frac * eq)
        ranked = sorted(cands.items(), key=lambda kv: (-kv[1][0], kv[0]))
        ctx.watch(*[c[1].id for _, c in ranked[:20]])
        n = 0
        for tok, (edge, m, L, fair, cost, subj) in ranked:
            if tok in kept or n >= p.max_new:
                continue
            have = legs_by.get(subj, [])
            hi = math.floor(min((cap_m - mk_cost.get(m.id, 0.0)) / cost, ctx.cash / cost))
            lo = 0
            mm = {"id": m.id, "event": m.event, "mx": m.mx, "close": m.close}
            while hi - lo > 0:                      # largest q whose exact event worst case fits the cap
                mid_q = (lo + hi + 1) // 2
                if worst_loss(have + [(mm, "N", mid_q, mid_q * cost)]) <= cap_s + 1e-9:
                    lo = mid_q
                else:
                    hi = mid_q - 1
            if lo < p.min_qty:
                continue
            ctx.buy(tok, lo, fair, limit=L, post_only=True, ttl=p.ttl, tag="bucket tail NO")
            base[m.id] = m.mid
            legs_by.setdefault(subj, []).append((mm, "N", lo, lo * cost))
            mk_cost[m.id] = mk_cost.get(m.id, 0.0) + lo * cost
            n += 1
        mem["base"] = {k: v for k, v in base.items() if ctx.get(k) is not None}
        mem["frz"] = frz
    # EVOLVE-BLOCK-END
