"""How often does the Brent shoulder cell (KXBRENTD NO, YES mid 10-25c, 0.5-1.5 h to the close, spread <= 5c) have a rung at all?

In-sample only (engine.panel defaults: history frames closing on or after 2026-08-22 plus recorded frames; the hold-out is
never opened). Reuses scripts/cell.py's collect/events_of so 'a rung in the cell' means exactly what the cell tool means.
For every KXBRENTD event with a result it reports whether the newest frame inside the window held a rung in the band,
by month, and the rung count and ladder spacing of the events that had none. Read-only. Run from the repo root:
  PYTHONPATH=scripts:. python3 research/notes/code/p1_brentd_cell_density_2026-12-31.py
"""
import collections
import statistics
import sys
import time

sys.path.insert(0, "scripts")
sys.path.insert(0, ".")
import cell  # noqa: E402
from _common import DATA  # noqa: E402
from engine import panel  # noqa: E402

S = "KXBRENTD"
WIN = {"w": (0.5, 1.5)}
results = cell.binary(panel.outcomes(DATA))
hist = cell.collect(panel.history_frames(DATA), results, [S], WIN)["w"]
rec = cell.collect(panel.frames(DATA), results, [S], WIN)["w"]


def month(ts):
    return time.strftime("%Y-%m", time.gmtime(ts))


def summarise(name, picked):
    by = collections.defaultdict(lambda: [0, 0, 0, 0])  # events, with a band rung, with a band rung inside spread, rungs in band
    for (s, ev), r in picked.items():
        m = month(r["close"])
        rows = r["rows"]
        band_any = [x for x in rows if 10.0 <= (x["yb"] + x["ya"]) * 50.0 < 25.0]
        band_ok = [x for x in band_any if (x["ya"] - x["yb"]) * 100.0 <= 5.0 + 1e-9]
        by[m][0] += 1
        by[m][1] += bool(band_any)
        by[m][2] += bool(band_ok)
        by[m][3] += len(band_ok)
    print(f"\n{name}: events with a result, with a rung of mid 10-25c, with one at spread <= 5c, rungs in the cell")
    tot = [0, 0, 0, 0]
    for m in sorted(by):
        print(f"  {m}: {by[m][0]:3d} events, {by[m][1]:3d} band, {by[m][2]:3d} cell, {by[m][3]:3d} rungs")
        tot = [a + b for a, b in zip(tot, by[m])]
    print(f"  total: {tot[0]} events, {tot[1]} with band, {tot[2]} with cell rungs, {tot[3]} rungs")


summarise("hourly candle history (hold-out excluded)", hist)
summarise("recorded frames (engine, half-hourly)", rec)

# the newest events: what did the ladder look like in the window?
print("\nnewest recorded events: ladder in the window (YES mids, cents, ascending strike)")
for (s, ev), r in sorted(rec.items(), key=lambda kv: kv[1]["close"])[-8:]:
    mids = sorted(round((x["yb"] + x["ya"]) * 50.0, 1) for x in r["rows"])
    gap = [round(b - a, 1) for a, b in zip(mids, mids[1:])]
    print(f"  {ev} h {((r['close'] - r['ts']) / 3600):.2f}: {len(mids)} rungs, mids {mids[:20]}, max gap {max(gap) if gap else None}")
