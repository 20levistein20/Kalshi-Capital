"""Newest frame: per P4 event the rung count, two-sided count, within-event monotonic gaps (all pairs, direction-aware),
and the identical-strike table for events sharing a print."""
import os, sys, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import *
path = FRAMES[-1]; d = load(path); print('frame', fts(path), 'ts', d['ts'])
ms = [p for p in (parse(m) for m in d['markets']) if p]
byev = collections.defaultdict(list)
for p in ms: byev[p['ev']].append(p)
print('%-34s %5s %5s %9s %s' % ('event', 'rungs', '2side', 'best gap', 'gross violations (bid(sub) - ask(super), cents)'))
for ev, L in sorted(byev.items()):
    L.sort(key=lambda p: p['strike'])
    gt = L[0]['kind'] != 'MIN'   # P(YES) decreasing in strike for terminal/MAX ('above'), increasing for MIN ('below')
    best = -9; viol = 0
    for i, a in enumerate(L):
        for b in L[i + 1:]:
            lo, hi = (a, b) if gt else (b, a)     # lo = the larger-probability contract
            # contract sets: gt: YES(hi) subset YES(lo).  lt: YES(lo-strike) subset YES(hi-strike) -> super=b (higher strike), sub=a
            sup, sb = (a, b) if gt else (b, a)
            if sb['yb'] is None or sup['ya'] is None: continue
            g = sb['yb'] - sup['ya']
            best = max(best, g)
            if g > 1e-9: viol += 1
    two = sum(1 for p in L if p['yb'] is not None and p['ya'] is not None)
    print('%-34s %5d %5d %9s %d' % (ev, len(L), two, ('%.0fc' % (best * 100)) if best > -9 else 'n/a', viol))
print()
print('identical-strike same-print pairs in the newest frame (MON vs YE diesel Dec 31):')
key = collections.defaultdict(dict)
for p in ms:
    if p['kind'] == 'T': key[(p['fuel'], p['geo'], p['date'], p['strike'])][p['series']] = p
for k, v in sorted(key.items(), key=lambda kv: (str(kv[0][2]), kv[0][0], kv[0][3])):
    if len(v) > 1:
        print(k, {s: (p['yb'], p['ya'], round(p['ybs']), round(p['yas'])) for s, p in v.items()})
