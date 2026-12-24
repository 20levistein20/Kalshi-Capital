"""12-22 momentum_stats.py estimators on three samples, side by side. Run from repo root: python3 -I <this file>."""
import csv, os, statistics as st
N = os.path.dirname(__file__) + '/'
S = [('12-22 series', 'research/notes/p4-aaa-history-2026-12-22/', None), ('through 12-23', 'research/notes/p4-aaa-history-2026-12-24/', None),
     ('through 12-24', N, None), ('11-01..12-24', N, '2026-11-01')]
def stats(path, start):
    s = {x['date']: float(x['mid']) for x in csv.DictReader(open(path))}
    k = sorted(d for d in s if start is None or d >= start); v = [s[d] for d in k]
    ch = [(v[i+1]-v[i])*100 for i in range(len(v)-1)]; n = len(ch); m = st.mean(ch)
    ac = sum((ch[i]-m)*(ch[i+1]-m) for i in range(n-1)) / sum((c-m)**2 for c in ch)
    c7 = [(v[i+7]-v[i])*100 for i in range(len(v)-7)]
    return [('days', len(k)), ('range', k[0][5:]+'..'+k[-1][5:]), ('1d changes n', n), ('up days >+0.25c', sum(c > .25 for c in ch)),
            ('down days <-0.25c', sum(c < -.25 for c in ch)), ('lag-1 autocorr', '%+.2f' % ac), ('1d mean c', '%.2f' % m),
            ('1d sd(pop) c', '%.2f' % st.pstdev(ch)), ('7d windows n (overlap)', len(c7)), ('7d mean c', '%.2f' % st.mean(c7)),
            ('7d sd(pop) c', '%.2f' % st.pstdev(c7)), ('7d windows > 0', sum(c > 1e-9 for c in c7)), ('last 7d change c', '%+.2f' % c7[-1])]
for fuel in ('gas', 'diesel'):
    cols = [stats(p + fuel + '_prints.csv', a) for _, p, a in S]
    print('\n%-24s' % fuel.upper() + ''.join('%16s' % n for n, *_ in S))
    for i, (lab, _) in enumerate(cols[0]):
        print('%-24s' % lab + ''.join('%16s' % c[i][1] for c in cols))
