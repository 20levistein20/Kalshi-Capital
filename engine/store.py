"""Disk layout and IO.

Two trees:
  ROOT (branch main)   code and requests written by agents: fund/roster.json, fund/pods.json,
                       pods/<P>/allocations.json, forecasts/<BOT>.json, ops/HALT, ops/retire/, ops/cio/.
  DATA (branch data)   everything the engine produces. Written ONLY by the engine (GitHub Actions).

DATA layout
  accounts/<BOT>.json               cash, positions, resting orders, ladder, counters, memory
  fund/state.json                   reserve, pods (capital, ladder, comp, streaks)
  fund/graveyard.json               dead pods and bots, with causes and post-mortem pointers
  fund/kings.json                   kings of the week, King's Traders, Hall of Fame, templates
  fund/events.jsonl                 every ladder transition, cull, capital move, seat
  fund/weekly/<YYYY-Www>.json       weekly ranking and allocation report
  equity/<YYYY-MM-DD>.csv           ts,id,equity,flows,npos   (bots, POD:<id>, FUND)
  fills/<YYYY-MM-DD>.jsonl          every fill and settlement
  snaps/<YYYY-MM-DD>/<HHMM>.json.gz normalised market snapshot (history for ctx.hist)
  episodes/<YYYY-MM-DD>/...         recorder output in the episode format (docs/EPISODES.md)
  meta/settled.json                 results of the last 30 days, every market the engine has seen {id: [payout, settle_ts]}
  meta/panel/                       the permanent panel (engine/panel.py): quotes/<day>.jsonl.gz, outcomes/<month>.jsonl; never pruned
  meta/settle_values.json           the settlement print per event {event: {v, ts, close, series, n}} (engine/outcomes.py)
  meta/outcomes_pending.json        closed markets still waiting for a result {ids: {id: [close, last_try, tries]}}
  meta/rules.json                   resolution-rule excerpts for markets in the universe
  cache/                            series metadata, far-dated discovery, ext feeds, event flags
  health.json, ticks.jsonl          engine health
  site/                             built tracker (index.html + data.json)
"""
from __future__ import annotations

import gzip
import json
import os
from pathlib import Path

from .util import day, hhmm


def read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, NotADirectoryError):
        return default


def write_json(path, obj, indent=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        # dumps, not dump: json.dump streams through the pure-Python encoder (5 to 10 times slower); the text is the same
        f.write(json.dumps(obj, indent=indent, separators=None if indent else (",", ":"), default=str))
        if indent:
            f.write("\n")
    os.replace(tmp, path)


def append_lines(path, lines):
    if not lines:
        return
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for ln in lines:
            f.write(ln if ln.endswith("\n") else ln + "\n")


def read_lines(path):
    out = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            for ln in f:
                try:
                    out.append(json.loads(ln))
                except json.JSONDecodeError:
                    continue
    except FileNotFoundError:
        pass
    return out


class Store:
    def __init__(self, root, data):
        self.root = Path(root)
        self.data = Path(data)

    # ---- main tree (requests)
    def config(self):
        return read_json(self.root / "config" / "fund.json")

    def roster(self):
        """Live roster. Entries marked "v1" belong to the archived first fund and are never loaded by this engine."""
        r = read_json(self.root / "fund" / "roster.json", {"bots": []}) or {"bots": []}
        return dict(r, bots=[b for b in r.get("bots", []) if not b.get("v1")])

    def relaunch(self):
        """Owner-requested fund relaunch (ops/RELAUNCH.json). Returns the archive id if the ledger was just
        archived and reset, else None. The engine is the only writer of data/, so the engine does the move:
        the previous ledger's books (fund state, accounts, equity, fills, ticks, health, site) go to
        data/archive/<previous id>/; regenerable bulk (snapshots, episodes, caches, meta) is dropped."""
        import shutil
        req = read_json(self.root / "ops" / "RELAUNCH.json")
        if not req or not req.get("id"):
            return None
        cur = read_json(self.data / "meta" / "relaunch.json", {}) or {}
        if cur.get("id") == req["id"]:
            return None
        prev = cur.get("id") or req.get("archive_as") or "v1"
        dest = self.data / "archive" / prev
        if any((self.data / n).exists() for n in ("fund", "accounts", "equity", "fills")):
            dest.mkdir(parents=True, exist_ok=True)
            for n in ("fund", "accounts", "equity", "fills", "ticks.jsonl", "health.json", "site"):
                src = self.data / n
                if src.exists():
                    shutil.move(str(src), str(dest / n))
            for n in ("snaps", "episodes", "cache", "meta", "tick_state.json"):
                src = self.data / n
                if src.is_dir():
                    shutil.rmtree(src, ignore_errors=True)
                elif src.exists():
                    src.unlink()
        (self.data / "meta").mkdir(parents=True, exist_ok=True)
        import time as _t
        write_json(self.data / "meta" / "relaunch.json", {"id": req["id"], "ts": _t.time(), "archived": prev,
                                                          "note": str(req.get("note", ""))[:300]})
        return prev

    def registry(self):
        return read_json(self.root / "fund" / "pods.json", {"pods": {}})

    def allocations(self, pod):
        return read_json(self.root / "pods" / pod / "allocations.json", {})

    def overrides(self, pod):
        """Desk trader's live controls: {bot id: {"params": {...}, "pause": bool, "flatten": "<stamp>"}}."""
        return read_json(self.root / "pods" / pod / "overrides.json", {}) or {}

    def forecast(self, bot_id):
        return read_json(self.root / "forecasts" / f"{bot_id}.json")

    def halt(self):
        return (self.root / "ops" / "HALT").exists()

    def retire_requests(self):
        base = self.root / "ops" / "retire"
        out = {}
        if base.exists():
            for p in sorted(base.glob("*.json")):
                out[p.stem] = read_json(p, {}) or {}
        return out

    def cio_file(self, week):
        return read_json(self.root / "ops" / "cio" / f"{week}.json")

    # ---- data tree
    def state(self):
        return read_json(self.data / "fund" / "state.json")

    def save_state(self, st):
        write_json(self.data / "fund" / "state.json", st, indent=1)

    def account(self, bot_id):
        return read_json(self.data / "accounts" / f"{bot_id}.json")

    def save_account(self, acct):
        a = {k: v for k, v in acct.items() if not k.startswith("_")}
        write_json(self.data / "accounts" / f"{acct['bot']}.json", a)

    def graveyard(self):
        return read_json(self.data / "fund" / "graveyard.json", {"pods": [], "bots": []})

    def save_graveyard(self, g):
        write_json(self.data / "fund" / "graveyard.json", g, indent=1)

    def kings(self):
        return read_json(self.data / "fund" / "kings.json", {"history": [], "traders": [], "hall": [], "templates": []})

    def save_kings(self, k):
        write_json(self.data / "fund" / "kings.json", k, indent=1)

    def event(self, ts, kind, **kw):
        rec = {"ts": int(ts), "kind": kind}
        rec.update(kw)
        append_lines(self.data / "fund" / "events.jsonl", [json.dumps(rec, separators=(",", ":"), default=str)])

    def events(self):
        return read_lines(self.data / "fund" / "events.jsonl")

    def append_equity(self, ts, rows):
        append_lines(self.data / "equity" / f"{day(ts)}.csv",
                     [f"{int(ts)},{i},{e:.2f},{fl:.2f},{n}" for i, e, fl, n in rows])

    def equity_rows(self, since_day=None):
        """{id: [(ts, equity, flows)]} oldest first."""
        out = {}
        base = self.data / "equity"
        if not base.exists():
            return out
        for p in sorted(base.glob("*.csv")):
            if since_day and p.stem < since_day:
                continue
            with open(p, "r", encoding="utf-8") as f:
                for ln in f:
                    parts = ln.strip().split(",")
                    if len(parts) < 5:
                        continue
                    try:
                        out.setdefault(parts[1], []).append((int(parts[0]), float(parts[2]), float(parts[3])))
                    except ValueError:
                        continue
        return out

    def append_fills(self, ts, fills):
        append_lines(self.data / "fills" / f"{day(ts)}.jsonl", [json.dumps(f, separators=(",", ":")) for f in fills])

    def recent_fills(self, days=3):
        base = self.data / "fills"
        out = []
        if base.exists():
            for p in sorted(base.glob("*.jsonl"))[-days:]:
                out.extend(read_lines(p))
        return out

    def write_snapshot(self, snap):
        p = self.data / "snaps" / day(snap["ts"]) / f"{hhmm(snap['ts'])}.json.gz"
        p.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(p, "wt", encoding="utf-8", compresslevel=6) as f:
            json.dump(snap, f, separators=(",", ":"))
        return p

    def snapshot_paths(self):
        base = self.data / "snaps"
        return sorted(base.glob("*/*.json.gz")) if base.exists() else []

    @staticmethod
    def read_snapshot(path):
        try:
            with gzip.open(path, "rt", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError, EOFError):
            return None

    def prune_snapshots(self, now, keep_days):
        base = self.data / "snaps"
        if not base.exists():
            return 0
        cutoff = day(now - keep_days * 86400)
        n = 0
        for d in sorted(base.iterdir()):
            if d.is_dir() and d.name < cutoff:
                for f in d.iterdir():
                    f.unlink()
                    n += 1
                d.rmdir()
        return n
