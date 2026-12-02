"""P6 Sports structure: monotone game ladders inside ONE event (totals ladder; one team's spread ladder).

Idea: STRUCTARB-002 (Research Bazaar), applied to the P6 mandate's spread/total arithmetic. Inside
one game's totals event, P(total > t_high) <= P(total > t_low); inside one team's spread ladder,
P(team by > k_high) <= P(team by > k_low). When a stricter rung's YES bid is above a looser rung's YES
ask by more than both taker fees, YES(loose) + NO(strict) pays >= $1 in every outcome.
Different from the moneyline-vs-spread bot (SPORTS-002) and the player-prop bot (SPORTS-001): this one
pairs rungs of the SAME event and the same team only, and it walks the displayed depth of both legs
(level by level, while the marginal pair still locks >= min_net) instead of taking one level.
"""
import math
import re

from engine.sdk import Strategy

_SPREAD = re.compile(r"^([A-Z]+?)(\d+)$")
_TOTAL = re.compile(r"^(\d+(?:\.\d+)?)$")


def ladder_of(m):
    """(ladder key, line, source) or None. Line from m.strike ('greater' types) when Kalshi publishes it,
    else from the ticker suffix whose meaning the series rules fix ('over t-0.5' / 'wins by over k-0.5')."""
    last = str(m.id or "").split("-")[-1]
    sp, tot = _SPREAD.match(last), _TOTAL.match(last)
    if sp:
        key, raw = (m.event, sp.group(1)), float(sp.group(2))
    elif tot:
        key, raw = (m.event, ""), float(tot.group(1))
    else:
        return None
    s = m.strike or {}
    if s:
        if s.get("type") in ("greater", "greater_or_equal") and s.get("floor") is not None:
            return key, float(s["floor"]), "strike"
        return None
    return key, raw, "ticker"


def ask_levels(ctx, m, side):
    """Displayed asks for a token, best first: a YES ask is a NO bid at 1 - p (and vice versa)."""
    bids = ctx.book(m.id).get("no" if side == "Y" else "yes") or []
    out = [(round(1.0 - px, 6), float(sz)) for px, sz in bids if sz and 0 < px < 1]
    if not out:
        a = m.ask(side)
        if a is not None and m.ask_size(side) > 0:
            out = [(a, float(m.ask_size(side)))]
    return out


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


class GameLadderSweep(Strategy):
    NAME = "Game ladder monotone sweep"
    POD = "P6"
    CADENCE = "fast"
    THESIS = ("Alt-total and alt-spread rungs are separate thin books (lifetime volume 0-300 against tens of "
              "thousands on the main line); a taker sweeping one rung, or a quoter who moves the main rungs but not "
              "the tails, leaves a game's ladder non-monotone. We buy YES on the looser rung and NO on the stricter "
              "rung of the same event and team, walking displayed depth while every marginal pair still locks >= 1c "
              "after taker fees; the stale rung's quoter is on the other side. Wrong if any executed pair loses at "
              "settlement (not a fair-price postponement), or after 21 days fewer than 5 violations clear 1c net, or "
              "after 30 pairs the realised net is below +0.5c per pair (STRUCTARB-002 kill).")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXNBATOTAL", "KXNFLTOTAL", "KXNHLTOTAL", "KXMLBTOTAL", "KXNCAAFTOTAL", "KXNCAAMBTOTAL",
                   "KXWNBATOTAL", "KXNBASPREAD", "KXNFLSPREAD", "KXNHLSPREAD", "KXMLBSPREAD", "KXNCAAFSPREAD",
                   "KXNCAAMBSPREAD", "KXWNBASPREAD"],
        "exp_after_start_h": {"KXNBA": 3.0, "KXNFL": 4.0, "KXNHL": 3.0, "KXMLB": 4.0, "KXNCAAF": 4.5, "KXNCAAMB": 3.0, "KXWNBA": 3.0},
        "pregame_buffer_min": 15,
        "min_net": 0.01,           # every marginal pair must lock this much after fees
        "min_px": 0.03,            # no legs in the sub-3c / supra-97c zone (phantom penny levels)
        "ladder_usd": 150.0,       # per game subject; fair-price (postponement) risk counts the full cost
        "limit_frac": 0.9,
        "fill_frac": 0.5,
        "max_days": 14,
        "retry_s": 900,
        "near_miss": 0.01,         # watch rungs within 1c of a violation to get depth next tick
        "max_pairs_per_tick": 6,
        "max_positions": 60,       # the broker's per-bot position cap: a pair must fit whole before its first leg
    }

    def sport(self, series):
        for suf in ("TOTAL", "SPREAD"):
            if series.endswith(suf):
                return series[: -len(suf)]
        return series

    def collect(self, ctx):
        p = self.p
        lad = {}
        for m in sorted(ctx.series(*p.series), key=lambda x: x.id):
            t_out = m.exp or m.close
            if t_out is None or t_out - ctx.now > p.max_days * 86400.0:
                continue
            if m.series not in p.series:
                continue
            start = start_of(m, float(p.exp_after_start_h.get(self.sport(m.series), 3.0)))
            if ctx.now > start - p.pregame_buffer_min * 60.0:
                continue
            got = ladder_of(m)
            if got is not None:
                lad.setdefault(got[0], []).append((got[1], got[2], m))
        for key in list(lad):
            r = lad[key]
            if len(r) < 2 or len({src for _, src, _ in r}) > 1:
                del lad[key]
            else:
                lad[key] = sorted(((line, m) for line, _, m in r), key=lambda t: (t[0], t[1].id))
        return lad

    def sweep(self, ctx, loose, strict, cap_q):
        """Walk YES asks of `loose` against NO asks of `strict`; return (q, yes_limit, no_limit, net/contract)."""
        p = self.p
        ya = [(px, math.floor(sz * p.fill_frac)) for px, sz in ask_levels(ctx, loose, "Y") if p.min_px <= px <= 1 - p.min_px]
        na = [(px, math.floor(sz * p.fill_frac)) for px, sz in ask_levels(ctx, strict, "N") if p.min_px <= px <= 1 - p.min_px]
        i = j = 0
        q = 0
        spend = 0.0
        lim_y = lim_n = None
        ry = ya[0][1] if ya else 0
        rn = na[0][1] if na else 0
        while i < len(ya) and j < len(na) and q < cap_q:
            py, pn = ya[i][0], na[j][0]
            if 1.0 - ctx.cost_per(loose.id, py) - ctx.cost_per(strict.id, pn) < p.min_net:
                break
            take = min(ry, rn, cap_q - q)
            if take >= 1:
                q += take
                spend += take * (py + pn)
                lim_y, lim_n = py, pn
                ry -= take
                rn -= take
            if ry < 1:
                i += 1
                ry = ya[i][1] if i < len(ya) else 0
            if rn < 1:
                j += 1
                rn = na[j][1] if j < len(na) else 0
        if q < 1:
            return None
        fees = ctx.fee(loose.id, lim_y, q) + ctx.fee(strict.id, lim_n, q)
        net = (q - spend - fees) / q
        return (q, lim_y, lim_n, net) if net >= p.min_net else None

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        if lim.blocked:
            return
        cap_mkt = (lim.market_loss or 0.0) * p.limit_frac
        cap_subj = (lim.subject_loss or 0.0) * p.limit_frac
        last = ctx.memory.setdefault("last", {})
        for k in [k for k, ts in last.items() if ctx.now - ts > p.retry_s]:
            del last[k]
        exposure = {}
        for pos in ctx.positions.values():
            e = exposure.setdefault(pos.subj, [0.0, False])
            e[0] += pos.q * pos.avg
            e[1] = e[1] or (pos.mk is not None and pos.mk <= pos.avg - 0.10)
        near = []
        pairs = 0
        npos = len(ctx.positions)
        for key, rungs in sorted(self.collect(ctx).items()):
            tag = key[0] + "/" + key[1]
            best_loose = None                      # cheapest YES ask among looser rungs so far
            hit = None
            for line, m in rungs:
                if best_loose is not None and m.yb is not None:
                    gap = m.yb - best_loose.ya
                    if gap > -p.near_miss:
                        near.append((-gap, best_loose.id, m.id))
                    if gap > 0 and (hit is None or gap > hit[0]):
                        hit = (gap, best_loose, m)
                if m.ya is not None and (best_loose is None or m.ya < best_loose.ya):
                    best_loose = m
            if hit is None or tag in last or pairs >= p.max_pairs_per_tick:
                continue
            _, loose, strict = hit
            spent, adverse = exposure.get(ctx.subject(loose), [0.0, False])
            if adverse:
                continue
            unit = (loose.ya or 1.0) + (1.0 - (strict.yb or 0.0))
            cap_q = min(math.floor((min(p.ladder_usd, cap_subj) - spent) / unit), math.floor(cap_mkt / max(loose.ya or 1.0, 1.0 - (strict.yb or 0.0))),
                        math.floor(ctx.cash * 0.25 / unit))
            got = self.sweep(ctx, loose, strict, cap_q) if cap_q >= 1 else None
            if got is None:
                continue
            q, lim_y, lim_n, net = got
            # the broker rejects a NEW token once 60 positions are held: check before the first (NO) leg
            new_toks = sum(1 for tok in (strict.token("N"), loose.token("Y")) if ctx.pos(tok) <= 0)
            if npos + new_toks > p.max_positions:
                continue
            npos += new_toks
            fair = round((loose.ya + strict.yb) / 2.0, 4)
            ctx.buy(strict.token("N"), q, fair, limit=lim_n, tag="ladder sweep NO")
            ctx.buy(loose.token("Y"), q, fair, limit=lim_y, tag="ladder sweep YES")
            last[tag] = ctx.now
            pairs += 1
            ctx.log(f"{tag[2:]}: YES {loose.id[-8:]}<= {lim_y:.2f} + NO {strict.id[-8:]}<= {lim_n:.2f} x{q} net {net*100:.1f}c")
        near.sort()
        for _, a, b in near[:10]:
            ctx.watch(a, b)
    # EVOLVE-BLOCK-END
