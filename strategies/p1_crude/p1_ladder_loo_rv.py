"""Crude daily and weekly threshold ladders: a rung priced off the smooth distribution its OWN NEIGHBOURS imply.

The WTI and Brent threshold rungs of one event (one settlement number, one close) are a single terminal
distribution P(S > K). This bot fits a two-parameter normal CDF, centre c and width w, to the OTHER rungs' mids
(leave-one-out, bisquare-robust, weighted toward rungs near 0.5) and reads the held-out rung's fair off that curve. A
rung whose mid sits off the curve by more than fee plus a margin is mispriced relative value. No perp level, no vol
estimate and no settlement clock enter the fair: the ladder's own centre absorbs the perp-versus-settle offset that
priced the earlier P1 bots. Positions are held to settlement; the only sell is a narrow stop. Funnel counters are
kept in ctx.memory and one short line is logged per tick.
"""
import math

from engine.sdk import Strategy, norm_cdf, norm_ppf


class LadderLooRv(Strategy):
    NAME = "Crude ladder leave-one-out RV"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("Crude threshold rungs of one event are one distribution; takers lift single rungs off the curve "
              "their neighbours trace, and the rung's own LOO fit (normal CDF on the other rungs, no perp, no vol, "
              "no settle clock) is a fair that Kalshi's quote for that rung did not set. I buy the side whose ask "
              "sits below that fair by more than fee plus margin and HOLD TO SETTLEMENT, because a taker exit at "
              "fair earns only drift. Other side: single-rung flow and stale quotes. Wrong if, after 10 settled "
              "ladder-days or 40 fills, the mean edge at settlement is below fees plus 1c per contract, or the "
              "booked LOO edge exceeds 2x the ladder's held-out fit error on most fills (then it is fitting noise).")
    PARAMS = {"margin": 0.04, "max_spread": 0.06, "min_rungs": 8, "min_inband": 4, "band_lo": 0.08, "band_hi": 0.92,
              "fair_lo": 0.10, "fair_hi": 0.90, "rms_max": 0.03, "w_min_spacings": 1.0, "robust": 0.03,
              "max_gap": 0.20, "last_min": 45.0, "settle_buf_min": 60.0, "settle_lag_s": {"KXWTI": 14400.0},
              "stop_move": 0.12, "stop_slack": 0.01, "notional_usd": 150.0, "max_rungs_event": 2, "min_qty": 5}
    BANDS = {"margin": [0.03, 0.08], "max_spread": [0.02, 0.08], "rms_max": [0.015, 0.04],
             "notional_usd": [0.0, 150.0], "stop_move": [0.06, 0.25], "max_gap": [0.10, 0.30],
             "last_min": [45.0, 180.0], "max_rungs_event": [1, 2]}

    # EVOLVE-BLOCK-START
    SERIES = ("KXWTI", "KXWTIW", "KXBRENTD", "KXBRENTW")

    @staticmethod
    def cdf_above(k, c, w):
        return 1.0 - norm_cdf((k - c) / w)

    @staticmethod
    def gauss_newton(ks, ps, wt, c, w):
        """Weighted least squares of P(S > K) = 1 - Phi((K - c) / w) in probability space (Levenberg damping)."""
        def cost_of(cc, ww):
            return sum(t * (p - (1.0 - norm_cdf((k - cc) / ww))) ** 2 for k, p, t in zip(ks, ps, wt))
        lam, cost = 1e-3, cost_of(c, w)
        for _ in range(40):
            a11 = a12 = a22 = g1 = g2 = 0.0
            for k, p, t in zip(ks, ps, wt):
                z = (k - c) / w
                phi = 0.3989422804014327 * math.exp(-0.5 * z * z)
                dc, dw = phi / w, phi * z / w
                r = p - (1.0 - norm_cdf(z))
                a11 += t * dc * dc
                a12 += t * dc * dw
                a22 += t * dw * dw
                g1 += t * dc * r
                g2 += t * dw * r
            m11, m22 = a11 * (1.0 + lam) + 1e-12, a22 * (1.0 + lam) + 1e-12
            det = m11 * m22 - a12 * a12
            if abs(det) < 1e-18:
                break
            d1, d2 = (g1 * m22 - a12 * g2) / det, (m11 * g2 - a12 * g1) / det
            c2, w2 = c + d1, w + d2
            c3 = cost_of(c2, w2) if w2 > 1e-6 else None
            if c3 is not None and c3 < cost:
                small = abs(d1) < 1e-7 and abs(d2) < 1e-7
                c, w, cost, lam = c2, w2, c3, max(lam / 3.0, 1e-9)
                if small:
                    break
            else:
                lam *= 4.0
                if lam > 1e8:
                    break
        return c, w

    @classmethod
    def fit(cls, ks, ps, robust=0.03):
        """Robust normal-CDF fit to rung mids: (c, w, rms of all residuals) or None. Weights ~ closeness to 0.5."""
        if len(ks) < 4:
            return None
        base = [max(0.05, 4.0 * p * (1.0 - p)) for p in ps]
        pts = [(k, norm_ppf(1.0 - p), p) for k, p in zip(ks, ps) if 0.03 < p < 0.97]
        if len(pts) < 3:
            return None
        pts = sorted(sorted(pts, key=lambda x: abs(x[2] - 0.5))[:10])      # the 10 rungs nearest 0.5, by strike
        cap2 = robust ** 2
        best = None
        for i in range(len(pts)):                   # elemental starts: the curve through each pair of rungs, scored by a
            for j in range(i + 1, len(pts)):        # truncated-quadratic loss over ALL rungs (an outlier cannot steer it)
                dz = pts[j][1] - pts[i][1]
                if dz <= 1e-9 or pts[j][0] <= pts[i][0]:
                    continue
                w0 = (pts[j][0] - pts[i][0]) / dz
                c0 = pts[i][0] - pts[i][1] * w0
                sc = sum(b * min(cap2, (p - cls.cdf_above(k, c0, w0)) ** 2) for k, p, b in zip(ks, ps, base))
                if best is None or sc < best[0]:
                    best = (sc, c0, w0)
        if best is None:
            return None
        c, w = best[1], best[2]
        cut = 2.5 * robust                           # Tukey bisquare: a rung more than `cut` off the curve gets weight 0
        for _ in range(6):                          # weights come from the CURRENT curve, starting at the elemental one
            res = [p - cls.cdf_above(k, c, w) for k, p in zip(ks, ps)]
            rob = [max(1e-3, (1.0 - (r / cut) ** 2) ** 2) if abs(r) < cut else 1e-3 for r in res]
            c, w = cls.gauss_newton(ks, ps, [b * r for b, r in zip(base, rob)], c, w)
        res = [p - cls.cdf_above(k, c, w) for k, p in zip(ks, ps)]
        if w <= 0:
            return None
        rms = (sum(r * r for r in res) / len(res)) ** 0.5
        return c, w, rms

    @classmethod
    def loo(cls, ks, ps, robust=0.03, w_min_spacings=1.0, min_rungs=8):
        """For each rung i: the fair P(S > K_i) from a fit to the OTHER rungs, with the fit's (c, w, rms) and a
        reason when the rung cannot be priced. Entry i = (fair, c, w, rms, why); fair None means stand aside."""
        n = len(ks)
        gaps = sorted(b - a for a, b in zip(ks, ks[1:]) if b > a)
        spacing = gaps[len(gaps) // 2] if gaps else 0.0
        out = []
        for i in range(n):
            ok = [j for j in range(n) if j != i]
            lo, hi = min(ks[j] for j in ok), max(ks[j] for j in ok)
            if n - 1 < min_rungs - 1 or not (lo < ks[i] < hi):
                out.append((None, None, None, None, "edge_rung"))
                continue
            f = cls.fit([ks[j] for j in ok], [ps[j] for j in ok], robust)
            if f is None:
                out.append((None, None, None, None, "no_fit"))
                continue
            c, w, rms = f
            if w < w_min_spacings * spacing:
                out.append((None, c, w, rms, "narrow"))
                continue
            out.append((cls.cdf_above(ks[i], c, w), c, w, rms, "ok"))
        return out

    def stand_aside(self, ctx, ev, rungs, f):
        """Event-level gates: None when the event may trade, else the reason. Also builds the clean rung list."""
        close = min(m.close for m in rungs)
        lag = self.p.settle_lag_s.get(rungs[0].series, 0.0)
        if (close - ctx.now) / 60.0 < self.p.last_min:
            return "late"
        if lag and (close - lag - ctx.now) / 60.0 < self.p.settle_buf_min:
            return "pre_settle"
        return None

    def clean_rungs(self, rungs):
        by_k = {}
        for m in rungs:
            if not (m.yb and m.ya) or m.ya <= m.yb or m.ya - m.yb > self.p.max_spread + 1e-9:
                continue
            k = m.strike["floor"]
            if k not in by_k or (m.ya - m.yb) < (by_k[k].ya - by_k[k].yb):
                by_k[k] = m
        ms = [by_k[k] for k in sorted(by_k)]
        return ms, [m.strike["floor"] for m in ms], [(m.yb + m.ya) / 2.0 for m in ms]

    def room_usd(self, ctx, m, mult):
        lim = ctx.limits
        mkt = lim.market_loss if lim and lim.market_loss else 0.005 * ctx.equity
        subj = lim.subject_loss if lim and lim.subject_loss else 3.0 * mkt
        held_subj = 0.0
        for tok, pp in ctx.positions.items():
            mk = ctx.get(tok)
            if mk is not None and ctx.subject(mk) == ctx.subject(m):
                held_subj += pp.q * pp.avg
        return max(0.0, min(self.p.notional_usd * mult, 0.9 * mkt * mult, 0.9 * subj * mult - held_subj))

    def tally(self, ctx, f, line):
        mem = ctx.memory
        cum = mem.setdefault("cum", {})
        for k, v in f.items():
            cum[k] = cum.get(k, 0) + v
        mem["last"] = f
        ctx.log(line)

    def on_tick(self, ctx):
        f = {"ticks": 1}
        line = "ladder: no event"
        events = {}
        for m in ctx.markets:
            if (m.series in self.SERIES and m.strike and m.strike.get("type") == "greater"
                    and m.strike.get("floor") is not None and m.close and m.close > ctx.now):
                events.setdefault(m.event, []).append(m)
        mult = (ctx.limits.size_mult or 1.0) if ctx.limits and ctx.limits.size_mult else 1.0
        ent = {t: v for t, v in (ctx.memory.get("ef") or {}).items() if ctx.pos(t) > 0 or v[1] > ctx.now - 3600.0}
        ctx.memory["ef"] = ent
        best = None                                   # (|dev|, line) of the event with the largest rung deviation
        for ev, rungs in events.items():
            f["events"] = f.get("events", 0) + 1
            ms, ks, mids = self.clean_rungs(rungs)
            inband = sum(1 for p in mids if self.p.band_lo <= p <= self.p.band_hi)
            if len(ms) < self.p.min_rungs or inband < self.p.min_inband:
                f["thin"] = f.get("thin", 0) + 1       # also a decided ladder after its settle: every rung 0.01 / 0.99
                continue
            why = self.stand_aside(ctx, ev, rungs, f)
            if why:
                f[why] = f.get(why, 0) + 1
                continue
            f["live"] = f.get("live", 0) + 1
            rs = self.loo(ks, mids, self.p.robust, self.p.w_min_spacings, self.p.min_rungs)
            full = self.fit(ks, mids, self.p.robust)
            cands, devs = [], []
            for m, mid, (fair, c, w, rms, rwhy) in zip(ms, mids, rs):
                if fair is None:
                    f["rung_" + rwhy] = f.get("rung_" + rwhy, 0) + 1
                    continue
                if rms > self.p.rms_max:
                    f["rung_rms"] = f.get("rung_rms", 0) + 1
                    continue
                tokY, tokN = m.token("Y"), m.token("N")
                held_y, held_n = ctx.pos(tokY), ctx.pos(tokN)
                # stop: the LOO fair has moved against the position by more than stop_move AND we can leave near cost
                for tok, q, bid, side in ((tokY, held_y, m.yb, "Y"), (tokN, held_n, m.nb, "N")):
                    if q > 0 and tok in ent and bid:
                        move = (ent[tok][0] - fair) if side == "Y" else (fair - ent[tok][0])
                        avg = ctx.positions[tok].avg
                        if move > self.p.stop_move and bid >= avg - self.p.stop_slack:
                            ctx.sell(tok, q, limit=max(0.01, round(avg - self.p.stop_slack, 2)), tag="loo stop %.2f" % move)
                            f["stops"] = f.get("stops", 0) + 1
                if not (self.p.fair_lo <= fair <= self.p.fair_hi):
                    f["rung_band"] = f.get("rung_band", 0) + 1
                    continue
                if abs(fair - mid) > self.p.max_gap:
                    f["rung_gap"] = f.get("rung_gap", 0) + 1
                    continue
                f["assessed"] = f.get("assessed", 0) + 1
                devs.append((fair - mid, m, fair, rms))
                if held_y > 0 or held_n > 0:
                    continue
                ya = m.ya
                na = m.na if m.na else round(1.0 - m.yb, 4)
                ey = fair - ctx.cost_per(m.id, ya)
                en = (1.0 - fair) - ctx.cost_per(m.id, na)
                if ey >= self.p.margin and ey >= en:
                    cands.append((ey, m, "Y", ya, m.yas or 0.0, fair))
                elif en >= self.p.margin:
                    cands.append((en, m, "N", na, m.nas or m.ybs or 0.0, fair))
            if devs:
                d = max(devs, key=lambda x: abs(x[0]))
                if best is None or abs(d[0]) > best[0]:
                    best = (abs(d[0]), "ladder c %.2f w %.2f n %d resid %+.3f rms %.3f" % (
                        full[0] if full else 0.0, full[1] if full else 0.0, len(ms), d[0], d[3]))
            if not cands:
                continue
            f["cand"] = f.get("cand", 0) + len(cands)
            held_rungs = set()
            for tok, pp in ctx.positions.items():
                mk = ctx.get(tok)
                if mk is not None and mk.event == ev and pp.q > 0:
                    held_rungs.add(mk.id)
            if len(held_rungs) >= self.p.max_rungs_event:
                f["event_full"] = f.get("event_full", 0) + 1
                continue
            edge, m, side, px, size, fair = max(cands, key=lambda x: x[0])
            usd = self.room_usd(ctx, m, mult)
            unit = ctx.cost_per(m.id, px)
            qty = int(min(usd / unit, 0.5 * size))
            if qty < self.p.min_qty:
                f["tiny"] = f.get("tiny", 0) + 1
                continue
            tok = m.token(side)
            ctx.buy(tok, qty, min(0.99, max(0.01, fair)), limit=px, tag="loo edge %.3f" % edge)
            ent[tok] = [round(fair, 4), ctx.now]
            f["orders"] = f.get("orders", 0) + 1
        if best is not None:
            line = best[1]
        elif f.get("thin"):
            line = "ladder: stand aside (thin or decided) events %d" % f.get("events", 0)
        elif events:
            line = "ladder: stand aside (clock) events %d" % f.get("events", 0)
        self.tally(ctx, f, line)
    # EVOLVE-BLOCK-END
