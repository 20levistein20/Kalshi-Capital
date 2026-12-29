"""passthrough-433-2026-12-28.py -- Researcher (Head of Research shift 2026-12-28 bell C). PAPER MONEY, read-only.

QUESTION (PASSTHROUGH-433). Does the crude-oil wholesale move of the last 1-7 calendar days (KXWTI and KXBRENTD settlement
prints, 87 / 69 days from 2026-08-24, the only wholesale series the engine holds for 40+ days: the RBOB and DIESEL perp
candles hold 19 days, see section 0) predict the next AAA daily print change beyond the AAA series' own momentum (A, B),
and does the daily AAA ladder's centre miss it at the first listed hour (C, 12 h before the close)? D: the trade.

DECLARED BEFORE ANY NUMBER WAS COMPUTED (the script runs exactly this; nothing selected afterwards)
 Data: engine.panel.prints (AAA gas KXAAAGASD, diesel KXDIESELD exact 4-dp prints; KXWTI, KXBRENTD settlement prints),
   panel.history_frames + panel.frames for ladder quotes (history frames: hourly CLOSING bid/ask, sizes 0).
 y_f(D) = 100*(P_f(D) - P_f(D-1)) cents, one row per calendar day D (a distinct close day each), D >= 2026-08-31.
 x_c(d) = 100*ln(W_c(d)/W_c(previous print)) on a crude print date d, 0 on non-print days (weekends cumulate on Monday).
 Information rule: forecasting y(D) uses y(D-1), y(D-2) and crude prints dated <= D-1 (settled before the D print
   exists). Part C uses only crude prints whose close timestamp <= the frame timestamp.
 A. Lag scan: y(D) = a + b1 y(D-1) + b2 y(D-2) + g x_c(D-k), k = 1..7 separately; Newey-West (3 lags) t of g.
    Cells: 2 fuels x 2 crudes x 7 lags = 28. Bonferroni 5% needs |t| >= 3.0 (28 tests, z 2.91).
 B. PRIMARY (one cell per fuel x crude, 4): S3(D) = x_c(D-1)+x_c(D-2)+x_c(D-3). Walk-forward expanding OLS, first 50 rows
    train, rest OOS: AR2 vs AR2+S3, ratio of OOS MSE and Diebold-Mariano t (squared-error differences, NW 3 lags).
    SUPPORTED only if MSE ratio < 0.95 and DM |t| > 2 for BOTH crudes on the same fuel. Otherwise null.
    Directional threshold cells (12 = 2 fuels x 2 crudes x |S3| >= 1, 2, 3 %): share of days where the OOS AR2 residual
    has the sign of S3, binomial two-sided p against 0.5.
 C. Ladder at L = 12 h before close (last frame with ts <= close - 12 h; >= 4 two-sided rungs; centre = 0.5 crossing of
    mids). e = 100*(print - centre) cents. S3f = ln(W_last/W_ref) with W_last the last crude print closed before the
    frame and W_ref the last one closed 3 days before the frame. Regress e on S3f (slope, se, t, n) per fuel x crude (4).
 D. Trade (12 cells): if S3f >= +theta buy YES, <= -theta buy NO, on the two-sided rung whose mid is closest to 0.5
    (one rung per close day = one bet), taker at ask / (1 - bid), held to the print; net of ceil(0.07*C*P*(1-P)) at C=100,
    in cents per contract. theta 1, 2, 3 %.
 Total cells looked at: 28 + 4 + 12 + 4 + 12 = 60 (plus the descriptive lines, which select nothing).
Run (repo root):  python3 -I -W ignore research/notes/passthrough-433-2026-12-28.py
"""
import sys, math, datetime as dt
from collections import defaultdict
sys.path.insert(0, '.')
import numpy as np
from engine import panel

D = 'data'
UTC = dt.timezone.utc
MON = {'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12}
out = []
def P(s=''):
    out.append(s); print(s)
def day(ts): return dt.datetime.fromtimestamp(ts, UTC).date()
def evdate(ev):
    t = ev.split('-')[-1]
    return dt.date(2000 + int(t[:2]), MON[t[2:5].lower()], int(t[5:7]))

pr = panel.prints(D)
aaa = {'gas': {}, 'diesel': {}}
crude = {'WTI': {}, 'BRENT': {}}          # date -> (close_ts, value)
for k, v in pr.items():
    s = v.get('series')
    if s == 'KXAAAGASD': aaa['gas'][evdate(k)] = v['v']
    elif s == 'KXDIESELD': aaa['diesel'][evdate(k)] = v['v']
    elif s == 'KXWTI': crude['WTI'][day(v['close'])] = (v['close'], v['v'])
    elif s == 'KXBRENTD': crude['BRENT'][day(v['close'])] = (v['close'], v['v'])

P('passthrough-432 (paper money, read-only, deterministic)')
P('')
P('=== 0. DATA COVERAGE ===')
for f in aaa: P(f'AAA {f}: {len(aaa[f])} prints {min(aaa[f])} .. {max(aaa[f])}')
for c in crude: P(f'crude {c}: {len(crude[c])} settlement prints {min(crude[c])} .. {max(crude[c])}')
pc = panel.perp_candles(D)
for t in ('KXRBOBFUTURE', 'KXDIESELFUTURE'):
    v = pc[t]; days = sorted({day(r[0]) for r in v})
    P(f'perp {t}: {len(v)} hourly candles, {len(days)} calendar days {days[0]} .. {days[-1]}  '
      f'(a 40-independent-day wholesale-perp test needs 40 days incl. a 3-day look-back: earliest {days[0] + dt.timedelta(43)})')

# calendar day grid
d0 = dt.date(2026, 8, 22)
cal = [d0 + dt.timedelta(i) for i in range((max(aaa['gas']) - d0).days + 1)]
def y(f, d):
    a, b = aaa[f].get(d), aaa[f].get(d - dt.timedelta(1))
    return None if a is None or b is None else 100 * (a - b)
def xser(c):
    ds = sorted(crude[c]); x = {}
    for i in range(1, len(ds)):
        x[ds[i]] = 100 * math.log(crude[c][ds[i]][1] / crude[c][ds[i - 1]][1])
    return x
X = {c: xser(c) for c in crude}
def xs(c, d): return X[c].get(d, 0.0)

def nw_se(Xm, e, L=3):
    n, k = Xm.shape
    XtXi = np.linalg.inv(Xm.T @ Xm)
    u = Xm * e[:, None]
    S = u.T @ u
    for l in range(1, L + 1):
        w = 1 - l / (L + 1)
        G = u[l:].T @ u[:-l]
        S += w * (G + G.T)
    V = XtXi @ S @ XtXi
    return np.sqrt(np.diag(V))
def ols(Xm, yv):
    b = np.linalg.lstsq(Xm, yv, rcond=None)[0]
    return b, yv - Xm @ b

# ---- A. lag scan
P('')
P('=== A. LAG SCAN  y(D) on y(D-1), y(D-2), x_c(D-k)  (28 cells) ===')
P(f'{"fuel":7}{"crude":7}' + ''.join(f'{"k="+str(k):>14}' for k in range(1, 8)) + '   n')
cellsA = 0; sigA = []
for f in aaa:
    for c in crude:
        row = []; nn = 0
        for k in range(1, 8):
            rows = []
            for dd in cal:
                if dd < dt.date(2026, 8, 31): continue
                a, a1, a2 = y(f, dd), y(f, dd - dt.timedelta(1)), y(f, dd - dt.timedelta(2))
                if None in (a, a1, a2): continue
                rows.append((a, a1, a2, xs(c, dd - dt.timedelta(k))))
            R = np.array(rows); nn = len(R)
            Xm = np.column_stack([np.ones(nn), R[:, 1], R[:, 2], R[:, 3]])
            b, e = ols(Xm, R[:, 0]); se = nw_se(Xm, e)
            row.append((b[3], b[3] / se[3])); cellsA += 1
            if abs(b[3] / se[3]) >= 3.0: sigA.append((f, c, k, b[3], b[3] / se[3]))
        P(f'{f:7}{c:7}' + ''.join(f'{g:+7.3f}({t:+5.2f})' for g, t in row) + f'  {nn}')
P(f'(g in cents of AAA change per 1% crude move; (t) Newey-West 3 lags). Cells {cellsA}; |t| >= 3.0: '
  + ('; '.join(f'{f} {c} k={k} g {g:+.3f} t {t:+.2f}' for f, c, k, g, t in sigA) if sigA else 'none'))

# ---- B. walk-forward OOS
P('')
P('=== B. PRIMARY: walk-forward OOS, AR2 vs AR2 + S3 (cumulative crude move D-3..D-1) ===')
res = {}
dirrows = {}
for f in aaa:
    for c in crude:
        rows = []; ds = []
        for dd in cal:
            if dd < dt.date(2026, 8, 31): continue
            a, a1, a2 = y(f, dd), y(f, dd - dt.timedelta(1)), y(f, dd - dt.timedelta(2))
            if None in (a, a1, a2): continue
            s3 = sum(xs(c, dd - dt.timedelta(j)) for j in (1, 2, 3))
            rows.append((a, a1, a2, s3)); ds.append(dd)
        R = np.array(rows); n = len(R); n0 = 50
        e0 = []; e1 = []; r0 = []
        for t in range(n0, n):
            X0 = np.column_stack([np.ones(t), R[:t, 1], R[:t, 2]])
            X1 = np.column_stack([X0, R[:t, 3]])
            b0 = np.linalg.lstsq(X0, R[:t, 0], rcond=None)[0]; b1 = np.linalg.lstsq(X1, R[:t, 0], rcond=None)[0]
            p0 = b0 @ np.array([1, R[t, 1], R[t, 2]]); p1 = b1 @ np.array([1, R[t, 1], R[t, 2], R[t, 3]])
            e0.append(R[t, 0] - p0); e1.append(R[t, 0] - p1)
        e0 = np.array(e0); e1 = np.array(e1)
        dlt = e0 ** 2 - e1 ** 2
        Xm = np.ones((len(dlt), 1)); se = nw_se(Xm, dlt - dlt.mean())[0]
        dm = dlt.mean() / se
        mse0, mse1 = (e0 ** 2).mean(), (e1 ** 2).mean()
        res[(f, c)] = (len(e0), mse0, mse1, mse1 / mse0, dm)
        P(f'{f:7}{c:7} OOS n {len(e0):3d} ({ds[n0]}..{ds[-1]})  MSE AR2 {mse0:6.3f}  MSE +S3 {mse1:6.3f}  ratio {mse1 / mse0:5.3f}  DM t {dm:+5.2f}')
        # full-sample coefficient for the record
        Xf = np.column_stack([np.ones(n), R[:, 1], R[:, 2], R[:, 3]])
        bf, ef = ols(Xf, R[:, 0]); sef = nw_se(Xf, ef)
        P(f'        full-sample g(S3) = {bf[3]:+.4f} c per 1%  (NW se {sef[3]:.4f}, t {bf[3] / sef[3]:+.2f}, n {n}); AR2 b1 {bf[1]:+.3f} b2 {bf[2]:+.3f}')
        dirrows[(f, c)] = (R[n0:, 3], e0)
for f in aaa:
    ok = all(res[(f, c)][3] < 0.95 and abs(res[(f, c)][4]) > 2 for c in crude)
    P(f'verdict B {f}: {"SUPPORTED" if ok else "NOT SUPPORTED"} (needs ratio < 0.95 and |DM t| > 2 on both crudes)')
P('')
P('Directional threshold cells: OOS AR2 residual sign == sign(S3)  (12 cells)')
from math import comb
def binom_p(k, n):
    if n == 0: return float('nan')
    pk = [comb(n, i) * 0.5 ** n for i in range(n + 1)]
    return min(1.0, sum(p for p in pk if p <= pk[k] + 1e-15))
for (f, c), (s3, e0) in dirrows.items():
    cells = []
    for th in (1, 2, 3):
        m = np.abs(s3) >= th
        n = int(m.sum()); k = int((np.sign(e0[m]) == np.sign(s3[m])).sum())
        cells.append(f'|S3|>={th}%: {k}/{n} p {binom_p(k, n):.3f}')
    P(f'  {f:7}{c:7}' + '   '.join(cells))

# ---- C/D ladder
P('')
P('=== C. LADDER CENTRE ERROR AT 12 h vs THE CRUDE MOVE KNOWN AT THE FRAME  /  D. TRADE ===')
SERIES = {'KXAAAGASD': 'gas', 'KXDIESELD': 'diesel'}
frames = defaultdict(dict); close = {}; fuel = {}
def take(fr):
    for m in fr['markets']:
        s = m.get('series')
        if s in SERIES and m['close'] >= fr['ts'] and m.get('strike') and m['strike'].get('floor') is not None:
            e = m['event']; close[e] = m['close']; fuel[e] = SERIES[s]
            frames[e].setdefault(fr['ts'], {})[m['id']] = m
for fr in panel.history_frames(D): take(fr)
for fr in panel.frames(D): take(fr)
def centre_rung(rungs):
    pts = []
    for m in rungs.values():
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or ya < yb: continue
        pts.append((m['strike']['floor'], yb, ya, (yb + ya) / 2))
    pts.sort()
    if len(pts) < 4: return None
    for (k0, b0, a0, p0), (k1, b1, a1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 > p1:
            c = k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0)
            near = min(pts, key=lambda r: abs(r[3] - 0.5))
            return c, near
    return None
def sf(c, ts):
    ds = sorted((v[0], v[1]) for v in crude[c].values())
    last = [v for t, v in ds if t <= ts]; ref = [v for t, v in ds if t <= ts - 3 * 86400]
    if not last or not ref: return None
    return 100 * math.log(last[-1] / ref[-1])
def fee(C, p):
    return math.ceil(0.07 * C * p * (1 - p) - 1e-9) / C
def x1f(c, ts):
    ds = sorted((v[0], v[1]) for v in crude[c].values())
    vs = [v for t, v in ds if t <= ts]
    return None if len(vs) < 2 else 100 * math.log(vs[-1] / vs[-2])
def build(L):
    rows = []; cnt = defaultdict(int)
    for e in sorted(frames, key=lambda e: close[e]):
        f = fuel[e]; d = evdate(e); tgt = aaa[f].get(d)
        if tgt is None: cnt['no_print'] += 1; continue
        ts = [t for t in frames[e] if t <= close[e] - L * 3600]
        if not ts: cnt['no_frame'] += 1; continue
        t = max(ts); r = centre_rung(frames[e][t])
        if r is None: cnt['no_centre'] += 1; continue
        c, near = r
        rows.append(dict(f=f, d=d, t=t, e=100 * (tgt - c), near=near, tgt=tgt,
                         s={cc: sf(cc, t) for cc in crude}, x1={cc: x1f(cc, t) for cc in crude},
                         lastdate={cc: max((dd for dd, v in crude[cc].items() if v[0] <= t), default=None) for cc in crude}))
    return rows, cnt
evrows, cnt = build(12)
P('events kept per fuel: ' + ', '.join(f'{f} {sum(1 for r in evrows if r["f"] == f)}' for f in aaa) + f'; dropped {dict(cnt)}')
for f in aaa:
    ee = [r['e'] for r in evrows if r['f'] == f]
    P(f'  {f}: centre error mean {np.mean(ee):+.3f}c sd {np.std(ee, ddof=1):.3f}c n {len(ee)}')
P('')
P('C. e (cents) on S3f (% crude move, 3 days to the frame):')
for f in aaa:
    for c in crude:
        rr = [(r['s'][c], r['e']) for r in evrows if r['f'] == f and r['s'][c] is not None]
        if len(rr) < 10: P(f'  {f} {c}: n {len(rr)} too few'); continue
        Z = np.array(rr); n = len(Z)
        Xm = np.column_stack([np.ones(n), Z[:, 0]]); b, ee = ols(Xm, Z[:, 1]); se = nw_se(Xm, ee)
        P(f'  {f:7}{c:7} slope {b[1]:+.4f} c per 1% (NW se {se[1]:.4f}, t {b[1] / se[1]:+.2f}) n {n}; sd(S3f) {Z[:, 0].std(ddof=1):.2f}%')
P('')
P('D. Trade: S3f >= +th buy YES / <= -th buy NO on the rung nearest 50c, taker, held to the print, net of fee (c per contract, C=100)')
for f in aaa:
    for c in crude:
        for th in (1, 2, 3):
            pn = []; hit = 0
            for r in evrows:
                if r['f'] != f or r['s'][c] is None or abs(r['s'][c]) < th: continue
                K, yb, ya, mid = r['near']; yes = r['tgt'] > K
                if r['s'][c] > 0:
                    cost = ya; pay = 1.0 if yes else 0.0
                else:
                    cost = 1 - yb; pay = 0.0 if yes else 1.0
                net = 100 * (pay - cost - fee(100, cost)); pn.append(net)
            n = len(pn)
            if n < 2: P(f'  {f:7}{c:6} th {th}%: n {n}'); continue
            m = np.mean(pn); s = np.std(pn, ddof=1) / math.sqrt(n)
            P(f'  {f:7}{c:6} th {th}%: n {n:3d} mean net {m:+7.2f}c se {s:5.2f} t {m / s:+5.2f} wins {sum(1 for x in pn if x > 0)}')
# fee arithmetic
P('')
P('fee arithmetic (C=100): P=0.50 -> ceil(0.07*100*0.25)=ceil(1.75)=2 contracts-cents -> 2.00c per contract; '
  'P=0.40 -> ceil(1.68)=2c; P=0.10 -> ceil(0.63)=1c. Half-spread at the touch of the nearest-50c rung is in the entry price.')

# ---- E. added after A-D (post-hoc, labelled): later frames, once the previous day's crude print is in the frame
P('')
P('=== E. ADDED AFTER SEEING A (k=1 was the only cell past Bonferroni) - POST-HOC, NOT PART OF THE DECLARED VERDICT ===')
P('Same ladder test at L = 6, 4, 2 h before the close; signals known at the frame: S3f and x1f (last crude print vs the one before).')
P('Extra cells: 3 leads x 4 x 2 signals = 24 regressions + 24 trade cells; running total of cells looked at: 60 + 48 = 108.')
for L in (6, 4, 2):
    rows, cn = build(L)
    P(f'--- L = {L} h: events ' + ', '.join(f'{f} {sum(1 for r in rows if r["f"] == f)}' for f in aaa) + f'; dropped {dict(cn)}')
    for f in aaa:
        ee = [r['e'] for r in rows if r['f'] == f]
        P(f'  {f}: centre error mean {np.mean(ee):+.3f}c sd {np.std(ee, ddof=1):.3f}c n {len(ee)}')
        for c in crude:
            for nm, key in (('S3f', 's'), ('x1f', 'x1')):
                rr = [(r[key][c], r['e']) for r in rows if r['f'] == f and r[key][c] is not None]
                Z = np.array(rr); n = len(Z)
                Xm = np.column_stack([np.ones(n), Z[:, 0]]); b, ee2 = ols(Xm, Z[:, 1]); se = nw_se(Xm, ee2)
                ld = [r['lastdate'][c] for r in rows if r['f'] == f and r[key][c] is not None]
                same = sum(1 for r in rows if r['f'] == f and r['lastdate'][c] == r['d'] - dt.timedelta(1))
                P(f'    {c:6}{nm}: slope {b[1]:+.4f} c per 1% (NW se {se[1]:.4f}, t {b[1] / se[1]:+.2f}) n {n}  (frames whose last crude print is D-1: {same})')
    for f in aaa:
        for c in crude:
            for nm, key in (('S3f', 's'), ('x1f', 'x1')):
                for th in (1, 2):
                    pn = []
                    for r in rows:
                        v = r[key][c]
                        if r['f'] != f or v is None or abs(v) < th: continue
                        K, yb, ya, mid = r['near']; yes = r['tgt'] > K
                        if v > 0: cost = ya; pay = 1.0 if yes else 0.0
                        else: cost = 1 - yb; pay = 0.0 if yes else 1.0
                        pn.append(100 * (pay - cost - fee(100, cost)))
                    n = len(pn)
                    if n < 2: continue
                    m = np.mean(pn); sdv = np.std(pn, ddof=1) / math.sqrt(n)
                    P(f'    trade L{L} {f:7}{c:6}{nm} th {th}%: n {n:3d} mean net {m:+7.2f}c se {sdv:5.2f} t {m / sdv:+5.2f}')

# ---- F. robustness of the one cell past Bonferroni, and power (post-hoc, labelled)
P('')
P('=== F. POST-HOC ROBUSTNESS of A (k=1) and POWER ===')
def rows_for(f, c, k, lo, hi):
    rr = []
    for dd in cal:
        if dd < lo or dd > hi: continue
        a, a1, a2 = y(f, dd), y(f, dd - dt.timedelta(1)), y(f, dd - dt.timedelta(2))
        if None in (a, a1, a2): continue
        rr.append((a, a1, a2, xs(c, dd - dt.timedelta(k))))
    return np.array(rr)
for f in aaa:
    for c in crude:
        for nm, lo, hi in (('all', dt.date(2026, 8, 31), dt.date(2026, 12, 28)), ('08-31..10-19', dt.date(2026, 8, 31), dt.date(2026, 10, 19)),
                           ('10-20..12-28', dt.date(2026, 10, 20), dt.date(2026, 12, 28)),
                           ('ex Sep rise', dt.date(2026, 10, 1), dt.date(2026, 12, 28))):
            R = rows_for(f, c, 1, lo, hi); n = len(R)
            Xm = np.column_stack([np.ones(n), R[:, 1], R[:, 2], R[:, 3]]); b, ee = ols(Xm, R[:, 0]); se = nw_se(Xm, ee)
            P(f'  k=1 {f:7}{c:6}{nm:14} g {b[3]:+.3f} (t {b[3] / se[3]:+.2f}) n {n}')
        # same, y on x only for correlation and big-move days
        R = rows_for(f, c, 1, dt.date(2026, 8, 31), dt.date(2026, 12, 28))
        big = np.abs(R[:, 3]) >= 2
        P(f'  k=1 {f:7}{c:6} days with |x(D-1)| >= 2%: {int(big.sum())} of {len(R)}; mean y when x>=+2%: {R[R[:,3]>=2,0].mean():+.2f}c (n {int((R[:,3]>=2).sum())}), x<=-2%: {R[R[:,3]<=-2,0].mean():+.2f}c (n {int((R[:,3]<=-2).sum())}), all {R[:,0].mean():+.2f}c')
P('power: a lead worth the wall must shift the ladder centre by >= wall/density. Density = 100*0.3989/RMSE(e) pp per cent; wall 2.3c.')
for L, f, sdv in ((12, 'gas', 0.918), (12, 'diesel', 0.995), (2, 'gas', 0.323), (2, 'diesel', 0.591)):
    d = 100 * 0.3989 / sdv; need = 2.3 / d
    P(f'  L={L:2d}h {f:7} sd(e) {sdv:.3f}c density {d:5.1f} pp/c -> wall-clearing centre miss {need:.3f}c; at sd(S3f) 3.8% that is a slope of {need / 3.8:.4f} c per 1%')
P('  minimum detectable slope at 80% power (2.8 x NW se) from section C/E: L=12 gas WTI 2.8*0.0178 = 0.050; L=2 gas WTI 2.8*0.0161 = 0.045 c per 1%.')
open('research/notes/passthrough-433-2026-12-28.out.txt', 'w').write('\n'.join(out) + '\n')
