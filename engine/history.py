"""History from Kalshi itself: settled ladders, settlement prints and hourly quotes from before the engine existed.

Why. The fund has recorded quotes since 2026-12-19; a daily series has 5 to 7 events on file, and every study
ends "unproven, n = 3". Kalshi's public API still lists settled markets (result, `expiration_value`) and serves
hourly bid/ask candles per market for about eight weeks back. This module files them, a few calls a tick, so the
sample is eight times wider at once instead of one day wider a day.

What it does, once per live FAST tick (public GETs only, at most `calls_per_tick` calls and `budget_ms`):
  1. discover: for each series in `history.series`, page the settled markets (the live listing, and the venue's
     archive `/historical/markets` for the part of the window older than its cutoff) that closed in
     [first recorded frame - `days`, first recorded frame) and append each once to
     `meta/panel/history/markets.jsonl`: {"id","m":{static normalised fields},"res","ts","v","vol"}
     (`res` the yes payout, `ts` the venue's settle time, `v` the settlement print). Traded markets
     (lifetime volume >= `min_volume`) are queued for candles.
  2. candles: newest close first, hourly candles of each queued market over [max(open, close - HIST_SPAN), close],
     appended once to `meta/panel/history/candles/<UTC close day>.jsonl` as {"id","c":[[ts,yb,ya,last,vol,oi],..]}
     (ts = the END of the hour; yb/ya the closing best bid and ask of that hour; vol traded in the hour).
Read them with `engine.panel`: `history_frames`, `history_markets`, `prints`, `outcomes`.

The session shells cannot reach Kalshi, so nothing here was run against the venue when it was written; the
request and response spellings are those of docs.kalshi.com on 2026-12-25 (live candles `close_dollars`,
`volume_fp`; archive candles plain `close`, `volume`, both dollar strings). The module still probes as it goes: request variants are tried in order and the one that answers is
remembered; candles are parsed in every known spelling; a cut sample of each first response is kept in
`history/api_probe.json`; and when responses carry candles of which none parses, candle filing HALTS (nothing
wrong is ever filed) until `halt_retry_s` has passed. `stats.history` in health.json says where it stands.

Nothing here can cost a tick: the runner wraps `step`. Replays, tests, the drill and backtests never reach it.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from . import outcomes, panel
from .adapters import kalshi
from .http import HttpError
from .store import read_json, write_json
from .util import fnum, parse_iso

DIR = ("meta", "panel", "history")
DAY = 86400.0
SPAN = panel.HIST_SPAN_H * 3600.0
DEFAULTS = {
    "enabled": True,
    "series": ["KXWTI", "KXBRENTD", "KXNATGASD", "KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXAAAGASD", "KXDIESELD",
               "KXWTIW", "KXBRENTW", "KXNATGASW", "KXGOLDW", "KXSILVERW", "KXCOPPERW", "KXAAAGASW", "KXDIESELW"],
    "days": 120, "calls_per_tick": 24, "budget_ms": 15000, "max_snap_ms": 60000, "min_volume": 1, "period_min": 60,
    "batch": 40, "max_candles": 4000, "max_pages": 60, "max_tries": 4, "retry_s": 3600, "cool_s": 600,
    "halt_after": 3, "halt_errs": 20, "halt_retry_s": 21600, "probe_chars": 1500, "max_file_mb": 70,
}
# Two passes per series (docs.kalshi.com, read 2026-12-25): the live listing serves markets settled after the
# venue's "historical cutoff" (GET /historical/cutoff, market_settled_ts); older ones are only in the archive.
PASSES = {"live": ("settled_ts", "settled", "close_ts"), "hist": ("historical",)}
NOT_STATIC = ("yb", "ya", "ybs", "yas", "nb", "na", "nbs", "nas", "last", "vol", "vol24", "oi", "new", "status")
BAD_REQUEST = (400, 404, 405, 422)


class Shape(Exception):
    """A response that is not in any spelling this module knows."""


def conf(cfg):
    c = dict(DEFAULTS)
    c.update({k: v for k, v in ((cfg or {}).get("history") or {}).items() if not k.startswith("_")})
    return c


class Budget:
    def __init__(self, calls, ms, clock):
        self.calls, self.ms, self.clock, self.used, self.t0 = int(calls), float(ms), clock, 0, clock()

    def ok(self):
        return self.used < self.calls and (self.clock() - self.t0) * 1000.0 < self.ms


def _quick(http):
    """One retry and a short timeout: a history call must never hold a tick the way a market fetch may."""
    def f(url):
        try:
            return http(url, retries=1, timeout=20)
        except TypeError:
            return http(url)
    return f


def _note(probe, name, path, params, c, body=None, status=200):
    """Keep the first answer of each kind (and the latest failure) so a later run can read the real shapes."""
    if status != 200:
        probe[name + "!"] = {"path": path, "params": {k: str(v)[:80] for k, v in params.items()}, "status": status,
                             "ts": int(time.time())}
        probe["_dirty"] = 1
        return
    if name in probe:
        return
    rows = None
    if isinstance(body, dict):
        for k in ("markets", "candlesticks", "candles"):
            if isinstance(body.get(k), list):
                rows = body[k]
                break
    first = rows[0] if rows else None
    probe[name] = {"path": path, "params": {k: str(v)[:80] for k, v in params.items()}, "status": 200,
                   "top_keys": sorted(body)[:40] if isinstance(body, dict) else str(type(body)),
                   "n": len(rows) if rows is not None else None,
                   "item_keys": sorted(first)[:80] if isinstance(first, dict) else None,
                   "sample": json.dumps(first if first is not None else body, default=str)[:int(c["probe_chars"])],
                   "ts": int(time.time())}
    probe["_dirty"] = 1


def _call(u, path, params, http, bud, probe, name, c):
    bud.used += 1
    try:
        j = kalshi._get(u, path, params, http)
    except HttpError as e:
        _note(probe, name, path, params, c, status=e.status)
        raise
    _note(probe, name, path, params, c, body=j)
    return j


def _append(path, lines):
    if not lines:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for ln in lines:
            f.write(json.dumps(ln, separators=(",", ":")) + "\n")


# ------------------------------------------------------------------------------------------- discover
def _list_request(var, series, t0, t1, cursor):
    q, path = {"series_ticker": series, "limit": 1000}, "/markets"
    if var == "settled_ts":
        q.update(status="settled", min_settled_ts=int(t0), max_settled_ts=int(t1 + 14 * DAY))
    elif var == "settled":
        q["status"] = "settled"
    elif var == "close_ts":
        q.update(min_close_ts=int(t0), max_close_ts=int(t1))
    else:
        path = "/historical/markets"
    if cursor:
        q["cursor"] = cursor
    return path, q


def _variant(e, st, which):
    """The variant this pass should use now: the one it is paging with, else the one that worked for another
    series, else the first it has not found wanting."""
    if e.get("var"):
        return e["var"]
    order = ([st["api"]["list"]] if which == "live" and st["api"].get("list") else []) + list(PASSES[which])
    for v in order:
        if v not in (e.get("bad") or []):
            return v
    return None


def file_markets(rows, series, st, seen, series_meta, now, c, route=""):
    """Lines for markets.jsonl from one page, and the candle queue entries. Mutates `seen` and st["todo"]."""
    lines = []
    for m in rows or []:
        t = m.get("ticker") if isinstance(m, dict) else None
        if not t or "K:" + t in seen:
            continue
        close = parse_iso(m.get("close_time"))
        pay = kalshi.resolution(m)
        if close is None or pay is None or not st["t0"] <= close < st["t1"]:
            continue
        nm = kalshi.normalise(m, series_meta, now)
        if not nm:
            continue
        seen.add(nm["id"])
        line = {"id": nm["id"], "m": {k: v for k, v in nm.items() if k not in NOT_STATIC and v is not None},
                "res": pay, "ts": outcomes.settle_time(m, close, now)}
        val = fnum(m.get("expiration_value"))
        if val is not None:
            line["v"] = val
        vol = fnum(m.get("volume_fp"), fnum(m.get("volume"), 0.0))
        line["vol"] = vol
        lines.append(line)
        if vol >= c["min_volume"]:
            st["todo"][t] = [m.get("series_ticker") or series, nm.get("open") or 0.0, close, 0, route]
    return lines


def cutoff(c, u, st, now, http, bud, probe):
    """The venue's archive boundary, asked once: markets settled before it are listed only under /historical."""
    if "cutoff" in st or not bud.ok():
        return
    try:
        j = _call(u, "/historical/cutoff", {}, http, bud, probe, "cutoff", c)
    except HttpError as ex:
        st["cutoff_fails"] = st.get("cutoff_fails", 0) + 1
        if ex.status in BAD_REQUEST or st["cutoff_fails"] >= 5:
            st["cutoff"] = None                         # unknown: the archive pass runs for every series
        return
    st["cutoff"] = parse_iso(j.get("market_settled_ts")) if isinstance(j, dict) else None


def _pass(st, s, which):
    e = st["series"].setdefault(s, {})
    return e.setdefault(which, {"done": 0, "cursor": "", "var": None, "bad": [], "n": 0, "pages": 0, "fails": 0,
                                "tried": 0})


def series_done(st, s):
    e = st["series"].get(s) or {}
    return bool((e.get("live") or {}).get("done") and (e.get("hist") or {}).get("done"))


def discover(c, u, st, data, root, series_meta, now, http, bud, probe, stats):
    """Page the settled markets of each series, live listing then archive. Returns False when the tick must stop
    (rate limited)."""
    seen = None
    cutoff(c, u, st, now, http, bud, probe)
    if "cutoff" not in st:
        return True                                     # asked again next tick; nothing listed before it is known
    for s in c["series"]:
        if st["cutoff"] is not None and st["cutoff"] <= st["t0"]:
            _pass(st, s, "hist")["done"] = 1            # the whole window is newer than the archive boundary
        for which in ("live", "hist"):
            e = _pass(st, s, which)
            if e["done"] or (e["fails"] and now - e["tried"] < c["retry_s"]):
                continue
            while bud.ok():
                var = _variant(e, st, which)
                if var is None:                 # every variant answered nothing: no history here
                    e["done"] = 1
                    break
                path, q = _list_request(var, s, st["t0"], st["t1"], e["cursor"])
                try:
                    j = _call(u, path, q, http, bud, probe, "list_" + var, c)
                except HttpError as ex:
                    if ex.status == 429:
                        st["cool"] = now + c["cool_s"]
                        return False
                    if ex.status in BAD_REQUEST and not e["cursor"]:
                        e["bad"].append(var)                # this spelling is not served: the next one
                        e["var"] = None
                        continue
                    e["fails"], e["tried"] = e["fails"] + 1, now
                    break
                rows = (j or {}).get("markets") if isinstance(j, dict) else None
                rows = rows if isinstance(rows, list) else []
                if not rows and not e["cursor"] and not e["pages"]:
                    if which == "live" and st["api"].get("list") == var:    # a spelling known to work: nothing here
                        e["done"] = 1
                        break
                    e["bad"].append(var)
                    e["var"] = None
                    continue
                if seen is None:
                    seen = set(panel.history_markets(data, holdout="all"))    # the filing sees every market, hold-out included
                lines = file_markets(rows, s, st, seen, series_meta, now, c, "h" if which == "hist" else "")
                _append(root / "markets.jsonl", lines)
                e["var"], e["pages"], e["n"], e["fails"] = var, e["pages"] + 1, e["n"] + len(lines), 0
                st["n"]["markets"] += len(lines)
                stats["listed"] += len(lines)
                if lines and which == "live" and not st["api"].get("list"):
                    st["api"]["list"] = var
                cur = (j.get("cursor") or "") if isinstance(j, dict) else ""
                closes = [x for x in (parse_iso(m.get("close_time")) for m in rows if isinstance(m, dict)) if x]
                # an unfiltered listing that has passed through the window and is now wholly older than it: the
                # rest is older still (newest first) and none of it is wanted
                past = bool(e["n"] and closes and max(closes) < st["t0"])
                if not cur or cur == e["cursor"] or not rows or past or e["pages"] >= c["max_pages"]:
                    e["done"], e["cursor"] = 1, ""
                    break
                e["cursor"] = cur
            if not bud.ok():
                return True
    return True


# -------------------------------------------------------------------------------------------- candles
def _px(d, name):
    """A price in dollars from {"close_dollars": "0.42"} / {"close": "0.42"} / {"close": 42} (legacy cents)."""
    if not isinstance(d, dict):
        return None
    for k in (name + "_dollars", name):
        v = d.get(k)
        x = fnum(v)
        if x is None:
            continue
        if not k.endswith("_dollars") and not (isinstance(v, str) and "." in v) \
                and (isinstance(v, int) or x > 1.0 or (isinstance(v, str) and v.strip().isdigit())):
            x = x / 100.0
        return round(x, 4)
    return None


def parse_candle(cd):
    """[ts, yb, ya, last, vol, oi] or None without a timestamp. A bid of 0 and an ask of 1 mean no quote."""
    if not isinstance(cd, dict):
        return None
    ts = None
    for k in ("end_period_ts", "ts", "period_end_ts", "end_ts"):
        ts = fnum(cd.get(k))
        if ts:
            break
    if not ts:
        return None
    if ts > 1e12:
        ts /= 1000.0
    yb, ya, last = _px(cd.get("yes_bid"), "close"), _px(cd.get("yes_ask"), "close"), _px(cd.get("price"), "close")
    if yb is not None and not 0.0 < yb < 1.0:
        yb = None
    if ya is not None and not 0.0 < ya < 1.0:
        ya = None
    if last is not None and not 0.0 < last < 1.0:
        last = None
    vol = fnum(cd.get("volume_fp"), fnum(cd.get("volume")))
    oi = fnum(cd.get("open_interest_fp"), fnum(cd.get("open_interest")))
    return [int(ts), yb, ya, last, vol, oi]


def _raw_list(obj):
    if isinstance(obj, dict):
        for k in ("candlesticks", "candles"):
            if isinstance(obj.get(k), list):
                return obj[k]
    raise Shape("no candle list")


def _window(v):
    return max(float(v[1] or 0.0), v[2] - SPAN), v[2]


def _fetch_batch(c, u, grp, http, bud, probe):
    start, end = min(_window(v)[0] for _, v in grp), max(v[2] for _, v in grp)
    q = {"market_tickers": ",".join(t for t, _ in grp), "start_ts": int(start), "end_ts": int(end),
         "period_interval": int(c["period_min"])}
    j = _call(u, "/markets/candlesticks", q, http, bud, probe, "candles_batch", c)
    rows = j.get("markets") if isinstance(j, dict) else None
    if not isinstance(rows, list):
        raise Shape("no markets list")
    out = {}
    for r in rows:
        t = (r.get("market_ticker") or r.get("ticker")) if isinstance(r, dict) else None
        if t:
            out[t] = _raw_list(r)
    return out


def _fetch_single(c, u, t, v, http, bud, probe):
    """One market's candles: the live route, or the archive route first for a market listed by the archive; the
    other one on 404."""
    q = {"start_ts": int(_window(v)[0]), "end_ts": int(v[2]), "period_interval": int(c["period_min"])}
    routes = [(f"/series/{v[0]}/markets/{t}/candlesticks", "candles_single"),
              (f"/historical/markets/{t}/candlesticks", "candles_historical")]
    if len(v) > 4 and v[4] == "h":
        routes.reverse()
    try:
        j = _call(u, routes[0][0], q, http, bud, probe, routes[0][1], c)
    except HttpError as ex:
        if ex.status != 404:
            raise
        j = _call(u, routes[1][0], q, http, bud, probe, routes[1][1], c)
    return {t: _raw_list(j)}


def _group(todo, i, c):
    """Queue entries from i on that share a series and fit one batch call."""
    grp, hours = [todo[i]], (todo[i][1][2] - _window(todo[i][1])[0]) / 3600.0 + 1
    for t, v in todo[i + 1:]:
        h = (v[2] - _window(v)[0]) / 3600.0 + 1
        if v[3] or (len(v) > 4 and v[4]) or len(grp) >= c["batch"] or v[0] != grp[0][1][0] or abs(v[2] - grp[0][1][2]) > DAY or hours + h > c["max_candles"]:
            break
        grp.append((t, v))
        hours += h
    return grp


def candles(c, u, st, root, now, http, bud, probe, stats):
    api = st["api"]
    halt = api.get("halt")
    if halt:
        if now - halt.get("ts", now) < c["halt_retry_s"]:
            return
        api["halt"], api["unparsed"], api["errs"] = None, 0, 0
    # newest close first: the days nearest the engine's own record are the surest to be served and the most like
    # today's market; whatever the venue has already archived or dropped is found last and costs nothing else
    todo = sorted(st["todo"].items(), key=lambda kv: (-kv[1][2], kv[1][0], kv[0]))
    i = 0
    while i < len(todo) and bud.ok():
        # a market a batch did not answer for is asked alone the next time (the single path also tries /historical)
        v0 = todo[i][1]
        batch = (api.get("candles") or "batch") == "batch" and not v0[3] and not (len(v0) > 4 and v0[4])
        grp = _group(todo, i, c) if batch else [todo[i]]
        try:
            got = _fetch_batch(c, u, grp, http, bud, probe) if batch else _fetch_single(c, u, grp[0][0], grp[0][1], http, bud, probe)
        except (HttpError, Shape) as ex:
            status = getattr(ex, "status", None)
            if status == 429:
                st["cool"] = now + c["cool_s"]
                return
            if batch and (status in BAD_REQUEST or isinstance(ex, Shape)):
                if api.get("candles") == "batch":        # the endpoint works; this group it refuses: ask one by one
                    for t, v in grp:
                        _tried(st, t, v, c)
                    i += len(grp)
                    continue
                api["candles"] = "single"               # no batch endpoint here: one market a call from now on
                continue
            if status is not None and status not in BAD_REQUEST:
                return                                   # network or server trouble: nothing counted, next tick
            if status == 404:                            # neither the live nor the archive route knows it: gone
                for t, v in grp:
                    st["todo"].pop(t, None)
                    st["n"]["dropped"] += 1
                i += len(grp)
                continue
            api["errs"] = api.get("errs", 0) + 1
            for t, v in grp:
                _tried(st, t, v, c)
            if api["errs"] >= c["halt_errs"]:
                api["halt"] = {"why": f"{api['errs']} candle calls refused in a row ({status or 'shape'})", "ts": now}
                return
            i += len(grp)
            continue
        if batch and not got and api.get("candles") != "batch":
            api["candles"] = "single"                   # an empty answer from an endpoint never seen to work
            continue
        if batch and got:
            api["candles"] = "batch"
        n_raw = sum(len(v) for v in got.values())
        parsed = {t: [p for p in map(parse_candle, raw) if p] for t, raw in got.items()}
        usable = sum(1 for rows in parsed.values() for p in rows if p[1] is not None or p[2] is not None)
        if n_raw and not usable:                         # candles came back and none is readable: do not file
            api["unparsed"] = api.get("unparsed", 0) + 1
            first = next((raw[0] for raw in got.values() if raw), None)
            probe["candles_unparsed"] = {"sample": json.dumps(first, default=str)[:int(c["probe_chars"])],
                                         "ts": int(now)}
            probe["_dirty"] = 1
            if api["unparsed"] >= c["halt_after"]:
                api["halt"] = {"why": "candles in an unknown shape (see api_probe.json candles_unparsed)", "ts": now}
                return
            for t, v in grp:
                _tried(st, t, v, c)
            i += len(grp)
            continue
        if usable:
            api["unparsed"], api["errs"] = 0, 0
        by_day = {}
        for t, v in grp:
            if t not in parsed:                          # the batch did not answer for it: asked again later
                _tried(st, t, v, c)
                continue
            lo, hi = _window(v)
            rows = sorted(p for p in parsed[t] if lo - 3600 <= p[0] <= hi and (p[1] is not None or p[2] is not None))
            st["todo"].pop(t, None)
            st["n"]["candle_markets"] += 1
            stats["candled"] += 1
            if not rows:
                st["n"]["empty"] += 1
                continue
            st["n"]["candles"] += len(rows)
            by_day.setdefault(time.strftime("%Y-%m-%d", time.gmtime(v[2])), []).append({"id": "K:" + t, "c": rows})
        for day, lines in sorted(by_day.items()):
            _append(root / "candles" / f"{day}.jsonl", lines)
        i += len(grp)


def _tried(st, t, v, c):
    v[3] = int(v[3]) + 1
    if v[3] >= c["max_tries"]:
        st["todo"].pop(t, None)
        st["n"]["dropped"] += 1
    else:
        st["todo"][t] = v


# ----------------------------------------------------------------------------------------------- step
def new_state(data, c, now):
    """A fresh state, or None while the engine has not recorded a frame (the window ends at the first one)."""
    first = next(iter(panel.frames(data)), None)
    if not first:
        return None
    t1 = float(first["ts"])
    return {"v": 1, "born": now, "t0": t1 - float(c["days"]) * DAY, "t1": t1, "series": {}, "todo": {},
            "api": {"list": None, "candles": None, "halt": None},
            "n": {"markets": 0, "candle_markets": 0, "candles": 0, "empty": 0, "dropped": 0}, "cool": 0.0, "done": 0}


def extend(st, c, now):
    """A longer `history.days` re-opens discovery for the part of the window that is new, [t1 - days, old t0).

    The window's start was fixed when the state was born, so until 2026-12-30 a larger `days` changed nothing. Now
    the start moves back, and each series' passes that can hold older markets are paged again from their first page:
    always the archive pass; the live pass only when the venue's archive boundary is unknown or older than the old
    start (when the boundary is inside the old window the live listing was read down to it, and everything older
    is the archive's). What is filed stays filed (`seen` drops every repeat), so a shorter `days` does nothing.
    `n` and `pages` of a re-opened pass start again at 0 (`n0` keeps the earlier count): the "wholly older than the
    window" stop and the page cap must count this pass, whichever way the venue orders its archive.
    Returns True when the window grew."""
    want = float(st["t1"]) - float(c["days"]) * DAY
    old = float(st["t0"])
    if want > old - DAY:
        return False
    st["t0"] = want
    st.setdefault("grown", []).append([old, now])
    cut = st.get("cutoff")
    for e in st["series"].values():
        for which in ("live", "hist"):
            p = e.get(which)
            if not isinstance(p, dict) or (which == "live" and cut is not None and cut >= old):
                continue
            p["n0"] = int(p.get("n0") or 0) + int(p.get("n") or 0)
            p.update(done=0, cursor="", n=0, pages=0, fails=0, tried=0)
    st["done"] = 0
    return True


def step(cfg, data, snap, now, http, is_slow, clock=time.time):
    """One fast tick of history filing. Returns stats for health.json."""
    c = conf(cfg)
    if not c["enabled"]:
        return {"off": 1}
    if is_slow:
        return {"skip": "slow"}
    data = Path(data)
    root = data.joinpath(*DIR)
    st = read_json(root / "state.json", None)
    if not isinstance(st, dict) or "t1" not in st:
        st = new_state(data, c, now)
        if st is None:
            return {"skip": "no frames"}
    grew = extend(st, c, now)
    summary = {"markets": st["n"]["markets"], "candle_markets": st["n"]["candle_markets"], "todo": len(st["todo"]),
               "dropped": st["n"]["dropped"], "from": time.strftime("%Y-%m-%d", time.gmtime(st["t0"]))}
    if grew:
        write_json(root / "state.json", st)         # the new start survives a tick that is skipped below
    # markets.jsonl is one file on a branch the host refuses above 100 MB a file: past `max_file_mb` no more
    # markets are listed (the candles of those already listed are still fetched), and health says `full`
    mfile = root / "markets.jsonl"
    full = mfile.exists() and mfile.stat().st_size > float(c["max_file_mb"]) * 1e6
    if st.get("done") and (full or all(series_done(st, s) for s in c["series"])):
        return {"done": 1, **summary, **({"full": 1} if full else {})}
    st["done"] = 0
    if ((snap or {}).get("ms") or 0) > c["max_snap_ms"]:
        return {"skip": "deadline", **summary}
    if now < (st.get("cool") or 0):
        return {"skip": "cool", **summary}
    bud = Budget(c["calls_per_tick"], c["budget_ms"], clock)
    probe = read_json(root / "api_probe.json", {}) or {}
    probe.pop("_dirty", None)
    stats = {"listed": 0, "candled": 0}
    series_meta = (read_json(data / "cache" / "kalshi_series.json", {}) or {}).get("v") or {}
    quick = _quick(http)
    u = cfg["universe"]
    if full:
        stats["full"] = 1
    if (full or discover(c, u, st, data, root, series_meta, now, quick, bud, probe, stats)) and bud.ok():
        candles(c, u, st, root, now, quick, bud, probe, stats)
    listed = full or all(series_done(st, s) for s in c["series"])
    if listed and not st["todo"]:
        st["done"] = 1
    write_json(root / "state.json", st)
    if probe.pop("_dirty", None):
        write_json(root / "api_probe.json", probe, indent=1)
    stats.update(calls=bud.used, ms=int((clock() - bud.t0) * 1000), markets=st["n"]["markets"],
                 candle_markets=st["n"]["candle_markets"], candles=st["n"]["candles"], todo=len(st["todo"]),
                 series_done=sum(1 for s in c["series"] if series_done(st, s)),
                 series=len(c["series"]), dropped=st["n"]["dropped"],
                 api=[st["api"].get("list"), st["api"].get("candles")])
    stats["from"] = summary["from"]
    if st.get("cutoff"):
        stats["cutoff"] = time.strftime("%Y-%m-%d", time.gmtime(st["cutoff"]))
    if st["api"].get("halt"):
        stats["halt"] = st["api"]["halt"]["why"][:120]
    if st.get("done"):
        stats["done"] = 1
    return stats
