"""P2 Maker / SPORTS-003 (overlap with P6): bounded maker on thin alt-spread and alt-total rungs.

Idea: research/ideas/SPORTS-003.md. A team's spread ladder ("wins by over k-0.5") and a game's total ladder
("over t-0.5") are monotone, so every rung has a no-arbitrage band set by its neighbours:
    lo_k = max(bid of the next-higher rung, 1c)      hi_k = min(ask of the next-lower rung, moneyline ask)
We rest post-only quotes inside the rung's own spread AND inside that band: bid = max(bid + 1c, lo_k),
ask = min(ask - 1c, hi_k). The quotes never express a view beyond what the liquid prices of the same game
already imply. `fair` is the line-interpolated mid of the two neighbours (the moneyline is the line-1 rung of
a spread ladder), and every quote must clear it by `min_net` after the maker fee.

Lesson "monotone arb -4.3%": bands are built per TEAM ladder (one team's rungs and that team's moneyline) or
per game total, never across teams or games. Line positions come from m.strike when Kalshi publishes it, else
from the ticker suffix (ordering only).
Guards: pre-game only (cutoff = exp - game length - 15 min, else 16:00 UTC of the ticker date); a rung that
holds inventory quotes only the reducing side (no adding into a one-sided fill); 25 contracts per rung; one
game is one subject; cancel the whole game for 30 min when its anchor mid moves 3c+ between ticks.
"""
import math
import re
from datetime import datetime, timezone

from engine.sdk import Strategy, worst_loss

SPREAD_LEG = re.compile(r"^([A-Z]+?)(\d+)$")
TOTAL_LEG = re.compile(r"^(\d+(?:\.\d+)?)$")
GAME_CODE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})")
MONTH = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9,
         "OCT": 10, "NOV": 11, "DEC": 12}
GAME_HOURS = {"NBA": 2.5, "NHL": 2.5, "NFL": 3.5, "NCAAMB": 2.25, "NCAAF": 3.5}


def rung(m):
    """(ladder key, line, team or None) for a spread or total rung, from the ticker and m.strike."""
    parts = str(m.id or "").split(":", 1)[-1].split("-")
    if len(parts) != 3:
        return None
    s = m.strike or {}
    line = s.get("floor") if s.get("type") in ("greater", "greater_or_equal") else None
    if "SPREAD" in (m.series or ""):
        g = SPREAD_LEG.match(parts[2])
        if g is None:
            return None
        return (m.event, g.group(1)), float(line) if line is not None else float(g.group(2)), g.group(1)
    g = TOTAL_LEG.match(parts[2])
    if g is None:
        return None
    return (m.event, "TOTAL"), float(line) if line is not None else float(g.group(1)), None


def game_day(event):
    parts = str(event or "").split(":", 1)[-1].split("-")
    g = GAME_CODE.match(parts[1]) if len(parts) > 1 else None
    if g is None or g.group(2) not in MONTH:
        return None
    try:
        return datetime(2000 + int(g.group(1)), MONTH[g.group(2)], int(g.group(3)), tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


class AltLineBandMaker(Strategy):
    NAME = "Alt-line band maker"
    POD = "P2"
    CADENCE = "fast"
    THESIS = ("Alt-line takers who want one specific number cross 2-4c spreads on thin spread/total rungs that few "
              "makers quote. Each rung's price is bounded by its liquid neighbours and the moneyline, so post-only "
              "quotes inside both the spread and that band collect spread without a model view; the other side is "
              "the alt-line taker. Wrong if, after 150 fills, the mean 30-min markout plus spread captured is below "
              "+0.5c per contract, or one-sided inventory loses more than $100 to settlement in any 21-day window.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "spread_series": ["KXNBASPREAD", "KXNHLSPREAD", "KXNCAAMBSPREAD", "KXNFLSPREAD"],
        "total_series": ["KXNBATOTAL", "KXNHLTOTAL", "KXNCAAMBTOTAL", "KXNFLTOTAL"],
        "ml_line": 1.0,
        "min_quote_width": 0.02,
        "min_net": 0.005,
        "size": 15,
        "rung_cap": 25,
        "max_rungs": 10,
        "buffer_min": 15,
        "default_cut_utc_h": 16,
        "max_days": 14,
        "anchor_move": 0.03,
        "pull_ticks": 15,
        "subj_frac": 0.015,
        "mkt_frac": 0.005,
        "ttl": 20,
    }

    def cutoff(self, m):
        if m.exp:
            sport = (m.series or "")[2:].replace("SPREAD", "").replace("TOTAL", "")
            return m.exp - (GAME_HOURS.get(sport, 3.5) * 60 + self.p.buffer_min) * 60.0
        d = game_day(m.event)
        return None if d is None else d + self.p.default_cut_utc_h * 3600.0

    def on_tick(self, ctx):
        p, now, tick = self.p, ctx.now, ctx.tick
        mem = ctx.memory
        pull = {k: v for k, v in (mem.get("pull") or {}).items() if v > tick}
        anchor_prev = mem.get("anchor") or {}

        ladders = {}
        for m in ctx.series(*(list(p.spread_series) + list(p.total_series))):
            if m.yb is None or m.ya is None:
                continue
            r = rung(m)
            if r is None:
                continue
            ladders.setdefault(r[0], []).append((r[1], m.id, m, r[2]))

        anchor_now, picks = {}, []
        for key in sorted(ladders):
            ev, team = key
            rows = sorted(ladders[key], key=lambda x: (x[0], x[1]))
            first = rows[0][2]
            cut = self.cutoff(first)
            end = first.exp or first.close
            if cut is None or now >= cut or end is None or end - now > p.max_days * 86400.0:
                continue
            ml = None
            if team != "TOTAL":
                parts = str(ev).split(":", 1)[-1].split("-")
                ml = ctx.get("K:" + parts[0].replace("SPREAD", "GAME") + "-" + parts[1] + "-" + team)
                if ml is not None and (ml.yb is None or ml.ya is None):
                    ml = None
                if ml is not None:
                    rows = [(p.ml_line, ml.id, ml, team)] + [r for r in rows if r[0] > p.ml_line]
            game = ctx.subject(first)
            mids = [(r[2].yb + r[2].ya) / 2.0 for r in rows]
            anchor = (mids[0] if ml is not None else sum(mids) / len(mids))
            anchor_now[str(ev) + "|" + team] = round(anchor, 4)
            old = anchor_prev.get(str(ev) + "|" + team)
            if old is not None and abs(anchor - old) >= p.anchor_move:
                pull[game] = tick + p.pull_ticks
            for i in range(1, len(rows) - 1):
                line, _, m, _ = rows[i]
                if (m.fee or [0, 0, 0])[2]:
                    continue
                lower, higher = rows[i - 1], rows[i + 1]
                lo = max(higher[2].yb, 0.01)
                hi = lower[2].ya if ml is None else min(lower[2].ya, ml.ya)
                w = (line - lower[0]) / (higher[0] - lower[0]) if higher[0] > lower[0] else 0.5
                f = mids[i - 1] + (mids[i + 1] - mids[i - 1]) * w
                picks.append((game, -(m.ya - m.yb), m.id, m, lo, hi, f))
        picks = [x for x in picks if x[0] not in pull]
        picks.sort(key=lambda x: (x[1], x[2]))

        orders, legs_by = [], {}
        for game, _, _, m, lo, hi, f in picks[: p.max_rungs]:
            tk = m.tick or 0.01
            bid = round(math.ceil(max(m.yb + tk, lo) / tk - 1e-9) * tk, 4)
            ask = round(math.floor(min(m.ya - tk, hi) / tk + 1e-9) * tk, 4)
            if ask - bid < p.min_quote_width - 1e-9 or not (lo - 1e-9 <= bid and ask <= hi + 1e-9):
                continue
            if bid >= m.ya - 1e-9 or ask <= m.yb + 1e-9:
                continue
            hy, hn = ctx.pos(m.token("Y")), ctx.pos(m.token("N"))
            if hy >= 1:                              # holding YES: only the ask, which unwinds it
                if ask - f >= p.min_net:
                    orders.append(("sell", m.token("Y"), ask, int(min(hy, p.size)), f))
                continue
            if hn >= 1:                              # holding NO: only the bid, which unwinds it
                if f - bid >= p.min_net:
                    orders.append(("sell", m.token("N"), round(1.0 - bid, 4), int(min(hn, p.size)), f))
                continue
            legs = legs_by.setdefault(game, [(z.mm, t[-1], z.q, z.q * z.avg + (z.fee or 0.0))
                                             for t, z in sorted(ctx.positions.items()) if z.subj == game])
            cap_s = min(p.subj_frac * ctx.equity, 1e9 if ctx.limits.subject_loss is None else ctx.limits.subject_loss)
            cap_m = min(p.mkt_frac * ctx.equity, 1e9 if ctx.limits.market_loss is None else ctx.limits.market_loss)
            for tok, px, fs in ((m.token("Y"), bid, f), (m.token("N"), round(1.0 - ask, 4), 1.0 - f)):
                cost = ctx.cost_per(m.id, px, maker=True)
                if fs - cost < p.min_net:
                    continue
                q = int(min(p.size, p.rung_cap, (cap_s - worst_loss(legs)) / cost,
                            (cap_m - worst_loss([l for l in legs if l[0]["id"] == m.id])) / cost))
                if q >= 1:
                    legs.append(({"id": m.id, "event": m.event}, tok[-1], q, q * cost))
                    orders.append(("buy", tok, px, q, f))

        todo = {(o[1], o[0]): o for o in orders}
        for r in ctx.resting:
            o = todo.get((r.inst, r.side))
            if o is not None and abs(r.limit - o[2]) < 1e-9 and r.qty <= o[3]:
                todo.pop((r.inst, r.side))
            else:
                ctx.cancel(r.id)
        for k in sorted(todo):
            side, tok, px, q, f = todo[k]
            if side == "buy":
                ctx.buy(tok, q, f, limit=px, post_only=True, ttl=p.ttl, tag="band-mm")
            else:
                ctx.sell(tok, q, limit=px, post_only=True, ttl=p.ttl, tag="band-inv", fair=f)
        ctx.watch(*sorted({x[3].id for x in picks[: p.max_rungs]}))
        mem.update(pull=pull, anchor=anchor_now)
        if orders:
            ctx.log(f"{len(orders)} band quotes on {len({x[0] for x in picks[: p.max_rungs]})} games")
    # EVOLVE-BLOCK-END
