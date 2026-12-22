"""OVERREACT tenor-lag: do weekly / month-end commodity ladders adjust to a perp move more slowly than the daily ladders?
(read-only research; desk P8, family overreact; idea file research/ideas/OVERREACT-809.md)

Run:  python3 -I research/notes/overreact-tenor-lag-2026-12-22.py   (about 2-3 minutes, deterministic: seeded bootstraps)
Reads only data/snaps/*/*.json.gz, data/meta/{perp_tape,settled}.json, data/cache/{perp_candles,kalshi_series}.json.
No network, no connector call, no writes, nothing under data/ is touched.  Every number in the idea file is printed here.

PRE-REGISTRATION (frozen BEFORE any lag regression, event study or trade outcome was computed; before it was written I had
looked only at structure: which series/events exist, anchor counts, fit rms, the jackknife SE of the fitted centre, the sd of
the perp's 30-min log move, the quote layout and sizes).  The text is the string PREREG below; its sha256 is printed.
"""
import gzip, glob, json, math, os, sys, datetime, hashlib, collections
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
if not os.path.isdir(os.path.join(R, 'data', 'snaps')):
    sys.exit('data/snaps not found under ' + R)

PREREG = """\
PRE-REGISTERED RULE T (one rule; written before outcomes were computed)
Question: after a perp move, does a weekly or month-end ladder's fitted centre lag the perp by >= 1 frame by enough to pay a taker round trip?
Fit: free-centre lognormal digital P(S_T>K)=Phi((ln c - ln K)/w); anchors = two-sided 'greater' rungs, mid 0.03-0.97, spread <= 5c, >= 5 anchors;
  valid fit = not on a bound and rms <= 3c.  S = perp ref/cs.  dS_t = ln S_t - ln S_{t-1}; dc_t = ln c_t - ln c_{t-1} (same event, valid at both).
Sample (primary): CLEAN = both frames venue-live (WTI and Brent perp flags open), spacing <= 35 min, outside +-90 min of any perp close/reopen.
  Secondary: LIVE (same without the 90-min exclusion).
Universe: tenor ladders W (KXGOLDW, KXBRENTW, KXNATGASW, KXCOPPERW) and M (KXGOLDMON, KXGOLDDIRY, KXBRENTMON, KXSILVERMON, KXNATGASMON, KXWTIDIRY)
  with valid fits at t-1 and t and >= 12 h to the ladder close.  KXSILVERW, KXWTIW, KXCOPPERMON cannot be fitted and are reported untestable.
ENTRY at frame t (taker, at the displayed ask in frame t) iff ALL:
  (1) |dS_t| >= 1.0 x expanding sd of that underlying's earlier live dS (>= 12 earlier pairs);
  (2) tenor ladder under-reacted: sign(dS_t) * dc_t <= 0.5 * |dS_t|  (perp moved >= 2x the tenor centre move, same direction);
  (3) rung = the 'greater' rung of that ladder with mid nearest 0.50 within [0.20,0.80], spread <= 5c, displayed ask size >= 10;
      side = YES if dS_t > 0 else NO (the stale side);
  (4) the ladder has no open position of this rule.
EXIT: best bid of the held side at frame t+2 (about 60 min) [h=2 primary]; if that frame, the rung or its bid is missing the trade is censored and counted.
FEES: exact per order, C = 10 contracts: ceil(0.07*C*p*(1-p)) in cents at the entry ask and again at the exit bid; maker fee not used (taker only).
METRIC: mean net cents per contract (exit bid - entry ask - both fees), cluster bootstrap 90% interval; clusters = (underlying, frame t) events,
  and, as the conservative check, 4-hour UTC blocks.  Also reported: distinct UTC days, entry counts, censored counts.
BOOKED EDGE (diagnostic, not a gate): fair of the stale side at the centre c*=c_{t-1}*exp(dS_t) and width (a) 7-day trading-hour realised vol * sqrt(T)
  and (b) the ladder-fitted w_t; edge = fair - ask - exact fee per contract.
CLAIM BAR: an edge is claimed ONLY IF >= 30 clusters over >= 5 distinct UTC days AND the 4h-block-cluster 90% interval of the h=2 net is above zero
  AND the booked edge at both vols is positive on the median entry.  Otherwise: null (interval includes or is below 0 with >= 30 clusters) or
  UNTESTABLE (fewer than 30 clusters or fewer than 5 days), and no edge is claimed.
SECONDARY (not rules, reported as measurements; every cell counted): distributed-lag regressions dc_t on dS_t..dS_{t-3} (pooled ladder fixed effects,
  4h-block cluster SE and block bootstrap) for tenors D, W, M; the inverse test (tenor moves first: event study of >= 1 sd tenor-centre moves split into
  perp-confirmed (same sign, |dS| >= 0.5|dc|) and unconfirmed, outcomes at t+1); leave-one-out fit scoring by position; cost and capacity anatomy.
"""

SERIES_T = {  # underlying -> {tenor: series}
    'GOLD': {'D': 'KXGOLDD', 'W': 'KXGOLDW', 'M': 'KXGOLDMON', 'Y': 'KXGOLDDIRY'},
    'WTI': {'D': 'KXWTI', 'W': 'KXWTIW', 'M': 'KXWTIDIRY'},
    'BRENT': {'D': 'KXBRENTD', 'W': 'KXBRENTW', 'M': 'KXBRENTMON'},
    'SILVER': {'D': 'KXSILVERD', 'W': 'KXSILVERW', 'M': 'KXSILVERMON'},
    'NATGAS': {'D': 'KXNATGASD', 'W': 'KXNATGASW', 'M': 'KXNATGASMON'},
    'COPPER': {'D': 'KXCOPPERD', 'W': 'KXCOPPERW', 'M': 'KXCOPPERMON'},
}
PERP = {'GOLD': 'KXGOLDPERP', 'WTI': 'KXWTIFUTURE', 'BRENT': 'KXBRENTFUTURE', 'SILVER': 'KXSILVERPERP',
        'NATGAS': 'KXHHGASFUTURE', 'COPPER': 'KXCOPPERPERP'}
UND = list(SERIES_T)
LADS = [(u, t) for u in UND for t in SERIES_T[u]]                 # (underlying, tenor key)
GROUP = {'D': 'D', 'W': 'W', 'M': 'M', 'Y': 'M'}                    # Y (KXGOLDDIRY) is a month-end ladder on another Pyth symbol; pooled with M
MAXGAP = 35 * 60
ZONE = 90 * 60
MIN_TTC = {'D': 2 * 3600, 'W': 12 * 3600, 'M': 12 * 3600, 'Y': 12 * 3600}
RMS_MAX = 0.03
SPREAD_MAX = 0.05
SD_MIN = 12
BOOT_B = 4000
C_LOT = 10
UTC = datetime.timezone.utc
VARIANTS = []                                                      # every reported cell (selected-cell accounting)


def out(*a):
    print(*a)
    sys.stdout.flush()


def iso(ts):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')


def fee_d(p, C=C_LOT):                                             # exact taker fee in dollars for an order of C at price p
    return math.ceil(0.07 * C * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def fee_c(p, C=C_LOT):                                             # cents per contract
    return 100.0 * fee_d(p, C) / C


def cell(name):
    VARIANTS.append(name)


out('=' * 110)
out('PRE-REGISTRATION (frozen before outcomes), sha256 ' + hashlib.sha256(PREREG.encode()).hexdigest()[:16])
out(PREREG)

# ------------------------------------------------------------------------------------------------ 0. data audit
out('=' * 110)
out('0. DATA AUDIT')
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
N = len(SN)
TS = [s['ts'] for s in SN]
DAY = [datetime.datetime.fromtimestamp(t, UTC).strftime('%m-%d') for t in TS]
BLK = [int(t // (4 * 3600)) for t in TS]
out('frames %d, %s to %s, all ok: %s' % (N, iso(TS[0]), iso(TS[-1]), all(s.get('ok') for s in SN)))
bd = collections.Counter(DAY)
out('frames per UTC day: ' + ', '.join('%s: %d' % kv for kv in sorted(bd.items())))
gaps = [(TS[i] - TS[i - 1]) / 60 for i in range(1, N)]
out('spacing min: min %.1f median %.1f max %.1f; spacings > 35 min: %s' % (min(gaps), float(np.median(gaps)), max(gaps),
    [(iso(TS[i - 1]), iso(TS[i]), round(g, 1)) for i, g in enumerate(gaps, 1) if g > 35]))
OPEN = {u: [bool((s['perps'].get('P:' + p) or {}).get('open')) for s in SN] for u, p in PERP.items()}
S = {}
for u, p in PERP.items():
    S[u] = [(s['perps']['P:' + p]['ref'] / s['perps']['P:' + p]['cs']) if (s['perps'].get('P:' + p) and s['perps']['P:' + p].get('ref')) else None for s in SN]
LIVE = [OPEN['WTI'][i] and OPEN['BRENT'][i] for i in range(N)]
flips = []
for fl in ('WTI', 'BRENT'):
    for i in range(1, N):
        if OPEN[fl][i] != OPEN[fl][i - 1]:
            flips.append((i - 1, i, fl, 'reopen' if OPEN[fl][i] else 'close'))
brk = sorted(set((a, b) for a, b, _, _ in flips))
ZN = [any(TS[a] - ZONE <= TS[i] <= TS[b] + ZONE for a, b in brk) for i in range(N)]
out('venue-live frames (WTI and Brent perp flags open): %d of %d; flips: ' % (sum(LIVE), N) + '; '.join('%s %s->%s %s' % (f, iso(TS[a]), iso(TS[b]), k) for a, b, f, k in flips))
PAIR = [False] + [(TS[i] - TS[i - 1] <= MAXGAP) and LIVE[i] and LIVE[i - 1] and S['GOLD'][i] is not None for i in range(1, N)]
CLEANP = [False] + [PAIR[i] and not ZN[i] and not ZN[i - 1] for i in range(1, N)]
out('consecutive live pairs: %d; clean pairs (outside +-90 min of a flip): %d' % (sum(PAIR), sum(CLEANP)))
for nm, mk in (('LIVE', PAIR), ('CLEAN', CLEANP)):
    ds = collections.Counter(DAY[i] for i in range(N) if mk[i])
    bs = len(set(BLK[i] for i in range(N) if mk[i]))
    out('  %-5s pairs per UTC day: %s; 4-h blocks %d; full-day equivalents (pairs/47): %.2f' % (nm, dict(sorted(ds.items())), bs, sum(mk) / 47.0))
dS = {u: [None] * N for u in UND}
for u in UND:
    for i in range(1, N):
        if PAIR[i] and S[u][i] and S[u][i - 1]:
            dS[u][i] = math.log(S[u][i] / S[u][i - 1])
out('sd of 30-min perp log move over live pairs (bp): ' + ', '.join('%s %.1f (n=%d)' % (u, 1e4 * np.std([x for x in dS[u] if x is not None], ddof=1), sum(x is not None for x in dS[u])) for u in UND))
SETTLED = json.load(open(os.path.join(R, 'data', 'meta', 'settled.json')))
SETT = SETTLED if isinstance(SETTLED, dict) else {}
tenor_ids = [k for k in SETT if any(x in k for x in ('KXGOLDW', 'KXBRENTW', 'KXNATGASW', 'KXCOPPERW', 'KXWTIW', 'KXSILVERW', 'MON-', 'DIRY'))]
out('settled.json: %d ids, of which weekly/month-end commodity ladder ids: %d  -> no tenor ladder has settled; no hold-to-settlement test is possible' % (len(SETT), len(tenor_ids)))
SER_META = json.load(open(os.path.join(R, 'data', 'cache', 'kalshi_series.json')))['v']
out('fee fields: snap fee tuple per tenor series (k, multiplier, maker flag) and GET /series fee type:')
feeset = collections.defaultdict(set)
for s in SN[::10]:
    for m in s['markets']:
        for u in UND:
            if m['series'] in SERIES_T[u].values():
                feeset[m['series']].add(json.dumps(m.get('fee')))
for ser in sorted(feeset):
    out('  %-12s snap fee %s  /series %s' % (ser, sorted(feeset[ser]), SER_META.get(ser)))
out('  -> every tenor series is taker-fee only (maker flag 0, type quadratic, multiplier 1.0); the maker-fee series in the commodity universe is KXAAAGASM only (not a tenor ladder here).')


# ------------------------------------------------------------------------------------------------ 1. ladders and fits
def ladder_at(i, ser):
    s = SN[i]
    byev = collections.defaultdict(list)
    close = {}
    for m in s['markets']:
        if m['series'] == ser and m.get('strike') and m['strike'].get('type') == 'greater' and m['strike'].get('floor') is not None:
            byev[m['event']].append(m)
            close[m['event']] = m['close']
    cand = [(c, e) for e, c in close.items() if c > s['ts']]
    if not cand:
        return None
    c, e = min(cand)
    rungs = []
    for m in byev[e]:
        rungs.append(dict(id=m['id'], K=float(m['strike']['floor']), yb=m.get('yb'), ya=m.get('ya'), ybs=m.get('ybs') or 0.0, yas=m.get('yas') or 0.0))
    rungs.sort(key=lambda r: r['K'])
    return dict(ev=e, close=c, rungs=rungs)


def anchors(rungs):
    A = []
    for r in rungs:
        yb, ya = r['yb'], r['ya']
        if yb is None or ya is None or not ya > yb or ya - yb > SPREAD_MAX + 1e-9:
            continue
        mid = (yb + ya) / 2
        if 0.03 <= mid <= 0.97:
            A.append((r['K'], mid))
    return A


def fit_ln(A, x0=None):
    K = np.array([a[0] for a in A])
    P = np.array([a[1] for a in A])
    lk = np.log(K)
    o = np.argsort(P)
    lc0 = float(np.interp(0.5, P[o], lk[o]))
    lo = [lk.min() - 0.3, 2e-4]
    hi = [lk.max() + 0.3, 0.6]
    starts = [x0] if x0 is not None else [[lc0, 0.01], [lc0, 0.03], [lc0, 0.08]]
    best = None
    for st in starts:
        st = [min(max(st[0], lo[0] + 1e-6), hi[0] - 1e-6), min(max(st[1], lo[1] * 1.01), hi[1] * 0.99)]
        r = least_squares(lambda x: norm.cdf((x[0] - lk) / x[1]) - P, st, bounds=(lo, hi), x_scale=[0.01, 0.01])
        if best is None or r.cost < best.cost:
            best = r
    x = best.x
    onb = abs(x[0] - lo[0]) < 1e-5 or abs(x[0] - hi[0]) < 1e-5 or x[1] <= lo[1] * 1.001 or x[1] >= hi[1] * 0.999
    return dict(lc=float(x[0]), w=float(x[1]), rms=math.sqrt(2 * best.cost / len(A)), onb=bool(onb), n=len(A))


FIT = {}                                                           # (u,t) -> list over frames of dict or None
LOO = []                                                           # (u,t,i,pos,abs_err,half_spread, mid)
for (u, t) in LADS:
    ser = SERIES_T[u][t]
    rows = []
    for i in range(N):
        L = ladder_at(i, ser)
        if not L:
            rows.append(None)
            continue
        A = anchors(L['rungs'])
        rec = dict(ev=L['ev'], close=L['close'], rungs=L['rungs'], n=len(A), fit=None, valid=False, jk=None)
        if len(A) >= 5:
            f = fit_ln(A)
            rec['fit'] = f
            rec['valid'] = (not f['onb']) and f['rms'] <= RMS_MAX and (L['close'] - TS[i]) >= MIN_TTC[t]
            if rec['valid'] and LIVE[i]:
                lcs = []
                for j in range(len(A)):
                    B = A[:j] + A[j + 1:]
                    if len(B) < 4:
                        continue
                    g = fit_ln(B, x0=[f['lc'], f['w']])
                    if g['onb']:
                        continue
                    lcs.append(g['lc'])
                    pred = float(norm.cdf((g['lc'] - math.log(A[j][0])) / g['w']))
                    pos = 'bottom' if j == 0 else ('top' if j == len(A) - 1 else 'interior')
                    rr = [r for r in L['rungs'] if r['K'] == A[j][0]][0]
                    LOO.append((u, t, i, pos, abs(pred - A[j][1]), (rr['ya'] - rr['yb']) / 2, A[j][1]))
                if len(lcs) >= 4:
                    m_ = len(lcs)
                    rec['jk'] = math.sqrt((m_ - 1) / m_ * sum((x - np.mean(lcs)) ** 2 for x in lcs))
        rows.append(rec)
    FIT[(u, t)] = rows

out('=' * 110)
out('1. LADDER FITS (free-centre lognormal digital; anchors mid 3-97c, spread <= 5c, >= 5 anchors; valid = not on bound, rms <= 3c, time to close >= %s)' % ('2 h (D), 12 h (W, M, Y)'))
out('%-12s %-9s %6s %6s %7s %7s %7s %6s %9s %9s %8s' % ('ladder', 'series', 'frames', 'valid', 'liveVal', 'rms50c', 'rms90c', 'nAnch', 'jk_se_bp', 'w', 'volImpl'))
for (u, t) in LADS:
    rows = FIT[(u, t)]
    ser = SERIES_T[u][t]
    fr = sum(1 for r in rows if r)
    vv = [i for i, r in enumerate(rows) if r and r['valid']]
    lv = [i for i in vv if LIVE[i]]
    if not vv:
        why = collections.Counter(('anch%d' % r['n']) if r['n'] < 5 else ('rms>3c' if r['fit'] and r['fit']['rms'] > RMS_MAX else 'other') for r in rows if r)
        types = collections.Counter(m['strike'].get('type') for m in SN[len(SN) // 2]['markets'] if m['series'] == ser)
        out('%-12s %-9s %6d %6d  UNTESTABLE: anchor counts %s; strike types listed mid-sample %s%s' % (u + '/' + t, ser, fr, 0, dict(why.most_common(3)), dict(types),
            ' (bracket ladder, no threshold rungs to fit)' if types.get('between') and not types.get('greater') else ''))
        continue
    rms = [rows[i]['fit']['rms'] * 100 for i in vv]
    jk = [rows[i]['jk'] * 1e4 for i in lv if rows[i]['jk'] is not None]
    w = [rows[i]['fit']['w'] for i in lv]
    ttc = [(rows[i]['close'] - TS[i]) / (365 * 86400) for i in lv]
    vi = [rows[i]['fit']['w'] / math.sqrt(tt) for i, tt in zip(lv, ttc)]
    out('%-12s %-9s %6d %6d %7d %7.2f %7.2f %6.1f %9.1f %9.4f %7.1f%%' % (u + '/' + t, ser, fr, len(vv), len(lv), float(np.median(rms)), float(np.percentile(rms, 90)),
        float(np.median([rows[i]['n'] for i in vv])), float(np.median(jk)) if jk else float('nan'), float(np.median(w)) if w else float('nan'), 100 * float(np.median(vi)) if vi else float('nan')))
out('(jk_se_bp = jackknife s.e. of ln(c) in bp over leave-one-anchor-out refits: fit noise on one centre reading, compare with the perp 30-min sd in section 0; volImpl = w/sqrt(T) annualised)')

# candles -> trailing 7-day trading-hour realised vol (annualised sqrt(8760))
CAN = json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))['candles']


def sigma7(u, ts):
    cs = CAN.get(PERP[u])
    if not cs:
        return None
    sel = [c for c in cs if ts - 7 * 86400 <= c[0] and c[0] + 3600 <= ts]
    rets = []
    for a, b in zip(sel[:-1], sel[1:]):
        if b[0] - a[0] == 3600 and b[2] > b[3] and a[4] > 0 and b[4] > 0:        # bar b traded (high > low); candle = [ts,o,h,l,c,v]
            rets.append(math.log(b[4] / a[4]))
    if len(rets) < 24:
        return None
    return float(np.std(rets, ddof=1) * math.sqrt(8760.0))


out('7-day trading-hour realised vol (annualised sqrt(8760)) at 12-22 00:00Z: ' + ', '.join('%s %.1f%%' % (u, 100 * (sigma7(u, TS[-1]) or float('nan'))) for u in UND))

# leave-one-out scoring
out('')
out('1b. LEAVE-ONE-ANCHOR-OUT scoring (live frames; held-out mid vs refit prediction, cents; edge above ~2x the held-out error is treated as a bug)')
out('%-12s %-9s %5s %7s %7s %7s %9s %9s %9s' % ('ladder', 'pos', 'n', 'MAE_c', 'p90_c', 'halfSp', 'MAE_mid20-80', 'n20-80', 'halfSp20-80'))
for (u, t) in LADS:
    for pos in ('bottom', 'interior', 'top', 'all'):
        sel = [x for x in LOO if x[0] == u and x[1] == t and (pos == 'all' or x[3] == pos)]
        if len(sel) < 5:
            continue
        near = [x for x in sel if 0.2 <= x[6] <= 0.8]
        out('%-12s %-9s %5d %7.2f %7.2f %7.2f %9.2f %9d %9.2f' % (u + '/' + t, pos, len(sel), 100 * np.mean([x[4] for x in sel]), 100 * np.percentile([x[4] for x in sel], 90),
            100 * np.mean([x[5] for x in sel]), 100 * np.mean([x[4] for x in near]) if near else float('nan'), len(near), 100 * np.mean([x[5] for x in near]) if near else float('nan')))
        cell('LOO %s/%s %s' % (u, t, pos))
allnear = [x for x in LOO if x[3] == 'interior' and 0.2 <= x[6] <= 0.8]
for g in ('D', 'W', 'M'):
    sel = [x for x in allnear if GROUP[x[1]] == g]
    if sel:
        out('pooled interior anchors with mid 20-80c, group %s: n=%d, MAE %.2fc, mean half-spread %.2fc' % (g, len(sel), 100 * np.mean([x[4] for x in sel]), 100 * np.mean([x[5] for x in sel])))

# ------------------------------------------------------------------------------------------------ 2. increments
DC = {k: [None] * N for k in LADS}
for k in LADS:
    rows = FIT[k]
    for i in range(1, N):
        a, b = rows[i - 1], rows[i]
        if PAIR[i] and a and b and a['valid'] and b['valid'] and a['ev'] == b['ev']:
            DC[k][i] = b['fit']['lc'] - a['fit']['lc']
out('')
out('=' * 110)
out('2. INCREMENTS AND NOISE (live pairs; bp of ln)')
out('%-12s %5s %9s %9s %12s %14s' % ('ladder', 'n dc', 'sd dc', 'sd dS', 'beta(dc|dS)', 'resid sd (noise)'))
RESID = {}
for k in LADS:
    idx = [i for i in range(N) if DC[k][i] is not None and dS[k[0]][i] is not None]
    if len(idx) < 8:
        continue
    y = np.array([DC[k][i] for i in idx])
    x = np.array([dS[k[0]][i] for i in idx])
    b = float(np.dot(x - x.mean(), y - y.mean()) / np.dot(x - x.mean(), x - x.mean()))
    res = y - y.mean() - b * (x - x.mean())
    RESID[k] = float(res.std(ddof=2))
    out('%-12s %5d %9.1f %9.1f %12.3f %14.1f' % (k[0] + '/' + k[1], len(idx), 1e4 * y.std(ddof=1), 1e4 * x.std(ddof=1), b, 1e4 * RESID[k]))


# ------------------------------------------------------------------------------------------------ 3. regressions
def ols_fe(Y, X, grp, blk, B=BOOT_B, seed=20261222):
    """pooled OLS with group fixed effects (within demeaning), SE clustered by block (CR1), block bootstrap percentile intervals."""
    Y = np.asarray(Y, float)
    X = np.asarray(X, float)
    grp = np.asarray([str(g) for g in grp])
    blk = np.asarray(blk)
    Yd = Y.copy()
    Xd = X.copy()
    for g in set(grp.tolist()):
        m = grp == g
        Yd[m] -= Y[m].mean()
        Xd[m] -= X[m].mean(axis=0)
    n, k = Xd.shape
    XtX = Xd.T @ Xd
    beta = np.linalg.solve(XtX, Xd.T @ Yd)
    e = Yd - Xd @ beta
    G = len(set(blk.tolist()))
    meat = np.zeros((k, k))
    for b in set(blk.tolist()):
        m = blk == b
        s = Xd[m].T @ e[m]
        meat += np.outer(s, s)
    inv = np.linalg.inv(XtX)
    V = inv @ meat @ inv * (G / max(G - 1, 1)) * ((n - 1) / max(n - k - len(set(grp.tolist())), 1))
    se = np.sqrt(np.diag(V))
    rng = np.random.RandomState(seed)
    bl = sorted(set(blk.tolist()))
    ix = {b: np.where(blk == b)[0] for b in bl}
    bs = []
    for _ in range(B):
        pick = rng.randint(0, len(bl), len(bl))
        idx = np.concatenate([ix[bl[j]] for j in pick])
        Xb, Yb = Xd[idx], Yd[idx]
        try:
            bs.append(np.linalg.solve(Xb.T @ Xb, Xb.T @ Yb))
        except np.linalg.LinAlgError:
            pass
    bs = np.array(bs)
    return dict(beta=beta, se=se, V=V, n=n, G=G, ci=np.percentile(bs, [5, 95], axis=0), bs=bs, resid_sd=float(e.std()))


def chain_ok(mask, i, L):
    return all(i - j >= 1 and mask[i - j] for j in range(L + 1))


NL = 3
out('')
out('=' * 110)
out('3. LAG REGRESSIONS: dc_t = sum_{j=0..%d} b_j dS_{t-j} + ladder FE  (units: slope of ln c on ln S; 1.0 = full pass-through in the same frame)' % NL)
out('b_j = response of the ladder centre j frames after a perp move; sum = total pass-through within %d frames; SE = 4h-block cluster (CR1); 90%% = block bootstrap percentile' % NL)
REG = {}


def build_obs(group, mask, bigcond=None):
    Y, X, grp, blk, tag = [], [], [], [], []
    for k in LADS:
        if GROUP[k[1]] != group:
            continue
        for i in range(NL, N):
            if DC[k][i] is None or not chain_ok(mask, i, NL):
                continue
            xs = [dS[k[0]][i - j] for j in range(NL + 1)]
            if any(x is None for x in xs):
                continue
            if bigcond is not None and not bigcond(k[0], i):
                continue
            Y.append(DC[k][i]); X.append(xs); grp.append(k); blk.append(BLK[i]); tag.append((k, i))
    return Y, X, grp, blk, tag


def expsd(u, i):
    xs = [dS[u][j] for j in range(1, i) if dS[u][j] is not None]
    return float(np.std(xs, ddof=1)) if len(xs) >= SD_MIN else None


def prt_reg(name, res):
    b, s, ci = res['beta'], res['se'], res['ci']
    ssum = float(b.sum())
    one = np.ones(len(b))
    se_sum = float(math.sqrt(one @ res['V'] @ one))
    bsum = res['bs'].sum(axis=1)
    lo, hi = np.percentile(bsum, [5, 95])
    out('  %-34s n=%3d G=%d  ' % (name, res['n'], res['G']) + '  '.join('b%d %+.3f(%.3f)' % (j, b[j], s[j]) for j in range(len(b)))
        + '  sum %+.3f(%.3f)  90%%CI b1 [%+.3f,%+.3f] sum [%+.3f,%+.3f]' % (ssum, se_sum, ci[0][1], ci[1][1], lo, hi))


for sname, mask in (('CLEAN', CLEANP), ('LIVE', PAIR)):
    out('sample %s' % sname)
    for g in ('D', 'W', 'M'):
        Y, X, grp, blk, tag = build_obs(g, mask)
        if len(Y) < 20:
            out('  group %s: n=%d too few' % (g, len(Y)))
            continue
        res = ols_fe(Y, X, grp, blk)
        REG[(sname, g)] = res
        prt_reg('%s pooled FE' % g, res)
        cell('reg %s %s pooled' % (sname, g))
        # big-move vs small-move split on dS_{t-1}
        for lab, cond in (('after |dS_{t-1}|>=1sd', lambda u, i: expsd(u, i - 1) is not None and abs(dS[u][i - 1]) >= expsd(u, i - 1)),
                          ('after |dS_{t-1}|<1sd', lambda u, i: expsd(u, i - 1) is not None and abs(dS[u][i - 1]) < expsd(u, i - 1))):
            Y2, X2, g2, b2, t2 = build_obs(g, mask, cond)
            if len(Y2) >= 20 and len(set(g2)) >= 1:
                prt_reg('%s %s' % (g, lab), ols_fe(Y2, X2, g2, b2))
                cell('reg %s %s %s' % (sname, g, lab))
        # per ladder
        for k in LADS:
            if GROUP[k[1]] != g:
                continue
            sel = [j for j, gg in enumerate(grp) if gg == k]
            if len(sel) >= 15:
                r1 = ols_fe([Y[j] for j in sel], [X[j] for j in sel], [grp[j] for j in sel], [blk[j] for j in sel], B=1000)
                out('     %-12s n=%3d b0 %+.3f(%.3f) b1 %+.3f(%.3f) b2 %+.3f(%.3f) b3 %+.3f(%.3f)' % ((k[0] + '/' + k[1], r1['n']) + tuple(v for j in range(4) for v in (r1['beta'][j], r1['se'][j]))))
                cell('reg %s %s per ladder %s' % (sname, g, k))

# relative to the same-underlying daily ladder: dc^L_t on dc^D_t, dc^D_{t-1}, dc^D_{t-2}
out('')
out('3b. TENOR CENTRE ON THE SAME-UNDERLYING DAILY CENTRE (daily centre follows the perp inside one frame, so this is a second view of the same lag): dc^L_t = a0 dc^D_t + a1 dc^D_{t-1} + a2 dc^D_{t-2}')
for sname, mask in (('CLEAN', CLEANP),):
    for g in ('W', 'M'):
        Y, X, grp, blk = [], [], [], []
        for k in LADS:
            if GROUP[k[1]] != g:
                continue
            kd = (k[0], 'D')
            for i in range(2, N):
                if DC[k][i] is None or not chain_ok(mask, i, 2):
                    continue
                xs = [DC[kd][i - j] for j in range(3)]
                if any(x is None for x in xs):
                    continue
                Y.append(DC[k][i]); X.append(xs); grp.append(k); blk.append(BLK[i])
        if len(Y) >= 20:
            res = ols_fe(Y, X, grp, blk)
            b, s = res['beta'], res['se']
            out('  %s %s on daily: n=%d G=%d  a0 %+.3f(%.3f) a1 %+.3f(%.3f) a2 %+.3f(%.3f)  90%%CI a1 [%+.3f,%+.3f]' % (sname, g, res['n'], res['G'], b[0], s[0], b[1], s[1], b[2], s[2], res['ci'][0][1], res['ci'][1][1]))
            cell('reg-daily %s %s' % (sname, g))
        else:
            out('  %s %s on daily: n=%d too few' % (sname, g, len(Y)))

# power: what lag can this sample detect, vs the lag needed to pay
out('')
out('3c. DETECTABLE LAG (2.8 x SE of b1, 80% power at 5% two-sided) vs the catch-up fraction a taker round trip needs (section 5 prints the break-even)')
for key, res in sorted(REG.items()):
    se1 = res['se'][1]
    out('  %s %s: b1 %+.3f, SE %.3f, minimum detectable b1 %.3f, 90%% CI [%+.3f, %+.3f]; sample = %.2f full-day equivalents' % (key[0], key[1], res['beta'][1], se1, 2.8 * se1, res['ci'][0][1], res['ci'][1][1],
        (sum(CLEANP) if key[0] == 'CLEAN' else sum(PAIR)) / 47.0))

out('')
GS = {}
out('3d. PASS-THROUGH BY HORIZON (LIVE chains, no 90-min exclusion): ln c_t - ln c_{t-k} on ln S_t - ln S_{t-k}, ladder FE, overlapping windows, 4h-block cluster SE; does the slope rise toward 1 with k (a lag) or stay flat below 1 (incomplete pass-through)?')
for g in ('D', 'W', 'M'):
    line = []
    for kk in (1, 2, 4, 8, 16):
        Y, X, grp, blk = [], [], [], []
        for k in LADS:
            if GROUP[k[1]] != g:
                continue
            rows = FIT[k]
            for i in range(kk, N):
                if not all(PAIR[j] for j in range(i - kk + 1, i + 1)):
                    continue
                a, b = rows[i - kk], rows[i]
                if not (a and b and a['valid'] and b['valid'] and a['ev'] == b['ev']) or S[k[0]][i] is None or S[k[0]][i - kk] is None:
                    continue
                Y.append(b['fit']['lc'] - a['fit']['lc']); X.append([math.log(S[k[0]][i] / S[k[0]][i - kk])]); grp.append(k); blk.append(BLK[i])
        if len(Y) >= 20:
            res = ols_fe(Y, X, grp, blk, B=1500)
            GS[(g, kk)] = float(res['beta'][0])
            line.append('k=%2d slope %+.3f(%.3f) 90%%CI [%+.3f,%+.3f] n=%d' % (kk, res['beta'][0], res['se'][0], res['ci'][0][0], res['ci'][1][0], res['n']))
            cell('horizon %s k=%d' % (g, kk))
        else:
            line.append('k=%2d n=%d' % (kk, len(Y)))
    out('  group %s: ' % g + ' | '.join(line))

# ------------------------------------------------------------------------------------------------ 4. inverse test
out('')
out('=' * 110)
out('4. INVERSE TEST: the tenor centre moves first.  Events: |dc^L_t| >= 1 expanding sd of that ladder (>= %d earlier dc), tenor ladders W/M/Y, CLEAN pairs at t and t+1.' % SD_MIN)
out('   confirmed = same sign and |dS_t| >= 0.5 |dc^L_t|; unconfirmed otherwise.  Outcomes at t+1 are signed by sign(dc^L_t), in units of |dc^L_t| (fraction): perp follows (dS_{t+1}), daily follows (dc^D_{t+1}), tenor continues (+) or reverts (-).')


def expsd_dc(k, i):
    xs = [DC[k][j] for j in range(1, i) if DC[k][j] is not None]
    return float(np.std(xs, ddof=1)) if len(xs) >= SD_MIN else None


def boot_mean(vals, clus, B=BOOT_B, seed=20261223):
    vals = np.asarray(vals, float)
    cl = sorted(set(clus))
    ix = {c: [j for j, cc in enumerate(clus) if cc == c] for c in cl}
    rng = np.random.RandomState(seed)
    ms = []
    for _ in range(B):
        pick = rng.randint(0, len(cl), len(cl))
        idx = [j for p in pick for j in ix[cl[p]]]
        ms.append(vals[idx].mean())
    return float(vals.mean()), tuple(np.percentile(ms, [5, 95])), len(cl)


EV = []
for k in LADS:
    if GROUP[k[1]] not in ('W', 'M'):
        continue
    for i in range(1, N - 1):
        if DC[k][i] is None or not CLEANP[i] or not CLEANP[i + 1] or dS[k[0]][i] is None:
            continue
        sd = expsd_dc(k, i)
        if sd is None or abs(DC[k][i]) < sd:
            continue
        dc = DC[k][i]
        sg = 1.0 if dc > 0 else -1.0
        conf = (dS[k[0]][i] * sg > 0) and abs(dS[k[0]][i]) >= 0.5 * abs(dc)
        o_perp = dS[k[0]][i + 1]
        o_day = DC[(k[0], 'D')][i + 1]
        o_ten = DC[k][i + 1]
        EV.append(dict(k=k, i=i, conf=conf, sg=sg, dc=abs(dc), perp=None if o_perp is None else sg * o_perp / abs(dc), day=None if o_day is None else sg * o_day / abs(dc),
                       ten=None if o_ten is None else sg * o_ten / abs(dc), u=k[0]))
out('events: %d (confirmed %d, unconfirmed %d); distinct underlyings %d, distinct UTC days %d, distinct (underlying, frame) clusters %d, distinct 4h blocks %d' % (
    len(EV), sum(e['conf'] for e in EV), sum(not e['conf'] for e in EV), len(set(e['u'] for e in EV)), len(set(DAY[e['i']] for e in EV)),
    len(set((e['u'], e['i']) for e in EV)), len(set(BLK[e['i']] for e in EV))))
for lab, sel in (('confirmed', [e for e in EV if e['conf']]), ('unconfirmed', [e for e in EV if not e['conf']])):
    for oname in ('perp', 'day', 'ten'):
        v = [e for e in sel if e[oname] is not None]
        if len(v) < 3:
            out('  %-12s %-5s n=%d (too few)' % (lab, oname, len(v)))
            continue
        m1, ci1, g1 = boot_mean([e[oname] for e in v], [(e['u'], e['i']) for e in v])
        m2, ci2, g2 = boot_mean([e[oname] for e in v], [BLK[e['i']] for e in v], seed=20261224)
        out('  %-12s next-frame %-5s: n=%2d mean %+.3f of |dc|  90%% CI by (und,frame) [%+.3f,%+.3f] G=%d | by 4h block [%+.3f,%+.3f] G=%d' % (lab, oname, len(v), m1, ci1[0], ci1[1], g1, ci2[0], ci2[1], g2))
        cell('inverse %s %s' % (lab, oname))
out('  reading key: unconfirmed tenor move with perp-follows > 0 means the tenor ladder LED; tenor-continues < 0 means the move reverted (a ladder-level basis shift, OVERREACT-806 territory).')

# ------------------------------------------------------------------------------------------------ 5. rule T
out('')
out('=' * 110)
out('5. PRE-REGISTERED RULE T: buy the stale side of the nearest-50c rung of a W/M ladder after a >= 1 sd perp move the tenor centre under-followed')


def near50(rec):
    best = None
    for r in rec['rungs']:
        yb, ya = r['yb'], r['ya']
        if yb is None or ya is None or not ya > yb or ya - yb > SPREAD_MAX + 1e-9:
            continue
        mid = (yb + ya) / 2
        if 0.2 <= mid <= 0.8 and (best is None or abs(mid - 0.5) < abs((best['yb'] + best['ya']) / 2 - 0.5)):
            best = r
    return best


def side_px(r, side):                                              # ask, ask size, bid, bid size for the held side
    if side == 'Y':
        return r['ya'], r['yas'], r['yb'], r['ybs']
    na = None if r['yb'] is None else 1.0 - r['yb']
    nb = None if r['ya'] is None else 1.0 - r['ya']
    return na, r['ybs'], nb, r['yas']


def find_rung(rec, rid):
    for r in rec['rungs']:
        if r['id'] == rid:
            return r
    return None


def run_rule(mask, h=2, trig=1.0, stale=0.5, groups=('W', 'M'), allrungs=False, markmid=False, silent=True):
    trades, cens = [], collections.Counter()
    busy = {}
    for i in range(2, N):
        for k in LADS:
            if GROUP[k[1]] not in groups:
                continue
            u = k[0]
            if DC[k][i] is None or dS[u][i] is None or not mask[i]:
                continue
            sd = expsd(u, i)
            if sd is None or abs(dS[u][i]) < trig * sd:
                continue
            sg = 1.0 if dS[u][i] > 0 else -1.0
            if not (sg * DC[k][i] <= stale * abs(dS[u][i])):
                continue
            if busy.get(k, -1) >= i:
                cens['busy'] += 1
                continue
            rec = FIT[k][i]
            cand = []
            if allrungs:
                for r in rec['rungs']:
                    yb, ya = r['yb'], r['ya']
                    if yb is None or ya is None or not ya > yb or ya - yb > SPREAD_MAX + 1e-9:
                        continue
                    if 0.2 <= (yb + ya) / 2 <= 0.8:
                        cand.append(r)
            else:
                r = near50(rec)
                if r:
                    cand.append(r)
            if not cand:
                cens['no rung'] += 1
                continue
            busy[k] = i + h - 1 if True else i
            for r in cand:
                side = 'Y' if sg > 0 else 'N'
                ask, asz, _, _ = side_px(r, side)
                if ask is None or asz < C_LOT:
                    cens['ask size < %d' % C_LOT] += 1
                    continue
                j = i + h
                if j >= N or TS[j] - TS[i] > h * 35 * 60 or not LIVE[j] or FIT[k][j] is None or FIT[k][j]['ev'] != rec['ev']:
                    cens['exit frame missing/not live'] += 1
                    continue
                r2 = find_rung(FIT[k][j], r['id'])
                if r2 is None:
                    cens['rung missing at exit'] += 1
                    continue
                if markmid:
                    if r2['yb'] is None or r2['ya'] is None:
                        cens['no two-sided mid at exit'] += 1
                        continue
                    xp = (r2['yb'] + r2['ya']) / 2 if side == 'Y' else 1.0 - (r2['yb'] + r2['ya']) / 2
                else:
                    _, _, xp, _ = side_px(r2, side)
                    if xp is None:
                        cens['no bid at exit'] += 1
                        continue
                fi, fo = fee_c(ask), fee_c(xp)
                net = 100.0 * (xp - ask) - fi - (0.0 if markmid else fo)
                f = rec['fit']
                lcs = f['lc']
                # booked edge at the two vols
                prev = FIT[k][i - 1]['fit']
                lcstar = prev['lc'] + dS[u][i]
                T = (rec['close'] - TS[i]) / (365 * 86400)
                s7 = sigma7(u, TS[i])
                lnK = math.log(r['K'])

                def fair(w):
                    py = float(norm.cdf((lcstar - lnK) / w))
                    return py if side == 'Y' else 1.0 - py
                ea = None if s7 is None else 100.0 * (fair(s7 * math.sqrt(T)) - ask) - fee_c(ask)
                eb = 100.0 * (fair(f['w']) - ask) - fee_c(ask)
                z = (f['lc'] - lnK) / f['w']
                full = 100.0 * float(norm.pdf(z)) / f['w'] * abs(dS[u][i])        # cents a full catch-up of this perp move would add to the rung
                spread_rt = 100.0 * ((ask - xp) if not markmid else 0.0)
                trades.append(dict(k=k, u=u, i=i, id=r['id'], side=side, ask=ask, asz=asz, bid=xp, net=net, fi=fi, fo=fo, ea=ea, eb=eb, full=full,
                                   gross_mid=None, dS=dS[u][i], dc=DC[k][i], rt_cost=100.0 * (ask - xp) + fi + fo if not markmid else None, s7=s7, w=f['w'], T=T,
                                   conf=(sg * DC[k][i] > 0 and abs(dS[u][i]) >= 0.5 * abs(DC[k][i])) or sg * DC[k][i] <= 0))
    return trades, cens


def summarise(tr, label, show=True):
    if not tr:
        out('  %-46s n=0' % label)
        return None
    v = [t['net'] for t in tr]
    c1 = [(t['u'], t['i']) for t in tr]
    c2 = [BLK[t['i']] for t in tr]
    m, ci1, g1 = boot_mean(v, c1)
    _, ci2, g2 = boot_mean(v, c2, seed=20261224)
    nd = len(set(DAY[t['i']] for t in tr))
    out('  %-46s n=%3d clusters(und,frame)=%2d days=%d blocks=%d | mean net %+6.2fc median %+6.2fc win %4.0f%% | 90%% CI (und,frame) [%+.2f,%+.2f] 4h-block [%+.2f,%+.2f]' % (
        label, len(tr), g1, nd, g2, m, float(np.median(v)), 100.0 * np.mean([x > 0 for x in v]), ci1[0], ci1[1], ci2[0], ci2[1]))
    cell('T ' + label)
    return m, ci1, ci2, g1, nd


out('Entries and exits, exact fee at C=%d (cents per contract), CLEAN sample, h=2 [PRIMARY]:' % C_LOT)
PRIM, CENS = run_rule(CLEANP)
out('  censored/blocked: %s' % dict(CENS))
for t in PRIM:
    out('  %s %-12s %s %-34s t=%s dS %+6.1fbp dc %+6.1fbp ask %.2f(sz %.0f) bid@h2 %.2f net %+6.2fc [fee in %.2f out %.2f] booked edge vol7d %s volFit %+.2fc fullCatchUp %+.2fc (sigma7 %s, w %.4f)' % (
        DAY[t['i']], t['k'][0] + '/' + t['k'][1], t['side'], t['id'].split('K:')[1], iso(TS[t['i']])[6:], 1e4 * t['dS'], 1e4 * t['dc'], t['ask'], t['asz'], t['bid'], t['net'],
        t['fi'], t['fo'], 'n/a' if t['ea'] is None else '%+.2fc' % t['ea'], t['eb'], t['full'], 'n/a' if t['s7'] is None else '%.1f%%' % (100 * t['s7']), t['w']))
res_prim = summarise(PRIM, 'PRIMARY CLEAN h=2 nearest-50c bid-mark')
if PRIM:
    rt = [t['rt_cost'] for t in PRIM]
    out('  cost anatomy of the primary entries (cents per contract): half-spread paid at entry + exit spread %.2f, fee in %.2f, fee out %.2f, round-trip total %.2f (mean); full catch-up of the perp move adds %.2f (mean), break-even catch-up fraction %.2f (median of per-entry cost/full)' % (
        np.mean([100 * (t['ask'] - t['bid']) for t in PRIM]), np.mean([t['fi'] for t in PRIM]), np.mean([t['fo'] for t in PRIM]), np.mean(rt), np.mean([t['full'] for t in PRIM]),
        float(np.median([t['rt_cost'] / t['full'] for t in PRIM if t['full'] > 0]))))
    ea = [t['ea'] for t in PRIM if t['ea'] is not None]
    out('  booked edge (c*=c_{t-1}+dS, stale side vs ask, after exact entry fee): at 7-day vol mean %+.2fc median %+.2fc positive %d of %d; at ladder-fitted w mean %+.2fc median %+.2fc positive %d of %d' % (
        np.mean(ea) if ea else float('nan'), np.median(ea) if ea else float('nan'), sum(x > 0 for x in ea), len(ea),
        np.mean([t['eb'] for t in PRIM]), np.median([t['eb'] for t in PRIM]), sum(t['eb'] > 0 for t in PRIM), len(PRIM)))
    out('  capacity: displayed ask size at entry (contracts) min %.0f median %.0f max %.0f; notional at the displayed size median $%.0f; filled lot assumed %d' % (
        min(t['asz'] for t in PRIM), np.median([t['asz'] for t in PRIM]), max(t['asz'] for t in PRIM), np.median([t['asz'] * t['ask'] for t in PRIM]), C_LOT))
    xb = []
    for t in PRIM:
        rr = find_rung(FIT[t['k']][t['i'] + 2], t['id'])
        xb.append(side_px(rr, t['side'])[3])
    out('  exit capacity: displayed bid size at the h=2 exit (contracts) min %.0f median %.0f; entries whose exit bid showed >= %d contracts: %d of %d' % (min(xb), np.median(xb), C_LOT, sum(x >= C_LOT for x in xb), len(xb)))
    byk = collections.Counter(t['k'][0] + '/' + t['k'][1] for t in PRIM)
    out('  entries by ladder: %s; by underlying: %s' % (dict(sorted(byk.items())), dict(sorted(collections.Counter(t['u'] for t in PRIM).items()))))

out('')
out('Variants (each is a reported cell; the PRIMARY was fixed first):')
V = {}
V['V1 LIVE sample, h=2'] = run_rule(PAIR)[0]
V['V2 CLEAN h=1'] = run_rule(CLEANP, h=1)[0]
V['V3 CLEAN h=3'] = run_rule(CLEANP, h=3)[0]
V['V4 CLEAN h=2 all rungs mid 20-80c (per rung)'] = run_rule(CLEANP, allrungs=True)[0]
V['V5 CLEAN h=2 mid-mark at exit, entry fee only (gross-ish)'] = run_rule(CLEANP, markmid=True)[0]
V['V6 CLEAN h=2 trigger 0.5 sd'] = run_rule(CLEANP, trig=0.5)[0]
V['V7 CLEAN h=2 trigger 2.0 sd'] = run_rule(CLEANP, trig=2.0)[0]
V['V8 CLEAN h=2 weekly only'] = run_rule(CLEANP, groups=('W',))[0]
V['V9 CLEAN h=2 month-end only'] = run_rule(CLEANP, groups=('M',))[0]
V['V10 CLEAN h=2 stale if tenor moved < 0.25 of perp'] = run_rule(CLEANP, stale=0.25)[0]
for name, tr in V.items():
    summarise(tr, name)
def run_rule_excl(excl):
    tr, ce = run_rule(CLEANP)
    return [t for t in tr if t['k'] not in excl]


V11 = run_rule_excl({('WTI', 'M'), ('GOLD', 'Y')})
summarise(V11, 'V11 (post hoc) primary without WTI/M and GOLD/Y (noisy fits)')
first_sd = min(i for i in range(N) if expsd('GOLD', i) is not None)
zone_live = [i for i in range(first_sd, N) if PAIR[i] and not CLEANP[i]]
out('  why V1 (LIVE) equals the primary: the expanding-sd gate needs %d earlier pairs, first reached at frame %d (%s); live frames after that and inside a +-90 min zone: %d (%s); tenor dc valid on them for %d ladder-frames, of which entries: %d' % (
    SD_MIN, first_sd, iso(TS[first_sd]), len(zone_live), ', '.join(iso(TS[i]) for i in zone_live),
    sum(1 for i in zone_live for k in LADS if GROUP[k[1]] in ('W', 'M') and DC[k][i] is not None), len(V['V1 LIVE sample, h=2']) - len(PRIM)))
# leave-one-underlying-out on the primary
out('  leave-one-underlying-out on the primary:')
for u in UND:
    summarise([t for t in PRIM if t['u'] != u], 'PRIMARY without %s' % u)
out('  concentration: largest single net %s, mean without it %s' % (('%+.2fc' % max(t['net'] for t in PRIM)) if PRIM else 'n/a',
    ('%+.2fc' % np.mean(sorted(t['net'] for t in PRIM)[:-1])) if len(PRIM) > 1 else 'n/a'))

# cost and capacity anatomy at the nearest-50c rung of every tenor ladder (all valid live frames, not only entries)
out('')
out('5b. COST AND CAPACITY ANATOMY at the nearest-50c rung (mid 20-80c) of each tenor ladder, all valid live frames; cents per contract; exact fee at C=%d and C=1' % C_LOT)
out('%-12s %5s %8s %9s %10s %10s %8s %8s %9s %9s' % ('ladder', 'n', 'spread', 'fee@C10', 'fee@C1', 'RT(sp+2fee)', 'askSz', 'bidSz', 'vol24', 'oi'))
for k in LADS:
    if GROUP[k[1]] == 'D':
        continue
    sp, f10, f1, asz, bsz, v24, oi = [], [], [], [], [], [], []
    for i in range(N):
        rec = FIT[k][i]
        if not (rec and rec['valid'] and LIVE[i]):
            continue
        r = near50(rec)
        if not r:
            continue
        mid = (r['yb'] + r['ya']) / 2
        sp.append(100 * (r['ya'] - r['yb']))
        f10.append(fee_c(r['ya'])); f1.append(fee_c(r['ya'], 1))
        asz.append(r['yas']); bsz.append(r['ybs'])
        for m in SN[i]['markets']:
            if m['id'] == r['id']:
                v24.append(m['vol24']); oi.append(m['oi'])
    if sp:
        out('%-12s %5d %8.2f %9.2f %10.2f %10.2f %8.0f %8.0f %9.0f %9.0f' % (k[0] + '/' + k[1], len(sp), np.median(sp), np.median(f10), np.median(f1), np.median(sp) + 2 * np.median(f10),
            np.median(asz), np.median(bsz), np.median(v24), np.median(oi)))
out('  perp reference (paper broker, taker only): 12 bps of notional per fill = 24 bps round trip = %.1f x the gold perp 30-min sd (%.1f bp); the perp is therefore not a cheaper vehicle than the rung for a one-frame catch-up; not modelled further.' % (
    24.0 / (1e4 * np.std([x for x in dS['GOLD'] if x is not None], ddof=1)), 1e4 * np.std([x for x in dS['GOLD'] if x is not None], ddof=1)))

out('')
out('5c. BREAK-EVEN PERP MOVE if the tenor ladder did not move at all (worst-case lag): round-trip cost / rung sensitivity at the money (phi(0)/w per unit ln S), live frames')
out('%-12s %9s %12s %14s %13s %16s' % ('ladder', 'w (med)', 'cents/bp', 'RT cost (c)', 'break-even bp', 'live pairs >= that'))
for k in LADS:
    if GROUP[k[1]] == 'D':
        continue
    ws, rts = [], []
    for i in range(N):
        rec = FIT[k][i]
        if not (rec and rec['valid'] and LIVE[i]):
            continue
        r = near50(rec)
        if r:
            ws.append(rec['fit']['w']); rts.append(100 * (r['ya'] - r['yb']) + 2 * fee_c(r['ya']))
    if not ws:
        continue
    w, rt = float(np.median(ws)), float(np.median(rts))
    cpb = 100.0 * float(norm.pdf(0.0)) / w / 1e4
    be = rt / cpb
    cnt = sum(1 for x in dS[k[0]] if x is not None and abs(x) * 1e4 >= be)
    npairs = sum(1 for x in dS[k[0]] if x is not None)
    out('%-12s %9.4f %12.3f %14.2f %13.1f %10d of %d' % (k[0] + '/' + k[1], w, cpb, rt, be, cnt, npairs))
out('  harvestable-shortfall version: if only the measured shortfall (1 - slope at k=4 frames, section 3d: W %.3f, M %.3f) of a perp move were still to come, the perp move needed to repay the round trip is RT / (shortfall x cents/bp):' % (1 - GS.get(('W', 4), float('nan')), 1 - GS.get(('M', 4), float('nan'))))
for k in LADS:
    g = GROUP[k[1]]
    if g not in ('W', 'M'):
        continue
    ws, rts = [], []
    for i in range(N):
        rec = FIT[k][i]
        if rec and rec['valid'] and LIVE[i] and near50(rec):
            r = near50(rec)
            ws.append(rec['fit']['w']); rts.append(100 * (r['ya'] - r['yb']) + 2 * fee_c(r['ya']))
    if ws and (g, 4) in GS and GS[(g, 4)] < 1.0:
        cpb = 100.0 * float(norm.pdf(0.0)) / float(np.median(ws)) / 1e4
        sf = 1.0 - GS[(g, 4)]
        out('     %-12s break-even perp move %.0f bp (shortfall %.3f) vs live sd %.0f bp' % (k[0] + '/' + k[1], float(np.median(rts)) / (sf * cpb), sf, 1e4 * np.std([x for x in dS[k[0]] if x is not None], ddof=1)))
out('  reading: even a ladder that ignored the perp move entirely would need a perp move of the break-even size in ONE 30-min frame to repay a taker round trip; live pairs that big are counted in the last column.')

# ------------------------------------------------------------------------------------------------ 6. verdict arithmetic and plan
out('')
out('=' * 110)
out('6. DECISION ARITHMETIC AND MEASUREMENT PLAN')
nclus = res_prim[3] if res_prim else 0
ndays = res_prim[4] if res_prim else 0
cd = sum(CLEANP) / 47.0
out('primary clusters (und,frame) %d over %d UTC days; claim bar needs >= 30 clusters and >= 5 days -> %s' % (nclus, ndays, 'MET' if (nclus >= 30 and ndays >= 5) else 'NOT MET: result is UNTESTABLE as a trade rule on this sample'))
if nclus:
    rate = nclus / cd
    need = max(math.ceil(30 / rate), 5)
    out('cluster rate %.1f per full-day equivalent (%.2f equivalents in CLEAN) -> %d full trading days of CLEAN frames needed for 30 clusters (at least 5 days); '
        'with 4 W + 6 M ladders replaced each week this assumes the same ladder count' % (rate, cd, need))
for key in (('CLEAN', 'W'), ('CLEAN', 'M')):
    if key in REG:
        res = REG[key]
        out('lag regression %s: b1 %+.3f (SE %.3f); sum b0..b3 %+.3f; SE scales as 1/sqrt(days): days to a b1 SE of 0.05 (detect 0.14): %.1f' % (
            key, res['beta'][1], res['se'][1], float(res['beta'].sum()), cd * (res['se'][1] / 0.05) ** 2))
out('')
out('7. SELECTED-CELL ACCOUNTING: %d cells were printed (LOO rows, regressions incl. splits and per-ladder, inverse cells, rule T primary + variants + leave-outs); the primary rule was fixed first.' % len(VARIANTS))
out('End of run.')
