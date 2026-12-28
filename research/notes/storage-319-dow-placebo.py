"""STORAGE-319 step 3: the same weekday table for every other daily commodity ladder's settlement print (placebo family).
Prints of series X are the settlement value of KX..D (daily) events, one per close date (weekly/other prints on the same date are not pooled).
python3 -I research/notes/storage-319-dow-placebo.py (repo root).  The statistic is the one of storage-319-dow.py."""
import sys, math, random, datetime as dt, statistics as st
sys.path.insert(0, '.')
from engine import panel
from zoneinfo import ZoneInfo
ET = ZoneInfo('America/New_York')
pr = panel.prints('data')
random.seed(319)
def tstat(x):
    return st.mean(x) / (st.stdev(x) / math.sqrt(len(x))) if len(x) > 2 and st.stdev(x) > 0 else 0.0
FAM = {'NATGAS': ('KXNATGASD', 'KXNATGASW'), 'WTI': ('KXWTI',), 'BRENT': ('KXBRENTD', 'KXBRENTW'), 'GOLD': ('KXGOLDD', 'KXGOLDW'), 'SILVER': ('KXSILVERD', 'KXSILVERW'),
       'COPPER': ('KXCOPPERD', 'KXCOPPERW'), 'AAAGAS': ('KXAAAGASD', 'KXAAAGASW'), 'DIESEL': ('KXDIESELD', 'KXDIESELW')}
print('series  prints  changes | mean%% by weekday of the close (Mon..Fri) | t Tue | max|t| over weekdays, perm p')
res = {}
for name, ser in FAM.items():
    rows = {}
    for k, v in pr.items():
        if v['series'] in ser and v.get('v') is not None:
            rows[dt.datetime.fromtimestamp(v['close'], ET).date()] = v['v']
    ds = sorted(rows)
    if len(ds) < 30: print(name, 'only', len(ds)); continue
    ch = [(b.weekday(), math.log(rows[b] / rows[a])) for a, b in zip(ds, ds[1:]) if rows[a] > 0 and rows[b] > 0]
    r = [x for _, x in ch]; w = [d for d, _ in ch]
    def mx(l):
        m = 0
        for d in range(5):
            x = [q for q, z in zip(r, l) if z == d]
            if len(x) > 3: m = max(m, abs(tstat(x)))
        return m
    obs = mx(w); lab = w[:]; c = 0
    for _ in range(2000):
        random.shuffle(lab)
        if mx(lab) >= obs - 1e-12: c += 1
    means = []
    for d in range(5):
        x = [q for q, z in zip(r, w) if z == d]
        means.append('%+.2f' % (100 * st.mean(x)) if x else ' n/a')
    tt = tstat([q for q, z in zip(r, w) if z == 1])
    res[name] = (obs, c / 2000)
    print('%-7s %4d %5d | %s | %+.2f | %.2f  p %.3f' % (name, len(ds), len(ch), ' '.join(means), tt, obs, c / 2000))
