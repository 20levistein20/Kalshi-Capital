# Load every TTF market row from every 30-min snapshot frame (read-only). Frame window: all frames in data/snaps (2026-12-19..latest).
import gzip, json, glob, os, sys, collections
rows = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    ts = d['ts']
    for m in d['markets']:
        if m.get('series', '').startswith('KXTTF'):
            rows.append((ts, m))
print('frames with TTF rows', len({r[0] for r in rows}), 'rows', len(rows))
ev = collections.defaultdict(set)
for ts, m in rows:
    ev[m['event']].add(m['id'])
for e, s in sorted(ev.items()):
    fr = sorted({ts for ts, m in rows if m['event'] == e})
    cl = [m['close'] for ts, m in rows if m['event'] == e][0]
    print(e, 'rungs', len(s), 'frames', len(fr), 'first', fr[0], 'last', fr[-1], 'close', cl)
json.dump([(ts, m) for ts, m in rows], open(sys.argv[1], 'w'))
