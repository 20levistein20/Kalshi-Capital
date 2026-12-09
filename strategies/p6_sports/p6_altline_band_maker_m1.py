"""P6 Sports structure: post-only quotes on thin alt-spread / alt-total rungs, confined to the
no-arbitrage band that the same game's liquid rungs (and the moneyline) already imply.

m1 of P6-01 (PM audit 2026-12-09): the parent priced every quote at min(template bid + 1 tick, fair - 1c)
and took its fair from the mids of the nearest rungs even when those rungs were themselves 0.55/0.99
liquidity templates. Result: bids 15-30c below any honest value (0 fills; nobody sells there) and a fair
that is the template's mid. m1 changes the quote rule only: the fair is a weighted probit fit
(z = a + b*line, b < 0, weight 1/spread; the same fit P6-05 uses on prop ladders) over the ladder's
INFORMATIVE rungs (displayed spread <= anchor_max_spread), used only to interpolate (at least one informative
rung on each side), skipped when any informative rung misses the curve by more than max_resid; each side
rests at fair -/+ edge inside the touch, where edge = max(4c, half the spread of the nearest informative
anchor on either side: moving an anchor inside its own spread moves the fair by about that much), still
clipped to the monotone band. Committee 2026-12-09: template rungs only (own spread >= 30c), NHL dropped
(leave-one-out fit error 4.1c there).

Idea: SPORTS-003 (Research Bazaar). For rung k of a monotone ladder (one team's spread ladder with that
team's moneyline as its line-0 rung; or one game's totals ladder):
    lo_k = max(YES bid of every stricter rung)      hi_k = min(YES ask of every looser rung)
Our YES bid and our YES ask (= a NO bid at 1 - ask) must both sit inside [lo_k, hi_k], inside the
current spread, and at least `edge` (plus any maker fee) away from the anchor-interpolated fair, which
is the line-interpolated mid of the nearest looser and stricter rungs, clipped to the band. Fills come
only from printed trades. Inventory is capped per rung; a filled side is not re-posted until the
other side fills (we post a sell of the held token instead). Quotes for a game are pulled when any
rung's mid moves >= 3c between ticks, when a print trades through our level, and 15 minutes before
the estimated start. No view of our own: every price comes from same-game arithmetic.

Only maker-free series are quoted (m.fee[2] == 0 checked per market): a 1c edge cannot pay a maker fee,
and Kalshi charges one on the full-game NBA/NFL/NCAA spread and total series. Resting buys count toward
the per-game budget ($120 of held plus resting buys).
"""
import math
import re

from engine.sdk import Strategy, norm_cdf, norm_ppf

def probit_fit(points):
    """Weighted least squares of z on line. points: [(line, mid, weight)]. Returns (a, b) or None."""
    if len(points) < 2:
        return None
    sw = sum(w for _, _, w in points)
    xs = [(x, norm_ppf(min(0.98, max(0.02, y))), w) for x, y, w in points]
    mx = sum(x * w for x, _, w in xs) / sw
    mz = sum(z * w for _, z, w in xs) / sw
    sxx = sum(w * (x - mx) ** 2 for x, _, w in xs)
    if sxx <= 0:
        return None
    b = sum(w * (x - mx) * (z - mz) for x, z, w in xs) / sxx
    return (mz - b * mx, b) if b < 0 else None


_RUNG = re.compile(r"^([A-Z]*?)(\d+(?:\.\d+)?)$")
_GAME = re.compile(r"^(\d{2}[A-Z]{3}\d{2})(?:\d{4})?([A-Z]{4,8})$")


def parse_rung(m, kind):
    """(team, line) for a spread / total rung, (team, 0.0) for a moneyline leg, else (None, None).
    Lines come from m.strike for 'greater' strike types, else the ticker integer whose meaning the
    series rules fix ('over k-0.5'); only their order inside one ladder is used."""
    last = str(m.id or "").split("-")[-1]
    if kind == "ml":
        return (last, 0.0) if last.isalpha() else (None, None)
    g = _RUNG.match(last)
    if not g:
        return None, None
    s = m.strike or {}
    if s:
        if s.get("type") in ("greater", "greater_or_equal") and s.get("floor") is not None:
            return g.group(1), float(s["floor"])
        return None, None
    return g.group(1), float(g.group(2))


def start_of(m, hours):
    """Estimated scheduled start. Live sports markets close 48 h after the scheduled start (the
    postponement window) and expire (`exp`) when the outcome is known, so take the earlier of
    close - 48 h and exp - typical length; without `exp` (replays) fall back to close - length."""
    t = m.exp or m.close
    if t is None:
        return None
    est = t - hours * 3600.0
    if m.exp and m.close and m.close - m.exp >= 86400.0:
        est = min(est, m.close - 48 * 3600.0)
    return est


class AltLineBandMaker(Strategy):
    NAME = "Alt-line maker m1 (probit anchors)"
    POD = "P6"
    CADENCE = "fast"
    THESIS = ("Alt-line takers want one specific number and cross 2-4c spreads because few makers quote every rung; "
              "makers beat takers on Kalshi (-12% vs -31%, Burgi et al.). We rest post-only quotes inside the spread "
              "of thin spread/total rungs, never outside the band the same game's liquid rungs and moneyline imply, "
              "pulling them on any 3c anchor move, any print through our level, and before tip; the alt-line taker "
              "pays the spread. Wrong if after 150 fills (or by 2027-02-15) the 30-minute markout plus captured spread "
              "is below +0.5c/contract, or one-sided inventory loses more than $100 over any 21 days, or any quote is "
              "found outside its band (SPORTS-003 kill).")

    # EVOLVE-BLOCK-START
    PARAMS = {
        # maker-free ladders only (series fee_type "quadratic", no maker fee). KXNBASPREAD/KXNBATOTAL/KXNFL*/
        # KXNCAAF*/KXNCAAMB* full-game spreads and totals are "quadratic_with_maker_fees" and are NOT quoted;
        # every market is also checked at runtime (m.fee[2] == 0). Half-game ladders have no moneyline anchor
        # (their sport key, e.g. KXNBA1H, differs from the KXNBAGAME anchor's), so only their own rungs band them.
        "ladders": [["KXNBA1HSPREAD", "spread"],
                    ["KXNBA1HTOTAL", "total"], ["KXNCAAWBSPREAD", "spread"], ["KXNCAAWBTOTAL", "total"],
                    ["KXNFL1HSPREAD", "spread"], ["KXNFL1HTOTAL", "total"], ["KXNCAAMB1HSPREAD", "spread"],
                    ["KXNCAAMB1HTOTAL", "total"]],
        "anchors": [["KXNHLGAME", "ml"], ["KXNCAAWBGAME", "ml"]],
        "exp_after_start_h": {"KXNBA": 3.0, "KXNFL": 4.0, "KXNHL": 3.0, "KXMLB": 4.0, "KXNCAAF": 4.5, "KXNCAAMB": 3.0, "KXWNBA": 3.0,
                              "KXNCAAWB": 3.0, "KXNBA1H": 1.5, "KXNFL1H": 2.0, "KXNCAAMB1H": 1.5},
        "pregame_buffer_min": 15,
        "max_days_ahead": 3,       # only quote games starting within 3 days (settles well inside 14 days)
        "min_spread": 0.30,        # template rungs only: a rung whose own book is 30c+ wide carries no price of its own (m1: never quote a fit against a traded book)
        "edge": 0.04,              # each quote rests 4c (plus maker fee) from the informative-anchor fair
        "anchor_max_spread": 0.15, # a rung anchors the fair only if its displayed spread is at most this (templates are 0.40+)
        "max_resid": 0.06,         # skip a ladder whose informative rungs miss the probit curve by more than 6c
        "qty": 10,
        "inv_cap": 25,             # net contracts per rung
        "max_rungs": 8,            # quoted markets per tick (<= 20 watched)
        "anchor_move": 0.03,       # pull a game's quotes if any rung mid moves this much between ticks
        "cool_s": 1800,            # and wait one slow tick before re-quoting
        "ttl": 2,                  # slow ticks; quotes are refreshed every fast tick anyway
        "game_usd": 120.0,         # per-game inventory budget (cost of held + resting buys)
    }

    def sport_of(self, series):
        for suf in ("SPREAD", "TOTAL", "GAME"):
            if series.endswith(suf):
                return series[: -len(suf)]
        return series

    def build(self, ctx):
        """{(sport, code): {ladder key: [(line, market)...]}} plus each game's estimated start."""
        p = self.p
        kinds = {s: k for s, k in p.ladders + p.anchors}
        games, starts = {}, {}
        for m in sorted(ctx.series(*kinds.keys()), key=lambda x: x.id):
            kind = kinds.get(m.series)
            parts = str(m.event or "").split(":", 1)[-1].split("-")
            g = _GAME.match(parts[1]) if len(parts) > 1 else None
            if kind is None or g is None:
                continue
            team, line = parse_rung(m, kind)
            if line is None or (team and team not in g.group(2)):
                continue
            sport = self.sport_of(m.series)
            t_out = m.exp or m.close
            if t_out is None:
                continue
            gk = (sport, parts[1])
            st = start_of(m, float(p.exp_after_start_h.get(sport, 3.0)))
            starts[gk] = min(starts.get(gk, st), st)
            lk = ("T" if kind == "total" else "S:" + team)
            games.setdefault(gk, {}).setdefault(lk, []).append((line, m))
        return games, starts

    def quotes_for(self, ctx, rungs):
        """[(market, yes_bid or None, yes_ask or None, fair, lo, hi)] for thin rungs of one ladder."""
        p = self.p
        rungs = sorted(rungs, key=lambda t: (t[0], t[1].id))
        out = []
        for i, (line, m) in enumerate(rungs):
            if line == 0.0 or m.yb is None or m.ya is None or m.ya - m.yb < p.min_spread - 1e-9:
                continue
            if len(m.fee or []) < 3 or m.fee[2] != 0:
                continue                    # quote only where Kalshi charges no maker fee
            looser = [r for r in rungs[:i] if r[0] < line]
            stricter = [r for r in rungs[i + 1:] if r[0] > line]
            if not looser or not stricter:
                continue                    # no anchors on both sides: no band, no quote
            hi = min([r[1].ya for r in looser if r[1].ya is not None] or [0.99])
            lo = max([r[1].yb for r in stricter if r[1].yb is not None] or [0.01])
            pts = [(x, o.mid, 1.0 / max(0.01, o.ya - o.yb)) for x, o in rungs
                   if x != line and o.yb is not None and o.ya is not None and o.mid is not None
                   and o.ya - o.yb <= p.anchor_max_spread + 1e-9]
            if hi <= lo or not any(x < line for x, _, _ in pts) or not any(x > line for x, _, _ in pts):
                continue                    # templates are not anchors: interpolate between informative rungs only
            fit = probit_fit(pts)
            if fit is None or max(abs(norm_cdf(fit[0] + fit[1] * x) - y) for x, y, _ in pts) > p.max_resid:
                continue
            fair = min(hi, max(lo, norm_cdf(fit[0] + fit[1] * line)))
            near_l = max(((x, o) for x, o in rungs if x < line and o.yb is not None and o.ya is not None
                         and o.ya - o.yb <= p.anchor_max_spread + 1e-9), key=lambda t: t[0])[1]
            near_s = min(((x, o) for x, o in rungs if x > line and o.yb is not None and o.ya is not None
                         and o.ya - o.yb <= p.anchor_max_spread + 1e-9), key=lambda t: t[0])[1]
            edge = max(p.edge, 0.5 * max(near_l.ya - near_l.yb, near_s.ya - near_s.yb))
            tick = m.tick or 0.01
            bid = math.floor((fair - edge) / tick + 1e-9) * tick
            ask = math.ceil((fair + edge) / tick - 1e-9) * tick
            bid = round(bid, 4) if lo - 1e-9 <= bid < m.ya and bid >= m.yb and fair - bid - ctx.fee(m.id, bid, p.qty, True) / p.qty >= edge - 1e-9 else None
            ask = round(ask, 4) if ask <= hi + 1e-9 and ask > m.yb and ask <= m.ya and ask - fair - ctx.fee(m.id, ask, p.qty, True) / p.qty >= edge - 1e-9 else None
            if bid is not None and ask is not None and ask - bid < 0.02 - 1e-9:
                continue
            if bid is not None or ask is not None:
                out.append((m, bid, ask, fair, lo, hi))
        return out

    def on_tick(self, ctx):
        p = self.p
        mem = ctx.memory
        mids_prev = mem.get("mids", {})
        cool = mem.setdefault("cool", {})
        for k in [k for k, ts in cool.items() if ctx.now - ts > p.cool_s]:
            del cool[k]
        games, starts = self.build(ctx)
        mids_now = {}
        wanted = {}
        plans = []
        for gk, ladders in sorted(games.items()):
            gid = gk[0] + gk[1]
            start = starts.get(gk)
            if start is None or ctx.now > start - p.pregame_buffer_min * 60.0 or start - ctx.now > p.max_days_ahead * 86400.0:
                continue
            ms = sorted((m for rungs in ladders.values() for _, m in rungs), key=lambda x: x.id)
            mids = [round(m.mid, 3) if m.mid is not None else -1.0 for m in ms]
            mids_now[gid] = mids
            old = mids_prev.get(gid)
            moved = bool(old) and len(old) == len(mids) and any(
                a >= 0 and b >= 0 and abs(a - b) >= p.anchor_move - 1e-9 for a, b in zip(old, mids))
            if moved:
                cool[gid] = ctx.now
            if gid in cool or ctx.limits.blocked:
                continue
            for lk in sorted(ladders):
                for q in self.quotes_for(ctx, ladders[lk]):
                    plans.append((-(q[0].ya - q[0].yb), q[0].id, gid, q))
        mem["mids"] = mids_now
        plans.sort()
        spent, sore, rest = {}, set(), {}
        for pos in ctx.positions.values():
            spent[pos.subj] = spent.get(pos.subj, 0.0) + pos.q * pos.avg
            if pos.mk is not None and pos.mk <= pos.avg - 0.10:
                sore.add(pos.subj)          # 10c+ against us: no new buys on that game (no averaging down)
        for o in ctx.resting:               # resting buys are part of the game budget too
            if o.side == "buy":
                spent[o.subj] = spent.get(o.subj, 0.0) + o.qty * o.limit
                rest[o.inst] = rest.get(o.inst, 0.0) + o.qty * o.limit
        for _, _, gid, (m, bid, ask, fair, lo, hi) in plans[: p.max_rungs]:
            # adverse prints: anything trading through our resting level pulls this rung for a slow tick
            mine = [o for o in ctx.resting if o.inst in (m.token("Y"), m.token("N"))]
            through = False
            for o in mine:
                yes_px = o.limit if o.inst.endswith(":Y") else 1.0 - o.limit
                is_bid = o.inst.endswith(":Y") == (o.side == "buy")      # YES bid, or NO offered
                for t in ctx.trades(m.id):
                    if (is_bid and t["yp"] < yes_px - 1e-9) or (not is_bid and t["yp"] > yes_px + 1e-9):
                        through = True
            if through:
                cool[gid] = ctx.now
                continue
            ctx.watch(m.id)
            yq, nq = ctx.pos(m.token("Y")), ctx.pos(m.token("N"))
            subj = ctx.subject(m)
            # this rung's own resting buys are re-decided below, so they do not count against it
            own = rest.get(m.token("Y"), 0.0) + rest.get(m.token("N"), 0.0)
            room = -1.0 if subj in sore else p.game_usd - spent.get(subj, 0.0) + own
            size = int(min(p.qty, p.inv_cap))
            want = {}
            # a side that filled is not re-posted until the other side fills: we offer the held token instead
            if bid is not None:
                if nq >= 1:
                    want[(m.token("N"), "sell")] = (round(1 - bid, 4), int(nq))
                elif yq < 1 and room > bid * size:
                    want[(m.token("Y"), "buy")] = (bid, size)
                    room -= bid * size
            if ask is not None:
                if yq >= 1:
                    want[(m.token("Y"), "sell")] = (ask, int(yq))
                elif nq < 1 and room > (1 - ask) * size:
                    want[(m.token("N"), "buy")] = (round(1 - ask, 4), size)
            for key, (px, qty) in want.items():
                wanted[(key[0], key[1], px)] = (m, fair, qty)
                if key[1] == "buy":         # later rungs of the same game see this rung's buys in the budget
                    spent[subj] = spent.get(subj, 0.0) + px * qty - rest.get(key[0], 0.0)
                    rest[key[0]] = 0.0
        # cancel what we no longer want (moved price, pulled game, gone market), then post what is missing
        have = set()
        for o in ctx.resting:
            k = (o.inst, o.side, round(o.limit, 4))
            if k in wanted and k not in have:
                have.add(k)
            else:
                ctx.cancel(o.id)
        for (tok, side, px), (m, fair, qty) in sorted(wanted.items()):
            if (tok, side, px) in have or qty < 1:
                continue
            if side == "buy":
                ctx.buy(tok, qty, round(fair, 4), limit=px, post_only=True, ttl=p.ttl, tag="band quote")
            else:
                ctx.sell(tok, qty, limit=px, post_only=True, ttl=p.ttl, tag="band unwind")
    # EVOLVE-BLOCK-END
