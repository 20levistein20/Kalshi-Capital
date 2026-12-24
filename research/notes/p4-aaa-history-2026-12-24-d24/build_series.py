"""Extend the AAA gas/diesel daily bracket series to 12-24. Run from repo root: python3 -I <this file>.
Base: research/notes/p4-aaa-history-2026-12-24/*.csv (10-27..12-23, read only; it extends the 12-22 series).
12-22..12-24 brackets are re-derived from data/meta/settled.json (YES iff print > strike) and must match the base for 12-22/23."""
import csv, json, os, re, datetime as dt
BASE = 'research/notes/p4-aaa-history-2026-12-24/'; OUT = os.path.dirname(__file__) + '/'
SET = json.load(open('data/meta/settled.json'))
def bracket(fuel, day):
    pre = 'K:KXAAAGASD-26DEC%d-' % day if fuel == 'gas' else 'K:KXDIESELD-26DEC%d-T' % day
    r = {float(k[len(pre):]): v[0] for k, v in SET.items() if k.startswith(pre)}
    lo = max(k for k, v in r.items() if v == 1.0); hi = min(k for k, v in r.items() if v == 0.0)
    assert lo < hi; return lo, hi, len(r)
for fuel in ('gas', 'diesel'):
    rows = list(csv.DictReader(open(BASE + fuel + '_prints.csv')))
    by = {r['date']: r for r in rows}
    for day in (22, 23, 24):
        lo, hi, n = bracket(fuel, day); date = '2026-12-%d' % day
        print(fuel, date, '(%.3f, %.3f]' % (lo, hi), 'settled.json rungs', n)
        if date in by:
            assert abs(float(by[date]['lo']) - lo) < 1e-9 and abs(float(by[date]['hi']) - hi) < 1e-9, 'mismatch with base ' + date
            by[date]['source'] += ';settled.json-verified'
        else:
            by[date] = dict(date=date, lo='%.4f' % lo, hi='%.4f' % hi, mid='%.5f' % ((lo + hi) / 2), width='%.4f' % (hi - lo), source='settled.json')
    ds = sorted(by); d = [dt.date.fromisoformat(x) for x in ds]
    assert all((b - a).days == 1 for a, b in zip(d, d[1:]))
    with open(OUT + fuel + '_prints.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, ['date', 'lo', 'hi', 'mid', 'width', 'source']); w.writeheader(); w.writerows(by[x] for x in ds)
    print(fuel, 'rows', len(ds), ds[0], ds[-1])
