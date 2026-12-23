"""Near-expiry D-ladder floor/ceiling tick tails, measured with realised outcomes (D-20..D-23; D-24 not settled yet).
 floor tail   : YES bid <= 0.01 (NO ask >= 0.99)  -> buy NO at 1-yb   (wins 1 unless the print exceeds the strike)
 ceiling tail : YES ask >= 0.99                  -> buy YES at ya    (wins 1 unless the print is below the strike)
Outcome known only afterwards (history CSVs + data/meta/settled.json brackets); the decision uses only the frame."""
import os, sys, csv, json, collections, re
sys.path.insert(0, os.path.dirname(__file__))
from common import *
H = os.path.join(os.path.dirname(__file__), '..', 'p4-aaa-history-2026-12-22')
BR = {}   # (fuel, date) -> (lo, hi): lo < print <= hi
for fuel, fn in (('gas', 'gas_prints.csv'), ('dsl', 'diesel_prints.csv')):
    for r in csv.DictReader(open(os.path.join(H, fn))):
        BR[(fuel, datetime.date.fromisoformat(r['date']))] = (float(r['lo']), float(r['hi']))
st = json.load(open(os.path.join(ROOT, 'data/meta/settled.json')))
tmp = collections.defaultdict(lambda: [None, None])
for k, (v, _) in st.items():
    mm = ID_RE.match(k)
    if not mm or mm.group(1) not in ('KXAAAGASD', 'KXDIESELD'): continue
    fuel = 'gas' if mm.group(1) == 'KXAAAGASD' else 'dsl'; key = (fuel, edate(mm.group(2))); s = float(mm.group(3))
    if v >= 0.5: tmp[key][0] = max(s, tmp[key][0] or 0)
    else: tmp[key][1] = min(s, tmp[key][1] or 99)
for key, (lo, hi) in tmp.items():
    if key not in BR and lo is not None and hi is not None: BR[key] = (lo, hi)
print('print brackets used:', {f'{k[0]} {k[1]}': v for k, v in sorted(BR.items(), key=lambda kv: (kv[0][1], kv[0][0])) if str(k[1]) >= '2026-12-20'})
def outcome(fuel, date, strike):
    b = BR.get((fuel, date))
    if not b: return None
    if strike <= b[0] + 1e-9: return 1
    if strike >= b[1] - 1e-9: return 0
    return None
rows = []
for path in FRAMES:
    d = load(path)
    for m in d['markets']:
        p = parse(m)
        if not p or p['series'] not in ('KXAAAGASD', 'KXDIESELD'): continue
        o = outcome(p['fuel'], p['date'], p['strike'])
        if o is None: continue
        hrs = (p['close'] - d['ts']) / 3600.0 if p['close'] else None
        for tag, side, px, sz in (('floor', 'N', None if p['yb'] is None else round(1 - p['yb'], 4), p['ybs']), ('ceil', 'Y', p['ya'], p['yas'])):
            if px is None or px < 0.985: continue
            C = max(1, int(sz * 0.5)); fee = fee1(px, C, p['fm'])
            win = (o == 0) if side == 'N' else (o == 1)
            pnl = C * ((1 if win else 0) - px) - fee
            rows.append(dict(t=fts(path), ev=p['ev'], fuel=p['fuel'], strike=p['strike'], tag=tag, px=px, C=C, hrs=hrs, win=win, pnl=pnl, fee=fee, risk=C * px))
print('tail trades (every frame, every qualifying rung):', len(rows), ' losers:', sum(1 for r in rows if not r['win']))
def table(name, f):
    L = [r for r in rows if f(r)]
    if not L: print(name, 'n 0'); return
    ev = {(r['ev']) for r in L}
    print(f"{name}: rung-frames {len(L)}, event-days {len(ev)}, losers {sum(1 for r in L if not r['win'])}, gross win/ct {sum(1-r['px'] for r in L)/len(L)*100:.2f}c, fee/ct {sum(r['fee']/r['C'] for r in L)/len(L)*100:.2f}c, "
          f"net $ {sum(r['pnl'] for r in L):.1f} (at 50% cap), risk $ per frame-median {sorted(r['risk'] for r in L)[len(L)//2]:.0f}, mean net/ct {sum(r['pnl']/r['C'] for r in L)/len(L)*100:.2f}c")
for lo, hi in ((0, 1), (1, 3), (3, 6), (6, 12), (12, 99)):
    table(f'  hours-to-close [{lo},{hi})', lambda r, lo=lo, hi=hi: lo <= r['hrs'] < hi)
table('  floor tails all', lambda r: r['tag'] == 'floor'); table('  ceiling tails all', lambda r: r['tag'] == 'ceil')
print('\nworst case if one tail hits (50% cap, $ at risk) per event-day, max over frames:')
pe = collections.defaultdict(float)
for r in rows: pe[r['ev']] = max(pe[r['ev']], r['risk'])
print({k: round(v) for k, v in pe.items()})
# one trade per event-day and rung at the last frame before close = realistic single shot
last = {}
for r in rows:
    k = (r['ev'], r['strike'], r['tag'])
    if k not in last or r['hrs'] < last[k]['hrs']: last[k] = r
L = list(last.values())
print('\none shot per rung at its last frame before close: rungs', len(L), 'event-days', len({r["ev"] for r in L}), 'losers', sum(1 for r in L if not r['win']), 'net $ %.1f' % sum(r['pnl'] for r in L), 'on cost $ %.0f' % sum(r['risk'] for r in L))
print('\nlosing tails (rung-frames):')
for r in rows:
    if not r['win']: print('  ', r['t'], r['ev'][2:], r['strike'], r['tag'], 'px', r['px'], 'hrs-to-close %.1f' % r['hrs'], 'C', r['C'])
print('\nlast-hour and <3h tails detail:')
for r in rows:
    if r['hrs'] < 3: print('  ', r['t'], r['ev'][2:], r['strike'], r['tag'], 'px', r['px'], 'hrs %.1f' % r['hrs'], 'C', r['C'], 'win', r['win'], 'pnl %.1f' % r['pnl'])
