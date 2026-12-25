"""Perp price history kept by the engine (the ledger's own record of what the perps quoted).

  meta/perp_tape.json   every tick: [ts, bid, ask, last, ref] per perp, last perps.tape_hours (24 h)
  meta/perp_bars.json   one bar per perps.bar_minutes (30 min): [ts, mid, ref, spread, open], last perps.bar_days
                        (ts = slot start; the value is the last tick of the slot, so it is known at the slot's end)
  cache/perp_candles.json  hourly candlesticks from Kalshi, refreshed daily (backfill for models)

Strategies read it through ctx.perp_hist(ticker, ...). Only the engine writes these files.
"""
from __future__ import annotations

import time

from .store import read_json, write_json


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


def backfill(data, cfg, now, http):
    """Hourly candles for every configured perp, refreshed once a day (cache/perp_candles.json)."""
    from .adapters import perps as perps_mod
    pc = cfg.get("perps") or {}
    path = data / "cache" / "perp_candles.json"
    c = read_json(path, {}) or {}
    if now - c.get("ts", 0) < float(pc.get("candles_every_s", 86400)):
        return c
    out = {"ts": now, "candles": {}, "err": {}}
    days = float(pc.get("candle_days", 30))
    for t in pc.get("tickers") or {}:
        try:
            out["candles"][t] = perps_mod.fetch_candles(cfg, t, now - days * 86400, now, 60, http)
        except Exception as e:      # backfill is a nicety; never costs a tick
            out["err"][t] = f"{type(e).__name__}: {e}"[:120]
        time.sleep(0.05)
    if not out["candles"] and c.get("candles"):      # keep yesterday's on a failed refresh
        out["candles"] = c["candles"]
    write_json(path, out)
    return out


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


class PerpHistory:
    """History accessor behind ctx.perp_hist.

    now (optional): the frame time. When given, nothing stamped after it is ever returned (tape rows are stamped
    round(now), so they are cut at round(now); candles are cut at ts <= now: a candle's ts is its period END,
    verified against the engine's own bars). The runner always passes it, so a replay frame cannot see ahead
    even if its data directory was seeded with a longer history. Without it (tests, offline analysis) no cut.
    """

    def __init__(self, tape, bars, candles=None, now=None, bar_s=1800.0):
        self.bar_s = float(bar_s or 1800.0)             # perps.bar_minutes * 60: the slot width of the bars
        self.tape = tape or {}
        self.bars = bars or {}
        self.candles = (candles or {}).get("candles") or {}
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
