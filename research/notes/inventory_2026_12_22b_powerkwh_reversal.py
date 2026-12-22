"""INVENTORY-712 part 2: does a one-month surprise in the BLS average electricity price revert next month?
Pooled over every calendar month (independent monthly releases), walk-forward by year.  Stdlib only; python3 -I.
surprise_t = (x_t - x_{t-1}) - seasonal(m_t), seasonal = trailing-10y mean of the same-month one-month change (years < t's year).
Target: next month's deviation  d_{t+1} = (x_{t+1} - x_t) - seasonal(m_{t+1}).   Slope beta from OLS using only pairs whose
TARGET month is before the forecast year (no look-ahead).
"""
import csv, math, os, statistics as st
from collections import Counter
HERE = os.path.dirname(os.path.abspath(__file__))
S = {}
for r in csv.reader(l for l in open(os.path.join(HERE, "inventory_2026_12_22b_apu000072610.csv")) if not l.startswith("#")):
    for m in range(12):
        v = r[1 + m].strip()
        S[(int(r[0]), m + 1)] = None if v in (".", "") else int(round(float(v) * 1000))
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
def dev(y, m):          # one-month change minus seasonal, using only earlier years for the seasonal
    a, b = g(y, m - 1), g(y, m)
    return None if a is None or b is None else (b - a) - seas(y, m)
pairs = []  # (year_of_target, month_of_target, surprise_prev, dev_target)
for y in range(1992, 2027):
    for m in range(1, 13):
        d1 = dev(*((y, m)))
        py, pm = (y, m - 1) if m > 1 else (y - 1, 12)
        d0 = dev(py, pm)
        if d1 is None or d0 is None: continue
        pairs.append((y, m, d0, d1))
print("pairs (target month t, prior-month surprise s_{t-1}, target deviation d_t): n=%d, %d-%d" % (len(pairs), pairs[0][0], pairs[-1][0]))
def ols(ps):
    xs = [p[2] for p in ps]; ys = [p[3] for p in ps]
    mx, my = st.mean(xs), st.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs); b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    a = my - b * mx
    res = [y - a - b * x for x, y in zip(xs, ys)]
    se = math.sqrt(sum(e * e for e in res) / (len(ps) - 2) / sxx)
    return a, b, se
for lo, hi in ((1992, 2026), (2006, 2026), (2012, 2026)):
    ps = [p for p in pairs if lo <= p[0] <= hi]
    a, b, se = ols(ps)
    print("  %d-%d n=%3d  slope %.3f (se %.3f, t %.1f) intercept %+.2f; sd(surprise)=%.2f sd(target)=%.2f" % (
        lo, hi, len(ps), b, se, b / se, a, st.pstdev([p[2] for p in ps]), st.pstdev([p[3] for p in ps])))
big = [p for p in pairs if abs(p[2]) >= 3]
print("\nlarge prior surprises |s|>=3 mills: n=%d (positive %d, negative %d)" % (len(big), sum(p[2] > 0 for p in big), sum(p[2] < 0 for p in big)))
print("  mean next-month deviation after big positive surprise: %+.2f (n=%d); after big negative: %+.2f (n=%d)" % (
    st.mean([p[3] for p in big if p[2] > 0]), sum(p[2] > 0 for p in big), st.mean([p[3] for p in big if p[2] < 0]), sum(p[2] < 0 for p in big)))
print("  all positive surprises >=+3 (year, month, s, next dev):")
for p in big:
    if p[2] > 0: print("   ", p[0], p[1], "s=%+.1f" % p[2], "d_next=%+.1f" % p[3])
# walk-forward out-of-sample: forecast x_t = x_{t-1} + seas(t) + beta_{<year}* s_{t-1}
print("\nout-of-sample, targets 2008-2026 (beta fitted on pairs with target year < forecast year, floor 15 pairs):")
e_base, e_rev, e_pers = [], [], []
for y in range(2008, 2027):
    ps = [p for p in pairs if p[0] < y and p[0] >= y - 25]
    a, b, se = ols(ps)
    for m in range(1, 13):
        act = g(y, m)
        py, pm = (y, m - 1) if m > 1 else (y - 1, 12)
        d0 = dev(py, pm)
        if act is None or g(py, pm) is None or d0 is None: continue
        base = g(py, pm) + seas(y, m)
        e_base.append(act - base); e_rev.append(act - (base + b * d0)); e_pers.append(act - g(py, pm))
    if y in (2012, 2020, 2026): print("   beta fitted for %d: %.3f (n=%d)" % (y, b, len(ps)))
for nm, e in (("persist", e_pers), ("seasonal", e_base), ("seasonal+reversal", e_rev)):
    print("  %-18s n=%3d RMSE %.3f MAE %.3f mean %+.3f P(|e|<=1)=%.2f" % (nm, len(e), math.sqrt(st.mean(x * x for x in e)), st.mean(abs(x) for x in e), st.mean(e), sum(abs(x) <= 1 for x in e) / len(e)))
# the Dec-2026 application
ps = [p for p in pairs if p[0] < 2026 and p[0] >= 2001]
a, b, se = ols(ps)
s_now = dev(2026, 11)
print("\nDec 2026: Nov surprise s=%+.2f mills; pooled beta (targets 2001-2025, n=%d) = %.3f (se %.3f); seasonal Dec-Nov %+.2f; intercept %+.2f" % (s_now, len(ps), b, se, seas(2026, 12), a))
print("  point forecasts (mills): persist 194.0 | seasonal %.2f | seasonal+reversal(no intercept) %.2f | with intercept %.2f" % (
    194 + seas(2026, 12), 194 + seas(2026, 12) + b * s_now, 194 + seas(2026, 12) + a + b * s_now))
print("  beta+-1se range on point: %.2f .. %.2f" % (194 + seas(2026, 12) + (b - se) * s_now, 194 + seas(2026, 12) + (b + se) * s_now))
print("  Nov 2026 surprise is %.1f sd of the surprise distribution -> extrapolation check: max |s| seen in 2001-2025 = %.1f" % (
    s_now / st.pstdev([p[2] for p in ps]), max(abs(p[2]) for p in ps)))
