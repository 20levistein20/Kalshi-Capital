#!/usr/bin/env python3
"""CROSSTENOR-611 section D: the bracket-vs-threshold IDENTITY scanner (the pre-registered forward test).

Identity (both contracts settle on the same ICE WTI Feb-2027 daily settle, rounded to 2 dp; rules text of KXWTIW and KXWTI,
checked on two resolved Fridays by CROSSTENOR-605):
   bucket B[f, c]  (KXWTIW 'between' f..c, e.g. 81.00-81.99)  =  T(f-0.01) - T(c)        T(x) = KXWTI 'above x'
   so   B + T(c) = T(f-0.01)   in every state.
  L1: buy B YES + buy T(c) YES + buy T(f-0.01) NO       -> pays exactly 1
  L2: buy B NO  + buy T(c) NO  + buy T(f-0.01) YES      -> pays exactly 2
  net/set = payoff - cost - sum(fee_i)/C ; fee_i = ceil(0.07*C*P*(1-P)) cents; C = min(100, smallest displayed size).
Only a frame in which BOTH events with the SAME settle date are recorded can be scanned. Run: python3 -I <this> [--self-test]
"""
import gzip, json, glob, math, os, re, sys
from datetime import datetime, timezone
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

def fee(C, p): return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0

def scan_frame(markets):
    """markets: list of snap market dicts. returns list of results."""
    wk = {}; dl = {}
    for m in markets:
        mm = re.match(r'K:KXWTI(W?)-(\d\dDEC\d\d)', m['id'])
        if not mm: continue
        d = mm.group(2)
        (wk if mm.group(1) == 'W' else dl).setdefault(d, []).append(m)
    out = []
    for d in sorted(set(wk) & set(dl)):
        T = {}
        for m in dl[d]:
            st = m.get('strike') or {}
            if st.get('type') == 'greater': T[round(st['floor'], 2)] = m
        for b in wk[d]:
            st = b.get('strike') or {}
            if st.get('type') != 'between': continue
            lo = round(st['floor'] - 0.01, 2); hi = round(st['cap'], 2)
            if lo not in T or hi not in T: continue
            tl, th = T[lo], T[hi]
            # L1
            if None not in (b.get('ya'), th.get('ya'), tl.get('yb')):
                legs = [(b['ya'], b.get('yas') or 0), (th['ya'], th.get('yas') or 0), (1 - tl['yb'], tl.get('ybs') or 0)]
                C = int(min(100, min(s for _, s in legs)))
                if C >= 1:
                    cost = sum(p for p, _ in legs); f = sum(fee(C, p) for p, _ in legs) / C
                    out.append((d, b['id'], 'L1', 1 - cost, 1 - cost - f, C))
            if None not in (b.get('yb'), th.get('yb'), tl.get('ya')):
                legs = [(1 - b['yb'], b.get('ybs') or 0), (1 - th['yb'], th.get('ybs') or 0), (tl['ya'], tl.get('yas') or 0)]
                C = int(min(100, min(s for _, s in legs)))
                if C >= 1:
                    cost = sum(p for p, _ in legs); f = sum(fee(C, p) for p, _ in legs) / C
                    out.append((d, b['id'], 'L2', 2 - cost, 2 - cost - f, C))
    return out

if '--self-test' in sys.argv:
    # payoff identity over a grid of settle values (logic check only, no market data)
    for S in [x / 100.0 for x in range(7000, 9500)]:
        B = 1 if 81.00 <= S <= 81.99 else 0; Th = 1 if S > 81.99 else 0; Tl = 1 if S > 80.99 else 0
        assert B + Th + (1 - Tl) == 1 and (1 - B) + (1 - Th) + Tl == 2, S
    print('self-test ok: L1 pays 1 and L2 pays 2 for every settle on a 0.01 grid 70.00..94.99')
    sys.exit(0)

FR = sorted(glob.glob(ROOT + '/data/snaps/*/*.json.gz'))
nboth = 0; res = []
for f in FR:
    d = json.load(gzip.open(f))
    r = scan_frame(d['markets'])
    if r: nboth += 1
    res += [(f,) + x for x in r]
print('frames scanned', len(FR), '| frames with a bracket event and a threshold event of the same settle date:', nboth)
print('identity rows evaluated:', len(res))
if res:
    pos = [x for x in res if x[5] > 0]
    print('net>0 rows:', len(pos), '| net>0 and C>=10:', sum(1 for x in pos if x[6] >= 10))
    best = max(res, key=lambda x: x[5]); print('best row (net c):', best[1], best[2], best[3], f'{100*best[5]:+.2f}c gross {100*best[4]:+.2f}c C={best[6]}')
