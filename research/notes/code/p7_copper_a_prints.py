"""P7 copper artefact check, part (a): public perp prints (engine/panel.perp_prints) per minute, 02:30-03:35Z,
copper only, then the first-impulse detail 02:40-02:50. Volume = sum of print sizes (contracts) and notional px*n."""
import sys, datetime as dt, collections
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel
D = Path('data')
def U(s): return int(dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone.utc).timestamp())
def Z(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%H:%M:%S')
s, e = U('2026-12-31 00:00'), U('2026-12-31 06:00')
pr = panel.perp_prints(D, s, e, ['KXCOPPERPERP'])
print('copper prints 00:00-06:00Z:', len(pr))
bym = collections.OrderedDict()
for p in pr:
    m = int(p['ts'] // 60) * 60
    b = bym.setdefault(m, dict(n=0, vol=0.0, first=p['px'], last=p['px'], lo=p['px'], hi=p['px'], buy=0.0, sell=0.0))
    b['n'] += 1; b['vol'] += p['n']; b['last'] = p['px']; b['lo'] = min(b['lo'], p['px']); b['hi'] = max(b['hi'], p['px'])
    if p['side'] == 'buy': b['buy'] += p['n']
    elif p['side'] == 'sell': b['sell'] += p['n']
# baseline: median per-minute volume and print count over 00:00-02:30
base = [b for m, b in bym.items() if m < U('2026-12-31 02:30')]
import statistics as st
print('baseline 00:00-02:30: minutes with prints', len(base), 'median prints/min', st.median(b['n'] for b in base),
      'median vol/min', round(st.median(b['vol'] for b in base), 2), 'mean vol/min', round(st.mean(b['vol'] for b in base), 2))
print('minute  nprints vol  buy sell  open  hi  lo  close')
for m, b in bym.items():
    if U('2026-12-31 02:36') <= m <= U('2026-12-31 03:35'):
        print(Z(m)[:5], b['n'], round(b['vol'], 2), round(b['buy'], 2), round(b['sell'], 2), b['first'], b['hi'], b['lo'], b['last'])
# hour sums
def rng(a, b):
    xs = [p for p in pr if U(a) <= p['ts'] < U(b)]
    return len(xs), sum(p['n'] for p in xs), sum(p['n'] * p['px'] for p in xs)
for a, b in [('2026-12-31 02:30', '2026-12-31 03:30'), ('2026-12-31 01:30', '2026-12-31 02:30'), ('2026-12-31 02:41', '2026-12-31 02:49')]:
    print('window', a[-5:], b[-5:], 'prints, contracts, notional:', rng(a, b)[0], round(rng(a, b)[1], 2), round(rng(a, b)[2], 2))
# largest single prints
big = sorted((p for p in pr if U('2026-12-31 02:30') <= p['ts'] < U('2026-12-31 03:35')), key=lambda p: -p['n'])[:8]
print('largest prints in window:'); [print(Z(p['ts']), p['px'], p['n'], p['side']) for p in big]
# first print >= 5.60 and the sequence price path of prints 02:42-02:48 by 10s
print('print price path, 10 s medians 02:42-02:48')
buck = collections.OrderedDict()
for p in pr:
    if U('2026-12-31 02:42') <= p['ts'] < U('2026-12-31 02:48'):
        buck.setdefault(int(p['ts'] // 10) * 10, []).append(p)
for k, v in buck.items():
    print(Z(k), len(v), round(sum(x['n'] for x in v), 2), round(st.median(x['px'] for x in v), 4), min(x['px'] for x in v), max(x['px'] for x in v))
