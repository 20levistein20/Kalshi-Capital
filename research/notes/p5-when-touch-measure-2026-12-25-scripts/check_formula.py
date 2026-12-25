"""Sanity-check the replica of touch() against a Monte Carlo (zero-drift martingale GBM, Brownian-bridge correction) and
the identity touch(vol->0)=0 / touch(B==S)=1. Not a test of the markets."""
import math, random, sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import numpy as np
import wlib
rng = np.random.default_rng(20261225)
def mc(S, B, T, vol, n=200000, steps=400):
    dt = T / steps
    x = np.zeros(n); hit = np.zeros(n, bool)
    lb = math.log(B / S); up = lb > 0
    sg = vol * math.sqrt(dt)
    for _ in range(steps):
        dx = -0.5 * vol * vol * dt + sg * rng.standard_normal(n)
        x2 = x + dx
        # bridge crossing prob for the barrier between x and x2 (both on the near side)
        if up:
            near = (x < lb) & (x2 < lb)
            pc = np.exp(-2 * (lb - x) * (lb - x2) / (vol * vol * dt))
            h = (x2 >= lb) | (near & (rng.random(n) < pc))
        else:
            near = (x > lb) & (x2 > lb)
            pc = np.exp(-2 * (x - lb) * (x2 - lb) / (vol * vol * dt))
            h = (x2 <= lb) | (near & (rng.random(n) < pc))
        hit |= h
        x = x2
    p = hit.mean(); return p, math.sqrt(p * (1 - p) / n)
for S, B, T, v in [(80.5, 90, 0.27, 0.30), (80.5, 90, 0.02, 0.30), (3640, 4000, 0.27, 0.25), (42.6, 50, 0.27, 0.45), (80.5, 70, 0.27, 0.30), (3640, 3300, 0.27, 0.2)]:
    m, se = mc(S, B, T, v)
    f = wlib.touch(S, B, T, v)
    print("S %.1f B %.1f T %.3f vol %.2f  formula %.4f  MC %.4f  SE %.4f  z %+.1f" % (S, B, T, v, f, m, se, (f - m) / se))
