"""Perp-anchored maker on the gold and WTI daily ladders: fair per rung from the perp level and its realised vol,
post-only bids on both sides inside fair, inventory shaded, pulled before the close. Mutant m2: a model-vs-market
disagreement guard (per-rung gap and a ladder-implied-vol consistency check) that skips and pulls the quote."""
import math

from engine.sdk import Strategy, strike_prob, prob_above, realized_vol, norm_ppf, YEAR_S


class PerpLadderMaker(Strategy):
    NAME = "Perp-anchored ladder maker m2"
    POD = "P8"
    CADENCE = "slow"
    THESIS = ("Quotes post-only YES and NO bids a few cents inside a fair built from the perp level and its "
              "realised vol on the gold and WTI daily ladders, but only while the model and the ladder agree: "
              "a rung is skipped and its quote pulled when its fair is more than 5c from the mid, or when the "
              "vol that reproduces the two at-the-money mids is more than 1.6x off the model vol in either "
              "direction, because a booked edge several times the usual one is a stale input or a model error "
              "(a weekend-flat vol), not an opportunity. Wrong if, after 150 maker fills, the average fair at "
              "the following tick is below our fill price net of fees, or realised P&L per filled contract is "
              "negative, or the guard removes fills that were on average profitable (it only costs volume).")
    PARAMS = {
        "series": {"KXGOLDD": "KXGOLDPERP", "KXWTI": "KXWTIFUTURE"},
        "vol_prior": {"KXGOLDD": 0.16, "KXWTI": 0.34},
        "inside": 0.03,          # dollars inside fair we want per contract (bid = fair - inside)
        "adv_base": 0.005,       # base adverse-selection margin on top of the maker fee
        "adv_cap": 0.04,
        "stale_k": 0.8,          # x the expected one-tick (30 min) move of the rung's fair: our quote is stale by a tick
        "model_margin": 0.005,   # basis / vol-model uncertainty margin
        "skew": 0.03,            # dollars the held side's bid is lowered at full inventory
        "notional": 300.0,       # dollars per quote
        "rung_cap_usd": 900.0,   # max net inventory per rung
        "series_cap_usd": 2400.0,  # max gross inventory per ladder
        "delta_cap": 40.0,       # dollars of ladder P&L per 1% move in the underlying we are willing to carry
        "rungs": 4,              # rungs quoted per ladder (nearest the money)
        "p_lo": 0.12, "p_hi": 0.88,
        "max_gap_new": 0.05,     # m2: skip and pull a rung whose model fair is this far from the mid (was max_gap 0.12)
        "iv_factor": 1.6,        # m2: skip and pull the whole ladder if implied vol / model vol is outside [1/f, f]
        "iv_lo": 0.05, "iv_hi": 1.5,   # m2: bisection bounds for the ladder-implied vol
        "iv_rungs": 2,           # m2: nearest-the-money rungs (by market mid) the implied vol must reproduce
        "stop_min": 45.0,        # stop quoting this many minutes before the close
        "max_hours": 30.0,
        "ttl": 4, "refresh": 3,  # ticks
        "max_eta": 12.0,         # skip if queue ahead / print flow exceeds this many ticks (when flow is known)
        "vol_n": 96, "vol_w": 0.5,   # weight on realised vol vs the prior
    }
    BANDS = {"inside": [0.015, 0.06], "notional": [0.0, 600.0], "skew": [0.0, 0.06]}

    # EVOLVE-BLOCK-START
    def fair_inputs(self, ctx, ser, perp):
        q = ctx.perp(perp)
        if not q or not q.get("open"):
            return None
        S = (q.get("ref") / (q.get("cs") or 1.0)) if q.get("ref") else ctx.perp_mid(perp, und=True)   # the index the ladder settles off
        if not S or S <= 0:
            return None
        vp = float(self.p.vol_prior.get(ser, 0.3))
        v = realized_vol(ctx.perp_hist(perp, "ref", res="bars", n=int(self.p.vol_n), und=True))
        vol = vp if v is None else (1.0 - self.p.vol_w) * vp + self.p.vol_w * v
        vol = max(0.5 * vp, min(2.0 * vp, vol))
        return S, vol

    def implied_vol(self, ctx, ms_q, S, lo, hi):
        """Vol that reproduces the mean market mid of the nearest-the-money rungs (bisection on [lo, hi]).
        None if it cannot be evaluated; clamps to the nearer bound when the mid is unreachable."""
        p = self.p
        rs = sorted(ms_q, key=lambda m: abs((m.yb + m.ya) / 2.0 - 0.5))[: max(1, int(p.iv_rungs))]
        if not rs:
            return None

        def g(v):
            tot = 0.0
            for m in rs:
                t_m = max(m.close - ctx.now, 0.0) / YEAR_S
                f = strike_prob(m, lambda K, t_m=t_m: prob_above(S, K, t_m, v))
                if f is None:
                    return None
                tot += f - (m.yb + m.ya) / 2.0
            return tot / len(rs)

        glo, ghi = g(lo), g(hi)
        if glo is None or ghi is None:
            return None
        if glo * ghi > 0:
            return lo if abs(glo) < abs(ghi) else hi
        a, b = lo, hi
        for _ in range(50):
            mid = 0.5 * (a + b)
            gm = g(mid)
            if gm is None:
                return None
            if gm * glo > 0:
                a, glo = mid, gm
            else:
                b = mid
        return 0.5 * (a + b)

    def on_tick(self, ctx):
        p, mem = self.p, ctx.memory
        adv = mem.setdefault("adv", {})
        qd = mem.setdefault("q", {})          # tok -> [limit, tick posted]
        qf = mem.setdefault("qf", {})         # tok -> side fair when posted
        pos0 = mem.setdefault("pos0", {})
        flow = mem.setdefault("flow", {})     # market id -> [yes-bid hit ema, no-bid hit ema, obs]
        lim = ctx.limits
        mult = float(lim.get("size_mult") or 1.0) if lim.get("size_mult") is not None else 1.0
        if lim.get("blocked") or mult <= 0:
            return
        cur = {o.inst: o for o in ctx.resting}
        for ser, perp in p.series.items():
            fv = self.fair_inputs(ctx, ser, perp)
            ms = [m for m in ctx.markets if m.series == ser and m.yb is not None and m.ya is not None
                  and m.get("strike") and m.close]
            if not ms:
                continue
            # nearest close that is still quotable
            ok = [m for m in ms if (m.close - ctx.now) > p.stop_min * 60.0]
            if ok:
                c0 = min(m.close for m in ok)
                ms_q = [m for m in ok if m.close == c0]
            else:
                ms_q = []
            tl = ((ms_q[0].close - ctx.now) / YEAR_S) if ms_q else 0.0
            quotable = bool(ms_q) and fv is not None and (ms_q[0].close - ctx.now) <= p.max_hours * 3600.0
            # fair for every rung of this ladder, cancelling quotes we are not going to keep
            fairs = {}
            if fv is not None:
                S, vol = fv
                for m in ms:
                    t_m = max(m.close - ctx.now, 0.0) / YEAR_S
                    f = strike_prob(m, lambda K, t_m=t_m: prob_above(S, K, t_m, vol))
                    if f is not None:
                        fairs[m.id] = min(0.995, max(0.005, f))
            # net ladder delta in dollars per +1% move of the underlying (a long-YES book is long delta)
            dP, D = {}, 0.0
            if fv is not None:
                for m in ms:
                    t_m = max(m.close - ctx.now, 0.0) / YEAR_S
                    f1 = strike_prob(m, lambda K, t_m=t_m: prob_above(S * 1.01, K, t_m, vol))
                    if f1 is not None and m.id in fairs:
                        dP[m.id] = f1 - fairs[m.id]
                        D += (ctx.pos(m.token("Y")) - ctx.pos(m.token("N"))) * dP[m.id]
            # adverse-selection markout on last tick's fills
            for m in ms:
                for side in ("Y", "N"):
                    tok = m.token(side)
                    q_now = ctx.pos(tok)
                    if q_now > pos0.get(tok, 0.0) + 1e-9 and tok in qf and m.id in fairs:
                        f_now = fairs[m.id] if side == "Y" else 1.0 - fairs[m.id]
                        s = qf[tok] - f_now
                        a = adv.get(ser, 0.0)
                        adv[ser] = 0.8 * a + 0.2 * s
                    pos0[tok] = q_now
            a_margin = p.adv_base + min(p.adv_cap, max(0.0, adv.get(ser, 0.0)))
            # ---- exits: taker out where the bid is above our fair for the held side (edge is gone)
            for m in ms:
                f = fairs.get(m.id)
                if f is None:
                    continue
                for side, bid in (("Y", m.yb), ("N", m.nb)):
                    tok = m.token(side)
                    q_now = ctx.pos(tok)
                    if q_now <= 0 or not bid:
                        continue
                    fs = f if side == "Y" else 1.0 - f
                    if bid >= fs + 0.01 and (m.close - ctx.now) > 600.0:
                        ctx.sell(tok, q_now, fair=f, tag="take profit: bid above fair")
            if not quotable:
                for m in ms:
                    for side in ("Y", "N"):
                        tok = m.token(side)
                        if tok in cur:
                            ctx.cancel(cur[tok].id)
                            qd.pop(tok, None)
                continue
            # ---- choose rungs nearest the money
            # m2 guard 1: ladder-implied vol vs model vol; deny the whole ladder if it cannot be evaluated
            ivf = self.implied_vol(ctx, [m for m in ms_q if m.id in fairs], S, p.iv_lo, p.iv_hi)
            iv_ok = ivf is not None and vol / p.iv_factor <= ivf <= vol * p.iv_factor
            gd = mem.setdefault("guard", {})
            gd["ticks"] = gd.get("ticks", 0) + 1
            if not iv_ok:
                gd["iv"] = gd.get("iv", 0) + 1
            # m2 guard 2: per-rung model-vs-market gap
            gap_ok = {m.id: abs(fairs[m.id] - (m.yb + m.ya) / 2.0) <= p.max_gap_new for m in ms_q if m.id in fairs}
            gd["gap"] = gd.get("gap", 0) + sum(1 for v in gap_ok.values() if not v)
            ivs = "na" if ivf is None else "%.3f" % ivf
            ctx.log("guard %s iv %s model %.3f %s gap-fail %d/%d" % (
                ser, ivs, vol, "ok" if iv_ok else "PULL", sum(1 for v in gap_ok.values() if not v), len(gap_ok)))
            cand = [m for m in ms_q if iv_ok and m.id in fairs and p.p_lo <= fairs[m.id] <= p.p_hi
                    and gap_ok.get(m.id, False)]
            cand.sort(key=lambda m: abs(fairs[m.id] - 0.5))
            cand = cand[: int(p.rungs)]
            keep = {m.id for m in cand}
            ctx.watch(*[m.id for m in cand])
            gross = sum(ctx.pos(m.token(sd)) * 0.5 for m in ms_q for sd in ("Y", "N"))   # dollars at risk, ~0.5 per contract
            for m in ms_q:
                if m.id in keep:
                    continue
                for side in ("Y", "N"):
                    tok = m.token(side)
                    if tok in cur:
                        ctx.cancel(cur[tok].id)
                        qd.pop(tok, None)
            for m in cand:
                f = fairs[m.id]
                tk = float(m.tick or 0.01)
                # flow and queue
                fl = flow.setdefault(m.id, [0.0, 0.0, 0])
                pr = ctx.trades(m.id)
                hit_y = sum(t.get("n", 0) for t in pr if t.get("side") == "no")
                hit_n = sum(t.get("n", 0) for t in pr if t.get("side") == "yes")
                if pr or fl[2]:
                    fl[0] = 0.7 * fl[0] + 0.3 * hit_y
                    fl[1] = 0.7 * fl[1] + 0.3 * hit_n
                    fl[2] = min(fl[2] + 1, 50)
                qy, qn = ctx.pos(m.token("Y")), ctx.pos(m.token("N"))
                net = qy - qn
                for side in ("Y", "N"):
                    tok = m.token(side)
                    fs = f if side == "Y" else 1.0 - f
                    bid_m = m.yb if side == "Y" else m.nb
                    ask_m = m.ya if side == "Y" else m.na
                    other = "N" if side == "Y" else "Y"
                    held_other = ctx.pos(m.token(other))
                    z = norm_ppf(min(0.995, max(0.005, fs)))
                    tl_s = max(m.close - ctx.now, 900.0)
                    stale = min(0.3, math.exp(-0.5 * z * z) / 2.5066 * math.sqrt(1800.0 / tl_s))   # d fair over one tick
                    edge = max(p.inside, ctx.cost_per(m.id, fs, True) - fs + a_margin + p.model_margin) + p.stale_k * stale
                    held_net = net if side == "Y" else -net
                    cap_q = max(1.0, (p.rung_cap_usd * mult) / max(fs, 0.05))
                    skew = p.skew * max(0.0, min(1.0, held_net / cap_q))
                    add_d = dP.get(m.id, 0.0) * (1.0 if side == "Y" else -1.0)     # delta this fill would add per contract
                    dr = D * add_d
                    if dr > 0:
                        skew = max(skew, p.skew * min(1.0, abs(D) / p.delta_cap))
                    if dr > 0 and abs(D) >= p.delta_cap:
                        if tok in cur:
                            ctx.cancel(cur[tok].id)
                            qd.pop(tok, None)
                        continue
                    px = fs - edge - skew
                    px = min(px, ask_m - tk)
                    px = int(px / tk + 1e-9) * tk
                    px = round(px, 4)
                    if px < max(tk, (bid_m or 0.0) - 2 * tk) or px >= 0.99:
                        if tok in cur:
                            ctx.cancel(cur[tok].id)
                            qd.pop(tok, None)
                        continue
                    if held_net >= cap_q or gross >= p.series_cap_usd * mult:
                        if tok in cur:
                            ctx.cancel(cur[tok].id)
                            qd.pop(tok, None)
                        continue
                    # queue ahead at our price vs observed flow
                    lv = ctx.book(m.id).get("yes" if side == "Y" else "no", [])
                    ahead = sum(s for pxl, s in lv if pxl >= px - 1e-9)
                    rate = fl[0] if side == "Y" else fl[1]
                    if fl[2] >= 3 and rate > 0 and ahead / rate > p.max_eta:
                        if tok in cur:
                            ctx.cancel(cur[tok].id)
                            qd.pop(tok, None)
                        continue
                    qty = int(max(1.0, p.notional * mult / max(px, 0.05)))
                    prev = qd.get(tok)
                    resting = cur.get(tok) or cur.get(m.token(other))
                    if held_other > 0:
                        # unwind the opposite token: selling it at 1 - px is the same quote
                        sell_px = round(1.0 - px, 4)
                        sell_px = max(sell_px, (m.nb if side == "Y" else m.yb) + tk) if (m.nb if side == "Y" else m.yb) else sell_px
                        otok = m.token(other)
                        if otok in cur and prev and prev[0] == sell_px and ctx.tick - prev[1] < p.refresh:
                            continue
                        if otok in cur:
                            ctx.cancel(cur[otok].id)
                        ctx.sell(otok, min(held_other, qty), limit=sell_px, post_only=True, ttl=int(p.ttl),
                                 fair=f, tag="maker exit")
                        qd[tok] = [sell_px, ctx.tick]
                        continue
                    if tok in cur and prev and abs(prev[0] - px) < 1e-9 and ctx.tick - prev[1] < p.refresh:
                        continue
                    if tok in cur:
                        ctx.cancel(cur[tok].id)
                    ctx.buy(tok, qty, fair=f, limit=px, post_only=True, ttl=int(p.ttl), tag="maker bid")
                    qd[tok] = [px, ctx.tick]
                    qf[tok] = fs
        ctx.log("adv " + ",".join(f"{k}:{v:.3f}" for k, v in adv.items()))
    # EVOLVE-BLOCK-END
