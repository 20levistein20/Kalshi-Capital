"""PASSTHROUGH-411 (researcher, 2026-12-25): do the 45 KXAAAGASCD<state> daily-change books price the second day of a
price-cycle restoration (Edgeworth cycle) correctly at the open?  Read-only on data/.  Run: python3 -I research/notes/passthrough-20261225-f-cycle-persist.py

Pre-declared (before any number printed):
  TRIGGER  state s, day t-1 print >= +3.0c (cents/gal, data/meta/settle_values.json) AND day t-2 print <= +0.5c
           ("first restoration day").  Outcome: event s,t bucket (LI = change >= +1.5c).
  OPEN     the first recorded frame of event (s,t) (the books open 13:00Z the day before t).
  Edge     buy YES LI at the recorded ask in the OPEN frame, hold to settlement; net = y - ask - ceil(7*ask*(1-ask)*C)/C/100 (C = displayed ask size or 100).
  Unit     one calendar date = one cluster (the wave moves 10 states at once).
Controls: (a) second-restoration-day trigger (prev >= +3.0 and prev-prev >= +3.0) -> the same LI buy;  (b) all other state-days.
"""
import sys, json, re, math, collections, pickle, time, statistics as st
sys.path.insert(0, '/home/claude/kalshi-capital')
from engine import panel
D = 'data'
sv = json.load(open(D + '/meta/settle_values.json'))
chg = {}
for k, v in sv.items():
    m = re.match(r'K:(KXAAAGASCD[A-Z]{2})-(\d\d)([A-Z]{3})(\d\d)$', k)
    if m: chg[(m.group(1), int(m.group(4)))] = v['v']          # day-of-month key (all Dec 2026)
out = panel.outcomes(D)
res = {}
for i, v in out.items():
    m = re.match(r'K:(KXAAAGASCD[A-Z]{2})-26DEC(\d\d)-(\w+)$', i)
    if m: res[(m.group(1), int(m.group(2)), m.group(3))] = v[0]
quotes = collections.defaultdict(dict)   # (s,day) -> ts -> {bucket: (yb,ya,ybs,yas)}
for f in panel.frames(D):
    if not f.get('ok', True): continue
    for m in f['markets']:
        if m['series'].startswith('KXAAAGASCD'):
            mm = re.match(r'K:(KXAAAGASCD[A-Z]{2})-26DEC(\d\d)-(\w+)$', m['id'])
            quotes[(mm.group(1), int(mm.group(2)))].setdefault(f['ts'], {})[mm.group(3)] = (m.get('yb'), m.get('ya'), m.get('ybs'), m.get('yas'))
def fee(p, c):
    c = max(1, int(round(c)))
    return math.ceil(7 * c * p * (1 - p) - 1e-9) / 100.0 / c
states = sorted({s for s, _ in chg})
days = sorted({d for _, d in chg})
print('states', len(states), 'days', days)
# ---------- 1. transition table: prev-day change class -> today's bucket
def cls(x):
    return 'LD' if x <= -1.5 else 'SD' if x <= -0.5 else 'MC' if x < 0.5 else 'SI' if x < 1.5 else 'LI'
def big(x): return 'J>=3' if x >= 3 else 'other'
tab = collections.defaultdict(collections.Counter)
for s in states:
    for d in days:
        if (s, d - 1) in chg and (s, d) in chg:
            tab[big(chg[(s, d - 1)])][cls(chg[(s, d)])] += 1
print('\n1. today bucket given yesterday >= +3.0c vs other (all states, days 21-25)')
for k, c in tab.items(): print(' ', k, dict(c), 'n', sum(c.values()))
# ---------- 2. trigger events
trig1, trig2, rest = [], [], []
for s in states:
    for d in days:
        if (s, d) not in chg or (s, d - 1) not in chg: continue
        prev = chg[(s, d - 1)]
        if prev >= 3.0:
            pp = chg.get((s, d - 2))
            if pp is None: rest.append((s, d)); continue            # day-before unknown (12-20 events): excluded from both
            (trig1 if pp <= 0.5 else trig2 if pp >= 3.0 else rest).append((s, d))
        else: rest.append((s, d))
print('\n2. triggers: first-restoration-day (prev>=3, prevprev<=0.5):', len(trig1), '| second (prev>=3, prevprev>=3):', len(trig2))
def open_frame(s, d):
    q = quotes.get((s, d))
    if not q: return None
    t = min(q); return t, q[t]
def stats(lst, bucket, side, label):
    rows = []
    for s, d in lst:
        of = open_frame(s, d)
        if of is None or bucket not in of[1]: continue
        t, q = of; yb, ya, ybs, yas = q[bucket]; y = res.get((s, d and s, d, bucket), None) if False else res.get((s, d, bucket))
        if y is None: continue
        if side == 'YES' and ya is not None:
            rows.append((d, s, ya, yas, y - ya - fee(ya, yas or 100), y))
        if side == 'NO' and yb is not None:
            p = 1 - yb; rows.append((d, s, p, ybs, (1 - y) - p - fee(p, ybs or 100), 1 - y))
    print(f'  {label}: n {len(rows)} dates {sorted({r[0] for r in rows})} mean px {st.mean(r[2] for r in rows):.3f} hit {st.mean(r[5] for r in rows):.2f} net/contract {100*st.mean(r[4] for r in rows):+.1f}c  displayed size sum {sum((r[3] or 0) for r in rows):.0f}')
    return rows
print('\n3. OPEN-frame trades on the triggers (day = day-of-month of the event):')
r1 = stats(trig1, 'LI', 'YES', 'first-restoration trigger, buy LI YES at ask')
for r in sorted(r1): print('     ', r[0], r[1][-2:], 'ask', r[2], 'size', r[3], 'chg_t', chg[(r[1], r[0])], 'net', round(100 * r[4], 1))
r2 = stats(trig2, 'LI', 'NO', 'second-restoration trigger, buy LI NO at 1-bid (LI bid exists only)')
r2b = stats(trig2, 'LI', 'YES', 'second-restoration trigger, buy LI YES at ask')
for r in sorted(r2): print('     ', r[0], r[1][-2:], 'noPx', round(r[2], 2), 'chg_t', chg[(r[1], r[0])], 'net', round(100 * r[4], 1))
print('\n4. same LI-YES-at-open buy on all non-trigger state-days (control), by date:')
by = collections.defaultdict(list)
for s, d in rest:
    of = open_frame(s, d)
    if of and 'LI' in of[1] and of[1]['LI'][1] is not None and (s, d, 'LI') in res:
        ya, yas = of[1]['LI'][1], of[1]['LI'][3]
        by[d].append(res[(s, d, 'LI')] - ya - fee(ya, yas or 100))
for d in sorted(by): print('  day', d, 'n', len(by[d]), 'mean net', round(100 * st.mean(by[d]), 1), 'c  hit', sum(1 for x in by[d] if x > 0), '/', len(by[d]))
# ---------- 5. what the market quoted for LI at open on the first-restoration trigger days vs a flat rule
print('\n5. LI quotes (bid/ask, sizes) at the first 3 frames, first-restoration triggers:')
for s, d in sorted(trig1, key=lambda x: x[0]):
    q = quotes[(s, d)]
    ts = sorted(q)[:3]
    print('  ', d, s[-2:], 'chg_t %+.2f' % chg[(s, d)], ' '.join(time.strftime('%H:%M', time.gmtime(t)) + ' ' + str(q[t].get('LI')) for t in ts))
