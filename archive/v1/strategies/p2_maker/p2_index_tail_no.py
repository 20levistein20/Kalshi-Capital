"""P2 Maker / LONGSHOT-001 (maker side), applied to hourly S&P 500 and Nasdaq-100 threshold ladders during
US market hours: post-only favourite-side bids on strikes far from the index level, i.e. we sell the 3-12c
tail to the takers who buy it. Replaces p2_altline_band (SPORTS-003), which quoted into live games and whose
only maker-free rungs belonged to P6.

Idea: research/ideas/LONGSHOT-001.md (maker-side NO on cheap tails; mechanism, not the weather scope).
Burgi, Deng & Whelan find a significant favourite-longshot slope in Financials (0.032***) and that buyers of
<=10c contracts lose over 60%. KXINXU and KXNASDAQ100U are maker-free on Kalshi's GET /series ("quadratic");
m.fee[2] == 0 is checked again every tick.

There is no keyless index feed, so the level comes from the ladder itself: the strike where the two-sided,
tight (<= anchor_spread) rungs cross P = 0.5, linearly interpolated. A tail is a strike >= min_spacings
strike-spacings beyond that level whose cheap side is 3-12c. Its neighbours' interpolated probability (the
strike itself left out) is a veto: the cheap side must not be priced below it. The fair is the planning
y(1 - m) of the idea.

Guards
* US cash-market hours only (09:45-15:50 ET, Monday-Friday, DST by the US rule): off-hours books are stale
  templates and the open gaps. Nothing within stop_min of an hourly close (the outcome is being fixed).
* Level-jump guard sized to the strike spacing: a level move >= jump_spacings x spacing (per 2 minutes)
  pulls the whole underlying for pull_ticks; a move that covers move_frac of the distance to one of our
  strikes pulls that strike.
* Fades on adverse prints: a print through our level, a big print, or the cheap side's mid up 2c+ steps
  that strike back one tick; fill_pull fills on one index inside fill_window ticks pull the index.
* Inventory: <= max_pos per strike; exact worst case per subject (U:<index>@<close>), per market, and
  across the closes of one index (und_frac: one index path); only the max_closes nearest hourly closes.
Distinct from the other pods' makers: P3 p3_fav_maker bids the 75-87c favourite side of these ladders, we
bid only 88-97c; P8 p8_newlist_maker quotes only new or untraded strikes with a 3c+ spread, we quote only
traded strikes with a spread of 2c or less. Crypto tails are a separate P2 bot with a spot feed and DVOL.
"""
import math
from datetime import datetime, timedelta, timezone

from engine.sdk import Strategy, worst_loss


def eastern(ts):
    """(weekday Mon=0, decimal hour) in US Eastern time, DST from the 2nd Sunday of March to the 1st of November."""
    d = datetime.fromtimestamp(ts, timezone.utc)

    def sunday(month, n):
        first = datetime(d.year, month, 1, tzinfo=timezone.utc)
        return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))

    dst = sunday(3, 2) + timedelta(hours=7) <= d < sunday(11, 1) + timedelta(hours=6)
    loc = d + timedelta(hours=-4 if dst else -5)
    return loc.weekday(), loc.hour + loc.minute / 60.0


def up_strike(m):
    s = m.strike or {}
    if s.get("type") in ("greater", "greater_or_equal") and s.get("floor") is not None:
        return float(s["floor"]), 1
    if s.get("type") in ("less", "less_or_equal") and s.get("cap") is not None:
        return float(s["cap"]), -1
    return None


def ladder_level(rows, anchor_spread):
    """Index level where P(above) crosses 0.5 among tight two-sided rungs, and the anchor curve."""
    pts = []
    for k, sgn, m in rows:
        if m.yb is None or m.ya is None or m.ya - m.yb > anchor_spread + 1e-9:
            continue
        mid = (m.yb + m.ya) / 2.0
        pts.append((k, mid if sgn > 0 else 1.0 - mid))
    pts.sort()
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 > p1:
            return k0 + (k1 - k0) * (p0 - 0.5) / (p0 - p1), pts
    return None, pts


def tail_interp(pts, k, above):
    """P(index ends beyond k on the cheap side) from the nearest tight neighbours, log-linear in the
    tail probability (a tail decays roughly exponentially; linear interpolation would overstate it)."""
    lo = [q for q in pts if q[0] < k - 1e-9]
    hi = [q for q in pts if q[0] > k + 1e-9]
    if not lo or not hi:
        return None
    (k0, p0), (k1, p1) = lo[-1], hi[0]
    c0, c1 = (p0, p1) if above else (1.0 - p0, 1.0 - p1)
    if c0 <= 0 or c1 <= 0:
        return None
    w = (k - k0) / (k1 - k0)
    return math.exp((1.0 - w) * math.log(c0) + w * math.log(c1))


class IndexTailNoMaker(Strategy):
    NAME = "Index threshold tail maker"
    POD = "P2"
    CADENCE = "fast"
    THESIS = ("Takers who buy 3-12c tails of the hourly S&P 500 / Nasdaq-100 ladders overpay (Financials "
              "favourite-longshot slope 0.032***; buyers of <=10c lose over 60%, Burgi/Deng/Whelan). We take the "
              "other side with post-only favourite-side bids on maker-free KXINXU/KXNASDAQ100U strikes several "
              "spacings beyond the ladder-implied level, in cash hours only, behind a level-jump guard. Wrong "
              "if, after 1,500 filled contracts or 21 days, realised P&L per contract at settlement is below "
              "+0.3c net of fees, or net P&L falls below -$300.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXINXU", "KXNASDAQ100U"],
        "y_lo": 0.03, "y_hi": 0.12,
        "m": 0.20, "haircut": 0.005, "min_edge": 0.003,
        "max_spread": 0.02, "anchor_spread": 0.04,
        "min_spacings": 3.0,
        "open_et": 9.75, "close_et": 15.84,
        "stop_min": 15, "max_hours": 7, "max_closes": 2,
        "jump_spacings": 3.0, "move_frac": 0.33, "pull_ticks": 10,
        "fade_ticks": 5, "fade_move": 0.02, "big_print": 300,
        "fill_pull": 2, "fill_window": 15,
        "qty": 40, "max_pos": 120,
        "mkt_frac": 0.005, "subj_frac": 0.015, "und_frac": 0.03,
        "max_quotes": 12, "ttl": 4,
    }

    def on_tick(self, ctx):
        p, tick, mem = self.p, ctx.tick, ctx.memory
        hold = {k: v for k, v in (mem.get("hold") or {}).items() if v > tick}
        fills = {k: [t for t in v if t > tick - p.fill_window] for k, v in (mem.get("fills") or {}).items()}
        last = mem.get("held") or {}
        scope = set(p.series)
        held = {}
        for tok, pz in sorted(ctx.positions.items()):
            mm = pz.mm or {}
            if mm.get("series") in scope and mm.get("und"):
                held[tok] = pz.q
                if pz.q > last.get(tok, 0.0) + 1e-9:
                    fills.setdefault(mm["und"], []).append(tick)
        for und, ts in sorted(fills.items()):
            if len(ts) >= p.fill_pull:
                hold["U|" + und] = tick + p.pull_ticks
        for mid, (cheap, y) in sorted((mem.get("posted") or {}).items()):
            for pr in ctx.trades(mid):
                yp = pr.get("yp")
                if yp is None:
                    continue
                through = pr.get("side") == ("yes" if cheap == "Y" else "no") and (yp if cheap == "Y" else 1 - yp) > y + 1e-9
                if through or (pr.get("n") or 0) >= p.big_print:
                    hold[mid] = tick + p.fade_ticks

        wd, hr = eastern(ctx.now)
        session = wd < 5 and p.open_et <= hr < p.close_et
        ladders = {}
        if session:
            for m in ctx.markets:
                pt = up_strike(m)
                if m.series in scope and m.und and m.event and m.close and pt:
                    ladders.setdefault(m.event, []).append((pt[0], pt[1], m))
        levels_then, levels_now, mids_then, mids_now = mem.get("level") or {}, {}, mem.get("cmid") or {}, {}
        cands, seen = [], {}
        for ev in sorted(ladders, key=lambda e: (ladders[e][0][2].close, e)):
            rows = sorted(ladders[ev], key=lambda r: (r[0], r[2].id))
            m0 = rows[0][2]
            if not (p.stop_min * 60.0 <= m0.close - ctx.now <= p.max_hours * 3600.0):
                continue
            ks = sorted({r[0] for r in rows})
            gaps = sorted(b - a for a, b in zip(ks, ks[1:]) if b > a)
            if not gaps:
                continue
            gap = gaps[len(gaps) // 2]
            lvl, pts = ladder_level(rows, p.anchor_spread)
            if lvl is None:
                continue
            levels_now[ev] = [lvl, ctx.now]
            prev = levels_then.get(ev)
            if prev and ctx.now > prev[1]:
                if abs(lvl - prev[0]) >= p.jump_spacings * gap * math.sqrt(max(1.0, (ctx.now - prev[1]) / 120.0)):
                    hold["U|" + m0.und] = tick + p.pull_ticks
                    ctx.log(f"{m0.und} level jump {lvl - prev[0]:+.1f} (spacing {gap:g}): pulled")
            if "U|" + m0.und in hold or seen.get(m0.und, 0) >= p.max_closes:
                continue
            seen[m0.und] = seen.get(m0.und, 0) + 1
            for k, sgn, m in rows:
                c = self.tail(ctx, m, k, sgn, lvl, gap, pts, prev, hold, mids_then, mids_now)
                if c:
                    cands.append(c)
        self.quote(ctx, sorted(cands, key=lambda c: (-c[0], c[1].id)))
        mem.update(hold=hold, fills=fills, held=held, level=levels_now, cmid=mids_now)

    def tail(self, ctx, m, k, sgn, lvl, gap, pts, prev, hold, mids_then, mids_now):
        p = self.p
        if (m.fee or [0, 0, 0])[2] or m.status not in (None, "active") or m.yb is None or m.ya is None:
            return None
        if m.ya - m.yb > p.max_spread + 1e-9 or not (m.vol or 0) > 0:
            return None
        if m.ya <= p.y_hi + 1e-9:
            cheap, y, tok = "Y", m.ya, m.token("N")
        elif 1.0 - m.yb <= p.y_hi + 1e-9:
            cheap, y, tok = "N", 1.0 - m.yb, m.token("Y")
        else:
            return None
        cm = (m.yb + m.ya) / 2.0 if cheap == "Y" else 1.0 - (m.yb + m.ya) / 2.0
        mids_now[m.id] = round(cm, 4)
        if cm - mids_then.get(m.id, cm) >= p.fade_move - 1e-9:
            hold[m.id] = ctx.tick + p.fade_ticks
        above = (sgn > 0) == (cheap == "Y")             # the cheap side pays only if the index ends beyond k
        dist = (k - lvl) if above else (lvl - k)
        if dist < p.min_spacings * gap:
            return None
        if prev and abs(lvl - prev[0]) > 0 and (lvl - prev[0]) * (1 if above else -1) >= p.move_frac * (dist + abs(lvl - prev[0])):
            hold[m.id] = ctx.tick + p.pull_ticks         # the level ran a third of the way toward this strike
        tk = m.tick or 0.01
        y = y + (tk if m.id in hold else 0.0)
        if y < p.y_lo - 1e-9 or y > p.y_hi + tk + 1e-9:
            return None
        p_anchor = tail_interp(pts, k, above)          # this strike left out
        if p_anchor is not None and p_anchor > y:
            return None                                  # its tight neighbours say this tail is not rich
        pc = y * (1.0 - p.m)
        bid = round(1.0 - y, 4)
        edge = (1.0 - pc) - ctx.cost_per(m.id, bid, maker=True) - p.haircut
        if edge < p.min_edge:
            return None
        return edge, m, tok, bid, round(pc if cheap == "Y" else 1.0 - pc, 4), cheap, round(y, 4)

    def quote(self, ctx, cands):
        p = self.p
        book = {}
        for tok, pz in sorted(ctx.positions.items()):
            book.setdefault(pz.subj, []).append((pz.mm, tok[-1], pz.q, pz.q * pz.avg + (pz.fee or 0.0)))
        lim_s = ctx.limits.subject_loss if ctx.limits.subject_loss is not None else 1e9
        lim_m = ctx.limits.market_loss if ctx.limits.market_loss is not None else 1e9
        orders, posted = {}, {}
        for edge, m, tok, bid, fair, cheap, y in cands:
            if len(orders) >= p.max_quotes or ctx.limits.blocked:
                break
            subj = ctx.subject(m)
            legs = book.setdefault(subj, [])
            per_und = sum(worst_loss(v) for s, v in book.items() if s and s.startswith("U:" + m.und + "@"))
            cost = ctx.cost_per(m.id, bid, maker=True)
            room = min(min(p.subj_frac * ctx.equity, lim_s) - worst_loss(legs),
                       min(p.mkt_frac * ctx.equity, lim_m) - worst_loss([l for l in legs if (l[0] or {}).get("id") == m.id]),
                       p.und_frac * ctx.equity - per_und)
            q = int(min(p.qty, p.max_pos - ctx.pos(tok), room / max(cost, 0.01)))
            if q < 1:
                continue
            legs.append(({"id": m.id, "event": m.event, "und": m.und, "series": m.series, "strike": m.strike,
                          "close": m.close}, tok[-1], q, q * cost))
            orders[tok] = (bid, q, fair)
            posted[m.id] = [cheap, y]
        for o in ctx.resting:
            w = orders.get(o.inst)
            if o.side == "buy" and w is not None and abs(o.limit - w[0]) < 1e-9 and o.qty <= w[1]:
                del orders[o.inst]
            else:
                ctx.cancel(o.id)
        for tok in sorted(orders):
            bid, q, fair = orders[tok]
            ctx.buy(tok, q, fair, limit=bid, post_only=True, ttl=p.ttl, tag="index tail")
        ctx.watch(*sorted(posted)[:20])
        ctx.memory["posted"] = posted
        if posted:
            ctx.log(f"{len(posted)} index tail quotes")
    # EVOLVE-BLOCK-END
