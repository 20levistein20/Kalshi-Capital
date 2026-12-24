"""STORAGE-316: base-rate check of the 12-30 KXEIACRUDEW seed ladder against the 2026 weekly-change record ("weekly change is small" / longshot check).
Run from the repo root:   python3 -I research/notes/storage_316_tail_baserate.py      (no network)
Data: (1) the connector read research/notes/storage_316_eiacrudew_26dec30_read.json (2026-12-24T10:23:16Z, 12 rungs, 200 lots a side);
      (2) the 50 first-print weekly commercial-crude changes of 2026 (week ending 2026-01-02 .. 2026-12-11), the `wk` list used by
          research/notes/inventory_crude_surprise_2026-12-21.py and storage307 (typed by another researcher from the mql5 EIA calendar page;
          I could NOT re-open that page: PROVENANCE_REQUIRED). Cross-check I did make: the search-result title "US EIA Crude Oil Inventories 2.361M vs Exp. 1.5M
          (Prev. 3.288M)" (newsquawk, Dec 4 week) matches list entries +2.362 and +3.288; oilandgas360 (opened) gives -2.1 for the Dec 11 week = -2.074.
      (3) last level 423.309 (week ending 12-18), repo note p7-eia-spr-scored-2026-12-23.md; settled bracket 423 < level <= 424 from connector results.
"""
import json, math, os, importlib.util, statistics as st
ROOT = os.getcwd()
spec = importlib.util.spec_from_file_location('fees', os.path.join(ROOT, 'engine/fees.py')); fees = importlib.util.module_from_spec(spec); spec.loader.exec_module(fees)
Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
wk = [-3.832, 3.391, 3.602, -2.295, -3.455, 8.530, -9.014, 15.989, 3.475, 3.824, 6.156, 6.926, 5.451, 3.081, -0.913, 1.925, -6.234, -2.313, -4.306,
      -7.863, -3.327, -7.974, -7.227, -8.263, -6.088, -3.775, 2.998, -1.692, 2.010, -7.167, 2.479, 17.423, 4.405, 0.095, -4.450, -0.391, -0.640,
      2.969, 0.922, -3.186, -8.557, -3.060, -1.892, -0.865, 4.657, 3.380, 1.109, 3.288, 2.362, -2.074]
L = 423.309
d = json.load(open(os.path.join(ROOT, 'research/notes/storage_316_eiacrudew_26dec30_read.json')))
book = {}
for m in d['markets']:
    k = int(m['ticker'].split('-T')[-1]); book[k] = (float(m['yes_bid_dollars']), float(m['yes_ask_dollars']))
n = len(wk)
print('weekly changes 2026: n=%d mean %+.2f sd %.2f median %+.2f  mean|d| %.2f  share |d|<=2: %.0f%%  |d|>5.5: %.0f%%  max %+.1f min %+.1f' % (
    n, st.mean(wk), st.stdev(wk), st.median(wk), st.mean(abs(x) for x in wk), 100 * sum(abs(x) <= 2 for x in wk) / n, 100 * sum(abs(x) > 5.5 for x in wk) / n, max(wk), min(wk)))
def wilson(k, n, z=1.645):
    p = k / n; den = 1 + z * z / n; c = (p + z * z / (2 * n)) / den; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h
print('\nrung | seed mid P(>K) | empirical P(change > K-%.3f) (k/50, Wilson 90%%) | edge of best side after 5c half spread + fee (200 lots)' % L)
rows = []
for K in sorted(book):
    b, a = book[K]; mid = (a + b) / 2
    thr = K - L
    k = sum(x > thr for x in wk)
    lo, hi = wilson(k, n); pe = k / n
    # best side at the touch: YES at ask a (win prob pe) or NO at 1-b (win prob 1-pe)
    ny = 200 * (pe - a) - fees.kalshi_fee(a, 200); nn = 200 * ((1 - pe) - (1 - b)) - fees.kalshi_fee(1 - b, 200)
    side, net = ('YES', ny / 200) if ny >= nn else ('NO', nn / 200)
    rows.append((K, mid, pe, lo, hi, side, net))
    print(' T%d | %.2f | %.2f  (%d/%d; %.2f-%.2f) | best %s %+.1fc/ct   (hurdle: spread %.0fc/2 + fee ~1.7c)' % (K, mid, pe, k, n, lo, hi, side, 100 * net, 100 * (a - b)))
inside = sum(r[3] <= r[1] <= r[4] for r in rows)
print('seed mid inside the empirical Wilson-90%% band on %d of %d rungs; best net over all 24 sides: %+.1fc/ct (rung T%d %s)' % (
    inside, len(rows), 100 * max(r[6] for r in rows), max(rows, key=lambda r: r[6])[0], max(rows, key=lambda r: r[6])[5]))
print('mean |seed mid - empirical| over the 12 rungs: %.3f' % st.mean(abs(r[1] - r[2]) for r in rows))
# seasonal-shifted comparison: shift all changes by (seed implied mean - sample mean)
print('\nseed-implied mean change at its centre 422.05: %+.2f  |  2026 sample mean %+.2f  |  repo note INVENTORY-715 W1 (Dec 22-28 week) 12-year mean -2.07 (sd 3.94)' % (422.05 - L, st.mean(wk)))
# robust: without the two +16/+17 outliers
w2 = [x for x in wk if abs(x) < 15]
print('without the two |d|>15 weeks: n=%d mean %+.2f sd %.2f' % (len(w2), st.mean(w2), st.stdev(w2)))

# seasonally matched base rate: first print of the year-end week W1 (Fri Dec 22-28), 2014-2025, the list in research/notes/inventory-715-yearend-draw.py
# (its sources were pages that author opened: oilandgas360, ogj, streetinsider, fedprimerate, S&P, dtnpf, argaam, okenergytoday, rigzone; I did not re-open them)
w1 = [-1.754, 2.629, 0.600, -4.600, 0.000, -11.500, -6.060, -3.600, 0.700, 1.837, -1.200, -1.900]
print('\nSEASONALLY MATCHED base rate W1 (n=%d years): mean %+.2f sd %.2f (matches INVENTORY-715 -2.07 / 3.94)' % (len(w1), st.mean(w1), st.stdev(w1)))
print('rung | seed mid | 2026-all-weeks emp | W1 matched emp (k/12, Wilson 90%) | best-side net vs 2026-all | best-side net vs W1')
for K in sorted(book):
    b, a = book[K]; thr = K - L
    pa = sum(x > thr for x in wk) / len(wk); k1 = sum(x > thr for x in w1); p1 = k1 / len(w1); lo, hi = wilson(k1, len(w1))
    def bestnet(pe):
        ny = 200 * (pe - a) - fees.kalshi_fee(a, 200); nn = 200 * ((1 - pe) - (1 - b)) - fees.kalshi_fee(1 - b, 200)
        return max(ny, nn) / 200
    print(' T%d | %.2f | %.2f | %.2f (%d/12; %.2f-%.2f) | %+.1fc | %+.1fc' % (K, (a + b) / 2, pa, p1, k1, lo, hi, 100 * bestnet(pa), 100 * bestnet(p1)))
rw = [(K, max(0, 0)) for K in book]
print('-> the sign of the "edge" on the upper wing (T424-T426) flips with the base rate chosen: 2026 all weeks says YES is cheap by up to ~15c, the seasonally matched year-end weeks say the seed is fair-to-rich. The 2026 all-weeks base rate is not seasonally matched (Feb-Jun builds of +15..+17), so it is the wrong comparison; the matched one has n=12 and a 90% band of +-20c per rung.')
need = lambda p, h: math.ceil((1.645 ** 2) * p * (1 - p) / h ** 2)
print('independent seasonally matched weeks needed to pin one rung probability to +-7c (the hurdle) at p=0.25: %d ; at p=0.5: %d. One WPSR print = one independent observation (the 12 rungs of a print are one subject), so the base-rate route cannot be validated on this ledger inside two years.' % (need(.25, .07), need(.5, .07)))
print('\nPOWER: with n=50 weeks the Wilson-90%% half-width at p=0.25 is about %.0fc per rung, larger than any per-contract net above.' % (100 * (wilson(12, 50)[1] - wilson(12, 50)[0]) / 2))
