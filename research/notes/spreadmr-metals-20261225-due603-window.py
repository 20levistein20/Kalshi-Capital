"""CROSSTENOR year-end structure: which commodity series share the Dec 31 close, and what do the recorded frames say
about the executable gaps net of taker fees?  Also the interim check of CROSSTENOR-603 kill test 1 (not edited; its rule is
reproduced here verbatim from its Kill-condition section).

Run:  python3 -I research/notes/crosstenor-604-yearend-2026-12-22.py      (read-only; no network; deterministic)
Reads only data/snaps/*/*.json.gz.  Nothing under data/ is touched.  Every number quoted in the idea file is printed here.

Rule of this script (fixed before any outcome was looked at; there are no settled outcomes to look at):
 - one expiry = one independent observation; frames are correlated inside an expiry and are reported as frames only to show depth.
 - fee per leg = ceil_to_cent(0.07*C*p*(1-p)); C = min(displayed size on both legs, 30); 'executable' requires C >= 10 on BOTH legs.
 - the DIRY NO ask = 1 - DIRY yes bid (size = yes-bid size); snaps keep no nb/na sizes, so sizes are derived from the opposite side.
"""
import gzip, glob, json, math, os, sys, re, datetime, collections
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

R = '/home/claude/kalshi-capital'
FILES = sorted(glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz')))
UTC = datetime.timezone.utc


def fee(p, c):
    if c <= 0:
        return 0.0
    raw = 0.07 * c * p * (1 - p)
    return math.ceil(raw * 100 - 1e-9) / 100.0 if raw > 0 else 0.0


def T(ts):
    return datetime.datetime.fromtimestamp(ts, UTC)


frames = []
for f in FILES:
    d = json.load(gzip.open(f))
    mk = {m['id']: m for m in d['markets']}
    frames.append({'ts': d['ts'], 'mk': mk, 'perps': d['perps'], 'f': f})
print(f'frames: {len(frames)}  first {T(frames[0]["ts"]):%Y-%m-%d %H:%MZ}  last {T(frames[-1]["ts"]):%Y-%m-%d %H:%MZ}')
days = sorted({T(x['ts']).date() for x in frames})
print('UTC days with frames:', ', '.join(f'{d:%m-%d}({sum(1 for x in frames if T(x["ts"]).date()==d)})' for d in days))
wk = [x for x in frames if T(x['ts']).weekday() < 5]
print(f'weekday (Mon-Fri UTC) frames: {len(wk)}; weekend frames: {len(frames)-len(wk)}')

# ---------------------------------------------------------------- 1. inventory per commodity series
COM = r'^KX(GOLD|SILVER|WTI|BRENT|NATGAS|COPPER)'
inv = collections.OrderedDict()
for i, x in enumerate(frames):
    for m in x['mk'].values():
        if re.match(COM, m['series']):
            s = inv.setdefault(m['series'], {'frames': set(), 'events': {}})
            s['frames'].add(i)
            s['events'][m['event']] = m['close']
print('\n## 1. Same-close structure: series, events, close (UTC), frames recorded')
print('series'.ljust(16), 'events (close UTC)'.ljust(70), 'frames')
for s in sorted(inv):
    ev = ', '.join(f"{e.split(':')[1].split('-',1)[1]} {T(c):%m-%d %H:%M}" for e, c in sorted(inv[s]['events'].items(), key=lambda kv: kv[1]))
    print(s.ljust(16), ev[:68].ljust(70), len(inv[s]['frames']))

# group by (underlying, close) -> list of series
UND = {'GOLD': 'GOLD', 'SILVER': 'SILVER', 'WTI': 'WTI', 'BRENT': 'BRENT', 'NATGAS': 'NATGAS', 'COPPER': 'COPPER'}
grp = collections.defaultdict(set)
for s, v in inv.items():
    u = re.match(COM, s).group(1)
    for e, c in v['events'].items():
        grp[(u, c)].add(s)
print('\n## 1b. (underlying, close) groups holding >= 2 series (candidates for a same-close relation)')
for (u, c), ss in sorted(grp.items(), key=lambda kv: (kv[0][0], kv[0][1])):
    if len(ss) >= 2:
        print(f'{u:7s} {T(c):%m-%d %H:%MZ}  {sorted(ss)}')

# ---------------------------------------------------------------- 2. CROSSTENOR-603 test 1, interim
MON = 'K:KXGOLDMON-26DEC3117-T'
DIRY = 'K:KXGOLDDIRY-26DEC31H1700-T'


def mk(x, pre, k):
    return x['mk'].get(pre + k)


def mid(m):
    return None if (m is None or m['yb'] is None or m['ya'] is None or m['ya'] <= m['yb'] and False) else (m['yb'] + m['ya']) / 2


def zone_pair(x, km, kd):
    """buy MON YES >km at ask + DIRY NO >kd at 1-yb(DIRY).  returns dict or None."""
    a = mk(x, MON, km); b = mk(x, DIRY, kd)
    if a is None or b is None or a['ya'] is None or b['yb'] is None or a['yas'] is None or b['ybs'] is None:
        return None
    pa = a['ya']; pb = 1 - b['yb']
    if not (0 < pa < 1) or not (0 < pb < 1):
        return None
    c = min(a['yas'], b['ybs'], 30)
    if c < 1:
        return dict(gross=1 - pa - pb, c=c, net=None, ex=False)
    cfee = fee(pa, c) + fee(pb, c)
    return dict(gross=1 - pa - pb, c=c, net=(1 - pa - pb) - cfee / c, ex=(c >= 10), pa=pa, pb=pb, sa=a['yas'], sb=b['ybs'])


def interp_gap(x):
    """DIRY mid at 3600 minus MON mid interpolated at 3600 between 3566.99 and 3606.99."""
    d = mk(x, DIRY, '3600'); a = mk(x, MON, '3566.99'); b = mk(x, MON, '3606.99')
    if None in (d, a, b) or None in (d['yb'], d['ya'], a['yb'], a['ya'], b['yb'], b['ya']):
        return None
    ma = (a['yb'] + a['ya']) / 2; mb = (b['yb'] + b['ya']) / 2
    w = (3600 - 3566.99) / (3606.99 - 3566.99)
    return (d['yb'] + d['ya']) / 2 - (ma + w * (mb - ma))


def summarize(sub, label):
    rows = [(x, zone_pair(x, '3606.99', '3600'), interp_gap(x)) for x in sub]
    have = [r for r in rows if r[1] is not None and r[1]['net'] is not None]
    nets = np.array([r[1]['net'] for r in have]) if have else np.array([])
    gaps = np.array([r[2] for r in rows if r[2] is not None])
    ex = [r for r in have if r[1]['ex']]
    print(f'\n[{label}] frames {len(sub)}; frames with both rungs quoted {len(have)}; executable (C>=10 both legs) {len(ex)} '
          f'({(len(ex)/len(sub) if sub else float("nan")):.2f} of all frames; {(len(ex)/len(have) if have else float("nan")):.2f} of quoted)')
    if len(nets):
        print(f'   net edge c/ct at C=min(sizes,30), all quoted frames: median {100*np.median(nets):+.2f}  min {100*nets.min():+.2f}  max {100*nets.max():+.2f}  >=+3c in {int((nets>=0.03).sum())}/{len(nets)}  >0 in {int((nets>0).sum())}')
        gr = np.array([r[1]['gross'] for r in have])
        print(f'   gross c/ct: median {100*np.median(gr):+.2f} min {100*gr.min():+.2f} max {100*gr.max():+.2f}')
        cs = np.array([r[1]['c'] for r in have])
        print(f'   executable size C (min of both legs, cap 30): median {np.median(cs):.1f}  p25 {np.percentile(cs,25):.1f}  max {cs.max():.1f}')
    if ex:
        ne = np.array([r[1]['net'] for r in ex])
        print(f'   among executable frames: median net {100*np.median(ne):+.2f}c  min {100*ne.min():+.2f}  max {100*ne.max():+.2f}')
    if len(gaps):
        print(f'   DIRY-minus-MON(interp) mid gap at 3600, n={len(gaps)}: median {100*np.median(gaps):+.2f}c  mean {100*gaps.mean():+.2f}  min {100*gaps.min():+.2f}  max {100*gaps.max():+.2f}')
    return have, ex, gaps


print('\n## 2. CROSSTENOR-603 kill test 1, interim (rule copied from its Kill-condition section 1)')
print('   rule: kill if median net edge of the 3606.99/3600 zone pair (fees at C=min(sizes,30)) < +3c, OR fewer than half of frames show >=10 contracts on both legs,')
print('         OR the median DIRY-minus-MON mid gap at 3600 < 3c.  Window named: weekday frames Mon Dec 21 - Wed Dec 23 (about 140 frames); only part of it exists yet.')
sub_all = frames
sub_wd = [x for x in frames if datetime.datetime(2026, 12, 21, 0, 0, tzinfo=UTC) <= T(x['ts']) < datetime.datetime(2026, 12, 24, 0, 0, tzinfo=UTC)]  # ONLY CHANGE vs crosstenor-604-yearend-2026-12-22.py: end of the 603 test-1 window (Mon Dec 21 - Wed Dec 23, UTC)
sub_old = [x for x in frames if T(x['ts']) < datetime.datetime(2026, 12, 21, 0, 0, tzinfo=UTC)]
summarize(sub_old, 'Dec 19 23:36Z - Dec 20 24:00Z (603 original weekend sample)')
h_all = summarize(sub_wd, 'Dec 21 00:00Z -> last frame (window of test 1, so far)')
sub_wd2 = [x for x in sub_wd if 6 <= T(x['ts']).hour < 22 or T(x['ts']).day == 21]
summarize([x for x in sub_wd if T(x['ts']).day == 21], 'Dec 21 only (full Monday UTC day)')
summarize([x for x in sub_wd if T(x['ts']).day == 22], 'Dec 22 only')

# perp reference gold level through the window, and where each strike sits
print('\n## 2b. gold perp ref (S = ref/cs) and the 3600/3606.99 rung quotes, every 8th frame from Dec 20')
print('time'.ljust(13), 'S'.rjust(8), 'MON3606.99 bid/ask (size)'.ljust(28), 'MON3566.99'.ljust(20), 'DIRY3600 bid/ask (size)'.ljust(28), 'DIRY3700')
for i, x in enumerate(frames):
    if i % 8 != 0 or T(x['ts']) < datetime.datetime(2026, 12, 20, 0, 0, tzinfo=UTC):
        continue
    p = x['perps'].get('P:KXGOLDPERP')
    S = p['ref'] / p['cs'] if p else float('nan')

    def q(pre, k, side='ask'):
        m = mk(x, pre, k)
        if m is None:
            return 'absent'
        return f"{m['yb']}/{m['ya']} ({m['ybs']:.0f}/{m['yas']:.0f})"
    print(f'{T(x["ts"]):%m-%d %H:%MZ}', f'{S:8.1f}', q(MON, '3606.99').ljust(28), q(MON, '3566.99').ljust(20), q(DIRY, '3600').ljust(28), q(DIRY, '3700'))

# ---------------------------------------------------------------- 3. all gold MON-vs-DIRY zone pairs and reverse, every strike combination
print('\n## 3. every gold MON/DIRY strike combination, both directions, same-instant quotes (sum of asks < 1 or net after fees)')


def strikes(pre, x):
    out = []
    for k, m in x['mk'].items():
        if k.startswith(pre):
            out.append((float(k[len(pre):]), {kk: m.get(kk) for kk in ('yb', 'ya', 'ybs', 'yas')}))
    return sorted(out)


def mon_p(ms, k):
    """MON ladder mid probability P(S>k), linear interpolation between recorded two-sided rungs; None if outside."""
    pts = [(kk, (m['yb'] + m['ya']) / 2) for kk, m in ms if m['yb'] is not None and m['ya'] is not None]
    for (k1, p1), (k2, p2) in zip(pts, pts[1:]):
        if k1 <= k <= k2:
            return p1 + (p2 - p1) * (k - k1) / (k2 - k1)
    return None


WMAX = 40.0
best_by_frame = []
cnt = collections.Counter()
for x in sub_wd:
    best = None
    ms = strikes(MON, x); ds = strikes(DIRY, x)
    for km, a in ms:
        for kd, b in ds:
            for direction in ('MONyes_DIRYno', 'DIRYyes_MONno'):
                if direction == 'MONyes_DIRYno':
                    if km < kd or km - kd > WMAX:
                        continue
                    if a['ya'] is None or b['yb'] is None or a['yas'] is None or b['ybs'] is None:
                        continue
                    pa, pb, sa, sb = a['ya'], 1 - b['yb'], a['yas'], b['ybs']
                    lo, hi = kd, km
                else:
                    if kd < km or kd - km > WMAX:
                        continue
                    if b['ya'] is None or a['yb'] is None or b['yas'] is None or a['ybs'] is None:
                        continue
                    pa, pb, sa, sb = b['ya'], 1 - a['yb'], b['yas'], a['ybs']
                    lo, hi = km, kd
                if not (0 < pa < 1 and 0 < pb < 1):
                    continue
                c = min(sa, sb, 30)
                if c < 10:
                    continue
                net = (1 - pa - pb) - (fee(pa, c) + fee(pb, c)) / c
                pl, ph = mon_p(ms, lo), mon_p(ms, hi)
                pz = (pl - ph) if (pl is not None and ph is not None) else float('nan')
                cnt[direction, 'exec_pairs'] += 1
                if net > 0:
                    cnt[direction, 'net>0'] += 1
                if net >= 0.03:
                    cnt[direction, 'net>=3c'] += 1
                ev = net - pz * (1 - 0.0) if pz == pz else float('nan')   # lose ~$1 less nothing in the zone: loss ~ (cost) -> approx pz*1
                key = (net, direction, km, kd, hi - lo, c, pa + pb, pz)
                if best is None or key > best:
                    best = key
    best_by_frame.append(best)
print(f'window frames {len(sub_wd)}; zone width capped at ${WMAX:.0f} (one MON step); frames with >= 1 executable (C>=10 both legs) pair: {sum(1 for b in best_by_frame if b)}')
print('counts of (frame, strike-pair) executable pairs / net>0 / net>=+3c:', dict(cnt))
bb = [b for b in best_by_frame if b]
if bb:
    nn = np.array([b[0] for b in bb])
    print(f'best net per frame (before zone-loss probability): median {100*np.median(nn):+.2f}c  max {100*nn.max():+.2f}c  frames with best net >= +3c: {int((nn>=0.03).sum())} of {len(bb)}')
    print('   best-pair list by frame (UTC, net c, direction, Kmon, Kdiry, zone$, C, zone prob from MON mids):')
    for x, b in zip(sub_wd, best_by_frame):
        if b and (T(x['ts']).hour % 4 == 0 and T(x['ts']).minute < 30 or T(x['ts']) > datetime.datetime(2026, 12, 22, 3, 0, tzinfo=UTC)):
            print(f'   {T(x["ts"]):%m-%d %H:%MZ} {100*b[0]:+6.1f}  {b[1]:14s} {b[2]:8.2f} {b[3]:7.0f}  ${b[4]:5.1f}  C={b[5]:4.0f}  pz={100*b[7]:.1f}%')
    zw = collections.Counter()
    for b in bb:
        if b[0] >= 0.03:
            zw[(b[1], round(b[4]))] += 1
    print('   zone widths of the frame-best pairs with net >= +3c:', dict(zw))

# gap vs spot level: is the 3600 gap an artefact of where S sits relative to the rung?
gx = []
for x in sub_wd:
    g = interp_gap(x); p = x['perps'].get('P:KXGOLDPERP')
    if g is not None and p:
        gx.append((p['ref'] / p['cs'], g, x['ts']))
if len(gx) > 5:
    a = np.array([(s_, g_) for s_, g_, _ in gx])
    print(f'\ncorr(gap at 3600, perp S) over {len(a)} weekday frames: {np.corrcoef(a[:,0], a[:,1])[0,1]:+.2f}   (S range {a[:,0].min():.0f}-{a[:,0].max():.0f})')

# mark-to-market round trip of the zone pair 3606.99 / 3600 (taker in, taker out at the opposite side), exit at t+k frames
print('\n## 3b. round trip of the 3606.99/3600 zone pair marked out at the bids: pnl = [bid_MON(t2) + (1-ask_DIRY(t2))] - [ask_MON(t1) + (1-bid_DIRY(t1))] - fees(entry,exit)  at C=10')


def rt(x1, x2, C=10):
    a1 = mk(x1, MON, '3606.99'); b1 = mk(x1, DIRY, '3600'); a2 = mk(x2, MON, '3606.99'); b2 = mk(x2, DIRY, '3600')
    if None in (a1, b1, a2, b2):
        return None
    if None in (a1['ya'], b1['yb'], a2['yb'], b2['ya'], a1['yas'], b1['ybs']):
        return None
    if min(a1['yas'], b1['ybs']) < C:
        return None
    pe_a, pe_b = a1['ya'], 1 - b1['yb']
    px_a, px_b = a2['yb'], 1 - b2['ya']
    f = fee(pe_a, C) + fee(pe_b, C) + fee(px_a, C) + fee(px_b, C)
    return ((px_a + px_b) - (pe_a + pe_b)) - f / C


for k, lab in ((8, '4 h'), (24, '12 h'), (48, '24 h')):
    res = []
    for i, x in enumerate(frames):
        if T(x['ts']) < datetime.datetime(2026, 12, 21, 0, 0, tzinfo=UTC) or i + k >= len(frames):
            continue
        r = rt(x, frames[i + k])
        if r is not None:
            res.append(r)
    if res:
        r = np.array(res)
        print(f'exit {lab} later: n entries {len(r)} (overlapping frames of ONE gold path; independent observations = 1)  median {100*np.median(r):+.2f}c  mean {100*r.mean():+.2f}  min {100*r.min():+.2f}  max {100*r.max():+.2f}  share>0 {np.mean(r>0):.2f}')
lastf = frames[-1]
res = [(T(x['ts']), rt(x, lastf)) for x in frames if T(x['ts']) >= datetime.datetime(2026, 12, 21, 0, 0, tzinfo=UTC)]
res = [(t, r) for t, r in res if r is not None]
if res:
    print('entry -> last frame (%s):' % f'{T(lastf["ts"]):%m-%d %H:%MZ}', f'n {len(res)}  median {100*np.median([r for t, r in res]):+.2f}c  max {100*max(r for t, r in res):+.2f}c  min {100*min(r for t, r in res):+.2f}c')

# ---------------------------------------------------------------- 4. fitted centre / width of each gold ladder, per frame
print('\n## 4. free-centre lognormal fit  P(S>K)=Phi((ln c - ln K)/w) per ladder; anchors: greater rungs, mid .03-.97, spread<=5c, >=4 anchors')


def fit(x, ser_pre, close_ts):
    pts = []
    for k, m in strikes(ser_pre, x):
        if m['yb'] is None or m['ya'] is None or m['ya'] - m['yb'] > 0.05:
            continue
        md = (m['yb'] + m['ya']) / 2
        if 0.03 <= md <= 0.97:
            pts.append((k, md))
    if len(pts) < 4:
        return None
    K = np.array([p[0] for p in pts]); y = np.array([p[1] for p in pts])
    best = None
    for c0 in (K[np.argmin(abs(y - .5))],):
        r = least_squares(lambda th: norm.cdf((th[0] - np.log(K)) / th[1]) - y, [np.log(c0), 0.05],
                          bounds=([np.log(c0) - 0.3, 0.002], [np.log(c0) + 0.3, 0.6]))
        best = r
    rms = float(np.sqrt(np.mean(best.fun ** 2)))
    return math.exp(best.x[0]), float(best.x[1]), rms, len(pts)


rows = []
for x in frames:
    fm = fit(x, MON, 0); fd = fit(x, DIRY, 0)
    p = x['perps'].get('P:KXGOLDPERP')
    S = p['ref'] / p['cs'] if p else float('nan')
    Tdays = (1798754400.0 - x['ts']) / 86400.0   # 2026-12-31 22:00Z
    rows.append((x['ts'], S, fm, fd, Tdays))
close_ts = datetime.datetime(2026, 12, 31, 22, 0, tzinfo=UTC).timestamp()
print('per UTC day (mean over frames with a valid fit on BOTH ladders, rms<=3c):')
byd = collections.defaultdict(list)
for ts, S, fm, fd, td in rows:
    if fm and fd and fm[2] <= 0.03 and fd[2] <= 0.03:
        byd[T(ts).date()].append((S, fm[0], fd[0], fm[1] / math.sqrt(max(close_ts - ts, 1) / 86400 / 365), fd[1] / math.sqrt(max(close_ts - ts, 1) / 86400 / 365), fm[2], fd[2]))
print('day   n   S_perp   c_MON    c_DIRY   DIRY-MON($)  DIRY-S($)  MON-S($)  iv_MON   iv_DIRY  rms_MON rms_DIRY')
for d, v in sorted(byd.items()):
    a = np.array(v)
    print(f'{d:%m-%d} {len(v):3d} {a[:,0].mean():8.1f} {a[:,1].mean():8.1f} {a[:,2].mean():8.1f}  {(a[:,2]-a[:,1]).mean():8.1f}   {(a[:,2]-a[:,0]).mean():8.1f}  {(a[:,1]-a[:,0]).mean():8.1f}  {a[:,3].mean():.3f}  {a[:,4].mean():.3f}   {100*a[:,5].mean():.2f}c  {100*a[:,6].mean():.2f}c')
valid = [(ts, S, fm, fd) for ts, S, fm, fd, td in rows if fm and fd and fm[2] <= 0.03 and fd[2] <= 0.03]
print(f'valid both-ladder fits: {len(valid)} of {len(rows)} frames')
if valid:
    g = np.array([fd[0] - fm[0] for ts, S, fm, fd in valid])
    print(f'DIRY centre minus MON centre ($): median {np.median(g):.1f}  min {g.min():.1f}  max {g.max():.1f}')
    # last 24 valid frames in time order for the trajectory
    for ts, S, fm, fd in valid[-6:]:
        print(f'   {T(ts):%m-%d %H:%MZ} S {S:.1f} cMON {fm[0]:.1f} cDIRY {fd[0]:.1f} (anch {fm[3]}/{fd[3]})')

# ---------------------------------------------------------------- 5. generic same-close lock scan (A YES >K1 + B NO >K2, K1 <= K2: payoff >= $1 if A and B read the same number)
print('\n## 5. same-close lock scan, every recorded frame (107), both directions, K1 <= K2, taker fees at C = min(sizes, 30), executable = C >= 10 on both legs')
PAIRS = [
    ('GOLD  MON/DIRY (Dec31 22:00Z, Pyth 1OZGOLD vs Pyth XAU/USD)', 'K:KXGOLDMON-26DEC3117-T', 'K:KXGOLDDIRY-26DEC31H1700-T'),
    ('DIESEL MON/YE  (Dec31, AAA diesel vs "Diesel Price")', 'K:KXDIESELMON-26DEC31-T', 'K:KXDIESELYE-26DEC31-T'),
]


def lock_scan(label, pa, pb, frames_):
    c = collections.Counter(); best = None; per_frame_any = 0; per_frame_exec = 0
    first_hit = []
    for x in frames_:
        A = strikes(pa, x); B = strikes(pb, x)
        anyg = anye = False
        for (A_, B_, tag) in ((A, B, 'A_yes+B_no'), (B, A, 'B_yes+A_no')):
            for k1, m1 in A_:
                for k2, m2 in B_:
                    if k1 > k2:
                        continue
                    if m1['ya'] is None or m2['yb'] is None or m1['yas'] is None or m2['ybs'] is None:
                        continue
                    p1, p2 = m1['ya'], 1 - m2['yb']
                    if not (0 < p1 < 1 and 0 < p2 < 1):
                        continue
                    c['pairs'] += 1
                    g = 1 - p1 - p2
                    if g > 1e-9:
                        c['gross>0'] += 1; anyg = True
                    C = min(m1['yas'], m2['ybs'], 30)
                    if C >= 10:
                        net = g - (fee(p1, C) + fee(p2, C)) / C
                        c['exec'] += 1
                        if net > 1e-9:
                            c['net>0 exec'] += 1; anye = True
                            key = (net, T(x['ts']), tag, k1, k2, C, p1, p2, g)
                            if best is None or key[0] > best[0]:
                                best = key
                            first_hit.append(key)
        per_frame_any += anyg; per_frame_exec += anye
    print(f'\n{label}: frames {len(frames_)}; strike-pair-frames {c["pairs"]}; gross>0 {c["gross>0"]} (in {per_frame_any} frames); executable pairs {c["exec"]}; net>0 executable {c["net>0 exec"]} (in {per_frame_exec} frames)')
    if best:
        n, t, tag, k1, k2, C, p1, p2, g = best
        print(f'   best: net {100*n:+.2f}c/ct at {t:%m-%d %H:%MZ} {tag} K1={k1} K2={k2} C={C:.0f} cost {p1+p2:.2f} gross {100*g:.1f}c')
    return first_hit


hits = {}
for lab, pa, pb in PAIRS:
    hits[lab] = lock_scan(lab, pa, pb, frames)
dh = hits[PAIRS[1][0]]
if dh:
    print('\nDIESEL net>0 executable frames (time, tag, K1, K2, C, cost, net c):')
    seen = collections.OrderedDict()
    for n, t, tag, k1, k2, C, p1, p2, g in dh:
        seen.setdefault((t.strftime('%m-%d %H:%MZ'), tag, k1, k2), (C, p1 + p2, n))
    for k, v in list(seen.items())[:40]:
        print('  ', k, f'C={v[0]:.0f} cost {v[1]:.2f} net {100*v[2]:+.2f}c')
    print(f'   distinct (frame, pair) hits {len(seen)}; distinct frames {len({k[0] for k in seen})}; distinct UTC days {len({k[0][:5] for k in seen})}')

gh = hits[PAIRS[0][0]]
print('\nGOLD MON/DIRY executable net>0 hits (A=MON, B=DIRY): by UTC day and strike pair')
by = collections.defaultdict(list)
for n, t, tag, k1, k2, C, p1, p2, g in gh:
    by[(t.strftime('%m-%d'), tag, k1, k2)].append((n, C, p1 + p2, t))
print('day   tag          K1(yes leg)  K2(no leg)  frames  median net c  max net c  max C  cost range')
for k, v in sorted(by.items()):
    nn = [a[0] for a in v]; cc = [a[1] for a in v]; cost = [a[2] for a in v]
    print(f'{k[0]} {k[1]:11s} {k[2]:10.2f} {k[3]:10.0f} {len(v):6d} {100*np.median(nn):+9.2f} {100*max(nn):+9.2f} {max(cc):6.0f}  {min(cost):.2f}-{max(cost):.2f}')
last_t = T(frames[-1]['ts'])
print('frames in which any gold hit exists, by UTC day:', dict(collections.Counter(t.strftime('%m-%d') for t in {a[3] for v in by.values() for a in v})))
print('hits in the last 12 frames (Dec 22 00:00Z -> 05:58Z):', sum(1 for v in by.values() for a in v if a[3] >= datetime.datetime(2026, 12, 22, 0, 0, tzinfo=UTC)))
print('NOTE: a K1<K2 hit is a lock only if both ladders read the same close within K2-K1; the DIRY symbol is Metal.XAU/USD, MON is Metal.Index.1OZGOLD/USD.')

print('\n## 2c. 603 zone pair 3606.99/3600 by 6-hour UTC block (frames; quoted; executable C>=10; median net c at C=min(sizes,30); median gap at 3600 c; S range)')
blk = collections.defaultdict(list)
for x in sub_wd:
    t = T(x['ts']); blk[(t.date(), t.hour // 6)].append(x)
for (d, h), xs in sorted(blk.items()):
    z = [zone_pair(x, '3606.99', '3600') for x in xs]
    q = [v for v in z if v and v['net'] is not None]
    ex = [v for v in q if v['ex']]
    g = [interp_gap(x) for x in xs]; g = [v for v in g if v is not None]
    Ss = [x['perps']['P:KXGOLDPERP']['ref'] / x['perps']['P:KXGOLDPERP']['cs'] for x in xs]
    print(f'{d:%m-%d} {h*6:02d}-{h*6+6:02d}Z frames {len(xs):2d} quoted {len(q):2d} exec {len(ex):2d}  median net {100*np.median([v["net"] for v in q]) if q else float("nan"):+6.2f}c  median gap {100*np.median(g) if g else float("nan"):+6.2f}c  S {min(Ss):.0f}-{max(Ss):.0f}')
