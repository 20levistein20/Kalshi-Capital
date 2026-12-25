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
on top. Nothing in a frame is later than its own `ts`, and an outcome carries its settle time, so the look-ahead
rules of the callers are unchanged.

Nothing here touches the network, and nothing here can cost a tick: the runner wraps `step`. The runner prunes a
day of raw frames only when `safe_to_prune` says its panel file exists, so a fault here keeps data, never loses it.
"""
from __future__ import annotations

import gzip
import json
import os
import time
from pathlib import Path

from .store import read_json, write_json

V = 1
DIR = ("meta", "panel")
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
def frames(data, start=None, end=None, with_source=False):
    """Every recorded frame in time order: raw `snaps/` files where they still exist, the panel for older days.
    `start`/`end` are unix times (inclusive). Unreadable raw files are skipped. With `with_source` yields
    (frame, "raw" | "panel")."""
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


def outcomes(data):
    """{market id: [yes payout, settle ts]}: the panel's results with meta/settled.json on top."""
    data = Path(data)
    out = {}
    base = _root(data) / "outcomes"
    for p in (sorted(base.glob("*.jsonl")) if base.exists() else []):
        try:
            with open(p, "r", encoding="utf-8") as f:
                for ln in f:
                    try:
                        r = json.loads(ln)
                        out.setdefault(r["id"], [r["res"], r["ts"]])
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
    return {"first_day": days[0] if days else None, "last_day": days[-1] if days else None, "days": len(days),
            "raw_days": len(raw), "panel_days": len(pan), "panel_only_days": len(set(pan) - set(raw)),
            "outcomes": len(outcomes(data))}
