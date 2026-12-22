"""INVENTORY-712 model: BLS average price of electricity (APU000072610, US city avg, NSA) for December 2026
vs the KXPOWERKWH-27JAN13 ladder.  Stdlib only, no network.  Run:  python3 -I inventory_2026_12_22b_powerkwh_model.py

Data: inventory_2026_12_22b_apu000072610.csv (hand-transcribed from the FRED data page via WebFetch, see its header).
Everything is in MILLS = tenths of a cent per kWh (0.194 $/kWh = 194 mills = 19.4 cents).  The series is published to
3 decimals, so it is an integer in mills and 'above 19.4c' means >= 195 mills.

Walk-forward discipline: a forecast of year Y's value uses only observations dated strictly before the target month's own
release (everything up to and including November of Y for a December target).  Seasonal means and error pmfs for year Y use
years < Y only.
"""
import csv, math, os, sys, statistics as st
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, "inventory_2026_12_22b_apu000072610.csv")

# ---------------------------------------------------------------- data
S = {}   # (year, month) -> mills, None if missing
for r in csv.reader(l for l in open(CSV) if not l.startswith("#")):
    y = int(r[0])
    for m in range(12):
        v = r[1 + m].strip()
        S[(y, m + 1)] = None if v in (".", "") else int(round(float(v) * 1000))
print("series rows:", len(S), " first", min(S), " last non-missing",
      max(k for k, v in S.items() if v is not None), "=", S[max(k for k, v in S.items() if v is not None)])

# cross-check against the second, independent fetch (Oct/Nov/Dec for 2005..2026) typed from that answer
CHK = """2005 102 102 102
2006 112 110 110
2007 117 115 115
2008 126 123 124
2009 126 124 124
2010 127 125 125
2011 130 128 127
2012 128 127 127
2013 132 130 131
2014 136 134 135
2015 136 134 133
2016 134 131 133
2017 137 136 136
2018 136 134 135
2019 136 133 133
2020 135 136 136
2021 142 142 142
2022 166 163 165
2023 169 168 169
2024 177 176 176
2025 . 189 189
2026 190 194 ."""
bad = 0
for line in CHK.splitlines():
    y, o, n, d = line.split()
    for mth, v in ((10, o), (11, n), (12, d)):
        exp = None if v == "." else int(v)
        if S[(int(y), mth)] != exp:
            bad += 1
            print("CROSS-CHECK MISMATCH", y, mth, S[(int(y), mth)], exp)
print("cross-check Oct/Nov/Dec 2005-2026 vs second fetch: mismatches =", bad)


def g(y, m):
    # month arithmetic
    while m < 1:
        y -= 1; m += 12
    while m > 12:
        y += 1; m -= 12
    return S.get((y, m))


# ---------------------------------------------------------------- section 1: what Nov -> Dec looks like
print("\n== 1. December minus November, mills (tenths of a cent), every year 1979-2025")
d_dn = {}
for y in range(1979, 2026):
    a, b = g(y, 11), g(y, 12)
    if a is not None and b is not None:
        d_dn[y] = b - a
cnt = Counter(d_dn.values())
print("distribution of Dec-Nov (n=%d):" % len(d_dn), dict(sorted(cnt.items())))
for lo, hi in ((1979, 2025), (1996, 2025), (2006, 2025), (2016, 2025)):
    v = [d_dn[y] for y in d_dn if lo <= y <= hi]
    print("  %d-%d n=%2d mean %+.2f sd %.2f  P(>=+1)=%.2f P(>=+2)=%.2f P(<=-1)=%.2f P(<=-2)=%.2f" % (
        lo, hi, len(v), st.mean(v), st.pstdev(v), sum(x >= 1 for x in v) / len(v), sum(x >= 2 for x in v) / len(v),
        sum(x <= -1 for x in v) / len(v), sum(x <= -2 for x in v) / len(v)))
print("last ten:", [(y, d_dn[y]) for y in range(2016, 2026)])

# ---------------------------------------------------------------- section 2: candidate models for Dec(Y), walk-forward
def seas_delta(y, m, n=10, same=False):
    """mean of (month m minus month m-1) over the n years before y  (years < y only)."""
    xs = []
    yy = y - 1
    while len(xs) < n and yy > 1979:
        a, b = g(yy, m - 1), g(yy, m)
        if a is not None and b is not None:
            xs.append(b - a)
        yy -= 1
    return st.mean(xs) if xs else 0.0


def fc_persist(y, m):                 # last published value
    return g(y, m - 1)


def fc_seas(y, m):                    # last value + trailing-10y mean of the same-month change
    a = g(y, m - 1)
    return None if a is None else a + seas_delta(y, m)


def fc_yoy(y, m):                     # same month last year * (last value / its year-ago value)
    a, a0, t0 = g(y, m - 1), g(y - 1, m - 1), g(y - 1, m)
    if None in (a, a0, t0):
        return None
    return t0 * a / a0


def fc_yoy3(y, m):                    # same month last year * mean of the last three year-over-year ratios
    rs = []
    for k in (1, 2, 3):
        a, a0 = g(y, m - k), g(y - 1, m - k)
        if a is not None and a0 is not None:
            rs.append(a / a0)
    t0 = g(y - 1, m)
    if not rs or t0 is None:
        return None
    return t0 * st.mean(rs)


def fc_mr(y, m):                      # seasonal delta plus a fraction of last month's surprise (reversal)
    a, b = g(y, m - 1), g(y, m - 2)
    if a is None or b is None:
        return None
    surprise = (a - b) - seas_delta(y, m - 1)
    return a + seas_delta(y, m) - MR_BETA * surprise


MR_BETA = 0.0
MODELS = {"persist": fc_persist, "seas10": fc_seas, "yoy": fc_yoy, "yoy3": fc_yoy3}


def fit_beta(upto_year, m=12, n=10):
    """OLS slope of (Dec-Nov - seasonal) on (Nov-Oct - seasonal), years < upto_year, last 25 years.  Only past data."""
    xs, ys = [], []
    for yy in range(max(1990, upto_year - 25), upto_year):
        a, b, c = g(yy, m), g(yy, m - 1), g(yy, m - 2)
        if None in (a, b, c):
            continue
        xs.append((b - c) - seas_delta(yy, m - 1))
        ys.append((a - b) - seas_delta(yy, m))
    if len(xs) < 8:
        return 0.0
    mx, my = st.mean(xs), st.mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    return 0.0 if sxx == 0 else sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx


print("\n== 2. walk-forward December forecasts, 2005-2025 (21 Decembers = 21 independent releases)")
YEARS = list(range(2005, 2026))
res = {k: [] for k in list(MODELS) + ["mr"]}
rows = []
for y in YEARS:
    act = g(y, 12)
    row = [y, g(y, 11), act]
    for k, f in MODELS.items():
        p = f(y, 12)
        res[k].append(None if p is None else act - p)
        row.append(None if p is None else round(p, 1))
    beta = fit_beta(y)
    MR_BETA = -beta   # fc_mr subtracts MR_BETA*surprise, i.e. adds beta*surprise (beta is the fitted slope)
    p = fc_mr(y, 12)
    res["mr"].append(None if p is None else act - p)
    row.append(None if p is None else round(p, 1)); row.append(round(beta, 2))
    rows.append(row)
print("year  nov  actual | persist seas10 yoy yoy3 mr | mr_beta")
for r in rows:
    print("%d  %s  %s | %s | %s" % (r[0], r[1], r[2], " ".join("%6s" % x for x in r[3:8]), r[8]))
print("\nmodel      n   mean_err   sd_err   MAE    RMSE   P(|e|<=1)  P(e>=+1) P(e<=-1)")
for k, e in res.items():
    ee = [x for x in e if x is not None]
    print("%-9s %3d  %+7.2f  %7.2f  %5.2f  %5.2f   %5.2f    %5.2f   %5.2f" % (
        k, len(ee), st.mean(ee), st.pstdev(ee), st.mean(abs(x) for x in ee), math.sqrt(st.mean(x * x for x in ee)),
        sum(abs(x) <= 1 for x in ee) / len(ee), sum(x >= 1 for x in ee) / len(ee), sum(x <= -1 for x in ee) / len(ee)))
# last-5-year subset
print("\nlast five Decembers (2021-2025) abs error, mills:")
for k in res:
    print("  %-8s" % k, [None if res[k][YEARS.index(y)] is None else round(res[k][YEARS.index(y)], 1) for y in range(2021, 2026)])

# ---------------------------------------------------------------- section 3: all-month one-step-ahead, same model classes
print("\n== 3. same one-step-ahead models for EVERY calendar month 2006-2026 (independent monthly releases)")
allerr = {k: [] for k in ("persist", "seas10", "yoy3")}
bymonth = {m: {k: [] for k in allerr} for m in range(1, 13)}
for y in range(2006, 2027):
    for m in range(1, 13):
        act = g(y, m)
        if act is None:
            continue
        for k, f in (("persist", fc_persist), ("seas10", fc_seas), ("yoy3", fc_yoy3)):
            p = f(y, m)
            if p is not None:
                allerr[k].append(act - p); bymonth[m][k].append(act - p)
for k, e in allerr.items():
    print("%-8s n=%3d mean %+.2f sd %.2f MAE %.2f  P(|e|<=1)=%.2f  P(|e|>=3)=%.3f" % (
        k, len(e), st.mean(e), st.pstdev(e), st.mean(abs(x) for x in e), sum(abs(x) <= 1 for x in e) / len(e),
        sum(abs(x) >= 3 for x in e) / len(e)))
print("seas10 by month: sd of one-step error (mills):", {m: round(st.pstdev(bymonth[m]["seas10"]), 2) for m in bymonth})
print("seas10 December-target errors in the pooled set (n=%d): sd %.2f, other-month sd %.2f" % (
    len(bymonth[12]["seas10"]), st.pstdev(bymonth[12]["seas10"]),
    st.pstdev([x for m in bymonth if m != 12 for x in bymonth[m]["seas10"]])))

# ---------------------------------------------------------------- section 4: forecast for Dec 2026 and the ladder
print("\n== 4. December 2026 forecast, given Nov 2026 = %d, Oct 2026 = %d (mills)" % (g(2026, 11), g(2026, 10)))
Y = 2026
fc = {k: f(Y, 12) for k, f in MODELS.items()}
beta_now = fit_beta(Y)
MR_BETA = -beta_now
fc["mr"] = fc_mr(Y, 12)
print("seasonal-delta Dec-Nov used (trailing 10y mean): %+.2f; fitted mean-reversion slope on last month's surprise: %+.2f" %
      (seas_delta(Y, 12), beta_now))
print("Nov-Oct 2026 = %+d vs seasonal Nov-Oct %+.2f -> surprise %+.2f" % (g(2026, 11) - g(2026, 10), seas_delta(Y, 11),
      (g(2026, 11) - g(2026, 10)) - seas_delta(Y, 11)))
for k, v in fc.items():
    print("  %-8s point %.1f mills" % (k, v))

# predictive pmfs: point forecast + empirical error pmf, rounded to the integer the publisher prints
def pmf_from(point, errs, lo=170, hi=230):
    c = Counter()
    for e in errs:
        c[int(math.floor(point + e + 0.5))] += 1
    n = len(errs)
    return {v: c[v] / n for v in range(lo, hi)}


def p_above(pm, K):    # P(published value > K mills)  == P(value >= K+1)
    return sum(p for v, p in pm.items() if v > K)


def normal_pmf(point, sd, lo=170, hi=230):
    cdf = lambda x: 0.5 * (1 + math.erf((x - point) / (sd * math.sqrt(2))))
    return {v: cdf(v + 0.5) - cdf(v - 0.5) for v in range(lo, hi)}


E_dec = {k: [x for x in res[k] if x is not None] for k in res}
E_pool = allerr
spec = {
    "seas10/Dec-only err (n=21)": (fc["seas10"], E_dec["seas10"]),
    "seas10/all-month err": (fc["seas10"], E_pool["seas10"]),
    "yoy3/Dec-only err": (fc["yoy3"], E_dec["yoy3"]),
    "yoy3/all-month err": (fc["yoy3"], E_pool["yoy3"]),
    "persist/Dec-only err": (fc["persist"], E_dec["persist"]),
    "mr/Dec-only err": (fc["mr"], E_dec["mr"]),
}
# ladder as quoted by the connector 2026-12-22 11:36-11:37Z (get_market, T-strikes in cents)
LADDER = {  # strike (cents) -> (yes_bid, yes_ask, bid_size, ask_size)
    18.8: (0.90, 0.99, 100, 103), 19.0: (0.89, 0.99, 100, 203), 19.2: (0.82, 0.92, 100, 100),
    19.4: (0.48, 0.58, 100, 100), 19.6: (0.11, 0.21, 100, 100), 19.8: (0.01, 0.11, 202, 100), 20.0: (0.01, 0.10, 102, 100)}
print("\nladder mids and the model pmfs.  P(YES) = P(published value > strike).")
hdr = "strike  bid/ask   mid  | " + " | ".join(n[:22] for n in spec)
print(hdr)
PM = {}
for name, (pt, errs) in spec.items():
    PM[name] = pmf_from(pt, errs)
PM["normal seas10 sd=0.9"] = normal_pmf(fc["seas10"], 0.9)
PM["normal yoy3 sd=1.4"] = normal_pmf(fc["yoy3"], 1.4)
for K, (b, a, bs, as_) in LADDER.items():
    Km = int(round(K * 10))
    print("%5.1f  %.2f/%.2f  %.3f | " % (K, b, a, (a + b) / 2) + " | ".join("%22.3f" % p_above(PM[n], Km) for n in spec) +
          "  | normals %.3f %.3f" % (p_above(PM["normal seas10 sd=0.9"], Km), p_above(PM["normal yoy3 sd=1.4"], Km)))

# market-implied pmf from mids (monotone clean-up not applied; shown raw)
mids = {K: (v[0] + v[1]) / 2 for K, v in LADDER.items()}
print("\nmarket mid P(value > K): ", {K: round(m, 3) for K, m in mids.items()})
print("market-implied bin masses from mids (cent bins): <=19.0: %.2f  19.1-19.2: %.2f  19.3-19.4: %.2f  19.5-19.6: %.2f  19.7-19.8: %.2f  >=19.9: %.2f" % (
    1 - mids[19.0], mids[19.0] - mids[19.2], mids[19.2] - mids[19.4], mids[19.4] - mids[19.6], mids[19.6] - mids[19.8], mids[19.8]))
# crude market-implied mean: bin midpoints
bins = [(18.9, 1 - mids[19.0]), (19.15, mids[19.0] - mids[19.2]), (19.35, mids[19.2] - mids[19.4]),
        (19.55, mids[19.4] - mids[19.6]), (19.75, mids[19.6] - mids[19.8]), (19.95, mids[19.8])]
print("market-implied mean of the published value (bin-midpoint approx): %.2f cents; median sits between 19.4 and 19.6" % (
    sum(v * p for v, p in bins) / sum(p for v, p in bins)))

# ---------------------------------------------------------------- section 5: edge net of fees at the touch
def fee(C, P):   # taker fee in dollars: 0.07*C*P*(1-P) rounded UP to the next cent (series KXPOWERKWH: quadratic, m=1.0)
    return math.ceil(round(0.07 * C * P * (1 - P) * 100, 9)) / 100.0


print("\n== 5. taker edge at the touch, net of the fee, 100 contracts (fee = ceil-to-cent of 0.07*C*P*(1-P), $)")
print("model fairs below are P(YES); BUY YES at ask needs fair-ask-fee/C>0; BUY NO at 1-bid needs (1-fair)-(1-bid)-fee/C>0")
choose = ["seas10/Dec-only err (n=21)", "seas10/all-month err", "yoy3/all-month err", "mr/Dec-only err", "persist/Dec-only err"]
print("strike | side  px   fee/ct | " + " | ".join(n[:16] for n in choose))
for K, (b, a, bs, as_) in LADDER.items():
    Km = int(round(K * 10))
    for side, px in (("YES", a), ("NO", 1 - b)):
        C = 100
        f = fee(C, px) / C
        cells = []
        for n in choose:
            pY = p_above(PM[n], Km)
            fair = pY if side == "YES" else 1 - pY
            cells.append("%+.3f" % (fair - px - f))
        print("%5.1f  | %s %.2f  %.3f | " % (K, side, px, f) + " | ".join("%16s" % c for c in cells))

# ---------------------------------------------------------------- section 6: power / minimum detectable effect
print("\n== 6. power: how many dated releases can this ever be judged on?")
for edge in (0.05, 0.10, 0.15, 0.20):
    sd = 0.5
    n = ((1.96 + 0.84) * sd / edge) ** 2
    print("  true edge %.2f/contract, sd per binary settlement ~0.5, one-sided 5%%, 80%% power: n = %.0f independent releases" % (edge, n))
print("  The ladder is ONE subject per month (all strikes of one release), so the count of independent releases is the number of monthly")
print("  CPI average-price releases traded: at most 12 per year, and a month's ladder only counts once.")
print("  P(model beats market on a single release by luck) is computed in the idea file from the pmfs above.")
