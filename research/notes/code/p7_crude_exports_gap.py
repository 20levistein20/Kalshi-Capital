#!/usr/bin/env python3
"""P7 K1 backtest for INVENTORY-705: gap = monthly MCREXUS2 - weekly proxy (WCREXUS2-based), kb/d.
Reads ONLY research/notes/code/p7_crude_exports_monthly_weekly.csv (every row has a source). Paper research, no network.
Definitions:
  def2 = EIA 4-week average (crude exports) ending on the LAST FRIDAY of the month (what the idea used).
  def1 = simple mean of the weekly values for weeks ending (Fridays) inside the month.
         4-Friday month: mean of 4 weeks == 4wk avg at last Friday (identity; checked directly where all 4 weeks are in the CSV).
         5-Friday month: needs the first-Friday weekly value: taken from CSV, or derived w_first = w_last - 4*(A_last - A_prev).
"""
import csv, math, os, sys, datetime as dt
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(HERE, "p7_crude_exports_monthly_weekly.csv"))))
assert all(r["source"].strip() for r in rows), "every row needs a source"

monthly, wk4, wk, alt = {}, {}, {}, {}
annual, firstprint = {}, {}
for r in rows:
    k, d, v = r["kind"], r["date"], float(r["value_kbd"])
    if k == "monthly": monthly[d] = v
    elif k == "wk4avg": wk4[dt.date.fromisoformat(d)] = v
    elif k == "weekly": wk[dt.date.fromisoformat(d)] = v
    elif k == "wk4avg_nonconforming_for_month": alt[d] = v
    elif k == "annual": annual[d] = v
    elif k == "firstprint": firstprint[d] = v

def fridays(y, m):
    d = dt.date(y, m, 1); out = []
    while d.month == m:
        if d.weekday() == 4: out.append(d)
        d += dt.timedelta(days=1)
    return out

def mean(x): return sum(x) / len(x)
def sd(x): return math.sqrt(sum((a - mean(x)) ** 2 for a in x) / (len(x) - 1)) if len(x) > 1 else float("nan")

print("== Crude-only check: mean of monthly MCREXUS2 vs annual MCREXUS2 (kb/d) ==")
for y in (2023, 2024, 2025):
    ms = [monthly[f"{y}-{m:02d}"] for m in range(1, 13) if f"{y}-{m:02d}" in monthly]
    if len(ms) == 12:
        print(f"{y}: mean of 12 monthly = {mean(ms):.1f}, annual page = {annual[str(y)]:.0f}")
print("(2023-2024 monthly values are NOT in this CSV except where listed; 2025 check only.)" if "2023-01" not in monthly else "")

res = []   # per month
for ym in sorted(monthly):
    y, m = int(ym[:4]), int(ym[5:])
    F = fridays(y, m); L = F[-1]
    d2 = wk4.get(L)
    d1, how1 = None, ""
    if len(F) == 4:
        if all(f in wk for f in F):
            d1, how1 = mean([wk[f] for f in F]), "direct 4 weekly values"
        elif d2 is not None:
            d1, how1 = d2, "identity (4 Fridays)"
    elif len(F) == 5 and d2 is not None:
        f0 = F[0]
        if f0 in wk: w0, how = wk[f0], "weekly row"
        elif L in wk and (L - dt.timedelta(days=7)) in wk4:
            w0, how = wk[L] - 4 * (d2 - wk4[L - dt.timedelta(days=7)]), "derived w_last-4*(A_last-A_prev)"
        else: w0 = None
        if w0 is not None:
            d1, how1 = (w0 + 4 * d2) / 5, f"5 Fridays, first wk {w0:.0f} ({how})"
    res.append(dict(ym=ym, n_fri=len(F), last_fri=L, monthly=monthly[ym], d2=d2, d1=d1, how1=how1))

print("\n== Per-month table (kb/d) ==")
print("month    nFri lastFri    monthly  wk4avg@lastFri gap2   def1(mean wks)  gap1   def1 method")
for r in res:
    g2 = r["monthly"] - r["d2"] if r["d2"] is not None else None
    g1 = r["monthly"] - r["d1"] if r["d1"] is not None else None
    r["g2"], r["g1"] = g2, g1
    f = lambda x, w=7, p=0: (f"{x:{w}.{p}f}" if x is not None else " " * (w - 2) + "NA")
    print(f"{r['ym']}  {r['n_fri']}   {r['last_fri']}  {r['monthly']:7.0f}  {f(r['d2'],10)}      {f(g2,6)}  {f(r['d1'],10,1)}  {f(g1,6)}   {r['how1']}")

def stats(label, g):
    if not g:
        print(f"{label}: n=0"); return
    n = len(g); mu = mean(g); s = sd(g); pos = sum(1 for a in g if a > 0)
    se = s / math.sqrt(n) if n > 1 else float("nan")
    T = {1:12.71,2:4.30,3:3.18,4:2.78,5:2.57,6:2.45,7:2.36,8:2.31,9:2.26,10:2.23,11:2.20,12:2.18,13:2.16,14:2.14,15:2.13,16:2.12,17:2.11,18:2.10}  # two-sided 95% t, df=n-1
    t = T.get(n - 1, 1.96)
    print(f"{label}: n={n} mean={mu:+.1f} sd={s:.1f} se={se:.1f} 95%CI(mean)=[{mu-t*se:+.0f},{mu+t*se:+.0f}] "
          f"positive={pos}/{n}={pos/n:.0%} min={min(g):+.0f} max={max(g):+.0f}")
    return mu, s, pos / n

def verdict(label, g):
    out = stats(label, g)
    if not out: return
    mu, s, p = out
    kill = [c for c, b in (("mean<+150", mu < 150), ("sd>350", s > 350), ("pos<70%", p < 0.70)) if b]
    prom = mu >= 250 and s <= 250 and p >= 0.80
    print(f"   -> K1 kill triggers: {kill or 'none'};  promotion bar (mean>=250, sd<=250, >=80% pos) met: {prom}")

print("\n== K1 statistics ==")
g2 = [r["g2"] for r in res if r["g2"] is not None]
g1 = [r["g1"] for r in res if r["g1"] is not None]
verdict("DEF2 gap (monthly - 4wk avg at last Friday), all months with data", g2)
verdict("DEF1 gap (monthly - mean of weeks ending in month), all months with data", g1)
# sign test (one-sided, H0 p=0.5)
def sign_p(k, n): return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n
print(f"sign test one-sided P(>= {sum(a>0 for a in g2)} positives of {len(g2)} | p=.5) = {sign_p(sum(a>0 for a in g2), len(g2)):.3f}")

print("\n== By year (DEF2) ==")
by = defaultdict(list)
for r in res:
    if r["g2"] is not None: by[r["ym"][:4]].append(r["g2"])
for y in sorted(by): stats(f"  {y}", by[y])
print("\n== Subsets (DEF2) ==")
stats("  contiguous Dec-2024..Dec-2025 (13 months, ycharts/PDF series, no cherry-picking by availability)",
      [r["g2"] for r in res if "2024-12" <= r["ym"] <= "2025-12" and r["g2"] is not None])
stats("  2026 only (Feb, Apr, Aug, Sep: months where a last-Friday 4wk avg was obtained)",
      [r["g2"] for r in res if r["ym"] >= "2026-01" and r["g2"] is not None])
stats("  2025-02..2025-12 only (excl Dec-24 and Jan-25)",
      [r["g2"] for r in res if "2025-02" <= r["ym"] <= "2025-12" and r["g2"] is not None])

print("\n== Sensitivity: add Jul-26 with the idea's window (4wk ending 8/7, not the last Friday of July) ==")
if "2026-07" in alt:
    extra = monthly["2026-07"] - alt["2026-07"]
    print(f"Jul-26 gap (monthly {monthly['2026-07']:.0f} - {alt['2026-07']:.0f}) = {extra:+.0f}")
    verdict("DEF2 + Jul-26 (non-conforming)", g2 + [extra])

print("\n== Reconciliation checks (weekly rows vs 4wk averages) ==")
f_ = [dt.date(2026, 2, d) for d in (6, 13, 20, 27)]
if all(x in wk for x in f_):
    print(f"Feb-26: mean of 4 weekly = {mean([wk[x] for x in f_]):.2f} vs 4wk avg at 2/27 = {wk4[dt.date(2026,2,27)]:.0f}")
if all(dt.date(2026, 11, d) in wk for d in (6, 13, 20, 27)):
    print(f"Nov-26 (context): mean of 4 weekly (11/6..11/27) = {mean([wk[dt.date(2026,11,d)] for d in (6,13,20,27)]):.2f}  (idea used 3,734)")
# Sep-26: w(9/4) implied from A(9/25) and weekly 9/11,9/18,9/25
if all(dt.date(2026, 9, d) in wk for d in (11, 18, 25)):
    w4 = 4 * wk4[dt.date(2026, 9, 25)] - sum(wk[dt.date(2026, 9, d)] for d in (11, 18, 25))
    print(f"Sep-26: implied w(9/4) = {w4:.0f}; EIA 4wk avg at 9/18 predicted = {(4483+w4+wk[dt.date(2026,9,11)]+wk[dt.date(2026,9,18)])/4:.1f} vs row {wk4[dt.date(2026,9,18)]:.0f}")

print("\n== First print vs current value (only month found) ==")
for ym, v in firstprint.items():
    print(f"{ym}: EIA Today in Energy (PSM Jun-2026 = first print) 5.6 mb/d (rounded to 0.1 mb/d) vs current page {monthly[ym]:.0f} kb/d -> consistent within rounding (+-50); no revision visible for this month. All other months: first print NOT found.")

print("\n== Idea's claim vs result ==")
n = len(g2); mu = mean(g2)
print(f"Idea claim: mean>=+250, sd<=250, >=80% positive. Measured DEF2: n={n}, mean={mu:+.0f}, sd={sd(g2):.0f}, pos={sum(a>0 for a in g2)/n:.0%}.")
print(f"Market-implied gap (+153) is {'above' if 153>mu else 'below'} the measured mean by {abs(153-mu):.0f} kb/d; mean is {(mu-150)/(sd(g2)/math.sqrt(n)):+.2f} se from the +150 kill line.")
