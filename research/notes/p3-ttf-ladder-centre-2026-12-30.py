"""P3 quant 2026-12-30: z of the settlement print against the ladder's fitted centre, TTF and natgas weekly/month-end ladders.
Pre-registered in p3-ttf-ladder-centre-2026-12-30.prereg.txt. Read-only on data/. Run from the repo root: python3 -I research/notes/p3-ttf-ladder-centre-2026-12-30.py [maxspread]
Frames: Kalshi's hourly history (closing quotes, size 0, no perps) plus recorded frames. One observation per event per lead."""
import sys, math, statistics as st, datetime as dt, importlib.util
sys.path.insert(0, '.')
spec = importlib.util.spec_from_file_location('s319', 'research/notes/storage-319-fit.py'); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
SER = ('KXTTFD', 'KXTTFW', 'KXTTFMON', 'KXNATGASW', 'KXNATGASMON')
S.SERIES = SER
MAXSPREAD = float(sys.argv[1]) if len(sys.argv) > 1 else 0.04   # prereg 0.04; the one declared deviation is 0.10 (TTF quotes are 8-9c wide)
_fit = S.fit
S.fit = lambda rows, **kw: _fit(rows, maxspread=MAXSPREAD)
LEADS = [24, 12, 6, 3, 1]
ev = S.load()
def near(frames, close, lead, tol=1.0):
    best = None
    for ts in frames:
        l = (close - ts) / 3600
        if abs(l - lead) <= tol and (best is None or abs(l - lead) < abs(best[0] - lead)):
            fr = S.fit(frames[ts])
            if fr: best = (l, fr)
    return best
rows = []
for e, d in sorted(ev.items(), key=lambda kv: kv[1].get('close', 0)):
    if d['series'] not in SER or d.get('print') is None: continue
    rec = dict(e=e, series=d['series'], close=d['close'], print=d['print'])
    for L in LEADS: rec[L] = near(d['frames'], d['close'], L)
    rows.append(rec)
print('events with a print and frames:', {s: sum(1 for r in rows if r['series'] == s) for s in SER})
def tstat(v):
    if len(v) < 3: return float('nan')
    sd = st.stdev(v); return st.mean(v) / (sd / math.sqrt(len(v))) if sd > 0 else float('nan')
print('\nseries     lead   n  mean z    t     rms z  | half1: n mean z | half2: n mean z | mean s/c %  mean (print-c)/c %')
for s in SER:
    rs = [r for r in rows if r['series'] == s]
    for L in LEADS:
        z = [(r['close'], (r['print'] - r[L][1][0]) / r[L][1][1], r[L][1][1] / r[L][1][0], (r['print'] - r[L][1][0]) / r[L][1][0]) for r in rs if r[L]]
        if len(z) < 2: print('%-10s %3dh %3d  (too few)' % (s, L, len(z))); continue
        z.sort(); h = len(z) // 2; a = [x[1] for x in z[:h]]; b = [x[1] for x in z[h:]]
        vz = [x[1] for x in z]
        print('%-10s %3dh %3d  %+.2f  %+5.2f  %.2f  | %2d %+.2f | %2d %+.2f | %.2f%%  %+.2f%%' % (s, L, len(z), st.mean(vz), tstat(vz), math.sqrt(sum(x * x for x in vz) / len(vz)),
              len(a), st.mean(a) if a else float('nan'), len(b), st.mean(b), 100 * st.mean(x[2] for x in z), 100 * st.mean(x[3] for x in z)))
print('\nper-event detail, KXTTFD at 6 h: date close(UTC) print centre sd z')
for r in rows:
    if r['series'] == 'KXTTFD' and r[6]:
        c, s_, n = r[6][1]
        print(dt.datetime.utcfromtimestamp(r['close']).strftime('%m-%d %H:%M'), '%.3f %.3f %.3f %+.2f (rungs %d)' % (r['print'], c, s_, (r['print'] - c) / s_, n))
