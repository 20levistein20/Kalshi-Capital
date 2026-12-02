"""P3 Ranges - LONGSHOT-004 (favourite leg) on the pod's threshold ladders: post-only bids that join the
best bid on the 75-87c favourite side of KXBTCD / KXETHD / KXINXU / KXNASDAQ100U strikes settling in
3 hours to 7 days, with a spot + vol veto for crypto.

Mechanism: Burgi-Deng-Whelan find small positive post-fee returns above 70c and +1.9% for makers buying
at >= 50c; the price-slope (favourite-longshot) coefficient is largest in Crypto (0.058***) and
significant in Financials (0.032***). Capital lock-up and time preference keep traders out of
favourites, so the favourite side is slightly cheap; slightly over-optimistic takers buy the 13-25c
underdog from our resting favourite bid. The logged fair is the idea's own planning net, applied to the
price we pay (a regression slope is not a probability shift, so no slope is added to the mid):
    fair_side = bid x 1.019 - 0.004        (~ +1.1c at an 80c bid; the edge the ledger must confirm)
The mandate's distribution (Coinbase spot, sigma = max(Deribit DVOL, our realized vol), lognormal) is
used only as a VETO (lesson: nowcasts veto, they do not fight the ladder): no bid where the model's
favourite probability is below our bid. No index level feed exists, so index strikes carry no veto.
Rules (from the idea): one entry per market, never add after a fill (no fair model refresh means never
average down), cancel a resting bid when the favourite's mid moves 4c against it, re-peg when the
touch moves up, withdraw 3 h before close (hourly crypto ladders are left to the HFT crowd).
All strikes of one underlying-close are one subject, sized as one bet; hold to settlement (<= 7 days).
Idea: research/ideas/LONGSHOT-004.md (mandated to P1; its crypto/financials gate is P3's book).
"""
import math

from engine.sdk import Strategy, prob_above, realized_vol, strike_prob

FEEDS = {"BTC": ("coinbase_btc", "deribit_dvol_btc"), "ETH": ("coinbase_eth", "deribit_dvol_eth")}
YEAR_S = 365.0 * 86400.0


def feed_val(ctx, name, path, max_age):
    f = ctx.ext.get(name) or {}
    v = f.get("data")
    for k in path:
        v = v.get(k) if isinstance(v, dict) else None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    if v <= 0 or (f.get("ts") is not None and ctx.now - float(f["ts"]) > max_age):
        return None
    return v


def my_exposure(ctx):
    em, es = {}, {}
    for tok, ps in ctx.positions.items():
        c = float(ps.q or 0.0) * float(ps.avg or 0.0)
        em[tok[:-2]] = em.get(tok[:-2], 0.0) + c
        es[ps.subj] = es.get(ps.subj, 0.0) + c
    for o in ctx.resting:
        if o.side == "buy":
            c = float(o.qty) * float(o.limit)
            em[o.inst[:-2]] = em.get(o.inst[:-2], 0.0) + c
            es[o.subj] = es.get(o.subj, 0.0) + c
    return em, es


class LadderFavouriteMaker(Strategy):
    NAME = "Ladder favourite maker"
    POD = "P3"
    CADENCE = "fast"
    THESIS = ("LONGSHOT-004 on P3 ladders. The favourite-longshot slope is steepest in crypto (BDW 0.058) and significant "
              "in financials: capital lock-up keeps buyers out of 75-87c favourites while optimistic takers overpay for the "
              "13-25c side. We join the best bid on the favourite side of KXBTCD/KXETHD/KXINXU/KXNASDAQ100U strikes that "
              "settle in 3h-7d, maker fee 0, one entry per market, cancelled on a 4c adverse move, vetoed where the spot + "
              "vol lognormal disagrees. Counterparty: takers buying the underdog. Wrong if, after 300 settled fills over 50+ "
              "subjects, the realised favourite win rate is below the mean fill price (z < 0), or cumulative net P&L falls "
              "below -$300, or on day 21 net P&L <= 0 with z < +1.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXBTCD", "KXETHD", "KXINXU", "KXNASDAQ100U"],
        "lo": 0.75, "hi": 0.87,
        "fair_mult": 1.019, "fair_off": 0.004,     # honest fair: the idea's planning net on our bid
        "min_hours": 3, "max_days": 7,
        "max_spread": 0.06,
        "veto_margin": 0.0, "vol_floor": 0.2, "spot_max_age": 900, "n_spot": 48,
        "cancel_move": 0.04, "repeg": 0.02,
        "min_edge": 0.008,
        "qty": 30, "mkt_frac": 0.3, "subj_frac": 0.2,
        "max_resting": 12, "max_new": 6, "ttl": 8,
    }

    def on_tick(self, ctx):
        p = self.p
        mem = ctx.memory
        post = mem.get("post") or {}
        done = {k: v for k, v in (mem.get("done") or {}).items() if v > ctx.now}
        models = self.models(ctx, mem)
        resting = self.manage(ctx, post, done, models)
        for tok, ps in ctx.positions.items():
            done[tok[:-2]] = ps.close or ctx.now + 7 * 86400
        fresh = set()
        bad_subj = {ps.subj for ps in ctx.positions.values() if ps.mk is not None and ps.mk <= ps.avg - 0.0999}
        if not ctx.limits.blocked and len(resting) < p.max_resting:
            em, es = my_exposure(ctx)
            cap_m = p.mkt_frac * float(ctx.limits.market_loss or 0.0)
            cap_s = p.subj_frac * float(ctx.limits.subject_loss or 0.0)
            cands = self.candidates(ctx, models, done, resting)
            new = 0
            for edge, mid_id, m, side, px, fair, ms in cands:
                if new >= p.max_new or len(resting) + new >= p.max_resting:
                    break
                subj = ctx.subject(m)
                if subj in bad_subj:
                    continue
                room = min(cap_m - em.get(mid_id, 0.0), cap_s - es.get(subj, 0.0))
                q = int(min(p.qty, math.floor(max(0.0, room) / px)))
                if q < 1:
                    continue
                ctx.buy(m.token(side), q, fair=round(fair, 4), limit=px, post_only=True, ttl=p.ttl, tag="fav-join")
                post[m.token(side)] = round(ms, 4)
                fresh.add(m.token(side))
                em[mid_id] = em.get(mid_id, 0.0) + q * px
                es[subj] = es.get(subj, 0.0) + q * px
                new += 1
        mem["post"] = {k: v for k, v in post.items() if k in resting or k in fresh}
        mem["done"] = done

    def models(self, ctx, mem):
        """{und: (spot, sigma)} from Coinbase and max(DVOL, our realized vol); missing feeds -> absent."""
        p = self.p
        out = {}
        hist = mem.setdefault("spot", {})
        for und in sorted(FEEDS):
            spot = feed_val(ctx, FEEDS[und][0], ("price",), p.spot_max_age)
            dvol = feed_val(ctx, FEEDS[und][1], ("result", "index_price"), 4 * p.spot_max_age)
            if spot is None:
                continue
            s = hist.setdefault(und, [])
            if not s or ctx.now - s[-1][0] >= 110:
                s.append([ctx.now, round(spot, 2)])
                del s[: -p.n_spot]
            rv = realized_vol([tuple(x) for x in s]) if len(s) >= 8 else None
            sig = max(p.vol_floor, (dvol or 0.0) / 100.0, rv or 0.0)
            out[und] = (spot, sig)
        return out

    def model_side(self, ctx, m, side, models):
        """The spot + vol lognormal probability of `side`, or None (no feed, index, no strike)."""
        mdl = models.get(m.und or "")
        if mdl is None:
            return None
        spot, sig = mdl
        t_y = max(0.0, (m.close - ctx.now) / YEAR_S)
        p_yes = strike_prob(m, lambda k: prob_above(spot, k, t_y, sig))
        if p_yes is None:
            return None
        return p_yes if side == "Y" else 1.0 - p_yes

    def manage(self, ctx, post, done, models):
        """Cancel resting bids on adverse moves (Kalshi mid or spot model), near close or when the touch has
        moved up. Returns the tokens still resting."""
        p = self.p
        live = set()
        for o in ctx.resting:
            if o.side != "buy":
                continue
            m = ctx.get(o.inst)
            side = o.inst[-1]
            bid, ask = (m.bid(side), m.ask(side)) if m is not None else (None, None)
            why = None
            if m is None or m.close is None or m.close - ctx.now < p.min_hours * 3600:
                why = "near close"
            elif bid is None or ask is None:
                why = "no book"
            elif o.inst in post and (bid + ask) / 2.0 <= post[o.inst] - p.cancel_move:
                why = "adverse move"
                done[o.inst[:-2]] = m.close               # one entry per market: do not chase it down
            elif bid > o.limit + p.repeg - 1e-9 or bid < p.lo - 0.02:
                why = "re-peg"
            else:
                ms = self.model_side(ctx, m, side, models)
                if ms is not None and ms < o.limit + p.veto_margin:
                    why = "spot moved"
            if why:
                ctx.cancel(o.id)
            else:
                live.add(o.inst)
        return live

    def candidates(self, ctx, models, done, resting):
        p = self.p
        sset = set(p.series)
        lo_t, hi_t = ctx.now + p.min_hours * 3600.0, ctx.now + p.max_days * 86400.0
        out = []
        types = ("greater", "greater_or_equal", "less", "less_or_equal")
        for m in ctx.markets:
            g = m.get
            if g("series") not in sset:
                continue
            yb, ya, close = g("yb"), g("ya"), g("close")
            if yb is None or ya is None or close is None or ya - yb > p.max_spread + 1e-9:
                continue
            # the favourite side's bid: YES bid, or NO bid = 1 - YES ask
            if p.lo <= yb <= p.hi:
                side, bid, ask = "Y", yb, ya
            elif p.lo <= 1.0 - ya <= p.hi:
                side, bid, ask = "N", round(1.0 - ya, 6), round(1.0 - yb, 6)
            else:
                continue
            if not (lo_t <= close <= hi_t) or g("id") in done or (g("strike") or {}).get("type") not in types:
                continue
            tok = m.token(side)
            if tok in resting or ctx.pos(m.token("N" if side == "Y" else "Y")) > 0 or bid >= ask - 1e-9:
                continue
            ms = (bid + ask) / 2.0
            fair_s = min(0.99, bid * p.fair_mult - p.fair_off)
            model_s = self.model_side(ctx, m, side, models)
            if model_s is not None and model_s < bid + p.veto_margin:
                continue
            edge = fair_s - ctx.cost_per(g("id"), bid, maker=True)
            if edge < p.min_edge:
                continue
            fair_yes = fair_s if side == "Y" else 1.0 - fair_s
            out.append((-edge, g("id"), m, side, bid, fair_yes, ms))
        out.sort(key=lambda r: (r[0], r[1], r[3]))
        return [(-r[0],) + r[1:] for r in out]
    # EVOLVE-BLOCK-END
