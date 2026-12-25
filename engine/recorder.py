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
            meta["markets"][t] = {k: m.get(k) for k in ("title", "event", "series", "close", "exp", "strike", "fee", "und", "mx", "cat")}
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
