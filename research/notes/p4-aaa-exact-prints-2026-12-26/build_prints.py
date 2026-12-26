"""Build the exact daily AAA gas and diesel print series (Aug 22 .. latest) from engine.panel.prints.
Paper only; reads data/ (never writes it). Run from the repo root: python3 -I research/notes/p4-aaa-exact-prints-2026-12-26/build_prints.py"""
import csv, datetime as dt, sys, os
sys.path.insert(0, os.getcwd())
from engine import panel
pr = panel.prints('data')
rows = {}
for k, v in pr.items():
    s = v.get('series')
    if s not in ('KXAAAGASD', 'KXDIESELD'):
        continue
    d = dt.datetime.strptime(k.split('-26')[1] if False else k.split('-')[1], '%y%b%d').date()
    rows.setdefault(d, {})[s] = (v['v'], v.get('src'), v.get('n'))
days = sorted(rows)
out = os.path.join('research/notes/p4-aaa-exact-prints-2026-12-26', 'aaa_exact_prints.csv')
with open(out, 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['date', 'dow', 'gas', 'gas_src', 'diesel', 'diesel_src'])
    for d in days:
        g = rows[d].get('KXAAAGASD', (None, None, None)); z = rows[d].get('KXDIESELD', (None, None, None))
        w.writerow([d.isoformat(), d.strftime('%a'), g[0], g[1], z[0], z[1]])
print('days', len(days), days[0], days[-1])
gaps = [(a, b) for a, b in zip(days, days[1:]) if (b - a).days != 1]
print('gaps', gaps)
chk = {'2026-11-05': 4.1003, '2026-11-08': 4.0203, '2026-11-18': 3.7502, '2026-11-26': 3.5554, '2026-12-21': 3.3403, '2026-12-19': 3.3491, '2026-12-20': 3.3424}
for d, x in chk.items():
    dd = dt.date.fromisoformat(d)
    print(d, 'known', x, 'file', rows.get(dd, {}).get('KXAAAGASD'))
