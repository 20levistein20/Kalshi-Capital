# Copy-and-extend of research/notes/p4-aaa-history-2026-12-22/momentum_stats.py (original untouched).
# Run from repo root:  python3 -I research/notes/p4-aaa-history-2026-12-24/momentum_stats_2026-12-24.py
# Midpoints of the (lo, hi] brackets, first differences in cents. NO EDGE is claimed; this is a measurement.
import csv, math, random, statistics as st
D = 'research/notes/p4-aaa-history-2026-12-24/'
def load(f):
    rows = list(csv.DictReader(open(D + f)))
    return [r['date'] for r in rows], [float(r['mid']) for r in rows], [float(r['width']) for r in rows]
def ac1(x):
    m = st.mean(x); n = len(x)
    return sum((x[i]-m)*(x[i+1]-m) for i in range(n-1)) / sum((c-m)**2 for c in x)
def slope(pairs):
    mp = st.mean(p for p, _ in pairs); mq = st.mean(q for _, q in pairs)
    return sum((p-mp)*(q-mq) for p, q in pairs) / sum((p-mp)**2 for p, _ in pairs)
def quant(x, q):
    s = sorted(x); i = (len(s)-1)*q; lo = int(math.floor(i)); hi = min(lo+1, len(s)-1)
    return s[lo] + (s[hi]-s[lo])*(i-lo)
def detrend(ch, h=7):  # subtract centred rolling mean (+-h days, current day excluded from nothing: plain centred window)
    out = []
    for i in range(len(ch)):
        w = ch[max(0, i-h):i+h+1]; out.append(ch[i]-st.mean(w))
    return out
def perm_p(x, stat, n=20000, seed=7):  # shuffle null for lag-1 autocorr (ignores the trend: see detrended version)
    rnd = random.Random(seed); obs = stat(x); y = list(x); c = 0
    for _ in range(n):
        rnd.shuffle(y)
        if abs(stat(y)) >= abs(obs): c += 1
    return (c+1)/(n+1)
def runs(sign):  # run lengths of consecutive equal signs
    out = []; i = 0
    while i < len(sign):
        j = i
        while j+1 < len(sign) and sign[j+1] == sign[i]: j += 1
        out.append((sign[i], j-i+1)); i = j+1
    return out
for name, f in (('gas', 'gas_prints.csv'), ('diesel', 'diesel_prints.csv')):
    dates, v, wd = load(f)
    ch = [(v[i+1]-v[i])*100 for i in range(len(v)-1)]; cd = dates[1:]; n = len(ch)
    print('=' * 100); print(name.upper(), 'days', len(v), dates[0], '..', dates[-1], ' daily changes n =', n)
    print('level %.4f -> %.4f (%.1fc); bracket widths (c): mean %.2f, 0.5c-or-less rows %d, wider/fixture rows %d' % (
        v[0], v[-1], (v[-1]-v[0])*100, st.mean(wd)*100, sum(w <= 0.0051 for w in wd), sum(w > 0.0051 for w in wd)))
    print('daily change (c): mean %.2f sd(pop) %.2f sd(sample) %.2f min %.2f max %.2f' % (st.mean(ch), st.pstdev(ch), st.stdev(ch), min(ch), max(ch)))
    # ---- 1. lag-1 autocorrelation (same estimator as the 12-22 script), plus sub-samples / detrended / permutation
    print('\n[1] lag-1 autocorrelation of the daily change (same estimator as 12-22 script)')
    print('  full sample n=%d pairs=%d: ac1 = %+.3f ; naive 2/sqrt(n) band = +-%.2f ; shuffle-null p = %.3f' % (n, n-1, ac1(ch), 2/math.sqrt(n), perm_p(ch, ac1)))
    ch_d = detrend(ch)
    print('  detrended (minus centred 15-day rolling mean of changes) n=%d: ac1 = %+.3f ; shuffle-null p = %.3f' % (n, ac1(ch_d), perm_p(ch_d, ac1)))
    # drift-aware null: keep the data's own centred 15-day rolling-mean path m_i, shuffle the residuals r_i = c_i - m_i, add back.
    # This asks: how big is the raw / detrended lag-1 autocorrelation when ONLY the slowly-moving mean (regime drift) is present and
    # the day-to-day residuals have no serial dependence? (m_i is estimated from the same data, so this null is generous to "no dependence".)
    m_path = [c - r for c, r in zip(ch, ch_d)]; rnd = random.Random(11); sims_raw = []; sims_det = []
    for _ in range(5000):
        r = list(ch_d); rnd.shuffle(r); y = [a + b for a, b in zip(m_path, r)]
        sims_raw.append(ac1(y)); sims_det.append(ac1(detrend(y)))
    def pv(sims, o): return (sum(abs(x) >= abs(o) for x in sims) + 1) / (len(sims) + 1)
    print('  drift-aware null (rolling-mean path kept, residuals shuffled, 5000 sims): raw ac1 null mean %+.3f [p5 %+.3f, p95 %+.3f] -> observed raw %+.3f, two-sided p %.3f' % (
        st.mean(sims_raw), quant(sims_raw, .05), quant(sims_raw, .95), ac1(ch), pv(sims_raw, ac1(ch))))
    print('     detrended ac1 null mean %+.3f [p5 %+.3f, p95 %+.3f] -> observed detrended %+.3f, two-sided p %.3f (the centred-window detrend itself biases ac1 negative: compare to the null mean, not to 0)' % (
        st.mean(sims_det), quant(sims_det, .05), quant(sims_det, .95), ac1(detrend(ch)), pv(sims_det, ac1(detrend(ch)))))
    for label, a, b in (('2026-10-28..11-30 (Oct 27 start; the Nov downtrend)', '2026-10-28', '2026-11-30'), ('2026-12-01..12-23', '2026-12-01', '2026-12-23'),
                        ('2026-12-10..12-23 (width<=2c fixtures + 12-19/20 page figures + 12-22/23)', '2026-12-10', '2026-12-23')):
        sub = [c for c, d in zip(ch, cd) if a <= d <= b]
        print('  %-70s n=%d ac1 = %+.3f (2/sqrt(n) = %.2f)' % (label, len(sub), ac1(sub), 2/math.sqrt(len(sub))))
    pr = [(st.mean(ch[i-4:i+1]), ch[i+1]) for i in range(4, n-1)]
    print('  next-day change on trailing-5d mean: slope %.2f (n=%d)' % (slope(pr), len(pr)))
    # ---- 2. 7-day change
    c7 = [(v[i+7]-v[i])*100 for i in range(len(v)-7)]
    print('\n[2] 7-day change (c), overlapping windows n=%d (about %d independent non-overlapping 7-day blocks)' % (len(c7), len(c7)//7 + (1 if len(c7) % 7 else 0)))
    print('  mean %.2f sd(pop) %.2f sd(sample) %.2f | min %.2f p10 %.2f p25 %.2f median %.2f p75 %.2f p90 %.2f max %.2f' % (
        st.mean(c7), st.pstdev(c7), st.stdev(c7), min(c7), quant(c7, .1), quant(c7, .25), quant(c7, .5), quant(c7, .75), quant(c7, .9), max(c7)))
    print('  7-day windows with change > 0: %d of %d ; >= +0.5c: %d' % (sum(x > 0 for x in c7), len(c7), sum(x >= 0.5 for x in c7)))
    for off in range(7):  # non-overlapping, every offset (shows how much the start day matters)
        nb = [(v[i+7]-v[i])*100 for i in range(off, len(v)-7, 7)]
        if off in (0, 3, 6): print('  non-overlapping blocks starting at day offset %d: n=%d mean %.2f sd(sample) %.2f' % (off, len(nb), st.mean(nb), st.stdev(nb)))
    # first 7-day windows by calendar month of window start
    for label, a, b in (('start Oct 27..Nov 30', '2026-10-27', '2026-11-30'), ('start Dec 1..Dec 16', '2026-12-01', '2026-12-16')):
        sub = [(v[i+7]-v[i])*100 for i in range(len(v)-7) if a <= dates[i] <= b]
        print('  7d change, windows %-22s n=%d mean %.2f sd %.2f min %.2f max %.2f' % (label, len(sub), st.mean(sub), st.stdev(sub), min(sub), max(sub)))
    p7 = [((v[i]-v[i-7])*100, (v[i+7]-v[i])*100) for i in range(7, len(v)-7)]
    print('  next-7d change on trailing-7d change: slope %.2f (n=%d overlapping windows; mean next7 %.2f sd %.2f)' % (
        slope(p7), len(p7), st.mean(q for _, q in p7), st.pstdev([q for _, q in p7])))
    # ---- 3. up-day regime
    print('\n[3] up-day regime and rockets-and-feathers (thresholds on bracket midpoints; the 12-22 script used +-0.25c)')
    for thr in (0.25, 0.5):
        up = [c for c in ch if c > thr - 1e-9 and (thr == 0.25 and c > 0.25 + 1e-9 or thr == 0.5 and c >= 0.5 - 1e-9)]
        dn = [c for c in ch if c <= -thr + 1e-9 and (thr == 0.25 and c < -0.25 - 1e-9 or thr == 0.5 and c <= -0.5 + 1e-9)]
        fl = n - len(up) - len(dn)
        print('  threshold %.2fc: up %d  flat %d  down %d (n=%d) | mean up move %s | mean down move %s | largest up %s' % (
            thr, len(up), fl, len(dn), n, ('%.2fc' % st.mean(up)) if up else 'n/a', ('%.2fc' % st.mean(dn)) if dn else 'n/a', ('%.2fc' % max(up)) if up else 'n/a'))
    s = ['U' if c > 0.25+1e-9 else ('D' if c < -0.25-1e-9 else 'F') for c in ch]
    print('  sign string (U up >+0.25c, D down <-0.25c, F flat):'); print('  ' + ''.join(s))
    print('  up days (date, change c):', [(d[5:], round(c, 2)) for d, c in zip(cd, ch) if c > 0.25+1e-9])
    tr = {}
    for a, b in zip(s[:-1], s[1:]): tr[(a, b)] = tr.get((a, b), 0) + 1
    for a in 'UDF':
        tot = sum(tr.get((a, b), 0) for b in 'UDF')
        if tot: print('  after a %s day (n=%d): next U %d, F %d, D %d%s' % (a, tot, tr.get((a, 'U'), 0), tr.get((a, 'F'), 0), tr.get((a, 'D'), 0),
              ('  -> P(next down | down) = %.2f' % (tr.get((a, 'D'), 0)/tot)) if a == 'D' else (('  -> P(next up | up) = %.2f' % (tr.get((a, 'U'), 0)/tot)) if a == 'U' else '')))
    rl = runs(s); print('  runs (sign,length): up-runs %s ; longest down-run %d ; number of runs %d' % ([l for g, l in rl if g == 'U'], max([l for g, l in rl if g == 'D'] or [0]), len(rl)))
    last = ch[-5:]; print('  last 5 changes (c), dates %s..%s: %s' % (cd[-5][5:], cd[-1][5:], [round(c, 2) for c in last]))
