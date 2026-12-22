"""OVERREACT-809: cross-metal lead-lag (gold -> silver / platinum / palladium / copper / aluminium).  Read-only research.

Questions
  A  (30 days of HOURLY candles, 6 metal perps)   does the gold perp lead the other metal perps by one hour?
  B  (24 h of 2-minute perp tape)                  does it lead at 2 / 10 / 30 minutes?
  C  (30-minute ladder frames in data/snaps)       does the silver (or copper) daily ladder's fitted centre lag its OWN perp
                                                   after a big GOLD move, i.e. do makers key off a lagging reference?
  D  (rung level, markout against perp-implied digitals at two independent vols)  would a taker trade on C pay?
  E  (break-even)                                  how big a lag could this sample have missed, and could it pay a fee?

Reads only data/snaps/*/*.json.gz, data/meta/perp_tape.json, data/cache/perp_candles.json.  No network, no writes,
no credentials.  Every number in research/ideas/OVERREACT-809.md is printed by this script.
Run:  python3 -I research/notes/overreact-metal-leadlag-2026-12-22.py   (deterministic: seeded bootstraps)

Look-ahead rules: a signal at time t uses information <= t (thresholds are expanding sds of EARLIER observations); outcomes use t+1.
Labelled exceptions: none in the signal; the trailing-vol input for section D uses only candles stamped <= the frame.
"""
import gzip, glob, json, math, os, sys, bisect, datetime
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
UTC = datetime.timezone.utc
RNG = np.random.default_rng(809)
BOOT = 4000


def out(*a):
    print(*a)
    sys.stdout.flush()


def iso(ts):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')


def fee_ct(p):          # taker fee per contract, dollars, spec formula WITHOUT rounding (100-lot rounding ~ 0)
    return 0.07 * p * (1.0 - p)


def day_of(ts):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime('%Y-%m-%d')


def ols(y, X):
    X = np.column_stack([np.ones(len(y))] + list(X))
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ b
    return b, e


def cluster_boot_ols(y, X, groups, idx=1, B=BOOT):
    """pairs bootstrap resampling whole groups; returns coef, 5th, 95th percentile of coefficient number idx (1 = first regressor)."""
    y = np.asarray(y); X = [np.asarray(x) for x in X]; g = np.asarray(groups)
    ug = sorted(set(g.tolist()))
    pos = {u: np.where(g == u)[0] for u in ug}
    b0, _ = ols(y, X)
    bs = []
    for _ in range(B):
        pick = RNG.integers(0, len(ug), len(ug))
        ii = np.concatenate([pos[ug[k]] for k in pick])
        try:
            b, _ = ols(y[ii], [x[ii] for x in X])
        except Exception:
            continue
        bs.append(b[idx])
    bs = np.array(bs)
    return b0[idx], float(np.percentile(bs, 5)), float(np.percentile(bs, 95)), float(np.std(bs))


def cluster_boot_mean(v, groups, B=BOOT):
    v = np.asarray(v, float); g = np.asarray(groups)
    ug = sorted(set(g.tolist())); pos = {u: np.where(g == u)[0] for u in ug}
    bs = []
    for _ in range(B):
        pick = RNG.integers(0, len(ug), len(ug))
        ii = np.concatenate([pos[ug[k]] for k in pick])
        bs.append(v[ii].mean())
    bs = np.array(bs)
    return float(v.mean()), float(np.percentile(bs, 5)), float(np.percentile(bs, 95)), len(ug)


# ============================================================================================ A. hourly candles
CC = json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))['candles']
METALS = ['KXGOLDPERP', 'KXSILVERPERP', 'KXPLATINUMPERP', 'KXPALLADIUMPERP', 'KXCOPPERPERP', 'KXALUMINUMPERP']
SHORT = {'KXGOLDPERP': 'gold', 'KXSILVERPERP': 'silver', 'KXPLATINUMPERP': 'platinum', 'KXPALLADIUMPERP': 'palladium',
         'KXCOPPERPERP': 'copper', 'KXALUMINUMPERP': 'aluminium'}
out('=' * 110)
out('A. HOURLY CANDLES (data/cache/perp_candles.json), 30 days, columns [ts, open, high, low, close, vol]')
CL = {}
HL = {}
for p in METALS:
    CL[p] = {int(r[0]): r[4] for r in CC[p]}
    HL[p] = {int(r[0]): (r[2], r[3]) for r in CC[p]}
    out('  %-10s %3d candles %s .. %s, flat (high==low) %d, close==prev close %d' % (
        SHORT[p], len(CL[p]), iso(CC[p][0][0]), iso(CC[p][-1][0]), sum(1 for r in CC[p] if r[2] == r[3]),
        sum(1 for a, b in zip(CC[p][:-1], CC[p][1:]) if a[4] == b[4])))
common = sorted(set.intersection(*[set(CL[p]) for p in METALS]))
out('  hours present for all six metals: %d (gold/silver also have weekend candles; the other four do not trade at weekends)' % len(common))
cs = set(common)
valid = [t for t in common if (t - 3600) in cs]                     # return for hour t = close[t]/close[t-1h]
RET = {p: {t: math.log(CL[p][t] / CL[p][t - 3600]) for t in valid} for p in METALS}
out('  hourly log returns on the common set: %d.  zero-return share: ' % len(valid)
    + ', '.join('%s %.1f%%' % (SHORT[p], 100 * np.mean([RET[p][t] == 0 for t in valid])) for p in METALS))
out('  hourly sd (bps): ' + ', '.join('%s %.1f' % (SHORT[p], 1e4 * np.std([RET[p][t] for t in valid], ddof=1)) for p in METALS))
# gold & silver only, incl. weekends, for the weekend remark
gs_all = sorted(set(CL['KXGOLDPERP']) & set(CL['KXSILVERPERP']))
gs_val = [t for t in gs_all if (t - 3600) in set(gs_all)]
wk = [t for t in gs_val if datetime.datetime.fromtimestamp(t, UTC).weekday() in (5, 6)]
out('  gold+silver weekend hours: %d; silver zero-return share on them %.1f%%, gold %.1f%%' % (
    len(wk), 100 * np.mean([CL['KXSILVERPERP'][t] == CL['KXSILVERPERP'][t - 3600] for t in wk]),
    100 * np.mean([CL['KXGOLDPERP'][t] == CL['KXGOLDPERP'][t - 3600] for t in wk])))

# pairs (t, t+1h) both valid
pair_t = [t for t in valid if (t + 3600) in set(valid)]
DAYS = np.array([day_of(t) for t in pair_t])
out('  consecutive-hour pairs: %d over %d UTC days' % (len(pair_t), len(set(DAYS.tolist()))))
g0 = np.array([RET['KXGOLDPERP'][t] for t in pair_t]) * 1e4          # gold return in hour t, bps
g1 = np.array([RET['KXGOLDPERP'][t + 3600] for t in pair_t]) * 1e4


def hourly_table(leader, followers, tag):
    L0 = np.array([RET[leader][t] for t in pair_t]) * 1e4
    L1 = np.array([RET[leader][t + 3600] for t in pair_t]) * 1e4
    out('  --- leader = %s: %s' % (SHORT[leader], tag))
    out('  %-10s | corr contemp | beta contemp [90%% CI day-cluster] | corr(L_t, F_t+1) | lead slope b1 on L_t | controlling F_t [90%% CI] | reverse F_t -> L_t+1 [90%% CI]' % 'follower')
    res = {}
    for f in followers:
        F0 = np.array([RET[f][t] for t in pair_t]) * 1e4
        F1 = np.array([RET[f][t + 3600] for t in pair_t]) * 1e4
        c0 = np.corrcoef(L0, F0)[0, 1]
        bc = cluster_boot_ols(F0, [L0], DAYS)
        c1 = np.corrcoef(L0, F1)[0, 1]
        b1 = cluster_boot_ols(F1, [L0, F0], DAYS, idx=1)
        r1 = cluster_boot_ols(L1, [F0, L0], DAYS, idx=1)
        # slope without control
        bn = cluster_boot_ols(F1, [L0], DAYS, idx=1)
        out('  %-10s | %+.3f | %+.3f [%+.3f, %+.3f] | %+.3f | %+.3f [%+.3f, %+.3f] | %+.3f [%+.3f, %+.3f] | %+.3f [%+.3f, %+.3f]' % (
            SHORT[f], c0, bc[0], bc[1], bc[2], c1, bn[0], bn[1], bn[2], b1[0], b1[1], b1[2], r1[0], r1[1], r1[2]))
        res[f] = dict(beta=bc[0], b1=bn[0], b1lo=bn[1], b1hi=bn[2], b1c=b1[0], b1chi=b1[2], n=len(F0))
    return res


out('A1. lead regressions, all common weekday hours (n pairs above); bps per bps')
resA = hourly_table('KXGOLDPERP', [p for p in METALS if p != 'KXGOLDPERP'], 'hour t gold return -> hour t+1 follower return')
# robustness: drop the 3 hours around the daily break (22,23,00 UTC) for the perps that close, and drop all returns < 0.5 sd flat noise: skip
# A2: big gold hours (event study)
out('A2. EVENT STUDY: hour t gold |return| >= k x (expanding sd of EARLIER gold hourly returns, >= 48 of them); outcome = follower return in hour t+1 x sign(gold hour t), bps')
sdexp = {}
gold_series = [(t, RET['KXGOLDPERP'][t]) for t in valid]
for k_i, t in enumerate(valid):
    prev = [r for _, r in gold_series[:k_i]]
    sdexp[t] = float(np.std(prev, ddof=1)) if len(prev) >= 48 else None
vset = set(valid)
for K in (1.0, 1.5, 2.0, 3.0):
    out('  k = %.1f' % K)
    sel = [t for t in pair_t if sdexp[t] and abs(RET['KXGOLDPERP'][t]) >= K * sdexp[t]]
    dsel = [day_of(t) for t in sel]
    for f in [p for p in METALS if p != 'KXGOLDPERP']:
        sg = np.array([math.copysign(1, RET['KXGOLDPERP'][t]) for t in sel])
        y = np.array([RET[f][t + 3600] * 1e4 for t in sel]) * sg
        yc = np.array([RET[f][t] * 1e4 for t in sel]) * sg       # same-hour move (contemporaneous) for scale
        m, lo, hi, ng = cluster_boot_mean(y, dsel)
        mc = yc.mean()
        out('    %-10s n=%3d days=%2d  next-hour follower move in gold direction %+6.2f bps [90%% day-cluster %+6.2f, %+6.2f]; same-hour move %+6.2f; mean gold hour |%.0f| bps; mean follower |next hour| %.1f' % (
            SHORT[f], len(sel), ng, m, lo, hi, mc, np.mean([abs(RET['KXGOLDPERP'][t]) * 1e4 for t in sel]), np.mean(np.abs(y))))
out('A3. does silver lead gold / copper lead gold etc.? (leader = silver, followers = rest)')
hourly_table('KXSILVERPERP', [p for p in METALS if p != 'KXSILVERPERP'], 'hour t silver return -> hour t+1 follower return')

# A4 staleness: platinum/aluminium candles have a thin last print; spread vs hourly sd (from tape _spread)
TAPE = json.load(open(os.path.join(R, 'data', 'meta', 'perp_tape.json')))
out('A4. tape _spread (relative spread, data/meta/perp_tape.json): ' + ', '.join('%s %.4f%%' % (SHORT[p], 100 * TAPE['_spread'][p]) for p in METALS))

# ============================================================================================ B. 2-minute tape
out('=' * 110)
out('B. 2-MINUTE PERP TAPE (data/meta/perp_tape.json): rows [ts, bid, ask, last, ref]')
rows = {p: TAPE[p] for p in METALS}
tsg = [r[0] for r in rows['KXGOLDPERP']]
out('  gold rows %d %s .. %s; median spacing %.0f s' % (len(tsg), iso(tsg[0]), iso(tsg[-1]), float(np.median(np.diff(tsg)))))
same = {p: sum(1 for a, b in zip(rows[p], rows['KXGOLDPERP']) if abs(a[0] - b[0]) <= 3) for p in METALS}
out('  rows within 3 s of the gold row (same index): ' + ', '.join('%s %d' % (SHORT[p], n) for p, n in same.items()))
# grid by gold timestamps, nearest row of each perp within 5 s
grid = []
Sx = {p: [] for p in METALS}
for i, t in enumerate(tsg):
    ok = True
    vals = {}
    for p in METALS:
        xs = [r[0] for r in rows[p]]
        j = bisect.bisect_left(xs, t - 5)
        if j < len(xs) and abs(xs[j] - t) <= 5:
            vals[p] = rows[p][j]
        else:
            ok = False
    if ok:
        grid.append(t)
        for p in METALS:
            Sx[p].append(vals[p])
out('  grid rows with all six metals: %d' % len(grid))
grid = np.array(grid)
# break mask: drop any step touching 22:00-23:00Z (daily break for the closing perps)
hr = np.array([datetime.datetime.fromtimestamp(t, UTC).hour for t in grid])
REF = {p: np.log(np.array([r[4] for r in Sx[p]])) for p in METALS}
MID = {p: np.log(np.array([(r[1] + r[2]) / 2 for r in Sx[p]])) for p in METALS}
out('  share of 2-min steps where the index (ref) did not change: ' + ', '.join('%s %.0f%%' % (SHORT[p], 100 * np.mean(np.diff(REF[p]) == 0)) for p in METALS))
out('  share of 2-min steps where the bid-ask mid did not change:  ' + ', '.join('%s %.0f%%' % (SHORT[p], 100 * np.mean(np.diff(MID[p]) == 0)) for p in METALS))


def xcorr(Lg, Fg, step, lags, mask_hours=True):
    """non-overlapping `step`-row returns (step*2 min); corr(L_t, F_{t+lag}) for lag in lags (lag in units of the return window)."""
    n = len(Lg)
    idx = np.arange(0, n - step, step)
    L = np.array([Lg[i + step] - Lg[i] for i in idx]) * 1e4
    F = np.array([Fg[i + step] - Fg[i] for i in idx]) * 1e4
    bad = np.array([(hr[i] == 22 or hr[i + step] == 22 or (hr[i] == 21 and hr[min(i + step, n - 1)] == 23)) for i in idx])
    res = []
    for lag in lags:
        if lag >= 0:
            a = np.arange(0, len(idx) - lag)
            li, fi = a, a + lag
        else:
            a = np.arange(-lag, len(idx))
            li, fi = a, a + lag
        keep = ~(bad[li] | bad[fi])
        li, fi = li[keep], fi[keep]
        c = np.corrcoef(L[li], F[fi])[0, 1]
        # block bootstrap by 2-hour blocks on the (li) times
        blk = (grid[idx[li]] // 7200).astype(int)
        bs = []
        ub = sorted(set(blk.tolist())); pos = {u: np.where(blk == u)[0] for u in ub}
        for _ in range(1500):
            pk = RNG.integers(0, len(ub), len(ub)); ii = np.concatenate([pos[ub[k]] for k in pk])
            if np.std(L[li][ii]) > 0 and np.std(F[fi][ii]) > 0:
                bs.append(np.corrcoef(L[li][ii], F[fi][ii])[0, 1])
        res.append((lag, c, float(np.percentile(bs, 5)), float(np.percentile(bs, 95)), len(li)))
    return res


for kind, ser in (('ref (index)', REF), ('bid-ask mid', MID)):
    out('B1. cross-correlation corr(gold_t, follower_{t+lag}) of non-overlapping returns, %s;  lag in return windows; [90%% 2h-block bootstrap]' % kind)
    for step, nm in ((1, '2 min'), (5, '10 min'), (15, '30 min')):
        for f in ['KXSILVERPERP', 'KXPLATINUMPERP', 'KXPALLADIUMPERP', 'KXCOPPERPERP', 'KXALUMINUMPERP']:
            r = xcorr(ser['KXGOLDPERP'], ser[f], step, (-1, 0, 1))
            out('  %-6s %-10s ' % (nm, SHORT[f]) + ' | '.join('lag %+d: %+.3f [%+.3f, %+.3f] n=%d' % x for x in r))
B_sd = {}
for p in METALS:
    d = np.diff(REF[p])
    B_sd[p] = 1e4 * np.std(d)
out('  2-min index-return sd (bps): ' + ', '.join('%s %.2f' % (SHORT[p], B_sd[p]) for p in METALS))

# ============================================================================================ C. ladders
out('=' * 110)
out('C. 30-MINUTE LADDER FRAMES: does the silver / copper ladder centre lag its own perp after a big GOLD move?')
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
N = len(SN)
TS = [s['ts'] for s in SN]
LAD_SER = {'KXSILVERD': 'KXSILVERPERP', 'KXGOLDD': 'KXGOLDPERP', 'KXCOPPERD': 'KXCOPPERPERP'}
PERPS = ['KXGOLDPERP', 'KXSILVERPERP', 'KXCOPPERPERP', 'KXPLATINUMPERP', 'KXPALLADIUMPERP', 'KXALUMINUMPERP', 'KXWTIFUTURE', 'KXBRENTFUTURE']
allser = set(m['series'] for s in SN for m in s['markets'])
out('  frames %d %s .. %s.  daily-ladder series present for: %s;  platinum/palladium/aluminium series present: %s' % (
    N, iso(TS[0]), iso(TS[-1]), [x for x in LAD_SER if x in allser],
    [x for x in sorted(allser) if any(k in x for k in ('PLAT', 'PALL', 'ALUM'))] or 'NONE (those three metals have perps only)'))
OPEN = {p: [bool((s['perps'].get('P:' + p) or {}).get('open')) for s in SN] for p in PERPS}
SS = {}
for p in PERPS:
    arr = []
    for s in SN:
        q = s['perps'].get('P:' + p)
        arr.append(q['ref'] / q['cs'] if q and q.get('ref') and q.get('cs') else None)
    SS[p] = arr
LIVE = [OPEN['KXWTIFUTURE'][i] and OPEN['KXBRENTFUTURE'][i] for i in range(N)]       # venue calendar from the energy flags
flips = []
for p in ('KXWTIFUTURE', 'KXBRENTFUTURE'):
    for i in range(1, N):
        if OPEN[p][i] != OPEN[p][i - 1]:
            flips.append((i - 1, i))
ZN = [any(TS[a] - 5400 <= TS[i] <= TS[b] + 5400 for a, b in set(flips)) for i in range(N)]
# silver / gold / copper flags: do they ever flip?
out('  open-flag flips per perp: ' + ', '.join('%s %d' % (SHORT[p], sum(1 for i in range(1, N) if OPEN[p][i] != OPEN[p][i - 1])) for p in ('KXGOLDPERP', 'KXSILVERPERP', 'KXCOPPERPERP'))
    + '; frames venue-live (WTI & Brent open) %d of %d; inside +-90 min of an energy flip %d' % (sum(LIVE), N, sum(ZN)))
# longest run of an exactly unchanged ref (frozen index) per metal
for p in ('KXGOLDPERP', 'KXSILVERPERP', 'KXCOPPERPERP'):
    run = best = 0
    for i in range(1, N):
        run = run + 1 if SS[p][i] == SS[p][i - 1] else 0
        best = max(best, run)
    out('  %-10s longest run of exactly equal consecutive frame refs: %d' % (SHORT[p], best))

SPREAD_MAX = 0.05
YEAR = 365.25 * 86400


def anchors(rungs):
    A = []
    for r in rungs:
        yb, ya = r['yb'], r['ya']
        if yb is None or ya is None or not (ya > yb) or ya - yb > SPREAD_MAX + 1e-9:
            continue
        mid = (yb + ya) / 2
        if 0.03 <= mid <= 0.97:
            A.append((r['K'], mid))
    A.sort()
    return A


def fit_norm(A):
    K = np.array([a[0] for a in A]); P = np.array([a[1] for a in A])
    rng = K[-1] - K[0]
    if rng <= 0:
        return None
    o = np.argsort(P)
    c0 = float(np.interp(0.5, P[o], K[o]))
    pad = max(rng, 0.01 * abs(c0))
    lo = [K[0] - pad, 1e-4 * abs(c0)]; hi = [K[-1] + pad, 0.5 * abs(c0)]
    best = None
    for wd in (4.0, 1.5, 8.0, 16.0):
        w0 = min(max(rng / wd, 2e-4 * abs(c0)), hi[1] * 0.99)
        try:
            r = least_squares(lambda x: norm.cdf((x[0] - K) / x[1]) - P, [min(max(c0, lo[0] + 1e-9), hi[0] - 1e-9), w0], bounds=(lo, hi))
        except Exception:
            continue
        if best is None or r.cost < best.cost:
            best = r
    if best is None:
        return None
    c, w = best.x
    onb = (abs(c - lo[0]) < 1e-6 * pad) or (abs(c - hi[0]) < 1e-6 * pad) or w <= lo[1] * 1.0001 or w >= hi[1] * 0.9999
    return dict(c=float(c), w=float(w), rms=float(np.sqrt(np.mean(best.fun ** 2))), n=len(A), bound=bool(onb), ok=bool(best.success))


LAD = {s: [None] * N for s in LAD_SER}
FIT = {s: [None] * N for s in LAD_SER}
for i, sn in enumerate(SN):
    byser = {x: [] for x in LAD_SER}
    for m in sn['markets']:
        if m['series'] in byser:
            byser[m['series']].append(m)
    for ser in LAD_SER:
        evc = {}
        for m in byser[ser]:
            evc[m['event']] = min(evc.get(m['event'], 1e18), m['close'])
        cand = [(c, e) for e, c in evc.items() if c > sn['ts']]
        if not cand:
            continue
        c, e = min(cand)
        rungs = []
        for m in byser[ser]:
            if m['event'] != e or not m.get('strike') or m['strike'].get('type') != 'greater' or m['strike'].get('floor') is None:
                continue
            rungs.append(dict(id=m['id'], K=float(m['strike']['floor']), yb=m.get('yb'), ya=m.get('ya')))
        LAD[ser][i] = dict(ev=e, close=c, rungs=rungs)
        p = LAD_SER[ser]
        if not OPEN[p][i] or SS[p][i] is None:
            continue
        A = anchors(rungs)
        if len(A) < 5:
            continue
        f = fit_norm(A)
        if f is None or f['bound'] or not f['ok']:
            continue
        f.update(ev=e, close=c, i=i, S=SS[p][i])
        FIT[ser][i] = f
for ser in LAD_SER:
    evs = {}
    for f in FIT[ser]:
        if f:
            evs[f['ev']] = evs.get(f['ev'], 0) + 1
    out('  %-10s fitted frames per event: %s; median fit rms %.2fc' % (ser, {k.split('K:')[1]: v for k, v in evs.items()},
        100 * float(np.median([f['rms'] for f in FIT[ser] if f]))))


def consec(i):
    return i >= 1 and TS[i] - TS[i - 1] <= 35 * 60


def tier_ok(i, tier):
    """CLEAN = venue live at both frames, outside +-90 min of an energy perp flip, >= 2 h before the ladder close (checked per ladder below)."""
    if not consec(i):
        return False
    if tier == 'BASE':
        return True
    if not (LIVE[i] and LIVE[i - 1]):
        return False
    if tier == 'CLEAN' and (ZN[i] or ZN[i - 1]):
        return False
    return True


def dS(p, i):
    return math.log(SS[p][i] / SS[p][i - 1])


# expanding sd of gold 30-min perp move over EARLIER pairs (venue-live)
GP = 'KXGOLDPERP'
gold_pairs = [(i, dS(GP, i)) for i in range(1, N) if consec(i) and LIVE[i] and LIVE[i - 1] and SS[GP][i] and SS[GP][i - 1]]
out('  gold 30-min perp move over venue-live frame pairs: n=%d, sd %.1f bps' % (len(gold_pairs), 1e4 * np.std([d for _, d in gold_pairs], ddof=1)))


def gold_thr(i):
    prev = [d for j, d in gold_pairs if j < i]
    return float(np.std(prev, ddof=1)) if len(prev) >= 12 else None


def build(ser, tier):
    """one row per frame i with fits at i-1 and i for the same event: dc, dSown, dG (all log), plus bookkeeping."""
    p = LAD_SER[ser]
    rows = []
    for i in range(1, N):
        a, b = FIT[ser][i - 1], FIT[ser][i]
        if not a or not b or a['ev'] != b['ev'] or not tier_ok(i, tier):
            continue
        if not (SS[GP][i] and SS[GP][i - 1] and SS[p][i] and SS[p][i - 1]):
            continue
        if tier == 'CLEAN' and b['close'] - TS[i] < 7200:
            continue
        rows.append(dict(i=i, ser=ser, ev=a['ev'], dc=math.log(b['c'] / a['c']), dSo=dS(p, i), dG=dS(GP, i) if p != GP else None,
                         blk=int(TS[i] // (4 * 3600)), day=day_of(TS[i]), basis=math.log(b['c'] / b['S']), thr=gold_thr(i)))
    return rows


# gold as follower of silver (reverse test): use silver perp as leader
SP = 'KXSILVERPERP'
silver_pairs = [(i, dS(SP, i)) for i in range(1, N) if consec(i) and LIVE[i] and LIVE[i - 1] and SS[SP][i] and SS[SP][i - 1]]
out('  silver 30-min perp move over venue-live frame pairs: n=%d, sd %.1f bps' % (len(silver_pairs), 1e4 * np.std([d for _, d in silver_pairs], ddof=1)))
# beta of silver on gold (30-min, ladder-frame data) and from hourly candles BEFORE the first frame (look-ahead free)
t_first = TS[0]
hv = [t for t in pair_t if t + 3600 < t_first]
sF = np.array([RET['KXSILVERPERP'][t] for t in hv]) * 1e4; gF = np.array([RET['KXGOLDPERP'][t] for t in hv]) * 1e4
cF = np.array([RET['KXCOPPERPERP'][t] for t in hv]) * 1e4
bS = ols(sF, [gF])[0][1]; bC = ols(cF, [gF])[0][1]
out('  hourly-candle contemporaneous betas on gold estimated on %d hours ending before the first frame: silver %.3f, copper %.3f' % (len(hv), bS, bC))
BETA = {'KXSILVERD': bS, 'KXCOPPERD': bC}

SERIES_TABLE = {}
for tier in ('BASE', 'LIVE', 'CLEAN'):
    out('-' * 110)
    out('C1 [%s sample]  per ladder series: regressions on 30-min frame pairs (log changes, in bps).  SE = 90%% cluster bootstrap by 4-hour block' % tier)
    for ser in ('KXSILVERD', 'KXCOPPERD'):
        rows = build(ser, tier)
        if len(rows) < 15:
            out('  %-10s n=%d: too few' % (ser, len(rows)))
            continue
        y = np.array([r['dc'] for r in rows]) * 1e4
        so = np.array([r['dSo'] for r in rows]) * 1e4
        gg = np.array([r['dG'] for r in rows]) * 1e4
        blk = [r['blk'] for r in rows]
        evs = sorted(set(r['ev'] for r in rows))
        out('  %-10s n=%d pairs, events %s' % (ser, len(rows), [e.split('K:')[1] for e in evs]))
        # contemporaneous: ladder centre on own perp
        b = cluster_boot_ols(y, [so], blk)
        out('    contemp  dc_t on own-perp dS_t:                       slope %+.3f [%+.3f, %+.3f]' % b[:3])
        b = cluster_boot_ols(y, [so, gg], blk, idx=2)
        out('    contemp  dc_t on dS_t and GOLD dG_t, coef on gold:     %+.3f [%+.3f, %+.3f]  (>0 = ladder moves with gold beyond its own perp)' % b[:3])
        # lead: pairs of consecutive rows
        byi = {r['i']: r for r in rows}
        pairs = [(byi[i], byi[i + 1]) for i in byi if (i + 1) in byi and byi[i]['ev'] == byi[i + 1]['ev']]
        if len(pairs) < 12:
            out('    lag regressions: only %d consecutive row pairs' % len(pairs))
            continue
        y1 = np.array([q['dc'] for _, q in pairs]) * 1e4
        so1 = np.array([q['dSo'] for _, q in pairs]) * 1e4
        so0 = np.array([a['dSo'] for a, _ in pairs]) * 1e4
        g0_ = np.array([a['dG'] for a, _ in pairs]) * 1e4
        g1_ = np.array([q['dG'] for _, q in pairs]) * 1e4
        e0 = np.array([a['dc'] - a['dSo'] for a, _ in pairs]) * 1e4
        e1 = np.array([q['dc'] - q['dSo'] for _, q in pairs]) * 1e4
        bl = [a['blk'] for a, _ in pairs]
        b = cluster_boot_ols(y1, [so1, so0], bl, idx=2)
        out('    own lag  dc_{t+1} on dS_{t+1}, dS_t, coef on dS_t:     %+.3f [%+.3f, %+.3f]  n=%d (>0 = ladder centre lags its own perp)' % (b[0], b[1], b[2], len(pairs)))
        b = cluster_boot_ols(y1, [so1, so0, g0_], bl, idx=3)
        out('    gold lag dc_{t+1} on dS_{t+1}, dS_t, dG_t, coef dG_t:  %+.3f [%+.3f, %+.3f]  (>0 = ladder follows LAST frame\'s gold move beyond own perp)' % (b[0], b[1], b[2]))
        b = cluster_boot_ols(e1, [g0_, e0], bl, idx=1)
        out('    basis    e_{t+1}=dc-dS_own on dG_t, e_t, coef dG_t:    %+.3f [%+.3f, %+.3f]' % (b[0], b[1], b[2]))
        b = cluster_boot_ols(so1, [g0_, so0], bl, idx=1)
        out('    PERP lag own perp dS_{t+1} on gold dG_t, dS_t, coef:   %+.3f [%+.3f, %+.3f]  (>0 = the silver/copper PERP lags gold by one frame)' % (b[0], b[1], b[2]))
        # big gold moves
        sel = [(a, q) for a, q in pairs if a['thr'] and abs(a['dG']) >= a['thr']]
        sel2 = [(a, q) for a, q in pairs if a['thr'] and abs(a['dG']) >= 2 * a['thr']]
        for nm, ss in (('|dG_t| >= 1 sd', sel), ('|dG_t| >= 2 sd', sel2)):
            if len(ss) < 4:
                out('    %s: n=%d (too few)' % (nm, len(ss)))
                continue
            sg = np.array([math.copysign(1, a['dG']) for a, _ in ss])
            c1 = np.array([q['dc'] for _, q in ss]) * 1e4 * sg
            p1 = np.array([q['dSo'] for _, q in ss]) * 1e4 * sg
            p0 = np.array([a['dSo'] for a, _ in ss]) * 1e4 * sg
            gl = np.array([abs(a['dG']) for a, _ in ss]) * 1e4
            gr = [a['blk'] for a, _ in ss]
            m1 = cluster_boot_mean(c1, gr); m2 = cluster_boot_mean(p1, gr); m3 = cluster_boot_mean(c1 - p1, gr)
            out('    %s: n=%d mean|dG|=%.1f bps; same-frame own perp move %+.1f; NEXT frame (signed by gold dir): ladder centre %+.1f [%+.1f, %+.1f], own perp %+.1f [%+.1f, %+.1f], centre-minus-perp %+.1f [%+.1f, %+.1f]' % (
                nm, len(ss), gl.mean(), p0.mean(), m1[0], m1[1], m1[2], m2[0], m2[1], m2[2], m3[0], m3[1], m3[2]))
        SERIES_TABLE[(tier, ser)] = len(rows)

# gold as follower of silver (silver-leads-gold check), LIVE tier
out('-' * 110)
out('C2 reverse: does the GOLD ladder centre follow a big SILVER perp move (silver leads gold)?  [LIVE sample]')
rows = []
for i in range(2, N):
    a0, a1, a2 = FIT['KXGOLDD'][i - 1], FIT['KXGOLDD'][i], None
    if FIT['KXGOLDD'][i - 1] and FIT['KXGOLDD'][i] and FIT['KXGOLDD'][i - 1]['ev'] == FIT['KXGOLDD'][i]['ev'] and tier_ok(i, 'LIVE') and SS[SP][i] and SS[SP][i - 1]:
        rows.append(dict(i=i, dc=math.log(a1['c'] / a0['c']), dSo=dS(GP, i), dSv=dS(SP, i), blk=int(TS[i] // 14400), ev=a1['ev']))
byi = {r['i']: r for r in rows}
pr = [(byi[i], byi[i + 1]) for i in byi if (i + 1) in byi and byi[i]['ev'] == byi[i + 1]['ev']]
y1 = np.array([q['dc'] for _, q in pr]) * 1e4; s1 = np.array([q['dSo'] for _, q in pr]) * 1e4; s0 = np.array([a['dSo'] for a, _ in pr]) * 1e4
v0 = np.array([a['dSv'] for a, _ in pr]) * 1e4
b = cluster_boot_ols(y1, [s1, s0, v0], [a['blk'] for a, _ in pr], idx=3)
out('  gold ladder dc_{t+1} on gold dS_{t+1}, dS_t, SILVER perp dS_t: coef on silver %+.3f [%+.3f, %+.3f], n=%d pairs' % (b[0], b[1], b[2], len(pr)))


# ---------------------------------------------------------------- C3: is the "gold coefficient" a reference-noise artefact?
out('-' * 110)
out('C3 timing / reference-noise check on the CONTEMPORANEOUS gold coefficient (dc_t on own dS_t and gold dG_t), silver ladder, LIVE sample')
MIDS = {}
for p in ('KXGOLDPERP', 'KXSILVERPERP'):
    arr = []
    for s_ in SN:
        q = s_['perps'].get('P:' + p)
        arr.append((q['bid'] + q['ask']) / 2 if q and q.get('bid') and q.get('ask') else None)
    MIDS[p] = arr
TXS = {p: [r[0] for r in TAPE[p]] for p in ('KXGOLDPERP', 'KXSILVERPERP')}


def tape_ref(p, t):
    j = bisect.bisect_left(TXS[p], t)
    best = None
    for k in (j - 1, j):
        if 0 <= k < len(TXS[p]) and abs(TXS[p][k] - t) <= 70:
            if best is None or abs(TXS[p][k] - t) < abs(TXS[p][best] - t):
                best = k
    return TAPE[p][best][4] if best is not None else None


def coef_gold(Sown, Sg, tier='LIVE', ser='KXSILVERD', frames=None):
    y = []; so = []; gg = []; bl = []
    for i in range(1, N):
        a, b = FIT[ser][i - 1], FIT[ser][i]
        if not a or not b or a['ev'] != b['ev'] or not tier_ok(i, tier):
            continue
        if frames is not None and i not in frames:
            continue
        if not (Sown[i] and Sown[i - 1] and Sg[i] and Sg[i - 1]):
            continue
        y.append(math.log(b['c'] / a['c']) * 1e4); so.append(math.log(Sown[i] / Sown[i - 1]) * 1e4)
        gg.append(math.log(Sg[i] / Sg[i - 1]) * 1e4); bl.append(int(TS[i] // 14400))
    if len(y) < 12:
        return None
    r = cluster_boot_ols(np.array(y), [np.array(so), np.array(gg)], bl, idx=2)
    r1 = cluster_boot_ols(np.array(y), [np.array(so), np.array(gg)], bl, idx=1)
    return r + (len(y), r1[0])


TFR = set(i for i in range(N) if TAPE['KXGOLDPERP'][0][0] + 60 <= TS[i] <= TAPE['KXGOLDPERP'][-1][0] - 200)
TREF = {p: [tape_ref(p, TS[i] + 48) if i in TFR else None for i in range(N)] for p in ('KXGOLDPERP', 'KXSILVERPERP')}
for nm, So_, Sg_, fr in (('ref at tick start (as section C1)', SS['KXSILVERPERP'], SS['KXGOLDPERP'], None),
                         ('bid-ask mid at tick start', MIDS['KXSILVERPERP'], MIDS['KXGOLDPERP'], None),
                         ('same frames as the tape rows below, ref at tick start', SS['KXSILVERPERP'], SS['KXGOLDPERP'], TFR),
                         ('tape ref at tick start + 48 s (24 h of tape only)', TREF['KXSILVERPERP'], TREF['KXGOLDPERP'], TFR)):
    r = coef_gold(So_, Sg_, 'LIVE', 'KXSILVERD', fr)
    out('  %-58s gold coef %s' % (nm, ('%+.3f [%+.3f, %+.3f] (own-perp coef %+.3f) n=%d' % (r[0], r[1], r[2], r[5], r[4])) if r else 'too few'))
# frozen silver ref frames inside the LIVE sample
fz = sum(1 for i in range(1, N) if tier_ok(i, 'LIVE') and SS['KXSILVERPERP'][i] == SS['KXSILVERPERP'][i - 1])
out('  LIVE frame pairs with an exactly unchanged silver ref: %d of %d' % (fz, sum(1 for i in range(1, N) if tier_ok(i, 'LIVE'))))

# ============================================================================================ D. rung-level trade test
out('=' * 110)
out('D. RUNG-LEVEL TAKER TEST on silver (and copper): trigger = gold 30-min perp move >= k x expanding sd (EARLIER pairs) AND the follower\'s own perp has moved')
out('   less than half of beta x gold move in the gold direction in the SAME frame (it is "behind").  Buy the nearest-50c rung (mid .3-.7, spread <= 3c) on the catch-up side at the')
out('   frame-t ASK; sell at the frame-(t+1) BID; fees ceil-free 0.07 p(1-p) each way.  Independent value at t+1: lognormal-free normal digital centred on the follower perp ref(t+1) with sd = (a) trailing 7-day hourly-candle')
out('   vol x sqrt(hours to close) and (b) the ladder-fit width w(t) scaled by sqrt(tau ratio) (earlier frame, independent of the t+1 quotes).')
TAPE_TS = {p: [r[0] for r in TAPE[p]] for p in ('KXSILVERPERP', 'KXGOLDPERP', 'KXCOPPERPERP')}


def trailing_hourly_sd(p, t_end, days=7):
    """sd of hourly log returns (bps/1e4) from consecutive candles stamped < t_end in the trailing window; weekday/common hours only."""
    ts_ = [t for t in valid if t_end - days * 86400 <= t < t_end - 3600]
    if len(ts_) < 40:
        return None
    return float(np.std([RET[p][t] for t in ts_], ddof=1))


def nearest_rung(L, i, Sx_):
    best = None
    for r in L['rungs']:
        yb, ya = r['yb'], r['ya']
        if yb is None or ya is None or not (ya > yb) or ya - yb > 0.03 + 1e-9:
            continue
        mid = (yb + ya) / 2
        if not (0.3 <= mid <= 0.7):
            continue
        if best is None or abs(mid - 0.5) < abs(best['mid'] - 0.5):
            best = dict(id=r['id'], K=r['K'], yb=yb, ya=ya, mid=mid)
    return best


def rung_at(L, rid):
    for r in L['rungs']:
        if r['id'] == rid:
            return r
    return None


def digital_yes(S, K, sd_price):
    return float(norm.cdf((S - K) / sd_price))


trades_all = {}
for K_SD in (1.0, 1.5, 2.0):
    for ser in ('KXSILVERD', 'KXCOPPERD'):
        p = LAD_SER[ser]
        trades = []
        locked = {}
        for i in range(1, N - 1):
            L0, L1 = LAD[ser][i], LAD[ser][i + 1]
            a, b = FIT[ser][i - 1], FIT[ser][i]
            if not L0 or not L1 or not b or not tier_ok(i, 'CLEAN') or not consec(i + 1) or not (LIVE[i + 1]) or ZN[i + 1]:
                continue
            if L0['ev'] != L1['ev'] or L0['close'] - TS[i] < 7200 or not a or a['ev'] != b['ev']:
                continue
            thr = gold_thr(i)
            if not thr or not (SS[GP][i] and SS[GP][i - 1] and SS[p][i] and SS[p][i - 1] and SS[p][i + 1]):
                continue
            dg = dS(GP, i)
            if abs(dg) < K_SD * thr:
                continue
            sg = math.copysign(1, dg)
            own = dS(p, i) * sg
            if own >= 0.5 * BETA[ser] * abs(dg):                      # follower perp has already caught up
                continue
            if locked.get(L0['ev'], -9) >= i - 1:                     # one position per ladder, no overlap
                continue
            rg = nearest_rung(L0, i, SS[p][i])
            if not rg:
                continue
            r1 = rung_at(L1, rg['id'])
            if not r1 or r1['yb'] is None or r1['ya'] is None:
                continue
            side = 'YES' if sg > 0 else 'NO'
            entry = rg['ya'] if side == 'YES' else 1 - rg['yb']
            exit_b = r1['yb'] if side == 'YES' else 1 - r1['ya']
            mid0 = rg['mid']; mid1 = (r1['yb'] + r1['ya']) / 2
            fe = fee_ct(entry) + fee_ct(exit_b)
            net_real = (exit_b - entry) - fe
            # independent values at t+1
            sd7 = trailing_hourly_sd(p, TS[i + 1])
            hrs = max((L1['close'] - TS[i + 1]) / 3600.0, 0.25)
            S1 = SS[p][i + 1]
            vals = []
            if sd7:
                sdp = sd7 * math.sqrt(hrs) * S1
                y_ = digital_yes(S1, rg['K'], sdp)
                vals.append(y_ if side == 'YES' else 1 - y_)
            w_ = b['w'] * math.sqrt(max((L1['close'] - TS[i + 1]), 60.0) / max((L0['close'] - TS[i]), 60.0))
            y_ = digital_yes(S1, rg['K'], w_)
            vals.append(y_ if side == 'YES' else 1 - y_)
            # basis-corrected centre: shift S1 by the earlier frame's (c - S)
            off = b['c'] - b['S']
            y2 = digital_yes(S1 + off, rg['K'], w_)
            vals.append(y2 if side == 'YES' else 1 - y2)
            mk = [v - entry - fee_ct(entry) for v in vals]            # markout vs independent value, entry fee only (no exit)
            trades.append(dict(i=i, ev=L0['ev'], side=side, K=rg['K'], entry=entry, exit=exit_b, mid_move=(mid1 - mid0) * (1 if side == 'YES' else -1),
                               net=net_real, mk=mk, dg=dg * 1e4, own=own * 1e4, thr=thr * 1e4, frame=iso(TS[i])))
            locked[L0['ev']] = i + 1
        trades_all[(K_SD, ser)] = trades
        if not trades:
            out('  k=%.1f %-10s: 0 trades' % (K_SD, ser))
            continue
        nets = np.array([t['net'] for t in trades]) * 100
        mids = np.array([t['mid_move'] for t in trades]) * 100
        evs = [t['ev'] for t in trades]
        m = cluster_boot_mean(nets, evs)
        mk = np.array([t['mk'] for t in trades]) * 100
        out('  k=%.1f %-10s: n=%2d trades on %d ladder-events; mid-to-mid %+.2fc; realised net after spread + 2 fees %+.2fc [90%% event-cluster %+.2f, %+.2f];'
            ' markout vs independent value net of entry fee: candle-vol %+.2fc | ladder-width %+.2fc | width + basis-corrected centre %+.2fc' % (
                K_SD, ser, len(trades), len(set(evs)), mids.mean(), m[0], m[1], m[2], np.nanmean(mk[:, 0]) if mk.shape[1] == 3 else float('nan'),
                np.nanmean(mk[:, -2]), np.nanmean(mk[:, -1])))
for (K_SD, ser), tr in sorted(trades_all.items()):
    if K_SD == 1.0:
        for t in tr:
            out('    %-10s %s %-3s K=%.4g gold %+.1f bps (sd %.1f) own perp same-sign %+.1f bps; entry %.2f exit %.2f mid move %+.1fc net %+.2fc' % (
                ser, t['frame'], t['side'], t['K'], t['dg'], t['thr'], t['own'], t['entry'], t['exit'], 100 * t['mid_move'], 100 * t['net']))

# ---------------------------------------------------------------- F: eligibility calendar of the pre-registered trigger
out('=' * 110)
out('F. ELIGIBILITY CALENDAR (the rule of OVERREACT-809, counted on the recorded frames; one row per UTC day of the SIGNAL frame)')
out('   frame i qualifies when: venue live at i-1,i,i+1, outside the +-90 min flip zone, >= 2 h to close at i, ladder fitted at i-1 and i, gold 30-min |dG| >= k x expanding sd of EARLIER pairs (>= 12),')
out('   follower perp moved < 50% of beta x |dG| in the gold direction, nearest-50c rung (mid .3-.7, spread <= 3c) exists at i and is quoted at i+1.  No lockout here (counts frames); the lockout version is in D.')
for ser in ('KXSILVERD', 'KXCOPPERD'):
    p = LAD_SER[ser]
    for K_SD in (1.0, 1.5, 2.0):
        byday = {}
        for i in range(1, N - 1):
            L0, L1 = LAD[ser][i], LAD[ser][i + 1]
            a, b = FIT[ser][i - 1], FIT[ser][i]
            if not L0 or not L1 or not a or not b or a['ev'] != b['ev'] or not tier_ok(i, 'CLEAN') or not consec(i + 1) or not LIVE[i + 1] or ZN[i + 1]:
                continue
            if L0['ev'] != L1['ev'] or L0['close'] - TS[i] < 7200:
                continue
            thr = gold_thr(i)
            if not thr or not (SS[GP][i] and SS[GP][i - 1] and SS[p][i] and SS[p][i - 1]):
                continue
            dg = dS(GP, i)
            e_ = abs(dg) >= K_SD * thr
            sg = math.copysign(1, dg)
            beh = dS(p, i) * sg < 0.5 * BETA[ser] * abs(dg)
            rg = nearest_rung(L0, i, None)
            r1 = rung_at(L1, rg['id']) if rg else None
            ok = bool(rg and r1 and r1['yb'] is not None and r1['ya'] is not None)
            d = byday.setdefault(day_of(TS[i]), [0, 0, 0, 0])
            d[0] += 1                       # eligible frames (calendar side)
            d[1] += int(e_)
            d[2] += int(e_ and beh)
            d[3] += int(e_ and beh and ok)
        out('  %-10s k=%.1f  per day [eligible-frames, trigger, trigger&behind, trigger&behind&rung quoted]: %s' % (ser, K_SD, byday))

# ============================================================================================ E. break-even / power
out('=' * 110)
out('E. BREAK-EVEN: how large a gold-to-follower lag could pay a taker, and what the data could not exclude')
FEE_PERP_RT = 24.0      # bps round trip at 12 bps taker per side (docs/PERPS_SPEC.md tier 0, paper broker)
for f in ('KXSILVERPERP', 'KXPLATINUMPERP', 'KXPALLADIUMPERP', 'KXCOPPERPERP', 'KXALUMINUMPERP'):
    r = resA[f]
    for K in (1.5, 2.0):
        sel = [t for t in pair_t if sdexp[t] and abs(RET['KXGOLDPERP'][t]) >= K * sdexp[t]]
        mg = np.mean([abs(RET['KXGOLDPERP'][t]) * 1e4 for t in sel])
        out('  %-10s k=%.1f: mean |gold hour| %.1f bps (n=%d).  lead slope b1 %+.3f, upper 95%% bound (one-sided from the 90%% CI) %+.3f -> max expected catch-up %.1f bps vs perp round trip %.0f bps + spread; break-even slope %.3f' % (
            SHORT[f], K, mg, len(sel), r['b1'], r['b1hi'], max(r['b1hi'], 0) * mg, FEE_PERP_RT + 1e4 * TAPE['_spread'][f], (FEE_PERP_RT + 1e4 * TAPE['_spread'][f]) / mg))
# ladder side: cents of a rung per bp of the perp at 50c
for ser in ('KXSILVERD', 'KXCOPPERD'):
    fs_ = [f for f in FIT[ser] if f]
    med = np.median([f['w'] / f['S'] for f in fs_])
    out('  %-10s: median fitted width w/S = %.2f%% of price -> at the money a 1 bp move in the underlying moves the rung about %.3f c; the all-in taker round trip at 50c is about 1.75c+1.75c fee + ~1.7c spread = 5.2c (OVERREACT-806)' % (
        ser, 100 * med, 100 * 1e-4 / (med * math.sqrt(2 * math.pi))))

sp_all = {}
for ser in ('KXSILVERD', 'KXCOPPERD'):
    v = []
    for i in range(1, N):
        L0 = LAD[ser][i]
        if L0 and tier_ok(i, 'CLEAN') and L0['close'] - TS[i] >= 7200:
            rg = nearest_rung(L0, i, None)
            if rg:
                v.append(rg['ya'] - rg['yb'])
    sp_all[ser] = v
    out('  %-10s nearest-50c rung (mid .3-.7, spread <= 3c) in CLEAN frames: n=%d, mean spread %.2fc, median %.2fc; fee at 50c = %.2fc each way' % (ser, len(v), 100 * np.mean(v), 100 * np.median(v), 100 * fee_ct(0.5)))

gsd = 1e4 * float(np.std([d for _, d in gold_pairs], ddof=1))
out('  gold 30-min sd (venue-live frames) = %.1f bps; a 2-sd frame = %.1f bps' % (gsd, 2 * gsd))
for ser in ('KXSILVERD', 'KXCOPPERD'):
    be = 200 * fee_ct(0.5) + 100 * float(np.mean(sp_all[ser]))   # two fees at 50c + the measured mean spread, cents
    fs_ = [f for f in FIT[ser] if f]
    med = np.median([f['w'] / f['S'] for f in fs_])
    cpb = 100 * 1e-4 / (med * math.sqrt(2 * math.pi))
    need_bps = be / cpb
    out('  %-10s all-in cost %.2f c; break-even catch-up of the follower underlying = %.1f c / %.3f c per bp = %.1f bps; after a 2-sd gold frame (%.1f bps) that is a lead slope of %.2f (hourly unconditional upper bound: silver %.3f, copper %.3f)' % (
        ser, be, be, cpb, need_bps, 2 * gsd, need_bps / (2 * gsd), resA['KXSILVERPERP']['b1hi'], resA['KXCOPPERPERP']['b1hi']))
out('done.')
