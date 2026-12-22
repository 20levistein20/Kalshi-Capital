"""INVENTORY-712 part 3: is the 'seasonal-naive + empirical error pmf' probability map CALIBRATED on the rungs a ladder would list?
Walk-forward, every calendar month 2008-2026 (one release each).  For each target month take the three even-mill strikes
(ladder spacing 2 mills = 0.2 cent, strikes at even mills like 19.4 = 194) bracketing the forecast and compare the model P(value > K)
with the realised outcome.  Error pmf for target year Y = pooled one-step errors of the same model for target years < Y (>=100 obs).
Stdlib; python3 -I.  Also prints the single-print distribution of 'Dec-Nov' for the Dec-specific question.
"""
import csv, math, os, statistics as st
from collections import Counter
HERE = os.path.dirname(os.path.abspath(__file__))
S = {}
for r in csv.reader(l for l in open(os.path.join(HERE, "inventory_2026_12_22b_apu000072610.csv")) if not l.startswith("#")):
    for m in range(12):
        v = r[1 + m].strip(); S[(int(r[0]), m + 1)] = None if v in (".", "") else int(round(float(v) * 1000))
def g(y, m):
    while m < 1: y -= 1; m += 12
    while m > 12: y += 1; m -= 12
    return S.get((y, m))
def seas(y, m, n=10):
    xs = []; yy = y - 1
    while len(xs) < n and yy > 1979:
        a, b = g(yy, m - 1), g(yy, m)
        if a is not None and b is not None: xs.append(b - a)
        yy -= 1
    return st.mean(xs)
def point(y, m):
    a = g(y, m - 1)
    return None if a is None else a + seas(y, m)
# one-step errors for every (y,m)
E = {}
for y in range(1992, 2027):
    for m in range(1, 13):
        p, act = point(y, m), g(y, m)
        if p is not None and act is not None: E[(y, m)] = act - p
def pmf(pt, errs):
    c = Counter(int(math.floor(pt + e + 0.5)) for e in errs); n = len(errs)
    return lambda K: sum(v for k, v in c.items() if k > K) / n
rows = []   # (month, K, P, outcome)
for y in range(2008, 2027):
    errs = [e for (yy, mm), e in E.items() if yy < y]
    if len(errs) < 100: continue
    for m in range(1, 13):
        p, act = point(y, m), g(y, m)
        if p is None or act is None: continue
        P = pmf(p, errs)
        base = 2 * int(round(p / 2.0))
        for K in (base - 2, base, base + 2):
            rows.append((y, m, K, P(K), 1 if act > K else 0))
n = len(rows)
months = len(set((r[0], r[1]) for r in rows))
brier = st.mean((r[3] - r[4]) ** 2 for r in rows)
rate = st.mean(r[4] for r in rows)
brier_clim = st.mean((rate - r[4]) ** 2 for r in rows)
print("rung-forecasts: %d on %d monthly releases (2008-2026, walk-forward)" % (n, months))
print("Brier of model map %.4f ; Brier of constant base rate %.4f (base rate %.3f) ; skill %.3f" % (brier, brier_clim, rate, 1 - brier / brier_clim))
print("\ncalibration (all months):  bin of model P  ->  n, mean P, realised frequency")
bins = [(0, .05), (.05, .2), (.2, .4), (.4, .6), (.6, .8), (.8, .95), (.95, 1.01)]
for lo, hi in bins:
    rr = [r for r in rows if lo <= r[3] < hi]
    if rr: print("  [%.2f,%.2f)  n=%3d  mean P %.3f  realised %.3f" % (lo, hi, len(rr), st.mean(r[3] for r in rr), st.mean(r[4] for r in rr)))
print("\ncalibration, December targets only (n releases = %d):" % len([1 for r in rows if r[1] == 12 and r[2] == 2 * int(round(point(r[0], 12) / 2.0))]))
dec = [r for r in rows if r[1] == 12]
for lo, hi in bins:
    rr = [r for r in dec if lo <= r[3] < hi]
    if rr: print("  [%.2f,%.2f)  n=%3d  mean P %.3f  realised %.3f" % (lo, hi, len(rr), st.mean(r[3] for r in rr), st.mean(r[4] for r in rr)))
print("December rows (year, K, P, outcome):")
for r in dec: print("  ", r[0], r[2], "%.3f" % r[3], r[4])
# the central rung only (the one nearest the point): what a 10c-wide quote at the model mid would have cost / earned
cent = [r for r in rows if r[2] == 2 * int(round(point(r[0], r[1]) / 2.0))]
print("\ncentral-rung only: n=%d, Brier %.4f vs base-rate %.4f; mean P %.3f realised %.3f" % (
    len(cent), st.mean((r[3] - r[4]) ** 2 for r in cent), st.mean((st.mean(r[4] for r in cent) - r[4]) ** 2 for r in cent), st.mean(r[3] for r in cent), st.mean(r[4] for r in cent)))
# Dec 2026 under the walk-forward machinery
errs = [e for (yy, mm), e in E.items() if yy < 2026]
p26 = point(2026, 12); P = pmf(p26, errs)
print("\nDec 2026: point %.2f mills, pooled error pmf n=%d (sd %.2f, 2008-25+earlier)" % (p26, len(errs), st.pstdev(errs)))
for K in (188, 190, 192, 194, 196, 198, 200):
    print("   P(value > %.1fc) = %.3f" % (K / 10, P(K)))
decerrs = [e for (yy, mm), e in E.items() if mm == 12 and yy < 2026 and yy >= 2005]
P2 = pmf(p26, decerrs)
print("Dec-only error pmf (2005-2025, n=%d, sd %.2f):" % (len(decerrs), st.pstdev(decerrs)), {K: round(P2(K), 3) for K in (190, 192, 194, 196, 198)})
# pre-registered pmf of the Dec-2026 print (published value in mills), both error sets
def pm(pt, errs):
    c = Counter(int(math.floor(pt + e + 0.5)) for e in errs); n = len(errs)
    return {k: round(c[k] / n, 3) for k in sorted(c)}
print("\nPRE-REGISTERED (written 2026-12-22, before the 2027-01-13 print) pmf of the Dec-2026 published value, mills:")
print("  all-month errors (n=%d):" % len(errs), pm(p26, errs))
print("  Dec-only errors  (n=%d):" % len(decerrs), pm(p26, decerrs))
