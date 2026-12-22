"""PASSTHROUGH-405 measurement script (research, read-only, stdlib only).
Reads data/cache/perp_candles.json and the last recorded snapshot frames; AAA daily brackets are a FIXTURE below,
copied by hand from the public Kalshi get_market `result` field read 2026-12-22 06:12-06:13Z (see the idea file).
Run from the repo root:  python3 -I research/notes/passthrough-405-slew-2026-12-22.py
"""
import json, glob, gzip, math, datetime as dt, bisect
from statistics import NormalDist
UTC = dt.timezone.utc
N = NormalDist(); probit = lambda p: N.inv_cdf(min(max(p, 1e-4), 1 - 1e-4))

# settle in (lo, hi]; YES iff settle > strike.  12-19 is NOT a ladder bracket: AAA page 'yesterday' value on 12-20
# (research/ideas/CROSSTENOR-403.md, page opened 2026-12-20) - labelled page.  12-20, 12-21 from P8 fixture
# (research/notes/p8-aaa-ladder-outcomes-2026-12-21.outcomes.json: both (3.340, 3.345]).
AAA = {
 '12-10': (3.46, 3.47, 'ladder'), '12-11': (3.45, 3.46, 'ladder'), '12-12': (3.43, 3.44, 'ladder'),
 '12-13': (3.420, 3.425, 'ladder'), '12-14': (3.41, 3.42, 'ladder'), '12-15': (3.39, 3.40, 'ladder'),
 '12-16': (3.37, 3.38, 'ladder'), '12-17': (3.36, 3.38, 'ladder'), '12-18': (3.35, 3.37, 'ladder'),
 '12-19': (3.3491, 3.3491, 'page'), '12-20': (3.340, 3.345, 'p8'), '12-21': (3.340, 3.345, 'p8')}
days = list(AAA)
mid = {d: (AAA[d][0] + AAA[d][1]) / 2 for d in days}
# 12-20 page value 3.3424 is inside its bracket; use the page value for 12-20 as well (page, same source as 12-19)
mid['12-20'] = 3.3424

print('## 1. AAA daily series (bracket mid, c/gal changes)')
ch = []
for a, b in zip(days, days[1:]):
    ch.append(round((mid[b] - mid[a]) * 100, 2))
    print(f'  {a}->{b}: {mid[a]:.4f}->{mid[b]:.4f}  change {ch[-1]:+.2f}c   (bracket widths {AAA[a][1]-AAA[a][0]:.3f}/{AAA[b][1]-AAA[b][0]:.3f})')
print(f'  n changes {len(ch)}, up-days {sum(c>0 for c in ch)}, flat {sum(c==0 for c in ch)}, down {sum(c<0 for c in ch)}; '
      f'total {sum(ch):+.2f}c; mean {sum(ch)/len(ch):+.2f}c/day; min {min(ch)} max {max(ch)}')
print('  page points (CROSSTENOR-403, page opened 2026-12-20): 11-20 3.6898, 12-13 3.4228 (ladder bracket 12-13 (3.420,3.425] agrees), 12-20 3.3424')
print(f'  11-20 -> 12-13: {(3.4228-3.6898)*100/23:+.2f}c/day (23 d); 12-13 -> 12-20: {(3.3424-3.4228)*100/7:+.2f}c/day')

print('\n## 2. RBOB perp, daily close at 22:00Z (candle ts = END of hour; weekend = no candle, forward-filled)')
cd = json.load(open('data/cache/perp_candles.json'))
rb = [(c[0], c[4]) for c in cd['candles']['KXRBOBFUTURE']]
print('  candles', len(rb), dt.datetime.fromtimestamp(rb[0][0], UTC), '->', dt.datetime.fromtimestamp(rb[-1][0], UTC), 'fetched', dt.datetime.fromtimestamp(cd['ts'], UTC))
def rbob_at(ts):
    i = bisect.bisect_right([t for t, _ in rb], ts) - 1
    return rb[i][1] if i >= 0 else None
def d2ts(d, h=22): return dt.datetime(2026, int(d[:2]), int(d[3:]), h, tzinfo=UTC).timestamp()
r22 = {}
for d in ['12-10','12-11','12-12','12-13','12-14','12-15','12-16','12-17','12-18','12-19','12-20','12-21','12-22']:
    r22[d] = rbob_at(d2ts(d))
    print(f'  {d} 22Z close {r22[d]:.4f}')
print(f'  12-10 -> 12-11 22Z: {(r22["12-11"]-r22["12-10"])*100:+.2f}c ; 12-15 -> 12-21 22Z: {(r22["12-21"]-r22["12-15"])*100:+.2f}c')
big = [d for a, d in zip(['12-10','12-11','12-14','12-15','12-16','12-17','12-18','12-21'], ['12-11','12-14','12-15','12-16','12-17','12-18','12-21','12-22'])]
trade = ['12-10','12-11','12-14','12-15','12-16','12-17','12-18','12-21']
mv = [(b, (r22[b]-r22[a])*100) for a, b in zip(trade, trade[1:])]
print('  session-to-session RBOB moves (c):', [(b, round(x, 1)) for b, x in mv])
print('  sessions with |move| >= 5c:', sum(abs(x) >= 5 for _, x in mv), 'of', len(mv))

print('\n## 3. Level margin = AAA(t) - RBOB22(t - L), L = 4..7 days (weekend forward-filled)')
def dshift(d, n):
    t = dt.datetime(2026, int(d[:2]), int(d[3:]), tzinfo=UTC) - dt.timedelta(days=n)
    return t.strftime('%m-%d')
for L in (4, 5, 6, 7):
    row = []
    for d in days:
        s = dshift(d, L)
        if s < '12-10': row.append(None); continue
        # nearest available 22Z close at or before s
        v = rbob_at(d2ts(s)); row.append(round(mid[d] - v, 3))
    print(f'  L={L}:', dict(zip(days, row)))

print('\n## 4. Latest recorded frame: crossings of D / W / M ladders')
def val(m):
    yb, ya = m.get('yb'), m.get('ya')
    return (yb + ya) / 2 if yb is not None and ya is not None else None
def cross(rows):
    rows = sorted(rows)
    for i, (k, v) in enumerate(rows):
        if v is None or v >= 0.5: continue
        if i == 0 or rows[i-1][1] is None or rows[i-1][1] < 0.5: return None
        ka, va = rows[i-1]; za, zb = probit(va), probit(v)
        return ka + (k - ka) * za / (za - zb)
    return None
frames = sorted(glob.glob('data/snaps/*/*.json.gz'))
last = json.load(gzip.open(frames[-1], 'rt'))
print('  frame', frames[-1], dt.datetime.fromtimestamp(last['ts'], UTC), ' total frames', len(frames))
ev = {}
for m in last['markets']:
    if m.get('series') in ('KXAAAGASD', 'KXAAAGASW', 'KXAAAGASM') and m.get('status') == 'active' and m.get('strike', {}).get('floor') is not None:
        ev.setdefault(m['event'], []).append((m['strike']['floor'], val(m)))
cx = {}
for e, rows in sorted(ev.items()):
    x = cross(rows)
    dens = None
    if x:
        # probability density at the centre: slope of the two bracketing rungs per $1
        rs = sorted([(k, v) for k, v in rows if v is not None])
        for (ka, va), (kb, vb) in zip(rs, rs[1:]):
            if va >= 0.5 > vb: dens = (va - vb) / (kb - ka); break
    cx[e] = x
    print(f'  {e}: rungs {len(rows)} two-sided {sum(v is not None for _, v in rows)}  0.5-crossing {x if x is None else round(x, 4)}  slope at centre {dens if dens is None else round(dens, 2)} /$')

print('\n## 5. Paths to the 12-28 weekly and 12-31 monthly under named rules (start: 12-21 print 3.3424; RBOB 22Z closes known to 12-21, 12-22 00Z ref held flat after)')
A0 = 3.3424
def rb_lag(day_offset, L):  # RBOB known at (12-21 + offset - L); beyond data -> latest
    t = dt.datetime(2026, 12, 21, 22, tzinfo=UTC) + dt.timedelta(days=day_offset - L)
    return rbob_at(min(t.timestamp(), cd['candles']['KXRBOBFUTURE'][-1][0]))
def path_exp(m, kup=0.05, kdn=0.022, L=6, days_out=10):
    a = A0; out = {}
    for n in range(1, days_out + 1):
        tgt = rb_lag(n, L) + m; k = kup if tgt > a else kdn; a += k * (tgt - a); out[n] = a
    return out
def path_slew(m, sup, sdn=0.0115, L=6, days_out=10):
    a = A0; out = {}
    for n in range(1, days_out + 1):
        tgt = rb_lag(n, L) + m
        a = min(a + sup, tgt) if tgt > a else max(a - sdn, tgt); out[n] = a
    return out
rows = [('random walk from 12-21 print', {n: A0 for n in range(1, 11)})]
for m in (0.75, 0.93, 1.014):
    rows.append((f'P4-06 exponential k_up .05 margin {m}', path_exp(m)))
for sup in (0.0115, 0.023):
    rows.append((f'slew up {sup*100:.2f}c/day (margin 1.014)', path_slew(1.014, sup)))
rows.append(('full pass-through (lag 6, margin 1.014)', {n: rb_lag(n, 6) + 1.014 for n in range(1, 11)}))
print('  day offset from 12-21:  1(12-22)  2(12-23)  7(12-28)  10(12-31)')
for name, p in rows:
    print(f'  {name:46s} {p[1]:.4f}   {p[2]:.4f}   {p[7]:.4f}   {p[10]:.4f}')
print('  ladder (latest frame) D22', None if cx.get("KXAAAGASD-26DEC22") is None else round(cx.get("K:KXAAAGASD-26DEC22"), 4),
      'W28', round(cx["K:KXAAAGASW-26DEC28"], 4),
      'M31', round(cx["K:KXAAAGASM-26DEC31"], 4))

print('\n## 6. Which lag fits 12-17..12-21 (5 days, ONE wholesale shock; descriptive only, no inference)')
win = ['12-17', '12-18', '12-19', '12-20', '12-21']
for L in (3, 4, 5, 6, 7):
    ms = [mid[d] - rbob_at(d2ts(dshift(d, L))) for d in win]
    mu = sum(ms) / len(ms); sd = math.sqrt(sum((x - mu) ** 2 for x in ms) / len(ms))
    tg22 = rbob_at(d2ts(dshift('12-22', L))) + mu
    tg23 = rbob_at(d2ts(dshift('12-23', L))) + mu
    print(f'  L={L}: margin mean {mu:.3f} sd {sd*100:.2f}c  -> lag-L level target for 12-22 {tg22:.4f}, 12-23 {tg23:.4f}')
print('  observed AAA 12-21 3.3425; 12-20->12-21 change +0.01c while L<=5 targets had already risen (rebound 12-16 +8.8c enters at L days)')
print('  AAA fell 10 of 11 days at mean -1.11c/day, bracket-mid noise +-0.25c; the fall was ~linear (-1.0 to -2.0c a day until 12-18), not decaying')

print('\n## 7. Independence and minimum detectable edge')
fee = lambda p, C=100: math.ceil(round(0.07 * C * p * (1 - p) * 100, 6)) / 100.0  # dollars for C contracts, ceil to the cent
print('  taker fee per 100 contracts at p=.5:', fee(.5), ' => 1.75c/contract; at .3/.7:', fee(.3), '/', fee(.7))
cost = 1.75 + 0.5    # fee at the money + half of the 1c spread seen on every W-28 rung 3.30-3.46 in the 05:58Z frame
print(f'  cost wall per near-the-money contract ~{cost:.2f}c (fee 1.75 + half of the 1c spread; W-28 rungs 3.30-3.46 all 1c wide at 05:58Z, see passthrough-405-w28-book.out.txt)')
dens = 11.0   # c of probability per 1c of centre, from the W ladders (idea file section; recomputed in section 4)
print(f'  in centre terms: {cost/dens:.2f}c of centre error per contract is the break-even')
sd_w = 3.5  # c, weekly centre-forecast s.d. (p4-passthrough-calibration: 7d RMSE 7.1c EIA weekly retail; ladder-implied s.d. ~3.5c)
print('  Independent clusters in 30 days (Dec 22 -> Jan 21): weekly settlement dates Dec 28, Jan 4, 11, 18 = 4; monthly terminals Dec 31 = 1; one wholesale episode now (12-11 drop, 12-16..18 rebound).')
for k in (1, 4, 8, 13):
    se = 0.5 / math.sqrt(k)
    print(f'   k={k:2d} clusters: SE of mean rung P&L (sd 0.5/contract) {se*100:.1f}c; 2-SE MDE {2*se*100:.1f}c vs cost wall {cost:.2f}c;  centre-bias MDE (sd {sd_w}c) {2*sd_w/math.sqrt(k):.2f}c vs break-even {cost/dens:.2f}c')
need = (2 * 0.5 / (cost / 100)) ** 2
print(f'  clusters needed to resolve a +{cost:.2f}c/contract edge at 2 SE: {need:.0f}  (= {need/52:.1f} years of weekly clusters)')
