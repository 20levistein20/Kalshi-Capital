"""OVERREACT-814, event E1 (Wed 2026-12-23, EIA print P = 15:30:00Z): the pre-registered statistic scored on the first print frames.

Read-only on data/snaps; no network.  Run: python3 -I research/notes/overreact-814-e1-score-2026-12-24.py  (deterministic).
Fit machinery (anchors, fit_norm, ladder/fit construction, basis_anchor) is COPIED UNCHANGED from overreact-814-ladder-frames-2026-12-22.py;
the rules scored are the idea file's "Pre-registered measurement" section (F0 = last frame <= P, F1/F2 the next two, valid iff gaps <= 35 min, F1 within 45 min of P,
perp open, ladder fits; b = frozen median ln(c/S) of up to 8 fits strictly before F0 within 6 h, at least 4; G_k, M_k, L_k as registered; trigger |M1| >= 4,
L1 >= half-spread + fee + 1c, ask size >= 50).  Convention choice (the file says "at or before F0"): b uses fits STRICTLY BEFORE F0 (the design script's
convention, no look-ahead into the F0 frame); the variant including F0 is printed too.
"""
"""OVERREACT-814 steps 2-3: what ladder frames exist around an EIA Wednesday print, the ladder microstructure in the print's clock slot on the one
ordinary Monday we have, the pre-registered statistic G on ordinary frames (the DESIGN sample), and the cost / power arithmetic for the 12-23 test.

Read-only on data/snaps/*/*.json.gz.  No network.  Run:  python3 -I research/notes/overreact-814-ladder-frames-2026-12-22.py  (deterministic, seeded)

Fit conventions are COPIED from research/notes/p8-leadlag-2026-12-22.py (anchors(), fit_norm()) and the causal basis from
research/notes/overreact-808-recentre-2026-12-22.py (basis_anchor(): median ln(c/S) of the previous 4-8 open fits within 6 h):
  anchors: two-sided 'greater' rungs, spread <= 5c, mid in [0.03, 0.97], >= 5 anchors, perp open;  c, w from least squares of mids on Phi((c-K)/w);
  S = perp ref / cs;  b = causal basis;
  G = 100 * 0.3989 * (c - S*exp(b)) / w   cents of the ATM rung  (signed: G < 0 means the ladder centre is BELOW what the perp implies, ladder cheap).
No look-ahead: G at frame t uses the fit at t, S at t, and b from fits strictly before t.
"""
import gzip, glob, json, math, os, sys, datetime, itertools
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
U = datetime.timezone.utc
YEAR = 365.25 * 86400
SPREAD_MAX = 0.05
MAXGAP = 35 * 60
BOOT = 4000
rng = np.random.default_rng(814)
SERIES = [('KXWTI', 'KXWTIFUTURE'), ('KXBRENTD', 'KXBRENTFUTURE'), ('KXBRENTW', 'KXBRENTFUTURE')]
PERP = dict(SERIES)

def iso(t): return datetime.datetime.fromtimestamp(t, U).strftime('%m-%d %H:%MZ')
def wd(t): return datetime.datetime.fromtimestamp(t, U).strftime('%a')
def fee_c(p, C=100):                      # cents per contract, ceil(0.07*C*P*(1-P)) dollars per order, C contracts
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / C

SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
N = len(SN); TS = [s['ts'] for s in SN]

OPEN = {p: [bool((s['perps'].get('P:' + p) or {}).get('open')) for s in SN] for p in set(PERP.values())}
S = {p: [((s['perps'].get('P:' + p) or {}).get('ref') or 0) / ((s['perps'].get('P:' + p) or {}).get('cs') or 1) or None for s in SN] for p in set(PERP.values())}

def anchors(rungs):
    A = []
    for r in rungs:
        yb, ya = r['yb'], r['ya']
        if yb is None or ya is None or not (ya > yb): continue
        if ya - yb > SPREAD_MAX + 1e-9: continue
        mid = (yb + ya) / 2
        if 0.03 <= mid <= 0.97: A.append((r['K'], mid))
    A.sort()
    return A

def fit_norm(A):
    K = np.array([a[0] for a in A]); P = np.array([a[1] for a in A])
    rng_ = K[-1] - K[0]
    if rng_ <= 0: return None
    o = np.argsort(P)
    c0 = float(np.interp(0.5, P[o], K[o]))
    pad = max(rng_, 0.01 * abs(c0))
    lo = [K[0] - pad, 1e-4 * abs(c0)]; hi = [K[-1] + pad, 0.5 * abs(c0)]
    best = None
    for wd_ in (4.0, 1.5, 8.0, 16.0):
        w0 = min(max(rng_ / wd_, 2e-4 * abs(c0)), hi[1] * 0.99)
        try:
            r = least_squares(lambda x: norm.cdf((x[0] - K) / x[1]) - P, [min(max(c0, lo[0] + 1e-9), hi[0] - 1e-9), w0], bounds=(lo, hi))
        except Exception:
            continue
        if best is None or r.cost < best.cost: best = r
    if best is None: return None
    c, w = best.x
    onb = (abs(c - lo[0]) < 1e-6 * pad) or (abs(c - hi[0]) < 1e-6 * pad) or w <= lo[1] * 1.0001 or w >= hi[1] * 0.9999
    return dict(c=float(c), w=float(w), rms=float(np.sqrt(np.mean(best.fun ** 2))), n=len(A), bound=bool(onb), ok=bool(best.success))

# ladders and fits
LAD = {s: [None] * N for s, _ in SERIES}
for i, s in enumerate(SN):
    for ser, _ in SERIES:
        evc = {}
        rows = [m for m in s['markets'] if m['series'] == ser]
        for m in rows: evc[m['event']] = min(evc.get(m['event'], 1e18), m['close'])
        cand = [(c, e) for e, c in evc.items() if c > s['ts']]
        if not cand: continue
        c, e = min(cand)
        rungs = []
        for m in rows:
            if m['event'] != e or not m.get('strike') or m['strike'].get('type') != 'greater' or m['strike'].get('floor') is None: continue
            rungs.append(dict(id=m['id'], K=float(m['strike']['floor']), yb=m.get('yb'), ya=m.get('ya'), ybs=m.get('ybs') or 0.0, yas=m.get('yas') or 0.0))
        LAD[ser][i] = dict(ev=e, close=c, rungs=rungs)
FIT = {s: [None] * N for s, _ in SERIES}
for ser, p in SERIES:
    for i in range(N):
        L = LAD[ser][i]
        if not L or not OPEN[p][i] or S[p][i] is None: continue
        A = anchors(L['rungs'])
        if len(A) < 5: continue
        f = fit_norm(A)
        if f is None or f['bound'] or not f['ok']: continue
        f.update(ev=L['ev'], close=L['close'], i=i, S=S[p][i])
        FIT[ser][i] = f
_=('fits (series: frames fitted of frames with a ladder): ' + ', '.join('%s %d/%d' % (s, sum(1 for f in FIT[s] if f), sum(1 for x in LAD[s] if x)) for s, _ in SERIES))

def atm(L):
    best = None
    for r in L['rungs']:
        if r['yb'] is None or r['ya'] is None or not (r['ya'] > r['yb']): continue
        m = (r['yb'] + r['ya']) / 2
        if best is None or abs(m - 0.5) < abs(best[0] - 0.5): best = (m, r)
    return best


def basis_anchor(ser, i, hours=6.0, kmin=4, kmax=8):   # COPIED UNCHANGED from the design script (fits strictly before frame i)
    xs = []
    for j in range(i - 1, -1, -1):
        if TS[i] - TS[j] > hours * 3600: break
        f = FIT[ser][j]
        if f: xs.append(math.log(f['c'] / f['S']))
        if len(xs) >= kmax: break
    return (float(np.median(xs)), len(xs)) if len(xs) >= kmin else (None, len(xs))

P = datetime.datetime(2026, 12, 23, 15, 30, tzinfo=U).timestamp()
i0 = max(i for i in range(N) if TS[i] <= P); i1, i2 = i0 + 1, i0 + 2
print('E1 print P = %s ; F0 %s  F1 %s  F2 %s ; gaps F0-F1 %.1f min, F1-F2 %.1f min, F1 after P %.1f min' % (
    iso(P), iso(TS[i0]), iso(TS[i1]), iso(TS[i2]), (TS[i1]-TS[i0])/60, (TS[i2]-TS[i1])/60, (TS[i1]-P)/60))
print('frames 14:30-17:30Z: ' + ', '.join(iso(t) for t in TS if P - 3600 <= t <= P + 7200))
def basis_incl(ser, i, hours=6.0, kmin=4, kmax=8):
    xs = []
    for j in range(i, -1, -1):
        if TS[i] - TS[j] > hours * 3600: break
        f = FIT[ser][j]
        if f: xs.append(math.log(f['c'] / f['S']))
        if len(xs) >= kmax: break
    return (float(np.median(xs)), len(xs)) if len(xs) >= kmin else (None, len(xs))
rows = []
for ser, p in SERIES:
    print('-' * 100); print(ser)
    why = []
    if not (TS[i1]-TS[i0] <= MAXGAP and TS[i2]-TS[i1] <= MAXGAP): why.append('frame gap > 35 min')
    if TS[i1] - P > 45 * 60: why.append('F1 > 45 min after P')
    for k in (i0, i1, i2):
        if not OPEN[p][k]: why.append('perp closed at ' + iso(TS[k]))
        L = LAD[ser][k]
        na = len(anchors(L['rungs'])) if L else 0
        print('  %s ladder %s anchors %d fit %s' % (iso(TS[k]), L['ev'].split(':')[-1] if L else None, na,
              ('c %.4f w %.4f S %.3f' % (FIT[ser][k]['c'], FIT[ser][k]['w'], FIT[ser][k]['S'])) if FIT[ser][k] else 'NONE'))
        if not FIT[ser][k]: why.append('no fit at %s (%d anchors)' % (iso(TS[k]), na))
    b, nb = basis_anchor(ser, i0); bi, nbi = basis_incl(ser, i0)
    print('  b strictly-before F0: %s (n=%d) ; incl. F0: %s (n=%d)' % (b, nb, bi, nbi))
    if b is None: why.append('b needs >= 4 fits')
    if why:
        print('  INVALID:', '; '.join(why)); rows.append(dict(ser=ser, valid=False)); continue
    f0 = FIT[ser][i0]
    out = {}
    for tag, bb in (('strict', b), ('incl', bi)):
        for k, ii in ((1, i1), (2, i2)):
            f = FIT[ser][ii]
            G_ = 39.89 * (f['c'] - f['S'] * math.exp(bb)) / f['w']
            M_ = 39.89 * (f['S'] - f0['S']) / f['w']
            out[(tag, k)] = (G_, M_, -np.sign(M_) * G_)
    for tag in ('strict', 'incl'):
        print('  [%s] G1 %+.3f M1 %+.3f L1 %+.3f | G2 %+.3f M2 %+.3f L2 %+.3f' % (tag, *out[(tag,1)], *out[(tag,2)]))
    G1, M1, L1 = out[('strict', 1)]
    a = atm(LAD[ser][i1]); rg = a[1]
    yes = G1 < 0
    ask = rg['ya'] if yes else 1 - rg['yb']; size = rg['yas'] if yes else rg['ybs']
    hs = 50 * (rg['ya'] - rg['yb']); fe = fee_c(ask)
    net = L1 - hs - fe
    trig = abs(M1) >= 4 and L1 >= hs + fe + 1.0 and size >= 50
    print('  ATM rung K %s yes %.2f/%.2f sizes bid %.1f ask %.1f | side by G: %s ask %.2f size %.1f half-spread %.2fc fee %.2fc | model net %+.2fc | trigger %s' % (
        rg['K'], rg['yb'], rg['ya'], rg['ybs'], rg['yas'], 'YES' if yes else 'NO', ask, size, hs, fe, net, 'FIRES' if trig else 'no'))
    rows.append(dict(ser=ser, valid=True, L1=L1, net=net, spread=100 * (rg['ya'] - rg['yb']), size=size, trig=trig, M1=M1))
v = [r for r in rows if r['valid']]
print('=' * 100)
print('E1 valid series-prints: %d of 3 (%s)' % (len(v), ', '.join(r['ser'] for r in v)))
if v:
    print('E1 cluster: mean L1 %+.2fc, mean model net %+.2fc, median F1 ATM spread %.1fc, triggers fired %d, K-C test (cluster mean L1 > 0): %s' % (
        np.mean([r['L1'] for r in v]), np.mean([r['net'] for r in v]), np.median([r['spread'] for r in v]), sum(r['trig'] for r in v),
        'PASS' if np.mean([r['L1'] for r in v]) > 0 else 'FAIL (counts toward K-C: 2 of 4 failing clusters fire it)'))
print('Registered kill thresholds are evaluated once, on 2027-01-14, over four clusters; this file only records E1.')
