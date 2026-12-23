"""Lag-1 autocorrelation of the daily AAA change by sub-period (to see how much of the full-sample number is the slow drift of the mean change). Descriptive.
Run from the repo root:  python3 -I research/notes/p4-prints-1222-1223-scoring-2026-12-23/ac1_by_month.py
"""
import csv, os, statistics as st
H = os.path.dirname(os.path.abspath(__file__)) + '/'
def ac(ch):
    m = st.mean(ch); return sum((ch[i]-m)*(ch[i+1]-m) for i in range(len(ch)-1))/sum((c-m)**2 for c in ch)
for name, f in (('gas', 'gas_prints_ext.csv'), ('diesel', 'diesel_prints_ext.csv')):
    s = {r['date']: float(r['mid']) for r in csv.DictReader(open(H + f))}; k = sorted(s)
    ch = {k[i+1]: (s[k[i+1]]-s[k[i]])*100 for i in range(len(k)-1)}
    for lab, lo, hi in (('all 52 changes', '2026-11-02', '2026-12-23'), ('Nov (11-02..11-30)', '2026-11-02', '2026-11-30'), ('Dec (12-01..12-23)', '2026-12-01', '2026-12-23'), ('Dec before new prints (12-01..12-21)', '2026-12-01', '2026-12-21')):
        x = [v for d, v in sorted(ch.items()) if lo <= d <= hi]
        print('%-6s %-38s n %2d mean %+.2f sd %.2f lag-1 ac %+.2f  (SE ~%.2f)' % (name, lab, len(x), st.mean(x), st.pstdev(x), ac(x), 1/len(x)**0.5))
    # ac of detrended changes: subtract trailing 7-day mean of changes (known at the time)
    d = sorted(ch); dv = [ch[x] for x in d]
    res = [dv[i] - st.mean(dv[i-7:i]) for i in range(7, len(dv))]
    print('%-6s changes minus their trailing 7-day mean (n %d): lag-1 ac %+.2f' % (name, len(res), ac(res)))
