"""P8 Structural arb: settlement lag (Research Bazaar SETTLELAG-001, triggers 1 and 2).

Some legs keep trading after their outcome is already fixed by a sibling's OFFICIAL result:
  1  sibling determined: a leg of a mutually exclusive event (mx flag) settles YES, so every other leg
     of that event must settle NO;
  2  ladder implied: a numeric-strike leg settles, which pins the number to an interval; any other leg
     of the same subject whose YES set contains that interval must settle YES, and any leg whose YES
     set misses it must settle NO (strike_type/floor/cap read with open/closed ends, never inferred).
Results come only from ctx.settled (Kalshi's own result; the engine reports a result only for markets
some bot holds, rests on or watches, so this bot watches the legs most likely to be determined first:
events whose expected expiration is before close or that can close early). It never infers an outcome
from news or prices. Trigger 3 (official announcement before close) needs a designator feed the engine
does not have, so it is not traded.
Taker only. A stale quote is taken only if it is still there on a second consecutive tick, nets at least
min_net per contract after fees, and does not price our side below min_side_px (a 'known' outcome the
book strongly disputes is more likely a rules nuance than free money). Fair is 1 - residual or residual
(dispute / amendment risk). Any loss on a known outcome sets a hard stop.
"""
import math

from engine.sdk import Strategy

INF = float("inf")


def yes_set(s):
    s = s or {}
    t, lo, hi = s.get("type"), s.get("floor"), s.get("cap")
    if t in ("greater", "greater_or_equal") and lo is not None:
        return (float(lo), t == "greater_or_equal", INF, False)
    if t in ("less", "less_or_equal") and hi is not None:
        return (-INF, False, float(hi), t == "less_or_equal")
    if t == "between" and lo is not None and hi is not None and lo <= hi:
        return (float(lo), True, float(hi), True)
    return None


def complement(iv):
    lo, lc, hi, hc = iv
    if lo == -INF and hi != INF:
        return (hi, not hc, INF, False)
    if hi == INF and lo != -INF:
        return (-INF, False, lo, not lc)
    return None


def inside(a, b):
    lo_ok = a[0] > b[0] or (a[0] == b[0] and (b[1] or not a[1]))
    hi_ok = a[2] < b[2] or (a[2] == b[2] and (b[3] or not a[3]))
    return lo_ok and hi_ok


def disjoint(a, b):
    if a[0] > b[0] or (a[0] == b[0] and not a[1]):
        a, b = b, a
    return a[2] < b[0] or (a[2] == b[0] and not (a[3] and b[1]))


class SettleLag(Strategy):
    NAME = "Settlement lag"
    POD = "P8"
    CADENCE = "fast"
    THESIS = ("After Kalshi records a leg's official result, sibling legs whose outcome it fixes can stay open with "
              "resting quotes from makers and quoting programs that do not watch results (orders are cancelled only "
              "shortly after close, and outcome review can take hours). We take those stale quotes when they "
              "persist for two ticks and net 1c after fees; the other side is the unattended resting order. Wrong "
              "if any position on a 'known' outcome loses at settlement (hard stop), or after 30 days fewer than 5 "
              "qualifying windows were seen, or after 25 trades realised net is below +1c per contract.")
    PARAMS = {
        "watch_series": ["KXFEDDECISION", "KXNBAGAME", "KXNFLGAME", "KXNHLGAME", "KXNCAAFGAME", "KXMLBGAME",
                         "KXHIGH", "KXAAAGASMAXM", "KXAAAGASMINM", "KXNUMSHUTDOWNS", "KXGAMEAWARDS",
                         "KXWORDOFTHEYEAR", "CONTROLH", "KXSIMAWARD", "KXCPI"],
        "max_days": 14,
        "watch_hours": 24,
        "max_watch": 20,
        "legs_per_group": 4,
        "min_net": 0.01,
        "min_side_px": 0.65,
        "residual": 0.01,
        "take_frac": 0.5,
        "max_qty": 500,
        "risk_frac": 0.5,
        "max_new_per_tick": 6,
    }

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        p = self.p
        mem = ctx.memory
        meta = mem.setdefault("meta", {})
        seen = mem.setdefault("seen", {})
        bets = mem.setdefault("bets", {})
        self.audit(ctx, bets, mem)
        live = {}
        for m in ctx.markets:
            if m.status in (None, "active") and m.close and m.close > ctx.now:
                live[m.id] = m
        self.choose_watch(ctx, live, meta)
        if mem.get("halt") or ctx.limits.blocked:
            return
        targets = {}
        for sid in sorted(ctx.settled):
            info = meta.get(sid)
            pay = ctx.settled.get(sid)
            if info is None or pay is None or 0.01 < pay < 0.99:
                continue
            ev, subj, strike, mx = info[:4]
            known = yes_set(strike)
            if known is not None and pay <= 0.01:
                known = complement(known)
            for mid in sorted(live):
                m = live[mid]
                if mid == sid:
                    continue
                if mx and pay >= 0.99 and m.event == ev:
                    targets[mid] = ("N", f"sibling {sid[2:]} won")
                elif known is not None and ctx.subject(m) == subj:
                    iv = yes_set(m.strike)
                    if iv is None:
                        continue
                    if inside(known, iv):
                        targets[mid] = ("Y", f"ladder {sid[2:]}")
                    elif disjoint(known, iv):
                        targets[mid] = ("N", f"ladder {sid[2:]}")
        fresh = {}
        n = 0
        for mid in sorted(targets):
            side, why = targets[mid]
            m = live[mid]
            px, sz = (m.ya, m.yas) if side == "Y" else ((round(1.0 - m.yb, 4), m.ybs) if m.yb else (None, 0))
            if px is None or not sz or px < p.min_side_px or px >= 0.995:
                continue
            tok = m.token(side)
            fresh[tok] = (seen.get(tok) or 0) + 1
            if fresh[tok] < 2 or n >= p.max_new_per_tick:
                continue
            q = self.size(ctx, m, px, sz)
            if q < 1 or 1.0 - px - ctx.fee(mid, px, q) / q < p.min_net:
                continue
            fair = 1.0 - p.residual if side == "Y" else p.residual
            ctx.buy(tok, q, fair, limit=px, tag="settle lag")
            bets[tok] = m.close
            n += 1
            ctx.log(f"{why}: {side} {mid[2:40]} x{q} @ {px:.2f}")
        mem["seen"] = fresh

    def size(self, ctx, m, px, sz):
        p = self.p
        lim = ctx.limits
        c = ctx.cost_per(m.id, px)
        used = sum(pp.q * pp.avg for t, pp in ctx.positions.items() if t[:-2] == m.id)
        q = min(p.max_qty, math.floor(p.take_frac * sz),
                math.floor((p.risk_frac * (lim.market_loss or 0.0) - used) / max(c, 1e-6)),
                math.floor(p.risk_frac * (lim.subject_loss or 0.0) / max(c, 1e-6)),
                math.floor(0.5 * max(0.0, ctx.cash) / max(c, 1e-6)))
        return int(max(0, q))

    def choose_watch(self, ctx, live, meta):
        """Watch the legs whose official result can arrive while siblings still trade."""
        p = self.p
        pre = tuple(p.watch_series)
        groups = {}
        for mid in sorted(live):
            m = live[mid]
            end = m.exp or m.close
            if end - ctx.now > p.max_days * 86400.0:
                continue
            early = bool(m.cce) or (m.exp is not None and m.exp < m.close - 3600.0)
            if not (early or (m.series or "").startswith(pre)):
                continue
            if m.mx:
                key = "E" + (m.event or mid)
            elif yes_set(m.strike) is not None:
                key = "S" + ctx.subject(m)
            else:
                continue
            groups.setdefault(key, []).append(m)
        ranked = []
        for key in sorted(groups):
            legs = groups[key]
            closes = {m.close for m in legs}
            early = any(m.cce or (m.exp is not None and m.exp < m.close - 3600.0) for m in legs)
            if len(legs) < 2 or not (early or len(closes) > 1):
                continue
            soon = min(m.exp or m.close for m in legs)
            if soon - ctx.now > p.watch_hours * 3600.0 and not early:
                continue
            ranked.append((soon, key, legs))
        ranked.sort(key=lambda r: (r[0], r[1]))
        want = []
        for soon, key, legs in ranked:
            legs = sorted(legs, key=lambda m: (-(m.yb or 0.0), m.id))[: p.legs_per_group]
            for m in legs:
                if len(want) < p.max_watch:
                    want.append(m)
        for m in want:
            meta[m.id] = [m.event, ctx.subject(m), m.strike, 1 if m.mx else 0, m.close]
        if want:
            ctx.watch(*[m.id for m in want])
        for mid in sorted(meta):
            if len(meta[mid]) > 4 and ctx.now - (meta[mid][4] or 0) > 3 * 86400.0:
                del meta[mid]

    def audit(self, ctx, bets, mem):
        """Hard stop: a position on a 'known' outcome that settled against us means the trigger logic is wrong."""
        for tok in sorted(bets):
            pay = ctx.settled.get(tok[:-2])
            if pay is None:
                if ctx.now - (bets[tok] or 0) > 3 * 86400.0:
                    del bets[tok]
                continue
            won = pay if tok.endswith(":Y") else 1.0 - pay
            if won < 0.99 and not mem.get("halt"):
                mem["halt"] = f"{tok} settled {pay}"
                ctx.log(f"HARD STOP: {tok} settled against a known outcome")
            del bets[tok]
    # EVOLVE-BLOCK-END
