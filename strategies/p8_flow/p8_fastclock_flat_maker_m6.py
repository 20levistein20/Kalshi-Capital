"""Fast-clock (2-minute) probe maker (m6 = m5 + a spread cap; m5 = m4 + a shut-perp guard; m4 = P8 mandate filter, no KXCOPPERD) on the six commodity daily ladders: far-dated rungs only, wide books only, only while the
underlying perp is flat or shut. Quotes one tick inside the best YES bid and the best NO bid (the mirror of the ask), re-prices
every fast tick, and withdraws the moment the perp moves or three hours before any perp reopen. It is a measurement, not an
edge claim: the book mid is its fair, so the only edge it can book is the half-spread it is paid for standing in the queue.
Mutant m4 changes one thing: it skips KXCOPPERD, which config universe.series_by_pod gives to P7, so the bot quotes only series in
P8's mandate (a mandate fix, not an edge change).
Mutant m5 changes one thing: it does not quote a series whose perp has been shut for more than SHUT_MAX_H hours (a holiday or a
weekend; the daily 22:00Z break is shorter and already inside the reopen pull). m4 treated a shut perp as the safest state and quoted
a frozen book against an index 18 to 64 h old; m5 stays out until the perp reopens and has been flat for flat_hold rows. A risk
guard, not an edge claim.
Mutant m6 changes one thing more: it does not quote a rung whose YES book is wider than MAX_SPREAD (10c). The book mid is the bot's fair, and
on a 35c book (12-31 Brent T86 NO, YES 0.55/0.90, fair 0.73 against a ladder worth about 0.03) the mid says nothing; the tick it books as
edge there is a constant. A risk guard, not an edge claim."""
import math

from engine.sdk import Strategy


class FastClockFlatMaker(Strategy):
    NAME = "Fast-clock flat-perp maker probe"
    POD = "P8"
    CADENCE = "fast"
    THESIS = ("The loss on passive daily-ladder quotes in the 30-minute ledger is a stale-quote loss (a quote left standing "
              "while the underlying moved), so a quote re-priced every 2 minutes and pulled when the perp moves should keep "
              "the half-spread: the counterparty is a retail taker who crosses a 3-4 tick spread on a far-dated rung while "
              "the underlying is flat or the perp is shut, paying for convenience, not information. The fair is the book mid, "
              "so no edge beyond the spread is claimed. Wrong if, after 100 maker fills or by 2027-01-14, the bid-marked "
              "markout of its fills is below +0.3c per contract or its cluster-bootstrap lower bound is below -1.0c, or if "
              "fewer than 30 fills arrive, or if the freeze reopen costs more than the half-spread earned in the freeze.")
    PARAMS = {
        "series": {"KXGOLDD": "KXGOLDPERP", "KXWTI": "KXWTIFUTURE", "KXBRENTD": "KXBRENTFUTURE",
                   "KXSILVERD": "KXSILVERPERP", "KXCOPPERD": "KXCOPPERPERP", "KXNATGASD": "KXHHGASFUTURE"},
        "lots": 10,               # per side per rung
        "rungs": 2,               # per ladder, nearest 50c (engine caps: 30 resting orders, 25 orders per tick)
        "min_spread_ticks": 4,       # the pre-registered test cell (MAKER-811 table: >= 4 ticks, > 12 h); the 3-tick cell is the worse one
        "p_lo": 0.05, "p_hi": 0.95,
        "min_hours": 12.0,        # to the rung's close
        "ladder_cap": 50.0,       # contracts, |YES| + |NO| held, per series (PM seat terms), counted over every open position
        "flat_rows": 5,           # 2-minute tape rows: a 10-minute perp move
        "flat_q": 0.667,          # flat if the latest 10-minute |move| is under this quantile of the 24 h tape
        "min_tape": 120,          # rows required to trust the quantile
        "reopen_h": 3.0,          # pull and stay out this long before a 23:00Z reopen
        "reopen_after": 0.5,      # and this long after it (every perp, shut or open)
        "max_orders": 24,         # budget of wanted quotes, under the 25-per-tick and 30-resting engine caps
        "flat_hold": 5,           # consecutive flat 2-minute rows required before quoting an open perp
        "reopen_utc": 23.0,
    }
    BANDS = {"lots": [0, 10], "rungs": [1, 2], "ladder_cap": [0.0, 50.0], "flat_q": [0.5, 0.667], "min_spread_ticks": [4, 6]}

    # EVOLVE-BLOCK-START
    MANDATE = ("KXGOLDD", "KXWTI", "KXBRENTD", "KXSILVERD", "KXNATGASD")   # the P8 series this bot may quote (copper is P7's)
    MAX_SPREAD = 0.10    # m6: a YES book wider than this has no usable mid; do not quote it
    SHUT_MAX_H = 4.0     # m5: a perp shut longer than this (holiday, weekend) is not a reference; stay out of its ladder

    def perp_state(self, ctx, perp):
        """'shut', 'flat', 'moving' or 'unknown' for a perp from its own 2-minute tape."""
        q = ctx.perp(perp)
        if not q:
            return "unknown"
        if not q.get("open"):
            return "shut"
        p = self.p
        h = [v for _, v in ctx.perp_hist(perp, "mid", res="tape") if v and v > 0]
        n = int(p.flat_rows)
        if len(h) < int(p.min_tape):
            return "unknown"
        mv = sorted(x for x in (abs(math.log(h[i] / h[i - n])) for i in range(n, len(h))) if x > 1e-9) or [1e-9]
        thr = mv[min(len(mv) - 1, int(float(p.flat_q) * len(mv)))]
        last = abs(math.log(h[-1] / h[-n - 1]))
        return "flat" if last < max(thr, 1e-9) else "moving"

    @staticmethod
    def held(ctx, ser):
        """Contracts held in series `ser` (exact series, YES plus NO), over every open position the account carries: a rung
        that has left ctx.markets (closed, awaiting its result) still counts against the cap."""
        n = 0.0
        for tok, pos in ctx.positions.items():
            parts = tok.split(":")
            if len(parts) >= 3 and parts[1].split("-")[0] == ser:
                n += abs(float(pos.q or 0.0))
        return n

    def near_reopen(self, ctx):
        """True inside the reopen_h hours before a 23:00Z reopen (the daily break and every weekend or holiday freeze end then)."""
        hh = (ctx.now % 86400.0) / 3600.0
        lo = float(self.p.reopen_utc) - float(self.p.reopen_h)
        return lo <= hh < float(self.p.reopen_utc) + float(self.p.reopen_after)

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        mult = lim.get("size_mult")
        mult = 1.0 if mult is None else float(mult)
        mem = ctx.memory
        cur = {}
        for o in ctx.resting:
            if o.side == "buy":
                cur[o.inst] = o
        want = {}                                     # token -> (limit, qty, fair)
        watch = []
        stats = {}
        blocked = bool(lim.get("blocked")) or mult <= 0
        reopen = self.near_reopen(ctx)
        fl = mem.setdefault("fl", {})
        budget = int(p.max_orders)
        for ser, perp in p.series.items():
            if ser not in self.MANDATE:
                continue
            st = self.perp_state(ctx, perp)
            stats[ser] = st
            if st == "shut":                           # m5 guard: how long has it been shut? unknown age counts as long
                age = ctx.perp_ref_age(perp)
                if age is None or age > float(self.SHUT_MAX_H) * 3600.0:
                    fl[perp] = 0
                    stats[ser] = "longshut"
                    continue
            fl[perp] = (fl.get(perp, 0) + 1) if st == "flat" else 0
            if blocked or st in ("moving", "unknown") or reopen or (st == "flat" and fl[perp] < int(p.flat_hold)):
                continue
            ms = [m for m in ctx.markets if m.series == ser and m.yb is not None and m.ya is not None
                  and m.nb is not None and m.close and (m.close - ctx.now) > float(p.min_hours) * 3600.0]
            held = self.held(ctx, ser)
            room = float(p.ladder_cap) - held          # wanted quotes replace resting ones, so only inventory plus this tick's wants count
            events = {}
            for m in ms:
                tk = float(m.tick or 0.01)
                mid = (m.yb + m.ya) / 2.0
                if round((m.ya - m.yb) / tk) < int(p.min_spread_ticks) or not (p.p_lo <= mid <= p.p_hi):
                    continue
                if (m.ya - m.yb) > float(self.MAX_SPREAD) + 1e-9:        # m6 guard: no usable mid on a very wide book
                    continue
                events.setdefault(m.event, []).append(m)
            for ev, lst in events.items():
                lst.sort(key=lambda m: abs((m.yb + m.ya) / 2.0 - 0.5))
                for m in lst[: int(p.rungs)]:
                    watch.append(m.id)
                    tk = float(m.tick or 0.01)
                    f = (m.yb + m.ya) / 2.0
                    qty = int(round(float(p.lots)))          # the risk gate applies size_mult itself
                    if qty < 1 or 2 * qty > room or len(want) + 2 > budget:
                        continue
                    room -= 2 * qty
                    for side, bid in (("Y", m.yb), ("N", m.nb)):
                        px = round(bid + tk, 4)
                        other_ask = (m.ya if side == "Y" else m.na)
                        if other_ask is None or px > other_ask - tk + 1e-9:   # never touch the opposite side
                            continue
                        want[m.token(side)] = (px, qty, f)
        for tok, o in cur.items():                    # pull what is no longer wanted at exactly this price
            w = want.get(tok)
            if w is None or abs(float(o.limit) - w[0]) > 1e-9:
                ctx.cancel(o.id)
        for tok, (px, qty, f) in want.items():
            o = cur.get(tok)
            if o is not None and abs(float(o.limit) - px) <= 1e-9:
                continue                                # keep the queue position
            ctx.buy(tok, qty, fair=f, limit=px, post_only=True, ttl=2, tag="flat maker")
        if watch:
            ctx.watch(*watch[:20])
        ctx.log("perp " + ",".join(f"{k[2:5]}:{v[:2]}" for k, v in stats.items()) + f" q{len(want)}")
    # EVOLVE-BLOCK-END
