"""OVERREACT-806 test B: ladder-level overreaction vs information, on the recorded 30-min frames.
Unit of observation = ONE LADDER (event) at ONE snapshot, not a rung: fit the ladder centre c_k and scale s_k
(probit/lognormal digital, free centre, anchors = two-sided 'greater' rungs, mid 3-97c, spread<=5c, >=5 anchors),
basis b_k = ln(c_k / S_k) with S_k = perp ref/cs at the same snapshot. d_k = b_k - b_{k-1}.
  overreaction  <=> d_{k+1} anti-correlated with d_k   (basis shift mean-reverts)
  information   <=> d_{k+1} uncorrelated / same sign when the perp moved the same way as the ladder.
Only snapshots k-1,k,k+1 with the perp open at all three and gap <= 35 min. Read-only; no network.
Run: python3 -I research/notes/overreact-ladder-basis-2026-12-21.py
"""
import json, gzip, glob, math, os, sys, statistics as st
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..') + '/'
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(R + 'data/snaps/*/*.json.gz')), key=lambda s: s['ts'])
SETTLED = json.load(open(R + 'data/meta/settled.json'))
YEAR = 365.25 * 86400
PERP = {'GOLD': 'KXGOLDPERP', 'SILVER': 'KXSILVERPERP', 'WTI': 'KXWTIFUTURE', 'BRENT': 'KXBRENTFUTURE',
        'COPPER': 'KXCOPPERPERP', 'NG': 'KXHHGASFUTURE'}
SERIES = ('KXGOLDD', 'KXSILVERD', 'KXWTI', 'KXBRENTD', 'KXCOPPERD', 'KXNATGASD')

def fee_c(p, n=1):               # taker fee per contract in dollars: ceil(0.07*C*P*(1-P)) cents per order, C=n
    return math.ceil(0.07 * n * p * (1 - p) * 100 - 1e-9) / 100 / n

def S_of(k, und):
    q = SN[k]['perps'].get('P:' + PERP[und])
    if not q or not q.get('open') or not q.get('ref'): return None
    return q['ref'] / q['cs']

def ladder(k):
    """{event: (und, close, [(K, yb, ya, ybs, yas, id)])}"""
    out = {}
    for m in SN[k]['markets']:
        if m['series'] not in SERIES or not m.get('strike') or m['strike']['type'] != 'greater': continue
        if m.get('status') != 'active' or m.get('yb') is None or m.get('ya') is None: continue
        if m['ya'] <= m['yb']: continue
        e = out.setdefault(m['event'], [m['und'], m['close'], []])
        e[2].append((m['strike']['floor'], m['yb'], m['ya'], m.get('ybs') or 0, m.get('yas') or 0, m['id']))
    return out

def pab(c, K, t, s):
    return norm.cdf((math.log(c / K) - 0.5 * s * s * t) / (s * math.sqrt(t)))

def fit(rungs, S, t, s0=0.3):
    A = [(K, (yb + ya) / 2) for K, yb, ya, *_ in rungs if 0.03 <= (yb + ya) / 2 <= 0.97 and ya - yb <= 0.05]
    if len(A) < 5: return None
    Ks = np.array([a[0] for a in A]); P = np.array([a[1] for a in A])
    f = lambda x: np.array([pab(x[0], K, t, x[1]) for K in Ks]) - P
    try:
        r = least_squares(f, [S, s0], bounds=([S * 0.9, 0.03], [S * 1.1, 3.0]))
    except Exception:
        return None
    rms = float(np.sqrt(np.mean(r.fun ** 2)))
    return r.x[0], r.x[1], rms, len(A)

def build():
    rows = []              # one row per (event, k) with fit
    byev = {}
    for k in range(len(SN)):
        for ev, (und, close, rungs) in ladder(k).items():
            S = S_of(k, und)
            if S is None: continue
            t = max(close - SN[k]['ts'], 60.0) / YEAR
            F = fit(rungs, S, t)
            if F is None: continue
            c, s, rms, n = F
            if rms > 0.04: continue
            byev.setdefault(ev, {})[k] = dict(k=k, ts=SN[k]['ts'], ev=ev, und=und, close=close, S=S, c=c, s=s, rms=rms, n=n,
                                              b=math.log(c / S), t_h=(close - SN[k]['ts']) / 3600, rungs=rungs)
    return byev

def nearest_atm(rungs, c):
    best = None
    for K, yb, ya, bs, as_, rid in rungs:
        if ya - yb > 0.04: continue
        mid = (yb + ya) / 2
        if not (0.3 <= mid <= 0.7): continue
        if best is None or abs(mid - 0.5) < abs((best[1] + best[2]) / 2 - 0.5): best = (K, yb, ya, bs, as_, rid)
    return best

if __name__ == '__main__':
    byev = build()
    print('events with fits:', {e.split('K:')[1]: len(v) for e, v in byev.items()})
    # triples
    trip = []
    for ev, d in byev.items():
        ks = sorted(d)
        for k in ks:
            if k - 1 in d and k + 1 in d:
                a, b, c = d[k - 1], d[k], d[k + 1]
                if b['ts'] - a['ts'] > 35 * 60 or c['ts'] - b['ts'] > 35 * 60: continue
                if b['t_h'] < 0.75: continue            # last 45 min before close excluded in this table (reported separately)
                trip.append(dict(ev=ev, und=b['und'], k=k, dprev=b['b'] - a['b'], dnext=c['b'] - b['b'], dS=math.log(b['S'] / a['S']),
                                 dc=math.log(b['c'] / a['c']), t_h=b['t_h'], s=b['s']))
    print('triples (k-1,k,k+1) with the perp open and t>0.75h:', len(trip))
    x = np.array([t['dprev'] for t in trip]); y = np.array([t['dnext'] for t in trip])
    print('\n[1] pooled autocorrelation of basis changes d_k -> d_{k+1}: corr %.3f  slope %.3f  n %d' % (np.corrcoef(x, y)[0, 1], np.polyfit(x, y, 1)[0], len(x)))
    for und in sorted(set(t['und'] for t in trip)):
        xx = np.array([t['dprev'] for t in trip if t['und'] == und]); yy = np.array([t['dnext'] for t in trip if t['und'] == und])
        if len(xx) > 5: print('    %-7s n=%3d corr %.3f slope %.3f sd(d) %.3f%%' % (und, len(xx), np.corrcoef(xx, yy)[0, 1], np.polyfit(xx, yy, 1)[0], 100 * xx.std()))
    # info vs overreaction conditioning on the perp
    print('\n[2] conditional on |d_k| >= q (q = 75th percentile of |d| per underlying), split by perp move share')
    big = []
    for und in sorted(set(t['und'] for t in trip)):
        T = [t for t in trip if t['und'] == und]; q = np.percentile([abs(t['dprev']) for t in T], 75)
        for t in T:
            if abs(t['dprev']) >= q: big.append(t)
    def summ(name, L):
        if len(L) < 3: print('   %-34s n=%d' % (name, len(L))); return
        rev = [-math.copysign(1, t['dprev']) * t['dnext'] for t in L]; mag = [abs(t['dprev']) for t in L]
        print('   %-34s n=%3d  mean reversion (next d against the jump) %+.4f%% of jump-size %.4f%%  t=%.2f' % (name, len(L), 100 * st.mean(rev), 100 * st.mean(mag), st.mean(rev) / (st.pstdev(rev) / math.sqrt(len(rev)) + 1e-12)))
    summ('all big |d|', big)
    summ('perp moved SAME dir as ladder', [t for t in big if t['dS'] * t['dprev'] > 0 and abs(t['dS']) >= 0.5 * abs(t['dc'])])
    summ('perp barely moved (|dS|<25% |dc|)', [t for t in big if abs(t['dS']) < 0.25 * abs(t['dc'])])
    summ('perp moved OPPOSITE', [t for t in big if t['dS'] * t['dc'] < 0])
    print()

    # [3] lag check: the perp ref is read at the tick start, the ladder over the next ~96 s (data/ticks.jsonl median slow tick 95.96 s).
    # Re-time S to ts + 48 s from the 2-min tape (data/meta/perp_tape.json covers only the last 24 h) and redo [1].
    import bisect
    TAPE = json.load(open(R + 'data/meta/perp_tape.json'))
    def S_tape(und, ts):
        rows = TAPE[PERP[und]]; xs = [r[0] for r in rows]
        i = bisect.bisect_right(xs, ts) - 1
        if i < 0 or i + 1 >= len(rows) or xs[i + 1] - xs[i] > 300: return None
        f = (ts - xs[i]) / (xs[i + 1] - xs[i]); q = SN[0]['perps']['P:' + PERP[und]]['cs']
        return (rows[i][4] * (1 - f) + rows[i + 1][4] * f) / q
    t0 = TAPE['KXGOLDPERP'][0][0]
    for LAG in (0, 48):
        tri = []
        for ev, d in byev.items():
            B = {}
            for k, r in d.items():
                if r['ts'] < t0: continue
                S2 = S_tape(r['und'], r['ts'] + LAG)
                if S2: B[k] = math.log(r['c'] / S2)
            for k in sorted(B):
                if k - 1 in B and k + 1 in B and d[k]['t_h'] > 0.75 and d[k + 1]['ts'] - d[k - 1]['ts'] < 3900:
                    tri.append((B[k] - B[k - 1], B[k + 1] - B[k]))
        xx = np.array([a for a, b in tri]); yy = np.array([b for a, b in tri])
        print('[3] lag %2d s: tape-timed basis (frames since %d): n=%d corr(d_k,d_k+1)=%.3f slope=%.3f sd(d)=%.3f%%' % (LAG, t0, len(xx), np.corrcoef(xx, yy)[0, 1], np.polyfit(xx, yy, 1)[0], 100 * xx.std()))
