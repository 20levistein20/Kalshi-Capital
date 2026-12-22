"""STORAGE-307 part 3 (read-only; python3 -I <this> <repo>): centre of the KXEIACRUDEW ladder per recorded frame, from the rungs the recorder keeps (vol24>0),
sd FIXED at 3.44 (the full 12-rung connector fit, storage307_ladder_value script), centre = least-squares over rung mids. Shows (i) how many rungs a frame holds, (ii) how
precisely a centre shift can be read from them, (iii) that the series is flat until the first API print in the ledger (Tue 2026-12-22 21:30Z). Frames before 12-20 05:10Z hold one rung only."""
import sys, json, gzip, glob, math, datetime as dt
Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
SD = 3.44
rows = []
for f in sorted(glob.glob(sys.argv[1] + '/data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    ms = [m for m in d['markets'] if m['series'] == 'KXEIACRUDEW' and m.get('yb') is not None and m.get('ya') is not None and m['yb'] > 0 and m['ya'] < 1 and m['event'].endswith('26DEC23')]
    mids = {m['strike']['floor']: (m['yb'] + m['ya']) / 2 for m in ms if m['ya'] - m['yb'] <= 0.06}
    if len(mids) < 4: rows.append((d['ts'], len(mids), None)); continue
    best = min(((sum((v - (1 - Phi((k - c / 100) / SD))) ** 2 for k, v in mids.items()), c / 100) for c in range(41800, 42600, 1)))
    rows.append((d['ts'], len(mids), best[1]))
ok = [r for r in rows if r[2] is not None]
print('frames %d, with >=4 two-sided rungs (spread <= 6c): %d' % (len(rows), len(ok)))
print('rungs per frame (count: frames):', {n: sum(1 for r in rows if r[1] == n) for n in sorted({r[1] for r in rows})})
cs = [r[2] for r in ok]
print('centre over those frames: min %.2f max %.2f ; first %s last %s' % (min(cs), max(cs), dt.datetime.fromtimestamp(ok[0][0], dt.timezone.utc).strftime('%m-%d %H:%MZ'), dt.datetime.fromtimestamp(ok[-1][0], dt.timezone.utc).strftime('%m-%d %H:%MZ')))
prev = None; ch = []
for ts, n, c in ok:
    if prev is not None and abs(c - prev) > 1e-9: ch.append((dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime('%m-%d %H:%MZ'), round(prev, 2), round(c, 2)))
    prev = c
print('frame-to-frame centre changes (%d):' % len(ch), ch[:40])
print('last frame:', dt.datetime.fromtimestamp(rows[-1][0], dt.timezone.utc).strftime('%m-%d %H:%MZ'), 'rungs', rows[-1][1], 'centre', rows[-1][2])
