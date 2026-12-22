"""STORAGE-307: how much of the weekly EIA crude stock change does the Tuesday API print carry? Read-only; python3 -I <this>
INPUTS (typed from pages opened 2026-12-22, none from memory):
 EIA weekly commercial crude change, 2026, week index i = (week-ending Friday - 2026-01-02)/7: the `wk` list of research/notes/inventory_crude_surprise_2026-12-21.py
   (mql5 Actual column + two newsquawk titles; that note's provenance). Only indices 24..49 are used here.
 API weekly crude change (mb), release date -> the Friday week it covers = release date minus 4 days (Tue) :
   Oct 14..Dec 15 2026: myfxbook.com/forex-economic-calendar/united-states/api-crude-oil-stock-change (10 rows, opened) and wealthbranch.com/calendar/economic/us/api-crude-oil-stock-change (same numbers except Dec 1: wealthbranch -0.41, myfxbook -1.191; Dec 8 'previous' -1.19 on both supports -1.191).
   Jun 30..Sep 29 2026: wealthbranch only. Chain check (row actual == next row's 'previous') passes except Aug 18 (actual -3.28, next previous -0.33) -> that week EXCLUDED; Jul 14 actual n/a (next previous -0.56) -> EXCLUDED from main, shown as sensitivity.
"""
import statistics as st, math, datetime as dt
wk = [-3.832, 3.391, 3.602, -2.295, -3.455, 8.530, -9.014, 15.989, 3.475, 3.824, 6.156, 6.926, 5.451, 3.081, -0.913, 1.925, -6.234, -2.313, -4.306,
      -7.863, -3.327, -7.974, -7.227, -8.263, -6.088, -3.775, 2.998, -1.692, 2.010, -7.167, 2.479, 17.423, 4.405, 0.095, -4.450, -0.391, -0.640,
      2.969, 0.922, -3.186, -8.557, -3.060, -1.892, -0.865, 4.657, 3.380, 1.109, 3.288, 2.362, -2.074]
assert len(wk) == 50
api = {  # release date: API actual
 '2026-06-30': -6.07, '2026-07-07': -0.40, '2026-07-21': 2.60, '2026-07-28': 3.30, '2026-08-04': 2.69, '2026-08-11': 9.07,
 '2026-08-25': 4.20, '2026-09-01': -2.60, '2026-09-09': -0.30, '2026-09-15': 7.14, '2026-09-22': 1.79, '2026-09-29': 1.02,
 '2026-10-06': -2.09, '2026-10-14': -11.1, '2026-10-20': -4.93, '2026-10-27': -2.031, '2026-11-03': -5.267, '2026-11-10': 9.0,
 '2026-11-17': 5.3, '2026-11-24': 0.126, '2026-12-01': -1.191, '2026-12-08': 2.231, '2026-12-15': -1.432}
sens = {'2026-07-14': -0.56}
# consensus (actual - expected) pairs: label = week-ending Friday; expected EIA consensus (newsquawk headlines)
exp = {'2026-09-18': -0.6, '2026-09-25': -0.3, '2026-10-02': 1.7, '2026-10-09': -0.3, '2026-11-06': -1.1, '2026-11-13': -0.5, '2026-11-27': -0.4, '2026-12-04': 1.3, '2026-12-11': 0.9}
base = dt.date(2026, 1, 2)
def pairs(d):
    out = []
    for k, a in sorted(d.items()):
        r = dt.date.fromisoformat(k); fri = r - dt.timedelta(days=(r.weekday() - 4) % 7)  # most recent Friday before release
        i = (fri - base).days // 7
        out.append((fri.isoformat(), i, a, wk[i]))
    return out
def fit(p, label):
    x = [q[2] for q in p]; y = [q[3] for q in p]; n = len(p)
    mx, my = st.mean(x), st.mean(y)
    sxx = sum((a - mx) ** 2 for a in x); sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    b = sxy / sxx; a0 = my - b * mx
    res = [yy - (a0 + b * xx) for xx, yy in zip(x, y)]
    s = math.sqrt(sum(r * r for r in res) / (n - 2)); se = s / math.sqrt(sxx)
    r = sxy / math.sqrt(sxx * sum((b2 - my) ** 2 for b2 in y))
    same = sum(1 for xx, yy in zip(x, y) if xx * yy > 0)
    print('%-34s n=%2d slope %.3f (se %.3f) intercept %+.2f  resid sd %.2f  corr %.2f  sd(EIA) %.2f sd(API) %.2f  same-sign %d/%d  rms(EIA-API) %.2f' % (
        label, n, b, se, a0, s, r, st.stdev(y), st.stdev(x), same, n, math.sqrt(sum((yy - xx) ** 2 for xx, yy in zip(x, y)) / n)))
    return b, a0, s
P = pairs(api)
print('pairs (week ending, idx, API, EIA):'); [print('  ', q) for q in P]
b, a0, s = fit(P, 'main (Jun30-Dec15, ex Aug18, Jul14)')
fit([q for q in P if q[0] >= '2026-10-09'], 'Oct 9 - Dec 11 only (2 sources agree)')
fit(pairs({**api, **sens}), 'sensitivity: + Jul 14')
print('\nSURPRISE vs API (EIA actual - consensus on API):')
S = [(w, a, wk[i], wk[i] - exp[w]) for (w, i, a, _) in P if w in exp]
x = [q[1] for q in S]; y = [q[3] for q in S]; n = len(S)
mx, my = st.mean(x), st.mean(y); sxx = sum((u - mx) ** 2 for u in x); sxy = sum((u - mx) * (v - my) for u, v in zip(x, y)); bb = sxy / sxx
res = [v - (my + bb * (u - mx)) for u, v in zip(x, y)]
print('  n=%d slope %.3f  se %.3f  resid sd %.2f  sd(surprise) %.2f  corr %.2f' % (n, bb, math.sqrt(sum(r * r for r in res) / (n - 2) / sxx), math.sqrt(sum(r * r for r in res) / (n - 2)), st.stdev(y), sxy / math.sqrt(sxx * sum((v - my) ** 2 for v in y))))
for q in S: print('  ', q)
print('\nWhat the ladder would have to move: ladder sd (KXEIACRUDEW fit) 3.40 (earlier note); shift = slope * (API - API consensus)')
for sl in (0.3, 0.5, 0.7):
    print('  slope %.1f: API surprise 3.0 -> centre shift %.1f; P(level>K) at K=centre+0 changes by %.0f c (normal, sd 3.4)' % (sl, sl * 3.0, 100 * (0.5 - 0.5 * (1 - math.erf((sl * 3.0) / 3.4 / math.sqrt(2))) ) ))
