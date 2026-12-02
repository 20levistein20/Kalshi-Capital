"""P4 Weather - WEATHER-001: dead-bracket NO from the settlement station's running maximum.

The daily high can only rise during the climatological day (midnight-midnight local STANDARD time).
Once the CLI station (obs_<city>: KNYC, KMDW, KMIA, KAUS, KDEN, KLAX, KPHL) has reported M degF inside
that window, every bracket whose top integer is at or below M - 1 - buffer can no longer settle YES.
Resting YES bids/NO asks left on those brackets from the morning forecast are stale: we take the NO
ask (taker, KXHIGH has no maker fee but the stale level is an ask) and hold to Kalshi's result
(expected expiration ~20:00Z the next day).

* Day window from each market's close (live: close = 06:00Z/07:00Z/08:00Z/09:00Z, one hour after
  the LST midnight that ends the day), so DST never shifts it.
* M = the k-th highest whole-degree reading in the window (k = confirm, so one bad sensor reading
  cannot kill a bracket); QC-failed readings are dropped; readings after ctx.now are never used.
* The idea's YES-on-running-max leg needs a 30-city-day archive per city and stays off here.
* Station check: when Kalshi's rules text is known it must name the CLI report our obs feed reads
  (e.g. CLIMDW for Chicago); otherwise the whole ladder is skipped (a different station is a
  different maximum).
* Size: at most half the displayed NO-ask size (the paper broker's fill share); no displayed size,
  no order.
* A dead bracket the market still prices at a YES bid above max_yes_bid is a data/station conflict,
  not an edge: skipped and logged.
"""
import math
from datetime import datetime

from engine.sdk import Strategy, worst_loss

# series -> (ext feed suffix, UTC offset of local STANDARD time in hours)
CITIES = {"KXHIGHNY": ("nyc", -5), "KXHIGHCHI": ("chi", -6), "KXHIGHMIA": ("mia", -5), "KXHIGHAUS": ("aus", -6),
          "KXHIGHDEN": ("den", -7), "KXHIGHLAX": ("lax", -8), "KXHIGHPHIL": ("phl", -5)}
# series -> the NWS CLI report Kalshi's rules name; the obs_<city> feed is that report's station
CLI = {"KXHIGHNY": "CLINYC", "KXHIGHCHI": "CLIMDW", "KXHIGHMIA": "CLIMIA", "KXHIGHAUS": "CLIAUS",
       "KXHIGHDEN": "CLIDEN", "KXHIGHLAX": "CLILAX", "KXHIGHPHIL": "CLIPHL"}
BAD_QC = ("X", "Q", "B")


def iso_ts(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def lst_window(close, off_h):
    """(start, end) unix seconds of the LST day a KXHIGH market settles on, from its close."""
    if not close:
        return None
    off = off_h * 3600.0
    end = math.floor((close + off) / 86400.0) * 86400.0 - off
    if close - end > 12 * 3600.0:
        return None
    return end - 86400.0, end


def top_integer(m):
    """Highest whole degree at which the market settles YES (None: open-ended above or no strike)."""
    s = m.strike or {}
    t, lo, hi = s.get("type"), s.get("floor"), s.get("cap")
    if hi is None:
        return None
    if t == "between" and lo is not None:
        return math.floor(hi + 1e-6)
    if t == "less_or_equal":
        return math.floor(hi + 1e-6)
    if t == "less":
        return math.ceil(hi - 1e-6) - 1
    return None


def to_f(temp):
    """Observation temperature dict -> whole degF (CLI rounding), None if missing or QC-failed."""
    if not isinstance(temp, dict) or temp.get("value") is None:
        return None
    if str(temp.get("qualityControl") or "") in BAD_QC:
        return None
    try:
        v = float(temp["value"])
    except (TypeError, ValueError):
        return None
    if "degF" not in str(temp.get("unitCode") or "degC"):
        v = v * 9.0 / 5.0 + 32.0
    return math.floor(v + 0.5)


def station_floor(feed, start, end, now, k):
    """k-th highest whole-degree reading with timestamp in [start, end) and <= now."""
    feats = feed.get("features") if isinstance(feed, dict) else None
    if not isinstance(feats, list):
        return None, 0
    vals = []
    for f in feats:
        pr = f.get("properties") if isinstance(f, dict) else None
        if not isinstance(pr, dict):
            continue
        t = iso_ts(pr.get("timestamp"))
        if t is None or t < start or t >= end or t > now:
            continue
        v = to_f(pr.get("temperature"))
        if v is not None:
            vals.append(v)
    if len(vals) < k:
        return None, len(vals)
    vals.sort(reverse=True)
    return vals[k - 1], len(vals)


class P4ObsFloor(Strategy):
    NAME = "P4 station floor (dead brackets)"
    POD = "P4"
    CADENCE = "fast"
    THESIS = ("WEATHER-001. The daily high only rises inside the LST day, so once the CLI settlement station has "
              "reported M degF every bracket topping out at or below M-2 is dead. On the other side: resting orders "
              "placed off the morning forecast and never cancelled, and late 'it may still warm up' buyers. We take "
              "the stale NO ask (net of the taker fee) and hold to Kalshi's result. Wrong if any bracket we classed "
              "dead settles YES, or if after 60 traded city-days realised edge at fill is below +1.5c/contract.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": sorted(CITIES),
        "buffer_f": 1,            # degrees beyond rounding (obs 0.1 C vs TWC/CLI whole F)
        "confirm": 2,             # use the 2nd-highest reading: one spike cannot kill a bracket
        "fail_p": 0.01,           # our P(YES) for a dead bracket (station/rounding error)
        "min_no_px": 0.50,
        "max_no_px": 0.97,        # never buy the 98-99c NO levels (sub-2c YES)
        "max_yes_bid": 0.25,      # market still bids a 'dead' bracket this high -> data conflict, skip
        "min_edge": 0.01,
        "mkt_frac": 0.005,        # worst-case loss per market, of bot equity
        "subj_frac": 0.015,       # per city-day ladder, of bot equity
        "max_qty": 400,
    }

    def legs(self, ctx, subj=None, mid=None):
        out = []
        for tok, p in sorted(ctx.positions.items()):
            mm = p.mm or {}
            if (subj is not None and p.subj != subj) or (mid is not None and mm.get("id") != mid):
                continue
            out.append((mm, tok[-1], p.q, p.q * p.avg + (p.fee or 0.0)))
        for o in ctx.resting:
            mm = o.mm or {}
            if o.side != "buy" or (subj is not None and o.subj != subj) or (mid is not None and mm.get("id") != mid):
                continue
            out.append((mm, o.inst[-1], o.qty, o.qty * o.limit + (o.fee_est or 0.0)))
        return out

    def budget(self, ctx, m, used):
        lim = ctx.limits
        cap_m = min(self.p.mkt_frac * ctx.equity, lim.market_loss if lim.market_loss is not None else 1e9)
        cap_s = min(self.p.subj_frac * ctx.equity, lim.subject_loss if lim.subject_loss is not None else 1e9)
        subj = ctx.subject(m)
        lm, ls = self.legs(ctx, mid=m.id), self.legs(ctx, subj=subj)
        wm = (worst_loss(lm) if lm else 0.0) + used.get(m.id, 0.0)
        ws = (worst_loss(ls) if ls else 0.0) + used.get(subj, 0.0)
        return max(0.0, min(cap_m - wm, cap_s - ws))

    def on_tick(self, ctx):
        p = self.p
        if ctx.limits.blocked:
            return
        want = set(p.series)
        ladders = {}
        for m in ctx.markets:
            if m.series in want and m.series in CITIES and m.strike:
                ladders.setdefault(m.event, []).append(m)
        used = {}
        for ev in sorted(ladders):
            ms = sorted(ladders[ev], key=lambda x: x.id)
            city, off = CITIES[ms[0].series]
            text = ctx.rules(ms[0].id) or ""
            if text and CLI[ms[0].series] not in text.upper():
                ctx.log(f"station mismatch {ev}: rules do not name {CLI[ms[0].series]}; skipped")
                continue
            w = lst_window(ms[0].close, off)
            if w is None or ctx.now < w[0] or ctx.now >= w[1] + 3 * 3600:
                continue
            feed = (ctx.ext.get("obs_" + city) or {}).get("data")
            top, n = station_floor(feed, w[0], w[1], ctx.now, max(1, int(p.confirm)))
            if top is None:
                continue
            dead_at = top - 1 - p.buffer_f
            for m in ms:
                u = top_integer(m)
                if u is None or u > dead_at:
                    continue
                na = m.na
                if na is None or na < p.min_no_px or na > p.max_no_px:
                    continue
                if m.yb is not None and m.yb > p.max_yes_bid:
                    ctx.log(f"conflict {m.id}: station floor {top}F but YES bid {m.yb:.2f}; skipped")
                    continue
                fair = p.fail_p
                cost = ctx.cost_per(m.id, na)
                if (1.0 - fair) - cost < p.min_edge:
                    continue
                room = self.budget(ctx, m, used)
                qty = min(int(room / cost), int(p.max_qty), int(0.5 * (m.nas or 0.0)))   # displayed depth only
                if qty < 1:
                    continue
                ctx.buy(m.token("N"), qty, fair, limit=na, tag=f"dead<= {dead_at}F (obs {top}F)")
                spend = qty * cost
                used[m.id] = used.get(m.id, 0.0) + spend
                subj = ctx.subject(m)
                used[subj] = used.get(subj, 0.0) + spend
                ctx.log(f"{city} obs floor {top}F ({n} obs): NO {m.id} x{qty} @ {na:.2f}")
    # EVOLVE-BLOCK-END
