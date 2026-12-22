"""P8 research: implication (dominance) bundles between KXHORMUZWEEKLY (seven-day total T) and KXHORMUZPEAK (highest
single-day count P) of the same Mon-Sun week, on every recorded frame. Read-only on data/, no network.
Run: python3 -I research/notes/p8-hormuz-implication-2026-12-22.py   (after `bash scripts/sync_data.sh`)

PRE-REGISTRATION (written before the first number was printed):
 Counts are non-negative integers, so P <= T <= 7P. Riskless two-leg bundles (payoff >= 1 per contract in every state):
  A  same K in both ladders: P>K implies T>K.   Buy WEEKLY>K YES at ya, buy PEAK>K NO at 1 - yb(PEAK).  gross = yb_P(K) - ya_W(K)
  B  T>K implies P>J with J = ceil((K+1)/7) - 1 (J must be a PEAK rung).  Buy PEAK>J YES at ya, buy WEEKLY>K NO at 1 - yb_W(K).
     gross = yb_W(K) - ya_P(J)
 Fee per taker leg: ceil(0.07*C*p*(1-p) to the cent) (fee flag ['k', 1.0, 0]); lots C = min(500, floor(min(displayed
 sizes of both legs)/2)) (the broker fills at most 50% of a displayed level). Net = C*gross - fee1 - fee2.
 Bar (copied from the desk's earlier identity scans): net positive at 10+ lots, in 3+ clusters (cluster = distinct
 event x frame), on 2+ events. Anything short of that is a null. Frames hold YES-side sizes only; NO sizes are derived
 (NO ask size = ybs, NO bid size = yas). Quotes of the two legs come from one recorded frame but the recorder fetches
 books over about 91-121 s, so a single-frame hit may be a timing artefact: it is counted, not trusted.
"""
import glob, gzip, json, math, re, time, collections

def fee(C, p):
    return math.ceil(round(0.07 * C * p * (1 - p) * 100, 9)) / 100

def tt(t):
    return time.strftime('%m-%d %H:%M:%SZ', time.gmtime(t))

frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt'))
    frames.append((d['ts'], d['markets']))
frames.sort(key=lambda x: x[0])
print('frames', len(frames), tt(frames[0][0]), '->', tt(frames[-1][0]))

stats = collections.Counter()
hits = []          # all gross-positive bundles
net_pos = []       # net-positive after fees with C >= 1
anomalies = []
paired_events = set()
ev_re = re.compile(r'^K:KXHORMUZ(WEEKLY|PEAK)-(.+)$')

for ts, ms in frames:
    by = {'WEEKLY': collections.defaultdict(dict), 'PEAK': collections.defaultdict(dict)}
    for m in ms:
        mo = ev_re.match(m.get('event', ''))
        if not mo or not m.get('strike') or m['strike'].get('floor') is None:
            continue
        by[mo.group(1)][mo.group(2)][m['strike']['floor']] = m
    for date in set(by['WEEKLY']) & set(by['PEAK']):
        W, P = by['WEEKLY'][date], by['PEAK'][date]
        paired_events.add(date)
        stats['frame_event_pairs'] += 1
        for k in list(W) + list(P):
            for m in ((W.get(k)), (P.get(k))):
                if m and m.get('yb') is not None and m.get('ya') is not None and m['ya'] < m['yb']:
                    anomalies.append((tt(ts), m['id'], m['yb'], m['ya']))
        # bundle A
        for K in sorted(set(W) & set(P)):
            w, p = W[K], P[K]
            if w.get('ya') is None or p.get('yb') is None:
                continue
            stats['A_tested'] += 1
            gross = p['yb'] - w['ya']
            legs = [(w['ya'], w.get('yas') or 0.0), (1 - p['yb'], p.get('ybs') or 0.0)]
            tag = 'A'
            cand = (ts, date, tag, K, K, w['id'], p['id'], legs, gross)
            if gross > 1e-9:
                stats['A_gross_pos'] += 1; hits.append(cand)
        # bundle B
        for K in sorted(W):
            J = math.ceil((K + 1) / 7) - 1
            if J not in P:
                continue
            w, p = W[K], P[J]
            if w.get('yb') is None or p.get('ya') is None:
                continue
            stats['B_tested'] += 1
            gross = w['yb'] - p['ya']
            legs = [(p['ya'], p.get('yas') or 0.0), (1 - w['yb'], w.get('ybs') or 0.0)]
            cand = (ts, date, 'B', K, J, p['id'], w['id'], legs, gross)
            if gross > 1e-9:
                stats['B_gross_pos'] += 1; hits.append(cand)

def evaluate(c):
    ts, date, tag, K, J, id1, id2, legs, gross = c
    C = min(500, int(min(legs[0][1], legs[1][1]) // 2))
    if C < 1:
        return None
    net = C * gross - fee(C, legs[0][0]) - fee(C, legs[1][0])
    return (net, C, c)

for c in hits:
    r = evaluate(c)
    if r is None:
        stats['gross_pos_but_C0'] += 1
        continue
    if r[0] > 0:
        net_pos.append(r)
        stats[c[2] + '_net_pos'] += 1

print('\npaired (frame,event) combos', stats['frame_event_pairs'], 'distinct paired weeks', sorted(paired_events))
for k in ('A_tested', 'A_gross_pos', 'A_net_pos', 'B_tested', 'B_gross_pos', 'B_net_pos', 'gross_pos_but_C0'):
    print('%-18s %d' % (k, stats[k]))
print('anomalies (ya < yb):', len(anomalies), anomalies[:5])
print('\nfirst gross-positive bundles (frame, week, bundle, K, J, leg1, leg2, [price,size] x2, gross):')
for c in sorted(hits, key=lambda c: c[0])[:20]:
    print(' ', tt(c[0]), c[1], c[2], c[3], c[4], c[5], c[6], [(round(a, 3), round(b, 1)) for a, b in c[7]], round(c[8], 3))
net_pos.sort(key=lambda r: -r[0])
print('\nnet-positive bundles after fees:', len(net_pos))
tot = sum(r[0] for r in net_pos)
cl = {(r[2][1], r[2][0]) for r in net_pos}
evs = {r[2][1] for r in net_pos}
print('total net $%.2f over %d clusters (event x frame), %d events; lots>=10: %d' % (tot, len(cl), len(evs), sum(1 for r in net_pos if r[1] >= 10)))
for r in net_pos[:10]:
    net, C, c = r
    print('  net $%.2f C=%d %s %s %s K=%s J=%s %s | %s | legs %s gross %.3f' % (net, C, tt(c[0]), c[1], c[2], c[3], c[4], c[5], c[6], [(round(a, 3), round(b, 1)) for a, b in c[7]], c[8]))
passbar = len({(r[2][1], r[2][0]) for r in net_pos if r[1] >= 10}) >= 3 and len({r[2][1] for r in net_pos if r[1] >= 10}) >= 2
print('\nPASS BAR (>=10 lots, >=3 clusters, >=2 events):', 'MET' if passbar else 'NOT MET')
