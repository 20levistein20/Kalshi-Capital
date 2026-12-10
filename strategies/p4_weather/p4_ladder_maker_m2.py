"""P4 Weather - MAKER-002 (weather overlap): ladder-consistent two-sided quotes in the central buckets
of day-ahead KXHIGH ladders.

The six buckets of a city-day are mutually exclusive and exhaustive, so the ladder pins its own fair:
f_k = microprice_k / sum of microprices. We quote buckets priced 20-70c with a book spread >= 2c,
never inside the touch: YES bid = min(best YES bid, f - 1c) and YES offer (a NO bid at 1 - offer) =
max(best YES ask, f + 1c), 20 a side, no maker fee on KXHIGH*. The other side is forecast-driven
takers (hobbyists, LLM agents: Prediction Arena's weather-heavy models lost 16-31%) who pay the spread.

Defences against the informed (model-run and NWS-update traders):
* Day-ahead only: everything is pulled at the LST midnight that starts the observation day; residual
  inventory settles on Kalshi's result the next day.
* m2 (day-window fix): that midnight is taken from the event ticker's date (YYMONDD) minus the LST
  offset, with the close only as a 20-36 h sanity check, so it holds whether Kalshi closes a ladder
  about 1 h after the LST day or at 23:59 LST on the day itself (m1 went dark on the latter).
* A print through our level widens that side by 1c for fade_min; a ladder-wide move of sum |d mid|
  >= pull_move between ticks (a forecast update) pulls the whole ladder for pull_min.
* NWS sanity bound: no quote on a bucket whose ladder fair is > sanity_pp away from a
  normal(station hourly-forecast max, 3F) bucket probability (stale book or data error).
* Bidless tails (a 1c ask, no bid) keep the ladder alive: a missing YES bid counts as 0 in the
  microprice; only legs with a two-sided book in the 20-70c band are ever quoted.
* Inventory: the city-day is one subject, capped at subj_frac of equity (resting bids count); the
  side that adds to a held market is skewed 1c wider.
"""
import math
from datetime import datetime

from engine.sdk import Strategy, norm_cdf, worst_loss

LADDERS = {"KXHIGHNY": ("nws_nyc", -5), "KXHIGHCHI": ("nws_chi", -6), "KXHIGHMIA": ("nws_mia", -5),
           "KXHIGHAUS": ("nws_aus", -6), "KXHIGHDEN": ("nws_den", -7), "KXHIGHLAX": ("nws_lax", -8),
           "KXHIGHPHIL": ("nws_phl", -5)}


def parse_t(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return None


def first_hour(close, off_h):
    if not close:
        return None
    end = math.floor((close + off_h * 3600.0) / 86400.0) * 86400.0 - off_h * 3600.0
    return end - 86400.0 if close - end <= 43200.0 else None


def nws_high(data, s0):
    props = data.get("properties") if isinstance(data, dict) else None
    rows = props.get("periods") if isinstance(props, dict) else None
    temps = []
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict):
            continue
        t, v = parse_t(r.get("startTime")), r.get("temperature")
        if isinstance(v, dict):
            v = None if v.get("value") is None else (v["value"] * 1.8 + 32.0 if "degC" in str(v.get("unitCode")) else v["value"])
        if t is not None and isinstance(v, (int, float)) and s0 <= t < s0 + 86400.0:
            temps.append(float(v))
    return max(temps) if len(temps) >= 20 else None


def degrees(m):
    s = m.strike or {}
    k, f, c = s.get("type"), s.get("floor"), s.get("cap")
    lo = None if f is None else (math.floor(f + 1e-6) + 1 if k == "greater" else math.ceil(f - 1e-6))
    hi = None if c is None else (math.ceil(c - 1e-6) - 1 if k == "less" else math.floor(c + 1e-6))
    if k == "between" and lo is not None and hi is not None:
        return lo, hi
    if k in ("greater", "greater_or_equal") and lo is not None:
        return lo, None
    if k in ("less", "less_or_equal") and hi is not None:
        return None, hi
    return None


def micro(m):
    b, a, bs, as_ = m.yb or 0.0, m.ya, m.ybs or 0.0, m.yas or 0.0   # a bidless tail counts as a 0 bid
    if m.yb is None:
        return a / 2.0
    if bs >= 5 and as_ >= 5:
        return (b * as_ + a * bs) / (bs + as_)
    return (b + a) / 2.0


class P4LadderMaker(Strategy):
    NAME = "P4 ladder maker m2 (day-window fix)"
    POD = "P4"
    CADENCE = "fast"
    THESIS = ("MAKER-002 on KXHIGH ladders. A city-day's six buckets are exclusive and exhaustive, so the ladder's "
              "normalised microprices are its fair; we post both sides of 20-70c central buckets at fair -/+ 1c, "
              "never inside the touch, no maker fee. On the other side: forecast-driven takers paying the spread. "
              "Pulled at LST midnight, faded on prints through us, pulled on ladder-wide moves, capped per "
              "city-day. m2: the observation day comes from the event ticker's date, not the close. "
              "Wrong if after 1,500 filled contracts or 14 days the mean 60-min markout vs the "
              "normalised ladder mid is below -0.25c/contract, or net P&L is <= 0 on day 21.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": sorted(LADDERS),
        "band_lo": 0.20,
        "band_hi": 0.70,
        "min_spread": 0.02,
        "half": 0.01,
        "min_edge": 0.005,
        "size": 20,
        "ttl": 4,
        "fade_min": 10,
        "pull_move": 0.08,
        "pull_min": 30,
        "sanity_pp": 0.45,
        "sigma_f": 3.0,
        "subj_frac": 0.015,
        "max_markets": 10,
    }

    def book_of(self, ctx, subj):
        legs, net = [], {}
        for tok, p in sorted(ctx.positions.items()):
            if p.subj != subj:
                continue
            mm = p.mm or {}
            legs.append((mm, tok[-1], p.q, p.q * p.avg + (p.fee or 0.0)))
            net[mm.get("id")] = net.get(mm.get("id"), 0.0) + (p.q if tok[-1] == "Y" else -p.q)
        for o in ctx.resting:
            if o.side == "buy" and o.subj == subj:
                legs.append((o.mm or {}, o.inst[-1], o.qty, o.qty * o.limit + (o.fee_est or 0.0)))
        return legs, net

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

    def on_tick(self, ctx):
        p = self.p
        mem = ctx.memory
        last = mem.setdefault("mids", {})
        hold = mem.setdefault("hold", {})
        posted = mem.get("posted") or {}
        mem["posted"] = {}
        for k in [k for k, v in hold.items() if v <= ctx.now]:
            del hold[k]
        quotes = {}
        for o in ctx.resting:
            if o.side == "buy":
                quotes.setdefault((o.mm or {}).get("id"), []).append(o)
        groups = {}
        for m in ctx.markets:
            if m.series in LADDERS and m.series in p.series:
                groups.setdefault(m.event, []).append(m)
        for k in [k for k in last if k not in groups]:
            del last[k]
        targets = {}
        for ev in sorted(groups):
            ms = sorted(groups[ev], key=lambda x: x.id)
            key, off = LADDERS[ms[0].series]
            s0 = self.day_start(ev, ms[0].close, off)
            spans = [degrees(m) for m in ms]
            if s0 is None or ctx.now >= s0 or any(r is None for r in spans) or any(m.ya is None for m in ms):
                last.pop(ev, None)
                continue
            mids = {m.id: micro(m) for m in ms}
            prev = last.get(ev) or {}
            last[ev] = {k: round(v, 4) for k, v in mids.items()}
            if prev and sum(abs(mids[k] - prev.get(k, mids[k])) for k in mids) >= p.pull_move:
                hold[ev] = ctx.now + p.pull_min * 60.0
            if ev in hold:
                continue
            for m in ms:                         # fade: a print through our last level widens that side
                for side in ("Y", "N"):
                    lvl = posted.get(m.id + ":" + side)
                    if lvl is None:
                        continue
                    y = lvl if side == "Y" else 1.0 - lvl
                    for t in ctx.trades(m.id):
                        if side == "Y" and t.get("side") == "no" and t.get("yp", 1) < y - 1e-6:
                            hold[m.id + ":Y"] = ctx.now + p.fade_min * 60.0
                        if side == "N" and t.get("side") == "yes" and t.get("yp", 0) > y + 1e-6:
                            hold[m.id + ":N"] = ctx.now + p.fade_min * 60.0
            tot = sum(mids.values())
            fc = nws_high((ctx.ext.get(key) or {}).get("data"), s0)
            if tot <= 0 or fc is None:
                continue
            subj = ctx.subject(ms[0])
            for m, (lo, hi) in zip(ms, spans):
                f = mids[m.id] / tot
                if m.yb is None or not (p.band_lo <= f <= p.band_hi) or m.ya - m.yb < p.min_spread - 1e-9:
                    continue
                a = 0.0 if lo is None else norm_cdf((lo - 0.5 - fc) / p.sigma_f)
                b = 1.0 if hi is None else norm_cdf((hi + 0.5 - fc) / p.sigma_f)
                if abs(f - (b - a)) > p.sanity_pp:
                    continue
                targets[m.id] = (m, f, subj)
        chosen = sorted(targets)[: int(p.max_markets)]
        want = {}
        for mid in chosen:
            m, f, subj = targets[mid]
            _, net = self.book_of(ctx, subj)
            pos = net.get(mid, 0.0)
            wy = p.half + (0.01 if mid + ":Y" in hold else 0.0) + (0.01 if pos > 0 else 0.0)
            wn = p.half + (0.01 if mid + ":N" in hold else 0.0) + (0.01 if pos < 0 else 0.0)
            yes_bid = round(min(m.yb, math.floor((f - wy) * 100 + 1e-6) / 100.0), 2)
            offer = round(max(m.ya, math.ceil((f + wn) * 100 - 1e-6) / 100.0), 2)
            if 0.01 <= yes_bid and f - ctx.cost_per(mid, yes_bid, maker=True) >= p.min_edge:
                want[(mid, "Y")] = (m, yes_bid, f, subj)
            if offer <= 0.99 and (1.0 - f) - ctx.cost_per(mid, round(1.0 - offer, 2), maker=True) >= p.min_edge:
                want[(mid, "N")] = (m, round(1.0 - offer, 2), f, subj)
        for (mid, side), w in want.items():
            mem["posted"][mid + ":" + side] = w[1]
        for mid, os_ in sorted(quotes.items(), key=lambda kv: str(kv[0])):
            for o in os_:
                w = want.get((mid, o.inst[-1]))
                if w is None or abs(w[1] - o.limit) > 1e-6:
                    ctx.cancel(o.id)
                else:
                    want.pop((mid, o.inst[-1]))
        if ctx.limits.blocked:
            return
        cap = min(p.subj_frac * ctx.equity, ctx.limits.subject_loss if ctx.limits.subject_loss is not None else 1e9)
        extra = {}
        for (mid, side) in sorted(want):
            m, px, f, subj = want[(mid, side)]
            legs, _ = self.book_of(ctx, subj)
            legs = legs + extra.get(subj, [])
            qty = int(p.size)
            while qty >= 1 and worst_loss(legs + [(m, side, qty, qty * px)]) > cap:
                qty -= 5
            if qty < 1:
                continue
            ctx.buy(m.token(side), qty, f, limit=px, post_only=True, ttl=int(p.ttl), tag="ladder maker")
            extra.setdefault(subj, []).append((m, side, qty, qty * px))
            ctx.watch(mid)
    # EVOLVE-BLOCK-END
