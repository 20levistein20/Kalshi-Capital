"""Keyless external feeds (config ext.feeds), each refreshed on its own `every_s`, exposed as ctx.ext[name].

Each feed: {"url": ...} or {"points": [lat, lon]} (api.weather.gov: the forecast URL is looked up once a
day from /points and cached). Every feed must be listed in DATA_SOURCES.md with its terms and probed
from Actions first. A failing feed never costs a tick: strategies must handle a missing entry.
"""
from __future__ import annotations

import json
import time

from ..http import HttpError, http_json


def _trim(obj, max_bytes):
    raw = json.dumps(obj, separators=(",", ":"))
    if len(raw) <= max_bytes:
        return obj
    if isinstance(obj, dict) and isinstance(obj.get("properties"), dict):      # NWS: keep the periods
        props = obj["properties"]
        keep = {k: props[k] for k in ("updated", "generatedAt", "updateTime", "validTimes", "periods") if k in props}
        return {"properties": keep}
    if isinstance(obj, dict) and isinstance(obj.get("features"), list):          # NWS observations: keep the numbers
        feats = []
        for ft in obj["features"]:
            pr = ft.get("properties") or {}
            feats.append({"properties": {"timestamp": pr.get("timestamp"), "temperature": pr.get("temperature"),
                                         "maxTemperatureLast24Hours": pr.get("maxTemperatureLast24Hours")}})
        return {"features": feats}
    return {"_truncated": True, "head": raw[:max_bytes]}


def fetch(cfg, now, cache, http=http_json):
    """cache: {name: {"ts", "data", "err", "url"}} updated in place. Returns health {name: ok}."""
    ex = cfg.get("ext") or {}
    max_b = ex.get("max_bytes", 60000)
    health = {}
    for name, f in (ex.get("feeds") or {}).items():
        c = cache.setdefault(name, {})
        if now - c.get("ts", 0) < f.get("every_s", 1800) - 5:
            health[name] = c.get("err") is None
            continue
        url = f.get("url")
        try:
            if not url and f.get("points"):
                if not c.get("url") or now - c.get("url_ts", 0) > 86400:
                    lat, lon = f["points"]
                    j = http(f"https://api.weather.gov/points/{lat:.4f},{lon:.4f}")
                    c["url"] = (j.get("properties") or {}).get(f.get("kind", "forecast"))
                    c["url_ts"] = now
                url = c.get("url")
            if not url:
                raise HttpError(name, -3, "no url")
            t0 = time.time()
            data = http(url, headers={"Accept": "application/geo+json, application/json"} if "weather.gov" in url else None)
            c.update({"ts": now, "data": _trim(data, max_b), "err": None, "ms": int((time.time() - t0) * 1000)})
            health[name] = True
        except Exception as e:      # one feed must never break the tick
            c.update({"ts": now, "err": f"{type(e).__name__}: {e}"[:160]})
            health[name] = False
    return health


def view(cache):
    """What strategies see: {name: {"ts": fetched at, "data": json}} for feeds that worked."""
    return {k: {"ts": v.get("ts"), "data": v.get("data")} for k, v in cache.items() if v.get("data") is not None}
