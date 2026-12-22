"""STORAGE-310 step 2: does the AAA W-28 ladder centre follow the wholesale perp within a frame or two?  (engine frames only)
Regress delta(ladder centre, cents) on delta(wholesale perp ref, cents/gal) at lags -1 (lead), 0, +1, +2 frames.
Gas W-28 vs RBOB perp ref; diesel W-28 vs ULSD perp ref.  OLS with an intercept, heteroskedasticity-robust (HC1) s.e.
A lead coefficient (centre moves BEFORE wholesale) or a lag-0 coefficient near the pass-through share means the ladder is not slow;
this is ONE episode (Mon 12-21 15:37Z .. Tue 12-22 09:02Z), so it is a feasibility/power check, not a verdict.
Run from the repo root: python3 -I research/notes/storage_310_ladder_response.py .
"""
import sys, runpy, io, contextlib, math, statistics as st, datetime as dt, random
sys.argv = ['x', sys.argv[1] if len(sys.argv) > 1 else '.']
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    g = runpy.run_path(sys.argv[1] + '/research/notes/storage_310_ladder_facts.py')
series, rb = g['series'], g['rb']
rbd = {t: (r, u) for t, r, u in rb}
def ols(X, y):
    n, k = len(y), len(X[0])
    XtX = [[sum(X[i][a] * X[i][b] for i in range(n)) for b in range(k)] for a in range(k)]
    Xty = [sum(X[i][a] * y[i] for i in range(n)) for a in range(k)]
    # invert
    A = [row[:] + [1 if i == j else 0 for j in range(k)] for i, row in enumerate(XtX)]
    for i in range(k):
        p = max(range(i, k), key=lambda r: abs(A[r][i])); A[i], A[p] = A[p], A[i]
        d = A[i][i]; A[i] = [v / d for v in A[i]]
        for r in range(k):
            if r != i:
                f = A[r][i]; A[r] = [a - f * b for a, b in zip(A[r], A[i])]
    inv = [row[k:] for row in A]
    b = [sum(inv[a][c] * Xty[c] for c in range(k)) for a in range(k)]
    e = [y[i] - sum(X[i][a] * b[a] for a in range(k)) for i in range(n)]
    S = [[sum(X[i][a] * X[i][c] * e[i] ** 2 for i in range(n)) for c in range(k)] for a in range(k)]
    V = [[sum(inv[a][p] * S[p][q] * inv[q][c] for p in range(k) for q in range(k)) * n / (n - k) for c in range(k)] for a in range(k)]
    r2 = 1 - sum(v * v for v in e) / sum((v - st.mean(y)) ** 2 for v in y)
    return b, [math.sqrt(V[i][i]) for i in range(k)], r2
for ev, col, lab in (('KXAAAGASW-26DEC28', 0, 'gas W-28 vs RBOB'), ('KXDIESELW-26DEC28', 1, 'diesel W-28 vs ULSD')):
    s = [x for x in series[ev] if x[1] is not None]
    # consecutive-frame deltas on a regular ~30 min grid only
    T, C, W = [x[0] for x in s], [x[1][0] * 100 for x in s], [rbd[x[0]][col] * 100 for x in s]
    dC = [C[i + 1] - C[i] for i in range(len(s) - 1)]; dW = [W[i + 1] - W[i] for i in range(len(s) - 1)]
    ok = [T[i + 1] - T[i] < 3600 for i in range(len(s) - 1)]
    print('\n%s: %d frames, %d usable deltas; sd dCentre %.2fc, sd dWholesale %.2fc/gal' % (lab, len(s), sum(ok), st.pstdev(dC), st.pstdev(dW)))
    for name, lags in (('lag0 only', [0]), ('lead(-1), lag0, +1, +2', [-1, 0, 1, 2]), ('lag0,+1,+2 (no lead)', [0, 1, 2])):
        X, y = [], []
        for i in range(len(dC)):
            if all(0 <= i - L < len(dC) and ok[i - L] for L in lags) and ok[i]:
                X.append([1.0] + [dW[i - L] for L in lags]); y.append(dC[i])
        if len(y) < 12: print('  too few'); continue
        b, se, r2 = ols(X, y)
        print('  %-26s n=%d  R2 %.2f  ' % (name, len(y), r2) + '  '.join('%s %+.3f (se %.3f)' % (nm, bb, ss) for nm, bb, ss in zip(['const'] + ['L%+d' % L for L in lags], b, se)))
    # cumulative: sum of dC over 3 frames following a >=1.0c wholesale move
    big = [i for i in range(len(dW)) if abs(dW[i]) >= 1.0 and ok[i]]
    print('  frames with |dWholesale| >= 1.0c: %d' % len(big))
    for i in big:
        nxt = [dC[j] for j in range(i, min(i + 4, len(dC)))]
        print('    %s dW %+.2fc -> dCentre next 4 frames (incl. same): %s  sum %+.2fc' % (dt.datetime.fromtimestamp(T[i + 1], dt.UTC).strftime('%d %H:%MZ'), dW[i], ' '.join('%+.2f' % v for v in nxt), sum(nxt)))
