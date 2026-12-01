"""P3 Ranges - CRYPTOVOL-002: settlement-average variance compression in the last 2-6 minutes of
hourly BTC/ETH threshold ladders. Shadow first, then trade only the measured sign.

Hourly KXBTCD/KXETHD settle on the simple average of the 60 one-second BRTI prints before the hour,
not on the last print. With tau seconds to close the settlement value has Var = sigma^2 (tau - 40 s),
not sigma^2 tau, so a ladder priced with point-in-time variance sits too close to 50c in exactly the
window a 2-minute clock reaches (tau = 120-360 s). Market makers facing pickoff risk may instead
widen, which pushes the other way. So the bot MEASURES before it trades:

  shadow   at the first tick with tau in [120, 360] s of each hourly event it records, for the 2-3
           strikes nearest 50c, z = Phi^-1(ladder mid), and watches them until Kalshi settles them.
           Outcomes accumulate in z-bins (small, JSON). The calibration P(YES) = Phi(c z) is fitted by
           maximum likelihood; c = 1/sqrt(R), the idea's R statistic in per-strike form (it needs only
           Kalshi's own results, not the BRTI value). Naive pricing predicts c = sqrt(tau/(tau-40)) =
           1.12-1.29.
  live     only after >= 300 resolved hourly events (BTC and ETH counted separately) AND the 95%
           interval of c excludes 1 (cluster-inflated Fisher SE; deterministic, no bootstrap). Then in
           the same window it buys, as taker, the side where Phi(c z_mid) beats the ask net of the fee,
           |z| <= 1.5 only, held to settlement minutes later.
Idea: research/ideas/CRYPTOVOL-002.md.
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


class AverageWindow(Strategy):
    NAME = "Settlement-average window"
    POD = "P3"
    CADENCE = "fast"
    THESIS = ("CRYPTOVOL-002. Hourly KXBTCD/KXETHD settle on the 60-second BRTI average, so with tau seconds left the "
              "settlement variance is sigma^2(tau-40), not sigma^2 tau; retail and slow bots that read 'BTC at 6pm' as one "
              "print leave near-the-money strikes too close to 50c in the last 2-6 minutes, while pickoff-wary makers may "
              "widen the other way. Takers on the mis-scaled side are our counterparty. The bot shadows 300 hourly events, "
              "fits P(YES)=Phi(c z_mid) on Kalshi's own results and trades only if c's 95% interval excludes 1. Wrong if "
              "that interval contains 1 after 300 events (kill), or live after 150 settled trades realised edge versus "
              "outcome is below +0.8c per contract, or net P&L is below zero after 21 days.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXBTCD", "KXETHD"],
        "tau_lo": 120, "tau_hi": 360,      # seconds to close
        "rec_per_event": 3,                # strikes recorded per hourly event (nearest 50c)
        "p_lo": 0.05, "p_hi": 0.95, "max_spread": 0.04,
        "bin_w": 0.1,
        "min_events": 300, "z_crit": 1.96,
        "z_max": 1.5,
        "min_edge": 0.01,                  # per contract after the taker fee
        "qty": 40, "mkt_frac": 0.3, "subj_frac": 0.2,
        "max_pending": 60,
        "forget_s": 259200,                # drop a pending strike with no result after 3 days
    }

    def on_tick(self, ctx):
        p = self.p
        mem = ctx.memory
        bins = mem.setdefault("bins", {})
        pend = mem.setdefault("pend", {})
        pev = mem.setdefault("pev", {})
        changed = self.resolve(ctx, bins, pend, pev)
        if changed or "c" not in mem:
            n_obs = sum(v[0] for v in bins.values())
            if n_obs >= 20:
                c, info = fit_scale(bins, p.bin_w)
                k = max(1.0, n_obs / max(1, mem.get("n_ev", 0)))       # strikes of one event share one S
                mem["c"] = [round(c, 4), round(math.sqrt(k / info), 4) if info > 0 else 9.0]
            else:
                mem["c"] = [1.0, 9.0]
        c, se = mem["c"]
        live = mem.get("n_ev", 0) >= p.min_events and abs(c - 1.0) >= p.z_crit * se
        groups = {}
        sset = set(p.series)
        for m in ctx.markets:
            if m.series not in sset or not m.und or m.close is None:
                continue
            tau = m.close - ctx.now
            if not (p.tau_lo <= tau <= p.tau_hi):
                continue
            st = m.strike or {}
            if st.get("type") not in ("greater", "greater_or_equal") or st.get("floor") is None:
                continue
            if m.yb is None or m.ya is None or m.ya - m.yb > p.max_spread + 1e-9:
                continue
            mid = (m.yb + m.ya) / 2.0
            if p.p_lo <= mid <= p.p_hi:
                groups.setdefault(f"{m.und}@{int(m.close)}", []).append((abs(mid - 0.5), m.id, m, mid))
        watch = list(pend)
        for key in sorted(groups):
            rows = sorted(groups[key], key=lambda r: (r[0], r[1]))
            if key not in pev and key not in mem.setdefault("seen", {}) and len(pend) < p.max_pending:
                mem["seen"][key] = rows[0][2].close
                pev[key] = 1
                for _, mid_id, m, mid in rows[: p.rec_per_event]:
                    pend[mid_id] = [round(norm_ppf(mid), 3), m.close, key]
                    watch.append(mid_id)
            if live and not ctx.limits.blocked:
                self.trade(ctx, rows, c)
        mem["seen"] = {k: v for k, v in mem.get("seen", {}).items() if v > ctx.now - 86400}
        if watch:
            ctx.watch(*watch[-20:])
        if ctx.tick % 12 == 0:
            ctx.log(f"shadow c={c:.3f} se={se:.3f} events={mem.get('n_ev', 0)} live={live}")

    def resolve(self, ctx, bins, pend, pev):
        """Move settled pending strikes into the z-bins. Returns True if anything changed."""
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

    def trade(self, ctx, rows, c):
        p = self.p
        done = ctx.memory.setdefault("done", {})
        for k in [k for k, v in done.items() if v < ctx.now]:
            del done[k]
        cap_m = p.mkt_frac * float(ctx.limits.market_loss or 0.0)
        cap_s = p.subj_frac * float(ctx.limits.subject_loss or 0.0)
        used = sum(ps.q * ps.avg for ps in ctx.positions.values() if ps.subj == ctx.subject(rows[0][2]))
        for _, mid_id, m, mid in rows:
            if mid_id in done:
                continue
            z = norm_ppf(mid)
            if abs(z) > p.z_max:
                continue
            fair = norm_cdf(c * z)
            for side, fs in (("Y", fair), ("N", 1.0 - fair)):
                ask = m.ask(side)
                if ask is None or not (0.03 <= ask <= 0.97):
                    continue
                if fs - ctx.cost_per(mid_id, ask) < p.min_edge:
                    continue
                q = int(min(p.qty, max(0.0, cap_m) / ask, max(0.0, cap_s - used) / ask))
                if q < 1:
                    continue
                ctx.buy(m.token(side), q, fair=round(fair, 4), limit=ask, tag="avg-window")
                used += q * ask
                done[mid_id] = m.close
                break
    # EVOLVE-BLOCK-END
