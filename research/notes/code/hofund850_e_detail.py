#!/usr/bin/env python3
"""HOFUND-850 candidate (e) in detail: KXAAAGASD YES 90-98c three hours out, against the other eight dailies and
the halves, in sample only (default readers; no hold-out). Run: python3 -I research/notes/code/hofund850_e_detail.py
"""
import pathlib
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import cell                      # noqa: E402
from engine import panel         # noqa: E402

DATA = str(ROOT / "data")
DAILIES = ["KXAAAGASD", "KXBRENTD", "KXCOPPERD", "KXDIESELD", "KXGOLDD", "KXNATGASD", "KXSILVERD", "KXTTFD", "KXWTI"]
results = cell.binary(panel.outcomes(DATA))
got = cell.collect(panel.history_frames(DATA), results, DAILIES, {"h3": (2.5, 3.5), "h1": (0.5, 1.5)})


def row(label, series, band, side, w):
    ev = [e for e in cell.events_of(got[w], band, side, 5.0) if e["series"] in series]
    d = [v for _, v in cell.by_day(ev)]
    s = cell.stats(d)
    if s["n"] < 3 or s["t"] is None:
        print(f"  {label}: n={s['n']} (no t)")
        return
    h1, h2 = cell.halves(d)
    print(f"  {label}: n={s['n']} mean={s['mean']:+.2f}c t={s['t']:.2f} lost={s['lost']} worst={s['worst']:+.1f} halves={h1:+.2f}/{h2:+.2f}"
          f"  mean YES mid {statistics.fmean([e['mid'] for e in ev]):.1f}c, hit {statistics.fmean([e['hit'] for e in ev]):.3f}")


print("YES 90-98c, 3h (2.5-3.5h), each daily alone:")
for s in DAILIES:
    row(s, [s], (90, 98), "yes", "h3")
print("YES 90-98c, 3h, the nine pooled / without KXAAAGASD:")
row("DAILY", DAILIES, (90, 98), "yes", "h3")
row("DAILY ex KXAAAGASD", [s for s in DAILIES if s != "KXAAAGASD"], (90, 98), "yes", "h3")
print("YES 90-98c, 1h, each daily alone (same rungs an hour later):")
for s in ("KXAAAGASD", "KXDIESELD"):
    row(s, [s], (90, 98), "yes", "h1")
print("KXAAAGASD YES band split at 3h:")
for b in ((90, 94), (94, 98), (85, 90), (75, 90)):
    row(f"band {b}", ["KXAAAGASD"], b, "yes", "h3")
