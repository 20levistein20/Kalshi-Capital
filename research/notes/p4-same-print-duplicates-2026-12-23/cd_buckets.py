"""State daily-change (KXAAAGASCD<ST>) 5-bucket partitions: LD, SD, MC, SI, LI are mutually exclusive and exhaustive.
Long lock: sum of 5 YES asks < 1 (net of fees). Short lock: buy all 5 NO: cost 5 - sum(yes bids) < 4  <=> sum(yes bids) > 1.
Every frame, every state event with all 5 buckets quoted."""
import os, sys, re, collections, json
sys.path.insert(0, os.path.dirname(__file__))
from common import *
RE = re.compile(r'^K:(KXAAAGASCD[A-Z]{2})-(\d\d[A-Z]{3}\d\d)-(LD|SD|MC|SI|LI)$')
long_best = (-9, None); short_best = (-9, None)
nev = 0; nfull_ask = 0; nfull_bid = 0; hits = []
partial = collections.Counter()
for path in FRAMES:
    d = load(path)
    ev = collections.defaultdict(dict)
    for m in d['markets']:
        mm = RE.match(m['id'])
        if mm: ev[(mm.group(1), mm.group(2))][mm.group(3)] = m
    for k, b in ev.items():
        partial[len(b)] += 1
        if len(b) < 5: continue
        nev += 1
        asks = [b[x].get('ya') for x in b]; bids = [b[x].get('yb') for x in b]
        if None not in asks:
            nfull_ask += 1
            g = 1 - sum(asks)
            if g > long_best[0]: long_best = (round(g, 4), (fts(path), k, asks))
            if g > 1e-9:
                C = int(min(b[x]['yas'] for x in b))
                if C >= 1:
                    fee = sum(fee1(b[x]['ya'], C, (b[x].get('fee') or ['k', 1.0])[1]) for x in b)
                    hits.append(dict(t=fts(path), ev=k, side='long', gross=round(g, 4), C=C, net=round(C * g - fee, 2), asks=asks))
        if None not in bids:
            nfull_bid += 1
            g = sum(bids) - 1
            if g > short_best[0]: short_best = (round(g, 4), (fts(path), k, bids))
            if g > 1e-9:
                C = int(min(b[x]['ybs'] for x in b))
                if C >= 1:
                    fee = sum(fee1(round(1 - b[x]['yb'], 4), C, (b[x].get('fee') or ['k', 1.0])[1]) for x in b)
                    hits.append(dict(t=fts(path), ev=k, side='short', gross=round(g, 4), C=C, net=round(C * g - fee, 2), bids=bids))
print('state-event frames with all 5 buckets listed:', nev, '(bucket-count histogram over state-event-frames:', dict(sorted(partial.items())), ')')
print('  with all 5 asks:', nfull_ask, ' with all 5 bids:', nfull_bid)
print('best long gross (1 - sum asks):', long_best)
print('best short gross (sum bids - 1):', short_best)
print('gross-positive:', len(hits), ' net>0:', sum(1 for h in hits if h['net'] > 0))
for h in hits: print('  ', h)
