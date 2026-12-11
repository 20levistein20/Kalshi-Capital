"""P2 Maker / MAKER-002 m1 (parent P2-05, p2_wx_ladder): ladder-consistent market making in the central buckets of next-day KXHIGH city ladders.

Idea: research/ideas/MAKER-002.md. The buckets of one city-day ladder are mutually exclusive and exhaustive,
so the ladder's own prices pin a fair: f_k = mid_k / sum(mids), with mids from the microprice (levels under 5
contracts ignored). We quote post-only around f_k on buckets priced 20-70c with a 2c+ book spread, before the
observation day starts (local midnight: the CLI day's running maximum is observed from then on), on series
that charge no maker fee (m.fee[2] == 0 checked every tick).

Scope (committee rework): only the exact city series in PARAMS["series"] with m.cat == "weather" (a bare
"KXHIGH" prefix also caught KXHIGHINFLATION, KXHIGHMOVDJT and partial KXHIGHT* ladders), and only full
ladders (>= 6 buckets). Far tails usually show no YES bid (or no YES ask): such a bucket keeps the ladder and
enters the normalisation with a one-sided mid ((bid or 0) + (ask or 1)) / 2, but is never quoted itself.

NWS (ctx.ext nws_<city>) is a sanity bound only: a bucket whose ladder fair is more than 25pp from a simple
Normal(forecast max, 3F) bucket probability is skipped (stale book or data error). A missing feed skips the
bound, never the ladder logic.

m1 (one change, plumbing): the quoting cutoff is local midnight LST of the observation day, from the ticker date
and a fixed LST UTC offset per city (NWS CLI days are local standard time all year), never from `close`, which
Kalshi moved on the Dec 11 ladders (01:00 next day -> 23:59 LST on the day; LESSONS.md ## P4-04). `close - 1 h`
stays as an outer bound only. Each tick logs the in-window ladder count so a blind gate shows as 0, not silence.

Guards: the city-day is ONE subject, sized by the exact worst case across its buckets (sdk.worst_loss); a 1c
skew against held inventory once half the cap is used; a 1c fade on the swept side for a few ticks; a whole-
ladder pull when the summed absolute move of the bucket mids reaches 8c in one tick (a model-run update).
"""
import math
import re

from engine.sdk import Strategy, norm_cdf, worst_loss

MONTHS = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06", "JUL": "07",
          "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}
OBS_DAY = re.compile(r"-(\d{2})([A-Z]{3})(\d{2})")
LST_UTC = {"KXHIGHNY": 5, "KXHIGHPHIL": 5, "KXHIGHMIA": 5, "KXHIGHCHI": 6, "KXHIGHAUS": 6, "KXHIGHDEN": 7,
           "KXHIGHLAX": 8}                       # hours behind UTC in local standard time (no DST: CLI days)
NWS_KEY = {"KXHIGHNY": "nws_nyc", "KXHIGHCHI": "nws_chi", "KXHIGHMIA": "nws_mia", "KXHIGHAUS": "nws_aus",
           "KXHIGHDEN": "nws_den", "KXHIGHLAX": "nws_lax", "KXHIGHPHIL": "nws_phl"}


def obs_date(event):
    """An event ticker ending '-26DEC02' -> '2026-12-02' (the observation day it codes), or None."""
    g = OBS_DAY.search(str(event or ""))
    if not g or g.group(2) not in MONTHS:
        return None
    return f"20{g.group(1)}-{MONTHS[g.group(2)]}-{g.group(3)}"


def day_ts(date):
    """Unix seconds of 00:00 UTC on an ISO date string (civil-from-days, no clock needed)."""
    y, mo, d = int(date[:4]), int(date[5:7]), int(date[8:10])
    y -= mo <= 2
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (mo + (-3 if mo > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return (era * 146097 + doe - 719468) * 86400.0


def bucket_range(strike):
    """Kalshi integer-degree bucket -> (lo, hi) on the continuous scale; reads strike type, never infers it."""
    t, lo, hi = strike.get("type"), strike.get("floor"), strike.get("cap")
    if t == "between" and lo is not None and hi is not None:
        return lo - 0.5, hi + 0.5
    if t in ("greater", "greater_or_equal") and lo is not None:
        return (lo + 0.5 if t == "greater" else lo - 0.5), None
    if t in ("less", "less_or_equal") and hi is not None:
        return None, (hi - 0.5 if t == "less" else hi + 0.5)
    return None


def side_px(lv_px, lv_sz, fallback, min_sz):
    return lv_px if lv_sz >= min_sz else fallback


class WeatherLadderMaker(Strategy):
    NAME = "City-day ladder maker m1"
    POD = "P2"
    CADENCE = "fast"
    THESIS = ("Forecast-driven weather takers (hobbyists and LLM agents, who lost 16-31% in Prediction Arena) pay "
              "the spread in central KXHIGH buckets; the ladder is exhaustive, so normalised bucket mids give a "
              "model-free fair and we quote post-only around it before the observation day, with no maker fee. "
              "Wrong if, after 1,500 filled contracts or 14 days, the mean signed 60-min markout against the "
              "normalised ladder mid is below -0.25c per contract, or net P&L falls below -$300.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXHIGHAUS", "KXHIGHCHI", "KXHIGHDEN", "KXHIGHLAX", "KXHIGHMIA", "KXHIGHNY", "KXHIGHPHIL"],
        "min_legs": 6,
        "size": 20,
        "offset": 0.01,
        "min_net": 0.004,
        "band": [0.20, 0.70],
        "min_spread": 0.02,
        "min_level": 5,
        "sum_ok": [0.85, 1.25],
        "nws_sd": 3.0,
        "nws_gap": 0.25,
        "obs_start_local_h": 0,
        "max_buckets": 8,
        "subj_frac": 0.015,
        "mkt_frac": 0.005,
        "skew": 0.01,
        "fade": 0.01,
        "fade_ticks": 5,
        "ladder_move": 0.08,
        "pull_ticks": 15,
        "max_days": 14,
        "ttl": 20,
    }

    def nws_max(self, ctx, series, date):
        feed = (ctx.ext.get(NWS_KEY.get(series, "")) or {}).get("data") or {}
        periods = (feed.get("properties") or {}).get("periods") or []
        temps = []
        for it in periods:
            st, t = it.get("startTime"), it.get("temperature")
            if isinstance(st, str) and st[:10] == date and isinstance(t, (int, float)):
                temps.append(float(t))
        return max(temps) if len(temps) >= 6 else None

    def ladder_fair(self, ms):
        mids = []
        for m in ms:
            b = side_px(m.yb, m.ybs or 0.0, None, self.p.min_level)
            a = side_px(m.ya, m.yas or 0.0, None, self.p.min_level)
            if b is not None and a is not None and (m.ybs or 0) + (m.yas or 0) > 0:
                mids.append((b * m.yas + a * m.ybs) / (m.ybs + m.yas))
            else:                                   # one-sided tail: no bid counts as 0, no ask as 1
                mids.append(((m.yb or 0.0) + (m.ya if m.ya is not None else 1.0)) / 2.0)
        s = sum(mids)
        if not (self.p.sum_ok[0] <= s <= self.p.sum_ok[1]):
            return None, mids
        return [x / s for x in mids], mids

    def on_tick(self, ctx):
        p, now, tick = self.p, ctx.now, ctx.tick
        mem = ctx.memory
        fade = {k: v for k, v in (mem.get("fade") or {}).items() if v > tick}
        pull = {k: v for k, v in (mem.get("pull") or {}).items() if v > tick}
        prev = mem.get("mids") or {}
        posted = mem.get("posted") or {}
        for mid in sorted(posted):
            b, a = posted[mid]
            for pr in ctx.trades(mid):
                if pr.get("side") == "no" and b is not None and pr["yp"] <= b + 1e-9:
                    fade[mid + "|b"] = tick + p.fade_ticks
                elif pr.get("side") == "yes" and a is not None and pr["yp"] >= a - 1e-9:
                    fade[mid + "|a"] = tick + p.fade_ticks

        ladders, scope = {}, set(p.series)
        for m in ctx.markets:
            if m.event and m.cat == "weather" and m.series in scope:
                ladders.setdefault(m.event, []).append(m)

        mids_now, picks, in_window = {}, [], 0
        for ev in sorted(ladders):
            ms = ladders[ev]
            if len(ms) < p.min_legs or any((m.yb is None and m.ya is None) or not m.strike or (m.fee or [0, 0, 0])[2]
                                           for m in ms):
                continue
            rng = [bucket_range(m.strike) for m in ms]
            if any(r is None for r in rng):
                continue
            order = sorted(range(len(ms)), key=lambda i: (rng[i][0] if rng[i][0] is not None else -1e9))
            ms = [ms[i] for i in order]
            rng = [rng[i] for i in order]
            date = obs_date(ev)
            close = min(m.close or 0 for m in ms)
            end = max((m.exp or m.close or 0) for m in ms)
            if date is None or not close or end - now > p.max_days * 86400.0:
                continue
            off = LST_UTC.get(ms[0].series or "")             # the day and its local midnight come from the ticker
            if off is None:
                continue
            cutoff = min(day_ts(date) + (p.obs_start_local_h + off) * 3600.0, close - 3600.0)
            if now >= cutoff:
                continue
            in_window += 1
            fair, mids = self.ladder_fair(ms)
            mids_now[ev] = [round(x, 4) for x in mids]
            old = prev.get(ev)
            if old and len(old) == len(mids) and sum(abs(x - y) for x, y in zip(mids, old)) >= p.ladder_move:
                pull[ev] = tick + p.pull_ticks
            if fair is None or ev in pull:
                continue
            tmax = self.nws_max(ctx, ms[0].series or "", date)
            for i, m in enumerate(ms):
                f = fair[i]
                if m.yb is None or m.ya is None:     # a one-sided bucket informs the fair but is never quoted
                    continue
                if not (p.band[0] <= f <= p.band[1]) or m.ya - m.yb < p.min_spread - 1e-9:
                    continue
                if tmax is not None:
                    lo, hi = rng[i]
                    pa = 1.0 if lo is None else 1.0 - norm_cdf((lo - tmax) / p.nws_sd)
                    pb = 0.0 if hi is None else 1.0 - norm_cdf((hi - tmax) / p.nws_sd)
                    if abs(f - (pa - pb)) > p.nws_gap:
                        continue
                picks.append((-(m.vol24 or 0.0), m.id, m, f, ev))
        picks.sort(key=lambda x: (x[0], x[1]))

        want, new_posted, legs_by = [], {}, {}
        for _, _, m, f, ev in picks[: p.max_buckets]:
            subj = ctx.subject(m)
            if subj not in legs_by:
                legs_by[subj] = [(pz.mm, tok[-1], pz.q, pz.q * pz.avg + (pz.fee or 0.0))
                                 for tok, pz in sorted(ctx.positions.items()) if pz.subj == subj]
            legs = legs_by[subj]
            cap_s = min(p.subj_frac * ctx.equity, 1e9 if ctx.limits.subject_loss is None else ctx.limits.subject_loss)
            cap_m = min(p.mkt_frac * ctx.equity, 1e9 if ctx.limits.market_loss is None else ctx.limits.market_loss)
            wl = worst_loss(legs)
            hy, hn = ctx.pos(m.token("Y")), ctx.pos(m.token("N"))
            if wl > 0.5 * cap_s:
                f += -p.skew if hy > hn else (p.skew if hn > hy else 0.0)
            tk = m.tick or 0.01
            imp = tk if m.ya - m.yb >= 3 * tk - 1e-9 else 0.0
            bid = math.floor(min(m.yb + imp, f - p.offset - (p.fade if (m.id + "|b") in fade else 0.0)) / tk + 1e-9) * tk
            ask = math.ceil(max(m.ya - imp, f + p.offset + (p.fade if (m.id + "|a") in fade else 0.0)) / tk - 1e-9) * tk
            bid = bid if 0 < bid < m.ya - 1e-9 else None
            ask = ask if m.yb + 1e-9 < ask < 1 else None
            for tok_buy, tok_held, px, fs in ((m.token("Y"), m.token("N"), bid, f), (m.token("N"), m.token("Y"), ask, 1.0 - f)):
                if px is None:
                    continue
                held = ctx.pos(tok_held)
                if held >= 1:                       # reduce inventory first: sell what we hold on that side
                    sp = round(1.0 - px if tok_held.endswith(":N") else px, 4)
                    want.append((tok_held, "sell", sp, int(min(held, p.size)), f))
                    continue
                bp = round(px if tok_buy.endswith(":Y") else 1.0 - px, 4)
                cost = ctx.cost_per(m.id, bp, maker=True)
                if fs - cost < p.min_net:
                    continue
                q = int(min(p.size, (cap_s - worst_loss(legs)) / cost,
                            (cap_m - worst_loss([l for l in legs if l[0]["id"] == m.id])) / cost))
                if q < 1:
                    continue
                legs.append(({"id": m.id, "event": m.event, "mx": m.mx, "strike": m.strike}, tok_buy[-1], q, q * cost))
                want.append((tok_buy, "buy", bp, q, f))
            new_posted[m.id] = [bid, ask]

        keyed = {(w[0], w[1]): w for w in want}
        for o in ctx.resting:
            w = keyed.get((o.inst, o.side))
            if w is not None and abs(o.limit - w[2]) < 1e-9 and o.qty <= w[3]:
                keyed.pop((o.inst, o.side))
            else:
                ctx.cancel(o.id)
        for key in sorted(keyed):
            tok, side, px, q, f = keyed[key]
            if side == "buy":
                ctx.buy(tok, q, f, limit=px, post_only=True, ttl=p.ttl, tag="mm-wx")
            else:
                ctx.sell(tok, q, limit=px, post_only=True, ttl=p.ttl, tag="mm-wx-inv", fair=f)
        ctx.watch(*sorted(new_posted))
        mem.update(fade=fade, pull=pull, mids=mids_now, posted=new_posted)
        ctx.log(f"in-window ladders: {in_window}, quotable buckets: {len(picks)}")
        if want:
            ctx.log(f"{len(new_posted)} buckets quoted, {len(pull)} ladders pulled")
    # EVOLVE-BLOCK-END
