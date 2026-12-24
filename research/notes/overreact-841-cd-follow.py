"""OVERREACT-841 step 1 (pre-declared before the outcome join was printed): do the thin KXAAAGASCD<state> five-bucket
daily-change books under-adjust to their own flow?  Rule R1 (follow): at frame t1, for a rung that had flow in (t0,t1]
(vol up) and a last print at/above the t0 mid (a buy-side interval), BUY YES at ask(t1) (needs a two-sided book at t1) and hold to
settlement. R2 (fade): BUY NO at 1-bid(t1) on the same rungs. Baselines: B1 = buy YES at ask on every two-sided rung-frame with no
flow, B2 = same, buy NO. Entry only at least CUT=3 h before 09:00Z publication (last frame must be a pre-resolution frame).
Labels: same rule as maker-813-cd-markout.py (final recorded frame on/after 07:30Z, exactly one bucket last>=0.90).
Fee: taker ceil(0.07*C*P*(1-P)) with C=25, per contract. Clusters: date (4) and state-day.  Read-only on data/."""
import gzip, json, glob, re, collections, datetime, math, random, sys, statistics as st
CUT = 3.0
files = sorted(glob.glob('data/snaps/*/*.json.gz'))
frames = []
for f in files:
    d = json.load(gzip.open(f))
    if d.get('ok'): frames.append((d['ts'], {m['id']: m for m in d['markets'] if m['series'].startswith('KXAAAGASCD')}))
def pub(e):
    return datetime.datetime(2026, 12, int(re.search(r'-26DEC(\d\d)', e).group(1)), 9, 0, tzinfo=datetime.timezone.utc).timestamp()
lastf = {}
for t, a in frames:
    ev = collections.defaultdict(list)
    for m in a.values(): ev[m['event']].append(m)
    for e, r in ev.items(): lastf[e] = (t, r)
lab = {}; why = collections.Counter()
for e, (t, r) in lastf.items():
    if t < pub(e) - 5400: why['final<07:30Z'] += 1; continue
    w = [m for m in r if (m.get('last') or 0) >= 0.9]
    if len(w) != 1: why['winners=%d' % len(w)] += 1; continue
    lab[e] = w[0]['id'].rsplit('-', 1)[1]
print('events', len(lastf), 'labelled', len(lab), dict(why), 'by date', dict(sorted(collections.Counter(e[-5:] for e in lab).items())))
def fee(p, C=25): return math.ceil(round(0.07 * C * p * (1 - p) * 100, 6)) / 100 / C * 100   # cents per contract (ceil to cent per lot of C)
rows = []
for (t0, a), (t1, b) in zip(frames, frames[1:]):
    if t1 - t0 > 3000: continue
    for i, m in a.items():
        e = m['event']
        if e not in lab: continue
        n = b.get(i)
        if not n or n.get('ya') is None or n.get('yb') is None: continue
        h1 = (pub(e) - t1) / 3600
        if h1 < CUT: continue
        o = 1.0 if lab[e] == i.rsplit('-', 1)[1] else 0.0
        flow = (n['vol'] or 0) - (m['vol'] or 0)
        buyint = None
        if flow > 0 and m.get('yb') is not None and m.get('ya') is not None and n.get('last') is not None:
            buyint = n['last'] >= (m['yb'] + m['ya']) / 2
        ya, yb = n['ya'], n['yb']
        rows.append(dict(e=e, st=m['series'], day=e[-5:], cls=i.rsplit('-', 1)[1], flow=flow, buyint=buyint, h=h1,
                         yes=(o - ya) * 100 - fee(ya), no=((1 - o) - (1 - yb)) * 100 - fee(1 - yb), ya=ya, yb=yb, sp=(ya - yb) * 100, o=o))
print('rung-frames', len(rows))
random.seed(841)
def boot(rs, key, f, B=3000):
    cl = collections.defaultdict(list)
    for r in rs: cl[r[key]].append(r[f])
    ks = list(cl); 
    if len(ks) < 2: return (float('nan'),) * 2
    out = []
    for _ in range(B):
        s = [x for k in random.choices(ks, k=len(ks)) for x in cl[k]]
        out.append(sum(s) / len(s))
    out.sort(); return out[int(.025 * B)], out[int(.975 * B)]
def show(name, rs, f):
    if not rs: print(name, 'none'); return
    for r in rs: r['sd'] = r['st'] + r['day']
    lo, hi = boot(rs, 'sd', f); dl, dh = boot(rs, 'day', f, 1000)
    print('%-34s n %5d st-days %3d dates %d  mean %+6.2fc  CI(st-day)[%+.2f,%+.2f] CI(date)[%+.2f,%+.2f]  mean spread %.1fc' % (name, len(rs), len({r['sd'] for r in rs}), len({r['day'] for r in rs}), sum(r[f] for r in rs) / len(rs), lo, hi, dl, dh, sum(r['sp'] for r in rs) / len(rs)))
R1 = [r for r in rows if r['buyint'] is True]; R1s = [r for r in rows if r['buyint'] is False]; B0 = [r for r in rows if r['buyint'] is None]
print('--- R1 follow buy-side flow: BUY YES at ask(t1)'); show('R1 buy-YES after buy-flow', R1, 'yes')
print('--- R2 fade same rungs: BUY NO at 1-bid(t1)'); show('R2 buy-NO after buy-flow', R1, 'no')
print('--- sell-side flow intervals (last < mid)'); show('S1 buy-NO after sell-flow (follow)', R1s, 'no'); show('S2 buy-YES after sell-flow (fade)', R1s, 'yes')
print('--- baselines on no-flow two-sided rung-frames'); show('B1 buy-YES no flow', B0, 'yes'); show('B2 buy-NO no flow', B0, 'no')
print('--- R1 by class and by spread (descriptive, 8 cuts)')
for c in ['LD', 'SD', 'MC', 'SI', 'LI']: show('R1 %s' % c, [r for r in R1 if r['cls'] == c], 'yes')
for lo, hi in [(0, 10), (10, 20), (20, 99)]: show('R1 spread %d-%d' % (lo, hi), [r for r in R1 if lo <= r['sp'] < hi], 'yes')
print('--- R1 by date'); 
for d in sorted({r['day'] for r in R1}): show('R1 %s' % d, [r for r in R1 if r['day'] == d], 'yes')
print('--- calibration of the ask: mean(o - ya) in cents on R1 (gross, no fee) and mean ya, P(yes)')
print('R1 mean ya %.3f  P(yes) %.3f  n %d' % (st.mean(r['ya'] for r in R1), st.mean(r['o'] for r in R1), len(R1)))
