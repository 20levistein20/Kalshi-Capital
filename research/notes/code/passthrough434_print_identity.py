"""PASSTHROUGH-434 step 7: do the terminal ladders that name the same date settle on the SAME number?
Compares the settlement print (panel.prints, the venue's own value per event) of D vs W vs M (gas) and D vs W vs MON (diesel) on every
date they share, and the printed precision / quantisation of each. Read-only. python3 -I research/notes/code/passthrough434_print_identity.py"""
import sys, re, datetime, collections
sys.path.insert(0, '.')
from engine import panel
D = 'data'; UTC = datetime.UTC
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def edate(ev):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', ev); return datetime.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))
pr = panel.prints(D)
by = collections.defaultdict(dict)
for k, v in pr.items(): by[v['series']][edate(k)] = v
def cmp(a, b):
    sh = sorted(set(by[a]) & set(by[b]))
    diff = [(d, by[a][d]['v'], by[b][d]['v']) for d in sh if abs(by[a][d]['v'] - by[b][d]['v']) > 1e-9]
    tsdiff = [(by[b][d]['ts'] - by[a][d]['ts']) / 60 for d in sh]
    print(f'{a} vs {b}: shared dates {len(sh)} ({sh[0] if sh else None} .. {sh[-1] if sh else None}); differing prints {len(diff)} {diff[:3]}; settle-time gap b-a min/median/max (min) '
          + (f'{min(tsdiff):.0f}/{sorted(tsdiff)[len(tsdiff)//2]:.0f}/{max(tsdiff):.0f}' if tsdiff else '-'))
for a, b in (('KXAAAGASD', 'KXAAAGASW'), ('KXAAAGASD', 'KXAAAGASM'), ('KXAAAGASW', 'KXAAAGASM'), ('KXDIESELD', 'KXDIESELW'), ('KXDIESELD', 'KXDIESELMON'), ('KXDIESELW', 'KXDIESELMON')):
    cmp(a, b)
for s in ('KXAAAGASD', 'KXDIESELD'):
    vs = [v['v'] for v in by[s].values()]
    dec = collections.Counter(len(repr(round(x, 6)).split('.')[1]) if '.' in repr(round(x, 6)) else 0 for x in vs)
    print(s, 'prints', len(vs), 'decimals histogram', dict(dec), 'first', min(by[s]), 'last', max(by[s]))
