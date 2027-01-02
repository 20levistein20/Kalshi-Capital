"""Six daily ladders, the last two hours before the settle: REST a NO bid on the cheap 'above' rungs, never take.

A declared mutant of p8_daily_shoulder_pool (the taker file of the cell HO-FUND-005 confirmed out of sample: NO on
rungs with a YES mid of 10-25c, a quote at most 5c wide, on KXAAAGASD, KXBRENTD, KXDIESELD, KXGOLDD, KXSILVERD and
KXWTI). One thing changes: how the NO is bought. The parent lifts the NO ask, pays the spread and the taker fee and
is cut to half the displayed size (about 200 contracts an event fund-wide: the cell as a taker is worth $90 to $170 a
week). This file posts a post-only NO bid ONE TICK INSIDE the best NO bid (first in line, a YES offer one tick under
the best YES ask), only where the spread leaves room for it, and waits for the buyer of the cheap YES to come to it.
It keeps the spread and pays no maker fee; what it gives up is the choice of moment: a resting bid is filled when
somebody wants the YES, and that somebody is sometimes right (the fund's 15-minute metals maker lost 19c a contract
that way, and P8-07's one stale-book fill lost its whole lot). So the window opens earlier than the parent's (2 h, a
resting order needs time to be met; the taker cell is +4c two hours out, +7c one hour out), every guard is in the
file before its first seat (six series only, a two-sided quote at most 5c wide, the cell's band re-read every fast
tick and the bid pulled the tick the rung leaves it or the window ends, a ceiling under the fair, orders that expire
by themselves), and the caps count what is resting as if it were filled.

Nothing else changes: the settle instant (the WTI daily is decided four hours before its stated close), two rungs
an event, the event, group and open caps, the fair (a fixed shrink of the rung's own mid), no exits, no perp, no
read of settled results.
"""
import math

from engine.sdk import Strategy


class DailyShoulderPoolMaker(Strategy):
    NAME = "Pooled daily shoulder NO, post-only"
    POD = "P8"
    CADENCE = "fast"
    THESIS = ("In the last hours before a daily commodity ladder's outcome is fixed (AAA gasoline and diesel, Brent, "
              "WTI, gold, silver), rungs priced 10-25c for YES hit less often than they are priced: +8.25c a contract "
              "for a taker of NO on 124 hold-out close days (HO-FUND-005, t 5.61). The other side is the retail "
              "buyer of a cheap late ticket. A taker of NO pays that buyer's counterparty the spread and the fee and "
              "gets half the displayed size; this bot IS the counterparty: it rests a post-only NO bid one tick "
              "inside the best NO bid and holds what it is given to the print. The risk is adverse selection: the "
              "bid is hit hardest when the ladder is about to move through the rung, so a filled contract can be "
              "worth less than the cell's average. Wrong if after 20 settled close days with a fill the realised net "
              "per contract is not above 0, OR its filled contracts lose on a larger share of events than the taker "
              "file's on the same close days by 5 points or more, OR 4 of any 10 consecutive settled close days "
              "lose, OR after 10 close days it has filled under 5 contracts a quoted rung (nobody comes).")
    PARAMS = {"h_lo": 0.5, "h_hi": 2.0, "max_spread": 0.05, "mid_lo": 0.10, "mid_hi": 0.25,
              "shrink": 0.55, "edge_min": 0.01, "px_cap": 0.93, "max_rungs": 2, "min_room_ticks": 2,
              "max_lots": 100, "ttl": 2,
              "event_cap_usd": 150.0, "group_cap_usd": 200.0, "open_cap_usd": 450.0,
              "settle_lag_s": {"KXWTI": 14400.0}, "settle_lag_since": {"KXWTI": 1797636600.0}}
    BANDS = {"h_lo": [0.4, 0.6], "h_hi": [1.25, 2.0], "max_spread": [0.02, 0.05], "mid_hi": [0.20, 0.25],
             "shrink": [0.45, 0.70], "edge_min": [0.0, 0.03], "max_lots": [0, 100], "event_cap_usd": [0.0, 300.0],
             "group_cap_usd": [0.0, 400.0], "open_cap_usd": [0.0, 900.0]}

    # EVOLVE-BLOCK-START
    GROUPS = {"KXWTI": "crude", "KXBRENTD": "crude", "KXAAAGASD": "fuel", "KXDIESELD": "fuel",
              "KXGOLDD": "metals", "KXSILVERD": "metals"}

    def settle_at(self, m):
        """The instant the rung's outcome is fixed: the record's own stamp, else the close less the series' lag."""
        st = m.get("st")
        if isinstance(st, (int, float)) and st > 0:
            return float(st)
        lag = (self.p.get("settle_lag_s") or {}).get(m.series) or 0.0
        since = (self.p.get("settle_lag_since") or {}).get(m.series) or 0.0
        return m.close - lag if lag and m.close >= since else m.close

    def in_cell(self, m):
        """The rung's YES mid when it is inside the cell (an 'above' rung, two-sided, tight, 10-25c), else None."""
        if ((m.get("strike") or {}).get("type")) != "greater":
            return None
        yb, ya = m.yb, m.ya
        if yb is None or ya is None or not (0.0 < yb < ya < 1.0):
            return None
        if round(ya - yb, 4) > self.p.max_spread + 1e-9:
            return None
        mid = 0.5 * (yb + ya)
        return mid if self.p.mid_lo - 1e-9 <= mid < self.p.mid_hi - 1e-9 else None

    def quote(self, ctx, m, p_yes):
        """The NO bid, one tick inside the best NO bid, or None: no room in the spread, over the ceiling, or crossing."""
        p = self.p
        tk = float(m.get("tick") or 0.01)
        nb, na = round(1.0 - m.ya, 4), round(1.0 - m.yb, 4)     # a YES ask is a NO bid and a YES bid a NO ask
        if round((na - nb) / tk) < int(p.min_room_ticks):
            return None                                         # a one-tick spread: the only free seat is the queue's end
        px = round(nb + tk, 4)
        ceil = min(float(p.px_cap), 1.0 - p_yes - float(p.edge_min))
        while ceil > 0 and ctx.cost_per(m.id, ceil, maker=True) > 1.0 - p_yes - float(p.edge_min) + 1e-9:
            ceil = round(ceil - tk, 4)                          # a maker fee, where one is charged, comes out of the edge
        if px > ceil + 1e-9 or px >= na - 1e-9 or px <= 0.0:
            return None
        return px

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        blocked = lim.get("blocked")
        mult = min(1.0, lim.get("size_mult") if lim.get("size_mult") is not None else 1.0)
        cur = {o.inst: o for o in ctx.resting if o.side == "buy"}
        if blocked or mult <= 0:
            for o in cur.values():
                ctx.cancel(o.id)
            ctx.log(f"poolmaker blocked: {blocked or 'size 0'}; pulled {len(cur)}")
            return

        events = {}
        for m in ctx.markets:
            if m.series not in self.GROUPS or not m.close or m.close <= ctx.now:
                continue
            settle = self.settle_at(m)
            h = (settle - ctx.now) / 3600.0
            if h < p.h_lo - 1e-9 or h > p.h_hi + 1e-9:
                continue                                        # decided, too close to the print, or not yet in the window
            events.setdefault((settle, m.event, m.series), []).append(m)

        held_ev, held_grp, held_all = {}, {}, 0.0               # dollars already paid for NO rungs still open
        for tok, pos in ctx.positions.items():
            if not tok.endswith(":N") or pos.q <= 0:
                continue
            hm = ctx.get(tok)
            ev = (pos.get("mm") or {}).get("event") or (hm.event if hm is not None else None) \
                or tok[:-2].rsplit("-", 1)[0]
            grp = self.GROUPS.get(ev.split(":")[-1].split("-")[0])
            cost = pos.q * (pos.avg or 0.0)
            held_ev[ev] = held_ev.get(ev, 0.0) + cost
            if grp:
                held_grp[grp] = held_grp.get(grp, 0.0) + cost
            held_all += cost

        want = {}                                               # NO token -> (limit, qty, fair P(YES))
        seen = []                                               # rungs in the cell: their depth and prints next tick
        n_cell = n_noroom = 0
        for (settle, ev, series), rungs in sorted(events.items(), key=lambda kv: kv[0]):
            cands = []
            for m in rungs:
                mid = self.in_cell(m)
                if mid is None:
                    continue
                n_cell += 1
                seen.append(m.id)
                p_yes = round(p.shrink * mid, 4)                # fair P(YES), the SDK's convention for a NO buy too
                px = self.quote(ctx, m, p_yes)
                if px is None:
                    n_noroom += 1
                    continue
                unit = ctx.cost_per(m.id, px, maker=True)       # all of it is at risk on a NO held to the print
                cands.append((-((1.0 - p_yes) - unit), m.id, m, px, p_yes, unit))
            cands.sort(key=lambda c: (c[0], c[1]))
            cands = cands[:int(p.max_rungs)]
            if not cands:
                continue
            grp = self.GROUPS[series]
            rung_usd = p.event_cap_usd * mult / max(1, int(p.max_rungs))
            for _, _, m, px, p_yes, unit in cands:
                tok = m.token("N")
                have = ctx.pos(tok)
                room = min(p.event_cap_usd * mult - held_ev.get(ev, 0.0),
                           p.group_cap_usd * mult - held_grp.get(grp, 0.0),
                           p.open_cap_usd * mult - held_all,
                           rung_usd - have * unit)
                if lim.get("subject_loss") is not None:
                    room = min(room, lim.get("subject_loss") - held_ev.get(ev, 0.0))
                if lim.get("market_loss") is not None:
                    room = min(room, lim.get("market_loss") - have * unit)
                qty = min(int(math.floor(room / unit + 1e-9)) if unit > 0 else 0, int(p.max_lots) - int(have))
                if qty < 1:
                    continue
                want[tok] = (px, qty, p_yes)
                spent = qty * unit                              # a resting bid counts against the caps as if filled
                held_ev[ev] = held_ev.get(ev, 0.0) + spent
                held_grp[grp] = held_grp.get(grp, 0.0) + spent
                held_all += spent

        pulled = posted = 0
        for tok, o in cur.items():                              # pull whatever is not wanted at this price and size
            w = want.get(tok)
            if w is None or abs(float(o.limit) - w[0]) > 1e-9 or float(o.qty) > w[1] + 1e-9:
                ctx.cancel(o.id)
                pulled += 1
        for tok, (px, qty, p_yes) in sorted(want.items()):
            o = cur.get(tok)
            if o is not None and abs(float(o.limit) - px) <= 1e-9 and float(o.qty) <= qty + 1e-9:
                continue                                        # same price, still resting: keep the place in line
            ctx.buy(tok, qty, p_yes, limit=px, post_only=True, ttl=int(p.ttl), tag="poolmaker")
            posted += 1
        if seen:
            ctx.watch(*([tok[:-2] for tok in sorted(want)] + sorted(seen))[:20])
        if events or cur:
            ctx.log(f"poolmaker events {len(events)} rungs-in-cell {n_cell} no-room {n_noroom} quotes {len(want)} "
                    f"new {posted} pulled {pulled} held ${sum(q.q * (q.avg or 0.0) for q in ctx.positions.values()):.0f}")
    # EVOLVE-BLOCK-END
