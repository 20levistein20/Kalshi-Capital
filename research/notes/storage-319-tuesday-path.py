"""STORAGE-319 step 5: the path of the KXNATGASD fitted centre toward the print, by weekday, hour by hour (history frames, closing quotes).
For each daily event and each lead L in 0..24 h (hourly frames), fit the ladder (normal fit, spread<=4c, mid .04-.96, >=3 rungs) and report
d(L) = (print - centre(L)) / centre(L) in %, i.e. how far the print sits above the ladder's centre L hours before the close.
python3 -I research/notes/storage-319-tuesday-path.py (repo root).  Read-only."""
import sys, math, statistics as st, datetime as dt, importlib.util
sys.path.insert(0, '.')
spec = importlib.util.spec_from_file_location('s319', 'research/notes/storage-319-fit.py'); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
ev = S.load()
LEADS = [24, 12, 8, 6, 5, 4, 3, 2, 1]
tab = {}
for e, d in ev.items():
    if d['series'] != 'KXNATGASD' or d.get('print') is None: continue
    day = dt.datetime.fromtimestamp(d['close'], S.ET).date()
    for L in LEADS:
        best = None
        for ts, rows in d['frames'].items():
            l = (d['close'] - ts) / 3600
            if abs(l - L) <= 0.51 and (best is None or abs(l - L) < abs(best[0] - L)):
                f = S.fit(rows)
                if f: best = (l, f)
        if best:
            c, s, n = best[1]
            tab[(day, L)] = ((d['print'] - c) / c * 100, (d['print'] - c) / s)
days = sorted({k[0] for k in tab})
print('%-5s' % 'wd', ' '.join('%6dh' % L for L in LEADS), '   (mean of (print-centre)/centre, %; n in brackets at 6h and 1h)')
for w, nm in enumerate('Mon Tue Wed Thu'.split()):
    out = []
    for L in LEADS:
        x = [tab[(dd, L)][0] for dd in days if dd.weekday() == w and (dd, L) in tab]
        out.append('%+6.2f ' % st.mean(x) if x else '   n/a ')
    n6 = sum(1 for dd in days if dd.weekday() == w and (dd, 6) in tab); n1 = sum(1 for dd in days if dd.weekday() == w and (dd, 1) in tab)
    print('%-5s' % nm, ' '.join(out), '  n6=%d n1=%d' % (n6, n1))
print('\nTuesday events, (print-centre)/centre in % at each lead:')
print('date       ', ' '.join('%6dh' % L for L in LEADS))
for dd in days:
    if dd.weekday() == 1:
        print(dd, ' '.join(('%+6.2f ' % tab[(dd, L)][0]) if (dd, L) in tab else '   n/a ' for L in LEADS))
print('\nSd of (print-centre)/centre in % (all weekdays) per lead, for the scale:')
for L in LEADS:
    x = [tab[(dd, L)][0] for dd in days if (dd, L) in tab]
    print('  %2dh n %d sd %.2f%% mean %+.2f%%' % (L, len(x), st.stdev(x), st.mean(x)))
