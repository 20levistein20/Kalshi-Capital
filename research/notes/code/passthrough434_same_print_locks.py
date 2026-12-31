"""PASSTHROUGH-434 step 6: same-print pairs on the AAA gasoline and diesel ladders, over the HISTORY candles (hourly closing bid/ask, sizes
unknown) plus the recorded frames (12-19 on). For every UTC hour and every pair of markets that settle on the SAME daily AAA print and carry the
SAME strike (D vs W vs M for gas; D vs W vs MON for diesel), and for path-dominance pairs (MAXM/MINM vs M; MINY vs MON; MAXM vs D...), compute
the lock  buy YES_A at ask + buy NO_B at (1 - bid_B)  which pays >= $1 in every state, net of the taker fee on both legs, per contract at C=100.
Reports gross crossings, net-positive crossings, clustered by print date. Read-only. python3 -I research/notes/code/passthrough434_same_print_locks.py
"""
import sys, re, datetime, math, collections
sys.path.insert(0, '.')
from engine import panel
from engine.fees import kalshi_fee
D = 'data'; UTC = datetime.UTC
def T(t): return datetime.datetime.fromtimestamp(t, UTC).strftime('%m-%d %H:%MZ')
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def edate(ev):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', ev); return datetime.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))
GAS = ('KXAAAGASD', 'KXAAAGASW', 'KXAAAGASM'); DSL = ('KXDIESELD', 'KXDIESELW', 'KXDIESELMON', 'KXDIESELYE')
PATH = ('KXAAAGASMAXM', 'KXAAAGASMINM', 'KXDIESELMINY', 'KXDIESELMAXY', 'KXAAAGASMAX', 'KXAAAGASMIN')
SER = set(GAS + DSL + PATH)
def fam(s): return 'gas' if s in GAS or s.startswith('KXAAAGAS') else 'diesel'
# rows[(ts)] -> list of (series, event, strike_key(float), kind, yb, ya, src)
frames = collections.defaultdict(list)
def feed(it, src):
    for fr in it:
        for m in fr['markets']:
            if m['series'] in SER and m.get('strike'):
                st_ = m['strike']; K = st_['floor'] if st_.get('floor') is not None else st_['cap']
                kind = 'gt' if st_.get('floor') is not None else 'lt'
                frames[fr['ts']].append((m['series'], m['event'], round(K, 4), kind, m.get('yb'), m.get('ya'), src, m['id']))
first = 1780000000
feed(panel.history_frames(D, start=first), 'hist')
feed(panel.frames(D), 'rec')
print('frames', len(frames), 'first', T(min(frames)), 'last', T(max(frames)))
def fee(px): return kalshi_fee(px, 100) / 100.0
def lockcost(ya_A, yb_B):
    """buy YES_A at ya_A and NO_B at 1-yb_B"""
    pa, pb = ya_A, 1.0 - yb_B
    return 1.0 - (pa + pb), 1.0 - (pa + pb) - fee(pa) - fee(pb)
# print date of each event
res = collections.defaultdict(lambda: dict(n=0, gross=0, net=0, best=-9, clusters=set(), netclusters=set(), examples=[]))
def add(kind, dkey, ts, g, n, src, ex):
    r = res[kind]; r['n'] += 1; r['clusters'].add(dkey)
    if g > 0: r['gross'] += 1
    if n > 0:
        r['net'] += 1; r['netclusters'].add(dkey); r['examples'].append((ts, ex, round(100 * g, 1), round(100 * n, 2), src))
    r['best'] = max(r['best'], n)
SAME = {'gas': ('KXAAAGASD', 'KXAAAGASW', 'KXAAAGASM'), 'diesel': ('KXDIESELD', 'KXDIESELW', 'KXDIESELMON', 'KXDIESELYE')}
for ts in sorted(frames):
    rows = frames[ts]
    idx = collections.defaultdict(list)
    for s, ev, K, kd, yb, ya, src, mid in rows:
        idx[(fam(s), edate(ev), K, kd)].append((s, yb, ya, src, mid))
    for (f, d, K, kd), lst in idx.items():
        # same-print identical strike: both plain terminal series
        pl = [x for x in lst if x[0] in SAME[f]]
        for a in pl:
            for b in pl:
                if a[0] == b[0] or a[2] is None or b[1] is None: continue
                g, n = lockcost(a[2], b[1])
                if a[1] is None and b[2] is None: pass
                add('same-print identical strike (%s)' % f, (f, d), ts, g, n, a[3], (a[4], b[4]))
        # path dominance: MAXM(K) YES >= M(K) YES  => buy MAXM YES + M NO ; MINM(K) YES + M(K) YES (complement) => lock sum
        mx = [x for x in lst if x[0] in ('KXAAAGASMAXM',)]; mn = [x for x in lst if x[0] in ('KXAAAGASMINM',)]
        term = [x for x in lst if x[0] in SAME[f]]
        for a in mx:
            for b in term:
                if a[2] is None or b[1] is None: continue
                g, n = lockcost(a[2], b[1]); add('path dominance MAXM YES vs terminal NO', (f, d), ts, g, n, a[3], (a[4], b[4]))
        for a in mn:
            for b in term:
                if a[2] is None or b[2] is None: continue
                pa, pb = a[2], b[2]       # buy YES MINM + YES terminal: pays >= 1 (min<K or print>K) except exact tie
                g = 1 - pa - pb; n = g - fee(pa) - fee(pb); add('path dominance MINM YES + terminal YES', (f, d), ts, g, n, a[3], (a[4], b[4]))
print()
for kind in sorted(res):
    r = res[kind]
    print(f"{kind}: pair-hours {r['n']}, print dates {len(r['clusters'])}; gross > 0: {r['gross']}; net > 0 after both taker fees: {r['net']} on {len(r['netclusters'])} print dates; best net {100*r['best']:.2f}c/ct")
    for e in r['examples'][:6]: print('    ', T(e[0]), e[1], 'gross', e[2], 'net', e[3], e[4])

# ---- breakdown: by month and series pair, same-print identical strike only (the structural claim)
print('\n== same-print identical-strike crossings by month and pair (net > 0 after fees) ==')
tab = collections.defaultdict(lambda: [0, 0, set(), set()])
for ts in sorted(frames):
    idx = collections.defaultdict(list)
    for s, ev, K, kd, yb, ya, src, mid in frames[ts]:
        if s in SAME['gas'] + SAME['diesel']: idx[(fam(s), edate(ev), K, kd)].append((s, yb, ya, src))
    mth = datetime.datetime.fromtimestamp(ts, UTC).strftime('%Y-%m')
    for (f, d, K, kd), lst in idx.items():
        for a in lst:
            for b in lst:
                if a[0] == b[0] or a[2] is None or b[1] is None: continue
                g, n = lockcost(a[2], b[1])
                key = (mth, f, tuple(sorted((a[0], b[0]))))
                tab[key][0] += 1
                if n > 0: tab[key][1] += 1; tab[key][2].add(d); tab[key][3].add(round(100 * n, 1))
for key in sorted(tab):
    n, k, ds, vals = tab[key]
    print(key, 'pair-hours', n, 'net>0', k, 'print dates', len(ds), 'max net', max(vals) if vals else None)

# ---- pooled by period, clustered by print date (the unit): same-print identical strike, D/W/M and D/W/MON only (MON vs YE reported apart)
print('\n== pooled: same-print identical strike (excluding the unverified MON/YE pair), cluster = print date ==')
per = collections.defaultdict(lambda: {'ph': 0, 'pos': 0, 'dates': set(), 'posdates': set(), 'best': 0.0})
for ts in sorted(frames):
    idx = collections.defaultdict(list)
    for s, ev, K, kd, yb, ya, src, mid in frames[ts]:
        if s in ('KXAAAGASD', 'KXAAAGASW', 'KXAAAGASM', 'KXDIESELD', 'KXDIESELW', 'KXDIESELMON'): idx[(fam(s), edate(ev), K, kd)].append((s, yb, ya))
    mth = datetime.datetime.fromtimestamp(ts, UTC).strftime('%Y-%m')
    per_key = 'Aug-Oct' if mth <= '2026-10' else 'Nov-Dec'
    for (f, d, K, kd), lst in idx.items():
        for a in lst:
            for b in lst:
                if a[0] == b[0] or a[2] is None or b[1] is None: continue
                g, n = lockcost(a[2], b[1]); r = per[per_key]
                r['ph'] += 1; r['dates'].add((f, d))
                if n > 0: r['pos'] += 1; r['posdates'].add((f, d)); r['best'] = max(r['best'], n)
for k in ('Aug-Oct', 'Nov-Dec'):
    r = per[k]; print(k, 'pair-hours', r['ph'], 'print dates', len(r['dates']), '| net>0 pair-hours', r['pos'], 'on', len(r['posdates']), 'print dates', '| best net %.2fc/ct' % (100 * r['best']))

# ---- split at the 2026-08-22 hold-out edge (this run looked at both sides; stated, not pre-registered)
print('\n== split at print date 2026-08-22 (months before it are the declared hold-out; this exploratory run read them) ==')
sp = collections.defaultdict(lambda: {'ph': 0, 'pos': 0, 'dates': set(), 'posd': set()})
for ts in sorted(frames):
    idx = collections.defaultdict(list)
    for s, ev, K, kd, yb, ya, src, mid in frames[ts]:
        if s in ('KXAAAGASD', 'KXAAAGASW', 'KXAAAGASM', 'KXDIESELD', 'KXDIESELW', 'KXDIESELMON'): idx[(fam(s), edate(ev), K, kd)].append((s, yb, ya))
    for (f, d, K, kd), lst in idx.items():
        key = 'print date < 08-22' if d < datetime.date(2026, 8, 22) else 'print date >= 08-22'
        for a in lst:
            for b in lst:
                if a[0] == b[0] or a[2] is None or b[1] is None: continue
                g, n = lockcost(a[2], b[1]); r = sp[key]; r['ph'] += 1; r['dates'].add((f, d))
                if n > 0: r['pos'] += 1; r['posd'].add((f, d))
for k, r in sorted(sp.items()): print(k, 'pair-hours', r['ph'], 'print dates', len(r['dates']), 'net>0 pair-hours', r['pos'], 'on', len(r['posd']), 'print dates')
print('first print date in run:', min(edate(x[1]) for fr in frames.values() for x in fr if x[0] in ('KXAAAGASD','KXDIESELD','KXAAAGASW')))
