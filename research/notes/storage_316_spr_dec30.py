"""STORAGE-316: structure of the KXSPRLVL-26DEC30 ladder from the saved public connector read (2026-12-24T10:31Z).
Usage: python3 -I research/notes/storage_316_spr_dec30.py <repo>. No model of the SPR level is fitted; this only
reads the ladder's own implied pmf and prices the fee wall at its touch."""
import json, sys, math, os
d = json.load(open(os.path.join(sys.argv[1], 'research/notes/storage_316_kxsprlvl_26dec30_event.json')))
rows = {}
for m in d['markets']:
    k = int(m['ticker'].rsplit('-T', 1)[1])
    b = float(m['yes_bid_dollars']) if m['yes_bid_dollars'] else None
    a = float(m['yes_ask_dollars']) if m['yes_ask_dollars'] else None
    rows[k] = (b, a)
print('fetched', d['fetched_at'], 'settlement source', d['event']['settlement_sources'])
for k in sorted(rows): print(k, 'bid', rows[k][0], 'ask', rows[k][1])
two = {k: (b + a) / 2 for k, (b, a) in rows.items() if b is not None and a is not None}
print('two-sided rungs', sorted(two), 'mids', {k: round(v, 3) for k, v in sorted(two.items())})
ks = sorted(two)
# P(level > K) mids; pmf between consecutive rungs; median by linear interpolation of P(>K)=0.5 (grid is 0.1 Mbbl, rungs 1 Mbbl)
pm = [(k, two[k]) for k in ks]
for (k1, p1), (k2, p2) in zip(pm, pm[1:]):
    if p1 >= .5 >= p2: print('median (linear in P(>K)) = %.2f' % (k1 + (p1 - .5) / (p1 - p2) * (k2 - k1)))
mean = 254 + sum(two[k] for k in ks[1:]) + (1 - two[ks[0]]) * -0.0  # crude: E[level] ~ 254 + sum P(>K) over K>=254 (integer-rung expectation)
print('E[ceil-floor level] approx = %.2f' % (254 + sum(two[k] for k in ks)))
wid = [(k, rows[k][1] - rows[k][0]) for k in ks]
print('touch spreads', {k: round(w, 2) for k, w in wid})
for k in (255, 256, 257):
    b, a = rows[k]
    fee_buy = math.ceil(0.07 * 100 * a * (1 - a) * 100 - 1e-9) / 100  # $ per 100 lots
    fee_nosell = math.ceil(0.07 * 100 * (1 - b) * b * 100 - 1e-9) / 100
    print('T%d: buy YES at %.2f fee %.2fc/ct -> break-even fair %.3f ; buy NO at %.2f fee %.2fc/ct -> YES fair must be < %.3f ; no-trade band width %.3f'
          % (k, a, fee_buy, a + fee_buy / 100, 1 - b, fee_nosell, b - fee_nosell / 100, (a + fee_buy / 100) - (b - fee_nosell / 100)))
