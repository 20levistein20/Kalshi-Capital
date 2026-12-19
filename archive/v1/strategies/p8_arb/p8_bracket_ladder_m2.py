"""P8 Structural arb: bracket event vs threshold event on the same number (Research Bazaar STRUCTARB-002,
cross-event ladder-vs-bucket mapping).

Kalshi often lists one number twice: a bracket event ('between a and b') and a threshold event
('above x') that settle on the same index at the same instant (crypto hourlies and dailies, index
dailies; the engine's subject key U:<und>@<close> already joins them). The mapping
    P(a <= X <= b) = P(X > a') - P(X > b')      with a' ~ a and b' ~ b (strike fields, never tickers)
gives two three-leg locks:
  L1  YES bracket + YES above(b') + NO above(a')   pays >= 1;  cost ask_B + ask_U2 + 1 - bid_U1
  L2  NO bracket  + NO above(b')  + YES above(a')  pays >= 2;  cost 2 - bid_B - bid_U2 + ask_U1
Few participants watch both events, and the bracket books are the thin ones (fixed-width providers),
so the bracket drifts away from the threshold difference. Taker only, all three legs in one tick at
displayed size, only when the set clears fees by min_net. Strike ends that differ by at most match_tol
(a cent on an index) are treated as the same point: the engine's exact worst case still counts that
sliver, so sizing stays inside the gate. Fair for each leg is the identity-consistent price (the gap
split evenly). Holds to settlement inside max_days; a set the gate trimmed is evened out next tick.
Series are matched exactly, in fixed pairs (KXBTC brackets with KXBTCD thresholds, KXETH/KXETHD,
KXINX/KXINXU, KXNASDAQ100/KXNASDAQ100U): a prefix would also catch path-dependent or other-horizon
series (KXBTCMAXY, KXBTC15M, KXINXY...) that are not the same terminal number. A set with a leg still
held is never taken again: the paper broker does not deplete displayed size, so re-taking one stale
cross every tick books liquidity that is not there.

m1 (one change, inside the block): every leg is priced from the book the broker fills against (depth `lv`
when the engine attached it, else the summary quote), never from the summary when depth exists. In P8-01's
first 8 days all 5 partial sets on 12-09 missed the bracket leg, never a threshold leg: other pods watch the
crypto brackets, so the engine fills them from depth fetched later in the ~87 s tick than the summary quote
the parent priced from; the bracket order missed silently and even_out dumped the two filled legs at the bid.

m2 (one change, inside the block): a set fires only when every one of its legs carries depth `lv` this tick
(one book vintage, the one the broker fills from) at a size inside that depth on every leg (q <= take_frac x
the top depth level, take_frac = the broker's fill fraction). A candidate with any leg on the summary quote is
skipped and its legs are watched for the next tick, best gross gaps first, inside the 20-market watch cap.
CRO, P8-01 post-mortem: on the 34 slow ticks of 12-09, gaps priced with the bracket on depth and the thresholds
on the older summary were all mixed-vintage (27 gross >= 3c), while triples with all legs on depth showed 0.
"""
import bisect
import math

from engine.sdk import Strategy


def horizon_ok(m, now, days):
    t = m.get("exp") or m.get("close")
    return t is not None and t > now and t - now <= days * 86400.0


def near(a, b, tol):
    return abs(a - b) <= tol + 1e-9 * max(1.0, abs(a))


class BracketLadder(Strategy):
    NAME = "Bracket vs threshold lock m2"
    POD = "P8"
    CADENCE = "fast"
    THESIS = ("The same index is listed as a bracket event and a threshold event, and almost nobody quotes them "
              "together: thin bracket books from fixed-width providers drift away from the difference of two liquid "
              "threshold strikes. When bracket + above(b) - above(a) is mispriced by more than three taker fees we "
              "buy the three-leg set that pays a fixed amount in every outcome. The other side is the stale bracket "
              "quote or the taker who moved one event and not the other. Wrong if after 21 days fewer than 5 sets "
              "clear 1c net at displayed size, or after 30 executed sets realised net per set is below +0.5c, or a "
              "set settles below its locked payout (mapping or strike error: hard stop).")
    PARAMS = {
        "pairs": {"KXBTC": "KXBTCD", "KXETH": "KXETHD", "KXINX": "KXINXU", "KXNASDAQ100": "KXNASDAQ100U"},
        "max_days": 14,
        "match_tol": 0.011,
        "min_net": 0.01,
        "min_px": 0.03,
        "max_px": 0.97,
        "take_frac": 0.5,
        "max_qty": 250,
        "risk_frac": 0.5,
        "max_cash_frac": 0.2,
        "max_sets_per_tick": 3,
    }

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        p = self.p
        sets = ctx.memory.setdefault("sets", {})
        self.even_out(ctx, sets)
        if ctx.limits.blocked:
            return
        pairs = dict(p.pairs or {})
        thresholds = set(pairs.values())
        subj = {}
        for m in ctx.markets:
            ser = m.series or ""
            if (ser not in pairs and ser not in thresholds) or m.status not in (None, "active"):
                continue
            if not horizon_ok(m, ctx.now, p.max_days):
                continue
            s = m.strike or {}
            if ser in pairs and s.get("type") == "between" and s.get("floor") is not None and s.get("cap") is not None:
                subj.setdefault(ctx.subject(m), ([], []))[0].append(m)
            elif ser in thresholds and s.get("type") in ("greater", "greater_or_equal") and s.get("floor") is not None:
                subj.setdefault(ctx.subject(m), ([], []))[1].append(m)
        found = []
        for key in sorted(subj):
            brackets, ups = subj[key]
            if not brackets or not ups:
                continue
            ups = sorted(ups, key=lambda u: (u.strike["floor"], u.id))
            floors = [u.strike["floor"] for u in ups]
            for b in sorted(brackets, key=lambda x: x.id):
                if not any(v is not None and p.min_px <= v <= p.max_px for v in (b.yb, b.ya)):
                    continue
                u1 = self.match(ups, floors, b.strike["floor"], b, pairs[b.series])
                u2 = self.match(ups, floors, b.strike["cap"], b, pairs[b.series])
                if u1 is None or u2 is None or u1.id == u2.id:
                    continue
                c = self.locks(b, u1, u2)
                if c is not None:
                    found.append(c)
        found.sort(key=lambda c: (-c[0], c[1][0][0].id))
        owner = {t: k for k in sets for t in k.split("|")}
        used, n, live = set(), 0, []
        for gross, legs, kind in found:
            key = "|".join(sorted(m.token(s) for m, s, _, _, _ in legs))
            ids = {m.id for m, *_ in legs}
            if ids & used or any(owner.get(m.token(s), key) != key for m, s, _, _, _ in legs):
                continue
            if any(ctx.pos(m.token(side)) > 0 for m, *_ in legs for side in ("Y", "N")):
                continue                                   # still held: the same cross is not new liquidity
            live.append(legs)
            if not all(m.get("lv") for m, *_ in legs):
                continue                                   # m2: a leg on the summary quote: watch it, never fire
            if n >= p.max_sets_per_tick:
                continue
            q = self.size(ctx, legs)                       # <= take_frac x top depth size on every leg
            if q < 1:
                continue
            net = gross - sum(ctx.fee(m.id, px, q) for m, s, px, sz, f in legs) / q
            if net < p.min_net:
                continue
            for m, s, px, sz, f in legs:
                ctx.buy(m.token(s), q, f, limit=px, tag=kind)
            sets[key] = max(m.close or 0 for m, *_ in legs)
            used |= ids
            n += 1
            ctx.log(f"{kind} {legs[0][0].id[2:40]} x{q} net {net * 100:.1f}c/set")
        self.watch_legs(ctx, live)

    def watch_legs(self, ctx, live, cap=20):
        """m2: keep depth on the legs of the best candidate sets (gross order). ctx.watch appends new markets
        and keeps the newest `cap`, so ctx.memory mirrors that list: a new market goes in only if everything it
        pushes out is no longer wanted or ranks below it, so wanted legs are not evicted in turn. A leg another
        bot already keeps on depth is not given a slot."""
        mine = [x for x in ctx.memory.get("watch") or [] if isinstance(x, str)]
        rank = {}
        for legs in live:
            for m, *_ in legs:
                if m.id not in rank and (not m.get("lv") or m.id in mine):
                    rank[m.id] = len(rank)
        new = [x for x in rank if x not in mine][:cap]
        k = len(new)
        while k > 0:
            out = mine[:max(0, len(mine) + k - cap)]
            if all(rank.get(x, len(rank) + cap) > rank[new[k - 1]] for x in out):
                break
            k -= 1
        if k:
            ctx.watch(*new[:k])
            mine = (mine + new[:k])[-cap:]
            ctx.log(f"watch +{k} legs: sets not all on depth")
        ctx.memory["watch"] = mine

    def match(self, ups, floors, x, b, series):
        """Threshold market of the paired series, in another event, whose floor is within match_tol of x."""
        tol = self.p.match_tol + 1e-9 * max(1.0, abs(x))
        best = None
        for i in range(bisect.bisect_left(floors, x - tol), bisect.bisect_right(floors, x + tol)):
            u, f = ups[i], floors[i]
            if u.series == series and u.event != b.event and near(f, x, self.p.match_tol):
                if best is None or abs(f - x) < abs(best.strike["floor"] - x):
                    best = u
        return best

    @staticmethod
    def top(m, side, want):
        """Best (px, size) on the book the broker fills against (m1): depth when the engine attached it
        (any bot in the fund holds or watches the market), else the summary quote. Mirrors broker.levels."""
        lv = m.get("lv")
        if lv:
            raw = lv.get(("yes" if side == "Y" else "no") if want == "bid" else ("no" if side == "Y" else "yes")) or []
            for px, sz in raw:
                if sz and sz > 0 and 0 < px < 1:
                    return (float(px) if want == "bid" else round(1.0 - float(px), 6)), float(sz)
            return None, None
        if want == "ask":
            return m.ask(side), m.ask_size(side)
        return m.bid(side), m.bid_size(side)

    def locks(self, b, u1, u2):
        p = self.p
        out = []
        bya, byas = self.top(b, "Y", "ask")
        bna, bnas = self.top(b, "N", "ask")
        u2ya, u2yas = self.top(u2, "Y", "ask")
        u2na, u2nas = self.top(u2, "N", "ask")
        u1ya, u1yas = self.top(u1, "Y", "ask")
        u1na, u1nas = self.top(u1, "N", "ask")
        if bya is not None and u2ya is not None and u1na is not None:
            g = 1.0 - (bya + u2ya + u1na)
            out.append((g, [(b, "Y", bya, byas, bya + g / 3.0), (u2, "Y", u2ya, u2yas, u2ya + g / 3.0),
                            (u1, "N", u1na, u1nas, 1.0 - u1na - g / 3.0)], "lock-yes-bracket"))
        if bna is not None and u2na is not None and u1ya is not None:
            g = 2.0 - (bna + u2na + u1ya)
            out.append((g, [(b, "N", bna, bnas, 1.0 - bna - g / 3.0),
                            (u2, "N", u2na, u2nas, 1.0 - u2na - g / 3.0),
                            (u1, "Y", u1ya, u1yas, u1ya + g / 3.0)], "lock-no-bracket"))
        out = [o for o in out if o[0] > p.min_net and all(p.min_px <= px <= p.max_px and sz and sz > 0
                                                            for _, _, px, sz, _ in o[1])]
        if not out:
            return None
        g, legs, kind = max(out, key=lambda o: o[0])
        return g, [(m, s, px, sz, min(0.999, max(0.001, f))) for m, s, px, sz, f in legs], kind

    def size(self, ctx, legs):
        p = self.p
        lim = ctx.limits
        held = ctx.positions
        q, costs = p.max_qty, []
        for m, s, px, sz, f in legs:
            c = ctx.cost_per(m.id, px)
            used = sum(pp.q * pp.avg for t, pp in held.items() if t[:-2] == m.id)
            q = min(q, math.floor(p.take_frac * sz), math.floor((p.risk_frac * (lim.market_loss or 0.0) - used) / max(c, 1e-6)))
            costs.append(c)
        q = min(q, math.floor(p.risk_frac * (lim.subject_loss or 0.0) / max(sum(costs), 1e-6)),
                math.floor(p.max_cash_frac * max(0.0, ctx.cash) / max(sum(costs), 1e-6)))
        return int(max(0, q))

    def even_out(self, ctx, sets):
        for key in sorted(sets):
            toks = key.split("|")
            qs = [ctx.pos(t) for t in toks]
            if all(q <= 0 for q in qs):
                if ctx.now > sets[key] or ctx.get(toks[0]) is None:
                    del sets[key]
                continue
            lo = min(qs)
            for t, q in zip(toks, qs):
                m = ctx.get(t)
                if q - lo >= 1 and m is not None and m.status in (None, "active") and m.bid(t[-1]):
                    ctx.sell(t, math.floor(q - lo), tag="even out set")
    # EVOLVE-BLOCK-END
