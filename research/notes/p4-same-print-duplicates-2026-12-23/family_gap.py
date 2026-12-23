"""For each identical-strike same-print family: distribution of the locking gap g = max(bid_B - ask_A, bid_A - ask_B) (cents; >0 = gross lock)
over pair-frames where that cross is defined (the needed bid and ask exist), and the half-spread-sum test."""
import json, os, collections, statistics
d = json.load(open(os.path.join(os.path.dirname(__file__), 'scan_locks.json')))
fam = collections.defaultdict(list)
for p in d['pairs']:
    g = []
    if p['Byb'] is not None and p['Aya'] is not None: g.append(p['Byb'] - p['Aya'])
    if p['Ayb'] is not None and p['Bya'] is not None: g.append(p['Ayb'] - p['Bya'])
    fam[(p['A'].split('-')[0][5:], p['B'].split('-')[0][5:])].append((p['t'], max(g) if g else None, p))
for f, L in fam.items():
    defined = [x for x in L if x[1] is not None]
    gs = [round(x[1] * 100, 1) for x in defined]
    c = collections.Counter(gs)
    print(f, 'pair-frames', len(L), 'cross defined', len(defined), 'frames', len({x[0] for x in defined}))
    print('   gap c (bid_other - ask_this, best direction) histogram:', dict(sorted(c.items())))
    print('   gross locks (gap>0):', sum(1 for g in gs if g > 0), ' gap == 0 (touching):', sum(1 for g in gs if g == 0))
    spr = [((p['Aya'] - p['Ayb']) + (p['Bya'] - p['Byb'])) * 100 for _, _, p in L if None not in (p['Ayb'], p['Aya'], p['Byb'], p['Bya'])]
    print('   summed two-sided spread c: median %.1f mean %.1f min %.1f' % (statistics.median(spr), statistics.mean(spr), min(spr)))
    ex = collections.Counter((p['A'].split('-')[2] if '-' in p['A'] else '', ) for _, _, p in L)
