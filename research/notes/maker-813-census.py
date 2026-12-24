"""MAKER-813 step 1: census of every series prefix in data/snaps (read-only).
Per series: markets, events, frames seen, total vol change over window (contracts), median spread (c) over
two-sided rungs with mid 5-95c, share of two-sided rungs, median bid/ask size, maker fee flag, tick.
Frame window printed. No look-ahead issue (descriptive census)."""
import gzip, json, glob, os, statistics as st, collections
files = sorted(glob.glob('data/snaps/*/*.json.gz'))
print('frames', len(files), 'first', files[0], 'last', files[-1])
vol_first = {}; vol_last = {}
S = collections.defaultdict(lambda: dict(mk=set(), ev=set(), sp=[], spw=[], bs=[], as_=[], fee=set(), tick=set(), cat=set(), frames=0, rows=0))
for f in files:
    d = json.load(gzip.open(f))
    if not d.get('ok'): continue
    seen = set()
    for m in d['markets']:
        s = m['series']; r = S[s]
        r['mk'].add(m['id']); r['ev'].add(m['event']); r['cat'].add(m.get('cat'))
        r['fee'].add(tuple(m.get('fee') or ())); r['tick'].add(m.get('tick'))
        if s not in seen: r['frames'] += 1; seen.add(s)
        r['rows'] += 1
        v = m.get('vol') or 0
        vol_first.setdefault(m['id'], v); vol_last[m['id']] = v
        yb, ya = m.get('yb'), m.get('ya')
        if yb and ya and ya > yb and ya < 1 and yb > 0:
            mid = (yb + ya) / 2
            r['spw'].append((ya - yb) * 100)
            if 0.05 <= mid <= 0.95:
                r['sp'].append((ya - yb) * 100); r['bs'].append(m.get('ybs') or 0); r['as_'].append(m.get('yas') or 0)
vol = collections.defaultdict(float)
for mid_, v in vol_last.items():
    s = mid_.split(':', 1)[1].split('-')[0]
    vol[s] += v - vol_first[mid_]
days = (os.path.getmtime(files[-1]) - os.path.getmtime(files[0])) / 86400
print('series count', len(S))
print('%-18s %-12s %5s %4s %6s %9s %7s %7s %6s %6s %s' % ('series', 'cat', 'mkts', 'evts', 'frames', 'dVol', 'medSpMid', 'medSpAll', 'nTwoSd', 'medBsz', 'fee/tick'))
for s, r in sorted(S.items(), key=lambda x: -vol[x[0]]):
    print('%-18s %-12s %5d %4d %6d %9.0f %7s %7s %6d %6s %s %s' % (s, ','.join(map(str, r['cat'])), len(r['mk']), len(r['ev']), r['frames'], vol[s],
        ('%.2f' % st.median(r['sp'])) if r['sp'] else '-', ('%.2f' % st.median(r['spw'])) if r['spw'] else '-', len(r['sp']),
        ('%.0f' % st.median(r['bs'])) if r['bs'] else '-', sorted(r['fee']), sorted(x for x in r['tick'] if x)))
