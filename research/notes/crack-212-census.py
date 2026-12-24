"""CRACK-212 step 1: census of every refined-product / retail-fuel event-contract series the ledger has recorded.

Run:  python3 -I research/notes/crack-212-census.py     (read only on data/; nothing is written)

Question: is there ANY event-contract ladder whose settlement series is a wholesale refined product
(RBOB, ULSD/heating oil, jet, a crack), i.e. something a product perp (KXRBOBFUTURE / KXDIESELFUTURE) can be
compared with on the same index?  Otherwise every "product ladder" is a retail (AAA), CPI or EIA contract and
the comparison with the product perp is a pass-through model, not a same-index gap.

Three measurements, all from files in data/:
  A. regex scan of the settlement-rule text of every market in data/meta/rules.json for wholesale-product words;
  B. every distinct `series` in every data/snaps frame whose title/rule/series name is product- or retail-fuel-linked:
     frames, events, rungs, two-sided share, median spread, ask size, max vol24, fee flag, rule text;
  C. the two product perps' touch depth in $ (contract_size 1 -> notional = price x size) across all frames.
"""
import glob
import gzip
import json
import re
import statistics as st
import collections

R = '/home/claude/kalshi-capital/'
frames = sorted(glob.glob(R + 'data/snaps/*/*.json.gz'))
rules = json.load(open(R + 'data/meta/rules.json'))

print('=' * 100)
print('A. wholesale-product words in the settlement rule text of every market in data/meta/rules.json')
print('   markets with a rule text:', len(rules), ' distinct series:', len({k.split(':')[1].split('-')[0] for k in rules}))
WORDS = {
    'RBOB': r'\bRBOB\b', 'ULSD': r'\bULSD\b', 'heating oil': r'heating oil', 'jet fuel': r'jet fuel|kerosene',
    'crack': r'crack spread|\bcrack\b', 'NYMEX': r'NYMEX', 'wholesale': r'wholesale', 'refin': r'refin',
    'gasoline futures': r'gasoline futures|gasoline future', 'RDIESEL/RRBOB': r'RDIESEL|RRBOB',
    'EIA spot (NY Harbor/Gulf)': r'New York Harbor|Gulf Coast',
}
for w, rx in WORDS.items():
    hits = [(k, v) for k, v in rules.items() if re.search(rx, v if isinstance(v, str) else json.dumps(v), re.I)]
    ser = sorted({k.split(':')[1].split('-')[0] for k, _ in hits})
    print('  %-28s markets %-4d series %s' % (w, len(hits), ser[:8]))

print()
print('   settlement wording of each product-linked series family (first rule text):')
FAM = ('KXAAAGASD', 'KXAAAGASW', 'KXAAAGASM', 'KXAAAGASMAX', 'KXAAAGASMIN', 'KXDIESELD', 'KXDIESELW', 'KXDIESELMON',
       'KXDIESELYE', 'KXDIESELMINY', 'KXDIESELMAXY', 'KXUSGASCPI', 'KXEIAGASINVM')
seen = set()
for k, v in rules.items():
    s = k.split(':')[1].split('-')[0]
    if s in FAM and s not in seen:
        seen.add(s)
        print('   %-14s %s' % (s, v[:230]))

print()
print('=' * 100)
print('B. every distinct series in the %d snapshot frames (%s .. %s) that is product- or retail-fuel-linked'
      % (len(frames), frames[0].split('/')[-2] + '/' + frames[0].split('/')[-1][:4], frames[-1].split('/')[-2] + '/' + frames[-1].split('/')[-1][:4]))
PROD = re.compile(r'GAS(?!.*(NAT|HH))|DIESEL|RBOB|ULSD|HEAT|JET|CRACK|REFIN|FUEL|GASOLINE', re.I)
NOT = re.compile(r'^KX(NATGAS|NGAS|TTF|HH|HDD)', re.I)
stat = collections.defaultdict(lambda: dict(frames=0, ev=set(), rungs=set(), tot=0, two=0, spr=[], asz=[], v24=0, title='', fee=None))
allseries = set()
for f in frames:
    d = json.load(gzip.open(f))
    seen_f = set()
    for m in d['markets']:
        s = m['series']
        allseries.add(s)
        if NOT.match(s) or not (PROD.search(s) or PROD.search(m.get('title', ''))):
            continue
        # keep only things that are fuel-product-linked by series name; titles like 'gas prices' are AAA
        if not re.search(r'AAAGAS|DIESEL|USGASCPI|EIAGASINV|HORMUZGASCOMBO|RBOB|ULSD|HEATING|JET', s):
            continue
        e = m['id'].split('-')[1]
        z = stat[s]
        if s not in seen_f:
            seen_f.add(s)
            z['frames'] += 1
        z['ev'].add(e)
        z['rungs'].add(m['id'])
        z['tot'] += 1
        yb, ya = m.get('yb'), m.get('ya')
        if yb and ya and ya >= yb > 0 and ya < 1:
            z['two'] += 1
            z['spr'].append((ya - yb) * 100)
            z['asz'].append(m.get('yas') or 0)
        z['v24'] = max(z['v24'], m.get('vol24') or 0)
        z['title'] = m['title'][:60]
        z['fee'] = m.get('fee')
print('   distinct series in all frames:', len(allseries))
print('   series | frames | events | rungs | rung-frames | two-sided share | median spread c | median ask size | max vol24 | fee flag')
nat = []
for s in sorted(stat):
    z = stat[s]
    row = '   %-16s %4d %4d %4d %6d   %5.2f   %5s   %8s  %8d  %s' % (
        s, z['frames'], len(z['ev']), len(z['rungs']), z['tot'], z['two'] / max(1, z['tot']),
        ('%.1f' % st.median(z['spr'])) if z['spr'] else '-', ('%.0f' % st.median(z['asz'])) if z['asz'] else '-', z['v24'], z['fee'])
    print(row)
print()
print('   series names in the ledger containing a wholesale-product word (RBOB, ULSD, HEAT, JET, CRACK, REFIN):',
      sorted(s for s in allseries if re.search(r'RBOB|ULSD|HEAT|JET|CRACK|REFIN|GASOLINE', s, re.I)) or 'NONE')
print('   all series in the ledger with a fuel-product word anywhere in the series name:',
      sorted(s for s in allseries if re.search(r'GAS|DIESEL|FUEL|OIL|WTI|BRENT', s) and not re.search(r'NATGAS|NGAS|HHGAS', s) and not s.startswith('KXAAAGASCD')))
print('   (state KXAAAGASCD<ST> daily-change books are 45 series; summarised below)')
cd = [s for s in stat if s.startswith('KXAAAGASCD')]
print('   KXAAAGASCD*: %d series, max vol24 %d, median of the two-sided medians spread %.1f c'
      % (len(cd), max(stat[s]['v24'] for s in cd), st.median([st.median(stat[s]['spr']) for s in cd if stat[s]['spr']])))

print()
print('=' * 100)
print('C. touch depth of the two product perps and the two crude perps across all %d frames (notional $ = price x size, contract_size 1)' % len(frames))
dep = collections.defaultdict(lambda: collections.defaultdict(list))
for f in frames:
    d = json.load(gzip.open(f))
    for k in ('KXRBOBFUTURE', 'KXDIESELFUTURE', 'KXWTIFUTURE', 'KXBRENTFUTURE'):
        p = d['perps'].get('P:' + k)
        if not p or not p.get('open') or not p.get('bid') or not p.get('ask'):
            continue
        mid = (p['bid'] + p['ask']) / 2
        cs = p['cs']
        # WTI/Brent price is quoted as a contract value with cs 0.01 ($/bbl = price / 0.01); notional per contract = price
        dep[k]['spr_bps'].append((p['ask'] - p['bid']) / mid * 1e4)
        dep[k]['ask_usd'].append(p['as'] * p['ask'])
        dep[k]['bid_usd'].append(p['bs'] * p['bid'])
        dep[k]['oi_usd'].append(p['oi'] * mid)
for k, v in dep.items():
    q = lambda a, pct: sorted(a)[int(pct * (len(a) - 1))]
    print('   %-15s n=%d  spread bps median %.1f p90 %.1f | ask size $ median %.0f p10 %.0f | bid size $ median %.0f p10 %.0f | OI $ median %.0f'
          % (k, len(v['spr_bps']), st.median(v['spr_bps']), q(v['spr_bps'], .9), st.median(v['ask_usd']), q(v['ask_usd'], .1),
             st.median(v['bid_usd']), q(v['bid_usd'], .1), st.median(v['oi_usd'])))
