#!/usr/bin/env python3
"""How much does each perp move in each clock hour (New York time), against its average hour?

Fable improvement run 2027-01-01 18:45Z. Read-only: engine.panel.perp_candles (hourly, period END stamped), weekdays
only. Prints, per perp, the root mean square of the hourly log return (close / open) and, for each New York hour
from 09 to 17 (the hour that STARTS then), the ratio of that hour's rms to the all-hours rms. No outcome, no ladder,
no hold-out: the perps have no vault. Run: python3 research/notes/code/fable_last_hour_vol.py
"""
import collections
import datetime
import math
import pathlib
import sys
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

ET = ZoneInfo("America/New_York")


def rms(v):
    return math.sqrt(sum(x * x for x in v) / len(v)) if v else float("nan")


def main():
    pc = panel.perp_candles(ROOT / "data")
    for tk in sorted(pc):
        by = collections.defaultdict(list)
        for r in pc[tk]:
            ts, o, c = r[0], r[1], r[4]
            if not o or not c or o <= 0 or c <= 0:
                continue
            d = datetime.datetime.fromtimestamp(ts - 1, ET)          # the hour the candle covers
            if d.weekday() < 5:
                by[d.hour].append(math.log(c / o))
        allr = [x for v in by.values() for x in v]
        if len(allr) < 200:
            print(f"{tk}: {len(allr)} weekday hours, too few")
            continue
        base = rms(allr)
        print(f"{tk}: {len(allr)} weekday hours, rms {base * 100:.3f}% | "
              + " ".join(f"{h:02d}:{rms(by[h]) / base:.2f}({len(by[h])})" for h in range(9, 18) if by[h]))


if __name__ == "__main__":
    main()
