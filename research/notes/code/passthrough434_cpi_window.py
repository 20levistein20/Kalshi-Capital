"""PASSTHROUGH-434 step 4: which window of AAA daily prints does the CPI gasoline NSA print follow? Shift the month window by s days
(s<0 earlier) and score the 7 clean month-on-month changes (May..Nov 2026; Apr/Mar lack a full March of daily prints).
This is a DESCRIPTIVE fit on 7 points with 1 free parameter, shown to see whether the structure is a window shift, not a trading claim.
python3 -I research/notes/code/passthrough434_cpi_window.py"""
import sys, re, datetime, math, statistics as st
sys.path.insert(0, '.')
from engine import panel
D = 'data'
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def edate(ev):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', ev); return datetime.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))
pr = panel.prints(D)
gas = {edate(k): v['v'] for k, v in pr.items() if v['series'] == 'KXAAAGASD'}
cpi = {edate(k): v['v'] for k, v in pr.items() if v['series'] == 'KXUSGASCPI'}
def cm(d): 
    y, m = d.year, d.month - 1
    return (y - 1, 12) if m == 0 else (y, m)
cpim = {cm(d): v for d, v in cpi.items()}
def wavg(y, m, s):
    a = datetime.date(y, m, 1) + datetime.timedelta(days=s)
    b = datetime.date(y + (m == 12), m % 12 + 1, 1) + datetime.timedelta(days=s)
    xs = []
    d = a
    while d < b:
        if d not in gas: return None
        xs.append(gas[d]); d += datetime.timedelta(days=1)
    return sum(xs) / len(xs)
months = [(2026, m) for m in range(5, 12)]
print('shift s (days) | n | corr | rmse of CPI log-change minus AAA log-change (beta 1), % | mean diff %')
best = []
for s in range(-20, 21, 2):
    cs, gs = [], []
    for ym in months:
        pm = (ym[0], ym[1] - 1)
        a, b = wavg(*pm, s), wavg(*ym, s)
        if a is None or b is None: continue
        cs.append(100 * math.log(cpim[ym] / cpim[pm])); gs.append(100 * math.log(b / a))
    if len(cs) < 7: continue
    diff = [c - g for c, g in zip(cs, gs)]
    rm = math.sqrt(sum(x * x for x in diff) / len(diff))
    print(f'{s:+4d} | {len(cs)} | {st.correlation(cs, gs):.4f} | {rm:.3f} | {st.mean(diff):+.3f}')
    best.append((rm, s))
print('best by rmse:', sorted(best)[:3], '(1 of 21 shifts tried; 7 points; descriptive only)')
