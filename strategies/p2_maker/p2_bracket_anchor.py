"""P2 Maker / CRYPTOVOL-001 (maker leg + lock): quote thin crypto range brackets at the fair their own
threshold siblings imply, and take the three-leg lock when the books cross.

Idea: research/ideas/CRYPTOVOL-001.md. A KXBTC bracket [k, k+w] and the two KXBTCD thresholds of the same
close are one random variable: 1{k <= S <= k+w} = 1{S > k-} - 1{S > k+w}. The threshold ladder is deep and
actively made, the bracket book is thin, so the bracket's fair is mid(T_low) - mid(T_high): Kalshi's own deeper
book, not an outside model. Same for KXETH vs KXETHD. Both are free of maker fees on the July 2026 schedule.

Maker leg: post-only bracket bid at floor(fair - 1c) and ask at ceil(fair + 1c), only when that sits inside the
bracket's own spread and the sibling thresholds are tight (<= 3c) and deep (>= 50 at the touch).
Lock (taker): buy bracket YES + high-threshold YES + low-threshold NO when b_L - a_H - a_B clears all three taker
fees plus a margin (payout exactly 1 in every state), or the mirror lock (payout exactly 2). The risk gate sees
one subject (U:<und>@<close>) and computes the exact worst case across all strikes.

Guards: a spot jump (Coinbase, when the feed is there) of 0.3%+ between ticks pulls every quote on that
underlying for two ticks, the moment a pickoff is most likely; a 3c move of a bracket's sibling fair pulls that
bracket for a tick; 1c fade on a swept side; no quotes in the last 20 minutes (settlement averaging window).
"""
import bisect
import math

from engine.sdk import Strategy, worst_loss

PAIRS = {"KXBTC": ("KXBTCD", "coinbase_btc", "deribit_dvol_btc"), "KXETH": ("KXETHD", "coinbase_eth", "deribit_dvol_eth")}
YEAR_S = 365.0 * 86400.0


def spot_of(ctx, key):
    try:
        v = float((((ctx.ext.get(key) or {}).get("data") or {}).get("price")))
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def dvol_of(ctx, key):
    """Deribit DVOL as an annualised fraction, or None."""
    try:
        v = float((((ctx.ext.get(key) or {}).get("data") or {}).get("result") or {}).get("index_price"))
    except (TypeError, ValueError):
        return None
    return v / 100.0 if v > 0 else None


def tight(m, max_spread, min_size):
    return (m.yb is not None and m.ya is not None and m.ya - m.yb <= max_spread + 1e-9
            and (m.ybs or 0) >= min_size and (m.yas or 0) >= min_size)


class BracketSiblingAnchor(Strategy):
    NAME = "Bracket sibling-anchor maker"
    POD = "P2"
    CADENCE = "fast"
    THESIS = ("Crypto liquidity concentrates on the threshold ladder (KXBTCD/KXETHD); the matching range brackets "
              "(KXBTC/KXETH) are thin and quoted wide. A bracket equals the difference of two thresholds of the same "
              "close, so we quote it post-only around that sibling-implied mid and take the three-leg lock when books "
              "cross; the other side is retail range takers and stale bracket orders. Wrong if, after 400 maker fills "
              "or 14 days, the mean signed edge against the sibling mid 5 minutes after fill is below +0.3c per "
              "contract, or net P&L at settlement is negative.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "brackets": ["KXBTC", "KXETH"],
        "offset": 0.01,
        "min_net": 0.005,
        "sib_spread": 0.03,
        "sib_size": 50,
        "near_widths": 3,
        "min_minutes": 20,
        "max_hours": 30,
        "max_quotes": 8,
        "size": 40,
        "jump_sigmas": 3.0,
        "default_vol": 0.6,
        "jump_ticks": 2,
        "sib_move": 0.03,
        "fade": 0.01,
        "fade_ticks": 3,
        "lock_margin": 0.01,
        "lock_max": 50,
        "max_locks": 2,
        "max_positions": 45,
        "subj_frac": 0.015,
        "mkt_frac": 0.005,
        "ttl": 10,
    }

    def siblings(self, ctx):
        """{(threshold series, close): (sorted floors, markets)} for 'above' thresholds."""
        out = {}
        for ser, _, _ in PAIRS.values():
            for m in ctx.series(ser):
                s = m.strike or {}
                if m.series != ser or s.get("type") not in ("greater", "greater_or_equal") or s.get("floor") is None:
                    continue
                out.setdefault((ser, m.close), []).append((float(s["floor"]), m.id, m))
        return {k: ([x[0] for x in sorted(v)], [x[2] for x in sorted(v)]) for k, v in out.items()}

    def match(self, ladder, x, tol):
        xs, ms = ladder
        i = bisect.bisect_left(xs, x - tol)
        if i < len(xs) and abs(xs[i] - x) <= tol:
            return ms[i]
        return None

    def on_tick(self, ctx):
        p, now, tick = self.p, ctx.now, ctx.tick
        mem = ctx.memory
        hold = {k: v for k, v in (mem.get("hold") or {}).items() if v > tick}
        fade = {k: v for k, v in (mem.get("fade") or {}).items() if v > tick}
        spots_prev, sib_prev, shown = mem.get("spot") or {}, mem.get("sib") or {}, mem.get("shown") or {}
        for mid in sorted(shown):
            b, a = shown[mid]
            for pr in ctx.trades(mid):
                if pr.get("side") == "no" and b is not None and pr["yp"] <= b + 1e-9:
                    fade[mid + "|b"] = tick + p.fade_ticks
                elif pr.get("side") == "yes" and a is not None and pr["yp"] >= a - 1e-9:
                    fade[mid + "|a"] = tick + p.fade_ticks

        spots = {}
        for ser in p.brackets:
            if ser not in PAIRS:
                continue
            s = spot_of(ctx, PAIRS[ser][1])
            if s is None:
                continue
            spots[ser] = [s, now]
            old = spots_prev.get(ser)
            if old and old[0] > 0 and now > old[1]:
                vol = dvol_of(ctx, PAIRS[ser][2]) or p.default_vol
                if abs(math.log(s / old[0])) > p.jump_sigmas * vol * math.sqrt((now - old[1]) / YEAR_S):
                    hold[ser] = tick + p.jump_ticks

        ladders = self.siblings(ctx)
        cands, takes, sib_now = [], [], {}
        for m in ctx.series(*p.brackets):
            ser = m.series
            st = m.strike or {}
            if ser not in PAIRS or st.get("type") != "between" or st.get("floor") is None or st.get("cap") is None:
                continue
            if m.close is None or not (p.min_minutes * 60.0 <= m.close - now <= p.max_hours * 3600.0):
                continue
            if m.yb is None or m.ya is None:
                continue
            lad = ladders.get((PAIRS[ser][0], m.close))
            if lad is None:
                continue
            lo_x, hi_x = float(st["floor"]), float(st["cap"])
            tol = max(0.02, 0.005 * (hi_x - lo_x))
            low, high = self.match(lad, lo_x, tol), self.match(lad, hi_x, tol)
            if low is None or high is None or low.yb is None or low.ya is None or high.yb is None or high.ya is None:
                continue
            fair = min(0.99, max(0.01, (low.yb + low.ya) / 2.0 - (high.yb + high.ya) / 2.0))
            sib_now[m.id] = round(fair, 4)
            if len(takes) < 3 * p.max_locks and len(ctx.positions) <= p.max_positions:
                self.lock(ctx, m, low, high, fair, takes)
            if ser in hold or (m.fee or [0, 0, 0])[2] or not (tight(low, p.sib_spread, p.sib_size)
                                                                and tight(high, p.sib_spread, p.sib_size)):
                continue
            if m.id in sib_prev and abs(fair - sib_prev[m.id]) >= p.sib_move:
                continue
            spot = (spots.get(ser) or [None])[0]
            width = hi_x - lo_x
            if spot is not None and abs((lo_x + hi_x) / 2.0 - spot) > p.near_widths * width:
                continue
            if spot is None and fair < 0.05:
                continue
            cands.append((-fair if spot is None else abs((lo_x + hi_x) / 2.0 - spot), m.id, m, fair))
        cands.sort(key=lambda c: (c[0], c[1]))

        want, shown_now, legs_by = [], {}, {}
        for _, _, m, fair in cands[: p.max_quotes]:
            tk = m.tick or 0.01
            bid = round(math.floor((fair - p.offset - (p.fade if (m.id + "|b") in fade else 0.0)) / tk + 1e-9) * tk, 4)
            ask = round(math.ceil((fair + p.offset + (p.fade if (m.id + "|a") in fade else 0.0)) / tk - 1e-9) * tk, 4)
            bid = bid if (m.yb - 1e-9 <= bid < m.ya - 1e-9 and bid > 0) else None
            ask = ask if (m.yb + 1e-9 < ask <= m.ya + 1e-9 and ask < 1) else None
            subj = ctx.subject(m)
            legs = legs_by.setdefault(subj, [(z.mm, t[-1], z.q, z.q * z.avg + (z.fee or 0.0))
                                             for t, z in sorted(ctx.positions.items()) if z.subj == subj])
            cap_s = min(p.subj_frac * ctx.equity, 1e9 if ctx.limits.subject_loss is None else ctx.limits.subject_loss)
            cap_m = min(p.mkt_frac * ctx.equity, 1e9 if ctx.limits.market_loss is None else ctx.limits.market_loss)
            for px, buy_tok, held_tok in ((bid, m.token("Y"), m.token("N")), (ask, m.token("N"), m.token("Y"))):
                if px is None:
                    continue
                held = ctx.pos(held_tok)
                if held >= 1:
                    want.append((held_tok, "sell", round(1.0 - px, 4) if held_tok.endswith(":N") else px,
                                 int(min(held, p.size)), fair))
                    continue
                bp = px if buy_tok.endswith(":Y") else round(1.0 - px, 4)
                fs = fair if buy_tok.endswith(":Y") else 1.0 - fair
                cost = ctx.cost_per(m.id, bp, maker=True)
                if fs - cost < p.min_net:
                    continue
                q = int(min(p.size, (cap_s - worst_loss(legs)) / cost,
                            (cap_m - worst_loss([l for l in legs if l[0]["id"] == m.id])) / cost))
                if q >= 1:
                    legs.append(({"id": m.id, "event": m.event, "strike": m.strike}, buy_tok[-1], q, q * cost))
                    want.append((buy_tok, "buy", bp, q, fair))
            shown_now[m.id] = [bid, ask]

        keep = {(w[0], w[1]): w for w in want}
        for o in ctx.resting:
            w = keep.get((o.inst, o.side))
            if w is not None and abs(o.limit - w[2]) < 1e-9 and o.qty <= w[3]:
                keep.pop((o.inst, o.side))
            else:
                ctx.cancel(o.id)
        for tok, q, f, px in takes:
            ctx.buy(tok, q, f, limit=px, tag="bracket-lock")
        for key in sorted(keep):
            tok, side, px, q, f = keep[key]
            if side == "buy":
                ctx.buy(tok, q, f, limit=px, post_only=True, ttl=p.ttl, tag="bracket-mm")
            else:
                ctx.sell(tok, q, limit=px, post_only=True, ttl=p.ttl, tag="bracket-inv", fair=f)
        ctx.watch(*sorted(shown_now))
        mem.update(hold=hold, fade=fade, spot=spots, sib={k: v for k, v in sib_now.items() if k in shown_now or k in shown},
                   shown=shown_now)
        if want or takes:
            ctx.log(f"{len(shown_now)} brackets quoted, {len(takes) // 3} locks, holds {sorted(hold)}")

    def fits(self, ctx, legs, q):
        """Every leg of a lock must fit its own market cap, or a trimmed leg would leave the others naked."""
        cap_m = min(self.p.mkt_frac * ctx.equity, 1e9 if ctx.limits.market_loss is None else ctx.limits.market_loss)
        held = {}
        for t, z in ctx.positions.items():
            held.setdefault(z.mm["id"], []).append((z.mm, t[-1], z.q, z.q * z.avg + (z.fee or 0.0)))
        for tok, px, _, m in legs:
            leg = ({"id": m.id, "event": m.event, "strike": m.strike}, tok[-1], q, q * px + ctx.fee(m.id, px, q))
            if worst_loss(held.get(m.id, []) + [leg]) > cap_m:
                return False
        return True

    def lock(self, ctx, b, low, high, fair, takes):
        """Three-leg payoff identity; fire only when it clears every taker fee plus a margin."""
        p = self.p
        if b.ya is not None and low.yb is not None and high.ya is not None:
            q = int(min(p.lock_max, 0.5 * (b.yas or 0), 0.5 * (high.yas or 0), 0.5 * (low.ybs or 0)))
            if q >= 1:
                legs = ((b.token("Y"), b.ya, fair, b), (high.token("Y"), high.ya, (high.yb + high.ya) / 2.0, high),
                        (low.token("N"), round(1.0 - low.yb, 4), (low.yb + low.ya) / 2.0, low))
                cost = sum(px + ctx.fee(m.id, px, q) / q for _, px, _, m in legs)
                if 1.0 - cost >= p.lock_margin and self.fits(ctx, legs, q):
                    takes.extend((tok, q, f, px) for tok, px, f, _ in legs)
                    return
        if b.yb is not None and low.ya is not None and high.yb is not None:
            q = int(min(p.lock_max, 0.5 * (b.ybs or 0), 0.5 * (low.yas or 0), 0.5 * (high.ybs or 0)))
            if q >= 1:
                legs = ((b.token("N"), round(1.0 - b.yb, 4), fair, b), (low.token("Y"), low.ya, (low.yb + low.ya) / 2.0, low),
                        (high.token("N"), round(1.0 - high.yb, 4), (high.yb + high.ya) / 2.0, high))
                cost = sum(px + ctx.fee(m.id, px, q) / q for _, px, _, m in legs)
                if 2.0 - cost >= p.lock_margin and self.fits(ctx, legs, q):
                    takes.extend((tok, q, f, px) for tok, px, f, _ in legs)
    # EVOLVE-BLOCK-END
