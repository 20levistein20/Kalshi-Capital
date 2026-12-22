#!/usr/bin/env python3
"""CROSSTENOR-611: set sums on the two LIVE exclusive-event pulls saved next to this file (connector get_event_odds, 2026-12-22)."""
import json, os, math
N = os.path.dirname(os.path.abspath(__file__)) + '/'
def fee(C, p): return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0
f = lambda x: float(x) if x not in (None, '') else None
for fn in ('crosstenor-611-live-KXWTIW-26DEC2414-2026-12-22T1335Z.json', 'crosstenor-611-live-KXAAAGASCDTX-26DEC23.json'):
    d = json.load(open(N + fn)); ms = d['markets']
    print(fn, '| fetched', d['fetched_at'], '| mutually_exclusive', d['event']['mutually_exclusive'], '| legs', len(ms), '| more_available', d['coverage']['more_available'])
    asks = [f(m['yes_ask_dollars']) for m in ms]; bids = [f(m['yes_bid_dollars']) for m in ms]
    print('  legs with a YES ask:', sum(a is not None for a in asks), ' with a YES bid:', sum(b is not None for b in bids))
    print('  sum of YES asks (all legs): %.2f -> ask-lock gross %+.0fc | sum of YES bids: %.2f -> bid-lock gross %+.0fc' % (
        sum(a for a in asks if a is not None), 100 * (1 - sum(a for a in asks if a is not None)), sum(b for b in bids if b is not None), 100 * (sum(b for b in bids if b is not None) - 1)))
    two = [(m['ticker'].split('-')[-1], b, a) for m, a, b in zip(ms, asks, bids) if a is not None and b is not None]
    print('  two-sided legs:', len(two), 'median spread %.0fc' % (100 * sorted(a - b for _, b, a in two)[len(two) // 2]))
    print('  asks <= 0.04 count:', sum(1 for a in asks if a is not None and a <= 0.04), ' (each tail/bucket ask is priced at 2-4c, >= 1c tick)')
