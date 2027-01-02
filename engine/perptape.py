"""Perp price history kept by the engine (the ledger's own record of what the perps quoted).

  meta/perp_tape.json   every tick: [ts, bid, ask, last, ref] per perp, last perps.tape_hours (24 h)
  meta/perp_bars.json   one bar per perps.bar_minutes (30 min): [ts, mid, ref, spread, open], last perps.bar_days
                        (ts = slot start; the value is the last tick of the slot, so it is known at the slot's end)
  cache/perp_candles.json  hourly candlesticks from Kalshi, refreshed daily (backfill for models)
  meta/perp_tape_archive/  the tape kept past 24 h: one file per UTC day, append-only (see "The archive" below)
  meta/panel/perp_candles/ every hourly candle ever fetched, kept for good: one file per ticker, and a walk backwards
                        to perps.candle_archive.days (see "The candle archive" below). The cache above rolls; this does not.

Strategies read it through ctx.perp_hist(ticker, ...). Only the engine writes these files.
"""
from __future__ import annotations

import collections
import glob
import gzip
import json
import marshal
import os
import time
from collections.abc import Mapping

from .store import read_json, write_json

ARCHIVE_DIR = "perp_tape_archive"      # under data/meta/
ARCHIVE_STATE = "_last.json"           # {ticker: ts of the last archived row}


def _mid(q):
    b, a = q.get("bid"), q.get("ask")
    if b and a:
        return (b + a) / 2.0
    return q.get("mark") or q.get("last") or q.get("ref")


def update(data, perps, now, cfg):
    """Append this tick's quotes. Returns (tape, bars, spreads) as loaded and updated."""
    pc = cfg.get("perps") or {}
    tape_s = float(pc.get("tape_hours", 24)) * 3600.0
    bar_s = float(pc.get("bar_minutes", 30)) * 60.0
    bars_keep = float(pc.get("bar_days", 30)) * 86400.0
    tp, bp = data / "meta" / "perp_tape.json", data / "meta" / "perp_bars.json"
    tape = read_json(tp, {}) or {}
    bars = read_json(bp, {}) or {}
    spreads = tape.setdefault("_spread", {})
    for pid, q in (perps or {}).items():
        t = pid[2:]
        row = [round(now), q.get("bid"), q.get("ask"), q.get("last"), q.get("ref")]
        arr = tape.setdefault(t, [])
        if not arr or arr[-1][0] < row[0]:
            arr.append(row)
        while arr and arr[0][0] < now - tape_s:
            arr.pop(0)
        if q.get("open") and q.get("bid") and q.get("ask"):
            spreads[t] = round(q["ask"] - q["bid"], 6)
        q["open_spread"] = spreads.get(t)
        mid = _mid(q)
        if mid is None:
            continue
        b = bars.setdefault(t, [])
        slot = int(now // bar_s) * bar_s
        sp = (q["ask"] - q["bid"]) if (q.get("bid") and q.get("ask")) else None
        if b and b[-1][0] == slot:
            b[-1] = [slot, round(mid, 6), q.get("ref"), sp, int(bool(q.get("open")))]
        else:
            b.append([slot, round(mid, 6), q.get("ref"), sp, int(bool(q.get("open")))])
        while b and b[0][0] < now - bars_keep:
            b.pop(0)
    if perps:
        write_json(tp, tape)
        write_json(bp, bars)
    return tape, bars


def archive_tick(data, tape, now, cfg):
    """Called by the runner on the live ledger only (never in a replay or sandbox). Bookkeeping: never raises."""
    try:
        days = float((cfg.get("perps") or {}).get("tape_archive_days", 0) or 0)
        if days > 0 and tape:
            return archive_update(data, tape, now, days)
    except Exception:
        pass
    return 0


# ---------------------------------------------------------------------------------------------------------------
# The archive. perp_tape.json is a rolling 24 h window that every tick overwrites, and the `data` branch is
# squashed every Sunday, so without this nothing older than a day survives (ops/requests/P8-perp-tape-archive.md).
# Each tick the rows newer than the last archived one are appended, verbatim, to
#     data/meta/perp_tape_archive/<UTC day>.jsonl         today's file, plain text, one line per tick
#     data/meta/perp_tape_archive/<UTC day>.jsonl.gz      a finished day (compressed on the first tick of the next day)
# line = [ts, {ticker: [bid, ask, last, ref]}], the same four numbers as a tape row, only for tickers that have a
# new row at that ts. A day is about 340 kB plain, 55 kB gzipped. Rows are never edited or re-derived, and nothing
# reads the archive during a tick, so it cannot change a bot's inputs. Files older than perps.tape_archive_days go.
# ---------------------------------------------------------------------------------------------------------------

def _day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def _archive_dir(data):
    return data / "meta" / ARCHIVE_DIR


def archive_update(data, tape, now, keep_days):
    """Append the tape rows not yet archived. Idempotent: calling twice with the same tape writes nothing new.
    Returns the number of tick lines written."""
    d = _archive_dir(data)
    d.mkdir(parents=True, exist_ok=True)
    sp = d / ARCHIVE_STATE
    last = read_json(sp, {}) or {}
    new = {}                                           # ts -> {ticker: [bid, ask, last, ref]}
    for t, rows in tape.items():
        if t.startswith("_"):
            continue
        floor = last.get(t, 0)
        for r in rows:
            if r[0] > floor:
                new.setdefault(r[0], {})[t] = list(r[1:5])
    if not new:
        return 0
    by_day = {}
    for ts in sorted(new):
        by_day.setdefault(_day(ts), []).append([ts, new[ts]])
    for day, lines in by_day.items():
        fp = d / f"{day}.jsonl"
        torn = fp.exists() and fp.stat().st_size > 0 and not fp.read_bytes().endswith(b"\n")
        with open(fp, "a") as f:
            if torn:                                   # a killed run left half a line: end it so this one stays whole
                f.write("\n")
            f.write("".join(json.dumps(l, separators=(",", ":")) + "\n" for l in lines))
    for t, rows in tape.items():
        if not t.startswith("_") and rows:
            last[t] = max(last.get(t, 0), rows[-1][0])
    write_json(sp, last)
    _compress_finished_days(d, _day(now))
    _prune(d, now, keep_days)
    return sum(len(v) for v in by_day.values())


def _compress_finished_days(d, today):
    """gzip every plain day file before `today`. A gz member appended to an existing .gz is still a valid gzip."""
    for pth in sorted(glob.glob(str(d / "*.jsonl"))):
        day = os.path.basename(pth)[:-len(".jsonl")]
        if day >= today:
            continue
        with open(pth, "rb") as f:
            raw = f.read()
        with gzip.open(pth + ".gz", "ab", compresslevel=9) as g:
            g.write(raw)
        os.remove(pth)


def _prune(d, now, keep_days):
    cut = _day(now - keep_days * 86400)
    for pth in glob.glob(str(d / "*.jsonl*")):
        if os.path.basename(pth)[:10] < cut:
            os.remove(pth)


def _read_lines(pth):
    op = gzip.open if pth.endswith(".gz") else open
    try:
        with op(pth, "rt") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    v = json.loads(ln)
                    if isinstance(v, list) and len(v) == 2 and isinstance(v[1], dict):
                        yield v
                except ValueError:
                    continue                           # a torn line costs that line only
    except (EOFError, OSError):                        # a truncated gzip member: keep what was read
        return


def load_archive(data, start=None, end=None, tickers=None, extra=()):
    """The archived tape as {ticker: [[ts, bid, ask, last, ref], ...]}, oldest first, rows de-duplicated by ts
    (the first copy wins; all copies are verbatim). `start`/`end` are epoch seconds, inclusive. `data` is the data
    directory (read-only use); `extra` is a list of further files or directories (for example research/perp_tape/,
    which holds the stretch recovered from the ledger's git history before this archive existed): *.jsonl,
    *.jsonl.gz in the archive's line format, and *.json / *.json.gz in the tape's own format {ticker: [rows]}."""
    out, seen = {}, {}

    def add(t, row):
        if (tickers and t not in tickers) or (start is not None and row[0] < start) or (end is not None and row[0] > end):
            return
        s = seen.setdefault(t, set())
        if row[0] in s:
            return
        s.add(row[0])
        out.setdefault(t, []).append(row)

    paths = []
    extra = [extra] if isinstance(extra, (str, os.PathLike)) else extra
    for src in [str(_archive_dir(data))] + [str(e) for e in extra]:
        if os.path.isdir(src):
            paths += sorted(glob.glob(os.path.join(src, "*.jsonl")) + glob.glob(os.path.join(src, "*.jsonl.gz"))
                            + glob.glob(os.path.join(src, "*.json")) + glob.glob(os.path.join(src, "*.json.gz")))
        elif os.path.exists(src):
            paths.append(src)
    for pth in paths:
        base = os.path.basename(pth)
        if base == ARCHIVE_STATE or ".jsonl" not in base and ".json" not in base:
            continue
        if ".jsonl" in base:
            for ts, quotes in _read_lines(pth):
                for t, q in quotes.items():
                    add(t, [ts] + list(q))
        else:
            op = gzip.open if base.endswith(".gz") else open
            try:
                with op(pth, "rt") as f:
                    blob = json.load(f)
                items = list(blob.items()) if isinstance(blob, dict) else []
            except (ValueError, EOFError, OSError):
                continue                                # not a tape (or damaged): skip the file
            for t, rows in items:
                if t.startswith("_") or not isinstance(rows, list):
                    continue
                for r in rows:
                    if isinstance(r, (list, tuple)) and len(r) >= 5 and isinstance(r[0], (int, float)):
                        add(t, list(r[:5]))
    for rows in out.values():
        rows.sort(key=lambda r: r[0])
    return out


def stitch(data, tape=None, **kw):
    """Archive plus the live 24 h tape (a dict as perp_tape.json), de-duplicated: one continuous series."""
    arch = load_archive(data, **kw)
    live = tape if tape is not None else (read_json(data / "meta" / "perp_tape.json", {}) or {})
    for t, rows in live.items():
        if t.startswith("_") or (kw.get("tickers") and t not in kw["tickers"]):
            continue
        have = {r[0] for r in arch.get(t, [])}
        s0, e0 = kw.get("start"), kw.get("end")
        arch.setdefault(t, []).extend(list(r[:5]) for r in rows if r[0] not in have and
                                      (s0 is None or r[0] >= s0) and (e0 is None or r[0] <= e0))
        arch[t].sort(key=lambda r: r[0])
    return arch


def coverage(rows, max_gap=600.0):
    """(first_ts, last_ts, n_rows, [(gap_start, gap_end)]) for one ticker's rows; a gap is a spacing over max_gap s."""
    if not rows:
        return None, None, 0, []
    ts = [r[0] for r in rows]
    return ts[0], ts[-1], len(ts), [(a, b) for a, b in zip(ts, ts[1:]) if b - a > max_gap]


def candle_glitches(candles):
    """{ticker: [n_clamped, n_dropped]} over a cache's {"candles": {ticker: rows}} for health.json (only tickers with any):
    what engine.adapters.perps.clean_candles removes or clamps before a bot or a study reads the rows."""
    from .adapters.perps import clean_candles
    out = {}
    for t, rows in ((candles or {}).get("candles") or {}).items():
        _, k, d = clean_candles(rows)
        if k or d:
            out[t] = [k, d]
    return out


def candle_tickers(pc):
    """Every ticker whose hourly candles the engine files: the traded `tickers` plus `candles_only` (record-only: candles
    and nothing else, so no desk is offered the perp, no stress limit moves, no live GET is added)."""
    out = list(pc.get("tickers") or {})
    out += [t for t in (pc.get("candles_only") or {}) if t not in out and not str(t).startswith("_")]
    return out


def backfill(data, cfg, now, http):
    """Hourly candles for every configured perp (and every `candles_only` one), refreshed once a day
    (cache/perp_candles.json). A ticker added to the config since the last refresh (no entry in the cache, no recorded
    error) is fetched on the next call instead of waiting for tomorrow, and the daily stamp is left alone."""
    from .adapters import perps as perps_mod
    pc = cfg.get("perps") or {}
    path = data / "cache" / "perp_candles.json"
    c = read_json(path, {}) or {}
    days = float(pc.get("candle_days", 30))
    if now - c.get("ts", 0) < float(pc.get("candles_every_s", 86400)):
        have, errs = c.get("candles") or {}, c.get("err") or {}
        new = [t for t in candle_tickers(pc) if t not in have and t not in errs]
        if not new:
            _archive_step(data, cfg, now, http, c, refreshed=False)
            return c
        for t in new:                                   # new tickers only; a failure waits for the daily refresh
            try:
                have[t] = perps_mod.fetch_candles(cfg, t, now - days * 86400, now, 60, http)
            except Exception as e:
                if not isinstance(errs, dict):
                    errs = {}
                errs[t] = f"{type(e).__name__}: {e}"[:120]
            time.sleep(0.05)
        c["candles"], c["err"] = have, errs
        write_json(path, c)
        _archive_step(data, cfg, now, http, c, refreshed=True)
        return c
    out = {"ts": now, "candles": {}, "err": {}}
    for t in candle_tickers(pc):
        try:
            out["candles"][t] = perps_mod.fetch_candles(cfg, t, now - days * 86400, now, 60, http)
        except Exception as e:      # backfill is a nicety; never costs a tick
            out["err"][t] = f"{type(e).__name__}: {e}"[:120]
            old = (c.get("candles") or {}).get(t)
            if old:                 # keep THIS ticker's yesterday copy: one failed GET must not empty its history for a day
                out["candles"][t] = old
        time.sleep(0.05)
    if not out["candles"] and c.get("candles"):      # keep yesterday's on a failed refresh
        out["candles"] = c["candles"]
    write_json(path, out)
    _archive_step(data, cfg, now, http, out, refreshed=True)
    return out


# ------------------------------------------------------------------------- The candle archive
# cache/perp_candles.json is REPLACED once a day with the last perps.candle_days (30) days, so it never grows and
# every day the oldest day of perp history is gone. A backtest of a ladder bot that prices from a perp needs the
# perp's price at every hour of Kalshi's ladder history (engine/history.py: four months), so every candle the engine
# ever fetches is also filed here for good, and a few GETs per slow tick walk backwards from the oldest filed candle
# to perps.candle_archive.days. The walk uses the daily refresh's own request with an older window: no new endpoint.
# Readers: engine.panel.perp_candles (archive and cache as one history). The cache and ctx.perp_hist are untouched.
CANDLE_ARCHIVE = ("meta", "panel", "perp_candles")
CANDLE_STATE = "_state.json"
DEEP_MAX_TRIES = 5


def candle_archive_conf(cfg):
    c = dict({"enabled": True, "days": 130.0, "chunk_days": 30.0, "calls": 2},
             **{k: v for k, v in (((cfg.get("perps") or {}).get("candle_archive")) or {}).items() if not str(k).startswith("_")})
    return c


def _cdir(data):
    from pathlib import Path
    return Path(data).joinpath(*CANDLE_ARCHIVE)


def _good_row(r):
    return (isinstance(r, (list, tuple)) and len(r) >= 5 and isinstance(r[0], (int, float)) and not isinstance(r[0], bool)
            and isinstance(r[4], (int, float)) and not isinstance(r[4], bool) and r[4] > 0)


def archived_candles(data, ticker):
    """The rows filed for one ticker, oldest first ([] when none or unreadable)."""
    j = read_json(_cdir(data) / f"{ticker}.json", None)
    rows = j.get("rows") if isinstance(j, dict) else None
    return [r for r in rows if _good_row(r)] if isinstance(rows, list) else []


def archive_candles(data, candles):
    """Union `candles` ({ticker: [[ts, o, h, l, c, v], ..]}) into the archive: one row per ts, a fetched row replaces a
    filed row of the same ts, rows without a numeric ts and a positive close are dropped. A ticker's file is rewritten
    only when it changed. Returns {ticker: rows added or replaced}."""
    out = {}
    for t, rows in (candles or {}).items():
        if str(t).startswith("_") or not isinstance(rows, list):
            continue
        new = {float(r[0]): list(r[:6]) for r in rows if _good_row(r)}
        if not new:
            continue
        old = {float(r[0]): list(r[:6]) for r in archived_candles(data, t)}
        changed = sum(1 for ts, r in new.items() if old.get(ts) != r)
        if not changed:
            continue
        old.update(new)
        write_json(_cdir(data) / f"{t}.json", {"ticker": t, "rows": [old[k] for k in sorted(old)]})
        out[t] = changed
    return out


def deep_backfill(data, cfg, now, http, state, calls=None):
    """Walk each candle ticker's archive backwards: at most `calls` GETs (config), one chunk of chunk_days per GET, from
    its oldest filed candle towards now - days. A ticker is `done` when it reaches the floor, when a chunk comes back
    with nothing older (the venue has no more: a perp listed later), or after DEEP_MAX_TRIES failed GETs. `state` is the
    archive's own state dict (state["deep"][ticker]); the caller writes it. Returns stats; never raises."""
    from .adapters import perps as perps_mod
    ac = candle_archive_conf(cfg)
    calls = int(ac["calls"] if calls is None else calls)
    floor = now - float(ac["days"]) * 86400.0
    chunk = float(ac["chunk_days"]) * 86400.0
    deep = state.setdefault("deep", {})
    st = {"calls": 0, "added": 0, "done": 0, "left": 0}
    for t in candle_tickers(cfg.get("perps") or {}):
        d = deep.setdefault(t, {"done": False, "tries": 0})
        if d.get("done"):
            st["done"] += 1
            continue
        rows = archived_candles(data, t)
        if not rows:
            continue                                   # nothing filed yet: the daily refresh comes first
        lo = rows[0][0]
        d["lo"] = lo
        if lo <= floor + 3600.0:
            d.update(done=True, why="reached")
            st["done"] += 1
            continue
        if st["calls"] >= calls:
            st["left"] += 1
            continue
        start = max(floor, lo - chunk)
        st["calls"] += 1
        try:
            got = perps_mod.fetch_candles(cfg, t, start, lo - 1, 60, http)
        except Exception as e:
            d["tries"] = int(d.get("tries", 0)) + 1
            d["err"] = f"{type(e).__name__}: {e}"[:120]
            if d["tries"] >= DEEP_MAX_TRIES:
                d.update(done=True, why="error")
                st["done"] += 1
            else:
                st["left"] += 1
            continue
        older = [r for r in got if _good_row(r) and start <= r[0] < lo]
        if not older:
            d.update(done=True, why="empty")           # the venue serves nothing before `lo`
            st["done"] += 1
            continue
        st["added"] += sum(archive_candles(data, {t: older}).values())
        d["lo"] = min(r[0] for r in older)
        d.pop("err", None)
        if d["lo"] <= floor + 3600.0:
            d.update(done=True, why="reached")
            st["done"] += 1
        else:
            st["left"] += 1
    return st


def _archive_step(data, cfg, now, http, cache, refreshed):
    """The archive's part of backfill(): file the cache once per cache stamp (and after every write), then a few deep
    GETs on the calls that did not refresh. A failure here never changes the cache, the return value or the tick."""
    try:
        ac = candle_archive_conf(cfg)
        if not ac.get("enabled"):
            return None
        sp = _cdir(data) / CANDLE_STATE
        state = read_json(sp, None)
        if not isinstance(state, dict):
            state = {}
        before = json.dumps(state, sort_keys=True)
        stamp = [cache.get("ts"), sum(len(v) for v in (cache.get("candles") or {}).values() if isinstance(v, list))]
        st = {"ts": now}
        if state.get("seeded") != stamp:
            st["filed"] = sum(archive_candles(data, cache.get("candles") or {}).values())
            state["seeded"] = stamp
        if not refreshed:
            st.update(deep_backfill(data, cfg, now, http, state))
        if st.get("filed") or st.get("calls") or json.dumps(state, sort_keys=True) != before:
            state["last"] = st
            write_json(sp, state)
        return st
    except Exception:
        return None


WIDE_K = 8.0          # a bar whose spread exceeds WIDE_K x the median of the ticker's earlier usable spreads is unusable
WIDE_MIN_HIST = 8     # earlier usable open spreads needed before the test applies
WIDE_LOOKBACK = 96    # the median is over the last 96 usable open spreads (two days of 30-min bars)


def bar_flags(rows):
    """[(open, stale)] for each stored bar row [ts, mid, ref, spread, open], computed at read time only.

    open   the stored flag (row[4]); a row without one (pre-flag data) counts as open, as it always has.
    stale  1 for an OPEN bar that carries no usable information, either
           (a) frozen: its quote (mid, ref, spread) is identical to the previous stored bar's (Henry Hub rows
               flagged open=1 while the book was frozen, ops/requests/P3-candles-basis-and-stale-open.md). The
               first bar that carries a quote is never stale, so a run of identical bars is stale from its
               second bar on; or
           (b) wide: its spread is more than WIDE_K x the median spread of the ticker's earlier usable open bars
               (at least WIDE_MIN_HIST of them, last WIDE_LOOKBACK). During the weekly Thursday maintenance window
               (12-24 08:00-09:30Z) every perp keeps open = 1 while its book is a frozen wide template (spread 8x-950x
               the median, RBOB mid 314 bp off ref) and `ref` keeps ticking, so test (a) calls the bars fresh and
               the RBOB crack OU fit turned valid on that artefact (ops/requests/P2-open-only-thursday-freeze-bars.md,
               research/notes/p2-open-filter-audit-2026-12-25.md). Wide bars never enter the median, so a run of
               them cannot widen the test; all 44 window bars are caught, the post-weekend reopen bars (median 1.8x)
               are not.
           A closed bar is never stale (it is simply closed). Nothing is stored: old and new rows give the same
           answer, and a bar is judged only against bars before it (no look-ahead).
    """
    out, prev, hist = [], None, []
    for row in rows:
        op = 1 if (len(row) < 5 or row[4] is None) else int(bool(row[4]))
        key = (row[1], row[2], row[3] if len(row) > 3 else None)
        stale = 1 if (op and prev is not None and key == prev) else 0
        sp = row[3] if len(row) > 3 else None
        if op and sp:
            recent = hist[-WIDE_LOOKBACK:]
            if len(recent) >= WIDE_MIN_HIST and sp > WIDE_K * sorted(recent)[len(recent) // 2]:
                stale = 1                                   # wide: unusable, and kept out of the median
            elif not stale:
                hist.append(sp)
        out.append((op, stale))
        prev = key
    return out


# ---------------------------------------------------------------------------------------------------------------
# Cleaned candles, once per content. PerpHistory is rebuilt on every tick, and until 2027-01-02 its __init__ ran
# clean_candles over the whole hourly history of every perp each time: 79% of a fine replay (208.5 s of 262.6 s in
# run_tick on 1,300 ticks, 12 calls a tick), paid also by a bot that reads no candle. The clean is pure, so it is
# now done on a ticker's first read and remembered by CONTENT:
#   key    marshal.dumps(rows, 2): type-exact (1, 1.0 and True differ) and, at version 2, without reference flags,
#          so equal bytes mean equal rows and nothing else. No file time, no object identity.
#   value  the cleaned rows as marshal bytes. Every hit is decoded into a FRESH copy: nothing is shared between
#          ticks, sandboxes or with the caller's input, so a reader that mutates its rows cannot poison a later one.
# Rows marshal cannot encode are cleaned directly and not remembered. Bounded: the live loop is one process for about
# 13 ticks and the candle cache is replaced once a day, so a handful of keys per ticker is all it ever holds.
_CLEAN_MEMO = collections.OrderedDict()     # bytes -> bytes, least recently used first
CLEAN_MEMO_MAX = 64


def cleaned_candles(rows):
    """Exactly engine.adapters.perps.clean_candles(rows)[0] (same values, same types), computed once per content."""
    from .adapters.perps import clean_candles       # the cache may still hold a venue glitch filed before intake cleaned them
    try:
        key = marshal.dumps(rows, 2)
    except (ValueError, TypeError):                  # a row marshal cannot encode: no key, so no memo
        return clean_candles(rows)[0]
    hit = _CLEAN_MEMO.get(key)
    if hit is not None:
        _CLEAN_MEMO.move_to_end(key)
        return marshal.loads(hit)
    out = clean_candles(rows)[0]
    try:
        _CLEAN_MEMO[key] = marshal.dumps(out, 2)
    except (ValueError, TypeError):
        return out
    while len(_CLEAN_MEMO) > CLEAN_MEMO_MAX:
        _CLEAN_MEMO.popitem(last=False)
    return out


class _CleanedCandles(Mapping):
    """{ticker: cleaned hourly rows}, read-only; a ticker is cleaned on its first read (cleaned_candles) and kept for
    the life of this mapping, which is one tick. Iteration, len, `in`, .get and .items() are a dict's."""

    def __init__(self, raw):
        self._raw = dict(raw.items())
        self._done = {}

    def __getitem__(self, ticker):
        try:
            return self._done[ticker]
        except KeyError:
            rows = self._done[ticker] = cleaned_candles(self._raw[ticker])      # KeyError for an unknown ticker
            return rows

    def __iter__(self):
        return iter(self._raw)

    def __len__(self):
        return len(self._raw)

    def __contains__(self, ticker):
        return ticker in self._raw

    def __repr__(self):
        return f"_CleanedCandles({list(self._raw)!r}, cleaned={list(self._done)!r})"


class PerpHistory:
    """History accessor behind ctx.perp_hist.

    now (optional): the frame time. When given, nothing stamped after it is ever returned (tape rows are stamped
    round(now), so they are cut at round(now); candles are cut at ts <= now: a candle's ts is its period END,
    verified against the engine's own bars). The runner always passes it, so a replay frame cannot see ahead
    even if its data directory was seeded with a longer history. Without it (tests, offline analysis) no cut.
    """

    def __init__(self, tape, bars, candles=None, now=None, bar_s=1800.0, cs=None):
        self.cs = dict(cs or {})                        # {ticker: contract size} of candles_only perps (no live quote carries it)
        self.bar_s = float(bar_s or 1800.0)             # perps.bar_minutes * 60: the slot width of the bars
        self.tape = tape or {}
        self.bars = bars or {}
        # {ticker: clean_candles(rows)[0]}, as it always was, but cleaned on first read and once per content (above)
        self.candles = _CleanedCandles((candles or {}).get("candles") or {})
        self.now = now

    def _bar_rows(self, ticker):
        rows = self.bars.get(ticker, [])
        if self.now is not None:
            rows = [r for r in rows if r[0] <= self.now]
        return rows

    def _candle_rows(self, ticker):
        rows = self.candles.get(ticker, [])
        if self.now is not None:
            rows = [r for r in rows if r[0] <= self.now]
        return rows

    def _tape_rows(self, ticker):
        rows = self.tape.get(ticker, [])
        if self.now is not None:
            cut = round(self.now)
            rows = [r for r in rows if r[0] <= cut]
        return rows

    def series(self, ticker, field="mid", res="tape", n=None, open_only=False):
        """[(ts, value)] oldest first, the last n kept. open_only=True keeps only usable quotes: for 'bars' the
        bars with open == 1 that are not stale (see bar_flags); for 'tape' the rows whose 30-min slot bar is open
        and not stale (slot granularity: a perp that reopens mid-slot keeps its pre-open ticks of that slot; rows
        of a slot with no bar are kept, as nothing says they are closed); for 'hourly' the stitched bars only (Kalshi
        publishes no candle while a perp is closed: the cache has none, so candles are never dropped). The filter
        runs before n is applied. Default open_only=False returns exactly what it always did."""
        out = []
        if res == "tape":
            slot = {}
            if open_only or field in ("open", "stale"):
                bar_s = self.bar_s
                rows = self._bar_rows(ticker)
                slot = {r[0]: f for r, f in zip(rows, bar_flags(rows))}
            for row in self._tape_rows(ticker):
                ts, b, a, last, ref = row[:5]
                st = slot.get(int(ts // bar_s) * bar_s) if slot else None
                if open_only and st is not None and (not st[0] or st[1]):
                    continue
                if field == "mid":
                    v = (b + a) / 2.0 if (b and a) else last
                elif field == "bid":
                    v = b
                elif field == "ask":
                    v = a
                elif field == "ref":
                    v = ref
                elif field == "basis":
                    v = (((b + a) / 2.0) - ref) / ref if (b and a and ref) else None
                elif field == "open":
                    v = st[0] if st is not None else None
                elif field == "stale":
                    v = st[1] if st is not None else None
                else:
                    v = last
                if v is not None:
                    out.append((ts, v))
        elif res == "bars":
            rows = self._bar_rows(ticker)
            for row, (op, stale) in zip(rows, bar_flags(rows)):
                if open_only and (not op or stale):
                    continue
                ts, mid, ref = row[0], row[1], row[2]
                v = {"mid": mid, "ref": ref, "basis": ((mid - ref) / ref) if (mid and ref) else None,
                     "spread": row[3] if len(row) > 3 else None, "open": op, "stale": stale}.get(field, mid)
                if v is not None:
                    out.append((ts, v))
        elif res == "hourly":
            # candle row = [ts, open, high, low, close, vol]; ts is the period END. field: 'mid' (the close, also
            # the fallback for any other name), 'high', 'low', 'open'.
            col = {"open": 1, "high": 2, "low": 3}.get(field, 4)
            last = 0
            for row in self._candle_rows(ticker):
                if row[4] is None:                                # a candle without a close is skipped, as before
                    continue
                last = row[0]
                if row[col] is not None:
                    out.append((row[0], row[col]))
            rows = self._bar_rows(ticker)      # stitch the engine's own bars after the candles
            for row, (op, stale) in zip(rows, bar_flags(rows)):
                if row[0] > last + 3500 and row[1] is not None and int(row[0]) % 3600 == 0:
                    if open_only and (not op or stale):
                        continue
                    mid, ref = row[1], row[2]
                    if field == "high":                           # one 30-min snapshot, not an hour's range:
                        v = max(mid, ref) if ref is not None else mid      # the best available bound
                    elif field == "low":
                        v = min(mid, ref) if ref is not None else mid
                    else:                                         # 'mid' and 'open': the bar's mid
                        v = mid
                    out.append((row[0], v))
        return out[-n:] if n else out
