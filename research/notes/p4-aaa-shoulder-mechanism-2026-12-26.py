"""P4 AAA last-hour shoulder: timing + longshot-vs-width. Read-only (data/ via engine.panel). Run from repo root:
python3 -I research/notes/p4-aaa-shoulder-mechanism-2026-12-26.py   (python3 -I drops cwd, so we insert paths)."""
import sys, os, statistics as st, math, datetime as dt, time
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), 'scripts'))
from engine import panel
import cell
DATA = 'data'
SER = ('KXAAAGASD', 'KXDIESELD')
res = cell.binary(panel.outcomes(DATA))
pr = panel.prints(DATA)
win = {'main': (0.5, 1.5)}
hist = cell.collect(panel.history_frames(DATA), res, SER, win)['main']
rec = cell.collect(panel.frames(DATA), res, SER, win)['main']
def D(ev): return dt.datetime.strptime(ev.split('-')[1], '%y%b%d').date()
def printof(series, d):
    for ev, v in pr.items():
        if v.get('series') == series and D(ev) == d: return v['v']
byser = {}
for src, got in (('hist', hist), ('rec', rec)):
    for (s, ev), r in got.items():
        key = (s, ev)
        if key in byser and src == 'rec': continue   # candle observation kept where both exist (the lead's own)
        byser[key] = (src, r)
# timing census
tt = {}
for (s, ev), (src, r) in sorted(byser.items()):
    h = (r['close'] - r['ts']) / 3600
    tt.setdefault(s, []).append(h)
    
print('TIMING: observation hours-to-close per series (n, min, median, max); close clock')
for s in SER:
    x = tt[s]; print(s, len(x), round(min(x), 2), round(st.median(x), 2), round(max(x), 2))
ex = next(iter(byser.items()))
cl = ex[1][1]['close']; ob = ex[1][1]['ts']
print('example close UTC', time.strftime('%Y-%m-%d %H:%M', time.gmtime(cl)), 'obs UTC', time.strftime('%H:%M', time.gmtime(ob)))
rows = []
for (s, ev), (src, r) in sorted(byser.items()):
    d = D(ev); pv = printof(s, d); pp = printof(s, d - dt.timedelta(days=1))
    if pv is None: continue
    rg = sorted(((x['id'], float(x['id'].rsplit('-', 1)[1].lstrip('T')), (x['yb'] + x['ya']) / 2, x['ya'] - x['yb'], x['pay']) for x in r['rows']), key=lambda z: z[1])
    rg = [z for z in rg if True]
    # ladder centre: YES-mid 50% crossing, linear
    centre = None
    for a, b in zip(rg, rg[1:]):
        if a[2] >= 0.5 >= b[2] and a[2] != b[2]:
            centre = a[1] + (a[2] - 0.5) / (a[2] - b[2]) * (b[1] - a[1]); break
    steps = sorted(set(round(b[1] - a[1], 4) for a, b in zip(rg, rg[1:])))
    rows.append(dict(s=s, ev=ev, d=d, pv=pv, pp=pp, centre=centre, rg=rg, src=src, n=len(rg), steps=steps, close=r['close']))
print('events with a print', len(rows))
for s in SER:
    rs = [r for r in rows if r['s'] == s]
    print(s, 'events', len(rs), 'median rungs', st.median(r['n'] for r in rs), 'steps seen', st.mode([tuple(r['steps'][:1]) for r in rs]))
def fmt(x): return 'n/a' if x is None else f'{x:+.2f}'
print('\nTABLE Q3 (cents; print P_D, last print P_D-1 known at observation, ladder centre C = YES-mid 50% crossing)')
print('series | n events w/ centre | mean(P_D-C) | sd | t | mean(C-P_D-1) | mean(P_D-P_D-1) | sd(P_D-P_D-1) | sd(P_D-C) | corr(C-Pprev,P-Pprev)')
for s in SER + ('both',):
    rs = [r for r in rows if (s == 'both' or r['s'] == s) and r['centre'] is not None and r['pp'] is not None]
    a = [(r['pv'] - r['centre']) * 100 for r in rs]
    b = [(r['centre'] - r['pp']) * 100 for r in rs]
    c = [(r['pv'] - r['pp']) * 100 for r in rs]
    t = st.fmean(a) / (st.stdev(a) / math.sqrt(len(a)))
    cor = st.correlation(b, c)
    print(s, len(rs), fmt(st.fmean(a)), round(st.stdev(a), 2), round(t, 2), fmt(st.fmean(b)), fmt(st.fmean(c)), round(st.stdev(c), 2), round(st.stdev(a), 2), round(cor, 2))
print('\nBAND rungs (YES mid 10-25c, spread<=5c): strike relative to last print / centre / print; hit')
band = []
for r in rows:
    if r['pp'] is None: continue
    for (mid_id, k, mid, sp, pay) in r['rg']:
        if 0.10 <= mid < 0.25 and sp * 100 <= 5 + 1e-9:
            band.append(dict(s=r['s'], ev=r['ev'], k=k, mid=mid, pay=pay, kp=(k - r['pp']) * 100, kc=None if r['centre'] is None else (k - r['centre']) * 100, kv=(k - r['pv']) * 100, step=r['steps'][0] if r['steps'] else None, n=r['n'], upper=sum(1 for z in r['rg'] if z[1] > k)))
print('s | n | mean mid | hit | mean(K-Pprev) | mean(K-C) | mean(K-P) | median rungs above | median ladder size')
for s in SER + ('both',):
    b = [x for x in band if s == 'both' or x['s'] == s]
    if not b: continue
    print(s, len(b), round(100 * st.fmean(x['mid'] for x in b), 1), round(st.fmean(x['pay'] for x in b), 3), fmt(st.fmean(x['kp'] for x in b)), fmt(st.fmean(x['kc'] for x in b if x['kc'] is not None)), fmt(st.fmean(x['kv'] for x in b)), st.median(x['upper'] for x in b), st.median(x['n'] for x in b))
print('\nThe winning-for-YES band rungs (the losses of the NO strategy):')
for x in band:
    if x['pay'] == 1.0: print(x['s'], x['ev'], 'K', x['k'], 'mid', round(x['mid'], 3), 'K-Pprev', round(x['kp'], 2), 'K-C', fmt(x['kc']), 'K-P', round(x['kv'], 2))
print('\nrungs-per-event in band:', st.fmean([sum(1 for x in band if x['ev'] == e and x['s'] == s) for (s, e) in set((x['s'], x['ev']) for x in band)]), 'events with >=1:', len(set((x['s'], x['ev']) for x in band)))
# calibration of ladder in model-free way: P(YES) predicted by mid vs freq, by K-Pprev bucket
print('\nBand rung hit by K-Pprev bucket (cents):')
for lo, hi in ((-99, 0), (0, 1), (1, 2), (2, 4), (4, 99)):
    b = [x for x in band if lo <= x['kp'] < hi]
    if b: print(lo, hi, len(b), 'mid', round(100 * st.fmean(x['mid'] for x in b), 1), 'hit', round(st.fmean(x['pay'] for x in b), 3))
# does the print land above the previous print? sign stats
for s in SER:
    c = [(r['pv'] - r['pp']) * 100 for r in rows if r['s'] == s and r['pp'] is not None]
    print(s, 'P_D-P_D-1: n', len(c), 'mean', fmt(st.fmean(c)), 'sd', round(st.stdev(c), 2), 'median abs', round(st.median(abs(x) for x in c), 2), 'share >0', round(sum(1 for x in c if x > 0) / len(c), 2))
# halves of centre bias
for s in SER:
    rs = sorted([r for r in rows if r['s'] == s and r['centre'] is not None], key=lambda r: r['close'])
    a = [(r['pv'] - r['centre']) * 100 for r in rs]; k = len(a) // 2
    print(s, 'P-C halves', fmt(st.fmean(a[:k])), fmt(st.fmean(a[k:])))

# ---- extras: implied sd vs realized, band rungs after the last loss, regime
from statistics import NormalDist
nd = NormalDist()
print('\nIMPLIED vs REALIZED sd at the band rung (cents): z from the rung mid, K-C mean')
for s in SER:
    b = [x for x in band if x['s'] == s and x['kc'] is not None]
    kc = st.fmean(x['kc'] for x in b); mid = st.fmean(x['mid'] for x in b)
    z = nd.inv_cdf(1 - mid)
    rs = [r for r in rows if r['s'] == s and r['centre'] is not None]
    sdp = st.stdev((r['pv'] - r['centre']) * 100 for r in rs)
    print(s, 'n', len(b), 'K-C', round(kc, 2), 'mid', round(mid, 3), 'z', round(z, 2), 'implied sd', round(kc / z, 2), 'realized sd(P-C)', round(sdp, 2), 'ratio', round(kc / z / sdp, 2))
print('\nband events by month and hit:')
import collections
c = collections.defaultdict(lambda: [0, 0])
for x in band:
    m = D(x['ev']).strftime('%Y-%m'); c[m][0] += 1; c[m][1] += int(x['pay'])
for m in sorted(c): print(m, c[m])
print('\nband rungs after 2026-11-05:', sum(1 for x in band if D(x['ev']) > dt.date(2026, 11, 5)), 'hits', sum(int(x['pay']) for x in band if D(x['ev']) > dt.date(2026, 11, 5)))
