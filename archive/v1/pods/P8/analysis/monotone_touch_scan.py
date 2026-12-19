"""P8 touch scan: monotone threshold ladders (2026-12-10, PM Kenji Albrecht).

Identity: inside ONE event, for 'greater' strikes K_lo < K_hi, P(X > K_lo) >= P(X > K_hi)
(for 'less' strikes the order flips). A crossed ladder is bought as YES(lower-prob side... see below)
for a guaranteed >= $1 payout:
  greater: buy YES K_lo at ya_lo + buy NO K_hi at na_hi  -> pays >= 1 in every state
  less:    buy YES K_hi at ya_hi + buy NO K_lo at na_lo  -> pays >= 1 in every state
Taker edge per set = 1 - ya - na - fee(ya) - fee(na)   (fees per engine/fees.py, lot 100).
Grouped by event + ticker subject code; only ladders whose strikes are all distinct (no multi-city ladders; P8-02 lesson). Reads data/snaps only.
Caveat: snaps carry the summary quote, not depth (`lv`), so a hit is an upper bound (CRO P8-01 rule).
Usage: python3 pods/P8/analysis/monotone_touch_scan.py
"""
import collections, glob, gzip, json, math, re


def fee(px, mult, lot=100):
    raw = 0.07 * (mult or 1.0) * lot * px * (1 - px)
    return (math.ceil(raw * 100 - 1e-9) / 100.0) / lot if raw > 0 else 0.0


files = sorted(glob.glob('data/snaps/*/*.json.gz'))
n_ev = 0; n_pairs = 0; hits = []; fam_ev = collections.Counter(); fam_hit = collections.Counter()
gross = 0
for f in files:
    d = json.load(gzip.open(f)); ts = d['ts']
    ev = collections.defaultdict(list)
    for m in d['markets']:
        st = (m.get('strike') or {}).get('type')
        if m.get('status') == 'active' and st in ('greater', 'less') and m.get('strike', {}).get('floor' if st == 'greater' else 'cap') is not None:
            # one ladder = one event AND one subject code: the alpha part of the ticker's last segment
            # (KXNBASPREAD-...-MEM5 and -SAS7 are two teams' ladders under one event, not one ladder)
            # (KXNBAPTS-...-SACKMURRAY13-20: the player is the middle segment, the strike the last)
            rest = m['id'][len(m['event']) + 1:] if m['id'].startswith(m['event'] + '-') else m['id'].rsplit('-', 1)[-1]
            sub = re.sub(r'[0-9.]+$', '', rest).rstrip('-')
            ev[(m['event'], st, sub)].append(m)
    for (e, st, sub), ms in ev.items():
        if len(ms) < 2: continue
        key = 'floor' if st == 'greater' else 'cap'
        ks = [m['strike'][key] for m in ms]
        if len(set(ks)) != len(ks): continue          # multi-city / duplicate strikes: not a ladder
        ms.sort(key=lambda m: m['strike'][key])
        n_ev += 1; fam_ev[ms[0]['series']] += 1
        for i in range(len(ms)):
            for j in range(i + 1, len(ms)):
                lo, hi = ms[i], ms[j]
                yes_leg, no_leg = (lo, hi) if st == 'greater' else (hi, lo)
                ya = yes_leg.get('ya'); na = no_leg.get('na')
                if na is None and no_leg.get('yb') is not None: na = round(1 - no_leg['yb'], 4)
                if ya is None or na is None: continue
                n_pairs += 1
                g = 1 - ya - na
                if g > 0: gross += 1
                mult = (yes_leg.get('fee') or ['k', 1.0])[1]
                net = g - fee(ya, mult) - fee(na, (no_leg.get('fee') or ['k', 1.0])[1])
                if net > 0:
                    dep = min(yes_leg.get('yas') or 0, no_leg.get('ybs') or 0)  # NO ask size = YES bid size
                    hits.append((round(net, 4), dep, ts, yes_leg['id'], no_leg['id'], round(ya, 2), round(na, 2),
                                 round((yes_leg['close'] - ts) / 3600, 1)))
                    fam_hit[ms[0]['series']] += 1
print(f'snapshots {len(files)}  ladder event-snaps {n_ev}  ordered pairs {n_pairs}')
print(f'gross crossed (1-ya-na > 0): {gross}   net of taker fees > 0: {len(hits)}')
print('ladder families (event-snaps):', fam_ev.most_common(15))
print('families with net hits:', fam_hit.most_common(15))
d50 = [h for h in hits if h[1] >= 50]
print(f'net hits with >= 50 contracts at the touch on both legs: {len(d50)}; distinct pairs {len({(h[3], h[4]) for h in d50})}')
print('net hits by hours-to-close bucket:', collections.Counter(
    '<1h' if h[7] < 1 else '<6h' if h[7] < 6 else '<24h' if h[7] < 24 else '>=24h' for h in hits))
print('top 20 (net, depth, ts, YES leg, NO leg, ya, na, h_to_close):')
for h in sorted(hits, reverse=True)[:20]: print(' ', h)
