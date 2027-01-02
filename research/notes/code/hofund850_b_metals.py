#!/usr/bin/env python3
"""HOFUND-850 candidate (b) widened: NO 2-10c at 6-24 h on the three metals dailies and the others, in sample only
(default readers; no hold-out). Run: python3 -I research/notes/code/hofund850_b_metals.py"""
import pathlib, statistics, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import cell                      # noqa: E402
from engine import panel         # noqa: E402
DATA = str(ROOT / "data")
D = ["KXAAAGASD", "KXBRENTD", "KXCOPPERD", "KXDIESELD", "KXGOLDD", "KXNATGASD", "KXSILVERD", "KXTTFD", "KXWTI"]
HS = (6, 9, 11, 12, 13, 15, 18, 24)
results = cell.binary(panel.outcomes(DATA))
got = cell.collect(panel.history_frames(DATA), results, D, {f"h{h}": (h - 0.5, h + 0.5) for h in HS})
def line(label, series, h):
    ev = [e for e in cell.events_of(got[f"h{h}"], (2, 10), "no", 5.0) if e["series"] in series]
    d = [v for _, v in cell.by_day(ev)]; s = cell.stats(d)
    if s["n"] < 3 or s["t"] is None:
        return f"{label:>22} {h:>2}h n={s['n']} no t"
    a, b = cell.halves(d)
    return f"{label:>22} {h:>2}h n={s['n']:>3} mean={s['mean']:+.2f}c t={s['t']:.2f} lost={s['lost']} worst={s['worst']:+.1f} halves={a:+.2f}/{b:+.2f}"
for label, ser in (("KXCOPPERD", ["KXCOPPERD"]), ("KXSILVERD", ["KXSILVERD"]), ("KXGOLDD", ["KXGOLDD"]),
                   ("copper+silver+gold", ["KXCOPPERD", "KXSILVERD", "KXGOLDD"]), ("copper+silver", ["KXCOPPERD", "KXSILVERD"]),
                   ("the other six", [s for s in D if s not in ("KXCOPPERD", "KXSILVERD", "KXGOLDD")]), ("DAILY nine", D)):
    for h in HS:
        print(line(label, ser, h))
    print()
