"""Settlement outcomes for EVERY market the engine has seen, and the settlement print per event.

Before this module the ledger knew the result only of markets some bot held, rested in or watched
(`adapters/kalshi._finish` resolves over `need`): 78 of 948 recorded-and-closed markets on 2026-12-25. Backtests,
calibration and every "did the ladder know?" study need the other 92%.

What it does, once per live tick (public reads only: GET /markets?tickers=..., 100 a call):
  * keeps a queue of every market in the snapshot, `meta/outcomes_pending.json`
    {"ids": {id: [close_ts, last_try_ts, tries]}, "last": ts}; on the first run the queue is seeded from every
    frame in `snaps/` (markets that closed before this module existed);
  * asks Kalshi for the queued markets whose close has passed (oldest try first, a backoff that grows with age,
    at most `max_per_tick` a tick) and, for each with a final result, sets `settled[id] = [yes_payout, settle_ts]`
    with setdefault, so an entry written by the held-market path is never replaced;
  * stores the settlement print (`expiration_value`) per event in `meta/settle_values.json`
    {event_id: {"v": float, "ts": settle_ts, "close": close_ts, "series": str, "n": rungs}}.

`settle_ts` is the venue's own time (`settlement_ts`, else `updated_time`), never before the close and never
after now; with neither it is now. A backtest that reveals `settled.json` by that time therefore never sees a
result before Kalshi published it.

Nothing here can cost a tick: the runner wraps `step` and records an exception as stats. Replays, tests, the drill
and backtests pass a snapshot to the runner and never reach this module.
"""
from __future__ import annotations

import glob
import gzip
import json

from .adapters import kalshi
from .http import HttpError
from .store import read_json, write_json
from .util import fnum, parse_iso

PENDING = ("meta", "outcomes_pending.json")
VALUES = ("meta", "settle_values.json")
DEFAULTS = {"enabled": True, "max_per_tick": 300, "grace_s": 60, "give_up_days": 14, "deadline_ms": 95000,
            "starve_s": 1800, "values_keep_days": 400, "min_wait_s": 300, "max_wait_s": 21600}
DAY = 86400.0


def conf(cfg):
    c = dict(DEFAULTS)
    c.update({k: v for k, v in ((cfg or {}).get("outcomes") or {}).items() if not k.startswith("_")})
    return c


def bootstrap(data, settled, now):
    """{id: [close, 0, 0]} for every market in the recorded frames whose close has passed and that has no
    result yet. Read once, when the queue file does not exist."""
    ids = {}
    for f in sorted(glob.glob(str(data / "snaps" / "*" / "*.json.gz"))):
        try:
            with gzip.open(f, "rt", encoding="utf-8") as fh:
                frame = json.load(fh)
        except (OSError, EOFError, json.JSONDecodeError):
            continue
        for m in frame.get("markets") or []:
            mid, close = m.get("id"), m.get("close")
            if isinstance(mid, str) and mid.startswith("K:") and close and close < now and mid not in settled:
                ids[mid] = [float(close), 0.0, 0]
    return ids


def track(ids, markets, settled):
    """Queue the snapshot's markets (and refresh a close that moved). Returns how many were added."""
    added = 0
    for m in markets or []:
        mid, close = m.get("id"), m.get("close")
        if not isinstance(mid, str) or not mid.startswith("K:") or not close or mid in settled:
            continue
        cur = ids.get(mid)
        if cur is None:
            ids[mid] = [float(close), 0.0, 0]
            added += 1
        elif cur[0] != float(close):
            cur[0] = float(close)
    return added


def wait_s(age, c):
    """Seconds between tries for a market closed `age` seconds ago: 5 minutes at first, a sixth of its age
    later, 6 hours at most (most results post within 90 minutes; a few take days)."""
    return min(float(c["max_wait_s"]), max(float(c["min_wait_s"]), age / 6.0))


def due(ids, settled, now, c):
    """Ids to ask about now, oldest try first then oldest close, capped at max_per_tick."""
    out = []
    for mid, (close, last, _tries) in ids.items():
        if mid in settled or now - close < c["grace_s"]:
            continue
        if last and now - last < wait_s(now - close, c):
            continue
        out.append((last, close, mid))
    out.sort()
    return [mid for _, _, mid in out[: int(c["max_per_tick"])]]


def settle_time(m, close, now):
    """When the venue says the market settled: never before its close, never after now; now if unknown."""
    for key in ("settlement_ts", "updated_time"):
        t = parse_iso(m.get(key)) if isinstance(m.get(key), str) else fnum(m.get(key))
        if t:
            lo = max(t, close or 0.0, parse_iso(m.get("close_time")) or 0.0)
            return min(now, lo)
    return now


def prune(ids, settled, values, now, c):
    for mid in [k for k, v in ids.items() if k in settled or now - v[0] > c["give_up_days"] * DAY]:
        ids.pop(mid, None)
    for ev in [k for k, v in values.items() if now - (v.get("ts") or now) > c["values_keep_days"] * DAY]:
        values.pop(ev, None)


def step(cfg, data, snap, settled, now, http):
    """One tick of outcome bookkeeping. Mutates `settled` (setdefault only) and writes the queue and the
    prints. Returns stats for health.json."""
    c = conf(cfg)
    if not c["enabled"]:
        return {"off": 1}
    ppath, vpath = data.joinpath(*PENDING), data.joinpath(*VALUES)
    state = read_json(ppath, None)
    stats = {}
    if not isinstance(state, dict) or not isinstance(state.get("ids"), dict):
        state = {"ids": bootstrap(data, settled, now), "last": 0.0}
        stats["bootstrap"] = len(state["ids"])
    ids = state["ids"]
    values = read_json(vpath, {}) or {}
    stats["added"] = track(ids, snap.get("markets"), settled)
    prune(ids, settled, values, now, c)
    ask = due(ids, settled, now, c)
    stats.update(pending=len(ids), due=len(ask), asked=0, resolved=0, values=0, errors=0)
    slow_fetch = (snap.get("ms") or 0) > c["deadline_ms"]
    if ask and slow_fetch and now - (state.get("last") or 0.0) < c["starve_s"]:
        stats["skipped"] = "deadline"
        ask = []
    u = cfg["universe"]
    n_values = 0
    for i in range(0, len(ask), 100):
        batch = ask[i:i + 100]
        try:
            j = kalshi._get(u, "/markets", {"tickers": ",".join(t[2:] for t in batch), "limit": 1000}, http)
        except HttpError:
            stats["errors"] += 1            # a failed call is not a try: the same ids are due again next tick
            continue
        raw = {m.get("ticker"): m for m in (j or {}).get("markets") or [] if m.get("ticker")}
        for mid in batch:
            ids[mid][1] = now
            ids[mid][2] = int(ids[mid][2]) + 1
            stats["asked"] += 1
            m = raw.get(mid[2:])
            pay = kalshi.resolution(m) if m else None
            if pay is None:
                continue
            ts = settle_time(m, ids[mid][0], now)
            settled.setdefault(mid, [pay, ts])
            stats["resolved"] += 1
            val, ev = fnum(m.get("expiration_value")), m.get("event_ticker")
            if val is not None and ev:
                cur = values.get("K:" + ev)
                if cur is None:
                    values["K:" + ev] = {"v": val, "ts": ts, "close": ids[mid][0], "n": 1,
                                         "series": m.get("series_ticker") or ev.split("-")[0]}
                    n_values += 1
                else:
                    cur["n"] = int(cur.get("n", 1)) + 1
                    if cur.get("v") != val:       # rungs of one event disagree: keep the first, count it
                        cur["conflict"] = int(cur.get("conflict", 0)) + 1
            ids.pop(mid, None)
    stats["values"] = n_values
    if stats["asked"]:
        state["last"] = now
    stats["pending"] = len(ids)
    write_json(ppath, state)
    if stats["resolved"] or not vpath.exists():
        write_json(vpath, values)
    return stats
