"""OVERREACT-822 fee / capacity arithmetic. python3 -I research/notes/overreact_822_arithmetic.py"""
import math
def fee(C, p): return math.ceil(round(0.07 * C * p * (1 - p) * 100, 9)) / 100   # dollars, engine/fees.py convention (taker)
print('stale decided-side taker buy, net per contract after fee, and $ at C lots')
for p in (0.04, 0.30, 0.60, 0.80, 0.90, 0.93, 0.95):
    for C in (50, 500):
        f = fee(C, p); net = (1 - p) - f / C
        print('  ask %.2f C %4d: fee $%6.2f (%.2fc/ct)  net %.2fc/ct  = $%7.2f' % (p, C, f, 100 * f / C, 100 * net, net * C))
print('\ncap: worst-case loss <= 0.5%% of $100,000 = $500 per market -> lots at ask p = 500/p')
for p in (0.30, 0.60, 0.90): print('  p %.2f -> %d lots' % (p, int(500 / p)))
print('\nATM entry wall for a pre-publication fade (taker at 0.50, C=100): fee %.2fc + half-spread 1.0c = %.2fc' % (100 * fee(100, .5) / 100, 100 * fee(100, .5) / 100 + 1.0))
print('ATM rung delta per call: phi(0)/w at w=5.7 -> %.1fc per call; break-even centre error for 2.75c wall = %.2f calls' % (100 * 0.3989 / 5.7, 2.75 / (100 * 0.3989 / 5.7)))
