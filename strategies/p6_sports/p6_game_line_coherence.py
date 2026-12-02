"""P6 Sports structure: same-game coherence ACROSS events (moneyline vs spread ladders), keyed by game.

Idea: SPORTS-002 (Research Bazaar). Kalshi lists one game as separate events sharing a game code
(KXNBAGAME / KXNBASPREAD ...). Two identities hold for every sport, ties included:
  1. "A wins by over k-0.5" (k >= 1) implies "A wins":  P(A by > k) <= P(A wins).
     Violation: spread YES bid > moneyline YES ask  ->  buy YES moneyline A + NO spread A_k.
     Payoff: 1 if A covers, 2 if A wins without covering, 1 if A does not win (tie or loss).
  2. "A wins (by > k)" and "B wins (by > j)" are disjoint:  P(A side) + P(B side) <= 1.
     Violation: YES bids sum above 1  ->  buy NO on both. Payoff >= 1 in every outcome.
The moneyline is treated as each team's rung at line 0. Pairs inside ONE event of one team (spread
rung vs spread rung) belong to the STRUCTARB-002 bot, and moneyline-vs-moneyline sums to the
STRUCTARB-001 bot; this bot only trades the cross-event and cross-team identities above.
"""
import math
import re

from engine.sdk import Strategy

_GAME = re.compile(r"^(\d{2}[A-Z]{3}\d{2})(?:\d{4})?([A-Z]{4,8})$")
_TEAM_K = re.compile(r"^([A-Z]+?)(\d+)$")


def game_key(m, kinds):
    """(sport prefix, game code, kind) for a moneyline/spread market, else None. The sport prefix keeps an
    NBA and an NFL game with the same date and team letters apart."""
    ser = m.series or ""
    for kind, suffix in kinds:
        if ser.endswith(suffix):
            parts = str(m.event or "").split(":", 1)[-1].split("-")
            if len(parts) < 2 or not _GAME.match(parts[1]):
                return None
            return ser[: -len(suffix)], parts[1], kind
    return None


def team_line(m, kind, code):
    """(team, line). Moneyline -> line 0. Spread -> m.strike floor when Kalshi publishes a 'greater'
    strike_type, else the ticker's integer (rules: 'wins by over k-0.5 points'). Only the ORDER of lines
    inside one team's ladder is used, so either source works as long as a ladder does not mix them."""
    last = str(m.id or "").split("-")[-1]
    if kind == "ml":
        return (last, 0.0, "ml") if last.isalpha() and last in code else (None, None, None)
    g = _TEAM_K.match(last)
    if not g or g.group(1) not in code:
        return None, None, None
    s = m.strike or {}
    if s:
        if s.get("type") in ("greater", "greater_or_equal") and s.get("floor") is not None and s["floor"] > 0:
            return g.group(1), float(s["floor"]), "strike"
        return None, None, None
    k = float(g.group(2))
    return (g.group(1), k, "ticker") if k >= 1 else (None, None, None)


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


class GameLineCoherence(Strategy):
    NAME = "Same-game ML vs spread coherence"
    POD = "P6"
    CADENCE = "fast"
    THESIS = ("Moneyline flow is deep while alt-spread rungs are thin and re-quoted slowly; when the moneyline "
              "reprices on lineup news the spread rungs lag (or the reverse). We buy only locked baskets across a "
              "game's events: YES moneyline + NO same-team spread when the spread bid tops the moneyline ask, or NO "
              "on both teams' disjoint outcomes when their YES bids sum above 1, net of both taker fees. The stale "
              "quote on the slower event is on the other side. Wrong if any non-postponed basket settles below "
              "$1/contract, or fewer than 15 baskets trade by 2027-01-31, or net after 30 baskets is below "
              "+0.75c/contract (SPORTS-002 kill).")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "kinds": [["ml", "GAME"], ["spread", "SPREAD"]],
        "sports": ["KXNBA", "KXNFL", "KXNHL", "KXNCAAF", "KXNCAAMB", "KXMLB", "KXWNBA"],
        "exp_after_start_h": {"KXNBA": 3.0, "KXNFL": 4.0, "KXNHL": 3.0, "KXMLB": 4.0, "KXNCAAF": 4.5, "KXNCAAMB": 3.0, "KXWNBA": 3.0},
        "pregame_buffer_min": 15,  # pre-game only: in-game books move faster than our clock
        "min_net": 0.01,           # locked profit per basket after both fees
        "min_px": 0.03,            # no legs in the sub-3c / supra-97c zone (phantom penny levels)
        "game_usd": 150.0,         # per game: a fair-price (postponement) settlement can break the lock
        "limit_frac": 0.9,
        "fill_frac": 0.5,
        "max_days": 14,
        "retry_s": 900,
        "max_baskets_per_tick": 6,
        "max_positions": 60,       # the broker's per-bot position cap: a basket must fit whole before its first leg
    }

    def games(self, ctx):
        p = self.p
        names = tuple(s + k[1] for s in p.sports for k in p.kinds)
        out = {}
        for m in sorted(ctx.series(*names), key=lambda x: x.id):
            gk = game_key(m, p.kinds)
            if gk is None or gk[0] not in p.sports:
                continue
            sport, code, kind = gk
            team, line, src = team_line(m, kind, code)
            if team is None or m.yb is None and m.ya is None:
                continue
            t_out = m.exp or m.close
            if t_out is None or t_out - ctx.now > p.max_days * 86400.0:
                continue
            start = start_of(m, float(p.exp_after_start_h.get(sport, 3.0)))
            if ctx.now > start - p.pregame_buffer_min * 60.0:
                continue
            out.setdefault((sport, code), []).append((team, line, src, m))
        return out

    def baskets(self, ctx, rungs):
        """Candidate locked baskets: [(leg1, leg2, fair1, fair2)], legs = (market, side, price, size)."""
        p = self.p
        found = []
        srcs = {}
        for team, _, src, _ in rungs:
            if src != "ml":
                srcs.setdefault(team, set()).add(src)
        if any(len(v) > 1 for v in srcs.values()):
            return found                  # one team's ladder mixes strike-read and ticker-read lines
        for a in range(len(rungs)):
            ta, la, _, ma = rungs[a]
            for b in range(len(rungs)):
                if a == b:
                    continue
                tb, lb, _, mb = rungs[b]
                if ta == tb and la == 0.0 and lb > 0.0:          # identity 1: YES ML + NO spread, same team
                    if ma.ya is None or mb.yb is None or mb.yb <= ma.ya:
                        continue
                    f = (ma.ya + mb.yb) / 2.0
                    found.append(((ma, "Y", ma.ya, ma.ask_size("Y")), (mb, "N", round(1 - mb.yb, 6), mb.ask_size("N")), f, f))
                elif ta < tb and not (la == 0.0 and lb == 0.0):  # identity 2: disjoint outcomes, NO + NO
                    if ma.yb is None or mb.yb is None or ma.yb + mb.yb <= 1.0:
                        continue
                    x = (ma.yb + mb.yb - 1.0) / 2.0
                    found.append(((ma, "N", round(1 - ma.yb, 6), ma.ask_size("N")), (mb, "N", round(1 - mb.yb, 6), mb.ask_size("N")),
                                  ma.yb - x, mb.yb - x))
        good = []
        for l1, l2, f1, f2 in found:
            if not all(p.min_px <= leg[2] <= 1 - p.min_px for leg in (l1, l2)):
                continue
            q = math.floor(min(l1[3], l2[3]) * p.fill_frac)
            if q < 1:
                continue
            cost = sum(leg[2] + ctx.fee(leg[0].id, leg[2], q) / q for leg in (l1, l2))
            net = 1.0 - cost
            if net >= p.min_net:
                good.append((net, q, l1, l2, f1, f2))
        good.sort(key=lambda g: (-g[0], g[2][0].id, g[3][0].id))
        return good

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        if lim.blocked:
            return
        cap_mkt = (lim.market_loss or 0.0) * p.limit_frac
        cap_subj = (lim.subject_loss or 0.0) * p.limit_frac
        seen = ctx.memory.setdefault("seen", {})
        for k in [k for k, ts in seen.items() if ctx.now - ts > p.retry_s]:
            del seen[k]
        held = {}
        for pos in ctx.positions.values():
            h = held.setdefault(pos.subj, [0.0, False])
            h[0] += pos.q * pos.avg
            h[1] = h[1] or (pos.mk is not None and pos.mk <= pos.avg - 0.10)
        n = 0
        npos = len(ctx.positions)
        for (sport, code), rungs in sorted(self.games(ctx).items()):
            if n >= p.max_baskets_per_tick or sport + code in seen:
                continue
            good = self.baskets(ctx, rungs)
            if not good:
                continue
            net, q, l1, l2, f1, f2 = good[0]
            subj = ctx.subject(l1[0])
            spent, adverse = held.get(subj, [0.0, False])
            if adverse:
                continue                  # the no-averaging-down rule judges legs one by one: leave it
            room = min(p.game_usd, cap_subj) - spent
            q = min(q, math.floor(room / (l1[2] + l2[2])), math.floor(cap_mkt / max(l1[2], l2[2])),
                    math.floor(ctx.cash * 0.25 / (l1[2] + l2[2])))
            if q < 1:
                continue
            # re-check the lock at the FINAL size: taker fees round up per order, so a 1c basket that clears
            # at the displayed size can be worth nothing at q = 1-3
            net = 1.0 - sum(leg[2] + ctx.fee(leg[0].id, leg[2], q) / q for leg in (l1, l2))
            if net < p.min_net:
                continue
            # the broker rejects a NEW token once 60 positions are held: check before the first leg
            new_toks = sum(1 for m, side, _, _ in (l1, l2) if ctx.pos(m.token(side)) <= 0)
            if npos + new_toks > p.max_positions:
                continue
            npos += new_toks
            for (m, side, px, _), fair in ((l2, f2), (l1, f1)):
                ctx.buy(m.token(side), q, round(fair, 4), limit=px, tag="game coherence")
            seen[sport + code] = ctx.now
            n += 1
            ctx.log(f"{code}: {l1[1]} {l1[0].id[-10:]}@{l1[2]:.2f} + {l2[1]} {l2[0].id[-10:]}@{l2[2]:.2f} x{q} net {net*100:.1f}c")
    # EVOLVE-BLOCK-END
