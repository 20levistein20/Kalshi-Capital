"""P5 Macro: Fed ladder against decision buckets, one FOMC meeting = one number (idea MACRO-001).

KXFED-<mtg> ("upper bound above K% after the meeting") and the mutually exclusive KXFEDDECISION-<mtg>
buckets (C26 = cut >25bp, C25, H0, H25, H26 = hike >25bp) price the same number. Given the current
upper bound U, every ladder strike that no bucket straddles is an exact sum of buckets, e.g. with
U = 4.00: T4.25 = H26, T4.00 = H25 + H26, T3.75 = 1 - C25 - C26. When one book reprices on news and
the other lags, a basket that pays a constant amount in every outcome (ladder YES + bucket NOs, or
ladder NO + bucket YESes, or the complement versions) costs less than that constant net of taker fees.

U is never hard-coded: each tick it is the strike that makes the two books agree best (median error
across the mapped strikes), and the bot stands aside unless that fit is tight and unambiguous. Both
legs are taken at the displayed top of book, sized to half the displayed size (the broker's fill rule)
and inside the risk limits; a basket whose legs filled unevenly is flattened to the hedged size on the
next tick. Hedged baskets are held to settlement, so only meetings closing within 14 days are traded.
"""
import re

from engine.sdk import Strategy

BUCKET_CODE = re.compile(r"^([CH])(\d{1,3})$")


class FedIdentity(Strategy):
    NAME = "Fed ladder-decision identity"
    POD = "P5"
    CADENCE = "fast"
    THESIS = ("MACRO-001. KXFED upper-bound strikes are exact sums of KXFEDDECISION buckets for the same "
              "meeting, given the current range (inferred from the books each tick). Liquidity is segmented: "
              "retail flow goes to the decision buckets while fewer makers quote the ladder, so after a data "
              "print or a Fed speaker one book's resting quotes lag. The other side is that stale resting quote; "
              "we buy the constant-payout basket below its payout net of both taker fees. Wrong if any settled "
              "basket pays other than its constant, if fewer than 8 qualifying violations appear across the Dec "
              "2026 and Jan 2027 meetings, or if realised net after 20 baskets is below +0.5c per contract.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "ladder": "KXFED",            # live series names (exact match, not prefix)
        "buckets": "KXFEDDECISION",
        "upper_bound": None,          # optional operator override of the current upper bound (%)
        "max_days": 14,               # hold to settlement only inside the evaluation window
        "min_left_s": 900,            # never take in the last 15 minutes before close
        "min_net": 0.01,              # required net per basket unit after all fees
        "min_qty": 10,
        "max_qty": 200,
        "min_px": 0.02,               # no legs in sub-2c / supra-98c levels
        "max_px": 0.98,
        "fit_max": 0.15,              # largest ladder-vs-bucket gap accepted under the inferred U
        "fit_gap": 0.30,              # runner-up U must miss some strike by this much more
        "fit_spread": 0.10,           # ladder strikes wider than this are not used to fit U
        "mkt_frac": 0.005,            # own cap per market, fraction of bot equity
        "subj_frac": 0.015,           # own cap per subject, fraction of bot equity
        "max_baskets": 6,
    }

    def on_tick(self, ctx):
        mem = ctx.memory
        baskets = mem.setdefault("baskets", [])
        self.reconcile(ctx, baskets)
        if ctx.limits.blocked:
            return
        ladders, books = {}, {}
        for m in sorted(ctx.markets, key=lambda x: x.id):
            key = self.meeting(m)
            if key is None or m.close is None:
                continue
            left = m.close - ctx.now
            if left < self.p.min_left_s or left > self.p.max_days * 86400:
                continue
            if m.series == self.p.ladder:
                s = m.strike or {}
                if s.get("type") in ("greater", "greater_or_equal") and s.get("floor") is not None:
                    ladders.setdefault(key, []).append(m)
            elif m.series == self.p.buckets:
                books.setdefault(key, []).append(m)
        used = {t for b in baskets for t in b["t"]}
        for key in sorted(ladders):
            if len(baskets) >= self.p.max_baskets:
                break
            buckets = self.parse_buckets(books.get(key) or [])
            if buckets is None:
                continue
            u = self.infer_upper(ctx, ladders[key], buckets)
            if u is None:
                continue
            for lm in sorted(ladders[key], key=lambda x: x.strike["floor"]):
                if len(baskets) >= self.p.max_baskets:
                    break
                yes_set = self.mapped(lm.strike["floor"], u, buckets)
                if yes_set is None:
                    continue
                plan = self.best_basket(ctx, lm, buckets, yes_set, used)
                if plan is None:
                    continue
                net, qty, legs = plan
                for mk, side, px, fair in legs:
                    ctx.buy(mk.token(side), qty, fair, limit=px, tag="fed-identity")
                toks = [mk.token(side) for mk, side, _, _ in legs]
                used |= set(toks)
                baskets.append({"t": toks, "q": qty, "ts": ctx.now, "u": u})
                ctx.log(f"basket {lm.id} U={u:.2f} x{qty} net {net:.3f}/unit")

    # ------------------------------------------------------------------ structure
    def meeting(self, m):
        ev = (m.event or "").split(":", 1)[-1]
        parts = ev.split("-", 1)
        return parts[1] if len(parts) == 2 and parts[1] else None

    def parse_buckets(self, ms):
        """[(market, lo_bp, hi_bp)] covering every outcome exactly once, or None."""
        if len(ms) < 3:
            return None
        out, exact, low_open, high_open = [], [], None, None
        for m in ms:
            if m.mx != 1:
                return None
            g = BUCKET_CODE.match(m.id.rsplit("-", 1)[-1])
            if g is None:
                return None
            sign = -1 if g.group(1) == "C" else 1
            n = int(g.group(2))
            if n % 25 == 0:
                exact.append(sign * n)
                out.append((m, sign * n, sign * n))
            else:
                mag = (n // 25 + 1) * 25
                if sign < 0:
                    if low_open is not None:
                        return None
                    low_open = mag
                    out.append((m, -10 ** 6, -mag))
                else:
                    if high_open is not None:
                        return None
                    high_open = mag
                    out.append((m, mag, 10 ** 6))
        if low_open is None or high_open is None or not exact:
            return None
        exact.sort()
        grid = list(range(exact[0], exact[-1] + 25, 25))
        if exact != grid or -low_open != exact[0] - 25 or high_open != exact[-1] + 25:
            return None
        return out

    def mapped(self, strike, u, buckets):
        """Ids of the buckets whose outcome makes 'upper bound > strike' YES, or None if one straddles."""
        k_bp = round((strike - u) * 100)
        yes = []
        for m, lo, hi in buckets:
            if lo > k_bp:
                yes.append(m.id)
            elif hi > k_bp:
                return None
        return yes

    # ------------------------------------------------------------------ inferring U
    def mid(self, m):
        b = m.yb if m.yb is not None else 0.0
        a = m.ya if m.ya is not None else 1.0
        return 0.5 * (a + b)

    def infer_upper(self, ctx, ladder, buckets):
        """The current upper bound: every quoted strike must sit within fit_max of the interval the
        buckets imply for it (a straddling bucket widens the interval), and every other candidate
        must miss some strike by fit_gap more. A stale quote is cents; a wrong U is tens of cents."""
        mids = {m.id: self.mid(m) for m, _, _ in buckets}
        cands = [self.p.upper_bound] if self.p.upper_bound is not None else sorted({m.strike["floor"] for m in ladder})
        scores = []
        for u in cands:
            worst, n = 0.0, 0
            for lm in ladder:
                if lm.yb is None or lm.ya is None or lm.ya - lm.yb > self.p.fit_spread:
                    continue
                k_bp = round((lm.strike["floor"] - u) * 100)
                lo = sum(mids[m.id] for m, a, _ in buckets if a > k_bp)
                hi = lo + sum(mids[m.id] for m, a, b in buckets if a <= k_bp < b)
                x = self.mid(lm)
                worst = max(worst, lo - x, x - hi)
                n += 1
            if n >= 2:
                scores.append((round(worst, 6), u))
        if not scores:
            return None
        scores.sort()
        best, u = scores[0]
        if best > self.p.fit_max:
            return None
        if len(scores) > 1 and scores[1][0] < best + self.p.fit_gap:
            return None
        return u

    # ------------------------------------------------------------------ baskets
    def exposure(self, ctx):
        by_m, by_s = {}, {}
        for tok, pos in ctx.positions.items():
            c = pos.q * pos.avg
            mid = tok[:-2]
            by_m[mid] = by_m.get(mid, 0.0) + c
            by_s[pos.subj] = by_s.get(pos.subj, 0.0) + c
        for o in ctx.resting:
            if o.side == "buy":
                c = o.qty * o.limit
                mid = o.inst[:-2]
                by_m[mid] = by_m.get(mid, 0.0) + c
                by_s[o.subj] = by_s.get(o.subj, 0.0) + c
        return by_m, by_s

    def best_basket(self, ctx, lm, buckets, yes_set, used):
        ys = set(yes_set)
        inside = [m for m, _, _ in buckets if m.id in ys]
        outside = [m for m, _, _ in buckets if m.id not in ys]
        if not inside or not outside:
            return None
        # each variant: (ladder side, bucket side, bucket legs, constant payout)
        variants = [("Y", "Y", outside, 1.0), ("Y", "N", inside, float(len(inside))),
                    ("N", "Y", inside, 1.0), ("N", "N", outside, float(len(outside)))]
        mids = {m.id: self.mid(m) for m, _, _ in buckets}
        s_in = sum(mids[m.id] for m in inside)
        p_star = min(0.999, max(0.001, 0.5 * (self.mid(lm) + s_in)))
        eq = max(0.0, ctx.equity or 0.0)
        cap_m = min(ctx.limits.market_loss or 0.0, self.p.mkt_frac * eq)
        cap_s = min(ctx.limits.subject_loss or 0.0, self.p.subj_frac * eq)
        by_m, by_s = self.exposure(ctx)
        best = None
        for lside, bside, legs_b, payout in variants:
            legs = [(lm, lside)] + [(m, bside) for m in legs_b]
            quotes = []
            for m, side in legs:
                if m.token(side) in used:
                    quotes = None
                    break
                px, sz = m.ask(side), m.ask_size(side)
                if px is None or not sz or px < self.p.min_px or px > self.p.max_px:
                    quotes = None
                    break
                quotes.append((m, side, px, sz))
            if not quotes:
                continue
            qty = min(int(0.5 * sz) for _, _, _, sz in quotes)
            qty = min(qty, int(self.p.max_qty))
            subj_cost = {}
            for m, side, px, _ in quotes:
                per = px + ctx.fee(m.id, px, 100) / 100.0
                qty = min(qty, int(max(0.0, cap_m - by_m.get(m.id, 0.0)) / per))
                sk = ctx.subject(m)
                subj_cost[sk] = subj_cost.get(sk, 0.0) + per
            for sk, per in subj_cost.items():
                qty = min(qty, int(max(0.0, cap_s - by_s.get(sk, 0.0)) / per))
            if qty < self.p.min_qty:
                continue
            cost = sum(qty * px + ctx.fee(m.id, px, qty) for m, _, px, _ in quotes)
            net = payout - cost / qty
            if net < self.p.min_net or (best is not None and net <= best[0]):
                continue
            out = []
            for m, side, px, _ in quotes:
                if m.id == lm.id:
                    fair = p_star
                elif m.id in ys:
                    fair = mids[m.id] * p_star / s_in if s_in > 0 else p_star / len(inside)
                else:
                    rest = 1.0 - s_in
                    fair = mids[m.id] * (1.0 - p_star) / rest if rest > 0 else (1.0 - p_star) / len(outside)
                out.append((m, side, px, min(1.0, max(0.0, fair))))
            best = (net, qty, out)
        return best

    def reconcile(self, ctx, baskets):
        """Flatten legs that filled beyond the hedged size; drop baskets that have settled."""
        keep = []
        for b in baskets:
            if b["ts"] >= ctx.now:
                keep.append(b)
                continue
            qs = [ctx.pos(t) for t in b["t"]]
            if max(qs) < 1:
                continue
            live = [ctx.get(t) for t in b["t"]]
            if any(m is None or m.stale or (m.close or 0) <= ctx.now for m in live):
                keep.append(b)            # a leg has closed: hold the rest to settlement
                continue
            h = min(qs)
            for t, q in zip(b["t"], qs):
                if q - h >= 1:
                    ctx.sell(t, q - h, tag="fed-identity flatten")
            if h >= 1:
                b["q"] = h
                keep.append(b)
        baskets[:] = keep
    # EVOLVE-BLOCK-END
