"""Weekly Hormuz transit-count ladder: buy the rungs the count has already cleared, a day before the week ends.

The weekly series asks 'more than K transit calls through the strait in the week' on a ladder of about 15 rungs. One
day before the counted week closes the count so far already sits above the low rungs, but the ladder is quoted for the
whole week's range, so a rung that is cleared still trades at 85 to 97 cents. Once per weekly event, in a window of 26
to 20 hours before the end of the named week, the bot buys YES at the ask on up to two such rungs (YES mid 85-97c,
spread at most 5c, ask at most 97c) and holds to settlement. The week is dated from the ticker, never from the venue's
close (the venue closes about two and a half days after the count ends). Each order carries the rung's leave-one-out
monotone fit as its fair: a pool-adjacent-violators fit of P(count > K) on the OTHER rungs' mids, read at this rung's
strike, so the stated edge is whatever the neighbours imply and never a function of the price paid. The edge claim is
in the held-to-settlement outcome, not in the stated edge. Unproven: no loss yet in the in-sample candle quotes.
"""
import datetime
import math
import re

from engine.sdk import Strategy

# EVOLVE-BLOCK-START
RUNG_ID = re.compile(r"^(?:K:)?(KXHORMUZWEEKLY)-(\d{2})([A-Z]{3})(\d{2})-T(\d+(?:\.\d+)?)$")
MONTHS = "JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC"
EPOCH_DAY = datetime.date(1970, 1, 1).toordinal()


def parse_rung(mid):
    """(series, event end unix s, strike) of a rung id, or None. The counted week ends with the named day (UTC)."""
    mt = RUNG_ID.match(mid or "")
    if mt is None:
        return None
    k = MONTHS.find(mt.group(3))
    if k < 0 or k % 3:
        return None
    try:
        day = datetime.date(2000 + int(mt.group(2)), k // 3 + 1, int(mt.group(4))).toordinal()
    except ValueError:
        return None
    return mt.group(1), float((day - EPOCH_DAY + 1) * 86400), float(mt.group(5))


def pav_down(ys, ws):
    """Weighted pool-adjacent-violators: the non-increasing sequence closest to ys (in order of rising strike)."""
    blocks = []                                       # [mean, weight, count]
    for y, w in zip(ys, ws):
        blocks.append([y, w, 1])
        while len(blocks) > 1 and blocks[-2][0] < blocks[-1][0]:
            b = blocks.pop()
            a = blocks[-1]
            tw = a[1] + b[1]
            a[0] = (a[0] * a[1] + b[0] * b[1]) / tw
            a[1] = tw
            a[2] += b[2]
    out = []
    for mean, _, n in blocks:
        out.extend([mean] * n)
    return out


def loo_fair(ks, ps, i):
    """P(count > K_i) from a monotone fit to the other rungs, interpolated in K between its two neighbours; None at
    the ends of the ladder (an extrapolation is not a fair)."""
    idx = [j for j in range(len(ks)) if j != i]
    if len(idx) < 4 or not (ks[idx[0]] < ks[i] < ks[idx[-1]]):
        return None
    fit = pav_down([ps[j] for j in idx], [1.0] * len(idx))
    lo = max(t for t, j in enumerate(idx) if ks[j] < ks[i])
    hi = min(t for t, j in enumerate(idx) if ks[j] > ks[i])
    k0, k1 = ks[idx[lo]], ks[idx[hi]]
    f = fit[lo] + (fit[hi] - fit[lo]) * (ks[i] - k0) / (k1 - k0)
    return min(0.99, max(0.01, f))


class HormuzWeekFav(Strategy):
    NAME = "Hormuz weekly cleared favourites"
    POD = "P7"
    CADENCE = "slow"
    THESIS = ("The weekly Hormuz transit-count ladder is quoted for the whole week's range, so a day before the week "
              "ends its rungs the count has already cleared (YES mid 85-97c) are under-priced favourites: the move "
              "left is small and the ladder is too wide for it. Once per weekly event, 26 to 20 hours before the "
              "named week ends, I buy YES at the ask on at most two such rungs and hold to settlement. The other "
              "side is retail and makers pricing the week's range, not the hours left. Fair is the rung's leave-one-"
              "out monotone ladder fit, never a function of my price. UNPROVEN: no loss yet in the in-sample candle "
              "quotes (loss-rate bound 19%, break-even 6.2%). Wrong if the first week-event loses a favourite, or "
              "two favourites are lost in different weeks, or the median displayed size at the ask is under 10 "
              "contracts in half of the bets.")
    PARAMS = {"win_lo_h": 20.0, "win_hi_h": 26.0, "mid_lo": 0.85, "mid_hi": 0.97, "max_spread": 0.05,
              "max_ask": 0.97, "max_rungs": 2, "max_contracts": 150, "loss_budget_usd": 250.0, "min_rungs": 6,
              "max_quote_spread": 0.30}
    BANDS = {"win_lo_h": [18.0, 22.0], "win_hi_h": [24.0, 28.0], "mid_lo": [0.85, 0.92], "mid_hi": [0.93, 0.97],
             "max_spread": [0.02, 0.05], "max_ask": [0.93, 0.97], "max_rungs": [1, 2],
             "max_contracts": [0, 150], "loss_budget_usd": [0.0, 250.0]}

    def event_room_usd(self, ctx, mult):
        """Worst-case dollars this event may risk: the budget, scaled, and inside the per-market and subject limits."""
        lim = ctx.limits
        mkt = lim.market_loss if lim and lim.market_loss else 0.005 * ctx.equity
        subj = lim.subject_loss if lim and lim.subject_loss else 3.0 * mkt
        return max(0.0, min(self.p.loss_budget_usd * mult, 0.9 * subj * mult))

    def on_tick(self, ctx):
        lim = ctx.limits
        if lim and lim.blocked:
            return
        mult = (lim.size_mult or 1.0) if lim and lim.size_mult else 1.0
        mem = ctx.memory
        done = mem.setdefault("done", {})              # event -> unix s of the entry tick: one entry per event, never an add (so never after a loss)
        events = {}
        for m in ctx.markets:
            pr = parse_rung(m.id)
            if pr is None or not m.strike or m.strike.get("type") != "greater":
                continue
            events.setdefault(m.event, []).append((m, pr[1], pr[2]))
        for ev, rs in events.items():
            end = rs[0][1]
            h = (end - ctx.now) / 3600.0
            if ev in done or not (self.p.win_lo_h <= h <= self.p.win_hi_h):
                continue
            if any(ctx.pos(m.token("Y")) > 0 or ctx.pos(m.token("N")) > 0 for m, _, _ in rs):
                done[ev] = ctx.now
                continue
            two = sorted(((k, m, (m.yb + m.ya) / 2.0) for m, _, k in rs
                          if m.yb and m.ya and m.ya > m.yb and m.ya - m.yb <= self.p.max_quote_spread + 1e-9),
                         key=lambda x: x[0])
            if len(two) < self.p.min_rungs:
                continue
            ks, ps = [x[0] for x in two], [x[2] for x in two]
            cands = []
            for i, (k, m, mid) in enumerate(two):
                if not (self.p.mid_lo <= mid <= self.p.mid_hi):
                    continue
                if m.ya - m.yb > self.p.max_spread + 1e-9 or m.ya > self.p.max_ask + 1e-9:
                    continue
                f = loo_fair(ks, ps, i)
                if f is None:
                    continue
                cands.append((m.ya - m.yb, m.ya, m, f))
            if not cands:
                continue
            cands.sort(key=lambda c: (c[0], c[1]))
            pick = cands[:int(self.p.max_rungs)]
            room = self.event_room_usd(ctx, mult)
            placed = 0
            for spread, ask, m, f in pick:
                usd = room / len(pick)
                lim_m = lim.market_loss if lim and lim.market_loss else 0.005 * ctx.equity
                usd = min(usd, 0.9 * lim_m * mult)
                qty = int(min(math.floor(usd / ask), self.p.max_contracts * mult, m.yas or 0))
                if qty < 1:
                    continue
                net = f - ctx.cost_per(m.id, ask)             # stated edge after fee: about zero by design (fair ~ the ladder)
                ctx.buy(m.token("Y"), qty, f, limit=ask, tag="cleared fav h%.1f net %.3f" % (h, net))
                ctx.cancel_all(m.id)
                mem.setdefault("sizes", []).append(float(m.yas or 0))
                placed += 1
            if placed:
                done[ev] = ctx.now
                ctx.log("hormuz week %s: %d favourites, hours left %.1f" % (ev[-8:], placed, h))
    # EVOLVE-BLOCK-END
