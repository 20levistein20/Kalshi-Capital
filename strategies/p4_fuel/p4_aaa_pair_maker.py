"""AAA retail gasoline and diesel DAILY ladders: a post-only pair maker with one pull rule.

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

Charter and risk: the series are read from config universe.series_by_pod['P4'] and must equal the daily AAA series the
file declares, else it quotes nothing; never a rung with a YES bid under 0.05 or over 0.95; no market is quoted in the
last 10 minutes before its close (quotes are withdrawn 13 minutes out, one two-minute tick early, so nothing rests in
those 10); one event's worst case over every settlement value (resting orders counted as filled) is held under
`event_cap_usd`. Positions are held to the AAA print: no exits, no taking."""
import math

from engine.sdk import Strategy


class AaaPairMaker(Strategy):
    NAME = "AAA daily pair maker"
    POD = "P4"
    CADENCE = "fast"
    THESIS = ("The AAA gasoline and diesel daily ladders are the fund's most liquid books: buy and sell flow is about "
              "balanced and over half the two-sided books are one tick wide with no maker fee, so a post-only bid on both "
              "the YES and the NO side of a mid-priced rung is paid the half-spread whenever BOTH sides fill and the pair "
              "locks 1.00 minus the two prices; the other side is balanced retail and hedger flow that crosses the book "
              "for its own reasons. What it can lose is the naked leg (one side fills, the AAA print then decides) and "
              "the quote run over by a wholesale move, which is why a side is pulled when the RBOB or diesel perp has "
              "moved. It takes no view of the level: `fair` is the rung's own mid. Wrong if, over at least 20 closed "
              "event days, the completed YES+NO pairs lock under +0.3c a set, OR the naked remainder loses more than "
              "the pairs earn (net per contract after fees at or below 0), OR the pull rule does not reduce the naked "
              "loss against the same file with it off, OR fewer than 25% of rung-quotes ever complete a pair (the "
              "quote is only ever filled one side, i.e. adverse selection).")
    PARAMS = {"qty": 5, "mid_lo": 0.15, "mid_hi": 0.85, "yb_min": 0.05, "yb_max": 0.95, "min_close_min": 13.0,
              "max_rungs": 4, "max_lots_side": 10, "ttl": 6, "event_cap_usd": 60.0,
              "pull_bps": 25.0, "pull_min": 10.0, "pull_on": 1}
    BANDS = {"qty": [1, 10], "mid_lo": [0.10, 0.30], "mid_hi": [0.70, 0.90], "max_rungs": [1, 6],
             "max_lots_side": [5, 20], "ttl": [3, 8], "event_cap_usd": [0.0, 60.0], "pull_bps": [8.0, 60.0],
             "pull_min": [5.0, 20.0], "pull_on": [0, 1], "min_close_min": [12.0, 60.0]}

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

    def event_legs(self, ctx, event):
        """(floor, side, qty, cost) for what is held and what rests (as filled) in one event."""
        legs = []
        for tok, pos in ctx.positions.items():
            mm = pos.get("mm") or {}
            if mm.get("event") == event and pos.q > 0 and (mm.get("strike") or {}).get("floor") is not None:
                legs.append((mm["strike"]["floor"], tok[-1], pos.q, pos.q * pos.avg + (pos.get("fee") or 0.0)))
        for o in ctx.resting:
            mm = o.get("mm") or {}
            if o.side == "buy" and mm.get("event") == event and (mm.get("strike") or {}).get("floor") is not None:
                legs.append((mm["strike"]["floor"], o.inst[-1], o.qty, o.qty * o.limit))
        return legs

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

        ladders = {}
        for m in ctx.markets:
            if m.series in series and m.close and m.close > ctx.now:
                ladders.setdefault(m.event, []).append(m)

        # resting orders by (market id, side), so a quote at the right price keeps its place in the queue
        rest = {}
        for o in ctx.resting:
            if o.side == "buy":
                rest.setdefault((o.inst[:-2], o.inst[-1]), []).append(o)

        posted = cancelled = kept = 0
        for ev, rungs in ladders.items():
            ser = rungs[0].series
            quotable = {}                                   # market id -> (|mid - 0.5|, market, {side: price})
            for m in rungs:
                yb, ya = m.yb, m.ya
                if (m.close - ctx.now < t_stop or (m.strike or {}).get("type") != "greater" or yb is None or ya is None
                        or not (0.0 < yb < ya < 1.0) or not (yb_lo <= yb <= yb_hi)
                        or not (mid_lo <= 0.5 * (yb + ya) <= mid_hi)):
                    continue
                px = {"Y": round(yb, 4), "N": round(1.0 - ya, 4)}
                locked = 1.0 - px["Y"] - px["N"] - ctx.fee(m.id, px["Y"], 1, True) - ctx.fee(m.id, px["N"], 1, True)
                if locked > 0.0 and px["N"] > 0.0:
                    quotable[m.id] = (abs(0.5 * (yb + ya) - 0.5), m, px)
            chosen = dict(sorted(quotable.items(), key=lambda kv: kv[1][0])[: int(p.max_rungs)])
            for m in rungs:                                 # cancel what must not stay: closing, out of band, pulled, stale
                for side in ("Y", "N"):
                    row = chosen.get(m.id)
                    want = row is not None and side not in pulled.get(ser, ())
                    for o in list(rest.get((m.id, side), [])):
                        if not want or abs(o.limit - row[2][side]) > 1e-6 or o.exp - ctx.tick < 2:
                            ctx.cancel(o.id)
                            cancelled += 1
                            rest[(m.id, side)].remove(o)
            placed = []                                     # legs of the orders sent this tick (the broker has not seen them)
            for _d, m, px in sorted(chosen.values(), key=lambda r: r[0]):
                mid = 0.5 * (m.yb + m.ya)
                floor = m.strike["floor"]
                for side in ("Y", "N"):
                    if side in pulled.get(ser, ()):
                        continue
                    if rest.get((m.id, side)):
                        kept += 1
                        continue
                    if lim.get("blocked"):
                        continue
                    tok = m.token(side)
                    q = int(min(qty, p.max_lots_side - ctx.pos(tok)))
                    for cap_usd in (lim.get("market_loss"), lim.get("subject_loss"), max(0.0, ctx.cash)):
                        if cap_usd is not None:
                            q = min(q, int(cap_usd / max(px[side], 0.01)))
                    while q >= 1 and self.worst_case(self.event_legs(ctx, ev) + placed
                                                     + [(floor, side, q, q * px[side])]) > cap + 1e-9:
                        q -= 1
                    if q < 1:
                        continue
                    ctx.buy(tok, q, mid, limit=px[side], post_only=True, ttl=ttl, tag=f"pair {side}")
                    placed.append((floor, side, q, q * px[side]))
                    posted += 1
        ctx.log(f"events {len(ladders)} posted {posted} kept {kept} cancelled {cancelled} "
                f"pulled {sorted((k, sorted(v)) for k, v in pulled.items() if v)}")
    # EVOLVE-BLOCK-END
