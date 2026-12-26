"""P4 quant 2026-12-26 (bell C): ladder-implied centres across expiries, from ONE recorded frame, as a
pre-registered forward scoring set; plus one path-dominance check priced with the real fee.
Paper only, read-only (engine.panel only). Pre-declared before the first run:
  centre = linear 0.5 crossing of the pool-adjacent-violators monotone fit of rung mids; a one-sided rung's
  mid is the midpoint of [bid,1] or [0,ask]; rungs with a displayed bid or ask size under 1 lot are
  ignored; 'D' = KXAAAGASD/KXDIESELD, 'W' = KXAAAGASW/KXDIESELW, 'M' = KXAAAGASM/KXDIESELMON.
  Dominance: KXAAAGASM-K YES + KXAAAGASMINM-K YES pays >= $1 whatever happens (strict-vs-weak tie risk
  ignored here and flagged), so it is an arbitrage only if ask+ask+fees < 1.
Run: python3 -I research/notes/p4-ladder-term-structure-2026-12-26.py   (needs the synced data/)."""
import sys, time, calendar, re
sys.path.insert(0, '.')
from engine import panel
from engine.fees import kalshi_fee

DAY = calendar.timegm(time.strptime('2026-12-26', '%Y-%m-%d'))
last = None
for f in panel.frames('data', start=DAY):
    last = f
print('frame', time.strftime('%F %T', time.gmtime(last['ts'])), 'Z', len(last['markets']), 'markets')

def strike(mid):
    return float(re.search(r'-T?([0-9.]+)$', mid).group(1))

def pav(vals):
    blocks = [[v, 1] for v in vals]           # non-increasing fit
    out = []
    for b in blocks:
        out.append(b)
        while len(out) > 1 and out[-2][0] < out[-1][0]:
            (a, n), (c, m) = out[-2], out[-1]
            out[-2:] = [[(a * n + c * m) / (n + m), n + m]]
    res = []
    for v, n in out:
        res += [v] * n
    return res

def centre(rows):
    pts = []
    for r in rows:
        yb, ya = r.get('yb'), r.get('ya')
        if yb is None and ya is None:
            continue
        if yb is not None and ya is not None:
            if (r.get('ybs') or 0) < 1 or (r.get('yas') or 0) < 1:
                continue
            m = (yb + ya) / 2
        elif yb is not None:
            m = (yb + 1) / 2
        else:
            m = ya / 2
        pts.append((strike(r['id']), m))
    pts.sort()
    if len(pts) < 2:
        return None, 0
    fit = pav([m for _, m in pts])
    for (k0, _), (k1, _), a, b in zip(pts, pts[1:], fit, fit[1:]):
        if a >= 0.5 >= b and a != b:
            return k0 + (k1 - k0) * (a - 0.5) / (a - b), len(pts)
    return None, len(pts)

ev = {}
for r in last['markets']:
    if r['series'] in ('KXAAAGASD', 'KXAAAGASW', 'KXAAAGASM', 'KXDIESELD', 'KXDIESELW', 'KXDIESELMON'):
        ev.setdefault(r['event'], []).append(r)
print('\nevent                          close(UTC)    rungs  ladder centre ($/gal)')
rows = []
for e, rs in sorted(ev.items(), key=lambda kv: kv[1][0]['close']):
    c, n = centre(rs)
    print(f"{e:30s} {time.strftime('%m-%d %H:%M', time.gmtime(rs[0]['close']))}  {n:5d}  {c if c is None else round(c, 4)}")
    rows.append((e, c))

print('\nDominance check, KXAAAGASM-26DEC31-K YES + KXAAAGASMINM-26DEC31-K YES (pays >= 1):')
idx = {r['id']: r for r in last['markets']}
for k_m, k_n in (('3.30', '3.30'),):
    a = idx.get(f'K:KXAAAGASM-26DEC31-{k_m}')
    b = idx.get(f'K:KXAAAGASMINM-26DEC31-{k_n}')
    if a and b and a.get('ya') and b.get('ya'):
        q = 38
        qa = min(q, a['yas'], b['yas'])
        cost = a['ya'] + b['ya']
        fees = (kalshi_fee(a['ya'], qa) + kalshi_fee(b['ya'], qa)) / qa if qa else None
        print(f"  asks {a['ya']} + {b['ya']} = {cost:.2f}; lots shown {a['yas']} / {b['yas']}; "
              f"fees per contract at {qa} lots = {fees}; net = {1 - cost - fees:+.4f} per contract")
