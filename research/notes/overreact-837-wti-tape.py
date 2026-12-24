"""OVERREACT-837: post-print tape on the KXWTI daily, 12-21, 12-22, 12-23 (episode tape = watched/held markets only, incomplete: OVERREACT-829).
For each day, prints at ts >= 19:30:00Z on rungs the settled bracket decides, taker buying the decided side; VWAP, contracts and net cents per contract
(taker fee ceil(0.07*100*p*(1-p)) per 100 lots) by minutes since 19:30. Brackets as in overreact-837-wti-window.py. Read-only."""
import gzip, json, glob, datetime, math, collections, re
U = lambda t: datetime.datetime.utcfromtimestamp(t)
BR = {'2026-12-21': ('26DEC2118', 81.49, 81.99), '2026-12-22': ('26DEC2218', 83.99, 84.49), '2026-12-23': ('26DEC2318', 80.99, 81.49)}
fee = lambda p: math.ceil(0.07 * 100 * p * (1 - p) - 1e-9) / 100
BINS = [(0, 5), (5, 15), (15, 30), (30, 60), (60, 120), (120, 240)]
for day, (ev, LO, HI) in BR.items():
    t0 = datetime.datetime(*map(int, day.split('-')), 19, 30).replace(tzinfo=None).timestamp() - (datetime.datetime(1970, 1, 1) - datetime.datetime(1970, 1, 1)).total_seconds()
    t0 = (datetime.datetime(*map(int, day.split('-')), 19, 30) - datetime.datetime(1970, 1, 1)).total_seconds()
    seen = set(); agg = collections.defaultdict(lambda: [0.0, 0.0, 0.0]); allp = collections.defaultdict(float); nsteps = 0
    for f in sorted(glob.glob('data/episodes/%s/steps.jsonl.gz' % day)):
        with gzip.open(f) as g:
            for line in g:
                d = json.loads(line); nsteps += 1
                for tr in d.get('trades', []):
                    m = re.match(r'KXWTI-%s-T([\d.]+)$' % ev, tr['t'])
                    if not m or tr['ts'] < t0: continue
                    key = (tr['t'], tr['ts'], tr['yp'], tr['n'], tr['side'])
                    if key in seen: continue
                    seen.add(key)
                    K = float(m.group(1))
                    if K <= LO + 1e-9 and tr['side'] == 'yes': p = tr['yp']
                    elif K >= HI - 1e-9 and tr['side'] == 'no': p = 1 - tr['yp']
                    else: continue
                    mn = (tr['ts'] - t0) / 60
                    for a, b in BINS:
                        if a <= mn < b:
                            agg[(a, b)][0] += tr['n']; agg[(a, b)][1] += tr['n'] * p; agg[(a, b)][2] += tr['n'] * (1 - p - fee(p))
    print('\n=== %s %s (steps read %d, distinct decided-side taker prints %d)' % (day, ev, nsteps, len(seen)))
    for (a, b) in BINS:
        n, v, net = agg[(a, b)]
        print('  %3d-%3d min after 19:30Z: %9.1f contracts' % (a, b, n) + ('  VWAP %.3f  net %+.2fc/ct' % (v / n, 100 * net / n) if n else ''))
