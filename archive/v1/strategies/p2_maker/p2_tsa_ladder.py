"""P2 Maker / MAKER-004: two-sided post-only quotes on the central rungs of Kalshi's TSA checkpoint ladders.

Idea: research/ideas/MAKER-004.md. KXTSAD ("TSA passenger screenings on <day>: at least N?") and KXTSAW
("TSA average daily check-ins this week: above N?") are threshold ladders that settle on TSA's published
checkpoint count within a day (daily) or a week (weekly). Both are fee_type "quadratic" with multiplier 1 on
GET /series and are not on the fund's maker-fee list, so a maker pays nothing; m.fee[2] == 0 is re-checked
every tick. The central rungs print hundreds of contracts a day with 2-7c spreads and no other bot quotes
them. We rest a bid and an ask on rungs whose mid is 27-73c, one tick inside a 3c+ spread (first in the
paper queue) or at the touch otherwise, never closer than half_edge to the mid, and earn the spread from
takers who trade travel headlines. The 27-73c band keeps us off P1's 75-87c favourite bids (p1_fav_maker).

Fair (P(YES)) = the rung's mid, skewed against our inventory; a rung whose higher-strike neighbour is priced
above it (P(above K) must fall with K) is an incoherent, stale book and is not quoted.

Guards (adverse selection lives at the publication of each day's count):
* Release window: no quotes, and every resting quote pulled, from rel_utc[0] to rel_utc[1] UTC each day,
  wide enough for TSA's morning publication in both EST and EDT (KXTSAD's expected expiration is 14:30Z on
  the morning after the day, so the count is out by then); that is when the weekly ladder reprices.
* Cutoffs: a daily ladder stops stop_h["KXTSAD"] hours before its close (about 23:00 ET of the measured day,
  once the count is fixed); a weekly ladder stops stop_h["KXTSAW"] hours before its Sunday close (by then
  most of the week is published). Only ladders closing within lead_h, settling within max_settle_days.
* Fast moves: an event whose mean rung mid moves >= jump since the last tick is pulled for pull_ticks; a
  print through our level or a print of big_print+ contracts on a rung fades that rung one tick for
  fade_ticks; fill_pull fills on one event inside fill_window ticks pull the event.
* Inventory: unwind first (sell held YES at the ask, held NO at 1 - bid); <= max_pos per rung and side;
  exact worst case per event subject, per market, and across every TSA ladder (tsa_frac: the daily and the
  weekly ladders share one travel path). ttl is short; quotes are re-posted only when their price changes.
"""
import math

from engine.sdk import Strategy, worst_loss


def strike_k(m):
    """K of an 'above K' / 'at least K' rung, None otherwise."""
    s = m.strike or {}
    if s.get("type") in ("greater", "greater_or_equal") and s.get("cap") is None and s.get("floor") is not None:
        try:
            return float(s["floor"])
        except (TypeError, ValueError):
            return None
    return None


class TsaLadderMaker(Strategy):
    NAME = "TSA checkpoint ladder maker"
    POD = "P2"
    CADENCE = "fast"
    THESIS = ("Retail takers trading travel headlines pay a 2-7c spread on the central rungs of Kalshi's TSA "
              "checkpoint ladders (KXTSAD daily, KXTSAW weekly), which charge no maker fee and which no other "
              "bot quotes. We rest post-only bids and asks one tick inside or at the touch on 27-73c rungs, "
              "off the book around TSA's morning publication and after the count is fixed, and earn the "
              "half-spread. Wrong if, after 600 filled contracts or 21 days, the mean signed markout at "
              "settlement is below +0.5c per contract, or net P&L falls below -$200.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXTSAD", "KXTSAW"],
        "stop_h": {"KXTSAD": 8.0, "KXTSAW": 36.0},
        "lead_h": {"KXTSAD": 60.0, "KXTSAW": 192.0},
        "max_settle_days": 10,
        "rel_utc": [10.0, 15.5],
        "band": [0.27, 0.73],
        "min_spread": 0.02,
        "half_edge": 0.01,
        "min_vol24": 25,
        "size": 15, "vol_share": 0.05, "max_pos": 60,
        "skew": 0.02,
        "jump": 0.04, "pull_ticks": 15,
        "fade_ticks": 5, "big_print": 150,
        "fill_pull": 3, "fill_window": 15,
        "mkt_frac": 0.004, "subj_frac": 0.01, "tsa_frac": 0.02,
        "min_net": 0.004,
        "max_rungs": 10, "ttl": 2,
    }

    def on_tick(self, ctx):
        p, tick, mem = self.p, ctx.tick, ctx.memory
        hold = {k: v for k, v in (mem.get("hold") or {}).items() if v > tick}
        fills = {k: [t for t in v if t > tick - p.fill_window] for k, v in (mem.get("fills") or {}).items()}
        scope = set(p.series)
        last, held = mem.get("held") or {}, {}
        for tok, pz in sorted(ctx.positions.items()):
            mm = pz.mm or {}
            if mm.get("series") in scope:
                held[tok] = pz.q
                if pz.q > last.get(tok, 0.0) + 1e-9 and mm.get("event"):
                    fills.setdefault(mm["event"], []).append(tick)
        for ev, ts in sorted(fills.items()):
            if len(ts) >= p.fill_pull:
                hold["E|" + ev] = tick + p.pull_ticks
        for mid, (lo, hi) in sorted((mem.get("posted") or {}).items()):
            for pr in ctx.trades(mid):
                yp, n = pr.get("yp"), pr.get("n") or 0
                if yp is None:
                    continue
                through = (pr.get("side") == "no" and lo is not None and yp < lo - 1e-9) or \
                          (pr.get("side") == "yes" and hi is not None and yp > hi + 1e-9)
                if through or n >= p.big_print:
                    hold[mid] = tick + p.fade_ticks

        hr = (ctx.now % 86400.0) / 3600.0
        in_release = p.rel_utc[0] <= hr < p.rel_utc[1]
        ladders = {}
        for m in ctx.markets:
            if m.series in scope and m.event and m.close and strike_k(m) is not None:
                ladders.setdefault(m.event, []).append(m)
        means_then, means_now, cands = mem.get("emean") or {}, {}, []
        for ev in sorted(ladders):
            rows = sorted(ladders[ev], key=lambda m: (strike_k(m), m.id))
            two = [m for m in rows if m.yb is not None and m.ya is not None]
            if two:
                # largest single-rung mid move, not the ladder average (a 30c move in one rung must trip it)
                now_mids = {m.id: round((m.yb + m.ya) / 2.0, 4) for m in two}
                means_now[ev] = now_mids
                prev = means_then.get(ev)
                if isinstance(prev, dict):
                    moves = [abs(v - prev[k]) for k, v in now_mids.items() if k in prev]
                    if moves and max(moves) >= p.jump - 1e-9:
                        hold["E|" + ev] = tick + p.pull_ticks
                        ctx.log(f"{ev} rung moved {max(moves):.3f}: pulled")
            if in_release or ("E|" + ev) in hold or not self.live(ctx, rows[0]):
                continue
            for i, m in enumerate(rows):
                c = self.rung(ctx, m, rows[i + 1:], hold)
                if c:
                    cands.append(c)
        cands.sort(key=lambda c: (-c[0], c[1].id))
        self.quote(ctx, cands[: p.max_rungs])
        mem.update(hold=hold, fills=fills, held=held, emean=means_now)

    def live(self, ctx, m):
        """Inside the series' quoting window and settling inside the horizon."""
        p = self.p
        left = m.close - ctx.now
        if left < p.stop_h.get(m.series, 1e9) * 3600.0 or left > p.lead_h.get(m.series, 0.0) * 3600.0:
            return False
        end = m.exp or m.close
        return end - ctx.now <= p.max_settle_days * 86400.0

    def rung(self, ctx, m, higher, hold):
        p = self.p
        if (m.fee or [0, 0, 0])[2] or m.status not in (None, "active") or m.yb is None or m.ya is None:
            return None
        spread = m.ya - m.yb
        mid = (m.yb + m.ya) / 2.0
        if spread < p.min_spread - 1e-9 or not (p.band[0] <= mid <= p.band[1]) or (m.vol24 or 0) < p.min_vol24:
            return None
        for h in higher:                                   # P(above K) must fall with K
            if h.yb is not None and h.ya is not None and (h.yb + h.ya) / 2.0 > mid + 0.02:
                return None
        return spread, m, mid, m.id in hold

    def quote(self, ctx, cands):
        p = self.p
        book = {}
        for tok, pz in sorted(ctx.positions.items()):
            book.setdefault(pz.subj, []).append((pz.mm, tok[-1], pz.q, pz.q * pz.avg + (pz.fee or 0.0)))
        lim_s = ctx.limits.subject_loss if ctx.limits.subject_loss is not None else 1e9
        lim_m = ctx.limits.market_loss if ctx.limits.market_loss is not None else 1e9
        scope = set(p.series)
        orders, posted = {}, {}
        for _, m, mid, faded in cands:
            if ctx.limits.blocked:
                break
            tk = m.tick or 0.01
            ylong, nlong = ctx.pos(m.token("Y")), ctx.pos(m.token("N"))
            f = mid - p.skew * (ylong - nlong) / float(p.max_pos)
            f = min(max(f, 0.02), 0.98)
            fade = tk if faded else 0.0
            bid = min(m.yb + (tk if m.ya - m.yb >= 3 * tk - 1e-9 else 0.0), f - p.half_edge) - fade
            ask = max(m.ya - (tk if m.ya - m.yb >= 3 * tk - 1e-9 else 0.0), f + p.half_edge) + fade
            bid = round(math.floor(bid / tk + 1e-9) * tk, 4)
            ask = round(math.ceil(ask / tk - 1e-9) * tk, 4)
            bid, ask = min(bid, round(m.ya - tk, 4)), max(ask, round(m.yb + tk, 4))
            size = int(min(p.size, p.vol_share * (m.vol24 or 0.0)))
            if size < 1:
                continue
            subj = ctx.subject(m)
            legs = book.setdefault(subj, [])
            # bid side: sell held NO first, else buy YES
            if 0 < bid < 1:
                if nlong >= 1:
                    orders[("sell", m.token("N"))] = (round(1.0 - bid, 4), int(min(nlong, size)), f)
                elif ylong < p.max_pos:
                    q = self.room(ctx, m, book, legs, "Y", bid, f, min(size, p.max_pos - ylong), lim_s, lim_m, scope)
                    if q:
                        orders[("buy", m.token("Y"))] = (bid, q, f)
            # ask side: sell held YES first, else buy NO at 1 - ask
            if 0 < ask < 1:
                if ylong >= 1:
                    orders[("sell", m.token("Y"))] = (ask, int(min(ylong, size)), f)
                elif nlong < p.max_pos:
                    q = self.room(ctx, m, book, legs, "N", round(1.0 - ask, 4), 1.0 - f, min(size, p.max_pos - nlong),
                                  lim_s, lim_m, scope)
                    if q:
                        orders[("buy", m.token("N"))] = (round(1.0 - ask, 4), q, f)
            posted[m.id] = [bid, ask]
        for o in ctx.resting:
            w = orders.get((o.side, o.inst))
            if w is not None and abs(o.limit - w[0]) < 1e-9 and o.qty <= w[1]:
                del orders[(o.side, o.inst)]
            else:
                ctx.cancel(o.id)
        for side, tok in sorted(orders):
            px, q, f = orders[(side, tok)]
            if side == "buy":
                ctx.buy(tok, q, f, limit=px, post_only=True, ttl=p.ttl, tag="tsa-mm")
            else:
                ctx.sell(tok, q, limit=px, post_only=True, ttl=p.ttl, tag="tsa-mm-inv", fair=f)
        ctx.watch(*sorted(posted)[:20])
        ctx.memory["posted"] = posted
        if posted:
            ctx.log(f"{len(posted)} TSA rungs quoted, {len(orders)} new orders")

    def room(self, ctx, m, book, legs, side, px, fair_side, want, lim_s, lim_m, scope):
        """Contracts that fit the market, event and all-TSA caps, if the edge clears the maker fee."""
        p = self.p
        cost = ctx.cost_per(m.id, px, maker=True)
        if fair_side - cost < p.min_net:
            return 0
        tsa = sum(worst_loss(v) for v in book.values() if v and ((v[0][0] or {}).get("series") in scope))
        rm = min(min(p.subj_frac * ctx.equity, lim_s) - worst_loss(legs),
                 min(p.mkt_frac * ctx.equity, lim_m) - worst_loss([l for l in legs if (l[0] or {}).get("id") == m.id]),
                 p.tsa_frac * ctx.equity - tsa)
        q = int(min(want, rm / max(cost, 0.01)))
        if q < 1:
            return 0
        legs.append(({"id": m.id, "event": m.event, "series": m.series, "strike": m.strike, "mx": m.mx,
                      "close": m.close}, side, q, q * cost))
        return q
    # EVOLVE-BLOCK-END
