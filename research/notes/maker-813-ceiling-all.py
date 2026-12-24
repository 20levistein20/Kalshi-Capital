"""MAKER-813 step 5: flow-spread ceiling (sum flow*half-spread, $) and toxicity ratio TR for EVERY series prefix, all two-sided
rungs (no mid filter, unlike MAKER-810's 5-95c), 30-min intervals, flow = d(vol). Groups AAAGASCD<state> into one line.
'covered' = series (or family) named in an existing MAKER-80x/81x idea (grep'd by hand, list below, [asserted])."""
import gzip, json, glob, collections, datetime
COVERED = {'KXGOLDD','KXWTI','KXBRENTD','KXSILVERD','KXCOPPERD','KXNATGASD','KXAAAGASD','KXAAAGASW','KXAAAGASM','KXDIESELD','KXDIESELW','KXDIESELMON',
 'KXHORMUZWEEKLY','KXHORMUZPEAK','KXHORMUZMAX','KXHORMUZNORM','KXGOLDW','KXGOLDMON','KXBRENTW','KXBRENTMON','KXWTIW','KXDIESELYE','KXAAAGASMAXM','KXAAAGASMINM','KXAAAGASMAX','KXAAAGASMIN','KXWTIDIRY','KXTTFD'}
files = sorted(glob.glob('data/snaps/*/*.json.gz'))
fr = []
for f in files:
    d = json.load(gzip.open(f))
    if d.get('ok'): fr.append((d['ts'], {m['id']: m for m in d['markets']}))
span = (fr[-1][0] - fr[0][0]) / 86400
G = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0])
for (t0, a), (t1, b) in zip(fr, fr[1:]):
    if t1 - t0 > 3000: continue
    for i, m in a.items():
        n = b.get(i)
        if not n or None in (m.get('yb'), m.get('ya'), n.get('yb'), n.get('ya')) or not (m['ya'] > m['yb'] and n['ya'] > n['yb']): continue
        fl = (n['vol'] or 0) - (m['vol'] or 0)
        if fl <= 0: continue
        s = m['series']; g = 'KXAAAGASCD*(45 states)' if s.startswith('KXAAAGASCD') else s
        half = (m['ya'] - m['yb']) * 50
        dm = abs((n['ya'] + n['yb'] - m['ya'] - m['yb']) * 50)
        r = G[g]; r[0] += fl; r[1] += fl * half / 100; r[2] += fl * dm / 100; r[3] += 1
print('window %.2f days, %d frames; ceiling = $ at 100%% share, zero adverse selection' % (span, len(fr)))
print('%-26s %9s %9s %8s %6s %s' % ('series', 'flow/day', '$ceil/day', 'TR', 'rows', 'covered by a MAKER idea?'))
tot = 0; totu = 0
for g, r in sorted(G.items(), key=lambda x: -x[1][1]):
    cov = g in COVERED; tot += r[1]; totu += 0 if cov else r[1]
    if r[1] / span >= 3 or not cov and r[1] / span >= 1:
        print('%-26s %9.0f %9.2f %8.2f %6d %s' % (g, r[0] / span, r[1] / span, r[2] / r[1] if r[1] else float('nan'), r[3], 'yes' if cov else 'NO'))
print('total ceiling $/day %.0f ; in series not named by any MAKER idea %.0f (%.0f%%)' % (tot / span, totu / span, 100 * totu / tot))
