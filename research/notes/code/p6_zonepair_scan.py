#!/usr/bin/env python3
"""P6 quant (bell E 2026-12-27): MON/DIRY year-end gold ZONE-PAIR scan on every recorded frame.
Pair = buy KXGOLDMON-26DEC3117 YES above K1 (ask) + buy KXGOLDDIRY-26DEC31H1700 NO above K2<=K1 (1 - yes bid).
Pays $1 unless the shared 5 PM EST Dec-31 print S lands in (K2, K1] (or the two Pyth symbols straddle it).
Zone probability is read from the MON ladder itself (mid at K2 interpolated minus mid at K1), so no vol model.
EV/ct = (1 - zoneP) - cost - taker fee (ceil(0.07*C*p*(1-p)) per leg at C=min(sizes,30)).
Outcome-free, read-only (data/snaps). Rerun: python3 -I research/notes/code/p6_zonepair_scan.py
"""
import glob, gzip, json, math, statistics, datetime as dt, collections
import sys
MAXW = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0   # zone width cap in $: narrow zone = hedged; wide zone = directional
MON, DIRY = 'KXGOLDMON-26DEC3117', 'KXGOLDDIRY-26DEC31H1700'
def fee(p, c): return math.ceil(0.07*c*p*(1-p)-1e-9)/c if c else 0
def book(mk, tag):
    o = {}
    for m in mk:
        if tag in m['event'] and m['strike'].get('type') == 'greater' and m.get('yb') is not None and m.get('ya') is not None:
            o[m['strike']['floor']] = m
    return o
def interp(mid_by_k, k):
    ks = sorted(mid_by_k)
    for a, b in zip(ks, ks[1:]):
        if a <= k <= b: return mid_by_k[a] + (mid_by_k[b]-mid_by_k[a])*(k-a)/(b-a)
    return None
rows = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f)); ts = d['ts']
    mk = d['markets']; bm, bd = book(mk, MON), book(mk, DIRY)
    if not bm or not bd: continue
    mid = {k: (m['yb']+m['ya'])/2 for k, m in bm.items() if m['ya']-m['yb'] <= 0.12}
    g = d['perps'].get('P:KXGOLDPERP'); spot = g['ref']/g['cs'] if g and g.get('ref') else None
    best = None
    for k1, m1 in bm.items():
        for k2, m2 in bd.items():
            if k2 > k1 or k1 - k2 > MAXW: continue
            ask1, ybd = m1['ya'], m2['yb']
            if not ask1 or ybd is None: continue
            no2 = 1 - ybd
            s1, s2 = m1.get('yas') or 0, m2.get('ybs') or 0
            c = int(min(s1, s2, 30))
            if c < 1: continue
            p2 = interp(mid, k2); p1 = mid.get(k1)
            if p2 is None or p1 is None: continue
            zone = max(0.0, p2 - p1)
            net = (1-zone) - (ask1+no2) - (fee(ask1, c)+fee(no2, c))
            if best is None or net > best['net']:
                best = dict(ts=ts, k1=k1, k2=k2, ask1=ask1, no2=no2, c=c, zone=zone, net=net, spot=spot, w=k1-k2)
    if best: rows.append(best)
print(f"frames with a pair: {len(rows)}")
byday = collections.defaultdict(list)
for r in rows: byday[dt.datetime.fromtimestamp(r['ts'], dt.timezone.utc).strftime('%m-%d')].append(r)
print(f"zone width cap ${MAXW:g}; best pair per frame (max over pairs: an UPPER bound on what one order gets)")
print("day  n  medNet(c)  maxNet(c)  medContracts  medWidth$  medZone%")
for day, rs in sorted(byday.items()):
    print(day, len(rs), f"{100*statistics.median(r['net'] for r in rs):+.2f}", f"{100*max(r['net'] for r in rs):+.2f}",
          statistics.median(r['c'] for r in rs), f"{statistics.median(r['w'] for r in rs):.1f}", f"{100*statistics.median(r['zone'] for r in rs):.1f}")
ok = [r for r in rows if r['net'] > 0.03 and r['c'] >= 10]
print(f"\nframes with net > +3c and >= 10 contracts on both legs: {len(ok)} of {len(rows)} ({100*len(ok)/len(rows):.0f}%); since 12-24 18:30Z: {sum(1 for r in ok if r['ts']>=1798137000)} of {sum(1 for r in rows if r['ts']>=1798137000)}")
print("\nlast 6 frames (best pair each):")
for r in rows[-6:]:
    print(dt.datetime.fromtimestamp(r['ts'], dt.timezone.utc).strftime('%m-%d %H:%MZ'), f"spot {r['spot']:.1f}" if r['spot'] else '', f"MON>{r['k1']} ask {r['ask1']:.2f} + DIRY NO>{r['k2']} {r['no2']:.2f} c={r['c']} zone {100*r['zone']:.1f}% net {100*r['net']:+.2f}c")
