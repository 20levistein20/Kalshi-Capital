"""P2 Maker / MAKER-001: pre-game two-sided quoting in game-winner (moneyline) markets.

Idea: research/ideas/MAKER-001.md. The two team markets of one game are complements (YES_A + YES_B ~ 1),
so the fair needs no model: the average of team A's microprice and one minus team B's. We rest post-only
quotes at or just inside the touch, no tighter than fair -/+ 1c, only on series that charge no maker fee
(engine fee flag `fee[2] == 0`), only before game day, and never into a deep displayed queue.

Guards (all per game, which is one subject):
  * inventory cap on net "team A wins" contracts, with a 1c skew once half the cap is used;
  * fade: a print at or through our level widens that side by 1c for a few ticks;
  * pull: a 3c move of the complement fair in one tick, or two of our fills on the same side inside the
    fill window, pulls the whole game for 30 minutes;
  * time: no quotes after the game-day cutoff (16:00 UTC of the ticker date, or exp - pregame_h when Kalshi's
    expected expiration is known). A missing date means no quotes. Residual inventory settles with the game.
"""
import math
import re
from datetime import datetime, timezone

from engine.sdk import Strategy, worst_loss

MONTHS = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9,
          "OCT": 10, "NOV": 11, "DEC": 12}
DATE_CODE = re.compile(r"-(\d{2})([A-Z]{3})(\d{2})")


def ticker_day(event):
    """00:00 UTC of the date coded in an event ticker ('...-26DEC02NYKMIL' -> 2026-12-02), or None."""
    g = DATE_CODE.search(str(event or ""))
    if not g or g.group(2) not in MONTHS:
        return None
    try:
        return datetime(2000 + int(g.group(1)), MONTHS[g.group(2)], int(g.group(3)), tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


def micro(m):
    """Size-weighted microprice of the YES book (falls back to the mid)."""
    bs, asz = m.ybs or 0.0, m.yas or 0.0
    if bs > 0 and asz > 0:
        return (m.yb * asz + m.ya * bs) / (bs + asz)
    return (m.yb + m.ya) / 2.0


def lim(x):
    """A risk limit from ctx.limits; unknown means unbounded here (the broker still enforces it)."""
    return 1e9 if x is None else float(x)


class PregameMoneylineQuoter(Strategy):
    NAME = "Pregame moneyline quoter"
    POD = "P2"
    CADENCE = "fast"
    THESIS = ("Recreational sports takers pay a 1-3c spread for immediacy in pre-game moneylines. We rest post-only "
              "quotes at the complement-implied fair (team A microprice vs 1 - team B) on no-maker-fee series, leave "
              "before game day and fade on sweeps; the other side is retail takers, the danger is injury/lineup-"
              "informed flow. Wrong if, after 2,000 filled contracts or 14 days, the mean signed 30-min markout is "
              "below -0.25c per contract, or net P&L falls below -$300.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": ["KXNBAGAME", "KXNHLGAME", "KXNCAAMBGAME", "KXNFLGAME"],
        "allow_maker_fee": False,
        "size": 25,
        "offset": 0.01,
        "min_net": 0.004,
        "min_spread": 0.02,
        "max_queue": 300,
        "net_cap": 100,
        "skew_at": 50,
        "skew": 0.01,
        "max_games": 5,
        "cutoff_utc_h": 16,
        "pregame_h": 4.0,
        "max_days": 14,
        "fade": 0.01,
        "fade_ticks": 5,
        "pull_move": 0.03,
        "pull_ticks": 15,
        "fill_window": 5,
        "subj_frac": 0.015,
        "mkt_frac": 0.005,
        "ttl": 20,
    }

    def cutoff(self, ms):
        d = ticker_day(ms[0].event)
        if d is None:
            return None
        c = d + self.p.cutoff_utc_h * 3600.0
        exps = [m.exp for m in ms if m.exp]
        if exps:
            c = min(c, min(exps) - self.p.pregame_h * 3600.0)
        return c

    def on_tick(self, ctx):
        p, now, tick = self.p, ctx.now, ctx.tick
        mem = ctx.memory
        fade = {k: v for k, v in (mem.get("fade") or {}).items() if v > tick}
        pull = {k: v for k, v in (mem.get("pull") or {}).items() if v > tick}
        last = mem.get("fair") or {}
        posted = mem.get("posted") or {}
        prev_net = mem.get("net") or {}
        hist = mem.get("fills") or {}

        # ---- fade: prints at or through what we posted last tick
        for mid in sorted(posted):
            bid, ask = posted[mid]
            for pr in ctx.trades(mid):
                if pr.get("side") == "no" and bid is not None and pr["yp"] <= bid + 1e-9:
                    fade[mid + "|b"] = tick + p.fade_ticks
                if pr.get("side") == "yes" and ask is not None and pr["yp"] >= ask - 1e-9:
                    fade[mid + "|a"] = tick + p.fade_ticks

        games = {}
        for m in ctx.series(*p.series):
            if m.yb is None or m.ya is None or m.event is None:
                continue
            if not p.allow_maker_fee and (m.fee or ["k", 1, 0])[2]:
                continue
            games.setdefault(m.event, []).append(m)

        cands, fair_now, net_now = [], {}, {}
        for ev in sorted(games):
            ms = sorted(games[ev], key=lambda x: x.id)
            if len(ms) > 2:
                continue
            ends = [(m.exp or m.close) for m in ms]
            if any(e is None for e in ends) or max(ends) - now > p.max_days * 86400.0:
                continue
            cut = self.cutoff(ms)
            if cut is None or now >= cut:
                continue
            fa = micro(ms[0]) if len(ms) == 1 else 0.5 * (micro(ms[0]) + 1.0 - micro(ms[1]))
            fair_now[ev] = fa
            # net exposure in "team A wins" contracts
            net = ctx.pos(ms[0].token("Y")) - ctx.pos(ms[0].token("N"))
            if len(ms) == 2:
                net += ctx.pos(ms[1].token("N")) - ctx.pos(ms[1].token("Y"))
            net_now[ev] = net
            dn = net - prev_net.get(ev, 0.0)
            fl = [x for x in hist.get(ev, []) if tick - x[0] < p.fill_window]
            if abs(dn) >= 1:
                fl.append([tick, 1 if dn > 0 else -1])
                if sum(1 for x in fl if x[1] == fl[-1][1]) >= 2:
                    pull[ev] = tick + p.pull_ticks
            hist[ev] = fl
            if ev in last and abs(fa - last[ev]) >= p.pull_move:
                pull[ev] = tick + p.pull_ticks
            if ev in pull:
                continue
            cands.append((-sum(m.vol24 or 0.0 for m in ms), ev, ms, fa, net))
        cands.sort(key=lambda c: (c[0], c[1]))

        want = []
        new_posted = {}
        for _, ev, ms, fa, net in cands[: p.max_games]:
            if abs(net) > p.skew_at:
                fa -= p.skew if net > 0 else -p.skew
            subj = ctx.subject(ms[0])
            legs = [(pz.mm, tok[-1], pz.q, pz.q * pz.avg + (pz.fee or 0.0))
                    for tok, pz in sorted(ctx.positions.items()) if pz.subj == subj]
            cap_s = min(p.subj_frac * ctx.equity, lim(ctx.limits.subject_loss))
            for i, m in enumerate(ms):
                f = fa if i == 0 else 1.0 - fa
                sign = 1 if i == 0 else -1          # +1: this market's bid adds "A wins" exposure
                tk = m.tick or 0.01
                spread = m.ya - m.yb
                if spread < p.min_spread - 1e-9:
                    continue
                inside = tk if spread >= 3 * tk - 1e-9 else 0.0
                bid = min(m.yb + inside, f - p.offset - (p.fade if fade.get(m.id + "|b") else 0.0))
                ask = max(m.ya - inside, f + p.offset + (p.fade if fade.get(m.id + "|a") else 0.0))
                bid = math.floor(bid / tk + 1e-9) * tk
                ask = math.ceil(ask / tk - 1e-9) * tk
                if bid >= m.ya - 1e-9 or bid <= 0 or (abs(bid - m.yb) < 1e-9 and (m.ybs or 0) > p.max_queue):
                    bid = None
                if ask <= m.yb + 1e-9 or ask >= 1 or (abs(ask - m.ya) < 1e-9 and (m.yas or 0) > p.max_queue):
                    ask = None
                cap_m = min(p.mkt_frac * ctx.equity, lim(ctx.limits.market_loss))
                for side, px in (("b", bid), ("a", ask)):
                    if px is None:
                        continue
                    adds = sign if side == "b" else -sign
                    if adds * net >= p.net_cap:
                        continue
                    # inventory first: the bid side sells held NO, the ask side sells held YES
                    held_tok = m.token("N") if side == "b" else m.token("Y")
                    held = ctx.pos(held_tok)
                    if held >= 1:
                        sp = 1.0 - px if side == "b" else px
                        want.append((held_tok, "sell", round(sp, 4), int(min(held, p.size)), f))
                        continue
                    tok = m.token("Y") if side == "b" else m.token("N")
                    bp = round(px if side == "b" else 1.0 - px, 4)
                    fs = f if side == "b" else 1.0 - f
                    cost = ctx.cost_per(m.id, bp, maker=True)
                    if fs - cost < p.min_net:
                        continue
                    room_s = cap_s - worst_loss(legs)
                    room_m = cap_m - worst_loss([l for l in legs if l[0]["id"] == m.id])
                    q = int(min(p.size, p.net_cap - adds * net, room_s / cost, room_m / cost))
                    if q < 1:
                        continue
                    legs.append(({"id": m.id, "event": m.event, "mx": m.mx}, tok[-1], q, q * cost))
                    want.append((tok, "buy", bp, q, f))
                new_posted[m.id] = [bid, ask]

        self.sync(ctx, want)
        ctx.watch(*sorted(new_posted))
        mem["fade"], mem["pull"], mem["posted"] = fade, pull, new_posted
        mem["fair"] = fair_now
        mem["net"] = net_now
        mem["fills"] = {k: v for k, v in hist.items() if v and k in fair_now}
        if want:
            ctx.log(f"{len(new_posted)} markets, {len(want)} quotes, {len(pull)} games pulled")

    def sync(self, ctx, want):
        """Keep resting orders that match a wanted quote; cancel the rest; post what is missing."""
        keyed = {(w[0], w[1]): w for w in want}
        for o in ctx.resting:
            w = keyed.get((o.inst, o.side))
            if w is not None and abs(o.limit - w[2]) < 1e-9 and o.qty <= w[3]:
                del keyed[(o.inst, o.side)]
                continue
            ctx.cancel(o.id)
        for (tok, side), (_, _, px, q, f) in sorted(keyed.items()):
            if side == "buy":
                ctx.buy(tok, q, f, limit=px, post_only=True, ttl=self.p.ttl, tag="mm-ml")
            else:
                ctx.sell(tok, q, limit=px, post_only=True, ttl=self.p.ttl, tag="mm-ml-inv", fair=f)
    # EVOLVE-BLOCK-END
