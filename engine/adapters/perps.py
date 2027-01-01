"""Kalshi perps (perpetual futures, "margin" in the API) public market data -> normalised perp quotes.

Public, unauthenticated GETs of the perps REST API (docs.kalshi.com/margin, docs/PERPS_SPEC.md):
  GET {perps.base}/margin/markets                    every perp: price, bid/ask, reference and mark price,
                                                     contract size, schedule (open/closed), funding settings
  GET {perps.base}/margin/markets/{ticker}/orderbook bid and ask levels (best first) for held/watched perps
  GET {perps.base}/margin/markets/{ticker}/candlesticks   hourly history, cached once a day (backfill)
  GET {perps.base}/margin/trades?ticker=...&min_ts=...    public prints (only for perps with a resting maker order)
Nothing here places orders, reads an account or needs a key: engine/http.py refuses account paths.

Units: Kalshi quotes a perp in dollars PER CONTRACT, and one contract is `contract_size` units of the
underlying. WTI at 0.8116 with contract_size 0.01 is $81.16/bbl. The engine works in dollars per
contract throughout (notional = qty x price); `und_px = price / contract_size` is for models.
"""
from __future__ import annotations

import time
from urllib.parse import urlencode

from ..http import HttpError, http_json
from ..util import fnum, parse_iso

BIG = 1e9     # the API reports "no ask" as an enormous number

# A perp whose index (`ref`) has not been re-stamped for this long while the schedule says it is open carries
# `stale_ref: 1` on its record (absent otherwise). Measured on the ledger 2026-12-19..29 (open rows with a ref_ts,
# age = frame ts - ref_ts, negative = fresh): every healthy run of one ref_ts peaks under 26 s, every frozen run peaks
# over 3,400 s, none in between, so any threshold from 60 s to 3,000 s flags the same episodes; 300 s keeps the margin
# on both sides. Override with cfg["perps"]["stale_ref_s"] (seconds, > 0). ops/requests/P6-ref-ts-after-frame-ts.md
STALE_REF_S = 300.0


def stale_ref_s(cfg=None):
    """The staleness threshold in seconds: cfg["perps"]["stale_ref_s"] when it is a positive number, else STALE_REF_S."""
    v = fnum(((cfg or {}).get("perps") or {}).get("stale_ref_s"))
    return v if v is not None and v > 0 else STALE_REF_S


def _px(v):
    if isinstance(v, dict):
        v = v.get("price")
    x = fnum(v)
    if x is None or x <= 0 or x >= BIG:
        return None
    return x


def _ts(v):
    if isinstance(v, dict):
        t = fnum(v.get("ts_ms"))
        return None if t is None else t / 1000.0
    return None


def normalise(m, spec, now=None, stale_s=STALE_REF_S):
    """Raw perp market -> normalised dict, or None. spec = config perps.tickers[ticker] (grp, und, idio).

    now (optional, unix seconds: when the response was received): with it, an OPEN perp whose `ref_ts` is more than
    `stale_s` older than `now` gets `stale_ref: 1`. No `now`, no `ref_ts`, a closed perp or a ref_ts at or after `now`
    (the older perps-last frames had it later than the frame ts) add nothing, so a healthy record is unchanged."""
    t = m.get("ticker")
    if not t:
        return None
    bid, ask = _px(m.get("bid")), _px(m.get("ask"))
    if bid is not None and ask is not None and bid > ask:
        bid = ask = None
    cs = fnum(m.get("contract_size"), None) or 1.0
    sched = m.get("schedule") or {}
    is_open = sched.get("is_open")
    out = {
        "id": "P:" + t, "ticker": t, "kind": "perp", "title": (m.get("title") or t)[:80],
        "cls": m.get("asset_class"), "status": m.get("status"),
        "bid": bid, "ask": ask, "bs": fnum(m.get("bid_size_fp"), 0.0) if bid else 0.0,
        "as": fnum(m.get("ask_size_fp"), 0.0) if ask else 0.0,
        "last": _px(m.get("price")), "ref": _px(m.get("reference_price")), "ref_ts": _ts(m.get("reference_price")),
        "mark": _px(m.get("settlement_mark_price")), "cs": cs,
        "tick": fnum(m.get("tick_size"), 0.0001) or 0.0001, "minq": fnum(m.get("minimum_quantity"), 0.01) or 0.01,
        "open": 1 if is_open else 0, "next_open": (fnum(sched.get("next_open_ts")) or None),
        "next_close": (fnum(sched.get("next_close_ts")) or None),      # next scheduled close (daily breaks too), None if none
        "oi": fnum(m.get("open_interest"), 0.0), "vol24n": fnum(m.get("volume_24h_notional_value_dollars"), 0.0),
        "fcap": fnum(m.get("funding_cap")), "fdead": fnum(m.get("funding_deadband")),
        "funit": m.get("funding_limit_unit"),
        "und": (spec or {}).get("und") or m.get("underlying_ticker"), "grp": (spec or {}).get("grp", "OTHER"),
    }
    for key in ("funding_rate", "predicted_funding_rate", "estimated_funding_rate", "next_funding_rate"):
        v = fnum(m.get(key))
        if v is not None:
            out["fr"] = v
            break
    halts = m.get("halt_sources")                     # top-level list on the market (empty when nothing halts it)
    if halts is None:
        halts = sched.get("halt_sources")
    if isinstance(halts, (list, tuple)) and halts:
        out["halt_sources"] = [h if isinstance(h, (str, int, float)) else str(h)[:80] for h in halts][:5]
    if is_open is None:                               # schedule missing: trust status only
        out["open"] = 1 if m.get("status") == "active" else 0
    if now is not None and out["open"] and out["ref_ts"] is not None and now - out["ref_ts"] > stale_s:
        out["stale_ref"] = 1                          # open book, index frozen (CME break, holiday, weekend: venue says open)
    return out


def _get(pc, path, params, http):
    base = pc.get("base", "https://external-api.kalshi.com/trade-api/v2")
    url = f"{base}{path}?{urlencode(params)}" if params else f"{base}{path}"
    try:
        return http(url)
    except HttpError as e:
        alt = pc.get("base_alt")
        if alt and e.status in (0, 403, 404, 502, 503):
            return http(f"{alt}{path}?{urlencode(params)}" if params else f"{alt}{path}")
        raise


def fetch_markets(cfg, http=http_json, clock=time.time):
    """{perp id: normalised quote} for the configured tickers (one paged GET), plus stats.
    `clock` stamps the moment each response arrives; it is the "now" of the `stale_ref` test (cfg perps.stale_ref_s)."""
    pc = cfg.get("perps") or {}
    thr = stale_ref_s(cfg)
    want = pc.get("tickers") or {}
    out, stats, cursor = {}, {"pages": 0}, ""
    try:
        for _ in range(int(pc.get("max_pages", 5))):
            q = {"limit": 200}
            if cursor:
                q["cursor"] = cursor
            j = _get(pc, "/margin/markets", q, http)
            got_at = clock()
            stats["pages"] += 1
            rows = j.get("markets") if isinstance(j, dict) else None
            if rows is None and isinstance(j, dict):
                rows = (j.get("data") or {}).get("markets") if isinstance(j.get("data"), dict) else None
            for m in rows or []:
                t = m.get("ticker")
                if t in want:
                    n = normalise(m, want[t], got_at, thr)
                    if n:
                        out[n["id"]] = n
            cursor = (j.get("cursor") or "") if isinstance(j, dict) else ""
            if not cursor or len(out) >= len(want):
                break
    except HttpError as e:
        stats["err"] = str(e)[:160]
    missing = [t for t in want if "P:" + t not in out]
    if missing and not stats.get("err"):                 # list endpoint may page differently: fetch singles
        for t in missing[: int(pc.get("max_single", 12))]:
            try:
                j = _get(pc, f"/margin/markets/{t}", {}, http)
                got_at = clock()
                m = j.get("market") if isinstance(j, dict) and "market" in j else j
                n = normalise(m or {}, want[t], got_at, thr)
                if n:
                    out[n["id"]] = n
            except HttpError as e:
                stats.setdefault("single_err", []).append(f"{t}: {str(e)[:60]}")
    stats["n"] = len(out)
    return out, stats


def _levels(arr):
    out = []
    for lv in arr or []:
        try:
            if isinstance(lv, dict):
                px, sz = lv.get("price") or lv.get("price_dollars"), lv.get("quantity") or lv.get("size") or lv.get("quantity_fp")
            else:
                px, sz = lv[0], lv[1]
            px, sz = float(px), float(sz)
        except (TypeError, ValueError, IndexError):
            continue
        if 0 < px < BIG and sz > 0:
            out.append([round(px, 6), sz])
    return out


def parse_book(j, levels=5):
    """{'bids': [[px, sz]..] best (highest) first, 'asks': [[px, sz]..] best (lowest) first}."""
    ob = (j or {}).get("orderbook") or (j or {}).get("orderbook_fp") or j or {}
    bids = _levels(ob.get("bids") or ob.get("bid") or ob.get("bids_dollars") or ob.get("long"))
    asks = _levels(ob.get("asks") or ob.get("ask") or ob.get("asks_dollars") or ob.get("short"))
    bids.sort(key=lambda x: -x[0])
    asks.sort(key=lambda x: x[0])
    return {"bids": bids[:levels], "asks": asks[:levels]}


def fetch_books(cfg, ids, http=http_json, levels=5):
    pc = cfg.get("perps") or {}
    out, errs = {}, 0
    for pid in ids:
        t = pid[2:]
        try:
            b = parse_book(_get(pc, f"/margin/markets/{t}/orderbook", {"depth": levels}, http), levels)
            if b["bids"] or b["asks"]:
                out[pid] = b
        except HttpError:
            errs += 1
    return out, errs


CANDLE_SPIKE = 0.30     # a close, high or low further than this (fraction) from its neighbours is a venue glitch


def clean_candles(rows, tol=CANDLE_SPIKE):
    """(rows, n_clamped, n_dropped): hourly candles [[ts, o, h, l, c, v], ..] (oldest first) with venue glitches removed.
    Seen 2026-12-31: KXWTIFUTURE high 1.9999 on a 0.79-0.81 hour, KXTTFFUTURE low and close 0.1 on a 0.70 hour.
    - a row whose CLOSE is more than `tol` away from the close of EVERY neighbour it has (previous, next) is dropped
      (a real move shows in the neighbour; a single-hour print that nobody else confirms does not);
    - a high more than `tol` above max(open, close, neighbours' closes), or a low more than `tol` below the min of them,
      is clamped to max/min(open, close) (the wick is the glitch, the body is the price).
    Pure and idempotent; a row that is not a well-formed list is passed through untouched. Neighbours are the adjacent
    rows of the input, so the first and last row are judged on the one neighbour they have (a lone row is never touched)."""
    rows = list(rows or [])

    def _c(r):
        try:
            return float(r[4]) if isinstance(r, (list, tuple)) and len(r) >= 5 and r[4] is not None and float(r[4]) > 0 else None
        except (TypeError, ValueError):
            return None

    def _nb(seq, i):
        return [x for x in (_c(seq[i - 1]) if i > 0 else None, _c(seq[i + 1]) if i + 1 < len(seq) else None) if x is not None]

    keep, dropped = [], 0
    for i, r in enumerate(rows):                     # pass 1: single-hour closes nobody confirms
        c, nb = _c(r), _nb(rows, i)
        if c is not None and nb and all(abs(c - x) / x > tol for x in nb):
            dropped += 1
        else:
            keep.append(r)
    out, clamped = [], 0
    for i, r in enumerate(keep):                     # pass 2: wicks, judged against the surviving neighbours
        c = _c(r)
        if c is None:
            out.append(r)
            continue
        r = list(r)
        nb = _nb(keep, i)
        try:
            o = float(r[1]) if r[1] is not None else c
            top, bot = max([o, c] + nb), min([o, c] + nb)
            if r[2] is not None and float(r[2]) > top * (1 + tol):
                r[2] = max(o, c)
                clamped += 1
            if r[3] is not None and float(r[3]) < bot * (1 - tol):
                r[3] = min(o, c)
                clamped += 1
        except (TypeError, ValueError):
            pass
        out.append(r)
    return out, clamped, dropped


def fetch_candles(cfg, ticker, start_ts, end_ts, period_min=60, http=http_json):
    """[[ts, open, high, low, close, volume]] (dollars per contract), oldest first. Tolerant parser."""
    pc = cfg.get("perps") or {}
    j = _get(pc, f"/margin/markets/{ticker}/candlesticks",
             {"start_ts": int(start_ts), "end_ts": int(end_ts), "period_interval": int(period_min)}, http)
    rows = (j or {}).get("candlesticks") or (j or {}).get("candles") or []
    out = []
    for c in rows:
        ts = fnum(c.get("end_period_ts") or c.get("ts") or c.get("end_ts") or c.get("start_ts"))
        p = c.get("price") if isinstance(c.get("price"), dict) else c
        vals = [fnum(p.get(k) if isinstance(p, dict) else None) for k in ("open", "high", "low", "close")]
        if ts is None or vals[3] is None:
            continue
        if ts > 1e12:
            ts /= 1000.0
        out.append([ts] + vals + [fnum(c.get("volume") or c.get("volume_fp"), 0.0)])
    out.sort(key=lambda r: r[0])
    return clean_candles(out)[0]


_BUY = ("buy", "bid", "long", "yes", "b")
_SELL = ("sell", "ask", "short", "no", "s", "a")


def parse_trade(tr, ticker=None):
    """One public perp print -> {'id','ts','px','n','side'} or None. Tolerant: the JSON shape of GET /margin/trades was
    checked live on the metals perps 2026-12-27 (docs/PERPS_SPEC.md), the energy perps are unchecked. side is the TAKER's direction ('buy' lifted the ask, 'sell' hit the bid) or None
    when the row does not say; the maker queue then fills only on prints strictly THROUGH an order's price."""
    if not isinstance(tr, dict):
        return None
    t = tr.get("ticker") or tr.get("market_ticker") or tr.get("market")
    if ticker and t and t != ticker:
        return None
    px = _px(tr.get("price") if tr.get("price") is not None else tr.get("price_dollars"))
    n = fnum(tr.get("count_fp"))
    if n is None:
        n = fnum(tr.get("count") if tr.get("count") is not None else (tr.get("quantity") if tr.get("quantity") is not None else tr.get("size")))
    ts = parse_iso(tr.get("created_time") or tr.get("create_time")) if isinstance(tr.get("created_time") or tr.get("create_time"), str) else None
    if ts is None:
        raw = fnum(tr.get("ts") if tr.get("ts") is not None else tr.get("timestamp"))
        if raw is None and tr.get("ts_ms") is not None:
            raw = fnum(tr.get("ts_ms")) / 1000.0
        ts = raw / 1000.0 if raw is not None and raw > 1e12 else raw
    if px is None or not n or n <= 0 or ts is None:
        return None
    sd = str(tr.get("taker_side") or tr.get("side") or tr.get("aggressor_side") or "").lower()
    side = "buy" if sd in _BUY else ("sell" if sd in _SELL else None)
    return {"id": tr.get("trade_id") or tr.get("id"), "ts": float(ts), "px": float(px), "n": float(n), "side": side}


def fetch_trades(cfg, ticker, min_ts, http=http_json, pages=3):
    """Public prints of one perp since min_ts, oldest first, paged by cursor: (prints, stats). Never raises."""
    pc = cfg.get("perps") or {}
    prints, st, cursor = [], {"pages": 0}, ""
    for _ in range(int(pc.get("trade_pages", pages))):
        q = {"ticker": ticker, "limit": 1000, "min_ts": int(min_ts)}
        if cursor:
            q["cursor"] = cursor
        try:
            j = _get(pc, "/margin/trades", q, http)
        except HttpError as e:
            st["err"] = str(e)[:120]
            break
        st["pages"] += 1
        rows = (j or {}).get("trades") if isinstance(j, dict) else None
        for tr in rows or []:
            p = parse_trade(tr, ticker)
            if p and p["ts"] > min_ts:
                prints.append(p)
        cursor = (j.get("cursor") or "") if isinstance(j, dict) else ""
        if not cursor:
            break
    else:
        st["truncated"] = True
    prints.sort(key=lambda r: r["ts"])
    return prints, st
