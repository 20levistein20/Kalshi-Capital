"""P5 Macro: sell the upper tail of inflation ladders as a maker, gated away from the centre (MACRO-003).

Upper-tail strikes of the CPI ladders (headline and core MoM, headline and core YoY; YES at 3-15c)
carry a premium: hedgers of "inflation surprises up" and longshot buyers lift them, and Diercks/Katz/
Wright (FEDS 2026-010) report borderline evidence that Kalshi risk premia overstate the odds of higher
inflation. We rest a post-only NO bid at the touch (1 - YES ask), never behind it. The gate is a veto
only, never a reason to fight the ladder: the strike's unrounded YES threshold (K + half a strike step)
must sit at least G above the centre (0.15pp MoM, 0.20pp YoY). The idea's centre is the Cleveland Fed
nowcast; ctx.ext carries no nowcast feed today, so the centre is the ladder's own implied median (the
quantity the nowcast would be checked against). That keeps the bot out of months where the distribution
is wide and a "cheap" strike is still live.

KA-014 guards: a subject freezes (cancel, hold, never add) if any held NO drops 3c below its cost or a
held strike fails the gate; a NO bid is never raised above the average already paid (we never sell YES
cheaper than before); per-market and per-subject caps are fractions of equity and count resting buys
as well as positions. Hold to settlement, so only ladders closing within 14 days (and more than 12 h
away) are quoted; the idea's 14-35-day window is cut to the fund's 14-day hold rule.
"""
import math

from engine.sdk import Strategy


class InflTailPremium(Strategy):
    NAME = "Inflation upper-tail premium"
    POD = "P5"
    CADENCE = "slow"
    THESIS = ("MACRO-003. Buyers of upside-inflation tails (hedgers paying for insurance, longshot buyers) "
              "overpay for 3-15c YES on KXCPI, KXCPICORE and the YoY ladders; we are the passive seller via "
              "post-only NO bids at the touch, only on strikes at least 0.15pp (MoM) / 0.20pp (YoY) above the "
              "centre, frozen on any adverse move. The takers lifting those tails are on the other side. Wrong "
              "if, after 120 filled contracts across 4 or more release subjects (or by 2027-03-31), the realised "
              "edge at fill versus outcome is below +1c per contract, or fewer than 3 subjects pass the gate by "
              "2027-02-28.")

    # EVOLVE-BLOCK-START
    # m2 (W51 candidate, parent P5-07 = m1): ONE change, a release-clock guard. A Dec ladder's answer is
    # largely revealed by the Nov print a month before it closes (YoY_Dec = YoY_Nov + MoM_Dec - MoM_Dec-1y),
    # so a NO bid resting through that print is filled only when the print is hot (LESSONS: know when the
    # answer becomes knowable). Every ladder in our series closes ~5 min before its BLS release, so the
    # earliest open ladder's close is the public release clock. No quotes (all resting tail bids cancelled)
    # from release_pre_h hours before any such close until release_post_h hours after it; the close times
    # are remembered in ctx.memory so the window outlives the closed ladder. No dates are hard-coded.
    PARAMS = {
        "series": ["KXCPI", "KXCPICORE", "KXCPIYOY", "KXCPICOREYOY"],
        "lo": 0.03,                # YES mid band of the tails we sell
        "hi": 0.15,
        "gate_mom": 0.15,          # threshold - centre, percentage points
        "gate_yoy": 0.20,
        "min_days": 0.5,           # no entries in the last 12 h
        "max_days": 36,            # m1 (W50): was 14; reach the next CPI ladder (~35 d out) instead of idling
        "premium": 0.25,           # our P(YES) = mid x (1 - premium); the kill rule tests it
        "min_edge": 0.005,
        "anchor_spread": 0.06,
        "min_anchors": 3,
        "qty": 40,
        "min_qty": 25,             # fee rounding: never post tiny lots
        "mkt_frac": 0.005,
        "subj_frac": 0.015,
        "freeze_move": 0.03,
        "ttl": 6,                  # slow ticks; a kept quote is re-posted one tick before it expires
        "release_pre_h": 3.0,      # m2: stop quoting this long before any ladder close (= release clock)
        "release_post_h": 2.0,     # m2: and stay out this long after it (the print reprices every ladder)
    }

    def on_tick(self, ctx):
        mem = ctx.memory
        frozen = mem.setdefault("frozen", {})
        for k in sorted(frozen):
            if frozen[k] <= ctx.now:
                del frozen[k]
        series = set(self.p.series)
        events = {}
        for m in sorted(ctx.markets, key=lambda x: x.id):
            if m.series in series and m.close is not None:
                s = m.strike or {}
                if s.get("type") in ("greater", "greater_or_equal") and s.get("floor") is not None:
                    events.setdefault(m.event, []).append(m)
        rel = [c for c in mem.get("rel", []) if c + 3600.0 * self.p.release_post_h > ctx.now]
        for ev in sorted(events):
            c = min(m.close for m in events[ev])
            if c > ctx.now and all(abs(c - r) > 60.0 for r in rel):
                rel.append(c)
        rel = sorted(rel)[:24]
        mem["rel"] = rel
        blackout = any(r - 3600.0 * self.p.release_pre_h <= ctx.now < r + 3600.0 * self.p.release_post_h
                       for r in rel)
        if blackout:
            ctx.log("release blackout")
        resting = {}
        for o in ctx.resting:
            if o.side == "buy":
                resting.setdefault(o.inst, []).append(o)
        cost_m, cost_s = {}, {}
        for tok, pos in ctx.positions.items():
            cost_m[tok[:-2]] = cost_m.get(tok[:-2], 0.0) + pos.q * pos.avg
            cost_s[pos.subj] = cost_s.get(pos.subj, 0.0) + pos.q * pos.avg
        for o in ctx.resting:                  # resting buys are exposure too: count them in the caps
            if o.side == "buy":
                cost_m[o.inst[:-2]] = cost_m.get(o.inst[:-2], 0.0) + o.qty * o.limit
                cost_s[o.subj] = cost_s.get(o.subj, 0.0) + o.qty * o.limit
        eq = max(0.0, ctx.equity or 0.0)
        cap_m = min(ctx.limits.market_loss or 0.0, self.p.mkt_frac * eq)
        cap_s = min(ctx.limits.subject_loss or 0.0, self.p.subj_frac * eq)
        wanted = set()
        for ev in sorted(events):
            ladder = sorted(events[ev], key=lambda x: x.strike["floor"])
            subj = ctx.subject(ladder[0])
            close = min(m.close for m in ladder)
            days = (close - ctx.now) / 86400.0
            centre, half = self.centre(ladder)
            gate = self.p.gate_yoy if "YOY" in (ladder[0].series or "") else self.p.gate_mom
            if self.should_freeze(ctx, ladder, centre, half, gate):
                frozen[subj] = close
                ctx.log(f"freeze {subj}")
            if blackout or subj in frozen or centre is None or days < self.p.min_days or days > self.p.max_days:
                continue
            if ctx.limits.blocked:
                continue
            for m in ladder:
                if m.yb is None or m.ya is None or m.na is None:
                    continue
                ymid = 0.5 * (m.yb + m.ya)
                if not (self.p.lo <= ymid <= self.p.hi):
                    continue
                if m.strike["floor"] + half - centre < gate:
                    continue
                tok = m.token("N")
                px = round(1.0 - m.ya, 2)              # join the touch: the best NO bid is 1 - YES ask
                px = min(px, round(m.na - 0.01, 2))
                held = ctx.pos(tok)
                if held > 0:
                    px = min(px, math.floor(ctx.positions[tok].avg * 100 + 1e-9) / 100.0)
                fair = ymid * (1.0 - self.p.premium)
                if px <= 0.5 or (1.0 - fair) - ctx.cost_per(m.id, px, maker=True) < self.p.min_edge:
                    continue
                cur = resting.get(tok) or []
                if any(abs(o.limit - px) < 1e-9 and (o.exp or 0) - ctx.tick > 1 for o in cur):
                    wanted.add(tok)
                    continue
                freed = sum(o.qty * o.limit for o in cur)      # replaced below, so not double-counted
                room_m = cap_m - cost_m.get(m.id, 0.0) + freed
                room_s = cap_s - cost_s.get(subj, 0.0) + freed
                qty = int(min(self.p.qty, room_m / px, room_s / px))
                if qty < self.p.min_qty:
                    continue
                for o in cur:
                    ctx.cancel(o.id)
                cost_m[m.id] = cost_m.get(m.id, 0.0) - freed
                cost_s[subj] = cost_s.get(subj, 0.0) - freed
                ctx.buy(tok, qty, fair, limit=px, post_only=True, ttl=self.p.ttl, tag="infl tail")
                cost_m[m.id] = cost_m.get(m.id, 0.0) + qty * px
                cost_s[subj] = cost_s.get(subj, 0.0) + qty * px
                wanted.add(tok)
        for tok in sorted(resting):
            if tok not in wanted:
                for o in resting[tok]:
                    if "infl tail" in (o.tag or ""):
                        ctx.cancel(o.id)

    def centre(self, ladder):
        """(implied median of the unrounded number, half a strike step) from tight two-sided strikes."""
        ks = [m.strike["floor"] for m in ladder]
        steps = [b - a for a, b in zip(ks, ks[1:]) if b - a > 1e-9]
        half = 0.5 * min(steps) if steps else 0.05
        pts = [(m.strike["floor"] + half, 0.5 * (m.yb + m.ya)) for m in ladder
               if m.yb is not None and m.ya is not None and m.ya - m.yb <= self.p.anchor_spread]
        if len(pts) < self.p.min_anchors:
            return None, half
        for (_, a), (_, b) in zip(pts, pts[1:]):
            if b > a + 0.03:
                return None, half          # not monotone: do not trust it
        if pts[0][1] < 0.5:
            return pts[0][0], half         # median below the lowest strike: conservative for an upper tail
        for (t0, p0), (t1, p1) in zip(pts, pts[1:]):
            if p0 >= 0.5 > p1:
                return t0 + (p0 - 0.5) / (p0 - p1) * (t1 - t0), half
        return None, half                  # median above every strike: no upper tail to sell

    def should_freeze(self, ctx, ladder, centre, half, gate):
        for m in ladder:
            tok = m.token("N")
            if ctx.pos(tok) <= 0:
                continue
            avg = ctx.positions[tok].avg
            if m.nb is not None and m.nb <= avg - self.p.freeze_move:
                return True
            if centre is None or m.strike["floor"] + half - centre < gate:
                return True
        return False
    # EVOLVE-BLOCK-END
