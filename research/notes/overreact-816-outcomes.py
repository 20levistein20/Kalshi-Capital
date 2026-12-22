"""OVERREACT-816 step 2: outcomes for the PRE-DECLARED cells. Constants below were frozen after the COUNTS script
(research/notes/overreact-816-counts.py, which computes no outcome) and before any print's markout was computed.
python3 -I research/notes/overreact-816-outcomes.py   (deterministic, seeded; read-only; no network)

FROZEN DEFINITIONS
 universe  : recorded prints (data/episodes trades, de-duplicated) on greater-type rungs of KXGOLDD KXSILVERD KXWTI KXBRENTD KXCOPPERD KXNATGASD,
             0.67 h <= hours to settle <= 24 h (WTI settle = close - 4 h, unverified), print price yp in [0.08, 0.92], perp tape row 10-150 s before the print,
             a ladder fit (>= 5 two-sided anchors, spread <= 5c) of the same event at a frame <= that tape row and <= 40 min old.
 signal    : e = 100 * delta_rung * (S_j - S_{j-1}) cents, delta = phi((c_now - K)/w)/w from the last fit, c_now = c_fit + (S_j - S_fit); S = perp ref / cs.
 direction : d = +1 if the print's taker side is 'yes' (bought YES at yp), -1 if 'no' (sold YES at yp = bought NO at 1-yp).
 cells     : CONC = d*e >= E0 ; DISC = d*e <= -E0 ; QUIET = |e| < 0.25.  PRIMARY E0 = 2.0c (about the 1.75c taker fee).  Sensitivity E0 in {1.0, 3.0} printed, not selected.
 mark      : first frame with ts >= print ts + 600 s, rung two-sided there, frame ts <= settle and <= print ts + 45 min, else UNMARKED (counted).
 taker edge: yes-print  net_mid = M - yp - fee(yp), net_bid = yb_mark - yp - fee ; no-print  net_mid = yp - M - fee(1-yp), net_bid = yp - ya_mark - fee.
             M = (yb+ya)/2 at the mark; fee = ceil(0.07*C*P*(1-P)) per 100-lot, P the price paid (engine/fees.py rule). Cents per contract.
 unit      : one cluster = (series, tape row j) = one perp tick; statistic = mean over clusters of the cluster mean (prints weighted equally within a cluster).
 inference : moving-block bootstrap, 4-hour UTC blocks (resample blocks of clusters, 4000 draws), 90% percentile interval; UTC-day and event-date counts are printed
             (the day-clustered interval is degenerate when G <= 2 and is labelled so). Circular-shift null: the 2-min perp move series of each perp is shifted by a random lag
             of >= 6 h and the CONC cell is re-formed (1000 draws).
"""
import os, sys, collections, math
import numpy as np
import importlib.util
spec = importlib.util.spec_from_file_location('b', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'overreact-816-build.py'))
b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
rng = np.random.default_rng(816)
E0 = 2.0
BOOT = 4000

P = [r for r in b.build() if not r['drop'] and 40 / 60 <= r['tts'] / 3600 <= 24 and 0.08 <= r['yp'] <= 0.92]
TS = np.array(b.TS)
FR = {i: {m['id']: m for m in s['markets']} for i, s in enumerate(b.SN)}

def mark(r):
    i = int(np.searchsorted(TS, r['ts'] + 600, side='left'))
    if i >= len(TS): return None
    if TS[i] > r['ts'] + 45 * 60: return None
    if TS[i] > b.settle_ts(r['ser'], b.RUNG[r['id']]['close']): return None
    m = FR[i].get(r['id'])
    if not m or m.get('yb') is None or m.get('ya') is None or not (m['ya'] > m['yb']): return None
    return i, m['yb'], m['ya']

for r in P:
    d = 1 if r['side'] == 'yes' else -1
    r['d'] = d; r['de'] = d * r['e']
    mk = mark(r)
    r['mk'] = mk
    if mk:
        i, yb, ya = mk; M = (yb + ya) / 2
        paid = r['yp'] if d == 1 else 1 - r['yp']
        f = b.fee_c(paid)              # cents per contract (fee_c returns cents per contract on a 100-lot)
        if d == 1: r['nm'] = (M - r['yp']) * 100 - f; r['nb'] = (yb - r['yp']) * 100 - f
        else:      r['nm'] = (r['yp'] - M) * 100 - f; r['nb'] = (r['yp'] - ya) * 100 - f
        r['fee'] = f; r['hz'] = (TS[i] - r['ts']) / 60

def clusters(rows, key='nm'):
    g = collections.defaultdict(list)
    for r in rows:
        if r['mk']: g[(r['ser'], r['Tj'])].append(r[key])
    return [(k, float(np.mean(v)), len(v)) for k, v in g.items()]

def block_boot(cl, label, stat=np.mean):
    if not cl: print('   %-34s no clusters' % label); return
    blk = {}
    for (ser, Tj), m, n in cl: blk.setdefault(int(Tj // (4 * 3600)), []).append(m)
    keys = sorted(blk); arr = [np.array(blk[k]) for k in keys]
    pt = float(np.mean([m for _, m, _ in cl]))
    bs = []
    for _ in range(BOOT):
        pick = rng.integers(0, len(arr), len(arr))
        v = np.concatenate([arr[k] for k in pick]); bs.append(v.mean())
    lo, hi = np.percentile(bs, [5, 95])
    sd = float(np.std([m for _, m, _ in cl], ddof=1)) if len(cl) > 1 else float('nan')
    print('   %-34s clusters %3d (prints %4d) blocks %2d  mean %+7.2fc  90%% block-boot [%+6.2f, %+6.2f]  sd(cluster) %5.2f' % (label, len(cl), sum(n for _, _, n in cl), len(arr), pt, lo, hi, sd))
    return pt, lo, hi, sd, len(cl), len(arr)

print('frames %d; universe prints %d; marked %d; unmarked %d' % (len(TS), len(P), sum(1 for r in P if r['mk']), sum(1 for r in P if not r['mk'])))
hz = [r['hz'] for r in P if r['mk']]; print('markout horizon min: p10 %.1f median %.1f p90 %.1f' % tuple(np.percentile(hz, [10, 50, 90])))
print('median fee per contract %.2fc; median half-spread already inside the print (|yp - mid at the frame|) not separately computed' % np.median([r['fee'] for r in P if r['mk']]))

def cell(lab, f, key='nm'):
    rows = [r for r in P if f(r)]
    return rows, block_boot(clusters(rows, key), '%s [%s]' % (lab, key))

print('\n== PRIMARY (E0 = %.1fc) ==' % E0)
RES = {}
for lab, f in (('CONC', lambda r: r['de'] >= E0), ('DISC', lambda r: r['de'] <= -E0), ('QUIET', lambda r: abs(r['e']) < 0.25)):
    for key in ('nm', 'nb'):
        rows, res = cell(lab, f, key); RES[(lab, key)] = res
    rr = [r for r in P if f(r)]
    print('   %s: prints %d, marked %d, ticks %d, by event date %s, by series %s' % (lab, len(rr), sum(1 for r in rr if r['mk']), len(set((r['ser'], r['Tj']) for r in rr)),
          dict(collections.Counter(r['ev'][-7:] for r in rr)), dict(collections.Counter(r['ser'] for r in rr))))
# contract-weighted
for lab, f in (('CONC', lambda r: r['de'] >= E0), ('DISC', lambda r: r['de'] <= -E0)):
    rr = [r for r in P if f(r) and r['mk']]
    w = np.array([r['n'] for r in rr]); x = np.array([r['nm'] for r in rr])
    print('   %s contract-weighted net_mid %+.2fc over %.0f contracts (equal-weight prints %+.2fc)' % (lab, (w * x).sum() / w.sum(), w.sum(), x.mean()))
# gross (before fee) markout, i.e. what the maker on the other side loses at the mid
for lab, f in (('CONC', lambda r: r['de'] >= E0), ('DISC', lambda r: r['de'] <= -E0)):
    rr = [r for r in P if f(r) and r['mk']]
    g = np.mean([r['nm'] + r['fee'] for r in rr]); print('   %s gross markout to the taker at mid (= maker loss, before fee): %+.2fc ; mean fee %.2fc' % (lab, g, np.mean([r['fee'] for r in rr])))

print('\n== difference CONC - DISC, tick means (unpaired, block bootstrap by 4h block) ==')
cc = clusters([r for r in P if r['de'] >= E0]); dd = clusters([r for r in P if r['de'] <= -E0])
bk = sorted(set(int(Tj // (4 * 3600)) for (_, Tj), _, _ in cc + dd))
def bm(cl, k): 
    v = [m for (s, Tj), m, n in cl if int(Tj // (4 * 3600)) == k]; return v
diffs = []
A = {k: (bm(cc, k), bm(dd, k)) for k in bk}
for _ in range(BOOT):
    pick = rng.choice(bk, len(bk))
    x = np.concatenate([A[k][0] for k in pick]) if any(len(A[k][0]) for k in pick) else np.array([])
    y = np.concatenate([A[k][1] for k in pick]) if any(len(A[k][1]) for k in pick) else np.array([])
    if len(x) and len(y): diffs.append(x.mean() - y.mean())
pt = np.mean([m for _, m, _ in cc]) - np.mean([m for _, m, _ in dd])
print('   CONC - DISC net_mid %+.2fc  90%% block-boot [%+.2f, %+.2f]  (blocks %d)' % (pt, *np.percentile(diffs, [5, 95]), len(bk)))

print('\n== delay since the tape row carrying the signal (CONC, net_mid) ==')
for lo_, hi_ in ((10, 45), (45, 90), (90, 150)):
    rows = [r for r in P if r['de'] >= E0 and lo_ <= r['ts'] - r['Tj'] < hi_]
    block_boot(clusters(rows), 'CONC delay %d-%ds' % (lo_, hi_))
print('\n== sensitivity (printed, not selected) ==')
for e0 in (1.0, 3.0):
    for lab, f in (('CONC', lambda r: r['de'] >= e0), ('DISC', lambda r: r['de'] <= -e0)):
        block_boot(clusters([r for r in P if f(r)]), '%s E0=%.1f' % (lab, e0))
print('\n== by hours to settle (CONC, net_mid) ==')
for lo_, hi_ in ((0.67, 3), (3, 8), (8, 24)):
    block_boot(clusters([r for r in P if r['de'] >= E0 and lo_ <= r['tts'] / 3600 < hi_]), 'CONC %.1f-%.0fh' % (lo_, hi_))
print('\n== by series (CONC, net_mid) ==')
for s in b.SERIES:
    block_boot(clusters([r for r in P if r['de'] >= E0 and r['ser'] == s]), 'CONC %s' % s)
print('\n== by event date (CONC, net_mid): UTC-day / event-date clusters ==')
for ev in sorted(set(r['ev'][-7:] for r in P)):
    rr = [r for r in P if r['de'] >= E0 and r['ev'][-7:] == ev and r['mk']]
    if rr: print('   event date %s: prints %d clusters %d mean net_mid %+.2fc' % (ev, len(rr), len(clusters(rr)), np.mean([r['nm'] for r in rr])))

# ---------------------------------------------------------------- secondary (declared after the primary was read; labelled so)
print('\n== SECONDARY (added after reading the primary; descriptive, not selected on) ==')
def pooled_boot(rows, key, label):
    rows = [r for r in rows if r['mk']]
    blk = collections.defaultdict(list)
    for r in rows: blk[int(r['Tj'] // (4 * 3600))].append(r[key])
    ks = sorted(blk); arr = [np.array(blk[k]) for k in ks]
    pt = np.concatenate(arr).mean()
    bs = [np.concatenate([arr[k] for k in rng.integers(0, len(arr), len(arr))]).mean() for _ in range(BOOT)]
    lo, hi = np.percentile(bs, [5, 95])
    print('   %-44s prints %4d blocks %2d  mean %+6.2fc  90%% block-boot [%+6.2f, %+6.2f]' % (label, len(rows), len(arr), pt, lo, hi))
    return pt
for r in P:
    if r['mk']: r['gross'] = r['nm'] + r['fee']
for lab, f in (('CONC', lambda r: r['de'] >= E0), ('QUIET', lambda r: abs(r['e']) < 0.25), ('DISC', lambda r: r['de'] <= -E0)):
    pooled_boot([r for r in P if f(r)], 'gross', 'print-weighted gross markout (taker, at mid) ' + lab)
    pooled_boot([r for r in P if f(r)], 'nm', 'print-weighted net_mid ' + lab)
# gradient CONC - DISC print weighted
def grad_boot():
    A = {}
    for lab, f in (('c', lambda r: r['de'] >= E0), ('d', lambda r: r['de'] <= -E0)):
        for r in P:
            if r['mk'] and f(r): A.setdefault((lab, int(r['Tj'] // (4 * 3600))), []).append(r['gross'])
    ks = sorted(set(k for _, k in A))
    pt = np.mean(np.concatenate([A[('c', k)] for k in ks if ('c', k) in A])) - np.mean(np.concatenate([A[('d', k)] for k in ks if ('d', k) in A]))
    bs = []
    for _ in range(BOOT):
        pick = rng.choice(ks, len(ks))
        x = [A[('c', k)] for k in pick if ('c', k) in A]; y = [A[('d', k)] for k in pick if ('d', k) in A]
        if x and y: bs.append(np.concatenate(x).mean() - np.concatenate(y).mean())
    print('   gradient CONC - DISC, print-weighted gross markout %+.2fc  90%% block-boot [%+.2f, %+.2f]  (blocks %d)' % (pt, *np.percentile(bs, [5, 95]), len(ks)))
    return pt
g_obs = grad_boot()

# circular-shift null: shift each perp's 2-min move series by a random lag >= 6 h (180 rows), keep each print's own delta and outcome
print('\n== circular-shift null (1000 draws): CONC cell re-formed from a shifted perp move series ==')
perp_of = {s: p for s, p in b.SERIES.items()}
dS = {p: np.array([0.0] + [b.ref_at(p, j) - b.ref_at(p, j - 1) for j in range(1, len(b.TT[p]))]) for p in set(b.SERIES.values())}
jidx = np.array([int(np.searchsorted(b.TT[b.SERIES[r['ser']]], r['Tj'])) for r in P])
mk_ok = np.array([bool(r['mk']) for r in P])
delta = np.array([r['delta'] for r in P]); d_ = np.array([r['d'] for r in P]); nm = np.array([r.get('nm', np.nan) for r in P]); gr = np.array([r.get('gross', np.nan) for r in P])
ser_ = [r['ser'] for r in P]; tj = np.array([r['Tj'] for r in P])
pm = np.array([b.SERIES[s] for s in ser_])
def shifted_cells(L):
    e = np.empty(len(P))
    for p in set(pm):
        sel = pm == p; n_ = len(dS[p]); e[sel] = 100.0 * delta[sel] * dS[p][(jidx[sel] + L[p]) % n_]
    de = d_ * e
    return de
null_c, null_g = [], []
for _ in range(1000):
    L = {p: int(rng.integers(180, len(dS[p]) - 180)) for p in sorted(set(pm))}
    de = shifted_cells(L)
    c = (de >= E0) & mk_ok; dd_ = (de <= -E0) & mk_ok
    if c.sum() < 20 or dd_.sum() < 20: continue
    # cluster means by (series, original tick) in the shifted cell
    gg = collections.defaultdict(list)
    for i in np.where(c)[0]: gg[(ser_[i], tj[i])].append(nm[i])
    null_c.append(np.mean([np.mean(v) for v in gg.values()]))
    null_g.append(gr[c].mean() - gr[dd_].mean())
null_c = np.array(null_c); null_g = np.array(null_g)
obs_c = np.mean([m for _, m, _ in clusters([r for r in P if r['de'] >= E0])])
print('   null CONC cluster-mean net_mid: mean %+.2fc sd %.2fc; observed %+.2fc; share of null <= observed %.3f (n=%d)' % (null_c.mean(), null_c.std(), obs_c, (null_c <= obs_c).mean(), len(null_c)))
print('   null gradient (print-weighted gross CONC-DISC): mean %+.2fc sd %.2fc; observed %+.2fc; share of null <= observed %.3f' % (null_g.mean(), null_g.std(), g_obs, (null_g <= g_obs).mean()))

# power / MDE on the primary cell
cl = clusters([r for r in P if r['de'] >= E0]); m_ = np.array([m for _, m, _ in cl]); sd = m_.std(ddof=1)
print('\n== power on the primary cell ==')
print('   clusters %d, cluster sd %.2fc, iid SE %.2fc, one-sided 5%%/80%% MDE %.2fc; 90%% iid interval [%+.2f, %+.2f]' % (len(m_), sd, sd / math.sqrt(len(m_)), 2.486 * sd / math.sqrt(len(m_)), m_.mean() - 1.645 * sd / math.sqrt(len(m_)), m_.mean() + 1.645 * sd / math.sqrt(len(m_))))
print('   independent day-clusters: event-date count in the cell = %d (DEC2117 has %d of %d prints); trading days with a full session = 1' % (len(set(r['ev'][-7:] for r in P if r['de'] >= E0)), sum(1 for r in P if r['de'] >= E0 and r['ev'].endswith('DEC2117')), sum(1 for r in P if r['de'] >= E0)))
print('   clusters needed for MDE 1.0c at sd %.1fc: %d ; for MDE 0.5c: %d' % (sd, math.ceil((2.486 * sd / 1.0) ** 2), math.ceil((2.486 * sd / 0.5) ** 2)))
