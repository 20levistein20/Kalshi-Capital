"""Metals path markets whose barrier has already been crossed: buy the certain YES that still trades below par."""
import math
import re

from engine.sdk import Strategy


class TriggeredBarrier(Strategy):
    NAME = "Triggered metals barrier, buy YES"
    POD = "P6"
    CADENCE = "slow"
    THESIS = ("Kalshi metals path markets (month-window HIGHM and LOWM series for gold, silver, platinum, palladium) "
              "resolve YES if any one-minute close of the Pyth index is beyond the strike at any time from the "
              "market's open to month end. Once the barrier has been crossed the market is a certain YES, yet its "
              "quotes can sit near 0.95 because uninformed buyers take the NO side of a strike that looks far away "
              "and nobody lifts a resting bid. We buy YES only when an hourly perp candle CLOSE since the market's "
              "open is beyond the strike by a safe margin (closes only, never wicks), hold to settlement, never "
              "sell, no perp leg. The other side is NO buyers and bid-only books. Wrong if any market the bot "
              "bought as triggered settles NO, or the bot has no fill after 5 days with orders resting.")
    PARAMS = {"margin_pct": 1.0, "qty_cap": 200.0, "fair_trig": 0.99, "edge_c": 0.02, "seed_px": 0.90,
              "min_rows": 48, "budget_frac": 0.9, "ttl": 6, "max_ratio_dev": 0.3}
    BANDS = {"margin_pct": [0.5, 3.0], "qty_cap": [50.0, 400.0]}

    # EVOLVE-BLOCK-START
    PERPS = {"GOLD": "KXGOLDPERP", "SILVER": "KXSILVERPERP",
             "PLATINUM": "KXPLATINUMPERP", "PALLADIUM": "KXPALLADIUMPERP"}
    RX = re.compile(r"^KX(GOLD|SILVER|PLATINUM|PALLADIUM)(HIGH|LOW)M$")

    def metal_state(self, ctx, metal):
        """(rows, why): hourly perp CLOSES (underlying units, open and fresh bars only, stamped at or before now),
        or (None, reason) when the series must be skipped."""
        tkr = self.PERPS[metal]
        q = ctx.perp(tkr)
        if not q or not q.get("cs"):
            return None, "no perp quote"
        rows = [(t, v) for t, v in ctx.perp_hist(tkr, field="mid", res="hourly", und=True, open_only=True)
                if t <= ctx.now and v and v > 0]
        if not q.get("open") and len(rows) < self.p.min_rows:
            return None, "perp closed, %d rows" % len(rows)
        if not rows:
            return None, "no candles"
        ref = q.get("ref")
        if ref:                                   # scale guard: candle units must agree with the live index level
            spot = ref / q["cs"]
            if abs(rows[-1][1] / spot - 1.0) > self.p.max_ratio_dev:
                return None, "candle scale mismatch"
        return rows, ""

    def triggered(self, rows, m, side, k):
        """True when an hourly close since the market's open is beyond k by margin_pct (closes only)."""
        mg = self.p.margin_pct / 100.0
        since = [v for t, v in rows if t > (m.open or 0) + 60.0]
        if not since:
            return False
        if side == "HIGH":
            return max(since) >= k * (1.0 + mg)
        return min(since) <= k * (1.0 - mg)

    def on_tick(self, ctx):
        sm = ctx.limits.size_mult if ctx.limits.size_mult else 1.0
        blocked = bool(ctx.limits.blocked)
        tick_default = 0.01
        cache = {}
        want = []                                  # (m, k, side) triggered this tick
        for m in ctx.markets:
            mm = self.RX.match(m.series or "")
            if not mm or not m.strike or not m.open or m.open > ctx.now:
                continue
            if m.close and m.close <= ctx.now:
                continue
            metal, side = mm.group(1), mm.group(2)
            st = m.strike
            k = st.get("floor") if side == "HIGH" else st.get("cap")
            if k is None:
                k = st.get("cap") if st.get("floor") is None else st.get("floor")
            if k is None or k <= 0:
                continue
            if metal not in cache:
                cache[metal] = self.metal_state(ctx, metal)
                if cache[metal][0] is None:
                    ctx.log("%s abstain: %s" % (metal.lower(), cache[metal][1]))
            rows = cache[metal][0]
            if rows is None:
                continue
            if self.triggered(rows, m, side, k):
                want.append((m, k, side))
        wanted = {m.token("Y") for m, _, _ in want}

        # ---- drop resting orders on tokens that are no longer wanted (never sell anything)
        for o in ctx.resting:
            if self.RX.match((ctx.get(o.inst).series if ctx.get(o.inst) else "") or "") and o.inst not in wanted:
                ctx.cancel(o.id)
        if blocked or not want:
            return

        fair = self.p.fair_trig
        cost_by_subj, cost_by_mkt, spent = {}, {}, 0.0
        for tok, pos in ctx.positions.items():
            c = pos.q * pos.avg
            spent += c
            cost_by_subj[pos.subj] = cost_by_subj.get(pos.subj, 0.0) + c
            cost_by_mkt[tok] = cost_by_mkt.get(tok, 0.0) + c
        placed, cash_left = 0, ctx.cash
        for m, k, side in sorted(want, key=lambda r: r[0].id):
            tok = m.token("Y")
            tick = m.tick or tick_default
            ask, bid = m.ya, m.yb
            held = ctx.pos(tok)
            mine = [o for o in ctx.resting if o.inst == tok]
            room_q = self.p.qty_cap - held
            if room_q < 1:
                for o in mine:
                    ctx.cancel(o.id)
                continue
            subj = ctx.subject(m)
            # ---- decide the price: taker if the ask clears fair - edge - fee, else a post-only bid
            take_px = None
            if ask is not None and ask > 0:
                fee1 = ctx.fee(m.id, ask, 1)                       # per-contract fee rounded up to the cent
                if ask <= fair - self.p.edge_c - fee1 + 1e-9:
                    take_px = ask
            if take_px is not None:
                px, maker, kind = take_px, False, "take"
            else:
                px = fair - self.p.edge_c
                px = min(px, (bid + tick) if bid is not None else self.p.seed_px)
                if bid is not None and bid >= fair - self.p.edge_c - 1e-9:
                    for o in mine:
                        ctx.cancel(o.id)
                    continue                                       # joining the bid would pay more than fair - edge
                if ask is not None:
                    px = min(px, ask - tick)
                px = math.floor(px / tick + 1e-9) * tick
                px = round(max(px, bid if bid is not None else 0.0), 2)
                if px <= 0.0 or px >= 1.0:
                    continue
                maker, kind = True, "bid"
            cost = ctx.cost_per(m.id, px, maker=maker)
            if fair - cost < self.p.edge_c - 0.005:
                for o in mine:
                    ctx.cancel(o.id)
                continue
            if maker:
                keep = [o for o in mine if abs(o.limit - px) < 0.005]
                for o in mine:
                    if o not in keep:
                        ctx.cancel(o.id)
                if keep:
                    continue                                       # same quote already resting: do not re-quote
            else:
                for o in mine:
                    ctx.cancel(o.id)
            # ---- size inside the limits: market, subject, and the bot's own cash
            held_cost = cost_by_mkt.get(tok, 0.0)
            cap_mkt = 0.9 * (ctx.limits.market_loss or 1e9) * sm - held_cost
            cap_sub = 0.8 * (ctx.limits.subject_loss or 1e9) * sm - cost_by_subj.get(subj, 0.0)
            cap_cash = min(cash_left, self.p.budget_frac * ctx.equity - spent)
            budget = min(cap_mkt, cap_sub, cap_cash)
            qty = int(min(room_q, budget / cost))
            if qty < 1:
                continue
            ctx.buy(tok, qty, fair=fair, limit=px, post_only=maker, ttl=(self.p.ttl if maker else None),
                    tag="trig %s %s" % (side.lower(), kind))
            placed += 1
            c = qty * cost
            spent += c
            cash_left -= c
            cost_by_subj[subj] = cost_by_subj.get(subj, 0.0) + c
            cost_by_mkt[tok] = held_cost + c
        ctx.log("triggered %d, orders %d, margin %.2f%%" % (len(want), placed, self.p.margin_pct))
    # EVOLVE-BLOCK-END
