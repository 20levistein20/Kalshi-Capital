"""The permanent panel: every recorded quote frame and every outcome, kept for good in a compact form.

Why. `snaps/` is pruned after `tick.snapshot_retention_days` and `meta/settled.json` after 30 days, so until this
module every calibration scan, snaps backtest and "did the ladder know?" study saw a rolling week (about 60 daily
events) however long the fund had run. The bar for calling anything an edge is hundreds of independent events; a
sample that never grows can never reach it. The panel grows by one file a day and is never pruned.

Layout (`data/meta/panel/`, written only by the engine, every file written once or appended to):
  quotes/<UTC day>.jsonl.gz   one finished day of frames, lossless except for the order of markets inside a frame.
                              Line 1 is a header {"v":1,"day":..,"ts":[frame ts..],"ok":[..],"n":markets,"p":perps}.
                              Then one line per market or perp: {"k":"m"|"p","id":..,"g":{group: runs}} where a run
                              is [first frame index, last frame index, values] and `values` held unchanged over
                              those frames. Groups: "q" quote, "a" activity, "r" everything else (a dict).
  outcomes/<YYYY-MM>.jsonl    one line per resolved market {"id","res","ts"}: the yes payout and the venue's settle
                              time, filed under the month of the settle time, appended once a UTC day.
  state.json                  {"out": {id: 1} for ids already appended and still in settled.json, "out_day": day}

Reading (scripts, backtests, quants): `frames(data)` yields the same frame dicts `snaps/` holds, from the raw
files while they exist and from the panel after that; `outcomes(data)` is the panel's results with settled.json
on top. An outcome carries its settle time, so the look-ahead rules of the callers are unchanged. A frame's `ts` is
the instant its tick STARTED; its quotes were fetched over the next 30 to 70 s. In frames recorded before the
perps-first fix of 2026-12-29 (engine/fetch.py) the perps were fetched LAST: a perp's `ref_ts` is 18 to 68 s later than
`ts` and newer than every event quote of the frame, so a study that prices an event quote from the same frame's perp
`ref` has look-ahead (`backtest.py --mode fine` counts those frames; `--perp-lag 1` gives the honest lower bound). From
the fix on, the perps are the first thing fetched: `ref_ts` is within a second or two of `ts` and older than the quotes.

History from before the engine's first frame (engine/history.py files it from Kalshi's public API, under
`history/`): `history_frames(data)` yields hourly candle frames, `history_markets(data)` the settled markets,
`prints(data)` the settlement print of every event; `outcomes(data)` includes the history's results.

Nothing here touches the network, and nothing here can cost a tick: the runner wraps `step`. The runner prunes a
day of raw frames only when `safe_to_prune` says its panel file exists, so a fault here keeps data, never loses it.
"""
from __future__ import annotations

import gzip
import heapq
import json
import os
import time
from pathlib import Path

from .store import read_json, write_json

V = 1
DIR = ("meta", "panel")
HIST_SPAN_H = 192       # engine/history.py keeps a market's candles from at most this many hours before its close
DEFAULTS = {"enabled": True, "max_days_per_tick": 4}
# market fields that move from frame to frame; every other field goes to the "r" group as it is
M_GROUPS = {"q": ("yb", "ya", "ybs", "yas", "nb", "na"), "a": ("last", "vol", "vol24", "oi")}
P_GROUPS = {"q": ("bid", "ask", "bs", "as", "last", "ref", "mark", "ref_ts"), "a": ("oi", "vol24n", "fr")}


def conf(cfg):
    c = dict(DEFAULTS)
    c.update({k: v for k, v in ((cfg or {}).get("panel") or {}).items() if not k.startswith("_")})
    return c


def _day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def _month(ts):
    return time.strftime("%Y-%m", time.gmtime(ts))


def _root(data):
    return Path(data).joinpath(*DIR)


def _read_gz(path):
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, EOFError, ValueError):
        return None


# ------------------------------------------------------------------------------------ encode / decode
def _runs(rows, groups):
    """rows: [(frame index, record)] in index order for one id -> {group: [[i0, i1, values], ...]}."""
    moving = {k for ks in groups.values() for k in ks}
    out = {g: [] for g in list(groups) + ["r"]}
    for i, rec in rows:
        vals = {g: [rec.get(k) for k in ks] for g, ks in groups.items()}
        vals["r"] = {k: v for k, v in rec.items() if k not in moving}
        for g, v in vals.items():
            runs = out[g]
            if runs and runs[-1][1] == i - 1 and runs[-1][2] == v:
                runs[-1][1] = i
            else:
                runs.append([i, i, v])
    return out


def encode_day(day, frames):
    """Header and lines of one day. `frames` are the compact frame dicts of that day in time order."""
    frames = [f for f in frames if isinstance(f, dict) and f.get("ts") is not None]
    by_m, by_p = {}, {}
    for i, fr in enumerate(frames):
        for m in fr.get("markets") or []:
            if isinstance(m, dict) and m.get("id"):
                by_m.setdefault(m["id"], []).append((i, m))
        for pid, q in (fr.get("perps") or {}).items():
            if isinstance(q, dict):
                by_p.setdefault(pid, []).append((i, q))
    head = {"v": V, "day": day, "ts": [f["ts"] for f in frames], "ok": [f.get("ok") for f in frames],
            "n": len(by_m), "p": len(by_p), "hasp": [1 if "perps" in f else 0 for f in frames]}
    lines = [head]
    lines += [{"k": "m", "id": mid, "g": _runs(rows, M_GROUPS)} for mid, rows in by_m.items()]
    lines += [{"k": "p", "id": pid, "g": _runs(rows, P_GROUPS)} for pid, rows in by_p.items()]
    return lines


def decode_day(lines):
    """The frames of one day file, as `snaps/` held them (markets in order of first appearance that day)."""
    lines = [x for x in lines if isinstance(x, dict)]
    if not lines or "ts" not in lines[0]:
        return []
    head = lines[0]
    n = len(head["ts"])
    hasp = head.get("hasp") or [1] * n
    frames = [{"ts": head["ts"][i], "ok": head["ok"][i], "markets": []} for i in range(n)]
    for i in range(n):
        if hasp[i]:
            frames[i]["perps"] = {}
    for ln in lines[1:]:
        groups = M_GROUPS if ln.get("k") == "m" else P_GROUPS
        recs = {}
        for i0, i1, rest in ln["g"].get("r") or []:
            for i in range(i0, i1 + 1):
                recs[i] = dict(rest)
        for g, ks in groups.items():
            for i0, i1, vals in ln["g"].get(g) or []:
                for i in range(i0, i1 + 1):
                    if i in recs:
                        recs[i].update({k: v for k, v in zip(ks, vals) if v is not None})
        for i, rec in recs.items():
            if not 0 <= i < n:
                continue
            if ln.get("k") == "m":
                frames[i]["markets"].append(rec)
            else:
                frames[i].setdefault("perps", {})[ln["id"]] = rec
    return frames


def write_day(path, lines):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=9) as f:
        for ln in lines:
            f.write(json.dumps(ln, separators=(",", ":")) + "\n")
    os.replace(tmp, path)


def read_day(path):
    out = []
    try:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for ln in f:
                if ln.strip():
                    out.append(json.loads(ln))
    except (OSError, EOFError, ValueError):
        return []
    return decode_day(out)


# ------------------------------------------------------------------------------------ the engine's step
def raw_days(data):
    base = Path(data) / "snaps"
    return sorted(d.name for d in base.iterdir() if d.is_dir()) if base.exists() else []


def panel_days(data):
    q = _root(data) / "quotes"
    return sorted(p.name[:-len(".jsonl.gz")] for p in q.glob("*.jsonl.gz")) if q.exists() else []


def _raw_frames(data, day):
    """(frames, unreadable) of one raw day directory, in file order."""
    frames, bad = [], 0
    for p in sorted((Path(data) / "snaps" / day).glob("*.json.gz")):
        fr = _read_gz(p)
        if isinstance(fr, dict) and fr.get("ts") is not None:
            frames.append(fr)
        else:
            bad += 1
    return frames, bad


def build_day(data, day):
    """Write quotes/<day>.jsonl.gz from the raw frames of that day. Returns (frames, markets), or None if the
    day has no readable frame or the file written does not decode back to what was read (nothing is kept then)."""
    frames, _ = _raw_frames(data, day)
    if not frames:
        return None
    lines = encode_day(day, frames)
    path = _root(data) / "quotes" / f"{day}.jsonl.gz"
    write_day(path, lines)
    back = read_day(path)
    if not same_frames(frames, back):
        path.unlink(missing_ok=True)
        return None
    return len(frames), lines[0]["n"]


def same_frames(a, b):
    """True when two lists of frames hold the same records (the order of markets inside a frame is free)."""
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x.get("ts") != y.get("ts") or x.get("ok") != y.get("ok"):
            return False
        mx = {m["id"]: m for m in x.get("markets") or [] if isinstance(m, dict) and m.get("id")}
        my = {m["id"]: m for m in y.get("markets") or []}
        if mx != my or (x.get("perps") or {}) != (y.get("perps") or {}) or ("perps" in x) != ("perps" in y):
            return False
    return True


def missing_days(data, before):
    """Raw days earlier than `before` (a UTC day string) that have no panel file yet."""
    have = set(panel_days(data))
    return [d for d in raw_days(data) if d < before and d not in have]


def safe_to_prune(data, now, keep_days):
    """True when every raw day the retention rule would delete now is already in the panel."""
    return not missing_days(data, _day(now - keep_days * 86400))


def append_outcomes(data, settled, now, state):
    """Append results not yet in the panel to outcomes/<month of settle>.jsonl. Returns how many."""
    done = state.setdefault("out", {})
    new = {}
    for mid, v in (settled or {}).items():
        if mid in done or not isinstance(v, (list, tuple)) or len(v) < 2 or v[0] is None or v[1] is None:
            continue
        new.setdefault(_month(float(v[1])), []).append({"id": mid, "res": v[0], "ts": v[1]})
    base = _root(data) / "outcomes"
    n = 0
    for month, rows in sorted(new.items()):
        base.mkdir(parents=True, exist_ok=True)
        with open(base / f"{month}.jsonl", "a", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, separators=(",", ":")) + "\n")
                done[r["id"]] = 1
                n += 1
    for mid in [k for k in done if k not in settled]:       # settled.json pruned it: it cannot come back
        done.pop(mid, None)
    return n


def step(cfg, data, settled, now):
    """Once per slow tick: file every finished raw day that has no panel file (oldest first, a few a tick) and,
    once a UTC day, the new outcomes. Returns stats for health.json."""
    c = conf(cfg)
    if not c["enabled"]:
        return {"off": 1}
    data = Path(data)
    today = _day(now)
    stats = {"built": [], "failed": []}
    for day in missing_days(data, today)[:int(c["max_days_per_tick"])]:
        res = build_day(data, day)
        (stats["built"] if res else stats["failed"]).append(day)
    spath = _root(data) / "state.json"
    state = read_json(spath, None)
    if not isinstance(state, dict):
        state = {"out": {}, "out_day": None}
    if state.get("out_day") != today and settled:
        stats["outcomes"] = append_outcomes(data, settled, now, state)
        state["out_day"] = today
        write_json(spath, state)
    stats["days"] = len(panel_days(data))
    stats["missing"] = len(missing_days(data, today))
    return stats


# ------------------------------------------------------------------------------------ readers
def frames(data, start=None, end=None, with_source=False, fine=False, steps=False):
    """Every recorded frame in time order: raw `snaps/` files where they still exist, the panel for older days.
    `start`/`end` are unix times (inclusive). Unreadable raw files are skipped. With `with_source` yields
    (frame, "raw" | "panel").

    `fine=True` merges in the near-close frames of engine/fine.py (every live tick, about two minutes apart, only the
    markets within a few hours of their close, flagged `fine: 1`; source "fine"). A fine frame is PARTIAL: a market
    absent from it is simply not near its close. On equal times the full frame comes first. The default is unchanged.
    `steps=True` (with `fine`) also keeps the fine frames' volume-step rows: rows with `pv`, of markets OUTSIDE their
    last hours that traded since the tick before (engine/fine.py); a replay of resting orders reads them."""
    if fine:
        from . import fine as fine_mod
        full = frames(data, start, end, with_source=True)
        near = ((fr, "fine") for fr in fine_mod.frames(data, start, end, steps=steps))
        for fr, src in heapq.merge(full, near, key=lambda x: (x[0].get("ts") or 0.0, 1 if x[1] == "fine" else 0)):
            yield (fr, src) if with_source else fr
        return
    data = Path(data)
    raw, pan = set(raw_days(data)), set(panel_days(data))
    d0 = _day(start) if start is not None else None
    d1 = _day(end) if end is not None else None
    for day in sorted(raw | pan):
        if (d0 and day < d0) or (d1 and day > d1):
            continue
        if day in raw:
            got, src = _raw_frames(data, day)[0], "raw"
            if not got and day in pan:
                got, src = read_day(_root(data) / "quotes" / f"{day}.jsonl.gz"), "panel"
        else:
            got, src = read_day(_root(data) / "quotes" / f"{day}.jsonl.gz"), "panel"
        for fr in got:
            ts = fr.get("ts")
            if ts is None or (start is not None and ts < start) or (end is not None and ts > end):
                continue
            yield (fr, src) if with_source else fr


def outcomes(data, holdout=None):
    """{market id: [yes payout, settle ts]}: the history's results (engine/history.py), then the panel's, with
    meta/settled.json on top. `holdout` picks which history markets are included (see history_markets); the
    engine's own results are never hold-out."""
    data = Path(data)
    out = {}
    base = _root(data) / "outcomes"
    for mid, ln in history_markets(data, holdout=holdout).items():   # results from before the engine existed (lowest priority)
        if ln.get("res") is not None and ln.get("ts") is not None:
            out[mid] = [ln["res"], ln["ts"]]
    own = set()
    for p in (sorted(base.glob("*.jsonl")) if base.exists() else []):
        try:
            with open(p, "r", encoding="utf-8") as f:
                for ln in f:
                    try:
                        r = json.loads(ln)
                        if r["id"] not in own:
                            own.add(r["id"])
                            out[r["id"]] = [r["res"], r["ts"]]
                    except (ValueError, KeyError, TypeError):
                        continue
        except OSError:
            continue
    for mid, v in (read_json(data / "meta" / "settled.json", {}) or {}).items():
        out[mid] = v
    return out


def coverage(data):
    """A one-look summary for status scripts and notes."""
    raw, pan = raw_days(data), panel_days(data)
    days = sorted(set(raw) | set(pan))
    hist, hdays = history_markets(data, holdout="all"), history_days(data, holdout="all")
    return {"first_day": days[0] if days else None, "last_day": days[-1] if days else None, "days": len(days),
            "raw_days": len(raw), "panel_days": len(pan), "panel_only_days": len(set(pan) - set(raw)),
            "outcomes": len(outcomes(data, holdout="all")), "history_markets": len(hist),
            "history_events": len({(ln.get("m") or {}).get("event") for ln in hist.values()}),
            "history_candle_days": len(hdays), "history_first_day": hdays[0] if hdays else None,
            "history_last_day": hdays[-1] if hdays else None}


# ------------------------------------------------------------------------- history (engine/history.py)
# The hold-out (scripts/holdout.py): history markets that CLOSE before config history.holdout_before are the months
# nobody has looked at. Every reader below leaves them out unless told otherwise, so a study, a scan or a replay
# keeps the fixed in-sample window it was written on, and the hold-out is read once, through a registration.
HOLDOUT_MODES = ("exclude", "only", "all")
_HOLD = {"before": "config", "mode": "exclude"}


def _config_boundary():
    try:
        cfg = json.loads((Path(__file__).resolve().parent.parent / "config" / "fund.json").read_text(encoding="utf-8"))
        day = (cfg.get("history") or {}).get("holdout_before")
        return _day_ts(day) if day else None
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def holdout_before():
    """UTC epoch seconds of the hold-out boundary (markets closing before it are hold-out), or None for no hold-out."""
    if _HOLD["before"] == "config":
        _HOLD["before"] = _config_boundary()
    return _HOLD["before"]


def set_holdout(before="keep", mode="keep"):
    """Set the process-wide boundary (epoch seconds, a 'YYYY-MM-DD' day, None for no hold-out, "config" to re-read
    config/fund.json) and/or the default mode of the readers. Returns the previous (before, mode). Only
    scripts/holdout.py and tests call this; a study that does spends the hold-out (scripts/validate.py looks for it)."""
    old = (_HOLD["before"], _HOLD["mode"])
    if before != "keep":
        _HOLD["before"] = _day_ts(before) if isinstance(before, str) and before != "config" else before
    if mode != "keep":
        if mode not in HOLDOUT_MODES:
            raise ValueError(f"holdout mode must be one of {HOLDOUT_MODES}")
        _HOLD["mode"] = mode
    return old


def holdout_mode(holdout=None):
    mode = _HOLD["mode"] if holdout is None else holdout
    if mode not in HOLDOUT_MODES:
        raise ValueError(f"holdout must be one of {HOLDOUT_MODES}")
    return mode


def _kept(close, mode, before):
    """Is a market closing at `close` in the partition `mode` asks for? No close time: in sample, never hold-out."""
    if mode == "all" or before is None:
        return True
    held = close is not None and close < before
    return held if mode == "only" else not held


def _close_of(ln):
    c = (ln.get("m") or {}).get("close")
    return c if c is not None else ln.get("ts")


def _jsonl(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            for ln in f:
                try:
                    r = json.loads(ln)
                except ValueError:
                    continue
                if isinstance(r, dict):
                    yield r
    except OSError:
        return


def history_markets(data, holdout=None):
    """{market id: {"id", "m": static market fields, "res": yes payout, "ts": settle time, "v": settlement print,
    "vol": lifetime volume}} for the settled markets filed from Kalshi's own history (closed before the engine's
    first frame). The first line of an id wins. `holdout`: None = the process mode ("exclude": only markets closing
    on or after the hold-out boundary), "only" = the hold-out, "all" = everything (the engine's filing reads this)."""
    mode, before = holdout_mode(holdout), holdout_before()
    out, skip = {}, set()
    for r in _jsonl(_root(data) / "history" / "markets.jsonl"):
        if isinstance(r.get("id"), str) and isinstance(r.get("m"), dict) and r["id"] not in out and r["id"] not in skip:
            if _kept(_close_of(r), mode, before):
                out[r["id"]] = r
            else:
                skip.add(r["id"])
    return out


def history_days(data, holdout=None):
    """UTC close days that have a candle file (in the partition `holdout` asks for: see history_markets)."""
    q = _root(data) / "history" / "candles"
    days = sorted(p.name[:-len(".jsonl")] for p in q.glob("*.jsonl")) if q.exists() else []
    mode, before = holdout_mode(holdout), holdout_before()
    if mode == "all" or before is None:
        return days
    # a file holds the markets of ONE UTC close day: wholly hold-out if the day ends at or before the boundary,
    # wholly in sample if it starts at or after it; a day the boundary cuts is kept and filtered market by market
    if mode == "only":
        return [d for d in days if _day_ts(d) < before]
    return [d for d in days if _day_ts(d) + 86400.0 > before]


def _day_ts(day):
    import calendar
    return float(calendar.timegm(time.strptime(day, "%Y-%m-%d")))


def _hist_rec(static, row, cum):
    """A frame's market record from one hourly candle [ts, yb, ya, last, vol, oi]: the closing best bid and ask of
    that hour. Sizes are 0 (candles carry none), so a backtest can never fill against a candle quote."""
    rec = dict(static)
    rec.update(status="active", ybs=0.0, yas=0.0, nbs=0.0, nas=0.0, hist=1, vol=cum)
    yb, ya = row[1], row[2]
    if yb is not None:
        rec["yb"], rec["na"] = yb, round(1.0 - yb, 6)
    if ya is not None:
        rec["ya"], rec["nb"] = ya, round(1.0 - ya, 6)
    if len(row) > 3 and row[3] is not None:
        rec["last"] = row[3]
    if len(row) > 4 and row[4] is not None:
        rec["volh"] = row[4]
    if len(row) > 5 and row[5] is not None:
        rec["oi"] = row[5]
    return rec


def history_frames(data, start=None, end=None, holdout=None):
    """Hourly frames rebuilt from Kalshi's candles for the weeks before the engine's first frame, in time order:
    {"ts": end of the hour, "ok": True, "src": "candles", "markets": [...]}. Each market record has the fields a
    recorded frame has, with `yb`/`ya` the CLOSING best bid and ask of that hour, sizes 0, `hist` 1, `vol` the
    volume traded so far inside the candle window and `volh` the hour's. No perps, no trade prints, no depth.
    Nothing in a frame is later than its `ts`. `holdout` as in history_markets: by default a frame holds only
    markets that close on or after the hold-out boundary."""
    data = Path(data)
    meta = None
    mode = holdout_mode(holdout)
    days = history_days(data, holdout=mode)
    pending, seen = {}, set()

    def flush(limit):
        for ts in sorted(t for t in pending if limit is None or t < limit):
            rows = pending.pop(ts)
            if (start is None or ts >= start) and (end is None or ts <= end):
                yield {"ts": float(ts), "ok": True, "src": "candles",
                       "markets": [_hist_rec(s, row, cum) for s, row, cum in rows]}

    for i, day in enumerate(days):
        d0 = _day_ts(day)
        if end is not None and d0 - HIST_SPAN_H * 3600 > end:
            break
        if start is None or d0 + 86400 >= start:            # every candle of this file is before its close
            if meta is None:
                meta = history_markets(data, holdout=mode)
            for ln in _jsonl(_root(data) / "history" / "candles" / f"{day}.jsonl"):
                mid = ln.get("id")
                m = meta.get(mid)
                if not m or mid in seen:
                    continue
                seen.add(mid)
                cum = 0.0
                for row in ln.get("c") or []:
                    if not isinstance(row, list) or len(row) < 3 or row[0] is None:
                        continue
                    cum += (row[4] or 0.0) if len(row) > 4 else 0.0
                    pending.setdefault(row[0], []).append((m["m"], row, round(cum, 2)))
        # a market of a later file closes on or after that day, so none of its candles is older than this
        nxt = _day_ts(days[i + 1]) - HIST_SPAN_H * 3600 if i + 1 < len(days) else None
        yield from flush(nxt)
    yield from flush(None)


def prints(data, holdout=None):
    """{event id: {"v": settlement print, "ts": settle time, "close", "series", "n": rungs}}: the history's prints
    with meta/settle_values.json (the engine's own, newer) on top. `holdout` as in history_markets."""
    out = {}
    for mid, ln in history_markets(data, holdout=holdout).items():
        m = ln["m"]
        ev = m.get("event")
        if ln.get("v") is None or not ev:
            continue
        cur = out.get(ev)
        if cur is None:
            out[ev] = {"v": ln["v"], "ts": ln.get("ts"), "close": m.get("close"), "series": m.get("series"), "n": 1,
                       "src": "history"}
        else:
            cur["n"] += 1
    for ev, v in (read_json(Path(data) / "meta" / "settle_values.json", {}) or {}).items():
        out[ev] = v
    return out


# ------------------------------------------------------------------------- perp candles (engine/perptape.py)
def perp_candles(data):
    """{ticker: [[ts, open, high, low, close, volume], ..]} oldest first: every hourly perp candle the engine holds,
    the permanent archive (meta/panel/perp_candles, which never rolls off and walks back four months) with the daily
    cache (cache/perp_candles.json, the last 30 days) on top. ts is the candle's period END. Includes record-only
    tickers (perps.candles_only). Studies and backtests read this; ctx.perp_hist still reads the cache."""
    from . import perptape
    data = Path(data)
    out = {}
    d = data.joinpath(*perptape.CANDLE_ARCHIVE)
    if d.exists():
        for p in sorted(d.glob("*.json")):
            if p.name.startswith("_"):
                continue
            rows = perptape.archived_candles(data, p.stem)
            if rows:
                out[p.stem] = {r[0]: r for r in rows}
    cache = read_json(data / "cache" / "perp_candles.json", {}) or {}
    for t, rows in ((cache.get("candles") if isinstance(cache, dict) else None) or {}).items():
        cur = out.setdefault(t, {})
        for r in rows or []:
            if isinstance(r, list) and r and r[0] is not None:
                cur[r[0]] = r
    from .adapters.perps import clean_candles      # rows filed before the intake cleaner existed still hold venue glitches
    res = {t: clean_candles([v[k] for k in sorted(v)])[0] for t, v in out.items() if v}
    return {t: r for t, r in res.items() if r}


def perp_candle_coverage(data):
    """{ticker: {"n", "first", "last", "archived", "deep"}} for status scripts: rows held (archive and cache), their
    span, rows in the archive alone, and the walk-back state ("reached", "empty", "error", or "walking")."""
    from . import perptape
    data = Path(data)
    state = read_json(data.joinpath(*perptape.CANDLE_ARCHIVE) / perptape.CANDLE_STATE, {}) or {}
    out = {}
    for t, rows in perp_candles(data).items():
        d = (state.get("deep") or {}).get(t) or {}
        out[t] = {"n": len(rows), "first": rows[0][0], "last": rows[-1][0], "archived": len(perptape.archived_candles(data, t)),
                  "deep": d.get("why") if d.get("done") else "walking"}
    return out


# ------------------------------------------------------------------------- perp prints (engine/perpprints.py)
def perp_prints(data, start=None, end=None, tickers=None):
    """[{"t", "ts", "px", "n", "side", "id"}] oldest first: every public print of every traded perp the engine has
    recorded (meta/panel/perp_prints, kept for good; side is the TAKER's direction or None). start <= ts < end in epoch
    seconds. A study states the recorder's start (`perpprints.coverage`) and its cadence (perps.print_record.every_s)."""
    from . import perpprints
    return perpprints.read(data, start, end, tickers)
