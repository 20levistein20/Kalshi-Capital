"""P2 Maker / LONGSHOT-004 m1 (parent P2-06, p2_wx_shoulder_no) (favourite leg, maker side) on the shoulder buckets of next-day KXHIGH city
ladders: post-only NO bids at 82-87c on buckets whose YES is offered at 13-18c, joining the best NO bid.
Replaces p2_game_quoter (MAKER-001), whose four game series all charge maker fees on Kalshi's live
GET /series, so it could only idle.

Idea: research/ideas/LONGSHOT-004.md. Burgi, Deng & Whelan find small positive post-fee returns on
contracts above 70c and +1.9% (commission included) for makers buying at >= 50c; Climate & Weather carries
a significant favourite-longshot slope (0.031***), and LONGSHOT-004 lists weather as an eligible category.
The shoulder bucket next to the forecast centre is where forecast-driven takers (Prediction Arena's LLM
agents, -16% to -31%) buy "one bucket warmer" at 13-18c. KXHIGH* is maker-free on GET /series ("quadratic");
m.fee[2] == 0 is checked every tick.

Rules
* Exact scope: the seven KXHIGH city series with an NWS settlement-station feed, m.cat == "weather", full
  ladders only (>= min_legs buckets).
* Band: YES ask in [y_lo, y_hi] AND the ladder-normalised mid below band_cap. This keeps us off the buckets
  the central ladder makers quote (P4 p4_ladder_maker and P2 p2_wx_ladder: normalised fair 20-70c) and off the
  3-12c tails that P1 p1_wx_tail_no and P4 p4_tail_no_maker sell; we only ever bid the NO side.
* NWS veto: P(bucket) under Normal(hourly-forecast max of the observation day + bias_f, sigma_f) must not
  exceed the YES price we sell at; a missing or short feed means no quote.
* Window: from listing to local midnight (LST) that starts the observation day; held inventory settles on
  Kalshi's result the next day. m1 (one change, plumbing): that midnight comes from the ticker date and a fixed
  LST UTC offset per city, never from `close`, which Kalshi moved on the Dec 11 ladders (01:00 next day ->
  23:59 LST on the day; LESSONS.md ## P4-04), and each tick logs the in-window ladder count.
* One entry per market (LONGSHOT-004 rule 2: no adds after a fill, so no averaging down); a YES mid up
  cancel_move in one tick, a print through our level or a big print hold that bucket; fill_pull fills in
  one city-day inside fill_window ticks pull the whole city-day.
* The city-day is one subject: exact worst case over its mutually exclusive buckets <= subj_frac of equity.
"""
import re

from engine.sdk import Strategy, norm_cdf, worst_loss

NWS = {"KXHIGHNY": "nws_nyc", "KXHIGHCHI": "nws_chi", "KXHIGHMIA": "nws_mia", "KXHIGHAUS": "nws_aus",
       "KXHIGHDEN": "nws_den", "KXHIGHLAX": "nws_lax", "KXHIGHPHIL": "nws_phl"}
LST_UTC = {"KXHIGHNY": 5, "KXHIGHPHIL": 5, "KXHIGHMIA": 5, "KXHIGHCHI": 6, "KXHIGHAUS": 6, "KXHIGHDEN": 7,
           "KXHIGHLAX": 8}                       # hours behind UTC in local standard time (no DST: CLI days)
CODE = re.compile(r"-(\d{2})(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{2})$")
MON = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06", "JUL": "07", "AUG": "08",
       "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}


def obs_day(event):
    g = CODE.search(str(event or ""))
    return f"20{g.group(1)}-{MON[g.group(2)]}-{g.group(3)}" if g else None


def day_ts(day):
    """Unix seconds of 00:00 UTC on an ISO date string (civil-from-days, no clock needed)."""
    y, mo, d = int(day[:4]), int(day[5:7]), int(day[8:10])
    y -= mo <= 2
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (mo + (-3 if mo > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return (era * 146097 + doe - 719468) * 86400.0


def edges(strike):
    """(lo, hi) of a Kalshi integer-degree bucket on the continuous scale, from strike type/floor/cap."""
    t, f, c = strike.get("type"), strike.get("floor"), strike.get("cap")
    if t == "between" and f is not None and c is not None:
        return f - 0.5, c + 0.5
    if t == "greater" and f is not None:
        return f + 0.5, None
    if t == "less" and c is not None:
        return None, c - 0.5
    return None


class WeatherShoulderNoMaker(Strategy):
    NAME = "City-day shoulder NO maker m1"
    POD = "P2"
    CADENCE = "fast"
    THESIS = ("Forecast-driven weather takers buy the shoulder bucket next to the forecast at 13-18c; the "
              "favourite side earns small positive returns for makers (BDW: +1.9% at >= 50c, Climate & Weather "
              "slope 0.031***). We join the best NO bid on those shoulders of maker-free KXHIGH ladders before "
              "the observation day, behind an NWS veto. Wrong if, after 400 filled contracts or 21 days, "
              "realised return per contract at settlement is below +0.5% of price, or net P&L falls below -$300.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXHIGHAUS", "KXHIGHCHI", "KXHIGHDEN", "KXHIGHLAX", "KXHIGHMIA", "KXHIGHNY", "KXHIGHPHIL"],
        "min_legs": 6,
        "y_lo": 0.13, "y_hi": 0.18, "band_cap": 0.20,
        "ret": 0.019, "haircut": 0.004, "min_edge": 0.003,
        "sigma_f": 3.0, "bias_f": 1.0, "min_hours": 12,
        "max_days": 3,
        "cancel_move": 0.04, "hold_ticks": 15, "big_print": 400,
        "fill_pull": 2, "fill_window": 30,
        "qty": 30, "subj_frac": 0.015, "mkt_frac": 0.005,
        "max_quotes": 10, "ttl": 4,
    }

    def forecast_max(self, ctx, series, day):
        feed = ((ctx.ext.get(NWS.get(series, "")) or {}).get("data") or {}).get("properties") or {}
        temps = [float(x["temperature"]) for x in feed.get("periods") or []
                 if str(x.get("startTime", ""))[:10] == day and isinstance(x.get("temperature"), (int, float))]
        return max(temps) + self.p.bias_f if len(temps) >= self.p.min_hours else None

    def on_tick(self, ctx):
        p, tick, mem = self.p, ctx.tick, ctx.memory
        hold = {k: v for k, v in (mem.get("hold") or {}).items() if v > tick}
        fills = {k: [t for t in v if t > tick - p.fill_window] for k, v in (mem.get("fills") or {}).items()}
        before, mids0, posted = mem.get("held") or {}, mem.get("mids") or {}, mem.get("posted") or {}
        scope = set(p.series)
        held = {}
        for tok, pz in sorted(ctx.positions.items()):
            mm = pz.mm or {}
            if mm.get("series") in scope:
                held[tok] = pz.q
                if pz.q > before.get(tok, 0.0) + 1e-9:
                    fills.setdefault(str(mm.get("event")), []).append(tick)
        for ev, ts in sorted(fills.items()):
            if len(ts) >= p.fill_pull:
                hold[ev] = tick + p.hold_ticks
        for mid, yes_offer in sorted(posted.items()):
            for pr in ctx.trades(mid):
                if (pr.get("side") == "yes" and (pr.get("yp") or 0) > yes_offer + 1e-9) or (pr.get("n") or 0) >= p.big_print:
                    hold[mid] = tick + p.hold_ticks

        ladders = {}
        for m in ctx.markets:
            if m.series in scope and m.cat == "weather" and m.event:
                ladders.setdefault(m.event, []).append(m)
        mids, picks, in_window = {}, [], 0
        for ev in sorted(ladders):
            ms = ladders[ev]
            close = min((m.close or 0) for m in ms)
            day = obs_day(ev)
            off = LST_UTC.get(ms[0].series or "")
            if len(ms) < p.min_legs or day is None or off is None or not close or ev in hold:
                continue
            if ctx.now >= day_ts(day) + off * 3600.0 or close - ctx.now > p.max_days * 86400.0:
                continue
            in_window += 1
            if any(not m.strike or edges(m.strike) is None or (m.fee or [0, 0, 0])[2] for m in ms):
                continue
            raw = [((m.yb or 0.0) + (m.ya if m.ya is not None else 1.0)) / 2.0 for m in ms]
            tot = sum(raw)
            if tot <= 0:
                continue
            mu = self.forecast_max(ctx, ms[0].series, day)
            for m, r in zip(ms, raw):
                mids[m.id] = round(r, 4)
                if m.id in mids0 and r - mids0[m.id] >= p.cancel_move - 1e-9:
                    hold[m.id] = tick + p.hold_ticks
                if mu is None or m.id in hold or m.yb is None or m.ya is None or r / tot >= p.band_cap:
                    continue
                if not (p.y_lo - 1e-9 <= m.ya <= p.y_hi + 1e-9) or ctx.pos(m.token("N")) > 0:
                    continue
                lo, hi = edges(m.strike)
                p_nws = (1.0 if hi is None else norm_cdf((hi - mu) / p.sigma_f)) - \
                        (0.0 if lo is None else norm_cdf((lo - mu) / p.sigma_f))
                if p_nws > m.ya:
                    continue                             # the forecast does not call this shoulder rich
                b = round(1.0 - m.ya, 4)                 # join the best NO bid
                fair_yes = max(1.0 - min(0.99, b * (1.0 + p.ret)), p_nws)
                edge = (1.0 - fair_yes) - ctx.cost_per(m.id, b, maker=True) - p.haircut
                if edge >= p.min_edge:
                    picks.append((-edge, m.id, m, b, round(fair_yes, 4)))
        picks.sort(key=lambda x: (x[0], x[1]))

        legs = {}
        for tok, pz in sorted(ctx.positions.items()):
            legs.setdefault(pz.subj, []).append((pz.mm, tok[-1], pz.q, pz.q * pz.avg + (pz.fee or 0.0)))
        cap_s = min(p.subj_frac * ctx.equity, 1e9 if ctx.limits.subject_loss is None else ctx.limits.subject_loss)
        cap_m = min(p.mkt_frac * ctx.equity, 1e9 if ctx.limits.market_loss is None else ctx.limits.market_loss)
        want, new_posted = {}, {}
        for _, mid, m, b, fair in picks[: p.max_quotes]:
            if ctx.limits.blocked:
                break
            book = legs.setdefault(ctx.subject(m), [])
            cost = ctx.cost_per(mid, b, maker=True)
            q = p.qty
            leg = {"id": mid, "event": m.event, "mx": m.mx, "strike": m.strike, "series": m.series}
            while q >= 1 and (worst_loss(book + [(leg, "N", q, q * cost)]) > cap_s or q * cost > cap_m):
                q -= 5
            if q < 1:
                continue
            book.append((leg, "N", q, q * cost))
            want[m.token("N")] = (b, q, fair)
            new_posted[mid] = round(1.0 - b, 4)
        for o in ctx.resting:
            w = want.get(o.inst)
            if o.side == "buy" and w is not None and abs(o.limit - w[0]) < 1e-9 and o.qty <= w[1]:
                want.pop(o.inst)
            else:
                ctx.cancel(o.id)
        for tok in sorted(want):
            b, q, fair = want[tok]
            ctx.buy(tok, q, fair, limit=b, post_only=True, ttl=p.ttl, tag="wx shoulder")
        ctx.watch(*sorted(new_posted)[:20])
        mem.update(hold=hold, fills=fills, held=held, mids=mids, posted=new_posted)
        ctx.log(f"in-window ladders: {in_window}, shoulder picks: {len(picks)}")
        if new_posted:
            ctx.log(f"{len(new_posted)} shoulder NO bids")
    # EVOLVE-BLOCK-END
