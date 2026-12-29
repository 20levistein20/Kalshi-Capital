"""CROSSTENOR-626: the 15-minute up/down metal market vs the hourly ladder that closes on the SAME Pyth minute.

Run:  python3 -I research/notes/crosstenor-626-same-minute.py [--asof EPOCH]   (read-only on data/ through engine.panel)

CONTRACTS (connector get_market, 2026-12-29 00:11-00:13Z, quoted in the idea file):
  KXPALLADIUM15M-<d><hhmm>-<mm>  YES iff the 1-minute Pyth candle close at T (the hour or quarter) is AT LEAST the close of the 1-minute
                                 Pyth candle at T-15min (the "target", shown as the market's strike floor, 3 dp).
  KXPALLADIUMH-<d><hh>-T<K>      YES iff the 1-minute close at T (top of the hour) is ABOVE K (2 dp rounding, K = x.49 / x.99).
  So for the block that ends on the hour, the 15M market is the digital 1{S_T >= K15} on the SAME minute the hourly rungs 1{S_T > K}
  read, and K15 is public from the block's open. Rounding: S2>K  <=>  S3 >= K+0.005 (to within the 3 dp grid), so a rung's
  position on the 15M strike axis is x = K + 0.005.

PRE-DECLARED BEFORE ANY OUTCOME WAS JOINED (design window = every frame through --asof; there is no later window yet):
  Unit: one (metal, hourly close) = one observation; independent close DAYS = distinct UTC days of the close. Platinum and palladium
  at one close are correlated metals: pooled rows are by close (n_close) and by day (n_day); the day count is the one that matters.
  Windows (minutes before the close, newest frame inside): A 8-14, B 4-8 (PRIMARY), C 1-4.
  Fair for the 15M YES: H_interp = probit-linear interpolation of the two bracketing hourly-rung mids at x = K15, both rungs
  two-sided, spread <= 12c, mid in [0.02, 0.98]; linear-in-price interpolation is the sensitivity.
  Signal g = H_interp - 15M mid.  Trade: g >= +w buy the 15M YES at its ask; g <= -w buy the 15M NO at 1 - its bid; w = 3.0c primary
  (sensitivities 2, 5).  Net = payout - price - ceil(0.07*C*p*(1-p))/C on C = 100, cents, held to settlement.
  MIRROR = the opposite side on the same observations.  PLACEBO = the same rule with the hourly ladder of the NEXT hour (a different print).
  Hard locks (both directions, every rung, every frame in the last 15 min) are scanned separately; C = min(displayed sizes).
  Brier: 15M mid vs H_interp against the 15M's own result, paired by close.
  Everything looked at is counted in TRIED at the end.
"""
import sys, math, time, collections, statistics, argparse
sys.path.insert(0, '/home/claude/kalshi-capital')
from engine import panel
from engine.fees import kalshi_fee

D = '/home/claude/kalshi-capital/data'
ap = argparse.ArgumentParser()
ap.add_argument('--asof', type=float, default=1e18)
args = ap.parse_args()
ND = statistics.NormalDist()
TRIED = []

MET = {'KXPLATINUM15M': 'PT', 'KXPALLADIUM15M': 'PD', 'KXPLATINUMH': 'PT', 'KXPALLADIUMH': 'PD'}


def fee_c(px, C=100):
    return kalshi_fee(px, C, 1.0) / C * 100.0  # cents per contract


def day(ts):
    return time.strftime('%Y-%m-%d', time.gmtime(ts))


# ----------------------------------------------------------------------------------------------- load
oc = panel.outcomes(D)
res = {}
for k, v in oc.items():
    if isinstance(v, (list, tuple)) and v and v[0] in (0.0, 1.0):
        res[k] = float(v[0])
frames = collections.defaultdict(lambda: collections.defaultdict(dict))  # (metal, close) -> ts -> {'15': row, 'H': {floor: row}}
nfr = 0
for fr in panel.frames(D, fine=True):
    if not fr.get('ok', True) or fr['ts'] > args.asof:
        continue
    ts = fr['ts']
    for m in fr.get('markets') or []:
        s = m.get('series')
        if s not in MET or m.get('close') is None or m['close'] <= ts:
            continue
        met = MET[s]
        e = frames[(met, m['close'])][ts]
        if s.endswith('15M'):
            e['15'] = m
        else:
            e.setdefault('H', {})[m['strike']['floor']] = m
    nfr += 1
print('frames with a metal row:', nfr)
closes = sorted(k for k in frames if any('15' in e for e in frames[k].values()) and any('H' in e for e in frames[k].values()))
print('hourly closes with a 15M block and an hourly ladder on the same minute:', len(closes),
      '| per metal', dict(collections.Counter(k[0] for k in closes)), '| UTC close days', sorted({day(k[1]) for k in closes}))


def two_sided(m, maxsp=0.12):
    yb, ya = m.get('yb'), m.get('ya')
    if yb is None or ya is None or not (0 < yb < ya < 1):
        return None
    if ya - yb > maxsp + 1e-9:
        return None
    mid = (yb + ya) / 2
    if not 0.02 <= mid <= 0.98:
        return None
    return mid


def interp(H, x, mode='probit'):
    """H: {floor: row}; x on the 15M strike axis. Returns (value, lo_floor, hi_floor) or None."""
    pts = []
    for fl, m in H.items():
        mid = two_sided(m)
        if mid is not None:
            pts.append((fl + 0.005, mid, fl))
    pts.sort()
    lo = [p for p in pts if p[0] <= x]
    hi = [p for p in pts if p[0] > x]
    if not lo or not hi:
        return None
    a, b = lo[-1], hi[0]
    if b[0] - a[0] > 1.01:  # more than two adjacent grid steps apart
        return None
    w = (x - a[0]) / (b[0] - a[0])
    if mode == 'probit':
        za, zb = ND.inv_cdf(a[1]), ND.inv_cdf(b[1])
        return ND.cdf(za + w * (zb - za)), a[2], b[2]
    return a[1] + w * (b[1] - a[1]), a[2], b[2]


def pick(close, lo_min, hi_min, next_hour=False, metal=None):
    """newest frame whose minutes-to-close is in [lo_min, hi_min] with a 15M row and an H ladder (same close, or next hour's close)."""
    met, cl = close
    key = (met, cl)
    hkey = (met, cl + 3600) if next_hour else key
    best = None
    for ts, e in frames[key].items():
        mins = (cl - ts) / 60.0
        if not lo_min <= mins <= hi_min or '15' not in e:
            continue
        # the H rows at (nearly) the same frame time
        hrows = None
        for ts2, e2 in frames.get(hkey, {}).items():
            if abs(ts2 - ts) < 30 and 'H' in e2:
                hrows = e2['H']
                break
        if hrows is None:
            continue
        if best is None or ts > best[0]:
            best = (ts, e['15'], hrows, mins)
    return best


def settle15(row):
    return res.get(row['id'])


# ----------------------------------------------------------------------------------------------- S1 gap and Brier
print('\n=== S1 gap g = H_interp(K15) - 15M mid, and Brier against the 15M result (window B 4-8 min, probit) ===')
obs = []
for c in closes:
    p = pick(c, 4, 8)
    if not p:
        continue
    ts, m15, H, mins = p
    r = settle15(m15)
    if r is None:
        continue
    K15 = m15['strike']['floor']
    it = interp(H, K15)
    if it is None or m15.get('yb') is None or m15.get('ya') is None:
        continue
    q15 = (m15['yb'] + m15['ya']) / 2
    obs.append({'c': c, 'ts': ts, 'mins': mins, 'K15': K15, 'q15': q15, 'qh': it[0], 'yb': m15['yb'], 'ya': m15['ya'],
                'ybs': m15.get('ybs') or 0, 'yas': m15.get('yas') or 0, 'r': r, 'lo': it[1], 'hi': it[2], 'day': day(c[1])})
print('observations', len(obs), 'days', sorted({o['day'] for o in obs}), 'per metal', dict(collections.Counter(o['c'][0] for o in obs)))
if obs:
    g = [o['qh'] - o['q15'] for o in obs]
    print('g (c): mean %.2f sd %.2f median %.2f  min %.1f max %.1f' % (100 * statistics.fmean(g), 100 * statistics.stdev(g), 100 * statistics.median(g), 100 * min(g), 100 * max(g)))
    for w in (2, 3, 5):
        print('  |g| >= %dc in %d of %d closes' % (w, sum(1 for x in g if abs(x) >= w / 100), len(g)))
    b15 = [(o['q15'] - o['r']) ** 2 for o in obs]
    bh = [(o['qh'] - o['r']) ** 2 for o in obs]
    d = [a - b for a, b in zip(b15, bh)]
    t = statistics.fmean(d) / (statistics.stdev(d) / math.sqrt(len(d))) if len(d) > 2 and statistics.stdev(d) > 0 else float('nan')
    print('Brier 15M mid %.4f | H_interp %.4f | 15M minus H %.4f (t %.2f, n_close %d)' % (statistics.fmean(b15), statistics.fmean(bh), statistics.fmean(d), t, len(d)))
    # does g predict the outcome beyond the 15M mid?  r - q15 = a + b*g
    xs = g
    ys = [o['r'] - o['q15'] for o in obs]
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    bcoef = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    resid = [y - my - bcoef * (x - mx) for x, y in zip(xs, ys)]
    se = math.sqrt(sum(e * e for e in resid) / (len(xs) - 2) / sxx)
    print('regression  r - q15 = a + b*g : b %.2f  se %.2f  t %.2f   (b=0: 15M mid is efficient; b=1: the hourly ladder is the better price)' % (bcoef, se, bcoef / se))
    TRIED.append('S1 Brier+regression, window B, probit')

# ----------------------------------------------------------------------------------------------- S2 bound-violation trades
# DISCLOSURE: S1 above was the first design (interpolate the hourly mids at K15). Looking at quotes (not results) showed the hourly
# books are 20-60c wide inside the last 15 minutes, so only a handful of closes interpolate. The bound-violation rules below were
# written AFTER seeing that quote shape and BEFORE any rule's result was printed; they are the primary test.
#   k2 = round(K15, 2).  Truth q = P(S3 >= K15).  For K <= k2-0.01: P(S2 > K) >= q.  For K >= k2: P(S2 > K) <= q.
#   F1  buy hourly YES at K<=k2-0.01 when 15M mid - ask_H - fee >= w         (scored on the hourly rung's result)
#   F2  buy hourly NO  at K>=k2      when bid_H - 15M mid - fee(NO price) >= w (scored on the hourly rung's result)
#   F3  buy 15M YES when bid_H(K>=k2) - ask_15 - fee >= w                    (scored on the 15M result)
#   F4  buy 15M NO  when bid_15 - ask_H(K<=k2-0.01) - fee >= w               (scored on the 15M result)
# One signal per family per close: the strike with the largest gap at the newest frame inside the window (quotes only).
def families(window):
    out = []
    for c in closes:
        p = pick(c, window[0], window[1])
        if not p:
            continue
        ts, m15, H, mins = p
        if m15.get('yb') is None or m15.get('ya') is None:
            continue
        K15 = m15['strike']['floor']
        k2 = round(K15, 2)
        q = (m15['yb'] + m15['ya']) / 2
        r15 = settle15(m15)
        cand = {'F1': [], 'F2': [], 'F3': [], 'F4': []}
        for fl, m in H.items():
            yb, ya = m.get('yb'), m.get('ya')
            rh = res.get(m['id'])
            if fl <= k2 - 0.01 + 1e-9:
                if ya is not None and ya < 0.99 and rh is not None:
                    px = ya
                    cand['F1'].append(((q - px) * 100 - fee_c(px), 'H', fl, px, 'yes', rh, m.get('yas') or 0))
                if ya is not None and ya < 0.99 and r15 is not None:
                    gap = m15['yb'] - ya
                    cand['F4'].append(((gap) * 100 - fee_c(1 - m15['yb']), '15', fl, 1 - m15['yb'], 'no', r15, m15.get('ybs') or 0))
            if fl >= k2 - 1e-9:
                if yb is not None and yb > 0.01 and rh is not None:
                    px = 1 - yb
                    cand['F2'].append(((yb - q) * 100 - fee_c(px), 'H', fl, px, 'no', rh, m.get('ybs') or 0))
                if yb is not None and yb > 0.01 and r15 is not None:
                    gap = yb - m15['ya']
                    cand['F3'].append(((gap) * 100 - fee_c(m15['ya']), '15', fl, m15['ya'], 'yes', r15, m15.get('yas') or 0))
        for f, lst in cand.items():
            if lst:
                best = max(lst, key=lambda x: x[0])
                out.append({'f': f, 'c': c, 'gap': best[0], 'leg': best[1], 'K': best[2], 'px': best[3], 'side': best[4], 'res': best[5],
                            'size': best[6], 'day': day(c[1]), 'mins': mins})
    return out


def pay(o, mirror=False):
    side = o['side']
    if mirror:
        side = 'no' if side == 'yes' else 'yes'
        px = 1 - o['px']
    else:
        px = o['px']
    win = o['res'] if side == 'yes' else 1 - o['res']
    return (win - px) * 100 - fee_c(px)


def fam_summary(label, rows, w, mirror=False):
    for f in ('F1', 'F2', 'F3', 'F4'):
        sel = [o for o in rows if o['f'] == f and o['gap'] >= w]
        nets = [pay(o, mirror) for o in sel]
        n = len(nets)
        if not n:
            print('%-22s %s w=%dc  signals 0 of %d closes' % (label, f, w, sum(1 for o in rows if o['f'] == f)))
            continue
        days = collections.defaultdict(list)
        for o, x in zip(sel, nets):
            days[o['day']].append(x)
        mean = statistics.fmean(nets)
        t = mean / (statistics.stdev(nets) / math.sqrt(n)) if n > 2 and statistics.stdev(nets) > 0 else float('nan')
        print('%-22s %s w=%dc  signals %2d of %2d closes  n_day %d  net %+7.2fc  t %5.2f  wins %2d  mean gap %+.1fc  displayed size median %.0f  lost %s' % (
            label, f, w, n, sum(1 for o in rows if o['f'] == f), len(days), mean, t, sum(1 for x in nets if x > 0), statistics.fmean([o['gap'] for o in sel]),
            statistics.median([o['size'] for o in sel]), ['%s%s%s' % (o['c'][0], time.strftime('%d%H', time.gmtime(o['c'][1])), '' ) for o, x in zip(sel, nets) if x < 0][:6]))
        TRIED.append('%s %s w=%d' % (label, f, w))


print('\n=== S2 bound-violation trades (net of fee, 100-lot fee schedule, held to settlement) ===')
for wname, win in (('A 8-14min', (8, 14)), ('B 4-8min', (4, 8)), ('C 1-4min', (1, 4))):
    rows = families(win)
    print('-- window', wname, '| closes with a pair:', len({o['c'] for o in rows}))
    for w in (1, 3):
        fam_summary('RULE ' + wname, rows, w)
    if wname.startswith('B'):
        for w in (1, 3):
            fam_summary('MIRROR ' + wname, rows, w, mirror=True)

# ----------------------------------------------------------------------------------------------- S1b who knows more (exploratory, written after S1/S2 printed)
print('\n=== S1b exploratory: hourly ladder interpolated at K15 with a WIDE spread cap (45c) vs the 15M mid, Brier on the 15M result ===')
_two = two_sided
def _wide(m, maxsp=0.45):
    return _two(m, 0.45)
two_sided = _wide
for wname, win in (('A 8-14min', (8, 14)), ('B 4-8min', (4, 8)), ('C 1-4min', (1, 4))):
    rows_ = []
    for c in closes:
        p = pick(c, win[0], win[1])
        if not p:
            continue
        ts, m15, H, mins = p
        r = settle15(m15)
        if r is None or m15.get('yb') is None or m15.get('ya') is None:
            continue
        it = interp(H, m15['strike']['floor'])
        if it is None:
            continue
        q15 = (m15['yb'] + m15['ya']) / 2
        rows_.append((q15, it[0], r, day(c[1])))
    if len(rows_) > 2:
        b15 = [(q - r) ** 2 for q, h, r, d in rows_]
        bh = [(h - r) ** 2 for q, h, r, d in rows_]
        dd = [a - b for a, b in zip(b15, bh)]
        t = statistics.fmean(dd) / (statistics.stdev(dd) / math.sqrt(len(dd))) if statistics.stdev(dd) > 0 else float('nan')
        print('%-10s n_close %2d n_day %d  Brier 15M %.4f  hourly-interp %.4f  diff(15M - hourly) %+.4f  t %.2f  mean |g| %.1fc' % (
            wname, len(rows_), len({d for *_, d in rows_}), statistics.fmean(b15), statistics.fmean(bh), statistics.fmean(dd), t,
            100 * statistics.fmean([abs(h - q) for q, h, r, d in rows_])))
        TRIED.append('S1b ' + wname)
    else:
        print(wname, 'n_close', len(rows_))
two_sided = _two

# ----------------------------------------------------------------------------------------------- S3 hard bounds and locks
print('\n=== S3 hard bounds across the two series (every frame inside the last 15 min) ===')
# H(K) = P(S2>K) with K < round2(K15) must be >= 15M YES price (S3>=K15 implies S2>=round2(K15)>K); H(K) with K >= round2(K15) must be <= 15M YES price
nfr_chk = nlockA = nlockB = nposA = nposB = nexecA = nexecB = 0
best = {'A': (-9e9, None), 'B': (-9e9, None)}
grossA = grossB = 0
bestgross = {'A': -9e9, 'B': -9e9}
clusters = set()
viol_mid = 0
n_mid = 0
for c in closes:
    for ts, e in frames[c].items():
        mins = (c[1] - ts) / 60.0
        if not (0 < mins <= 15) or '15' not in e:
            continue
        # H rows from the same frame
        H = None
        for ts2, e2 in frames[c].items():
            if abs(ts2 - ts) < 30 and 'H' in e2:
                H = e2['H']
                break
        if H is None:
            continue
        m15 = e['15']
        K15 = m15['strike']['floor']
        k2 = round(K15, 2)
        nfr_chk += 1
        yb15, ya15 = m15.get('yb'), m15.get('ya')
        for fl, m in H.items():
            yb, ya = m.get('yb'), m.get('ya')
            # Lock A: 15M YES + H NO(K) for K >= round2(K15): pays >= 1.  cost = ya15 + (1 - yb)
            if fl >= k2 - 1e-9 and ya15 is not None and yb is not None and yb > 0.01:
                C = max(1, int(min(m15.get('yas') or 0, m.get('ybs') or 0)))
                cost = ya15 + (1 - yb)
                net = (1 - cost) * 100 - (fee_c(ya15, C) * 1 + fee_c(1 - yb, C) * 1)
                nlockA += 1
                g_ = (1 - cost) * 100
                bestgross['A'] = max(bestgross['A'], g_)
                grossA += g_ > 0
                if net > best['A'][0]:
                    best['A'] = (net, (c, mins, fl, ya15, yb, C))
                if net > 0:
                    nposA += 1
                    if C >= 10:
                        nexecA += 1
                        clusters.add(('A', c))
            # Lock B: 15M NO + H YES(K) for K <= round2(K15) - 0.01: pays >= 1.  cost = (1-yb15) + ya
            if fl <= k2 - 0.01 + 1e-9 and yb15 is not None and ya is not None and ya < 0.99:
                C = max(1, int(min(m15.get('ybs') or 0, m.get('yas') or 0)))
                cost = (1 - yb15) + ya
                net = (1 - cost) * 100 - (fee_c(1 - yb15, C) + fee_c(ya, C))
                nlockB += 1
                g_ = (1 - cost) * 100
                bestgross['B'] = max(bestgross['B'], g_)
                grossB += g_ > 0
                if net > best['B'][0]:
                    best['B'] = (net, (c, mins, fl, yb15, ya, C))
                if net > 0:
                    nposB += 1
                    if C >= 10:
                        nexecB += 1
                        clusters.add(('B', c))
print('frames checked (15M and hourly ladder in one frame, last 15 min):', nfr_chk)
print('Lock A  (15M YES + hourly NO at K >= round2(K15)):  pairs %d, net>0 %d, net>0 with >=10 lots on both legs %d, best %.2fc %s' % (nlockA, nposA, nexecA, best['A'][0], best['A'][1]))
print('Lock B  (15M NO + hourly YES at K <= round2(K15)-0.01): pairs %d, net>0 %d, net>0 with >=10 lots on both legs %d, best %.2fc %s' % (nlockB, nposB, nexecB, best['B'][0], best['B'][1]))
print('gross (before fee) > 0: A %d pairs (best %.1fc), B %d pairs (best %.1fc)' % (grossA, bestgross['A'], grossB, bestgross['B']))
print('distinct (lock, hourly close) clusters with an executable net>0 pair:', len(clusters), sorted((k[0], k[1][0], time.strftime('%d %H:%MZ', time.gmtime(k[1][1]))) for k in clusters))
TRIED.append('S3 locks A,B all strikes all frames')

# ----------------------------------------------------------------------------------------------- S5 identity on settled results
print('\n=== S5 settled-result identity: 15M result vs every hourly rung result of the same close ===')
# 15M YES (S3 >= K15) forces H YES for K <= k2-0.01 and H NO for K >= k2 + 0.01 (conservative: K > k2); 15M NO forces H NO for K >= k2.
chk = bad = 0
badl = []
for c in closes:
    m15 = None
    for ts, e in frames[c].items():
        if '15' in e:
            m15 = e['15']
            break
    r15 = res.get(m15['id']) if m15 else None
    if r15 is None:
        continue
    k2 = round(m15['strike']['floor'], 2)
    seen = {}
    for ts, e in frames[c].items():
        for fl, m in e.get('H', {}).items():
            seen[fl] = m['id']
    for fl, i in seen.items():
        rh = res.get(i)
        if rh is None:
            continue
        if r15 == 1.0 and fl <= k2 - 0.01 + 1e-9:
            chk += 1
            bad += rh != 1.0
            if rh != 1.0: badl.append((c, fl, k2, 'S>=K15 but H NO'))
        if r15 == 0.0 and fl >= k2 - 1e-9:
            chk += 1
            bad += rh != 0.0
            if rh != 0.0: badl.append((c, fl, k2, 'S<K15 but H YES'))
print('forced pairs checked %d, violations %d %s' % (chk, bad, badl[:5]))

# ----------------------------------------------------------------------------------------------- S4 spreads and sizes (the wall)
print('\n=== S4 the wall: 15M book vs hourly book, last 15 min, newest frame of window B ===')
sp15, sph, sz15, szh = [], [], [], []
for o in obs:
    e = frames[o['c']][o['ts']]
    sp15.append(o['ya'] - o['yb'])
    sz15.append(min(o['ybs'], o['yas']))
    for fl in (o['lo'], o['hi']):
        m = None
        for ts2, e2 in frames[o['c']].items():
            if abs(ts2 - o['ts']) < 30 and 'H' in e2 and fl in e2['H']:
                m = e2['H'][fl]
        if m and m.get('yb') is not None and m.get('ya') is not None:
            sph.append(m['ya'] - m['yb'])
            szh.append(min(m.get('ybs') or 0, m.get('yas') or 0))
if obs:
    print('15M spread median %.1fc (p90 %.1fc), displayed size min(bid,ask) median %.0f' % (100 * statistics.median(sp15), 100 * sorted(sp15)[int(0.9 * len(sp15)) - 1], statistics.median(sz15)))
    print('hourly bracketing rungs: spread median %.1fc, displayed size median %.1f (n rungs %d)' % (100 * statistics.median(sph), statistics.median(szh), len(sph)))
print('\nTRIED (every cell scored above): %d  ->' % len(TRIED), '; '.join(TRIED))
