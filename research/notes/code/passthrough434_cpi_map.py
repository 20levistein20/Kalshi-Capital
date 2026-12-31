"""PASSTHROUGH-434 step 3: does the AAA daily average of the month (public, complete on the last day of the month)
map to the CPI 'Gasoline (All Types), US city average' NSA index that KXUSGASCPI settles on (release ~10 days later)?
Read-only. python3 -I research/notes/code/passthrough434_cpi_map.py"""
import sys, re, datetime, collections, math, statistics as st
sys.path.insert(0, '.')
from engine import panel
D = 'data'; UTC = datetime.UTC
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def edate(ev):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', ev); return datetime.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))
pr = panel.prints(D)
gas = {edate(k): v['v'] for k, v in pr.items() if v['series'] == 'KXAAAGASD'}
wk = {edate(k): v['v'] for k, v in pr.items() if v['series'] == 'KXAAAGASW'}
mon = {edate(k): v['v'] for k, v in pr.items() if v['series'] == 'KXAAAGASM'}
cpi = {edate(k): v['v'] for k, v in pr.items() if v['series'] == 'KXUSGASCPI'}
print('daily', min(gas), max(gas), len(gas), '| weekly', min(wk), len(wk), '| month-end', len(mon), '| CPI prints', len(cpi))
def month_of_release(d):  # a release in month m+1 covers month m
    y, m = d.year, d.month - 1
    if m == 0: y, m = y - 1, 12
    return (y, m)
def avg(y, m, src):
    xs = [v for d, v in src.items() if d.year == y and d.month == m]
    nd = (datetime.date(y + (m == 12), m % 12 + 1, 1) - datetime.date(y, m, 1)).days
    return (sum(xs) / len(xs), len(xs), nd) if xs else (None, 0, nd)
rows = []
for d in sorted(cpi):
    y, m = month_of_release(d)
    a, n, nd = avg(y, m, gas)
    rows.append(((y, m), d, cpi[d], a, n, nd))
print('\nmonth | CPI release | CPI NSA | AAA daily avg | days of daily prints / days in month')
for r in rows: print(r[0], r[1], r[2], None if r[3] is None else round(r[3], 4), f'{r[4]}/{r[5]}')
print('\nchanges (log, %) month on previous month, clean months only (full daily coverage in both):')
xs = []
for a, b in zip(rows, rows[1:]):
    if a[4] == a[5] and b[4] == b[5]:
        c = 100 * math.log(b[2] / a[2]); g = 100 * math.log(b[3] / a[3]); xs.append((b[0], c, g))
        print(b[0], f'CPI {c:+.2f}  AAA {g:+.2f}  diff {c-g:+.2f}  | index pts if from prior CPI: pred(beta=1) {a[2]*math.exp(g/100):.2f} vs actual {b[2]:.2f}  err {b[2]-a[2]*math.exp(g/100):+.2f}')
if xs:
    cs = [x[1] for x in xs]; gs = [x[2] for x in xs]
    n = len(xs); mc = sum(cs) / n; mg = sum(gs) / n
    beta = sum((c - mc) * (g - mg) for c, g in zip(cs, gs)) / sum((g - mg) ** 2 for g in gs)
    res = [c - (mc + beta * (g - mg)) for c, g in zip(cs, gs)]
    print(f'n={n} corr {st.correlation(cs, gs):.4f}  OLS beta {beta:.3f}  rmse(beta=1, no intercept) {math.sqrt(sum((c-g)**2 for c,g in zip(cs,gs))/n):.3f} %  resid sd (fit) {st.pstdev(res):.3f}%  sd of CPI changes {st.pstdev(cs):.2f}%')

# ---- December 2026 (live contract KXUSGASCPI-27JAN13): AAA prints through 12-30
dec = {d: v for d, v in gas.items() if d.year == 2026 and d.month == 12}
print('\nDecember AAA daily prints', len(dec), 'first', min(dec), 'last', max(dec), 'mean(1..30)', round(sum(dec.values()) / len(dec), 4))
nov_avg = [r for r in rows if r[0] == (2026, 11)][0][3]; nov_cpi = [r for r in rows if r[0] == (2026, 11)][0][2]
for last in (3.30, 3.33, 3.36):
    a = (sum(dec.values()) + last) / (len(dec) + 1)
    g = 100 * math.log(a / nov_avg)
    print(f'  Dec 31 print {last}: Dec avg {a:.4f}, AAA change vs Nov {g:+.2f}%  -> CPI at beta 1: {nov_cpi*math.exp(g/100):.2f};  at beta 0.911 + mean diff of last 3 (+2.35): {nov_cpi*math.exp((0.911*g+2.35)/100):.2f}')
