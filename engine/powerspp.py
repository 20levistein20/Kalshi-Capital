"""ERCOT real-time settlement point prices, filed for good (ops/requests/P7-power-mtd-capture.md).

Why. KXERCOTHOUM / NORTHM / WESTM (and the other monthly power ladders) settle on the all-hours real-time AVERAGE of the
whole month (ERCOT NP6-905-CD, 15-minute SPP). By day 24 about 77% of the number is already published, so a rung is
partly a known quantity, and no desk could price one because the sandbox had no month-to-date series. ERCOT's public
display page lists ONE operating day, so the month is lost unless somebody reads it every day and keeps the rows.

What it does, on a slow live tick at most every `every_s` (public GETs only, keyless, nothing signed):
  1. reads the live page `https://www.ercot.com/content/cdr/html/real_time_spp` and files every interval row;
  2. back-fills up to `max_backfill` finished operating days a tick, newest first, from the dated pages
     `.../html/<YYYYMMDD>_real_time_spp.html` (the same table for one finished day, 96 rows), going back `backfill_days`
     days; a page that fails is retried after `retry_s`, at most `max_tries` times; a day with fewer than `min_rows` rows
     is read again later.
The table is read by its header names (Oper Day, Interval Ending, HB_*, LZ_*); a page whose rows do not line up with its
header is refused whole (nothing wrong is ever filed) and counted in stats.

File `meta/power_spp.json` (never pruned, written only when something changed):
  {"v": 1, "tz": "America/Chicago", "cols": ["HB_BUSAVG", ...],
   "days": {"2026-12-27": {"0015": [price per col, null where blank], ..., "2400": [...]}}, "fetched": ts}
Operating day and interval-ending time are Central Prevailing Time as ERCOT prints them; "2400" is the last interval of its
operating day (it ends at the next midnight). On a clock-change day a repeated interval carries a "D" suffix when the page
has a DST column. A later read of the same (day, interval) replaces the earlier one (ERCOT may revise); `stats` counts them.
State (tries, last live page time) is in `cache/power_spp_state.json`. Read with `mtd(data, col, year, month)`.

Nothing here can cost a tick: the runner wraps `step`. Replays, tests, the drill and backtests never reach it.
"""
from __future__ import annotations

import re
import time
from datetime import datetime, timedelta
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

from .http import HttpError
from .store import read_json, write_json

TZ = ZoneInfo("America/Chicago")
DEFAULTS = {
    "enabled": True,
    "live_url": "https://www.ercot.com/content/cdr/html/real_time_spp",
    "dated_url": "https://www.ercot.com/content/cdr/html/{ymd}_real_time_spp.html",
    "every_s": 1800, "max_backfill": 4, "backfill_days": 70, "min_rows": 92, "retry_s": 21600, "max_tries": 4,
    "cols_prefix": ["HB_"],                      # hubs only; add "LZ_" to file the load zones too
    "budget_s": 20.0, "timeout_s": 8.0,
    "sane_abs": 20000.0,                         # $/MWh: the system-wide offer cap is $5,000; anything beyond is a parse error
}
DAY_RE = re.compile(r"^\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*$")
INT_RE = re.compile(r"^\s*(\d{4})\s*$")


class Shape(Exception):
    """A page whose table is not in the layout this module knows."""


class _Table(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.heads, self.rows, self._row, self._cell, self._in = [], [], None, None, None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("th", "td"):
            self._cell, self._in = [], tag

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("th", "td") and self._cell is not None:
            txt = " ".join("".join(self._cell).split())
            if tag == "th":
                self.heads.append(txt)
            elif self._row is not None:
                self._row.append(txt)
            self._cell, self._in = None, None
        elif tag == "tr":
            if self._row:
                self.rows.append(self._row)
            self._row = None


def _num(x, sane):
    x = (x or "").replace(",", "").replace("$", "").strip()
    if x in ("", "-", "--", "N/A", "n/a", "NA"):
        return None
    v = float(x)
    if abs(v) > sane:
        raise Shape(f"price {v} outside +-{sane}")
    return v


def parse_page(html, prefixes=("HB_",), sane=20000.0):
    """-> (cols, rows, updated): cols the kept column names; rows [(day 'YYYY-MM-DD', interval 'HHMM[D]', [values per col])];
    updated the page's 'Last Updated' text or None. Raises Shape when the table does not line up."""
    t = _Table()
    t.feed(html)
    heads = t.heads
    if not heads:                                  # a header written with td cells
        heads = next((r for r in t.rows if r and r[0].lower().startswith("oper")), [])
    if len(heads) < 3 or not heads[0].lower().startswith("oper"):
        raise Shape(f"no 'Oper Day' header (got {heads[:3]})")
    dst = next((i for i, h in enumerate(heads) if "dst" in h.lower()), None)
    keep = [i for i, h in enumerate(heads) if any(h.startswith(p) for p in prefixes)]
    if not keep:
        raise Shape("no hub columns in the header")
    rows = []
    for r in t.rows:
        if len(r) < 2 or not DAY_RE.match(r[0]) or not INT_RE.match(r[1]):
            continue
        if len(r) != len(heads):
            raise Shape(f"row of {len(r)} cells under {len(heads)} headers ({r[:2]})")
        m = DAY_RE.match(r[0])
        mo, d, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            datetime(y, mo, d)
        except ValueError:
            raise Shape(f"bad date {r[0]}")
        iv = INT_RE.match(r[1]).group(1)
        hh, mm = int(iv[:2]), int(iv[2:])
        if not ((hh <= 23 and mm in (0, 15, 30, 45)) or (hh == 24 and mm == 0)):
            raise Shape(f"bad interval {iv}")
        if dst is not None and r[dst].strip().upper() in ("Y", "YES", "TRUE", "1"):
            iv += "D"
        try:
            vals = [_num(r[i], sane) for i in keep]
        except ValueError:
            raise Shape(f"non-numeric price in row {r[:2]}")
        rows.append((f"{y:04d}-{mo:02d}-{d:02d}", iv, vals))
    if not rows:
        raise Shape("no data rows")
    m = re.search(r"Last Updated:?\s*([A-Za-z]{3,9} \d{1,2}, \d{4} \d{1,2}:\d{2})", html)
    return [heads[i] for i in keep], rows, (m.group(1) if m else None)


def _merge(doc, cols, rows):
    """File rows into doc in place, in the file's own column order (a new column is appended, older rows get null)."""
    for c in cols:
        if c not in doc["cols"]:
            doc["cols"].append(c)
            for day in doc["days"].values():
                for v in day.values():
                    v.append(None)
    idx = [doc["cols"].index(c) for c in cols]
    new = rev = 0
    for day, iv, vals in rows:
        full = [None] * len(doc["cols"])
        for i, v in zip(idx, vals):
            full[i] = v
        slot = doc["days"].setdefault(day, {})
        old = slot.get(iv)
        if old is None:
            new += 1
        elif old != full:
            rev += 1
        slot[iv] = full
    return new, rev


def _today_cpt(now):
    return datetime.fromtimestamp(now, TZ).date()


def step(cfg, data, now, http, is_slow=True):
    """One tick of filing. `http(url, text=True, timeout=, retries=)` returns the page text. Returns a stats dict for health.json."""
    c = dict(DEFAULTS)
    c.update(cfg.get("powerspp") or {})
    st_path = data / "cache" / "power_spp_state.json"
    state = read_json(st_path, {}) or {}
    stats = {"enabled": bool(c["enabled"])}
    if not c["enabled"] or not is_slow:
        return stats
    if now - state.get("ts", 0) < c["every_s"] - 5:
        stats["skipped"] = "every_s"
        return stats
    path = data / "meta" / "power_spp.json"
    doc = read_json(path, None) or {"v": 1, "tz": "America/Chicago", "cols": [], "days": {}}
    tries = state.setdefault("tries", {})
    new = rev = pages = errs = 0
    last_err = None

    def pull(url, key):
        nonlocal new, rev, pages, errs, last_err
        try:
            html = http(url, text=True, timeout=c["timeout_s"], retries=1)
            cols, rows, upd = parse_page(html, tuple(c["cols_prefix"]), c["sane_abs"])
        except (HttpError, Shape, ValueError) as e:
            errs += 1
            last_err = f"{type(e).__name__}: {e}"[:160]
            return None
        n, r = _merge(doc, cols, rows)
        new, rev, pages = new + n, rev + r, pages + 1
        return upd

    upd = pull(c["live_url"], "live")
    if upd:
        state["live_updated"] = upd
    # back-fill finished days, newest first
    today = _today_cpt(now)
    todo = []
    for k in range(1, int(c["backfill_days"]) + 1):
        d = today - timedelta(days=k)
        key = d.isoformat()
        if len(doc["days"].get(key, {})) >= c["min_rows"]:
            continue
        tr = tries.get(key) or [0, 0]
        if tr[0] >= c["max_tries"] or now - tr[1] < c["retry_s"]:
            continue
        todo.append(d)
    t0 = time.time()
    for d in todo[: int(c["max_backfill"])]:
        if time.time() - t0 > c["budget_s"]:
            break
        key = d.isoformat()
        tr = tries.setdefault(key, [0, 0])
        tr[0], tr[1] = tr[0] + 1, now
        pull(c["dated_url"].format(ymd=d.strftime("%Y%m%d")), key)
        if len(doc["days"].get(key, {})) >= c["min_rows"]:
            tries.pop(key, None)
    state["ts"] = now
    if new or rev:
        doc["fetched"] = now
        write_json(path, doc)
    write_json(st_path, state)
    stats.update({"pages": pages, "errors": errs, "new": new, "revised": rev, "days": len(doc["days"]),
                  "pending_days": max(0, len(todo) - int(c["max_backfill"])), "live_updated": state.get("live_updated")})
    if last_err:
        stats["last_err"] = last_err
    return stats


def interval_end_utc(day, iv):
    """UTC epoch seconds of an interval's end (CPT clock; '2400' is the next midnight). A 'D' interval is the second pass."""
    d = datetime.strptime(day, "%Y-%m-%d")
    hh, mm = int(iv[:2]), int(iv[2:4])
    local = d + timedelta(hours=hh, minutes=mm)
    return local.replace(tzinfo=TZ, fold=1 if iv.endswith("D") else 0).timestamp()


def mtd(data_or_doc, col, year, month):
    """Month-to-date of one column: {"n": intervals filed, "mean": mean $/MWh or None, "days": days with any row,
    "first": first day, "last": last day, "complete_days": days with >= 92 intervals}. Intervals with a null price are not counted."""
    doc = data_or_doc if isinstance(data_or_doc, dict) else (read_json(data_or_doc / "meta" / "power_spp.json", {}) or {})
    cols = doc.get("cols") or []
    if col not in cols:
        return {"n": 0, "mean": None, "days": 0, "first": None, "last": None, "complete_days": 0}
    i = cols.index(col)
    pre = f"{year:04d}-{month:02d}-"
    vals, days, full = [], [], 0
    for day in sorted(k for k in (doc.get("days") or {}) if k.startswith(pre)):
        v = [r[i] for r in doc["days"][day].values() if r[i] is not None]
        if v:
            vals += v
            days.append(day)
            full += len(doc["days"][day]) >= 92
    return {"n": len(vals), "mean": (sum(vals) / len(vals)) if vals else None, "days": len(days),
            "first": days[0] if days else None, "last": days[-1] if days else None, "complete_days": full}
