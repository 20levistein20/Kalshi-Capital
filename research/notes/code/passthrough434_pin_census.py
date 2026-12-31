"""PASSTHROUGH-434 step 1: for every settled path contract (MAXM, MINM, MAX, MIN, MAXY, MINY) in history + recorded
outcomes, when did the published daily AAA prints pin it, and when did the venue settle it?
Read-only. python3 -I research/notes/code/passthrough434_pin_census.py"""
import sys, datetime, collections
sys.path.insert(0, '.')
from engine import panel
D = 'data'
UTC = datetime.UTC
def T(t): return datetime.datetime.fromtimestamp(t, UTC).strftime('%m-%d %H:%MZ')
pr = panel.prints(D)
oc = panel.outcomes(D)
hm = panel.history_markets(D)
# daily prints: date -> (value, settle_ts)
def daily(series):
    out = {}
    for k, v in pr.items():
        if v['series'] == series:
            day = datetime.datetime.fromtimestamp(v['close'], UTC).date() + datetime.timedelta(days=0)
            out[k] = (v['v'], v['ts'], v['close'])
    return out
gas = daily('KXAAAGASD'); dsl = daily('KXDIESELD')
# map by event date from ticker: KXAAAGASD-26DEC30
import re
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def edate(ev):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', ev)
    return datetime.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))
G = {edate(k): v for k, v in gas.items()}
Dz = {edate(k): v for k, v in dsl.items()}
print('gas daily prints', len(G), min(G), max(G), '| diesel', len(Dz), min(Dz), max(Dz))
rows = []
allm = {}
for k, v in hm.items():
    allm[k] = v['m']
# recorded markets too
for fr in panel.frames(D):
    for m in fr['markets']:
        if m['series'] in ('KXAAAGASMAXM', 'KXAAAGASMINM', 'KXAAAGASMAX', 'KXAAAGASMIN', 'KXDIESELMAXY', 'KXDIESELMINY'):
            allm.setdefault(m['id'], m)
cnt = collections.Counter()
for k, m in sorted(allm.items()):
    s = m['series']
    if s not in ('KXAAAGASMAXM', 'KXAAAGASMINM', 'KXAAAGASMAX', 'KXAAAGASMIN', 'KXDIESELMAXY', 'KXDIESELMINY'): continue
    cnt[s] += 1
    if k not in oc: continue
    res, sts = oc[k] if isinstance(oc[k], (list, tuple)) else (oc[k].get('res'), oc[k].get('ts'))
    rows.append((s, k, res, sts, m['close']))
print(cnt)
by = collections.defaultdict(list)
for r in rows: by[(r[0], r[1].split(':')[1].split('-')[1])].append(r)
for key in sorted(by):
    rs = by[key]
    print(key, len(rs), 'close', T(rs[0][4]), 'settle ts', sorted(set(T(r[3]) for r in rs))[:3], 'yes', sum(1 for r in rs if r[2] == 1))

print('\n== pinned-YES early settles: first print crossing vs venue settle/close ==')
import math
def first_pin(s, strike, kind, start, series_prints):
    for d in sorted(series_prints):
        if d < start: continue
        v = series_prints[d][0]
        if (kind == 'min' and v < strike) or (kind == 'max' and v > strike):
            return d, series_prints[d]
for s, k, res, sts, close in rows:
    if res != 1 or s not in ('KXAAAGASMINM', 'KXAAAGASMAXM'): continue
    m = allm[k]
    st = m['strike']; kind = 'min' if s.endswith('MINM') else 'max'
    strike = st['cap'] if kind == 'min' else st['floor']
    ev = m['event']
    d0 = edate(ev)
    start = d0.replace(day=1)
    fp = first_pin(s, strike, kind, start, G)
    if fp:
        d, (v, pts, pc) = fp
        print(s, k.split(':')[1], 'strike', strike, 'first pinning print', d, v, 'print settle ts', T(pts), '| market settle', T(sts), 'close', T(close), 'lag min', round((sts - pts) / 60))
