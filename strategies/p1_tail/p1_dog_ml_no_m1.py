"""P1 Tail - LONGSHOT-007 (m1 of P1-02, parent strategies/p1_tail/p1_dog_ml_no.py, idea LONGSHOT-005):
pre-game maker NO on the big underdog of a college basketball moneyline.

m1 changes exactly one thing inside the EVOLVE-BLOCK: PARAMS["series"] is replaced by KXNCAAMBGAME (3 h) and
KXNCAAWBGAME (3 h); the parent P1-02 keeps KXNBAGAME/KXNFLGAME, so the two bots never quote the same game
and the college premium is tested on its own. KXNCAAFGAME was proposed (LONGSHOT-007) but dropped at the
seat: 0 quotable games on all 29 synced frames, which fails the idea's own seating precondition.
NCAA basketball and football are 72% of the games in
Moskowitz & Vasudevan, with a moneyline-underdog slope at least as steep as the NBA's (NCAAB -0.22, NCAAF
-0.26, NBA -0.19); the women's series is an extrapolation (no direct evidence). Same 2-way book, same
close = scheduled start + 48 h rules, so the timing code is unchanged. NHL, MLB, soccer (3-way: never add
a series with a tie leg; 1-leg partial events skip the pair-sum check), tennis, MMA/boxing stay out.
Men's and women's games can share a game code: they then share one subject, freeze and held-game set (only
supply is lost), and a 6-25c leg of a tie-free 2-way game is always the underdog, so a mixed pair is safe.
Kill (LONGSHOT-007): z < 0 after >=100 settled fills; pooled with the parent, z < 0 after >=200 settled
fills over >=60 games -> retire (the parent's NBA/NFL list is the fallback); cumulative net
P&L < -3% of the bot's capital; park if fewer than 15 games fill in the first 21 days.

Moneyline bettors overpay for big underdogs: in 36,609 NBA/NFL/NCAA games the biggest-underdog decile of
moneyline bets returned -22.6% against -1.5% for favourites, while spread bets on the same games showed no
such slope (Moskowitz & Vasudevan) - a preference for lottery-like payoffs, not an information gap. On Kalshi
the same flow arrives as takers lifting the underdog's YES ask (Becker: every contract under 20c did worse
than its price; sports maker-taker gap 2.23pp). We rest a post-only NO bid on the underdog leg only, joining
the existing NO-bid queue (never stepping in front), so we fill only when such a taker lifts the YES side.

Timing is the whole risk control:
  * the scheduled start is estimated from the expected expiration (exp - game length) and, on live sports
    markets whose close is set 48 h after the scheduled start, from close - 48 h (the earlier wins);
    a market without `exp` is never quoted (fail closed);
  * quotes go up at most `max_lead_h` before the start (P8's overround maker quotes these legs only further
    out, so the two queues do not meet) and come down `pull_min` before the start: injury/rest news and
    in-play flow are the informed period, and the book is left to them;
  * a 2c rise in the underdog's YES mid since we posted freezes that game for good (news, not lottery flow);
  * one game is one subject; the underdog leg is the only leg we ever hold, so the worst case is the NO
    cost; never added to after a fill (no averaging into a move); held to settlement (hours after the game).
Maker fees: the game series are charged conservatively by the fund (config fees.maker_series), so edge is
computed with ctx.fee on the actual order size and a 20-lot minimum keeps cent rounding from eating it.
"""
import math
import re

from engine.sdk import Strategy, kelly_binary

_CODE = re.compile(r"^\d{2}[A-Z]{3}\d{2}(?:\d{4})?[A-Z]{4,8}$")


def game_code(m):
    """The game code of a game event ticker ('<series>-<date><teams>'), or None (fail closed)."""
    ev = str(m.event or "")
    if ev.startswith("K:"):
        ev = ev[2:]
    parts = ev.split("-")
    if len(parts) < 2 or not _CODE.match(parts[1]):
        return None
    return parts[1]


class DogMoneylineNo(Strategy):
    NAME = "College hoops underdog ML NO"
    POD = "P1"
    CADENCE = "fast"
    THESIS = ("Moneyline takers overpay for big underdogs as lottery tickets: the biggest-underdog decile of NBA/NFL/"
              "NCAA moneylines returned -22.6% vs -1.5% on favourites with no such slope on spreads (Moskowitz & "
              "Vasudevan), and on Kalshi sub-20c contracts underperform their price. We rest post-only NO bids on the "
              "6-25c underdog leg of NCAA men's and women's basketball games (parent P1-02 keeps NBA/NFL), joining the "
              "queue, from ~26 h until 45 min before tip-off, pulling out before the informed injury/lineup and "
              "in-play period; the YES-lifting fan is our counterparty. Wrong if, after >=200 settled fills over >=60 "
              "games, z=(sum y - sum YES)/sqrt(sum y(1-y)) < 0 pooled with the parent, or z < 0 on this bot alone after "
              ">=100 settled fills (retire this mutant), or cumulative net P&L < -3% of the bot's capital, "
              "or fewer than 15 games fill in the first 21 days (capacity: park).")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": {"KXNCAAMBGAME": 3.0, "KXNCAAWBGAME": 3.0},      # exact series -> typical game length (h)
        "lo": 0.06, "hi": 0.25,
        "flb_m": 0.10, "haircut": 0.004, "min_edge": 0.004,
        "max_lead_h": 26.0, "pull_min": 45.0, "close_after_start_h": 48.0,
        "max_spread": 0.03, "sum_lo": 0.98, "sum_hi": 1.08,
        "min_qty": 20, "kelly": 0.25,
        "mkt_frac": 0.005, "subj_frac": 0.005,
        "fade_move": 0.02, "ttl": 4, "max_new": 8,
    }

    def start_of(self, m):
        glen = self.p.series.get(m.series)
        if glen is None or not m.exp:
            return None
        s = m.exp - glen * 3600.0
        if m.close and m.close - m.exp >= 86400.0:
            s = min(s, m.close - self.p.close_after_start_h * 3600.0)
        return s

    def on_tick(self, ctx):
        p, now, mem = self.p, ctx.now, ctx.memory
        frz = set(mem.get("frz") or [])
        at = mem.get("at") or {}
        games = {}
        for m in ctx.markets:
            if m.series in p.series and m.close:
                g = game_code(m)
                if g is not None:
                    games.setdefault(g, []).append(m)
        by_id = {m.id: (g, m) for g, ms in games.items() for m in ms}
        # ---- adverse move since we posted (or since a fill): freeze the game for good
        for mid, a in at.items():
            gm = by_id.get(mid)
            if gm is not None and gm[1].mid is not None and gm[1].mid - a >= p.fade_move:
                frz.add(gm[0])
        held_games = set()
        for tok, x in ctx.positions.items():
            gm = by_id.get(tok[:-2])
            if gm is not None and x.q > 0:
                held_games.add(gm[0])
        cands = {}
        for g in sorted(games):
            legs = sorted(games[g], key=lambda m: m.id)
            if g in frz or g in held_games or len(legs) > 2:
                continue
            if any(m.ya is None or m.yb is None for m in legs):
                continue
            if len(legs) == 2:
                s = legs[0].ya + legs[1].ya
                if not (p.sum_lo <= s <= p.sum_hi):
                    continue                                   # incoherent pair: stale or broken book
            dog = min(legs, key=lambda m: (m.ya, m.id))
            st = self.start_of(dog)
            if st is None:
                continue
            lead = st - now
            if not (p.pull_min * 60.0 <= lead <= p.max_lead_h * 3600.0):
                continue
            if dog.ya - dog.yb > p.max_spread:
                continue
            y = dog.ya
            if not (p.lo <= y <= p.hi):
                continue
            L = round(1.0 - y, 4)                             # join the best NO bid (= 1 - YES ask)
            fair = y * (1.0 - p.flb_m)                        # P(YES) after the longshot premium
            fee_pc = ctx.fee(dog.id, L, p.min_qty, maker=True) / p.min_qty
            edge = (1.0 - fair) - L - fee_pc - p.haircut
            if edge >= p.min_edge:
                cands[dog.token("N")] = (edge, dog, L, fair, g)
        # ---- keep unchanged quotes (queue priority), cancel the rest (pull window, price moved, frozen)
        live = set()
        for o in ctx.resting:
            if o.side != "buy" or o.inst[:-2] not in by_id:
                continue
            c = cands.get(o.inst)
            if c is None or abs(c[2] - o.limit) > 1e-6:
                ctx.cancel(o.id)
            else:
                live.add(o.inst)
        eq = max(0.0, ctx.equity)
        cap_m = min(ctx.limits.market_loss or 0.0, p.mkt_frac * eq)
        cap_s = min(ctx.limits.subject_loss or 0.0, p.subj_frac * eq)
        cap = min(cap_m, cap_s)
        ranked = sorted(cands.items(), key=lambda kv: (-kv[1][0], kv[0]))
        ctx.watch(*[c[1].id for _, c in ranked[:20]])
        n = 0
        for tok, (edge, m, L, fair, g) in ranked:
            if tok in live or n >= p.max_new or ctx.limits.blocked:
                continue
            per = L + ctx.fee(m.id, L, 100, maker=True) / 100.0
            k = kelly_binary(1.0 - fair, per) * p.kelly * eq / per
            q = math.floor(min(cap / per, k, ctx.cash / per))
            if q < p.min_qty:
                continue
            if (1.0 - fair) - L - ctx.fee(m.id, L, q, maker=True) / q - p.haircut < p.min_edge:
                continue                                        # fee on the actual size
            ctx.buy(tok, q, fair, limit=L, post_only=True, ttl=p.ttl, tag=f"dog ML NO {g}")
            if m.id not in at:
                at[m.id] = m.mid
            n += 1
        mem["at"] = {k: v for k, v in at.items() if k in by_id}
        mem["frz"] = sorted(g for g in frz if g in games)
    # EVOLVE-BLOCK-END
