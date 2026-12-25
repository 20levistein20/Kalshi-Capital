"""Kalshi perps (perpetual futures, "margin" in the API) public market data -> normalised perp quotes.

Public, unauthenticated GETs of the perps REST API (docs.kalshi.com/margin, docs/PERPS_SPEC.md):
  GET {perps.base}/margin/markets                    every perp: price, bid/ask, reference and mark price,
                                                     contract size, schedule (open/closed), funding settings
  GET {perps.base}/margin/markets/{ticker}/orderbook bid and ask levels (best first) for held/watched perps
  GET {perps.base}/margin/markets/{ticker}/candlesticks   hourly history, cached once a day (backfill)
Nothing here places orders, reads an account or needs a key: engine/http.py refuses account paths.

Units: Kalshi quotes a perp in dollars PER CONTRACT, and one contract is `contract_size` units of the
underlying. WTI at 0.8116 with contract_size 0.01 is $81.16/bbl. The engine works in dollars per
contract throughout (notional = qty x price); `und_px = price / contract_size` is for models.
"""
from __future__ import annotations

from urllib.parse import urlencode

from ..http import HttpError, http_json
from ..util import fnum

BIG = 1e9     # the API reports "no ask" as an enormous number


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


def normalise(m, spec):
    """Raw perp market -> normalised dict, or None. spec = config perps.tickers[ticker] (grp, und, idio)."""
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


def fetch_markets(cfg, http=http_json):
    """{perp id: normalised quote} for the configured tickers (one paged GET), plus stats."""
    pc = cfg.get("perps") or {}
    want = pc.get("tickers") or {}
    out, stats, cursor = {}, {"pages": 0}, ""
    try:
        for _ in range(int(pc.get("max_pages", 5))):
            q = {"limit": 200}
            if cursor:
                q["cursor"] = cursor
            j = _get(pc, "/margin/markets", q, http)
            stats["pages"] += 1
            rows = j.get("markets") if isinstance(j, dict) else None
            if rows is None and isinstance(j, dict):
                rows = (j.get("data") or {}).get("markets") if isinstance(j.get("data"), dict) else None
            for m in rows or []:
                t = m.get("ticker")
                if t in want:
                    n = normalise(m, want[t])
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
                m = j.get("market") if isinstance(j, dict) and "market" in j else j
                n = normalise(m or {}, want[t])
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
    return out
