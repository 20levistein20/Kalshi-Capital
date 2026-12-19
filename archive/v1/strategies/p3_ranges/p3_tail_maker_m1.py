"""P3 Ranges - LONGSHOT-001 mechanism on crypto and index bracket ladders: maker-side NO on the 3-12c
tail buckets of KXBTC / KXETH / KXINX / KXNASDAQ100 events settling in 4 hours to 7 days.

Buyers of contracts at 10c or less lose over 60% on average (Burgi-Deng-Whelan); the
favourite-longshot slope is significant in Crypto and Financials, and the kalshi-crypto-index skill's
fee-inclusive test found the index longshot-sell at +1.7% taker / +9% maker (n ~ 50, weak). A resting
NO bid at 88-97c on an outer bucket is filled only when a taker lifts the YES ask it creates, so we
trade only against the population that loses most, and we earn the spread instead of paying the fee.
This is not a forecast; the mandate's distribution is a 'do not quote' filter, as NWS is in the
weather original:
  * the bucket must be a TAIL of Kalshi's own ladder: the YES-mid mass from the bucket outward is at
    most 20% of the ladder (works for index ladders, which have no level feed). Every bucket with a
    quote counts in that mass: a one-sided bucket counts ya/2 (ask only) or yb (bid only), so a
    central bucket of a partly quoted ladder is never mistaken for a tail;
  * for BTC/ETH, a Coinbase spot + lognormal with sigma = max(Deribit DVOL, our realized vol, 20%)
    must put the bucket at least 1 sd away and must not price it above our bias-adjusted fair.
Fair P(YES) = max(y (1 - m), model), y = YES ask, m = 0.25 (the idea's planning overpricing).
Queue (idea rule 4): join the NO bid at 1 - y when its displayed size <= 300, else improve one tick if
the YES price stays >= 3c; 1-2c tails are excluded. One entry per market; resting bids are withdrawn
4 h before close (late flow is informed) and faded when YES prints or quotes rise 3c through our
entry. All buckets of one underlying-close are one subject; worst case is computed over the mutually
exclusive outcomes, so NO on both tails cannot lose twice. Held to settlement (<= 7 days).
Idea: research/ideas/LONGSHOT-001.md (mandated to P1 for weather; the mechanism is ported here).

m1 (W51 evolution of P3-06, pre-registered 2026-12-11 in pods/P3/decisions.jsonl): ONE change - the spot/vol
veto fails CLOSED. A BTC/ETH bucket is skipped when its model is unavailable (stale or failed Coinbase feed),
instead of being quoted on the ladder-tail check alone (research/notes/p3-failopen-audit.md; LESSONS P6-04).
Index buckets (no feed) are unchanged. The skip count is logged each tick it is non-zero.
"""
import math

from engine.sdk import Strategy, prob_above, realized_vol, strike_prob

FEEDS = {"BTC": ("coinbase_btc", "deribit_dvol_btc"), "ETH": ("coinbase_eth", "deribit_dvol_eth")}
YEAR_S = 365.0 * 86400.0


def ext_num(ctx, name, path, max_age):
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


def centre(m):
    s = m.strike or {}
    t, lo, hi = s.get("type"), s.get("floor"), s.get("cap")
    if t == "between" and lo is not None and hi is not None:
        return (float(lo) + float(hi)) / 2.0
    if t in ("less", "less_or_equal") and hi is not None:
        return float(hi) - 1e-6
    if t in ("greater", "greater_or_equal") and lo is not None:
        return float(lo) + 1e-6
    return None


class BracketTailMaker(Strategy):
    NAME = "Bracket tail NO maker"
    POD = "P3"
    CADENCE = "fast"
    THESIS = ("LONGSHOT-001 mechanism on P3 brackets. Takers buying 3-12c lottery tails of KXBTC/KXETH/KXINX/KXNASDAQ100 "
              "ladders win less often than the price implies (BDW: buyers at <=10c lose over 60%; the slope is significant "
              "in crypto and financials). We rest NO bids at 88-97c on outer buckets that are tails of Kalshi's own ladder "
              "and of a spot + max(DVOL, realized) lognormal, so we fill only when a longshot taker lifts the YES ask, and we "
              "earn the spread with maker fee 0. Wrong if, after 400 settled fills over 60+ subjects, the realised YES "
              "frequency is at or above the price we sold at (z < 0), or net P&L is below zero after 21 days.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXBTC", "KXETH", "KXINX", "KXNASDAQ100"],
        "y_lo": 0.03, "y_hi": 0.12,
        "m": 0.25,                       # planning overpricing of taker-bought tails
        "min_hours": 4, "max_days": 7,
        "tail_mass": 0.20,
        "min_sd": 1.0, "vol_floor": 0.2, "spot_max_age": 900, "n_spot": 48,
        "join_max_size": 300,
        "min_edge": 0.004,
        "fade_up": 0.03,
        "qty": 50, "mkt_frac": 0.3, "subj_frac": 0.2,
        "max_resting": 16, "max_new": 8, "ttl": 16,
    }

    def on_tick(self, ctx):
        p = self.p
        mem = ctx.memory
        post = mem.get("post") or {}
        done = {k: v for k, v in (mem.get("done") or {}).items() if v > ctx.now}
        models = self.models(ctx, mem)
        live = self.manage(ctx, post, done)
        for tok, ps in ctx.positions.items():
            done[tok[:-2]] = ps.close or ctx.now + 7 * 86400
        fresh = {}
        bad_subj = {ps.subj for ps in ctx.positions.values() if ps.mk is not None and ps.mk <= ps.avg - 0.0999}
        if not ctx.limits.blocked and len(live) < p.max_resting:
            cap_m = p.mkt_frac * float(ctx.limits.market_loss or 0.0)
            cap_s = p.subj_frac * float(ctx.limits.subject_loss or 0.0)
            em, es = {}, {}
            for tok, ps in ctx.positions.items():
                em[tok[:-2]] = em.get(tok[:-2], 0.0) + ps.q * ps.avg
                es[ps.subj] = es.get(ps.subj, 0.0) + ps.q * ps.avg
            for o in ctx.resting:
                if o.side == "buy":
                    em[o.inst[:-2]] = em.get(o.inst[:-2], 0.0) + o.qty * o.limit
                    es[o.subj] = es.get(o.subj, 0.0) + o.qty * o.limit
            for edge, mid_id, m, px, fair, y in self.candidates(ctx, models, done, live):
                if len(fresh) >= p.max_new or len(live) + len(fresh) >= p.max_resting:
                    break
                subj = ctx.subject(m)
                if subj in bad_subj:
                    continue                                   # never add into an adverse move
                room = min(cap_m - em.get(mid_id, 0.0), cap_s - es.get(subj, 0.0))
                q = int(min(p.qty, math.floor(max(0.0, room) / px)))
                if q < 1:
                    continue
                ctx.buy(m.token("N"), q, fair=round(fair, 4), limit=px, post_only=True, ttl=p.ttl, tag="tail-no")
                fresh[m.token("N")] = round(y, 4)
                em[mid_id] = em.get(mid_id, 0.0) + q * px
                es[subj] = es.get(subj, 0.0) + q * px
        mem["post"] = dict({k: v for k, v in post.items() if k in live}, **fresh)
        mem["done"] = done

    def models(self, ctx, mem):
        p = self.p
        out = {}
        hist = mem.setdefault("spot", {})
        for und in sorted(FEEDS):
            spot = ext_num(ctx, FEEDS[und][0], ("price",), p.spot_max_age)
            if spot is None:
                continue
            dvol = ext_num(ctx, FEEDS[und][1], ("result", "index_price"), 4 * p.spot_max_age)
            s = hist.setdefault(und, [])
            if not s or ctx.now - s[-1][0] >= 110:
                s.append([ctx.now, round(spot, 2)])
                del s[: -p.n_spot]
            rv = realized_vol([tuple(x) for x in s]) if len(s) >= 8 else None
            out[und] = (spot, max(p.vol_floor, (dvol or 0.0) / 100.0, rv or 0.0))
        return out

    def manage(self, ctx, post, done):
        """Withdraw near close, fade when the tail gets likelier. Returns tokens still resting."""
        p = self.p
        live = set()
        for o in ctx.resting:
            if o.side != "buy":
                continue
            m = ctx.get(o.inst)
            y0 = post.get(o.inst)
            why = None
            if m is None or m.close is None or m.close - ctx.now < p.min_hours * 3600:
                why = "near close"
            elif y0 is not None:
                if m.ya is not None and m.ya >= y0 + p.fade_up - 1e-9:
                    why = "tail repriced up"
                for pr in ctx.trades(o.inst):
                    if pr.get("side") == "yes" and pr["yp"] >= y0 + p.fade_up - 1e-9:
                        why = "yes printed through"
            if why:
                ctx.cancel(o.id)
                if m is not None and why != "near close":
                    done[o.inst[:-2]] = m.close                # one entry per market
            else:
                live.add(o.inst)
        return live

    def candidates(self, ctx, models, done, live):
        p = self.p
        sset = set(p.series)
        lo_t, hi_t = ctx.now + p.min_hours * 3600.0, ctx.now + p.max_days * 86400.0
        groups = {}
        for m in ctx.markets:
            if m.get("series") not in sset or m.get("close") is None or not (lo_t <= m.get("close") <= hi_t):
                continue
            c = centre(m)
            if c is None or (m.get("yb") is None and m.get("ya") is None):
                continue
            groups.setdefault(ctx.subject(m), []).append((c, m.get("id"), m))
        out = []
        skipped = 0
        for key in sorted(groups):
            rows = sorted(groups[key], key=lambda r: (r[0], r[1]))
            mids = [self.mass(r[2]) for r in rows]
            total = sum(mids)
            if total <= 0 or len(rows) < 4:
                continue
            below = 0.0
            for i, (c, mid_id, m) in enumerate(rows):
                below += mids[i]
                above = total - below + mids[i]
                if min(below, above) > p.tail_mass * total:
                    continue                                   # not a tail of Kalshi's own ladder
                y = m.get("ya")
                if y is None or m.get("yb") is None:
                    continue                                   # trade only two-sided buckets
                if mid_id in done or m.token("N") in live or ctx.pos(m.token("Y")) > 0 or not (p.y_lo <= y <= p.y_hi):
                    continue
                fair = y * (1.0 - p.m)
                und = m.get("und") or ""
                mdl = models.get(und)
                if mdl is None and und in FEEDS:
                    skipped += 1
                    continue                                   # fail closed: crypto bucket, no live spot/vol model
                if mdl is not None:
                    spot, sig = mdl
                    t_y = (m.get("close") - ctx.now) / YEAR_S
                    sd = spot * sig * math.sqrt(t_y)
                    pm = strike_prob(m, lambda k: prob_above(spot, k, t_y, sig))
                    if pm is None or sd <= 0 or abs(c - spot) < p.min_sd * sd:
                        continue
                    fair = max(fair, pm)
                nb, na, tick = m.get("nb"), m.get("na"), m.get("tick") or 0.01
                if nb is None or na is None:
                    continue
                px = nb
                if (m.get("nbs") or 0.0) > p.join_max_size and 1.0 - (nb + tick) >= p.y_lo and nb + tick < na - 1e-9:
                    px = round(nb + tick, 4)
                if not (0.02 <= px <= 0.97) or px >= na - 1e-9:
                    continue
                edge = (1.0 - fair) - ctx.cost_per(mid_id, px, maker=True)
                if edge >= p.min_edge:
                    out.append((-edge, mid_id, m, px, fair, y))
        if skipped:
            ctx.log("model-veto unavailable: skipped %d crypto tail buckets" % skipped)
        out.sort(key=lambda r: (r[0], r[1]))
        return [(-r[0],) + r[1:] for r in out]

    @staticmethod
    def mass(m):
        """YES-probability mass a bucket adds to the ladder: the mid, or ya/2 with only an ask, yb with only a bid."""
        yb, ya = m.get("yb"), m.get("ya")
        if yb is not None and ya is not None:
            return (yb + ya) / 2.0
        return ya / 2.0 if ya is not None else yb
    # EVOLVE-BLOCK-END
