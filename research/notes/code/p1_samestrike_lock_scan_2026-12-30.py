"""P1 same-close lock scan on RECORDED books (no model, no look-ahead; a pure quote identity).
Pre-registered before it ran (Quant P1, 2026-12-30):
  Pairs: two markets with the SAME close instant, SAME strike floor/cap and type, from DIFFERENT series of one
  underlying (Brent: KXBRENTD/KXBRENTW/KXBRENTMON; WTI: KXWTI/KXWTIW/KXWTIDIRY), plus nested pairs inside one
  event (YES at lower floor + NO at higher floor pays >= $1).
  Lock profit per contract = 1 - ask_yes(A) - ask_no(B) - fee(A) - fee(B), fee = ceil_cents(0.07 p (1-p)).
  A lock counts only with both sides quoted (ask present) and displayed size >= 1 on both asks.
  Frames: every recorded 30-minute frame since 2026-12-19 (panel.frames). Fine near-close frames are NOT added
  (they are partial); say so in any claim.
Output: number of frames scanned, pairs seen, pairs with profit > 0, the size displayed, and the best ones.
"""
import sys, math, collections
sys.path.insert(0, '.')
from engine import panel

FAM = {'BRENT': {'KXBRENTD', 'KXBRENTW', 'KXBRENTMON'}, 'WTI': {'KXWTI', 'KXWTIW', 'KXWTIDIRY'}}

def fee(p):
    return math.ceil(0.07 * p * (1 - p) * 100 - 1e-9) / 100.0

def ask_no(m):
    # NO ask = 1 - YES bid
    yb = m.get('yb')
    na = m.get('na')
    if na is not None and na > 0:
        return na
    if yb is not None:
        return round(1 - yb, 4)
    return None

stats = collections.Counter()
best = []
nframes = 0
for f in panel.frames('data'):
    nframes += 1
    ts = f['ts']
    by = collections.defaultdict(list)
    for m in f['markets']:
        s = m.get('series')
        for fam, ser in FAM.items():
            if s in ser and m.get('status') == 'active' and m.get('strike'):
                by[(fam, m['close'])].append(m)
    for (fam, close), ms in by.items():
        # same strike, different series
        for i in range(len(ms)):
            for j in range(len(ms)):
                if i == j:
                    continue
                A, B = ms[i], ms[j]
                sa, sb = A['strike'], B['strike']
                same_series = A['series'] == B['series']
                if sa.get('type') != 'greater' or sb.get('type') != 'greater':
                    continue
                fa, fb = sa.get('floor'), sb.get('floor')
                if fa is None or fb is None:
                    continue
                if same_series:
                    if not fa < fb:
                        continue
                    kind = 'nested'
                else:
                    if abs(fa - fb) > 1e-9:
                        continue
                    kind = 'same_strike'
                ya = A.get('ya'); nb = ask_no(B)
                if ya is None or nb is None:
                    continue
                stats[kind + '_pairs'] += 1
                prof = 1 - ya - nb - fee(ya) - fee(nb)
                sz = min(A.get('yas') or 0, B.get('ybs') or 0)
                if prof > 0 and sz >= 1:
                    stats[kind + '_locks'] += 1
                    best.append((prof, kind, ts, A['id'], B['id'], ya, nb, sz))
print('frames scanned', nframes)
for k, v in sorted(stats.items()):
    print(k, v)
best.sort(reverse=True)
print('top locks (profit/contract, kind, ts, YES leg, NO leg, ask_yes, ask_no, size):')
for b in best[:15]:
    print(b)
print('n locks', len(best), 'sum profit x min(size,5)', round(sum(b[0] * min(b[7], 5) for b in best), 2))
