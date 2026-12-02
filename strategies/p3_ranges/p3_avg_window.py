"""P3 Ranges - CRYPTOVOL-002, reworked as a small maker probe: settlement-average variance compression
in the last 2-6 minutes of hourly BTC/ETH threshold ladders, quoted post-only at the averaging-adjusted
fair, so the bot measures while it trades instead of shadowing for weeks.

Hourly KXBTCD/KXETHD settle on the simple average of the 60 one-second BRTI prints before the hour, not
on the last print. With tau seconds to close the settlement value has Var = sigma^2 (tau - 40 s), not
sigma^2 tau. If a strike's mid is read as a point-in-time probability, z = Phi^-1(mid), the averaging-
adjusted probability is Phi(k z) with k = sqrt(tau / (tau - 40)) (1.07-1.22 for tau = 120-360 s): the
ladder should be sharper than it is. The adjusted fair is never a model of spot: it re-scales Kalshi's
own ladder by a contract term (lesson: no fighting the ladder with an outside model).
  quote    for each hourly event in the window, on the 1-2 strikes (mid 7-93c, spread <= 3c) with the
           largest adjusted edge, one post-only bid on the side the adjustment favours: join the touch,
           or improve by one tick when the spread allows and the edge survives. Maker fee 0 on these
           series, 10 contracts, worst case far inside the sizing caps. Unchanged quotes are kept (queue
           priority); every quote is withdrawn below tau = 120 s. Held to settlement minutes later.
  measure  at the first window tick of each event it also records z for the strikes nearest 50c and
           fits P(YES) = Phi(c z) on Kalshi's own results (cluster-inflated SE). c is a diagnostic: it
           cannot tell averaging from favourite-longshot compression (both give c > 1), so the kill rule
           rests on the probe's own fills, which arrive inside days, not on c alone.
Idle rule: nothing is open between windows, so the probe must fill at least once in 5 days; with about
48 hourly events a day it quotes about 96 strike-windows a day at the touch.
Idea: research/ideas/CRYPTOVOL-002.md (committee rework: maker probe instead of a 300-event shadow).
"""
import math

from engine.sdk import Strategy, norm_cdf, norm_ppf


def nll_terms(c, bins, w):
    """Negative log-likelihood and Fisher information of P(YES) = Phi(c z) over binned outcomes."""
    nll, info = 0.0, 0.0
    for k, (n, y) in bins.items():
        z = (int(k) + 0.5) * w
        u = min(1.0 - 1e-9, max(1e-9, norm_cdf(c * z)))
        nll -= y * math.log(u) + (n - y) * math.log(1.0 - u)
        phi = math.exp(-0.5 * (c * z) ** 2) / math.sqrt(2.0 * math.pi)
        info += n * (phi * z) ** 2 / (u * (1.0 - u))
    return nll, info


def fit_scale(bins, w, lo=0.3, hi=3.0, iters=48):
    """Golden-section MLE of c. Returns (c, Fisher information at c)."""
    g = (math.sqrt(5.0) - 1.0) / 2.0
    a, b = lo, hi
    x1, x2 = b - g * (b - a), a + g * (b - a)
    f1, f2 = nll_terms(x1, bins, w)[0], nll_terms(x2, bins, w)[0]
    for _ in range(iters):
        if f1 <= f2:
            b, x2, f2 = x2, x1, f1
            x1 = b - g * (b - a)
            f1 = nll_terms(x1, bins, w)[0]
        else:
            a, x1, f1 = x1, x2, f2
            x2 = a + g * (b - a)
            f2 = nll_terms(x2, bins, w)[0]
    c = (a + b) / 2.0
    return c, nll_terms(c, bins, w)[1]


class AverageWindowProbe(Strategy):
    NAME = "Settlement-average maker probe"
    POD = "P3"
    CADENCE = "fast"
    THESIS = ("CRYPTOVOL-002 as a maker probe. Hourly KXBTCD/KXETHD settle on the 60-second BRTI average, so with tau "
              "seconds left the settlement variance is sigma^2(tau-40), not sigma^2 tau; traders and slow bots that read "
              "'BTC at 6pm' as one print leave near-the-money strikes too close to 50c in the last 2-6 minutes. We rest "
              "small post-only bids (maker fee 0) at the touch on the side Phi(k z_mid), k = sqrt(tau/(tau-40)), favours; "
              "the other side is the taker who sells the sharpened side at the point-in-time price. Wrong if, after 150 "
              "settled maker fills over 60+ hourly events, mean edge at fill versus outcome is below zero (z < 0), or net "
              "P&L is below zero after 21 days, or Kalshi's own results fit c with a 95% interval wholly below 1.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXBTCD", "KXETHD"],
        "tau_lo": 240, "tau_hi": 360,      # seconds to close; >= 2 ticks so no bid can rest into the averaging minute
        "avg_s": 40,                       # 60-second average: Var = sigma^2 (tau - 40)
        "p_lo": 0.07, "p_hi": 0.93, "max_spread": 0.03,
        "per_event": 2, "min_edge": 0.01,
        "qty": 10, "mkt_frac": 0.2, "subj_frac": 0.15, "ttl": 2,
        "rec_per_event": 3, "bin_w": 0.1, "max_pending": 60,
        "forget_s": 259200,                # drop a recorded strike with no result after 3 days
    }

    def on_tick(self, ctx):
        p = self.p
        mem = ctx.memory
        bins = mem.setdefault("bins", {})
        pend = mem.setdefault("pend", {})
        pev = mem.setdefault("pev", {})
        if self.resolve(ctx, bins, pend, pev) or "c" not in mem:
            n_obs = sum(v[0] for v in bins.values())
            if n_obs >= 20:
                c, info = fit_scale(bins, p.bin_w)
                k = max(1.0, n_obs / max(1, mem.get("n_ev", 0)))       # strikes of one event share one S
                mem["c"] = [round(c, 4), round(math.sqrt(k / info), 4) if info > 0 else 9.0]
            else:
                mem["c"] = [1.0, 9.0]
        groups = self.window(ctx)
        seen = mem.setdefault("seen", {})
        watch = list(pend)
        for key in sorted(groups):
            if key in pev or key in seen or len(pend) >= p.max_pending:
                continue
            rows = sorted(groups[key], key=lambda r: (abs(r[3] - 0.5), r[1]))
            seen[key] = rows[0][2].close
            pev[key] = 1
            for _, mid_id, m, mid, _tau in rows[: p.rec_per_event]:
                pend[mid_id] = [round(norm_ppf(mid), 3), m.close, key]
                watch.append(mid_id)
        mem["seen"] = {k: v for k, v in seen.items() if v > ctx.now - 86400}
        want = {} if ctx.limits.blocked else self.quotes(ctx, groups)
        self.reconcile(ctx, want)
        if watch:
            ctx.watch(*watch[-20:])
        if ctx.tick % 12 == 0:
            c, se = mem["c"]
            ctx.log(f"probe c={c:.3f} se={se:.3f} events={mem.get('n_ev', 0)} quotes={len(want)}")

    def window(self, ctx):
        """{und@close: [(|mid-0.5|, id, m, mid, tau)]} for threshold strikes inside the quoting window."""
        p = self.p
        sset = set(p.series)
        groups = {}
        for m in ctx.markets:
            if m.series not in sset or not m.und or m.close is None:
                continue
            tau = m.close - ctx.now
            st = m.strike or {}
            if not (p.tau_lo <= tau <= p.tau_hi) or st.get("type") not in ("greater", "greater_or_equal"):
                continue
            if st.get("floor") is None or m.yb is None or m.ya is None or m.ya - m.yb > p.max_spread + 1e-9:
                continue
            mid = (m.yb + m.ya) / 2.0
            if p.p_lo <= mid <= p.p_hi:
                groups.setdefault(f"{m.und}@{int(m.close)}", []).append((abs(mid - 0.5), m.id, m, mid, tau))
        return groups

    def quotes(self, ctx, groups):
        """{(token, price): (qty, fair P(YES))} - at most per_event bids per hourly event."""
        p = self.p
        cap_m = p.mkt_frac * float(ctx.limits.market_loss or 0.0)
        cap_s = p.subj_frac * float(ctx.limits.subject_loss or 0.0)
        held_s, bad = {}, set()
        for tok, ps in ctx.positions.items():
            held_s[ps.subj] = held_s.get(ps.subj, 0.0) + float(ps.q or 0.0) * float(ps.avg or 0.0)
            if ps.mk is not None and ps.mk <= ps.avg - 0.0999:
                bad.add(ps.subj)                               # never add into an adverse move
        want = {}
        for key in sorted(groups):
            cands = []
            for _, mid_id, m, mid, tau in groups[key]:
                k = math.sqrt(tau / max(tau - p.avg_s, 1.0))
                fair = norm_cdf(k * norm_ppf(mid))
                side = "Y" if fair > mid else "N"
                fs = fair if side == "Y" else 1.0 - fair
                bid, ask, t = m.bid(side), m.ask(side), m.tick or 0.01
                if bid is None or ask is None or ctx.pos(m.token("N" if side == "Y" else "Y")) > 0:
                    continue
                px = round(max(bid, min(bid + t, ask - t, math.floor((fs - p.min_edge) / t + 1e-9) * t)), 4)
                if px >= ask - 1e-9 or fs - ctx.cost_per(mid_id, px, maker=True) < p.min_edge:
                    continue
                cands.append((-(fs - px), mid_id, m, side, px, fair))
            cands.sort(key=lambda r: (r[0], r[1]))
            for _, mid_id, m, side, px, fair in cands[: p.per_event]:
                subj = ctx.subject(m)
                if subj in bad:
                    continue
                room = min(cap_m - ctx.pos(m.token(side)) * px, cap_s - held_s.get(subj, 0.0))
                q = int(min(p.qty, math.floor(max(0.0, room) / px)))
                if q < 1:
                    continue
                want[(m.token(side), px)] = (q, round(fair, 4))
                held_s[subj] = held_s.get(subj, 0.0) + q * px
        return want

    def reconcile(self, ctx, want):
        """Keep a resting bid that matches a wanted quote (same token and price, size not larger); cancel the
        rest (including everything once tau < tau_lo); post only what is new."""
        kept = set()
        for o in ctx.resting:
            k = (o.inst, round(float(o.limit), 4))
            if o.side == "buy" and k in want and k not in kept and float(o.qty) <= want[k][0]:
                kept.add(k)
            else:
                ctx.cancel(o.id)
        for k in sorted(want):
            if k not in kept:
                q, fair = want[k]
                ctx.buy(k[0], q, fair=fair, limit=k[1], post_only=True, ttl=self.p.ttl, tag="avg-probe")

    def resolve(self, ctx, bins, pend, pev):
        """Move settled recorded strikes into the z-bins. Returns True if anything changed."""
        changed = False
        mem = ctx.memory
        for mid_id in sorted(pend):
            z, close, key = pend[mid_id]
            pay = ctx.settled.get(mid_id)
            if pay is None:
                if ctx.now - close > self.p.forget_s:
                    del pend[mid_id]
                    pev.pop(key, None)
                continue
            b = str(int(math.floor(z / self.p.bin_w)))
            n, y = bins.get(b, [0, 0])
            bins[b] = [n + 1, y + (1 if float(pay) >= 0.5 else 0)]
            if pev.pop(key, None) is not None:
                mem["n_ev"] = mem.get("n_ev", 0) + 1
            del pend[mid_id]
            changed = True
        return changed
    # EVOLVE-BLOCK-END
