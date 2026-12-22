"""Public-data storage-change forecast test (STORAGE-306). Read-only; prints every number it uses.
Usage: python3 -I research/notes/storage_forecast_2026-12-22.py [path/to/perp_candles.json]
Data: storage_forecast_2026-12-22.data.py (transcribed from pages opened on 2026-12-22; see its docstring).
No look-ahead: every forecast for week-ending d uses only stocks with week-ending <= d-7 and (HDD model) HDD of days <= d.
Sign convention: net change = stocks(d) - stocks(d-7); injection > 0.
"""
import sys, math, datetime as dt, statistics as st, importlib.util, os
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('sdata', os.path.join(HERE, 'storage_forecast_2026-12-22.data.py'))
D = importlib.util.module_from_spec(spec); spec.loader.exec_module(D)
S = D.stocks(); HDD = D.hdd()
W = sorted(S)
def dS(d):
    p = d - dt.timedelta(days=7)
    return S[d] - S[p] if d in S and p in S else None
def yr_ago(d, k):
    """Friday week-ending nearest to the same calendar date k years earlier."""
    try: t = d.replace(year=d.year - k)
    except ValueError: t = d.replace(year=d.year - k, day=28)
    best = None
    for off in range(-3, 4):
        c = t + dt.timedelta(days=off)
        if c.weekday() == 4: best = c
    return best
def N1(d):
    return dS(yr_ago(d, 1))
def N2(d):
    v = [dS(yr_ago(d, k)) for k in range(1, 6)]
    return None if any(x is None for x in v) else sum(v) / 5.0
def N3(d):
    """5y avg plus mean miss of the previous 2 weeks vs their own 5y avg (persistence of the weather/structure regime)."""
    r = []
    for j in (1, 2):
        p = d - dt.timedelta(days=7 * j); a, n = dS(p), N2(p)
        if a is None or n is None: return None
        r.append(a - n)
    base = N2(d)
    return None if base is None else base + sum(r) / 2.0
def rms(x): return math.sqrt(sum(e * e for e in x) / len(x)) if x else float('nan')
def mae(x): return sum(abs(e) for e in x) / len(x) if x else float('nan')
def winter(d): return d.month in (11, 12, 1, 2, 3)
def season_label(d): return '%d-%02d' % (d.year if d.month >= 11 else d.year - 1, (d.year + 1 if d.month >= 11 else d.year) % 100)

print('=== 0. Data: weekly stocks %s .. %s (n=%d weeks); net changes for %d weeks' % (W[0], W[-1], len(W), len(W) - 1))
# ---------- A. naive baselines over 7 winters ----------
print('\n=== A. Naive baselines vs actual, heating-season weeks (Nov-Mar), 2019-2026 (needs 5y of history => from 2019)')
rowsA = []
for d in W:
    if d < dt.date(2019, 2, 1) or not winter(d): continue
    a = dS(d); n1, n2, n3 = N1(d), N2(d), N3(d)
    if None in (a, n1, n2, n3): continue
    rowsA.append((d, a, n1, n2, n3))
print('n weeks = %d; actual weekly change: rms %.1f Bcf, mean |.| %.1f' % (len(rowsA), rms([r[1] for r in rowsA]), mae([r[1] for r in rowsA])))
for nm, i in (('N1 same week last year', 2), ('N2 five-year average change', 3), ('N3 5y avg + last-2-week miss', 4)):
    e = [r[1] - r[i] for r in rowsA]
    print('%-32s rms err %5.1f Bcf  mean|err| %5.1f  bias %+5.1f' % (nm, rms(e), mae(e), st.mean(e)))
print('by winter (rms err, Bcf): season  n   N1     N2     N3')
seas = sorted(set(season_label(r[0]) for r in rowsA))
for s in seas:
    rr = [r for r in rowsA if season_label(r[0]) == s]
    print('   %s  %2d  %5.1f  %5.1f  %5.1f' % (s, len(rr), rms([r[1]-r[2] for r in rr]), rms([r[1]-r[3] for r in rr]), rms([r[1]-r[4] for r in rr])))
# same, restricted to Nov 7 - Dec 31 weeks (the window of the two scheduled releases)
rr = [r for r in rowsA if r[0].month in (11, 12)]
print('Nov-Dec weeks only n=%d: N1 rms %.1f, N2 rms %.1f, N3 rms %.1f' % (len(rr), rms([r[1]-r[2] for r in rr]), rms([r[1]-r[3] for r in rr]), rms([r[1]-r[4] for r in rr])))

# ---------- B. HDD model on the weeks where a full Sat-Fri HDD week is in the public file ----------
def hdd_week(d):
    days = [d - dt.timedelta(days=i) for i in range(7)]
    if any(x not in HDD for x in days): return None
    return sum(HDD[x] for x in days)
wk = []
for d in W:
    if d.year != 2026: continue
    h = hdd_week(d); a = dS(d); n2 = N2(d); n1 = N1(d); n3 = N3(d)
    if h is None or a is None or n2 is None: continue
    wk.append(dict(d=d, a=a, h=h, n1=n1, n2=n2, n3=n3))
print('\n=== B. HDD-model sample: 2026 weeks with a complete Sat-Fri HDD week (CPC population-weighted CONUS): n=%d' % len(wk))
print('   weeks:', wk[0]['d'], '..', wk[-1]['d'], '(Jan 9-Apr 24 and Oct 9-Dec 11); HDD range %d-%d; HDD for 2025 and 2024 could not be opened' % (min(w['h'] for w in wk), max(w['h'] for w in wk)))
def ols(X, y):
    """tiny OLS via normal equations (X list of rows incl. intercept)."""
    k = len(X[0]); A = [[sum(r[i] * r[j] for r in X) for j in range(k)] for i in range(k)]; b = [sum(r[i] * yy for r, yy in zip(X, y)) for i in range(k)]
    for i in range(k):
        p = max(range(i, k), key=lambda r: abs(A[r][i])); A[i], A[p] = A[p], A[i]; b[i], b[p] = b[p], b[i]
        for r in range(i + 1, k):
            f = A[r][i] / A[i][i]
            for c in range(i, k): A[r][c] -= f * A[i][c]
            b[r] -= f * b[i]
    beta = [0.0] * k
    for i in reversed(range(k)):
        beta[i] = (b[i] - sum(A[i][c] * beta[c] for c in range(i + 1, k))) / A[i][i]
    return beta
def feats(w, model):
    return {'H1': [1, w['h']], 'H2': [1, w['h'], w['n2']]}[model]
def fit(rows, model): return ols([feats(w, model) for w in rows], [w['a'] for w in rows])
def pred(beta, w, model): return sum(b * f for b, f in zip(beta, feats(w, model)))
res = {}
for m in ('H1', 'H2'):
    beta_all = fit(wk, m)
    print('%s full-sample coefficients (in-sample, n=%d):' % (m, len(wk)), ['%.3f' % b for b in beta_all],
          '=> %s' % ('intercept, Bcf per HDD-week unit' if m == 'H1' else 'intercept, Bcf per HDD, weight on 5y-avg change'))
    loo = []
    for i, w in enumerate(wk):
        tr = wk[:i] + wk[i + 1:]; loo.append(w['a'] - pred(fit(tr, m), w, m))
    exp = []; MINTR = 10
    for i, w in enumerate(wk):
        if i < MINTR: continue
        exp.append(w['a'] - pred(fit(wk[:i], m), w, m))
    ins = [w['a'] - pred(beta_all, w, m) for w in wk]
    res[m] = (loo, exp, ins)
    print('   %s rms err: in-sample %.1f | leave-one-out %.1f (n=%d) | expanding-window chronological, first %d weeks as training %.1f (n=%d)' % (m, rms(ins), rms(loo), len(loo), MINTR, rms(exp), len(exp)))
# H3 (ADDED AFTER seeing the Nov-Dec residuals of H1/H2 - forking path, flagged): H1 plus the mean miss of the last two weeks
def h3_pred(train, w):
    b = fit(train, 'H1'); last = train[-2:]
    adj = sum(x['a'] - pred(b, x, 'H1') for x in last) / len(last)
    return pred(b, w, 'H1') + adj
exp3 = [wk[i]['a'] - h3_pred(wk[:i], wk[i]) for i in range(10, len(wk))]
res['H3'] = (None, exp3, None)
print('H3 (H1 + last-2-week miss; post-hoc variant): expanding-window rms %.1f (n=%d)' % (rms(exp3), len(exp3)))
# H1 restricted to heating weeks (HDD >= 80), where the Dec 23 / Dec 31 weeks sit (HDD 120-190). Also post-hoc.
hw = [w for w in wk if w['h'] >= 80]
loo_h = []
for i, w in enumerate(hw):
    tr = hw[:i] + hw[i + 1:]; loo_h.append(w['a'] - pred(fit(tr, 'H1'), w, 'H1'))
print('H1 on HDD>=80 weeks only (post-hoc subset): n=%d, slope %.3f Bcf/HDD, intercept %.1f, LOO rms %.1f Bcf; N2 on the same weeks rms %.1f; sign of actual change = draw in %d of %d'
      % (len(hw), fit(hw, 'H1')[1], fit(hw, 'H1')[0], rms(loo_h), rms([w['a'] - w['n2'] for w in hw]), sum(1 for w in hw if w['a'] < 0), len(hw)))
res['H1hw'] = (loo_h, None, None)
ex_idx = range(10, len(wk))
print('Naive baselines on the SAME weeks:')
for nm, key in (('N1', 'n1'), ('N2', 'n2'), ('N3', 'n3')):
    e_all = [w['a'] - w[key] for w in wk if w[key] is not None]
    e_ex = [wk[i]['a'] - wk[i][key] for i in ex_idx if wk[i][key] is not None]
    print('   %s rms err all %d weeks %.1f | the %d expanding-window weeks %.1f' % (nm, len(e_all), rms(e_all), len(e_ex), rms(e_ex)))
print('   actual change sd over these weeks %.1f Bcf (a constant forecast = mean would score about this)' % st.pstdev([w['a'] for w in wk]))
print('   HDD-only slope (H1, in-sample) = %.3f Bcf per HDD-week unit (sign check: more HDD => bigger draw => negative)' % fit(wk, 'H1')[1])
print('   residual table (H1 LOO), week-ending, actual, HDD, 5y avg, LOO error:')
for w, e in zip(wk, res['H1'][0]): print('     %s act %5d  HDD %3d  N2 %6.1f  H1-LOO err %+6.1f' % (w['d'], w['a'], w['h'], w['n2'], e))

# ---------- C. consensus benchmark (opened sources) ----------
print('\n=== C. Consensus benchmark (opened source, not computed here)')
print('   OU/Price Reactions report Table 1: Bloomberg median consensus, 2003-07-16..2017-06-30, raw surprise sd 8.39 Bcf, mean |surprise| 6.35 Bcf, mean +0.36, 22.3 analysts; Table 2 n=725')
print('   Dec 17 2026 release: actual -55 vs four estimates -41,-42,-43,-43 (Energy Edge): surprise -12 to -14 Bcf = about 1.4-1.7 sd of 8.39')
CONS_SD, CONS_MAE = 8.39, 6.35
for m in ('H1', 'H2'):
    loo, exp, ins = res[m]
    print('   %s LOO rms %.1f = %.1fx the consensus sd; expanding rms %.1f = %.1fx' % (m, rms(loo), rms(loo) / CONS_SD, rms(exp), rms(exp) / CONS_SD))
print('   N2 (five-year average) winter rms %.1f = %.1fx the consensus sd' % (rms([r[1]-r[3] for r in rowsA]), rms([r[1]-r[3] for r in rowsA]) / CONS_SD))

# ---------- D. cents per Bcf ----------
print('\n=== D. Bcf -> cents of HH (elasticities as opened; see note for provenance)')
S_now = S[dt.date(2026, 12, 11)]; px = 331.6  # perp reference 0.3316 x 10 = $3.316 per MMBtu (connector 2026-12-22T07:38Z; contract_size 0.1)
cands = [('Halova et al 2013 as cited in STORAGE-305 (NOT re-opened): -2.4% per +1% of stocks', 2.4 / (0.01 * S_now)),
         ('Gay et al 2009 via OU report p.15: -1.3% per +1% of stocks', 1.3 / (0.01 * S_now)),
         ('OU report Table 2: -1.005 per sd (8.39 Bcf); UNITS NOT STATED, ASSUMED percent', 1.005 / 8.39)]
for nm, pct in cands:
    print('   %-95s %.3f%% per Bcf = %.3f c per MMBtu per Bcf at %.1f c' % (nm, pct, pct / 100 * px, px))
RMS_FOR_PX = {m: rms(res[m][0]) for m in ('H1', 'H2', 'H1hw')}
print('   price-equivalent of the model error: rms err x cents-per-Bcf:')
for m, v in RMS_FOR_PX.items():
    print('     %s LOO rms %.1f Bcf -> %s' % (m, v, ', '.join('%.1fc' % (v * p / 100 * px) for _, p in cands)))
print('   price-equivalent of consensus sd 8.39 Bcf -> %s' % ', '.join('%.1fc' % (8.39 * p / 100 * px) for _, p in cands))
print('   Break-even from STORAGE-305 u*=0.41c per MMBtu = %s Bcf of UNPRICED surprise' % ', '.join('%.1f' % (0.41 / (p / 100 * px)) for _, p in cands))

# ---------- E. pre-registered forecasts ----------
print('\n=== E. Pre-registered forecasts (made 2026-12-22 from data with week-ending <= 2026-12-11 and HDD through 2026-12-18)')
def prereg(d, h):
    n1, n2, n3 = N1(d), N2(d), N3(d)
    w = dict(h=h, n2=n2)
    out = dict(N1=n1, N2=n2, N3=n3)
    out['H1'] = pred(fit(wk, 'H1'), w, 'H1'); out['H2'] = pred(fit(wk, 'H2'), w, 'H2'); out['H3'] = h3_pred(wk, w)
    hwb = fit(hw, 'H1'); out['H1hw'] = pred(hwb, w, 'H1')
    return out
def fmt(p): return '  '.join('%s %s' % (k, 'n/a' if v is None else '%+.0f' % v) for k, v in p.items())
d1 = dt.date(2026, 12, 18); h1 = hdd_week(d1)
print('Release 2026-12-23 (Wed 12:00 ET) covers week ending %s (Sat Dec 12 - Fri Dec 18); HDD observed = %s %s' % (d1, h1, [HDD[d1 - dt.timedelta(days=i)] for i in range(6, -1, -1)]))
p1 = prereg(d1, h1)
print('   ' + fmt(p1))
# the preceding weeks' HDD for context
for dd in (dt.date(2026,12,11), dt.date(2026,12,4), dt.date(2026,11,27)):
    print('   context: week ending %s HDD %s actual %+d' % (dd, hdd_week(dd), dS(dd)))
d2 = dt.date(2026, 12, 25)
print('(N3 needs the Dec 18 actual, unknown until the Dec 23 print, so it is n/a for Dec 31)')
print('Release 2026-12-31 (Thu, to be confirmed on the EIA schedule) covers week ending %s (Sat Dec 19 - Fri Dec 25); HDD NOT yet observed' % d2)
print('   ASSUMED HDD scenarios: 130 (milder), 160 (persistence of the Dec 12-18 week), 190 (colder); Christmas week demand is also holiday-depressed (not modelled)')
for h in (130, 160, 190):
    p2 = prereg(d2, h)
    print('   HDD %d: ' % h + fmt(p2))
print('   Christmas-week actuals in the sample (week containing Dec 25, the same release slot): ' + ', '.join('%s %+d' % (x, dS(x)) for x in W if x.month == 12 and 22 <= x.day <= 28 and x.year >= 2019 and dS(x) is not None))
print('   sensitivity of H1 to HDD: %+.1f Bcf per +10 HDD' % (10 * fit(wk, 'H1')[1]))

# ---------- F. day-after price check (ledger perp candles) ----------
if len(sys.argv) > 1:
    import json
    cj = json.load(open(sys.argv[1])); cs = cj['candles']['KXHHGASFUTURE']
    UTC = dt.timezone.utc
    bar = {dt.datetime.fromtimestamp(t, UTC): (o, h, l, c, v) for t, o, h, l, c, v in cs}
    print('\n=== F. Release-day and next-day HH perp moves (ledger candles), vs the model residual as a surprise PROXY')
    print('   perp candles %s .. %s; HH ladder settles 22:00Z (5pm ET). Proxy surprise = actual - H1 expanding-window forecast (NOT a consensus surprise).' % (min(bar), max(bar)))
    rel = [(dt.date(2026,12,3), dt.date(2026,11,27)), (dt.date(2026,12,10), dt.date(2026,12,4)), (dt.date(2026,12,17), dt.date(2026,12,11))]
    idx = {w['d']: i for i, w in enumerate(wk)}
    for rd, wend in rel:
        t0 = dt.datetime(rd.year, rd.month, rd.day, 15, tzinfo=UTC); tcl = dt.datetime(rd.year, rd.month, rd.day, 21, tzinfo=UTC)
        nd = rd + dt.timedelta(days=1); tn = dt.datetime(nd.year, nd.month, nd.day, 21, tzinfo=UTC)
        if t0 not in bar or tcl not in bar or tn not in bar: print('  ', rd, 'missing bars'); continue
        pre = bar[t0][0]; c_rel = bar[tcl][3]; c_next = bar[tn][3]
        i = idx[wend]; train = wk[:i]
        if len(train) >= 5:
            f = pred(fit(train, 'H1'), wk[i], 'H1'); prox = wk[i]['a'] - f
        else: f = prox = float('nan')
        print('   release %s (week ending %s): actual %+d, H1 fcst(train n=%d) %+.0f, proxy %+.0f | perp 15:00Z open %.4f -> 21:00Z close %.4f (%+.2f%%) -> next-day 21:00Z close %.4f (%+.2f%% from pre-release)' % (rd, wend, wk[i]['a'], len(train), f, prox, pre, c_rel, 100*math.log(c_rel/pre), c_next, 100*math.log(c_next/pre)))
    print('   Dec 17 consensus surprise is -12 to -14 Bcf (bullish miss): perp reaction above; n=3 releases with candles (Nov 25/26 not scored): descriptive only')

# ---------- G. can any trade clear the ladder's cost? ----------
print('\n=== G. Trade arithmetic on KXNATGASW-26DEC2417 (connector get_market 2026-12-22T07:41Z: T3.199 yes bid 0.49 x211 / ask 0.52 x500; recorder 06:59Z frame: 0.48/0.49 with 6/500)')
hrs = 62.3; sig_ann = 0.62  # 0.62 = ladder-implied vol from the 12-20 note as cited in STORAGE-305 (ASSUMED, not re-measured here)
centre = 320.0  # cents; ladder median about 3.18-3.20 from the 06:59Z frame (0.65 at 3.099, 0.48 at 3.199)
sig_c = sig_ann * math.sqrt(hrs / 8760.0) * centre
dpdk = 0.3989 / sig_c
half_spread = 1.5  # half of the live 0.49/0.52; fee 0.07*0.52*0.48 = 1.75c per contract (STORAGE-305 convention; the ceil to a whole cent applies to the order total)
cost = half_spread + 1.75
print('   sigma to the Dec 24 close %.1f c; density dP/dK = %.4f per cent (ASSUMED vol 0.62); cost = half-spread %.2fc + taker fee ~1.75c = %.2fc per contract (hold to close)' % (sig_c, dpdk, half_spread, cost))
print('   break-even unpriced move u* = %.2f c per MMBtu' % (cost / (100 * dpdk)))
diff = p1['H1'] - (-101.0)   # my H1 minus NGI's public forecast (-101, NGI 2026-12-21 13:13 ET, week ended Dec 18)
print('   My H1 %.0f vs NGI -101 (a published forecast, NOT a poll consensus): difference %+.0f Bcf (more negative = bigger draw = price UP if the market sits on NGI)' % (p1['H1'], diff))
print('   kappa = share of (my forecast - consensus) that is real information about the surprise. Expected net edge per contract, cents, long YES if diff<0:')
for nm, pct in cands:
    ce = pct / 100 * 331.6
    row = []
    for kap in (0.1, 0.3, 0.5, 1.0):
        # price-up move in c: bigger draw than priced (diff<0) -> negative stock surprise -> price up
        u = kap * (-diff) * ce
        row.append('k=%.1f: %+.2fc' % (kap, 100 * dpdk * u - cost))
    kmin = cost / (100 * dpdk * (-diff) * ce)
    print('   %-95s %s | break-even kappa %.2f' % (nm[:95], '  '.join(row), kmin))
print('   Efficient-consensus case (consensus = public info incl. weather): kappa = 0. kappa >= 0.5 would need my forecast to beat a poll by a wide margin; measured rms %.1f vs consensus sd 8.39 (LOO H1) / %.1f (HDD>=80 subset).' % (rms(res['H1'][0]), rms(res['H1hw'][0])))
print('   FROZEN coefficients for scoring: H1 intercept %.4f slope %.4f ; H1hw intercept %.4f slope %.4f (net change Bcf = a + b*HDD_week, HDD = CPC population-weighted CONUS, Sat..Fri sum)' % (fit(wk, 'H1')[0], fit(wk, 'H1')[1], fit(hw, 'H1')[0], fit(hw, 'H1')[1]))
e3 = [pc / 100 * 331.6 * 13 for _, pc in cands]
print('   Dec 17 release check: consensus 42 (Company Chronicle) / 41-43 (Energy Edge) vs actual 55 -> surprise -13 Bcf implies +%.2f / +%.2f / +%.2f c (Halova / Gay / OU-assumed); observed Jan futures move was -26c (3.897 -> 3.637 at 10:45 ET), so the surprise explains %.0f%% / %.0f%% / %.0f%% of its size and had the opposite sign' % (e3[0], e3[1], e3[2], 100*e3[0]/26, 100*e3[1]/26, 100*e3[2]/26))
