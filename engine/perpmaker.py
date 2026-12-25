"""Paper perp maker (post-only) orders: rest on the paper book, fill only on PUBLIC prints (GET /margin/trades).

Same rules as the event-contract maker queue in engine/broker.py, adapted to a linear perp:
  * An order is post-only: rejected if it would cross the displayed book. It rests at its limit price with
    `q_ahead` = the size displayed on its side of the book at that price when it was placed (0 if it improves the
    best price; a full last visible level if it sits deeper than the book we can see).
  * It fills ONLY when a print reaches it. A print strictly THROUGH the limit (a sell below our bid, a buy above our
    ask) fills it whatever the print's side says. A print AT the limit counts only when the print's taker side is
    known and is the right one, and it first consumes the queue ahead. No print, no fill.
  * Each print is worth execution.maker_print_fraction (50%) of its size and is shared fund-wide once: the first
    order to claim it (oldest order first, the runner's order) takes it. A print is consumed once per order
    (`o["ts"]` moves to the last print seen).
  * Fills execute at the limit with the perps MAKER fee. Position, funding and marks are the taker path's
    (engine/perps.py apply_fill). Increases are re-checked against the stress gate and free cash at fill time (the
    order reserves nothing); reductions are never blocked (hedges and closes).
Orders live in acct["perp_orders"], apart from acct["orders"], so no event-contract code path sees them.
"""
from __future__ import annotations

import math

from . import perps as PERP

EPS = 1e-9


def _floor(x, minq):
    return math.floor(x / minq + 1e-9) * minq


def queue_ahead(qt, side, limit):
    """Contracts displayed on our own side of the book at `limit` (ahead of a new resting order)."""
    want = "bid" if side == "buy" else "ask"
    lv = PERP.levels(qt, want)
    if not lv:
        return 0.0
    best = lv[0][0]
    for px, sz in lv:
        if abs(px - limit) < 1e-9:
            return float(sz)
    if (side == "buy" and limit > best + 1e-9) or (side == "sell" and limit < best - 1e-9):
        return 0.0                                  # improving the best price: first in line
    return float(lv[-1][1])                         # deeper than the visible book: assume a full level ahead


def rest(b, acct, order):
    """Place a post-only perp order. b is the Broker. Returns [] (a rest books no fill)."""
    tok = order["inst"]
    t = PERP.ticker_of(tok)
    qt = b.perps.get(tok)
    if qt is None:
        return b._reject(acct, f"unknown perp {tok} (configured perps only: ctx.perps)")
    if not qt.get("open"):
        return b._reject(acct, f"{t} is closed (perps trade only while the exchange schedule is open)")
    if b.gate is not None and b.gate.halt:
        return b._reject(acct, "HALT: fund-wide stop on new orders")
    try:
        qty, fair = float(order.get("qty")), float(order.get("fair"))
        limit = None if order.get("limit") is None else float(order["limit"])
    except (TypeError, ValueError):
        return b._reject(acct, "perp orders need numeric qty and fair (your fair price per contract)")
    if limit is None or not (limit > 0) or math.isinf(limit):
        return b._reject(acct, "post_only needs a limit")
    minq = qt.get("minq") or 0.01
    qty = _floor(qty, minq)
    if not (qty >= minq) or math.isinf(qty) or not (fair > 0):
        return b._reject(acct, "bad perp qty/fair")
    tick = qt.get("tick") or 0.0001
    limit = round(round(limit / tick) * tick, 6)
    side = order["side"]
    bid, ask = qt.get("bid"), qt.get("ask")
    if side == "buy" and ask and limit >= ask - EPS:
        return b._reject(acct, "post_only buy would cross the ask")
    if side == "sell" and bid and limit <= bid + EPS:
        return b._reject(acct, "post_only sell would cross the bid")
    orders = acct.setdefault("perp_orders", [])
    if len(orders) + len(acct["orders"]) >= b.ex["max_resting_orders"]:
        return b._reject(acct, "too many resting orders")
    sgn = 1.0 if side == "buy" else -1.0
    q0 = (PERP.book_of(acct).get(t) or {}).get("q", 0.0)
    inc = 0.0 if order.get("reduce_only") else qty - (min(qty, abs(q0)) if q0 and (q0 > 0) != (sgn > 0) else 0.0)
    if order.get("reduce_only") and not (q0 and (q0 > 0) != (sgn > 0)):
        return b._reject(acct, "reduce_only order with nothing to reduce")
    if order.get("reduce_only"):
        qty = min(qty, _floor(abs(q0), minq))
    if inc >= minq and b.gate is not None:                     # a fast reject; the gate is asked again at fill time
        ok, why = b.gate.max_perp(acct, t, sgn * inc, limit, minq)
        if ok < minq:
            return b._reject(acct, why or "perp sizing")
    ttl = int(order.get("ttl") or b.ex["max_order_ttl_ticks"])
    ttl = max(1, min(ttl, b.ex["max_order_ttl_ticks"]))
    acct["oid"] = acct.get("oid", 0) + 1
    orders.append({"id": acct["oid"], "inst": tok, "side": side, "qty": qty, "limit": limit,
                   "exp": b.tick_no + ttl, "ts": b.now, "tag": (order.get("tag") or "")[:40], "fair": fair,
                   "reduce_only": bool(order.get("reduce_only")), "q_ahead": queue_ahead(qt, side, limit), "perp": 1})
    return []


def _hit(o, pr):
    """(hits, at_level) for one print against one resting perp order."""
    L, px, sd = o["limit"], pr["px"], pr.get("side")
    if o["side"] == "buy":
        if px < L - 1e-9:
            return True, False                                  # printed through our bid
        return (sd == "sell" and abs(px - L) < 1e-9), True
    if px > L + 1e-9:
        return True, False
    return (sd == "buy" and abs(px - L) < 1e-9), True


def process(b, acct):
    """Fill or expire the account's resting perp orders against this tick's prints. Returns the fills."""
    orders = acct.get("perp_orders")
    if not orders:
        return []
    pf = b.ex.get("maker_print_fraction", 0.5)
    keep, fills = [], []
    for o in orders:
        if b.tick_no >= o["exp"]:
            continue
        t = PERP.ticker_of(o["inst"])
        qt = b.perps.get(o["inst"])
        allp = b.perp_trades.get(t, [])
        prints = [(i, p) for i, p in enumerate(allp) if p["ts"] > o["ts"]]
        if qt is None or not prints:
            keep.append(o)
            continue
        got, used = 0.0, []
        for idx, pr in sorted(prints, key=lambda x: x[1]["ts"]):
            hit, at = _hit(o, pr)
            if not hit:
                continue
            avail = pf * float(pr["n"])
            if at:
                q = o.get("q_ahead", 0.0)
                if q >= avail:
                    o["q_ahead"] = q - avail
                    continue
                avail -= q
                o["q_ahead"] = 0.0
            key = (t, idx)
            left = b.perp_left.get(key, avail)                  # a print fills the fund's orders once, in time priority
            share = min(left, max(0.0, o["qty"] - got))
            if share > 0:
                got += share
                used.append((key, left, share))
        minq = (qt.get("minq") or 0.01)
        take = _floor(min(o["qty"], got), minq)
        spent = take
        for key, left, share in used:                           # book only what was actually taken
            x = min(share, spent)
            b.perp_left[key] = left - x
            spent -= x
        if take >= minq and qt.get("open"):
            f = _fill(b, acct, o, qt, take, minq)
            if f is not None:
                fills.append(f)
                o["qty"] -= f["qty"]
        o["ts"] = max(p["ts"] for _i, p in prints)              # prints are consumed once
        if o["qty"] >= minq:
            keep.append(o)
    acct["perp_orders"] = keep
    return fills


def _fill(b, acct, o, qt, take, minq):
    """Book `take` contracts of order o at its limit with the maker fee, re-checking cash and the stress gate."""
    t = PERP.ticker_of(o["inst"])
    sgn = 1.0 if o["side"] == "buy" else -1.0
    L = o["limit"]
    q0 = (PERP.book_of(acct).get(t) or {}).get("q", 0.0)
    reduce_q = min(take, abs(q0)) if q0 and (q0 > 0) != (sgn > 0) else 0.0
    inc_q = 0.0 if o.get("reduce_only") else take - reduce_q
    if inc_q >= minq and b.gate is not None:
        inc_q, _why = b.gate.max_perp(acct, t, sgn * inc_q, L, minq)
    if inc_q >= minq:
        cash = b.free_cash(acct) - PERP.fee(b.cfg, reduce_q * L, True)
        per = L + PERP.fee(b.cfg, L, True)                      # 1x collateral plus the maker fee per contract
        inc_q = min(inc_q, _floor(max(0.0, cash) / per, minq))
    if inc_q < minq:
        inc_q = 0.0
    qty = reduce_q + inc_q
    if qty < minq:
        return None
    fee = PERP.fee(b.cfg, qty * L, True)
    grp = PERP.stress_params(b.cfg, t)[0]
    PERP.apply_fill(acct, t, sgn * qty, L, fee, grp, b.now)
    acct["n_fills"] += 1
    acct["last_fill"] = b.now
    rec = {"ts": b.now, "bot": acct["bot"], "pod": acct.get("pod"), "inst": o["inst"], "side": o["side"],
           "qty": round(qty, 6), "px": round(L, 6), "fee": round(fee, 4), "maker": True, "tag": o.get("tag", ""),
           "title": (qt.get("title") or t)[:90], "perp": 1, "fair": round(o["fair"], 6),
           "edge": round(sgn * (o["fair"] - L), 6), "und_px": round(L / (qt.get("cs") or 1.0), 4)}
    b.fills.append(rec)
    return rec


def cancel(acct, keep_reducing=False):
    """Drop resting perp orders (all, or all but those that can only reduce a position)."""
    if acct.get("perp_orders"):
        acct["perp_orders"] = [o for o in acct["perp_orders"] if keep_reducing and o.get("reduce_only")]
