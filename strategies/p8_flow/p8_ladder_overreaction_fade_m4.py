"""Fades one-tick jumps in gold, WTI and Brent ladder rungs that the perp does not justify under the perp-implied fair.
m1: the vol behind that fair comes from about 7 days of hourly candles with closed-market gaps skipped.
m3: exit robustness. Trade state lives until the position is flat, a refused or unfilled exit is re-issued every tick
(passive first, taker after N ticks or inside the last minutes before close), and entries are gated on a calendar
derived only from series close times and perp open flags. The entry model and the vol are m1's.
m4: the LEVEL of the fair is anchored to the ladder itself. The ladders do not centre on the perp ref (Brent about
$0.67 below it in every open-perp frame), so a fair struck at ref trades the basis, not an overreaction. Each tick,
while the perp is open, the bot fits the centre c of the nearest-close event's two-sided rungs (least squares of mids on
Phi((c - K) / w)) and stores off = c - S. A candidate jump is priced at S + median(off over frames at or before the
previous frame), the same offset on the now and prev legs; a missing, thin, noisy or implausibly large offset
means no trade in that series (fail closed). With off_enable False it is m3 exactly."""
import math

from engine.sdk import Strategy, strike_prob, prob_above, YEAR_S, norm_cdf, norm_ppf


class LadderOverreactionFade(Strategy):
    NAME = "Ladder overreaction fade m4"
    POD = "P8"
    CADENCE = "slow"
    THESIS = ("When a gold, WTI or Brent ladder rung's mid jumps in one tick by more than the perp-implied fair "
              "moved, the other side is a single impatient taker who swept the thin book; the quote then "
              "relaxes back toward the perp-anchored probability as makers refill. We buy the side back "
              "toward model fair only when fair beats ask plus fee and a margin (m1's entry and 7-day hourly vol, "
              "m3's exits and calendar, unchanged). m4 changes one thing: the fair's LEVEL. The ladders settle on "
              "their own source and do not centre on the perp ref (Brent about $0.67 under it), so a fair struck at "
              "ref books the basis as edge. Each open-perp tick we fit the ladder's own centre from its two-sided "
              "rungs and keep offset = centre - ref; a jump is priced at ref plus the median of offsets from frames "
              "at or before the previous frame (same offset on the now and prev legs, so the explained move is "
              "unchanged), and a series with too few, too noisy or too large offsets is not traded. It claims no new "
              "edge beyond m1: it only stops paying the basis. Wrong if, after 60 settled fades, the average mid "
              "change over the holding horizon is not in the fade direction, or the next settled day's "
              "ladder-centre minus ref differs from the stored offset by more than 2x its stored IQR on more than "
              "half of the series-days, or the offset gate blocks entries whose realised markout was positive on "
              "average, or net P&L per contract after fees is negative.")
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
        "vol_n": 96, "vol_w": 0.5,   # vol_n unused; vol_w = weight on realised vol vs the prior
        "vol_hn": 170,           # hourly candles in the vol window (~7 days)
        "vol_floor": 0.75,       # vol never below this multiple of the prior
        "exit_passive_ticks": 2,  # ticks of passive exit tries (a 'reverted' exit) before the taker close
        "exit_ttl": 2,            # ticks a passive exit rests
        "close_exit_min": 35.0,   # taker close inside this many minutes before the close (below stop_min)
        "cal_after_min": 60.0,    # no new fades this long after a series' close
        "cal_reopen_min": 35.0,   # no new fades this long after a perp reopen (35 = the detection tick and the next)
        "cal_pull_min": 45.0,     # pull resting entries this long before a learned perp close, and while it is closed
        # ---- m4: ladder-anchored basis correction of S (off_enable False reproduces m3 exactly)
        "off_enable": True,       # False: no fits, no offset, S is ref/cs as in m3
        "fit_lo": 0.03, "fit_hi": 0.97,   # a rung is fitted only if its mid is inside [fit_lo, fit_hi]
        "fit_max_spread": 0.05,   # ... and its spread (ask - bid) is at most this
        "fit_min_rungs": 5,       # fewest qualifying rungs of the nearest-close event for a centre fit
        "fit_min_span": 0.30,     # the fitted mids must span at least this (max - min)
        "off_keep": 24,           # offsets kept per series (newest)
        "off_max_age_h": 6.0,     # drop offsets older than this many hours
        "off_min_n": 4,           # offsets (at or before the previous frame) needed to trade a series
        "off_max_iqr": {"KXBRENTD": 0.15, "KXWTI": 0.12, "KXGOLDD": 4.0},  # dollars: inter-quartile range allowed per series
        "off_cap_bp": 200.0,      # |median offset| above this many bp of S is treated as unavailable
        "off_reopen_skip": True,  # no offset recorded while the cal gate says 'perp reopen' (frozen-ref hangover)
    }
    BANDS = {"jump_min": [0.025, 0.10], "margin": [0.015, 0.06], "notional": [0.0, 600.0],
             "exit_passive_ticks": [1, 4], "close_exit_min": [20.0, 39.0],
             "cal_after_min": [30.0, 240.0], "cal_reopen_min": [1.0, 120.0]}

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

    # ---- m4: ladder-anchored basis offset (only this tick's quotes and offsets stored on earlier ticks)
    def und_ref(self, ctx, perp):
        """The index the ladder settles off: the perp's ref / cs, else the underlying mid. None if unusable."""
        q = ctx.perp(perp)
        if not q:
            return None
        S = (q.get("ref") / (q.get("cs") or 1.0)) if q.get("ref") else ctx.perp_mid(perp, und=True)
        return S if (S and S > 0) else None

    def ladder_fit(self, pts):
        """Least squares of mids on Phi((c - K) / w) over [(K, mid)]: probit regression start, damped Gauss-Newton."""
        n = len(pts)
        if n < 3:
            return None
        ks = [k for k, _ in pts]
        zs = [norm_ppf(min(0.995, max(0.005, mid))) for _, mid in pts]
        kb, zb = sum(ks) / n, sum(zs) / n
        sxx = sum((k - kb) ** 2 for k in ks)
        if sxx <= 0:
            return None
        b = sum((k - kb) * (z - zb) for k, z in zip(ks, zs)) / sxx
        if b >= 0:
            return None
        w = -1.0 / b
        c = kb + zb * w                       # z = (c - K) / w  ->  c = K + z w at the means

        def sse(cc, ww):
            return sum((mid - norm_cdf((cc - k) / ww)) ** 2 for k, mid in pts)

        cur, lam = sse(c, w), 1e-3
        for _ in range(40):
            a00 = a01 = a11 = g0 = g1 = 0.0
            for k, mid in pts:
                z = (c - k) / w
                f = math.exp(-0.5 * z * z) / 2.5066282746310002
                j0, j1 = f / w, -f * z / w
                r = mid - norm_cdf(z)
                a00 += j0 * j0
                a01 += j0 * j1
                a11 += j1 * j1
                g0 += j0 * r
                g1 += j1 * r
            moved = False
            for _ in range(12):
                d00, d11 = a00 * (1.0 + lam), a11 * (1.0 + lam)
                det = d00 * d11 - a01 * a01
                if det <= 1e-24:
                    lam *= 10.0
                    continue
                dc = (d11 * g0 - a01 * g1) / det
                dw = (-a01 * g0 + d00 * g1) / det
                if w + dw <= 0:
                    lam *= 10.0
                    continue
                s2 = sse(c + dc, w + dw)
                if s2 <= cur:
                    c, w, cur, moved = c + dc, w + dw, s2, True
                    lam = max(lam / 3.0, 1e-9)
                    break
                lam *= 10.0
            if not moved or (abs(dc) < 1e-7 * w and abs(dw) < 1e-7 * w):
                break
        return (c, w) if (w > 0 and math.isfinite(c) and math.isfinite(w)) else None

    def centre_now(self, ctx, ser):
        """Ladder centre c of the series' nearest-close event from this tick's two-sided rungs, or None."""
        p = self.p
        ms = [m for m in ctx.markets if m.series == ser and m.close and m.close > ctx.now]
        if not ms:
            return None
        c0 = min(m.close for m in ms)
        pts = []
        for m in ms:
            if m.close != c0 or m.get("stale") or m.yb is None or m.ya is None or m.yb <= 0 or m.ya <= 0:
                continue
            s = m.get("strike") or {}
            if s.get("type") not in ("greater", "greater_or_equal") or s.get("floor") is None:
                continue
            mid = (m.yb + m.ya) / 2.0
            if m.ya - m.yb > p.fit_max_spread + 1e-9 or not (p.fit_lo <= mid <= p.fit_hi):
                continue
            pts.append((float(s["floor"]), mid))
        if len(pts) < int(p.fit_min_rungs) or len(set(k for k, _ in pts)) < len(pts):
            return None
        mids = [v for _, v in pts]
        if max(mids) - min(mids) < float(p.fit_min_span) - 1e-9:
            return None
        r = self.ladder_fit(sorted(pts))
        if r is None:
            return None
        ks = [k for k, _ in pts]
        if not (min(ks) <= r[0] <= max(ks)):                 # a centre outside the quoted strikes is an extrapolation
            return None
        return r[0]

    def off_track(self, ctx):
        """Once per tick: age out and reopen-reset the stored offsets, then record this tick's c - S per open-perp series."""
        p = self.p
        store = ctx.memory.setdefault("boff", {})
        cal = ctx.memory.get("cal") or {}
        for ser, perp in p.series.items():
            lst = store.setdefault(ser, [])
            ro = (cal.get("perp", {}).get(perp) or {}).get("reopen")
            lst[:] = [e for e in lst if ctx.now - e[0] <= float(p.off_max_age_h) * 3600.0 and e[0] <= ctx.now
                      and (ro is None or e[0] >= ro)]            # a reopen drops everything stored before it
            q = ctx.perp(perp)
            if not q or not q.get("open"):
                continue
            if p.off_reopen_skip and self.cal_block(ctx, ser, perp) == "perp reopen":
                self.bump(ctx, "off_reopen")
                continue
            S = self.und_ref(ctx, perp)
            c = self.centre_now(ctx, ser) if S else None
            if c is None:
                self.bump(ctx, "off_nofit")
            else:
                lst.append([ctx.now, c - S])
                del lst[:-int(p.off_keep)]
                self.bump(ctx, "off_fit")

    def off_get(self, ctx, ser, S, t_cut):
        """(offset, reason): median of the stored offsets with ts <= t_cut, or (None, why) when the gate fails."""
        p = self.p
        xs = sorted(e[1] for e in (ctx.memory.get("boff") or {}).get(ser, []) if e[0] <= t_cut)
        n = len(xs)
        if n < int(p.off_min_n):
            return None, "n"

        def qt(f):
            x = f * (n - 1)
            i = int(math.floor(x))
            return xs[i] + (xs[min(i + 1, n - 1)] - xs[i]) * (x - i)

        if qt(0.75) - qt(0.25) > float(p.off_max_iqr.get(ser, 0.0)):
            return None, "iqr"
        med = qt(0.5)
        if abs(med) > float(p.off_cap_bp) / 1e4 * S:
            return None, "cap"
        return med, None

    def off_funnel(self, ctx):
        """Per tick and series with an open perp: is a usable offset on hand (frames before this tick)? Counters and one log line."""
        ok = miss = cap = iqr = 0
        for ser, perp in self.p.series.items():
            q = ctx.perp(perp)
            S = self.und_ref(ctx, perp)
            if not q or not q.get("open") or not S:
                continue
            off, why = self.off_get(ctx, ser, S, ctx.now - 1.0)
            if off is not None:
                ok += 1
                self.bump(ctx, "off_ok")
                continue
            miss += 1
            self.bump(ctx, "off_missing")
            if why == "cap":
                cap += 1
                self.bump(ctx, "off_cap")
            elif why == "iqr":
                iqr += 1
                self.bump(ctx, "off_iqr")
        ctx.log("m4 offsets: usable %d missing %d (cap %d iqr %d)" % (ok, miss, cap, iqr))

    # ---- calendar: only ctx.now, listed markets' close times and the perps' open flags
    def cal_track(self, ctx):
        """Record, once per tick, each series' last passed close and each perp's reopen time and learned close times of day."""
        cal = ctx.memory.setdefault("cal", {})
        ser_s, prp_s, now = cal.setdefault("ser", {}), cal.setdefault("perp", {}), ctx.now
        for ser, perp in self.p.series.items():
            fut = [m.close for m in ctx.markets if m.series == ser and m.close and m.close > now]
            s = ser_s.setdefault(ser, {"nc": None, "lc": None})
            if s.get("nc") is not None and s["nc"] <= now:       # the nearest close seen last tick has passed: a close print
                s["lc"] = max(s.get("lc") or 0.0, s["nc"])
            s["nc"] = min(fut) if fut else None
            q = ctx.perp(perp)
            op = 1 if (q and q.get("open")) else 0
            r = prp_s.setdefault(perp, {"open": None, "seen": None, "reopen": None, "closes": []})
            if r.get("open") == 0 and op == 1:
                r["reopen"] = now
            if r.get("open") == 1 and op == 0 and r.get("seen") is not None:
                c = r["seen"] % 86400.0                              # closed after the last tick that saw it open
                if all(min((c - x) % 86400.0, (x - c) % 86400.0) > 900.0 for x in r["closes"]):
                    r["closes"] = (r["closes"] + [c])[-6:]
            r["open"], r["seen"] = op, now

    def perp_closing(self, ctx, perp):
        """True while the perp is closed or a learned close time of day is within cal_pull_min (or one tick past it)."""
        q = ctx.perp(perp)
        if not q or not q.get("open"):
            return True
        r = (ctx.memory.get("cal") or {}).get("perp", {}).get(perp) or {}
        pull = float(self.p.cal_pull_min) * 60.0
        for c in r.get("closes") or []:
            d = (c - ctx.now) % 86400.0
            if d <= pull or d >= 86400.0 - 2100.0:
                return True
        return False

    def cal_block(self, ctx, ser, perp):
        """Reason string when new entries in this series are barred this tick, else None."""
        cal = ctx.memory.get("cal") or {}
        lc = (cal.get("ser", {}).get(ser) or {}).get("lc")
        if lc is not None and 0.0 <= ctx.now - lc < float(self.p.cal_after_min) * 60.0:
            return "series close"
        ro = (cal.get("perp", {}).get(perp) or {}).get("reopen")
        if ro is not None and 0.0 <= ctx.now - ro < float(self.p.cal_reopen_min) * 60.0:
            return "perp reopen"
        return None

    def pull_entries(self, ctx):
        """Cancel resting BUY orders on our series while the perp is closed or about to close. Sells are never touched."""
        for o in ctx.resting:
            m = ctx.get(o.inst)
            if o.side == "buy" and m is not None and m.series in self.p.series:
                if self.perp_closing(ctx, self.p.series[m.series]):
                    ctx.cancel(o.id)
                    self.bump(ctx, "pulled")

    def bump(self, ctx, key):
        st = ctx.memory.setdefault("xstat", {})
        st[key] = st.get(key, 0) + 1

    # ---- exits
    def held_bid(self, ctx, m, side):
        """Best bid for the held side: the higher of the summary quote and the depth book, so a post-only sell stays legal."""
        b = m.yb if side == "Y" else m.nb
        lv = ctx.book(m.id).get("yes" if side == "Y" else "no") or []
        d = lv[0][0] if (lv and lv[0] and lv[0][0]) else None
        return d if b is None else (b if d is None else max(b, d))

    def manage(self, ctx, tok, st):
        """One held position, one tick. Returns False when the position is flat (state to be dropped)."""
        p = self.p
        q = ctx.pos(tok)
        if q < 1:
            for o in ctx.resting:
                if o.inst == tok:
                    ctx.cancel(o.id)
            return False
        m = ctx.get(tok)
        if m is None or m.get("stale") or not m.close or m.close <= ctx.now:
            return True                                              # not tradable now (closed, awaiting settlement): keep the state
        t0, pre, jm, side, epx = st[0], st[1], st[2], st[3], st[4]
        why, x_tick = st[5], st[6]
        bid = self.held_bid(ctx, m, side)
        mid = (m.yb + m.ya) / 2.0 if (m.yb is not None and m.ya is not None) else None
        hard = None
        if ctx.tick - t0 >= int(p.horizon):
            hard = "horizon"
        elif (m.close - ctx.now) < float(p.close_exit_min) * 60.0:
            hard = "near close"
        elif bid is not None and bid < epx - p.stop - 0.02:
            hard = "stop"
        if why is None and mid is not None and pre is not None:
            moved = (mid - jm) * (1 if side == "Y" else -1)          # progress toward pre-jump, in held-side terms
            if moved >= abs(jm - pre) * p.revert_frac:
                why = "reverted"
        if why is None:
            why = hard
        if why is None:
            return True                                              # no exit due: just hold (stop and horizon still watch it)
        if x_tick is None:
            x_tick = ctx.tick
        st[5], st[6] = why, x_tick
        tk = float(m.tick or 0.01)
        ask_ = m.ya if side == "Y" else m.na
        passive = (why == "reverted" and hard is None and (ctx.tick - x_tick) < int(p.exit_passive_ticks)
                   and bid is not None and ask_ is not None and ask_ - bid >= 2 * tk - 1e-9)
        rest = [o for o in ctx.resting if o.inst == tok and o.side == "sell"]
        qty = int(math.floor(q + 1e-9))
        if passive:
            if sum(o.qty for o in rest) >= qty:
                return True                                          # a resting exit already covers the whole position
            for o in ctx.resting:
                if o.inst == tok:
                    ctx.cancel(o.id)
            ctx.sell(tok, qty, limit=round(bid + tk, 4), post_only=True, ttl=int(p.exit_ttl), tag="exit reverted (maker)")
            self.bump(ctx, "passive" if st[7] == 0 else "reissue")
        else:
            for o in ctx.resting:                                    # a resting sell would block the taker sell (held is net of resting)
                if o.inst == tok:
                    ctx.cancel(o.id)
            ctx.sell(tok, qty, tag="exit " + why)
            self.bump(ctx, "taker" if st[7] == 0 else "reissue")
        if st[7] > 0:
            ctx.log("re-issue exit %s x%d (try %d, %s)" % (tok[-12:], qty, st[7] + 1, why))
        st[7] += 1
        return True

    def on_tick(self, ctx):
        p, mem = self.p, ctx.memory
        lim = ctx.limits
        mult = float(lim.get("size_mult")) if lim.get("size_mult") is not None else 1.0
        trades = mem.setdefault("fades", {})      # tok -> [entry tick, pre-jump mid, jumped mid, side, entry px, exit why, exit tick, exit tries]
        # ---- adopt a held position that lost its state (it is managed from now on, horizon clock restarted)
        for tok, pos in ctx.positions.items():
            m = ctx.get(tok)
            if tok not in trades and pos.q >= 1 and m is not None and m.series in p.series:
                trades[tok] = [ctx.tick, None, None, tok[-1], pos.avg, None, None, 0]
                self.bump(ctx, "adopted")
        # ---- manage open fades: state is dropped only when the position is flat
        for tok in list(trades):
            st = trades[tok]
            while len(st) < 8:                                       # records written by m1: no exit fields yet
                st.append(None if len(st) < 7 else 0)
            if not self.manage(ctx, tok, st):
                trades.pop(tok, None)
        self.cal_track(ctx)
        if p.off_enable:
            self.off_track(ctx)
            self.off_funnel(ctx)
        self.pull_entries(ctx)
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
            if self.cal_block(ctx, ser, perp):
                self.bump(ctx, "gate_ticks")
                continue
            S = self.und_ref(ctx, perp)                  # the index the ladder settles off (m3's expression)
            if not S:
                continue
            offs = {}
            if p.off_enable and self.off_get(ctx, ser, S, ctx.now - 1.0)[0] is None:
                continue                                 # no usable ladder-anchored offset: fail closed, no trade in this series
            vp = float(p.vol_prior.get(ser, 0.3))
            # session-aware vol: hourly candle closes; a step of more than 1.1 h is a closed-market gap and is skipped
            # from both the squared returns and the elapsed span (realized_vol would divide by the full span)
            hh = ctx.perp_hist(perp, "mid", res="hourly", n=int(p.vol_hn), und=True)
            acc, span, k = 0.0, 0.0, 0
            for (t0_, a_), (t1_, b_) in zip(hh, hh[1:]):
                dt_ = t1_ - t0_
                if a_ and b_ and a_ > 0 and b_ > 0 and 0.0 < dt_ <= 3960.0:
                    acc += math.log(b_ / a_) ** 2
                    span += dt_
                    k += 1
            v = math.sqrt(acc / span * YEAR_S) if (k >= 24 and span > 0) else None
            vol = vp if v is None else (1.0 - p.vol_w) * vp + p.vol_w * v
            vol = max(float(p.vol_floor) * vp, min(2.0 * vp, vol))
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
                off = 0.0
                if p.off_enable:                         # offset from frames at or before the previous one, never the jump's own
                    if t_prev not in offs:
                        offs[t_prev] = self.off_get(ctx, ser, S, t_prev)[0]
                    off = offs[t_prev]
                    if off is None:
                        self.bump(ctx, "off_cand_block")
                        continue
                S_c, S_prev_c = S + off, S_prev + off
                if S_c <= 0 or S_prev_c <= 0:
                    continue
                f_now = strike_prob(m, lambda K: prob_above(S_c, K, (m.close - ctx.now) / YEAR_S, vol))
                f_prev = strike_prob(m, lambda K: prob_above(S_prev_c, K, max(m.close - t_prev, 1.0) / YEAR_S, vol))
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
                qty = int(max(1.0, p.notional * mult / ask))
                tok = m.token(side)
                ctx.buy(tok, qty, fair=f_now, limit=ask, tag="fade %+.3f excess" % excess)
                trades[tok] = [ctx.tick, mid_prev, mid_now, side, ask, None, None, 0]
                if len(trades) >= int(p.max_open):
                    return
    # EVOLVE-BLOCK-END
