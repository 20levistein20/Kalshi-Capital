"""Near-close frames: the two-minute quotes of every market in its last hours, kept instead of thrown away.

Why. The engine re-quotes the whole universe on every fast tick (120 s) for marks and maker fills, but only the
slow tick (30 min) writes a frame to `snaps/`. A ladder's last hours, where its quotes move by more than any edge the
desks have measured and where the fund's one lead lives (a quote one hour before the natgas close), were therefore
recorded two or three times, and never at the minute a study or a bot names. This module keeps the top of book, with
its displayed size, of every market that closes within `fine.hours`, on every live tick. No venue call is added.

Layout (written only by the engine):
  data/fine/<UTC day>/<HHMMSS>.json.gz   one frame: {"ts", "ok": true, "fine": 1, "markets": [...], "perps": {...}}.
                                         Market rows are the rows of a `snaps` frame without `title`; only active,
                                         quoted markets closing within the horizon, nearest close first, capped.
  data/meta/panel/fine/<day>.jsonl.gz    a finished day, filed with the panel's lossless encoding (engine/panel.py).
A raw day is deleted only when it is older than `fine.raw_keep_days` and its filed day decodes back to the same frames.

Reading: `fine.frames(data, start, end)`, or `panel.frames(data, start, end, fine=True)` for the full and the fine
frames merged in time order. A fine frame is PARTIAL: it holds the markets near their close and nothing else, so a
market that is absent from it is not delisted, and a study must not treat it as a full cross-section.

Nothing here can cost a tick: the runner wraps `step`.
"""
from __future__ import annotations

import gzip
import json
import shutil
import time
from pathlib import Path

from . import panel

DEFAULTS = {"enabled": True, "hours": 3.0, "max_rows": 600, "min_gap_s": 60, "raw_keep_days": 2, "max_days_per_tick": 2,
            "exclude_prefixes": [], "settle_offset_s": {}, "settle_offset_since": {}}
M_KEEP = ("id", "event", "series", "cat", "close", "open", "yb", "ya", "ybs", "yas", "nb", "na", "last", "vol", "vol24",
          "oi", "strike", "und", "mx", "fee", "tick", "status", "exp", "new", "cce", "st")
P_KEEP = ("id", "ticker", "kind", "cls", "bid", "ask", "bs", "as", "last", "ref", "mark", "cs", "tick", "minq", "open",
          "oi", "vol24n", "fr", "und", "grp", "ref_ts", "next_open", "next_close", "halt_sources", "stale_ref")


def conf(cfg):
    c = dict(DEFAULTS)
    c.update({k: v for k, v in ((cfg or {}).get("fine") or {}).items() if not k.startswith("_")})
    return c


def offsets(cfg_or_conf):
    """{series: (seconds, since)} from `fine.settle_offset_s` and `fine.settle_offset_since` (accepts the whole config
    or the fine conf). `since` is the first close (unix time) the offset holds for: the venue moved the KXWTI close from
    19:30Z to 23:30Z on 2026-12-18, so an older market has no offset. Only exact series names with a finite positive
    number count; anything else is ignored, so a typo in the config never costs a tick."""
    c = cfg_or_conf or {}
    f = c.get("fine") if isinstance(c.get("fine"), dict) else c
    raw, since = f.get("settle_offset_s"), f.get("settle_offset_since")
    out = {}
    for k, v in (raw.items() if isinstance(raw, dict) else []):
        try:
            x = float(v)
            s0 = float((since or {}).get(k) or 0.0) if isinstance(since, dict) else 0.0
        except (TypeError, ValueError):
            continue
        if isinstance(k, str) and not k.startswith("_") and 0.0 < x < 7 * 86400.0:
            out[k] = (x, s0)
    return out


def _offset(m, offs):
    o = (offs or {}).get(m.get("series"))
    close = m.get("close")
    if not o or close is None or float(close) < o[1]:
        return 0.0
    return o[0]


def settle_of(m, offs=None):
    """The instant the outcome of market `m` is fixed: the record's own `st` when it carries one (stamped by the
    engine since 2026-12-29), else `close` minus the configured offset of its series, else `close`. None without a close.
    A KXWTI daily settles on the ICE WTI print at 19:30Z but carries close 23:30Z: from the print on, its ladder is
    one-sided and there is nothing left to trade, so a window "before the close" measured a decided market."""
    st = m.get("st")
    if isinstance(st, (int, float)) and st > 0:
        return float(st)
    close = m.get("close")
    if close is None:
        return None
    return float(close) - _offset(m, offs)


def stamp(offs, markets):
    """Put `st` (the settle instant) on every market whose series has an offset; in place, others untouched, a market
    that already has `st` keeps it. Returns the number stamped."""
    n = 0
    for m in markets or []:
        o = _offset(m, offs)
        if o and m.get("st") is None:
            m["st"] = float(m["close"]) - o
            n += 1
    return n


def _day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def _hms(ts):
    return time.strftime("%H%M%S", time.gmtime(ts))


def raw_root(data):
    return Path(data) / "fine"


def filed_root(data):
    return Path(data).joinpath(*panel.DIR) / "fine"


def select(c, markets, now):
    """The rows to keep now: active, not stale, quoted on at least one side, whose outcome is fixed within the horizon
    (the close, or for a series in `settle_offset_s` the settle instant, close minus its offset) and not yet fixed,
    nearest first, at most max_rows. A row of such a series carries `st`."""
    horizon = float(c["hours"]) * 3600.0
    skip = tuple(c.get("exclude_prefixes") or ())
    offs = offsets(c)
    rows = []
    for m in markets or []:
        close = m.get("close")
        if m.get("stale") or close is None or m.get("status") not in (None, "active"):
            continue
        settle = settle_of(m, offs)
        left = float(settle) - float(now)
        if not 0.0 < left <= horizon:
            continue
        if m.get("yb") is None and m.get("ya") is None:
            continue
        if skip and str(m.get("series") or "").startswith(skip):
            continue
        row = {k: m[k] for k in M_KEEP if m.get(k) is not None}
        if settle != float(close):
            row["st"] = settle
        rows.append((left, str(m.get("id")), row))
    rows.sort(key=lambda r: (r[0], r[1]))
    return [r[2] for r in rows[: int(c["max_rows"])]]


def nearest_close(c, markets, now):
    """Unix time of the next close (settle instant for a series with an offset) of an active, quoted market (or None). When nothing is inside the horizon this says
    when the recorder will have something to write: a weekend or a holiday has no market within `hours` of its close,
    and an empty frame is then right, not a fault."""
    skip = tuple(c.get("exclude_prefixes") or ())
    offs = offsets(c)
    best = None
    for m in markets or []:
        close = m.get("close")
        if m.get("stale") or close is None or m.get("status") not in (None, "active"):
            continue
        settle = float(settle_of(m, offs))
        if settle <= float(now) or (m.get("yb") is None and m.get("ya") is None):
            continue
        if skip and str(m.get("series") or "").startswith(skip):
            continue
        if best is None or settle < best:
            best = settle
    return best


def build_frame(c, snap, now):
    rows = select(c, snap.get("markets"), now)
    if not rows:
        return None
    fr = {"ts": now, "ok": True, "fine": 1, "markets": rows}
    perps = {pid: {k: q[k] for k in P_KEEP if q.get(k) is not None} for pid, q in (snap.get("perps") or {}).items()
             if isinstance(q, dict)}
    if perps:
        fr["perps"] = perps
    return fr


def write_frame(data, fr):
    p = raw_root(data) / _day(fr["ts"]) / f"{_hms(fr['ts'])}.json.gz"
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, "wt", encoding="utf-8", compresslevel=6) as f:
        json.dump(fr, f, separators=(",", ":"))
    return p


# ------------------------------------------------------------------------------------ filing finished days
def raw_days(data):
    base = raw_root(data)
    return sorted(d.name for d in base.iterdir() if d.is_dir()) if base.exists() else []


def filed_days(data):
    q = filed_root(data)
    return sorted(p.name[:-len(".jsonl.gz")] for p in q.glob("*.jsonl.gz")) if q.exists() else []


def _raw_frames(data, day):
    out = []
    for p in sorted((raw_root(data) / day).glob("*.json.gz")):
        fr = panel._read_gz(p)
        if isinstance(fr, dict) and fr.get("ts") is not None:
            out.append(fr)
    return out


def file_day(data, day):
    """Write the filed day from its raw frames. Returns the number of frames, or None when the day has no readable
    frame or the file written does not decode back to what was read (the file is removed, the raw day stays)."""
    frames_ = _raw_frames(data, day)
    if not frames_:
        return None
    path = filed_root(data) / f"{day}.jsonl.gz"
    panel.write_day(path, panel.encode_day(day, frames_))
    if not panel.same_frames(frames_, panel.read_day(path)):
        path.unlink(missing_ok=True)
        return None
    return len(frames_)


def file_and_prune(c, data, now):
    today = _day(now)
    have = set(filed_days(data))
    stats = {"built": [], "failed": [], "pruned": []}
    for day in [d for d in raw_days(data) if d < today and d not in have][: int(c["max_days_per_tick"])]:
        (stats["built"] if file_day(data, day) else stats["failed"]).append(day)
    have = set(filed_days(data))
    cut = _day(now - float(c["raw_keep_days"]) * 86400.0)
    for day in raw_days(data):
        if day < cut and day in have:           # never a day that is not safely filed
            shutil.rmtree(raw_root(data) / day, ignore_errors=True)
            stats["pruned"].append(day)
    stats["days"] = len(have)
    return stats


def step(cfg, data, snap, now, is_slow, carry=None):
    """Once per live tick. Returns stats for health.json: {"rows", "events", "wrote"} and, on slow ticks, the filing."""
    c = conf(cfg)
    if not c["enabled"]:
        return {"off": 1}
    stats = {"rows": 0, "wrote": 0}
    carry = carry if isinstance(carry, dict) else {}
    if snap.get("ok") and now - float(carry.get("fine_ts") or 0.0) >= float(c["min_gap_s"]):
        fr = build_frame(c, snap, now)
        if fr:
            write_frame(data, fr)
            carry["fine_ts"] = now
            stats.update(rows=len(fr["markets"]), wrote=1, events=len({m.get("event") for m in fr["markets"]}))
        else:
            nc = nearest_close(c, snap.get("markets"), now)
            if nc is not None:       # nothing within the horizon: say when the next window opens
                stats["next_close"] = nc
                stats["next_window"] = nc - float(c["hours"]) * 3600.0
    if is_slow:
        stats.update(file_and_prune(c, data, now))
    return stats


# ------------------------------------------------------------------------------------ readers
def frames(data, start=None, end=None):
    """Every near-close frame in time order (raw files where they exist, the filed day otherwise), each flagged
    `fine: 1`. `start`/`end` are unix times, inclusive."""
    raw, filed = set(raw_days(data)), set(filed_days(data))
    d0 = _day(start) if start is not None else None
    d1 = _day(end) if end is not None else None
    for day in sorted(raw | filed):
        if (d0 and day < d0) or (d1 and day > d1):
            continue
        got = _raw_frames(data, day) if day in raw else []
        if not got and day in filed:
            got = panel.read_day(filed_root(data) / f"{day}.jsonl.gz")
        for fr in got:
            ts = fr.get("ts")
            if ts is None or (start is not None and ts < start) or (end is not None and ts > end):
                continue
            fr["fine"] = 1
            yield fr


def coverage(data):
    raw, filed = raw_days(data), filed_days(data)
    days = sorted(set(raw) | set(filed))
    n_raw = sum(len(list((raw_root(data) / d).glob("*.json.gz"))) for d in raw)
    return {"days": len(days), "first": days[0] if days else None, "last": days[-1] if days else None,
            "raw_frames": n_raw, "filed_days": len(filed)}
