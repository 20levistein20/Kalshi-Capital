"""MAKER-813 step 4: outcome-scored fill proxy on KXAAAGASCD<state> daily-change books (30-min frames, no print tape: the
recorder holds 11 CD prints in total, so fills cannot be replayed; this is the flow-complete substitute).
Label (ex-post, scoring only): final recorded frame of the event is on/after 07:30Z of the event date, exactly one bucket
has last >= 0.90 and every other bucket last < 0.90 -> that bucket is YES. Events failing this are NOT labelled (reported).
Per rung-frame (t -> t+1) with flow = vol(t+1)-vol(t) > 0 and a two-sided book at t:
  price p = last(t+1) (last print of the interval); taker side inferred: BUY-YES if p >= mid(t), else SELL-YES.
  maker P&L per contract = -(taker P&L): taker buy: o - p ; taker sell: p - o  => maker earns p - o after a taker buy, o - p after a sell.
Scored only on hours-to-publication known at t. Cluster = event date (4 dates) and (state,date). Fee 0 (maker series).
Also the quote-side facts at t: sum of 5 bids, sum of 5 asks."""
import gzip, json, glob, re, collections, datetime, statistics as st, random, sys
CUT = float(sys.argv[1]) if len(sys.argv) > 1 else 3.0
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
    if t < pub(e) - 5400: why['final frame before 07:30Z'] += 1; continue
    w = [m for m in r if (m.get('last') or 0) >= 0.9]
    if len(w) != 1: why['winners=%d' % len(w)] += 1; continue
    lab[e] = w[0]['id'].rsplit('-', 1)[1]
print('events', len(lastf), 'labelled', len(lab), dict(why), 'by date', dict(collections.Counter(e[-5:] for e in lab)))
def bk(h): return '<6h' if h < 6 else '6-12h' if h < 12 else '12-24h' if h < 24 else '>24h'
rows = []
for (t0, a), (t1, b) in zip(frames, frames[1:]):
    if t1 - t0 > 3000: continue
    for i, m in a.items():
        e = m['event']
        if e not in lab: continue
        n = b.get(i)
        if not n or m.get('yb') is None or m.get('ya') is None or n.get('last') is None: continue
        flow = (n['vol'] or 0) - (m['vol'] or 0)
        if flow <= 0: continue
        h = (pub(e) - t0) / 3600
        if h < CUT: continue          # last CUT hours excluded: the next frame can be post-resolution (resolved prints at 0.99/0.01)
        mid = (m['yb'] + m['ya']) / 2; p = n['last']; o = 1.0 if lab[e] == i.rsplit('-', 1)[1] else 0.0
        buy = p >= mid
        maker = (p - o) if buy else (o - p)
        rows.append(dict(e=e, st=m['series'], day=e[-5:], h=bk(h), cls=i.rsplit('-', 1)[1], flow=flow, buy=buy, maker=maker * 100, sp=(m['ya'] - m['yb']) * 100, p=p))
print('rung-intervals with flow', len(rows), 'contracts', round(sum(r['flow'] for r in rows)))
def wm(rs): 
    w = sum(r['flow'] for r in rs); return sum(r['flow'] * r['maker'] for r in rs) / w if w else float('nan')
random.seed(813)
def boot(rs, key, B=4000):
    cl = collections.defaultdict(list)
    for r in rs: cl[r[key]].append(r)
    ks = list(cl)
    if len(ks) < 2: return (float('nan'),) * 2
    out = []
    for _ in range(B):
        s = [r for k in random.choices(ks, k=len(ks)) for r in cl[k]]
        out.append(wm(s))
    out.sort(); return out[int(.025 * B)], out[int(.975 * B)]
def show(name, rs):
    if not rs: return
    sd = {r['st'] + r['day'] for r in rs}
    lo, hi = boot([dict(r, k=r['st'] + r['day']) for r in rs], 'k')
    dlo, dhi = boot(rs, 'day', 2000)
    print('%-22s contracts %7.0f rows %5d st-days %3d days %d  maker %+6.2fc  CI(state-day) [%+.2f,%+.2f]  CI(day) [%+.2f,%+.2f]  wtd spread %.1fc' % (name, sum(r['flow'] for r in rs), len(rs), len(sd), len({r['day'] for r in rs}), wm(rs), lo, hi, dlo, dhi, sum(r['flow'] * r['sp'] for r in rs) / sum(r['flow'] for r in rs)))
show('ALL', rows)
for s in ('buy', 'sell'): show('taker %s' % s, [r for r in rows if (r['buy'] == (s == 'buy'))])
for h in ['<6h', '6-12h', '12-24h']: show('hours %s' % h, [r for r in rows if r['h'] == h])
for c in ['LD', 'SD', 'MC', 'SI', 'LI']: show('class %s' % c, [r for r in rows if r['cls'] == c])
for d in sorted({r['day'] for r in rows}): show('date %s' % d, [r for r in rows if r['day'] == d])
show('ex-LI buckets', [r for r in rows if r['cls'] != 'LI'])
print('--- by date x taker side')
for d in sorted({r['day'] for r in rows}):
    for s in (True, False): show('%s %s' % (d, 'buy' if s else 'sell'), [r for r in rows if r['day'] == d and r['buy'] == s])
# ---- exploratory cuts (printed for completeness; 12 cuts, so any single positive cell is NOT evidence: Bonferroni-ish 0.4% tails)
print('--- exploratory: spread at t, flow concentration, price zone')
show('spread <10c', [r for r in rows if r['sp'] < 10]); show('spread 10-20c', [r for r in rows if 10 <= r['sp'] < 20]); show('spread >=20c', [r for r in rows if r['sp'] >= 20])
top = {'KXAAAGASCDDE', 'KXAAAGASCDNV', 'KXAAAGASCDSC'}
show('3 flow-heavy states', [r for r in rows if r['st'] in top]); show('other 42 states', [r for r in rows if r['st'] not in top])
show('trade price <=10c or >=90c', [r for r in rows if r['p'] <= 0.10 or r['p'] >= 0.90]); show('trade price 10-90c', [r for r in rows if 0.10 < r['p'] < 0.90])
for lo, hi in [(19, 24), (12, 19)]:
    pass
