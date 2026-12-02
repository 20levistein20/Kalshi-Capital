"""P2 Maker / LONGSHOT-001 (maker side), applied to crypto threshold ladders: post-only bids on the
favourite side of KXBTCD / KXETHD strikes far from spot, i.e. we sell the 3-12c longshot to the takers who
buy it. Replaces p2_bracket_anchor (CRYPTOVOL-001), which the committee found to be P3's idea and adversely
selected near the money.

Idea: research/ideas/LONGSHOT-001.md (maker-side NO on cheap tails; mechanism, not the weather scope).
Burgi, Deng & Whelan: buyers of <=10c contracts lose over 60%, and the favourite-longshot slope is largest
in Crypto (0.058***). A tail strike several strike-spacings and >= z_min sigma from Coinbase spot is the
lottery ticket; we rest a bid on the other side at 1 - (cheap ask) (join; one tick better only behind a
deep queue), so we trade only when a taker lifts the cheap side. Both series are maker-free on Kalshi's
GET /series ("quadratic"); m.fee[2] == 0 is checked again every tick.

Guards
* Spot-jump guard sized to the strike spacing: when Coinbase spot moves >= jump_frac x the ladder's strike
  spacing (scaled to a 2-minute interval) between ticks, every quote on that underlying is pulled for
  pull_ticks. A stale feed (older than spot_max_age) means no quotes.
* Model veto: P(cheap side) from a driftless lognormal at max(DVOL, vol_floor) must not exceed the price we
  sell it at; the fair we use is the larger of that and the planning y(1 - m).
* Fades on adverse prints: a print through our level, a big print, or the cheap side's mid rising 2c+
  steps that strike back one tick for fade_ticks; fill_pull fills on one underlying inside fill_window ticks
  pull the underlying.
* Outcome window: nothing within stop_min of the close (hourly events settle on the 60 s BRTI average
  before the hour), nothing beyond max_hours, at most max_closes closes per underlying.
* Inventory: <= max_pos contracts per strike; exact worst case per subject (U:<und>@<close>, positions and
  new quotes), per market, and across all closes of one underlying (und_frac: one spot path).
Distinct from the other pods' makers: P1 p1_crypto_fav_taker and P3 p3_fav_maker bid the 75-87c favourite
side of these ladders, we bid only 88-97c (cheap side 3-12c); P8 p8_newlist_maker quotes only new or
untraded strikes with a 3c+ spread, we quote only traded strikes with a spread of 2c or less; P3's
sibling and tail makers trade the KXBTC/KXETH brackets, not these thresholds.
"""
import math

from engine.sdk import Strategy, prob_above, worst_loss

YEAR = 365.0 * 86400.0


def strike_point(m):
    """(strike, +1 if YES pays above it, -1 if YES pays below it), read from strike type/floor/cap."""
    s = m.strike or {}
    t = s.get("type")
    if t in ("greater", "greater_or_equal") and s.get("floor") is not None:
        return float(s["floor"]), 1
    if t in ("less", "less_or_equal") and s.get("cap") is not None:
        return float(s["cap"]), -1
    return None


def spacing(points):
    ks = sorted(set(points))
    gaps = sorted(b - a for a, b in zip(ks, ks[1:]) if b - a > 0)
    return gaps[len(gaps) // 2] if gaps else None


class CryptoTailNoMaker(Strategy):
    NAME = "Crypto threshold tail maker"
    POD = "P2"
    CADENCE = "fast"
    THESIS = ("Takers who buy 3-12c crypto tails (BTC/ETH far above or below spot) overpay: buyers of <=10c lose "
              "over 60% (Burgi/Deng/Whelan) and the crypto favourite-longshot slope is the largest of any "
              "category. We sit on the other side with post-only favourite-side bids on maker-free KXBTCD/KXETHD "
              "strikes, behind a spot-jump guard sized to the strike spacing. Wrong if, after 1,500 filled "
              "contracts or 21 days, realised P&L per contract at settlement is below +0.3c net of fees, or net "
              "P&L falls below -$300.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXBTCD", "KXETHD"],
        "feeds": {"BTC": ["coinbase_btc", "deribit_dvol_btc"], "ETH": ["coinbase_eth", "deribit_dvol_eth"]},
        "y_lo": 0.03, "y_hi": 0.12,
        "m": 0.25, "haircut": 0.005, "min_edge": 0.003,
        "max_spread": 0.02,
        "min_spacings": 2.0, "z_min": 1.25,
        "vol_floor": 0.30, "spot_max_age": 300,
        "jump_frac": 0.5, "pull_ticks": 10,
        "stop_min": 20, "max_hours": 26, "max_closes": 3,
        "join_max_queue": 300,
        "qty": 40, "max_pos": 120,
        "mkt_frac": 0.005, "subj_frac": 0.015, "und_frac": 0.03,
        "fade_ticks": 5, "fade_move": 0.02, "big_print": 500,
        "fill_pull": 2, "fill_window": 15,
        "max_quotes": 12, "ttl": 4,
    }

    def spot_vol(self, ctx, und):
        names = self.p.feeds.get(und)
        if not names:
            return None, None
        px = ctx.ext.get(names[0]) or {}
        try:
            s = float((px.get("data") or {}).get("price"))
        except (TypeError, ValueError):
            return None, None
        if px.get("ts") is None or ctx.now - px["ts"] > self.p.spot_max_age or s <= 0:
            return None, None
        dv = ((ctx.ext.get(names[1]) or {}).get("data") or {}).get("result") or {}
        try:
            v = float(dv.get("index_price")) / 100.0
        except (TypeError, ValueError):
            v = 0.0
        return s, max(v, self.p.vol_floor)

    def on_tick(self, ctx):
        p, tick = self.p, ctx.tick
        mem = ctx.memory
        pulled = {k: v for k, v in (mem.get("pulled") or {}).items() if v > tick}
        fade = {k: v for k, v in (mem.get("fade") or {}).items() if v > tick}
        fills = {k: [t for t in v if t > tick - p.fill_window] for k, v in (mem.get("fills") or {}).items()}
        held_before = mem.get("held") or {}
        posted = mem.get("posted") or {}
        scope = set(p.series)

        held_now = {}
        for tok, pz in sorted(ctx.positions.items()):
            und = (pz.mm or {}).get("und")
            if (pz.mm or {}).get("series") in scope and und:
                held_now[tok] = pz.q
                if pz.q > held_before.get(tok, 0.0) + 1e-9:
                    fills.setdefault(und, []).append(tick)
        for und in sorted(fills):
            if len(fills[und]) >= p.fill_pull:
                pulled[und] = tick + p.pull_ticks

        for mid in sorted(posted):                      # adverse prints on our last quotes
            cheap_tok, y = posted[mid]
            for pr in ctx.trades(mid):
                yp = pr.get("yp")
                if yp is None:
                    continue
                cp = yp if cheap_tok == "Y" else 1.0 - yp
                taker_cheap = pr.get("side") == ("yes" if cheap_tok == "Y" else "no")
                if (taker_cheap and cp > y + 1e-9) or (pr.get("n") or 0) >= p.big_print:
                    fade[mid] = tick + p.fade_ticks

        events = {}
        for m in ctx.markets:
            if m.series in scope and m.und and m.event and m.close:
                events.setdefault((m.und, m.event), []).append(m)
        by_und = {}
        for (und, ev) in sorted(events):
            by_und.setdefault(und, []).append(ev)

        last_spot = mem.get("spot") or {}
        new_spot, cands, prev_mid = {}, [], mem.get("cheap_mid") or {}
        cheap_mid = {}
        for und in sorted(by_und):
            s, vol = self.spot_vol(ctx, und)
            if s is None:
                continue
            new_spot[und] = [s, ctx.now]
            evs = sorted(by_und[und], key=lambda e: (events[(und, e)][0].close, e))
            live = [e for e in evs if p.stop_min * 60.0 <= events[(und, e)][0].close - ctx.now <= p.max_hours * 3600.0]
            live = live[: p.max_closes]
            sp_min = None
            for ev in live:
                g = spacing([pt[0] for pt in (strike_point(m) for m in events[(und, ev)]) if pt])
                if g:
                    sp_min = g if sp_min is None else min(sp_min, g)
            old = last_spot.get(und)
            if old and sp_min and ctx.now > old[1]:
                scale = math.sqrt(max(1.0, (ctx.now - old[1]) / 120.0))
                if abs(s - old[0]) >= p.jump_frac * sp_min * scale:
                    pulled[und] = tick + p.pull_ticks
                    ctx.log(f"{und} jump {s - old[0]:+.0f} vs spacing {sp_min:g}: quotes pulled")
            if und in pulled:
                continue
            for ev in live:
                ms = events[(und, ev)]
                gap = spacing([pt[0] for pt in (strike_point(m) for m in ms) if pt])
                if not gap:
                    continue
                tl = (ms[0].close - ctx.now) / YEAR
                sd = vol * math.sqrt(max(tl, 1e-9))
                for m in ms:
                    c = self.candidate(ctx, m, s, sd, tl, vol, gap, fade, prev_mid, cheap_mid)
                    if c:
                        cands.append(c)

        cands.sort(key=lambda c: (-c[0], c[1].id))
        legs = {}
        for tok, pz in sorted(ctx.positions.items()):
            if pz.subj:
                legs.setdefault(pz.subj, []).append((pz.mm, tok[-1], pz.q, pz.q * pz.avg + (pz.fee or 0.0)))
        cap_s = min(p.subj_frac * ctx.equity, 1e9 if ctx.limits.subject_loss is None else ctx.limits.subject_loss)
        cap_m = min(p.mkt_frac * ctx.equity, 1e9 if ctx.limits.market_loss is None else ctx.limits.market_loss)
        cap_u = p.und_frac * ctx.equity
        want, new_posted = {}, {}
        for edge, m, tok, b, fair, cheap_tok, y in cands:
            if len(want) >= p.max_quotes or ctx.limits.blocked:
                break
            subj = ctx.subject(m)
            book = legs.setdefault(subj, [])
            und_loss = sum(worst_loss(v) for k, v in legs.items() if k.startswith("U:" + m.und + "@"))
            cost = ctx.cost_per(m.id, b, maker=True)
            room = min(cap_s - worst_loss(book), cap_m - worst_loss([l for l in book if (l[0] or {}).get("id") == m.id]),
                       cap_u - und_loss)
            q = int(min(p.qty, p.max_pos - ctx.pos(tok), room / max(cost, 0.01)))
            if q < 1:
                continue
            book.append(({"id": m.id, "event": m.event, "und": m.und, "series": m.series, "strike": m.strike,
                          "close": m.close}, tok[-1], q, q * cost))
            want[tok] = (round(b, 4), q, fair)
            new_posted[m.id] = [cheap_tok, round(y, 4)]

        for o in ctx.resting:
            w = want.get(o.inst)
            if o.side == "buy" and w is not None and abs(o.limit - w[0]) < 1e-9 and o.qty <= w[1]:
                want.pop(o.inst)
            else:
                ctx.cancel(o.id)
        for tok in sorted(want):
            b, q, fair = want[tok]
            ctx.buy(tok, q, fair, limit=b, post_only=True, ttl=p.ttl, tag="crypto tail")
        ctx.watch(*sorted(new_posted)[:20])
        mem.update(pulled=pulled, fade=fade, fills=fills, held=held_now, posted=new_posted, spot=new_spot,
                   cheap_mid=cheap_mid)
        if new_posted:
            ctx.log(f"{len(new_posted)} tail quotes, {len(pulled)} underlyings pulled")

    def candidate(self, ctx, m, s, sd, tl, vol, gap, fade, prev_mid, cheap_mid):
        """(edge, market, favourite token, bid, fair P(YES), cheap token, cheap price) or None."""
        p = self.p
        pt = strike_point(m)
        if pt is None or m.status not in (None, "active") or (m.fee or [0, 0, 0])[2]:
            return None
        if m.yb is None or m.ya is None or m.ya - m.yb > p.max_spread + 1e-9 or not (m.vol or 0) > 0:
            return None
        k, sgn = pt
        tk = m.tick or 0.01
        if m.ya <= p.y_hi + 1e-9:
            cheap_tok, y, fav_tok, q_ahead = "Y", m.ya, m.token("N"), m.yas or 0.0
            yes_cheap = True
        elif 1.0 - m.yb <= p.y_hi + 1e-9:
            cheap_tok, y, fav_tok, q_ahead = "N", 1.0 - m.yb, m.token("Y"), m.ybs or 0.0
            yes_cheap = False
        else:
            return None
        cm = (m.yb + m.ya) / 2.0
        cm = cm if yes_cheap else 1.0 - cm
        cheap_mid[m.id] = round(cm, 4)
        if m.id in prev_mid and cm - prev_mid[m.id] >= p.fade_move - 1e-9:
            fade[m.id] = ctx.tick + p.fade_ticks
        # the cheap side must be the far side of spot: YES above K cheap only if K is well above spot
        above_cheap = (sgn > 0) == yes_cheap
        dist = (k - s) if above_cheap else (s - k)
        if dist < p.min_spacings * gap or abs(math.log(k / s)) < p.z_min * sd:
            return None
        pa = prob_above(s, k, tl, vol)
        if pa is None:
            return None
        p_cheap = pa if above_cheap else 1.0 - pa
        if y - tk >= p.y_lo - 1e-9 and q_ahead > p.join_max_queue and m.ya - m.yb >= 2 * tk - 1e-9:
            y -= tk                                      # improve the favourite bid one tick
        if m.id in fade:
            y += tk                                      # fade: step back one tick
        if y < p.y_lo - 1e-9 or y > p.y_hi + tk + 1e-9:
            return None
        b = round(1.0 - y, 4)
        pc = max(y * (1.0 - p.m), p_cheap)
        if p_cheap > y:
            return None                                  # model veto: the tail is not rich
        edge = (1.0 - pc) - ctx.cost_per(m.id, b, maker=True) - p.haircut
        if edge < p.min_edge:
            return None
        fair = pc if yes_cheap else 1.0 - pc
        return edge, m, fav_tok, b, round(fair, 4), cheap_tok, y
    # EVOLVE-BLOCK-END
