"""INVENTORY-715 (read-only; run: python3 -I research/notes/inventory-715-ledger-census.py <repo>)
What does the ledger hold of KXEIACRUDEW (weekly EIA commercial crude ladder)? Per event: frames, rungs per frame, and for frames with >=4 two-sided
rungs the least-squares normal centre (sd fixed 3.44, the STORAGE-307 full-ladder fit). Purpose: (1) how static is the quoted centre between listing and
the Tuesday API print, (2) does the recorder hold the new (12-30) event at all. Nothing under data/ is modified."""
import sys, json, gzip, glob, math, datetime as dt, collections
Phi = lambda z: 0.5*(1+math.erf(z/math.sqrt(2)))
SD = 3.44
repo = sys.argv[1]
by = collections.defaultdict(list)
nfr = 0
for f in sorted(glob.glob(repo+'/data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f)); nfr += 1
    ms = [m for m in d['markets'] if m['series'] == 'KXEIACRUDEW']
    ev = collections.defaultdict(list)
    for m in ms: ev[m['event']].append(m)
    for e, mm in ev.items():
        two = {m['strike']['floor']: (m['yb']+m['ya'])/2 for m in mm if m.get('yb') is not None and m.get('ya') is not None and m['yb'] > 0 and m['ya'] < 1 and m['ya']-m['yb'] <= 0.06}
        allr = len(mm)
        c = None
        if len(two) >= 4:
            c = min((sum((v-(1-Phi((k-x/100)/SD)))**2 for k, v in two.items()), x/100) for x in range(41800, 43000))[1]
        by[e].append((d['ts'], allr, len(two), c))
print('frames scanned', nfr)
for e, rows in by.items():
    print(e, 'frames with the event:', len(rows), 'rungs/frame max', max(r[1] for r in rows))
    cs = [(r[0], r[3]) for r in rows if r[3] is not None]
    if cs:
        t = lambda ts: dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime('%m-%d %H:%MZ')
        print('  centre fits (>=4 two-sided rungs spread<=6c):', len(cs), 'first', t(cs[0][0]), round(cs[0][1], 2), 'last', t(cs[-1][0]), round(cs[-1][1], 2))
        last_api = dt.datetime(2026, 12, 22, 21, 30, tzinfo=dt.timezone.utc).timestamp()
        pre = [c for ts, c in cs if ts < last_api]; post = [(ts, c) for ts, c in cs if ts >= last_api]
        print('  pre-API fits', len(pre), 'min/max', (round(min(pre), 2), round(max(pre), 2)) if pre else None)
        print('  post-API fits', [(t(ts), round(c, 2)) for ts, c in post][:30])
