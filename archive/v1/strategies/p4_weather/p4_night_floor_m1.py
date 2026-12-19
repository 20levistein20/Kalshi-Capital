"""P4 Weather - WEATHER-002: window mismatch, pre-dawn floor on cold-advection days.

The number most traders anchor on (the NWS "High", gridpoint maxTemperature, app highs) is the NDFD
DAYTIME maximum, 07:00-19:00 local standard time. KXHIGH settles on the maximum over the whole
climatological day, midnight-midnight LST. On a "window day" (a front or cold advection makes the
warmest hours fall just after midnight) the hourly forecast for the first LST hours is at or above
the daytime high, and the settled maximum is at least the pre-dawn temperature. Ladders priced off the
daytime high leave the low brackets too expensive overnight, when few people re-price.

Mechanism used here (no model contest about the afternoon): the settled max >= the temperature in
any single hour of the window, so for a bracket topping out at u,
    P(YES) <= P(temp at the warmest near-term pre-dawn hour <= u) = Phi((u + 0.5 - T) / sigma)
with T the short-lead (<= max_lead_h) hourly forecast for that hour less a bias haircut. We buy NO
(taker) where 1 - that bound beats the NO ask plus fee by min_edge; once per forecast refresh per
market (forecast hygiene), held to Kalshi's result. Only on flagged window days; only from
lead_before_h before the LST day to act_until_h after its start (after that WEATHER-001's station
floor is the better tool).
m1 (day-window fix, the same one as p4_ladder_maker_m2 / p4_tail_no_maker_m1): the LST day is taken
from the event ticker's date (YYMONDD) minus the LST offset, with the close only as a 20-36 h sanity
check, so it holds whether Kalshi closes a ladder about 1 h after the LST day or at 23:59 LST on the
day itself (the parent went dark on the latter from the Dec 11 ladders).
"""
import math
from datetime import datetime

from engine.sdk import Strategy, norm_cdf, worst_loss

CITIES = {"KXHIGHNY": ("nws_nyc", -5), "KXHIGHCHI": ("nws_chi", -6), "KXHIGHMIA": ("nws_mia", -5),
          "KXHIGHAUS": ("nws_aus", -6), "KXHIGHDEN": ("nws_den", -7), "KXHIGHLAX": ("nws_lax", -8),
          "KXHIGHPHIL": ("nws_phl", -5)}
H = 3600.0


def iso_ts(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def hourly(feed):
    """[(start ts, degF)] from an NWS forecastHourly payload (temperature as int or {unitCode, value})."""
    props = feed.get("properties") if isinstance(feed, dict) else None
    per = props.get("periods") if isinstance(props, dict) else None
    out = []
    for q in per if isinstance(per, list) else []:
        if not isinstance(q, dict):
            continue
        t, v, unit = iso_ts(q.get("startTime")), q.get("temperature"), str(q.get("temperatureUnit") or "F")
        if isinstance(v, dict):
            unit = "C" if "degC" in str(v.get("unitCode")) else "F"
            v = v.get("value")
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        if t is not None:
            out.append((t, v * 9.0 / 5.0 + 32.0 if unit == "C" else v))
    return out


def day_bounds(close, off_h):
    if not close:
        return None
    end = math.floor((close + off_h * H) / 86400.0) * 86400.0 - off_h * H
    return None if close - end > 12 * H else (end - 86400.0, end)


def yes_top(m):
    s = m.strike or {}
    t, hi = s.get("type"), s.get("cap")
    if hi is None or t not in ("between", "less", "less_or_equal"):
        return None
    return math.ceil(hi - 1e-6) - 1 if t == "less" else math.floor(hi + 1e-6)


class P4NightFloor(Strategy):
    NAME = "P4 pre-dawn floor m1 (day-window fix)"
    POD = "P4"
    CADENCE = "slow"
    THESIS = ("WEATHER-002. The forecast 'High' traders anchor on is the 07-19 LST daytime max; KXHIGH settles on "
              "the midnight-midnight LST max. On window days (pre-dawn forecast >= daytime high - 1F) the settled "
              "max is floored by the near-term pre-dawn temperature, so low brackets priced off the daytime high "
              "are too dear overnight. On the other side: overnight resting orders and traders who read 'High 46' "
              "without the window rule. We buy NO net of fees, once per forecast, to settlement. m1: the LST day comes "
              "from the event ticker's date, not the close. Wrong if after 25 "
              "traded city-days realised edge at fill is below +5c/contract, or a bracket we floored settles YES "
              "more often than our bound said.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": sorted(CITIES),
        "flag_gap_f": 1.0,        # window day: max night-hour forecast >= daytime max - this
        "max_lead_h": 8.0,        # only short-lead hourly forecasts set the floor
        "lead_before_h": 6.0,     # act from 18:00 LST the evening before ...
        "act_until_h": 6.0,       # ... to 06:00 LST on the day
        "sigma_f": 2.5,           # single-hour forecast error at <= 8 h lead (degF)
        "bias_f": 1.0,            # haircut on the forecast floor
        "min_edge": 0.04,
        "min_no_px": 0.40,
        "max_no_px": 0.95,
        "mkt_frac": 0.004,
        "subj_frac": 0.012,
        "max_qty": 300,
    }

    def day_start(self, ev, close, off_h):
        """Unix time of 00:00 LST on the observation day named by the event ticker's YYMONDD suffix;
        None unless the close sits 20-36 h after it (a ticker/close mismatch fails closed)."""
        tag = str(ev or "").rsplit("-", 1)[-1]
        mon = "JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC".find(tag[2:5]) if len(tag) == 7 else -1
        if mon < 0 or mon % 3 or not (tag[:2].isdigit() and tag[5:].isdigit()) or not close:
            return None
        try:
            days = datetime(2000 + int(tag[:2]), mon // 3 + 1, int(tag[5:])).toordinal() - 719163
        except ValueError:
            return None
        s0 = days * 86400.0 - off_h * 3600.0
        return s0 if s0 + 72000.0 <= close <= s0 + 129600.0 else None

    def exposure(self, ctx, key, by_market):
        legs = []
        for tok, p in sorted(ctx.positions.items()):
            mm = p.mm or {}
            if (mm.get("id") if by_market else p.subj) == key:
                legs.append((mm, tok[-1], p.q, p.q * p.avg + (p.fee or 0.0)))
        return worst_loss(legs) if legs else 0.0

    def window_day(self, hours, s0):
        day = [v for t, v in hours if s0 + 7 * H <= t < s0 + 19 * H]
        night = [v for t, v in hours if t < s0 + 7 * H or t >= s0 + 19 * H]
        if len(day) < 10 or not night:
            return None
        return max(night) >= max(day) - self.p.flag_gap_f, max(day), max(night)

    def on_tick(self, ctx):
        p = self.p
        if ctx.limits.blocked:
            return
        mem = ctx.memory.setdefault("once", {})
        live_ids = set()
        groups = {}
        for m in ctx.markets:
            if m.series in CITIES and m.series in p.series and m.strike:
                groups.setdefault(m.event, []).append(m)
                live_ids.add(m.id)
        for k in [k for k in mem if k not in live_ids]:
            del mem[k]
        spent = {}
        lim = ctx.limits
        cap_m = min(p.mkt_frac * ctx.equity, lim.market_loss if lim.market_loss is not None else 1e9)
        cap_s = min(p.subj_frac * ctx.equity, lim.subject_loss if lim.subject_loss is not None else 1e9)
        for ev in sorted(groups):
            ms = sorted(groups[ev], key=lambda x: x.id)
            key, off = CITIES[ms[0].series]
            s0 = self.day_start(ev, ms[0].close, off)
            b = None if s0 is None else (s0, s0 + 86400.0)
            if b is None or not (b[0] - p.lead_before_h * H <= ctx.now < b[0] + p.act_until_h * H):
                continue
            ext = ctx.ext.get(key) or {}
            hours = [(t, v) for t, v in hourly(ext.get("data")) if b[0] <= t < b[1]]
            flag = self.window_day(hours, b[0])
            if not flag or not flag[0]:
                continue
            near = [v for t, v in hours if t < b[0] + 7 * H and t >= ctx.now - H and t - ctx.now <= p.max_lead_h * H]
            if not near:
                continue
            floor_t = max(near) - p.bias_f
            stamp = ext.get("ts") or 0
            subj = ctx.subject(ms[0])
            for m in ms:
                u = yes_top(m)
                if u is None or u + 0.5 >= floor_t or mem.get(m.id) == stamp:
                    continue
                fair = norm_cdf((u + 0.5 - floor_t) / p.sigma_f)
                na = m.na
                if na is None or not (p.min_no_px <= na <= p.max_no_px):
                    continue
                cost = ctx.cost_per(m.id, na)
                edge = (1.0 - fair) - cost
                if edge < p.min_edge:
                    continue
                room = min(cap_m - self.exposure(ctx, m.id, True) - spent.get(m.id, 0.0),
                           cap_s - self.exposure(ctx, subj, False) - spent.get(subj, 0.0))
                qty = min(int(max(0.0, room) / cost), int(p.max_qty))
                if qty < 1:
                    continue
                ctx.buy(m.token("N"), qty, fair, limit=na, tag=f"predawn floor {floor_t:.0f}F")
                mem[m.id] = stamp
                spent[m.id] = spent.get(m.id, 0.0) + qty * cost
                spent[subj] = spent.get(subj, 0.0) + qty * cost
                ctx.log(f"window day {key}: day {flag[1]:.0f}F night {flag[2]:.0f}F floor {floor_t:.0f}F; "
                        f"NO {m.id} x{qty} @ {na:.2f} edge {edge:.2f}")
    # EVOLVE-BLOCK-END
