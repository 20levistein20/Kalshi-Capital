"""Power of OVERREACT-806's pre-registered kill test, from the numbers 806 itself reports (READ from research/ideas/OVERREACT-806.md,
not re-measured): rule overshoot >= 4c, n = 18 non-overlapping entries, mean net +1.44c/contract, 90% cluster-bootstrap [-1.84, +5.31].
Implied SE = half-width/1.645; sd = SE*sqrt(18). Kill test in 806: after 40 entries kill if mean < +1.0c.
python3 -I research/notes/overreact_2026_12_22d_power_806.py"""
import math
from statistics import NormalDist
N = NormalDist()
mean, lo, hi, n = 1.44, -1.84, 5.31, 18
se = (hi - lo) / 2 / 1.645; sd = se * math.sqrt(n)
print('implied SE %.2fc, per-entry sd %.2fc (rough: interval is a skewed bootstrap, 13 of 18 entries are one day)' % (se, sd))
se40 = sd / math.sqrt(40)
print('SE of the mean at the 40-entry gate: %.2fc' % se40)
for true in (0.0, 1.0, 1.44, 3.0):
    p_survive = 1 - N.cdf((1.0 - true) / se40)
    print('true edge %+.2fc: P(mean >= +1.0c at n=40, i.e. NOT killed on the first limb) = %.0f%%' % (true, 100 * p_survive))
for d in (1.0, 0.5):
    print('entries to resolve a true +%.1fc at 80%% power one-sided 5%%: %d (independent entries)' % (d, math.ceil(((1.645 + 0.842) * sd / d) ** 2)))
print('at the ~8 entries/trading day 806 expects on 12-21-like days: %.0f trading days for +1c' % (math.ceil(((1.645 + 0.842) * sd / 1.0) ** 2) / 8))
