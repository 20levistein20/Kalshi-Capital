#!/usr/bin/env python3
"""OVERREACT-824: does the day-ahead AAA daily ladder (KXAAAGASD, KXDIESELD) move its centre with SAME-DAY wholesale
(RBOB / diesel perp) by more than retail pass-through can deliver?  Measurement half only (what the recorded frames and
the AAA print fixture can say today).  Read-only on data/ and on research/notes/passthrough-406-fixture-2026-12-22.json.
No network, no Kalshi call, deterministic (seeded bootstrap).
Run:  python3 -I research/notes/overreact_2026_12_22b_aaa_reflex.py > research/notes/overreact_2026_12_22b_aaa_reflex.out.txt
Pre-registration of the forward test is in research/ideas/OVERREACT-824.md and was written BEFORE the 12-22 print was known
to the author (the 12-22 D print is not in the ledger and the author could not fetch it).
"""
import datetime, glob, gzip, json, math, os, random, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
UTC = datetime.timezone.utc
def iso(ts): return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')
def out(*a): print(*a); sys.stdout.flush()

SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
CAND = json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))['candles']
FIX = json.load(open(os.path.join(R, 'research', 'notes', 'passthrough-406-fixture-2026-12-22.json')))
out('frames %d, %s to %s' % (len(SN), iso(SN[0]['ts']), iso(SN[-1]['ts'])))

# ---------------------------------------------------------------- A. ladder centre per frame
SPREAD_MAX = 0.05
def centre(rungs):
    """0.5 crossing of YES mid between two ADJACENT two-sided rungs (strike gap <= 0.011); None otherwise.
    Also returns the local slope (probability per dollar) between those two rungs."""
    pts = sorted(rungs)
    for (k1, m1), (k2, m2) in zip(pts, pts[1:]):
        if m1 > 0.5 >= m2 and k2 - k1 <= 0.011:
            c = k1 + (k2 - k1) * (m1 - 0.5) / (m1 - m2)
            return c, (m1 - m2) / (k2 - k1)
    return None, None

PERP = {'KXAAAGASD': 'KXRBOBFUTURE', 'KXDIESELD': 'KXDIESELFUTURE'}
rows = {}   # event -> list of dict
for s in SN:
    ts = s['ts']
    byev = {}
    for m in s['markets']:
        if m['series'] in PERP and m.get('yb') is not None and m.get('ya') is not None and (m['ya'] - m['yb']) <= SPREAD_MAX:
            byev.setdefault((m['series'], m['event']), []).append((m['strike']['floor'], (m['yb'] + m['ya']) / 2))
    for (ser, ev), r in byev.items():
        c, sl = centre(r)
        p = s['perps'].get('P:' + PERP[ser])
        W = (p['ref'] / p['cs']) if p and p.get('ref') else None
        opn = bool(p and p.get('open'))
        rows.setdefault((ser, ev), []).append(dict(ts=ts, c=c, sl=sl, W=W, open=opn, n=len(r)))

out('\nA. centre of each daily AAA ladder per frame (c = 0.5 crossing of two-sided mids; W = wholesale perp ref/cs, $/gal)')
for (ser, ev), L in sorted(rows.items(), key=lambda kv: kv[1][0]['ts']):
    ok = [x for x in L if x['c'] is not None and x['W'] is not None]
    out('%s %s: %d frames, %d with a centre, perp open in %d' % (ser, ev, len(L), len(ok), sum(1 for x in ok if x['open'])))
    for x in ok[::3]:
        out('   %s  c=%.4f  W=%.4f  slope=%.0f/$  rungs=%d  open=%d' % (iso(x['ts']), x['c'], x['W'], x['sl'], x['n'], x['open']))

# ---------------------------------------------------------------- B. market reflex slope
out('\nB. market reflex: centre change per $ of same-day wholesale change')
def event_slope(ser, ev):
    L = [x for x in rows[(ser, ev)] if x['c'] is not None and x['W'] is not None]
    if len(L) < 6: return None
    first, last = L[0], L[-1]
    dc = last['c'] - first['c']; dW = last['W'] - first['W']
    # frame-to-frame regression through the origin, perp-open frames only
    xs, ys = [], []
    for a, b in zip(L, L[1:]):
        if a['open'] and b['open'] and b['ts'] - a['ts'] < 5400:
            xs.append(b['W'] - a['W']); ys.append(b['c'] - a['c'])
    xs, ys = np.array(xs), np.array(ys)
    beta = float((xs * ys).sum() / (xs * xs).sum()) if len(xs) and (xs * xs).sum() > 0 else float('nan')
    return dict(first=first, last=last, dc=dc, dW=dW, beta_total=(dc / dW if abs(dW) > 1e-9 else float('nan')), beta_fd=beta, nfd=len(xs),
                width=None)
S = {}
for (ser, ev) in sorted(rows, key=lambda k: rows[k][0]['ts']):
    r = event_slope(ser, ev)
    if r is None:
        out('%s %s: fewer than 6 frames with a centre -> skipped' % (ser, ev)); continue
    S[(ser, ev)] = r
    out('%s %s: centre %.4f (%s) -> %.4f (%s): dc=%+.4f $/gal (%+.2f c); wholesale %.4f -> %.4f: dW=%+.4f (%+.2f c); beta_total=%.3f; beta_frame_diff=%.3f (n=%d perp-open frame pairs)'
        % (ser, ev, r['first']['c'], iso(r['first']['ts']), r['last']['c'], iso(r['last']['ts']), r['dc'], r['dc'] * 100,
           r['first']['W'], r['last']['W'], r['dW'], r['dW'] * 100, r['beta_total'], r['beta_fd'], r['nfd']))

# ---------------------------------------------------------------- C. AAA daily series (fixture) : unconditional day-ahead change statistics
out('\nC. AAA national average, consecutive-day changes from the PASSTHROUGH-406 fixture (WebFetch transcriptions; 62 of 119 dates single-source)')
vals = {}
for r in FIX['aaa']:
    vals.setdefault(r['date'], []).append(r['value'])
ser = {}
for d, v in vals.items():
    ser[datetime.date.fromisoformat(d)] = float(np.median(v))
ds = sorted(ser)
pairs = [(b, (ser[b] - ser[a]) * 100) for a, b in zip(ds, ds[1:]) if (b - a).days == 1 and b >= datetime.date(2026, 3, 1)]
ch = np.array([c for _, c in pairs])
out('consecutive-day changes since 2026-03-01: n=%d, mean %+.3f c, sd %.3f c, median abs %.3f c, max abs %.3f c' % (len(ch), ch.mean(), ch.std(ddof=1), np.median(abs(ch)), abs(ch).max()))
pm = {b: c for b, c in pairs}
tr = [(pm[b], pm[b + datetime.timedelta(days=1)]) for b in pm if b + datetime.timedelta(days=1) in pm]
if len(tr) >= 5:
    x = np.array([t[0] for t in tr]); y = np.array([t[1] for t in tr])
    rho = float(np.corrcoef(x, y)[0, 1])
    out('lag-1 autocorrelation of consecutive daily changes: rho=%.3f over %d adjacent change-pairs (SE about %.2f)' % (rho, len(tr), 1 / math.sqrt(len(tr))))
    out('   change on day t+1 regressed on change on day t: slope %.3f' % (float((x - x.mean()) @ (y - y.mean()) / ((x - x.mean()) ** 2).sum())))
if len(tr) >= 5:
    b1 = float((x - x.mean()) @ (y - y.mean()) / ((x - x.mean()) ** 2).sum()); a1 = y.mean() - b1 * x.mean()
    res = y - (a1 + b1 * x)
    out('AR(1) on consecutive changes: residual sd %.3f c vs unconditional sd of the next-day change %.3f c (so a momentum anchor carries about %.1f c of error; the recorded closing ladders imply a width of 0.2-0.4 c)' % (res.std(ddof=2), y.std(ddof=1), res.std(ddof=2)))
# one-day pass-through: AAA change on day b (print b minus print b-1) on the NYH conventional spot change of day b-1 (close of b-1 minus
# the previous business day).  Wholesale of day b-1 is public before the ladder for day b stops trading (midnight ET).
nyh = {}
for wk, vals5 in FIX['nyh_conventional_daily']['rows']:
    d0 = datetime.date.fromisoformat(wk)
    for k, v in enumerate(vals5):
        if v is not None: nyh[d0 + datetime.timedelta(days=k)] = v
def prev_bd(d):
    for k in range(1, 5):
        e = d - datetime.timedelta(days=k)
        if e in nyh: return e
    return None
xs, ys, dts = [], [], []
for b, c in pairs:
    a = b - datetime.timedelta(days=1)
    pa = prev_bd(a) if a in nyh else None
    if a in nyh and pa is not None and (a - pa).days <= 3:
        xs.append((nyh[a] - nyh[pa]) * 100); ys.append(c); dts.append(b)
xs, ys = np.array(xs), np.array(ys)
out('\nC2. one-day pass-through, NYH conventional spot change on b-1 (cents/gal) -> AAA change on b (cents): n=%d pairs' % len(xs))
if len(xs) >= 8:
    xc = xs - xs.mean()
    slope = float(xc @ (ys - ys.mean()) / (xc @ xc))
    rng = random.Random(824); bs = []
    idx = list(range(len(xs)))
    for _ in range(4000):
        # block bootstrap, blocks of 3 consecutive pairs
        samp = []
        while len(samp) < len(xs):
            st = rng.randrange(len(xs)); samp += idx[st:st + 3]
        samp = samp[:len(xs)]
        xx = xs[samp]; yy = ys[samp]; xx0 = xx - xx.mean()
        if xx0 @ xx0 > 0: bs.append(float(xx0 @ (yy - yy.mean()) / (xx0 @ xx0)))
    lo, hi = np.percentile(bs, [5, 95])
    out('   OLS slope %.3f (AAA cents per wholesale cent, same-next-day); 90%% block-bootstrap [%.3f, %.3f]; corr %.2f; sd(x)=%.2f c, sd(y)=%.2f c'
        % (slope, lo, hi, float(np.corrcoef(xs, ys)[0, 1]), xs.std(ddof=1), ys.std(ddof=1)))
    out('   dates: %s ... %s' % (dts[0], dts[-1]))
else:
    out('   too few pairs')

# ---------------------------------------------------------------- D. realised prints vs ladder centres at the last frame (events with a known print)
out('\nD. last recorded centre vs the AAA print (prints from the fixture, page values; D-22 print not available to the author)')
PR = {'KXAAAGASD-26DEC21': datetime.date(2026, 12, 21), 'KXAAAGASD-26DEC20': datetime.date(2026, 12, 20), 'KXAAAGASD-26DEC22': datetime.date(2026, 12, 22)}
for (sr, ev), L in sorted(rows.items(), key=lambda kv: kv[1][0]['ts']):
    if sr != 'KXAAAGASD': continue
    key = ev.replace('K:', '')
    ok = [x for x in L if x['c'] is not None]
    d = PR.get(key)
    pr = ser.get(d) if d else None
    if ok:
        out('%s: last centre %.4f at %s (%d frames with centre); print %s' % (key, ok[-1]['c'], iso(ok[-1]['ts']), len(ok),
            ('%.4f -> centre minus print %+.2f c' % (pr, (ok[-1]['c'] - pr) * 100)) if pr else 'not in fixture'))
    else:
        out('%s: no frame with a centre' % key)
out('previous prints (fixture): ' + ', '.join('%s %.4f' % (d, ser[d]) for d in sorted(ser) if d >= datetime.date(2026, 12, 17)))
