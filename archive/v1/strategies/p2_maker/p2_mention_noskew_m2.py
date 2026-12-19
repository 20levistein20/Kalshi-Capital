"""P2 Maker / MAKER-003 m2 (parent P2-03, p2_mention_noskew; W51 evolution, CIO ruling R5 2026-12-14): NO-skewed
two-sided quotes in single-name earnings-call mention markets. One change versus P2-03: the settle-horizon window.
P2-03 quotes a strike only while its expiration is <= 20 days away (roster override). Kalshi lists some calls with a
far fallback expiration (GIS Dec 16 exp 2027-03-31; MU Dec 17 exp 2027-03-17, call + 90 d), which P2-03 never quotes.
m2 quotes ONLY events listed far: expiration minus the call day > 20.5 d, and expiration <= 120 d from now. Keyed on the
listing (exp - call day), not on exp - now, so a call never passes from one bot to the other mid-window: P2-03 stops at
call day 04:00Z, so it can only quote events with exp - call day < 20.17 d. The two bots never share a call or a strike,
and m2's ledger line measures far-expiry listings alone (pods/P2/research/2026-12-14-p203-horizon-census.md).
Everything else (call-date lead and cutoff, bands, lean, guards, sizing) is P2-03 unchanged.


Idea: research/ideas/MAKER-003.md. In single-name Kalshi markets takers buy YES ~60% of the time while ~31%
settle YES, and makers earn ~1.9c per contract (Bartlett & O'Hara). Earnings-mention series charge no maker fee.
We quote both sides of strikes priced 15-85c with a 3c+ spread, leaning toward being short YES (long NO):
fair f = mid - 1c, bid f - 1.5c, ask f + 1c. We are off the book from 00:00 ET of the call date, because live-
call trading is where makers get picked off.

Market selection is by series prefix only. The call date is read from the event ticker's date code. In the
synthetic world the generic KXSIM* events stand in for the shape (one dated event of several strikes).

Guards: one call is one subject (worst case <= subj cap; <= mkt cap per strike); long YES capped at 30 per
strike (the skew wants NO); a flow guard that pulls a strike for 60 minutes when the last 20 prints are 70%+
one-sided (a VPIN-style informed-flow signal); a 1c fade after any sweep of our level; size <= 25% of 24h
volume because thin books mean our quotes can be the market.
"""
import math
import re
from datetime import datetime, timezone

from engine.sdk import Strategy, worst_loss

CODE = re.compile(r"-(\d{2})(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{2})")
MON = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


def call_day(event):
    g = CODE.search(str(event or ""))
    if g is None:
        return None
    try:
        return datetime(2000 + int(g.group(1)), MON.index(g.group(2)) + 1, int(g.group(3)),
                        tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


class MentionNoSkewMaker(Strategy):
    NAME = "Mention NO-skew maker"
    POD = "P2"
    CADENCE = "fast"
    THESIS = ("YES-biased retail takers overbuy single-name mention strikes (B&O: takers buy YES 60%, 31% settle "
              "YES; makers earn ~1.9c/contract), and earnings-mention series charge no maker fee. We quote both "
              "sides with a 1c NO lean and leave before the call, when informed flow arrives; the other side is "
              "YES-optimistic retail. Wrong if, after 20 distinct calls and 800 filled contracts, the mean signed "
              "markout at settlement is below +0.25c per contract, or net P&L falls below -$300.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXEARNINGSMENTION", "KXSIMTECH", "KXSIMCULT", "KXSIMPOL"],
        "lead_days": 6,
        "cutoff_utc_h": 4,
        "settle_days": [20.5, 120],
        "mid_band": [0.15, 0.85],
        "min_spread": 0.03,
        "lean": 0.01,
        "bid_off": 0.015,
        "ask_off": 0.01,
        "min_net": 0.005,
        "size": 15,
        "vol_share": 0.25,
        "max_long_yes": 30,
        "subj_frac": 0.015,
        "mkt_frac": 0.005,
        "flow_n": 20,
        "flow_imb": 0.7,
        "flow_pull_ticks": 30,
        "fade": 0.01,
        "fade_ticks": 5,
        "max_strikes": 10,
        "ttl": 20,
    }

    def eligible(self, ctx, m):
        p = self.p
        if m.yb is None or m.ya is None or (m.fee or [0, 0, 0])[2]:
            return False
        d = call_day(m.event)
        if d is None or d - ctx.now > p.lead_days * 86400.0 or ctx.now >= d + p.cutoff_utc_h * 3600.0:
            return False
        end = m.exp or m.close
        if end is None or end - d <= p.settle_days[0] * 86400.0 or end - ctx.now > p.settle_days[1] * 86400.0:
            return False
        mid = (m.yb + m.ya) / 2.0
        return p.mid_band[0] <= mid <= p.mid_band[1] and m.ya - m.yb >= p.min_spread - 1e-9

    def flow_guard(self, ctx, tape, pulled):
        """Roll the last N taker sides per strike; pull a strike whose flow is too one-sided."""
        p = self.p
        for mid in sorted(tape):
            s = tape[mid] + "".join("y" if pr.get("side") == "yes" else "n"
                                    for pr in sorted(ctx.trades(mid), key=lambda r: r.get("ts") or 0))
            s = s[-p.flow_n:]
            tape[mid] = s
            if abs(s.count("y") - s.count("n")) / float(p.flow_n) >= p.flow_imb:
                pulled[mid] = ctx.tick + p.flow_pull_ticks

    def on_tick(self, ctx):
        p, tick = self.p, ctx.tick
        mem = ctx.memory
        pulled = {k: v for k, v in (mem.get("pulled") or {}).items() if v > tick}
        fade = {k: v for k, v in (mem.get("fade") or {}).items() if v > tick}
        quoted = mem.get("quoted") or {}
        live = [m for m in ctx.series(*p.series) if self.eligible(ctx, m)]
        live.sort(key=lambda m: (-(m.vol24 or 0.0), m.id))
        live = live[: p.max_strikes]
        tape = {m.id: (mem.get("tape") or {}).get(m.id, "") for m in live}
        self.flow_guard(ctx, tape, pulled)
        for mid in sorted(quoted):
            lo, hi = quoted[mid]
            for pr in ctx.trades(mid):
                if pr.get("side") == "no" and lo is not None and pr["yp"] <= lo + 1e-9:
                    fade[mid + "|b"] = tick + p.fade_ticks
                elif pr.get("side") == "yes" and hi is not None and pr["yp"] >= hi - 1e-9:
                    fade[mid + "|a"] = tick + p.fade_ticks

        orders, now_quoted, books = [], {}, {}
        for m in live:
            if m.id in pulled:
                continue
            subj = ctx.subject(m)
            if subj not in books:
                books[subj] = [(z.mm, t[-1], z.q, z.q * z.avg + (z.fee or 0.0))
                               for t, z in sorted(ctx.positions.items()) if z.subj == subj]
            book = books[subj]
            tk = m.tick or 0.01
            f = (m.yb + m.ya) / 2.0 - p.lean
            bid = math.floor((f - p.bid_off - (p.fade if (m.id + "|b") in fade else 0.0)) / tk + 1e-9) * tk
            ask = math.ceil((f + p.ask_off + (p.fade if (m.id + "|a") in fade else 0.0)) / tk - 1e-9) * tk
            bid = round(min(bid, m.ya - tk), 4)
            ask = round(max(ask, m.yb + tk), 4)
            size = max(0, int(min(p.size, p.vol_share * (m.vol24 or 0.0))))
            if size < 1:
                continue
            ylong, nlong = ctx.pos(m.token("Y")), ctx.pos(m.token("N"))
            cap_s = min(p.subj_frac * ctx.equity, 1e9 if ctx.limits.subject_loss is None else ctx.limits.subject_loss)
            cap_m = min(p.mkt_frac * ctx.equity, 1e9 if ctx.limits.market_loss is None else ctx.limits.market_loss)
            # bid side: unwind NO first, else buy YES up to the long-YES cap
            if bid > 0:
                if nlong >= 1:
                    orders.append(("sell", m.token("N"), round(1.0 - bid, 4), int(min(nlong, size)), f))
                elif ylong < p.max_long_yes:
                    q = self.room(ctx, m, book, "Y", bid, f, min(size, p.max_long_yes - ylong), cap_s, cap_m)
                    if q:
                        orders.append(("buy", m.token("Y"), bid, q, f))
            # ask side: unwind YES first, else buy NO (the side the lean wants)
            if ask < 1:
                if ylong >= 1:
                    orders.append(("sell", m.token("Y"), ask, int(min(ylong, size)), f))
                else:
                    q = self.room(ctx, m, book, "N", round(1.0 - ask, 4), 1.0 - f, size, cap_s, cap_m)
                    if q:
                        orders.append(("buy", m.token("N"), round(1.0 - ask, 4), q, f))
            now_quoted[m.id] = [bid, ask]

        self.place(ctx, orders)
        ctx.watch(*[m.id for m in live])
        mem.update(pulled=pulled, fade=fade, quoted=now_quoted, tape=tape)
        if orders:
            ctx.log(f"{len(now_quoted)} strikes, {len(orders)} quotes, {len(pulled)} pulled by flow")

    def room(self, ctx, m, book, side, px, fair_side, want, cap_s, cap_m):
        """Contracts that fit the subject and market caps, if the edge clears the maker fee."""
        cost = ctx.cost_per(m.id, px, maker=True)
        if fair_side - cost < self.p.min_net:
            return 0
        q = int(min(want, (cap_s - worst_loss(book)) / cost,
                    (cap_m - worst_loss([b for b in book if b[0]["id"] == m.id])) / cost))
        if q >= 1:
            book.append(({"id": m.id, "event": m.event, "mx": m.mx}, side, q, q * cost))
        return max(0, q)

    def place(self, ctx, orders):
        todo = {(o[0], o[1]): o for o in orders}
        for r in ctx.resting:
            o = todo.get((r.side, r.inst))
            if o is not None and abs(r.limit - o[2]) < 1e-9 and r.qty <= o[3]:
                todo.pop((r.side, r.inst))
            else:
                ctx.cancel(r.id)
        for k in sorted(todo):
            side, tok, px, q, f = todo[k]
            if side == "buy":
                ctx.buy(tok, q, f, limit=px, post_only=True, ttl=self.p.ttl, tag="mm-mention")
            else:
                ctx.sell(tok, q, limit=px, post_only=True, ttl=self.p.ttl, tag="mm-mention-inv", fair=f)
    # EVOLVE-BLOCK-END
