# monday_effect.py -- out-of-sample check of PASSTHROUGH-409's post-hoc "Monday print change" pattern.
# Run from the repo root:  python3 -I -W ignore research/notes/p4-aaa-exact-prints-2026-12-26/monday_effect.py
#
# ===== DECLARED TESTS (written BEFORE any number was computed) =====
# Data: aaa_exact_prints.csv, 126 contiguous daily 4-decimal prints 2026-08-22..2026-12-25 (gas, diesel). No other input.
# Daily change c(t) = 100*(P(t)-P(t-1)) cents; c(t) is the change INTO the print of date t. Monday change = c(Monday date).
# X1 (same ISO week): Monday ISO week = Mon..Sun. X1 = c(Mon) - mean(c(Tue), c(Wed), c(Thu), c(Fri), c(Sat), c(Sun)) of the
#    SAME ISO week (the six changes into Tue..Sun). Needs all seven changes of the week, so the first/last partial weeks are
#    excluded. Prints start Sat 08-22, so c(08-23 Sun) is the first change, the first complete week is 08-24..08-30; the
#    last complete week is 12-14..12-20 (week of 12-21 has changes only to Fri 12-25 -> excluded, 12-21 has no X1).
# X2 (trailing, 409's pre-registered forward rule): X2 = c(M) - mean of the six changes INTO the dates M-6..M-1 (Tue..Sun before M).
#    Needs prints M-7..M, so the first eligible Monday is 2026-08-31 and the last is 2026-12-21.
# Samples: ORIGINAL = Mondays 2026-11-02..2026-12-21 (X1: only 11-02..12-14 are complete weeks = 7; X2: 8 Mondays);
#    OUT-OF-SAMPLE = every eligible Monday <= 2026-10-26 (X1: 10 Mondays 08-24..10-26; X2: 9 Mondays 08-31..10-26); ALL = both.
# Per sample and fuel: n, mean, se = sd/sqrt(n), t, number positive, exact two-sided sign-flip p (exact enumeration if n<=22,
#    else 200000 random flips, seed 20261226), per-Monday list. Exact arithmetic: X is kept as an integer numerator (units of
#    1/600 cent) so sign-flip ties are exact.
# Multiple looks: X1-style contrast for each of the 7 weekdays, gas and diesel = 14 numbers over all complete weeks;
#    Bonferroni threshold 0.05/14.
# Trend check (X1 Mondays, gas and diesel): OLS of Monday X1 on m6 = mean of the other six changes of that week; slope, se,
#    intercept, n. Median split of weeks on m6 (strictly above median = "flatter/rising", strictly below = "steeper falling";
#    a week exactly at the median is excluded and listed). Primary = whole sample (descriptive: OOS only, original only).
#    "NOT explained by trend" (declared) = whole-sample flatter-half mean X1 >= +0.5c AND whole-sample regression intercept > 0.
# VERDICT (gas, X1, OUT-OF-SAMPLE sample), declared before computing:
#    SUPPORTED     = OOS mean >= +0.5c AND >= 2/3 of Mondays positive AND exact p < 0.05 (uncorrected) AND not explained by trend.
#    UNDERPOWERED  = not SUPPORTED, but OOS mean >= +0.5c AND >= 2/3 positive (i.e. fails only on p or on the trend check).
#    NOT SUPPORTED = otherwise (OOS mean < +0.5c or fewer than 2/3 positive).
#    The same rule is also printed for gas X2 (the pre-registered forward contrast) and for diesel X1 as secondary lines.
# No edge or P&L claim is made: this is a print-process measurement.
# ===== end of declaration =====
import csv, datetime as dt, math, os, random, statistics as st, collections

HERE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(HERE, 'aaa_exact_prints.csv')
OOS_END = dt.date(2026, 10, 26)
ORIG_START = dt.date(2026, 11, 2)
SEED = 20261226
ONE = dt.timedelta(days=1)

rows = list(csv.DictReader(open(CSV)))
dates = [dt.date.fromisoformat(r['date']) for r in rows]
assert len(rows) == 126 and dates[0] == dt.date(2026, 8, 22) and dates[-1] == dt.date(2026, 12, 25)
assert all((dates[i] - dates[i - 1]).days == 1 for i in range(1, len(dates))), 'not contiguous'
for r in rows:
    assert dt.date.fromisoformat(r['date']).strftime('%a') == r['dow']
# integer prints in units of 1e-4 dollars = 0.01 cent
P = {f: {d: round(float(r[f]) * 10000) for d, r in zip(dates, rows)} for f in ('gas', 'diesel')}
for f in P:
    for d, r in zip(dates, rows):
        assert abs(P[f][d] - float(r[f]) * 10000) < 1e-6
# spot checks quoted in the task
assert P['gas'][dt.date(2026, 11, 5)] == 41003 and P['gas'][dt.date(2026, 12, 21)] == 33403

def chg(fuel):  # integer change in 0.01c units, key = date of the print the change goes INTO
    p = P[fuel]
    return {d: p[d] - p[d - ONE] for d in dates[1:]}

def x1_weeks(fuel, wd):
    """for weekday wd (1=Mon..7=Sun): list of (date of day wd, N, m6num) for complete ISO weeks.
    X = N/600 cents, N = 6*c_wd - sum(other six); m6 = sum(other six)/6 /100 cents."""
    c = chg(fuel)
    wk = collections.defaultdict(dict)
    for d, v in c.items():
        iso = d.isocalendar()
        wk[(iso[0], iso[1])][iso[2]] = (d, v)
    out = []
    for k in sorted(wk):
        w = wk[k]
        if len(w) != 7:
            continue
        oth = sum(w[i][1] for i in range(1, 8) if i != wd)
        out.append((w[wd][0], 6 * w[wd][1] - oth, oth / 6 / 100.0, k))
    return out

def x2_mondays(fuel):
    c = chg(fuel)
    out = []
    for d in dates:
        if d.isoweekday() != 1 or d not in c:
            continue
        tr = [d - dt.timedelta(days=j) for j in range(1, 7)]  # M-1 .. M-6
        if all(t in c for t in tr):
            out.append((d, 6 * c[d] - sum(c[t] for t in tr), sum(c[t] for t in tr) / 6 / 100.0, tr))
    return out

def exact_p(Ns):
    n = len(Ns); S = abs(sum(Ns))
    if n <= 22:
        dist = {0: 1}
        for a in Ns:
            nd = collections.defaultdict(int)
            for s, k in dist.items():
                nd[s + a] += k; nd[s - a] += k
            dist = nd
        return sum(k for s, k in dist.items() if abs(s) >= S) / 2 ** n, 'exact (2^%d)' % n
    rng = random.Random(SEED); hit = 0
    for _ in range(200000):
        s = sum(a if rng.random() < 0.5 else -a for a in Ns)
        if abs(s) >= S: hit += 1
    return hit / 200000, 'random 200000 flips seed %d' % SEED

def summ(Ns):
    xs = [a / 600.0 for a in Ns]; n = len(xs)
    m = sum(Ns) / 600.0 / n
    sd = st.stdev(xs) if n > 1 else float('nan')
    se = sd / math.sqrt(n) if n > 1 else float('nan')
    p, how = exact_p(Ns)
    return dict(n=n, mean=m, sd=sd, se=se, t=(m / se if se and se == se else float('nan')), pos=sum(a > 0 for a in Ns), p=p, how=how, xs=xs)

def fmt(s):
    return 'n=%d mean=%+.4fc sd=%.4f se=%.4f t=%+.3f positive=%d/%d p=%.6f [%s]' % (s['n'], s['mean'], s['sd'], s['se'], s['t'], s['pos'], s['n'], s['p'], s['how'])

def ols(x, y):
    n = len(x); mx = sum(x) / n; my = sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x); sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    b = sxy / sxx; a0 = my - b * mx
    ssr = sum((yy - a0 - b * xx) ** 2 for xx, yy in zip(x, y))
    s2 = ssr / (n - 2); seb = math.sqrt(s2 / sxx); sea = math.sqrt(s2 * (1.0 / n + mx * mx / sxx))
    return b, seb, a0, sea, n

def split(items, key):
    return [it for it in items if key(it[0])]
in_oos = lambda d: d <= OOS_END
in_orig = lambda d: d >= ORIG_START
in_all = lambda d: True

# 409's published per-week gas / diesel values (copied from research/notes/passthrough-20261225-monday.out.txt, 2-dec rounded mids)
V409 = {'gas': [1.92, 1.58, 1.83, 1.50, -0.50, 0.92, 0.46], 'diesel': [0.67, 0.58, 0.58, 0.17, -0.17, 0.08, -0.42]}
M409 = {'gas': (1.10, 6, 7), 'diesel': (0.21, 5, 7)}
P409 = {'gas': 0.0469, 'diesel': 0.2188}  # exact sign-flip p as printed by 409

print('PASSTHROUGH-409 Monday-effect out-of-sample test. Data %s: 126 contiguous prints 2026-08-22..2026-12-25 (gas, diesel). Units: cents.' % os.path.basename(CSV))
print('Dates are the print date the change goes INTO. Monday change = Sunday print -> Monday print.')
res = {}
for fuel in ('gas', 'diesel'):
    print('\n' + '=' * 100 + '\n%s\n' % fuel.upper() + '=' * 100)
    X1 = x1_weeks(fuel, 1)
    X2 = x2_mondays(fuel)
    print('X1 eligible Mondays: %d (%s .. %s); X2 eligible Mondays: %d (%s .. %s)' % (len(X1), X1[0][0], X1[-1][0], len(X2), X2[0][0], X2[-1][0]))
    print('X1 uses, for Monday M, the changes into M (Mon) minus mean of changes into M+1..M+6 (Tue..Sun, same ISO week).')
    print('X2 uses, for Monday M, the changes into M minus mean of changes into M-6..M-1 (Tue..Sun of the week before).')
    for lab, items, nm in (('X1', X1, 'x1'), ('X2', X2, 'x2')):
        for sname, flt in (('(a) ORIGINAL', in_orig), ('(b) OUT-OF-SAMPLE (<= 2026-10-26)', in_oos), ('(c) ALL', in_all)):
            sel = split(items, flt)
            s = summ([it[1] for it in sel]); res[(fuel, nm, sname[:3])] = (s, sel)
            print('\n%s %s %s: %s' % (fuel, lab, sname, fmt(s)))
            for it, x in zip(sel, s['xs']):
                if lab == 'X1':
                    print('    %s  X1 %+8.4fc   (other-six mean %+8.4fc)' % (it[0], x, it[2]))
                else:
                    print('    %s  X2 %+8.4fc   (trailing-six mean %+8.4fc; trailing days %s..%s)' % (it[0], x, it[2], it[3][-1], it[3][0]))
    # reproduction of 409
    sel = split(X1, in_orig)
    xs = [it[1] / 600.0 for it in sel]
    print('\nREPRODUCTION of 409 (X1, original weeks 45-51 = Mondays %s..%s; the 12-21 Monday has no complete week and 409 did not use it either):' % (sel[0][0], sel[-1][0]))
    print('  409 reported mean %+.2f, positive %d of %d.' % M409[fuel])
    print('  exact prints: mean %+.4f, positive %d of %d' % (sum(xs) / len(xs), sum(x > 0 for x in xs), len(xs)))
    print('  per-week exact vs 409 (2-dec mids): ' + ', '.join('%s %+.4f vs %+.2f (diff %+.4f)' % (it[0], x, v, x - v) for it, x, v in zip(sel, xs, V409[fuel])))
    print('  exact sign-flip p: exact prints %.6f vs 409 %.4f (409 used 2-decimal mids; its per-week values differ from the 4-decimal prints by up to 0.4c)' % (summ([it[1] for it in sel])['p'], P409[fuel]))
    ok = round(sum(xs) / len(xs), 2) == M409[fuel][0] and sum(x > 0 for x in xs) == M409[fuel][1] and len(xs) == M409[fuel][2]
    print('  REPRODUCED at the 409 precision: %s' % ('YES' if ok else 'NO'))

# ---- item 4: seven weekday looks ----
print('\n' + '=' * 100 + '\nITEM 4: X1-style contrast for every weekday (day-d change minus mean of other six changes of the same ISO week), all complete weeks\n' + '=' * 100)
print('Bonferroni threshold for 14 tests (7 weekdays x 2 fuels): 0.05/14 = %.6f' % (0.05 / 14))
wd_names = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
minp = {}
for fuel in ('gas', 'diesel'):
    for wd in range(1, 8):
        it = x1_weeks(fuel, wd); s = summ([a[1] for a in it]); minp[(fuel, wd)] = s['p']
        print('%-6s %s: %s%s' % (fuel, wd_names[wd - 1], fmt(s), '   <= Bonferroni' if s['p'] < 0.05 / 14 else ''))
nsig = sum(p < 0.05 / 14 for p in minp.values())
print('Looks at weekday contrasts in THIS task: 14 (7 weekdays x 2 fuels), all reported above; plus the Monday-specific X1/X2 across 3 samples (declared).')
print('Looks in the whole history of this pattern: 409 saw the 7-weekday gas table post hoc before declaring Monday (7 looks) and also a Welch Monday-vs-rest comparison; so the weekday family is at least 7 gas looks there + 14 here.')
print('Tests below the Bonferroni(14) threshold: %d. Monday is "the declared test" only because 409 named it after seeing the table.' % nsig)

# ---- item 5: trend artefact ----
print('\n' + '=' * 100 + '\nITEM 5: trend-artefact check (X1 Mondays)\n' + '=' * 100)
print('Regression X1 = intercept + slope*m6, m6 = mean change of the other six days of that week (cents). Note X1 = c(Mon) - m6, so slope = (b - 1) where b is the slope of c(Mon) on m6;')
print('slope -1 = Monday change unrelated to the week trend; slope 0 = Monday tracks the trend one-for-one; the intercept is the Monday X1 at a flat (m6 = 0) week.')
trend = {}
for fuel in ('gas', 'diesel'):
    X1 = x1_weeks(fuel, 1)
    for sname, flt in (('ALL', in_all), ('OOS', in_oos), ('ORIG', in_orig)):
        sel = split(X1, flt)
        xs = [it[1] / 600.0 for it in sel]; m6 = [it[2] for it in sel]
        b, seb, a0, sea, n = ols(m6, xs)
        print('\n%s %s: slope %+.4f (se %.4f, t %+.3f), intercept %+.4fc (se %.4f, t %+.3f), n=%d; corr(m6, X1) = %+.4f' % (fuel, sname, b, seb, b / seb, a0, sea, a0 / sea, n, b * st.pstdev(m6) / st.pstdev(xs)))
        med = st.median(m6)
        hi = [x for x, m in zip(xs, m6) if m > med]; lo = [x for x, m in zip(xs, m6) if m < med]
        ex = [it[0] for it, m in zip(sel, m6) if m == med]
        print('  m6 median %+.4fc. FLATTER/RISING half (m6 > median): n=%d, mean X1 %+.4fc, positive %d/%d. STEEPER-FALL half (m6 < median): n=%d, mean X1 %+.4fc, positive %d/%d. Excluded at median: %s' % (
            med, len(hi), sum(hi) / len(hi), sum(x > 0 for x in hi), len(hi), len(lo), sum(lo) / len(lo), sum(x > 0 for x in lo), len(lo), [str(d) for d in ex] or 'none'))
        trend[(fuel, sname)] = (a0, sum(hi) / len(hi))
        if sname == 'ALL':
            print('  per week: ' + '; '.join('%s m6 %+.3f X1 %+.3f' % (it[0], m, x) for it, m, x in zip(sel, m6, xs)))

# ---- item 6: verdict ----
print('\n' + '=' * 100 + '\nITEM 6: VERDICT (rule declared in the header)\n' + '=' * 100)
def verdict(fuel, nm):
    s = res[(fuel, nm, '(b)')][0]
    a0, flat = trend[(fuel, 'ALL')]
    not_trend = (flat >= 0.5 and a0 > 0)
    mean_ok = s['mean'] >= 0.5; share_ok = s['pos'] >= 2 / 3 * s['n']; p_ok = s['p'] < 0.05
    if mean_ok and share_ok and p_ok and not_trend: v = 'SUPPORTED'
    elif mean_ok and share_ok: v = 'UNDERPOWERED'
    else: v = 'NOT SUPPORTED'
    print('%s %s OOS: mean %+.4fc (>=+0.5: %s), positive %d/%d (>=2/3: %s), exact p %.6f (<0.05: %s), trend check [whole-sample flatter-half mean X1 %+.4fc, intercept %+.4fc -> not explained by trend: %s]  =>  %s' % (
        fuel, nm.upper(), s['mean'], mean_ok, s['pos'], s['n'], share_ok, s['p'], p_ok, flat, a0, not_trend, v))
    return v
v = verdict('gas', 'x1')
verdict('gas', 'x2'); verdict('diesel', 'x1')
print('\nVERDICT (gas, X1, out-of-sample): %s' % v)
print('Caveats: 9-10 out-of-sample Mondays in one regime (the fall from the Aug-Oct level), print-process measurement only, no edge or P&L claim. The cost wall on the national AAA ladders is about')
print('2.1-2.8c per contract on near-money rungs (PASSTHROUGH-407/408), so even a real 1.1c print shift only matters if a ladder ignored it, which this task does not test.')
