"""PASSTHROUGH-407 step 1: census of AAA-based series in the ledger (read only on data/).
Run: python3 -I research/notes/passthrough_407_census.py
Counts series / events / rungs / frames / liquidity, settled outcomes held, AAA print depth, perp overlap."""
import json, gzip, glob, csv, statistics as st, collections, datetime as dt
R = '/home/claude/kalshi-capital/'
fs = sorted(glob.glob(R + 'data/snaps/*/*.json.gz'))
print('frames', len(fs), fs[0].split('snaps/')[1], '->', fs[-1].split('snaps/')[1])
ser = collections.defaultdict(lambda: dict(ids=set(), ev=set(), fr=0, vmax=0, sp=[], two=0, n=0))
for f in fs:
    d = json.load(gzip.open(f)); seen = set()
    for m in d['markets']:
        s = m['series']
        if not (s.startswith('KXAAAGAS') or s.startswith('KXDIESEL')):
            continue
        if s.startswith('KXAAAGASCD'): s = 'KXAAAGASCD<state> (45)'
        r = ser[s]; r['ids'].add(m['id']); r['ev'].add(m['event']); r['vmax'] = max(r['vmax'], m.get('vol24') or 0)
        if s not in seen: r['fr'] += 1; seen.add(s)
        yb, ya = m.get('yb'), m.get('ya')
        r['n'] += 1
        if yb is not None and ya is not None:
            r['two'] += 1; r['sp'].append(ya - yb)
print('\nseries | rungs ever | events | frames | max vol24 | share rung-frames two-sided | median spread (c, two-sided)')
for s, r in sorted(ser.items(), key=lambda x: -x[1]['vmax']):
    print('%-26s %4d %3d %4d %10.0f %6.2f %6.1f' % (s, len(r['ids']), len(r['ev']), r['fr'], r['vmax'], r['two'] / r['n'], 100 * st.median(r['sp']) if r['sp'] else float('nan')))
# settled outcomes held in the ledger
s = json.load(open(R + 'data/meta/settled.json'))
a = [k for k in s if 'AAA' in k or 'DIESEL' in k]
ev = sorted(set(k.rsplit('-', 1)[0] for k in a))
print('\nsettled.json: %d entries total, %d AAA/diesel rungs over %d events:' % (len(s), len(a), len(ev)), ev)
# print history
for nm in ('gas', 'diesel'):
    rows = list(csv.DictReader(open(R + 'research/notes/p4-aaa-history-2026-12-24/%s_prints.csv' % nm)))
    print('%s prints: %d daily rows %s .. %s' % (nm, len(rows), rows[0]['date'], rows[-1]['date']))
# perp history
c = json.load(open(R + 'data/cache/perp_candles.json'))['candles']
U = lambda x: dt.datetime.utcfromtimestamp(x).strftime('%Y-%m-%d %H:%MZ')
for k in ('KXRBOBFUTURE', 'KXDIESELFUTURE'):
    x = c[k]; print(k, 'hourly candles', len(x), U(x[0][0]), '->', U(x[-1][0]))
b = json.load(open(R + 'data/meta/perp_bars.json'))
print('perp_bars.json top-level', type(b).__name__, list(b.keys())[:6] if isinstance(b, dict) else len(b))
