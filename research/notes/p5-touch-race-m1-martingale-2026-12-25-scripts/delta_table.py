"""(1) analytic bias table: P_martingale(lower first) - P_logdriftless(lower first), deadline negligible.
(2) drift sensitivity at the live gold row: P(lower first) when the PRICE drifts at m per year (m = 0 is the mutant)."""
import os, sys, math, importlib
import numpy as np
sys.path.insert(0, os.environ.get('P5M1_REPO', '/home/claude/kalshi-capital'))
M = importlib.import_module('strategies.p5_path.p5_touch_race_m1')
print("band | w | Delta at f=(S-L)/(U-L) = .05 .10 .25 .50 .75 .90 .95 | max Delta (at f) | Delta at S=sqrt(LU)")
for L, U in [(3500, 3850), (40, 45), (73, 81), (100, 101), (100, 110), (100, 150), (100, 200)]:
    w = math.log(U / L)
    d = lambda S: (U - S) / (U - L) - math.log(U / S) / w
    fs = np.linspace(0.001, 0.999, 999); ds = [d(L + f * (U - L)) for f in fs]; i = int(np.argmax(ds))
    print("%d/%d | %.4f | %s | %+.4f (f=%.2f) | %+.4f" % (L, U, w, " ".join("%+.4f" % d(L + f * (U - L)) for f in (.05, .1, .25, .5, .75, .9, .95)), max(ds), fs[i], d(math.sqrt(L * U))))
print("\nDrift sensitivity, live gold row (S 3656.5, L 3500, U 3850, vol 0.2011, T 1.019 y): P(YES = lower first)")
S, L, U, T, vol = 3656.5, 3500.0, 3850.0, 1.019, 0.2011
w, x, tau = math.log(U / L), math.log(S / L), vol * vol * T
for m in (0.0, 0.01, 0.02, 0.04, -0.02):
    nu = (m - 0.5 * vol * vol) / (vol * vol)                  # log drift in units of vol^2 per unit tau
    p_lower = M.TouchRaceM1.exit_up(w - x, w, tau, -nu)       # lower exit = mirror image, drift flips sign
    print("  price drift %+.1f%%/yr: nu %+.3f  P(lower first) %.4f   (mutant m=0 is the martingale)" % (100 * m, nu, p_lower))
