"""OVERREACT-822 part 1: price-path statistics of the KXHORMUZWEEKLY ladders in the recorded frames.
Read-only on data/. Run: python3 -I research/notes/overreact_822_hormuz_paths.py
Everything printed here is quoted in research/ideas/OVERREACT-822.md.
"""
import gzip, glob, json, math, time
import numpy as np

def tt(t): return time.strftime('%m-%d %H:%MZ', time.gmtime(t))

frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt'))
    frames.append((d['ts'], d['markets']))
print('frames', len(frames), tt(frames[0][0]), '->', tt(frames[-1][0]))

EVENTS = ['K:KXHORMUZWEEKLY-26DEC20', 'K:KXHORMUZWEEKLY-26DEC27']

def rungs(ms, ev):
    out = {}
    for m in ms:
        if m['event'] == ev:
            k = m['strike'].get('floor') if m.get('strike') else None
            if k is None: continue
            out[float(k)] = m
    return out

def mid(m):
    yb, ya = m.get('yb'), m.get('ya')
    if yb is None or ya is None: return None
    return (yb + ya) / 2

from math import erf, sqrt
def Phi(x): return 0.5 * (1 + erf(x / sqrt(2)))

def fit_centre(r):
    """Least-squares fit of P(total > K) = 1 - Phi((K+0.5-c)/w) to two-sided rung mids (spread<=6c, mid .03-.97).
    returns (c, w, n_anchor, rms) or None.  Grid search, no scipy."""
    pts = []
    for k, m in r.items():
        x = mid(m)
        if x is None: continue
        if m['ya'] - m['yb'] > 0.06 + 1e-9: continue
        if not (0.03 <= x <= 0.97): continue
        pts.append((k, x))
    if len(pts) < 5: return None
    ks = np.array([p[0] for p in pts]); ys = np.array([p[1] for p in pts])
    best = None
    for c in np.arange(8, 45, 0.1):
        for w in np.arange(1.5, 12, 0.1):
            pred = 1 - np.array([Phi((k + 0.5 - c) / w) for k in ks])
            e = float(np.sum((pred - ys) ** 2))
            if best is None or e < best[0]: best = (e, c, w)
    e, c, w = best
    return c, w, len(pts), math.sqrt(e / len(pts))

res = {}
for ev in EVENTS:
    rows = []
    for ts, ms in frames:
        r = rungs(ms, ev)
        if not r: continue
        ft = fit_centre(r)
        if ft: rows.append((ts, ft[0], ft[1], ft[2], ft[3], r))
    res[ev] = rows
    print('\n==', ev, 'fitted frames', len(rows))
    print('  centre c (calls): first', round(rows[0][1], 2), 'last', round(rows[-1][1], 2),
          'min', round(min(x[1] for x in rows), 2), 'max', round(max(x[1] for x in rows), 2))
    print('  width w (calls): median', round(float(np.median([x[2] for x in rows])), 2),
          ' median fit rms (c)', round(float(np.median([x[4] for x in rows])) * 100, 2))
    c = np.array([x[1] for x in rows]); t = np.array([x[0] for x in rows])
    dt = np.diff(t)
    ok = dt < 2700
    dc = np.diff(c)
    print('  frame-to-frame |dc| median', round(float(np.median(np.abs(dc[ok]))), 3), ' sd', round(float(dc[ok].std()), 3),
          ' (as share of w: %.2f)' % (float(dc[ok].std()) / float(np.median([x[2] for x in rows]))))
    # lag-1 autocorrelation of dc over consecutive valid intervals
    pairs = [(dc[i], dc[i + 1]) for i in range(len(dc) - 1) if ok[i] and ok[i + 1]]
    a = np.array(pairs)
    rho = float(np.corrcoef(a[:, 0], a[:, 1])[0, 1])
    # moving-block bootstrap of rho (blocks of 8 frames)
    rng = np.random.default_rng(822)
    n = len(a); B = 8
    boots = []
    for _ in range(2000):
        idx = []
        while len(idx) < n:
            s = int(rng.integers(0, max(1, n - B)))
            idx += list(range(s, min(n, s + B)))
        idx = idx[:n]
        boots.append(float(np.corrcoef(a[idx, 0], a[idx, 1])[0, 1]))
    lo, hi = np.percentile(boots, [5, 95])
    print('  lag-1 autocorr of dc: %.3f  (n=%d pairs, 90%% block-bootstrap [%.3f, %.3f])' % (rho, n, lo, hi))
    # variance ratios of centre
    for k in (2, 4, 8, 16):
        s = [(c[i + k] - c[i]) for i in range(len(c) - k) if (t[i + k] - t[i]) < 2700 * k]
        if len(s) > 5:
            vr = float(np.var(s)) / (k * float(np.var(dc[ok])))
            print('  variance ratio VR(%d) = %.2f  (n %d)' % (k, vr, len(s)))
    # centre path summary at 3h grid
    print('  centre path (every 6th fitted frame):', ' '.join('%s:%.1f' % (tt(x[0])[3:], x[1]) for x in rows[::6]))

# ---- part 1b: when does the centre move? |dc| by UTC hour bucket, and the width w over time
print('\n== part 1b: |dc| by UTC hour of the frame (both events pooled), and w over time')
for ev in EVENTS:
    rows = res[ev]
    t = np.array([x[0] for x in rows]); c = np.array([x[1] for x in rows]); w = np.array([x[2] for x in rows])
    hrs = np.array([time.gmtime(x)[3] for x in t[1:]])
    dc = np.diff(c); ok = np.diff(t) < 2700
    print(ev)
    for lo, hi in ((0, 6), (6, 12), (12, 18), (18, 24)):
        m = ok & (hrs >= lo) & (hrs < hi)
        print('   UTC %02d-%02d: n=%3d  mean|dc|=%.3f  mean dc=%+.3f' % (lo, hi, m.sum(), np.abs(dc[m]).mean(), dc[m].mean()))
    big = [(tt(t[i + 1]), round(float(dc[i]), 2)) for i in range(len(dc)) if ok[i] and abs(dc[i]) >= 0.8]
    print('   frames with |dc| >= 0.8 calls:', big)
    print('   w by every 12th frame:', ' '.join('%s:%.1f' % (tt(t[i])[3:], w[i]) for i in range(0, len(t), 12)))

# ---- part 2: microstructure of the Hormuz families against the six daily ladders (mid-zone rungs, two-sided)
print('\n== part 2: spread / displayed size / fee flag, mid-zone rungs (mid .10-.90, two-sided, all 113 frames)')
FAMS = ['KXHORMUZWEEKLY', 'KXHORMUZPEAK', 'KXHORMUZMAX', 'KXGOLDD', 'KXSILVERD', 'KXWTI', 'KXBRENTD', 'KXCOPPERD', 'KXNATGASD']
stat = {f: dict(sp=[], sz=[], vol24=[], fee=set(), tick=set()) for f in FAMS}
for ts, ms in frames:
    for m in ms:
        s = m.get('series')
        if s not in stat: continue
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None: continue
        mdp = (yb + ya) / 2
        if not (0.10 <= mdp <= 0.90): continue
        st = stat[s]
        st['sp'].append(ya - yb)
        st['sz'].append(min(m.get('ybs') or 0, m.get('yas') or 0))
        st['vol24'].append(m.get('vol24') or 0)
        st['fee'].add(json.dumps(m.get('fee'))); st['tick'].add(m.get('tick'))
print('%-16s %7s %9s %9s %9s %11s  fee / tick' % ('series', 'n', 'spr med', 'spr p75', 'size med', 'size p75'))
for f in FAMS:
    st = stat[f]
    if not st['sp']: print(f, 'no rows'); continue
    sp = np.array(st['sp']) * 100; sz = np.array(st['sz'])
    print('%-16s %7d %8.1fc %8.1fc %9.0f %11.0f  %s %s' % (f, len(sp), np.median(sp), np.percentile(sp, 75), np.median(sz), np.percentile(sz, 75),
          ','.join(sorted(st['fee'])), sorted(st['tick'])))

# ---- part 3: ATM-rung (mid nearest .5) frame-to-frame mid changes and their lag-1 autocorrelation, Hormuz weekly vs gold daily
print('\n== part 3: nearest-50c rung, 30-min mid change: size and lag-1 autocorrelation (one rung per frame, rung may change)')
def atm_series(ev):
    out = []
    for ts, ms in frames:
        best = None
        for m in ms:
            if m['event'] != ev: continue
            yb, ya = m.get('yb'), m.get('ya')
            if yb is None or ya is None: continue
            mdp = (yb + ya) / 2
            if best is None or abs(mdp - .5) < abs(best[1] - .5): best = (m['id'], mdp, ya - yb)
        if best: out.append((ts,) + best)
    return out
for ev in ['K:KXHORMUZWEEKLY-26DEC20', 'K:KXHORMUZWEEKLY-26DEC27', 'K:KXGOLDD-26DEC2117', 'K:KXBRENTD-26DEC2117']:
    s = atm_series(ev)
    if len(s) < 10: print(ev, 'too few'); continue
    # change in mid of the SAME rung between consecutive frames
    ch = []
    for i in range(1, len(s)):
        if s[i][1] == s[i - 1][1] and s[i][0] - s[i - 1][0] < 2700:
            ch.append(s[i][2] - s[i - 1][2])
    ch = np.array(ch)
    r = float(np.corrcoef(ch[:-1], ch[1:])[0, 1]) if len(ch) > 5 else float('nan')
    print('%-28s frames %3d same-rung changes %3d  mean|dmid| %.1fc  sd %.1fc  lag-1 corr %.2f  median spread %.1fc' % (
        ev, len(s), len(ch), np.abs(ch).mean() * 100, ch.std() * 100, r, np.median([x[3] for x in s]) * 100))
