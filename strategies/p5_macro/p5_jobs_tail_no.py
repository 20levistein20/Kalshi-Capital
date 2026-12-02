"""P5 Macro: maker-side seller of the LOWER tails of the jobs and GDP ladders (idea LONGSHOT-003, macro leg,
re-cut so that it does not double P1's book).

P1's p1_macro_tail_no already sells the UPPER surprise tails of the same releases (NO on 4-15c YES of the
"above K" strikes: strong payrolls, high U3, hot GDP). This bot takes the opposite tail of each number:
the low-side strikes whose "below K" outcome (weak payrolls, low U3, weak revisions, weak GDP) trades at
4-15c. On an "above K" ladder that tail is the NO side, so we sell it by resting a post-only YES bid at
the touch (1 - NO ask = the best YES bid) at 85-96c; on a "below K" ladder the tail is YES and we rest a
NO bid. Per Burgi/Deng/Whelan, economics shows a significant favourite-longshot slope (0.034***): the
cheap tail settles less often than its price, whichever side of the number it sits on. Together with
P1 the fund holds a two-sided (strangle-like) macro tail book instead of a doubled one-sided one.

Only maker-free or low-fee strikes are quoted: the maker fee at the order size must be at most 0.25c a
contract (KXJOBREVISIONS and KXJOBLESSCLAIMS charge none; KXPAYROLLS/KXU3/KXGDP charge 0.0175*P*(1-P),
which is small at 85-96c). These ladders close before the 08:30 ET release, so a resting bid never
faces the print; quotes are pulled from 10 minutes before to 30 minutes after ADP (Wednesday 08:15 ET)
and weekly jobless claims (Thursday 08:30 ET). No entries in the last 12 hours, hold to settlement,
ladders closing within 14 days only.

One release is one bet: markets that close in the same hour share one cap, on top of the engine's
subject cap; every cap counts resting buys as well as positions. A release freezes (quotes pulled, no
adds) when any held position's bid falls 4c below its cost; a bid is never raised above the average
already paid. Lots are at least 25 so the cent rounding of the fee stays small.
"""
import math
from datetime import datetime, timezone

from engine.sdk import Strategy

DOWN = ("greater", "greater_or_equal")
UP = ("less", "less_or_equal")


class JobsTailNo(Strategy):
    NAME = "Jobs & GDP lower-tail seller"
    POD = "P5"
    CADENCE = "fast"
    THESIS = ("LONGSHOT-003, lower-tail leg. Takers buying cheap downside tails on payrolls, U3, revisions, GDP "
              "and claims (recession hedgers, narrative traders) overpay, as economics shows a significant "
              "favourite-longshot slope; P1 already sells the upper tails, so this bot sells the lower ones and the "
              "fund's macro tail book is two-sided. We are the maker on the other side: a post-only bid at the touch "
              "on the 85-96c favourite side of each 4-15c lower tail, maker-free or low-fee strikes only, pulled "
              "around ADP and claims; the ladders close before the print. Wrong if, after 150 or more settled fills "
              "across 10 or more releases, the z-score of (sum of tail prices minus tail outcomes) is below zero, "
              "or cumulative net P&L falls below -$300.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXPAYROLLS", "KXU3", "KXJOBREVISIONS", "KXGDP", "KXJOBLESSCLAIMS"],
        "lo": 0.04,                 # band of the lower tail's ask
        "hi": 0.15,
        "over": 0.20,               # planning overpricing of the tail: P(tail) = tail ask x (1 - over)
        "min_edge": 0.005,
        "max_fee": 0.0025,          # maker fee per contract at the order size (maker-free or low-fee only)
        "min_days": 0.5,
        "max_days": 14,
        "blackouts": [[2, 815], [3, 830]],   # [weekday Mon=0, HHMM ET] of correlated pre-releases
        "pre_min": 10,
        "post_min": 30,
        "qty": 50,
        "min_qty": 25,
        "mkt_frac": 0.005,
        "release_frac": 0.015,
        "freeze_move": 0.04,
        "ttl": 4,
    }

    def lower_tail(self, m):
        """(our side, tail ask) when this strike's LOWER tail is the cheap side, else (None, None).
        "Above K": the tail (X <= K) is NO, we buy YES. "Below K": the tail (X < K) is YES, we buy NO."""
        typ = (m.strike or {}).get("type")
        if typ in DOWN:
            return "Y", m.na
        if typ in UP:
            return "N", m.ya
        return None, None

    def on_tick(self, ctx):
        mem = ctx.memory
        frozen = mem.setdefault("frozen", {})
        for k in sorted(frozen):
            if frozen[k] <= ctx.now:
                del frozen[k]
        mine = [o for o in ctx.resting if o.side == "buy" and "jobs low tail" in (o.tag or "")]
        if self.blackout(ctx.now):
            for o in mine:
                ctx.cancel(o.id)
            ctx.log("pre-release blackout: quotes pulled")
            return
        series = set(self.p.series)
        groups = {}
        for m in sorted(ctx.markets, key=lambda x: x.id):
            if m.series in series and m.close is not None:
                groups.setdefault(str(int(m.close // 3600)), []).append(m)
        spent_m, spent_g, spent_s = {}, {}, {}

        def add(mid, close, subj, c):
            g = str(int((close or 0) // 3600))
            spent_m[mid] = spent_m.get(mid, 0.0) + c
            spent_g[g] = spent_g.get(g, 0.0) + c
            spent_s[subj] = spent_s.get(subj, 0.0) + c

        for tok, pos in ctx.positions.items():
            add(tok[:-2], pos.close, pos.subj, pos.q * pos.avg)
        for o in ctx.resting:                  # resting buys are exposure too: count them in every cap
            if o.side == "buy":
                add(o.inst[:-2], (o.mm or {}).get("close"), o.subj, o.qty * o.limit)
        live = {}
        for o in mine:
            live.setdefault(o.inst, []).append(o)
        eq = max(0.0, ctx.equity or 0.0)
        cap_m = min(ctx.limits.market_loss or 0.0, self.p.mkt_frac * eq)
        cap_g = self.p.release_frac * eq
        cap_s = ctx.limits.subject_loss or 0.0
        keep = set()
        for g in sorted(groups):
            ms = groups[g]
            close = min(m.close for m in ms)
            if self.adverse(ctx, ms):
                frozen[g] = close
                ctx.log(f"freeze release closing {int(close)}")
            days = (close - ctx.now) / 86400.0
            if g in frozen or days < self.p.min_days or days > self.p.max_days or ctx.limits.blocked:
                continue
            for m in ms:
                side, tail = self.lower_tail(m)
                if side is None or tail is None or m.ya is None or m.yb is None:
                    continue
                if not (self.p.lo <= tail <= self.p.hi):
                    continue
                tok = m.token(side)
                px = round(1.0 - tail, 2)              # join the touch on our side
                if px >= (m.ya if side == "Y" else (m.na or 1.0)) - 1e-9:
                    continue
                if ctx.pos(tok) > 0:
                    px = min(px, math.floor(ctx.positions[tok].avg * 100 + 1e-9) / 100.0)
                p_tail = tail * (1.0 - self.p.over)
                fair = 1.0 - p_tail if side == "Y" else p_tail          # always P(YES)
                p_side = 1.0 - p_tail
                if p_side - ctx.cost_per(m.id, px, maker=True) < self.p.min_edge:
                    continue
                have = live.get(tok) or []
                if any(abs(o.limit - px) < 1e-9 and (o.exp or 0) - ctx.tick > 1 for o in have):
                    keep.add(tok)
                    continue
                subj = ctx.subject(m)
                freed = sum(o.qty * o.limit for o in have)            # replaced below: not double-counted
                room = min(cap_m - spent_m.get(m.id, 0.0), cap_g - spent_g.get(g, 0.0),
                           cap_s - spent_s.get(subj, 0.0)) + freed
                qty = int(min(self.p.qty, room / px))
                if qty < self.p.min_qty or ctx.fee(m.id, px, qty, maker=True) / qty > self.p.max_fee + 1e-9:
                    continue
                for o in have:
                    ctx.cancel(o.id)
                ctx.buy(tok, qty, round(fair, 4), limit=px, post_only=True, ttl=self.p.ttl, tag="jobs low tail")
                for d, k in ((spent_m, m.id), (spent_g, g), (spent_s, subj)):
                    d[k] = d.get(k, 0.0) + qty * px - freed
                keep.add(tok)
        for tok in sorted(live):
            if tok not in keep:
                for o in live[tok]:
                    ctx.cancel(o.id)

    def adverse(self, ctx, ms):
        for m in ms:
            for side in ("Y", "N"):
                tok = m.token(side)
                bid = m.yb if side == "Y" else m.nb
                if ctx.pos(tok) > 0 and bid is not None and bid <= ctx.positions[tok].avg - self.p.freeze_move:
                    return True
        return False

    def et_offset(self, ts):
        """US Eastern offset from UTC in hours: -4 from the second Sunday of March 07:00Z to the first
        Sunday of November 06:00Z, else -5."""
        d = datetime.fromtimestamp(ts, timezone.utc)
        mar = datetime(d.year, 3, 1, tzinfo=timezone.utc)
        nov = datetime(d.year, 11, 1, tzinfo=timezone.utc)
        start = datetime(d.year, 3, 1 + (6 - mar.weekday()) % 7 + 7, 7, tzinfo=timezone.utc)
        end = datetime(d.year, 11, 1 + (6 - nov.weekday()) % 7, 6, tzinfo=timezone.utc)
        return -4 if start <= d < end else -5

    def blackout(self, ts):
        loc = datetime.fromtimestamp(ts + self.et_offset(ts) * 3600, timezone.utc)
        mins = loc.hour * 60 + loc.minute
        for wd, hhmm in self.p.blackouts:
            at = (hhmm // 100) * 60 + hhmm % 100
            if loc.weekday() == wd and at - self.p.pre_min <= mins <= at + self.p.post_min:
                return True
        return False
    # EVOLVE-BLOCK-END
