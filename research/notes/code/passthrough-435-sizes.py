#!/usr/bin/env python3
"""PASSTHROUGH-435: the displayed size at the quote taken, on the engine's own recorded books (full 30-minute frames merged with the
two-minute near-close frames, panel.frames(fine=True)), via scripts/cell.py entry_times (recorded frames only: it never reads the candle
history, so it does not touch the hold-out). Cell: the wing, NO where YES mid is in the band (size = YES-bid size) / YES at the ask.
python3 -I research/notes/code/passthrough-435-sizes.py
"""
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import cell as C
from engine import panel
D = ROOT / "data"
results = C.binary(panel.outcomes(D))
for series in (["KXDIESELD"], ["KXAAAGASD"], ["KXDIESELD", "KXAAAGASD"]):
    for band, side in (((0, 10), "no"), ((90, 100.0001), "yes")):
        print(f"\n== {'+'.join(series)} {side.upper()} YES-mid {band[0]}-{int(band[1])} (spread <= 5c)")
        print("| minutes before close | close days | net / day | losing days | rungs | mean YES mid | size displayed median | size p10 |\n|---|---|---|---|---|---|---|---|")
        for r in C.entry_times(D, results, series, band, side, 5.0):
            f = lambda x, fmt: "n/a" if x is None else fmt.format(x)
            print(f"| {r['minutes']} | {r['n']} | {f(r['mean'], '{:+.2f}c')} | {r['lost']} | {r['rungs']} | {f(r['mid'], '{:.1f}')} | {f(r['size_median'], '{:.0f}')} | {f(r['size_p10'], '{:.0f}')} |")
