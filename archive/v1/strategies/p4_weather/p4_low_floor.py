"""P4 Weather - WEATHER-001's identity mirrored onto the daily LOW: KXLOWT<city> legs that the settlement
station's running minimum has already decided.

The daily minimum can only FALL inside the climatological day (midnight-midnight local STANDARD time).
Once the CLI station (obs_<city>) has reported L degF inside that window, the settled minimum is at most
L + buffer (buffer covers 0.1 C / whole-C to whole-F rounding). Two kinds of market are then decided:
* dead (NO certain): every degree the market pays YES on is above L + buffer (upper brackets, and the
  "greater than X" top tail once L + buffer <= X);
* decided YES: the "less than X" bottom tail once X - 1 >= L + buffer (it pays YES for every value the
  minimum can still take).
We take the stale side as a taker (KXLOWT* charges no maker fee, but a stale level is an ask) and hold
to Kalshi's result (~20:00Z the next day). Lows are mostly set overnight and around dawn, when the
ladders are thinly watched; the other side is resting orders left from the evening forecast.

Soundness without an archive: both legs need only "settled min <= a reading the station reported"
(the CLI/TWC minimum is taken over at least the readings we see, so more data can only lower it). That
holds for any subset of the day's readings, so a truncated feed only costs coverage, never safety. The
running minimum is carried in memory across ticks (the obs feed keeps ~36 readings, i.e. only ~8 h at
5-minute stations), using readings stamped inside the window and at or before ctx.now only.

Guards
* Exact series (no prefix): the seven KXLOWT cities that have an obs_<city> feed.
* Station check: when Kalshi's rules text is known it must name the CLI report the feed reads (CLINYC,
  CLIMDW, ...); otherwise the ladder is skipped.
* L is the confirm-th LOWEST reading (2nd), so one bad low reading cannot decide a market; QC-failed
  readings are dropped.
* A decided market the book still prices strongly the other way (opposite-side bid > max_conflict) is a
  data conflict, not an edge: skipped and logged.
* Prices 0.50-0.97 only (never the 98-99c levels); size <= half the displayed ask size, the per-market
  and per-city-day budgets (exact worst case), and the gate's limits.

Distinct from the rest of the fund: P4 p4_obs_floor trades KXHIGH only; P1 p1_wx_tail_no sells KXLOW tails
as a maker the day BEFORE and withdraws at LST midnight, while this bot only acts inside the observation
day as a taker; P8 p8_mx_basket trades bucket-sum baskets, not station data.
"""
import math
from datetime import datetime

from engine.sdk import Strategy, worst_loss

# exact series -> (obs feed suffix, UTC offset of local STANDARD time in hours, CLI report in the rules)
LOWS = {"KXLOWTNYC": ("nyc", -5, "CLINYC"), "KXLOWTCHI": ("chi", -6, "CLIMDW"), "KXLOWTMIA": ("mia", -5, "CLIMIA"),
        "KXLOWTAUS": ("aus", -6, "CLIAUS"), "KXLOWTDEN": ("den", -7, "CLIDEN"), "KXLOWTLAX": ("lax", -8, "CLILAX"),
        "KXLOWTPHIL": ("phl", -5, "CLIPHL")}
QC_BAD = {"X", "Q", "B"}


def stamp(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def climate_day(close, off_h):
    """[start, end) of the LST day a KXLOWT market settles on; close is one hour after its end."""
    if not close:
        return None
    shift = off_h * 3600.0
    end = math.floor((close + shift) / 86400.0) * 86400.0 - shift
    return (end - 86400.0, end) if 0 <= close - end <= 12 * 3600.0 else None


def yes_degrees(m):
    """(lowest, highest) whole degree that settles YES; None marks an open end. None if unparseable."""
    s = m.strike or {}
    kind, f, c = s.get("type"), s.get("floor"), s.get("cap")
    try:
        if kind == "between":
            return math.ceil(f - 1e-6), math.floor(c + 1e-6)
        if kind == "greater":
            return math.floor(f + 1e-6) + 1, None
        if kind == "greater_or_equal":
            return math.ceil(f - 1e-6), None
        if kind == "less":
            return None, math.ceil(c - 1e-6) - 1
        if kind == "less_or_equal":
            return None, math.floor(c + 1e-6)
    except TypeError:
        return None
    return None


def readings(feed, start, end, now):
    """{timestamp: whole degF} for QC-passed readings stamped in [start, end) and not after now."""
    rows = feed.get("features") if isinstance(feed, dict) else None
    out = {}
    for row in rows if isinstance(rows, list) else []:
        pr = row.get("properties") if isinstance(row, dict) else None
        if not isinstance(pr, dict):
            continue
        t, temp = stamp(pr.get("timestamp")), pr.get("temperature")
        if t is None or not (start <= t < end) or t > now or not isinstance(temp, dict):
            continue
        if str(temp.get("qualityControl") or "") in QC_BAD:
            continue
        v = temp.get("value")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
            continue
        f = float(v) if "degF" in str(temp.get("unitCode") or "") else float(v) * 1.8 + 32.0
        out[str(int(t))] = math.floor(f + 0.5)
    return out


class P4LowFloor(Strategy):
    NAME = "P4 station running-min (KXLOW)"
    POD = "P4"
    CADENCE = "fast"
    THESIS = ("WEATHER-001's identity on the daily LOW. The minimum only falls inside the LST day, so once the CLI "
              "station has reported L degF, KXLOWT brackets above L+1 are dead and the 'below X' tail with X-1 >= L+1 "
              "is decided YES. On the other side: resting orders left from the evening forecast on thinly watched "
              "overnight ladders. We take the stale side net of the taker fee and hold to Kalshi's result. Wrong if "
              "any market we classed decided settles the other way, or if after 60 traded city-days realised edge "
              "at fill is below +1.5c/contract.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": sorted(LOWS),
        "buffer_f": 1,            # settled min <= L + buffer (0.1 C or whole-C readings vs whole-F settlement)
        "confirm": 2,             # L = 2nd-lowest reading: one bad low reading decides nothing
        "fail_p": 0.01,           # our probability that a decided market settles the other way
        "min_px": 0.50,
        "max_px": 0.97,           # never the 98-99c levels (sub-2c edge)
        "max_conflict": 0.25,     # opposite-side bid above this on a decided market -> data conflict, skip
        "min_edge": 0.01,
        "mkt_frac": 0.005,        # worst-case loss per market, of bot equity
        "subj_frac": 0.015,       # per city-day ladder, of bot equity
        "max_qty": 400,
    }

    def running_low(self, ctx, ev, feed, day):
        """confirm-th lowest whole-degF reading of the day so far, merged with what earlier ticks saw."""
        p = self.p
        k = max(1, int(p.confirm))
        book = ctx.memory.setdefault("low", {})
        seen = dict(book.get(ev) or {})
        seen.update(readings(feed, day[0], day[1], ctx.now))
        keep = sorted(seen.items(), key=lambda kv: (kv[1], kv[0]))[:k]
        book[ev] = dict(keep)
        return keep[-1][1] if len(keep) >= k else None

    def exposure(self, ctx, key, value):
        legs = []
        for tok, pos in sorted(ctx.positions.items()):
            mm = pos.mm or {}
            if (pos.subj if key == "subj" else mm.get("id")) == value:
                legs.append((mm, tok[-1], pos.q, pos.q * pos.avg + (pos.fee or 0.0)))
        for o in ctx.resting:
            mm = o.mm or {}
            if o.side == "buy" and (o.subj if key == "subj" else mm.get("id")) == value:
                legs.append((mm, o.inst[-1], o.qty, o.qty * o.limit + (o.fee_est or 0.0)))
        return worst_loss(legs) if legs else 0.0

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        scope = set(p.series)
        events = {}
        for m in ctx.markets:
            if m.series in LOWS and m.series in scope and m.strike:
                events.setdefault(m.event, []).append(m)
        book = ctx.memory.setdefault("low", {})
        for ev in [e for e in book if e not in events]:
            del book[ev]
        if lim.blocked:
            return
        cap_m = min(p.mkt_frac * ctx.equity, lim.market_loss if lim.market_loss is not None else 1e9)
        cap_s = min(p.subj_frac * ctx.equity, lim.subject_loss if lim.subject_loss is not None else 1e9)
        spent = {}
        for ev in sorted(events):
            ms = sorted(events[ev], key=lambda x: x.id)
            city, off, cli = LOWS[ms[0].series]
            text = ctx.rules(ms[0].id) or ""
            if text and cli not in text.upper():
                ctx.log(f"station mismatch {ev}: rules do not name {cli}; skipped")
                continue
            day = climate_day(ms[0].close, off)
            if day is None or ctx.now < day[0] or (ms[0].close and ctx.now >= ms[0].close):
                continue
            low = self.running_low(ctx, ev, (ctx.ext.get("obs_" + city) or {}).get("data"), day)
            if low is None:
                continue
            bound = low + int(p.buffer_f)        # the settled minimum cannot exceed this
            subj = ctx.subject(ms[0])
            for m in ms:
                r = yes_degrees(m)
                if r is None:
                    continue
                lo, hi = r
                if lo is not None and lo > bound:
                    side, fair = "N", p.fail_p                    # dead: every YES degree is above the bound
                elif lo is None and hi is not None and hi >= bound:
                    side, fair = "Y", 1.0 - p.fail_p              # decided: pays YES on every reachable value
                else:
                    continue
                px, depth = m.ask(side), m.ask_size(side)
                if px is None or not (p.min_px <= px <= p.max_px):
                    continue
                other = m.bid("Y" if side == "N" else "N")
                if other is not None and other > p.max_conflict:
                    ctx.log(f"conflict {m.id}: running min {low}F but opposite bid {other:.2f}; skipped")
                    continue
                cost = ctx.cost_per(m.id, px)
                win = fair if side == "Y" else 1.0 - fair
                if win - cost < p.min_edge:
                    continue
                room = min(cap_m - self.exposure(ctx, "id", m.id) - spent.get(m.id, 0.0),
                           cap_s - self.exposure(ctx, "subj", subj) - spent.get(subj, 0.0))
                qty = min(int(max(0.0, room) / cost), int(p.max_qty), int(0.5 * depth))
                if qty < 1:
                    continue
                ctx.buy(m.token(side), qty, fair, limit=px, tag=f"low {low}F: {'dead' if side == 'N' else 'decided'}")
                spent[m.id] = spent.get(m.id, 0.0) + qty * cost
                spent[subj] = spent.get(subj, 0.0) + qty * cost
                ctx.log(f"{city} running min {low}F: {side} {m.id} x{qty} @ {px:.2f}")
    # EVOLVE-BLOCK-END
