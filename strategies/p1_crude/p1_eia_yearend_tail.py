"""One-rung probe on the weekly EIA commercial-crude ladder: buy NO on the lowest listed rung before the API bulletin.

Series KXEIACRUDEW (exact match) is a ladder of 'above K million barrels' rungs on the first EIA print of U.S.
commercial crude stocks; YES settles if the level is above K. The lowest rung of an event is hit only by a big draw
(a weekly change of K_low - L_last or less, L_last = the last published level). The bot prices that tail with a normal
model of the WEEKLY CHANGE, a fair that comes from EIA's own weekly history and not from the ladder, and buys NO on
the lowest rung only, as a taker, once per event, held to settlement (INVENTORY-113, pre-registered gate K0).

Where the inputs come from (module constants, tunable only inside BANDS):
  CENTRE  = -1.5 Mbbl. The weekly change of the two year-end weeks (Fridays Dec 22-Jan 4) averaged -3.4 Mbbl over
            2016-2025 (EIA WCESTUS1 table: week 1 mean -3.46, sd 3.93, 7 of 10 negative; week 2 mean -3.37; Gulf Coast
            year-end tax-date inventory draw, an inference from a monthly statistic), against -0.04 for all other weeks
            and -1.11 implied by the ladder's own fit. -1.5 is a deliberate shrinkage most of the way back toward
            the ladder's centre because the effect faded (5 of 10 year-end weeks at or below -5.31 in 2016-2020, 2 of
            10 in 2021-2025). The band for a trader is -2.0 .. -1.1 (narrowed after the blind OOS test p1-eia-tail-oos-2026-12-25: its own fair was 0.19, the planning cell 0.22) (-1.1 = the ladder's own centre: no calendar view).
  SD      = 5.0 Mbbl. The UNCONDITIONAL pre-API width of a weekly change: sd 5.40 over all 572 weeks, 5.19 in the
            Dec 8-Feb 7 window, MAD-based 4.95 (research note inventory-weekly-crude-shape, section 3). The 3.6 the
            ladder seems to use is the width AFTER the Tuesday API bulletin has been read (resid sd of the 50-week
            P7 holdout); before the API it is too thin. The band is 4.0 .. 5.4.
  P(print <= K_low) = Phi((K_low - L_last - CENTRE) / SD): about 0.22 when K_low sits 5.3 below L_last.

L_last is NOT typed in. It is derived each tick from the PREVIOUS event of the same series that has already settled
(ctx.settled holds yes payouts per rung of earlier events): the highest strike with payout 1 and the next strike with
payout 0 bracket the print to within the rung grid (1 Mbbl), and the midpoint is L_last (error at most half a rung).
The bot never reads the open event's own results; if the settled rungs are missing, not monotone, not adjacent
(bracket wider than one rung), or too old, or the lowest visible rung is not an outer rung of the ladder, it abstains
and logs why.
"""
import math

from engine.sdk import Strategy

_MON = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
        "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}


def _days(y, m, d):
    """Days since 1970-01-01 of a civil date (proleptic Gregorian), stdlib maths only."""
    y -= m <= 2
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def _event_day(code):
    """'YYMONDD' (the event suffix of a ticker) -> days since the epoch, or None."""
    try:
        return _days(2000 + int(code[:2]), _MON[code[2:5]], int(code[5:7]))
    except (KeyError, ValueError, IndexError):
        return None


def _norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


# EVOLVE-BLOCK-START
CENTRE = -1.5     # Mbbl, expected weekly change in a year-end week (see the module docstring)
SD = 5.0          # Mbbl, unconditional pre-API sd of a weekly change


def p_print_at_or_below(l_last, k_low, centre=CENTRE, sd=SD):
    """Model P(first print <= k_low) = P(weekly change <= k_low - l_last) for a normal change. This is the NO side
    of 'above k_low': NO wins iff the level is not above k_low."""
    return _norm_cdf((k_low - l_last - centre) / sd)


def derive_last_level(settled, series, target_close, max_age_days, max_bracket, min_rungs):
    """L_last from the latest ALREADY-SETTLED event of `series` that closed before the target event's close day.

    Returns (level, event_code, why). level is None with a reason when it cannot be derived unambiguously.
    Reads only events strictly earlier than the target; never the open event's own rungs."""
    prefix = "K:" + series + "-"
    target_day = int(target_close // 86400)
    ev = {}
    for sid, pay in (settled or {}).items():
        if not isinstance(sid, str) or not sid.startswith(prefix):
            continue
        parts = sid[len(prefix):].split("-")
        if len(parts) != 2 or not parts[1].startswith("T"):
            continue
        day = _event_day(parts[0])
        if day is None or day >= target_day or target_day - day > max_age_days:
            continue
        try:
            k, y = float(parts[1][1:]), float(pay)
        except (TypeError, ValueError):
            continue
        ev.setdefault((day, parts[0]), []).append((k, y))
    if not ev:
        return None, None, "no settled event of the series within %d days before this event" % max_age_days
    day, code = max(ev)
    rungs = sorted(ev[(day, code)])
    if len(rungs) < min_rungs:
        return None, code, "previous event %s has only %d settled rungs" % (code, len(rungs))
    pays = [y for _, y in rungs]
    if any(y not in (0.0, 1.0) for y in pays):
        return None, code, "previous event %s has a non 0/1 payout" % code
    flips = sum(1 for a, b in zip(pays, pays[1:]) if a != b)
    if flips != 1 or pays[0] != 1.0 or pays[-1] != 0.0:
        return None, code, "previous event %s settled rungs do not bracket the print (flips %d)" % (code, flips)
    i = max(j for j, y in enumerate(pays) if y == 1.0)
    k_hi_yes, k_lo_no = rungs[i][0], rungs[i + 1][0]
    if k_lo_no - k_hi_yes > max_bracket + 1e-9:
        return None, code, "bracket %.2f wide (> %.2f)" % (k_lo_no - k_hi_yes, max_bracket)
    return 0.5 * (k_hi_yes + k_lo_no), code, "bracket %g..%g" % (k_hi_yes, k_lo_no)


class EiaYearEndTail(Strategy):
    NAME = "EIA outer-low rung NO probe"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("INVENTORY-113, a pre-registered one-rung probe, no edge claimed. The weekly EIA crude ladder is quoted "
              "as if a big draw has the post-API width and a small centre, but before Tuesday's API bulletin the "
              "weekly change has the unconditional sd of about 5 Mbbl and year-end weeks have drawn on average "
              "(EIA 2016-2025; Gulf Coast tax-date draw, an inference). The lowest rung of the ladder, the tail "
              "'print at or below K_low', is then worth more than its YES-bid-implied price; the other side is the "
              "standing seed quote and flow that does not price the calendar or the unconditional width. Fair is a "
              "normal on the weekly change around the last level, which the bot derives from the previous event "
              "that already settled (never typed in). We buy NO on that lowest rung only, as a taker, only when the "
              "NO ask is at most 0.17, at least 500 lots sit at the touch, model fair minus price minus the taker "
              "fee is at least 0.03, and at least 18.5 hours remain to the close (before the API); never re-enter "
              "after a fill on the same event: one fill, held to settlement, no exit logic, size is the only "
              "control. Probe size: the smaller of the per-market loss limit and $450. Wrong if the first two "
              "year-end prints (the Dec 30 print and, if listed, the Jan 6 print) both show builds of +1.0 Mbbl or "
              "more, or the price we paid averaged above 0.17. Honest caveat: n_eff is 1 to 2 (the print for this "
              "event and perhaps one more), so this probe cannot prove an edge: one loss is expected about four "
              "years in five at fair 0.2.")
    PARAMS = {
        "series": "KXEIACRUDEW",     # exact series match, never a prefix
        "centre": CENTRE,            # Mbbl, centre of the weekly change
        "sd": SD,                    # Mbbl, sd of the weekly change (pre-API, unconditional)
        "max_ask": 0.17,             # K0: NO ask at most this (break-even is about 0.14)
        "min_lots": 500,             # K0: lots displayed at the touch (YES bid size = NO ask size)
        "min_edge": 0.03,            # model fair on the NO side minus price minus taker fee
        "cutoff_hours": 18.5,        # no entry when fewer hours than this remain to the close (API is ~18 h before)
        "notional": 450.0,           # dollars at risk cap, also capped by ctx.limits market_loss
        "max_age_days": 9,           # the previous settled event must be at most this many days earlier
        "max_bracket": 1.0,          # Mbbl: widest allowed gap between the highest YES-paid and next NO-paid strike
        "min_rungs": 5,              # settled rungs needed to trust the previous event
        "gap_min": 4.0,              # Mbbl: lowest visible rung must sit this far below L_last (outer rung check)
        "gap_max": 9.0,              # ... and not further than this
    }
    BANDS = {"centre": [-2.0, -1.1], "sd": [4.0, 5.4], "max_ask": [0.0, 0.17], "min_lots": [500, 20000],
             "min_edge": [0.03, 0.25], "cutoff_hours": [18.5, 168.0], "notional": [0.0, 450.0]}

    @staticmethod
    def bump(book, key, n=1):
        book[key] = book.get(key, 0) + n

    def fair_no(self, l_last, k_low):
        """P(NO wins) on the rung (YES = level above k_low)."""
        return p_print_at_or_below(l_last, k_low, self.p.centre, self.p.sd)

    def on_tick(self, ctx):
        p, mem, lim = self.p, ctx.memory, ctx.limits
        fn = mem.setdefault("fn", {})
        done = mem.setdefault("done", [])
        self.bump(fn, "tick")
        ladders = {}
        for m in ctx.markets:
            if m.series != p.series or m.get("stale") or m.get("status") not in (None, "active"):
                continue
            s = m.get("strike") or {}
            if s.get("type") != "greater" or s.get("floor") is None or not m.close or m.close <= ctx.now:
                continue
            ladders.setdefault(m.event, []).append(m)
        if not ladders:
            self.bump(fn, "noladder")
            ctx.log("no open %s event in the frame" % p.series)
            return
        lows = {}
        for ev, ms in ladders.items():
            lows[ev] = min(ms, key=lambda x: float(x.strike["floor"]))
        ctx.watch(*[m.id for m in sorted(lows.values(), key=lambda x: x.close)][:20])
        for ev in sorted(ladders, key=lambda e: lows[e].close):
            m = lows[ev]
            tok = m.token("N")
            held = ctx.pos(tok)
            if held > 0 and ev not in done:
                done.append(ev)                                  # a fill: never re-enter this event
            if ev in done or held > 0:
                self.bump(fn, "held")
                continue
            if any(o.inst == tok for o in ctx.resting):
                continue
            hrs = (m.close - ctx.now) / 3600.0
            if hrs < p.cutoff_hours:
                self.bump(fn, "late")
                ctx.log("%s: %.1f h to close < %.1f: no entry (API bulletin window)" % (ev, hrs, p.cutoff_hours))
                continue
            if m.get("open") and m.open > ctx.now:
                self.bump(fn, "unlisted")
                continue
            l_last, code, why = derive_last_level(ctx.settled, p.series, m.close, p.max_age_days, p.max_bracket,
                                                  p.min_rungs)
            if l_last is None:
                self.bump(fn, "noL")
                ctx.log("%s: ABSTAIN, L_last not derivable: %s" % (ev, why))
                continue
            k_low = float(m.strike["floor"])
            gap = l_last - k_low
            if not (p.gap_min <= gap <= p.gap_max):
                self.bump(fn, "notouter")
                ctx.log("%s: ABSTAIN, lowest visible rung %g is %.2f below L_last %.2f (outer-rung check %g..%g)" % (
                    ev, k_low, gap, l_last, p.gap_min, p.gap_max))
                continue
            if m.yb is None or m.yb <= 0:
                self.bump(fn, "nobid")
                continue
            no_ask = round(1.0 - m.yb, 4)                        # NO ask = 1 - best YES bid
            lots = float(m.ybs or 0.0)                           # lots at the touch = size of that YES bid
            fair_no = self.fair_no(l_last, k_low)
            cost = ctx.cost_per(m.id, no_ask)                    # price + taker fee (averaged over 100 lots)
            edge = fair_no - cost
            ctx.log("%s: L_last %.2f (%s from %s) K_low %g NO ask %.2f lots %d fair_no %.3f edge %+.3f" % (
                ev, l_last, why, code, k_low, no_ask, lots, fair_no, edge))
            if no_ask > p.max_ask + 1e-9 or no_ask <= 0.0:
                self.bump(fn, "askhi")
                continue
            if lots < p.min_lots:
                self.bump(fn, "thin")
                continue
            if edge < p.min_edge - 1e-12:
                self.bump(fn, "noedge")
                continue
            cap = min(p.notional,
                      float(lim.get("market_loss")) if lim.get("market_loss") is not None else 1e12,
                      float(lim.get("subject_loss")) if lim.get("subject_loss") is not None else 1e12,
                      float(ctx.cash))
            if lim.get("blocked"):
                self.bump(fn, "blk")
                continue
            qty = int(min(cap / cost, 0.5 * lots))               # taker fills at most half of a level
            if qty < 1:
                self.bump(fn, "szb")
                continue
            # the engine reads fair as P(YES); our NO-side fair is fair_no
            ctx.buy(tok, qty, fair=1.0 - fair_no, limit=no_ask,
                    tag="K0 NO low rung ask %.2f fair_no %.3f L %.2f" % (no_ask, fair_no, l_last))
            self.bump(fn, "orders")
            ctx.log("BUY %d NO at %.2f (cost %.4f, fair_no %.3f)" % (qty, no_ask, cost, fair_no))
        ctx.log("funnel " + " ".join("%s=%d" % (k, fn[k]) for k in sorted(fn)))
# EVOLVE-BLOCK-END
