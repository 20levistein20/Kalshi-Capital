"""Kalshi public market data -> normalised binary markets.

Uses only unauthenticated endpoints of the Trade API v2 (docs.kalshi.com):
  GET /markets          fixed-point fields (*_dollars, *_fp); legacy cent fields were removed in 2026
  GET /series           category and fee settings per series (cached daily)
  GET /events          mutually_exclusive flag per event (cached)
  GET /markets/{ticker}/orderbook   top-5 depth for held / resting / watched markets
  GET /markets/trades  trade prints (price, count, taker side): the only thing that fills maker orders
Nothing here places orders or needs an account. Ported from the factory arena (tested on the live venue).
"""
from __future__ import annotations

import time
from urllib.parse import urlencode

from ..http import HttpError, http_json
from ..util import fnum, parse_iso

CRYPTO = {"KXBTC": "BTC", "KXETH": "ETH", "KXSOL": "SOL", "KXXRP": "XRP", "KXDOGE": "DOGE", "KXINX": "SPX", "KXNASDAQ100": "NDX"}
CAT_PREFIX = [
    (("KXBTC", "KXETH", "KXSOL", "KXXRP", "KXDOGE", "KXCRYPTO"), "crypto"),
    (("KXHIGH", "KXLOW", "KXRAIN", "KXSNOW", "KXTEMP", "KXHURR", "KXWEATHER"), "weather"),
    (("KXFED", "KXCPI", "KXGDP", "KXPAYROLL", "KXJOBS", "KXU3", "KXPCE", "KXRATE", "KXRECESS", "KXECON"), "economics"),
    (("KXNFL", "KXNBA", "KXMLB", "KXNHL", "KXNCAA", "KXUFC", "KXEPL", "KXATP", "KXWTA", "KXPGA", "KXMLS", "KXF1", "KXWNBA", "KXSOCCER", "KXTENNIS", "KXGOLF", "KXBOX"), "sports"),
    (("KXWTI", "KXWHENWTI", "KXBRENT", "KXNATGAS", "KXNGAS", "KXTTF", "KXAAAGAS", "KXDIESEL", "KXGOLD", "KXWHENGOLD",
      "KXSILVER", "KXWHENSILVER", "KXCOPPER", "KXPLATINUM", "KXPALLADIUM", "KXEIA", "KXSPR", "KXOILRIGS", "KXHORMUZ"),
     "commodities"),
    (("KXINX", "KXNASDAQ", "KXSP", "KXTSLA", "KXNVDA", "KXUSD", "KXEUR", "KXTNOTE"), "finance"),
    (("KXPRES", "KXSENATE", "KXHOUSE", "KXGOV", "KXELECT", "KXTRUMP", "KXCONGRESS", "KXSCOTUS", "KXMAYOR", "KXAPPROVE"), "politics"),
]
RESOLVED_STATUS = {"determined", "finalized", "settled", "amended"}


TERMINAL = {"KXBTC": "BTC", "KXBTCD": "BTC", "KXETH": "ETH", "KXETHD": "ETH", "KXSOL": "SOL", "KXSOLD": "SOL",
            "KXXRP": "XRP", "KXXRPD": "XRP", "KXDOGE": "DOGE", "KXDOGED": "DOGE", "KXINX": "SPX", "KXINXU": "SPX",
            "KXNASDAQ100": "NDX", "KXNASDAQ100U": "NDX",
            # commodities: terminal-price ladders only (one number at one instant). Path series (MAX/MIN/HIGHM/
            # LOWM/HIT) measure a different quantity and get no underlying, so they are separate subjects.
            "KXWTI": "WTI", "KXWTIW": "WTI", "KXWTIDIRY": "WTI", "KXBRENTD": "BRENT", "KXBRENTW": "BRENT",
            "KXBRENTMON": "BRENT", "KXNATGASD": "NG", "KXNATGASW": "NG", "KXNATGASMON": "NG", "KXTTFD": "TTF",
            "KXTTFW": "TTF", "KXTTFMON": "TTF", "KXGOLDD": "GOLD", "KXGOLDW": "GOLD", "KXGOLDMON": "GOLD",
            "KXGOLDDIRY": "GOLD", "KXSILVERD": "SILVER", "KXSILVERW": "SILVER", "KXSILVERMON": "SILVER",
            "KXCOPPERD": "COPPER", "KXCOPPERW": "COPPER", "KXCOPPERMON": "COPPER", "KXAAAGASD": "AAAGAS",
            "KXAAAGASW": "AAAGAS", "KXAAAGASM": "AAAGAS", "KXDIESELD": "AAADSL", "KXDIESELW": "AAADSL",
            "KXDIESELMON": "AAADSL"}


def _und(series):
    """Underlying of a TERMINAL-price ladder only (exact series). Path-dependent series (KXBTCMAXMON, KXINXMAXY,
    15-minute up/down...) are a different quantity and get no underlying."""
    return TERMINAL.get(series or "")


def _cat(series, meta):
    for prefixes, name in CAT_PREFIX:
        if name == "commodities" and series.startswith(prefixes):
            return name
    c = (meta or {}).get("c")
    if c:
        c = c.lower()
        for key, norm in (("crypto", "crypto"), ("climate", "weather"), ("weather", "weather"), ("econom", "economics"),
                          ("financ", "finance"), ("sport", "sports"), ("politic", "politics"), ("election", "politics"),
                          ("world", "geopolitics"), ("tech", "tech"), ("science", "tech"), ("entertain", "culture"),
                          ("culture", "culture"), ("compan", "finance"), ("mention", "mentions"), ("health", "other")):
            if key in c:
                return norm
        return "other"
    for prefixes, name in CAT_PREFIX:
        if series.startswith(prefixes):
            return name
    return "other"


def _tick(m, px):
    rngs = m.get("price_ranges") or []
    best = None
    for r in rngs:
        s, e, st = fnum(r.get("start")), fnum(r.get("end")), fnum(r.get("step"))
        if st is None:
            continue
        if px is not None and s is not None and e is not None and s <= px <= e:
            return st
        best = st if best is None else max(best, st)
    return best or 0.01


def normalise(m, series_meta, now):
    """Raw Kalshi market dict -> normalised market dict (or None if unusable)."""
    t = m.get("ticker")
    if not t:
        return None
    ev = m.get("event_ticker") or t
    series = ev.split("-")[0]
    meta = (series_meta or {}).get(series)
    yb, ya = fnum(m.get("yes_bid_dollars")), fnum(m.get("yes_ask_dollars"))
    nb, na = fnum(m.get("no_bid_dollars")), fnum(m.get("no_ask_dollars"))
    if yb is not None and yb <= 0:
        yb = None
    if ya is not None and (ya >= 1 or ya <= 0):
        ya = None
    if nb is not None and nb <= 0:
        nb = None
    if na is not None and (na >= 1 or na <= 0):
        na = None
    if na is None and yb is not None:
        na = round(1.0 - yb, 6)
    if nb is None and ya is not None:
        nb = round(1.0 - ya, 6)
    ybs, yas = fnum(m.get("yes_bid_size_fp"), 0.0), fnum(m.get("yes_ask_size_fp"), 0.0)
    last = fnum(m.get("last_price_dollars"))
    if last is not None and last <= 0:
        last = None
    title = (m.get("title") or "").strip()
    sub = (m.get("yes_sub_title") or "").strip()
    if sub and sub.lower() not in title.lower():
        title = f"{title} [{sub}]" if title else sub
    out = {
        "id": "K:" + t, "desk": "kalshi", "kind": "binary", "title": title[:160],
        "event": "K:" + ev, "series": series, "cat": _cat(series, meta),
        "close": parse_iso(m.get("close_time")), "status": m.get("status"),
        "yb": yb, "ya": ya, "ybs": ybs if yb is not None else 0.0, "yas": yas if ya is not None else 0.0,
        "nb": nb, "na": na, "nbs": yas if nb is not None else 0.0, "nas": ybs if na is not None else 0.0,
        "last": last, "vol": fnum(m.get("volume_fp"), 0.0), "vol24": fnum(m.get("volume_24h_fp"), 0.0),
        "oi": fnum(m.get("open_interest_fp"), 0.0),
        "fee": ["k", (meta or {}).get("m", 1.0) or 1.0, 1 if "maker" in ((meta or {}).get("f") or "") else 0],
        "tick": _tick(m, yb if yb is not None else ya), "min": 1,
        "open": parse_iso(m.get("open_time")),
        "exp": parse_iso(m.get("expected_expiration_time")),     # when the outcome is known (sports: game end)
    }
    if m.get("can_close_early"):
        out["cce"] = 1
    if out["open"] and now - out["open"] < 86400:
        out["new"] = 1
    st = m.get("strike_type")
    if st and st not in ("custom", "structured", "functional"):
        out["strike"] = {"type": st, "floor": fnum(m.get("floor_strike")), "cap": fnum(m.get("cap_strike"))}
    u = _und(series)
    if u:
        out["und"] = u
    return out


def resolution(m):
    """Yes-payout in [0,1] if the raw market has a final result, else None."""
    res = m.get("result")
    if m.get("status") not in RESOLVED_STATUS and not res:
        return None
    sv = fnum(m.get("settlement_value_dollars"))
    if sv is not None and 0.0 <= sv <= 1.0 and (res or m.get("status") in RESOLVED_STATUS):
        return sv
    if res == "yes":
        return 1.0
    if res == "no":
        return 0.0
    return None


def _get(u, path, params, http):
    base, alt = u["base"], u.get("base_alt")
    url = f"{base}{path}?{urlencode(params)}" if params else f"{base}{path}"
    try:
        return http(url)
    except HttpError as e:
        if alt and e.status in (0, 403, 404, 502, 503):
            return http(f"{alt}{path}?{urlencode(params)}" if params else f"{alt}{path}")
        raise


def fetch_series_meta(cfg, http=http_json):
    """{series_ticker: {c: category, f: fee_type, m: fee_multiplier}} - call once a day."""
    j = _get(cfg["universe"], "/series", {}, http)
    out = {}
    for s in j.get("series") or []:
        tk = s.get("ticker")
        if tk:
            out[tk] = {"c": s.get("category"), "f": s.get("fee_type"), "m": fnum(s.get("fee_multiplier"), 1.0)}
    return out


def fetch_event_flags(cfg, series_list, http=http_json, max_pages=3):
    """{event ticker: 1/0 mutually exclusive} for the open events of the given series."""
    u = cfg["universe"]
    out = {}
    for s in series_list:
        cursor = ""
        for _ in range(max_pages):
            q = {"series_ticker": s, "status": "open", "limit": 200}
            if cursor:
                q["cursor"] = cursor
            try:
                j = _get(u, "/events", q, http)
            except HttpError:
                break
            for e in j.get("events") or []:
                if e.get("event_ticker"):
                    out[e["event_ticker"]] = 1 if e.get("mutually_exclusive") else 0
            cursor = j.get("cursor") or ""
            if not cursor:
                break
    return out


def fetch_all_event_flags(cfg, http=http_json, max_pages=None):
    """{event ticker: 1/0 mutually exclusive} for every open event (paged, 200 per page; hourly)."""
    u = cfg["universe"]
    out, cursor = {}, ""
    for _ in range(max_pages or int(u.get("events_sweep_max_pages", 80))):
        q = {"status": "open", "limit": 200}
        if cursor:
            q["cursor"] = cursor
        try:
            j = _get(u, "/events", q, http)
        except HttpError:
            break
        for e in j.get("events") or []:
            if e.get("event_ticker"):
                out[e["event_ticker"]] = 1 if e.get("mutually_exclusive") else 0
        cursor = j.get("cursor") or ""
        if not cursor:
            break
    return out


def discover_far(cfg, now, http=http_json):
    """Tickers of the most traded markets closing beyond the scan windows (daily)."""
    u = cfg["universe"]
    w_end = max(w[1] for w in u["windows_h"]) * 3600
    params = {"limit": 1000, "mve_filter": "exclude", "min_close_ts": int(now + w_end),
              "max_close_ts": int(now + u["far_days"] * 86400)}
    best, cursor, pages, seen = [], "", 0, 0
    for _ in range(u["discovery_max_pages"]):
        q = dict(params)
        if cursor:
            q["cursor"] = cursor
        try:
            j = _get(u, "/markets", q, http)
        except HttpError:
            break
        pages += 1
        for m in j.get("markets") or []:
            seen += 1
            v = fnum(m.get("volume_24h_fp"), 0.0)
            if m.get("status") == "active" and v >= u["discovery_min_vol24"] and m.get("ticker"):
                best.append((v, m["ticker"]))
        cursor = j.get("cursor") or ""
        if not cursor:
            break
    best.sort(reverse=True)
    return {"tickers": [t for _, t in best[: u["discovery_keep"]]], "pages": pages, "seen": seen, "truncated": bool(cursor)}


def _pmap(u, fn, items):
    """fn over items on a small thread pool, results in order. The process-wide token bucket in
    engine/http.py still caps the request rate; the pool only hides round-trip latency."""
    items = list(items)
    workers = max(1, int(u.get("http_workers", 6)))
    if workers == 1 or len(items) < 2:
        return [fn(x) for x in items]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=min(workers, len(items))) as ex:
        return list(ex.map(fn, items))


def series_workers(u):
    """Pool size for the full scan's per-series GETs: universe.series_workers, else http_workers (min 1)."""
    try:
        return max(1, int(u.get("series_workers", u.get("http_workers", 6))))
    except (TypeError, ValueError):
        return 1


def _by_tickers(u, tickers, http, stats, key):
    raw = {}

    def one(i):
        try:
            return _get(u, "/markets", {"tickers": ",".join(tickers[i:i + 100]), "limit": 1000}, http)
        except HttpError:
            return None

    for j in _pmap(u, one, range(0, len(tickers), 100)):
        if j is None:
            stats[key] = stats.get(key, 0) + 1
            continue
        stats["requests"] = stats.get("requests", 0) + 1
        for m in j.get("markets") or []:
            if m.get("ticker"):
                raw[m["ticker"]] = m
    return raw


def _finish(raw, need, priority, series_meta, now, u, stats, mx, t0, rules_out=True):
    resolved = {}
    for t in need:
        m = raw.get(t)
        if m is not None:
            r = resolution(m)
            if r is not None:
                resolved["K:" + t] = r
    cands, rules = [], {}
    for t, m in raw.items():
        n = normalise(m, series_meta, now)
        if n is None:
            continue
        ev = (m.get("event_ticker") or "")
        if ev in mx:
            n["mx"] = mx[ev]
        active = m.get("status") == "active" and n["close"] and n["close"] > now
        if not active:
            if t in need and "K:" + t not in resolved:
                n["stale"] = 1
                cands.append((0, 0, n, m))
            continue
        if n["yb"] is None and n["ya"] is None and t not in need:
            continue
        keep = t in need or t in priority
        if not keep:
            if (n["vol24"] or 0) < u["min_vol24"]:
                continue
            if n["yb"] is not None and n["ya"] is not None and n["ya"] - n["yb"] > u["max_spread"]:
                continue
        cands.append((0 if keep else 1, -(n["vol24"] or 0), n, m))
    cands.sort(key=lambda x: (x[0], x[1]))
    out, ranked = [], 0
    for tier, _, n, m in cands:
        if tier == 1:
            if ranked >= u["max_markets"]:
                continue
            ranked += 1
        out.append(n)
        rp = (m.get("rules_primary") or "").strip()
        if rp and rules_out:
            rules[n["id"]] = rp[:500]
    stats["n"] = len(out)
    return {"ok": True, "markets": out, "resolved": resolved, "rules": rules, "stats": stats, "err": None,
            "ms": int((time.time() - t0) * 1000)}


def prefix_series(u, series_meta, mx=None, taken=()):
    """Series expanded from series_prefixes_by_pod (e.g. every KXEARNINGSMENTION* series), fairly.

    Only series with an open event in the hourly all-events sweep (mx) are taken, unless the sweep looks
    truncated or is missing, when unseen series fill whatever budget is left. Prefixes share the
    max_prefix_series budget round-robin in pod priority, so one broad prefix cannot starve the rest."""
    cap = int(u.get("max_prefix_series", 40))
    names = sorted(series_meta or {})
    open_series = {e.split("-")[0] for e in (mx or {})}
    sweep_cap = int(u.get("events_sweep_max_pages", 80)) * 200
    complete = bool(open_series) and len(mx or {}) < 0.99 * sweep_cap
    seen, groups, spare = set(taken), [], []
    for pod in u.get("pod_priority") or sorted(u.get("series_by_pod", {})):
        for pre in (u.get("series_prefixes_by_pod") or {}).get(pod, []):
            cands = [s for s in names if s.startswith(pre)]
            groups.append([s for s in cands if s in open_series])
            if not complete:
                spare.append([s for s in cands if s not in open_series])
    out = []
    for queue in (groups, spare):
        queue = [list(g) for g in queue]
        while len(out) < cap and any(queue):
            for g in queue:
                while g and g[0] in seen:
                    g.pop(0)
                if g and len(out) < cap:
                    s = g.pop(0)
                    seen.add(s)
                    out.append(s)
    return out


def fetch(cfg, now, must=(), series_meta=None, http=http_json, far=(), mx=None):
    """Full scan (tier 3): series in pod-mandate priority, then close-time windows, then far-dated
    tickers from discovery, then any held market not found. Returns {'ok','markets','resolved',...}."""
    u = cfg["universe"]
    t0 = time.time()
    stats = {"pages": 0, "truncated": []}
    raw, priority = {}, set()
    order = []
    for pod in u.get("pod_priority") or sorted(u.get("series_by_pod", {})):
        for s in u.get("series_by_pod", {}).get(pod, []):
            if s not in order:
                order.append(s)
    order += prefix_series(u, series_meta, mx, taken=set(order))
    # Stage 1: the first page of every series, on the pool (series_workers, default http_workers). The ~150 series
    # GETs were strictly sequential (~40 s a slow tick at ~0.27 s each) and ate the recorder's trade deadline;
    # the token bucket still caps the rate. Results come back in series order and are merged below in that order,
    # so `raw`, `priority`, `stats` and the series_errors order equal the sequential scan's.
    def first_page(s):
        try:
            return _get(u, "/markets", {"series_ticker": s, "status": "open", "limit": 1000}, http)
        except HttpError:
            return None

    def absorb(j):
        for m in j.get("markets") or []:
            if m.get("ticker"):
                raw[m["ticker"]] = m
                priority.add(m["ticker"])
        return j.get("cursor") or ""

    for s, j in zip(order, _pmap({"http_workers": series_workers(u)}, first_page, order)):
        if j is None:
            stats.setdefault("series_errors", []).append(s)
            continue
        stats["pages"] += 1
        cursor = absorb(j)
        for _ in range(3):                       # pages 2..4 (a series past 1000 open markets), sequential
            if not cursor:
                break
            try:
                j = _get(u, "/markets", {"series_ticker": s, "status": "open", "limit": 1000, "cursor": cursor}, http)
            except HttpError:
                stats.setdefault("series_errors", []).append(s)
                break
            stats["pages"] += 1
            cursor = absorb(j)
    ok_windows = 0
    windows = [] if u.get("series_only") else u["windows_h"]     # series_only: the mandate series and nothing else
    if u.get("series_only") and raw:
        ok_windows = 1
    for lo, hi in windows:
        cursor, pages = "", 0
        q0 = {"limit": 1000, "mve_filter": "exclude", "status": "open",
              "min_close_ts": int(now + lo * 3600), "max_close_ts": int(now + hi * 3600)}
        try:
            for _ in range(u["window_max_pages"]):
                q = dict(q0)
                if cursor:
                    q["cursor"] = cursor
                j = _get(u, "/markets", q, http)
                pages += 1
                for m in j.get("markets") or []:
                    if m.get("ticker"):
                        raw.setdefault(m["ticker"], m)
                cursor = j.get("cursor") or ""
                if not cursor:
                    break
            ok_windows += 1
        except HttpError as e:
            stats.setdefault("window_errors", []).append(f"{lo}-{hi}h: {str(e)[:80]}")
        stats["pages"] += pages
        if cursor:
            stats["truncated"].append(f"{lo}-{hi}h")
    if not raw and ok_windows == 0:
        return {"ok": False, "markets": [], "resolved": {}, "rules": {}, "stats": stats,
                "err": "; ".join(stats.get("window_errors", []))[:200] or "no data", "ms": int((time.time() - t0) * 1000)}
    need = [t[2:] for t in must if t.startswith("K:")]
    extra = [t for t in list(far) + need if t not in raw]
    raw.update(_by_tickers(u, list(dict.fromkeys(extra)), http, stats, "far_errors"))
    priority |= set(need)
    stats["raw"] = len(raw)
    return _finish(raw, need, priority, series_meta, now, u, stats, mx or {}, t0)


def fetch_light(cfg, now, universe, must=(), series_meta=None, http=http_json, mx=None):
    """Re-quote the last full universe by ticker (100 per call) between full scans."""
    u = cfg["universe"]
    t0 = time.time()
    need = [t[2:] for t in must if t.startswith("K:")]
    tickers = list(dict.fromkeys([m["id"][2:] for m in universe if not m.get("stale")] + need))
    stats = {"light": 1, "requests": 0}
    raw = _by_tickers(u, tickers, http, stats, "errors")
    if not raw and tickers:
        return {"ok": False, "markets": [], "resolved": {}, "rules": {}, "stats": stats, "err": "light re-quote failed",
                "ms": int((time.time() - t0) * 1000)}
    return _finish(raw, need, set(tickers), series_meta, now, u, stats, mx or {}, t0, rules_out=False)


def _levels(arr, dollars):
    out = []
    for lv in arr or []:
        try:
            px, sz = (lv[0], lv[1]) if isinstance(lv, (list, tuple)) else (lv.get("price"), lv.get("quantity") or lv.get("count"))
            px = float(px) if dollars else float(px) / 100.0
            sz = float(sz)
        except (TypeError, ValueError, IndexError):
            continue
        if 0 < px < 1 and sz > 0:
            out.append([round(px, 6), sz])
    out.sort(key=lambda x: -x[0])
    return out


def parse_orderbook(j, levels=5):
    """Accepts the fixed-point shape ({'orderbook_fp': {'yes_dollars': [[px, sz]..], 'no_dollars': ..}})
    and the legacy cents shape ({'orderbook': {'yes': [[cents, sz]..], 'no': ..}}). Bids, best first."""
    ob = j.get("orderbook_fp") or j.get("orderbook") or {}
    if "yes_dollars" in ob or "no_dollars" in ob:
        yes, no = _levels(ob.get("yes_dollars"), True), _levels(ob.get("no_dollars"), True)
    else:
        yes, no = _levels(ob.get("yes"), False), _levels(ob.get("no"), False)
    return {"yes": yes[:levels], "no": no[:levels]}


def fetch_orderbooks(cfg, tickers, http=http_json, levels=5):
    u = cfg["universe"]
    out, errs = {}, 0
    tickers = list(tickers)

    def one(t):
        try:
            return parse_orderbook(_get(u, f"/markets/{t}/orderbook", {"depth": levels}, http), levels)
        except HttpError:
            return None

    for t, ob in zip(tickers, _pmap(u, one, tickers)):
        if ob is None:
            errs += 1
        else:
            out["K:" + t] = ob
    return out, errs


def parse_trade(tr):
    t = tr.get("ticker")
    yp = fnum(tr.get("yes_price_dollars"))
    if yp is None:
        c = fnum(tr.get("yes_price"))
        yp = c / 100.0 if c is not None else None
    n = fnum(tr.get("count_fp"), None)
    if n is None:
        n = fnum(tr.get("count"), 0.0)
    ts = parse_iso(tr.get("created_time")) or fnum(tr.get("ts"))
    side = tr.get("taker_outcome_side") or tr.get("taker_side")     # taker_side is deprecated (2026)
    if not t or yp is None or not n or ts is None or side not in ("yes", "no"):
        return None
    return {"t": "K:" + t, "id": tr.get("trade_id"), "ts": ts, "yp": round(yp, 6), "n": n, "side": side}


def fetch_trades(cfg, min_ts, http=http_json, tickers=None):
    """Prints since min_ts: the global tape (paged), or per ticker when given. Returns (prints, stats)."""
    u = cfg["universe"]
    targets = [None] if not tickers else list(tickers)
    prints, stats = [], {"pages": 0, "truncated": False}
    for got, st in _pmap(u, lambda t: _trades_one(u, t, min_ts, http, bool(tickers)), targets):
        prints.extend(got)
        stats["pages"] += st["pages"]
        stats["truncated"] = stats["truncated"] or st["truncated"]
        if st.get("err"):
            stats["err"] = st["err"]
    return prints, stats


def _trades_one(u, t, min_ts, http, per_market):
    prints, stats = [], {"pages": 0, "truncated": False}
    cursor = ""
    for _ in range(u.get("trades_pages_per_market", 3) if per_market else u.get("trades_max_pages", 12)):
        q = {"limit": 1000, "min_ts": int(min_ts)}
        if t:
            q["ticker"] = t
        if cursor:
            q["cursor"] = cursor
        try:
            j = _get(u, "/markets/trades", q, http)
        except HttpError as e:
            stats["err"] = str(e)[:120]
            break
        stats["pages"] += 1
        for tr in j.get("trades") or []:
            p = parse_trade(tr)
            if p and p["ts"] > min_ts:
                prints.append(p)
        cursor = j.get("cursor") or ""
        if not cursor:
            break
    else:
        stats["truncated"] = True
    return prints, stats
