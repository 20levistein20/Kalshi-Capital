#!/usr/bin/env python3 -I
"""SPREADMR-215 measurement: is the AAA DIESEL weekly ladder (KXDIESELW-26DEC28) coherent with the month-end /
year-end ladders on the same AAA print three days later (KXDIESELMON-26DEC31, KXDIESELYE-26DEC31)?
CROSSTENOR-616 measured the gasoline pair and wrote "the diesel pair is untested".  Causal: every number at frame t
uses only that frame's quotes and AAA prints dated BEFORE the frame's UTC date (the AAA print for date d is a
post-close fact; a frame on date d never sees d's print).  Run from the repo root:  python3 -I -W ignore research/notes/spreadmr-215-diesel-bridge.py

PRE-DECLARED (written before any number was printed):
 Q1  Embedded drift.  Fit a normal to the W rungs (two-sided, spread <= 4c, 0.04<=mid<=0.96, weighted probit) and to
     the M rungs (same filter, >= 3 rungs).  EMB = median(M) - median(W) in cents = the 3-day move the month-end book
     prices on top of the weekly.  Compare with TRAIL = trailing 7-day mean daily AAA diesel change x 3 (prints dated < frame date).
 Q2  Bridge.  P_bridge(S31 > K) = 1 - Phi((K - (mW + mu)) / hypot(sW, sig3)),  sig3 = demeaned sd of 3-day changes of the
     diesel prints dated <= 2026-12-21; mu in {0, TRAIL}.  Executable edge of a buy = P_bridge - ask - fee, of a sell
     (buy NO) = bid - P_bridge - fee, fee = ceil(7*C*p*(1-p))/C cents, C = 30.
 Q3  Pass bar for "there is a bridge gap": best-side median executable edge >= +1.0c on >= 3 of the UTC days with BOTH
     mu choices on the same side of zero.  Otherwise the pair is coherent within cost = null.
 Q4  YE vs MON same-close twin: mid difference at each strike both quote (must be within 2c to be called coherent).
Independent episodes = 1 expiry (12-31).  Frames are NOT independent.
"""
import json, gzip, glob, csv, math, datetime, statistics as st, collections
from statistics import NormalDist
N = NormalDist(); UTC = datetime.UTC
def fee(p, C=30): return math.ceil(7 * C * p * (1 - p) - 1e-9) / C   # cents per contract
rows = sorted((r['date'], float(r['mid'])) for r in csv.DictReader(open('research/notes/p4-aaa-history-2026-12-24/diesel_prints.csv')))
byd = dict(rows)
def plus(ds, n): return (datetime.date.fromisoformat(ds) + datetime.timedelta(days=n)).isoformat()
hist = {d: v for d, v in byd.items() if d <= '2026-12-21'}
ch3 = [hist[plus(d, 3)] - hist[d] for d in hist if plus(d, 3) in hist]
SIG3 = st.stdev(ch3)
print('diesel prints %d (%s..%s); through 12-21: n3=%d mean 3-day change %.2fc, demeaned sd %.2fc (overlapping; effective n ~%d)' % (
    len(rows), rows[0][0], rows[-1][0], len(ch3), st.mean(ch3) * 100, SIG3 * 100, len(ch3) // 3))
def trail(date_str, k=7):
    """mean daily change over the k prints before date_str (prints dated < date_str)"""
    ds = sorted(d for d in byd if d < date_str)[-(k + 1):]
    if len(ds) < k + 1: return None
    return (byd[ds[-1]] - byd[ds[0]]) / k, ds[-1], byd[ds[-1]]
def fitnorm(ms, minn=3):
    pts = []
    for m in ms:
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or ya - yb > 0.04: continue
        mid = (yb + ya) / 2
        if 0.04 <= mid <= 0.96: pts.append((m['strike']['floor'], N.inv_cdf(mid), mid))
    if len(pts) < minn: return None
    w = [1 / max(q[2] * (1 - q[2]), 0.02) for q in pts]; sw = sum(w)
    xb = sum(a * q[0] for a, q in zip(w, pts)) / sw; yb_ = sum(a * q[1] for a, q in zip(w, pts)) / sw
    sxx = sum(a * (q[0] - xb) ** 2 for a, q in zip(w, pts)); sxy = sum(a * (q[0] - xb) * (q[1] - yb_) for a, q in zip(w, pts))
    if sxx == 0: return None
    sl = sxy / sxx
    if sl >= 0: return None
    mu = xb - yb_ / sl; s = -1 / sl
    rms = (sum((1 - N.cdf((q[0] - mu) / s) - q[2]) ** 2 for q in pts) / len(pts)) ** .5
    return mu, s, len(pts), rms
frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f)); ts = d['ts']
    W = [m for m in d['markets'] if m['series'] == 'KXDIESELW' and m['event'].endswith('26DEC28') and m.get('strike')]
    M = [m for m in d['markets'] if m['series'] == 'KXDIESELMON' and m.get('strike')]
    Y = [m for m in d['markets'] if m['series'] == 'KXDIESELYE' and m.get('strike')]
    if W and M: frames.append((ts, W, M, Y))
print('frames with W(12-28) and MON(12-31):', len(frames), datetime.datetime.fromtimestamp(frames[0][0], UTC).strftime('%m-%d %H:%MZ'), '..', datetime.datetime.fromtimestamp(frames[-1][0], UTC).strftime('%m-%d %H:%MZ'))
def ev(K, mu, s): return 1 - N.cdf((K - mu) / s)
emb = collections.defaultdict(list); out = collections.defaultdict(list); twin = collections.defaultdict(list)
for ts, W, M, Y in frames:
    day = datetime.datetime.fromtimestamp(ts, UTC).strftime('%Y-%m-%d')
    fw, fm = fitnorm(W, 4), fitnorm(M, 3)
    tr = trail(day)
    if fw and fm and tr:
        emb[day].append(((fm[0] - fw[0]) * 100, tr[0] * 3 * 100, fw[0], fw[1] * 100, fm[0], fm[1] * 100, fm[3], fw[3]))
    if fw and tr:
        mq = {m['strike']['floor']: m for m in M}
        for K in (4.8, 4.9, 5.0):
            m = mq.get(K)
            if not m or m.get('yb') is None or m.get('ya') is None: continue
            for name, mu in (('mu0', 0.0), ('trail', tr[0] * 3)):
                b = ev(K, fw[0] + mu, math.hypot(fw[1], SIG3))
                buy = b - m['ya'] - fee(m['ya']) / 100; sell = m['yb'] - b - fee(1 - m['yb']) / 100
                out[(name, K)].append((day, ts, b, (m['yb'] + m['ya']) / 2, buy * 100, sell * 100, m['ya'] - m['yb']))
    if Y:
        mq = {m['strike']['floor']: m for m in M}
        for y in Y:
            K = y['strike']['floor']; m = mq.get(K)
            if m and None not in (m.get('yb'), m.get('ya'), y.get('yb'), y.get('ya')):
                twin[K].append((day, ((y['yb'] + y['ya']) - (m['yb'] + m['ya'])) / 2 * 100, y['ya'] - y['yb'], m['ya'] - m['yb']))
print('\n== Q1 embedded drift: median(M) - median(W) (c) vs trailing 7-day mean change x 3 (c); per UTC day, median over frames')
for d_, v in sorted(emb.items()):
    print(' %s n=%3d  EMB %+6.2fc  TRAIL3 %+6.2fc  W median %.4f sdW %.2fc  M median %.4f sdM %.2fc  fit rms W %.3f M %.3f' % (
        d_, len(v), st.median(x[0] for x in v), st.median(x[1] for x in v), st.median(x[2] for x in v), st.median(x[3] for x in v),
        st.median(x[4] for x in v), st.median(x[5] for x in v), st.median(x[7] for x in v), st.median(x[6] for x in v)))
    fs = [math.sqrt(max(x[5] ** 2 - x[3] ** 2, 0)) for x in v]
print(' implied forward sd W->M (sqrt(sdM^2 - sdW^2), c over 3 days) by day:', {d_: round(st.median(math.sqrt(max(x[5] ** 2 - x[3] ** 2, 0)) for x in v), 2) for d_, v in sorted(emb.items())}, ' history demeaned 3-day sd %.2fc' % (SIG3 * 100))
print('\n== Q2 bridge edge by rung and drift (best executable side, c per contract, C=30 fees), per UTC day')
res = {}
for (name, K), v in sorted(out.items()):
    byd2 = collections.defaultdict(list)
    for r in v: byd2[r[0]].append(r)
    line = []
    for d_, rs in sorted(byd2.items()):
        best = [max(r[4], r[5]) for r in rs]
        line.append('%s n=%d gap(bridge-mid) med %+5.1fc best-edge med %+6.2fc buy %+6.2f sell %+6.2f spr %.0fc' % (d_[5:], len(rs), st.median((r[2] - r[3]) * 100 for r in rs), st.median(best), st.median(r[4] for r in rs), st.median(r[5] for r in rs), st.median(r[6] for r in rs) * 100))
        res.setdefault((name, K), []).append(st.median(best))
    print(' %-6s K=%.2f | ' % (name, K) + ' | '.join(line))
print('\n== Q3 pass bar: days with best-side median >= +1.0c, per (drift, rung)')
for (name, K), meds in sorted(res.items()): print(' %-6s K=%.2f days>=1c: %d of %d   day medians %s' % (name, K, sum(m >= 1 for m in meds), len(meds), [round(m, 2) for m in meds]))
print('  PASS requires >=3 days at BOTH mu0 and trail for the same rung and side.')
print('\n== Q4 YE minus MON same-strike mid (c), per UTC day (median over frames), with the two spreads')
for K, v in sorted(twin.items()):
    bd = collections.defaultdict(list)
    for r in v: bd[r[0]].append(r)
    print(' K=%.2f ' % K + ' | '.join('%s n=%d dmid %+5.2fc sprYE %.0fc sprMON %.0fc' % (d_[5:], len(rs), st.median(x[1] for x in rs), st.median(x[2] for x in rs) * 100, st.median(x[3] for x in rs) * 100) for d_, rs in sorted(bd.items())))
ts, W, M, Y = frames[-1]
print('\nlatest frame', datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ'))
fw, fm = fitnorm(W, 4), fitnorm(M, 3)
print(' W fit', fw, ' M fit', fm)
day = datetime.datetime.fromtimestamp(ts, UTC).strftime('%Y-%m-%d'); tr = trail(day)
print(' trailing 7-day mean daily change (prints before %s, last print %s=%.4f): %+.2fc/day -> x3 = %+.2fc' % (day, tr[1], tr[2], tr[0] * 100, tr[0] * 300))
if fw and fm: print(' EMB = %+.2fc; the weekly alone prices (W median - last print) = %+.2fc over %d days = %+.2fc/day' % ((fm[0] - fw[0]) * 100, (fw[0] - tr[2]) * 100, (datetime.date(2026, 12, 28) - datetime.date.fromisoformat(tr[1])).days, (fw[0] - tr[2]) * 100 / (datetime.date(2026, 12, 28) - datetime.date.fromisoformat(tr[1])).days))

# ---- Q5 (declared AFTER Q1-Q4 printed, so exploratory): the only same-side residual is the right-tail rung (sell M YES > 5.00).
# Sensitivity of that one edge to the 3-day sd, and what the history says about the right tail it is selling.
print('\n== Q5 (exploratory, written after Q1-Q4): sell M YES>5.00 at the bid, edge = bid - P_bridge - fee, by sig3 and drift, medians over all frames')
def edge5(sig3, mu_kind):
    es = []
    for ts, W, M, Y in frames:
        day = datetime.datetime.fromtimestamp(ts, UTC).strftime('%Y-%m-%d'); fw = fitnorm(W, 4); tr = trail(day)
        m = {x['strike']['floor']: x for x in M}.get(5.0)
        if not (fw and tr and m and m.get('yb') is not None): continue
        mu = 0.0 if mu_kind == 'mu0' else tr[0] * 3
        b = ev(5.0, fw[0] + mu, math.hypot(fw[1], sig3)); es.append((m['yb'] - b - fee(1 - m['yb']) / 100) * 100)
    return len(es), st.median(es), min(es), max(es)
for s3 in (0.015, SIG3, 0.04, 0.06, 0.085):
    print('  sig3 %.2fc : ' % (s3 * 100) + ' | '.join('%s n=%d median %+6.2fc (min %+.1f max %+.1f)' % ((k,) + edge5(s3, k)) for k in ('mu0', 'trail')))
inc = sorted(ch3)
print(' history 3-day changes (n=%d, through 12-21): max %+.1fc, 95th pct %+.1fc; count >= +3c: %d, >= +5c: %d, >= +8c: %d (overlapping; effective n ~%d)' % (len(inc), inc[-1] * 100, inc[int(.95 * len(inc))] * 100, sum(x >= .03 for x in inc), sum(x >= .05 for x in inc), sum(x >= .08 for x in inc), len(inc) // 3))
ts, W, M, Y = frames[-1]; mq = {x['strike']['floor']: x for x in M}
print(' latest-frame M quotes (yb/ya, sizes):', {k: (mq[k].get('yb'), mq[k].get('ya'), mq[k].get('ybs'), mq[k].get('yas')) for k in sorted(mq)})
mid = lambda k: (mq[k]['yb'] + mq[k]['ya']) / 2
z = lambda k: N.inv_cdf(mid(k))
print(' M implied sd from adjacent rung pairs (probit slope), c: 4.80->4.90 %.1f ; 4.90->5.00 %.1f  (a normal would give one number; the book is right-skewed/fat)' % (10 / (z(4.8) - z(4.9)), 10 / (z(4.9) - z(5.0))))
cap = 500.0
for p in (0.97, 0.98):
    C = int(cap / p); f = math.ceil(7 * C * p * (1 - p) - 1e-9) / 100
    print(' capacity: NO at %.2f -> %d contracts under the $500 worst-case cap; gross win if the tail never happens $%.2f, fee $%.2f' % (p, C, C * (1 - p), f))
