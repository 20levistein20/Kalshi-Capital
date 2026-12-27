"""The perp trade tape: every public print of every traded perp, kept for good.

Why. The engine fetched `GET /margin/trades` only for a perp where some bot had a resting maker order, used the
prints to fill that order, and threw them away. So nobody could measure what a maker at the touch really earns on a
perp (the signed move of the mid after a print, the share of prints through a quote, the size printed per hour):
MAKER-808 and MAKER-811 were judged on quotes and candles, and the perp desk of P2 and P8 both asked for the
prints themselves. This module records them: every `every_s` seconds (on the first 120 s tick at or after every_s - 60 s: about every 240-360 s), one GET per traded perp, since the last print
recorded, on the live ledger only. It is bookkeeping: it never feeds a bot, the broker or the funding rule (the broker
keeps its own fetch in `engine/fetch.py::fetch_perp_prints`, untouched), and the runner wraps `step`, so a fault here
never costs a tick.

Layout (written only by the engine, never edited, never pruned: the panel keeps things for good):
  data/meta/panel/perp_prints/<UTC day>.jsonl      today, plain text, one line per print, append-only
  data/meta/panel/perp_prints/<UTC day>.jsonl.gz   a finished day (compressed on the first step of the next day)
  data/meta/panel/perp_prints/_state.json          {ticker: {"ts": newest print recorded, "ids": ids within 10 s of it}}
line = [ticker, ts, px, n, side, id]   ts in epoch seconds; px in dollars per contract; n in contracts; side is the
TAKER's direction ("buy" lifted the ask, "sell" hit the bid) or null when the venue row does not say; id is the
venue's trade id or null.

Reading: `panel.perp_prints(data, start, end, tickers)` (or `perpprints.read`), prints as dicts in time order, a
trade id counted once (a print the venue gave no id gets a stable `~hash` id). A crash between the print append and the state write can repeat a print in the file: the
reader drops a repeated (ticker, id), so a study never sees it twice.

Limits a study must state. The GET is paged (`pages` of 1000); a window with more prints than that loses the oldest
or newest of them (the stats count `truncated` and the state keeps the last 20 `[ticker, since, oldest fetched]` gaps); a print published more than `overlap_s` (30 s) after its own ts is never seen; a stamp more than `max_future_s` ahead of the tick is dropped (stats `future`); the pass stops after `budget_s` or two errors in a row (stats `skipped`);
the cadence means a print is recorded up to `every_s` after it happened (its own `ts` is the venue's); the file
starts when the recorder first ran (`coverage`). The live shape of the venue's rows is the one parsed in
`engine/adapters/perps.py::parse_trade`; a row it cannot parse is not recorded.
"""
from __future__ import annotations

import glob
import gzip
import hashlib
import json
import os
import time
import zlib
from pathlib import Path

from .adapters import perps as perps_mod
from .store import read_json, write_json

DIR = ("meta", "panel", "perp_prints")
STATE = "_state.json"
DEFAULTS = {"enabled": True, "every_s": 300, "pages": 5, "first_s": 3600, "overlap_s": 30, "budget_s": 25.0, "max_future_s": 60}
ID_WINDOW_S = 35.0
KEEP_TRUNC = 20


def conf(cfg):
    c = dict(DEFAULTS)
    c.update({k: v for k, v in (((cfg or {}).get("perps") or {}).get("print_record") or {}).items() if not k.startswith("_")})
    return c


def _day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def root(data):
    return Path(data).joinpath(*DIR)


def _synth(t, p):
    """A print the venue gave no id gets a stable one from its fields, so dedupe and the overlap window treat it like any
    other. Two identical prints in the same second collapse into one: the one cost of an id-less venue."""
    k = f"{t}|{p['ts']}|{p['px']}|{p['n']}|{p['side']}"
    return "~" + hashlib.sha1(k.encode()).hexdigest()[:12]


def _accept(state_t, p):
    """Is print p new for a ticker whose state is state_t? Newer than the newest recorded, or inside the overlap window with
    an id not seen yet. A print with no id inside the window cannot be told from a repeat, so it is dropped."""
    last = state_t.get("ts") or 0.0
    if p["ts"] > last:
        return True
    return bool(p.get("id")) and p["id"] not in set(state_t.get("ids") or []) and p["ts"] >= last - ID_WINDOW_S


def _append(d, rows):
    """rows [[ticker, ts, ...]] -> today's and earlier days' plain files. Returns lines written."""
    by_day = {}
    for r in rows:
        by_day.setdefault(_day(r[1]), []).append(r)
    for day, lines in sorted(by_day.items()):
        fp = d / f"{day}.jsonl"
        torn = fp.exists() and fp.stat().st_size > 0 and not fp.read_bytes().endswith(b"\n")
        with open(fp, "a") as f:
            if torn:                                   # a killed run left half a line: end it so this one stays whole
                f.write("\n")
            f.write("".join(json.dumps(l, separators=(",", ":")) + "\n" for l in lines))
    return len(rows)


def _compress_finished_days(d, today):
    """gzip every plain day file before `today`. A gz member appended to an existing .gz is still a valid gzip."""
    for pth in sorted(glob.glob(str(d / "*.jsonl"))):
        if os.path.basename(pth)[:-len(".jsonl")] >= today:
            continue
        with open(pth, "rb") as f:
            raw = f.read()
        if raw and not raw.endswith(b"\n"):            # a torn last line must not glue onto the next member's first line
            raw += b"\n"
        old = b""
        if os.path.exists(pth + ".gz"):
            with open(pth + ".gz", "rb") as f:
                old = f.read()
        tmp = pth + ".gz.tmp"                          # atomic: a kill leaves the old .gz and the plain file, both whole
        with open(tmp, "wb") as g:
            g.write(old + gzip.compress(raw, compresslevel=9))
        os.replace(tmp, pth + ".gz")
        os.remove(pth)


def step(cfg, data, perps, carry, now, http):
    """One recording pass. perps = the tick's perp quotes ({"P:KX...": quote}); carry = the runner's in-memory dict.
    Returns stats ({"off": 1} when disabled, {"skip": 1} when it is not due)."""
    c = conf(cfg)
    if not c.get("enabled") or not perps:
        return {"off": 1}
    last = carry.get("perp_rec_ts") or 0.0
    if now - last < float(c["every_s"]) - 60.0:          # a 120 s tick: due on the first tick at or after every_s - 60 s
        return {"skip": 1}
    carry["perp_rec_ts"] = now
    d = root(data)
    d.mkdir(parents=True, exist_ok=True)
    state = read_json(d / STATE, {}) or {}
    cfg2 = dict(cfg)
    cfg2["perps"] = dict((cfg or {}).get("perps") or {}, trade_pages=int(c["pages"]))
    st = {"tickers": 0, "prints": 0, "errors": 0, "truncated": 0, "future": 0, "skipped": 0}
    t0, bad = time.monotonic(), 0
    rows, truncated = [], list(state.get("_truncated") or [])
    for pid in sorted(perps):
        t = pid[2:] if pid.startswith("P:") else pid
        if time.monotonic() - t0 > float(c["budget_s"]) or bad >= 2:     # a hung endpoint must not eat the tick
            st["skipped"] += 1
            continue
        s = state.get(t) or {}
        since = (s.get("ts") or (now - float(c["first_s"]))) - float(c["overlap_s"])
        try:
            prs, pst = perps_mod.fetch_trades(cfg2, t, since, http)
        except Exception as e:                         # one perp must never stop the others
            prs, pst = [], {"err": f"{type(e).__name__}: {e}"[:120]}
        st["tickers"] += 1
        if pst.get("err"):
            st["errors"] += 1
            bad += 1
            continue
        bad = 0
        ok = [p for p in prs if p["ts"] <= now + float(c["max_future_s"])]   # a garbage stamp must not move the cursor
        st["future"] += len(prs) - len(ok)
        prs = [dict(p, id=p.get("id") or _synth(t, p)) for p in ok]
        if pst.get("truncated"):
            st["truncated"] += 1
            truncated.append([t, round(since, 1), round(min([p["ts"] for p in prs] or [now]), 1)])  # gap: since .. oldest fetched
        fresh, seen = [], set(s.get("ids") or [])
        for p in prs:
            if not _accept(s, p):
                continue
            if p.get("id"):
                if p["id"] in seen:
                    continue
                seen.add(p["id"])
            fresh.append(p)
        if not fresh:
            continue
        newest = max(p["ts"] for p in fresh)
        top = max(newest, s.get("ts") or 0.0)
        # ids of the prints near the newest: enough to drop the overlap window's repeats on the next pass
        near = [p["id"] for p in prs if p.get("id") and p["ts"] >= top - ID_WINDOW_S]
        ids = list(dict.fromkeys((s.get("ids") or []) + near))
        state[t] = {"ts": top, "ids": ids[-200:]}
        rows += [[t, p["ts"], p["px"], p["n"], p["side"], p.get("id")] for p in fresh]
        st["prints"] += len(fresh)
    rows.sort(key=lambda r: (r[1], r[0]))
    if rows:
        _append(d, rows)
    state["_truncated"] = truncated[-KEEP_TRUNC:]
    write_json(d / STATE, state)
    _compress_finished_days(d, _day(now))
    return st


def _lines(path):
    op = gzip.open if path.endswith(".gz") else open
    try:
        with op(path, "rt") as f:
            for ln in f:
                try:
                    yield json.loads(ln)
                except ValueError:                     # a torn line (a killed run): skip it, never fail the read
                    continue
    except (OSError, EOFError, zlib.error):            # a damaged gzip tail: this day's rest is lost, the read goes on
        return


def read(data, start=None, end=None, tickers=None):
    """[{"t", "ts", "px", "n", "side", "id"}] oldest first for start <= ts < end (epoch seconds; None = open), optionally
    only `tickers`; a (ticker, id) pair appears once."""
    d = root(data)
    want = set(tickers) if tickers else None
    lo = _day(start) if start is not None else None
    hi = _day(end) if end is not None else None
    out, seen = [], set()
    for pth in sorted(glob.glob(str(d / "*.jsonl*"))):
        day = os.path.basename(pth)[:10]
        if (lo and day < lo) or (hi and day > hi):
            continue
        for r in _lines(pth):
            if not (isinstance(r, list) and len(r) >= 5):
                continue
            t, ts = r[0], r[1]
            if (want and t not in want) or (start is not None and ts < start) or (end is not None and ts >= end):
                continue
            pid = r[5] if len(r) > 5 else None
            if pid:
                if (t, pid) in seen:
                    continue
                seen.add((t, pid))
            out.append({"t": t, "ts": ts, "px": r[2], "n": r[3], "side": r[4], "id": pid})
    out.sort(key=lambda p: (p["ts"], p["t"]))
    return out


def coverage(data):
    """{ticker: {"n", "first", "last", "contracts"}} over everything recorded, for status scripts."""
    cov = {}
    for p in read(data):                               # note: loads everything; a year of prints wants a streaming reader
        c = cov.setdefault(p["t"], {"n": 0, "first": p["ts"], "last": p["ts"], "contracts": 0.0})
        c["n"] += 1
        c["last"] = max(c["last"], p["ts"])
        c["contracts"] += p["n"]
    return cov
