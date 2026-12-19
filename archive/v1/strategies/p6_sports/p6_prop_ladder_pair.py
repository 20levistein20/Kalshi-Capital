"""P6 Sports structure: player-prop ladder monotonicity, keyed by ONE player in ONE stat series.

Idea: SPORTS-001 (Research Bazaar). Within one player's ladder ("Kevin Durant: 15+/20+/25+/30+")
P(X >= k1) >= P(X >= k2) for k1 < k2. When the stricter rung's YES bid sits above the looser rung's
YES ask by more than both legs' taker fees (plus a margin), buy YES on the looser rung and NO on the
stricter one: the pair pays at least $1 in every outcome ($2 if k1 <= X < k2). Pure arithmetic, no
handicapping. A ladder is (series, game code, player): never across players (the 4.3% lesson) and
never across stat series (points and rebounds of the same player are different numbers, even though
fund/subjects.py gives them the same subject key). Pre-game only: nothing is traded within 15 minutes of
the estimated start (min(exp - typical game length, close - 48 h)), because in-game quotes move faster
than a 2-minute clock and that is where phantom violations live.
"""
import math
import re

from engine.sdk import Strategy, subject_key

_LAST_NUM = re.compile(r"^\d+(?:\.\d+)?$")


def rung_line(m):
    """The rung's threshold, read from m.strike when Kalshi publishes a 'greater' strike_type; otherwise
    the ticker's trailing integer, which for these series always means 'k or more' (rules text:
    'records k+ points'). None when the market is not a usable 'at least' rung."""
    s = m.strike or {}
    if s:
        if s.get("type") in ("greater", "greater_or_equal") and s.get("floor") is not None:
            return float(s["floor"]), "strike"
        return None, None
    last = str(m.id or "").split("-")[-1]
    if _LAST_NUM.match(last):
        return float(last), "ticker"
    return None, None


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


def per_contract_cost(ctx, mid, px, q):
    """Price plus the exact Kalshi fee for a q-lot (rounded up per order), per contract."""
    return px + ctx.fee(mid, px, q) / max(1.0, q)


class PropLadderPair(Strategy):
    NAME = "Prop ladder monotone pair"
    POD = "P6"
    CADENCE = "fast"
    THESIS = ("Player-prop ladders are thin and re-quoted rung by rung; a taker sweeping one rung or a maker who "
              "updates 25+ but not 20+ after news leaves the ladder non-monotone. We buy YES on the looser rung and NO "
              "on the stricter rung of the SAME player and stat (locked >= $1) when the violation beats two taker "
              "fees plus 1c; the stale rung's quoter is on the other side. Wrong if any executed pair maps to two "
              "players or two stat series, any non-DNP pair settles below $1/contract, or after 40 pairs net P&L is "
              "below +0.5c/contract (SPORTS-001 kill).")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLPASSYDS",
                   "KXNFLREC", "KXNHLPTS", "KXNHLSOG", "KXWNBAPTS"],
        "min_net": 0.01,           # locked profit per pair after both fees, dollars per contract
        "min_px": 0.03,            # no legs in the sub-3c / supra-97c zone (phantom penny levels)
        "pair_usd": 150.0,         # per (series, player) ladder: full pair cost counts as worst case (DNP)
        "limit_frac": 0.9,         # stay inside the gate's per-market / per-subject worst-case caps
        "fill_frac": 0.5,          # the broker fills at most half of a displayed level
        "max_days": 14,            # hold-to-settlement only when the outcome is known within 14 days
        "min_minutes_left": 20,    # leave the last minutes before the expected expiration alone
        "exp_after_start_h": {"KXNBA": 3.0, "KXNFL": 4.0, "KXNHL": 3.0, "KXWNBA": 3.0},
        "pregame_buffer_min": 15,  # pre-game only: in-game books move faster than our clock (phantom violations)
        "max_positions": 60,       # the broker's per-bot position cap: a pair must fit whole before its first leg
        "max_pairs_per_tick": 6,
        "retry_s": 900,            # one attempt per ladder per 15 min (no hammering a rejected or moved ladder)
    }

    def ladders(self, ctx):
        """{(series, subject): [(line, market)...]} sorted by line, one source of the line per ladder."""
        p = self.p
        out = {}
        for m in sorted(ctx.series(*p.series), key=lambda x: x.id):
            if m.series not in p.series:
                continue
            t_out = m.exp or m.close
            if t_out is None:
                continue
            left = t_out - ctx.now
            if left > p.max_days * 86400.0 or left < p.min_minutes_left * 60.0:
                continue
            sport = next((k for k in sorted(p.exp_after_start_h, key=len, reverse=True) if m.series.startswith(k)), None)
            start = start_of(m, float(p.exp_after_start_h.get(sport, 3.0)))
            if start is None or ctx.now > start - p.pregame_buffer_min * 60.0:
                continue                # pre-game cutoff: never trade a ladder in play
            line, src = rung_line(m)
            if line is None:
                continue
            subj = subject_key(m)
            if "|" not in subj:        # a prop subject is G:<game>|<player>; anything else is not a player ladder
                continue
            out.setdefault((m.series, subj), []).append((line, src, m))
        ladders = {}
        for key, rungs in out.items():
            if len({src for _, src, _ in rungs}) != 1 or len(rungs) < 2:
                continue                # never mix strike-read and ticker-read lines inside one ladder
            ladders[key] = sorted(((line, m) for line, _, m in rungs), key=lambda t: (t[0], t[1].id))
        return ladders

    def spent(self, ctx, subj):
        """Dollars already in this subject, or None when a held leg is 10c+ under cost: the engine's
        no-averaging-down rule judges legs one by one, so a hedged ladder is left alone then."""
        tot = 0.0
        for pos in ctx.positions.values():
            if pos.subj != subj:
                continue
            if pos.mk is not None and pos.mk <= pos.avg - 0.10:
                return None
            tot += pos.q * pos.avg
        return tot

    def best_pair(self, ctx, rungs, budget):
        p = self.p
        best = None
        for i in range(len(rungs)):
            li, lo = rungs[i]
            ask_lo = lo.ya
            if ask_lo is None or not (p.min_px <= ask_lo <= 1.0 - p.min_px):
                continue
            q_lo = math.floor(p.fill_frac * lo.ask_size("Y"))
            for j in range(i + 1, len(rungs)):
                lj, hi = rungs[j]
                if lj <= li or hi.yb is None:
                    continue
                no_px = round(1.0 - hi.yb, 6)
                if not (p.min_px <= no_px <= 1.0 - p.min_px) or hi.yb - ask_lo <= 0:
                    continue
                q_hi = math.floor(p.fill_frac * hi.ask_size("N"))
                q = min(q_lo, q_hi, math.floor(budget / (ask_lo + no_px)))
                if q < 1:
                    continue
                c_lo = per_contract_cost(ctx, lo.id, ask_lo, q)
                c_hi = per_contract_cost(ctx, hi.id, no_px, q)
                net = 1.0 - c_lo - c_hi
                if net < p.min_net:
                    continue
                score = net * q
                if best is None or score > best[0]:
                    best = (score, lo, hi, q, ask_lo, no_px, net)
        return best

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        if lim.blocked:
            return
        cap_mkt = (lim.market_loss or 0.0) * p.limit_frac
        cap_subj = (lim.subject_loss or 0.0) * p.limit_frac
        done = 0
        npos = len(ctx.positions)
        cool = ctx.memory.setdefault("cool", {})
        for k in [k for k, ts in cool.items() if ctx.now - ts > p.retry_s]:
            del cool[k]
        for (series, subj), rungs in sorted(self.ladders(ctx).items()):
            if done >= p.max_pairs_per_tick:
                break
            if series + subj in cool:
                continue
            spent = self.spent(ctx, subj)
            if spent is None:
                continue
            budget = min(p.pair_usd, cap_subj) - spent
            budget = min(budget, ctx.cash * 0.25)
            if budget < 1.0:
                continue
            got = self.best_pair(ctx, rungs, budget)
            if got is None:
                continue
            _, lo, hi, q, ask_lo, no_px, net = got
            q = min(q, math.floor(cap_mkt / max(ask_lo, no_px, 0.01)))
            if q < 1:
                continue
            net = 1.0 - per_contract_cost(ctx, lo.id, ask_lo, q) - per_contract_cost(ctx, hi.id, no_px, q)
            if net < p.min_net:
                continue                # the lock must hold at the FINAL size (fees round up per order)
            # the broker rejects a NEW token once 60 positions are held: check before the first (NO) leg
            new_toks = sum(1 for tok in (hi.token("N"), lo.token("Y")) if ctx.pos(tok) <= 0)
            if npos + new_toks > p.max_positions:
                continue
            npos += new_toks
            fair = round((ask_lo + hi.yb) / 2.0, 4)    # isotonic projection of the two quotes: one P for both
            ctx.buy(hi.token("N"), q, fair, limit=no_px, tag="ladder NO strict")
            ctx.buy(lo.token("Y"), q, fair, limit=ask_lo, tag="ladder YES loose")
            done += 1
            cool[series + subj] = ctx.now
            ctx.log(f"{series} {subj}: YES {lo.id[-12:]}@{ask_lo:.2f} + NO {hi.id[-12:]}@{no_px:.2f} x{q} net {net*100:.1f}c")
    # EVOLVE-BLOCK-END
