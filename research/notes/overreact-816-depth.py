"""OVERREACT-816 step 3: top-of-book DEPTH IMBALANCE as a 30-minute predictor (variant (c) of the brief). Read-only; deterministic (seed 816).
python3 -I research/notes/overreact-816-depth.py

FROZEN BEFORE ANY OUTCOME WAS COMPUTED (the counts printed first are the only thing looked at):
 frame i, series in the six daily ladders, rung of the nearest-close event, greater type, two-sided in frame i (steps[i].books, depth levels)
 Qb = sum of the top 3 YES-bid levels' size; Qa = sum of the top 3 YES-ask levels' size (YES ask = 1 - NO bid); I = (Qb - Qa)/(Qb + Qa)
 cell DEP: |I| >= 0.6, Qb + Qa >= 100 contracts, summary mid in [0.20, 0.80], spread <= 4c, 0.67 h <= hours to settle <= 24 h (WTI settle = close - 4 h),
           perp open at i and i+1, next frame i+1 within 35 min with the rung two-sided and not past the settle.
 s = sign(I)  (I > 0 = more size resting on the bid = predicts a rise of the YES mid).
 outcomes : X = s * (mid_{i+1} - mid_i) in cents (raw);  XE = s * ((mid_{i+1} - mid_i) - delta * (S_{i+1} - S_i)) (perp-adjusted excess, delta from the ladder fit at i);
            TAKER = buy YES at ask_i if s>0, buy NO at (1 - bid_i) if s<0; mark at mid_{i+1}; net = mark gain - taker fee (100-lot rule), cents per contract.
 unit     : cluster = (series, frame i); statistic = mean over clusters of the cluster mean; moving-block bootstrap with 4-hour UTC blocks (4000 draws), 90% interval.
 null     : sign permutation within clusters (4000 draws) of s.
"""
import os, math, collections
import numpy as np
import importlib.util
spec = importlib.util.spec_from_file_location('b', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'overreact-816-build.py'))
b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
from scipy.stats import norm
rng = np.random.default_rng(816)
BOOT = 4000
TS = np.array(b.TS)

def lv(book):
    yes = sorted(((p, q) for p, q in (book.get('yes') or []) if q > 0), reverse=True)
    no = sorted(((p, q) for p, q in (book.get('no') or []) if q > 0), reverse=True)
    return yes, [(round(1 - p, 4), q) for p, q in no]          # YES bids (desc), YES asks (asc: highest NO bid first = lowest ask)

rows = []; funnel = collections.Counter()
for (ser, i), fit in b.FIT.items():
    if i + 1 >= len(TS): continue
    perp = b.SERIES[ser]
    if TS[i + 1] - TS[i] > 35 * 60: funnel['gap'] += 1; continue
    f2 = b.FIT.get((ser, i + 1))
    pp2 = b.SN[i + 1]['perps'].get('P:' + perp) or {}
    if not pp2.get('open') or not pp2.get('ref'): funnel['perp closed'] += 1; continue
    S2 = pp2['ref'] / (pp2.get('cs') or 1)
    tts = b.settle_ts(ser, fit['close']) - TS[i]
    if not (40 / 60 <= tts / 3600 <= 24): funnel['tts'] += 1; continue
    if TS[i + 1] > b.settle_ts(ser, fit['close']): funnel['next after settle'] += 1; continue
    mk_i = {m['id']: m for m in b.SN[i]['markets'] if m['series'] == ser and m['event'] == fit['ev']}
    mk_n = {m['id']: m for m in b.SN[i + 1]['markets'] if m['series'] == ser and m['event'] == fit['ev']}
    books = b.STEPS[i]['books']
    c_now = fit['c']
    for rid, m in mk_i.items():
        funnel['rungs seen'] += 1
        st = m.get('strike') or {}
        if st.get('type') != 'greater' or st.get('floor') is None: continue
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or not ya > yb or ya - yb > 0.04 + 1e-9: funnel['spread/none'] += 1; continue
        mid = (yb + ya) / 2
        if not 0.2 <= mid <= 0.8: funnel['mid band'] += 1; continue
        bk = books.get(rid[2:])
        if not bk: funnel['no book'] += 1; continue
        bids, asks = lv(bk)
        Qb = sum(q for p, q in bids[:3]); Qa = sum(q for p, q in asks[:3])
        if Qb + Qa < 100: funnel['thin'] += 1; continue
        I = (Qb - Qa) / (Qb + Qa)
        m2 = mk_n.get(rid)
        if not m2 or m2.get('yb') is None or m2.get('ya') is None or not m2['ya'] > m2['yb']: funnel['no next'] += 1; continue
        mid2 = (m2['yb'] + m2['ya']) / 2
        K = float(st['floor']); delta = norm.pdf((c_now - K) / fit['w']) / fit['w']
        rows.append(dict(ser=ser, i=i, ts=TS[i], I=I, mid=mid, mid2=mid2, yb=yb, ya=ya, yb2=m2['yb'], ya2=m2['ya'], ex=(mid2 - mid) - delta * (S2 - fit['S']), dm=mid2 - mid, ev=fit['ev'], tts=tts, Qb=Qb, Qa=Qa))
print('frames %d; funnel %s' % (len(TS), dict(funnel)))
print('rungs passing the pre-conditions (any I): %d in %d clusters' % (len(rows), len(set((r['ser'], r['i']) for r in rows))))
DEP = [r for r in rows if abs(r['I']) >= 0.6]
print('DEP cell: rung-frames %d, clusters %d, by series %s, by UTC date %s, event dates %s' % (len(DEP), len(set((r['ser'], r['i']) for r in DEP)), dict(collections.Counter(r['ser'] for r in DEP)),
      dict(collections.Counter(b.iso(r['ts'])[:5] for r in DEP)), sorted(set(r['ev'][-7:] for r in DEP))))
print('DEP side split: I>0 %d, I<0 %d' % (sum(1 for r in DEP if r['I'] > 0), sum(1 for r in DEP if r['I'] < 0)))

for r in DEP:
    s = 1 if r['I'] > 0 else -1
    r['s'] = s
    r['X'] = 100 * s * r['dm']; r['XE'] = 100 * s * r['ex']
    if s > 0: paid = r['ya']; gain = (r['mid2'] - r['ya']) * 100
    else:     paid = 1 - r['yb']; gain = (r['yb'] - r['mid2']) * 100
    r['net'] = gain - b.fee_c(paid)

def boot(key, label, rows_=None):
    rows_ = rows_ if rows_ is not None else DEP
    g = collections.defaultdict(list)
    for r in rows_: g[(r['ser'], r['i'])].append(r[key])
    cl = [(k, float(np.mean(v))) for k, v in g.items()]
    blk = collections.defaultdict(list)
    for (ser, i), m in cl: blk[int(TS[i] // (4 * 3600))].append(m)
    arr = [np.array(v) for k, v in sorted(blk.items())]
    pt = float(np.mean([m for _, m in cl]))
    bs = [np.concatenate([arr[k] for k in rng.integers(0, len(arr), len(arr))]).mean() for _ in range(BOOT)]
    lo, hi = np.percentile(bs, [5, 95]); sd = float(np.std([m for _, m in cl], ddof=1))
    print('   %-46s clusters %3d (rungs %4d) blocks %2d mean %+6.2fc 90%% block-boot [%+6.2f, %+6.2f] sd(cluster) %5.2f iid-SE %.2f' % (label, len(cl), len(rows_), len(arr), pt, lo, hi, sd, sd / math.sqrt(len(cl))))
    return pt, sd, len(cl)
print('\n== PRIMARY: DEP cell ==')
boot('X', 'X  raw 30-min mid move in the imbalance direction')
r_xe = boot('XE', 'XE perp-adjusted excess move')
r_net = boot('net', 'TAKER net of spread (ask->mid) and fee')
print('   mean fee %.2fc; mean half-spread paid %.2fc' % (np.mean([b.fee_c(r['ya'] if r['s'] > 0 else 1 - r['yb']) for r in DEP]), np.mean([(r['ya'] - r['yb']) / 2 * 100 for r in DEP])))
# sign-permutation null on X and XE
def null(key_dm):
    g = collections.defaultdict(list)
    for r in DEP: g[(r['ser'], r['i'])].append(r[key_dm] * r['s'])    # undo s -> raw signed quantity
    ks = list(g.keys()); vals = [np.array(g[k]) for k in ks]
    out = []
    for _ in range(4000):
        sg = rng.choice([-1, 1], len(ks))
        out.append(np.mean([sg[j] * vals[j].mean() for j in range(len(ks))]))
    return np.array(out)
for key, lab in (('dm', 'X'), ('ex', 'XE')):
    nl = null(key)
    obs = np.mean([np.mean([r['s'] * r[key] * 100 for r in DEP if (r['ser'], r['i']) == k]) for k in set((r['ser'], r['i']) for r in DEP)])
    print('   sign-permutation null %s: sd %.2fc, observed %+.2fc, two-sided p %.3f' % (lab, 100 * nl.std(), obs, (np.abs(100 * nl) >= abs(obs)).mean()))
print('\n== by hours to settle (XE) ==')
for lo_, hi_ in ((0.67, 3), (3, 8), (8, 24)):
    boot('XE', 'XE %.1f-%.0fh' % (lo_, hi_), [r for r in DEP if lo_ <= r['tts'] / 3600 < hi_])
print('== by series (XE) ==')
for s in b.SERIES:
    sub = [r for r in DEP if r['ser'] == s]
    if sub: boot('XE', 'XE %s' % s, sub)
print('== by event date (XE) ==')
for ev in sorted(set(r['ev'][-7:] for r in DEP)):
    sub = [r for r in DEP if r['ev'].endswith(ev)]
    print('   event date %s: rungs %d clusters %d mean XE %+.2fc mean net %+.2fc' % (ev, len(sub), len(set((r['ser'], r['i']) for r in sub)), np.mean([r['XE'] for r in sub]), np.mean([r['net'] for r in sub])))
print('== sensitivity (printed, not selected): |I| >= 0.4 and >= 0.8 ==')
for th in (0.4, 0.8):
    sub = [dict(r, s=(1 if r['I'] > 0 else -1)) for r in rows if abs(r['I']) >= th]
    for r in sub:
        r['XE'] = 100 * r['s'] * r['ex']
        paid = r['ya'] if r['s'] > 0 else 1 - r['yb']; gain = (r['mid2'] - r['ya']) * 100 if r['s'] > 0 else (r['yb'] - r['mid2']) * 100
        r['net'] = gain - b.fee_c(paid)
    boot('XE', 'XE |I|>=%.1f' % th, sub); boot('net', 'net |I|>=%.1f' % th, sub)
m_, sd_, n_ = r_net
print('\npower (net cell): clusters %d, sd %.2fc, iid SE %.2fc, one-sided 5%%/80%% MDE %.2fc; clusters needed for MDE 1.0c: %d' % (n_, sd_, sd_ / math.sqrt(n_), 2.486 * sd_ / math.sqrt(n_), math.ceil((2.486 * sd_) ** 2)))
