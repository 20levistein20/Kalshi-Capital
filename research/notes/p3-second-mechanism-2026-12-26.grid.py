#!/usr/bin/env python3 -I
"""Part 1a of p3-second-mechanism-2026-12-26.prereg.txt: the KXNATGASW grid, 6 bands x 2 sides x 4 windows = 48 looks.
Imports scripts/cell.py's collect / events_of / pooled (read only). Run from repo root: python3 -I research/notes/...grid.py"""
import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from scipy import stats as sps
import cell
from engine import panel

DATA = str(ROOT / "data")
SERIES = sys.argv[1] if len(sys.argv) > 1 else "KXNATGASW"
BANDS = [(0, 10), (10, 25), (25, 50), (50, 75), (75, 90), (90, 100)]
WINDOWS = {"0.5-1.5": (0.5, 1.5), "2.5-3.5": (2.5, 3.5), "5.5-6.5": (5.5, 6.5), "23.5-24.5": (23.5, 24.5)}
res = cell.binary(panel.outcomes(DATA))
hist = cell.collect(panel.history_frames(DATA), res, [SERIES], WINDOWS)
rec = cell.collect(panel.frames(DATA), res, [SERIES], WINDOWS)
print(f"series {SERIES}; history events with a frame per window: " + ", ".join(f"{w} {len(hist[w])}" for w in WINDOWS))
print(f"recorded events with a frame per window (settled only): " + ", ".join(f"{w} {len(rec[w])}" for w in WINDOWS))
K = len(BANDS) * 2 * len(WINDOWS)
print(f"looks in this grid: {K}")
rows = []
for w in WINDOWS:
    for lo, hi in BANDS:
        for side in ("yes", "no"):
            ev = cell.events_of(hist[w], (lo, hi), side, 5.0)
            mi = cell.events_of(hist[w], (lo, hi), side, 5.0, mirror=True)
            p, m = cell.pooled(ev), cell.pooled(mi)
            rows.append((w, lo, hi, side, p, m))
print(f"{'window':>9} {'band':>7} {'side':>4} | {'days':>4} {'net/day':>8} {'t':>6} {'lost':>4} {'worst':>8} {'h1':>7} {'h2':>7} | mirror: {'days':>4} {'net':>8} {'t':>6} {'lost':>4}")
def f(x, fmt="{:+.2f}"):
    return "   n/a" if x is None else fmt.format(x)
for w, lo, hi, side, p, m in rows:
    print(f"{w:>9} {lo:>3}-{hi:<3} {side:>4} | {p['n']:>4} {f(p['mean']):>8} {f(p['t']):>6} {p['lost']:>4} {f(p['worst'],'{:+.1f}'):>8} {f(p['h1']):>7} {f(p['h2']):>7} | {m['n']:>4} {f(m['mean']):>8} {f(m['t']):>6} {m['lost']:>4}")
n_days = max((r[4]['n'] for r in rows), default=0)
df = max(n_days - 1, 1)
bar = sps.t.ppf(1 - 0.05 / K / 2, df)
print(f"max days in any cell {n_days}; Bonferroni two-sided t bar at 0.05/{K}, df {df}: {bar:.2f}")
best = sorted([r for r in rows if r[4]['t'] is not None], key=lambda r: -r[4]['t'])[:5]
print("top 5 by t:", [(r[0], f"{r[1]}-{r[2]}", r[3], round(r[4]['mean'], 2), round(r[4]['t'], 2), r[4]['n'], r[4]['lost']) for r in best])
print("cells with >= 20 days:", sum(1 for r in rows if r[4]['n'] >= 20))
