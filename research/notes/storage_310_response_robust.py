"""STORAGE-310 step 2b: robustness of the same-frame ladder response (storage_310_ladder_response.py).
(1) alternative centre = linear 0.5-crossing of rung mids (two-sided, spread <= 4c); (2) circular-shift permutation p-value of the lag-0 coefficient;
(3) placebo instruments: gold perp ref, and the other product's wholesale; (4) control for WTI perp ref.
Run from the repo root: python3 -I research/notes/storage_310_response_robust.py .
"""
import sys, runpy, io, contextlib, math, json, glob, gzip, random, statistics as st, datetime as dt
root = sys.argv[1] if len(sys.argv) > 1 else '.'
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    g = runpy.run_path(root + '/research/notes/storage_310_ladder_facts.py', init_globals={}) if False else None
sys.argv = ['x', root]
with contextlib.redirect_stdout(buf):
    G = runpy.run_path(root + '/research/notes/storage_310_ladder_facts.py')
fs = sorted(glob.glob(root + '/data/snaps/*/*.json.gz'))
EV = {'gas': 'KXAAAGASW-26DEC28', 'diesel': 'KXDIESELW-26DEC28'}
frames = []
for f in fs:
    d = json.load(gzip.open(f, 'rt'))
    P = d['perps']
    row = {'ts': d['ts'], 'RBOB': P['P:KXRBOBFUTURE']['ref'] * 100, 'ULSD': P['P:KXDIESELFUTURE']['ref'] * 100,
           'GOLD': P['P:KXGOLDPERP']['ref'] * 1000 if 'P:KXGOLDPERP' in P else None, 'WTI': P['P:KXWTIFUTURE']['ref'] * 10000 if 'P:KXWTIFUTURE' in P else None}
    for key, ev in EV.items():
        rungs = [(m['strike']['floor'], m['yb'], m['ya']) for m in d['markets'] if m['event'] == 'K:' + ev and m.get('yb') is not None and m.get('ya') is not None and m['strike'].get('floor') is not None and 0 <= m['ya'] - m['yb'] <= 0.04]
        rungs.sort()
        c = None
        for (k0, b0, a0), (k1, b1, a1) in zip(rungs, rungs[1:]):
            m0, m1 = (b0 + a0) / 2, (b1 + a1) / 2
            if m0 >= 0.5 >= m1 and m0 > m1:
                c = (k0 + (m0 - 0.5) / (m0 - m1) * (k1 - k0)) * 100; break
        row['x_' + key] = c
    frames.append(row)
def ols1(x, y):
    n = len(y); mx, my = st.mean(x), st.mean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    e = [c - my - b * (a - mx) for a, c in zip(x, y)]
    se = math.sqrt(sum(v * v * (a - mx) ** 2 for v, a in zip(e, x))) / sxx   # HC0
    return b, se
def deltas(key, wkey, centre='fit'):
    T = [x[0] for x in G['series'][EV[key]] if x[1] is not None] if centre == 'fit' else None
    if centre == 'fit':
        C = {x[0]: x[1][0] * 100 for x in G['series'][EV[key]] if x[1] is not None}
    else:
        C = {f['ts']: f['x_' + key] for f in frames if f['x_' + key] is not None}
    W = {f['ts']: f[wkey] for f in frames if f[wkey] is not None}
    ts = sorted(C)
    dC, dW = [], []
    for a, b in zip(ts, ts[1:]):
        if b - a < 3600: dC.append(C[b] - C[a]); dW.append(W[b] - W[a])
    return dC, dW
print('lag-0 coefficient of d(centre, c) on d(instrument, c/gal)  [n pairs]; HC0 s.e.; permutation p = share of circular shifts (|s|>=3 frames) with |coef| >= observed')
random.seed(310)
for key, wk, other in (('gas', 'RBOB', 'ULSD'), ('diesel', 'ULSD', 'RBOB')):
    for centre in ('fit', 'cross'):
        dC, dW = deltas(key, wk, centre)
        b, se = ols1(dW, dC)
        n = len(dC); cnt = 0; tot = 0
        for s in range(3, n - 2):
            x = dW[s:] + dW[:s]
            bb, _ = ols1(x, dC); tot += 1; cnt += abs(bb) >= abs(b)
        print('%-6s centre=%-5s vs %-4s: coef %+.3f (se %.3f) n=%d  perm p=%.3f' % (key, centre, wk, b, se, n, cnt / tot))
    dC, dW = deltas(key, other)
    b, se = ols1(dW, dC); print('%-6s centre=fit   vs OTHER product wholesale (%s): coef %+.3f (se %.3f) n=%d' % (key, other, b, se, len(dC)))
    for ph in ('GOLD', 'WTI'):
        dC, dW = deltas(key, ph)
        if len(dC) > 8:
            b, se = ols1(dW, dC); print('%-6s centre=fit   placebo/instrument %-4s: coef %+.3f (se %.3f) n=%d  (units: c per 0.1c-equivalent of %s tick; scale-free t = %.1f)' % (key, ph, b, se, len(dC), ph, b / se))
print('sd of one-frame wholesale move: RBOB %.2f ULSD %.2f c/gal (all frames)' % (st.pstdev([b['RBOB'] - a['RBOB'] for a, b in zip(frames, frames[1:])]), st.pstdev([b['ULSD'] - a['ULSD'] for a, b in zip(frames, frames[1:])])))
