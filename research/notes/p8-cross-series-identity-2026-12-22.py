"""P8 cross-series identity scan (research, read-only, stdlib only).

Question: are there executable two-leg arbitrages BETWEEN different series that settle on the same number?
The earlier crossing scan (p8-ladder-crossing-scan-2026-12-22.py) only looked WITHIN one event. Here the
groups are (underlying, close timestamp) holding two or more different series, e.g. KXAAAGASD vs KXAAAGASW
(same AAA print), KXDIESELD vs KXDIESELW, KXGOLDMON vs KXGOLDDIRY (same Pyth gold 5pm ET Dec 31).

Pre-declared rules (fixed before the first run):
  * markets: cat commodities, strike.type == 'greater', two-sided (yb and ya present, ya > yb allowed to be any),
    status not checked (the snapshot only holds open markets);
  * pair (A, B) from DIFFERENT series in one (und, close) group with floor_A <= floor_B:
    buy YES on A at ya_A and buy NO on B at 1 - yb_B. Payout is >= 1 in every state (equal floors: exactly 1 in
    every state), so cost < 1 is a riskless profit before fees;
  * fees: taker, ceil-to-cent on the order: fee = ceil(0.07 * n * p * (1-p) * 100) / 100 per leg, n = clip size
    = min(floor(0.5 * thinner displayed side), 100) (the paper broker fills at most 50% of a displayed level).
    Fee multiplier read from the market's fee field [kind, mult, maker];
  * a hit is 'net positive' only if the guaranteed payout (1 per bundle) - cost - fees > 0 at that clip;
  * frames: every recorded snapshot, in file order; independent clusters = (group, floor pair) per UTC date.
Prints counts, the largest gross gaps, and the identity-pair mid gap distribution (a measurement of how
tightly two series on one number agree). No network, no account tool, writes nothing.
"""
import gzip, json, glob, math, collections, statistics

fs = sorted(glob.glob('data/snaps/*/*.json.gz'))


def fee_leg(m, p, n):
    mult = 1.0
    f = m.get('fee')
    if isinstance(f, list) and len(f) > 1 and isinstance(f[1], (int, float)):
        mult = float(f[1])
    return math.ceil(round(0.07 * mult * n * p * (1 - p) * 100, 9)) / 100.0


groups_seen = collections.Counter()
rows = []          # every cross-series pair with a crossing (gross > 0)
ident = []         # identity pairs (equal floor): (date, group, floor, midA, midB, gross_best_dir, spreadA, spreadB)
n_pairs_checked = 0
n_ident_checked = 0

for f in fs:
    d = json.load(gzip.open(f, 'rt'))
    date = f.split('/')[-2]
    stamp = f.split('/')[-1][:4]
    g = collections.defaultdict(lambda: collections.defaultdict(list))
    for m in d['markets']:
        if m.get('cat') != 'commodities' or m.get('und') is None:
            continue
        st = m.get('strike') or {}
        if st.get('type') != 'greater' or st.get('floor') is None:
            continue
        if m.get('yb') is None or m.get('ya') is None:
            continue
        g[(m['und'], m['close'])][m['series']].append(m)
    for key, ser in g.items():
        if len(ser) < 2:
            continue
        names = sorted(ser)
        groups_seen[(key[0], key[1], tuple(names))] += 1
        for i in range(len(names)):
            for j in range(len(names)):
                if i == j:
                    continue
                for a in ser[names[i]]:
                    for b in ser[names[j]]:
                        fa, fb = a['strike']['floor'], b['strike']['floor']
                        if fa > fb + 1e-9:
                            continue
                        n_pairs_checked += 1
                        eq = abs(fa - fb) < 1e-9
                        if eq and i < j:
                            n_ident_checked += 1
                            ma = (a['yb'] + a['ya']) / 2
                            mb = (b['yb'] + b['ya']) / 2
                            ident.append((date, stamp, key[0], names[i], names[j], fa, ma, mb,
                                          a['ya'] - a['yb'], b['ya'] - b['yb']))
                        if a['ya'] <= 0 or b['yb'] <= 0:
                            continue
                        cost = a['ya'] + (1 - b['yb'])
                        if cost < 1.0 - 1e-12:
                            sz = min(a.get('yas') or 0, b.get('ybs') or 0)
                            # executable clip: the paper broker fills at most 50% of a displayed level, cap 100 lots
                            nexec = min(int(sz * 0.5), 100)
                            res = {}
                            if nexec >= 1:
                                fee = fee_leg(a, a['ya'], nexec) + fee_leg(b, 1 - b['yb'], nexec)
                                res[nexec] = round(nexec * (1 - cost) - fee, 4)
                            rows.append((date, stamp, key[0], names[i], names[j], fa, fb, a['ya'], b['yb'],
                                         round(1 - cost, 4), int(sz), res))

print('frames', len(fs), 'first', fs[0].split('snaps/')[1], 'last', fs[-1].split('snaps/')[1])
print('cross-series groups seen (und, close, series, frames):')
for k, v in sorted(groups_seen.items(), key=lambda x: (str(x[0][0]), x[0][1])):
    print('  ', k[0], k[1], k[2], v)
print('pairs checked', n_pairs_checked, 'identity (equal floor) pair-frames', n_ident_checked)
print('gross-positive pair-frames', len(rows))
net = [r for r in rows if any(v > 0 for v in r[11].values())]
print('executable (>=1 lot at 50% of the thinner displayed side) gross-positive pair-frames', len([r for r in rows if r[11]]))
print('net-positive (any clip size) pair-frames', len(net))
for r in sorted(rows, key=lambda r: -r[9])[:25]:
    print('  ', r)
print('net positive detail:')
for r in net[:40]:
    print('  ', r)

clusters = collections.defaultdict(list)
for r in net:
    clusters[(r[0], r[2], r[3], r[4], r[5], r[6])].append(r)
print('net-positive independent clusters (date, und, A, B, floorA, floorB):', len(clusters))

print('identity mid gap |midA - midB| by (und, series pair):')
by = collections.defaultdict(list)
for date, stamp, und, sa, sb, fl, ma, mb, spa, spb in ident:
    by[(und, sa, sb)].append((abs(ma - mb), spa, spb, ma, mb))
for k, v in sorted(by.items()):
    gaps = [x[0] for x in v]
    inband = [x for x in v if 0.05 <= x[3] <= 0.95 and 0.05 <= x[4] <= 0.95]
    print('  ', k, 'n', len(v), 'median gap %.4f' % statistics.median(gaps), 'max %.4f' % max(gaps),
          'in-band n', len(inband),
          ('in-band median gap %.4f, median spreads %.3f/%.3f' % (
              statistics.median([x[0] for x in inband]),
              statistics.median([x[1] for x in inband]),
              statistics.median([x[2] for x in inband]))) if inband else '')
