#!/usr/bin/env python3
"""CRACK-850 part B: does the AAA/diesel last-hour width compression scale with the RETAIL vol that is left?
Read-only, default (hold-out excluded) readers.  Run: python3 -I research/notes/code/crack850_scaling.py

Primary (one pre-declared statistic): Spearman rho between R (rms of the last 10 day-to-day changes of the series' own
prints that were posted before the entry quote, cents) and |z|, z = (print - C) / sig, C and sig the ladder's 50% crossing
and (K20-K80)/1.683 at the newest frame 0.5-1.5 h before the close; pooled over the two ladders, ranks taken within
series; p by a 20,000-draw permutation of R across events of the SAME series within month blocks (seed 5).
Secondary (stated, counted): rho(sig, |z|); mean z^2 for R below / above the series median; the band cell's net by R half.
"""
import math
import random
import statistics
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import crack850_lib as L  # noqa: E402
from engine import panel  # noqa: E402

ev = L.collect_events()
prints = panel.prints(L.DATA)
NLOOK = 0


def rank(v):
    o = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
            j += 1
        for k in range(i, j + 1):
            r[o[k]] = (i + j) / 2.0 + 1
        i = j + 1
    return r


def spearman(a, b):
    ra, rb = rank(a), rank(b)
    ma, mb = statistics.fmean(ra), statistics.fmean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = math.sqrt(sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb))
    return num / den if den else float("nan")


rows = []
for s in L.SERIES:
    ser = sorted([(p["close"], p["v"], p["ts"]) for k, p in prints.items() if p.get("series") == s and p.get("v")])
    for (ss, evn), e in ev.items():
        if ss != s or e["C"] is None or e["sig"] is None or e["print"] is None or e["sig"] <= 0:
            continue
        prev = [(c, v) for c, v, t in ser if t < e["ts"] and c < e["close"]]
        if len(prev) < 11:
            continue
        ch = [(prev[i][1] - prev[i - 1][1]) * 100 for i in range(len(prev) - 10, len(prev))]
        R = math.sqrt(sum(x * x for x in ch) / len(ch))
        z = (e["print"] - e["C"]) / e["sig"]
        rows.append({"s": s, "day": e["day"], "R": R, "z": z, "sig": e["sig"] * 100, "src": e["src"], "band": e["band"],
                     "err": (e["print"] - e["C"]) * 100})
print(f"events with C, sig, print and 10 prior prints: {len(rows)} "
      f"(KXAAAGASD {sum(r['s']=='KXAAAGASD' for r in rows)}, KXDIESELD {sum(r['s']=='KXDIESELD' for r in rows)}; "
      f"recorded {sum(r['src']=='rec' for r in rows)})")
print(f"days {len({r['day'] for r in rows})}; sd z {statistics.pstdev([r['z'] for r in rows]):.2f}, mean z {statistics.fmean([r['z'] for r in rows]):+.2f}, "
      f"mean z^2 {statistics.fmean([r['z']**2 for r in rows]):.3f} (1.00 = calibrated), mean sig {statistics.fmean([r['sig'] for r in rows]):.2f}c, "
      f"mean |print-C| {statistics.fmean([abs(r['err']) for r in rows]):.2f}c")


def within_series_pct(rows, key):
    out = {}
    for s in L.SERIES:
        idx = [i for i, r in enumerate(rows) if r["s"] == s]
        rk = rank([rows[i][key] for i in idx])
        for i, q in zip(idx, rk):
            out[i] = q / (len(idx) + 1)
    return [out[i] for i in range(len(rows))]


pR = within_series_pct(rows, "R")
absz = [abs(r["z"]) for r in rows]
obs = spearman(pR, absz)
print(f"PRIMARY rho(R pct, |z|) = {obs:+.3f}")
rng = random.Random(5)
months = {}
for i, r in enumerate(rows):
    months.setdefault((r["s"], r["day"][:7]), []).append(i)
ge = 0
N = 20000
for _ in range(N):
    perm = pR[:]
    for idx in months.values():
        vals = [pR[i] for i in idx]
        rng.shuffle(vals)
        for i, v in zip(idx, vals):
            perm[i] = v
    if spearman(perm, absz) <= obs:      # one-sided toward NEGATIVE: high retail vol -> smaller |z| (more compression)
        ge += 1
print(f"  one-sided permutation p(rho <= obs) = {(ge + 1) / (N + 1):.4f}; (rho >= obs) would be {(N - ge + 1) / (N + 1):.4f}")
# secondary
print(f"SECONDARY rho(sig, |z|) = {spearman(within_series_pct(rows,'sig'), absz):+.3f}")
for s in L.SERIES:
    sub = [r for r in rows if r["s"] == s]
    med = statistics.median(r["R"] for r in sub)
    lo = [r["z"] ** 2 for r in sub if r["R"] <= med]
    hi = [r["z"] ** 2 for r in sub if r["R"] > med]
    print(f"  {s}: R median {med:.2f}c; mean z^2 low-R {statistics.fmean(lo):.3f} (n {len(lo)}), high-R {statistics.fmean(hi):.3f} (n {len(hi)})")
# the band cell net by R half, pooled by close day
import cell  # noqa: E402
halves = {"low": [], "high": []}
meds = {s: statistics.median(r["R"] for r in rows if r["s"] == s) for s in L.SERIES}
for r in rows:
    if r["band"]:
        halves["low" if r["R"] <= meds[r["s"]] else "high"].append((r["day"], statistics.fmean(b["net"] for b in r["band"])))
for k, v in halves.items():
    d = {}
    for day, n in v:
        d.setdefault(day, []).append(n)
    days = [statistics.fmean(x) for x in d.values()]
    print(f"  band cell by R half {k}: {len(days)} close days, mean {statistics.fmean(days) if days else float('nan'):+.2f}c, "
          f"losing {sum(x < 0 for x in days)}")
