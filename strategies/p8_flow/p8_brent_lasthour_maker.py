"""Brent last-hour shoulder maker: on the daily Brent ladder, in the last hour before the close, the rungs priced 10-25c
YES carry a longshot premium. The bot never takes: it rests post-only NO bids (a NO bid at p is a YES offer at 1-p), joins or
improves the best NO bid by one tick, never above a conservative ceiling built from half the quoted YES mid, caps itself at
two nested rungs per close (one bet) and a fixed dollar loss per close, and holds to settlement. It sells nothing."""
import math

from engine.sdk import Strategy


class BrentLastHourMaker(Strategy):
    NAME = "Brent last-hour shoulder maker"
    POD = "P8"
    CADENCE = "fast"
    THESIS = ("Longshot premium on the upper shoulder of the daily Brent ladder in the last hour before the close: rungs "
              "priced 10-25c YES hit only about a fifth of their mid on 29 close days, because other traders overpay for "
              "the tail. The bot rests post-only NO bids (a YES offer) and is paid the spread only when somebody lifts it. "
              "Wrong if, after 8 settled events in which the bot filled, two or more events finished YES on a rung it holds "
              "NO, or the sum of its settlement P&L over those events is negative.")
    PARAMS = {
        "series": "KXBRENTD",
        "mid_lo": 0.10,           # YES mid band, lower edge (inclusive)
        "mid_hi": 0.25,           # upper edge (exclusive)
        "max_spread": 0.05,       # YES spread ya - yb, dollars
        "h_lo": 0.5,              # hours to close, window start
        "h_hi": 1.6,              # hours to close, window end
        "shrink": 0.5,            # fair YES = shrink * YES mid (realised rate is about a fifth of the mid)
        "min_margin": 0.04,       # dollars of margin after fee below 1 - fair_yes: the NO bid ceiling
        "improve_ticks": 3,       # improve the best NO bid by one tick only if the NO spread is at least this many ticks
        "lots": 10,               # contracts per rung
        "max_rungs": 2,           # rungs per event (nested rungs of one close are one bet)
        "event_cap": 20.0,        # dollars, worst-case loss per event (held cost plus this tick's resting bids)
        "ttl": 2,                 # slow ticks (30 min each) the resting order lives
    }
    BANDS = {"max_spread": [0.02, 0.08], "mid_hi": [0.15, 0.25], "h_hi": [0.8, 1.6], "lots": [0, 20], "shrink": [0.4, 0.8]}

    # EVOLVE-BLOCK-START
    @staticmethod
    def held_no(ctx, subj):
        """(contracts, dollars paid) of NO positions on this subject (one close of one ladder)."""
        n, cost = 0.0, 0.0
        for tok, pos in ctx.positions.items():
            if tok.endswith(":N") and pos.subj == subj:
                q = float(pos.q or 0.0)
                n += q
                cost += q * float(pos.avg or 0.0)
        return n, cost

    def eligible(self, ctx, m):
        """YES mid if the rung is inside the band and the window, else None."""
        p = self.p
        if m.series != p.series or not m.open or m.close is None:
            return None
        s = m.strike or {}
        if s.get("type") != "greater" or s.get("floor") is None:
            return None
        if m.yb is None or m.ya is None or not (0.0 < m.yb < m.ya < 1.0):
            return None
        if m.ya - m.yb > float(p.max_spread) + 1e-9:
            return None
        h = m.hours_left(ctx.now)
        if h is None or not (float(p.h_lo) <= h <= float(p.h_hi)):
            return None
        mid = (m.yb + m.ya) / 2.0
        if not (float(p.mid_lo) <= mid < float(p.mid_hi)):
            return None
        return mid

    def quote(self, ctx, m, fair_yes):
        """NO bid price: improve by a tick when the NO spread has room, else join; never above the ceiling, never crossing."""
        p = self.p
        tk = float(m.tick or 0.01)
        nb = m.nb if m.nb is not None else round(1.0 - m.ya, 4)
        na = m.na if m.na is not None else round(1.0 - m.yb, 4)
        if nb is None or na is None or nb <= 0.0:
            return None
        ceil = 1.0 - fair_yes - float(p.min_margin)
        ceil -= ctx.cost_per(m.id, ceil, maker=True) - ceil      # the maker fee (zero where none is charged) comes out of the margin
        ceil = math.floor(ceil / tk + 1e-9) * tk
        room = round((na - nb) / tk)
        px = nb + tk if room >= int(self.p.improve_ticks) else nb
        px = round(min(px, ceil), 4)
        if px < nb - 1e-9 or px >= na - 1e-9 or px <= 0.0:       # the ceiling is under the best bid: do not queue behind it
            return None
        return px

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        mult = lim.get("size_mult")
        blocked = bool(lim.get("blocked")) or (mult is not None and float(mult) <= 0)
        cur = {}
        for o in ctx.resting:
            if o.side == "buy":
                cur[o.inst] = o
        want = {}                                              # token -> (limit, qty, fair_yes)
        events = {}
        for m in ctx.markets:
            mid = self.eligible(ctx, m)
            if mid is not None:
                events.setdefault(ctx.subject(m), []).append((mid, m))
        lots = max(0, int(round(float(p.lots))))
        cap_mkt = lim.get("market_loss")
        for subj, lst in events.items():
            if blocked or lots < 1:
                break
            held_n, held_cost = self.held_no(ctx, subj)
            n_room = lots * int(p.max_rungs) - held_n          # contracts this event may still add
            sl = lim.get("subject_loss")
            d_room = min(float(p.event_cap), 1e9 if sl is None else float(sl)) - held_cost
            lst.sort(key=lambda t: -t[0])
            for mid, m in lst[: int(p.max_rungs)]:
                fair = round(float(p.shrink) * mid, 4)
                px = self.quote(ctx, m, fair)
                if px is None:
                    continue
                tok = m.token("N")
                have = ctx.pos(tok)
                cost = ctx.cost_per(m.id, px, maker=True)      # worst case of a NO buy: what it costs, fee included
                qty = min(lots - have, n_room, math.floor(d_room / cost + 1e-9))
                if cap_mkt is not None:
                    qty = min(qty, math.floor((float(cap_mkt) - have * cost) / cost + 1e-9))
                qty = int(qty)
                if qty < 1:
                    continue
                n_room -= qty
                d_room -= qty * cost
                want[tok] = (px, qty, fair)
        for tok, o in cur.items():                             # pull whatever is no longer wanted at this price
            w = want.get(tok)
            if w is None or abs(float(o.limit) - w[0]) > 1e-9 or float(o.qty) > w[1] + 1e-9:
                ctx.cancel(o.id)
        posted = 0
        for tok, (px, qty, fair) in want.items():
            o = cur.get(tok)
            if o is not None and abs(float(o.limit) - px) <= 1e-9 and float(o.qty) <= qty + 1e-9:
                continue                                       # same price, still resting: keep the queue position
            ctx.buy(tok, qty, fair, limit=px, post_only=True, ttl=int(p.ttl), tag="lasthour")
            posted += 1
        if want:
            ctx.log(f"quotes {len(want)} new {posted}")
    # EVOLVE-BLOCK-END
