"""CROSSTENOR-618 measurement: KXHORMUZGASCOMBO-27AUG (Hormuz-normal x AAA gas partition) vs KXHORMUZNORM-26MAR17-B270701.
Run: python3 -I research/notes/crosstenor-618-gascombo-lock-2026-12-24.py     (stdlib only, read-only on data/)

DECLARED BEFORE PRINTING
 Identity (rule text, read via connector 2026-12-24): the 8 combo legs are {Back to normal, Not back} x AAA gas Jul-31-2027
 {<3.40, 3.40-3.79, 3.80-4.19, >=4.20}; they are mutually exclusive and exhaustive, so the 8 YES legs pay exactly $1 in total.
 "Back to normal" is the same sentence as KXHORMUZNORM-26MAR17-B270701 (IMF PortWatch 7d MA > 60 any time before 2027-07-01).
 So (i) Sum(4 BACK legs) == P(NORM-B270701), (ii) Sum(4 NOT legs) == 1 - P(NORM-B270701), (iii) BACK-LT3.40 <= NORM-B270701.
 H1 (ledger, ONLY testable leg): in the 47 frames that hold BACK-LT3.40, a one-sided violation of (iii) exists if
     yb(BACK-LT3.40) - ya(NORM-B270701) >= 0.01 with >=10 displayed on both. Pass = 0 frames. (An exchange-free bound; expected: none.)
 H2 (live quotes fetched 2026-12-24 ~05:36Z, hardcoded below): the 5-leg lock buy 4 NOT asks + NORM YES ask pays exactly $1.
     Pass (= edge exists) only if gross >= taker-fee wall (sum of 0.07*p*(1-p)) + 1c AND every leg shows >= 10 contracts.
 H3: the ledger can test the SET (8 legs) in 0 frames; census printed below. Cluster count: 1 expiry (27AUG), 1 NORM leg; cannot be >1.
 Fee: taker ceil(0.07*C*P*(1-P)) per order; maker 0 on these series (fee ["k",1.0,0]). Per-order ceil printed at C=5,10,100.
"""
import json, gzip, glob, math, collections

fs = sorted(glob.glob('data/snaps/*/*.json.gz'))
cen = collections.Counter(); bk = []
for f in fs:
    d = json.load(gzip.open(f))
    mk = {m['id']: m for m in d['markets']}
    for i in mk:
        if 'GASCOMBO' in i: cen[i] += 1
    b = mk.get('K:KXHORMUZGASCOMBO-27AUG-BACK-LT3.40'); n = mk.get('K:KXHORMUZNORM-26MAR17-B270701')
    if b and n and b.get('yb') is not None and n.get('ya') is not None:
        bk.append((d['ts'], b['yb'], b.get('ybs') or 0, n['ya'], n.get('yas') or 0, b.get('ya'), n.get('yb')))
print('frames', len(fs), 'combo legs ever recorded:', dict(cen), '-> legs missing from ledger: 7 of 8')
viol = [r for r in bk if r[1] - r[3] >= 0.01 and r[2] >= 10 and r[4] >= 10]
print('H1 frames with BACK-LT3.40 bid and NORM-B270701 ask quoted:', len(bk), ' violations (>=1c, >=10 each side):', len(viol))
if bk:
    gaps = sorted(r[1] - r[3] for r in bk)
    r = bk[-1]; print('   last such frame ts %s BACK yb %.3f ya(NORM) %.3f' % (r[0], r[1], r[3]))
    print('   yb(BACK)-ya(NORM) min %.3f median %.3f max %.3f' % (gaps[0], gaps[len(gaps)//2], gaps[-1]))
    mid = sorted((r[1] + (r[5] if r[5] is not None else r[1])) / 2 - (r[3] + (r[6] if r[6] is not None else r[3])) / 2 for r in bk)
    print('   mid(BACK)-mid(NORM) median %.3f (bound requires <= 0)' % mid[len(mid)//2])
# H2 live quotes (YES bid, YES ask, bid size, ask size), connector get_market 2026-12-24 ~05:36Z; None = size not recorded in my notes
L = {
 'BACK <3.40':  (0.083, 0.160, 100, 7),  'BACK 3.40-3.79': (0.035, 0.100, None, None),
 'BACK 3.80-4.19': (0.016, 0.100, None, None), 'BACK >=4.20': (0.010, 0.077, None, None),
 'NOT <3.40':   (0.20, 0.27, 5, 5),      'NOT 3.40-3.79': (0.13, 0.20, 100, 7),
 'NOT 3.80-4.19': (0.086, 0.17, None, None), 'NOT >=4.20': (0.096, 0.18, None, None),
 'NORM-B270701': (0.14, 0.15, 3970, 7713),
}
fee = lambda c, p: math.ceil(round(100 * 0.07 * c * p * (1 - p), 9))   # cents per order
nots = ['NOT <3.40', 'NOT 3.40-3.79', 'NOT 3.80-4.19', 'NOT >=4.20']; backs = [k for k in L if k.startswith('BACK')]
cost = sum(L[k][1] for k in nots) + L['NORM-B270701'][1]
wall = sum(0.07 * L[k][1] * (1 - L[k][1]) for k in nots + ['NORM-B270701'])
print('H2 lock A (buy 4 NOT asks + NORM ask, pays exactly 1): cost %.3f gross %+.3f  linear fee wall %.4f  net %+.4f /ct' % (cost, 1 - cost, wall, 1 - cost - wall))
for C in (5, 10, 100):
    tot = sum(fee(C, L[k][1]) for k in nots + ['NORM-B270701']) / 100.0
    print('   per-order ceil at C=%d: fees $%.2f vs gross $%.2f -> net %+.2f' % (C, tot, C * (1 - cost), C * (1 - cost) - tot))
sb = sum(L[k][0] for k in backs)
print('   lock B (sell-side of identity (i)): sum BACK bids %.3f vs NORM ask %.3f -> gross %+.3f (negative = nothing)' % (sb, L['NORM-B270701'][1], sb - L['NORM-B270701'][1]))
print('   NORM mid %.3f vs sum NOT-asks identity 1-0.82=%.3f ; sum all-8 asks %.3f ; sum all-8 bids %.3f' % (sum(L['NORM-B270701'][:2])/2, 1 - sum(L[k][1] for k in nots), sum(L[k][1] for k in L if k != 'NORM-B270701'), sum(L[k][0] for k in L if k != 'NORM-B270701')))
print('   displayed ask sizes on NOT legs:', {k: L[k][3] for k in nots}, '-> executable C = min = 5 (dust) where known')
need = wall + 0.01
print('REOPEN: lock A needs sum(4 NOT asks)+NORM ask <= %.3f at today fee wall (now %.3f), with >=10 shown on every leg.' % (1 - need, cost))
print('VERDICT H2: edge exists = %s' % (1 - cost >= need and all((L[k][3] or 0) >= 10 for k in nots)))
