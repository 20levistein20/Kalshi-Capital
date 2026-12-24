#!/usr/bin/env python3
"""barrier-r-20261224: Monte Carlo check of touch() in barrier-r-20261224-longshot-floor.py (5-minute steps, zero-drift lognormal, seed 1).
Run: python3 -I research/notes/barrier-r-20261224-reflection-mc-check.py"""
import math, os, random
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "barrier-r-20261224-longshot-floor.py")).read()
ns = {}
exec("import math\nN=lambda x:0.5*math.erfc(-x/math.sqrt(2))\n" + src[src.index("def touch"):src.index("def pxmult")], ns)
touch = ns["touch"]; random.seed(1)
S, s, T = 100.0, 0.35, 20 / 365; steps = int(T * 365 * 24 * 12)
def mc(B, up, paths=1500):
    dt = T / steps; hit = 0
    for _ in range(paths):
        x = 0.0
        for i in range(steps):
            x += -0.5 * s * s * dt + s * math.sqrt(dt) * random.gauss(0, 1)
            p = S * math.exp(x)
            if (up and p >= B) or ((not up) and p <= B): hit += 1; break
    return hit / paths
for B, up in [(112, True), (88, False)]:
    print(B, "up" if up else "down", "formula %.4f" % touch(S, B, s, T, up), "mc %.4f (n=1500)" % mc(B, up))
