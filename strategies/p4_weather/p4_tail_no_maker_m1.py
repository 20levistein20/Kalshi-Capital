"""P4 Weather - LONGSHOT-001 (weather overlap): maker NO bids on 3-12c tail buckets of day-ahead
KXHIGH ladders.

Takers buying cheap YES ("61F+ in Chicago tomorrow") overpay: Burgi/Deng/Whelan find buyers of <=10c
contracts lose >60% and a significant favourite-longshot slope in Climate & Weather. We rest a NO bid
at 1 - YES ask (join; improve one tick only when the queue is deep and the YES price stays >= 3c), so
we fill only when a taker lifts that YES, and hold to Kalshi's result. KXHIGH* charges no maker fee
(cost_per(maker=True) still prices it if a series ever does).

Rules
* Day-ahead only: every quote is withdrawn at the LST midnight that starts the observation day
  (intraday observations make YES flow informed).
* NWS veto: no quote on a bucket within veto_f degF of the station's hourly-forecast window max, nor
  where a normal(forecast, sigma_f) prices the bucket within nws_margin of its YES ask (WEATHER-004's
  calibration warning: ladders imply sigma ~1.1-1.5F vs a ~3F MOS error, so some tails are cheap).
  The forecast is the max of the hourly values plus bias_f (+1F): an hourly max reads ~1F under the
  CLI daily max. No forecast -> no quotes.
* Fade: a print that lifts YES THROUGH our level pulls the whole ladder for fade_min minutes.
* Inventory: the city-day ladder is one subject; resting bids count as filled against the cap.
* m1 (day-window fix, the same one as p4_ladder_maker_m2): the observation day's LST midnight is taken
  from the event ticker's date (YYMONDD) minus the LST offset, with the close only as a 20-36 h sanity
  check, so it holds whether Kalshi closes a ladder about 1 h after the LST day or at 23:59 LST on the
  day itself (the parent went dark on the latter from the Dec 11 ladders).
"""
import math
from datetime import datetime

from engine.sdk import Strategy, norm_cdf, worst_loss

CITY_FEED = {"KXHIGHNY": ("nws_nyc", -5), "KXHIGHCHI": ("nws_chi", -6), "KXHIGHMIA": ("nws_mia", -5),
             "KXHIGHAUS": ("nws_aus", -6), "KXHIGHDEN": ("nws_den", -7), "KXHIGHLAX": ("nws_lax", -8),
             "KXHIGHPHIL": ("nws_phl", -5)}


def ts_of(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def obs_day_start(close, off_h):
    """Unix time of the LST midnight that starts the day the market settles on."""
    if not close:
        return None
    end = math.floor((close + off_h * 3600.0) / 86400.0) * 86400.0 - off_h * 3600.0
    return end - 86400.0 if close - end <= 12 * 3600.0 else None


def fc_max(feed, start):
    props = feed.get("properties") if isinstance(feed, dict) else None
    per = props.get("periods") if isinstance(props, dict) else None
    hi, n = None, 0
    for q in per if isinstance(per, list) else []:
        t = ts_of(q.get("startTime")) if isinstance(q, dict) else None
        v = q.get("temperature") if t is not None else None
        if isinstance(v, dict):
            v = None if v.get("value") is None else (v["value"] * 1.8 + 32.0 if "degC" in str(v.get("unitCode")) else v["value"])
        if t is None or not isinstance(v, (int, float)) or not (start <= t < start + 86400.0):
            continue
        n += 1
        hi = v if hi is None else max(hi, v)
    return hi if n >= 20 else None


def span(m):
    s = m.strike or {}
    t, f, c = s.get("type"), s.get("floor"), s.get("cap")
    if t == "between" and f is not None and c is not None:
        return math.ceil(f - 1e-6), math.floor(c + 1e-6)
    if t in ("greater", "greater_or_equal") and f is not None:
        return (math.floor(f + 1e-6) + 1 if t == "greater" else math.ceil(f - 1e-6)), None
    if t in ("less", "less_or_equal") and c is not None:
        return None, (math.ceil(c - 1e-6) - 1 if t == "less" else math.floor(c + 1e-6))
    return None


class P4TailNoMaker(Strategy):
    NAME = "P4 tail NO maker m1 (day-window fix)"
    POD = "P4"
    CADENCE = "fast"
    THESIS = ("LONGSHOT-001 on KXHIGH ladders. Takers overpay for 3-12c temperature tails (favourite-longshot bias, "
              "significant in Climate & Weather per Burgi/Deng/Whelan); buyers of <=10c lose over 60%. We are the "
              "maker on the other side: post-only NO bids at 1 - YES ask on day-ahead tails, no maker fee, pulled at "
              "LST midnight and faded on prints through our level, NWS forecast as a veto only. m1: the observation "
              "day comes from the event ticker's date, not the close. Wrong if after 400 "
              "settled fills over 60+ city-days the realised YES rate is at or above the price we sold at (z < 0), "
              "or cumulative P&L falls below -3% of the bot.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": sorted(CITY_FEED),
        "lo": 0.03,               # YES ask band of a tail we sell
        "hi": 0.12,
        "overpricing": 0.25,      # planning m: true P(YES) = (1 - m) x YES price
        "min_edge": 0.004,
        "deep_queue": 300,        # improve one tick only behind a queue this deep
        "veto_f": 2.0,
        "bias_f": 1.0,            # hourly-forecast max -> CLI daily max (as p1_wx_tail_no)
        "sigma_f": 3.0,
        "nws_margin": 0.01,       # NWS normal must price the bucket this far BELOW its YES ask
        "pull_h": 0.0,            # hours before the LST day starts when every quote is withdrawn
        "fade_min": 20,
        "qty": 50,
        "ttl": 6,
        "subj_frac": 0.015,
        "mkt_frac": 0.005,
        "max_quotes": 20,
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

    def committed(self, ctx, subj, mid):
        ls, lm = [], []
        for tok, p in sorted(ctx.positions.items()):
            leg = (p.mm or {}, tok[-1], p.q, p.q * p.avg + (p.fee or 0.0))
            if p.subj == subj:
                ls.append(leg)
            if (p.mm or {}).get("id") == mid:
                lm.append(leg)
        for o in ctx.resting:
            if o.side != "buy":
                continue
            leg = (o.mm or {}, o.inst[-1], o.qty, o.qty * o.limit + (o.fee_est or 0.0))
            if o.subj == subj:
                ls.append(leg)
            if (o.mm or {}).get("id") == mid:
                lm.append(leg)
        return (worst_loss(ls) if ls else 0.0), (worst_loss(lm) if lm else 0.0)

    def quote_for(self, ctx, m, fc):
        """(NO bid price, fair P(YES)) or None."""
        p = self.p
        ya, r = m.ya, span(m)
        if ya is None or r is None or not (p.lo <= ya <= p.hi):
            return None
        lo, hi = r
        gap = max(0.0, (lo - fc) if lo is not None else 0.0, (fc - hi) if hi is not None else 0.0)
        if gap <= p.veto_f:
            return None
        a = 0.0 if lo is None else norm_cdf((lo - 0.5 - fc) / p.sigma_f)
        b = 1.0 if hi is None else norm_cdf((hi + 0.5 - fc) / p.sigma_f)
        if b - a > ya - p.nws_margin:
            return None
        q = round(1.0 - ya, 2)
        if m.nb is not None and abs(m.nb - q) < 1e-6 and (m.nbs or 0) > p.deep_queue and ya - 0.01 >= p.lo:
            if m.na is None or q + 0.01 < m.na - 1e-9:
                q = round(q + 0.01, 2)
        y = 1.0 - q
        fair = y * (1.0 - p.overpricing)
        if (1.0 - fair) - ctx.cost_per(m.id, q, maker=True) < p.min_edge:
            return None
        return q, fair

    def on_tick(self, ctx):
        p = self.p
        cool = ctx.memory.setdefault("cool", {})
        posted = ctx.memory.get("posted") or {}
        for k in [k for k, v in cool.items() if v <= ctx.now]:
            del cool[k]
        mine = {}
        for o in ctx.resting:
            if o.side == "buy":
                mine.setdefault((o.mm or {}).get("id"), []).append(o)
        ladders = {}
        for m in ctx.markets:
            if m.series in CITY_FEED and m.series in p.series and m.strike:
                ladders.setdefault(m.event, []).append(m)
        want = {}
        for ev in sorted(ladders):
            ms = sorted(ladders[ev], key=lambda x: x.id)
            key, off = CITY_FEED[ms[0].series]
            s0 = self.day_start(ev, ms[0].close, off)
            if s0 is None or ctx.now >= s0 - p.pull_h * 3600.0:
                continue
            for m in ms:                       # fade: a YES print through our last NO bid = informed sweep
                lvl = posted.get(m.id)
                if lvl is not None and any(t.get("side") == "yes" and t.get("yp", 0) > 1.0 - lvl + 1e-6
                                           for t in ctx.trades(m.id)):
                    cool[ev] = ctx.now + p.fade_min * 60.0
            if ev in cool:
                continue
            fc = fc_max((ctx.ext.get(key) or {}).get("data"), s0)
            if fc is None:
                continue
            fc = fc + p.bias_f                 # the max of hourly values reads ~1F under the CLI max
            for m in ms:
                qf = self.quote_for(ctx, m, fc)
                if qf is not None:
                    want[m.id] = (m, qf[0], qf[1])
        ctx.memory["posted"] = {mid: w[1] for mid, w in want.items()}
        # cancel what we no longer want at that price
        for mid, os_ in sorted(mine.items(), key=lambda kv: str(kv[0])):
            for o in os_:
                w = want.get(mid)
                if w is None or o.inst[-1] != "N" or abs(o.limit - w[1]) > 1e-6:
                    ctx.cancel(o.id)
                else:
                    want.pop(mid)
        lim = ctx.limits
        if lim.blocked:
            return
        cap_m = min(p.mkt_frac * ctx.equity, lim.market_loss if lim.market_loss is not None else 1e9)
        cap_s = min(p.subj_frac * ctx.equity, lim.subject_loss if lim.subject_loss is not None else 1e9)
        n_live = len([o for o in ctx.resting if o.side == "buy"])
        added = {}
        for mid in sorted(want):
            if n_live >= p.max_quotes:
                break
            m, q, fair = want[mid]
            subj = ctx.subject(m)
            ws, wm = self.committed(ctx, subj, m.id)
            qty = min(int(p.qty), int(max(0.0, min(cap_s - ws - added.get(subj, 0.0), cap_m - wm)) / q))
            if qty < 1:
                continue
            added[subj] = added.get(subj, 0.0) + qty * q
            ctx.buy(m.token("N"), qty, fair, limit=q, post_only=True, ttl=int(p.ttl), tag="tail NO maker")
            ctx.watch(m.id)
            n_live += 1
    # EVOLVE-BLOCK-END
