"""RATIOMR-604 step 6: what drift does the ONLY long-sample mean-reversion estimate I opened imply per hour and per day?
Inputs from the opened source (Silver Institute, "Is the Gold Silver Ratio Relevant Today", monthly averages Jan 1970-May 2026, 677 months,
Johansen trace 62.0482 vs 15.4943 critical): equilibrium ratio 59.65, half-life of deviations 17.3 months.
Ratio level from the engine's latest 30-min bar.  Read-only.   Run from the repo root:  python3 -I research/notes/ratiomr_604_longrun.py"""
import json, math, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
g = bars["KXGOLDPERP"][-1]; s = bars["KXSILVERPERP"][-1]
R = (g[1] * 1e3) / (s[1] * 10)
EQ, HL_M = 59.65, 17.3
gap = math.log(R / EQ)
HL_H = HL_M * 730.0                 # calendar hours per month (365*24/12)
k = math.log(2) / HL_H
print("ratio now %.2f vs source equilibrium %.2f: log gap %.1f%% (%.0f bps)" % (R, EQ, 100 * gap, gap * 1e4))
print("source half-life %.1f months = %.0f hours; in-sample hourly fit in the funnel note: 47.5 hours (ratio %.0fx shorter)" % (HL_M, HL_H, HL_H / 47.5))
for h in (1, 6, 18, 24, 120):
    print("expected downward drift over %3d h from the slow adjustment: %.1f bps" % (h, gap * (1 - math.exp(-k * h)) * 1e4))
print("monthly: %.0f bps" % (gap * (1 - 2 ** (-1 / HL_M)) * 1e4))
print("ladder wall at 15-21 h to close: 22-26 bps (ratiomr_604_wrapper_cost.out.txt); perp wall 50.9 bps")
