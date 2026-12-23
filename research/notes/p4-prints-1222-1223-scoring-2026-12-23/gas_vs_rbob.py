"""AAA gas up-days (12-22, 12-23) versus the RBOB perp at 4-8 day lags. Descriptive, in-sample, 8 days; no model is fitted.
RBOB daily close = last candle with ts <= 22:00Z of the day (candle ts read as END of hour; the 405/406 convention), weekends forward-filled.
AAA = bin midpoint (gas_prints_ext.csv; 12-19/12-20 are AAA-page figures, 12-17/12-18 are 2c-wide ladder brackets).
Run from the repo root:  python3 -I research/notes/p4-prints-1222-1223-scoring-2026-12-23/gas_vs_rbob.py
"""
import json, csv, bisect, datetime as dt, os, statistics as st, math
UTC = dt.timezone.utc; H = os.path.dirname(os.path.abspath(__file__)) + '/'
A = {r['date'][5:]: float(r['mid']) for r in csv.DictReader(open(H + 'gas_prints_ext.csv'))}
rb = [(c[0], c[4]) for c in json.load(open('data/cache/perp_candles.json'))['candles']['KXRBOBFUTURE']]; ts = [t for t, _ in rb]
def R(day):
    t = dt.datetime(2026, int(day[:2]), int(day[3:]), 22, tzinfo=UTC).timestamp(); i = bisect.bisect_right(ts, t) - 1; return rb[i][1]
def sh(day, n): return (dt.date(2026, int(day[:2]), int(day[3:])) - dt.timedelta(days=n)).strftime('%m-%d')
days = ['12-17', '12-18', '12-19', '12-20', '12-21', '12-22', '12-23']
print('RBOB 22Z closes:', {d: round(R(d), 4) for d in ['12-10', '12-11', '12-14', '12-15', '12-16', '12-17', '12-18', '12-21', '12-22']})
print('  12-15 -> 12-21: %+.2fc ; 12-15 -> 12-22: %+.2fc' % ((R('12-21') - R('12-15')) * 100, (R('12-22') - R('12-15')) * 100))
print('\n## 1. AAA daily change vs the RBOB daily change L days earlier (cents); level margin = AAA(d) - RBOB(d-L)')
print('day   AAA      dAAA |  dRBOB(d-5)  (d-6)  (d-7) |  margin L4    L5    L6    L7    L8')
dA = {}; dR = {L: {} for L in (4, 5, 6, 7, 8)}; mg = {L: {} for L in range(3, 10)}
for d in days:
    p = sh(d, 1); dA[d] = (A[d] - A[p]) * 100
    for L in dR: dR[L][d] = (R(sh(d, L)) - R(sh(d, L + 1))) * 100
    for L in mg: mg[L][d] = A[d] - R(sh(d, L))
    print('%s  %.4f  %+5.2f |  %+7.2f %+7.2f %+7.2f |  %s' % (d, A[d], dA[d], dR[5][d], dR[6][d], dR[7][d], ' '.join('%.3f' % mg[L][d] for L in (4, 5, 6, 7, 8))))
print('\n## 2. Lag-6 retail margin: the 405 fit window (12-17..12-21) against the two new days')
for lab, ds in (('12-17..12-21 (405 window)', days[:5]), ('12-22..12-23 (new)', days[5:]), ('12-17..12-23 (all 7)', days)):
    row = []
    for L in range(3, 10):
        x = [mg[L][d] for d in ds]; row.append('L%d %.3f sd %.2fc' % (L, st.mean(x), (st.pstdev(x) * 100)))
    print('  %-26s ' % lab + ' | '.join(row))
print('  405 stated: lag-6 margin 1.004..1.027 on 12-17..12-21, sd 0.82c; lag 5 sd 3.65c, lag 7 4.27c, lag 4 5.92c')
print('  lag with smallest sd of the margin over the 7 days:', min(range(3, 10), key=lambda L: st.pstdev([mg[L][d] for d in days])), '; by lag, sd (c):', {L: round(st.pstdev([mg[L][d] for d in days]) * 100, 2) for L in range(3, 10)})
print('\n## 3. The two up-days against what lag-L pass-through asked for')
cum = (A['12-23'] - A['12-21']) * 100
print('  AAA 12-21 -> 12-23: %+.2fc (bin mids; %+.2fc if 12-21 = page figure 3.3403)' % (cum, (A['12-23'] - 3.3403) * 100))
for L in (5, 6, 7):
    w = (R(sh('12-23', L)) - R(sh('12-21', L))) * 100
    print('  L=%d: RBOB(d-L) moved %+.2fc over the same two days (%s -> %s); ratio retail/wholesale %.3f' % (L, w, sh('12-21', L), sh('12-23', L), cum / w))
print('  implied k_up per day = dAAA / (RBOB(d-L) + m - AAA(d-1)), only where the gap is positive (cells: margin m x lag L); gap in cents in brackets')
print('  m \\ L        ' + '     '.join('L%d 12-22 / 12-23' % L for L in (5, 6, 7)))
for m in (0.90, 0.93, 1.00, 1.014):
    cells = []
    for L in (5, 6, 7):
        c = []
        for d in ('12-22', '12-23'):
            gap = R(sh(d, L)) + m - A[sh(d, 1)]
            c.append('n/a(%+.1f)' % (gap * 100) if gap <= 0 else '%.3f(%.1f)' % (dA[d] / 100 / gap, gap * 100))
        cells.append(' / '.join(c))
    print('  %.3f        ' % m + '   '.join('%-24s' % x for x in cells))
print('  reference speeds: P4/EIA k_up 0.05; 406 EB/EA k_up 0.15 / 0.20; 405 slew cap 1.15c/day; fall phase mean %.2fc/day over %d down-days' % (st.mean([x for x in [(A[b] - A[a]) * 100 for a, b in zip(sorted(A)[:-1], sorted(A)[1:])] if x < -0.25]), sum(1 for a, b in zip(sorted(A)[:-1], sorted(A)[1:]) if (A[b] - A[a]) * 100 < -0.25)))
print('\n## 4. Correlation of the daily AAA change with the L-lagged RBOB daily change, 12-17..12-23 (7 obs; weekends forward-filled give zeros; descriptive only)')
def corr(x, y):
    mx, my = st.mean(x), st.mean(y); sxx = sum((a - mx) ** 2 for a in x); syy = sum((b - my) ** 2 for b in y)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(sxx * syy) if sxx > 0 and syy > 0 else float('nan')
for L in (4, 5, 6, 7, 8):
    print('  L=%d: corr %+.2f (n=7, 95%% band for no relation about +-0.75)' % (L, corr([dA[d] for d in days], [dR[L][d] for d in days])))
print('\n## 5. Wholesale after the last print: RBOB 22Z close 12-22 = %.4f; the perp then fell on 12-23 (30-min bar refs below; frame 16:14Z ref 2.4707). Lag 5-7 days lands this fall on AAA 12-28..12-30.' % R('12-22'))
b = json.load(open('data/meta/perp_bars.json'))['KXRBOBFUTURE']
for t, mid, ref, sp, op in b:
    h = dt.datetime.fromtimestamp(t, UTC)
    if h.day == 23 and h.minute == 30 and h.hour in (1, 5, 8, 11, 14, 15): print('   bar', h.strftime('%m-%d %H:%M'), 'ref', ref)
