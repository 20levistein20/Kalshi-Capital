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
    mx = _cached(cache / "event_flags.json", now, 3600, lambda: kalshi.fetch_event_flags(cfg, all_series, http), {})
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
    # ---- the tape since the last tick
    since = carry.get("tape_ts") or (now - 2 * cfg["tick"]["fast_seconds"])
    tape, tstats = kalshi.fetch_trades(cfg, since, http) if k.get("ok") else ([], {"skipped": 1})
    seen = carry.setdefault("seen_ids", [])
    seen_set = set(seen)
    fresh = [p for p in tape if not (p.get("id") and p["id"] in seen_set)]
    seen.extend(p["id"] for p in fresh if p.get("id"))
    del seen[:-20000]
    if tape:
        carry["tape_ts"] = max(p["ts"] for p in tape) - 1.0    # 1 s overlap, deduped by trade id
    elif k.get("ok"):
        carry["tape_ts"] = max(since, now - 600)
    trades = {}
    for p in fresh:
        trades.setdefault(p["t"], []).append({"ts": p["ts"], "yp": p["yp"], "n": p["n"], "side": p["side"]})
    # ---- external feeds
    ext_cache = read_json(cache / "ext.json", {}) or {}
    ext_health = ext_mod.fetch(cfg, now, ext_cache, http)     # each feed refreshes on its own every_s
    write_json(cache / "ext.json", ext_cache)
    stats = dict(k.get("stats") or {})
    stats.update({"depth": len(books), "depth_err": berr, "tape": len(fresh), "tape_stats": tstats,
                  "requests": BUCKET.n - n0})
    return {"ts": now, "ok": bool(k.get("ok")), "err": k.get("err"), "markets": k.get("markets", []),
            "resolved": k.get("resolved", {}), "rules": k.get("rules", {}), "trades": trades,
            "ext": ext_mod.view(ext_cache), "ext_health": ext_health, "stats": stats,
            "ms": int((time.time() - t0) * 1000)}
