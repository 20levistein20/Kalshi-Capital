"""P8 Structural arb: settlement-lag sweeper (Research Bazaar SETTLELAG-001, triggers 1 and 2).

Takes still-active legs whose outcome is already fixed by an OFFICIAL Kalshi result of a sibling, as a
taker at the displayed quote, and holds them to settlement. No forecast, no news, no prices as evidence.

  1  Sibling determined. In an event Kalshi flags mutually exclusive (`mx` on the settled leg's record
     and on every live leg; exclusivity is never inferred, so multi-winner series stay out), once one
     leg's official payout in ctx.settled is 1, every still-active sibling must resolve NO: buy NO.
     An event with two YES results or a fractional result is skipped (the flag or the data is wrong).
  2  Ladder implied. Within ONE ladder (same event, same subject, same series, same ticker stem and
     entity tag, same close AND same expected expiration: different expiries in one event are not one
     ladder), a settled rung's YES set R forces neighbours A read from strike_type/floor/cap:
       R settled YES:  R inside A -> A YES;  R, A disjoint -> A NO
       R settled NO:   A inside R -> A NO;   A, R cover the line -> A YES
     A ladder where two markets share an identical YES interval is dropped (one event can hold a market
     per city or entity with the same strike: different quantities, not one number line), and so is a
     bare game subject (both teams' lines) or a ladder whose settled rungs imply contradictory sides.
  3  Official announcements (the designator's own page) need a keyless feed the engine does not carry
     (DATA_SOURCES.md lists none), so trigger 3 is not implemented.

Where results come from: the engine records a result only for markets some bot holds, rests in or
watches, and drops non-active markets from ctx.markets. So the bot watches (max 20) the favourite of
each mutually exclusive event, and the at-the-money rung of each ladder, whose expected expiration is
well before its close (only there can legs stay open after the outcome is known). It remembers their
event and strike in memory while they are live, and keeps watching them after they leave the board
until their result lands.
A watched market's own strike is unavailable once it has resolved, hence the memory record.

Execution: taker only, top displayed level, net >= min_net per contract after ctx.fee at the size taken,
and only once the same qualifying quote was seen on two consecutive calls at least persist_s apart (a
quote a faster trader would take first is not ours). A market already held, or already ordered once, is
never re-taken: the paper broker does not deplete displayed size. A take whose gross exceeds max_gross is
refused and logged: a forced outcome priced that far away is more likely a rules nuance than a stale quote.
"""
import math
import re

from engine.sdk import Strategy

INF = float("inf")
_TAG = re.compile(r"^([A-Za-z]*)")


def yes_interval(s):
    """(lo, lo_closed, hi, hi_closed) of a strike dict's YES set, else None."""
    s = s or {}
    t, lo, hi = s.get("type"), s.get("floor"), s.get("cap")
    if t in ("greater", "greater_or_equal") and lo is not None:
        return (float(lo), t == "greater_or_equal", INF, False)
    if t in ("less", "less_or_equal") and hi is not None:
        return (-INF, False, float(hi), t == "less_or_equal")
    if t == "between" and lo is not None and hi is not None and lo <= hi:
        return (float(lo), True, float(hi), True)
    return None


def within(a, b):
    """Every x in a is in b."""
    lo_ok = a[0] > b[0] or (a[0] == b[0] and (b[1] or not a[1]))
    hi_ok = a[2] < b[2] or (a[2] == b[2] and (b[3] or not a[3]))
    return lo_ok and hi_ok


def apart(a, b):
    """No x is in both."""
    if a[0] > b[0] or (a[0] == b[0] and not a[1]):
        a, b = b, a
    return a[2] < b[0] or (a[2] == b[0] and not (a[3] and b[1]))


def union_is_line(a, b):
    """Every x is in a or in b."""
    if a[0] != -INF:
        a, b = b, a
    if a[0] != -INF or b[2] != INF:
        return False
    return a[2] > b[0] or (a[2] == b[0] and (a[3] or b[1]))


def ladder_key(m, subj):
    """One ladder = one event, subject, series, ticker stem, entity tag, close and expected expiration."""
    body = str(m.id).split(":", 1)[-1]
    stem, _, tail = body.rpartition("-")
    tag = _TAG.match(tail).group(1)
    return "|".join([str(m.event or ""), subj, str(m.series or ""), stem, tag,
                     str(int(m.close or 0)), str(int(m.exp or 0))])


def can_decide_early(m, gap_s):
    """Outcome expected at least gap_s before the market closes, so legs can stay open after it is known.
    can_close_early is not used: it is set on nearly every market, and an early close shuts the window."""
    return m.exp is not None and m.close is not None and m.close - m.exp >= gap_s


class SettleLagSweeper(Strategy):
    NAME = "Settlement-lag sweeper"
    POD = "P8"
    CADENCE = "fast"
    THESIS = ("Kalshi keeps a leg trading after its outcome is fixed: a mutually exclusive sibling already has an "
              "official YES result, or a settled rung of the same ladder forces it, while resting orders are only "
              "cancelled at close and settlement waits on a timer. The other side is a stale resting quote from a "
              "maker or liquidity provider who is not watching results. We take the forced side as takers only when "
              "it nets 1c per contract after fees at displayed size and the quote survived two consecutive ticks, "
              "and hold to settlement. Wrong if any position taken on a known outcome loses at settlement (trigger "
              "logic or rules error: hard stop), or after 30 days fewer than 5 qualifying windows were seen, or "
              "after 25 executed trades realised net is below +1c per contract.")
    PARAMS = {
        "max_days": 14,
        "min_net": 0.01,
        "max_px": 0.99,
        "max_gross": 0.30,
        "persist_s": 100,
        "early_gap_s": 1800,
        "take_frac": 0.5,
        "max_qty": 500,
        "risk_frac": 0.5,
        "max_cash_frac": 0.3,
        "max_new_per_tick": 4,
        "watch_n": 18,
        "min_watch_legs": 3,
        "max_pending": 10,
        "keep_s": 172800,
        "max_meta": 120,
    }

    # EVOLVE-BLOCK-START
    def on_tick(self, ctx):
        p = self.p
        mem = ctx.memory
        meta = mem.setdefault("meta", {})
        prev = mem.get("prev")
        mem["prev"] = ctx.now
        live = [m for m in ctx.markets if m.status in (None, "active") and m.close and m.close > ctx.now]
        by_event = {}
        for m in live:
            by_event.setdefault(m.event or m.id, []).append(m)
        ladders = {}
        for m in live:
            iv = yes_interval(m.strike)
            subj = ctx.subject(m)
            if iv is None or (subj.startswith("G:") and "|" not in subj):
                continue
            ladders.setdefault(ladder_key(m, subj), []).append((m, iv))
        self.track(ctx, live, by_event, ladders, meta)
        plan = {}
        bad = set()
        for mid, side, why in self.sibling_forced(ctx, by_event, meta) + self.ladder_forced(ctx, ladders, meta):
            if plan.get(mid, (side,))[0] != side:
                bad.add(mid)
            plan[mid] = (side, why)
        for mid in bad:
            plan.pop(mid, None)
            ctx.log(f"conflicting forced sides on {mid[2:40]}: skipped")
        self.execute(ctx, plan, prev)

    def horizon_ok(self, m, now):
        """Outcome expected within max_days. A past exp is kept: a leg still open after its expected
        expiration is exactly where a result can be in while the board is not."""
        t = m.exp or m.close
        return t is not None and t - now <= self.p.max_days * 86400.0

    def track(self, ctx, live, by_event, ladders, meta):
        """Choose markets whose official result would force a live neighbour; remember and watch them."""
        p = self.p
        now = ctx.now
        cands = []
        for ev in sorted(by_event):
            legs = by_event[ev]
            if len(legs) < p.min_watch_legs or not all(m.mx for m in legs):
                continue                           # two-leg games are decided for both legs at one tick
            fav = max(legs, key=lambda m: (m.yb or 0.0, m.id))
            if self.horizon_ok(fav, now) and can_decide_early(fav, p.early_gap_s):
                cands.append(fav)
        for key in sorted(ladders):
            rungs = ladders[key]
            if len(rungs) < 2 or len({iv for _, iv in rungs}) < len(rungs):
                continue
            atm = min(rungs, key=lambda r: (abs((r[0].mid if r[0].mid is not None else 0.0) - 0.5), r[0].id))[0]
            if self.horizon_ok(atm, now) and can_decide_early(atm, p.early_gap_s):
                cands.append(atm)
        cands = sorted({m.id: m for m in cands}.values(), key=lambda m: (m.exp or m.close, m.id))
        live_ids = {m.id for m in live}
        pending = []
        for mid in sorted(meta):
            rec = meta[mid]
            if now > rec["t"] + p.keep_s:
                del meta[mid]                      # long past its expected expiration: nothing left to force
            elif mid not in live_ids and mid not in ctx.settled:
                pending.append((rec["t"], mid))    # off the board, result not in yet: keep watching it
        chosen = [mid for _, mid in sorted(pending, reverse=True)][: p.max_pending]   # newest first: old ones may be stuck
        for m in cands:
            if len(chosen) >= p.watch_n:
                break
            if m.id not in chosen:
                chosen.append(m.id)
                subj = ctx.subject(m)
                s = m.strike or {}
                meta[m.id] = {"e": m.event or m.id, "mx": 1 if m.mx else 0, "t": m.exp or m.close,
                              "k": ladder_key(m, subj) if yes_interval(s) else None,
                              "s": [s.get("type"), s.get("floor"), s.get("cap")] if s else None}
        chosen = chosen[: p.watch_n]
        keep = set(chosen)
        for mid in sorted(meta):
            if mid not in keep and mid in live_ids:
                del meta[mid]                      # live but no longer a candidate: forget it
        for mid in sorted(meta, key=lambda k: meta[k]["t"])[: max(0, len(meta) - p.max_meta)]:
            del meta[mid]
        if chosen:
            ctx.watch(*chosen)

    def sibling_forced(self, ctx, by_event, meta):
        """Trigger 1: [(market id, 'N', why)] for live legs of an mx event with an official YES sibling."""
        yes, odd = {}, set()
        for sid, pay in ctx.settled.items():
            rec = meta.get(sid)
            if rec is not None:
                ev = rec["e"]
                if not rec["mx"]:
                    continue
            else:
                ev = "K:" + str(sid).split(":", 1)[-1].rpartition("-")[0]
            if ev not in by_event:
                continue
            if pay is None:
                continue
            if pay >= 0.999:
                yes.setdefault(ev, []).append(sid)
            elif pay > 0.001:
                odd.add(ev)
        out = []
        for ev in sorted(yes):
            legs = by_event[ev]
            if ev in odd or len(yes[ev]) != 1 or not all(m.mx for m in legs) or yes[ev][0] in {m.id for m in legs}:
                ctx.log(f"skip {ev[2:40]}: {len(yes[ev])} YES results or a fractional result")
                continue
            for m in legs:
                if m.id != yes[ev][0]:
                    out.append((m.id, "N", "sib " + yes[ev][0].rpartition("-")[2][:12]))
        return out

    def ladder_forced(self, ctx, ladders, meta):
        """Trigger 2: [(market id, side, why)] for live rungs forced by a settled rung of the same ladder."""
        by_key = {}
        for sid, pay in ctx.settled.items():
            rec = meta.get(sid)
            if rec is None or rec.get("k") is None or rec["k"] not in ladders or pay is None:
                continue
            if 0.001 < pay < 0.999:
                by_key.setdefault(rec["k"], []).append(None)
                continue
            iv = yes_interval({"type": rec["s"][0], "floor": rec["s"][1], "cap": rec["s"][2]})
            by_key.setdefault(rec["k"], []).append((sid, iv, pay >= 0.999))
        out = []
        for key in sorted(by_key):
            done = by_key[key]
            rungs = ladders[key]
            ivs = [iv for _, iv in rungs] + [d[1] for d in done if d is not None]
            live_ids = {m.id for m, _ in rungs}
            if None in done or None in ivs or len(set(ivs)) < len(ivs) or any(d[0] in live_ids for d in done):
                continue                           # fractional result, or identical sets: not one number line
            implied, clash = {}, False
            for m, a in rungs:
                for sid, r, won in done:
                    side = None
                    if won and within(r, a):
                        side = "Y"
                    elif won and apart(r, a):
                        side = "N"
                    elif not won and within(a, r):
                        side = "N"
                    elif not won and union_is_line(a, r):
                        side = "Y"
                    if side is None:
                        continue
                    if implied.get(m.id, (side,))[0] != side:
                        clash = True
                    implied[m.id] = (side, sid)
            if clash:
                ctx.log(f"ladder {key[2:40]}: settled rungs contradict, skipped")
                continue
            for mid in sorted(implied):
                side, sid = implied[mid]
                out.append((mid, side, "rung " + sid.rpartition("-")[2][:12]))
        return out

    def execute(self, ctx, plan, prev):
        p = self.p
        mem = ctx.memory
        seen = mem.setdefault("seen", {})
        done = mem.setdefault("done", {})
        held = ctx.positions
        spent = {}
        cash = max(0.0, ctx.cash) * p.max_cash_frac
        n = 0
        now_seen = {}
        for mid in sorted(plan):
            side, why = plan[mid]
            m = ctx.get(mid)
            if m is None or not self.horizon_ok(m, ctx.now):
                continue                           # hold to settlement: it must settle inside the window
            tok = m.token(side)
            if tok in done or ctx.pos(m.token("Y")) > 0 or ctx.pos(m.token("N")) > 0:
                continue                           # held or already taken once: the same cross is not new liquidity
            px, sz = m.ask(side), m.ask_size(side)
            if px is None or not sz or sz <= 0 or px > p.max_px:
                continue
            if 1.0 - px > p.max_gross:
                ctx.log(f"refused {tok[2:40]} at {px:.2f}: gross {1 - px:.2f} too wide for a stale quote ({why})")
                continue
            subj = ctx.subject(m)
            q = self.size(ctx, m, px, sz, subj, held, spent, cash)
            if q < 1:
                continue
            net = 1.0 - px - ctx.fee(m.id, px, q) / q
            if net < p.min_net:
                continue
            first = seen.get(tok)
            first = first if (first is not None and prev is not None and first[1] == prev) else [ctx.now, ctx.now]
            first[1] = ctx.now
            now_seen[tok] = first
            if ctx.now - first[0] < p.persist_s:
                ctx.log(f"window {tok[2:40]} {px:.2f} net {net * 100:.1f}c ({why}): waiting one tick")
                continue
            if ctx.limits.blocked or n >= p.max_new_per_tick:
                continue
            ctx.buy(tok, q, 1.0 if side == "Y" else 0.0, limit=px, tag="settle-lag " + why)
            done[tok] = m.exp or m.close
            spent[subj] = spent.get(subj, 0.0) + q * ctx.cost_per(m.id, px)
            cash -= q * ctx.cost_per(m.id, px)
            mem["n_taken"] = mem.get("n_taken", 0) + 1
            n += 1
            ctx.log(f"took {tok[2:40]} x{q} @ {px:.2f} net {net * 100:.1f}c ({why})")
        mem["seen"] = now_seen
        for tok in sorted(done):
            if ctx.now > (done[tok] or 0) + p.keep_s and ctx.pos(tok) <= 0:
                del done[tok]

    def size(self, ctx, m, px, sz, subj, held, spent, cash):
        p = self.p
        lim = ctx.limits
        c = max(ctx.cost_per(m.id, px), 1e-6)
        used = sum(pp.q * pp.avg + (pp.fee or 0.0) for pp in held.values() if pp.subj == subj) + spent.get(subj, 0.0)
        q = min(p.max_qty, math.floor(p.take_frac * sz),
                math.floor(p.risk_frac * (lim.market_loss or 0.0) / c),
                math.floor((p.risk_frac * (lim.subject_loss or 0.0) - used) / c),
                math.floor(cash / c))
        return int(max(0, q))
    # EVOLVE-BLOCK-END
