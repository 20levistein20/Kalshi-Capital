"""P5 Macro: maker quotes in the thin CPI combo cells, bounded by the liquid marginal ladders (MACRO-002).

KXCPICOMBO-<mon> lists mutually exclusive cells "headline MoM bucket x core MoM bucket" with 7-10c
spreads, while the marginals trade at 1c in KXCPI-<mon> (headline "above x%") and KXCPICORE-<mon>.
For any joint distribution a cell's probability lies inside the Frechet bounds
    max(0, pH + pC - 1) <= P(cell) <= min(pH, pC)
where pH, pC are the cell's headline and core bucket probabilities read off the ladders (e.g. core
exactly 0.2 = P(core > 0.1) - P(core > 0.2)). When one marginal is near certain (Nov 2026: headline
<= 0.1 at ~98.5%) the band is a couple of cents wide, so the cell is priced by the ladders with no
model of the headline-core correlation. We rest post-only quotes outside that band by `edge`, and only
where they improve the combo's own spread; held inventory is offered back as post-only sells.

Quotes are refreshed every 30 minutes and at once if an anchor mid moves 3c; a cell whose prints
trade beyond our band is left alone for an hour; everything is cancelled an hour before close (the
combo closes minutes before the 08:30 ET print). Cell codes are read from the ticker suffix
(<HH><CC><E|A|B>: two-digit tenths for headline and core; the letter is the core relation); an event
whose codes do not parse into a consistent grid is not quoted.
"""
import math
import re

from engine.sdk import Strategy

CELL = re.compile(r"^(\d{2})(\d{2})([EAB])$")


class CpiComboMaker(Strategy):
    NAME = "CPI combo Frechet maker"
    POD = "P5"
    CADENCE = "fast"
    THESIS = ("MACRO-002. Combo takers wanting joint headline-and-core exposure cross 7-10c spreads in "
              "KXCPICOMBO because few makers keep 16 thin books, while the marginals trade at 1c in KXCPI and "
              "KXCPICORE. The Frechet bounds of the two marginals pin each cell to a 1-3c band when one "
              "marginal is near certain; we quote post-only outside that band and inside the combo spread, so "
              "the retail combo taker is on the other side. Wrong if, after 60 combo fills or three monthly "
              "releases, the average fill-to-settlement edge is below +1c per contract, or fewer than 15 fills "
              "occur across the Dec 2026 and Jan 2027 releases.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "combo": "KXCPICOMBO",
        "head": "KXCPI",
        "core": "KXCPICORE",
        "max_days": 14,
        "stop_min": 60,            # pull everything this long before the combo closes
        "max_band": 0.04,          # quote only cells whose Frechet band is this narrow
        "edge": 0.03,              # quotes sit this far outside the band
        "min_edge": 0.015,         # net of maker fee, against the band edge
        "anchor_spread": 0.04,     # ladder strikes wider than this are not anchors
        "anchor_move": 0.03,       # requote at once if an anchor mid moved this much
        "requote_s": 1800,
        "fade_s": 3600,
        "qty": 30,
        "cell_frac": 0.005,        # own cap per cell, fraction of equity
        "event_frac": 0.015,       # own cap per combo event
        "max_quotes": 12,
        "min_px": 0.03,
        "max_px": 0.97,
        "ttl": 2,
    }

    def on_tick(self, ctx):
        mem = ctx.memory
        state = mem.setdefault("ev", {})
        fade = mem.setdefault("fade", {})
        for k in sorted(fade):
            if fade[k] <= ctx.now:
                del fade[k]
        combos, head, core = {}, {}, {}
        for m in sorted(ctx.markets, key=lambda x: x.id):
            key = self.month(m)
            if key is None:
                continue
            if m.series == self.p.combo:
                combos.setdefault(key, []).append(m)
            elif m.series == self.p.head:
                head.setdefault(key, []).append(m)
            elif m.series == self.p.core:
                core.setdefault(key, []).append(m)
        live_keys = set(combos)
        for k in sorted(state):
            if k not in live_keys:
                del state[k]
        budget = int(self.p.max_quotes)
        for key in sorted(combos):
            cells = combos[key]
            close = min(m.close or 0 for m in cells)
            left = close - ctx.now
            if left <= self.p.stop_min * 60 or left > self.p.max_days * 86400:
                self.pull(ctx, cells)
                state.pop(key, None)
                continue
            grid = self.parse(cells)
            ph, pc = self.ladder(head.get(key) or []), self.ladder(core.get(key) or [])
            if grid is None or ph is None or pc is None:
                self.pull(ctx, cells)
                continue
            for m in cells:
                if self.adverse(ctx, m, grid, ph, pc):
                    fade[m.id] = ctx.now + self.p.fade_s
                    ctx.cancel_all(m.id)
            st = state.get(key) or {}
            anchors = {f"h{k:.1f}": round(v, 4) for k, v in ph.items()}
            anchors.update({f"c{k:.1f}": round(v, 4) for k, v in pc.items()})
            moved = any(abs(anchors.get(k, v) - v) >= self.p.anchor_move for k, v in (st.get("a") or {}).items())
            if not moved and ctx.now - (st.get("t") or 0) < self.p.requote_s:
                continue
            self.pull(ctx, cells)
            budget -= self.quote(ctx, cells, grid, ph, pc, fade, budget)
            state[key] = {"t": ctx.now, "a": anchors}

    # ------------------------------------------------------------------ parsing
    def month(self, m):
        ev = (m.event or "").split(":", 1)[-1]
        parts = ev.split("-", 1)
        return parts[1] if len(parts) == 2 and parts[1] else None

    def parse(self, cells):
        """{cell id: (headline (code, rel), core (code, rel))}, rel in le/eq/ge, or None if inconsistent."""
        raw = {}
        for m in cells:
            g = CELL.match(m.id.rsplit("-", 1)[-1])
            if g is None:
                return None
            raw[m.id] = (int(g.group(1)), int(g.group(2)), g.group(3))
        hs = sorted({v[0] for v in raw.values()})
        cs = sorted({v[1] for v in raw.values()})
        if len(hs) < 3 or len(cs) < 3 or hs != list(range(hs[0], hs[-1] + 1)) or cs != list(range(cs[0], cs[-1] + 1)):
            return None
        out = {}
        for mid, (h, c, letter) in raw.items():
            rel_c = {"B": "le", "A": "ge", "E": "eq"}[letter]
            want = "le" if c == cs[0] else "ge" if c == cs[-1] else "eq"
            if rel_c != want:
                return None
            rel_h = "le" if h == hs[0] else "ge" if h == hs[-1] else "eq"
            out[mid] = ((h, rel_h), (c, rel_c))
        return out

    def ladder(self, ms):
        """{strike: P(X > strike)} from two-sided, tight, monotone 'above' strikes; None if unusable."""
        pts = []
        for m in ms:
            s = m.strike or {}
            if s.get("type") not in ("greater", "greater_or_equal") or s.get("floor") is None:
                continue
            yb = 0.0 if m.yb is None else m.yb   # m1 (W50): an empty side is 0/1, not unusable;
            ya = 1.0 if m.ya is None else m.ya   # anchor_spread still bounds the anchor
            if ya - yb > self.p.anchor_spread:
                continue
            pts.append((round(float(s["floor"]), 1), 0.5 * (yb + ya)))
        pts.sort()
        if len(pts) < 2:
            return None
        for (_, a), (_, b) in zip(pts, pts[1:]):
            if b > a + 0.02:
                return None
        return dict(pts)

    def marg(self, p_gt, code, rel):
        v = round(code / 10.0, 1)
        below = round(v - 0.1, 1)
        if rel == "le":
            return None if v not in p_gt else 1.0 - p_gt[v]
        if rel == "ge":
            return p_gt.get(below)
        if v not in p_gt or below not in p_gt:
            return None
        return max(0.0, p_gt[below] - p_gt[v])

    def band(self, mid, grid, ph, pc):
        (h, rh), (c, rc) = grid[mid]
        a, b = self.marg(ph, h, rh), self.marg(pc, c, rc)
        if a is None or b is None:
            return None
        lo, hi = max(0.0, a + b - 1.0), min(a, b)
        if hi - lo > self.p.max_band:
            return None
        return lo, hi, min(hi, max(lo, a * b))

    # ------------------------------------------------------------------ quoting
    def pull(self, ctx, cells):
        ids = {m.id for m in cells}
        for o in ctx.resting:
            if o.inst[:-2] in ids:
                ctx.cancel(o.id)

    def adverse(self, ctx, m, grid, ph, pc):
        bd = self.band(m.id, grid, ph, pc)
        if bd is None:
            return False
        lo, hi, _ = bd
        bid_lvl = math.floor((lo - self.p.edge) * 100 + 1e-9) / 100.0
        ask_lvl = math.ceil((hi + self.p.edge) * 100 - 1e-9) / 100.0
        for pr in ctx.trades(m.id):           # a print THROUGH our levels = informed sweep: step away
            yp = pr.get("yp")
            if yp is None:
                continue
            if pr.get("side") == "yes" and yp > ask_lvl + 1e-9:
                return True
            if pr.get("side") == "no" and yp < bid_lvl - 1e-9:
                return True
        return False

    def quote(self, ctx, cells, grid, ph, pc, fade, budget):
        eq = max(0.0, ctx.equity or 0.0)
        cap_c = min(ctx.limits.market_loss or 0.0, self.p.cell_frac * eq)
        cap_e = min(ctx.limits.subject_loss or 0.0, self.p.event_frac * eq)
        ids = {m.id for m in cells}
        spent_e = 0.0
        for tok, pos in ctx.positions.items():
            if tok[:-2] in ids:
                spent_e += pos.q * pos.avg
        n, watch = 0, []
        can_buy = not ctx.limits.blocked
        for m in cells:
            if n >= budget:
                break
            if m.id in fade:
                continue
            bd = self.band(m.id, grid, ph, pc)
            if bd is None:
                continue
            lo, hi, fair = bd
            yq, nq = ctx.pos(m.token("Y")), ctx.pos(m.token("N"))
            spent_c = yq * (ctx.positions[m.token("Y")].avg if yq else 0.0) + nq * (ctx.positions[m.token("N")].avg if nq else 0.0)
            # bid side: buy YES (or sell held NO) at or below lo - edge, improving the combo bid
            bid = math.floor((lo - self.p.edge) * 100 + 1e-9) / 100.0
            if m.ya is not None:
                bid = min(bid, round(m.ya - 0.01, 2))
            if bid >= self.p.min_px and (m.yb is None or bid > m.yb + 1e-9) and n < budget:
                if nq >= 1:
                    ctx.sell(m.token("N"), nq, limit=round(1.0 - bid, 2), post_only=True, ttl=self.p.ttl, tag="combo unwind")
                    n += 1
                elif can_buy and lo - ctx.cost_per(m.id, bid, maker=True) >= self.p.min_edge:
                    q = int(min(self.p.qty, (cap_c - spent_c) / bid, (cap_e - spent_e) / bid))
                    if q >= 1:
                        ctx.buy(m.token("Y"), q, fair, limit=bid, post_only=True, ttl=self.p.ttl, tag="combo bid")
                        spent_c += q * bid
                        spent_e += q * bid
                        n += 1
            # ask side: buy NO (or sell held YES) so that the YES ask sits at or above hi + edge
            ask = math.ceil((hi + self.p.edge) * 100 - 1e-9) / 100.0
            if m.yb is not None:
                ask = max(ask, round(m.yb + 0.01, 2))
            if ask <= self.p.max_px and (m.ya is None or ask < m.ya - 1e-9) and n < budget:
                no_px = round(1.0 - ask, 2)
                if yq >= 1:
                    ctx.sell(m.token("Y"), yq, limit=ask, post_only=True, ttl=self.p.ttl, tag="combo unwind")
                    n += 1
                elif can_buy and (1.0 - hi) - ctx.cost_per(m.id, no_px, maker=True) >= self.p.min_edge:
                    q = int(min(self.p.qty, (cap_c - spent_c) / no_px, (cap_e - spent_e) / no_px))
                    if q >= 1:
                        ctx.buy(m.token("N"), q, fair, limit=no_px, post_only=True, ttl=self.p.ttl, tag="combo ask")
                        spent_c += q * no_px
                        spent_e += q * no_px
                        n += 1
            watch.append(m.id)
        if watch:
            ctx.watch(*watch[:16])
        return n
    # EVOLVE-BLOCK-END
