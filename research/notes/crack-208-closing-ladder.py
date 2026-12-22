"""CRACK-208 - does a one-day pass-through / persistence forecast beat the CLOSING KXDIESELD ladder?

PRE-DECLARED (written before the persistence benchmark below was computed; the ladder prices in the fixture
were read first, the benchmark second):
  Test    : on the event-days in research/notes/crack-208-closing-ladder.json, the ladder's closing probability on the
            realised 0.5c print bin is m = P(>lo) - P(>hi).  Benchmarks (fit only on days strictly before each date):
            RW (print = previous print) and PERS (previous print + mean of the previous 5 daily changes), and the same
            with AR(1)-shrunk drift (0.5 x). hit = benchmark lands in the realised 0.5c bin.
  Pass bar for an edge idea : benchmark hit-rate >= mean(m) - 0.10 (so a model can see the print as well as the ladder).
  Kill    : mean(m) >= 0.80 and best benchmark hit-rate <= 0.40  ->  REJECT (no 1-day pass-through edge at the close).
  Clusters: one cluster = one event-day; trending days are serially dependent, so the effective n is below the count.
Reads only repo files.  Run: python3 -I research/notes/crack-208-closing-ladder.py
"""
import csv, json, math, os
HERE = os.path.dirname(os.path.abspath(__file__))
fx = json.load(open(os.path.join(HERE, 'crack-208-closing-ladder.json')))
rows = list(csv.DictReader(open(os.path.join(HERE, 'p4-aaa-history-2026-12-22', 'diesel_prints.csv'))))
mid = {r['date']: float(r['mid']) for r in rows}
lo_hi = {r['date']: (float(r['lo']), float(r['hi'])) for r in rows}
dates = sorted(mid)
mid['2026-12-22'] = 5.0175            # (5.015, 5.020] read from the connector on 2026-12-22 (fixture header)
lo_hi['2026-12-22'] = (5.015, 5.020)
dates = sorted(mid)
print('diesel prints', len(dates), dates[0], dates[-1])

def pbin(x):  # half-cent bin index of a price
    return math.floor(round(x * 1000) / 5 - 1e-9)

chg = {}
for i in range(1, len(dates)):
    chg[dates[i]] = (mid[dates[i]] - mid[dates[i-1]]) * 100
d_all = [chg[d] for d in dates[1:]]
print('daily change (c): n=%d mean=%.2f sd=%.2f, up-days=%d' % (len(d_all), sum(d_all)/len(d_all),
      (sum((x - sum(d_all)/len(d_all))**2 for x in d_all)/(len(d_all)-1))**.5, sum(1 for x in d_all if x > 0.25)))

def forecasts(d):
    i = dates.index(d)
    A = mid[dates[i-1]]
    prev = [chg[dates[j]] for j in range(max(1, i-5), i)]   # changes strictly before d
    m5 = sum(prev)/len(prev) if prev else 0.0
    return {'RW': A, 'PERS5': A + m5/100, 'PERS5x0.5': A + 0.5*m5/100}

# ---- 1. ladder sharpness on the fixture days
print('\n== 1. closing ladder probability on the realised 0.5c bin (KXDIESELD, last trades before the 04:59Z close)')
ms = []
for r in fx['rows']:
    m = r['p_lo'] - r['p_hi']
    ms.append(m)
    print('%s bin (%.3f,%.3f]  P(>lo)=%.2f P(>hi)=%.2f  mass=%.2f' % (r['date'], r['lo'], r['hi'], r['p_lo'], r['p_hi'], m))
n = len(ms)
mean_m = sum(ms)/n
print('n=%d event-days  mean mass %.3f  min %.2f  median %.2f  days with mass>=0.9: %d  >=0.75: %d  <0.7: %d'
      % (n, mean_m, min(ms), sorted(ms)[n//2], sum(1 for x in ms if x >= .9), sum(1 for x in ms if x >= .75), sum(1 for x in ms if x < .7)))
print('every one of the %d days put at least %.2f on the bin that happened (no day with the print outside the ladder\'s body)' % (n, min(ms)))

# ---- 2. benchmarks on the same days and on all days
print('\n== 2. persistence / RW benchmarks (parameters use only days before each date)')
fxd = [r['date'] for r in fx['rows']]
def score(day_list, label):
    out = {}
    for name in ('RW', 'PERS5', 'PERS5x0.5'):
        hit = 0; se = 0.0; k = 0; bias = 0.0
        for d in day_list:
            if d not in chg or dates.index(d) < 6:
                continue
            f = forecasts(d)[name]
            hit += (pbin(f) == pbin(mid[d]))
            e = (f - mid[d]) * 100
            se += e*e; bias += e; k += 1
        out[name] = (hit/k, (se/k)**.5, bias/k, k)
        print('%-28s %-10s n=%2d bin-hit %.2f  RMSE %.2fc  mean(f-print) %+.2fc' % (label, name, k, hit/k, (se/k)**.5, bias/k))
    return out
sf = score(fxd, 'ladder-fixture days')
sa = score(dates[6:], 'all days from 11-07')
best_hit = max(v[0] for v in sf.values())
print('\n12-22 datum: previous print 5.0225; PERS5 forecast %.4f; RW 5.0225; print bin (5.015,5.020]; snap centre %.4f; ladder mass %.2f'
      % (forecasts('2026-12-22')['PERS5'], fx['d22_snap_centre'], 0.73-0.05))

# ---- 3. verdict against the pre-declared rule
print('\n== 3. verdict')
print('mean ladder mass %.3f  best benchmark hit-rate on the same days %.2f' % (mean_m, best_hit))
print('pass bar  (benchmark hit >= mean mass - 0.10 = %.2f): %s' % (mean_m-0.10, 'PASS' if best_hit >= mean_m-0.10 else 'FAIL'))
print('kill rule (mass>=0.80 and hit<=0.40): %s' % ('TRIGGERED -> REJECT' if (mean_m >= .8 and best_hit <= .4) else 'not triggered'))

# ---- 4. fee arithmetic: what is left if one KNEW the bin (information rent, not an edge for a model)
print('\n== 4. fee arithmetic on the closing book (taker ceil(0.07*C*P*(1-P)); D/W diesel maker fee 0)')
def fee_c(P, C):  # cents per contract, total ceil to cent
    return math.ceil(0.07*C*P*(1-P)*100 - 1e-9)/C
for P in (0.50, 0.66, 0.78, 0.90, 0.97, 0.98):
    print('P=%.2f  C=100 fee %.2fc/contract   C=1000 fee %.2fc/contract' % (P, fee_c(P, 100), fee_c(P, 1000)))
print('Buying the realised bin\'s lower rung at its mean closing price %.3f earns at most %.1fc gross (%.1fc after fee at C=100) '
      '- and only for someone who already knows the print.' % (sum(r['p_lo'] for r in fx['rows'])/n,
      100*(1-sum(r['p_lo'] for r in fx['rows'])/n), 100*(1-sum(r['p_lo'] for r in fx['rows'])/n) - fee_c(sum(r['p_lo'] for r in fx['rows'])/n, 100)))
