"""P1 Tail - LONGSHOT-004: post-only bids on 75-87c favourites settling within 7 days, only in categories
with a significant favourite-longshot slope.

The "favourites only where evidence shows positive returns after fees" clause of the P1 mandate. BDW find
small positive post-fee returns above 70c and makers buying at >=50c earn +1.9% including commission; the
mirror image of the longshot bias is that the underdog side (13-25c) is bought by slightly optimistic
takers, leaving the favourite cheap. We join the best bid on the favourite side (YES or NO, whichever is
75-87c), once per market, and hold to settlement inside 7 days (short horizons keep the capital-lockup
cost that deters favourite buyers low for us).

Scope choices inside the idea: categories economics / finance / other (BDW Table 8 significant). Weather
ladders are left to the single calibrated KXHIGH bot (lead's instruction), and markets on a crypto/index
underlying are left to the separate model-gated crypto favourite bot, so the two favourite legs do not
stack on one subject. Politics, entertainment, mentions and sports are excluded (no significant slope or
not in BDW's sample). Never averages down: a 4c move against a resting bid cancels it and closes the
market to this bot.
"""
import math

from engine.sdk import Strategy, kelly_binary

_CAT_BY_PREFIX = (("KXFED", "economics"), ("KXCPI", "economics"), ("KXGDP", "economics"), ("KXPAYROLL", "economics"),
                  ("KXU3", "economics"), ("KXPCE", "economics"), ("KXAAAGAS", "economics"), ("KXWTI", "finance"),
                  ("KXGOLD", "finance"), ("KXUSD", "finance"), ("KXEUR", "finance"), ("KXTNOTE", "finance"))


class FavouriteMaker(Strategy):
    NAME = "Short-dated favourite maker"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("Favourite-longshot mirror: optimistic takers overpay the 13-25c underdog side, so the 75-87c favourite "
              "earns small positive returns after fees (BDW: >70c positive, makers >=50c +1.9% incl. commission) in "
              "economics/finance/other markets. We join the favourite's best bid as maker, once per market, "
              "settling within 7 days. Wrong if, after >=300 settled fills across >=50 subjects, realised win rate "
              "is below mean fill price (z<0), or cumulative net P&L < -3% of capital, or on day 21 P&L<=0 and z<1.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "cats": ["economics", "finance", "other"],
        "skip_prefixes": ["KXHIGH", "KXLOW"],
        "lo": 0.75, "hi": 0.87,
        "ret": 0.019,                       # BDW maker return at >=50c, incl. commission
        "haircut": 0.004, "min_edge": 0.003,
        "max_days": 7.0, "min_hours": 2.0,
        "cancel_move": 0.04,
        "mkt_frac": 0.005, "subj_frac": 0.015, "kelly": 0.25,
        "min_qty": 5, "ttl": 4, "max_new": 8, "max_spread": 0.06,
    }

    def category(self, m):
        if m.cat:
            return m.cat
        s = m.series or ""
        for pre, c in _CAT_BY_PREFIX:
            if s.startswith(pre):
                return c
        return None

    def on_tick(self, ctx):
        p, now, mem = self.p, ctx.now, ctx.memory
        done = mem.setdefault("done", {})          # market id -> close: one entry per market
        ref = mem.setdefault("ref", {})            # token -> favourite-side mid when posted
        held_mk = {t[:-2] for t in ctx.positions}
        for mid in held_mk:
            done.setdefault(mid, (ctx.get(mid) or {}).get("close") or now + 7 * 86400)
        # ---- resting bids: cancel on a 4c move against the favourite (and never come back)
        live = {}
        for o in ctx.resting:
            if o.side != "buy":
                continue
            m = ctx.get(o.inst)
            side = o.inst[-1]
            if m is None:
                continue
            b, a = m.bid(side), m.ask(side)
            mid_s = (b + a) / 2.0 if b is not None and a is not None else b
            r = ref.get(o.inst)
            if mid_s is None or (r is not None and r - mid_s >= p.cancel_move):
                ctx.cancel(o.id)
                done[m.id] = m.close or now
                ctx.log(f"cancel {m.id}: favourite moved against us")
                continue
            live[o.inst] = o
        # ---- candidates
        picks = []
        for m in sorted(ctx.markets, key=lambda x: x.id):
            if m.id in done or m.und or (m.series or "").startswith(tuple(p.skip_prefixes)):
                continue
            if self.category(m) not in p.cats:
                continue
            res = m.exp or m.close
            if res is None or not (p.min_hours * 3600.0 <= res - now <= p.max_days * 86400.0):
                continue
            if m.close is not None and m.close - now < p.min_hours * 3600.0:
                continue
            for side in ("Y", "N"):
                b, a = m.bid(side), m.ask(side)
                if b is None or a is None or not (p.lo <= b <= p.hi) or a - b > p.max_spread or a <= b:
                    continue
                mid_s = (a + b) / 2.0
                fair_s = min(0.99, mid_s * (1.0 + p.ret))
                cost = ctx.cost_per(m.id, b, maker=True)
                edge = fair_s - cost - p.haircut
                if edge >= p.min_edge:
                    picks.append((edge, m.token(side), m, b, fair_s, cost, mid_s))
        picks.sort(key=lambda x: (-x[0], x[1]))
        best = {}
        for pk in picks:
            best.setdefault(pk[1], pk)
        for tok, o in list(live.items()):
            pk = best.get(tok)
            if pk is None or abs(pk[3] - o.limit) > 1e-6:
                ctx.cancel(o.id)                    # bid moved inside the band: re-join at the new bid
                live.pop(tok)
        # ---- budgets
        spent_s, spent_m = {}, {}
        for tok, x in ctx.positions.items():
            spent_s[x.subj] = spent_s.get(x.subj, 0.0) + x.q * x.avg + (x.fee or 0.0)
            spent_m[tok[:-2]] = spent_m.get(tok[:-2], 0.0) + x.q * x.avg + (x.fee or 0.0)
        for o in live.values():
            spent_s[o.subj] = spent_s.get(o.subj, 0.0) + o.qty * o.limit + (o.fee_est or 0.0)
            spent_m[o.inst[:-2]] = spent_m.get(o.inst[:-2], 0.0) + o.qty * o.limit + (o.fee_est or 0.0)
        eq = max(0.0, ctx.equity)
        cap_m = min(ctx.limits.market_loss or 0.0, p.mkt_frac * eq)
        cap_s = min(ctx.limits.subject_loss or 0.0, p.subj_frac * eq)
        ctx.watch(*[pk[2].id for pk in picks[:20]])
        n = 0
        for edge, tok, m, b, fair_s, cost, mid_s in picks:
            if tok in live or n >= p.max_new or m.id in held_mk:
                continue
            other = tok[:-1] + ("N" if tok.endswith("Y") else "Y")
            if other in live:
                continue
            subj = ctx.subject(m)
            room = min(cap_m - spent_m.get(m.id, 0.0), cap_s - spent_s.get(subj, 0.0))
            k = kelly_binary(fair_s, cost) * p.kelly * eq / cost
            q = math.floor(min(room / cost, k, ctx.cash / cost))
            if q < p.min_qty:
                continue
            fair_yes = fair_s if tok.endswith("Y") else 1.0 - fair_s
            ctx.buy(tok, q, fair_yes, limit=b, post_only=True, ttl=p.ttl, tag="favourite maker")
            ref.setdefault(tok, mid_s)
            live[tok] = None
            spent_s[subj] = spent_s.get(subj, 0.0) + q * cost
            spent_m[m.id] = spent_m.get(m.id, 0.0) + q * cost
            n += 1
        mem["done"] = {k: v for k, v in done.items() if v and v > now}
        mem["ref"] = {k: v for k, v in ref.items() if k[:-2] not in mem["done"] or k in live}
    # EVOLVE-BLOCK-END
