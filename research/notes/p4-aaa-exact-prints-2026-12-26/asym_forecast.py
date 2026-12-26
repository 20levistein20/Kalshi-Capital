"""P4 asymmetric-momentum ("rockets and feathers") test on the 126 exact AAA daily prints.
Paper-money research only. Reads aaa_exact_prints.csv, writes nothing itself (stdout is saved to
asym_forecast.out.txt). No RNG is used anywhere, so the output is byte-identical on every run.

=============================== DECLARATION (written BEFORE any number was computed) ===============================
Units: prints are converted to integers of 0.01 cent (1e-4 dollar); all reported sizes are in CENTS.
dP(t) = P(t)-P(t-1), dated t. "First part" = changes dated Aug 23..Oct 5; "second part" = Oct 6..Dec 25.
Flat day: |dP| < 0.05c (strict). Up/down otherwise.
Trailing regime at t: sign of w(t)=P(t)-P(t-7), known at t. Up if w>0, down if w<0; w==0 (tie) is treated as
  'down' in the forecast models (it contributes zero signal there anyway) and EXCLUDED from item 1/2 regime stats.

TEST 1 (descriptive, gas and diesel): up/flat/down counts, mean/median/max up-day and down-day size, biggest 7-day
  rise and fall (value + window), lag-1 autocorrelation (Pearson) of daily changes: overall, and within trailing
  regime up vs down (pairs (dP(t),dP(t+1)) with regime at t, t>=7).
TEST 2 (rockets/feathers speed): OLS dP(t+1) = a_reg + b_reg*dP(t), t>=7, separately for regime up and down.
  Report a,b, classical SE (and HC1 SE for b), n, half-life ln(.5)/ln(b) when 0<b<1 (b<=0: 'immediate', b>=1: 'none').
  Difference b_up-b_dn with se=sqrt(se_up^2+se_dn^2) and t (classical SEs). Observations overlap in regime
  definition and are not independent: SEs are indicative only.
TEST 3 (walk-forward contest, h = 1,3,7 days, target P(t+h), origin t, expanding window, min origin index 42 =
  Oct 3 = the first forecast made after 42 days). Lambdas fitted at origin t by least squares through the origin,
  using only training pairs s with s>=7 and s+h<=t (target already printed by t).
  Models (3 variants in total, none dropped):
   R : P(t)                                                 random walk
   M : P(t)+lam*(P(t)-P(t-7))*h/7                          ONE lambda (regress P(s+h)-P(s) on (P(s)-P(s-7))*h/7)
   A : same, lam_up if w(t)>0 else lam_down                 lambdas fitted on the matching training regime; a bucket
                                                            with <5 training pairs falls back to lam_M
   D : P(t)+lam*dP(t)*sum_{k=1..h} 0.8^k                    damped 1-day momentum, phi=0.8 FIXED a priori (not tuned),
                                                            lam fitted walk-forward (training pairs s>=1, s+h<=t)
  Loss = squared error (cents^2). RMSE over ALL origins of a part (overlapping). DM-style test on NON-OVERLAPPING
  blocks: origins of the part taken every h days starting from the first origin of the part (offset 0 = primary);
  d = e_model^2 - e_benchmark^2 (negative = model better); paired t = mean(d)/(sd(d)/sqrt(n)), needs n>=3 forecasts;
  comparisons: M vs R, A vs M (primary) and D vs R (extra). For h>1 the min/max t over all h possible block offsets
  is also given as a robustness range. Mean loss difference is reported on the non-overlapping set and on all origins.
  Parts: 'first' = origins <= Oct 3 (idx 42), 'later' = origins >= Oct 4, 'all'. With a 42-day minimum training
  window the whole Aug 27..Sep 24 rise is inside the training sample, so 'first' will have ONE origin: this is stated, not hidden.
  SENSITIVITY (not a model variant): same code with min origin index 21 (Sep 12), reported for part 'first' only.
VERDICT: written by hand after reading the numbers (see end of file); no P&L or edge claim.
====================================================================================================================
"""
import csv, math, os
from statistics import mean, median

HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(HERE, 'aaa_exact_prints.csv'))))
dates = [r['date'] for r in rows]
T = len(rows)
SERIES = {'gas': [round(float(r['gas']) * 10000) for r in rows],
          'diesel': [round(float(r['diesel']) * 10000) for r in rows]}
SPLIT_DATE = '2026-10-05'          # last change date of first part
IDX_OCT3 = dates.index('2026-10-03')
PHI = 0.8
OUT = []
def p(s=''): OUT.append(s)

def sd(x):
    m = mean(x); return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))
def corr(x, y):
    if len(x) < 3: return None
    mx, my = mean(x), mean(y)
    sxx = sum((a - mx) ** 2 for a in x); syy = sum((b - my) ** 2 for b in y)
    if sxx == 0 or syy == 0: return None
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(sxx * syy)
def f(v, n=2, sign=False):
    if v is None: return 'n/a'
    return ('%+.*f' if sign else '%.*f') % (n, v)

# ------------------------------------------------------------------ TEST 1
def describe(ch):
    """ch: list of integer changes (0.01c)."""
    up = [c / 100 for c in ch if c >= 5]; dn = [c / 100 for c in ch if c <= -5]
    fl = len(ch) - len(up) - len(dn)
    def st(v, big):
        if not v: return 'n=0'
        return 'n=%d mean %s median %s %s %s' % (len(v), f(mean(v), 3, True), f(median(v), 3, True), big, f(max(v) if big == 'max' else min(v), 2, True))
    return len(up), fl, len(dn), st(up, 'max'), st(dn, 'min')

def test1(name, P):
    d = [None] + [P[t] - P[t - 1] for t in range(1, T)]
    p('--- %s ---' % name)
    for lab, sel in (('first part (Aug 23..Oct 5)', lambda t: dates[t] <= SPLIT_DATE),
                     ('second part (Oct 6..Dec 25)', lambda t: dates[t] > SPLIT_DATE),
                     ('all', lambda t: True)):
        ch = [d[t] for t in range(1, T) if sel(t)]
        u, fl, dn, su, sdn = describe(ch)
        p('  %-28s changes=%3d  up=%3d flat=%3d down=%3d' % (lab, len(ch), u, fl, dn))
        p('      up-day   (c): %s' % su)
        p('      down-day (c): %s' % sdn)
    w = {t: P[t] - P[t - 7] for t in range(7, T)}
    for lab, sel in (('first part', lambda t: dates[t] <= SPLIT_DATE), ('second part', lambda t: dates[t] > SPLIT_DATE), ('all', lambda t: True)):
        ts = [t for t in w if sel(t)]
        tr = max(ts, key=lambda t: (w[t], -t)); tf = min(ts, key=lambda t: (w[t], t))
        p('  7-day window ending in %-11s biggest rise %s c (%s..%s)  biggest fall %s c (%s..%s)  [%d windows]' % (
            lab, f(w[tr] / 100, 2, True), dates[tr - 7], dates[tr], f(w[tf] / 100, 2, True), dates[tf - 7], dates[tf], len(ts)))
    pairs = [(d[t], d[t + 1], t) for t in range(1, T - 1)]
    p('  lag-1 autocorr of daily changes, all pairs: %s (n=%d)' % (f(corr([a for a, b, t in pairs], [b for a, b, t in pairs]), 3), len(pairs)))
    for lab, sel in (('first part', lambda t: dates[t] <= SPLIT_DATE), ('second part', lambda t: dates[t] > SPLIT_DATE)):
        pp = [(a, b) for a, b, t in pairs if sel(t)]
        p('     all pairs, %-11s (dP(t) dated in part): %s (n=%d)' % (lab, f(corr([a for a, b in pp], [b for a, b in pp]), 3), len(pp)))
    for lab, cond in (('regime UP  (w>0)', lambda x: x > 0), ('regime DOWN(w<0)', lambda x: x < 0)):
        pp = [(a, b) for a, b, t in pairs if t >= 7 and cond(w[t])]
        n = len(pp); c = corr([a for a, b in pp], [b for a, b in pp])
        p('     %s: lag-1 autocorr %s (n=%d)%s' % (lab, f(c, 3), n, '  <-- n<20, not interpretable' if n < 20 else ''))
    ties = sum(1 for t in range(7, T - 1) if w[t] == 0)
    p('     (w==0 ties excluded from regime stats: %d)' % ties)
    p()

# ------------------------------------------------------------------ TEST 2
def ols(x, y):
    n = len(x); mx, my = mean(x), mean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    if n < 3 or sxx == 0: return None
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    a0 = my - b * mx
    e = [c - a0 - b * a for a, c in zip(x, y)]
    s2 = sum(v * v for v in e) / (n - 2)
    se_b = math.sqrt(s2 / sxx); se_a = math.sqrt(s2 * (1 / n + mx ** 2 / sxx))
    hc1 = math.sqrt(sum(((a - mx) ** 2) * v * v for a, v in zip(x, e)) / sxx ** 2 * n / (n - 2))
    return dict(n=n, a=a0, b=b, se_a=se_a, se_b=se_b, hc1=hc1, resid_sd=math.sqrt(s2))
def halflife(b):
    if b <= 0: return 'immediate (b<=0)'
    if b >= 1: return 'none (b>=1)'
    return '%.2f d' % (math.log(0.5) / math.log(b))
def test2(name, P):
    d = [None] + [P[t] - P[t - 1] for t in range(1, T)]
    p('--- %s ---   dP(t+1)=a+b*dP(t), in cents, t>=7' % name)
    res = {}
    for lab, cond in (('UP  ', lambda x: x > 0), ('DOWN', lambda x: x < 0)):
        ts = [t for t in range(7, T - 1) if cond(P[t] - P[t - 7])]
        x = [d[t] / 100 for t in ts]; y = [d[t + 1] / 100 for t in ts]
        r = ols(x, y); res[lab] = r
        if r is None:
            p('  regime %s: n=%d, cannot estimate' % (lab, len(ts))); continue
        lo = halflife(r['b'] - r['se_b']); hi = halflife(r['b'] + r['se_b'])
        p('  regime %s n=%3d  a=%s (se %s)  b=%s (se %s, HC1 se %s)  resid sd %s c  half-life %s  [b-1se: %s ; b+1se: %s]%s' % (
            lab, r['n'], f(r['a'], 3, True), f(r['se_a'], 3), f(r['b'], 3, True), f(r['se_b'], 3), f(r['hc1'], 3), f(r['resid_sd'], 3),
            halflife(r['b']), lo, hi, '   <-- SMALL n' if r['n'] < 30 else ''))
    u, dn = res.get('UP  '), res.get('DOWN')
    if u and dn:
        for k, lab in (('b', 'persistence b'), ('a', 'intercept a (c/day)')):
            diff = u[k] - dn[k]; se = math.sqrt(u['se_' + k] ** 2 + dn['se_' + k] ** 2)
            p('  up - down %-20s = %s  se %s  t = %s' % (lab, f(diff, 3, True), f(se, 3), f(diff / se, 2, True)))
    p()

# ------------------------------------------------------------------ TEST 3
def lam_fit(xs, ys):
    sxx = sum(x * x for x in xs)
    return (sum(x * y for x, y in zip(xs, ys)) / sxx) if sxx > 0 else 0.0

def run_contest(P, h, min_origin):
    """P in cents (float). returns list of dict(t, err by model) and lambda info at first/last origin."""
    # training pair tables, indexed by s
    w = {s: P[s] - P[s - 7] for s in range(7, T)}
    dd = {s: P[s] - P[s - 1] for s in range(1, T)}
    kdamp = sum(PHI ** k for k in range(1, h + 1))
    out = []; lam_info = {}
    for t in range(min_origin, T - h):
        ss = [s for s in range(7, t - h + 1)]
        xs = [w[s] * h / 7 for s in ss]; ys = [P[s + h] - P[s] for s in ss]
        lamM = lam_fit(xs, ys)
        upi = [i for i, s in enumerate(ss) if w[s] > 0]; dni = [i for i, s in enumerate(ss) if not w[s] > 0]
        lamU = lam_fit([xs[i] for i in upi], [ys[i] for i in upi]) if len(upi) >= 5 else lamM
        lamD = lam_fit([xs[i] for i in dni], [ys[i] for i in dni]) if len(dni) >= 5 else lamM
        s1 = list(range(1, t - h + 1))
        lamDamp = lam_fit([dd[s] * kdamp for s in s1], [P[s + h] - P[s] for s in s1])
        wt = w[t]
        fR = P[t]
        fM = P[t] + lamM * wt * h / 7
        fA = P[t] + (lamU if wt > 0 else lamD) * wt * h / 7
        fD = P[t] + lamDamp * dd[t] * kdamp
        y = P[t + h]
        out.append(dict(t=t, R=y - fR, M=y - fM, A=y - fA, D=y - fD, reg='up' if wt > 0 else 'down'))
        info = dict(lamM=lamM, lamU=lamU, lamD=lamD, nU=len(upi), nD=len(dni), lamDamp=lamDamp, npairs=len(ss))
        if t == min_origin: lam_info['first'] = info
        lam_info['last'] = info
    return out, lam_info

def tstat(dv):
    n = len(dv)
    if n < 3: return None
    s = sd(dv)
    if s == 0: return None
    return mean(dv) / (s / math.sqrt(n))

def cell(rec, h, mod, bench):
    """returns (n_nonoverlap, mean diff nonoverlap, t offset0, tmin, tmax, mean diff all, n_all)."""
    dall = [r[mod] ** 2 - r[bench] ** 2 for r in rec]
    if not rec: return None
    blocks = [dall[k::h] for k in range(h)]
    b0 = blocks[0]
    ts = [tstat(b) for b in blocks if tstat(b) is not None]
    return dict(n0=len(b0), md0=mean(b0), t0=tstat(b0), tmin=min(ts) if ts else None, tmax=max(ts) if ts else None,
                mdall=mean(dall), nall=len(dall))

def rmse(rec, m):
    return math.sqrt(mean([r[m] ** 2 for r in rec])) if rec else None

PARTS = {'first (origins<=Oct3)': lambda t: t <= IDX_OCT3, 'later (origins>=Oct4)': lambda t: t > IDX_OCT3, 'all origins': lambda t: True}

def test3(min_origin, only_first=False, label=''):
    p('##### TEST 3 %s  (min origin idx %d = %s; last origin depends on h; lambdas in c-per-c, errors in cents)' % (label, min_origin, dates[min_origin]))
    for name, P0 in SERIES.items():
        P = [v / 100 for v in P0]
        p('=== %s ===' % name)
        for h in (1, 3, 7):
            rec, li = run_contest(P, h, min_origin)
            fi, la = li['first'], li['last']
            p('  h=%d  lambdas at first origin: M %s | A up %s (n_pairs %d) down %s (n %d) | D %s ;  at last origin: M %s | A up %s (%d) down %s (%d) | D %s' % (
                h, f(fi['lamM'], 3), f(fi['lamU'], 3), fi['nU'], f(fi['lamD'], 3), fi['nD'], f(fi['lamDamp'], 3),
                f(la['lamM'], 3), f(la['lamU'], 3), la['nU'], f(la['lamD'], 3), la['nD'], f(la['lamDamp'], 3)))
            for pname, sel in PARTS.items():
                if only_first and not pname.startswith('first'): continue
                rr = [r for r in rec if sel(r['t'])]
                if not rr:
                    p('    %-22s n=0' % pname); continue
                p('    %-22s n_origins=%3d  RMSE(c): R %s  M %s  A %s  D %s' % (
                    pname, len(rr), f(rmse(rr, 'R'), 3), f(rmse(rr, 'M'), 3), f(rmse(rr, 'A'), 3), f(rmse(rr, 'D'), 3)))
                for mod, bench in (('M', 'R'), ('A', 'M'), ('D', 'R')):
                    c = cell(rr, h, mod, bench)
                    flag = ''
                    if c['n0'] < 3: flag = '  <-- n<3, no test'
                    elif c['n0'] < 10: flag = '  <-- n<10, very thin'
                    rng = '' if h == 1 else '  t over %d block offsets in [%s, %s]' % (h, f(c['tmin'], 2, True), f(c['tmax'], 2, True))
                    p('       %s vs %s: non-overlap n=%3d mean(e_%s^2-e_%s^2)=%s c^2  t=%s%s | all-origin mean diff %s c^2 (n=%d)%s' % (
                        mod, bench, c['n0'], mod, bench, f(c['md0'], 3, True), f(c['t0'], 2, True), rng, f(c['mdall'], 3, True), c['nall'], flag))
        p()

# ------------------------------------------------------------------ run
p('P4 asymmetric momentum test on exact AAA prints: %d prints %s..%s, %d changes' % (T, dates[0], dates[-1], T - 1))
p('Rows whose gas_src/diesel_src is not "history" (empty in the CSV; last rows, %s..%s): %d, all used as given.' % (
    [r['date'] for r in rows if r['gas_src'] != 'history'][0], dates[-1], sum(1 for r in rows if r['gas_src'] != 'history' or r['diesel_src'] != 'history')))
p('No RNG is used; output is deterministic.')
p()
p('########## TEST 1: descriptive ##########')
for name, P in SERIES.items(): test1(name, P)
p('########## TEST 2: rockets & feathers speed ##########')
for name, P in SERIES.items(): test2(name, P)
p('########## TEST 3: walk-forward contest ##########')
test3(42, label='(primary, min training 42 days)')
test3(21, only_first=True, label='SENSITIVITY (min training 21 days; part first only)')

VERDICT = (
    "The exact daily history supports a trend-following (momentum) fit, but not a tradable ASYMMETRIC one. "
    "(1) Rockets vs feathers: the up-regime persistence is not reliably different from the down-regime one and the sign flips between "
    "series (gas b_up-b_down -0.177, t -0.91; diesel +0.244, t +1.53; n_up = 26 gas / 40 diesel, all from ONE rising episode, Aug 27-Sep 24, "
    "so effectively n=1 episode with serially dependent observations and SEs that are only indicative). Both series show an up-minus-down "
    "intercept of about +0.94/+0.96 c/day (t about 1.9), which is largely the drift of the regime that defines the split, not a speed effect. "
    "(2) Walk-forward: with the declared 42-day minimum training window the entire rise sits inside the training sample, so the rising part has ONE forecast origin "
    "per h and says nothing; the 21-day sensitivity has 22 origins (4-8 non-overlapping blocks at h=3/7) and M is not better than the random walk there "
    "(gas h=7 RMSE 16.85 vs 9.13, diesel 24.38 vs 16.01, none significant). In the later falling part a single-lambda 7-day momentum M beats the random walk "
    "(h=7: gas RMSE 6.15 vs 11.22, t -2.27, n=11; diesel 7.14 vs 14.88, t -3.26, n=11), but the asymmetric A does NOT beat M (h=7 gas A 8.20 vs M 6.15, "
    "A-M t +1.42; diesel A 7.31 vs M 7.14, A-M t -0.80 non-overlap but +2.5 c^2 worse over all origins), so the asymmetry adds nothing out of sample. "
    "That M gain is one long decline being extrapolated (lambda about 0.8-0.9), i.e. a regime fit, and it is untested on any other falling or rising episode. "
    "At h=1 the best models have RMSE about 1.0-1.2c (gas M 1.07, D 1.03; diesel M 1.17), more than twice the 0.41c the national ladders achieved (PASSTHROUGH-414), "
    "so nothing here can beat the ladder at short lead. At h=7 the model RMSE in the falling regime is 6.15c (gas) and 7.14c (diesel) with n=11 non-overlapping forecasts "
    "each; that is a number for another agent to compare to a 7-day ladder, not a conclusion about ladder mispricing. "
    "Not supported: asymmetric momentum as a model. Supported only as description: the Sep rise was fast (largest 7-day rise gas +17.75c, diesel +41.83c) "
    "and the autumn fall slow (gas down-day mean -1.64c in Oct-Dec), from a single up-episode and a single down-episode."
)
import textwrap
p('########## VERDICT (written by hand after reading the numbers above; no P&L or edge claim) ##########')
p(textwrap.fill(VERDICT, 120))
print('\n'.join(OUT))
