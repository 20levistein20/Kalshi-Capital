"""PASSTHROUGH-408 premise census: live AAA/diesel rungs in the last recorded frame (spread, depth) so the
size of the venue the grid question applies to is on the page.  Descriptive.  Run from the repo root:
python3 -I -W ignore research/notes/passthrough_408_live_census.py"""
import glob, gzip, json, collections, datetime
f = sorted(glob.glob('data/snaps/*/*.json.gz'))[-1]
d = json.load(gzip.open(f))
print('frame', f, datetime.datetime.fromtimestamp(d['ts'], datetime.UTC).strftime('%Y-%m-%d %H:%MZ'))
by = collections.defaultdict(list)
for x in d['markets']:
    s = x['series']
    if s.startswith('KXAAAGAS') or s.startswith('KXDIESEL'):
        by[s].append(x)
print('%-16s %5s %6s %9s %9s %10s %12s' % ('series', 'rungs', '2-sided', 'med spr c', 'med bid sz', 'med ask sz', 'sum vol24'))
for s in sorted(by):
    r = by[s]
    two = [x for x in r if x.get('yb') is not None and x.get('ya') is not None]
    spr = sorted((x['ya'] - x['yb']) * 100 for x in two)
    bs = sorted(x['ybs'] for x in two)
    asz = sorted(x['yas'] for x in two)
    med = lambda a: a[len(a) // 2] if a else float('nan')
    print('%-16s %5d %6d %9.1f %9.0f %10.0f %12.0f' % (s, len(r), len(two), med(spr), med(bs), med(asz), sum(x.get('vol24') or 0 for x in r)))
print('\nD-day-ahead ladders listed in this frame:', sum(len(by.get(s, [])) for s in ('KXAAAGASD', 'KXDIESELD')))
