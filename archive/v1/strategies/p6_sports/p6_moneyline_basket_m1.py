"""P6 Sports structure (P6-04 m1: unparsed game codes are untradeable): moneyline / match-result bucket sums (mutually exclusive outcomes of ONE game).

Idea: STRUCTARB-001 (Research Bazaar), applied to the P6 mandate's moneyline arithmetic. A game's
result event lists one market per outcome and at most one resolves YES:
  * NO-basket (any mutually exclusive event, ties or not): NO on a subset S pays at least |S| - 1, so
    it locks Sum(yes_bid_i) - 1 - fees whenever that is positive. Overround buying, no view.
  * YES-basket (only where the listed outcomes are exhaustive: two-way games in sports without ties,
    or a three-way event that lists the draw): YES on every leg pays exactly 1, locking
    1 - Sum(yes_ask_i) - fees.
NFL games can tie and their two-way event lists no tie leg, so they only ever get the NO-basket.
Fee drag per leg is 0.07*y*(1-y) (same for NO at 1-y), computed exactly per order with ctx.fee.
"""
import math
import re

from engine.sdk import Strategy

_GAME = re.compile(r"^\d{2}[A-Z]{3}\d{2}(?:\d{4})?[A-Z]{4,8}$")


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


class MoneylineBasket(Strategy):
    NAME = "Moneyline basket m1 (fail-closed codes)"
    POD = "P6"
    CADENCE = "fast"
    THESIS = ("A game's result legs are separate books; a taker who lifts one team on news, or a fixed-width "
              "liquidity quote on the other, can leave the legs' YES bids summing above $1 (or, in tie-free sports, "
              "the asks below $1). We then buy NO on every rich leg (pays >= n-1) or YES on every leg of an "
              "exhaustive event (pays 1), only when the lock beats every leg's taker fee by 1c; the stale-sibling "
              "quoter is on the other side. Wrong if any executed set loses more than its computed worst case "
              "(a rules/exhaustiveness error), or after 21 days fewer than 5 sets clear the gate, or after 30 sets "
              "the realised net is below +0.5c per set (STRUCTARB-001 kill).")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXNBAGAME", "KXNFLGAME", "KXNHLGAME", "KXMLBGAME", "KXNCAAFGAME", "KXNCAAMBGAME",
                   "KXWNBAGAME", "KXEPLGAME", "KXUCLGAME", "KXLALIGAGAME", "KXSERIEAGAME", "KXBUNDESLIGAGAME",
                   "KXMLSGAME"],
        "no_tie_series": ["KXNBAGAME", "KXNHLGAME", "KXMLBGAME", "KXNCAAMBGAME", "KXWNBAGAME"],
        "draw_legs": ["TIE", "DRAW"],
        "exp_after_start_h": {"KXNBA": 3.0, "KXNFL": 4.0, "KXNHL": 3.0, "KXMLB": 4.0, "KXNCAAF": 4.5, "KXNCAAMB": 3.0, "KXWNBA": 3.0, "KXEPL": 2.5, "KXUCL": 2.5,
                              "KXLALIGA": 2.5, "KXSERIEA": 2.5, "KXBUNDESLIGA": 2.5, "KXMLS": 2.5},
        "pregame_buffer_min": 15,
        "min_net": 0.01,           # locked profit per set after all fees
        "min_px": 0.03,            # no legs in the sub-3c / supra-97c zone (phantom penny levels)
        "max_legs": 6,
        "event_usd": 150.0,        # per event: a fair-price (postponement) settlement can break the lock
        "limit_frac": 0.9,
        "fill_frac": 0.5,
        "max_days": 14,
        "min_minutes_left": 30,
        "retry_s": 900,
        "max_sets_per_tick": 4,
        "max_positions": 60,       # the broker's per-bot position cap: a set must fit whole before its first leg
    }

    def is_game(self, m):
        parts = str(m.event or "").split(":", 1)[-1].split("-")
        return len(parts) >= 2 and bool(_GAME.match(parts[1]))

    def tradeable(self, ctx, m):
        p = self.p
        t_out = m.exp or m.close
        if t_out is None:
            return False
        left = t_out - ctx.now
        if left > p.max_days * 86400.0 or left < p.min_minutes_left * 60.0:
            return False
        if self.is_game(m):
            sport = (m.series or "")[:-4] if (m.series or "").endswith("GAME") else ""
            start = start_of(m, float(p.exp_after_start_h.get(sport, 3.0)))
            return ctx.now < start - p.pregame_buffer_min * 60.0
        if (m.series or "").endswith("GAME"):
            # m1: a game-series event whose code does not parse (e.g. UTRGVTXST, 9 letters) has no start
            # estimate, so it cannot be proven pre-game: fail closed instead of trading it in play
            return False
        return True

    def events(self, ctx):
        """{event: [markets]} for events that are mutually exclusive by flag or by construction."""
        p = self.p
        ev = {}
        for m in sorted(ctx.series(*p.series), key=lambda x: x.id):
            if m.series not in p.series:
                continue
            if not (m.mx or (self.is_game(m) and (m.series or "").endswith("GAME"))):
                continue
            ev.setdefault(m.event, []).append(m)
        return ev

    def exhaustive(self, legs):
        """True only when the listed legs cover every outcome by the rules' construction."""
        ser = legs[0].series
        lasts = {str(m.id).split("-")[-1] for m in legs}
        if ser in self.p.no_tie_series and len(legs) == 2 and self.is_game(legs[0]):
            return True
        return len(legs) == 3 and bool(lasts & set(self.p.draw_legs)) and self.is_game(legs[0])

    def no_basket(self, ctx, legs):
        p = self.p
        cand = [m for m in legs if m.yb is not None and p.min_px <= 1 - m.yb <= 1 - p.min_px
                and math.floor(m.ask_size("N") * p.fill_frac) >= 1]
        cand.sort(key=lambda m: (-m.yb, m.id))
        best = None
        for n in range(2, min(len(cand), p.max_legs) + 1):
            s = cand[:n]
            q = math.floor(min(m.ask_size("N") for m in s) * p.fill_frac)
            prices = [round(1 - m.yb, 6) for m in s]
            net = sum(m.yb for m in s) - 1.0 - sum(ctx.fee(m.id, px, q) / q for m, px in zip(s, prices))
            if net >= p.min_net and (best is None or net * q > best[0] * best[1]):
                excess = (sum(m.yb for m in s) - 1.0) / n
                fairs = [max(0.0, m.yb - excess) for m in s]
                best = (net, q, [(m, "N", px, f) for m, px, f in zip(s, prices, fairs)])
        return best

    def yes_basket(self, ctx, legs):
        p = self.p
        if not self.exhaustive(legs) or any(m.ya is None or not (p.min_px <= m.ya <= 1 - p.min_px) for m in legs):
            return None
        q = math.floor(min(m.ask_size("Y") for m in legs) * p.fill_frac)
        if q < 1:
            return None
        net = 1.0 - sum(m.ya + ctx.fee(m.id, m.ya, q) / q for m in legs)
        if net < p.min_net:
            return None
        short = (1.0 - sum(m.ya for m in legs)) / len(legs)
        return net, q, [(m, "Y", m.ya, min(1.0, m.ya + short)) for m in legs]

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        if lim.blocked:
            return
        cap_mkt = (lim.market_loss or 0.0) * p.limit_frac
        cap_subj = (lim.subject_loss or 0.0) * p.limit_frac
        recent = ctx.memory.setdefault("recent", {})
        for k in [k for k, ts in recent.items() if ctx.now - ts > p.retry_s]:
            del recent[k]
        book = {}
        for pos in ctx.positions.values():
            b = book.setdefault(pos.subj, [0.0, False])
            b[0] += pos.q * pos.avg
            b[1] = b[1] or (pos.mk is not None and pos.mk <= pos.avg - 0.10)
        sets = 0
        npos = len(ctx.positions)
        n_win = n_unparsed = n_pick = 0
        for event, legs in sorted(self.events(ctx).items()):
            if not self.is_game(legs[0]) and (legs[0].series or "").endswith("GAME"):
                n_unparsed += 1       # fail closed, but not silent (LESSONS 12-11)
            if sets >= p.max_sets_per_tick or event in recent or len(legs) < 2:
                continue
            if not all(self.tradeable(ctx, m) for m in legs):
                continue
            n_win += 1
            pick = [x for x in (self.no_basket(ctx, legs), self.yes_basket(ctx, legs)) if x is not None]
            if not pick:
                continue
            n_pick += 1
            net, q, basket = max(pick, key=lambda x: x[0] * x[1])
            spent, adverse = book.get(ctx.subject(legs[0]), [0.0, False])
            if adverse:
                continue
            unit = sum(px for _, _, px, _ in basket)
            q = min(q, math.floor((min(p.event_usd, cap_subj) - spent) / unit),
                    math.floor(cap_mkt / max(px for _, _, px, _ in basket)), math.floor(ctx.cash * 0.25 / unit))
            if q < 1:
                continue
            # re-check the lock at the FINAL size: fees round up per order, so a set that clears at the
            # displayed size can be worthless at a few contracts
            fees = sum(ctx.fee(m.id, px, q) for m, _, px, _ in basket) / q
            if basket[0][1] == "N":            # NO-basket pays at least n - 1
                net = (len(basket) - 1.0) - sum(px for _, _, px, _ in basket) - fees
            else:                              # YES-basket on an exhaustive event pays exactly 1
                net = 1.0 - sum(px for _, _, px, _ in basket) - fees
            if net < p.min_net:
                continue
            # the broker rejects a NEW token once 60 positions are held: check before the first leg
            new_toks = sum(1 for m, side, _, _ in basket if ctx.pos(m.token(side)) <= 0)
            if npos + new_toks > p.max_positions:
                continue
            npos += new_toks
            for m, side, px, fair in basket:
                ctx.buy(m.token(side), q, round(fair, 4), limit=px, tag="ml basket " + side)
            recent[event] = ctx.now
            sets += 1
            ctx.log(f"{event[2:]}: {len(basket)}-leg {basket[0][1]} basket x{q}, unit {unit:.2f}, net {net*100:.1f}c")
        ctx.log(f"in-window events: {n_win}, net>0 at display: {n_pick}, sets: {sets}, unparsed game codes skipped: {n_unparsed}")
    # EVOLVE-BLOCK-END
