"""How much of each live quant bot's idle clock was spent with the engine down? (read-only, P3 PM 2026-12-13)

fund/referee.py retires a quant bot as idle when `now - (last_fill or born) >= QUANT_IDLE_DAYS * DAY` with no position
and no resting order. That is wall time. A bot cannot fill while the engine is not ticking, so every hour of engine
downtime inside the window counts against it although it had no chance to trade.

Engine-up time is measured from the recorder: every tick writes one step to data/episodes/*/steps.jsonl.gz, so a gap
between consecutive step timestamps > 3 h is an engine outage (normal cadence is ~30 min).

Usage: python3 pods/P3/research/idle_clock_outage.py
"""
import datetime as dt
import glob
import gzip
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from fund import risk as R  # noqa: E402

DAY = 86400.0


def fmt(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%m-%d %H:%MZ")


def main():
    ts = []
    for d in sorted(glob.glob("data/episodes/*/")):
        if not os.path.exists(d + "steps.jsonl.gz"):
            continue
        with gzip.open(d + "steps.jsonl.gz", "rt") as f:
            for line in f:
                ts.append(json.loads(line)["ts"])
    ts.sort()
    now = json.load(open("data/health.json"))["ts"]
    gaps = [(a, b) for a, b in zip(ts, ts[1:]) if b - a > 3 * 3600]
    print(f"recorded ticks {len(ts)}  first {fmt(ts[0])}  last {fmt(ts[-1])}  health ts {fmt(now)}")
    for a, b in gaps:
        print(f"ENGINE GAP {fmt(a)} -> {fmt(b)}  {(b - a) / 3600:.1f} h")
    print(f"\nQUANT_IDLE_DAYS = {R.QUANT_IDLE_DAYS}; quant bots whose idle trigger falls in the next 72 h")
    print(f"{'bot':7s} {'last fill/born':>14s} {'idle trigger':>13s} {'in h':>6s} {'down h in window':>17s} {'up days':>8s} pos ord")
    rows = []
    for p in sorted(glob.glob("data/accounts/*.json")):
        a = json.load(open(p))
        if a.get("species") == "forecaster" or a.get("status") != "active":
            continue
        last = a.get("last_fill") or a["born"]
        trig = max(last, a["born"]) + R.QUANT_IDLE_DAYS * DAY
        if trig - now > 3 * DAY:
            continue
        down = sum(max(0.0, min(b, trig) - max(a0, last)) for a0, b in gaps)
        up_days = (trig - last - down) / DAY
        rows.append((trig, os.path.basename(p)[:-5], last, down, up_days, bool(a.get("pos")), len(a.get("orders") or [])))
    for trig, bid, last, down, up, pos, ords in sorted(rows):
        print(f"{bid:7s} {fmt(last):>14s} {fmt(trig):>13s} {(trig - now) / 3600:6.1f} {down / 3600:17.1f} {up:8.2f} "
              f"{'Y' if pos else '-':>3s} {ords:3d}")


if __name__ == "__main__":
    main()
