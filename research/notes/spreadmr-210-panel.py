"""SPREADMR-210 step 1: archive the perp panel (bid, ask, ref, sizes, open flag) from data/snaps, because snapshot
retention is 7 days. Read-only on data/. Run from the repo root: python3 -I research/notes/spreadmr-210-panel.py"""
import gzip, json, os, datetime
R = 'data/snaps'
out = []
for day in sorted(os.listdir(R)):
    for f in sorted(os.listdir(f'{R}/{day}')):
        d = json.load(gzip.open(f'{R}/{day}/{f}', 'rt'))
        row = {'ts': d['ts'], 'p': {}}
        for k, r in (d.get('perps') or {}).items():
            row['p'][k[2:]] = [r.get('bid'), r.get('ask'), r.get('ref'), r.get('bs'), r.get('as'), r.get('open'), r.get('last'), r.get('mark')]
        out.append(row)
out.sort(key=lambda x: x['ts'])
json.dump({'cols': ['bid', 'ask', 'ref', 'bs', 'as', 'open', 'last', 'mark'], 'frames': out},
          gzip.open('research/notes/spreadmr-210-perp-panel-20261224.json.gz', 'wt'))
t = lambda x: datetime.datetime.fromtimestamp(x, datetime.UTC).strftime('%Y-%m-%d %H:%MZ')
print('frames', len(out), 'first', t(out[0]['ts']), 'last', t(out[-1]['ts']))
tk = sorted({k for r in out for k in r['p']})
for k in tk:
    n = sum(1 for r in out if k in r['p'])
    no = sum(1 for r in out if k in r['p'] and r['p'][k][5])
    print(f'{k:16s} frames {n:3d}  open {no:3d}')
