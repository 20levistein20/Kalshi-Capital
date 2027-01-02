#!/usr/bin/env python3
"""HOFUND-850 candidate (f) in detail, in sample only (default readers; no hold-out): the quote taken, rung hits by month,
overlap with HO-FUND-003's cell, fee by lot size. Run: python3 -I research/notes/code/hofund850_f_detail.py"""
import math, pathlib, statistics, sys, time
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import cell                      # noqa: E402
from engine import panel         # noqa: E402
from engine.fees import kalshi_fee   # noqa: E402
DATA = str(ROOT / "data")
D = ["KXAAAGASD", "KXBRENTD", "KXCOPPERD", "KXDIESELD", "KXGOLDD", "KXNATGASD", "KXSILVERD", "KXTTFD", "KXWTI"]
M = ["KXCOPPERD", "KXSILVERD", "KXGOLDD"]
results = cell.binary(panel.outcomes(DATA))
got = cell.collect(panel.history_frames(DATA), results, D, {"f9": (8.5, 9.5), "f003": (0.0, 2.0)})
ev9 = [e for e in cell.events_of(got["f9"], (2, 10), "no", 5.0) if e["series"] in M]
d9 = dict(cell.by_day(ev9))
# rung level facts at the 9h frame
rows = []
for (s, ev), rec in got["f9"].items():
    if s not in M:
        continue
    for r in rec["rows"]:
        mid = (r["yb"] + r["ya"]) * 50.0
        if 2 <= mid < 10 and round((r["ya"] - r["yb"]) * 100, 6) <= 5.0 + 1e-9:
            rows.append((s, rec["close"], r))
n = len(rows)
hits = [x for x in rows if x[2]["pay"] >= 0.5]
print(f"rungs in the cell: {n}; YES hit (NO loses): {len(hits)} = {100 * len(hits) / n:.2f}% of rungs; mean YES mid {statistics.fmean([(r['yb'] + r['ya']) * 50 for _, _, r in rows]):.2f}c, mean YES bid {statistics.fmean([r['yb'] * 100 for _, _, r in rows]):.2f}c, mean YES ask {statistics.fmean([r['ya'] * 100 for _, _, r in rows]):.2f}c")
print(f"mean NO price paid {statistics.fmean([100 - r['yb'] * 100 for _, _, r in rows]):.2f}c; mean fee per contract on a 100 lot {statistics.fmean([kalshi_fee(1 - r['yb'], 100) for _, _, r in rows]):.3f}c")
print("rung hits by series and month (hits/rungs):")
tab = {}
for s, c, r in rows:
    k = (s, time.strftime("%Y-%m", time.gmtime(c)))
    a = tab.setdefault(k, [0, 0]); a[1] += 1; a[0] += int(r["pay"] >= 0.5)
for k in sorted(tab):
    print("  ", k, f"{tab[k][0]}/{tab[k][1]}")
print("hit rungs: ", [(s, time.strftime('%Y-%m-%d', time.gmtime(c)), round(r['yb'] * 100, 1), round(r['ya'] * 100, 1)) for s, c, r in hits])
ev3 = [e for e in cell.events_of(got["f003"], (0, 10), "no", 5.0) if e["series"] in D]
d3 = dict(cell.by_day(ev3))
d3m = dict(cell.by_day([e for e in ev3 if e["series"] in M]))
def corr(a, b):
    days = sorted(set(a) & set(b)); x, y = [a[d] for d in days], [b[d] for d in days]
    mx, my = statistics.fmean(x), statistics.fmean(y)
    return len(days), sum((i - mx) * (j - my) for i, j in zip(x, y)) / math.sqrt(sum((i - mx) ** 2 for i in x) * sum((j - my) ** 2 for j in y))
print("corr of day nets, 9h metals cell vs HO-FUND-003 cell in sample (nine dailies):", corr(d9, d3), "; vs 003 on the three metals only:", corr(d9, d3m))
print("fee cents per contract by lot, NO at 97.5c:", {q: round(kalshi_fee(0.975, q) * 100 / q, 3) for q in (1, 5, 10, 50, 100, 500)})
