"""Pre-registered probe of OVERREACT-806: fade a whole-ladder basis shift that the perp did not confirm. It claims NO edge.

Unit = one ladder (one event, one close) of the six liquid commodity daily series. Every slow frame the ladder's
centre c is fitted from its two-sided 'greater' rungs (a free-centre lognormal digital: P(YES at K) =
Phi((ln(c/K) - v^2/2) / v), v = sigma * sqrt(t)) and the basis b = ln(c / S) is taken against the perp's ref / cs read at
the same frame. From frames k-1 and k alone: d = b_k - b_(k-1), and the overshoot is how many cents the rung nearest 50c
moved because of d alone. The rule is frozen (see PARAMS); it is a forward measurement, not a tuned model.
Everything it needs about the previous frame is either kept in ctx.memory from the last tick or rebuilt from ctx.hist and
the perp tape, so it can trade on its first slow tick with the history the engine holds. The funnel counters and the
counterfactual of every skipped perp-confirmed trigger are kept in ctx.memory and written to ctx.log every tick."""
import math

from engine.sdk import Strategy, YEAR_S, norm_cdf, norm_ppf


class LadderBasisShiftProbe(Strategy):
    NAME = "Ladder basis-shift probe"
    POD = "P8"
    CADENCE = "slow"
    THESIS = ("Pre-registered measurement, no edge claimed. The whole ladder (one event, one close) is fitted for its "
              "centre c every slow frame and its basis b = ln(c / perp ref) is tracked. When b jumps by d in one frame "
              "and moves the rung nearest 50c by 4c or more while the perp explained less than half of the ladder-centre "
              "move, the few automated makers who re-centre the whole ladder from a reference plus inventory have most "
              "likely re-quoted on noise or one sweep, and they re-centre back next frame; we buy the side that "
              "reverses the shift at the ask (25 lots, taker) and sell at the next frame's bid. A move the perp also "
              "made is information, so we stay out and log the counterfactual of every skipped trigger. "
              "Wrong if (OVERREACT-806 kill conditions, not tunable): after 40 non-overlapping entries over 5+ trading "
              "days and 12+ ladders (or at the registered end date with 20+), the ledger's mean net per contract after "
              "fees is under +1.0c or the lower end of its 90% cluster bootstrap over ladders is under -3c; or the "
              "skipped perp-confirmed triggers revert by +1c or more at the mid (the perp filter removes winners); or "
              "a position is seen past its exit frame with no sell issued, or one position loses more than $3; or a "
              "series' fee or maker flag changes.")
    PARAMS = {
        "series": {"KXGOLDD": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP", "KXWTI": "KXWTIFUTURE",
                   "KXBRENTD": "KXBRENTFUTURE", "KXCOPPERD": "KXCOPPERPERP", "KXNATGASD": "KXHHGASFUTURE"},
        "lots": 25,                  # entry size, contracts (a probe: about $12 at risk)
        "over_min": 0.04,            # trigger: the nearest-50c rung moved at least this (dollars) because of d alone
        "over_max": 0.12,            # larger than this is treated as an input-error flag: no trade
        "explain_max": 0.5,          # trade only if the perp moved less than this share of the ladder-centre move
        "min_ttc_s": 7200.0,         # at both frames, at least this long to the ladder's close
        "fit_lo": 0.03, "fit_hi": 0.97,     # anchors: two-sided 'greater' rungs with mid inside this
        "fit_max_spread": 0.05,      # ... and spread (ask - bid) at most this
        "fit_min_anchors": 5,
        "fit_rms_max": 0.04,         # a fit with a larger rms (dollars) is not trusted
        "fit_c_band": 0.10,          # c is searched inside S * (1 -/+ this)
        "fit_s_lo": 0.03, "fit_s_hi": 3.0,  # annualised sigma search range
        "atm_lo": 0.30, "atm_hi": 0.70,     # the rung nearest 50c must have a mid inside this
        "atm_max_spread": 0.03,
        "atm_min_bid_lots": 25,      # displayed size at the held side's bid (what the exit sells into)
        "max_gap_s": 2100.0,         # frames k-1 and k at most this far apart
        "min_gap_s": 600.0,          # ... and at least this (never the same frame twice)
        "tape_stale_s": 300.0,       # perp tape point used for frame k-1 at most this far before it
        "tape_win_s": 600.0,         # the tape must have moved inside this window before frame k-1 (else: perp closed)
        "cf_keep": 30,               # counterfactual rows kept in memory
        "cf_stale_s": 5400.0,        # a counterfactual not resolvable within this is counted as lost
    }
    BANDS = {"lots": [0, 25], "over_min": [0.04, 0.06], "over_max": [0.08, 0.12],
             "explain_max": [0.3, 0.5], "min_ttc_s": [7200.0, 10800.0]}

    # EVOLVE-BLOCK-START
    # ---- the ladder fit: free-centre lognormal digital, damped Gauss-Newton on (u = ln c, v = sigma sqrt(t))
    def fit_ladder(self, ts, close, S, pts):
        """pts [(K, mid)] -> (u, v, rms) or None. Fails closed on too few anchors, a centre or scale on its bound, a bad rms."""
        p = self.p
        n = len(pts)
        if S is None or S <= 0 or n < int(p.fit_min_anchors):
            return None
        rt = math.sqrt(max(close - ts, 60.0) / YEAR_S)
        lk = [math.log(k) for k, _ in pts]
        ms = [mid for _, mid in pts]
        zs = [norm_ppf(mid) for mid in ms]
        xb, zb = sum(lk) / n, sum(zs) / n
        sxx = sum((x - xb) ** 2 for x in lk)
        if sxx <= 1e-12:
            return None
        slope = sum((x - xb) * (z - zb) for x, z in zip(lk, zs)) / sxx
        if slope >= 0:
            return None
        v = -1.0 / slope
        u = xb + zb * v + 0.5 * v * v
        u_lo, u_hi = math.log(S * (1.0 - p.fit_c_band)), math.log(S * (1.0 + p.fit_c_band))
        v_lo, v_hi = p.fit_s_lo * rt, p.fit_s_hi * rt
        u, v = min(u_hi, max(u_lo, u)), min(v_hi, max(v_lo, v))

        def sse(a, b):
            return sum((mid - norm_cdf((a - x - 0.5 * b * b) / b)) ** 2 for x, mid in zip(lk, ms))

        cur, lam = sse(u, v), 1e-3
        for _ in range(60):
            h00 = h01 = h11 = g0 = g1 = 0.0
            for x, mid in zip(lk, ms):
                z = (u - x - 0.5 * v * v) / v
                f = math.exp(-0.5 * z * z) / 2.5066282746310002
                j0, j1 = f / v, f * (-1.0 - z / v)
                r = mid - norm_cdf(z)
                h00 += j0 * j0
                h01 += j0 * j1
                h11 += j1 * j1
                g0 += j0 * r
                g1 += j1 * r
            step = False
            for _ in range(14):
                a, c = h00 * (1.0 + lam), h11 * (1.0 + lam)
                det = a * c - h01 * h01
                if det <= 1e-30:
                    lam *= 10.0
                    continue
                du, dv = (c * g0 - h01 * g1) / det, (a * g1 - h01 * g0) / det
                nu, nv = min(u_hi, max(u_lo, u + du)), min(v_hi, max(v_lo, v + dv))
                s2 = sse(nu, nv)
                if s2 <= cur:
                    small = abs(nu - u) < 1e-10 and abs(nv - v) < 1e-10 * v
                    u, v, cur, step = nu, nv, s2, True
                    lam = max(lam / 3.0, 1e-9)
                    break
                lam *= 10.0
            if not step or small:
                break
        rms = math.sqrt(cur / n)
        if not (math.isfinite(u) and math.isfinite(v)) or rms > p.fit_rms_max:
            return None
        if min(u - u_lo, u_hi - u) < 1e-7 or min(v - v_lo, v_hi - v) < 1e-7 * v:
            return None                                          # a fit stuck on its search bound is not a measurement
        return u, v, rms

    def anchors(self, rows):
        """rows [(K, yb, ya)] -> sorted [(K, mid)] of the two-sided rungs that may anchor a fit."""
        p = self.p
        out = []
        for k, yb, ya in rows:
            mid = (yb + ya) / 2.0
            if k > 0 and ya > yb and ya - yb <= p.fit_max_spread + 1e-9 and p.fit_lo <= mid <= p.fit_hi:
                out.append((k, mid))
        return sorted(out)

    @staticmethod
    def pyes(u, v, k):
        """P(YES) of a rung with strike k when the ladder centre is exp(u) and the horizon vol is v."""
        return norm_cdf((u - math.log(k) - 0.5 * v * v) / v)

    # ---- the previous frame, from memory when we ran last tick, else rebuilt from ctx.hist and the perp tape
    def prev_frame(self, ctx, ev, perp, close, rungs, lf):
        """[ts, u, S] of the ladder one recorded frame back (perp open, fit ok), or (None, why)."""
        p = self.p
        rec = lf.get(ev)
        if rec and p.min_gap_s <= ctx.now - rec[0] <= p.max_gap_s:
            return rec, "mem"
        yb_h, ya_h, ts_prev = {}, {}, None
        for k, yb, ya, m in rungs:
            hb, ha = ctx.hist(m.id, "yb", 4), ctx.hist(m.id, "ya", 4)
            yb_h[m.id], ya_h[m.id] = dict(hb), dict(ha)
            for t, _ in hb:
                if t < ctx.now - 1.0 and (ts_prev is None or t > ts_prev):
                    ts_prev = t
        if ts_prev is None or not (p.min_gap_s <= ctx.now - ts_prev <= p.max_gap_s):
            return None, "nohist"
        pick, win = None, []
        for t, val in ctx.perp_hist(perp, "ref", res="tape", und=True):
            if t > ts_prev + 1.0:
                break
            pick = (t, val)
            if t >= ts_prev - p.tape_win_s:
                win.append(val)
        if pick is None or ts_prev - pick[0] > p.tape_stale_s or len(win) < 2 or len(set(round(x, 9) for x in win)) < 2:
            return None, "perp"                                  # no tape for that frame, or the perp was not moving (closed)
        rows = []
        for k, yb, ya, m in rungs:
            a, b = yb_h[m.id].get(ts_prev), ya_h[m.id].get(ts_prev)
            if a is not None and b is not None:
                rows.append((k, a, b))
        f = self.fit_ladder(ts_prev, close, pick[1], self.anchors(rows))
        if f is None:
            return None, "fit"
        return [ts_prev, f[0], pick[1]], "hist"

    # ---- bookkeeping
    @staticmethod
    def bump(fn, key, n=1):
        fn[key] = fn.get(key, 0) + n

    @staticmethod
    def held_bid(m, side):
        if side == "Y":
            return m.yb
        return m.nb if m.nb is not None else (None if m.ya is None else 1.0 - m.ya)

    @staticmethod
    def held_ask(m, side):
        if side == "Y":
            return m.ya
        return m.na if m.na is not None else (None if m.yb is None else 1.0 - m.yb)

    @staticmethod
    def held_mid(m, side):
        if m.yb is None or m.ya is None:
            return None
        mid = (m.yb + m.ya) / 2.0
        return mid if side == "Y" else 1.0 - mid

    # ---- exits: whatever we hold on these ladders was bought last tick; sell it now, taker, every tick until flat
    def exits(self, ctx, fn):
        p, mem = self.p, ctx.memory
        ent, xs, tr = mem.setdefault("ent", {}), mem.setdefault("xs", {}), mem.setdefault("tr", [0, 0.0, 0.0])
        held = {}
        for tok, pos in ctx.positions.items():
            m = ctx.get(tok)
            if m is not None and m.series in p.series and pos.q > 0:
                held[tok] = (m, pos)
        for tok in list(ent):
            if tok not in held:
                ent.pop(tok, None)                               # last tick's buy did not fill
        for tok in list(xs):
            if tok not in held:
                xs.pop(tok, None)
        for tok, (m, pos) in held.items():
            for o in ctx.resting:
                if o.inst == tok:
                    ctx.cancel(o.id)
            if m.close and m.close <= ctx.now:
                self.bump(fn, "xblk")                            # closed, awaiting settlement: nothing can be sold
                continue
            side = tok[-1]
            tries = (xs.get(tok) or [ctx.now, 0])[1]
            ctx.sell(tok, pos.q, tag="exit next frame" if tries == 0 else "exit re-issue %d" % (tries + 1))
            xs[tok] = [(xs.get(tok) or [ctx.now])[0], tries + 1]
            self.bump(fn, "xit")
            if tries > 0:
                self.bump(fn, "rex")
            if m.close and m.close - ctx.now < p.min_ttc_s:
                self.bump(fn, "late")                            # still held inside the last 2 hours
            e = ent.get(tok)
            bid, mid = self.held_bid(m, side), self.held_mid(m, side)
            if e and tries == 0 and bid is not None and mid is not None:
                tr[0] += 1
                tr[1] += mid - e[1]
                tr[2] += bid - e[0]

    # ---- counterfactuals of the skipped perp-confirmed triggers: resolved on the next frame
    def cf_resolve(self, ctx, fn):
        p, mem = self.p, ctx.memory
        cf, rows, pend = mem.setdefault("cf", [0, 0.0, 0.0, 0]), mem.setdefault("cfl", []), mem.get("cfp") or []
        keep = []
        for r in pend:                                           # r = [rung id, side, ask, mid0, ts, ladder tag]
            age = ctx.now - r[4]
            if age < p.min_gap_s:
                keep.append(r)
                continue
            m = ctx.get(r[0])
            bid = self.held_bid(m, r[1]) if m is not None else None
            mid = self.held_mid(m, r[1]) if m is not None else None
            if age > p.cf_stale_s or bid is None or mid is None:
                cf[3] += 1
                self.bump(fn, "cflost")
                continue
            cf[0] += 1
            cf[1] += mid - r[3]
            cf[2] += bid - r[2]
            rows.append([r[5], r[1], round(r[2], 4), round(bid, 4), round(mid - r[3], 4)])
            self.bump(fn, "cfres")
        del rows[:-int(p.cf_keep)]
        mem["cfp"] = keep

    # ---- one tick
    def on_tick(self, ctx):
        p, mem = self.p, ctx.memory
        fn = {}
        lim = ctx.limits
        mult = float(lim.get("size_mult")) if lim.get("size_mult") is not None else 1.0
        self.exits(ctx, fn)
        self.cf_resolve(ctx, fn)
        # ---- group this tick's markets into ladders: exact series match, 'greater' rungs only, two-sided quotes
        ladders = {}
        for m in ctx.markets:
            if m.series not in p.series or not m.close or m.close <= ctx.now or m.get("stale"):
                continue
            s = m.get("strike") or {}
            if s.get("type") != "greater" or not s.get("floor") or m.get("status") not in (None, "active"):
                continue
            if m.yb is None or m.ya is None or m.ya <= m.yb:
                continue
            ladders.setdefault(m.event, [m.series, m.close, []])[2].append((float(s["floor"]), m.yb, m.ya, m))
        old_lf, new_lf = mem.get("lf") or {}, {}
        held_ev = set()
        for tok in ctx.positions:
            mm = ctx.get(tok)
            if mm is not None:
                held_ev.add(mm.event)
        cf_new, ent_log = 0, []
        for ev, (ser, close, rungs) in ladders.items():
            self.bump(fn, "lad")
            perp = p.series[ser]
            q = ctx.perp(perp)
            if not q or not q.get("open") or not q.get("ref") or not q.get("cs"):
                continue
            self.bump(fn, "pk")
            S = q["ref"] / q["cs"]
            f = self.fit_ladder(ctx.now, close, S, self.anchors([(k, yb, ya) for k, yb, ya, _ in rungs]))
            if f is None:
                continue
            self.bump(fn, "fk")
            u, v = f[0], f[1]
            new_lf[ev] = [ctx.now, round(u, 8), round(S, 8)]
            prev, how = self.prev_frame(ctx, ev, perp, close, rungs, old_lf)
            if prev is None:
                self.bump(fn, "pv_" + how)
                continue
            self.bump(fn, "pv")
            if close - ctx.now < p.min_ttc_s or close - prev[0] < p.min_ttc_s:
                continue
            self.bump(fn, "tt")
            d = (u - math.log(S)) - (prev[1] - math.log(prev[2]))
            side = "Y" if d < 0 else "N"
            best = None
            for k, yb, ya, m in rungs:                           # the rung nearest 50c that the exit could sell into
                mid = (yb + ya) / 2.0
                size = (m.ybs or 0.0) if side == "Y" else ((m.nbs if m.nbs is not None else m.yas) or 0.0)
                if not (p.atm_lo <= mid <= p.atm_hi) or ya - yb > p.atm_max_spread + 1e-9 or size < p.atm_min_bid_lots:
                    continue
                key = (abs(mid - 0.5), k)
                if best is None or key < best[0]:
                    best = (key, k, m)
            if best is None:
                continue
            self.bump(fn, "rg")
            k, m = best[1], best[2]
            fair = self.pyes(u - d, v, k)
            over = abs(self.pyes(u, v, k) - fair)
            if over < p.over_min:
                continue
            self.bump(fn, "o4")
            if over > p.over_max:
                self.bump(fn, "big")                             # an input-error flag, not an opportunity
                continue
            self.bump(fn, "o12")
            dc, dS = u - prev[1], math.log(S / prev[2])
            ask = self.held_ask(m, side)
            if ask is None or ask <= 0 or ask >= 1:
                continue
            if abs(dc) < 1e-12 or dS / dc >= p.explain_max:      # the perp accounts for enough of the move: information
                self.bump(fn, "cf")
                pend = mem.setdefault("cfp", [])
                if len(pend) < 12:
                    pend.append([m.id, side, ask, self.held_mid(m, side), ctx.now, ev[-14:]])
                    cf_new += 1
                continue
            self.bump(fn, "un")
            if ev in held_ev:
                continue
            self.bump(fn, "fr")
            if lim.get("blocked") or mult <= 0 or p.lots <= 0:
                self.bump(fn, "blk")
                continue
            cost = ctx.cost_per(m.id, ask)
            qty = int(min(p.lots * mult, lim.get("market_loss") / cost if lim.get("market_loss") is not None else 1e9,
                          lim.get("subject_loss") / cost if lim.get("subject_loss") is not None else 1e9, ctx.cash / cost))
            if qty < 1:
                self.bump(fn, "szb")
                continue
            self.bump(fn, "sz")
            tok = m.token(side)
            ctx.buy(tok, qty, fair=min(0.99, max(0.01, fair)), limit=ask,
                    tag="fade basis shift d=%+.4f ov=%.3f perp/ladder=%.2f" % (d, over, dS / dc))
            mem.setdefault("ent", {})[tok] = [ask, self.held_mid(m, side), ctx.now]
            held_ev.add(ev)
            self.bump(fn, "en")
            ent_log.append("ENTER %s %s x%d ask %.2f fair %.3f d %+.4f ov %.3f dS/dc %.2f" % (
                ev[-14:], side, qty, ask, fair, d, over, dS / dc))
        mem["lf"] = new_lf
        cum = mem.setdefault("fn", {})
        for key, n in fn.items():
            cum[key] = cum.get(key, 0) + n
        # ---- notes (at most 6 per tick): this tick's funnel, the cumulative one, entries, counterfactuals, exits
        order = ("lad", "pk", "fk", "pv", "tt", "rg", "o4", "o12", "un", "fr", "sz", "en", "big", "cf")
        ctx.log("fn " + " ".join("%s=%d" % (key, fn.get(key, 0)) for key in order))
        ctx.log("cum " + " ".join("%s=%d" % (key, cum.get(key, 0)) for key in order))
        why = " ".join("%s=%d" % (key[3:], n) for key, n in sorted(fn.items()) if key.startswith("pv_"))
        if why:
            ctx.log("no prev frame: " + why)
        for line in ent_log[:2]:
            ctx.log(line)
        cf, tr = mem.get("cf") or [0, 0.0, 0.0, 0], mem.get("tr") or [0, 0.0, 0.0]
        if cf_new or fn.get("cfres") or tr[0]:
            ctx.log("CF new=%d resolved=%d lost=%d midrev=%+.4f net=%+.4f | taken n=%d midrev=%+.4f net=%+.4f" % (
                cf_new, cf[0], cf[3], cf[1] / max(cf[0], 1), cf[2] / max(cf[0], 1), tr[0], tr[1] / max(tr[0], 1), tr[2] / max(tr[0], 1)))
        if fn.get("xit") or fn.get("xblk"):
            ctx.log("exits issued=%d reissued=%d late=%d blocked=%d" % (fn.get("xit", 0), fn.get("rex", 0), fn.get("late", 0), fn.get("xblk", 0)))
    # EVOLVE-BLOCK-END
