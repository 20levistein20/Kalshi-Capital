"""P5 Macro: weekly AAA gas ladder in its final hours, taking quotes the consensus has left behind (MACRO-004).

KXAAAGASW-<date> settles on AAA's U.S. regular average on a Monday and closes Sunday 23:59 ET. By
Sunday the remaining uncertainty is about one daily change of a slow-moving national average, so a
strike several cents from the consensus should trade at about 1c or 99c. Weekend quotes set earlier
in the week (weekday makers, retail limit orders that are not re-quoted) can be lifted for a
near-certain few cents. The idea's anchor is the AAA daily print, which ctx.ext does not carry; the
anchor here is the ladder's own consensus level, the 50% crossing of the tight two-sided strikes (a
stale strike far from the centre does not move it, and a ladder with more than one crossing is skipped).

The band is the idea's conservative bound: max(3c, 1.5 x the largest day-to-day change of that level
over the last 14 recorded days), 6c until three days are recorded. The level history is kept per event
(per weekly ladder), so day-to-day changes never span a weekly rollover between two target dates. Only strikes outside the band are
traded: buy YES below it or NO above it when fair (1 - 1c) beats the ask plus the taker fee by 2c.
Each strike is taken at most once per event, at the displayed ask and half its size, inside the caps;
positions are held to settlement (Monday).
"""
from datetime import datetime, timezone

from engine.sdk import Strategy


class GasWeeklyFinal(Strategy):
    NAME = "AAA gas weekly final-hours"
    POD = "P5"
    CADENCE = "fast"
    THESIS = ("MACRO-004. In the last 18 hours of the weekly AAA gas ladder the outcome is one daily change "
              "away, so strikes well outside the recent daily-move band are near-certain; weekend resting orders "
              "placed days earlier (weekday makers, retail limits) are not re-quoted and are the other side. We "
              "take them when fair beats ask plus fee by 2c and hold to Monday's settlement. Wrong if, after 8 "
              "weekly events or 150 filled contracts (by 2027-02-15), realised edge at fill versus settlement is "
              "below +1.5c per contract, or any traded strike more than 3c from the consensus settles against us.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": "KXAAAGASW",
        "window_h": 18,             # trade only in the final hours before close
        "min_left_min": 10,
        "min_band": 0.03,           # dollars per gallon
        "band_mult": 1.5,
        "cold_band": 0.06,          # until three days of the level are recorded
        "hist_days": 14,
        "eps": 0.01,                # residual P of a strike outside the band
        "min_edge": 0.02,
        "min_px": 0.03,
        "max_px": 0.97,
        "anchor_spread": 0.06,
        "min_anchors": 3,
        "qty": 60,
        "mkt_frac": 0.005,
        "subj_frac": 0.015,
    }

    def on_tick(self, ctx):
        mem = ctx.memory
        hist = mem.setdefault("lvl", {})
        done = mem.setdefault("done", {})
        for k in sorted(done):
            if done[k] <= ctx.now:
                del done[k]
        events = {}
        for m in sorted(ctx.markets, key=lambda x: x.id):
            s = m.strike or {}
            if m.series == self.p.series and m.close and s.get("type") in ("greater", "greater_or_equal") and s.get("floor") is not None:
                events.setdefault(m.event, []).append(m)
        if not events:
            return
        order = sorted(events, key=lambda e: (min(m.close for m in events[e]), e))
        # the level history is kept PER EVENT: each weekly ladder has its own target date, so splicing the
        # next-closing ladder's level across a weekly rollover would record a week's drift as a daily move
        for ev in sorted(hist):
            if ev not in events:
                del hist[ev]
        day = datetime.fromtimestamp(ctx.now, timezone.utc).strftime("%Y-%m-%d")
        for ev in order:
            level = self.level(sorted(events[ev], key=lambda x: x.strike["floor"]))
            if level is None:
                continue
            h = hist.setdefault(ev, {})
            h[day] = round(level, 4)
            for k in sorted(h)[:-int(self.p.hist_days)]:
                del h[k]
        if ctx.limits.blocked:
            return
        eq = max(0.0, ctx.equity or 0.0)
        cap_m = min(ctx.limits.market_loss or 0.0, self.p.mkt_frac * eq)
        cap_s = min(ctx.limits.subject_loss or 0.0, self.p.subj_frac * eq)
        spent = {}
        for tok, pos in ctx.positions.items():
            spent[pos.subj] = spent.get(pos.subj, 0.0) + pos.q * pos.avg
        for ev in order:
            ladder = sorted(events[ev], key=lambda x: x.strike["floor"])
            close = min(m.close for m in ladder)
            left_h = (close - ctx.now) / 3600.0
            if left_h > self.p.window_h or left_h * 60 < self.p.min_left_min:
                continue
            c = self.level(ladder)
            if c is None:
                continue
            band = self.band(hist.get(ev) or {})
            ctx.log(f"{ev}: level {c:.3f} band {band:.3f}")
            for m in ladder:
                if m.id in done:
                    continue
                k = m.strike["floor"]
                if k < c - band:
                    side, fair = "Y", 1.0 - self.p.eps
                elif k > c + band:
                    side, fair = "N", self.p.eps
                else:
                    continue
                px, sz = m.ask(side), m.ask_size(side)
                if px is None or not sz or px < self.p.min_px or px > self.p.max_px:
                    continue
                p_side = fair if side == "Y" else 1.0 - fair
                cost = ctx.cost_per(m.id, px)
                if p_side - cost < self.p.min_edge:
                    continue
                subj = ctx.subject(m)
                qty = int(min(self.p.qty, 0.5 * sz, cap_m / cost, (cap_s - spent.get(subj, 0.0)) / cost))
                if qty < 1 or ctx.pos(m.token(side)) > 0:
                    continue
                ctx.buy(m.token(side), qty, fair, limit=px, tag="gas final")
                spent[subj] = spent.get(subj, 0.0) + qty * cost
                done[m.id] = close + 86400

    def level(self, ladder):
        """The 50% crossing of P(price > K) over tight two-sided strikes; None if absent or ambiguous."""
        pts = [(m.strike["floor"], 0.5 * (m.yb + m.ya)) for m in ladder
               if m.yb is not None and m.ya is not None and m.ya - m.yb <= self.p.anchor_spread]
        if len(pts) < self.p.min_anchors:
            return None
        cross = [(k0, p0, k1, p1) for (k0, p0), (k1, p1) in zip(pts, pts[1:]) if (p0 >= 0.5) != (p1 >= 0.5)]
        if len(cross) != 1:
            return None
        k0, p0, k1, p1 = cross[0]
        if p1 >= p0:
            return None
        return k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0)

    def band(self, hist):
        """Band from ONE event's daily levels: day-to-day changes are taken only within that ladder."""
        vals = [hist[k] for k in sorted(hist)]
        if len(vals) < 3:
            return max(self.p.min_band, self.p.cold_band)
        move = max(abs(b - a) for a, b in zip(vals, vals[1:]))
        return max(self.p.min_band, self.p.band_mult * move)
    # EVOLVE-BLOCK-END
