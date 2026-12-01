"""P1 Tail - LONGSHOT-004 (crypto leg): taker buys of the 85-94c favourite side of daily BTC/ETH ladders,
only when a deliberately fat-tailed spot model confirms the favourite after the taker fee.

BDW's crypto favourite-longshot slope is the largest of any category (0.058***): takers pay up for the
cheap strike, so the expensive side of a far strike is slightly underpriced. A taker pays the fee here,
which is small at the favourite end (0.07*p*(1-p): ~0.5c at 92c), and the spread. We buy only when two
things agree: (1) the FLB-shaded market price, and (2) a lognormal from Coinbase spot and Deribit DVOL
inflated by 30% (fat tails, settlement-average noise) gives the favourite at least 3c over cost. The
model is a veto against stale favourites, never the reason to trade; markets inside 2 h of close are
skipped (that is P3's stale-quote/settlement-average territory). Index ladders (KXINXU) are skipped:
there is no index feed. Hold to settlement (same or next day). All strikes on one coin and close time are
one subject (U:<coin>@<close>); one entry per market, no stops, no averaging down.
"""
import math

from engine.sdk import Strategy, kelly_binary, prob_above, strike_prob

YEAR_S = 365.0 * 86400.0


class CryptoFavouriteTaker(Strategy):
    NAME = "Crypto favourite taker (model-gated)"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("Takers overpay far crypto strikes (BDW crypto FLB slope 0.058***, the largest), leaving the 85-94c "
              "favourite side of daily BTC/ETH ladders cheap. We take that favourite only when a fat-tailed "
              "spot+DVOL lognormal also clears the taker fee by 3c, and hold to settlement; the other side is the "
              "lottery-ticket buyer of the far strike. Wrong if, after >=300 settled fills across >=40 coin-days, "
              "realised favourite win rate is below mean cost incl. fees (z<0), or net P&L < -3% of capital.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "prefixes": ["KXBTCD", "KXETHD", "KXBTC", "KXETH"],
        "feeds": {"BTC": ["coinbase_btc", "deribit_dvol_btc"], "ETH": ["coinbase_eth", "deribit_dvol_eth"]},
        "lo": 0.85, "hi": 0.94,
        "vol_mult": 1.3, "vol_floor": 0.35, "feed_max_age_s": 1800,
        "flb_ret": 0.015,                   # favourite premium implied by the FLB, fraction of price
        "model_edge": 0.03, "min_edge": 0.004,
        "min_hours": 2.0, "max_hours": 30.0,
        "mkt_frac": 0.005, "subj_frac": 0.015, "kelly": 0.2,
        "min_qty": 3, "max_new": 4,
    }

    def spot_vol(self, ctx, und):
        names = self.p.feeds.get(und)
        if not names:
            return None, None
        s_feed, v_feed = ctx.ext.get(names[0]), ctx.ext.get(names[1])
        try:
            if ctx.now - float(s_feed.get("ts") or 0) > self.p.feed_max_age_s:
                return None, None
            spot = float(s_feed["data"]["price"])
            vol = float(v_feed["data"]["result"]["index_price"]) / 100.0
        except (AttributeError, KeyError, TypeError, ValueError):
            return None, None
        if spot <= 0 or not (0.05 < vol < 5.0):
            return None, None
        return spot, max(self.p.vol_floor, vol * self.p.vol_mult)

    def on_tick(self, ctx):
        p, now, mem = self.p, ctx.now, ctx.memory
        took = mem.setdefault("took", {})
        cache = {}
        picks = []
        for m in sorted(ctx.series(*p.prefixes), key=lambda x: x.id):
            if m.id in took or not m.und or not m.strike or m.close is None:
                continue
            hrs = (m.close - now) / 3600.0
            res = m.exp or m.close
            if not (p.min_hours <= hrs <= p.max_hours) or res - now > 14 * 86400:
                continue
            if m.und not in cache:
                cache[m.und] = self.spot_vol(ctx, m.und)
            spot, vol = cache[m.und]
            if spot is None:
                continue
            t = max(1e-6, (m.close - now) / YEAR_S)
            py = strike_prob(m, lambda k: prob_above(spot, k, t, vol))
            if py is None:
                continue
            for side in ("Y", "N"):
                ask, bid = m.ask(side), m.bid(side)
                if ask is None or not (p.lo <= ask <= p.hi):
                    continue
                p_side = py if side == "Y" else 1.0 - py
                cost = ctx.cost_per(m.id, ask)
                if p_side - cost < p.model_edge:
                    continue                                   # model veto
                mid_s = (ask + bid) / 2.0 if bid is not None else ask
                fair_s = min(p_side, mid_s * (1.0 + p.flb_ret))   # the lower of model and FLB view
                edge = fair_s - cost
                if edge >= p.min_edge:
                    picks.append((edge, m.token(side), m, ask, fair_s, cost))
        picks.sort(key=lambda x: (-x[0], x[1]))
        spent_s, spent_m = {}, {}
        for tok, x in ctx.positions.items():
            c = x.q * x.avg + (x.fee or 0.0)
            spent_s[x.subj] = spent_s.get(x.subj, 0.0) + c
            spent_m[tok[:-2]] = spent_m.get(tok[:-2], 0.0) + c
        eq = max(0.0, ctx.equity)
        cap_m = min(ctx.limits.market_loss or 0.0, p.mkt_frac * eq)
        cap_s = min(ctx.limits.subject_loss or 0.0, p.subj_frac * eq)
        n = 0
        for edge, tok, m, ask, fair_s, cost in picks:
            if n >= p.max_new or m.id in took:
                continue
            subj = ctx.subject(m)
            room = min(cap_m - spent_m.get(m.id, 0.0), cap_s - spent_s.get(subj, 0.0))
            size = min(room / cost, kelly_binary(fair_s, cost) * p.kelly * eq / cost, ctx.cash / cost,
                       0.5 * m.ask_size(tok[-1]))
            q = math.floor(size)
            if q < p.min_qty:
                continue
            ctx.buy(tok, q, fair_s if tok.endswith("Y") else 1.0 - fair_s, limit=ask, tag="crypto favourite")
            took[m.id] = m.close
            spent_s[subj] = spent_s.get(subj, 0.0) + q * cost
            spent_m[m.id] = spent_m.get(m.id, 0.0) + q * cost
            n += 1
        mem["took"] = {k: v for k, v in took.items() if v > now - 86400}
        if n:
            ctx.log(f"took {n} model-confirmed favourites")
    # EVOLVE-BLOCK-END
