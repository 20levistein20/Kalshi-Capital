"""(b) one-sided value on same-print identical-strike pairs: use the SISTER event's mid as fair, take the quote that is
off by more than half the sum of the two spreads (+ fee). Count pair-frames, edge net of taker fee, $ at the engine's 50% fill cap,
and (for D-21/W-21, whose print is known afterwards) the realised P&L (decision uses no future data)."""
import os, sys, json, collections, re
sys.path.insert(0, os.path.dirname(__file__))
from common import *
PRINT = {'26DEC21': {'gas': 3.3425, 'dsl': 5.0225}}   # AAA prints 12-21 (research/notes/p4-aaa-history-2026-12-22, connector `result`)
rows = []
for path in FRAMES:
    d = load(path)
    ms = {}
    for m in d['markets']:
        p = parse(m)
        if p and p['kind'] == 'T': ms[p['id']] = p
    byk = collections.defaultdict(list)
    for p in ms.values(): byk[(p['fuel'], p['geo'], p['date'], p['strike'])].append(p)
    for k, L in byk.items():
        if len(L) < 2: continue
        for A in L:
            for B in L:
                if A is B or None in (B['yb'], B['ya']): continue
                if A['ev'] == B['ev']: continue
                midB = (B['yb'] + B['ya']) / 2; sB = B['ya'] - B['yb']
                # buy YES on A at ask, fair = midB
                for side in 'YN':
                    ask, sz = Side(A, side).ask
                    if ask is None: continue
                    fair = midB if side == 'Y' else 1 - midB
                    sA = (A['ya'] - A['yb']) if None not in (A['yb'], A['ya']) else None
                    C = max(1, int(sz * 0.5))
                    fee = fee1(ask, C, A['fm']) / C
                    edge = fair - ask - fee
                    if edge > 0:
                        rows.append(dict(t=fts(path), A=A['id'], side=side, ask=ask, fair=round(fair, 4), edge=round(edge, 4), C=C, net=round(edge * C, 2),
                                         sB=round(sB, 3), sA=sA, kind=f"{A['series']}|{B['series']}", dt=str(A['date']), fuel=A['fuel'], strike=A['strike'], fm=A['fm'],
                                         wide=(sA is None) or edge > (sA + sB) / 2))
print('positive-edge (after fee) one-sided candidates:', len(rows), 'pair-frames', len({(r['t'], r['A']) for r in rows}))
by = collections.defaultdict(list)
for r in rows: by[r['kind']].append(r)
for k, L in by.items():
    print(k, 'n', len(L), 'mean edge c %.2f' % (100 * sum(r['edge'] for r in L) / len(L)), 'sum net $ at 50%% cap %.1f' % sum(r['net'] for r in L), 'median C', sorted(r['C'] for r in L)[len(L)//2])
# realised for the 12-21 print (D/W pair)
real = []
for r in rows:
    if r['dt'] == '2026-12-21':
        pr = PRINT['26DEC21'][r['fuel']]
        yes = pr > r['strike']
        win = (yes if r['side'] == 'Y' else (not yes))
        pnl = r['C'] * ((1 if win else 0) - r['ask']) - fee1(r['ask'], r['C'], r['fm'])
        real.append((r, pnl))
print('\nrealised on the 12-21 print (D/W pairs): n', len(real), 'sum pnl $ %.2f' % sum(p for _, p in real), 'wins', sum(1 for r, p in real if p > 0))
by2 = collections.defaultdict(list)
for r, p in real: by2[(r['fuel'], r['A'].split('-')[0], r['strike'], r['side'])].append(p)
for k, v in sorted(by2.items()): print(' ', k, 'n', len(v), 'sum $ %.2f' % sum(v))
json.dump(rows, open(os.path.join(os.path.dirname(__file__), 'onesided_value.json'), 'w'))
