"""KXEIACRUDEW calibration check (researcher, 2026-12-21). Read-only; python3 -I research/notes/inventory_crude_surprise_2026-12-21.py <repo>
All numbers below were typed from pages opened this session; none from memory.
PROVENANCE
 A) 2026 weekly commercial-crude changes (Actual column, million bbl, label = week-ending date): mql5.com economic calendar page
    https://www.mql5.com/en/economic-calendar/united-states/eia-crude-oil-stocks-change (WebFetch, stored copy; 2 Jan..27 Nov rows), plus Dec 4 +2.362
    (newsquawk title) and Dec 11 -2.074 (newsquawk title). The page's own 'Forecast' column is NOT used: on overlapping weeks it disagrees with
    newsquawk Exp. by up to 6.9 (Aug 28: 5.822 vs -1.1), so it is not an analyst consensus.
 B) (actual, expected) pairs, headline text of newsquawk.com 'US EIA Crude Oil Stocks Change (<wk>) <act> vs. Exp. <exp>' pages returned by WebSearch
    (titles read; Nov/13 page also opened by WebFetch) and two aastocks.com headlines (Jan/23, Feb/20). The 15 pairs are what the searches returned,
    NOT a random sample of weeks (selection risk: unknown, possibly toward surprising weeks).
 C) Ladder KXEIACRUDEW-26DEC23: bids/asks typed from storage_ladder_fit.py (connector 2026-12-21T00:11Z) and confirmed against data/snaps 12-21 23:50Z
    on the 5 rungs recorded there (T417 .92/.93, T418 .87/.89, T419 .81/.82, T420 .71/.73, T424 .28/.29, T428 .03/.04).
"""
import sys, math, statistics as st, importlib.util
root = sys.argv[1]
spec = importlib.util.spec_from_file_location('fees', root + '/engine/fees.py'); fees = importlib.util.module_from_spec(spec); spec.loader.exec_module(fees)
Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))

wk = [-3.832, 3.391, 3.602, -2.295, -3.455, 8.530, -9.014, 15.989, 3.475, 3.824, 6.156, 6.926, 5.451, 3.081, -0.913, 1.925, -6.234, -2.313, -4.306,
      -7.863, -3.327, -7.974, -7.227, -8.263, -6.088, -3.775, 2.998, -1.692, 2.010, -7.167, 2.479, 17.423, 4.405, 0.095, -4.450, -0.391, -0.640,
      2.969, 0.922, -3.186, -8.557, -3.060, -1.892, -0.865, 4.657, 3.380, 1.109, 3.288, 2.362, -2.074]
print('A) 2026 weekly changes n=%d  mean %.2f  sd %.2f  median |d| %.2f  share |d|>5.5: %d/%d = %.0f%%' % (
    len(wk), st.mean(wk), st.stdev(wk), st.median([abs(x) for x in wk]), sum(abs(x) > 5.5 for x in wk), len(wk), 100 * sum(abs(x) > 5.5 for x in wk) / len(wk)))
print('   by half: H1 (Jan-Jun, n=26) sd %.2f mean %.2f ; H2 sd %.2f mean %.2f' % (st.stdev(wk[:26]), st.mean(wk[:26]), st.stdev(wk[26:]), st.mean(wk[26:])))
print('   (unconditional dispersion includes the seasonal/known component, so it overstates the surprise a ladder must price)')

pairs = {'Jan/23': (-2.296, 1.75), 'Feb/20': (15.989, 1.8), 'Feb/27': (3.475, 2.3), 'Apr/17': (1.925, -1.0), 'May/22': (-3.327, -4.1),
         'Aug/28': (-4.450, -1.1), 'Sep/18': (2.969, -0.6), 'Sep/25': (0.922, -0.3), 'Oct/02': (-3.186, 1.7), 'Oct/09': (-8.557, -0.3),
         'Nov/06': (4.657, -1.1), 'Nov/13': (3.380, -0.5), 'Nov/27': (3.288, -0.4), 'Dec/04': (2.362, 1.3), 'Dec/11': (-2.074, 0.9)}
e = {k: a - x for k, (a, x) in pairs.items()}
v = list(e.values()); n = len(v)
rms = math.sqrt(sum(x * x for x in v) / n)
print('\nB) consensus errors (actual - expected), n=%d' % n)
print('  ', {k: round(x, 2) for k, x in e.items()})
print('   mean %.2f  sd %.2f  rms %.2f  median|e| %.2f  share |e|>5.5: %d/%d' % (st.mean(v), st.stdev(v), rms, st.median([abs(x) for x in v]), sum(abs(x) > 5.5 for x in v), n))
v2 = [x for k, x in e.items() if k != 'Feb/20']
print('   ex Feb/20 (+14.19, week after a +15.989 print): n=%d rms %.2f sd %.2f' % (len(v2), math.sqrt(sum(x * x for x in v2) / len(v2)), st.stdev(v2)))
# bootstrap-free CI for sd: chi-square approx via sd/sqrt(2(n-1))
print('   rule-of-thumb se of an sd at n=%d: %.2f (so a 3.40 vs %.2f gap is %.1f se)' % (n, st.stdev(v) / math.sqrt(2 * (n - 1)), st.stdev(v), (st.stdev(v) - 3.40) / (st.stdev(v) / math.sqrt(2 * (n - 1)))))
print('   Gaussian sd 3.40 predicts P(|e|>5.5)=%.3f; sample %.3f' % (2 * (1 - Phi(5.5 / 3.40)), sum(abs(x) > 5.5 for x in v) / n))
print('   |e|<=1.0 in sample: %d/%d ; Gaussian sd 3.40 predicts %.3f' % (sum(abs(x) <= 1.0 for x in v), n, 2 * Phi(1.0 / 3.40) - 1))

# C) ladder tails vs error sample
last = 422.5
lad = {417: (.92, .93), 418: (.87, .89), 419: (.81, .82), 420: (.71, .73), 421: (.58, .63), 422: (.46, .51), 423: (.38, .39), 424: (.28, .29), 425: (.19, .20), 426: (.11, .12), 427: (.06, .07), 428: (.03, .04)}
mid = {k: (a + b) / 2 for k, (a, b) in lad.items()}
print('\nC) ladder (P above K) mids:', {k: round(m, 3) for k, m in mid.items()})
print('   ladder P(level<=417)=%.3f  P(level>428)=%.3f  -> P(|d|>=5.5 from last 422.5) approx %.3f' % (1 - mid[417], mid[428], 1 - mid[417] + mid[428]))
# if consensus ~ ladder centre (assumption!), centre implied change:
c = 421.98
print('   with ladder centre 421.98 (change %.2f): error beyond +6.0 needed for >428 (level 428.5 vs 421.98 => +6.5); beyond -4.5 for <=417 (417.5 => -4.48)' % (c - last))
hi = sum(x > 6.5 for x in v) / n; lo = sum(x < -4.48 for x in v) / n
print('   sample freq e>+6.5: %.3f (ladder %.3f)   e<-4.48: %.3f (ladder %.3f)   (n=%d: one event = %.1f pts)' % (hi, mid[428], lo, 1 - mid[417], n, 100 / n))

print('\nD) cost of buying a tail at the ask (engine/fees.fee, taker):')
for label, price, qty in (('YES >428 at ask', .04, 1000), ('YES >428 at ask', .04, 100), ('NO on >417 (= 1 - bid .92)', .08, 1000)):
    f = fees.fee({}, {'fee': ['k', 1.0, 0]}, price, qty)
    print('   %-28s price %.2f qty %4d fee $%.2f  = %.2fc/ct' % (label, price, qty, f, 100 * f / qty))

# E) is 3 of 15 beyond +-5.5 distinguishable from the ladder's 11%?  exact binomial upper tail
from math import comb
def tail(k, n, p): return sum(comb(n, i) * p**i * (1 - p)**(n - i) for i in range(k, n + 1))
print('\nE) P(X>=3 of 15 | p=0.106) = %.3f ; P(X>=1 of 15 | p=0.035 upper wing) = %.3f ; weekly changes: P(X>=14 of 50 | p=0.11) = %.5f (not a like-for-like test: includes the known seasonal part)' % (tail(3, 15, .106), tail(1, 15, .035), tail(14, 50, .11)))
# F) what an sd of 3.9 (ex-outlier) / 5.3 (all) would price vs ladder at the wings, centre 421.98
for sd in (3.4, 3.93, 5.28):
    print('F) normal sd %.2f centre 421.98: P(>428)=%.3f P(<=417)=%.3f  | ladder .035 / .075' % (sd, 1 - Phi((428.5 - 421.98) / sd), Phi((417.5 - 421.98) / sd)))
