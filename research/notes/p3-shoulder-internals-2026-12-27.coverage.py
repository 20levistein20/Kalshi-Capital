#!/usr/bin/env python3
"""Coverage check for p3-shoulder-internals-2026-12-27: which Mon-Thu close days have no KXNATGASD event in the sample, and
does Kalshi's history hold a listed event (static fields only) or a candle on them? Quotes/static fields only; no outcome.

  python3 -I research/notes/p3-shoulder-internals-2026-12-27.coverage.py > research/notes/p3-shoulder-internals-2026-12-27.coverage.out.txt
"""
import calendar
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

D = str(ROOT / "data")
rungs = {}
for mid, ln in panel.history_markets(D).items():
    m = ln["m"]
    if m.get("series") == "KXNATGASD" and m.get("close"):
        day = time.strftime("%Y-%m-%d", time.gmtime(m["close"]))
        rungs.setdefault(day, set()).add(m["event"])
print(f"history_markets (static fields only): KXNATGASD events by close day: {len(rungs)} days, {sum(len(v) for v in rungs.values())} events")
for day in ("2026-09-07", "2026-10-12", "2026-11-11", "2026-11-26", "2026-12-08", "2026-12-18"):
    wd = time.strptime(day, "%Y-%m-%d").tm_wday
    print(f"  {day} weekday {wd}: events listed in history_markets {sorted(rungs.get(day, []))}")
print(f"candle files: {len(panel.history_days(D))} days, last {panel.history_days(D)[-1]}")
wd_count = {}
for day in rungs:
    wd_count[time.strptime(day, '%Y-%m-%d').tm_wday] = wd_count.get(time.strptime(day, '%Y-%m-%d').tm_wday, 0) + 1
print("listed KXNATGASD close days by weekday (0=Mon):", dict(sorted(wd_count.items())))
