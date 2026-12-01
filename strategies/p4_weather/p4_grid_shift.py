"""P4 Weather - WEATHER-004: NWS forecast-update lag, measured against the ladder's own distribution.

When an NWS grid update moves the settlement-window maximum of the station's hourly forecast by
>= min_jump degF, KXHIGH ladders re-price with a lag (third-party prior: 10-30 min). We never trade
the LEVEL of NWS against the market (the paid lesson: the model usually comes to Kalshi). We fit the
ladder's own normal (centre mu, width sd) from the normalised mids just before the update, shift
only the centre by beta x the forecast change, and buy (taker, held to Kalshi's result) the brackets
whose stale quotes sit beyond that shifted fair by fee + min_edge.

* Day-ahead ladders only (the LST day has not started), so the full 24 LST hours are in the hourly
  forecast; intraday is left to the station-floor bot.
* An update counts only when the feed refreshed (new fetch stamp) and, when the payload carries
  updateTime/generatedAt, only if it is younger than max_age_min.
* If the ladder centre has already covered >= max_done of the expected move, there is no lag left
  and nothing is bought. Signals expire after signal_min; one entry per market per signal.
"""
import math
from datetime import datetime

from engine.sdk import Strategy, norm_cdf, worst_loss

FEEDS = {"KXHIGHNY": ("nws_nyc", -5), "KXHIGHCHI": ("nws_chi", -6), "KXHIGHMIA": ("nws_mia", -5),
         "KXHIGHAUS": ("nws_aus", -6), "KXHIGHDEN": ("nws_den", -7), "KXHIGHLAX": ("nws_lax", -8),
         "KXHIGHPHIL": ("nws_phl", -5)}


def when(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def settle_day(close, off_h):
    if not close:
        return None
    off = off_h * 3600.0
    end = math.floor((close + off) / 86400.0) * 86400.0 - off
    return (end - 86400.0, end) if close - end <= 43200.0 else None


def bounds(m):
    """(lo, hi) whole degrees that settle YES; None = open-ended."""
    s = m.strike or {}
    t, f, c = s.get("type"), s.get("floor"), s.get("cap")
    if t == "between" and f is not None and c is not None:
        return math.ceil(f - 1e-6), math.floor(c + 1e-6)
    if t == "greater" and f is not None:
        return math.floor(f + 1e-6) + 1, None
    if t == "greater_or_equal" and f is not None:
        return math.ceil(f - 1e-6), None
    if t == "less" and c is not None:
        return None, math.ceil(c - 1e-6) - 1
    if t == "less_or_equal" and c is not None:
        return None, math.floor(c + 1e-6)
    return None


def p_bucket(lo, hi, mu, sd):
    a = 0.0 if lo is None else norm_cdf((lo - 0.5 - mu) / sd)
    b = 1.0 if hi is None else norm_cdf((hi + 0.5 - mu) / sd)
    return max(0.0, b - a)


def window_max(payload, start, end):
    props = payload.get("properties") if isinstance(payload, dict) else None
    if not isinstance(props, dict):
        return None, None
    vals = []
    for q in props.get("periods") or []:
        if not isinstance(q, dict):
            continue
        t, v = when(q.get("startTime")), q.get("temperature")
        unit = str(q.get("temperatureUnit") or "F")
        if isinstance(v, dict):
            unit, v = ("C" if "degC" in str(v.get("unitCode")) else "F"), v.get("value")
        if t is None or not (start <= t < end) or not isinstance(v, (int, float)):
            continue
        vals.append(v * 1.8 + 32.0 if unit == "C" else float(v))
    upd = when(props.get("updateTime") or props.get("generatedAt"))
    return (max(vals) if len(vals) >= 22 else None), upd


class P4GridShift(Strategy):
    NAME = "P4 NWS update lag"
    POD = "P4"
    CADENCE = "fast"
    THESIS = ("WEATHER-004. NWS grid updates that move the station's LST-day max by 2F+ reach KXHIGH ladders with "
              "a lag; most traders check apps by hand. On the other side: resting quotes priced on the previous "
              "grid. We shift only the centre of the ladder's own fitted distribution by beta x the change (never "
              "NWS level vs market), buy stale brackets net of the taker fee, hold to settlement, and skip when "
              "the ladder already moved. Wrong if after 50 settled trades realised edge at fill is below "
              "+2c/contract or net P&L is negative after 30 days.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": sorted(FEEDS),
        "min_jump": 2.0,          # degF change in the forecast window max
        "beta": 0.7,              # share of the forecast change the ladder is expected to adopt
        "max_done": 0.7,          # ladder already moved this share -> no lag left
        "max_age_min": 45,        # an update older than this (by updateTime) is not news
        "signal_min": 60,
        "sd_floor": 1.0,
        "sd_cap": 6.0,
        "min_edge": 0.03,
        "lo_px": 0.05,             # no YES below 5c: the longshot zone where takers lose most
        "hi_px": 0.97,
        "mkt_frac": 0.004,
        "subj_frac": 0.012,
        "max_qty": 250,
    }

    def fit(self, ms):
        """Ladder-implied (mu, sd, {id: normalised mid}) or None."""
        pts, tot = [], 0.0
        for m in ms:
            r = bounds(m)
            if r is None or m.yb is None or m.ya is None:
                return None
            lo, hi = r
            c = (lo + hi) / 2.0 if lo is not None and hi is not None else (hi - 1.0 if lo is None else lo + 1.0)
            w = (m.yb + m.ya) / 2.0
            pts.append((m.id, c, w))
            tot += w
        if tot <= 0 or len(pts) < 3:
            return None
        mu = sum(c * w for _, c, w in pts) / tot
        var = sum(w * (c - mu) ** 2 for _, c, w in pts) / tot + 1.0 / 3.0
        sd = min(self.p.sd_cap, max(self.p.sd_floor, math.sqrt(var)))
        return mu, sd, {i: w / tot for i, w in ((i, w) for i, _, w in pts)}

    def worst(self, ctx, subj):
        legs = [(p.mm or {}, t[-1], p.q, p.q * p.avg + (p.fee or 0.0))
                for t, p in sorted(ctx.positions.items()) if p.subj == subj]
        return worst_loss(legs) if legs else 0.0

    def on_tick(self, ctx):
        p = self.p
        st = ctx.memory.setdefault("ev", {})
        ladders = {}
        for m in ctx.markets:
            if m.series in FEEDS and m.series in p.series:
                ladders.setdefault(m.event, []).append(m)
        for k in [k for k in st if k not in ladders]:
            del st[k]
        if ctx.limits.blocked:
            return
        lim = ctx.limits
        cap_m = min(p.mkt_frac * ctx.equity, lim.market_loss if lim.market_loss is not None else 1e9)
        cap_s = min(p.subj_frac * ctx.equity, lim.subject_loss if lim.subject_loss is not None else 1e9)
        for ev in sorted(ladders):
            ms = sorted(ladders[ev], key=lambda x: x.id)
            key, off = FEEDS[ms[0].series]
            day = settle_day(ms[0].close, off)
            if day is None or ctx.now >= day[0]:
                continue
            fitted = self.fit(ms)
            feed = ctx.ext.get(key) or {}
            fmax, upd = window_max(feed.get("data"), day[0], day[1])
            if fitted is None or fmax is None:
                continue
            mu, sd, w = fitted
            s = st.get(ev)
            stamp = feed.get("ts") or 0
            if s is None:
                st[ev] = {"f": fmax, "ts": stamp, "mu": mu, "sd": sd}
                continue
            if stamp != s["ts"]:
                jump = fmax - s["f"]
                fresh = upd is None or ctx.now - upd <= p.max_age_min * 60
                if abs(jump) >= p.min_jump and fresh:
                    s["sig"] = {"d": jump, "mu0": s["mu"], "sd0": s["sd"], "t": ctx.now, "done": []}
                    ctx.log(f"{key} update {s['f']:.0f}F -> {fmax:.0f}F; ladder mu {s['mu']:.1f}")
                s["f"], s["ts"] = fmax, stamp
            sig = s.get("sig")
            if sig and ctx.now - sig["t"] > p.signal_min * 60:
                s.pop("sig", None)
                sig = None
            if not sig:
                s["mu"], s["sd"] = mu, sd
                continue
            move = p.beta * sig["d"]
            if abs(move) < 1e-9 or (mu - sig["mu0"]) / move >= p.max_done:
                continue
            target = sig["mu0"] + move
            subj = ctx.subject(ms[0])
            room_s = cap_s - self.worst(ctx, subj)
            for m in ms:
                if m.id in sig["done"]:
                    continue
                lo, hi = bounds(m)
                fair = p_bucket(lo, hi, target, sig["sd0"])
                best = None
                for side, px, ps in (("Y", m.ya, fair), ("N", m.na, 1.0 - fair)):
                    if px is None or not (p.lo_px <= px <= p.hi_px):
                        continue
                    cost = ctx.cost_per(m.id, px)
                    if ps - cost >= p.min_edge and (best is None or ps - cost > best[0]):
                        best = (ps - cost, side, px, cost)
                if best is None:
                    continue
                edge, side, px, cost = best
                qty = min(int(max(0.0, min(cap_m, room_s)) / cost), int(p.max_qty))
                if qty < 1:
                    break
                ctx.buy(m.token(side), qty, fair, limit=px, tag=f"grid {sig['d']:+.0f}F")
                sig["done"].append(m.id)
                room_s -= qty * cost
                ctx.log(f"{side} {m.id} x{qty} @ {px:.2f}: fair {fair:.2f} (mkt {w.get(m.id, 0):.2f}) edge {edge:.2f}")
    # EVOLVE-BLOCK-END
