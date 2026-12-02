"""P1 Tail - LONGSHOT-001: maker-side NO on 3-12c tail buckets of next-day city temperature ladders.

The only P1 bot on KXHIGH*/KXLOW* tails (lead's instruction, 2026-12-01). New evidence says the NYC ladder
implies sigma ~1.1F against a day-1 MOS RMSE of ~3.3F, so the tails may be cheap rather than rich. This bot
therefore sells a tail only when the NWS hourly forecast for the settlement station (ctx.ext nws_<city>)
with sigma >= 2.5F still puts P(YES) at least 2c BELOW the YES bid. The forecast high is the max of the hourly
values plus a documented +1F bias term (lows: min minus 1F), because hourly samples miss the true extreme. With no feed for a city, it quotes
nothing (fails closed). Quotes rest as post-only NO bids from the day before; all are withdrawn before
local midnight (LST) of the observation day, because intraday flow is informed. Hold to settlement
(next day). A city-day ladder is one subject; cities in one region share 2x the subject cap.
"""
import math
import re
from datetime import datetime, timezone

from engine.sdk import Strategy, kelly_binary, norm_cdf

_DATE = re.compile(r"-(\d{2})(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{2})")
_MON = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10,
        "NOV": 11, "DEC": 12}


def _event_day(m):
    """UTC midnight of the date code in the event ticker (the observation date), or None."""
    g = _DATE.search(str(m.get("event") or m.get("id") or ""))
    if not g:
        return None
    try:
        return datetime(2000 + int(g.group(1)), _MON[g.group(2)], int(g.group(3)), tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


def _temp_f(pr):
    """NWS period temperature in F: a plain number (unit in temperatureUnit) or a QuantitativeValue
    dict {"value": x, "unitCode": "wmoUnit:degC" | "wmoUnit:degF"}. None if missing or unparseable."""
    if not isinstance(pr, dict):
        return None
    raw, unit = pr.get("temperature"), str(pr.get("temperatureUnit") or "F")
    if isinstance(raw, dict):
        raw, unit = raw.get("value"), ("C" if "degC" in str(raw.get("unitCode") or "") else "F")
    if isinstance(raw, bool) or raw is None:
        return None
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return None
    if v != v or abs(v) > 200.0:                  # NaN or garbage
        return None
    return v * 9.0 / 5.0 + 32.0 if unit.upper().startswith("C") else v


class WeatherTailNo(Strategy):
    NAME = "Weather tail NO, NWS-calibrated"
    POD = "P1"
    CADENCE = "fast"
    THESIS = ("Takers buying 3-12c YES on next-day city temperature tails overpay (BDW: Climate & Weather FLB slope "
              "0.031***, buyers at <=10c lose >60%); we rest NO bids so we only trade against that flow, maker fee "
              "free. Because the ladder's implied sigma (~1.1F) is tighter than forecast error (~3.3F), we sell a tail "
              "only when the NWS forecast with sigma>=2.5F puts P(YES) at least 2c under the bid. Wrong if, after "
              ">=400 settled fills over >=60 city-days, realised YES frequency is at or above the price we sold at "
              "(z<0), or cumulative net P&L falls below -3% of the bot's capital.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "prefixes": ["KXHIGH", "KXLOW"],
        "lo": 0.03, "hi": 0.12,            # YES price we sell at
        "flb_m": 0.25,                     # planning overpricing of the tail (fraction of price)
        "haircut": 0.005,                  # adverse-selection haircut, $/contract
        "min_edge": 0.002,
        "cal_gap": 0.02,                   # model P(YES) must sit this far under the YES bid (lead's gate)
        "sigma_f": 3.0, "sigma_min": 2.5,  # forecast-max error, F
        "bias_f": 1.0,                     # the max (min) of hourly NWS values reads ~1F under (over) the CLI
                                           # daily high (low), which is sampled between the hours: highs +1F,
                                           # lows -1F so the model centre is unbiased (committee rework)
        "min_hours": 18,                   # forecast hours needed inside the observation day
        "join_max_queue": 300,             # join the NO-bid queue up to this size, else improve one tick
        "mkt_frac": 0.005, "subj_frac": 0.015, "region_mult": 2.0,
        "kelly": 0.25, "min_qty": 5, "ttl": 24, "max_quotes": 16,   # long TTL: cancels are explicit
        "max_lead_h": 30.0,                # quote only from this long before the observation day starts
        "min_lead_s": 600,                 # withdraw this long before local midnight (plus one tick gap)
        "fade_move": 0.03, "fade_n": 800, "freeze_h": 3.0,
    }
    # city code -> (LST hours behind UTC, region, NWS feed)
    CITY = {"NY": (5, "NE", "nws_nyc"), "NYC": (5, "NE", "nws_nyc"), "PHIL": (5, "NE", "nws_phl"),
            "PHL": (5, "NE", "nws_phl"), "BOS": (5, "NE", None), "DC": (5, "NE", None), "MIA": (5, "SE", "nws_mia"),
            "ATL": (5, "SE", None), "CHI": (6, "MW", "nws_chi"), "MSP": (6, "MW", None), "AUS": (6, "S", "nws_aus"),
            "DAL": (6, "S", None), "HOU": (6, "S", None), "DEN": (7, "MT", "nws_den"), "PHX": (7, "MT", None),
            "LAX": (8, "W", "nws_lax"), "SFO": (8, "W", None), "SEA": (8, "W", None)}

    def city(self, series):
        for pre in self.p.prefixes:
            if series.startswith(pre):
                code = series[len(pre):]
                if code in self.CITY:
                    return code, pre
                if code[1:] in self.CITY:
                    return code[1:], pre
        return None, None

    def forecast_extreme(self, ctx, key, day0, off_h, want_max):
        """Max (or min) NWS hourly temperature (F) over the observation day in LST, or None."""
        feed = ctx.ext.get(key) if key else None
        try:
            periods = feed["data"]["properties"]["periods"]
        except (TypeError, KeyError):
            return None
        a = day0 + off_h * 3600.0
        temps = []
        for pr in periods or []:
            try:
                t = datetime.fromisoformat(str(pr["startTime"]).replace("Z", "+00:00")).timestamp()
            except (KeyError, TypeError, ValueError, AttributeError):
                continue
            v = _temp_f(pr)
            if v is None:
                continue
            if a <= t < a + 86400.0:
                temps.append(v)
        if len(temps) < self.p.min_hours:
            return None
        return max(temps) if want_max else min(temps)

    @staticmethod
    def model_yes(strike, mu, sd):
        """P(YES) for an integer-settled temperature strike given X ~ N(mu, sd)."""
        t, lo, hi = strike.get("type"), strike.get("floor"), strike.get("cap")
        cdf = lambda x: norm_cdf((x - mu) / sd)       # noqa: E731
        try:
            if t == "greater":
                return 1.0 - cdf(lo + 0.5)
            if t == "greater_or_equal":
                return 1.0 - cdf(lo - 0.5)
            if t == "less":
                return cdf(hi - 0.5)
            if t == "less_or_equal":
                return cdf(hi + 0.5)
            if t == "between":
                return max(0.0, cdf(hi + 0.5) - cdf(lo - 0.5))
        except TypeError:
            return None
        return None

    def on_tick(self, ctx):
        p, now, mem = self.p, ctx.now, ctx.memory
        gap = min(2100.0, max(0.0, now - mem.get("last", now)))
        mem["last"] = now
        lead = p.min_lead_s + gap
        frz = {k: v for k, v in (mem.get("frz") or {}).items() if v > now}
        posted = mem.get("post") or {}
        cands, region_of = {}, {}
        mkts = sorted(ctx.series(*p.prefixes), key=lambda m: m.id)
        for m in mkts:
            code, pre = self.city(m.series or "")
            day0 = _event_day(m)
            if code is None or day0 is None or not m.strike:
                continue
            off, region, key = self.CITY[code]
            subj = ctx.subject(m)
            region_of[subj] = region
            cutoff = day0 + off * 3600.0
            res = m.exp or m.close
            if not (cutoff - p.max_lead_h * 3600.0 <= now < cutoff - lead) or res is None or res - now > 14 * 86400:
                continue
            if subj in frz or m.ya is None or m.yb is None:
                continue
            tick = m.tick or 0.01
            nb = m.nb if m.nb is not None else round(1.0 - m.ya, 4)
            L = nb
            if (m.nbs or 0) > p.join_max_queue and m.ya - m.yb >= 2 * tick - 1e-9:
                L = round(nb + tick, 4)
            y = 1.0 - L
            if not (p.lo <= y <= p.hi):
                continue
            ext = self.forecast_extreme(ctx, key, day0, off, pre == "KXHIGH")
            if ext is None:
                continue                                          # no calibration, no quote
            mu = ext + p.bias_f if pre == "KXHIGH" else ext - p.bias_f
            py = self.model_yes(m.strike, mu, max(p.sigma_min, p.sigma_f))
            if py is None or py > m.yb - p.cal_gap:
                continue
            fair = min(0.99, max(py, y * (1.0 - p.flb_m)))
            cost = ctx.cost_per(m.id, L, maker=True)
            edge = (1.0 - fair) - cost - p.haircut
            if edge >= p.min_edge:
                cands[m.token("N")] = (edge, m, L, fair, cost, subj)
        # ---- fade: adverse moves or heavy YES buying on markets we quote or hold
        for o in ctx.resting:
            m = ctx.get(o.inst)
            if m is None or o.side != "buy":
                continue
            p0 = (posted.get(m.id) or [None])[0]
            ybuy = sum(t["n"] for t in ctx.trades(m.id) if t.get("side") == "yes")
            if (p0 is not None and m.mid is not None and m.mid - p0 >= p.fade_move) or ybuy >= p.fade_n:
                frz[o.subj] = now + p.freeze_h * 3600.0
        # ---- cancel what is no longer wanted at the same price
        keep = set()
        for o in ctx.resting:
            c = cands.get(o.inst)
            if o.side == "buy" and (c is None or abs(c[2] - o.limit) > 1e-6 or o.subj in frz):
                ctx.cancel(o.id)
            elif o.side == "buy":
                keep.add(o.inst)
        # ---- budgets from what is left
        used, used_mkt, used_reg = {}, {}, {}
        legs = [(t, x.subj, x.q * x.avg + (x.fee or 0.0)) for t, x in ctx.positions.items()]
        legs += [(o.inst, o.subj, o.qty * o.limit + (o.fee_est or 0.0)) for o in ctx.resting if o.side == "buy"]
        for tok, subj, c in legs:
            used[subj] = used.get(subj, 0.0) + c
            used_mkt[tok[:-2]] = used_mkt.get(tok[:-2], 0.0) + c
            rg = region_of.get(subj)
            if rg:
                used_reg[rg] = used_reg.get(rg, 0.0) + c
        eq = max(0.0, ctx.equity)
        lim = ctx.limits
        cap_m = min(lim.market_loss or 0.0, p.mkt_frac * eq)
        cap_s = min(lim.subject_loss or 0.0, p.subj_frac * eq)
        cap_r = p.region_mult * cap_s
        n_new = 0
        ranked = sorted(cands.items(), key=lambda kv: (-kv[1][0], kv[0]))
        ctx.watch(*[c[1].id for _, c in ranked[:20]])
        for tok, (edge, m, L, fair, cost, subj) in ranked:
            if tok in keep or subj in frz or n_new >= p.max_quotes:
                continue
            rg = region_of.get(subj)
            room = min(cap_m - used_mkt.get(m.id, 0.0), cap_s - used.get(subj, 0.0), cap_r - used_reg.get(rg, 0.0))
            want = kelly_binary(1.0 - fair, cost) * p.kelly * eq / cost
            q = math.floor(min(want, room / cost, ctx.cash / cost))
            if q < p.min_qty:
                continue
            ctx.buy(tok, q, fair, limit=L, post_only=True, ttl=p.ttl, tag="wx tail NO")
            posted[m.id] = [m.mid, now]
            used[subj] = used.get(subj, 0.0) + q * cost
            used_mkt[m.id] = used_mkt.get(m.id, 0.0) + q * cost
            used_reg[rg] = used_reg.get(rg, 0.0) + q * cost
            n_new += 1
        live = {o.inst[:-2] for o in ctx.resting}
        mem["post"] = {k: v for k, v in posted.items() if k in live or (ctx.get(k) is not None and now - v[1] < 86400)}
        mem["frz"] = frz
        if n_new:
            ctx.log(f"posted {n_new} tail NO bids; {len(cands)} calibrated candidates")
    # EVOLVE-BLOCK-END
