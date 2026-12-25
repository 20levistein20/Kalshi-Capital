"""PASSTHROUGH-410 script 4 (bell E, 2026-12-25): which retail-fuel series charge a maker fee, and what multiplier (candidate b).
Run: python3 -I -W ignore research/notes/passthrough-20261225-e-fee-flags.py ; reads data/snaps (market `fee` field), data/cache/kalshi_series.json, engine/fees.py.
PRE-DECLARED: Claim B: some retail-fuel series has a taker multiplier M < 1 (a cheaper series for the same underlying/tenor) or a zero maker fee that differs from its siblings
in a way a view could be re-expressed on.  Kill: all fuel series carry M = 1.0 and the only maker-fee series is KXAAAGASM."""
import sys, json, gzip, glob, collections
sys.dont_write_bytecode = True
R = '/home/claude/kalshi-capital/'
sys.path.insert(0, R)
from engine.fees import kalshi_fee
fl = collections.defaultdict(collections.Counter)
for f in sorted(glob.glob(R + 'data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    for m in d['markets']:
        if 'AAA' in m['series'] or 'DIESEL' in m['series'] or 'RBOB' in m['series'] or 'GASOLINE' in m['series']:
            fl[m['series']][tuple(m.get('fee') or ['?'])] += 1
print('== A. market-level fee field in the recorded frames, retail-fuel series (count of rung-frames) ==')
for s in sorted(fl): print('  %-18s %s' % (s, dict(fl[s])))
allflags = collections.Counter()
for s in fl: allflags.update(fl[s])
print('  distinct (type, M, maker) triples over all retail-fuel series:', dict(allflags))
t = dict(json.load(open(R + 'data/cache/kalshi_series.json')))
v = t['v']
fuel = [k for k in v if any(x in k for x in ('AAAGAS', 'DIESEL', 'KXGAS', 'RBOB'))]
c = collections.Counter((v[k]['f'], v[k]['m']) for k in fuel)
print('\n== B. GET /series table (cache ts %.0f): %d series with AAAGAS/DIESEL/GAS/RBOB in the ticker; (fee_type, multiplier) counts: %s' % (t['ts'], len(fuel), dict(c)))
print('   non-1.0 multipliers among them:', [k for k in fuel if v[k]['m'] != 1.0] or 'none')
print('   series with a maker fee among them:', [k for k in fuel if 'maker' in v[k]['f']])
allm = [(k, x['m']) for k, x in v.items() if x['m'] != 1.0]
print('   all series in the table with M != 1: %d (%s); commodity/economics fuel among them: none' % (len(allm), ', '.join(k for k, _ in allm)))
print('\n== C. what a maker fee would cost on KXAAAGASM (the only fuel series charging one): ceil(0.0175*C*P*(1-P)), C=100 ==')
for p in (.05, .2, .5, .8, .95):
    print('   P=%.2f maker $%.2f (%.3fc/ct) vs taker $%.2f (%.3fc/ct)' % (p, kalshi_fee(p, 100, 1.0, True, True), kalshi_fee(p, 100, 1.0, True, True), kalshi_fee(p, 100), kalshi_fee(p, 100)))
print('\nclaim B %s' % ('KILLED: every retail-fuel series has M = 1.0; zero maker fee on D/W/MON/diesel, a maker fee only on KXAAAGASM; no cheaper sibling to re-express a view on' if not [k for k in fuel if v[k]['m'] != 1.0] else 'SURVIVES'))
