"""Re-run of research/notes/p4-aaa-history-2026-12-22/momentum_stats.py (copied verbatim as momentum_stats_orig_copy.py; the
original is untouched) on the series extended with the 12-22 and 12-23 prints.  Same statistics, same formulas, then extras.
Run from the repo root:  python3 -I research/notes/p4-prints-1222-1223-scoring-2026-12-23/momentum_stats_ext.py
Inputs: gas_prints_ext.csv, diesel_prints_ext.csv (beside this file; original 51 rows + 12-22, 12-23 from the settled results).
"""
import csv, statistics as st, os
H = os.path.dirname(os.path.abspath(__file__)) + '/'
ORIG = 'research/notes/p4-aaa-history-2026-12-22/'
def load(path): return {x['date']: float(x['mid']) for x in csv.DictReader(open(path))}

def core(name, s, tag):
    k = sorted(s); v = [s[x] for x in k]
    ch = [(v[i+1]-v[i])*100 for i in range(len(v)-1)]; n = len(ch); m = st.mean(ch)
    ac = sum((ch[i]-m)*(ch[i+1]-m) for i in range(n-1))/sum((c-m)**2 for c in ch)
    pr = [(st.mean(ch[i-4:i+1]), ch[i+1]) for i in range(4, n-1)]
    mp = st.mean(p for p, _ in pr); mq = st.mean(q for _, q in pr)
    b = sum((p-mp)*(q-mq) for p, q in pr)/sum((p-mp)**2 for p, _ in pr)
    p7 = [((v[i]-v[i-7])*100, (v[i+7]-v[i])*100) for i in range(7, len(v)-7)]
    a = st.mean(p for p, _ in p7); c = st.mean(q for _, q in p7)
    b7 = sum((p-a)*(q-c) for p, q in p7)/sum((p-a)**2 for p, _ in p7)
    print(tag, name, len(k), k[0], k[-1], 'mean %.2f sd %.2f' % (m, st.pstdev(ch)), 'up', sum(x > 0.25 for x in ch), 'down', sum(x < -0.25 for x in ch),
          'ac1 %.2f beta5 %.2f beta7 %.2f next7 mean %.2f sd %.2f' % (ac, b, b7, c, st.pstdev([q for _, q in p7])), '(npairs5 %d, npairs7 %d)' % (len(pr), len(p7)))
    return k, v, ch

def extras(name, k, v, ch):
    # all trailing 7-day changes (every window ending on or before the last date), cents
    t7 = [(v[i]-v[i-7])*100 for i in range(7, len(v))]
    print('  %s trailing-7d change over all %d windows: mean %.2f sd(pop) %.2f sd(sample) %.2f; last 3 windows (ending %s,%s,%s): %s' % (
        name, len(t7), st.mean(t7), st.pstdev(t7), st.stdev(t7), k[-3], k[-2], k[-1], ['%.2f' % x for x in t7[-3:]]))
    ups = [(k[i+1], round(c, 2)) for i, c in enumerate(ch) if c > 0.25]
    print('  %s up-days (> +0.25c): %s' % (name, ups))
    # longest run of consecutive up-days (> 0) and run ending now
    best = cur = 0
    for c in ch:
        cur = cur+1 if c > 0.25 else 0; best = max(best, cur)
    print('  %s longest run of consecutive up-days: %d; last 8 changes (c): %s' % (name, best, ['%.1f' % x for x in ch[-8:]]))
    # mean size of down days, mean size of up days
    dn = [c for c in ch if c < -0.25]; up = [c for c in ch if c > 0.25]
    print('  %s mean down-day %.2fc (n=%d); mean up-day %s (n=%d); mean change last 7 days %.2f; last 14 %.2f' % (
        name, st.mean(dn), len(dn), ('%.2fc' % st.mean(up)) if up else 'n/a', len(up), st.mean(ch[-7:]), st.mean(ch[-14:])))
    # autocorrelation with the two new days excluded (51-day) vs included, plus bootstrap-free SE 1/sqrt(n)
    print('  %s lag-1 autocorr SE (1/sqrt(n)) = %.2f with n=%d changes' % (name, 1/len(ch)**0.5, len(ch)))
    # autocorr of the last 20 changes only (trend decay check)
    c20 = ch[-20:]; m20 = st.mean(c20)
    ac20 = sum((c20[i]-m20)*(c20[i+1]-m20) for i in range(len(c20)-1))/sum((c-m20)**2 for c in c20)
    print('  %s lag-1 autocorr, last 20 changes only: %.2f (descriptive, SE ~%.2f)' % (name, ac20, 1/20**0.5))

for label, files in (('ORIG-51', (ORIG+'gas_prints.csv', ORIG+'diesel_prints.csv')), ('EXT-53', (H+'gas_prints_ext.csv', H+'diesel_prints_ext.csv'))):
    print('==', label)
    for name, f in (('gas', files[0]), ('diesel', files[1])):
        k, v, ch = core(name, load(f), label)
        if label == 'EXT-53': extras(name, k, v, ch)
