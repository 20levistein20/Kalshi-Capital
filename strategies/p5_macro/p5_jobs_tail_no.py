"""P5 Macro: maker-side NO on 4-15c tails of the jobs and GDP ladders (idea LONGSHOT-003, macro leg).

Strikes far from consensus on scheduled labour and growth releases (KXPAYROLLS, KXU3,
KXJOBREVISIONS, KXGDP) trade at 4-15c and, per Burgi/Deng/Whelan, economics shows a significant
favourite-longshot slope (0.034***): tail YES settles less often than its price. These ladders close
before the 08:30 ET release, so a resting maker never faces the print itself; the adverse selection
left is correlated pre-releases. We join the best NO bid (1 - YES ask) post-only, and pull every quote
from 10 minutes before to 30 minutes after ADP (Wednesday 08:15 ET) and weekly jobless claims (Thursday
08:30 ET). No entries in the last 12 hours, hold to settlement, ladders closing within 14 days only.

One release is one bet: markets that close in the same hour (payrolls, U3 and revisions of one
Employment Situation report) share one cap, on top of the engine's own subject cap. A release freezes
(no adds, quotes pulled) when any held NO falls 4c below its cost; a NO bid is never raised above the
average already paid. Maker fees are charged on KXPAYROLLS/KXU3/KXGDP; lots are at least 25 so the
cent rounding of the fee stays small.
"""
import math
from datetime import datetime, timezone

from engine.sdk import Strategy


class JobsTailNo(Strategy):
    NAME = "Jobs & GDP tail NO maker"
    POD = "P5"
    CADENCE = "fast"
    THESIS = ("LONGSHOT-003 on P5's labour and growth ladders. Takers buying surprise tails on payrolls, U3, "
              "revisions and GDP (hedgers and narrative traders) pay a premium; economics shows a significant "
              "favourite-longshot slope. We are the maker on the other side, a post-only NO bid at the touch on "
              "4-15c YES, pulled around ADP and jobless claims and before the close; the ladders close before "
              "the print. Wrong if, after 150 or more settled fills across 10 or more releases, the z-score of "
              "(sum of YES prices minus YES outcomes) is below zero, or cumulative net P&L falls below -$300.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXPAYROLLS", "KXU3", "KXJOBREVISIONS", "KXGDP"],
        "lo": 0.04,                 # YES ask band
        "hi": 0.15,
        "over": 0.20,               # planning overpricing: our P(YES) = ask x (1 - over)
        "min_edge": 0.005,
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

    def on_tick(self, ctx):
        mem = ctx.memory
        frozen = mem.setdefault("frozen", {})
        for k in sorted(frozen):
            if frozen[k] <= ctx.now:
                del frozen[k]
        mine = [o for o in ctx.resting if o.side == "buy" and "jobs tail" in (o.tag or "")]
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
        for tok, pos in ctx.positions.items():
            g = str(int((pos.close or 0) // 3600))
            c = pos.q * pos.avg
            spent_m[tok[:-2]] = spent_m.get(tok[:-2], 0.0) + c
            spent_g[g] = spent_g.get(g, 0.0) + c
            spent_s[pos.subj] = spent_s.get(pos.subj, 0.0) + c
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
                if m.ya is None or m.yb is None or not (self.p.lo <= m.ya <= self.p.hi):
                    continue
                tok = m.token("N")
                px = round(1.0 - m.ya, 2)
                if ctx.pos(tok) > 0:
                    px = min(px, math.floor(ctx.positions[tok].avg * 100 + 1e-9) / 100.0)
                fair = m.ya * (1.0 - self.p.over)
                if (1.0 - fair) - ctx.cost_per(m.id, px, maker=True) < self.p.min_edge:
                    continue
                have = live.get(tok) or []
                if any(abs(o.limit - px) < 1e-9 and (o.exp or 0) - ctx.tick > 1 for o in have):
                    keep.add(tok)
                    continue
                subj = ctx.subject(m)
                room = min(cap_m - spent_m.get(m.id, 0.0), cap_g - spent_g.get(g, 0.0), cap_s - spent_s.get(subj, 0.0))
                qty = int(min(self.p.qty, room / px))
                if qty < self.p.min_qty:
                    continue
                for o in have:
                    ctx.cancel(o.id)
                ctx.buy(tok, qty, fair, limit=px, post_only=True, ttl=self.p.ttl, tag="jobs tail")
                for d, k in ((spent_m, m.id), (spent_g, g), (spent_s, subj)):
                    d[k] = d.get(k, 0.0) + qty * px
                keep.add(tok)
        for tok in sorted(live):
            if tok not in keep:
                for o in live[tok]:
                    ctx.cancel(o.id)

    def adverse(self, ctx, ms):
        for m in ms:
            tok = m.token("N")
            if ctx.pos(tok) > 0 and m.nb is not None and m.nb <= ctx.positions[tok].avg - self.p.freeze_move:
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
