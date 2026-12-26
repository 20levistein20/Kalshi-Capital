"""storage-20261225-power: how many independent releases does it take to see a release-day variance premium on HH gas / WTI?
Run: python3 -I research/notes/storage-20261225-power.py   (pure simulation, seed 7, no ledger input except the two constants below)
Constants (from storage-20261225-releaseday-var.out.txt and storage-313-release-width.out.txt):
  daily control rms 2.49% (gas close-to-close, n=31); hourly base rms 0.949% (HH perp candle 15:00Z, 15 other days).
  rho_need = 1.171 (STORAGE-313 declared strangle) -> variance ratio VR = rho^2 = 1.371; single-wing rho_need 1.087 -> VR 1.18.
A) Daily closes: release n_r, control n_c = 2 n_r, Gaussian returns (the lower bound on n; fat tails need more). Test: one-sided F, alpha 0.05.
   Power at true VR = 1.371, and smallest n_r with power >= 0.80.
B) STORAGE-313 K1 as written: 6 releases, e_hat = sqrt(max(mean(r^2)_rel - base_var, 0)) with base_var known (large base); K1 fires
   (kills) if e_hat < 0.9%. Release candle = Student-t4 base scaled to rms 0.949% plus N(0,e^2). P(K1 fires | true e).
"""
import math, random, statistics as st
rnd = random.Random(7)
def t4(rnd):
    z = rnd.gauss(0, 1); chi = sum(rnd.gauss(0, 1) ** 2 for _ in range(4)); return z / math.sqrt(chi / 4) / math.sqrt(2)  # var of t4 = 2
# F critical values by simulation (null)
def crit(nr, nc, a=0.05, N=6000):
    xs = []
    for _ in range(N):
        r = sum(rnd.gauss(0, 1) ** 2 for _ in range(nr)) / nr; c = sum(rnd.gauss(0, 1) ** 2 for _ in range(nc)) / nc; xs.append(r / c)
    xs.sort(); return xs[int((1 - a) * N)]
print("A) power of the one-sided variance-ratio test on daily closes at true VR 1.371 (rho 1.171) and at VR 1.18 (rho 1.087)")
for nr in (6, 10, 17, 30, 60, 100, 150, 200, 300):
    nc = 2 * nr; cv = crit(nr, nc); out = []
    for vr in (1.371, 1.18):
        w = 0; N = 3000
        for _ in range(N):
            r = vr * sum(rnd.gauss(0, 1) ** 2 for _ in range(nr)) / nr; c = sum(rnd.gauss(0, 1) ** 2 for _ in range(nc)) / nc
            w += r / c > cv
        out.append(w / N)
    print(f"  release n={nr:3d} (weeks ~ {nr}) control n={nc:3d}: power {out[0]:.2f} at VR 1.371 | {out[1]:.2f} at VR 1.18")
print("B) STORAGE-313 K1 (kill if e_hat < 0.9% on 6 releases): P(K1 fires) by true excess e")
base = 0.949
for e in (0.0, 0.5, 0.9, 1.2, 1.5, 2.0):
    fire = 0; N = 20000
    for _ in range(N):
        m2 = st.mean((base * t4(rnd) + rnd.gauss(0, e)) ** 2 for _ in range(6))
        eh = math.sqrt(max(m2 - base ** 2, 0)); fire += eh < 0.9
    print(f"  true e {e:.1f}%: P(K1 fires) = {fire/N:.2f}")
print("   (e 0.9% = rho_hat 1.109, below the 1.171 strangle break-even; e 1.2% = at it; so a correct kill should fire at e<=0.9 and not at e>=1.2)")
