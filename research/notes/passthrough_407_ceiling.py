"""PASSTHROUGH-407 step 3: how precise is the ladder centre compared with what a pass-through level model can offer?
Run: python3 -I research/notes/passthrough_407_ceiling.py  (read only: data/snaps + research/notes/p4-aaa-history-2026-12-24/*_prints.csv)
Part A: ladder centre/sd (probit fit of rung mids) per frame for the weekly (W-28) and the daily (D) events, by hours-to-close.
Part B: model-free forecast errors on the 58-day AAA print history at h = 1, 5, 7 days (random walk, trailing-trend persistence).
Part C: break-even centre bias b* and clusters needed. Nothing here is fitted on, or scored against, an outcome that follows its decision."""
import json, gzip, glob, csv, math, statistics as st, collections
from statistics import NormalDist
R = '/home/claude/kalshi-capital/'
N = NormalDist()
def fit(ev_rungs):
    # P(print > K) = mid, so z(1 - mid) rises with K
    pts = [(k, N.inv_cdf(min(.97, max(.03, 1 - mid)))) for k, mid in ev_rungs if .05 <= mid <= .95]
    if len(pts) < 3: return None
    xs = [p[0] for p in pts]; zs = [p[1] for p in pts]
    mx, mz = st.mean(xs), st.mean(zs); sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0: return None
    sl = sum((x - mx) * (z - mz) for x, z in zip(xs, zs)) / sxx
    if sl <= 0: return None
    c = mx - mz / sl
    return c, 1 / sl, len(pts)
rows = collections.defaultdict(list)   # event -> [(hours_to_close, centre, sd, n)]
for f in sorted(glob.glob(R + 'data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f)); ev = collections.defaultdict(list)
    for m in d['markets']:
        if m['series'] not in ('KXAAAGASD', 'KXAAAGASW', 'KXDIESELD', 'KXDIESELW'): continue
        if m.get('yb') is None or m.get('ya') is None or (m['ya'] - m['yb']) > .04 + 1e-9: continue
        fl = (m.get('strike') or {}).get('floor')
        if fl is None: continue
        ev[(m['event'], m['close'])].append((fl, (m['yb'] + m['ya']) / 2))
    for (e, cl), rr in ev.items():
        r = fit(rr)
        if r: rows[e].append(((cl - d['ts']) / 3600, r[0], r[1] * 100, r[2]))
print('A. ladder sd (cents) by hours to close; centre error is NOT scored here (outcomes: see part B/C)')
for e in sorted(rows):
    v = rows[e]
    byb = collections.defaultdict(list)
    for h, c, s, n in v:
        byb['<=2h' if h <= 2 else '2-6h' if h <= 6 else '6-12h' if h <= 12 else '12-24h' if h <= 24 else '>24h'].append(s)
    print(e, 'frames', len(v), '| ' + ' | '.join('%s: n%d median sd %.2fc' % (b, len(x), st.median(x)) for b, x in sorted(byb.items())))
def load(nm):
    r = list(csv.DictReader(open(R + 'research/notes/p4-aaa-history-2026-12-24/%s_prints.csv' % nm)))
    return [float(x['mid']) * 100 for x in r]
print('\nB. forecast error (cents) of simple level rules on the 58-day print history, no look-ahead (origin t uses prints <= t)')
for nm in ('gas', 'diesel'):
    p = load(nm); n = len(p)
    for h in (1, 5, 7):
        rw = [p[t + h] - p[t] for t in range(7, n - h)]
        pers = [p[t + h] - (p[t] + h * (p[t] - p[t - 7]) / 7) for t in range(7, n - h)]
        pers5 = [p[t + h] - (p[t] + 0.5 * h * (p[t] - p[t - 7]) / 7) for t in range(7, n - h)]
        rms = lambda x: math.sqrt(sum(a * a for a in x) / len(x))
        print('%-6s h=%d  n=%2d  RW rms %.2f  trend-persist rms %.2f  half-trend rms %.2f   (RW mean %.2f)' % (nm, h, len(rw), rms(rw), rms(pers), rms(pers5), st.mean(rw)))
print('\nC. break-even bias. Rung near centre, sd s (cents): P moves 0.399*b/s per b cents of centre bias; wall w (cents of prob) from wall.out.txt')
for lab, s, w in (('W-28 5d out, sd 1.6c, mid-body wall 2.35c', 1.6, 2.35), ('D at 2-6h, sd 0.4c, wall 2.35c', 0.4, 2.35), ('W body, sd 3.0c, wall 2.35c', 3.0, 2.35)):
    b = (w / 100) * s / 0.399
    print('%-45s b* = %.3f c ; clusters to see a bias of b* at 2 se when outcome sd = ladder sd s: %d (independent of s)' % (lab, b, math.ceil((2 * s / b) ** 2)))
print('   clusters needed to see bias of 0.5c / 1.0c / 2.0c at 2 se with outcome sd 1.6c: %d / %d / %d' % tuple(math.ceil((2 * 1.6 / b) ** 2) for b in (.5, 1., 2.)))

# ---- Part D: how much of the trailing AAA trend does the weekly ladder price? (descriptive, no outcome used)
import datetime as dt
print('\nD. W-28 ladders vs trend extrapolation, per UTC day (first frame of each day); prints known = dated <= UTC date - 1 (published ~07:30-09:30Z)')
for nm, ser_, evk in (('gas', 'KXAAAGASW', 'K:KXAAAGASW-26DEC28'), ('diesel', 'KXDIESELW', 'K:KXDIESELW-26DEC28')):
    pr = {r['date']: float(r['mid']) * 100 for r in csv.DictReader(open(R + 'research/notes/p4-aaa-history-2026-12-24/%s_prints.csv' % nm))}
    byday = {}
    for f in sorted(glob.glob(R + 'data/snaps/*/*.json.gz')):
        d = json.load(gzip.open(f)); pts = []
        for m in d['markets']:
            if m['event'] != evk or m.get('yb') is None or m.get('ya') is None or m['ya'] - m['yb'] > .04 + 1e-9: continue
            fl = (m.get('strike') or {}).get('floor')
            if fl is not None: pts.append((fl, (m['yb'] + m['ya']) / 2))
        r = fit(pts)
        day = dt.datetime.utcfromtimestamp(d['ts']).date()
        if r and day not in byday: byday[day] = (r[0] * 100, r[1] * 100, d['ts'])
    print(nm, 'W-28 (print date 2026-12-28)')
    print('  UTC day | last known print (date) | ladder centre | ladder sd | 7d trend c/day | persist fcst | ladder - persist | lambda = ladder drift / persist drift')
    for day, (c, s, ts) in sorted(byday.items()):
        last = day - dt.timedelta(days=1); lk = last.isoformat()
        if lk not in pr or (last - dt.timedelta(days=7)).isoformat() not in pr: continue
        p0 = pr[lk]; tr = (p0 - pr[(last - dt.timedelta(days=7)).isoformat()]) / 7
        h = (dt.date(2026, 12, 28) - last).days
        pf = p0 + h * tr
        lam = (c - p0) / (pf - p0) if abs(pf - p0) > 0.05 else float('nan')
        print('  %s  %s %.2f   %.2f  %.2f   %+.2f   %.2f   %+.2f   %.2f' % (day, lk, p0, c, s, tr, pf, c - pf, lam))
