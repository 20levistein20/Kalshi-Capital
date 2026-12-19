"""Perp price history kept by the engine (the ledger's own record of what the perps quoted).

  meta/perp_tape.json   every tick: [ts, bid, ask, last, ref] per perp, last perps.tape_hours (24 h)
  meta/perp_bars.json   one bar per perps.bar_minutes (30 min): [ts, mid, ref, spread], last perps.bar_days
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


class PerpHistory:
    """History accessor behind ctx.perp_hist."""

    def __init__(self, tape, bars, candles=None):
        self.tape = tape or {}
        self.bars = bars or {}
        self.candles = (candles or {}).get("candles") or {}

    def series(self, ticker, field="mid", res="tape", n=None):
        out = []
        if res == "tape":
            for ts, b, a, last, ref in self.tape.get(ticker, []):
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
                else:
                    v = last
                if v is not None:
                    out.append((ts, v))
        elif res == "bars":
            for row in self.bars.get(ticker, []):
                ts, mid, ref = row[0], row[1], row[2]
                v = {"mid": mid, "ref": ref, "basis": ((mid - ref) / ref) if (mid and ref) else None,
                     "spread": row[3] if len(row) > 3 else None}.get(field, mid)
                if v is not None:
                    out.append((ts, v))
        elif res == "hourly":
            for row in self.candles.get(ticker, []):
                if row[4] is not None:
                    out.append((row[0], row[4]))
            last = out[-1][0] if out else 0
            for row in self.bars.get(ticker, []):      # stitch the engine's own bars after the candles
                if row[0] > last + 3500 and row[1] is not None and int(row[0]) % 3600 == 0:
                    out.append((row[0], row[1]))
        return out[-n:] if n else out
