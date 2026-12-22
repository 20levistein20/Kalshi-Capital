"""OVERREACT-816: what does a recorded print's `side` mean? Compare each print with the PREVIOUS step's depth book of the same rung.
python3 -I research/notes/overreact-816-side-check.py  (read-only)"""
import gzip, json, glob, os, collections
R = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
steps = []
for p in sorted(glob.glob(os.path.join(R, 'data', 'episodes', '*', 'steps.jsonl.gz'))):
    for l in gzip.open(p, 'rt'): steps.append(json.loads(l))
steps.sort(key=lambda s: s['ts'])
cnt = collections.Counter(); seen = set()
for k in range(1, len(steps)):
    for tr in steps[k].get('trades') or []:
        key = (tr['t'], tr['ts'], tr['yp'], tr['n'], tr['side'])
        if key in seen: continue
        seen.add(key)
        b = steps[k - 1]['books'].get(tr['t'])
        if not b: continue
        yes = [p for p, q in (b.get('yes') or []) if q > 0]; no = [p for p, q in (b.get('no') or []) if q > 0]
        if not yes or not no: continue
        mid = (max(yes) + (1 - max(no))) / 2
        cnt[(tr['side'], 'above prior-step mid' if tr['yp'] > mid else 'below prior-step mid' if tr['yp'] < mid else 'at mid')] += 1
for k, v in sorted(cnt.items()): print(k, v)
print('reading: side=yes prints sit mostly above the prior mid and side=no prints mostly below it, so side is the aggressor: yes = bought YES at yp, no = sold YES at yp (bought NO at 1-yp). The prior mid is up to 30 minutes old, hence the minority.')
import numpy as np
ns = np.array([k[3] for k in seen]); print('\nunique prints (all series, %d): size n percentiles 0/10/25/50/75/90/99/100 = %s' % (len(ns), ' '.join('%.2f' % x for x in np.percentile(ns, [0, 10, 25, 50, 75, 90, 99, 100]))))
