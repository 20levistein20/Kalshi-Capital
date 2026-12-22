#!/usr/bin/env python3
"""CROSSTENOR-611 section A: which commodity series have a BRACKET (range) structure, which have a
threshold ladder on the same underlying and same print, and how many recorded frames hold both.
Read-only on data/snaps (121+ frames, 30-minute cadence). Run: python3 -I research/notes/crosstenor-611-census.py
"""
import gzip, json, glob, re, os
from collections import defaultdict, Counter
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
FR = sorted(glob.glob(ROOT + '/data/snaps/*/*.json.gz'))
frames = [json.load(gzip.open(f)) for f in FR]
ts = lambda d: datetime.fromtimestamp(d['ts'], timezone.utc).strftime('%Y-%m-%d %H:%MZ')
print('frames', len(frames), ts(frames[0]), '->', ts(frames[-1]))

# A1: strike type per series (commodity + economics categories as recorded)
types = defaultdict(Counter); mxs = defaultdict(Counter)
for d in frames:
    for m in d['markets']:
        types[m['series']][(m.get('strike') or {}).get('type')] += 1
        mxs[m['series']][m.get('mx')] += 1
print('\nA1. series by strike type (market-frames); series with a non-threshold structure:')
thr = {'greater', 'less', 'greater_or_equal'}
for s in sorted(types):
    if s.startswith('KXAAAGASCD') and s not in ('KXAAAGASCDTX',):
        continue
    t = types[s]
    kinds = ','.join(f'{k}:{v}' for k, v in t.items())
    flag = '' if set(t) <= thr else '  <-- not a pure threshold ladder'
    print(f'  {s:22s} {kinds:28s} mx={dict(mxs[s])}{flag}')
n_st = len([s for s in types if s.startswith('KXAAAGASCD')])
print(f'  (KXAAAGASCD<state> collapsed above to TX; {n_st} state series in total, all strike=None, mx=1)')

print('\nA2. series with strike.type == between (a true range bracket):', sorted(s for s in types if 'between' in types[s]))
print('    series with mx==1 (exclusive set) :', sorted(s for s in mxs if 1 in mxs[s] and not s.startswith('KXAAAGASCD')) + [f'KXAAAGASCD* ({n_st} states)'])

# A3: for the one bracket series (KXWTIW) and its candidate same-print threshold ladder (KXWTI daily):
# list events, dates, close, and per-frame presence
def day(e):  # K:KXWTI-26DEC2218 -> 26DEC22
    m = re.match(r'K:KXWTIW?-(\d\dDEC\d\d)', e)
    return m.group(1) if m else None
ev_frames = defaultdict(set); ev_close = {}
for i, d in enumerate(frames):
    for m in d['markets']:
        if m['series'] in ('KXWTIW', 'KXWTI'):
            ev_frames[m['event']].add(i); ev_close[m['event']] = m['close']
print('\nA3. WTI events (bracket weekly KXWTIW vs threshold daily KXWTI) in recorded frames:')
for e in sorted(ev_frames):
    c = datetime.fromtimestamp(ev_close[e], timezone.utc).strftime('%m-%d %H:%MZ')
    print(f'  {e:26s} close {c}  frames {len(ev_frames[e])}  first {min(ev_frames[e])} last {max(ev_frames[e])}')
wk = {day(e) for e in ev_frames if e.startswith('K:KXWTIW')}
dl = {day(e) for e in ev_frames if e.startswith('K:KXWTI-')}
both = wk & dl
print('  weekly (bracket) dates:', sorted(wk), '| daily (threshold) dates:', sorted(dl), '| dates with BOTH:', sorted(both))
nboth = 0
for i, d in enumerate(frames):
    es = {m['event'] for m in d['markets'] if m['series'] in ('KXWTIW', 'KXWTI')}
    if any(('K:KXWTIW-' + x[0:0] + '') for x in []):
        pass
    wd = {day(e) for e in es if e.startswith('K:KXWTIW')}
    dd = {day(e) for e in es if e.startswith('K:KXWTI-')}
    if wd & dd:
        nboth += 1
print('  frames in which a bracket event and a threshold event for the SAME settle date are both recorded:', nboth, 'of', len(frames))

# A4: recorded legs of the bracket event per frame (completeness vs the 27-leg live event)
cnt = Counter(); ask_cnt = Counter(); bid_cnt = Counter()
for d in frames:
    ms = [m for m in d['markets'] if m['series'] == 'KXWTIW']
    cnt[len(ms)] += 1
    ask_cnt[sum(1 for m in ms if m.get('ya') is not None)] += 1
    bid_cnt[sum(1 for m in ms if m.get('yb') is not None)] += 1
print('\nA4. KXWTIW-26DEC2414 legs recorded per frame (live event has 27 legs: T69.00 below, 25 buckets B69.50..B93.50, T93.99 above)')
print('   recorded legs  -> frames :', dict(sorted(cnt.items())))
print('   legs with an ask-> frames:', dict(sorted(ask_cnt.items())))
print('   legs with a bid -> frames:', dict(sorted(bid_cnt.items())))
tick = Counter(round(m.get('tick', 0), 4) for d in frames for m in d['markets'] if m['series'] == 'KXWTIW')
print('   tick sizes seen on KXWTIW:', dict(tick))

# A5: the roster of the bracket event according to data/meta/rules.json (every market the engine ever discovered)
rules = json.load(open(ROOT + '/data/meta/rules.json'))
ids = sorted(k for k in rules if k.startswith('K:KXWTIW-26DEC2414-'))
print('\nA5. KXWTIW-26DEC2414 roster in data/meta/rules.json:', len(ids), 'markets;', 'buckets', sum(1 for k in ids if '-B' in k), '| tails', [k.split('-')[-1] for k in ids if '-T' in k])
for k in ids:
    if k.endswith('T69.00') or k.endswith('T93.99') or k.endswith('B81.50'):
        print('   ', k, '->', rules[k][:170])
print('   recorded in data/snaps at any frame:', sorted({m['id'].split('-')[-1] for d in frames for m in d['markets'] if m['series'] == 'KXWTIW'}))
ef = json.load(open(ROOT + '/data/cache/event_flags.json'))['v']
print('   event_flags mx for KXWTIW-26DEC2414:', ef.get('KXWTIW-26DEC2414'), '| KXWTI daily events listed there:', sorted(k for k in ef if k.startswith('KXWTI-')))
