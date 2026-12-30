"""Copper pair maker: post-only bids on BOTH sides of a few near-the-money rungs of the copper daily and weekly ladders.

A YES bid at b and a NO bid at c lock 1 - b - c once both fill (a matched pair pays exactly 1 whatever copper does), which is
the rung's spread when both join the best bid. Only matched pairs are the product; whatever side fills alone is a directional
remainder that is never credited: it is capped per rung and per event, its completing bid is priced so the pair still locks
at least `lock_min` ticks, and it is sold at the bid before the close (or after `lone_max_h` hours) instead of carried
(`carry_lots` = 0). A quote is pulled when the copper perp has moved more than `pull_frac` of the rung's distance from the
strike since the quote was posted, and the rung then stays out for `cool_s` seconds. Fair is the perp-lognormal P(YES) (perp
index level, realised vol with a floor) and the rung is skipped when that fair sits more than `fair_band` from the book mid."""
import math

from engine.sdk import Strategy, strike_prob, prob_above, YEAR_S


class CopperPairMaker(Strategy):
    NAME = "Copper pair maker"
    POD = "P7"
    CADENCE = "fast"
    THESIS = ("A retail taker who crosses the copper daily or weekly ladder's 3-cent spread pays the half-spread to whoever rests, "
              "and a YES bid plus a NO bid on the same rung that both fill hold exactly 1 at settlement, so the matched pair "
              "locks the spread whatever copper does; the other side of the trade is that taker, who pays for convenience. "
              "Only matched pairs are credited: a side that fills alone is direction (adverse selection says it fills when "
              "copper moves through it), so it is capped, its quote is pulled when the perp moves a fraction of the rung's "
              "distance, and it is sold at the bid before the close. Wrong if, over 20 independent close days or by "
              "2027-01-31, completed pairs lock less than 1.0c a pair net of fees, or fewer than 30 pairs form, or the exits "
              "of the lone remainder lose more than the pairs earn.")
    PARAMS = {
        "series": ["KXCOPPERD", "KXCOPPERW"], "perp": "KXCOPPERPERP",
        "lots": 5,                 # per side per rung, never above 5
        "rungs": 3,                # nearest-to-50c rungs quoted per event
        "min_spread_ticks": 3,     # only rungs at least this wide
        "p_lo": 0.15, "p_hi": 0.85,    # book mid band
        "improve": 0,              # ticks inside the best bid for a fresh quote (0 = join the best bid)
        "complete_improve": 0,     # ticks inside the best bid for the side that completes a held lone leg
        "lock_min": 2,             # a pair must still lock this many ticks
        "lone_cap": 5,             # lots one side may exceed the other on a rung
        "event_cap": 10,           # lots of unmatched remainder (sum of |YES - NO| per rung) in one event
        "rung_cap": 15,            # lots one side may hold on a rung
        "carry_lots": 0,           # lone lots carried past the exit: 0 = exit it all at the bid (see docstring)
        "stop_h": 1.0,             # no fresh quotes inside this many hours of the close
        "exit_h": 0.75,            # lone remainder sold at the bid inside this many hours of the close
        "lone_max_h": 4.0,         # ... or after holding it this long
        "max_h": 30.0,             # no quotes further than this from the close
        "pull_frac": 0.5,          # pull when |ln(S / S_posted)| exceeds this fraction of the rung's |ln(S / strike)|
        "min_dist": 0.003,         # floor on that distance (log), so an at-the-money rung is not pulled by noise
        "cool_s": 240.0,           # stand out this long after a pull
        "fair_band": 0.10,         # skip a fresh rung when |perp fair - book mid| is above this
        "vol_floor": 0.22, "max_basis": 0.015,
        "max_orders": 18, "ttl": 2,
    }
    BANDS = {"lots": [0, 5], "rungs": [1, 4], "min_spread_ticks": [3, 5], "improve": [0, 1], "lone_cap": [0, 5],
             "event_cap": [0, 10], "exit_h": [0.25, 3.0], "pull_frac": [0.2, 1.0], "fair_band": [0.04, 0.2]}

    # EVOLVE-BLOCK-START
    @staticmethod
    def rung_of(tok):
        """('ticker', 'event', 'series', side) from a token, so a rung that has left ctx.markets still counts."""
        parts = tok.split(":")
        if len(parts) < 3:
            return None
        tk = parts[1]
        return tk, tk.rsplit("-", 1)[0], tk.split("-")[0], parts[2]

    def mandate(self, ctx):
        """The configured series intersected with the desk's own list in config (the charter check lives in code)."""
        want = [str(s) for s in self.p.series]
        sbp = ((ctx.cfg or {}).get("universe") or {}).get("series_by_pod") or {}
        own = sbp.get(self.POD)
        return [s for s in want if own is None or s in own]

    def open_years(self, ctx, close, cache):
        """Years of perp trading between now and `close` (the Fri 22Z - Sun 23Z closure is not time that moves the price)."""
        if close in cache:
            return cache[close]
        t, n = ctx.now, 0.0
        while t < close:
            step = min(3600.0, close - t)
            dow = int(t // 86400 + 3) % 7                     # Monday = 0
            hr = (t % 86400.0) / 3600.0
            shut = (dow == 4 and hr >= 22.0) or dow == 5 or (dow == 6 and hr < 23.0)
            if not shut:
                n += step
            t += step
        cache[close] = max(n, 300.0) / YEAR_S
        return cache[close]

    def level(self, ctx):
        """(spot, vol) from the copper perp's index, or None when the perp is shut, stale or off its index."""
        p = self.p
        q = ctx.perp(p.perp)
        if not q or not q.get("open") or ctx.perp_ref_stale(p.perp):
            return None
        cs = q.get("cs") or 1.0
        mid = ctx.perp_mid(p.perp, und=True)
        s = (q.get("ref") / cs) if q.get("ref") else mid
        if not s or not mid or abs(mid - s) / s > float(p.max_basis):
            return None
        rv = ctx.perp_realized_vol(p.perp, n=96)
        return s, max(float(p.vol_floor), rv or 0.0)

    def strike_of(self, m):
        st = m.strike or {}
        lo, hi = st.get("floor"), st.get("cap")
        if lo is not None and hi is not None:
            return (lo + hi) / 2.0
        return lo if lo is not None else hi

    def floor_tick(self, x, tk):
        return round(math.floor(x / tk + 1e-9) * tk, 4)

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        mult = lim.get("size_mult")
        mult = 1.0 if mult is None else float(mult)
        blocked = bool(lim.get("blocked")) or mult <= 0
        mem = ctx.memory
        pm = mem.setdefault("pm", {})            # token -> [spot when posted, limit]
        cool = mem.setdefault("cool", {})        # ticker -> unix s until which the rung stays out
        since = mem.setdefault("since", {})      # ticker -> unix s the lone remainder was first seen
        now = ctx.now
        series = self.mandate(ctx)

        # ---- the book: what is held per rung (YES and NO), from every open position
        held = {}
        for tok, pos in ctx.positions.items():
            r = self.rung_of(tok)
            if r is None or r[2] not in series:
                continue
            h = held.setdefault(r[0], {"ev": r[1], "Y": 0.0, "N": 0.0, "aY": 0.0, "aN": 0.0})
            h[r[3]] = float(pos.q or 0.0)
            h["a" + r[3]] = float(pos.avg or 0.0)
        naked = {}
        for tk, h in held.items():
            d = h["Y"] - h["N"]
            if abs(d) >= 0.5:
                since.setdefault(tk, now)
                naked[h["ev"]] = naked.get(h["ev"], 0.0) + abs(d)
            else:
                since.pop(tk, None)
        for tk in [k for k in since if k not in held]:
            since.pop(tk, None)

        # ---- exits: the lone remainder is sold at the bid near the close (or when it has been held too long)
        sold = set()
        for tk, h in held.items():
            d = h["Y"] - h["N"]
            m = ctx.get("K:" + tk)
            if m is None or abs(d) < 0.5:
                continue
            side = "Y" if d > 0 else "N"
            bid = m.yb if side == "Y" else m.nb
            hl = m.hours_left(now)
            old = (now - since.get(tk, now)) / 3600.0 > float(p.lone_max_h)
            qty = round(abs(d) - float(p.carry_lots), 2)
            if bid and qty >= 0.5 and ((hl is not None and hl < float(p.exit_h)) or old):
                ctx.cancel_all(m.id)
                ctx.sell(m.token(side), qty, limit=bid, tag="lone exit")
                sold.add(tk)
                naked[h["ev"]] = max(0.0, naked.get(h["ev"], 0.0) - abs(d) + float(p.carry_lots))

        cur = {}
        for o in ctx.resting:
            if o.side == "buy":
                cur[o.inst] = o
        want = {}                                 # token -> (limit, qty, fair)
        lv = None if blocked else self.level(ctx)
        spot = vol = None
        if lv is not None:
            spot, vol = lv
        cache = {}
        watch = []
        moved_out = set()
        if lv is not None:
            budget = int(p.max_orders)
            cands = {}
            for m in ctx.markets:
                if m.series not in series or None in (m.yb, m.ya, m.nb, m.na) or m.id[2:] in sold:
                    continue
                tkr = m.id[2:]
                hl = m.hours_left(now)
                if hl is None or hl > float(p.max_h) or hl < 0.05 or cool.get(tkr, 0.0) > now:
                    continue
                tick = float(m.tick or 0.01)
                mid = (m.yb + m.ya) / 2.0
                mine = tkr in held and abs(held[tkr]["Y"] - held[tkr]["N"]) >= 0.5
                wide = round((m.ya - m.yb) / tick) >= int(p.min_spread_ticks) and float(p.p_lo) <= mid <= float(p.p_hi)
                if (hl >= float(p.stop_h) and wide) or mine:
                    cands.setdefault(m.event, []).append((abs(mid - 0.5), 0 if mine else 1, m, hl))
            for ev, lst in cands.items():
                lst.sort(key=lambda x: (x[1], x[0]))
                keep = [x for x in lst if x[1] == 0] + [x for x in lst if x[1] == 1][: int(p.rungs)]
                for _, mine_flag, m, hl in keep:
                    tkr = m.id[2:]
                    tick = float(m.tick or 0.01)
                    mid = (m.yb + m.ya) / 2.0
                    k = self.strike_of(m)
                    fair = None
                    if k:
                        t_y = self.open_years(ctx, m.close, cache)
                        fair = strike_prob(m, lambda kk: prob_above(spot, kk, t_y, vol))
                    src_book = fair is None
                    if src_book:
                        fair = mid
                    if mine_flag and hl < float(p.stop_h):
                        pass                       # a held remainder keeps its completing bid until the exit window
                    elif not src_book and abs(fair - mid) > float(p.fair_band):
                        continue
                    h = held.get(tkr) or {"Y": 0.0, "N": 0.0, "aY": 0.0, "aN": 0.0, "ev": m.event}
                    d = h["Y"] - h["N"]
                    ev_naked = naked.get(m.event, 0.0)
                    plan = {}
                    for side in ("Y", "N"):
                        bid = m.yb if side == "Y" else m.nb
                        ask = m.ya if side == "Y" else m.na
                        sgn = 1.0 if side == "Y" else -1.0
                        completing = (d * sgn) < -0.5
                        if hl < float(p.stop_h) and not completing:
                            continue                          # inside the stop window only a held leg's completion rests
                        imp = int(p.complete_improve) if completing else int(p.improve)
                        px = round(bid + imp * tick, 4)
                        if completing:
                            lone_side = "N" if side == "Y" else "Y"
                            cap_px = 1.0 - h["a" + lone_side] - int(p.lock_min) * tick
                            px = min(px, self.floor_tick(cap_px, tick))
                        if px < tick - 1e-9 or px > ask - tick + 1e-9:
                            continue
                        plan[side] = px
                    if len(plan) == 2 and 1.0 - plan["Y"] - plan["N"] < int(p.lock_min) * tick - 1e-9:
                        continue
                    if not plan or len(want) + len(plan) > budget:
                        continue
                    for side, px in plan.items():
                        sgn = 1.0 if side == "Y" else -1.0
                        net_after = d * sgn                       # > 0: this side is already the heavier one
                        room_lone = float(p.lone_cap) - max(net_after, 0.0)
                        if net_after >= 0:
                            room_ev = float(p.event_cap) - ev_naked
                        else:
                            room_ev = -net_after + (float(p.event_cap) - ev_naked)
                        room_rung = float(p.rung_cap) - h[side]
                        qty = math.floor(min(float(p.lots), 5.0, room_lone + max(-net_after, 0.0), room_ev, room_rung) + 1e-9)
                        ml = lim.get("market_loss")
                        if ml:
                            qty = min(qty, math.floor(0.5 * float(ml) * mult / max(px, 0.01)))
                        if qty >= 1:
                            want[m.token(side)] = (px, int(qty), fair)
                    watch.append(m.id)

        # ---- orders: keep what still stands, pull what the perp has run through, post what is wanted
        for tok, o in cur.items():
            w = want.get(tok)
            rec = pm.get(tok)
            r = self.rung_of(tok)
            m = ctx.get(tok)
            dist = 0.0
            if m is not None and spot:
                k = self.strike_of(m)
                dist = abs(math.log(spot / k)) if k else 0.0
            ran = False
            if rec and spot:
                ran = abs(math.log(spot / rec[0])) > float(p.pull_frac) * max(dist, float(p.min_dist))
            if ran and r is not None:
                cool[r[0]] = now + float(p.cool_s)
                moved_out.add(r[0])
            if (w is None or ran or rec is None or abs(float(o.limit) - w[0]) > 1e-9 or float(o.qty) > w[1] + 1e-9):
                ctx.cancel(o.id)
                cur[tok] = None
        for tok, (px, qty, fair) in want.items():
            r = self.rung_of(tok)
            if r is not None and r[0] in moved_out:
                continue
            if cur.get(tok) is not None:
                continue                                  # keeps its place in the queue
            ctx.buy(tok, qty, fair=fair, limit=px, post_only=True, ttl=int(p.ttl), tag="pair maker")
            pm[tok] = [spot, px]
        live = {t for t, o in cur.items() if o is not None} | set(want)
        for tok in [t for t in pm if t not in live]:
            pm.pop(tok, None)
        for tk in [k for k, v in cool.items() if v <= now]:
            cool.pop(tk, None)
        if watch:
            ctx.watch(*watch[:20])
        ctx.log(f"spot {spot and round(spot, 4)} want {len(want)} held {len(held)} lone {sum(naked.values()):g} "
                f"sold {len(sold)} pulled {len(moved_out)}")
    # EVOLVE-BLOCK-END
