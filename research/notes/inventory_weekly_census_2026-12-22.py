#!/usr/bin/env python3 -I
"""INVENTORY-706: KXOILRIGS-26 (US oil rigs, end of 2026) vs a persistence / drift model of the Baker Hughes weekly oil-rig count.

Run:  python3 -I research/notes/inventory_weekly_census_2026-12-22.py > research/notes/inventory_weekly_census_2026-12-22.out.txt
Stdlib only. No look-ahead: every model below is fitted on prints dated <= 2026-12-18 and the forecast for the
2026-12-23 and final-2026 prints is written BEFORE those prints exist. Nothing here reads data/ or calls any Kalshi account tool.

INPUT DATA (typed from pages opened 2026-12-22 by WebFetch; level, oldest first; 'chg' = the page's own week-over-week column):
  AOGR 2023 / 2024 / 2025 tables  https://www.aogr.com/web-exclusives/us-rig-count/<year>   (stored copies retrieved 2026-12-21)
  2026 partial: investing.com history (Aug 14-Oct 9), boereport Nov 13/20/25, Dec 4/11/18 (Nov 6 inferred from Nov 13 "unchanged"),
  tradingeconomics (Dec 11 472, Dec 18 476, prev 470). Jan-Aug 2026 and Oct 16-Oct 30 2026 NOT opened (AOGR /2026 refused).
"""
import math, random, statistics as st, sys

# ---- 2023 (AOGR; listed newest-first on the page, reversed here) -------------------------------------------------
Y2023 = [  # (date, oil, chg)
("01/06",618,-3),("01/13",623,5),("01/20",613,-10),("01/27",609,-4),("02/03",599,-10),("02/10",609,10),("02/17",607,-2),
("02/24",600,-7),("03/03",592,-8),("03/10",590,-2),("03/17",589,-1),("03/24",593,4),("03/31",592,-1),("04/06",590,-2),
("04/14",588,-2),("04/21",591,3),("04/28",591,0),("05/05",588,-3),("05/12",586,-2),("05/19",575,-11),("05/26",570,-5),
("06/02",555,-15),("06/09",556,1),("06/16",552,-4),("06/23",546,-6),("06/30",545,-1),("07/07",540,-5),("07/14",537,-3),
("07/21",530,-7),("07/28",529,-1),("08/04",525,-4),("08/11",525,0),("08/18",520,-5),("08/25",512,-8),("09/01",512,0),
("09/08",513,1),("09/15",515,2),("09/22",507,-8),("09/29",502,-5),("10/06",497,-5),("10/13",501,4),("10/20",502,1),
("10/27",504,2),("11/03",496,-8),("11/10",494,-2),("11/17",500,6),("11/22",500,0),("12/01",505,5),("12/08",503,-2),
("12/15",501,-2),("12/21",498,-3),("12/29",500,2)]
Y2024 = [
("01/05",501,1),("01/12",499,-2),("01/19",497,-2),("01/26",499,2),("02/02",499,0),("02/09",499,0),("02/16",497,-2),
("02/23",503,6),("03/01",506,3),("03/08",504,-2),("03/15",510,6),("03/22",509,-1),("03/28",506,-3),("04/05",508,2),
("04/12",506,-2),("04/19",511,5),("04/26",506,-5),("05/03",499,-7),("05/10",496,-3),("05/17",497,1),("05/24",497,0),
("05/31",496,-1),("06/07",492,-4),("06/14",488,-4),("06/21",485,-3),("06/28",479,-6),("07/05",479,0),("07/12",478,-1),
("07/19",477,-1),("07/26",482,5),("08/02",482,0),("08/09",485,3),("08/16",483,-2),("08/23",483,0),("08/30",483,0),
("09/06",483,0),("09/13",488,5),("09/20",488,0),("09/27",484,-4),("10/04",479,-5),("10/11",481,2),("10/18",482,1),
("10/25",480,-2),("11/01",479,-1),("11/08",479,0),("11/15",478,-1),("11/22",479,1),("11/27",477,-2),("12/06",482,5),
("12/13",482,0),("12/20",483,1),("12/27",483,0)]
Y2025 = [
("01/03",482,-1),("01/10",480,-2),("01/17",478,-2),("01/24",472,-6),("01/31",479,7),("02/07",480,1),("02/14",481,1),
("02/21",488,7),("02/28",486,-2),("03/07",486,0),("03/14",487,1),("03/21",486,-1),("03/28",484,-2),("04/04",489,5),
("04/11",480,-9),("04/17",481,1),("04/25",483,2),("05/02",479,-4),("05/09",474,-5),("05/16",473,-1),("05/23",465,-8),
("05/30",461,-4),("06/06",442,-9),("06/13",439,-3),("06/20",438,-1),("06/27",432,-6),("07/03",425,-7),("07/11",424,-1),
("07/18",422,-2),("07/25",415,-7),("08/01",410,-5),("08/08",411,1),("08/15",412,1),("08/22",411,-1),("08/29",412,1),
("09/05",414,2),("09/12",416,2),("09/19",418,2),("09/26",424,6),("10/03",422,-2),("10/10",418,-4),("10/17",418,0),
("10/24",420,2),("10/31",414,-6),("11/07",414,0),("11/14",417,3),("11/21",419,2),("11/26",407,-12),("12/05",413,6),
("12/12",414,1),("12/19",406,-8),("12/23",409,3),("12/30",412,3)]
# 2026 partial: only consecutive weeks (level, chg); 'gap' marks a break in the series
Y2026 = [("08/14",455,1),("08/21",452,-3),("08/28",447,-5),("09/04",449,2),("09/11",450,1),("09/18",452,2),("09/25",455,3),
("10/02",456,1),("10/09",462,6),("GAP",None,None),("11/06",463,None),("11/13",463,0),("11/20",469,6),("11/25",470,1),("12/04",470,0),
("12/11",472,2),("12/18",476,4)]

def check(name, rows):
    bad = 0
    for (d0, l0, c0), (d1, l1, c1) in zip(rows, rows[1:]):
        if l1 - l0 != c1:
            bad += 1
            print(f"  [{name}] level diff {l1-l0:+d} != page change {c1:+d} at {d1}")
    print(f"[{name}] rows {len(rows)}, level-vs-change mismatches {bad}")

print("== 0. integrity: level differences vs the page's own change column ==")
for n, r in (("2023", Y2023), ("2024", Y2024), ("2025", Y2025)):
    check(n, r)

# continuous print-to-print series Jan-2023 .. Dec-2025 (3 calendar breaks at year joins: use level diff across the join too)
# Build the series from the page's own CHANGE column (all 156 changes agree with the level diffs except the AOGR 2025 05/30->06/06 pair:
# level 461 -> 442 is -19 but the 06/06 row says -9; the page's own 05/30 row says -4 and 05/23 465, so one of 461/442 is a typo on the page).
# Using the change column keeps each weekly change at the value the page prints and cannot create a spurious -19.
levels = [Y2023[0][1]]
for _, _, c in (Y2023[1:] + Y2024 + Y2025):
    levels.append(levels[-1] + c)
series = levels
print("series built from the change column: start", series[0], "end", series[-1], "(page level for 12/30/2025 is 412; the -10 offset is the 05/30-06/06 typo)")
d1 = [b - a for a, b in zip(series, series[1:])]
n1 = len(d1)
print(f"\n== 1. weekly (print-to-print) changes, 2023-01-06..2025-12-30: n = {n1}")
print(f"mean {st.mean(d1):+.3f}  sd {st.pstdev(d1):.3f}  median {st.median(d1):+.1f}  |chg|<=2: {sum(abs(x)<=2 for x in d1)/n1:.2f}")
m = st.mean(d1)
ac1 = sum((a - m) * (b - m) for a, b in zip(d1, d1[1:])) / sum((a - m) ** 2 for a in d1)
print(f"lag-1 autocorrelation of weekly changes {ac1:+.3f} (se about {1/math.sqrt(n1):.3f})")
# per year
for n, r in (("2023", Y2023), ("2024", Y2024), ("2025", Y2025)):
    c = [x[2] for x in r[1:]]
    print(f"  {n}: n {len(c)} mean {st.mean(c):+.2f} sd {st.pstdev(c):.2f}")

# 2026 consecutive-week changes
c26 = [r[2] for r in Y2026 if r[2] is not None and r[0] != "GAP"]
c26 = [x for x in c26]
print(f"\n2026 consecutive-week changes opened (Aug 14..Dec 18, excl. the Oct 9->Nov 6 gap): n = {len(c26)}  mean {st.mean(c26):+.2f}  sd {st.pstdev(c26):.2f}")
print("   the same window's net: 455 (Aug 14) -> 476 (Dec 18) = +21 in 18 prints = +1.17/print")

# ---- 2. two-print change distribution (what the ladder needs: Dec 23 print and final print) -----------------------
d2 = [series[i + 2] - series[i] for i in range(len(series) - 2)]
n2 = len(d2)
print(f"\n== 2. two-print changes (overlapping windows), n = {n2}: mean {st.mean(d2):+.2f} sd {st.pstdev(d2):.2f} (sqrt(2)*weekly sd = {math.sqrt(2)*st.pstdev(d1):.2f})")
def pge(xs, k): return sum(x >= k for x in xs) / len(xs)
print("empirical P(two-print change >= k):  k=+4 %.3f   k=+14 %.3f   k=-6 %.3f   k=-16 %.3f" % (pge(d2, 4), pge(d2, 14), pge(d2, -6), pge(d2, -16)))

# ---- 3. does trailing momentum predict the next two prints? (3-year fit, evaluated on 2026 partial) --------------------
def trailing_fwd(series, k, h=2):
    xs, ys = [], []
    for i in range(k, len(series) - h):
        xs.append(series[i] - series[i - k]); ys.append(series[i + h] - series[i])
    return xs, ys
def ols(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs); sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    b = sxy / sxx; a = my - b * mx
    res = [y - a - b * x for x, y in zip(xs, ys)]
    se = math.sqrt(sum(r * r for r in res) / (len(xs) - 2) / sxx)
    return a, b, se, math.sqrt(sum(r * r for r in res) / (len(xs) - 2))
print("\n== 3. forward 2-print change on trailing k-print change, 2023-2025 (overlapping windows, so se is optimistic)")
best = None
for k in (4, 6, 8, 10, 13):
    xs, ys = trailing_fwd(series, k)
    a, b, se, sres = ols(xs, ys)
    corr = st.correlation(xs, ys)
    print(f"  k={k:2d}: n {len(xs)}  fwd2 = {a:+.2f} + {b:+.3f} * trail{k}   se(b) {se:.3f}  t {b/se:+.2f}  corr {corr:+.2f}  resid sd {sres:.2f}")
    if k == 8: best = (a, b, sres)
print("  (a 2-print forward change on an overlapping trailing change: |t| below about 2.5 is not evidence of momentum)")
# hold-out by calendar year: fit on two years, test on the third, k=8
print("\n  year hold-out, k=8 (fit on the other two years' rows, test on the held-out year; compares RMSE of M1 vs M0 random walk):")
bounds = {"2023": (0, len(Y2023)), "2024": (len(Y2023), len(Y2023) + len(Y2024)), "2025": (len(Y2023) + len(Y2024), len(series))}
for yr, (lo, hi) in bounds.items():
    tr_x, tr_y, te_x, te_y = [], [], [], []
    for i in range(8, len(series) - 2):
        x = series[i] - series[i - 8]; y = series[i + 2] - series[i]
        if lo <= i < hi: te_x.append(x); te_y.append(y)
        else: tr_x.append(x); tr_y.append(y)
    a, b, _, _ = ols(tr_x, tr_y)
    r0 = math.sqrt(sum(y * y for y in te_y) / len(te_y))
    r1 = math.sqrt(sum((y - a - b * x) ** 2 for x, y in zip(te_x, te_y)) / len(te_y))
    print(f"    hold out {yr}: n {len(te_y)}  fit a {a:+.2f} b {b:+.3f}   RMSE M0 (no change) {r0:.2f}   M1 (momentum) {r1:.2f}   M1 better: {r1 < r0}")

# 2026 test set (partial): trailing from the opened consecutive 2026 prints only
print("\n  2026 out-of-sample: the opened 2026 prints are Aug 14..Dec 18 with a 4-week hole (Oct 16-30); k=6 windows that fit entirely inside the opened data: not enough for a test, so M1 is NOT validated on 2026.")

# ---- 4. the ladder: implied centre/sd from the live book ------------------------------------------------------------
# connector get_event_odds KXOILRIGS-26 fetched 2026-12-22T07:29:38Z: YES bid/ask (sizes)
book = {
 460: (0.97, 264, 0.98, 200),
 470: (0.91, 200, 0.97, 200),
 480: (0.25,   5, 0.28, 300),
 490: (0.02, 302, 0.03, 200),
 500: (0.01, 200, 0.02, 3524.87),
}
def ncdf(z): return 0.5 * (1 + math.erf(z / math.sqrt(2)))
mid = {k: (v[0] + v[2]) / 2 for k, v in book.items()}
print("\n== 4. live ladder (connector 2026-12-22T07:29:38Z) mids:", {k: round(v, 3) for k, v in mid.items()})
# two-point probit fit through the 470 and 480 mids; integer count: P(>=K) = P(X >= K-0.5) with X ~ N(m, s) on the continuous scale
def probit(p):
    lo, hi = -8, 8
    for _ in range(80):
        z = (lo + hi) / 2
        if ncdf(z) < p: lo = z
        else: hi = z
    return z
z470 = probit(1 - mid[470]); z480 = probit(1 - mid[480])
s = (479.5 - 469.5) / (z480 - z470); m_imp = 479.5 - z480 * s
print(f"implied normal (470/480 mids): centre {m_imp:.2f}  sd {s:.2f}  -> implied P(>=490) {1-ncdf((489.5-m_imp)/s):.3f} (quoted mid {mid[490]:.3f}), P(>=460) {1-ncdf((459.5-m_imp)/s):.3f} (quoted {mid[460]:.3f})")
print(f"last print 476 (week to 12/18): implied drift over the remaining two prints = {m_imp-476:+.2f} rigs")

# ---- 5. model fairs for P(final >= K), final = 476 + (two-print change) -----------------------------------------------
LAST = 476
def fair_emp(deltas, K): return sum(LAST + d >= K for d in deltas) / len(deltas)
rng = random.Random(7)
# M0: random walk; the empirical overlapping two-print changes de-meaned (drift 0), 2023-2025 pooled
mu2 = st.mean(d2); d2_0 = [d - mu2 for d in d2]
# M0b: raw empirical (includes the 2023-25 net decline of -0.27 per print)
# M2: 2026 regime: weekly drift +1.17/print (Aug14->Dec18) with the empirical noise (de-meaned)
d2_up = [d - mu2 + 2 * 1.17 for d in d2]
# M1: momentum: a + b*trail8, trail8 at Dec 18 = 476 - level 8 prints earlier; 8 prints before Dec 18 = Oct 23 (NOT opened). Use trail 6 (Nov 6=463): +13 and trail10 (Oct 9=462 -> 8 prints? see note)
print("\n== 5. fair P(final 2026 print >= K) under each pre-declared model (final = 476 + change over two prints: 12/23 and the last 2026 print)")
rows = []
for name, ds in (("M0 random walk (drift 0, empirical noise 2023-25)", d2_0), ("M0b raw 2023-25 two-print changes", d2), ("M2 recent drift +1.17/print, same noise", d2_up)):
    f = {K: fair_emp(ds, K) for K in (460, 470, 480, 490, 500)}
    rows.append((name, f))
    print(f"  {name:55s} " + "  ".join(f"P>={K} {v:.3f}" for K, v in f.items()))
print("  ladder mid:                                                  " + "  ".join(f"P>={K} {v:.3f}" for K, v in mid.items()))

# ---- 6. edge per contract net of taker fee at the live touch ------------------------------------------------------------
def fee(C, P): return math.ceil(round(0.07 * C * P * (1 - P) * 100, 9)) / 100  # dollars, rounded up to the cent on the whole order
print("\n== 6. edge at the touch, per contract, net of taker fee (fee = ceil(0.07*C*P*(1-P)) on a 100-lot, in cents/contract)")
for K in (470, 480, 490):
    bid, bs, ask, as_ = book[K]
    for name, f in rows:
        fv = f[K]
        yes_edge = fv - ask - fee(100, ask) / 100
        no_cost = 1 - bid
        no_edge = (1 - fv) - no_cost - fee(100, no_cost) / 100
        print(f"  K={K} {name[:2]:2s} fair {fv:.3f}  buy YES @{ask:.2f} (size {as_:g}) edge {100*yes_edge:+.1f}c   buy NO @{no_cost:.2f} (size {bs:g}) edge {100*no_edge:+.1f}c")
    print(f"       spread {100*(ask-bid):.0f}c, fee at ask {100*fee(100,ask)/100:.2f}c, break-even fair to buy YES {ask+fee(100,ask)/100:.3f}, to buy NO below {1-(1-bid)-fee(100,1-bid)/100:.3f}")

# ---- 7. pre-registered point forecasts for the first scoring events (written before the prints) -------------------------
print("\n== 7. PRE-REGISTERED (fitted on prints <= 2026-12-18; nothing after) ==")
w_sd = st.pstdev(d1)
print(f"12/23 print (oil rigs): M0 forecast 476 (change 0); M2 forecast 477 (change +1.2); 80% interval of the change from the empirical 1-print distribution:",
      sorted(d1)[int(0.1 * n1)], "to", sorted(d1)[int(0.9 * n1)], "->", LAST + sorted(d1)[int(0.1 * n1)], "to", LAST + sorted(d1)[int(0.9 * n1)])
print(f"final 2026 print (12/30 or 12/31): M0 median 476, M2 median {LAST + round(2*1.17)}; ladder-implied median {m_imp:.1f}")
# score rule for 12/23: |print - forecast| per model, one observation. no verdict.

# ---- 8. sensitivity grid: fair P(final >= K) over noise regime x drift (the thing the ladder cannot be separated on) ----------------
# noise A: pooled 2023-25 two-print changes de-meaned (sd %.2f); noise B: 2024 only (calm year, weekly sd 2.96), de-meaned
i24 = (len(Y2023), len(Y2023) + len(Y2024))
d2B = [series[i + 2] - series[i] for i in range(i24[0], i24[1] - 2)]
mB = st.mean(d2B); d2B0 = [d - mB for d in d2B]
print("\n== 8. grid: fair P(final>=K) by noise regime and drift over the two remaining prints (final = 476 + drift + noise)")
print(f"noise A pooled 2023-25 two-print sd {st.pstdev(d2):.2f} (n {len(d2)});  noise B 2024 only sd {st.pstdev(d2B):.2f} (n {len(d2B)});  2026 consecutive weekly sd 2.80 -> two-print about 3.96;  ladder-implied sd {s:.2f}")
# momentum through the origin on trail6 (Dec18 vs Nov 6 = 476-463 = +13) and trail4 (476 - 469 = +7)
def thru0(k):
    xs, ys = trailing_fwd(series, k)
    b = sum(x * y for x, y in zip(xs, ys)) / sum(x * x for x in xs)
    return b
b6, b4 = thru0(6), thru0(4)
print(f"momentum through the origin: b6 {b6:.3f} -> drift at trail6=+13: {13*b6:+.2f};  b4 {b4:.3f} -> drift at trail4=+7: {7*b4:+.2f}")
for dname, drift in (("0", 0.0), ("momentum k=6 (b6*13)", 13 * b6), ("momentum k=4 (b4*7)", 7 * b4), ("recent trend 2*1.17", 2.34)):
    for nname, ds in (("A", d2_0), ("B", d2B0)):
        f = {K: fair_emp([d + drift for d in ds], K) for K in (470, 480, 490)}
        print(f"  drift {dname:22s} noise {nname}: " + "  ".join(f"P>={K} {v:.3f}" for K, v in f.items()))
print("  ladder mid                                : " + "  ".join(f"P>={K} {mid[K]:.3f}" for K in (470, 480, 490)))
print("  no-trade band at the touch for K=480 (fair must be outside): buy YES needs > 0.294, buy NO needs < 0.237")

# ---- 9. after the 12/23 print the problem is one print ahead: fair P(final>=480 | X23), weekly noise from 2024 and from 2026 -----------------
w24 = [c for _, _, c in Y2024[1:]]; w24 = [c - st.mean(w24) for c in w24]
w26 = [c - st.mean(c26) for c in c26]
print("\n== 9. conditional fair P(final>=480) once the 12/23 print X is known (one more print; weekly noise de-meaned, drift 0 / +1.17)")
print("  X     2024-noise d0   2024-noise d+1.17   2026-noise d0   2026-noise d+1.17")
for X in range(472, 485):
    row = []
    for ds in (w24, w26):
        for dr in (0.0, 1.17):
            row.append(sum(X + c + dr >= 480 for c in ds) / len(ds))
    print(f"  {X}   {row[0]:.3f}           {row[1]:.3f}               {row[2]:.3f}           {row[3]:.3f}")

# ---- 10. pre-registered scoring sheet for the first scoring events (calm-regime weekly noise: 2024 + the 15 opened 2026 changes) ------------------
calm = [c for _, _, c in Y2024[1:]] + c26
calm_s = sorted(calm)
q10, q50, q90 = (calm_s[int(0.1 * len(calm_s))], calm_s[len(calm_s) // 2], calm_s[int(0.9 * len(calm_s))])
print(f"\n== 10. PRE-REGISTERED scoring sheet (written 2026-12-22 before the 12/23 print) ==")
print(f"calm weekly changes n {len(calm)} (2024 + opened 2026): 10th pct {q10:+d}, median {q50:+d}, 90th pct {q90:+d}, mean {st.mean(calm):+.2f}, sd {st.pstdev(calm):.2f}")
print(f"12/23 print oil rigs: point forecast 477 (one-print drift +1.2); comparator M0 476; 80% interval {LAST+q10}..{LAST+q90}")
print("score at 12/23: |print-477| vs |print-476| (one observation, no verdict); the result goes in the INVENTORY-706 log, not into any kill test")
print("final 2026 print (12/30 or 12/31): point 478 (two prints), M0 476; ladder-implied median 476.6")
print("tomorrow's mechanical check: P(final>=480 | X23) from section 9 vs the live 480 ask/bid after the print (connector get_market, not the ledger: the 480 rung left the recorder 12-20 22:29Z at vol24 0)")
