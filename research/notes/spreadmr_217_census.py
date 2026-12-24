"""SPREADMR-217 step 1: census of spread / relative-value series in the synced ledger (read-only on data/).
Prints (a) series in data/snaps whose name or title marks a head-to-head / spread / crack / ratio,
(b) per-frame cross-leg coherence of the two legs of each head-to-head event (YES_A + YES_B vs 1),
(c) what data/meta/settled.json holds for those series.  Run: python3 -I research/notes/spreadmr_217_census.py
"""
import json, gzip, glob, re, collections, math, statistics as st
SNAPS = sorted(glob.glob('data/snaps/*/*.json.gz'))
PAT = re.compile(r'VS|SPREAD|CRACK|RATIO|DIFF|PREM|BASIS|OUTPERF|VERSUS', re.I)
series_seen = collections.defaultdict(set); titles = {}
legs = collections.defaultdict(dict)   # ts -> id -> quote
for f in SNAPS:
    d = json.load(gzip.open(f))
    if not d.get('ok', True):
        continue
    for m in d['markets']:
        s = m['series']; series_seen[s].add(m['event'])
        if PAT.search(s) or re.search(r'outperform|vs\.?|spread|crack', m.get('title', ''), re.I):
            titles.setdefault(s, m['title'][:110])
            legs[d['ts']][m['id']] = m
print('frames read', len(SNAPS), '; series in ledger', len(series_seen))
print('\n(a) series whose name/title marks a spread / head-to-head / ratio:')
for s, t in sorted(titles.items()):
    print(' ', s, '| events seen:', sorted(series_seen[s]), '|', t)
# settled outcomes
settled = json.load(open('data/meta/settled.json'))
print('\n(c) settled.json entries', len(settled), '; spread-type entries:',
      [k for k in settled if re.search(r'VSBRENT|VSSILVER|SPREAD|CRACK|RATIO', k)])
print('    settled series:', sorted({k.split(':')[1].split('-')[0] for k in settled}))
# (b) cross-leg coherence
def pair(a, b, label):
    rows = []
    for ts, q in sorted(legs.items()):
        if a in q and b in q:
            A, B = q[a], q[b]
            rows.append((ts, A, B))
    print(f'\n(b) {label}: {len(rows)} frames with both legs quoted')
    if not rows:
        return
    ask_sum = [A['ya'] + B['ya'] for _, A, B in rows]          # buy YES on both legs: pays 1 if no tie
    bid_sum = [A['yb'] + B['yb'] for _, A, B in rows]          # sell YES on both legs
    print('  YES-ask sum (buy both)  min/median/max %.2f %.2f %.2f ; frames < 1.00: %d' %
          (min(ask_sum), st.median(ask_sum), max(ask_sum), sum(x < 1 for x in ask_sum)))
    print('  YES-bid sum (sell both) min/median/max %.2f %.2f %.2f ; frames > 1.00: %d' %
          (min(bid_sum), st.median(bid_sum), max(bid_sum), sum(x > 1 for x in bid_sum)))
    # effective one-leg synthetic quote for leg A using both books
    effA_bid = [max(A['yb'], 1 - B['ya']) for _, A, B in rows]
    effA_ask = [min(A['ya'], 1 - B['yb']) for _, A, B in rows]
    own = [A['ya'] - A['yb'] for _, A, B in rows]
    eff = [x - y for x, y in zip(effA_ask, effA_bid)]
    print('  leg A own spread median %.3f ; synthetic (both books) median %.3f ; frames synthetic tighter: %d' %
          (st.median(own), st.median(eff), sum(e < o - 1e-9 for e, o in zip(eff, own))))
    last = rows[-1]
    print('  last frame ts', last[0], 'A', {k: last[1][k] for k in ('yb', 'ya', 'ybs', 'yas', 'vol24')},
          'B', {k: last[2][k] for k in ('yb', 'ya', 'ybs', 'yas', 'vol24')})
pair('K:KXWTIVSBRENT-26DEC31-WTI', 'K:KXWTIVSBRENT-26DEC31-BRENT', 'WTI vs Brent legs')
pair('K:KXGOLDVSSILVER-26DEC31-XAU', 'K:KXGOLDVSSILVER-26DEC31-XAG', 'Gold vs Silver legs')

# (d) fee/category map of every Kalshi series the repo cached (data/cache/kalshi_series.json): spread-type names, and which
#     commodity series are NOT in the ledger snapshots (a data gap, not a finding about the market)
km = json.load(open('data/cache/kalshi_series.json'))['v']
names = sorted(k for k in km if PAT.search(k) and km[k]['c'] in ('Commodities', 'Financials', 'Economics'))
print('\n(d) series map: %d series; names matching VS/SPREAD/CRACK/RATIO/DIFF/PREM/BASIS/OUTPERF in Commodities/Financials/Economics:' % len(km))
print('   ', names)
com = sorted(k for k, v in km.items() if v['c'] == 'Commodities')
print('    Commodities series: %d, in ledger snapshots: %d, absent from snapshots: %d' % (len(com), sum(k in series_seen for k in com), sum(k not in series_seen for k in com)))
print('    absent, product/spread-relevant:', [k for k in com if k not in series_seen and re.search(r'HOIL|GOLDVSSILVERD|WTIE|WTIEU|BRENTWEX|THRESHOLD', k)])
print('    maker-fee series among Commodities:', sorted(k for k in com if km[k]['f'] == 'quadratic_with_maker_fees'))
