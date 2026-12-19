"""Live data for one tick, in universe tiers:
  1  held and resting markets      re-quoted every fast tick, with top-5 depth
  2  markets a bot asked to watch  re-quoted every fast tick, with top-5 depth
  3  full scan by series in pod-mandate priority, then close-time windows   every 15 min
  4  discovery of far-dated markets (and new listings, flagged `new`)       daily
plus the trade tape since the previous tick (fills maker orders; feeds the recorder) and keyless
external feeds on slow ticks. Returns a snapshot in the same shape sims and replays use.
"""
from __future__ import annotations

import time

from .adapters import ext as ext_mod
from .adapters import kalshi
from .adapters import perps as perps_mod
from .http import BUCKET, http_json
from .store import read_json, write_json


def _cached(path, now, every, fn, default):
    c = read_json(path, None)
    if c is None or now - c.get("ts", 0) > every:
        try:
            v = fn()
            if v:
                c = {"ts": now, "v": v}
                write_json(path, c)
        except Exception:
            pass
    return (c or {}).get("v", default)


def live_snapshot(cfg, now, data, carry, held=(), watch=(), resting=(), is_slow=True, http=http_json):
    u = cfg["universe"]
    BUCKET.rate = BUCKET.cap = float(u.get("rate_per_s", 8))
    n0 = BUCKET.n
    t0 = time.time()
    cache = data / "cache"
    series_meta = _cached(cache / "kalshi_series.json", now, 86400, lambda: kalshi.fetch_series_meta(cfg, http), {})
    all_series = {s for v in u.get("series_by_pod", {}).values() for s in v}
    for pres in (u.get("series_prefixes_by_pod") or {}).values():          # prefix-expanded series get event flags too
        all_series |= {s for s in series_meta or {} if s.startswith(tuple(pres))}
    all_series = sorted(all_series)[: 200]
    if u.get("series_only"):          # a focused universe: flags for our series only, no far-dated discovery
        mx = _cached(cache / "event_flags.json", now, 3600, lambda: kalshi.fetch_event_flags(cfg, all_series, http), {})
        far = []
    else:
        mx = _cached(cache / "event_flags.json", now, 3600, lambda: kalshi.fetch_all_event_flags(cfg, http) or kalshi.fetch_event_flags(cfg, all_series, http), {})
        far = _cached(cache / "kalshi_far.json", now, u.get("discovery_every_s", 86400),
                      lambda: kalshi.discover_far(cfg, now, http), {}).get("tickers", [])
    must = set(held) | set(resting) | set(watch)
    uni = carry.get("universe")
    if is_slow or uni is None or now - carry.get("full_ts", 0) >= u.get("full_scan_every_s", 900):
        k = kalshi.fetch(cfg, now, must, series_meta, http, far, mx)
        if k.get("ok"):
            carry["universe"], carry["full_ts"] = k["markets"], now
    else:
        k = kalshi.fetch_light(cfg, now, uni, must, series_meta, http, mx)
    maker = set((cfg.get("fees") or {}).get("maker_series") or [])
    for m in k.get("markets", []):                 # conservative maker-fee flag (see config fees._maker_doc)
        if m.get("series") in maker and m.get("fee"):
            m["fee"] = [m["fee"][0], m["fee"][1], 1]
    # ---- depth for tiers 1 and 2
    by_id = {m["id"]: m for m in k.get("markets", [])}
    order = list(dict.fromkeys(list(resting) + list(held) + list(watch)))
    want = [mid[2:] for mid in order if mid in by_id and not by_id[mid].get("stale")][: u.get("depth_max_per_tick", 220)]
    books, berr = kalshi.fetch_orderbooks(cfg, want, http) if k.get("ok") else ({}, 0)
    for mid, lv in books.items():
        if mid in by_id:
            by_id[mid]["lv"] = lv
    # ---- trade prints, per market: every market a bot holds, rests in or watches (maker fills must never
    #      miss a print), plus the most traded markets on slow ticks for the recorder. A global tape
    #      truncates: Kalshi prints well over 10,000 trades in a few minutes.
    tape_ts = carry.setdefault("tape_ts", {})
    targets = [mid for mid in order if mid in by_id][: u.get("trades_max_markets", 150)]
    if is_slow:
        rec = [m["id"] for m in sorted(by_id.values(), key=lambda m: -(m.get("vol24") or 0)) if not m.get("stale")]
        targets += [mid for mid in rec[: cfg.get("recorder", {}).get("max_markets", 150)] if mid not in set(targets)]
    fresh, tstats = [], {"markets": 0, "pages": 0, "errors": 0}
    seen = carry.setdefault("seen_ids", [])
    seen_set = set(seen)
    if k.get("ok"):
        for mid in targets:
            since = tape_ts.get(mid) or (now - 2 * cfg["tick"]["fast_seconds"])
            prints, st_ = kalshi.fetch_trades(cfg, since, http, tickers=[mid[2:]])
            tstats["markets"] += 1
            tstats["pages"] += st_.get("pages", 0)
            tstats["errors"] += 1 if st_.get("err") else 0
            for p in prints:
                if p.get("id") and p["id"] in seen_set:
                    continue
                fresh.append(p)
                if p.get("id"):
                    seen.append(p["id"])
                    seen_set.add(p["id"])
            if prints:
                tape_ts[mid] = max(p["ts"] for p in prints) - 1.0     # 1 s overlap, deduped by trade id
            elif not st_.get("err"):
                tape_ts[mid] = max(since, now - 600)
        del seen[:-50000]
        if len(tape_ts) > 3000:
            for key in sorted(tape_ts, key=tape_ts.get)[:1000]:
                tape_ts.pop(key, None)
    trades = {}
    for p in fresh:
        trades.setdefault(p["t"], []).append({"ts": p["ts"], "yp": p["yp"], "n": p["n"], "side": p["side"]})
    # ---- external feeds
    ext_cache = read_json(cache / "ext.json", {}) or {}
    ext_health = ext_mod.fetch(cfg, now, ext_cache, http)     # each feed refreshes on its own every_s
    write_json(cache / "ext.json", ext_cache)
    # ---- perps: every configured perp each tick (one paged GET), books for all of them (a handful)
    perps, pstats = {}, {}
    pc = cfg.get("perps") or {}
    if pc.get("tickers"):
        try:
            perps, pstats = perps_mod.fetch_markets(cfg, http)
        except Exception as e:          # perps must never cost the event-contract tick
            pstats = {"err": f"{type(e).__name__}: {e}"[:160]}
        want_b = list(perps) if pc.get("books_always", True) else [p for p in order if p in perps]
        try:
            pbooks, perr = perps_mod.fetch_books(cfg, want_b, http, int(pc.get("book_levels", 5)))
        except Exception:
            pbooks, perr = {}, len(want_b)
        for pid, lv in pbooks.items():
            perps[pid]["lv"] = lv
        pstats["books"], pstats["book_err"] = len(pbooks), perr
    stats = dict(k.get("stats") or {})
    stats.update({"depth": len(books), "depth_err": berr, "tape": len(fresh), "tape_stats": tstats,
                  "perps": pstats, "requests": BUCKET.n - n0})
    return {"ts": now, "ok": bool(k.get("ok")), "err": k.get("err"), "markets": k.get("markets", []),
            "resolved": k.get("resolved", {}), "rules": k.get("rules", {}), "trades": trades,
            "ext": ext_mod.view(ext_cache), "ext_health": ext_health, "stats": stats, "perps": perps,
            "ms": int((time.time() - t0) * 1000)}
