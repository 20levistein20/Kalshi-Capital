"""P1 Tail - LONGSHOT-004 (crypto leg): post-only bids on the 75-87c favourite side of daily BTC/ETH
threshold ladders (KXBTCD, KXETHD only), with a spot model used purely as a veto.

(The file name predates the committee rework; the bot is maker-only, as LONGSHOT-004 specifies.)

BDW's crypto favourite-longshot slope is the largest of any category (0.058***): takers pay up for the
cheap side of a strike, leaving the expensive side slightly cheap, and makers buying at >=50c earn about
+1.9% including commission. We join the favourite side's best bid (or step one tick inside when the
spread allows), so the fair comes from the price we pay: fair = bid * (1 + 1.9%). That is the whole
reason to trade. The Coinbase spot + Deribit DVOL lognormal (DVOL as quoted, no inflation) can only say
no: a quote is never posted, and a resting bid is cancelled, when the model gives the favourite less
than our bid. We never trade because the model disagrees with Kalshi (lesson KA-008).

Exact series whitelist: one-touch / path-dependent series (KXBTCMAXMON, KXBTCMINMON...) and range brackets
are never priced by this terminal model. No quotes inside 2 h of close (P3's settlement-average zone)
or beyond 30 h. Fast clock: every 2 minutes the veto and a 3c cancel-on-move are re-checked, and a market
whose bid was cancelled is closed to this bot. One entry per market, held to settlement, no stops. All
strikes on one coin and close time are one subject (U:<coin>@<close>).
"""
import math

from engine.sdk import Strategy, kelly_binary, prob_above, strike_prob

YEAR_S = 365.0 * 86400.0


class CryptoFavouriteMaker(Strategy):
    NAME = "Crypto favourite maker (model veto)"
    POD = "P1"
    CADENCE = "fast"
    THESIS = ("Takers overpay the cheap side of daily BTC/ETH strikes (BDW crypto FLB slope 0.058***, the largest), "
              "so the 75-87c favourite side is slightly cheap; as makers buying at >=50c earn ~+1.9% incl. "
              "commission, we rest bids on that side and hold to settlement, and a spot+DVOL model may only veto "
              "a quote, never start one. Wrong if, after >=300 settled fills across >=40 coin-days, realised "
              "favourite win rate is below mean fill price (z<0), or cumulative net P&L < -3% of capital.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXBTCD", "KXETHD"],
        "feeds": {"BTC": ["coinbase_btc", "deribit_dvol_btc"], "ETH": ["coinbase_eth", "deribit_dvol_eth"]},
        "lo": 0.75, "hi": 0.87,
        "ret": 0.019,                       # BDW maker return at >=50c, on the price paid
        "haircut": 0.004, "min_edge": 0.003,
        "vol_floor": 0.20, "feed_max_age_s": 300,
        "min_hours": 2.0, "max_hours": 30.0,
        "cancel_move": 0.03,
        "mkt_frac": 0.005, "subj_frac": 0.015, "kelly": 0.2,
        "min_qty": 3, "ttl": 4, "max_new": 6,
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
        return spot, max(self.p.vol_floor, vol)

    def model_side(self, ctx, m, side, cache):
        """Model P(side wins), or None when the model cannot speak (then: no quote)."""
        if m.und not in cache:
            cache[m.und] = self.spot_vol(ctx, m.und)
        spot, vol = cache[m.und]
        if spot is None or m.close is None:
            return None
        t = max(1e-6, (m.close - ctx.now) / YEAR_S)
        py = strike_prob(m, lambda k: prob_above(spot, k, t, vol))
        if py is None:
            return None
        return py if side == "Y" else 1.0 - py

    def on_tick(self, ctx):
        p, now, mem = self.p, ctx.now, ctx.memory
        done = mem.setdefault("done", {})
        ref = mem.setdefault("ref", {})
        cache = {}
        for tok in ctx.positions:
            done.setdefault(tok[:-2], (ctx.get(tok) or {}).get("close") or now + 86400)
        # ---- resting bids: veto or a 3c move against us cancels for good
        live = {}
        for o in ctx.resting:
            if o.side != "buy":
                continue
            m = ctx.get(o.inst)
            if m is None:
                continue
            side = o.inst[-1]
            b, a = m.bid(side), m.ask(side)
            mid_s = (a + b) / 2.0 if a is not None and b is not None else b
            pm = self.model_side(ctx, m, side, cache)
            r = ref.get(o.inst)
            if pm is None or pm < o.limit or mid_s is None or (r is not None and r - mid_s >= p.cancel_move):
                ctx.cancel(o.id)
                done[m.id] = m.close or now
                continue
            live[o.inst] = o
        # ---- candidates: favourite side's bid in band, priced from the bid, vetoed by the model
        picks = []
        for m in sorted(ctx.markets, key=lambda x: x.id):
            if m.series not in p.series or m.id in done or not m.und or not m.strike or m.close is None:
                continue
            hrs = (m.close - now) / 3600.0
            if not (p.min_hours <= hrs <= p.max_hours):
                continue
            for side in ("Y", "N"):
                b, a = m.bid(side), m.ask(side)
                if b is None or a is None or a <= b:
                    continue
                tick = m.tick or 0.01
                L = round(b + tick, 4) if a - b >= 2 * tick - 1e-9 else b
                if not (p.lo <= L <= p.hi):
                    continue
                fair_s = min(0.99, L * (1.0 + p.ret))
                cost = ctx.cost_per(m.id, L, maker=True)
                edge = fair_s - cost - p.haircut
                if edge < p.min_edge:
                    continue
                pm = self.model_side(ctx, m, side, cache)
                if pm is None or pm < L:
                    continue                            # veto only: the model may never start a trade
                picks.append((L, m.token(side), m, L, fair_s, cost, (a + b) / 2.0))
        picks.sort(key=lambda x: (-x[0], x[1]))
        best = {}
        for pk in picks:
            best.setdefault(pk[1], pk)
        for tok, o in list(live.items()):
            pk = best.get(tok)
            if pk is None or abs(pk[3] - o.limit) > 1e-6:
                ctx.cancel(o.id)
                live.pop(tok)
        spent_s, spent_m = {}, {}
        for tok, x in ctx.positions.items():
            c = x.q * x.avg + (x.fee or 0.0)
            spent_s[x.subj] = spent_s.get(x.subj, 0.0) + c
            spent_m[tok[:-2]] = spent_m.get(tok[:-2], 0.0) + c
        for o in live.values():
            c = o.qty * o.limit + (o.fee_est or 0.0)
            spent_s[o.subj] = spent_s.get(o.subj, 0.0) + c
            spent_m[o.inst[:-2]] = spent_m.get(o.inst[:-2], 0.0) + c
        eq = max(0.0, ctx.equity)
        cap_m = min(ctx.limits.market_loss or 0.0, p.mkt_frac * eq)
        cap_s = min(ctx.limits.subject_loss or 0.0, p.subj_frac * eq)
        ctx.watch(*[pk[2].id for pk in picks[:20]])
        n = 0
        for _, tok, m, L, fair_s, cost, mid_s in picks:
            other = tok[:-1] + ("N" if tok.endswith("Y") else "Y")
            if tok in live or other in live or n >= p.max_new:
                continue
            subj = ctx.subject(m)
            room = min(cap_m - spent_m.get(m.id, 0.0), cap_s - spent_s.get(subj, 0.0))
            q = math.floor(min(room / cost, kelly_binary(fair_s, cost) * p.kelly * eq / cost, ctx.cash / cost))
            if q < p.min_qty:
                continue
            ctx.buy(tok, q, fair_s if tok.endswith("Y") else 1.0 - fair_s, limit=L, post_only=True, ttl=p.ttl,
                    tag="crypto favourite maker")
            ref.setdefault(tok, mid_s)
            live[tok] = None
            spent_s[subj] = spent_s.get(subj, 0.0) + q * cost
            spent_m[m.id] = spent_m.get(m.id, 0.0) + q * cost
            n += 1
        mem["done"] = {k: v for k, v in done.items() if v and v > now - 3600}
        mem["ref"] = {k: v for k, v in ref.items() if k in live or k[:-2] not in mem["done"]}
    # EVOLVE-BLOCK-END
