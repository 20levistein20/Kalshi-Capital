"""P2 Maker / MAKER-001 (women's series): pre-tip post-only quotes on women's college basketball game winners.

Declared fork of P2's own benched p2_cbb_pregame_maker (same quoting design). That bot was killed because
KXNCAAMBGAME / KXNBAGAME / KXNHLGAME charge makers. KXNCAAWBGAME does not: the engine's series cache and
every snapshot carry fee [k, mult, 0] for it, which is P2's mandate (liquidity on series with no maker fee).

Idea: a game-winner event lists one market per team; YES_A + YES_B = 1 at settlement, so the game has one
price that both books quote. Fair for team A is the no-vig two-leg value
    fair_A = (mid_A + (1 - mid_B)) / 2,      fair_B = 1 - fair_A,
i.e. each book's own mid averaged with the price the OTHER team's book implies, which strips the overround
symmetrically. Mids, not microprices: one-sided LP walls (100k+ lots) drag a microprice to the far touch.
If the two legs disagree by more than pair_tol the event is skipped (one book is stale or being swept).
Retail takers who want a team now pay the spread; we rest post-only bids and asks at the touch or 1c
outside fair, only before tip-off, and only where the engine's maker fee is zero.

Fee gate (runtime, every market every tick): quote only if m.fee[2] == 0 AND ctx.fee(id, 0.50, 100,
maker=True) == 0 (a missing fee record counts as charged).

Reveal time (the outcome starts to become known at tip-off; in-play quotes are free options):

| series        | reveal time (scheduled tip-off)                       | last moment a quote can rest           |
|---------------|-------------------------------------------------------|----------------------------------------|
| KXNCAAWBGAME  | PRIMARY: tip = close - 48 h, from Kalshi's own rules  | cutoff = min(12:00 ET on the ticker's  |
|               | ("If the game is postponed but begins within 48 hours | game date, tip - 60 min). An order is  |
|               | of its originally scheduled start time, the market    | posted with ttl = k slow ticks only if |
|               | will remain open"; close = scheduled start + 48 h).   | it is k*30 min + 1 min or more before  |
|               | CHECK ONLY: exp - 3 h must agree with the primary     | the cutoff (k <= 2), so every order    |
|               | within 15 min, else the event is SKIPPED. exp is      | lapses by the cutoff even if the bot   |
|               | never a substitute and never enters a min/max. Both   | never runs again. Nothing is posted    |
|               | legs must give the same tip, and tip must fall        | after cutoff - 31 min; each run cancels|
|               | 08:00-28:00 ET of the ticker's game date. Any field   | everything outside the window.         |
|               | missing or inconsistent: no quotes.                   |                                        |

Rules text read live (all markets checked): "If <team> wins the <A> vs <B> women's college basketball game
originally scheduled for <date>, then the market resolves to Yes." and "If the game is postponed but begins
within 48 hours of its originally scheduled start time, the market will remain open ... If the game is
cancelled or not started within 48 hours of its originally scheduled start, both markets will resolve to a
fair price." On every market in the snapshots close - exp = 45 h, so the check passes with zero slack.

Quoting: an event needs exactly two markets, both two-sided, fair within band. Per market: bid at
min(best bid, fair - 1c), ask (a NO bid at 1 - ask) at max(best ask, fair + 1c); never cross or lock; only
if the spread is >= 2c and our level's displayed queue is <= 300 (depth must be fetched). 25 per side.
Held inventory is unwound first (sell held YES at the ask, held NO at 1 - bid). Inventory per game (one
subject): |net exposure to team A| <= 100, counting every resting order as filled; 1c skew against it
above 50. Not before cutoff - 36 h. If > 70% of in-window books are 1c wide (>= 6 books), no quotes until
the next ET midnight.

Adverse-selection guards, all in seconds of ctx.now (ctx.tick is the 30-min slow counter): a print at or
through our level fades that side 1c for 10 min; a mid move >= 3c between consecutive observations, or two
of our fills on the same team within 10 min, pulls the whole event for 30 min.

Kill condition (pre-declared): after >= 2,000 filled contracts or 14 days, whichever first, kill if the
mean signed 30-min markout is < -0.25c per contract; kill at any time if net P&L (settled plus inventory at
the bid) < -$300; on day 21 kill if net P&L <= 0.
"""
import math
import re
from datetime import datetime, timezone

from engine.sdk import Strategy, worst_loss

MON = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
DAY = re.compile(r"^(\d{2})(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{2})")


def game_day(event):
    """(y, m, d) from the event ticker's second segment, or None."""
    parts = str(event or "").split(":", 1)[-1].split("-")
    if len(parts) < 2:
        return None
    g = DAY.match(parts[1])
    if g is None:
        return None
    y, mo, d = 2000 + int(g.group(1)), MON.index(g.group(2)) + 1, int(g.group(3))
    try:
        datetime(y, mo, d, tzinfo=timezone.utc)
    except ValueError:
        return None
    return y, mo, d


def nth_sunday(y, mo, n):
    first = datetime(y, mo, 1, tzinfo=timezone.utc)
    return 1 + (6 - first.weekday()) % 7 + 7 * (n - 1)


def et_offset_h(y, mo, d):
    """Hours behind UTC in US Eastern time on that calendar day (EDT 2nd Sun Mar - 1st Sun Nov)."""
    return 4 if (3, nth_sunday(y, 3, 2)) <= (mo, d) < (11, nth_sunday(y, 11, 1)) else 5


def et_ts(day, hours):
    """Unix time of `hours` after 00:00 ET on day (hours may exceed 24)."""
    y, mo, d = day
    return datetime(y, mo, d, tzinfo=timezone.utc).timestamp() + (hours + et_offset_h(y, mo, d)) * 3600.0


def scheduled_tip(ms, close_after_tip_h, exp_after_tip_h, tol_s):
    """(tip, branch) for one game's markets. branch is 'primary', 'skipped-missing' or 'skipped-disagree'.

    PRIMARY, and the only source of the tip: close - close_after_tip_h (Kalshi's 48 h postponement clause
    puts close exactly 48 h after the originally scheduled start). The exp branch is a CONSISTENCY CHECK
    ONLY: when exp - exp_after_tip_h differs from the primary by more than tol_s the event is skipped. It is
    never used as a fallback and never enters a min() or max() with the primary (LESSONS P6-05). A missing
    close or exp skips the event: without the check we cannot tell the series still follows the clause."""
    tip = None
    for m in ms:
        if not m.close or not m.exp:
            return None, "skipped-missing"
        primary = m.close - close_after_tip_h * 3600.0
        check = m.exp - exp_after_tip_h * 3600.0
        if abs(primary - check) > tol_s:
            return None, "skipped-disagree"
        if tip is None:
            tip = primary
        elif abs(primary - tip) > tol_s:          # the two legs must name the same scheduled start
            return None, "skipped-disagree"
    if tip is None:
        return None, "skipped-missing"
    return tip, "primary"


def pair_fair(a, b):
    """(fair_A, |mid_A - (1 - mid_B)|): the no-vig two-leg value of the game for team A."""
    mid_a, mid_b = (a.yb + a.ya) / 2.0, (b.yb + b.ya) / 2.0
    return (mid_a + 1.0 - mid_b) / 2.0, abs(mid_a - (1.0 - mid_b))


def level_queue(levels, px):
    """Displayed size at px in a best-first bid ladder; 0 for an empty level inside the shown depth;
    None when px lies beyond the shown depth (unknown)."""
    if not levels:
        return None
    for lp, sz in levels:
        if lp is not None and abs(lp - px) < 1e-6:
            return float(sz or 0.0)
    if px > levels[0][0] + 1e-9 or px > levels[-1][0] + 1e-9:
        return 0.0
    return None


class WcbbPregameMaker(Strategy):
    NAME = "WCBB pre-tip game-winner maker"
    POD = "P2"
    CADENCE = "fast"
    THESIS = ("Recreational takers in women's college basketball game-winner markets pay a 1-3c spread for "
              "immediate team exposure, and KXNCAAWBGAME charges makers no fee. The two team markets of a game "
              "are complements, so the no-vig two-leg mid gives a model-free fair. We rest post-only quotes at "
              "the touch only before the scheduled tip (close - 48 h per Kalshi's postponement clause; pulled by "
              "12:00 ET or tip - 60 min, whichever is first) and earn the half-spread. Wrong if, after 2,000 "
              "filled contracts or 14 days, the mean signed 30-min markout is below -0.25c per contract, or net "
              "P&L falls below -$300, or net P&L is <= 0 on day 21.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXNCAAWBGAME"],
        "close_after_tip_h": 48.0,
        "exp_after_tip_h": 3.0,
        "tip_tol_s": 900,
        "tip_window_et_h": [8.0, 28.0],
        "noon_et_h": 12.0,
        "pre_tip_s": 3600,
        "ttl_s": 1800,
        "ttl_pad_s": 60,
        "lead_s": 129600,
        "edge": 0.01,
        "pair_tol": 0.02,
        "min_spread": 0.02,
        "max_queue": 300,
        "band": [0.05, 0.95],
        "size": 25,
        "inv_cap": 100,
        "skew_at": 50,
        "skew": 0.01,
        "fade": 0.01,
        "fade_s": 600,
        "jump": 0.03,
        "pull_s": 1800,
        "fill_n": 2,
        "fill_window_s": 600,
        "tight_share": 0.7,
        "tight_min_books": 6,
        "max_events": 6,
        "mkt_frac": 0.005,
        "subj_frac": 0.015,
        "min_net": 0.005,
        "ttl_max": 2,
    }

    def maker_free(self, ctx, m):
        """The engine's own maker fee on this market is zero (missing fee record = charged)."""
        f = m.fee
        if not f or len(f) < 3 or f[2]:
            return False
        return ctx.fee(m.id, 0.5, 100, maker=True) <= 0.0

    def schedule(self, ms):
        """(tip, cutoff, branch); tip and cutoff are None unless branch == 'primary'.

        tip comes only from scheduled_tip's primary branch (close - 48 h). The cutoff is the earlier of two
        POLICY stops (12:00 ET on game day, tip - 60 min) applied to that one tip; it is not a min over
        competing estimates of the tip."""
        p = self.p
        day = game_day(ms[0].event)
        if day is None or any(game_day(m.event) != day for m in ms):
            return None, None, "skipped-missing"
        tip, branch = scheduled_tip(ms, p.close_after_tip_h, p.exp_after_tip_h, p.tip_tol_s)
        if tip is None:
            return None, None, branch
        if not (et_ts(day, p.tip_window_et_h[0]) <= tip <= et_ts(day, p.tip_window_et_h[1])):
            return None, None, "skipped-date"
        return tip, min(et_ts(day, p.noon_et_h), tip - p.pre_tip_s), branch

    def on_tick(self, ctx):
        p, now, mem = self.p, ctx.now, ctx.memory
        guard = p.ttl_s + p.ttl_pad_s          # an order with ttl k lives at most k * ttl_s (slow ticks)
        pulled = {k: v for k, v in (mem.get("pulled") or {}).items() if v > now}
        fade = {k: v for k, v in (mem.get("fade") or {}).items() if v > now}
        fills = {k: [t for t in v if t > now - p.fill_window_s] for k, v in (mem.get("fills") or {}).items()}
        pairs = mem.get("pairs") or {}
        scope = set(p.series)

        # our own fills, from position changes: which team each one added exposure to
        last, held = mem.get("held") or {}, {}
        for tok, pz in sorted(ctx.positions.items()):
            mm = pz.mm or {}
            if mm.get("series") in scope and mm.get("event"):
                held[tok] = [pz.q, mm["event"]]
        for tok in sorted(set(held) | set(last)):
            q0, ev = (last.get(tok) or [0.0, None])
            q1 = (held.get(tok) or [0.0, ev])[0]
            ev = ev or (held.get(tok) or [0.0, None])[1]
            if ev is None or abs(q1 - q0) < 1:
                continue
            mid, side = tok[:-2], tok[-1]
            gained_yes = (side == "Y") == (q1 > q0)
            pair = pairs.get(ev) or []
            team = mid if gained_yes else next((x for x in pair if x != mid), "not-" + mid)
            key = ev + "|" + team
            fills.setdefault(key, []).append(now)
            if len(fills[key]) >= p.fill_n:
                pulled[ev] = now + p.pull_s
                ctx.log(f"{ev}: {len(fills[key])} fills on one team: pulled")

        # prints at or through our posted levels fade that side
        for mid, (lo, hi) in sorted((mem.get("posted") or {}).items()):
            for pr in ctx.trades(mid):
                yp = pr.get("yp")
                if yp is None:
                    continue
                if pr.get("side") == "no" and lo is not None and yp <= lo + 1e-9:
                    fade[mid + "|b"] = now + p.fade_s
                elif pr.get("side") == "yes" and hi is not None and yp >= hi - 1e-9:
                    fade[mid + "|a"] = now + p.fade_s

        # fee gate (exact series match: ctx.series() matches by prefix), then events inside their window
        events, gated = {}, {}
        for m in ctx.markets:
            if m.series not in scope:
                continue
            if not self.maker_free(ctx, m):
                gated[m.series] = gated.get(m.series, 0) + 1
                continue
            events.setdefault(m.event, []).append(m)
        if gated:
            ctx.log("fee gate excluded " + ", ".join(f"{s} {n}" for s, n in sorted(gated.items())))
        window, mids_prev, mids_now, skipped = [], mem.get("mids") or {}, {}, {}
        for ev in sorted(events):
            ms = sorted(events[ev], key=lambda m: m.id)
            if len(ms) != 2 or any(m.status not in (None, "active") for m in ms):
                continue
            tip, cutoff, branch = self.schedule(ms)
            if tip is None:
                skipped[branch] = skipped.get(branch, 0) + 1
                continue
            if not (cutoff - p.lead_s <= now < cutoff - guard):
                continue
            if any(m.yb is None or m.ya is None for m in ms):
                continue
            for m in ms:
                mids_now[m.id] = round((m.yb + m.ya) / 2.0, 4)
                prev = mids_prev.get(m.id)
                if prev is not None and abs(mids_now[m.id] - prev) >= p.jump - 1e-9:
                    pulled[ev] = now + p.pull_s
                    ctx.log(f"{ev}: mid moved {mids_now[m.id] - prev:+.3f}: pulled")
            window.append((ev, ms, int(min(p.ttl_max, (cutoff - now - p.ttl_pad_s) // p.ttl_s))))
        if skipped:
            ctx.log("tip not pinned: " + ", ".join(f"{k} {n}" for k, n in sorted(skipped.items())))

        books = [m for _, ms, _ in window for m in ms]
        tight = sum(1 for m in books if m.ya - m.yb <= 0.01 + 1e-9)
        quiet = mem.get("quiet") or 0
        if len(books) >= p.tight_min_books and tight > p.tight_share * len(books):
            y, mo, d = datetime.fromtimestamp(now, timezone.utc).timetuple()[:3]
            off = et_offset_h(y, mo, d) * 3600.0
            quiet = (math.floor((now - off) / 86400.0) + 1) * 86400.0 + off
            ctx.log(f"{tight}/{len(books)} books 1c wide: no quotes until next ET midnight")
        window.sort(key=lambda x: (-sum(m.ya - m.yb for m in x[1]), x[0]))
        ctx.watch(*[m.id for _, ms, _ in window[:10] for m in ms])
        live = [] if now < quiet else [x for x in window if x[0] not in pulled][: p.max_events]
        posted, orders = self.quote(ctx, live, fade)
        self.place(ctx, orders)
        pairs = {ev: [m.id for m in ms] for ev, ms, _ in window}
        pairs.update({ev: pr for ev, pr in (mem.get("pairs") or {}).items()
                      if ev not in pairs and any(v[1] == ev for v in held.values())})
        mem.update(pulled=pulled, fade=fade, fills={k: v for k, v in fills.items() if v}, held=held,
                   posted=posted, mids=mids_now, pairs=pairs, quiet=quiet)
        if posted:
            ctx.log(f"{len(live)} games, {len(posted)} markets quoted, {len(orders)} orders wanted")

    def quote(self, ctx, live, fade):
        p = self.p
        lim_s = ctx.limits.subject_loss if ctx.limits.subject_loss is not None else 1e9
        lim_m = ctx.limits.market_loss if ctx.limits.market_loss is not None else 1e9
        cap_s, cap_m = min(p.subj_frac * ctx.equity, lim_s), min(p.mkt_frac * ctx.equity, lim_m)
        posted, orders = {}, {}
        for ev, (a, b), ttl in live:
            if ctx.limits.blocked or not (a.lv and b.lv):
                continue
            fa, gap = pair_fair(a, b)
            if gap > p.pair_tol + 1e-9 or not (p.band[0] <= fa <= p.band[1]):
                continue
            q = {m.id: (ctx.pos(m.token("Y")), ctx.pos(m.token("N"))) for m in (a, b)}
            net = q[a.id][0] - q[a.id][1] - q[b.id][0] + q[b.id][1]      # exposure to team A
            legs = [(z.mm, t[-1], z.q, z.q * z.avg + (z.fee or 0.0))
                    for t, z in sorted(ctx.positions.items()) if (z.mm or {}).get("event") == ev]
            room_a, room_b = p.inv_cap - net, p.inv_cap + net                 # more A / more B allowed
            shift = -p.skew if net > p.skew_at else (p.skew if net < -p.skew_at else 0.0)
            for m, fair, sgn in ((a, fa, 1.0), (b, 1.0 - fa, -1.0)):
                tk = m.tick or 0.01
                if m.ya - m.yb < p.min_spread - 1e-9:
                    continue
                f = fair + sgn * shift
                bid = min(m.yb, f - p.edge) - (p.fade if (m.id + "|b") in fade else 0.0)
                ask = max(m.ya, f + p.edge) + (p.fade if (m.id + "|a") in fade else 0.0)
                bid = round(min(math.floor(bid / tk + 1e-9) * tk, m.ya - tk), 4)
                ask = round(max(math.ceil(ask / tk - 1e-9) * tk, m.yb + tk), 4)
                lv = m.lv
                yl, nl = q[m.id]
                qb = level_queue(lv.get("yes"), bid)
                qa = level_queue(lv.get("no"), round(1.0 - ask, 4))
                ok_b = 0 < bid < 1 and qb is not None and qb <= p.max_queue
                ok_a = 0 < ask < 1 and qa is not None and qa <= p.max_queue
                if ok_b:                                  # bid: unwind NO, else buy YES (adds exposure to m)
                    if nl >= 1:
                        orders[("sell", m.token("N"))] = (round(1.0 - bid, 4), int(min(nl, p.size)), fair, ttl)
                    else:
                        want = min(p.size, room_a if sgn > 0 else room_b)
                        n = self.room(ctx, m, legs, "Y", bid, fair, want, cap_s, cap_m)
                        if n:
                            orders[("buy", m.token("Y"))] = (bid, n, fair, ttl)
                            room_a, room_b = (room_a - n, room_b) if sgn > 0 else (room_a, room_b - n)
                if ok_a:                                  # ask: unwind YES, else buy NO at 1 - ask
                    if yl >= 1:
                        orders[("sell", m.token("Y"))] = (ask, int(min(yl, p.size)), fair, ttl)
                    else:
                        want = min(p.size, room_b if sgn > 0 else room_a)
                        n = self.room(ctx, m, legs, "N", round(1.0 - ask, 4), 1.0 - fair, want, cap_s, cap_m)
                        if n:
                            orders[("buy", m.token("N"))] = (round(1.0 - ask, 4), n, fair, ttl)
                            room_a, room_b = (room_a, room_b - n) if sgn > 0 else (room_a - n, room_b)
                if ok_b or ok_a:
                    posted[m.id] = [bid if ok_b else None, ask if ok_a else None]
        return posted, orders

    def room(self, ctx, m, legs, side, px, fair_side, want, cap_s, cap_m):
        """Contracts that fit the game (subject) and market caps, if the edge clears the maker fee."""
        if want < 1:
            return 0
        cost = ctx.cost_per(m.id, px, maker=True)
        if fair_side - cost < self.p.min_net:
            return 0
        n = int(min(want, (cap_s - worst_loss(legs)) / max(cost, 0.01),
                    (cap_m - worst_loss([g for g in legs if (g[0] or {}).get("id") == m.id])) / max(cost, 0.01)))
        if n < 1:
            return 0
        legs.append(({"id": m.id, "event": m.event, "series": m.series, "mx": m.mx, "close": m.close},
                     side, n, n * cost))
        return n

    def place(self, ctx, orders):
        """Keep resting orders that match exactly; cancel everything else (incl. events out of window)."""
        for o in ctx.resting:
            w = orders.get((o.side, o.inst))
            if w is not None and abs(o.limit - w[0]) < 1e-9 and o.qty <= w[1]:
                del orders[(o.side, o.inst)]
            else:
                ctx.cancel(o.id)
        for side, tok in sorted(orders):
            px, n, f, ttl = orders[(side, tok)]
            if side == "buy":
                ctx.buy(tok, n, f, limit=px, post_only=True, ttl=ttl, tag="wcbb-mm")
            else:
                ctx.sell(tok, n, limit=px, post_only=True, ttl=ttl, tag="wcbb-mm-inv", fair=f)
    # EVOLVE-BLOCK-END
