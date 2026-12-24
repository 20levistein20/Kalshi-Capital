"""STORAGE-311 side-note (NOT a scoring of STORAGE-307; its K1 definition needs mids, these are last-trade prices because the post-API book is 20c+ wide).
Normal fit to last prices (rungs with .03<last<.97) of KXEIACRUDEW-26DEC23, every frame from 12-22 20:20Z to 12-23 08:00Z.
Usage: python3 -I storage311_api_passthrough_glance.py <repo>"""
import sys, json, gzip, glob, math, datetime
repo = sys.argv[1]; UTC = datetime.UTC
Phi = lambda x: 0.5*(1+math.erf(x/math.sqrt(2)))
t0 = datetime.datetime(2026,12,22,20,20,tzinfo=UTC).timestamp(); t1 = datetime.datetime(2026,12,23,8,0,tzinfo=UTC).timestamp()
API = datetime.datetime(2026,12,22,21,30,tzinfo=UTC).timestamp()
res = []
for f in sorted(glob.glob(repo + '/data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    if not (t0 <= d['ts'] <= t1): continue
    pts = [(m['strike']['floor'], m['last']) for m in d['markets'] if m.get('event') == 'K:KXEIACRUDEW-26DEC23' and m.get('strike') and m.get('last') is not None and 0.03 < m['last'] < 0.97]
    best = None
    if len(pts) >= 3:
        for mu10 in range(4100, 4300):
            for sd10 in range(5, 80):
                mu, sd = mu10/10, sd10/10
                e = sum((Phi((mu-K)/sd)-p)**2 for K, p in pts)
                if best is None or e < best[0]: best = (e, mu, sd)
    res.append((d['ts'], len(pts), best))
c0 = [r for r in res if r[0] < API and r[2]][-1][2][1]
d0 = c0 - 422.5; A = 2.484
print('c0 (last pre-API fit) %.1f ; last EIA level 422.5 ; d0 = %.2f ; API = +%.3f ; A-d0 = %.2f' % (c0, d0, A, A - d0))
for ts, n, b in res:
    mins = (ts - API)/60
    if b: print('%s  %+5.0f min vs API  n=%d  mu %.1f sd %.1f  pass-through (mu-c0)/(A-d0) = %.2f' % (datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ'), mins, n, b[1], b[2], (b[1]-c0)/(A-d0)))
    else: print('%s  %+5.0f min vs API  n=%d  no fit' % (datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ'), mins, n))
