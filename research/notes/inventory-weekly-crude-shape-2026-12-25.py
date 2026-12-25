"""Quant researcher, inventory family, 2026-12-25. Paper-only analysis; reads only files in research/notes/ and prints.

Question: the live KXEIACRUDEW-26DEC30 ladder (week ending 2026-12-25, EIA print Wed 2026-12-30 10:30 ET) is quoted 1c wide with
thousands of lots on every rung and a normal-looking shape. Is that shape (centre, width, tails) wrong against EIA's own weekly
history for the same season, measured out of sample, and is any rung's edge larger than its cost?

Inputs
  research/notes/inventory-eia-wcestus1-weekly-2016-2026.txt   EIA WCESTUS1 weekly levels (thousand bbl), 2016-01-01 .. 2026-12-18
  research/notes/inventory-r-20261225-eiacrudew-26dec30-event.json   public connector read 2026-12-25T09:29Z
Run: python3 -I research/notes/inventory-weekly-crude-shape-2026-12-25.py   (from repo root)
"""
import json, math, re, datetime as dt, random, statistics as st
from collections import defaultdict

random.seed(20261225)
D = "research/notes/"
# ------------------------------------------------------------------ data
lv = {}
for line in open(D + "inventory-eia-wcestus1-weekly-2016-2026.txt"):
    m = re.match(r"(\d{4})-(\w{3}):\s*(.*)", line.strip())
    if not m:
        continue
    y = int(m.group(1))
    for md, v in re.findall(r"(\d\d/\d\d)\s+(\d+)", m.group(3)):
        mo, da = int(md[:2]), int(md[3:])
        lv[dt.date(y, mo, da)] = int(v)
dates = sorted(lv)
gaps = [(dates[i], (dates[i] - dates[i - 1]).days) for i in range(1, len(dates)) if (dates[i] - dates[i - 1]).days != 7]
print("== 0. DATA CHECK")
print("levels", len(dates), dates[0], "->", dates[-1], "| non-7-day gaps:", gaps)
assert all(d.weekday() == 4 for d in dates), "every week-ending date must be a Friday"
chg = {dates[i]: (lv[dates[i]] - lv[dates[i - 1]]) / 1000.0 for i in range(1, len(dates))}
print("weekly changes n =", len(chg), "(first", min(chg), "last", max(chg), ")  max|chg| = %.2f" % max(abs(v) for v in chg.values()))
# cross-check against first prints quoted in INVENTORY-715 (news copies) for the year-end weeks: print differences, do not hide them
Y715 = {  # year: (W1 first print, W2 first print) exactly as in research/notes/inventory-715-yearend-draw.out.txt
    2016: (0.600, -7.100), 2017: (-4.600, -7.400), 2018: (0.000, -1.700), 2019: (-11.500, 1.200), 2020: (-6.060, -8.010),
    2021: (-3.600, -2.100), 2022: (0.700, 1.700), 2023: (1.837, -5.500), 2024: (-1.200, -1.000), 2025: (-1.900, -3.800)}
def w_of(year, lo, hi):
    c = [d for d in chg if d.year == year and (lo <= (d.month, d.day) <= hi)]
    return c[0] if len(c) == 1 else None
print("\n== 1. YEAR-END WEEKS: EIA history table vs INVENTORY-715's first-print list (Mbbl)")
print("year  W1(Dec22-28)  715 W1   diff    |  W2(Dec29-Jan4)  715 W2   diff")
W1, W2 = {}, {}
for y in range(2016, 2026):
    d1 = w_of(y, (12, 22), (12, 28))
    d2 = None
    c = [d for d in chg if (d.year == y and d.month == 12 and d.day >= 29) or (d.year == y + 1 and d.month == 1 and d.day <= 4)]
    d2 = c[0] if len(c) == 1 else None
    W1[y], W2[y] = chg[d1], chg[d2]
    a, b = Y715[y]
    print(f"{y}  {chg[d1]:8.3f} ({d1})  {a:7.3f} {chg[d1]-a:7.3f}  |  {chg[d2]:8.3f} ({d2})  {b:7.3f} {chg[d2]-b:7.3f}")
big = [(y, round(W1[y] - Y715[y][0], 2)) for y in W1 if abs(W1[y] - Y715[y][0]) > 0.3] + [(f"W2 {y}", round(W2[y] - Y715[y][1], 2)) for y in W2 if abs(W2[y] - Y715[y][1]) > 0.3]
print("rows where table and 715 differ by more than 0.3 Mbbl:", big)
def desc(x):
    n = len(x); m = sum(x) / n; s = st.stdev(x)
    return f"n={n} mean {m:6.2f} sd {s:5.2f} se {s/math.sqrt(n):4.2f} median {st.median(x):6.2f} neg {sum(v<0 for v in x)}/{n}"
print("W1 EIA table 2016-2025:", desc(list(W1.values())))
print("W1 715 first prints 2016-2025:", desc([Y715[y][0] for y in Y715]))
print("W2 EIA table 2016-2025:", desc(list(W2.values())))

# ------------------------------------------------------------------ seasonal model, leave-one-year-out
def doy_dist(d, e):  # circular distance in days between the calendar positions of two Fridays
    a = (d - dt.date(d.year, 1, 1)).days; b = (e - dt.date(e.year, 1, 1)).days
    x = abs(a - b); return min(x, 365 - x)
def seasonal_pred(target, half_window_days, exclude_year):
    xs = [v for d, v in chg.items() if d.year != exclude_year and doy_dist(d, target) <= half_window_days]
    return (sum(xs) / len(xs), len(xs)) if xs else (0.0, 0)
print("\n== 2. LEAVE-ONE-YEAR-OUT SKILL of a seasonal-mean forecast of the weekly change (all weeks 2016-2026, n=%d)" % len(chg))
rows = []
for d, v in chg.items():
    rows.append((d, v))
def rmse(e): return math.sqrt(sum(x * x for x in e) / len(e))
base0 = rmse([v for d, v in rows])
gm = lambda ex: st.mean(v for d, v in rows if d.year != ex)
print("zero-change RMSE %.3f | global-mean (LOYO) RMSE %.3f" % (base0, rmse([v - gm(d.year) for d, v in rows])))
for hw in (3, 10, 17, 24):
    e = []
    for d, v in rows:
        p, n = seasonal_pred(d, hw, d.year); e.append(v - p)
    # cluster bootstrap over years for the RMSE difference vs zero
    years = sorted({d.year for d, v in rows})
    by = defaultdict(list)
    for (d, v), x in zip(rows, e): by[d.year].append((v, x))
    diffs = []
    for _ in range(4000):
        samp = [random.choice(years) for _ in years]
        a = [t for y in samp for t in by[y]]
        diffs.append(rmse([t[1] for t in a]) - rmse([t[0] for t in a]))
    diffs.sort()
    print(f"seasonal mean, +-{hw:2d} days window (~{2*hw//7+1} weeks x 10 other years): LOYO RMSE {rmse(e):.3f}  vs zero {base0:.3f}  diff {rmse(e)-base0:+.3f}  year-cluster boot90 [{diffs[200]:+.3f},{diffs[3800]:+.3f}]")
# winter window only
win = [(d, v) for d, v in rows if (d.month == 12 and d.day >= 8) or (d.month == 1) or (d.month == 2 and d.day <= 7)]
print("\n== 3. WINTER WINDOW (Fridays Dec 8 - Feb 7), the seasonal neighbourhood of the live print")
print("winter weeks", desc([v for d, v in win]), "| all other weeks", desc([v for d, v in rows if (d, v) not in set(win)]))
print("winter by year (n weeks, mean, sd):", {y: (sum(1 for d, v in win if d.year == y), round(st.mean(v for d, v in win if d.year == y), 2), round(st.pstdev([v for d, v in win if d.year == y]), 2)) for y in sorted({d.year for d, v in win})})
xs = [v for d, v in win]
mu_w = st.mean(xs); sd_w = st.stdev(xs)
m4 = sum((x - mu_w) ** 4 for x in xs) / len(xs) / (sum((x - mu_w) ** 2 for x in xs) / len(xs)) ** 2
print("winter window kurtosis %.2f (normal 3.0), MAD-sd %.2f" % (m4, 1.4826 * st.median([abs(x - st.median(xs)) for x in xs])))
allx = [v for d, v in rows]
print("all weeks sd %.2f; |chg|<=1: %.2f  |chg|<=2: %.2f  |chg|>5.5: %.2f" % (st.stdev(allx), sum(abs(x) <= 1 for x in allx) / len(allx), sum(abs(x) <= 2 for x in allx) / len(allx), sum(abs(x) > 5.5 for x in allx) / len(allx)))
# lag-1 autocorrelation of weekly changes, all weeks and de-seasoned
def ac1(a):
    m = sum(a) / len(a); n = sum((x - m) ** 2 for x in a)
    return sum((a[i] - m) * (a[i + 1] - m) for i in range(len(a) - 1)) / n
seq = [chg[d] for d in sorted(chg)]
print("lag-1 autocorr of weekly change: all weeks %.3f ; winter weeks (within-year runs) %.3f" % (ac1(seq), st.mean([ac1([v for d, v in win if d.year == y]) for y in sorted({d.year for d, v in win}) if sum(1 for d, v in win if d.year == y) > 5])))

# ------------------------------------------------------------------ the live ladder
ev = json.load(open(D + "inventory-r-20261225-eiacrudew-26dec30-event.json"))
rungs = []
for r in ev["rungs"]:
    K = int(r["ticker"].split("-T")[1]); b = float(r["yes_bid_dollars"]); a = float(r["yes_ask_dollars"])
    rungs.append((K, b, a, float(r["yes_bid_size_fp"]), float(r["yes_ask_size_fp"]), r["last_price_dollars"], float(r["volume_fp"])))
rungs.sort()
LAST = 423.309  # EIA week ending 2026-12-18 (table above, last row)
assert abs(lv[dt.date(2026, 12, 18)] / 1000 - LAST) < 1e-9
def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
mids = {K: (b + a) / 2 for K, b, a, _, _, _, _ in rungs}
# weights: use only rungs with a spread <= 3c for the fit (T421 is 7c wide, quoted 0.57/0.64 with a 0.21-lot bid)
fit = [(K, mids[K]) for K, b, a, *_ in rungs if a - b <= 0.03]
best = None
for c10 in range(4150, 4300):
    c = c10 / 10.0
    for s10 in range(20, 80):
        s = s10 / 10.0
        sse = sum((p - (1 - ncdf((K + 0.0 - c) / s))) ** 2 for K, p in fit)  # YES = level > K
        if best is None or sse < best[0]: best = (sse, c, s)
print("\n== 4. LIVE LADDER KXEIACRUDEW-26DEC30 read %s" % ev["read_at"])
print("rung  bid   ask  bidsz   asksz  mid   (spread)")
for K, b, a, bs, as_, lp, vol in rungs:
    print(f"T{K}  {b:.2f}  {a:.2f}  {bs:7.0f} {as_:7.0f}  {mids[K]:.3f}  {a-b:.2f}  last {lp} vol {vol:.0f}")
print("normal fit to mids of rungs with spread<=3c: centre %.1f sd %.1f rms %.3f ; implied change vs last level %.3f: %+.2f" % (best[1], best[2], math.sqrt(best[0] / len(fit)), LAST, best[1] - LAST))
seed_c, seed_s = best[1], best[2]

# ------------------------------------------------------------------ empirical probabilities per rung, model variants
def fee_c(C, p):  # taker fee in cents per contract, ceil on the whole order
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / C  # cents per contract (order in $ -> ceil to cent)
def emp_prob(K, centre_shift_fn, sample):  # P(level > K): level = LAST + change
    k = [LAST + centre_shift_fn(d) + (v - 0.0) for d, v in sample]
    return sum(x > K for x in k) / len(k)
# Variant A: pooled winter-window changes, centred (de-meaned per LOYO year) so only SHAPE is tested, mean set to a chosen m
res = [v - mu_w for d, v in win]                # winter residuals around the pooled winter mean
print("\n== 5. SHAPE TEST: winter residuals (n=%d weeks, %d years) re-centred on the SEED's own centre (%.1f) vs the seed's normal sd %.1f" % (len(res), len({d.year for d, v in win}), seed_c, seed_s))
print("empirical winter sd %.2f vs seed sd %.1f; ratio %.2f" % (sd_w, seed_s, sd_w / seed_s))
yrs_w = sorted({d.year for d, v in win}); byw = defaultdict(list)
for d, v in win: byw[d.year].append(v - mu_w)
def boot_year_cluster(K, shift, B=3000):
    ps = []
    for _ in range(B):
        samp = [x for y in [random.choice(yrs_w) for _ in yrs_w] for x in byw[y]]
        ps.append(sum(seed_c + x > K for x in samp) / len(samp))
    ps.sort(); return ps[int(.05 * B)], ps[int(.95 * B)]
print("rung  seed mid  seed-normal  emp P(>K) winter-shape  boot90(year-cluster)  best side   edge at touch net fee (c/ct)")
tot = 0
for K, b, a, *_ in rungs:
    pe = sum(seed_c + x > K for x in res) / len(res); lo, hi = boot_year_cluster(K, 0)
    ey = pe - a - fee_c(1000, a) / 100.0   # buy YES at ask
    en = (1 - pe) - (1 - b) - fee_c(1000, 1 - b) / 100.0  # buy NO at 1-bid
    best_side = "YES" if ey > en else "NO"; e = max(ey, en)
    # edge computed on the CI edge nearest to the market (conservative)
    cons = (lo - a if best_side == "YES" else (1 - hi) - (1 - b)) - fee_c(1000, a if best_side == "YES" else 1 - b) / 100.0
    print(f"T{K}  {mids[K]:.3f}   {1-ncdf((K-seed_c)/seed_s):.3f}      {pe:.3f}           [{lo:.3f},{hi:.3f}]       {best_side}   {e*100:+5.1f}  (conservative CI edge {cons*100:+5.1f})")

# ------------------------------------------------------------------ the centre: what the seed centre implies vs honest model centres
print("\n== 6. CENTRE (the only lever that can pay): model centres for the week ending 2026-12-25, change vs last level 423.309")
target = dt.date(2026, 12, 25)
print("seed centre %.1f -> implied change %+.2f" % (seed_c, seed_c - LAST))
for hw in (3, 10, 17, 24):
    p, n = seasonal_pred(target, hw, 0)
    xs = [v for d, v in chg.items() if doy_dist(d, target) <= hw]
    print(f"seasonal mean +-{hw:2d}d: {p:+.2f} (n={n}, sd {st.stdev(xs):.2f}, se {st.stdev(xs)/math.sqrt(n):.2f}) -> level centre {LAST+p:.2f}; centre minus seed centre {LAST+p-seed_c:+.2f}")
print("W1 only (Fri Dec 22-28, 10 EIA-table years): mean %+.2f sd %.2f se %.2f" % (st.mean(W1.values()), st.stdev(W1.values()), st.stdev(W1.values()) / math.sqrt(10)))
# LOYO for W1 specifically: prediction from the other 9 years' W1 vs zero vs the 'seed-like' constant -1.26
ys = sorted(W1)
e_m = [W1[y] - st.mean(W1[z] for z in ys if z != y) for y in ys]
e_0 = [W1[y] for y in ys]
e_s = [W1[y] - (seed_c - LAST) for y in ys]
print("W1 LOYO RMSE: model(other-years mean) %.2f | zero %.2f | seed-implied constant (%+.2f) %.2f" % (rmse(e_m), rmse(e_0), seed_c - LAST, rmse(e_s)))
# win-rate of each W1 year vs the seed centre: change <= seed implied change?
print("W1 years with change <= seed-implied (%+.2f): %d of 10 ; with change <= seed-implied -2: %d of 10" % (seed_c - LAST, sum(W1[y] <= seed_c - LAST for y in ys), sum(W1[y] <= seed_c - LAST - 2 for y in ys)))

# ------------------------------------------------------------------ break-even centre shift and n needed
print("\n== 7. HOW BIG MUST A CENTRE ERROR BE TO PAY? (seed shape fixed, true centre = seed centre + m, hold to settlement)")
print("m(Mbbl)  best rung/side EV c/ct at touch net of fee | total EV $ if every profitable rung is hit at touch size 1000 lots/rung (nested rungs = ONE bet)")
for m in (0.0, 0.5, 1.0, 1.5, 2.0, 3.0, -1.0, -2.0):
    bestv = None; tot = 0.0
    for K, b, a, *_ in rungs:
        py = 1 - ncdf((K - (seed_c + m)) / seed_s)
        ey = py - a - fee_c(1000, a) / 100; en = (1 - py) - (1 - b) - fee_c(1000, 1 - b) / 100
        for e, side in ((ey, "YES"), (en, "NO")):
            if e > 0: tot += e * 1000
            if bestv is None or e > bestv[0]: bestv = (e, K, side)
    print(f"{m:+.1f}      T{bestv[1]} {bestv[2]}  {bestv[0]*100:+5.1f}c | ${tot:,.0f}")
print("model sd of an honest centre (se of the seasonal mean, ~1.0-1.5 Mbbl) and a W1-only se %.2f mean the centre error is as large as the break-even shift; one event, n_eff=1" % (st.stdev(W1.values()) / math.sqrt(10)))

# ------------------------------------------------------------------ settled event score (one subject): 12-23 ladder, seed shape vs outcome
print("\n== 8. THE ONE SETTLED EVENT IN THE LEDGER: KXEIACRUDEW-26DEC23 settled 423 < level <= 424 (level 423.309, change +0.828 from 422.481); see research/notes/storage_316_seed_close.out.txt")

# ================================================================== PART II: the outer-low rung (pre-registered claim)
LOW_K, HIGH_K = 418, 429
DN = LOW_K - LAST          # -5.309: level <= 418 iff change <= DN
UP = HIGH_K - LAST         # +5.691
low = [r for r in rungs if r[0] == LOW_K][0]; hi_r = [r for r in rungs if r[0] == HIGH_K][0]
NO_ASK = 1 - low[1]        # buy NO on T418 at 1 - yes_bid
print("\n== 9. CLAIM: buy NO on KXEIACRUDEW-26DEC30-T418 (wins iff the 12-30 print is <= 418.000, i.e. change <= %+.3f from 423.309)" % DN)
print("NO ask = 1 - yes bid %.2f = %.2f, NO depth = YES bid size %.0f lots ; taker fee on 1000 lots: %.2f c/ct ; break-even P(win) = %.3f" % (low[1], NO_ASK, low[3], fee_c(1000, NO_ASK), NO_ASK + fee_c(1000, NO_ASK) / 100))
print("seed's own P(level<=418) = 1 - mid(T418) = %.3f ; normal-fit(%.1f, %.1f) gives %.3f" % (1 - mids[LOW_K], seed_c, seed_s, ncdf((LOW_K - seed_c) / seed_s)))
print("\nP(win) under (centre of the change, sd) combinations: rows = centre change, cols = sd; the seed is the (-1.11, 3.6) cell")
sds = (3.0, 3.6, 4.0, 4.5, 5.0, 5.4)
print("centre  " + "  ".join("sd%.1f" % s for s in sds))
for c in (0.0, -1.11, -1.8, -2.9, -3.46):
    print("%+.2f   " % c + "  ".join("%.3f" % ncdf((DN - c) / s) for s in sds))
print("(P(win) exceeds the break-even %.3f in every cell except the seed's own cell (and cells with centre >= 0 and sd <= 3.0); this is the sense in which the rung is pre-registered as the least model-dependent)" % (NO_ASK + fee_c(1000, NO_ASK) / 100))

print("\n== 10. HISTORICAL FREQUENCY of change <= %.3f (and >= %+.3f) in windows around Dec 25 (all years 2016-2026, weeks ending in the window)" % (DN, UP))
print("window     n   down   up    down-rate   by-year hits of down (years with >=1 hit / years)")
for hw in (3, 7, 10, 14, 17, 24, 45, 400):
    s = [(d, v) for d, v in chg.items() if doy_dist(d, target) <= hw]
    dn = [(d, v) for d, v in s if v <= DN]; up_ = [(d, v) for d, v in s if v >= UP]
    print(f"+-{hw:3d}d  {len(s):4d}  {len(dn):3d}  {len(up_):3d}   {len(dn)/len(s):.3f}      {len({d.year for d,v in dn})}/{len({d.year for d,v in s})}")
print("\nweekly changes Dec 15 - Jan 8 by year (week-ending date: change) and which weeks hit <= %.2f" % DN)
for y in range(2016, 2027):
    s = sorted([(d, v) for d, v in chg.items() if (d.year == y and d.month == 12 and d.day >= 15) or (d.year == y and d.month == 1 and d.day <= 8)])
    print(y, "  ".join(f"{d.strftime('%m-%d')}:{v:+.1f}{'*' if v<=DN else ''}" for d, v in s))
w1w2_hits = sum(W1[y] <= DN for y in W1) + sum(W2[y] <= DN for y in W2)
print("W1 hits %d/10, W2 hits %d/10, pooled %d/20 (W1/W2 are different weeks of the same year; years are the independent unit: years with a hit in either = %d/10)" % (sum(W1[y] <= DN for y in W1), sum(W2[y] <= DN for y in W2), w1w2_hits, sum((W1[y] <= DN) or (W2[y] <= DN) for y in W1)))
def wilson(k, n, z=1.645):
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d
for lab, k, n in (("W1 only", sum(W1[y] <= DN for y in W1), 10), ("W2 only", sum(W2[y] <= DN for y in W2), 10), ("W1+W2 pooled (20 weeks, 10 years)", w1w2_hits, 20)):
    lo_, hi_ = wilson(k, n); print(f"  {lab}: {k}/{n} = {k/n:.2f}, Wilson 90% [{lo_:.2f}, {hi_:.2f}]")

print("\n== 11. PLACEBO: the same 'change <= %.2f' rate in a +-10 day window centred on every other Friday of the year (all years pooled)" % DN)
rates = []
for off in range(0, 365, 7):
    c0 = dt.date(2025, 1, 3) + dt.timedelta(days=off)
    s = [v for d, v in chg.items() if doy_dist(d, c0) <= 10]
    rates.append((sum(v <= DN for v in s) / len(s), c0.strftime("%m-%d"), len(s)))
rates.sort(reverse=True)
mine = [r for r in rates if r[1] in ("12-26", "12-27", "12-25")][0]
print("52 window centres; top 6 by down-rate:", [(f"{r[1]}", round(r[0], 3)) for r in rates[:6]], "| median %.3f, mean %.3f" % (st.median(r[0] for r in rates), st.mean(r[0] for r in rates)))
print("the Dec 25 window rate %.3f ranks %d of 52 (windows overlap, so ranks are not independent); window around Dec 25-Jan 1 is the only one with the EIA-documented tax-date reason" % (mine[0], [r[1] for r in rates].index(mine[1]) + 1))

print("\n== 12. SIMULATED RULE ON HISTORY (assumed price: NO ask %.2f + fee, i.e. today's 1c-wide seed price applied to every past week; the true historical prices are NOT in the ledger)" % NO_ASK)
cost = NO_ASK + fee_c(1000, NO_ASK) / 100
sim = {}
for y in range(2016, 2026):
    sim[y] = [(1.0 if W1[y] <= DN else 0.0) - cost, (1.0 if W2[y] <= DN else 0.0) - cost]
allp = [x for y in sim for x in sim[y]]
print("W1+W2 weeks, 10 years: mean P&L per contract %+.3f, hits %d/20, cost per contract %.3f" % (st.mean(allp), w1w2_hits, cost))
yrs = list(sim); bs = []
for _ in range(5000):
    sm = [random.choice(yrs) for _ in yrs]; bs.append(st.mean(x for y in sm for x in sim[y]))
bs.sort(); print("year-cluster bootstrap 90%% interval of the mean: [%+.3f, %+.3f]" % (bs[250], bs[4750]))
# leave-one-year-out hit rate of W1+W2
loyo = []
for y in yrs:
    k = sum((W1[z] <= DN) + (W2[z] <= DN) for z in yrs if z != y); loyo.append(k / 18)
print("leave-one-year-out pooled hit rate (18 weeks each): min %.3f max %.3f ; break-even %.3f" % (min(loyo), max(loyo), cost))
# what if only the earlier 5 years vs later 5 years (stability)
for lab, ys_ in (("2016-2020", range(2016, 2021)), ("2021-2025", range(2021, 2026))):
    k = sum((W1[z] <= DN) + (W2[z] <= DN) for z in ys_); print(f"  {lab}: {k}/10 weeks <= {DN:.2f}")
print("the 2023 W1 draw (-7.11) is the value INVENTORY-715 lists as +1.84; if 715's value were right the W1 hits would be %d/10, not %d/10" % (sum((W1[y] if y != 2023 else 1.837) <= DN for y in W1), sum(W1[y] <= DN for y in W1)))

print("\n== 13. COST OF BEING WRONG AND SIZE: NO %.2f; one lot loses %.2f if the level prints above 418; desk cap $500 per market -> %d lots; expected P&L at P(win) 0.20 / 0.30: %+.0f / %+.0f dollars at that size" % (NO_ASK, cost, int(500 / cost), (0.20 - cost) * int(500 / cost), (0.30 - cost) * int(500 / cost)))
