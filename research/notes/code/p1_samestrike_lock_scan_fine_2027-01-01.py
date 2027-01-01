"""P1 same-close lock scan on the TWO-MINUTE near-close books (Quant P1, 2027-01-01 ~13:00Z). Read-only, no model.
Re-open test pre-registered in research/ideas/CROSSTENOR-630.md (written 2026-12-30, before this ran):
  re-open only if, on near-close frames after the 12-31 22:00Z triple close, at least 5 INDEPENDENT closes show a positive
  lock of at least 1c net of the taker fee with 20+ contracts displayed on both legs.
Method = p1_samestrike_lock_scan_2026-12-30.py unchanged (pairs: same close instant, same strike, different series of one
underlying; nested pairs inside one series; profit = 1 - ask_yes(A) - ask_no(B) - fee(A) - fee(B), both asks present, size >= 1)
but on `panel.frames('data', fine=True)` (30-minute frames plus every near-close two-minute frame, time ordered; a near-close
frame is PARTIAL: only markets within 3 h of their close). Locks are then counted per close (events), by size threshold.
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
for f in panel.frames('data', fine=True):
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
closes=collections.defaultdict(list)
for b in best:
    closes[(b[3].split('-')[1] if False else b[3].split(':')[1].split('-')[1])].append(b)
print('locks by close code:', {k:(len(v), round(max(x[0] for x in v),3), max(x[7] for x in v)) for k,v in closes.items()})
print('closes with a lock >= 0.01 and size >= 20:', sorted({k for k,v in closes.items() if any(x[0]>=0.01 and x[7]>=20 for x in v)}))
print('n locks', len(best), 'sum profit x min(size,5)', round(sum(b[0] * min(b[7], 5) for b in best), 2))
