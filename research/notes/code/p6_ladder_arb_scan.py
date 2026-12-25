#!/usr/bin/env python3
"""P6 measurement: rule-certain violations between metals "above K" ladders and path markets that settle on the
SAME Pyth print (no model, no forecast).  Reads data/snaps only.  Run: python3 -I this.py [--min-net-c 0.5]
Structure scanned (each leg a taker buy at the recorded ask, fee 0.07*p*(1-p) per contract on each leg):
  MONO : same und, same close, strikes L<H, both "above": buy YES_L + buy NO_H pays >= 1 whatever the print.
  HIGH : path max market HIGHM(K) is >= MON/DIRY(above K') for K'>=K: buy YES_HIGHM(K) + NO_above(K') pays >= 1.
  LOW  : path min LOWM(K) YES (any close below K) covers final<K: buy YES_LOWM(K) + YES_above(K') with K'<=K pays >= 1.
Gross edge = 1 - cost; net = gross - fees.  Counted only where both asks are present and sizes >= 1."""
import glob, gzip, json, os, sys, collections
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')
MIN_NET = float(sys.argv[sys.argv.index('--min-net-c') + 1]) / 100 if '--min-net-c' in sys.argv else 0.0
fee = lambda p: 0.07 * p * (1 - p)
def K(m):
    s = m.get('strike') or {}
    return s.get('floor') if s.get('type') == 'greater' else None
rows = []; frames = 0; nframes_with_pair = collections.Counter()
for f in sorted(glob.glob(os.path.join(R, 'data/snaps/*/*.json.gz'))):
    try: d = json.load(gzip.open(f, 'rt'))
    except Exception: continue
    if not d.get('ok'): continue
    frames += 1
    ms = [m for m in d['markets'] if (m.get('und') in ('GOLD', 'SILVER', 'PLATINUM', 'PALLADIUM')) and m.get('status') == 'active']
    above = collections.defaultdict(list)
    for m in ms:
        k = K(m)
        if k is not None and m.get('series', '').endswith(('MON', 'DIRY', 'D', 'W')):
            above[(m['und'], m['close'])].append((k, m))
    def ya(m): return m.get('ya') if m.get('ya') and (m.get('yas') or 0) >= 1 else None
    def na(m): return m.get('na') if m.get('na') and (m.get('ybs') or 0) >= 1 else None   # frames carry no nas: NO-ask size = YES-bid size
    for key, lst in above.items():
        lst.sort(key=lambda x: x[0])
        for i, (kl, ml) in enumerate(lst):
            for kh, mh in lst[i + 1:]:
                a, b = ya(ml), na(mh)
                if a is None or b is None: continue
                net = 1 - a - b - fee(a) - fee(b)
                if net > MIN_NET: rows.append(('MONO', d['ts'], ml['id'], mh['id'], a, b, net, min(ml['yas'], mh['ybs'])))
    for m in ms:
        s = m.get('series', '')
        if s.endswith('HIGHM') or s.endswith('LOWM'):
            k = K(m) if K(m) is not None else (m.get('strike') or {}).get('cap') if False else None
            st = m.get('strike') or {}; kk = st.get('floor') if st.get('floor') is not None else st.get('cap')
            if kk is None: continue
            for (und, close), lst in above.items():
                if und != m['und'] or close > m['close']: continue
                for k2, m2 in lst:
                    if s.endswith('HIGHM') and k2 >= kk:
                        a, b = ya(m), na(m2)
                        if a is not None and b is not None:
                            net = 1 - a - b - fee(a) - fee(b)
                            if net > MIN_NET: rows.append(('HIGH', d['ts'], m['id'], m2['id'], a, b, net, min(m['yas'], m2['ybs'])))
                    if s.endswith('LOWM') and k2 <= kk:
                        a, b = ya(m), ya(m2)
                        if a is not None and b is not None:
                            net = 1 - a - b - fee(a) - fee(b)
                            if net > MIN_NET: rows.append(('LOW', d['ts'], m['id'], m2['id'], a, b, net, min(m['yas'], m2['yas'])))
print(f'frames read {frames}; violations with net > {MIN_NET*100:.2f}c per pair (net of both taker fees): {len(rows)}')
by = collections.Counter(r[0] for r in rows); print(dict(by))
for r in rows[:40]: print(r[0], r[1], r[2], r[3], 'a=%.2f b=%.2f net=%.1fc size=%s' % (r[4], r[5], r[6] * 100, r[7]))
