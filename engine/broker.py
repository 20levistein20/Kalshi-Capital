"""Paper broker for Kalshi binaries. Conservative on purpose: paper results are a floor, not a ceiling.

  * Taker orders fill only against quotes displayed this tick, at most execution.fill_fraction (50%)
    of the displayed size per level, walking the book (depth when fetched, else top of book).
  * Maker orders are post-only: rejected if they would cross. A resting order joins the queue behind
    the size displayed at its price (PredictionMarketBench-style maker queue) and fills ONLY when
    printed trades reach it: prints at its price first consume the queue ahead, prints through its
    price fill it directly; each print counts at execution.maker_print_fraction (50%).
  * Longs are marked at the best bid (no bid: last trade less 10%, once, from a stable reference kept in
    p['mk_ref'], never compounding), never at mid.
  * Fees on every fill with the series' own multiplier; maker fees only where the series charges them.
  * Settlement pays Kalshi's official `result` / settlement value.
  * Cash-funded, no naked shorts (short YES = buy NO), every buy carries `fair`.
"""
from __future__ import annotations

import math

from fund.sizing import market_meta
from fund.subjects import subject_key

from . import perps as PERP
from . import perpmaker
from .fees import fee as calc_fee
from .model import split_token

EPS = 1e-9
HAIRCUT = 0.9                    # no bid: the last trade (or the last known reference) less 10%, applied once


class Broker:
    def __init__(self, cfg, now, tick_no, book, trades=None, gate=None, perps=None, perp_trades=None):
        self.cfg = cfg
        self.perp_trades = perp_trades or {}   # perp ticker -> [{'ts','px','n','side'}] new public prints this tick
        self.perp_left = {}             # (perp ticker, print index) -> contracts of that print still unallocated, fund-wide
        self.perps = perps or {}        # perp id 'P:<ticker>' -> normalised perp quote (engine/adapters/perps.py)
        self.now = now
        self.tick_no = tick_no
        self.book = book                # market id -> Market
        self.trades = trades or {}      # market id -> [{'ts','yp','n','side'}] new prints this tick
        self.gate = gate
        self.fills = []
        self.ex = cfg["execution"]
        self.taken = {}                 # (market, token side, 'ask'|'bid', px) -> contracts taken this tick, fund-wide
        self.print_left = {}            # (market, print index) -> contracts of that print still unallocated, fund-wide
        self._ctx = None                # {"oid", "posted_ts"} of the resting order a maker fill belongs to (rows only)

    # ------------------------------------------------------------------ quotes
    def inst_of(self, tok):
        mid, side = split_token(tok)
        return self.book.get(mid), side

    @staticmethod
    def levels(m, side, want):
        """Takeable levels, best first. want='ask' (to buy) or 'bid' (to sell)."""
        lv = m.get("lv")
        if lv:
            if want == "bid":
                raw = lv.get("yes" if side == "Y" else "no") or []
                return [(float(p), float(s)) for p, s in raw if s and s > 0 and 0 < p < 1]
            raw = lv.get("no" if side == "Y" else "yes") or []          # a YES ask is a NO bid at 1 - p
            return [(round(1.0 - float(p), 6), float(s)) for p, s in raw if s and s > 0 and 0 < p < 1]
        if want == "ask":
            px, sz = m.ask(side), m.ask_size(side)
        else:
            px, sz = m.bid(side), m.bid_size(side)
        if px is None or px <= 0 or px >= 1 or not sz or sz <= 0:
            return []
        return [(float(px), float(sz))]

    def _mark_ref(self, tok, p):
        """(mark, ref) for one position. `ref` is the UN-haircut price the mark derives from, or None when this
        call learned nothing new (the market is missing from the fetch, so the old mark is carried).

        The documented "no bid: last trade less 10%" haircut is applied ONCE to a stable reference, never to the
        previous mark: equity() writes the mark back to p["mk"] and the runner calls it several times a tick, so
        haircutting p["mk"] would compound x0.9 per call. The reference is kept in p["mk_ref"]: the last bid, or the
        last trade (side-adjusted) when there is no bid. A position persisted before this field existed has none, so
        its stored mark becomes the reference on first use (one haircut, then stable)."""
        m, side = self.inst_of(tok)
        if m is None:
            return p.get("mk", p["avg"]), None
        b = m.bid(side)
        if b is not None and b > 0:
            return b, b
        hc = self._haircut(m)
        last = m.get("last")
        if last is not None:
            ref = max(0.0, last if side == "Y" else 1.0 - last)
            return ref * hc, ref
        ref = p.get("mk_ref")
        if ref is None:
            ref = p.get("mk", p["avg"])
        return ref * hc, ref

    def _haircut(self, m):
        """The no-bid haircut for market `m`. HAIRCUT (0.9) unless config `execution.closed_haircut` is set AND the
        market is past its close (closed, result not posted yet): then that factor (1.0 = mark at the last trade).
        The key is absent by default, so nothing changes until the CRO/owner decides (ops/requests, P4 section 2:
        P7-01 was marked 0.891 against a payout of 1.00 for ~24 min on 2026-12-24)."""
        ch = self.ex.get("closed_haircut")
        if ch is None:
            return HAIRCUT
        close = m.get("close")
        return float(ch) if close is not None and float(close) <= float(self.now) else HAIRCUT

    def mark(self, tok, p):
        return self._mark_ref(tok, p)[0]

    def equity(self, acct):
        eq = acct["cash"]
        for tok, p in acct["pos"].items():
            p["mk"], ref = self._mark_ref(tok, p)
            if ref is not None:
                p["mk_ref"] = ref
            eq += p["q"] * p["mk"]
        if acct.get("perp"):
            eq += PERP.unrealised(acct, self.perps)
        return eq

    @staticmethod
    def reserved_cash(acct):
        return sum(o["qty"] * o["limit"] + o.get("fee_est", 0.0) for o in acct["orders"] if o["side"] == "buy")

    def free_cash(self, acct):
        free = acct["cash"] - self.reserved_cash(acct)
        if acct.get("perp"):
            free -= PERP.locked(acct, self.perps)
        return free

    @staticmethod
    def resting_sell_qty(acct, tok):
        return sum(o["qty"] for o in acct["orders"] if o["side"] == "sell" and o["inst"] == tok)

    # ------------------------------------------------------------- bookkeeping
    def _record(self, acct, tok, m, side, qty, px, fee, maker, tag, fair=None, extra=None):
        acct["n_fills"] += 1
        acct["last_fill"] = self.now
        f = {"ts": self.now, "bot": acct["bot"], "pod": acct.get("pod"), "inst": tok, "side": side,
             "qty": round(qty, 6), "px": round(px, 6), "fee": round(fee, 4), "maker": bool(maker),
             "tag": (tag or "")[:40], "title": ((m.get("title") if m else None) or tok)[:90]}
        if fair is not None:
            f["fair"] = round(fair, 4)
            fs = fair if tok.endswith(":Y") else 1.0 - fair
            f["edge"] = round(fs - px, 4)
        if extra:
            f.update(extra)
        if self._ctx:                    # which order filled and when it was posted: descriptive, no logic reads it
            f.update(self._ctx)
        self.fills.append(f)
        return f

    def _apply(self, acct, tok, m, dq, px, fee, maker, tag, fair=None):
        pos = acct["pos"]
        p = pos.get(tok)
        if p is None:
            mm = market_meta(m)
            p = {"q": 0.0, "avg": 0.0, "fee": 0.0, "open": self.now, "real": 0.0, "mk": px, "mm": mm,
                 "subj": subject_key(m), "t": (m.get("title") or tok)[:70], "close": m.get("close"),
                 "bq": 0.0, "fsum": 0.0}
            pos[tok] = p
        realized = 0.0
        if dq > 0:
            p["avg"] = (p["q"] * p["avg"] + dq * px) / (p["q"] + dq)
            p["q"] += dq
            p["fee"] = p.get("fee", 0.0) + fee
            if fair is not None:
                fs = fair if tok.endswith(":Y") else 1.0 - fair
                p["bq"] += dq
                p["fsum"] += dq * fs
            acct["cash"] -= dq * px + fee
        else:
            q = -dq
            frac = q / p["q"] if p["q"] > 0 else 1.0
            realized = (px - p["avg"]) * q
            p["fee"] = p.get("fee", 0.0) * (1.0 - frac)
            p["q"] -= q
            acct["cash"] += q * px - fee
        p["real"] = p.get("real", 0.0) + realized - fee
        acct["real"] += realized - fee
        acct["fees"] += fee
        rec = self._record(acct, tok, m, "buy" if dq > 0 else "sell", abs(dq), px, fee, maker, tag, fair)
        if p["q"] < 1e-9:
            acct["n_closed"] += 1
            if p.get("real", 0.0) > 0:
                acct["n_wins"] += 1
            del pos[tok]
        return rec

    # --------------------------------------------------------------- execution
    def _reject(self, acct, why):
        acct["rej"] = acct.get("rej", 0) + 1
        acct["last_reject"] = why[:160]
        return []

    def _note_fair(self, acct, m, fair, fair_ts=None):
        subj = subject_key(m)
        s = acct.setdefault("subj", {}).setdefault(subj, {})
        if fair_ts is not None:
            if fair_ts > (s.get("fair_ts") or 0):
                s["fair_ts"] = fair_ts
        elif s.get("fair") is None or abs(fair - s["fair"]) >= 0.01 - 1e-12:
            s["fair_ts"] = self.now
        s["fair"] = round(fair, 4)

    def execute(self, acct, order):
        tok, side = order.get("inst"), order.get("side")
        if not isinstance(tok, str) or side not in ("buy", "sell"):
            return self._reject(acct, "malformed order")
        if PERP.is_perp(tok):
            return self.execute_perp(acct, order)
        try:
            qty = float(order.get("qty"))
            limit = None if order.get("limit") is None else float(order["limit"])
        except (TypeError, ValueError):
            return self._reject(acct, "non-numeric qty/limit")
        if not (qty >= 1) or math.isinf(qty) or (limit is not None and not (0.0 < limit < 1.0)):
            return self._reject(acct, "bad qty/limit")
        qty = float(math.floor(qty + 1e-9))
        m, bside = self.inst_of(tok)
        if m is None or bside is None:
            return self._reject(acct, f"unknown token {tok} (use 'K:<ticker>:Y' or ':N')")
        if m.get("stale") or (m.get("close") and m["close"] <= self.now) or (m.get("status") not in (None, "active")):
            return self._reject(acct, f"{tok} is not open for trading")
        if self.gate is not None and self.gate.halt:
            return self._reject(acct, "HALT: fund-wide stop on new orders")
        fair = order.get("fair")
        if side == "buy":
            try:
                fair = float(fair)
            except (TypeError, ValueError):
                return self._reject(acct, "every buy must carry fair = your P(YES)")
            if not (0.0 <= fair <= 1.0):
                return self._reject(acct, "fair must be a probability")
            fts = order.get("fair_ts") if acct.get("species") == "forecaster" else None
            self._note_fair(acct, m, fair, fts)
        if order.get("post_only"):
            if limit is None:
                return self._reject(acct, "post_only needs a limit")
            return self._rest(acct, tok, m, bside, side, qty, limit, order)
        fills, rej0 = [], acct.get("rej", 0)
        held = (acct["pos"].get(tok) or {}).get("q", 0.0) - self.resting_sell_qty(acct, tok) if side == "sell" else 1.0
        self._taker(acct, tok, m, bside, side, qty, limit, order.get("tag"), fair, fills)
        if not fills and acct.get("rej", 0) == rej0 and held >= 1:
            self._miss(acct, tok, m, bside, side, limit)
        return fills

    def _miss(self, acct, tok, m, bside, side, limit):
        """A taker order that took nothing and was not rejected: nothing was displayed at its limit (the book moved,
        the size is under one contract after the fill fraction, or another bot took it this tick). Counted, so
        'ordered and got nothing' is a number on the account and not an absence in the fills file."""
        lv = self.levels(m, bside, "ask" if side == "buy" else "bid")
        best = f"best {lv[0][0]:.4f} x{lv[0][1]:.0f}" if lv else "no size displayed"
        acct["miss"] = acct.get("miss", 0) + 1
        acct["last_miss"] = f"{tok} {side} limit {'none' if limit is None else format(limit, '.4f')}: nothing to take ({best})"[:160]

    # --------------------------------------------------------------- perps (engine/perps.py)
    def execute_perp(self, acct, order):
        """Taker order in a perp: side buy (go/get longer) or sell (go/get shorter), qty contracts."""
        tok = order["inst"]
        t = PERP.ticker_of(tok)
        qt = self.perps.get(tok)
        if qt is None:
            return self._reject(acct, f"unknown perp {tok} (configured perps only: ctx.perps)")
        if not qt.get("open"):
            return self._reject(acct, f"{t} is closed (perps trade only while the exchange schedule is open)")
        if order.get("post_only"):
            return perpmaker.rest(self, acct, order)        # maker: fills only on public prints (engine/perpmaker.py)
        if self.gate is not None and self.gate.halt:
            return self._reject(acct, "HALT: fund-wide stop on new orders")
        try:
            qty = float(order.get("qty"))
            limit = None if order.get("limit") is None else float(order["limit"])
            fair = float(order.get("fair"))
        except (TypeError, ValueError):
            return self._reject(acct, "perp orders need numeric qty and fair (your fair price per contract)")
        minq = qt.get("minq") or 0.01
        qty = math.floor(qty / minq + 1e-9) * minq
        if not (qty >= minq) or math.isinf(qty) or not (fair > 0):
            return self._reject(acct, "bad perp qty/fair")
        sgn = 1.0 if order["side"] == "buy" else -1.0
        p = PERP.book_of(acct).get(t) or {}
        q0 = p.get("q", 0.0)
        reduce_q = min(qty, abs(q0)) if q0 and (q0 > 0) != (sgn > 0) else 0.0
        inc_q = 0.0 if order.get("reduce_only") else qty - reduce_q
        grp = PERP.stress_params(self.cfg, t)[0]
        want_side = "ask" if sgn > 0 else "bid"
        ff = self.ex["fill_fraction"]
        fills = []
        for px, sz in PERP.levels(qt, want_side):
            if limit is not None and ((sgn > 0 and px > limit + EPS) or (sgn < 0 and px < limit - EPS)):
                break
            key = (tok, want_side, round(px, 6))
            avail = ff * sz - self.taken.get(key, 0.0)
            take_r = min(reduce_q, avail)
            take_r = math.floor(take_r / minq + 1e-9) * minq
            avail -= take_r
            take_i = 0.0
            if inc_q >= minq and avail >= minq:
                take_i = math.floor(min(inc_q, avail) / minq + 1e-9) * minq
                if self.gate is not None and take_i >= minq:
                    take_i, why = self.gate.max_perp(acct, t, sgn * take_i, px, minq)
                    if take_i < minq and not fills and take_r < minq:
                        self._reject(acct, why or "perp sizing")
                cash = self.free_cash(acct) - PERP.fee(self.cfg, take_r * px)
                per = px + PERP.fee(self.cfg, px)                   # 1x collateral plus fee per contract
                take_i = min(take_i, math.floor(max(0.0, cash) / per / minq + 1e-9) * minq)
                if take_i < minq:
                    take_i = 0.0
                    if not fills and take_r < minq:
                        self._reject(acct, "insufficient free cash for 1x perp collateral")
            take = take_r + take_i
            if take < minq:
                break
            f = PERP.fee(self.cfg, take * px)
            PERP.apply_fill(acct, t, sgn * take, px, f, grp, self.now)
            acct["n_fills"] += 1
            acct["last_fill"] = self.now
            rec = {"ts": self.now, "bot": acct["bot"], "pod": acct.get("pod"), "inst": tok,
                   "side": order["side"], "qty": round(take, 6), "px": round(px, 6), "fee": round(f, 4),
                   "maker": False, "tag": (order.get("tag") or "")[:40], "title": (qt.get("title") or t)[:90],
                   "perp": 1, "fair": round(fair, 6), "edge": round(sgn * (fair - px), 6),
                   "und_px": round(px / (qt.get("cs") or 1.0), 4)}
            self.fills.append(rec)
            fills.append(rec)
            self.taken[key] = self.taken.get(key, 0.0) + take
            reduce_q -= take_r
            inc_q -= take_i
            if reduce_q < minq and inc_q < minq:
                break
            if take_i < minq and take_r < minq:
                break
        s = acct.setdefault("perp_fair", {})
        s[t] = [round(fair, 6), self.now]
        return fills

    def _taker(self, acct, tok, m, bside, side, qty, limit, tag, fair, fills):
        ff = self.ex["fill_fraction"]
        rem = qty
        if side == "buy":
            if tok not in acct["pos"] and len(acct["pos"]) >= self.ex.get("max_positions", 60):
                return self._reject(acct, "max positions")
            for px, sz in self.levels(m, bside, "ask"):
                if limit is not None and px > limit + EPS:
                    break
                key = (m["id"], bside, "ask", round(px, 6))
                want = math.floor(min(rem, ff * sz - self.taken.get(key, 0.0)) + 1e-9)   # displayed size is shared by every bot
                if want < 1:
                    break
                if self.gate is not None:
                    want, why = self.gate.max_buy(acct, m, bside, px, want)
                    if want < 1:
                        if not fills:
                            self._reject(acct, why or "sizing")
                        break
                cash = self.free_cash(acct)
                while want >= 1 and want * px + calc_fee(self.cfg, m, px, want) > cash + 1e-9:
                    want -= 1
                if want < 1:
                    if not fills:
                        self._reject(acct, "insufficient cash")
                    break
                fee = calc_fee(self.cfg, m, px, want)
                fills.append(self._apply(acct, tok, m, want, px, fee, False, tag, fair))
                self.taken[key] = self.taken.get(key, 0.0) + want
                rem -= want
                if rem < 1:
                    break
            return rem
        held = (acct["pos"].get(tok) or {}).get("q", 0.0) - self.resting_sell_qty(acct, tok)
        rem = min(rem, max(0.0, math.floor(held + 1e-9)))
        if rem < 1:
            return 0.0
        for px, sz in self.levels(m, bside, "bid"):
            if limit is not None and px < limit - EPS:
                break
            key = (m["id"], bside, "bid", round(px, 6))
            take = math.floor(min(rem, ff * sz - self.taken.get(key, 0.0)) + 1e-9)
            if take < 1:
                break
            fee = calc_fee(self.cfg, m, px, take)
            fills.append(self._apply(acct, tok, m, -take, px, fee, False, tag))
            self.taken[key] = self.taken.get(key, 0.0) + take
            rem -= take
            if rem < 1:
                break
        return rem

    def _queue_ahead(self, m, bside, side, limit):
        """Size displayed at our price on our side of the book, ahead of us."""
        if side == "buy":
            book_side, px = ("yes" if bside == "Y" else "no"), limit
        else:                          # selling YES at L rests as a NO bid at 1 - L
            book_side, px = ("no" if bside == "Y" else "yes"), round(1.0 - limit, 6)
        lv = (m.get("lv") or {}).get(book_side)
        if lv is None:
            b = m.get("yb") if book_side == "yes" else m.get("nb")
            s = m.get("ybs") if book_side == "yes" else m.get("nbs")
            lv = [[b, s]] if b else []
        best = lv[0][0] if lv else None
        for p, s in lv:
            if p is not None and abs(p - px) < 1e-6:
                return float(s or 0.0)
        if best is not None and px > best + 1e-9:
            return 0.0                 # improving the best bid: first in line
        return float(lv[-1][1] or 0.0) if lv else 0.0     # deeper than we can see: assume a full level ahead

    def _rest(self, acct, tok, m, bside, side, qty, limit, order):
        if len(acct["orders"]) >= self.ex["max_resting_orders"]:
            return self._reject(acct, "too many resting orders")
        tick = m.get("tick") or 0.01
        limit = round(round(limit / tick) * tick, 6)
        if not (0.0 < limit < 1.0):
            return self._reject(acct, "limit out of range")
        if side == "buy":
            ask = (self.levels(m, bside, "ask") or [(None, 0)])[0][0]
            if ask is not None and ask <= limit + EPS:
                return self._reject(acct, "post_only buy would cross the ask")
            if tok not in acct["pos"] and len(acct["pos"]) >= self.ex.get("max_positions", 60):
                return self._reject(acct, "max positions")
            if self.gate is not None:
                qty, why = self.gate.max_buy(acct, m, bside, limit, qty, maker=True)
                if qty < 1:
                    return self._reject(acct, why or "sizing")
            fee_est = calc_fee(self.cfg, m, limit, qty, True)
            cash = self.free_cash(acct)
            while qty >= 1 and qty * limit + fee_est > cash + 1e-9:
                qty -= 1
                fee_est = calc_fee(self.cfg, m, limit, qty, True)
            if qty < 1:
                return self._reject(acct, "insufficient cash")
        else:
            bid = (self.levels(m, bside, "bid") or [(None, 0)])[0][0]
            if bid is not None and bid >= limit - EPS:
                return self._reject(acct, "post_only sell would cross the bid")
            held = (acct["pos"].get(tok) or {}).get("q", 0.0) - self.resting_sell_qty(acct, tok)
            qty = min(qty, math.floor(held + 1e-9))
            fee_est = 0.0
            if qty < 1:
                return self._reject(acct, "nothing to sell")
        ttl = int(order.get("ttl") or self.ex["max_order_ttl_ticks"])
        ttl = max(1, min(ttl, self.ex["max_order_ttl_ticks"]))
        acct["oid"] = acct.get("oid", 0) + 1
        o = {"id": acct["oid"], "inst": tok, "side": side, "qty": qty, "limit": limit, "exp": self.tick_no + ttl,
             "ts": self.now, "posted_ts": self.now, "tag": (order.get("tag") or "")[:40], "mm": market_meta(m), "subj": subject_key(m),
             "q_ahead": self._queue_ahead(m, bside, side, limit), "fee_est": fee_est}
        if order.get("fair") is not None:
            o["fair"] = float(order["fair"])
        acct["orders"].append(o)
        return []

    @staticmethod
    def _hits(o, bside, pr):
        """(hits, at_level) for one print against one resting order."""
        L, yp, ts = o["limit"], pr["yp"], pr["side"]
        px = yp if bside == "Y" else round(1.0 - yp, 6)        # print price in the order's token
        if o["side"] == "buy":
            # our bid is hit by a taker SELLING our token: taker bought the other side
            if ts != ("no" if bside == "Y" else "yes") or px > L + EPS:
                return False, False
            return True, abs(px - L) < 1e-6
        if ts != ("yes" if bside == "Y" else "no") or px < L - EPS:
            return False, False
        return True, abs(px - L) < 1e-6

    def process_resting(self, acct):
        """Fill or expire resting orders against this tick's prints. Run before the strategy acts."""
        pf = self.ex.get("maker_print_fraction", 0.5)
        keep, fills = [], []
        for o in acct["orders"]:
            if self.tick_no >= o["exp"]:
                continue
            mid, bside = split_token(o["inst"])
            m = self.book.get(mid)
            prints = [p for p in self.trades.get(mid, []) if p["ts"] > o["ts"]]
            if m is None or not prints:
                keep.append(o)
                continue
            got, used = 0.0, []
            all_prints = self.trades.get(mid, [])
            for idx, pr in sorted(((i, p) for i, p in enumerate(all_prints) if p["ts"] > o["ts"]), key=lambda x: x[1]["ts"]):
                hit, at = self._hits(o, bside, pr)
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
                key = (mid, idx)
                left = self.print_left.get(key, avail)      # a print fills the fund's orders once, in time priority
                share = min(left, max(0.0, o["qty"] - got))
                if share > 0:
                    got += share
                    used.append((key, left, share))
            take = math.floor(min(o["qty"], got) + 1e-9)
            spent = float(take)
            for key, left, share in used:                    # book only what was actually taken
                x = min(share, spent)
                self.print_left[key] = left - x
                spent -= x
            if take >= 1:
                L = o["limit"]
                self._ctx = {"oid": o["id"], **({"posted_ts": o["posted_ts"]} if o.get("posted_ts") is not None else {})}
                if o["side"] == "buy":
                    fee = calc_fee(self.cfg, m, L, take, True)
                    o["qty"] -= take                     # release the reservation before booking
                    o["fee_est"] = calc_fee(self.cfg, m, L, o["qty"], True) if o["qty"] >= 1 else 0.0
                    cash_ok = acct["cash"] - (PERP.locked(acct, self.perps) if acct.get("perp") else 0.0)   # perp collateral is not spendable
                    while take >= 1 and take * L + fee > cash_ok + 1e-9:
                        take -= 1
                        fee = calc_fee(self.cfg, m, L, take, True)
                    if take >= 1:
                        fills.append(self._apply(acct, o["inst"], m, take, L, fee, True, o.get("tag"), o.get("fair")))
                else:
                    take = min(take, math.floor((acct["pos"].get(o["inst"]) or {}).get("q", 0.0) + 1e-9))
                    if take >= 1:
                        fee = calc_fee(self.cfg, m, L, take, True)
                        o["qty"] -= take
                        fills.append(self._apply(acct, o["inst"], m, -take, L, fee, True, o.get("tag")))
            self._ctx = None
            o["ts"] = max(p["ts"] for p in prints)       # prints are consumed once
            if o["qty"] >= 1:
                keep.append(o)
        acct["orders"] = keep
        fills += perpmaker.process(self, acct)
        return fills

    def cancel_buys(self, acct):
        acct["orders"] = [o for o in acct["orders"] if o["side"] != "buy"]
        perpmaker.cancel(acct, keep_reducing=True)           # resting perp quotes that could add risk

    # --------------------------------------------------------------- settlement
    def settle(self, acct, resolved):
        """Pay out positions in markets with an official result. resolved: market id -> YES payout."""
        out = []
        for tok, p in list(acct["pos"].items()):
            mid, side = split_token(tok)
            if mid not in resolved:
                continue
            yes = float(resolved[mid])
            pay = yes if side == "Y" else 1.0 - yes
            q = p["q"]
            acct["cash"] += q * pay
            realized = (pay - p["avg"]) * q
            p["real"] = p.get("real", 0.0) + realized
            acct["real"] += realized
            acct["last_fill"] = self.now
            acct["n_settled"] = acct.get("n_settled", 0) + 1
            if p.get("bq", 0) > 0:
                fair_side = p["fsum"] / p["bq"]
                acct["edge_n"] = acct.get("edge_n", 0) + p["bq"]
                acct["edge_sum"] = acct.get("edge_sum", 0.0) + p["bq"] * (fair_side - p["avg"])
                acct["real_edge_sum"] = acct.get("real_edge_sum", 0.0) + p["bq"] * (pay - p["avg"])
                br = acct.setdefault("brier", [])
                br.append([round(fair_side, 4), round(pay, 4), round(p["avg"], 4)])
                del br[:-400]
                # Sample size of the edge figures above, in INDEPENDENT bets (additive; edge_n stays lots): one count per
                # settled position and one per distinct event, because the nested rungs of one close settle together
                # and are one bet (LESSONS 2026-12-29: "11 of 11" was 3 closes). edge_pos_lots is the lots those
                # positions carried, so a reader can see how much of edge_n the new counts cover (accounts older than
                # this change were booked in edge_n only).
                ev = (self.book.get(mid) or {}).get("event") or mid.rsplit("-", 1)[0]
                acct["edge_pos"] = acct.get("edge_pos", 0) + 1
                acct["edge_pos_lots"] = acct.get("edge_pos_lots", 0) + p["bq"]
                evs = acct.setdefault("edge_evs", [])
                if ev not in evs:
                    evs.append(ev)
                    del evs[:-400]
            m = self.book.get(mid)
            rec = self._record(acct, tok, m, "settle", q, pay, 0.0, False, "settlement",
                               extra={"pnl": round(p["real"], 4), "title": ((m or {}).get("title") or p.get("t") or tok)[:90]})
            acct["n_fills"] -= 1                       # a settlement is not a fill
            out.append(rec)
            acct["n_closed"] += 1
            if p.get("real", 0.0) > 0:
                acct["n_wins"] += 1
            del acct["pos"][tok]
            acct["orders"] = [o for o in acct["orders"] if split_token(o["inst"])[0] != mid]
        return out

    def _liquidate_one(self, acct, tok, p, tag):
        m, _ = self.inst_of(tok)
        mk = self.mark(tok, p)
        q = p["q"]
        fee = calc_fee(self.cfg, m, mk, q) if (m is not None and 0 < mk < 1) else 0.0
        realized = (mk - p["avg"]) * q
        acct["cash"] += q * mk - fee
        p["real"] = p.get("real", 0.0) + realized - fee
        acct["real"] += realized - fee
        acct["fees"] += fee
        self.fills.append({"ts": self.now, "bot": acct["bot"], "pod": acct.get("pod"), "inst": tok, "side": "sell",
                           "qty": round(q, 6), "px": round(mk, 6), "fee": round(fee, 4), "maker": False, "tag": tag,
                           "title": (p.get("t") or tok)[:90]})
        acct["n_closed"] += 1
        del acct["pos"][tok]

    def liquidate(self, acct, tag="liquidation"):
        """Close everything at liquidation marks (bid; perps at their conservative mark), taker fees charged."""
        acct["orders"] = []
        perpmaker.cancel(acct)
        for tok, p in list(acct["pos"].items()):
            self._liquidate_one(acct, tok, p, tag)
        if acct.get("perp"):
            PERP.liquidate(acct, self.perps, self.cfg, self.now, tag, self.fills)

    def close_worst_first(self, acct, need_cash, tag="red: excess closed"):
        """Close positions, worst (lowest mark / cost) first, until free cash covers need_cash."""
        self.cancel_buys(acct)
        if acct.get("perp") and self.free_cash(acct) < need_cash - 1e-6:
            PERP.liquidate(acct, self.perps, self.cfg, self.now, tag, self.fills)   # perps lock the most cash
        order = sorted(acct["pos"].items(), key=lambda kv: (self.mark(kv[0], kv[1]) / kv[1]["avg"]) if kv[1]["avg"] > 0 else 0.0)
        for tok, p in order:
            if self.free_cash(acct) >= need_cash - 1e-6:
                break
            self._liquidate_one(acct, tok, p, tag)
