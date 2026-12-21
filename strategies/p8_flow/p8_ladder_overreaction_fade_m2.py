"""Fades one-tick jumps in gold, WTI and Brent ladder rungs that the perp does not justify under the perp-implied fair.
Mutant m2: an entry sanity rail that skips a fade whose booked edge is implausibly large and caps the lot size."""
from engine.sdk import Strategy, strike_prob, prob_above, realized_vol, YEAR_S


class LadderOverreactionFade(Strategy):
    NAME = "Ladder overreaction fade m2"
    POD = "P8"
    CADENCE = "slow"
    THESIS = ("When a gold, WTI or Brent ladder rung's mid jumps in one tick by more than the perp-implied fair "
              "moved, the other side is a single impatient taker who swept the thin book; the quote then "
              "relaxes back toward the perp-anchored probability as makers refill. We buy the side back "
              "toward model fair only when fair beats ask plus fee and a margin, and exit on reversion or a "
              "fixed horizon. m2 adds an entry sanity rail: a fade is skipped when fair minus ask exceeds 12c "
              "and every order is capped at 60 lots, because a booked edge several times the usual one is a "
              "stale input or a model error, not an opportunity. Wrong if the guard removes fills whose "
              "realised markout was positive on average, or after 60 settled fades net P&L per contract "
              "after fees is negative, or the average mid change over the horizon is not in the fade direction.")
    PARAMS = {
        "series": {"KXGOLDD": "KXGOLDPERP", "KXWTI": "KXWTIFUTURE", "KXBRENTD": "KXBRENTFUTURE"},
        "vol_prior": {"KXGOLDD": 0.16, "KXWTI": 0.34, "KXBRENTD": 0.32},
        "jump_min": 0.04,        # min unexplained one-tick mid move (dollars)
        "margin": 0.03,          # fair - (ask + fee) needed to enter
        "revert_frac": 0.6,      # exit when this share of the unexplained move has come back
        "horizon": 6,            # ticks (3 h) before a forced exit
        "stop": 0.10,            # exit if fair for the held side falls this far below the entry price
        "notional": 300.0,
        "max_spread": 0.06,
        "p_lo": 0.10, "p_hi": 0.90,
        "max_gap": 0.20,         # sanity: skip if fair is further than this from the pre-jump mid
        "stop_min": 40.0,        # no new fades this close to the close
        "max_open": 4,
        "vol_n": 96, "vol_w": 0.5,   # weight on realised vol vs the prior
        "max_edge": 0.12,        # m2 rail: skip the fade if fair - ask (side we buy, before fees) exceeds this
        "max_lots": 60,          # m2 rail: cap on the order quantity
    }
    BANDS = {"jump_min": [0.025, 0.10], "margin": [0.015, 0.06], "notional": [0.0, 600.0], "max_edge": [0.06, 0.25]}

    # EVOLVE-BLOCK-START
    def tape_at(self, ctx, perp, ts):
        """Perp underlying mid at the latest tape/bar point at or before ts (None if too stale)."""
        for res in ("tape", "bars"):
            h = ctx.perp_hist(perp, "ref", res=res, und=True)
            best = None
            for t, v in h:
                if t <= ts:
                    best = (t, v)
                else:
                    break
            if best and ts - best[0] <= (3600.0 if res == "tape" else 2400.0):
                return best[1]
        return None

    def on_tick(self, ctx):
        p, mem = self.p, ctx.memory
        lim = ctx.limits
        mult = float(lim.get("size_mult")) if lim.get("size_mult") is not None else 1.0
        trades = mem.setdefault("fades", {})      # tok -> [entry tick, pre-jump mid, jumped mid, side, entry px]
        gd = mem.setdefault("guard", {})          # m2 rail counters: this tick (seen/skip_edge/clip_lots) and running totals
        gd.update(tick=ctx.tick, seen=0, skip_edge=0, clip_lots=0)
        for k in ("tot_seen", "tot_skip_edge", "tot_clip_lots"):
            gd.setdefault(k, 0)
        # ---- manage open fades
        for tok in list(trades):
            q = ctx.pos(tok)
            m = ctx.get(tok)
            if q <= 0 or m is None:
                trades.pop(tok, None)
                continue
            t0, pre, jm, side, epx = trades[tok]
            mid = (m.yb + m.ya) / 2.0 if (m.yb is not None and m.ya is not None) else None
            why = None
            if mid is not None:
                moved = (mid - jm) * (1 if side == "Y" else -1)       # progress toward pre-jump, in held-side terms
                need = abs(jm - pre) * p.revert_frac
                if moved >= need:
                    why = "reverted"
            if why is None and ctx.tick - t0 >= int(p.horizon):
                why = "horizon"
            if why is None and (m.close - ctx.now) < 900.0:
                why = "near close"
            bid = m.yb if side == "Y" else m.nb
            if why is None and bid is not None and bid < epx - p.stop - 0.02:
                why = "stop"
            if why:
                tk = float(m.tick or 0.01)
                ask_ = m.ya if side == "Y" else m.na
                if why == "reverted" and bid is not None and ask_ is not None and ask_ - bid >= 2 * tk - 1e-9:
                    # the mid is back: sell passively one tick above the bid instead of paying the spread and a taker fee
                    for o in ctx.resting:
                        if o.inst == tok:
                            ctx.cancel(o.id)
                    ctx.sell(tok, q, limit=round(bid + tk, 4), post_only=True, ttl=2, tag="exit reverted (maker)")
                    if ctx.tick - t0 < int(p.horizon) + 2:
                        continue
                else:
                    for o in ctx.resting:
                        if o.inst == tok:
                            ctx.cancel(o.id)
                    ctx.sell(tok, q, tag="exit " + why)
                trades.pop(tok, None)
        live = {}
        for m in ctx.markets:
            if m.series in p.series and m.yb is not None and m.ya is not None:
                live[m.id] = [ctx.now, (m.yb + m.ya) / 2.0]
        last = mem.get("last") or {}
        mem["last"] = live
        if lim.get("blocked") or mult <= 0 or len(trades) >= int(p.max_open):
            return
        for ser, perp in p.series.items():
            q = ctx.perp(perp)
            if not q or not q.get("open"):
                continue
            S = (q.get("ref") / (q.get("cs") or 1.0)) if q.get("ref") else ctx.perp_mid(perp, und=True)   # the index the ladder settles off
            if not S or S <= 0:
                continue
            vp = float(p.vol_prior.get(ser, 0.3))
            v = realized_vol(ctx.perp_hist(perp, "ref", res="bars", n=int(p.vol_n), und=True))
            vol = vp if v is None else max(0.5 * vp, min(2.0 * vp, (1.0 - p.vol_w) * vp + p.vol_w * v))
            for m in ctx.markets:
                if m.series != ser or m.yb is None or m.ya is None or not m.get("strike") or not m.close:
                    continue
                tl = m.close - ctx.now
                if tl < p.stop_min * 60.0 or tl > 30 * 3600.0:
                    continue
                if m.ya - m.yb > p.max_spread:
                    continue
                if ctx.pos(m.token("Y")) > 0 or ctx.pos(m.token("N")) > 0:
                    continue
                h = ctx.hist(m.id, "mid", 3)
                if len(h) >= 2:
                    (t_prev, mid_prev), (t_now, mid_now) = h[-2], h[-1]
                else:                                    # no recorded frames (fresh bot): use our own last-tick memory
                    pv = last.get(m.id)
                    if not pv:
                        continue
                    t_prev, mid_prev = pv
                    t_now, mid_now = ctx.now, (m.yb + m.ya) / 2.0
                if t_now - t_prev > 5400.0 or t_now - t_prev <= 0:
                    continue
                jump = mid_now - mid_prev
                if abs(jump) < p.jump_min:
                    continue
                S_prev = self.tape_at(ctx, perp, t_prev)
                if not S_prev:
                    continue
                f_now = strike_prob(m, lambda K: prob_above(S, K, (m.close - ctx.now) / YEAR_S, vol))
                f_prev = strike_prob(m, lambda K: prob_above(S_prev, K, max(m.close - t_prev, 1.0) / YEAR_S, vol))
                if f_now is None or f_prev is None:
                    continue
                explained = f_now - f_prev
                excess = jump - explained
                if abs(excess) < p.jump_min or excess * jump <= 0:
                    continue
                if not (p.p_lo <= f_now <= p.p_hi) or abs(f_now - mid_prev) > p.max_gap:
                    continue
                side = "N" if excess > 0 else "Y"          # mid overshot up -> buy NO; overshot down -> buy YES
                ask = m.ya if side == "Y" else m.na
                fs = f_now if side == "Y" else 1.0 - f_now
                if not ask or ask >= 0.97:
                    continue
                cost = ctx.cost_per(m.id, ask)
                if fs - cost < p.margin:
                    continue
                # ---- m2 entry sanity rail: deny when the edge is implausible, cap the size; deny if it cannot be evaluated
                gd["seen"] += 1
                gd["tot_seen"] += 1
                try:
                    edge_c = float(fs) - float(ask)
                    max_e, max_l = float(p.max_edge), int(p.max_lots)
                    ok = (edge_c <= max_e) and max_e > 0 and max_l >= 1      # NaN or a bad param fails every test
                except Exception:
                    ok = False
                    edge_c = None
                if not ok:
                    gd["skip_edge"] += 1
                    gd["tot_skip_edge"] += 1
                    ctx.log("guard skip %s %s edge %s > max %.3f (seen %d, skipped %d this tick)" % (
                        m.id[-18:], side, "n/a" if edge_c is None else "%+.3f" % edge_c, float(p.max_edge)
                        if isinstance(p.max_edge, (int, float)) else -1.0, gd["seen"], gd["skip_edge"]))
                    continue
                qty = int(max(1.0, p.notional * mult / ask))
                if qty > max_l:
                    ctx.log("guard clip %s %s %d -> %d lots" % (m.id[-18:], side, qty, max_l))
                    qty = max_l
                    gd["clip_lots"] += 1
                    gd["tot_clip_lots"] += 1
                tok = m.token(side)
                ctx.buy(tok, qty, fair=f_now, limit=ask, tag="fade %+.3f excess" % excess)
                trades[tok] = [ctx.tick, mid_prev, mid_now, side, ask]
                if len(trades) >= int(p.max_open):
                    return
    # EVOLVE-BLOCK-END
