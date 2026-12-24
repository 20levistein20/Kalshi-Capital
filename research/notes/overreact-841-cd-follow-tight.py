"""OVERREACT-841 step 2: is the one cell that looked positive in step 1 (R1, quoted spread < 10c) a flow effect or a price/spread-mix
effect?  Same labels, same entry rule as overreact-841-cd-follow.py (imports nothing; copies the loader).  Placebo: the identical
cell on rung-frames WITHOUT flow.  Also price-bucket mix, by date, and displayed ask size.  Read-only on data/."""
import gzip, json, glob, re, collections, datetime, math, random, statistics as st
CUT = 3.0
files = sorted(glob.glob('data/snaps/*/*.json.gz'))
frames = []
for f in files:
    d = json.load(gzip.open(f))
    if d.get('ok'): frames.append((d['ts'], {m['id']: m for m in d['markets'] if m['series'].startswith('KXAAAGASCD')}))
def pub(e): return datetime.datetime(2026, 12, int(re.search(r'-26DEC(\d\d)', e).group(1)), 9, 0, tzinfo=datetime.timezone.utc).timestamp()
lastf = {}
for t, a in frames:
    ev = collections.defaultdict(list)
    for m in a.values(): ev[m['event']].append(m)
    for e, r in ev.items(): lastf[e] = (t, r)
lab = {}
for e, (t, r) in lastf.items():
    if t < pub(e) - 5400: continue
    w = [m for m in r if (m.get('last') or 0) >= 0.9]
    if len(w) == 1: lab[e] = w[0]['id'].rsplit('-', 1)[1]
def fee(p, C=25): return math.ceil(round(0.07 * C * p * (1 - p) * 100, 6)) / 100 / C * 100
rows = []
for (t0, a), (t1, b) in zip(frames, frames[1:]):
    if t1 - t0 > 3000: continue
    for i, m in a.items():
        e = m['event']
        if e not in lab: continue
        n = b.get(i)
        if not n or n.get('ya') is None or n.get('yb') is None: continue
        if (pub(e) - t1) / 3600 < CUT: continue
        o = 1.0 if lab[e] == i.rsplit('-', 1)[1] else 0.0
        flow = (n['vol'] or 0) - (m['vol'] or 0)
        bi = None
        if flow > 0 and m.get('yb') is not None and m.get('ya') is not None and n.get('last') is not None:
            bi = n['last'] >= (m['yb'] + m['ya']) / 2
        rows.append(dict(sd=m['series'] + e[-5:], day=e[-5:], ya=n['ya'], yb=n['yb'], yas=n.get('yas'), sp=(n['ya'] - n['yb']) * 100,
                         bi=bi, net=(o - n['ya']) * 100 - fee(n['ya']), gross=(o - n['ya']) * 100, o=o, h=(pub(e) - t1) / 3600))
random.seed(8412)
def ci(rs, key='sd', f='net', B=3000):
    cl = collections.defaultdict(list)
    for r in rs: cl[r[key]].append(r[f])
    ks = list(cl); out = []
    for _ in range(B):
        s = [x for k in random.choices(ks, k=len(ks)) for x in cl[k]]; out.append(sum(s) / len(s))
    out.sort(); return out[int(.025 * B)], out[int(.975 * B)]
def show(name, rs):
    if not rs: print(name, 'none'); return
    lo, hi = ci(rs)
    print('%-44s n %5d st-days %3d  net %+6.2fc  gross %+6.2fc  CI(st-day)[%+.2f,%+.2f]  mean ya %.3f P(yes) %.3f' % (name, len(rs), len({r['sd'] for r in rs}), st.mean(r['net'] for r in rs), st.mean(r['gross'] for r in rs), lo, hi, st.mean(r['ya'] for r in rs), st.mean(r['o'] for r in rs)))
T = lambda r: r['sp'] < 10
F = [r for r in rows if r['bi'] is True and T(r)]; N = [r for r in rows if r['bi'] is None and T(r)]
show('R1 flow, spread<10', F); show('PLACEBO no-flow, spread<10', N)
print('--- price mix (ask) of the tight cell')
for lo, hi in [(0, .10), (.10, .30), (.30, .70), (.70, .90), (.90, 1.01)]:
    show('flow  ya in [%.2f,%.2f)' % (lo, hi), [r for r in F if lo <= r['ya'] < hi]); show('noflow ya in [%.2f,%.2f)' % (lo, hi), [r for r in N if lo <= r['ya'] < hi])
print('--- by date (flow, tight)')
for d in sorted({r['day'] for r in F}): show(d, [r for r in F if r['day'] == d])
print('--- by hours to publication (flow, tight)')
for lo, hi in [(3, 6), (6, 12), (12, 24), (24, 99)]: show('h in [%d,%d)' % (lo, hi), [r for r in F if lo <= r['h'] < hi])
print('--- ask size where tight+flow: median', st.median([r['yas'] or 0 for r in F]), 'p25', sorted([r['yas'] or 0 for r in F])[len(F) // 4])
print('--- ex-extreme asks (0.10<=ya<=0.90) only, flow vs placebo')
show('flow 0.10-0.90 tight', [r for r in F if .10 <= r['ya'] <= .90]); show('noflow 0.10-0.90 tight', [r for r in N if .10 <= r['ya'] <= .90])
print('=== capacity: first qualifying frame per (state-day, rung), entry = displayed ask size (cap 25), 3 h or more before publication')
seen = set(); ent = []
frames_l = frames
for (t0, a), (t1, b) in zip(frames_l, frames_l[1:]):
    if t1 - t0 > 3000: continue
    for i, m in a.items():
        e = m['event']
        if e not in lab or i in seen: continue
        n = b.get(i)
        if not n or n.get('ya') is None or n.get('yb') is None or (pub(e) - t1) / 3600 < CUT: continue
        flow = (n['vol'] or 0) - (m['vol'] or 0)
        if flow <= 0 or m.get('yb') is None or m.get('ya') is None or n.get('last') is None: continue
        if n['last'] < (m['yb'] + m['ya']) / 2 or (n['ya'] - n['yb']) * 100 >= 10: continue
        seen.add(i); o = 1.0 if lab[e] == i.rsplit('-', 1)[1] else 0.0
        q = min(n.get('yas') or 0, 25)
        ent.append(dict(day=e[-5:], sd=m['series'] + e[-5:], q=q, pnl=q * ((o - n['ya']) - fee(n['ya'], 25) / 100), ya=n['ya'], o=o, flow=flow))
print('entries', len(ent), 'contracts', round(sum(x['q'] for x in ent), 1), 'net $', round(sum(x['pnl'] for x in ent), 2), 'dates', len({x['day'] for x in ent}))
for d in sorted({x['day'] for x in ent}):
    xs = [x for x in ent if x['day'] == d]; print(d, 'entries', len(xs), 'contracts %.1f' % sum(x['q'] for x in xs), 'net $%.2f' % sum(x['pnl'] for x in xs), 'per contract %+.2fc' % (100 * sum(x['pnl'] for x in xs) / max(1e-9, sum(x['q'] for x in xs))))
mid = [x for x in ent if .30 <= x['ya'] < .70]
print('mid-price entries', len(mid), 'contracts %.1f' % sum(x['q'] for x in mid), 'net $%.2f' % sum(x['pnl'] for x in mid))
print('flow size at the interval (contracts) median', st.median(x['flow'] for x in ent))
