"""AAA retail gasoline and diesel DAILY ladders: a post-only pair maker that only quotes what it can lock (mutant m1).

A measurement dressed as a bot, and labelled as one. It rests a small post-only bid on the YES side and on the NO side
(the YES ask) of the mid-priced rungs of the daily AAA gasoline and diesel ladders, joining the best bid on each side.
Where both sides of one rung fill, YES + NO locks 1.00 minus the two prices (the half-spreads, no fee on these series):
that is the only thing it is built to earn. Any one side that fills alone is a naked directional bet on the AAA print,
and the result must always be split into those two books. It claims NO view of the national average: every order's
`fair` is the rung's own mid, so the logged edge at fill is the half-spread by construction and nothing else.

The one thing this desk knows that a plain quote does not: the wholesale perps (RBOB for gasoline, ULSD for diesel).
A perp move is the information a resting quote can be run over by, so after the perp has moved more than `pull_bps`
over the last `pull_min` minutes the side that informed flow would hit is not quoted and is cancelled (perp up:
takers buy YES and hit the NO bid; perp down: takers sell YES and hit the YES bid). No other rule: no inventory skew,
no signal, no taking.

Mutant m1 of the plain pair maker, ONE change: the plain file's legs filled hours apart and locked the move, not the
spread. Here a first leg is quoted only on a rung whose own book leaves `lock_min` after both best bids (yes bid + no bid
+ maker fees at most 0.99 - lock_min); once a first leg is held, the opposite side is quoted only at the price that locks
`lock_min` (never joined at another price); a first leg still alone after `stale_min` minutes is sold by taker, but only
when the event's worst case plus the exit losses booked in that event stays under `event_cap_usd` (else held to the print).
The perp pull rule is the parent's and applies to first legs only (completing a pair reduces risk whatever the perp did).

Charter and risk: the series are read from config universe.series_by_pod['P4'] and must equal the daily AAA series the
file declares, else it quotes nothing; never a rung with a YES bid under 0.05 or over 0.95; no market is quoted in the
last 10 minutes before its close (quotes are withdrawn 13 minutes out, one two-minute tick early, so nothing rests in
those 10); one event's worst case over every settlement value (resting orders counted as filled) is held under
`event_cap_usd`. Positions are held to the AAA print: no exits, no taking."""
import math

from engine.sdk import Strategy


class AaaPairMaker(Strategy):
    NAME = "AAA pair maker lock m1"
    POD = "P4"
    CADENCE = "fast"
    THESIS = ("The AAA gasoline and diesel daily ladders are the fund's most liquid books, but the plain pair maker's "
              "sets were two fills hours apart that locked the ladder's move, not the spread. Quoting a first leg only on a "
              "rung whose own book leaves lock_min after both best bids, and the second leg only at the price that locks "
              "lock_min, makes every completed set lock at least lock_min by construction; a first leg still alone after "
              "stale_min minutes is sold by taker inside the event cap. The counterparty is retail and hedger flow that "
              "crosses a wide book for its own reasons and pays the spread on both sides. It takes no view of the level: "
              "`fair` is the rung's own mid. Wrong if, over at least 20 closed event days, the pairs plus the exited and "
              "held first legs net at or below 0 after fees, OR fewer than 25% of first legs ever find their second leg "
              "inside stale_min, OR the stale exits cost more than the locked sets earn, OR fewer than 10 sets complete.")
    PARAMS = {"qty": 5, "mid_lo": 0.15, "mid_hi": 0.85, "yb_min": 0.05, "yb_max": 0.95, "min_close_min": 13.0,
              "max_rungs": 4, "max_lots_side": 10, "ttl": 6, "event_cap_usd": 60.0,
              "pull_bps": 25.0, "pull_min": 10.0, "pull_on": 1,
              "lock_min": 0.02, "stale_min": 20.0}
    BANDS = {"qty": [1, 10], "mid_lo": [0.10, 0.30], "mid_hi": [0.70, 0.90], "max_rungs": [1, 6],
             "max_lots_side": [5, 20], "ttl": [3, 8], "event_cap_usd": [0.0, 60.0], "pull_bps": [8.0, 60.0],
             "pull_min": [5.0, 20.0], "pull_on": [0, 1], "min_close_min": [12.0, 60.0],
             "lock_min": [0.01, 0.05], "stale_min": [10.0, 40.0]}

    # EVOLVE-BLOCK-START
    DECLARED = ("KXAAAGASD", "KXDIESELD")                  # the daily AAA series this file quotes
    PERP_OF = {"KXAAAGASD": "KXRBOBFUTURE", "KXDIESELD": "KXDIESELFUTURE"}
    MAX_REF_AGE_MIN = 45.0                                  # the oldest perp observation a move is read against

    def charter_series(self, ctx):
        """The daily AAA series of this desk's charter (config), or None when the file and the config disagree."""
        listed = ((ctx.cfg.get("universe") or {}).get("series_by_pod") or {}).get(self.POD) or []
        mine = tuple(s for s in listed if s in self.DECLARED)
        return mine if set(mine) == set(self.DECLARED) else None

    def worst_case(self, legs):
        """Worst loss in dollars over every AAA value, legs = (strike floor, 'Y' or 'N', qty, cost); orders as filled."""
        if not legs:
            return 0.0
        ks = sorted({k for k, _s, _q, _c in legs})
        pts = [ks[0] - 1.0] + [0.5 * (a + b) for a, b in zip(ks, ks[1:])] + [ks[-1] + 1.0]
        cost = sum(c for _k, _s, _q, c in legs)
        worst = 0.0
        for v in pts:
            pay = sum(q for k, s, q, _c in legs if (v > k) == (s == "Y"))
            worst = max(worst, cost - pay)
        return worst

    def event_legs(self, ctx, event, skip_mid=None, reduce=None):
        """(floor, side, qty, cost) for what is held and what rests (as filled) in one event.

        skip_mid: a market whose resting orders are about to be cancelled; reduce: {token: qty} sold by the exit being tested."""
        legs = []
        reduce = reduce or {}
        for tok, pos in ctx.positions.items():
            mm = pos.get("mm") or {}
            if mm.get("event") == event and pos.q > 0 and (mm.get("strike") or {}).get("floor") is not None:
                q = pos.q - reduce.get(tok, 0.0)
                if q > 1e-9:
                    legs.append((mm["strike"]["floor"], tok[-1], q, q * pos.avg + (pos.get("fee") or 0.0) * q / pos.q))
        for o in ctx.resting:
            mm = o.get("mm") or {}
            if o.side == "buy" and mm.get("event") == event and (mm.get("strike") or {}).get("floor") is not None \
                    and o.inst[:-2] != skip_mid:
                legs.append((mm["strike"]["floor"], o.inst[-1], o.qty, o.qty * o.limit))
        return legs

    # ---- lots: FIFO bookkeeping of what is held on each rung, rebuilt from the positions every tick -------------
    @staticmethod
    def lot_tot(lots):
        return sum(l[1] for l in lots)

    @staticmethod
    def lot_drop(lots, skip, x):
        """Remove x contracts from lots (oldest first) after leaving the first `skip` contracts (the paired ones) alone."""
        out, seen, left = [], 0.0, x
        for t, q, px in lots:
            inside = max(0.0, min(q, skip - seen))
            seen += q
            cut = min(q - inside, left)
            left -= cut
            if q - cut > 1e-9:
                out.append([t, q - cut, px])
        return out

    def sync_lots(self, ctx, m, posd):
        """Lots held on one rung, {'Y': [[t, q, px]..], 'N': [..]}, from the position changes seen since the last tick.

        t is the tick that first SAW the fill (two minutes late near a close, up to 30 minutes far from one)."""
        mem = ctx.memory.setdefault("lk", {})
        toks = {s: posd.get(m.token(s)) for s in ("Y", "N")}
        st = mem.get(m.id)
        if st is None:
            if not (toks["Y"] or toks["N"]):
                return None
            st = mem[m.id] = {"Y": [], "N": [], "q": {"Y": 0.0, "N": 0.0}, "a": {"Y": 0.0, "N": 0.0}, "ev": m.event}
        xo = ctx.memory.setdefault("xo", {}).pop(m.id, None)        # an exit ordered last tick: [qty, est. loss, event]
        xl = ctx.memory.setdefault("xl", {})
        for s in ("Y", "N"):
            q = float(toks[s].q) if toks[s] else 0.0
            a = float(toks[s].avg) if toks[s] else 0.0
            dq = q - st["q"][s]
            if dq > 1e-9:
                st[s].append([ctx.now, dq, round((q * a - st["q"][s] * st["a"][s]) / dq, 4)])
            elif dq < -1e-9:
                o = "N" if s == "Y" else "Y"
                ts, to = self.lot_tot(st[s]), self.lot_tot(st[o])
                st[s] = self.lot_drop(st[s], to if ts > to + 1e-9 else 0.0, -dq)
                if xo:
                    xl[xo[2]] = xl.get(xo[2], 0.0) + xo[1] * min(1.0, -dq / max(xo[0], 1e-9))
                    xo = None
            st["q"][s], st["a"][s] = q, a
            ex = self.lot_tot(st[s]) - q
            if ex > 1e-9:
                st[s] = self.lot_drop(st[s], 0.0, ex)
            elif ex < -1e-9:
                st[s].append([ctx.now, -ex, round(a, 4)])
        while len(xl) > 30:
            xl.pop(next(iter(xl)))
        return st

    def unmatched(self, st):
        """(side, [(t, q, px)..]) of the contracts of the bigger side that have no opposite contract (FIFO pairing)."""
        if st is None:
            return None, []
        ty, tn = self.lot_tot(st["Y"]), self.lot_tot(st["N"])
        s = "Y" if ty > tn + 1e-9 else ("N" if tn > ty + 1e-9 else None)
        if s is None:
            return None, []
        skip, seen, out = min(ty, tn), 0.0, []
        for t, q, px in st[s]:
            inside = max(0.0, min(q, skip - seen))
            seen += q
            if q - inside > 1e-9:
                out.append((t, q - inside, px))
        return s, out

    def lock_price(self, ctx, m, side2, px1, lock_min):
        """The second leg's limit: the highest tick price that leaves `lock_min` after px1 and both maker fees, or None
        when that price does not exist or would cross the ask (post-only): never a price that locks less."""
        tick = float(m.tick) if m.tick and 0.0 < float(m.tick) < 0.1 else 0.01
        f1 = ctx.fee(m.id, px1, 100, True) / 100.0
        t = math.floor((1.0 - px1 - f1 - lock_min) / tick + 1e-9) * tick
        while t >= tick - 1e-9 and 1.0 - px1 - f1 - t - ctx.fee(m.id, t, 100, True) / 100.0 < lock_min - 1e-9:
            t -= tick
        t = round(t, 4)
        ask = m.ya if side2 == "Y" else (None if m.yb is None else 1.0 - m.yb)
        if t < tick - 1e-9 or ask is None or t >= round(ask, 4) - 1e-9:
            return None
        return t

    def try_exit(self, ctx, m, s, unm, cap, stale_s, t_stop):
        """Taker sale of the unmatched lots older than stale_s, only inside the event cap: worst case of what remains plus
        the exit losses already booked in the event plus this exit's loss (bid, taker fee) must stay under event_cap_usd.
        Returns ('sold', qty), ('held', 0) or None (nothing stale)."""
        stale = [l for l in unm if ctx.now - l[0] >= stale_s]
        qs = int(sum(l[1] for l in stale) + 1e-9)
        if qs < 1 or m.close - ctx.now < t_stop:
            return None
        bid = m.yb if s == "Y" else (None if m.ya is None else round(1.0 - m.ya, 4))
        if not bid or bid <= 0.0:
            return ("held", 0)
        loss, left = 0.0, float(qs)
        for _t, q, px in stale:
            take = min(q, left)
            loss += take * (px - bid)
            left -= take
        loss = max(0.0, loss + ctx.fee(m.id, bid, qs, False))
        xl = ctx.memory.setdefault("xl", {})
        after = self.worst_case(self.event_legs(ctx, m.event, skip_mid=m.id, reduce={m.token(s): float(qs)}))
        if after + xl.get(m.event, 0.0) + loss > cap + 1e-9:
            return ("held", 0)
        ctx.sell(m.token(s), qs, limit=bid, tag="stale exit")
        ctx.memory.setdefault("xo", {})[m.id] = [float(qs), round(loss, 4), m.event]
        return ("sold", qs)

    def perp_mid_of(self, ctx, ticker):
        q = ctx.perp(ticker)
        if not q or not q.get("open"):
            return None
        return ctx.perp_mid(ticker)

    def pulled_sides(self, ctx):
        """{series: set of sides not to quote} from the perp move over the last pull_min minutes.

        Reads the perp mid of every tick this bot ran on (kept in ctx.memory) against the latest observation at least
        pull_min minutes old (and under MAX_REF_AGE_MIN); an older reference is read against a threshold scaled by
        sqrt(age / pull_min). Perp up: the NO bid (the YES ask) is the one informed takers hit; perp down: the YES bid."""
        p = self.p
        mem = ctx.memory.setdefault("pm", {})
        out, moves = {}, {}
        for ser in self.DECLARED:
            tkr = self.PERP_OF[ser]
            mid = self.perp_mid_of(ctx, tkr)
            obs = [o for o in mem.get(tkr, []) if ctx.now - o[0] <= 3600.0]
            out[ser] = set()
            if mid:
                ref = None
                for o in reversed(obs):
                    age = (ctx.now - o[0]) / 60.0
                    if age >= p.pull_min - 0.5:
                        ref = (o, age)
                        break
                if ref is not None and ref[1] <= self.MAX_REF_AGE_MIN and ref[0][1] > 0:
                    bps = (mid / ref[0][1] - 1.0) * 1e4
                    lim = p.pull_bps * math.sqrt(max(1.0, ref[1] / p.pull_min))
                    moves[tkr] = round(bps, 1)
                    if p.pull_on and bps > lim:
                        out[ser].add("N")
                    elif p.pull_on and bps < -lim:
                        out[ser].add("Y")
                obs.append([ctx.now, mid])
            mem[tkr] = obs[-40:]
        if moves:
            ctx.log("perp move bps " + " ".join(f"{k[2:6]} {v:+.0f}" for k, v in moves.items()))
        return out

    def on_tick(self, ctx):
        p = self.p
        lim = ctx.limits
        series = self.charter_series(ctx)
        if series is None:
            ctx.log("charter check failed: config series_by_pod does not hold the declared daily AAA series; no quotes")
            return
        pulled = self.pulled_sides(ctx)
        qty = max(1, int(p.qty))
        cap = min(float(p.event_cap_usd), 60.0)
        mid_lo, mid_hi = float(p.mid_lo), float(p.mid_hi)
        yb_lo, yb_hi = max(0.05, float(p.yb_min)), min(0.95, float(p.yb_max))
        t_stop = max(12.0, float(p.min_close_min)) * 60.0      # 10 minutes plus one 2-minute tick, so nothing rests in the last 10
        ttl = max(2, int(p.ttl))
        lock_min = max(0.01, float(p.lock_min))
        stale_s = max(0.0, float(p.stale_min)) * 60.0

        ladders = {}
        for m in ctx.markets:
            if m.series in series and m.close and m.close > ctx.now:
                ladders.setdefault(m.event, []).append(m)
        posd = ctx.positions
        for ev, rungs in ladders.items():                      # lots first: they read the position changes of the last tick
            for m in rungs:
                self.sync_lots(ctx, m, posd)
        lk = ctx.memory.setdefault("lk", {})
        for mid in list(lk):
            if not (posd.get(mid + ":Y") or posd.get(mid + ":N")):
                del lk[mid]

        # resting orders by (market id, side), so a quote at the right price keeps its place in the queue
        rest = {}
        for o in ctx.resting:
            if o.side == "buy":
                rest.setdefault((o.inst[:-2], o.inst[-1]), []).append(o)

        n1 = n2 = cancelled = kept = sold = held = 0
        for ev, rungs in ladders.items():
            ser = rungs[0].series
            want = {}                                       # (market id, side) -> (price, qty or None, market)
            flat = {}                                       # market id -> (|mid - 0.5|, market, {side: price}) first-leg candidates
            exited = set()
            for m in rungs:
                s, unm = self.unmatched(lk.get(m.id))
                if s is not None:                           # a first leg is held: exit it when stale, else lock its second leg
                    r = self.try_exit(ctx, m, s, unm, cap, stale_s, t_stop)
                    if r and r[0] == "sold":
                        sold += 1
                        exited.add(m.id)
                        continue
                    held += 1 if r else 0
                    if m.close - ctx.now < t_stop:
                        continue
                    side2 = "N" if s == "Y" else "Y"
                    u = int(sum(l[1] for l in unm) + 1e-9)
                    px2 = self.lock_price(ctx, m, side2, max(l[2] for l in unm), lock_min) if u >= 1 else None
                    if px2 is not None:
                        want[(m.id, side2)] = (px2, u, m)
                    continue
                yb, ya = m.yb, m.ya
                if (m.close - ctx.now < t_stop or (m.strike or {}).get("type") != "greater" or yb is None or ya is None
                        or not (0.0 < yb < ya < 1.0) or not (yb_lo <= yb <= yb_hi)
                        or not (mid_lo <= 0.5 * (yb + ya) <= mid_hi)):
                    continue
                px = {"Y": round(yb, 4), "N": round(1.0 - ya, 4)}
                fees = ctx.fee(m.id, px["Y"], 1, True) + ctx.fee(m.id, px["N"], 1, True)
                if px["Y"] + px["N"] + fees <= 0.99 - lock_min + 1e-9 and px["N"] > 0.0:
                    flat[m.id] = (abs(0.5 * (yb + ya) - 0.5), m, px)
            chosen = dict(sorted(flat.items(), key=lambda kv: kv[1][0])[: int(p.max_rungs)])
            for mid, (_d, m, px) in chosen.items():
                for side in ("Y", "N"):
                    if side not in pulled.get(ser, ()):
                        want[(mid, side)] = (px[side], None, m)
            for m in rungs:                                 # cancel what must not stay: closing, out of band, pulled, stale, wrong price
                for side in ("Y", "N"):
                    w = want.get((m.id, side))
                    for o in list(rest.get((m.id, side), [])):
                        if (w is None or abs(o.limit - w[0]) > 1e-6 or o.exp - ctx.tick < 2
                                or (w[1] is not None and abs(o.qty - w[1]) > 1e-6)):
                            ctx.cancel(o.id)
                            cancelled += 1
                            rest[(m.id, side)].remove(o)
            placed = []                                     # legs of the orders sent this tick (the broker has not seen them)
            for (mid, side), (price, q2, m) in sorted(want.items(), key=lambda kv: (kv[1][1] is None, kv[0])):
                if rest.get((mid, side)):
                    kept += 1
                    continue
                if lim.get("blocked"):
                    continue
                floor = m.strike["floor"]
                mid_px = 0.5 * (m.yb + m.ya)
                tok = m.token(side)
                if q2 is not None:                          # second leg: completes a pair, cannot raise the worst case
                    q = int(min(q2, max(0.0, ctx.cash) / max(price, 0.01)))
                    if q >= 1:
                        ctx.buy(tok, q, mid_px, limit=price, post_only=True, ttl=ttl, tag=f"lock {side}")
                        placed.append((floor, side, q, q * price))
                        n2 += 1
                    continue
                q = int(min(qty, p.max_lots_side - ctx.pos(tok)))
                for cap_usd in (lim.get("market_loss"), lim.get("subject_loss"), max(0.0, ctx.cash)):
                    if cap_usd is not None:
                        q = min(q, int(cap_usd / max(price, 0.01)))
                while q >= 1 and self.worst_case(self.event_legs(ctx, ev) + placed + [(floor, side, q, q * price)]) > cap + 1e-9:
                    q -= 1
                if q < 1:
                    continue
                ctx.buy(tok, q, mid_px, limit=price, post_only=True, ttl=ttl, tag=f"first {side}")
                placed.append((floor, side, q, q * price))
                n1 += 1
        ctx.log(f"events {len(ladders)} first {n1} second {n2} kept {kept} cancelled {cancelled} exits {sold} held {held} "
                f"pulled {sorted((k, sorted(v)) for k, v in pulled.items() if v)}")
    # EVOLVE-BLOCK-END
