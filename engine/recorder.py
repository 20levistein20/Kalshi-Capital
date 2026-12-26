"""The recorder: the fund's own Kalshi episodes, in the format of docs/EPISODES.md.

Every slow tick it writes one step (top-5 books where fetched, top of book otherwise, plus every
print since the previous step) for up to recorder.max_markets markets: held, resting and watched
first, then the most traded. Partitioned by UTC day under data/episodes/<day>/. Settlement results
are added as markets resolve. These episodes are the admission gate's replay set.
"""
from __future__ import annotations

import gzip
import json

from .store import read_json, write_json
from .util import day

META_KEYS = ("title", "event", "series", "close", "exp", "strike", "fee", "und", "mx", "cat")


def frame_keeps(cfg, m, now):
    """True when a market's row must stay in the history frame although nothing traded (vol24 == 0).

    ops/requests/P5-recorder-path-markets.md: the frame filter used to keep only traded or ours, so a thin path/touch
    rung that never printed had no pre-close quote and its result could not be joined to a price. Rule (config
    recorder.frame_keep_series / frame_keep_days): an active market of a listed series with at least one quote side,
    closing within frame_keep_days. recorder.frame_keep_days_by_series {series: days} does the same for a series
    with its own horizon, which also overrides frame_keep_days for it (ops/requests/P7-recorder-kxndkoil.md: an
    annual EIA ladder that closes months out and prints rarely was recorded in the episodes but never in the frames).
    Rows are not capped and no recorder slot is used."""
    rc = (cfg.get("recorder") or {})
    if m.get("status") not in (None, "active"):
        return False
    if m.get("yb") is None and m.get("ya") is None:
        return False
    series = m.get("series")
    own = (rc.get("frame_keep_days_by_series") or {}).get(series)
    if own is not None:
        days = float(own)
    elif series in (rc.get("frame_keep_series") or []):
        days = float(rc.get("frame_keep_days") or 0)
    else:
        return False
    if days <= 0:
        return False
    close = m.get("close")
    return close is not None and 0 <= float(close) - float(now) <= days * 86400


def _book(m, levels):
    lv = m.get("lv")
    if lv:
        return {"yes": lv.get("yes", [])[:levels], "no": lv.get("no", [])[:levels]}
    yes = [[m["yb"], m.get("ybs") or 0.0]] if m.get("yb") else []
    no = [[m["nb"], m.get("nbs") or 0.0]] if m.get("nb") else []
    return {"yes": yes, "no": no}


def record_step(st, cfg, snap, accounts, carry, now, is_slow):
    rc = cfg.get("recorder") or {}
    tape = carry.setdefault("rec_tape", {})
    for mid, prints in (snap.get("trades") or {}).items():
        tape.setdefault(mid, []).extend(prints)
    if snap.get("ok"):
        try:
            close_frames(st, cfg, snap, carry, now)       # ops/requests/P6-metals-recorder.md item 3
        except Exception:          # a frame must never cost the slow step
            pass
    if not is_slow or not snap.get("ok"):
        return None
    markets = [m for m in snap.get("markets") or [] if not m.get("stale")]
    by_id = {m["id"]: m for m in markets}
    first = []
    for a in accounts.values():
        first += [t[:-2] for t in a.get("pos", {})] + [o["inst"][:-2] for o in a.get("orders", [])] + list(a.get("watch") or [])
    first = [m for m in dict.fromkeys(first) if m in by_id]
    from .fetch import recorder_targets     # same plan as the trade-print targets: held first, then reserved ladder rungs
    chosen = recorder_targets(markets, cfg, first)       # (ops/requests/P8-recorder-ladder-slots.md), then vol24
    base = st.data / "episodes" / day(now)
    base.mkdir(parents=True, exist_ok=True)
    meta_p = base / "metadata.json"
    meta = read_json(meta_p, None) or {"name": f"live-{day(now)}", "source": "Kalshi Capital recorder (public Kalshi REST)",
                                        "license": "data: Kalshi public market data; format: MIT (PredictionMarketBench-style)",
                                        "step_s": cfg["tick"]["slow_minutes"] * 60, "start_ts": now, "markets": {}}
    for mid in chosen:
        m = by_id[mid]
        t = mid[2:]
        if t not in meta["markets"]:
            meta["markets"][t] = {k: m.get(k) for k in META_KEYS}
    meta["end_ts"] = now
    step = {"ts": now, "books": {mid[2:]: _book(by_id[mid], rc.get("levels", 5)) for mid in chosen},
            "trades": [{"t": mid[2:], "ts": p["ts"], "yp": p["yp"], "n": p["n"], "side": p["side"]}
                       for mid in chosen for p in tape.get(mid, [])]}
    with gzip.open(base / "steps.jsonl.gz", "at", encoding="utf-8") as f:
        f.write(json.dumps(step, separators=(",", ":")) + "\n")
    carry["rec_tape"] = {}
    write_json(meta_p, meta)
    res = snap.get("resolved") or {}
    if res:
        for p in sorted((st.data / "episodes").glob("*/settlement.json"))[-10:] + [base / "settlement.json"]:
            md = read_json(p.parent / "metadata.json", {}) or {}
            s = read_json(p, {}) or {}
            changed = False
            for mid, pay in res.items():
                if mid[2:] in md.get("markets", {}) and mid[2:] not in s:
                    s[mid[2:]] = pay
                    changed = True
            if changed:
                write_json(p, s)
    return len(chosen)


def due_frames(cfg, markets, now, done):
    """[(market, offset_min)] due now: a market of a recorder.close_frames series whose close is `offset` minutes
    away, to within tol_s (default half the fast step, so exactly one fast tick lands in each window), not yet
    framed (`done` is a set of "ticker|offset")."""
    cf = (cfg.get("recorder") or {}).get("close_frames") or {}
    series = set(cf.get("series") or [])
    offs = [float(o) for o in cf.get("offsets_min") or []]
    if not series or not offs:
        return []
    tol = float(cf.get("tol_s", cfg.get("tick", {}).get("fast_seconds", 120) / 2.0))
    out = []
    for m in markets:
        if m.get("stale") or m.get("series") not in series or not m.get("close") or m.get("status") not in (None, "active"):
            continue
        left = m["close"] - now
        for o in offs:
            key = f"{m['id'][2:]}|{o:g}"
            if abs(left - o * 60.0) <= tol and key not in done and left > 0:
                out.append((m, o))
                break           # one frame per market per tick (the nearer-offset window is not skipped: it is later)
    return out


def close_frames(st, cfg, snap, carry, now):
    """Extra recorder steps shortly before an hourly metal close (recorder.close_frames: series, offsets_min such as
    [20, 10, 5]): on ANY tick, top-of-book of the markets that are exactly that far from their close. A frame is a
    normal step with `"frame": [offset_min, ...]` and no trades (the prints stay in the tape for the next slow step, so
    the 'prints since the previous step' rule of docs/EPISODES.md holds for the slow steps). engine.replay skips frames."""
    rc = cfg.get("recorder") or {}
    done = carry.setdefault("rec_frames", {})            # {"ticker|offset": close_ts}
    for k in [k for k, c in done.items() if c < now - 3600]:
        del done[k]
    due = due_frames(cfg, [m for m in snap.get("markets") or []], now, set(done))
    if not due:
        return 0
    base = st.data / "episodes" / day(now)
    base.mkdir(parents=True, exist_ok=True)
    meta_p = base / "metadata.json"
    meta = read_json(meta_p, None) or {"name": f"live-{day(now)}", "source": "Kalshi Capital recorder (public Kalshi REST)",
                                        "license": "data: Kalshi public market data; format: MIT (PredictionMarketBench-style)",
                                        "step_s": cfg["tick"]["slow_minutes"] * 60, "start_ts": now, "markets": {}}
    books, frame = {}, {}
    for m, o in due:
        t = m["id"][2:]
        books[t] = _book(m, rc.get("levels", 5))
        frame[t] = o
        done[f"{t}|{o:g}"] = m["close"]
        meta["markets"].setdefault(t, {k: m.get(k) for k in META_KEYS})
    meta["end_ts"] = now
    with gzip.open(base / "steps.jsonl.gz", "at", encoding="utf-8") as f:
        f.write(json.dumps({"ts": now, "books": books, "trades": [], "frame": frame}, separators=(",", ":")) + "\n")
    write_json(meta_p, meta)
    return len(due)


def read_episode(path):
    """(metadata, [steps], settlement) for an episode folder."""
    meta = read_json(path / "metadata.json", {}) or {}
    steps = []
    try:
        with gzip.open(path / "steps.jsonl.gz", "rt", encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if ln:
                    steps.append(json.loads(ln))
    except (OSError, EOFError):
        pass
    return meta, steps, read_json(path / "settlement.json", {}) or {}
