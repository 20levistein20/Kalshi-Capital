"""One-subject probe: buy YES on North Dakota's 2026 annual crude production ladder rung when it is nearly free.

A pre-registered measurement of one idea (INVENTORY-710), not a strategy and not a claim of edge. The bot trades a
single rung of one series (the 'above 421.101 million barrels' rung, identified by series and strike, not by a dated
id) and does nothing else. Its whole rule is the idea's K0 trade gate: buy YES with a taker order only while the
displayed YES ask is at most max_ask, in total at most max_lots contracts (one clip), never at a price above what it
already paid (no averaging up), never sell (hold to settlement), stop entering at the pre-registered K0 deadline.
Every order carries the pre-registered fair (0.30, range 0.15-0.55). It reads no data outside ctx and never looks at
ctx.settled. Structure (class attributes, EVOLVE-BLOCK, sizing inside ctx.limits, a funnel in ctx.memory and ctx.log)
follows the desk's other probe bots; no rival logic is copied, so no fork is declared.
"""
import math

from engine.sdk import Strategy


class NdOilProbe(Strategy):
    NAME = "ND 2026 oil total probe (one subject)"
    POD = "P7"
    CADENCE = "slow"
    THESIS = ("Pre-registered one-subject probe (INVENTORY-710), no edge claimed: n_eff is 1, so no result can show "
              "one. Kalshi's North Dakota 2026 crude-production ladder settles on the sum of EIA's twelve monthly "
              "state figures against a strike frozen at launch 1.5% below EIA's current 2025 total; nine months are "
              "published, and the arithmetic needs only about 1,185 kb/d for October-December against 1,170 in "
              "September, yet the top rung quotes YES 3-4c, a resting book nobody trades against (24h volume "
              "under 1 contract, a counterparty observed, not identified). Our fair is 0.30 (range 0.15-0.55, "
              "4 of 12 historical years); break-even is 0.043. We buy YES at the ask only while it is at most 0.06, "
              "at most 995 lots in total (one clip), never above our average price, never sell, hold to settlement, "
              "and stop entering after the idea's 2026-12-30 K0 deadline. Wrong if (INVENTORY-710 kill conditions, "
              "not tunable): the YES ask is 0.12 or more at the K0 check, so others repriced it first and no trade "
              "is taken; EIA's October 2026 North Dakota figure prints under 36,000 thousand barrels (K1); after "
              "DMR's November the Dec/Nov ratio needed exceeds 1.035, above all 12 historical ratios, which puts "
              "P(YES) under 5% (K3); or no 2026 annual figure can be read as the settlement value by 2027-03-31 "
              "(K6). A NO settlement alone does not refute 0.30, the model itself says 70% NO.")
    PARAMS = {
        "series": "KXNDKOIL",        # exact series match (never a prefix)
        "strike_floor": 421.101,     # the subject: the 'greater' rung whose floor is this, in millions of barrels
        "strike_tol": 0.0005,
        "fair": 0.30,                # pre-registered P(YES) in INVENTORY-710; not tunable
        "fair_lo": 0.15,             # the idea's stated range, recorded in every order tag
        "fair_hi": 0.55,
        "max_ask": 0.06,             # K0: buy only while the YES ask is at most this (break-even is 0.065)
        "max_lots": 995,             # K0: one clip, in total, for the life of the bot
        "reprice_ask": 0.12,         # K0: an ask this high means others repriced first: no trade, logged
        "entry_until_ts": 1798675199.0,   # K0 deadline (unix s): no new buys after the idea's pre-registered date
    }
    BANDS = {"max_ask": [0.0, 0.06], "max_lots": [0, 995]}      # a trader may only make the probe smaller or stricter

    # EVOLVE-BLOCK-START
    @staticmethod
    def bump(book, key, n=1):
        book[key] = book.get(key, 0) + n

    def find_rung(self, ctx):
        """The one subject: an open 'greater' rung of the exact series with the pre-registered strike, or None."""
        p = self.p
        for m in ctx.markets:
            if m.series != p.series or m.get("stale") or m.get("status") not in (None, "active"):
                continue
            s = m.get("strike") or {}
            if s.get("type") != "greater" or s.get("floor") is None:
                continue
            if abs(float(s["floor"]) - p.strike_floor) <= p.strike_tol and m.close and m.close > ctx.now:
                return m
        return None

    def on_tick(self, ctx):
        p, mem, lim = self.p, ctx.memory, ctx.limits
        fn = mem.setdefault("fn", {})
        self.bump(fn, "tick")
        m = self.find_rung(ctx)
        if m is None:
            self.bump(fn, "norung")
            ctx.log("no rung in frame (series %s strike %.3f); nothing to do" % (p.series, p.strike_floor))
            return
        self.bump(fn, "seen")
        tok = m.token("Y")
        ask, bid = m.ya, m.yb
        if ask is None and m.nb is not None:
            ask = 1.0 - m.nb                                     # YES ask is the complement of the best NO bid
        if mem.get("first_ask") is None and ask is not None:
            mem["first_ask"] = [round(ask, 4), ctx.now]          # what the book said when we first saw it
        held = ctx.pos(tok)
        pos = ctx.positions.get(tok)
        avg = pos.avg if pos is not None and held > 0 else None
        for o in ctx.resting:                                    # this bot never rests an order: drop any stray one
            if o.inst == tok:
                ctx.cancel(o.id)
        fair = min(p.fair_hi, max(p.fair_lo, p.fair))
        status = "held %d" % held + ("" if avg is None else " avg %.4f" % avg)
        ctx.log("rung ask %s bid %s %s fair %.2f [%.2f,%.2f]" % (
            "-" if ask is None else "%.3f" % ask, "-" if bid is None else "%.3f" % bid, status, fair, p.fair_lo, p.fair_hi))
        if ctx.now > p.entry_until_ts:
            self.bump(fn, "late")
            ctx.log("past the K0 deadline: no new buys, holding to settlement")
            return
        if ask is None or ask <= 0 or ask >= 1:
            self.bump(fn, "noask")
            return
        if ask >= p.reprice_ask and held < 1:
            self.bump(fn, "repriced")
            ctx.log("repriced by others: ask %.3f >= %.2f, no trade (supports the stale-quote mechanism)" % (ask, p.reprice_ask))
            return
        if ask > p.max_ask + 1e-9:
            self.bump(fn, "askhi")
            return
        self.bump(fn, "askok")
        mult = float(lim.get("size_mult")) if lim.get("size_mult") is not None else 1.0
        cap = int(math.floor(p.max_lots * mult))                 # Amber halves the clip; the cap is for the whole life
        room = cap - int(held)
        if room < 1:
            self.bump(fn, "full")
            return
        if avg is not None and ask > avg + 1e-9:
            self.bump(fn, "noavgup")                             # never add at a price above what we already paid
            return
        if lim.get("blocked") or mult <= 0:
            self.bump(fn, "blk")
            return
        cost = ctx.cost_per(m.id, ask)
        if fair - cost <= 0:
            self.bump(fn, "nocost")
            return
        qty = int(min(room,
                      lim.get("market_loss") / cost if lim.get("market_loss") is not None else 1e9,
                      lim.get("subject_loss") / cost if lim.get("subject_loss") is not None else 1e9,
                      ctx.cash / cost))
        if qty < 1:
            self.bump(fn, "szb")
            return
        ctx.buy(tok, qty, fair=fair, limit=ask,
                tag="K0 probe ask %.3f fair %.2f [%.2f,%.2f]" % (ask, fair, p.fair_lo, p.fair_hi))
        self.bump(fn, "orders")
        ctx.log("BUY %d YES at ask %.3f (cost %.4f, edge at fair %+.3f); clip %d of %d" % (
            qty, ask, cost, fair - cost, int(held) + qty, cap))
        ctx.log("funnel " + " ".join("%s=%d" % (k, fn[k]) for k in sorted(fn)))
    # EVOLVE-BLOCK-END
