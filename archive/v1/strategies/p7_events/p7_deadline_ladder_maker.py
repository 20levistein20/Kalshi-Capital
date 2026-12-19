"""P7 Events: post-only quotes inside presence-paid quoter spreads on early-life deadline and count
ladders (Research Bazaar idea EVENTS-001, its counterparty mechanism; selection gate from EVENTS-003).

EVENTS-001 observed every strike of the open KXSTOPGAPLEN and KXNUMSHUTDOWNS ladders quoted exactly 10c
wide with 200 lots a side, several strikes never traded: a Designated Liquidity Provider paid for uptime
and nascency, not for pricing. Retail takers crossing that fixed-width spread pay ~5c to the quoter. This
bot quotes YES and NO bids a few cents inside that spread, centred on a ladder-coherent fair: the
isotonic (monotone) fit of the strike mids across one ladder (P(at least N) falls in N; P(by date D)
rises in D), weighted by inverse spread, so one noisy strike cannot set the price. It is a maker only:
fills come from takers crossing, never from us crossing.

Hygiene: quotes only markets early in life (progress <= max_progress of open -> outcome time, where
outcome time is Kalshi's expected_expiration when present), with mid in [mid_lo, mid_hi] and >= min_hours
left; inventory capped per market and per subject (all strikes of a ladder are one subject); quotes are
pulled and the market cooled off after a sweep print or a mid jump (adverse selection); inventory is
worked out with post-only sells at fair + exit_edge; whatever is not worked out is held to settlement.
Nothing whose outcome time is more than 31 days away is quoted; series are matched exactly (no prefix
catches such as the per-film KXRT<FILM> or per-artist KXGRAMMYCOUNT<ARTIST> series); resting buys are
cancelled as soon as either side of the book disappears; the dollar budget is per bot, not per market.
The 4 P7 forecasters' files are NOT readable by strategies, so this bot needs no other bot's forecast.
"""
import math
import re

from engine.sdk import Strategy

MONTHS = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9,
          "OCT": 10, "NOV": 11, "DEC": 12}
DATE_TAIL = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})$")
NUM = re.compile(r"^([A-Z]*)(\d+(?:\.\d+)?)$")


def iso_increasing(ys, ws):
    """Weighted pool-adjacent-violators: the closest non-decreasing sequence to ys."""
    blocks = []
    for y, w in zip(ys, ws):
        blocks.append([y * w, w, 1])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] > blocks[-1][0] / blocks[-1][1]:
            s, w2, c = blocks.pop()
            blocks[-1][0] += s
            blocks[-1][1] += w2
            blocks[-1][2] += c
    out = []
    for s, w, c in blocks:
        out.extend([s / w] * c)
    return out


class DeadlineLadderMaker(Strategy):
    NAME = "Deadline-ladder spread maker"
    POD = "P7"
    CADENCE = "fast"
    THESIS = ("EVENTS-001: early-life fiscal-deadline and count ladders (KXSTOPGAPLEN, KXNUMSHUTDOWNS...) are "
              "quoted by a Designated Liquidity Provider paid for uptime, at a fixed 10c width on every strike. "
              "Retail takers who cross that spread are on the other side: we post YES and NO bids inside it at "
              "the ladder's isotonic fair and earn part of the spread they pay, with inventory caps and quote "
              "fading on sweeps. Wrong if, after 60 maker fills, the average fill is not at least 1c better than "
              "the fair mid one hour later (adverse selection eats the spread), or net P&L after 30 days is < 0.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXSTOPGAPLEN", "KXNUMSHUTDOWNS", "KXGOVTSHUTDOWN", "KXGOVTSHUTLENGTH", "KXGRAMMYCOUNT",
                   "KXRT", "KXAIKILLSWITCH", "KXGOVAIKILLSWITCH", "KXAITRAININGHALT",
                   "KXSIMPOL", "KXSIMCULT", "KXSIMTECH"],
        "count_ladders": {"KXSTOPGAPLEN": "AL", "KXNUMSHUTDOWNS": "AL", "KXGRAMMYCOUNT": "", "KXRT": ""},
        "date_ladders": ["KXAIKILLSWITCH", "KXGOVAIKILLSWITCH", "KXAITRAININGHALT"],
        "min_spread": 0.04,
        "edge": 0.02,
        "exit_edge": 0.02,
        "mid_lo": 0.12,
        "mid_hi": 0.88,
        "max_progress": 0.5,
        "min_hours": 24,
        "max_days": 31,            # never quote a market whose outcome is more than 31 days away
        "max_markets": 8,
        "qty": 60,
        "min_qty": 5,
        "bot_frac": 0.03,
        "mkt_share": 0.5,
        "subj_share": 0.3,
        "sweep_n": 400,
        "jump": 0.04,
        "cool_s": 3600,
        "ttl": 4,
    }

    def ladder_key(self, m):
        """(direction, x) for a market on a monotone ladder, read from strike_type or the series rules."""
        s = m.strike or {}
        t = s.get("type")
        if t in ("greater", "greater_or_equal") and s.get("floor") is not None:
            return ("dn", float(s["floor"]))
        if t in ("less", "less_or_equal") and s.get("cap") is not None:
            return ("up", float(s["cap"]))
        if t:
            return None
        tail = (m.id or "").split("-")[-1]
        pre = (self.p.count_ladders or {}).get(m.series)
        if pre is not None:
            g = NUM.match(tail)
            if g and g.group(1) == pre:
                return ("dn", float(g.group(2)))
        if m.series in (self.p.date_ladders or []):
            g = DATE_TAIL.match(tail)
            if g and g.group(2) in MONTHS:
                return ("up", int(g.group(1)) * 10000 + MONTHS[g.group(2)] * 100 + int(g.group(3)))
        return None

    def ladder_fairs(self, legs):
        """{market id: fair} for one event: isotonic across each ladder, else the mid."""
        out, groups = {}, {}
        for m in legs:
            if m.yb is None or m.ya is None:
                continue
            out[m.id] = m.mid
            k = self.ladder_key(m)
            if k is not None:
                groups.setdefault(k[0], []).append((k[1], m))
        for d, pts in groups.items():
            if len(pts) < 2:
                continue
            pts.sort(key=lambda t: (t[0], t[1].id))
            ws = [1.0 / max(0.01, t[1].spread) ** 2 for t in pts]
            ys = [t[1].mid if d == "up" else -t[1].mid for t in pts]
            fit = iso_increasing(ys, ws)
            for (x, m), v in zip(pts, fit):
                out[m.id] = v if d == "up" else -v
        return out

    def horizon(self, m):
        c, e = m.close, m.get("exp")
        return min(c, e) if (c and e) else (e or c)

    def on_tick(self, ctx):
        p, now, mem = self.p, ctx.now, ctx.memory
        cool = {k: v for k, v in (mem.get("cool") or {}).items() if v > now}
        last = mem.get("last") or {}
        lim = ctx.limits
        blocked = bool(lim.blocked)
        mkt_cap = float(lim.market_loss or 0.0) * p.mkt_share
        subj_cap = float(lim.subject_loss or 0.0) * p.subj_share
        budget = max(0.0, ctx.equity) * p.bot_frac

        wanted_series = set(p.series)          # EXACT match: ctx.series() is a prefix match (KXRT<FILM>...)
        mine = sorted((m for m in ctx.series(*tuple(p.series)) if m.series in wanted_series), key=lambda m: m.id)
        events = {}
        for m in mine:
            if not m.mx:
                events.setdefault(m.event, []).append(m)
        fairs = {}
        for ev in sorted(events):
            fairs.update(self.ladder_fairs(events[ev]))

        # exposure by market and by subject (positions + resting buys), in dollars at risk
        exp_m, exp_s, exp_bot = {}, {}, 0.0
        for tok, pos in sorted(ctx.positions.items()):
            mid_id = tok[:-2]
            mk = ctx.get(mid_id)
            sj = ctx.subject(mk) if mk is not None else pos.subj
            exp_m[mid_id] = exp_m.get(mid_id, 0.0) + pos.q * pos.avg
            exp_s[sj] = exp_s.get(sj, 0.0) + pos.q * pos.avg
            exp_bot += pos.q * pos.avg
        for o in ctx.resting:
            if o.side == "buy":
                mid_id = o.inst[:-2]
                exp_m[mid_id] = exp_m.get(mid_id, 0.0) + o.qty * o.limit
                exp_s[o.subj] = exp_s.get(o.subj, 0.0) + o.qty * o.limit
                exp_bot += o.qty * o.limit

        # candidates: early life, uncertain, wide fixed-width spread, not cooling off
        cands = []
        for m in mine:
            f = fairs.get(m.id)
            hz = self.horizon(m)
            if f is None or hz is None or m.open is None or hz <= m.open:
                continue
            prog = (now - m.open) / (hz - m.open)
            if prog > p.max_progress or (hz - now) / 3600.0 < p.min_hours:
                continue
            if hz - now > p.max_days * 86400.0:
                continue                           # horizon cap: nothing that resolves beyond 31 days
            if m.spread < p.min_spread - 1e-9 or not (p.mid_lo <= m.mid <= p.mid_hi):
                continue
            cands.append((round(prog, 3), round(abs(m.mid - 0.5), 3), m.id))
        cands.sort()
        quote_ids = [c[2] for c in cands[: p.max_markets]]
        held_ids = sorted({tok[:-2] for tok in ctx.positions})
        rest_ids = sorted({o.inst[:-2] for o in ctx.resting})
        scope = sorted(set(quote_ids) | set(held_ids) | set(rest_ids))
        if quote_ids:
            ctx.watch(*quote_ids)

        # adverse selection: a sweep print or a jump in the mid pulls quotes and cools the market
        new_last = {}
        for mid_id in scope:
            m = ctx.get(mid_id)
            if m is None or m.mid is None:
                continue
            n = sum(t.get("n") or 0 for t in ctx.trades(mid_id))
            prev = last.get(mid_id)
            if n >= p.sweep_n or (prev is not None and abs(m.mid - prev) >= p.jump):
                if mid_id not in cool:
                    ctx.log(f"fade {mid_id[2:]}: prints {n:.0f}, mid {prev} -> {m.mid:.2f}")
                cool[mid_id] = now + p.cool_s
            new_last[mid_id] = round(m.mid, 4)

        resting = list(ctx.resting)
        for mid_id in scope:
            m = ctx.get(mid_id)
            mine_orders = [o for o in resting if o.inst[:-2] == mid_id]
            if m is None or m.mid is None or m.yb is None or m.ya is None:
                # a side of the book disappeared (a quoter pulling on news): never leave our bids behind
                for o in mine_orders:
                    if o.side == "buy":
                        ctx.cancel(o.id)
                continue
            tick = m.tick or 0.01
            f = fairs.get(mid_id, m.mid)
            hz = self.horizon(m)
            hrs = (hz - now) / 3600.0 if hz else 0.0
            want = []
            if hrs >= p.min_hours and mid_id not in cool:
                qy, qn = ctx.pos(m.token("Y")), ctx.pos(m.token("N"))
                if qy >= 1:
                    lim_y = max(self.up(f + p.exit_edge, tick), round(m.yb + tick, 6))
                    if lim_y < 1.0:
                        want.append((m.token("Y"), "sell", lim_y, int(qy)))
                if qn >= 1:
                    lim_n = max(self.up(1.0 - f + p.exit_edge, tick), round(m.nb + tick, 6))
                    if lim_n < 1.0:
                        want.append((m.token("N"), "sell", lim_n, int(qn)))
                if mid_id in quote_ids and not blocked:
                    sj = ctx.subject(m)
                    room = min(mkt_cap, budget) - exp_m.get(mid_id, 0.0)
                    room = min(room, subj_cap - exp_s.get(sj, 0.0), budget - exp_bot)   # budget is per bot
                    for side, fs, bid, ask, other in (("Y", f, m.yb, m.ya, qn), ("N", 1.0 - f, m.nb, m.na, qy)):
                        if other >= 1 or bid is None or ask is None:
                            continue
                        px = min(self.down(fs - p.edge, tick), round(ask - tick, 6))
                        if px < bid - 1e-9 or px < 0.02 or fs - ctx.cost_per(mid_id, px, maker=True) < p.edge - 1e-9:
                            continue
                        old = [o for o in mine_orders if o.inst == m.token(side) and o.side == "buy"]
                        if old and abs(old[0].limit - px) < 1e-9:
                            want.append((m.token(side), "buy", px, int(old[0].qty)))
                            continue
                        held_room = room + sum(o.qty * o.limit for o in old)
                        q = int(min(p.qty, max(0.0, held_room) / px))
                        if q >= p.min_qty:
                            want.append((m.token(side), "buy", px, q))
                            room -= q * px
                            exp_bot += q * px - sum(o.qty * o.limit for o in old)
            # reconcile: keep identical resting orders, cancel the rest, post what is missing
            keep = set()
            for tok, side, px, q in want:
                same = [o for o in mine_orders if o.inst == tok and o.side == side and abs(o.limit - px) < 1e-9]
                if same:
                    keep.add(same[0].id)
                    continue
                if side == "buy":
                    ctx.buy(tok, q, f, limit=px, post_only=True, ttl=p.ttl, tag="ladder quote")
                else:
                    ctx.sell(tok, q, limit=px, post_only=True, ttl=p.ttl, tag="ladder exit", fair=f)
            for o in mine_orders:
                if o.id not in keep:
                    ctx.cancel(o.id)
        mem["cool"] = cool
        mem["last"] = new_last

    def up(self, x, tick):
        return round(math.ceil(x / tick - 1e-9) * tick, 6)

    def down(self, x, tick):
        return round(math.floor(x / tick + 1e-9) * tick, 6)
    # EVOLVE-BLOCK-END
