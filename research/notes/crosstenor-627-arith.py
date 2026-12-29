#!/usr/bin/env python3
"""Arithmetic quoted in CROSSTENOR-627 (inputs are numbers printed by crosstenor-627-test.py; nothing is read from data/)."""
import math
from math import erf, sqrt, ceil
phi0 = 1 / sqrt(2 * math.pi)
lam, se, mean_abs_x = 0.507, 0.295, 0.41          # primary cell: lambda, day-clustered se, mean |x| of the 14 triggered copper events
spread_c = 3.2                                     # mean spread at the traded rung (candles), cents
fee = ceil(0.07 * 100 * 0.25 * 100 - 1e-9) / 100 / 100   # taker fee per contract at p = 0.5 on a 100 lot (fee rounded up to the cent on the order)
print("fee per contract at p=0.5, 100 lot: %.2fc" % (fee * 100))
for lab, L in (("point", lam), ("90%% lower (lam-1.645se)", lam - 1.645 * se), ("lambda 0.25 (the bar)", 0.25)):
    gross = phi0 * L * mean_abs_x * 100
    net = gross - spread_c / 2 - fee * 100
    print("%-28s lambda %.3f: ATM shift %.1fc gross, half-spread %.1fc, fee %.2fc -> net %+.1fc" % (lab, L, gross, spread_c / 2, fee * 100, net))
print("break-even lambda at mean |x| %.2f: %.3f" % (mean_abs_x, (spread_c / 2 + fee * 100) / (phi0 * mean_abs_x * 100)))
trig, days = 14, 54
print("trigger rate %.1f%% of copper D close days -> 20 new triggered days need %.0f close days, about %.1f weeks at 5 per week" % (100 * trig / days, 20 / (trig / days), 20 / (trig / days) / 5))
print("days needed for se(lambda) 0.18 (to see 0.5 at t 2.8): %.0f close days (now 54 with se 0.295)" % (54 * (0.295 / 0.18) ** 2))
