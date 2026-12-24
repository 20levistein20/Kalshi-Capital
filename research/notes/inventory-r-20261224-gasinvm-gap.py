"""inventory-r-20261224: KXEIAGASINVM (end-Nov-2026 total gasoline stocks, series MGTSTUS1) vs the weekly total-gasoline path.
Gap_m = monthly MGTSTUS1 (= MGFSTUS1 + MBCSTUS1) minus weekly WGTSTUS1 linearly interpolated to the last calendar day of the month.
Inputs: the three CSVs in this directory (EIA pages opened 2026-12-24). stdlib only. Run: python3 -I <this> <dir>"""
import csv, sys, math, datetime as dt, statistics as st, random
D = sys.argv[1] if len(sys.argv) > 1 else "."
def rd(fn):
    return [r for r in csv.reader(l for l in open(f"{D}/{fn}") if not l.startswith("#"))]
W = {}
for fn in ("inventory-r-20261224-wgtstus1-weekly-2014-2018.csv", "inventory-r-20261224-wgtstus1-weekly-2019-2026.csv"):
    for r in rd(fn)[1:]:
        W[dt.date.fromisoformat(r[0])] = float(r[1])
wk = sorted(W)
M = {}
for r in rd("inventory-r-20261224-monthly-gasoline-inputs.csv")[1:]:
    if r[0].isdigit(): M[(int(r[0]), int(r[1]))] = float(r[2]) + float(r[3])
def interp(d):
    lo = max(x for x in wk if x <= d); hi = min((x for x in wk if x >= d), default=None)
    if hi is None: return None
    if lo == hi: return W[lo], 0, (d - lo).days
    f = (d - lo).days / (hi - lo).days
    return W[lo] + f * (W[hi] - W[lo]), (d - lo).days, (hi - d).days
def eom(y, m):
    return (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1))
rows = []
for (y, m) in sorted(M):
    d = eom(y, m)
    if d < wk[0]: continue
    r = interp(d)
    if r is None: continue
    rows.append((y, m, M[(y, m)], r[0], M[(y, m)] - r[0]))
g = [r[4] for r in rows]
print("n months with gap:", len(g), "first", rows[0][:2], "last", rows[-1][:2])
print("gap (kbbl) mean %.0f sd %.0f min %.0f max %.0f; share>0 %.2f" % (st.mean(g), st.stdev(g), min(g), max(g), sum(x > 0 for x in g) / len(g)))
for per, lab in (((2015, 2018), "2015-18"), ((2019, 2022), "2019-22"), ((2023, 2026), "2023-26")):
    s = [r[4] for r in rows if per[0] <= r[0] <= per[1]]
    print("  %s n=%d mean %.0f sd %.0f" % (lab, len(s), st.mean(s), st.stdev(s)))
print("by calendar month (mean, sd, n):")
for m in range(1, 13):
    s = [r[4] for r in rows if r[1] == m]
    print("  m%02d mean %7.0f sd %6.0f n=%d" % (m, st.mean(s), st.stdev(s), len(s)), [round(x) for x in s])
print("2026 gaps:", [(r[1], round(r[4])) for r in rows if r[0] == 2026])
# lag-1 autocorr of gap (consecutive months)
a = g[:-1]; b = g[1:]
ma, mb = st.mean(a), st.mean(b)
ac = sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
print("lag-1 autocorr of gap %.2f (n=%d pairs)" % (ac, len(a)))
# walk-forward predictors of next gap (min 24 months)
res = {"all-mean": [], "trail12": [], "trail6": [], "last": [], "zero": [], "same-month-mean": []}
for i in range(24, len(rows)):
    prev = g[:i]; act = g[i]
    res["all-mean"].append(act - st.mean(prev)); res["trail12"].append(act - st.mean(prev[-12:])); res["trail6"].append(act - st.mean(prev[-6:]))
    res["last"].append(act - prev[-1]); res["zero"].append(act)
    sm = [r[4] for r in rows[:i] if r[1] == rows[i][1]]
    res["same-month-mean"].append(act - st.mean(sm))
print("walk-forward gap prediction error (kbbl), n=%d" % (len(rows) - 24))
for k, v in res.items(): print("  %-16s rmse %6.0f  mean err %6.0f" % (k, math.sqrt(sum(x * x for x in v) / len(v)), st.mean(v)))
# Nov 2026 anchor
wn = interp(dt.date(2026, 11, 30)); print("weekly interpolated to 2026-11-30: %.0f (Nov-27 %.0f, Dec-4 %.0f)" % (wn[0], W[dt.date(2026, 11, 27)], W[dt.date(2026, 12, 4)]))
print("Nov-only gaps:", [(r[0], round(r[4])) for r in rows if r[1] == 11])
# model fair P(total < K) with normal(anchor + gap_mu, sd)
def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
quotes = {  # connector get_event_odds 2026-12-24T06:27:33Z, YES = 'below K'
 230: (0.89, 0.99), 225: (0.65, 0.73), 220: (0.08, 0.16), 215: (0.02, 0.10), 210: (0.01, 0.11), 205: (0.03, 0.10), 200: (0.01, 0.08), 195: (0.01, 0.05)}
def fee_c(p): return math.ceil(0.07 * 100 * p * (1 - p) * 100 - 1e-9) / 100.0 / 100.0  # per contract: fee on a 100-lot rounded UP to the cent, /100
scen = {
 "A all-sample gap": (st.mean(g), st.stdev(g)),
 "B trailing-12 gap": (st.mean(g[-12:]), st.stdev(g[-12:])),
 "C 2023-26 gap": (st.mean([r[4] for r in rows if r[0] >= 2023]), st.stdev([r[4] for r in rows if r[0] >= 2023])),
 "D Nov-only gap": (st.mean([r[4] for r in rows if r[1] == 11]), st.stdev([r[4] for r in rows if r[1] == 11])),
 "E zero gap (weekly = settlement)": (0.0, st.stdev(g)),
}
print("\nscenario centre (Mbbl) / sd:")
for k, (mu, sd) in scen.items(): print("  %-34s centre %.2f sd %.2f (gap mu %.2f)" % (k, (wn[0] + mu) / 1000, sd / 1000, mu / 1000))
print("\nfair P(YES = total<K) per scenario vs quote bid/ask; edge = fair - ask - fee (buy YES), or bid - fair - fee_NO (buy NO at 1-bid, edge = (1-fair)-(1-bid)-fee)")
print("K   bid  ask | " + " | ".join(k[:1] for k in scen) + " | net YES edge @ask per scen | net NO edge @(1-bid) per scen")
for K in sorted(quotes, reverse=True):
    bd, ak = quotes[K]
    fairs = []
    for k, (mu, sd) in scen.items():
        fairs.append(ncdf((K * 1000 - (wn[0] + mu)) / sd))
    ye = ["%+.3f" % (f - ak - fee_c(ak)) for f in fairs]; ne = ["%+.3f" % ((1 - f) - (1 - bd) - fee_c(1 - bd)) for f in fairs]
    print("%d  %.2f %.2f | %s | %s | %s" % (K, bd, ak, " ".join("%.3f" % f for f in fairs), " ".join(ye), " ".join(ne)))
# ladder-implied centre from mids 225,220 (and 230)
def mid(K): return sum(quotes[K]) / 2
print("\nladder mids: ", {K: round(mid(K), 3) for K in sorted(quotes)})
