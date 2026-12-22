"""STORAGE-306 pre-registered scorer: does the NWS forecast the desk reads (ctx.ext nws_nyc / nws_chi) LEAD the Pyth NATGAS 24/7 ladders, or follow them?
Read-only. Inputs: data/snaps (synced ledger) and research/notes/storage_306_nws_hdd_series.json (from storage_306_extract_nws.py, which reads
the `data` branch history of cache/ext.json). Run from the repo root: python3 -I research/notes/storage_306_nws_leadlag.py
All definitions below were fixed on 2026-12-22 before any price was joined to any revision.
  Revision.  For a block ending at t (h = 6 h), dR(t) = sum over cities c in {NYC, Chicago} and over target days d in {UTC date(t)+1 .. +4} that are present in BOTH
             updates of [HDD65_c,d(newest update with generatedAt <= t) - HDD65_c,d(newest update with generatedAt <= t-h)]. Issue time, not fetch time.
             Positive = colder = more demand. Blocks where dR cannot be formed (a city has no update in either window) are dropped and counted.
  Price.     PROXY-L: mean log change of the 0.5 crossing (mids of two-sided rungs, spread <= 10c, >= 4 rungs, monotone-fixed, linear between rungs) of the
             events KXNATGASW-<next Thu> and KXNATGASMON-<month end> (Pyth NATGAS 24/7 index, listed through the block; both must fit at both ends).
             PROXY-P: log change of the HH perp ref/cs, only if perp `open` at both ends (secondary; the perp index is HHGAS1M, not the ladder's index).
  Windows.   BEFORE = (t-h, t], AFTER = (t, t+h]. LEAD claim: slope of AFTER on dR is > 0. The BEFORE slope is the control (if price leads NWS it is the large one).
  Decision statistic (the only thing scored): beta_A = sum(dR*AFTER)/sum(dR^2) over non-overlapping 6-h blocks (through the origin), in bp per HDD,
             with a day-clustered bootstrap 90% interval (2000 resamples of UTC days, seed 306). Same for beta_B (BEFORE).
"""
import json, gzip, glob, re, math, random, datetime as dt, statistics as st, sys, collections
UTC = dt.timezone.utc
H = 6 * 3600
def P(s): return dt.datetime.fromisoformat(s).astimezone(UTC).timestamp()
ups = json.load(open('research/notes/storage_306_nws_hdd_series.json'))
byc = collections.defaultdict(list)
for u in ups: byc[u['city']].append((P(u['generatedAt']), u['hdd']))
for c in byc: byc[c].sort(key=lambda x: x[0])
def newest(c, t):
    v = [x for x in byc[c] if x[0] <= t]
    return v[-1] if v else None
def dR(t):
    day0 = dt.datetime.fromtimestamp(t, UTC).date()
    days = [(day0 + dt.timedelta(days=k)).isoformat() for k in (1, 2, 3, 4)]
    tot = 0.0; n = 0
    for c in ('nws_nyc', 'nws_chi'):
        a, b = newest(c, t - H), newest(c, t)
        if not a or not b: return None
        for d in days:
            if d in a[1] and d in b[1]: tot += b[1][d] - a[1][d]; n += 1
    return tot if n >= 6 else None
def crossing(ms, maxsp=0.10):
    pts = []
    for m in ms:
        if not (m.get('yb') and m.get('ya') and m['ya'] < 1) or m['ya'] - m['yb'] > maxsp: continue
        pts.append((float(re.search(r'-T?([0-9.]+)$', m['id']).group(1)), (m['yb'] + m['ya']) / 2))
    pts.sort()
    for i in range(1, len(pts)):
        if pts[i][1] > pts[i-1][1]: pts[i] = (pts[i][0], pts[i-1][1])
    if len(pts) < 4: return None
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 >= p1 and p0 > p1: return k0 + (k1 - k0) * (p0 - 0.5) / (p0 - p1)
    return None
frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt'))
    row = {'t': d['ts'], 'W': None, 'M': None, 'perp': None}
    evs = collections.defaultdict(list)
    for m in d['markets']:
        s = m['series']
        if s in ('KXNATGASW', 'KXNATGASMON'): evs[(s, m['event'])].append(m)
    for s, key in (('KXNATGASW', 'W'), ('KXNATGASMON', 'M')):
        cands = sorted([e for (ss, e) in evs if ss == s])      # event ticker carries its close date: the earliest still-listed event is the live one
        if cands: row[key] = (cands[0], crossing(evs[(s, cands[0])]))
    p = d['perps'].get('P:KXHHGASFUTURE')
    if p and p.get('open') and p.get('ref') and p.get('cs'): row['perp'] = p['ref'] / p['cs']
    frames.append(row)
NWS0 = min(byc['nws_nyc'][0][0], byc['nws_chi'][0][0]) + H
frames = [r for r in frames if r['t'] >= NWS0]
def near(t, tol=900):
    b = min(frames, key=lambda r: abs(r['t'] - t)); return b if abs(b['t'] - t) <= tol else None
def dl_L(a, b):
    xs = []
    for k in ('W', 'M'):
        if a[k] and b[k] and a[k][0] == b[k][0] and a[k][1] and b[k][1]: xs.append(math.log(b[k][1] / a[k][1]))
    return sum(xs) / 2 if len(xs) == 2 else None
def dl_P(a, b): return math.log(b['perp'] / a['perp']) if a['perp'] and b['perp'] else None
def blocks(step=H):
    out = []; T = frames[0]['t'] + H
    while T + H <= frames[-1]['t'] + 600:
        a, b, c = near(T - H), near(T), near(T + H)
        r = dR(T) if (a and b and c) else None
        if r is not None: out.append((T, r, a, b, c))
        T += step
    return out
def beta(xs, ys): return sum(x * y for x, y in zip(xs, ys)) / sum(x * x for x in xs) if sum(x * x for x in xs) > 0 else None
def boot(rows, which, seed=306, B=2000):
    byday = collections.defaultdict(list)
    for r in rows: byday[dt.datetime.fromtimestamp(r[0], UTC).date()].append(r)
    days = list(byday); rng = random.Random(seed); bs = []
    for _ in range(B):
        samp = [r for d in (rng.choice(days) for _ in days) for r in byday[d]]
        b = beta([r[1] for r in samp], [r[which] for r in samp])
        if b is not None: bs.append(b)
    bs.sort(); return (bs[int(0.05 * len(bs))], bs[int(0.95 * len(bs))]) if len(bs) > 50 else (None, None)
print('frames %d  %s -> %s' % (len(frames), dt.datetime.fromtimestamp(frames[0]['t'], UTC).strftime('%m-%d %H:%MZ'), dt.datetime.fromtimestamp(frames[-1]['t'], UTC).strftime('%m-%d %H:%MZ')))
print('NWS updates: nyc %d chi %d (%s -> %s)' % (len(byc['nws_nyc']), len(byc['nws_chi']), dt.datetime.fromtimestamp(byc['nws_nyc'][0][0], UTC).strftime('%m-%d %H:%MZ'), dt.datetime.fromtimestamp(byc['nws_nyc'][-1][0], UTC).strftime('%m-%d %H:%MZ')))
for name, fn in (('PROXY-L (W + MON ladder medians)', dl_L), ('PROXY-P (HH perp ref, open at both ends)', dl_P)):
    rows = []
    allb = blocks()
    for T, r, a, b, c in allb:
        bf, af = fn(a, b), fn(b, c)
        if bf is not None and af is not None: rows.append((T, r, bf * 1e4, af * 1e4))
    print('\n=== %s ===  6-h blocks formed %d, with a valid price pair %d, distinct UTC days %d' % (name, len(allb), len(rows), len({dt.datetime.fromtimestamp(r[0], UTC).date() for r in rows})))
    if len(rows) < 3: print('too few'); continue
    x = [r[1] for r in rows]
    nz = sum(1 for v in x if abs(v) > 1e-9)
    print('dR: sd %.2f HDD, nonzero in %d of %d blocks (4-day NYC+CHI total about 180 HDD)' % (st.pstdev(x), nz, len(x)))
    for lab, i in (('BEFORE (control)', 2), ('AFTER (the claim)', 3)):
        y = [r[i] for r in rows]; b = beta(x, y); lo, hi = boot(rows, i)
        print('  %-18s beta = %s bp/HDD  boot90 [%s, %s]   price sd %.1f bp' % (lab, None if b is None else round(b, 1), None if lo is None else round(lo, 1), None if hi is None else round(hi, 1), st.pstdev(y)))
    for r in rows[:12]:
        print('   %s dR %+6.2f before %+7.1f after %+7.1f bp' % (dt.datetime.fromtimestamp(r[0], UTC).strftime('%m-%d %H:%MZ'), r[1], r[2], r[3]))
    nd = len({dt.datetime.fromtimestamp(r[0], UTC).date() for r in rows})
    print('  DECISION (pre-registered, not evaluable before 2027-01-31): n blocks %d / need 120, days %d / need 25 -> %s' % (len(rows), nd, 'NOT EVALUABLE YET' if len(rows) < 120 or nd < 25 else 'EVALUATE'))
