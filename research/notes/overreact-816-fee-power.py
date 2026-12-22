"""OVERREACT-816: the real taker fee on a mid-priced rung by order size, and the break-even excess move. Read-only; imports engine/fees.py (bytecode off).
python3 -B -I research/notes/overreact-816-fee-power.py"""
import os, sys, math
R = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.dont_write_bytecode = True
sys.path.insert(0, R)
from engine.fees import kalshi_fee
print('taker fee per contract, cents, engine/fees.py rule ceil_to_cent(0.07*C*P*(1-P)), series multiplier 1.0 (data/cache/kalshi_series.json: quadratic m=1.0, maker fee not charged)')
print('%-8s' % 'P' + ''.join('%9s' % ('C=%d' % c) for c in (1, 5, 10, 50, 100, 250, 1000)))
for p in (0.10, 0.20, 0.30, 0.40, 0.50, 0.70, 0.90):
    print('%-8.2f' % p + ''.join('%9.3f' % (kalshi_fee(p, c) / c * 100) for c in (1, 5, 10, 50, 100, 250, 1000)))
print('\nbreak-even for a one-way taker entry held to the mark (mid) = half-spread + fee:')
for hs in (0.5, 1.0, 1.5, 2.0):
    print('  half-spread %.1fc + fee(0.50, 100-lot) 1.75c = %.2fc ;  + fee(0.50, 10-lot) %.2fc = %.2fc' % (hs, hs + 1.75, kalshi_fee(0.5, 10) / 10 * 100, hs + kalshi_fee(0.5, 10) / 10 * 100))
print('\nround trip (entry at ask, exit at bid, both fees) at 1c half-spread: %.2fc' % (2 * 1.0 + 2 * 1.75))
