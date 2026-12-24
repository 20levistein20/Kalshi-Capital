"""MAKER-813 step 3: outcome labels and base rates for KXAAAGASCD<state> 5-bucket daily-change events.
Outcome label (ex-post, used ONLY to score, never to decide): in the final recorded frame of an event, the bucket whose
`last` >= 0.90 is YES (all others 0.01-0.04). Validity checks printed: exactly one winner per event, final frame within
09:30Z of the event date. Then per bucket class: P(YES) vs mean mid/ask/bid at t for t in hours-to-publication buckets
(hours known at t from the ticker date; publication nominal 09:00Z)."""
import gzip, json, glob, re, collections, datetime, statistics as st
files = sorted(glob.glob('data/snaps/*/*.json.gz'))
frames = []
for f in files:
    d = json.load(gzip.open(f))
    if d.get('ok'): frames.append((d['ts'], [m for m in d['markets'] if m['series'].startswith('KXAAAGASCD')]))
last = {}; 
for t, rows in frames:
    ev = collections.defaultdict(list)
    for m in rows: ev[m['event']].append(m)
    for e, r in ev.items(): last[e] = (t, r)
def pub(e):
    dd = int(re.search(r'-26DEC(\d\d)$', e).group(1))
    return datetime.datetime(2026, 12, dd, 9, 0, tzinfo=datetime.timezone.utc).timestamp()
lab = {}; bad = collections.Counter()
for e, (t, r) in last.items():
    if t < pub(e) - 5400:   # final frame earlier than 07:30Z on the event day -> unresolved / frame missing
        bad['not_final'] += 1; continue
    if len(r) != 5: bad['n_rows!=5(%d)' % len(r)] += 1
    w = [m for m in r if (m.get('last') or 0) >= 0.9]
    if len(w) != 1: bad['winners=%d' % len(w)] += 1; continue
    if any((m.get('last') or 0) > 0.05 for m in r if m is not w[0]): bad['loser_last>0.05'] += 1; continue
    lab[e] = w[0]['id'].rsplit('-', 1)[1]
print('events seen', len(last), 'labelled', len(lab), 'problems', dict(bad))
print('labelled events by date', collections.Counter(e[-5:] for e in lab))
print('winner bucket counts', collections.Counter(lab.values()))
B = [(0, 6, '<6h'), (6, 12, '6-12h'), (12, 24, '12-24h'), (24, 99, '>24h')]
def bk(h):
    for lo, hi, n in B:
        if lo <= h < hi: return n
R = collections.defaultdict(lambda: collections.defaultdict(list))  # cls -> bucket -> list of (yes, mid, yb, ya)
for t, rows in frames:
    for m in rows:
        e = m['event']
        if e not in lab: continue
        h = (pub(e) - t) / 3600
        if h < 0 or m.get('ya') is None: continue
        cls = m['id'].rsplit('-', 1)[1]
        R[cls][bk(h)].append((1 if lab[e] == cls else 0, m, ))
print('\nclass  hrs2pub  rows  P(YES)   meanAsk  meanBid(when bid)  meanMid(two-sided)  nTwoSided')
for cls in ['LD', 'SD', 'MC', 'SI', 'LI']:
    for _, _, n in B:
        x = R[cls][n]
        if not x: continue
        y = sum(a for a, _ in x) / len(x)
        asks = [m['ya'] for _, m in x]
        two = [(m['yb'] + m['ya']) / 2 for _, m in x if m.get('yb') is not None]
        bids = [m['yb'] for _, m in x if m.get('yb') is not None]
        print('%-5s %-7s %6d %7.3f %9.3f %9.3f(%d) %10.3f %9d' % (cls, n, len(x), y, st.mean(asks), st.mean(bids) if bids else float('nan'), len(bids), st.mean(two) if two else float('nan'), len(two)))
# one-sided "sum of asks" for the 5-bucket set at each frame
sa = collections.defaultdict(list)
for t, rows in frames:
    ev = collections.defaultdict(dict)
    for m in rows:
        if m['event'] in lab: ev[m['event']][m['id'].rsplit('-',1)[1]] = m
    for e, d in ev.items():
        if len(d) == 5 and all(m.get('ya') is not None for m in d.values()):
            h = (pub(e) - t) / 3600
            if h >= 0: sa[bk(h)].append(sum(m['ya'] for m in d.values()))
for n in [b[2] for b in B]:
    if sa[n]: print('sum of 5 YES asks', n, 'n=%d mean %.2f min %.2f p25 %.2f median %.2f' % (len(sa[n]), st.mean(sa[n]), min(sa[n]), sorted(sa[n])[len(sa[n])//4], st.median(sa[n])))
