"""PASSTHROUGH-411 part 2 (researcher 2026-12-25): when a regional price-cycle restoration shows up in the 45 state change books,
how fast does the liquid national KXAAAGASD ladder for the same date follow?  Read-only.  python3 -I <this file>
Pre-declared: lead-lag is read from per-frame series for events D = 12-22 and 12-23 (the two wave days).
 NATIONAL  centre c_t = linear-interpolated strike where the mid of YES (price > K) crosses 0.5, using only two-sided adjacent rungs <= 1c apart in strike;
           x_t = (c_t - A) * 100 with A = settled print of D-1 (panel.prints).  
 STATE     S_t = number of the 45 states whose LI mid (two-sided) >= 0.5, and U_t = mean over states of (mid LI + mid SI - mid LD - mid SD) on two-sided rungs.
"""
import sys, re, json, time, collections, statistics as st
sys.path.insert(0, '/home/claude/kalshi-capital')
from engine import panel
D = 'data'
pr = panel.prints(D)
A = {}
for k, v in pr.items():
    m = re.match(r'K:KXAAAGASD-26DEC(\d\d)$', k)
    if m: A[int(m.group(1))] = v['v']
print('national prints', {d: A[d] for d in sorted(A) if d >= 18})
frames = list(panel.frames(D))
for D_ in (22, 23, 24):
    print('\n=== event day', D_, 'A(D-1) =', A.get(D_ - 1), 'print(D) =', A.get(D_), ' realised x = %.2fc' % (100 * (A[D_] - A[D_ - 1])))
    print('hh:mm  nat_x(c)  nspan  S(LI>=.5)  U   nStatesQuoted')
    for f in frames:
        if not f.get('ok', True): continue
        ts = f['ts']
        lad = {}
        S = 0; U = []; nq = 0
        for m in f['markets']:
            mid = m['id']
            mm = re.match(r'K:KXAAAGASD-26DEC%02d-([\d.]+)$' % D_, mid)
            if mm and m.get('yb') is not None and m.get('ya') is not None:
                lad[float(mm.group(1))] = (m['yb'] + m['ya']) / 2
            cs = re.match(r'K:KXAAAGASCD[A-Z]{2}-26DEC%02d-(\w+)$' % D_, mid)
            if cs and m.get('yb') is not None and m.get('ya') is not None:
                pass
        if not lad: continue
        ks = sorted(lad)
        c = None
        for a, b in zip(ks, ks[1:]):
            if b - a <= 0.011 and lad[a] >= 0.5 >= lad[b]:
                c = a + (lad[a] - 0.5) / max(lad[a] - lad[b], 1e-9) * (b - a); break
        # state aggregates
        byst = collections.defaultdict(dict)
        for m in f['markets']:
            cs = re.match(r'K:KXAAAGASCD([A-Z]{2})-26DEC%02d-(\w+)$' % D_, m['id'])
            if cs and m.get('yb') is not None and m.get('ya') is not None:
                byst[cs.group(1)][cs.group(2)] = (m['yb'] + m['ya']) / 2
        S = sum(1 for s, q in byst.items() if q.get('LI', 0) >= 0.5)
        u = [q.get('LI', 0) + q.get('SI', 0) - q.get('LD', 0) - q.get('SD', 0) for s, q in byst.items() if len(q) >= 3]
        h = time.gmtime(ts)
        if (h.tm_mday == D_ - 1 and h.tm_hour >= 13) or (h.tm_mday == D_ and h.tm_hour <= 9):
            print(time.strftime('%d %H:%M', h), ' nat_x %s' % ('%.2f' % (100 * (c - A[D_ - 1])) if c else '  -  '), ' S', S, ' U %.2f' % (st.mean(u) if u else float('nan')), ' nq', len(byst))

# ---------- lead-lag (appended, pre-declared as: corr of 1-frame changes, lags -3..+3 frames, events 22,23,24 pooled; S = count of states with LI mid>=.5)
import math
def series(D_):
    xs = []
    for f in frames:
        if not f.get('ok', True): continue
        h = time.gmtime(f['ts'])
        if not ((h.tm_mday == D_ - 1 and h.tm_hour >= 14) or (h.tm_mday == D_ and h.tm_hour <= 4)): continue
        lad = {}
        byst = collections.defaultdict(dict)
        for m in f['markets']:
            mm = re.match(r'K:KXAAAGASD-26DEC%02d-([\d.]+)$' % D_, m['id'])
            if mm and m.get('yb') is not None and m.get('ya') is not None: lad[float(mm.group(1))] = (m['yb'] + m['ya']) / 2
            cs = re.match(r'K:KXAAAGASCD([A-Z]{2})-26DEC%02d-(\w+)$' % D_, m['id'])
            if cs and m.get('yb') is not None and m.get('ya') is not None: byst[cs.group(1)][cs.group(2)] = (m['yb'] + m['ya']) / 2
        ks = sorted(lad); c = None
        for a, b in zip(ks, ks[1:]):
            if b - a <= 0.011 and lad[a] >= 0.5 >= lad[b]: c = a + (lad[a] - 0.5) / max(lad[a] - lad[b], 1e-9) * (b - a); break
        if c is None or len(byst) < 40: continue
        xs.append((100 * (c - A[D_ - 1]), sum(1 for q in byst.values() if q.get('LI', 0) >= 0.5)))
    return xs
print('\nlead-lag: corr( d nat_x(t), d S(t-k) ) k>0 means states LEAD the national ladder by k frames (~30 min)')
for k in range(-3, 4):
    a = []; b = []
    for D_ in (22, 23, 24):
        s = series(D_)
        dn = [s[i][0] - s[i - 1][0] for i in range(1, len(s))]
        dS = [s[i][1] - s[i - 1][1] for i in range(1, len(s))]
        for i in range(len(dn)):
            j = i - k
            if 0 <= j < len(dS): a.append(dn[i]); b.append(dS[j])
    ma, mb = st.mean(a), st.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b)); den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    print(' k=%+d n=%d corr=%+.2f' % (k, len(a), num / den if den else float('nan')))
print('final-frame nat_x error vs realised: ', end='')
for D_ in (22, 23, 24):
    s = series(D_); print(D_, 'last x %.2f realised %.2f; ' % (s[-1][0], 100 * (A[D_] - A[D_ - 1])), end='')
print()
