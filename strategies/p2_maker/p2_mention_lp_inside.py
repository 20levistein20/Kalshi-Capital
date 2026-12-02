"""P2 Maker / NEWLIST-001 + MAKER-003: NO-leaning quotes just inside the presence-paid liquidity provider's
fixed-width band on earnings-call mention strikes that have no 24-hour flow. Replaces p2_newlist_inside,
whose identity taker paired different players (the -4.3% lesson) and whose scope was every new market.

Ideas: research/ideas/NEWLIST-001.md (a programme LP paid for uptime quotes every strike at a fixed width and
size, ignoring information; we step 1-2c inside it) and research/ideas/MAKER-003.md (single-name takers buy
YES 60% of the time while 31% settle YES, Bartlett & O'Hara; lean toward being short YES). The live mention
books show the template: 100-lot levels 6-9c wide on strikes with zero 24-hour volume, often "N+ times"
count strikes. All 216 KXEARNINGSMENTION* series are maker-free on GET /series; m.fee[2] == 0 is checked
every tick.

Quote: f = mid - lean (2c on "N+ times" strikes, whose count qualifier retail reads as a plain mention, 1c
otherwise). The YES offer (a NO bid) sits inside the LP ask, never below f + ask_off; a YES bid one tick
inside the LP bid only when it is at least bid_off under f. Held inventory is offered back first.

Guards
* Off the book from cutoff_utc_h on the call date (in-call trading is where makers lose, B&O's Netflix case),
  pulled lead_s early; only calls within lead_days whose settlement (exp) is within max_settle_days.
* Fades on prints: a print through our level widens that side 1c for fade_ticks; a print of big_print or two
  fills on one strike inside fill_window ticks pull the strike; a template mid move >= move pulls the whole
  call (the LP re-priced on news).
* Inventory: one call is one subject (worst case <= subj_frac of equity), <= mkt_frac per strike, long YES
  <= max_long_yes and long NO <= max_long_no contracts per strike.
Distinct from the other mention makers by construction: p2_mention_noskew sizes at 25% of 24-hour volume and
P1's p1_mention_no at 25% with a 5-lot minimum, so neither ever quotes a strike with vol24 < 4, the only
strikes this bot quotes. P8's new-listing maker needs a numeric strike, which mention markets do not have.
"""
import re

from engine.sdk import Strategy, worst_loss

DATE = re.compile(r"-(\d{2})(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{2})")
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
COUNT = re.compile(r"\(\s*\d+\s*\+\s*times?\s*\)", re.I)


def days_from_civil(y, mo, d):
    y -= mo <= 2
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (mo + (-3 if mo > 2 else 9)) + 2) // 5 + d - 1
    return era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy - 719468


def call_ts(event):
    """00:00 UTC of the call date coded in the event ticker, or None."""
    g = DATE.search(str(event or ""))
    if not g:
        return None
    return days_from_civil(2000 + int(g.group(1)), MONTHS.index(g.group(2)) + 1, int(g.group(3))) * 86400.0


class MentionLpInsideMaker(Strategy):
    NAME = "Mention LP-inside maker"
    POD = "P2"
    CADENCE = "fast"
    THESIS = ("On mention strikes with no 24h flow the only quotes come from a presence-paid liquidity provider's "
              "fixed 6-9c template, and single-name takers are YES-optimistic (B&O: 60% YES buys, 31% settle YES). "
              "We quote 1-2c inside that template on the maker-free KXEARNINGSMENTION series, leaning short YES, "
              "and leave before the call. Wrong if, after 60 maker fills or 30 days, the mean markout at "
              "settlement is below +1c per contract, fewer than 20 fills arrive in 30 days, or net P&L falls "
              "below -$200.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "prefix": "KXEARNINGSMENTION",
        "max_vol24": 4,
        "lp_min_spread": 0.05, "lp_min_size": 50,
        "mid_band": [0.10, 0.90],
        "lean": 0.01, "count_lean": 0.02,
        "inside": 0.02, "ask_off": 0.01, "bid_off": 0.02, "min_net": 0.005,
        "lead_days": 6, "cutoff_utc_h": 4, "lead_s": 1800, "max_settle_days": 20,
        "size": 10, "max_long_yes": 10, "max_long_no": 30,
        "subj_frac": 0.015, "mkt_frac": 0.005,
        "fade": 0.01, "fade_ticks": 5, "big_print": 50, "move": 0.03, "pull_ticks": 30,
        "fill_pull": 2, "fill_window": 10,
        "max_strikes": 12, "ttl": 20,
    }

    def eligible(self, ctx, m):
        p = self.p
        if not (m.series or "").startswith(p.prefix) or (m.fee or [0, 0, 0])[2] or m.status not in (None, "active"):
            return False
        if m.yb is None or m.ya is None or (m.vol24 or 0.0) >= p.max_vol24:
            return False
        d = call_ts(m.event)
        end = m.exp or m.close
        if d is None or end is None or d - ctx.now > p.lead_days * 86400.0:
            return False
        if ctx.now >= d + p.cutoff_utc_h * 3600.0 - p.lead_s or end - ctx.now > p.max_settle_days * 86400.0:
            return False
        mid = (m.yb + m.ya) / 2.0
        template = m.ya - m.yb >= p.lp_min_spread - 1e-9 and max(m.ybs or 0, m.yas or 0) >= p.lp_min_size
        return template and p.mid_band[0] <= mid <= p.mid_band[1]

    def on_tick(self, ctx):
        p, tick, mem = self.p, ctx.tick, ctx.memory
        pull = {k: v for k, v in (mem.get("pull") or {}).items() if v > tick}
        fade = {k: v for k, v in (mem.get("fade") or {}).items() if v > tick}
        fills = {k: [t for t in v if t > tick - p.fill_window] for k, v in (mem.get("fills") or {}).items()}
        seen, quoted, mids0 = mem.get("held") or {}, mem.get("quoted") or {}, mem.get("mids") or {}
        held = {}
        for tok, z in sorted(ctx.positions.items()):
            if ((z.mm or {}).get("series") or "").startswith(p.prefix):
                held[tok] = z.q
                if z.q > seen.get(tok, 0.0) + 1e-9:
                    fills.setdefault(tok[:-2], []).append(tick)
        for mid, ts in sorted(fills.items()):
            if len(ts) >= p.fill_pull:
                pull[mid] = tick + p.pull_ticks
        for mid in sorted(quoted):
            bid, ask = quoted[mid]
            for pr in ctx.trades(mid):
                yp, side = pr.get("yp"), pr.get("side")
                if (pr.get("n") or 0) >= p.big_print:
                    pull[mid] = tick + p.pull_ticks
                if side == "no" and bid is not None and yp is not None and yp < bid - 1e-9:
                    fade[mid + "|b"] = tick + p.fade_ticks
                if side == "yes" and ask is not None and yp is not None and yp > ask + 1e-9:
                    fade[mid + "|a"] = tick + p.fade_ticks

        live = [m for m in ctx.markets if self.eligible(ctx, m)]
        mids = {m.id: round((m.yb + m.ya) / 2.0, 4) for m in live}
        for m in live:
            if m.id in mids0 and abs(mids[m.id] - mids0[m.id]) >= p.move - 1e-9:
                pull["E|" + str(m.event)] = tick + p.pull_ticks
        live = [m for m in live if m.id not in pull and "E|" + str(m.event) not in pull]
        live.sort(key=lambda m: (call_ts(m.event), -(m.ya - m.yb), m.id))
        live = live[: p.max_strikes]

        books, orders, now_quoted = {}, [], {}
        cap_s = min(p.subj_frac * ctx.equity, 1e9 if ctx.limits.subject_loss is None else ctx.limits.subject_loss)
        cap_m = min(p.mkt_frac * ctx.equity, 1e9 if ctx.limits.market_loss is None else ctx.limits.market_loss)
        for m in live:
            subj = ctx.subject(m)
            if subj not in books:
                books[subj] = [(z.mm, t[-1], z.q, z.q * z.avg + (z.fee or 0.0))
                               for t, z in sorted(ctx.positions.items()) if z.subj == subj]
            tk = m.tick or 0.01
            f = (m.yb + m.ya) / 2.0 - (p.count_lean if COUNT.search(m.title or "") else p.lean)
            step = p.inside if m.ya - m.yb >= 3 * p.inside - 1e-9 else tk
            ask = round(m.ya - step + (p.fade if m.id + "|a" in fade else 0.0), 4)
            ask = ask if ask >= f + p.ask_off - 1e-9 and ask > m.yb + tk + 1e-9 and ask < m.ya - 1e-9 else None
            bid = round(m.yb + tk - (p.fade if m.id + "|b" in fade else 0.0), 4)
            bid = bid if bid <= f - p.bid_off + 1e-9 and bid > m.yb - 1e-9 and (ask is None or bid < ask - 1e-9) else None
            ylong, nlong = ctx.pos(m.token("Y")), ctx.pos(m.token("N"))
            if ask is not None:
                if ylong >= 1:
                    orders.append(("sell", m.token("Y"), ask, int(min(ylong, p.size)), f))
                elif nlong < p.max_long_no:
                    q = self.room(ctx, m, books[subj], "N", round(1.0 - ask, 4), 1.0 - f,
                                  min(p.size, p.max_long_no - nlong), cap_s, cap_m)
                    if q:
                        orders.append(("buy", m.token("N"), round(1.0 - ask, 4), q, f))
            if bid is not None:
                if nlong >= 1:
                    orders.append(("sell", m.token("N"), round(1.0 - bid, 4), int(min(nlong, p.size)), f))
                elif ylong < p.max_long_yes:
                    q = self.room(ctx, m, books[subj], "Y", bid, f, min(p.size, p.max_long_yes - ylong), cap_s, cap_m)
                    if q:
                        orders.append(("buy", m.token("Y"), bid, q, f))
            now_quoted[m.id] = [bid, ask]

        keep = {(o[0], o[1]): o for o in orders}
        for r in ctx.resting:
            o = keep.get((r.side, r.inst))
            if o is not None and abs(r.limit - o[2]) < 1e-9 and r.qty <= o[3]:
                keep.pop((r.side, r.inst))
            else:
                ctx.cancel(r.id)
        for k in sorted(keep):
            side, tok, px, q, f = keep[k]
            if side == "buy":
                ctx.buy(tok, q, round(f, 4), limit=px, post_only=True, ttl=p.ttl, tag="mention lp-inside")
            else:
                ctx.sell(tok, q, limit=px, post_only=True, ttl=p.ttl, tag="mention lp-inside inv", fair=round(f, 4))
        ctx.watch(*[m.id for m in live][:20])
        mem.update(pull=pull, fade=fade, fills=fills, held=held, quoted=now_quoted, mids=mids)
        if orders:
            ctx.log(f"{len(now_quoted)} template strikes, {len(orders)} quotes, {len(pull)} pulls")

    def room(self, ctx, m, book, side, px, fair_side, want, cap_s, cap_m):
        cost = ctx.cost_per(m.id, px, maker=True)
        if fair_side - cost < self.p.min_net:
            return 0
        q = int(min(want, (cap_s - worst_loss(book)) / max(cost, 0.01),
                    (cap_m - worst_loss([b for b in book if (b[0] or {}).get("id") == m.id])) / max(cost, 0.01)))
        if q >= 1:
            book.append(({"id": m.id, "event": m.event, "series": m.series}, side, q, q * cost))
        return max(0, q)
    # EVOLVE-BLOCK-END
