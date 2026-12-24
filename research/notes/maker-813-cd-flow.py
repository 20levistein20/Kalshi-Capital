"""MAKER-813 step 2: flow-complete toxicity and ceiling of the KXAAAGASCD<state> daily-change books.
Data: data/snaps 30-min frames (window printed). Unit: rung present with yb/ya in frames t and t+1.
flow = vol(t+1)-vol(t) (>=0). half = (ya-yb)/2 at t. dmid = mid(t+1)-mid(t). TR = sum(flow*|dmid|)/sum(flow*half).
Hours to publication: event date D (ticker -26DECdd) at 09:00Z (AAA publishes ~08:43-09:08Z, per P4 note; asserted).
Only information at t used for bucket assignment (hours-to-pub is calendar-known). Read-only."""
import gzip, json, glob, re, collections, datetime, statistics as st
files = sorted(glob.glob('data/snaps/*/*.json.gz'))
fr = []
for f in files:
    d = json.load(gzip.open(f))
    if d.get('ok'): fr.append((d['ts'], {m['id']: m for m in d['markets'] if m['series'].startswith('KXAAAGASCD')}))
print('frames', len(fr), datetime.datetime.utcfromtimestamp(fr[0][0]), '->', datetime.datetime.utcfromtimestamp(fr[-1][0]))
def pub(mid):
    m = re.search(r'-26DEC(\d\d)-', mid); dd = int(m.group(1))
    return datetime.datetime(2026, 12, dd, 9, 0, tzinfo=datetime.timezone.utc).timestamp()
B = [(-1e9, 3, '<3h'), (3, 6, '3-6h'), (6, 12, '6-12h'), (12, 24, '12-24h'), (24, 1e9, '>24h')]
def bk(h):
    for lo, hi, n in B:
        if lo <= h < hi: return n
agg = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0, 0.0])  # flow, flow*half, flow*|dmid|, n, sum spread
dayflow = collections.defaultdict(float); per_state = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
tot_nflow = 0; post_pub_flow = 0.0
for (t0, a), (t1, b) in zip(fr, fr[1:]):
    if t1 - t0 > 3000: continue
    for i, m in a.items():
        n = b.get(i)
        if not n or m.get('yb') is None or m.get('ya') is None or n.get('yb') is None or n.get('ya') is None: continue
        if not (m['ya'] > m['yb'] and n['ya'] > n['yb']): continue
        flow = (n['vol'] or 0) - (m['vol'] or 0)
        if flow < 0: continue
        half = (m['ya'] - m['yb']) / 2 * 100
        dm = ((n['ya'] + n['yb']) / 2 - (m['ya'] + m['yb']) / 2) * 100
        h = (pub(i) - t0) / 3600
        k = bk(h); r = agg[k]
        r[0] += flow; r[1] += flow * half; r[2] += flow * abs(dm); r[3] += 1; r[4] += half * 2
        s = m['series']; ps = per_state[s]; ps[0] += flow; ps[1] += flow * half; ps[2] += flow * abs(dm)
        dayflow[datetime.datetime.utcfromtimestamp(t0).strftime('%m-%d')] += flow * half / 100
span = (fr[-1][0] - fr[0][0]) / 86400
print('window days %.2f' % span)
print('%-8s %9s %10s %8s %6s %8s' % ('hrs2pub', 'flow(ct)', 'ceil($)', 'meanSp', 'TR', 'n'))
T = [0, 0, 0]
for _, _, n in B:
    r = agg[n]
    if r[3]:
        print('%-8s %9.0f %10.2f %8.1f %6.2f %8d' % (n, r[0], r[1] / 100, r[4] / r[3], r[2] / r[1] if r[1] else float('nan'), r[3]))
        for j in range(3): T[j] += r[j]
print('ALL flow %.0f ceiling $%.2f (= $%.2f/day) TR %.2f' % (T[0], T[1] / 100, T[1] / 100 / span, T[2] / T[1]))
print('top 8 states by flow:', sorted(((round(v[0]), round(v[1]/100,1), round(v[2]/v[1],2) if v[1] else None, s) for s, v in per_state.items()), reverse=True)[:8])
print('ceiling by calendar day of t:', {k: round(v, 1) for k, v in sorted(dayflow.items())})
