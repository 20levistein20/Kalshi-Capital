"""Perp-anchored maker on the gold and WTI daily ladders: fair per rung from the perp level and its realised vol,
post-only bids on both sides inside fair, inventory shaded, pulled before the close. Vol comes from about 7 days of
hourly candles, gap-skipping, floored at 0.75x the prior (a flat closed weekend no longer sets the vol).
m6 = m5 with its two seating blockers fixed (circularity: the shift is capped at a fraction of the ladder sigma and max_gap is measured on the UNSHIFTED fair; warm-up: S_hat is the median of >= 8 fits at least 1 h apart, taken only while w >= 0.1). m5 = m4 + ONE change inside the EVOLVE-BLOCK: the WTI fair centre carries a roll-weight basis term (below). m4 is m1 with one defect fixed, not a new edge: m1 only stopped POSTING stop_min before a close, so a resting bid on the
ladder that had just entered the stop zone (the next day's ladder became 'nearest quotable') kept its 4-tick ttl and
could ride to the close. m4 first cancels every resting BUY of ours on a rung that is within stop_min of its close (or
past it), and every resting BUY on a series whose perp is not open, for all series every tick. Sells (exits that unwind
inventory) are never cancelled by this pull. Fair, vol, sizing and parameters are m1's."""
import math

from engine.sdk import Strategy, strike_prob, prob_above, realized_vol, norm_ppf, YEAR_S


class PerpLadderMaker(Strategy):
    NAME = "Perp-anchored ladder maker m6"
    POD = "P8"
    CADENCE = "slow"
    THESIS = ("Quotes post-only YES and NO bids a few cents inside a fair built from the perp level and its "
              "realised vol (about 7 days of hourly candles, closed-hour gaps skipped, never below 0.75x the prior) "
              "on the gold and WTI daily ladders and cancels every resting bid on a rung within the stop window of its "
              "close or while the perp is shut; the other side is impatient retail takers who "
              "cross the spread at stale or sentiment-driven prices and pay us the gap between their price "
              "and the perp-implied probability. Wrong if, after 150 maker fills, the average fair at the "
              "following tick is below our fill price net of fees (adverse selection exceeds the edge we "
              "quote), realised P&L per filled contract is negative, or the 7-day hourly vol is itself a "
              "flat-weekend artefact that leaves fair over-confident on Monday closes, or if any bid of ours is still resting "
              "on a rung inside the stop window (the pull is a defect fix, not an edge, and adds no fills). m5 adds a "
              "roll-weight basis term to the WTI fair centre: the perp tracks a constant one-month index, the ladder sits on "
              "the Feb contract, so ladder centre minus perp ref is w(t) x (near-far spread) with w a known calendar ramp; "
              "the bot estimates the spread from the ladder's own probit fit (slow EMA of basis / w) and shifts the fair "
              "centre by w(t) x spread, never by a trailing basis. Wrong if the shifted centre is not closer to the next "
              "tick's ladder centre than the unshifted perp ref over 50 slow ticks, or if the WTI basis stays within "
              "0.05 of zero through the 12-28..12-31 sessions while w x spread predicts >= 0.2 (then the ramp is a step). m6 limits what "
              "the shift can do: it is capped at 0.3 sigma of the nearest-close ladder, S_hat is the median of >= 8 fits at least 1 h apart "
              "(only while w >= 0.1), and a rung is quoted only if the UNSHIFTED fair is within max_gap of its mid, so a persistent "
              "non-roll ladder-vs-perp offset cannot be absorbed into a quote.")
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
        "max_gap": 0.12,         # skip a rung whose model fair is this far from the mid (basis or model error)
        "stop_min": 45.0,        # stop quoting this many minutes before the close
        "max_hours": 30.0,
        "ttl": 4, "refresh": 3,  # ticks
        "max_eta": 12.0,         # skip if queue ahead / print flow exceeds this many ticks (when flow is known)
        "vol_n": 96, "vol_w": 0.5,   # vol_n unused in m1; vol_w = weight on realised vol vs the prior
        "vol_hn": 170,           # hourly candles in the vol window (~7 days)
        "vol_floor": 0.75,       # vol never below this multiple of the prior
        # m5: roll-weight basis. e1/e2 = last-trade epochs (UTC midnight) of the ladder's contract (F1) and the next (F2):
        # CLG27 2027-01-20, CLH27 2027-02-22 (OVERREACT-812 s4, rules+chart site agree). Calendar only, no price level.
        "roll": {"KXWTI": {"e1": 1800403200, "e2": 1803254400, "e_off": 1799971200}},   # e_off = 2027-01-15, before either candidate ladder roll (01-15 if MLK is a holiday, else 01-18): shift zero and memory reset from here
        "roll_obs_gap_h": 1.0,   # m6: a fit is kept only if >= this many hours after the previous kept fit (30-min fits are correlated)
        "roll_n_keep": 24,       # m6: S_hat = median of the last this-many kept fits (about a day of hourly fits)
        "roll_min_obs": 8,       # fits needed before the shift is applied (below: zero basis, exactly m4)
        "roll_seed_w": 0.10,     # m6: fits are taken only while w >= this (b / w amplifies noise 20-33x at w 0.03-0.05)
        "roll_cap_sig": 0.3,     # m6: |shift| <= this x sigma of the nearest-close ladder (S x vol x sqrt(time to that close))
        "roll_stale_h": 24.0,    # no clean ladder fit for this long: the shift is zero until one lands
        "roll_max_frac": 0.012,  # |shift| capped at this fraction of the index
        "roll_mid_lo": 0.10, "roll_mid_hi": 0.90, "roll_max_spread": 0.05, "roll_min_rungs": 5,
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
        S0 = S
        raw_shift = self.roll_shift(ctx, ser, S0)      # m5: the ladder's index sits on the Feb contract, the perp on a constant 1M blend
        vp = float(self.p.vol_prior.get(ser, 0.3))
        # session-aware vol: hourly candle closes; a step of more than 1.1 h is a closed-market gap and is skipped,
        # not counted as a long flat interval (realized_vol would divide by the elapsed span)
        h = ctx.perp_hist(perp, "mid", res="hourly", n=int(self.p.vol_hn), und=True)
        acc, span, k = 0.0, 0.0, 0
        for (t0, a), (t1, b) in zip(h, h[1:]):
            dt = t1 - t0
            if a and b and a > 0 and b > 0 and 0.0 < dt <= 3960.0:
                acc += math.log(b / a) ** 2
                span += dt
                k += 1
        v = math.sqrt(acc / span * YEAR_S) if (k >= 24 and span > 0) else None
        vol = vp if v is None else (1.0 - self.p.vol_w) * vp + self.p.vol_w * v
        vol = max(float(self.p.vol_floor) * vp, min(2.0 * vp, vol))
        # m6 circularity guard: the shift may move the centre by at most roll_cap_sig x the sigma of the nearest-close ladder
        sh = 0.0
        if raw_shift:
            cl = [m.close for m in ctx.markets if m.series == ser and m.close and m.close > ctx.now]
            if cl:
                sig = S0 * vol * math.sqrt(max(min(cl) - ctx.now, 0.0) / YEAR_S)
                cap = float(self.p.roll_cap_sig) * sig
                sh = max(-cap, min(cap, raw_shift))
        ctx.memory.setdefault("s0", {})[ser] = S0          # unshifted index, for the max_gap check
        return S0 + sh, vol

    def roll_shift(self, ctx, ser, S):
        """m5: dollars to add to the perp index to get the ladder's expected centre = w(t) x S_hat. Zero unless the series
        has a roll calendar, w is in (min_w, 1), the ladder fit is clean this tick (it only updates S_hat) and S_hat has
        roll_min_obs kept fits. m6: S_hat = median of the last roll_n_keep kept fits of (ladder probit centre - index) / w; a fit is kept
        only while w >= roll_seed_w and >= roll_obs_gap_h after the previous kept fit."""
        p = self.p
        cfg = (p.roll or {}).get(ser)
        if not cfg:
            return 0.0
        e1, e2 = float(cfg["e1"]), float(cfg["e2"])
        w = (ctx.now + 30.0 * 86400.0 - e1) / (e2 - e1)
        mem = ctx.memory.setdefault("roll", {}).setdefault(ser, {"s": 0.0, "n": 0, "o": []})
        if ctx.now >= float(cfg.get("e_off", e1)) or w >= 1.0 or w <= 0.0:
            mem["s"], mem["n"], mem["o"] = 0.0, 0, []          # pair rolls at e1: nothing known about the next spread
            return 0.0
        ms = [m for m in ctx.markets if m.series == ser and m.yb is not None and m.ya is not None and m.close
              and ctx.now < m.close and (m.get("strike") or {}).get("type") == "greater"
              and (m.get("strike") or {}).get("floor") is not None]
        if ms and w >= p.roll_seed_w:
            c0 = min(m.close for m in ms)
            xs, ys = [], []
            if len({m.get("event") for m in ms if m.close == c0}) > 1:
                ms = []                          # two events share the nearest close: a mixed fit, skip this tick
            for m in ms:
                if m.close != c0:
                    continue
                mid = 0.5 * (m.yb + m.ya)
                if m.ya < m.yb or (m.ya - m.yb) > p.roll_max_spread or not (p.roll_mid_lo <= mid <= p.roll_mid_hi):
                    continue
                ys.append(float(m["strike"]["floor"]))
                xs.append(norm_ppf(1.0 - mid))       # K = c + s * z
            if len(xs) >= int(p.roll_min_rungs):
                n = float(len(xs))
                mx, my = sum(xs) / n, sum(ys) / n
                sxx = sum((x - mx) ** 2 for x in xs)
                if sxx > 1e-9:
                    sl = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
                    c = my - sl * mx
                    b = c - S
                    if sl > 0 and abs(b) <= 0.05 * S:
                        if not mem["o"] or (ctx.now - mem["t"]) >= float(p.roll_obs_gap_h) * 3600.0 - 1.0:
                            obs = (mem["o"] + [b / w])[-int(p.roll_n_keep):]
                            srt = sorted(obs)
                            k = len(srt)
                            mem["o"] = obs
                            mem["s"] = srt[k // 2] if k % 2 else 0.5 * (srt[k // 2 - 1] + srt[k // 2])
                            mem["n"] = k
                            mem["t"] = ctx.now
        if mem["n"] < int(p.roll_min_obs) or (ctx.now - mem.get("t", ctx.now)) > float(p.roll_stale_h) * 3600.0:
            return 0.0
        sh = w * mem["s"]
        cap = p.roll_max_frac * S
        return max(-cap, min(cap, sh))      # coarse cap; the sigma cap (m6) is applied in fair_inputs

    def pull_risky_bids(self, ctx, qd):
        """Cancel our resting BUY orders that must not rest: on a rung within stop_min of its close (or past it, or its
        market gone from the board), and on any rung of a series whose perp is not open. Sells are never touched."""
        p = self.p
        for o in ctx.resting:
            if o.side != "buy":
                continue
            mk = ctx.get(o.inst)
            ser = mk.series if mk is not None else str(o.inst).split(":")[1].split("-")[0]
            perp = p.series.get(ser)
            if perp is None:
                continue
            q = ctx.perp(perp)
            if mk is None or not mk.close or (mk.close - ctx.now) <= p.stop_min * 60.0 or not (q and q.get("open")):
                ctx.cancel(o.id)
                qd.pop(o.inst, None)

    def on_tick(self, ctx):
        p, mem = self.p, ctx.memory
        adv = mem.setdefault("adv", {})
        qd = mem.setdefault("q", {})          # tok -> [limit, tick posted]
        qf = mem.setdefault("qf", {})         # tok -> side fair when posted
        pos0 = mem.setdefault("pos0", {})
        flow = mem.setdefault("flow", {})     # market id -> [yes-bid hit ema, no-bid hit ema, obs]
        self.pull_risky_bids(ctx, qd)         # m4: before anything else, for every series, whatever fv or quotable say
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
            fairs, fairs0 = {}, {}
            if fv is not None:
                S, vol = fv
                S0 = mem.get("s0", {}).get(ser, S)
                for m in ms:
                    t_m = max(m.close - ctx.now, 0.0) / YEAR_S
                    f = strike_prob(m, lambda K, t_m=t_m: prob_above(S, K, t_m, vol))
                    if f is not None:
                        fairs[m.id] = min(0.995, max(0.005, f))
                        f0 = strike_prob(m, lambda K, t_m=t_m: prob_above(S0, K, t_m, vol))
                        fairs0[m.id] = min(0.995, max(0.005, f0)) if f0 is not None else fairs[m.id]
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
            cand = [m for m in ms_q if m.id in fairs and p.p_lo <= fairs[m.id] <= p.p_hi
                    and abs(fairs[m.id] - (m.yb + m.ya) / 2.0) <= p.max_gap
                    and abs(fairs0.get(m.id, fairs[m.id]) - (m.yb + m.ya) / 2.0) <= p.max_gap]   # m6: the gap is also checked on the UNSHIFTED fair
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
