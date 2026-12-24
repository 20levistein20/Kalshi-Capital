"""SPREADMR-217 step 4: the one-contract arithmetic on the LAST ledger frame (read-only).
Hold-to-settlement NO on the WTI-outperforms-Brent event, using the synthetic quote from both books.
Taker fee per Kalshi schedule (opened 2026-12-24): fee = ceil_cent(0.07*C*P*(1-P)); per-contract value shown for C=100 (and C=20).
Run: python3 -I -W ignore research/notes/spreadmr_217_edge.py
"""
import json, gzip, glob, math
f = sorted(glob.glob('data/snaps/*/*.json.gz'))[-1]
d = json.load(gzip.open(f)); q = {m['id']: m for m in d['markets'] if m['series'] == 'KXWTIVSBRENT'}
W, B = q['K:KXWTIVSBRENT-26DEC31-WTI'], q['K:KXWTIVSBRENT-26DEC31-BRENT']
print('last frame', f, 'WTI book yb/ya %.2f/%.2f sizes %.1f/%.1f ; Brent book yb/ya %.2f/%.2f sizes %.1f/%.1f' % (W['yb'], W['ya'], W['ybs'], W['yas'], B['yb'], B['ya'], B['ybs'], B['yas']))
yb = max(W['yb'], 1 - B['ya']); ya = min(W['ya'], 1 - B['yb'])
print('synthetic YES-WTI bid %.2f ask %.2f (spread %.2f). OI WTI %.0f Brent %.0f, 24h volume %.1f contracts' % (yb, ya, ya - yb, W['oi'], B['oi'], W['vol24']))
def fee(p, c): return math.ceil(round(0.07 * c * p * (1 - p) * 100, 9)) / 100
def mfee(p, c): return math.ceil(round(0.0175 * c * p * (1 - p) * 100, 9)) / 100
no_ask = 1 - yb          # taker buys NO at 1 - synthetic YES bid
for c in (20, 100):
    fe = fee(no_ask, c) / c
    pstar = (1 - no_ask - fe)           # EV = (1-P)*(1-no_ask) - P*no_ask - fe = 0  ->  P* = (1-no_ask-fe)
    print('C=%3d  NO @ %.2f: win +%.2fc, loss -%.2fc, fee %.2fc/contract (maker would be %.2fc), break-even P(YES)=%.2f%%, risk $%.2f, max gain $%.2f' %
          (c, no_ask, 100*(1-no_ask), 100*no_ask, 100*fe, 100*mfee(no_ask, c)/c, 100*pstar, c*no_ask, c*(1-no_ask)))
print('EV per contract (c) of NO at model P(YES):')
fe = fee(no_ask, 100) / 100
for P in (0.0, 0.01, 0.03, 0.05, 0.065, 0.075, 0.10, 0.25):
    print('  P=%.3f -> %+.2fc' % (P, 100 * ((1 - P) * (1 - no_ask) - P * no_ask - fe)))
# YES side (buy YES-WTI at synthetic ask)
fe2 = fee(ya, 100) / 100
print('YES-WTI @ %.2f: fee %.2fc; break-even P(YES) = %.2f%%' % (ya, 100*fe2, 100*(ya + fe2)))
print('Brent YES leg ask %.2f x %.1f contracts = the NO-WTI fill available on the Brent book: $%.2f at risk' % (B['ya'], B['yas'], B['ya'] * B['yas']))
