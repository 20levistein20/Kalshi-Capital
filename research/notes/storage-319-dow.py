"""STORAGE-319 step 2: day-of-week structure of the Pyth NATGAS 17:00 ET print (daily + Friday weekly prints, Aug 24 - Dec 24 2026, n=85).
Reads panel.prints only. python3 -I research/notes/storage-319-dow.py (from repo root).
Questions: (a) mean/sd of the close-to-close log change by weekday of the close, (b) lag-1 correlation of consecutive changes by weekday pair,
(c) permutation p of 'the best weekday looks this good' (labels shuffled, same statistic = max over 5 weekdays of |t|)."""
import sys, math, random, datetime as dt, statistics as st
sys.path.insert(0, '.')
from engine import panel
from zoneinfo import ZoneInfo
ET = ZoneInfo('America/New_York')
pr = panel.prints('data')
rows = {}
for k, v in pr.items():
    if v['series'] in ('KXNATGASD', 'KXNATGASW'):
        rows[dt.datetime.fromtimestamp(v['close'], ET).date()] = v['v']
ds = sorted(rows)
ch = []   # (date, weekday, gap days, log change from the previous print)
for a, b in zip(ds, ds[1:]):
    ch.append((b, b.weekday(), (b - a).days, math.log(rows[b] / rows[a])))
print('prints', len(ds), ds[0], '..', ds[-1], ' changes', len(ch))
def tstat(x):
    return st.mean(x) / (st.stdev(x) / math.sqrt(len(x))) if len(x) > 2 and st.stdev(x) > 0 else 0.0
print('\n(a) change INTO the close of weekday w (all gaps)    n   mean%   sd%    t')
by = {w: [r for d, wd, g, r in ch if wd == w] for w in range(5)}
for w, nm in enumerate('Mon Tue Wed Thu Fri'.split()):
    x = by[w]
    print('   %s  %3d  %+.2f  %.2f  %+.2f' % (nm, len(x), 100 * st.mean(x), 100 * st.stdev(x), tstat(x)))
allr = [r for _, _, _, r in ch]
print('   all %3d  %+.2f  %.2f' % (len(allr), 100 * st.mean(allr), 100 * st.stdev(allr)))
# (b) lag-1 pairs
print('\n(b) corr of change into day t with the change into the NEXT print, by weekday of day t')
for w, nm in enumerate('Mon Tue Wed Thu Fri'.split()):
    x = [(ch[i][3], ch[i + 1][3]) for i in range(len(ch) - 1) if ch[i][1] == w]
    if len(x) > 4:
        a = [p for p, _ in x]; b = [q for _, q in x]
        ma, mb = st.mean(a), st.mean(b)
        c = sum((p - ma) * (q - mb) for p, q in x) / math.sqrt(sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b))
        print('   %s -> next  n %2d  corr %+.2f' % (nm, len(x), c))
x = [(ch[i][3], ch[i + 1][3]) for i in range(len(ch) - 1)]
a = [p for p, _ in x]; b = [q for _, q in x]; ma, mb = st.mean(a), st.mean(b)
print('   all pairs n %d corr %+.2f' % (len(x), sum((p - ma) * (q - mb) for p, q in x) / math.sqrt(sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b))))
# (c) permutation of weekday labels
random.seed(319)
wds = [wd for _, wd, g, _ in ch]
def maxabs(labels):
    m = 0
    for w in range(5):
        x = [r for r, l in zip(allr, labels) if l == w]
        if len(x) > 3: m = max(m, abs(tstat(x)))
    return m
obs = maxabs(wds)
cnt = 0; B = 4000
lab = wds[:]
for _ in range(B):
    random.shuffle(lab)
    if maxabs(lab) >= obs - 1e-12: cnt += 1
print('\n(c) max over 5 weekdays of |t| of the mean change: observed %.2f, permutation p (labels shuffled, %d draws) = %.3f' % (obs, B, cnt / B))
# Mon->Tue specifically with halves
tue = [(d, r) for d, wd, g, r in ch if wd == 1]
h = len(tue) // 2
print('Tuesday changes (date, %):', ' '.join('%s %+.1f' % (d.strftime('%m%d'), 100 * r) for d, r in tue))
print('Tuesday halves: first %d mean %+.2f%%, last %d mean %+.2f%%' % (h, 100 * st.mean(r for _, r in tue[:h]), len(tue) - h, 100 * st.mean(r for _, r in tue[h:])))
