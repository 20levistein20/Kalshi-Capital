"""OVERREACT-814 step 1: the WTI and Brent PERP around the weekly EIA print (Wednesday 10:30 ET = 15:30Z in winter).

Read-only: data/cache/perp_candles.json (hourly, ts = END label of the hour) and data/meta/perp_tape.json (2-min, last 24 h).
No network, no writes.  Run:  python3 -I research/notes/overreact-814-perp-print-2026-12-22.py   (deterministic, seeded bootstraps)

Question: is the print hour (the candle that holds 15:30Z, i.e. the candle LABELLED 16:00Z, covering 15:00-16:00Z) larger than an ordinary hour,
same hour on other weekdays (control: Thursday), and does the move DRIFT in the same direction in the next 1-3 hours by more than the
24 bps paper round trip (12 bps taker per fill, engine/perps.py + config/fund.json)?

Samples: there is no design/evaluation split on the perp side (the sample is 4 Wednesday prints: 11-25, 12-02, 12-09, 12-16); everything here is
DESCRIPTIVE. The conditional-drift baseline (section 3) uses ALL hours of the month.  No look-ahead: the trailing sd for an hour uses returns
strictly before that hour; the drift is measured from the close of the hour in question forward.
"""
import json, os, sys, math, datetime, bisect
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
U = datetime.timezone.utc
RT_BPS = 24.0                       # paper round trip: 2 x 12 bps taker
PRINT_LABEL_HOUR = 16               # candle labelled 16:00Z covers 15:00-16:00Z and holds 15:30Z
WEDS = ['2026-11-25', '2026-12-02', '2026-12-09', '2026-12-16']
BOOT = 4000
SD_WIN, SD_MIN = 168, 48
rng = np.random.default_rng(814)

def iso(t): return datetime.datetime.fromtimestamp(t, U).strftime('%Y-%m-%d %H:%MZ')
def dow(t): return datetime.datetime.fromtimestamp(t, U).weekday()          # Mon 0 ... Wed 2, Thu 3
def day(t): return datetime.datetime.fromtimestamp(t - 1, U).strftime('%Y-%m-%d')   # the UTC day the hour belongs to (label 00:00Z -> previous day)
def hr(t): return datetime.datetime.fromtimestamp(t, U).hour

C = json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))
TAPE = json.load(open(os.path.join(R, 'data', 'meta', 'perp_tape.json')))
PERPS = [('WTI', 'KXWTIFUTURE'), ('BRENT', 'KXBRENTFUTURE')]
print('=' * 100)
print('0. DATA AUDIT')
print('candle file written %s; err=%s' % (iso(C['ts']), C['err']))

# --- end-label check against the tape (tape rows [ts,bid,ask,last,ref])
for nm, p in PERPS:
    rows = C['candles'][p]
    tt = [r[0] for r in TAPE[p]]
    res = {}
    for off in (-3600, 0, 3600):
        d = []
        for r in rows:
            T = r[0]
            if tt[0] <= T + off <= tt[-1]:
                j = bisect.bisect_left(tt, T + off)
                if j < len(tt) and abs(tt[j] - (T + off)) <= 120:
                    d.append(abs(TAPE[p][j][3] - r[4]))
        res[off] = (len(d), float(np.mean(d)) if d else float('nan'))
    print('%-6s candle close vs tape last at ts-1h / ts / ts+1h: mean abs diff %s' % (nm, ' | '.join('%d: n=%d %.5f' % (o, *res[o]) for o in (-3600, 0, 3600))))
print('=> a candle labelled T closes at T (end label) when the middle number is the smallest.')

def series(p):
    rows = sorted(C['candles'][p])
    ts = np.array([r[0] for r in rows]); cl = np.array([r[4] for r in rows])
    ret = {}
    for i in range(1, len(ts)):
        if ts[i] - ts[i - 1] == 3600.0:
            ret[ts[i]] = math.log(cl[i] / cl[i - 1])
    return ts, cl, ret

def trailing_sd(ret, T):
    prev = [ret[t] for t in sorted(k for k in ret if k < T)][-SD_WIN:]
    return float(np.std(prev, ddof=1)) if len(prev) >= SD_MIN else None

def block_boot(vals, groups, B=BOOT, level=0.90):
    g = {}
    for v, k in zip(vals, groups): g.setdefault(k, []).append(v)
    keys = sorted(g)
    if len(keys) < 2: return (float('nan'), float('nan'))
    ms = []
    for _ in range(B):
        pick = rng.integers(0, len(keys), len(keys))
        x = [v for i in pick for v in g[keys[i]]]
        ms.append(np.mean(x))
    a = (1 - level) / 2
    return (float(np.quantile(ms, a)), float(np.quantile(ms, 1 - a)))

ALL = {}
for nm, p in PERPS:
    ts, cl, ret = series(p)
    rows = []
    for T in sorted(ret):
        sd = trailing_sd(ret, T)
        if sd is None: continue
        f = [ret.get(T + k * 3600.0) for k in (1, 2, 3)]
        rows.append(dict(T=T, r=ret[T], sd=sd, z=ret[T] / sd, day=day(T), dow=dow(T), hr=hr(T), f=f))
    ALL[nm] = rows
    print('%-6s hourly returns with a trailing sd (>= %d prior): %d of %d; median hourly sd %.1f bps; first %s last %s' % (nm, SD_MIN, len(rows), len(ret), 1e4 * np.median([x['sd'] for x in rows]), iso(rows[0]['T']), iso(rows[-1]['T'])))

# ------------------------------------------------------------------ 1. print hour on each Wednesday
print('=' * 100)
print('1. THE PRINT HOUR (candle labelled 16:00Z) ON EACH PAST WEDNESDAY, and the next three hours (labels 17, 18, 19Z)')
print('   z = hourly log return / trailing sd of the prior <=168 hourly returns;  drift_k = sign(r0) * sum of the next k hourly returns, bps (NOT net of cost)')
WROWS = {}
for nm, _ in PERPS:
    print('-- %s' % nm)
    print('   %-11s %9s %8s %7s | %9s %9s %9s | %s' % ('date', 'r0 bps', 'sd bps', 'z0', 'drift_1', 'drift_2', 'drift_3', 'pre-print hour z (label 15Z)'))
    w = []
    for d in WEDS:
        T = datetime.datetime.fromisoformat(d + 'T%02d:00:00+00:00' % PRINT_LABEL_HOUR).timestamp()
        x = [r for r in ALL[nm] if r['T'] == T]
        pre = [r for r in ALL[nm] if r['T'] == T - 3600]
        if not x:
            print('   %-11s missing' % d); continue
        x = x[0]; s = np.sign(x['r'])
        drs = []
        cum = 0.0; ok = True
        for k in range(3):
            if x['f'][k] is None: ok = False
            if ok:
                cum += x['f'][k]; drs.append(1e4 * s * cum)
            else: drs.append(float('nan'))
        x['drift'] = drs
        w.append(x)
        print('   %-11s %+9.1f %8.1f %+7.2f | %+9.1f %+9.1f %+9.1f | %s' % (d, 1e4 * x['r'], 1e4 * x['sd'], x['z'], *drs, ('%+.2f' % pre[0]['z']) if pre else 'n/a'))
    WROWS[nm] = w

# ------------------------------------------------------------------ 2. print hour vs other hours, Thursday control
print('=' * 100)
print('2. |z| IN THE LABEL-16Z HOUR BY WEEKDAY (Thursday = the control the brief asks for) AND ALL OTHER HOURS')
for nm, _ in PERPS:
    rows = ALL[nm]
    print('-- %s   mean |z|, rms z (n)' % nm)
    hour16 = [x for x in rows if x['hr'] == PRINT_LABEL_HOUR]
    def line(lbl, xs):
        if not xs: print('   %-34s (none)' % lbl); return
        a = np.array([x['z'] for x in xs])
        print('   %-34s mean|z| %.2f  rms %.2f  (n=%d)' % (lbl, np.mean(np.abs(a)), math.sqrt(np.mean(a ** 2)), len(a)))
    line('Wednesday print hour (4 dates)', [x for x in hour16 if x['day'] in WEDS])
    line('Wednesday print hour, ex 11-25', [x for x in hour16 if x['day'] in WEDS[1:]])
    for dname, d in (('Mon', 0), ('Tue', 1), ('Thu', 3), ('Fri', 4)):
        line('%s same hour (label 16Z)' % dname, [x for x in hour16 if x['dow'] == d])
    line('Mon/Tue/Thu/Fri same hour pooled', [x for x in hour16 if x['dow'] in (0, 1, 3, 4)])
    line('Wednesdays NOT 15:30 (all other hours)', [x for x in rows if x['dow'] == 2 and x['day'] in WEDS and x['hr'] != PRINT_LABEL_HOUR])
    line('all hours, all days', rows)
    # hour-of-day profile across days to show the 16Z hour is a normal busy hour
    prof = {}
    for x in rows: prof.setdefault(x['hr'], []).append(abs(x['z']))
    print('   mean|z| by label hour (UTC): ' + ' '.join('%02d:%.2f' % (h, np.mean(prof[h])) for h in sorted(prof)))
    w = [x for x in hour16 if x['day'] in WEDS]; th = [x for x in hour16 if x['dow'] == 3]
    # paired: each Wednesday vs the Thursday of the same week
    pairs = []
    for x in w:
        d1 = (datetime.date.fromisoformat(x['day']) + datetime.timedelta(days=1)).isoformat()
        y = [t for t in th if t['day'] == d1]
        if y: pairs.append((x['day'], abs(x['z']), abs(y[0]['z'])))
    print('   Wed vs next-day Thu |z| (label 16Z): ' + '; '.join('%s %.2f vs %.2f' % p for p in pairs))
    if pairs:
        dd = np.array([a - b for _, a, b in pairs])
        print('   mean difference Wed - Thu = %+.2f (n=%d pairs, sd %.2f): the interval over 4 clusters is not informative; read as descriptive' % (dd.mean(), len(dd), dd.std(ddof=1) if len(dd) > 1 else float('nan')))

# ------------------------------------------------------------------ 3. drift baseline: what do big hours drift after, in general?
print('=' * 100)
print('3. DRIFT AFTER AN ORDINARY LARGE HOUR (baseline, all hours of the month, day-clustered 90% bootstrap) vs after the print hour')
print('   drift_k = sign(r0) * (sum of the next k hourly log returns), bps; "cost" = 24 bps round trip (12 per fill); entry at the close of hour 0.')
for nm, _ in PERPS:
    rows = [x for x in ALL[nm] if all(v is not None for v in x['f'])]
    print('-- %s' % nm)
    for thr in (0.0, 1.0, 1.5, 2.0):
        sel = [x for x in rows if abs(x['z']) >= thr]
        if len(sel) < 3: continue
        out = []
        for k in (1, 2, 3):
            v = [1e4 * np.sign(x['r']) * sum(x['f'][:k]) for x in sel]
            lo, hi = block_boot(v, [x['day'] for x in sel])
            out.append('k=%d mean %+6.1f [%+6.1f, %+6.1f]' % (k, np.mean(v), lo, hi))
        print('   |z0| >= %.1f: n=%4d (days %2d) | %s' % (thr, len(sel), len(set(x['day'] for x in sel)), ' | '.join(out)))
    # day-of-week Wed all hours 15-19Z same stat for context (not conditioned)
    print('   print hour only (4 Wednesdays, drift = sign(r0)*cum, bps):')
    w = WROWS[nm]
    for k in (1, 2, 3):
        v = [x['drift'][k - 1] for x in w if not math.isnan(x['drift'][k - 1])]
        if v:
            print('     k=%d: values %s mean %+.1f; sign-agreement count %d of %d; max %.1f vs round trip %.0f' % (k, ' '.join('%+.1f' % a for a in v), np.mean(v), sum(1 for a in v if a > 0), len(v), max(v), RT_BPS))

print('=' * 100)
print('4. BOTH PERPS TOGETHER (WTI and Brent move together, so the 4 dates are the 4 clusters), drift_k averaged over the two perps per date')
for k in (1, 2, 3):
    per = {}
    for nm, _ in PERPS:
        for x in WROWS[nm]:
            if not math.isnan(x['drift'][k - 1]): per.setdefault(x['day'], []).append(x['drift'][k - 1])
    v = [np.mean(per[d]) for d in sorted(per)]
    print('   k=%d: per date %s  mean %+.1f bps  | needs > +%.0f to pay the round trip; 4 clusters cannot give an interval worth quoting (range [%.1f, %.1f])' % (
        k, ' '.join('%s %+.1f' % (d[5:], np.mean(per[d])) for d in sorted(per)), np.mean(v), RT_BPS, min(v), max(v)))
print('   perp spread context from the ledger frames (bid-ask as bps of mid, all live frames):')
import glob, gzip
fs = sorted(glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz')))
for nm, p in PERPS:
    sp = []
    for f in fs:
        q = json.load(gzip.open(f))['perps'].get('P:' + p)
        if q and q.get('open') and q.get('bid') and q.get('ask') and q['ask'] > q['bid']:
            sp.append(1e4 * (q['ask'] - q['bid']) / ((q['ask'] + q['bid']) / 2))
    print('     %-6s median %.1f bps, p90 %.1f bps over %d frames (the paper broker charges 12 bps per fill on top, and fills at the touch, so the spread is a further cost)' % (nm, np.median(sp), np.percentile(sp, 90), len(sp)))

# ------------------------------------------------------------------ 5. same-hour controls for the DRIFT and an exact permutation test over day clusters
import itertools
print('=' * 100)
print('5. DRIFT AFTER THE LABEL-16Z HOUR ON EVERY WEEKDAY (control), both perps averaged per UTC day = one cluster; exact permutation test of "the 4 Wednesdays")')
print('   drift_k = sign(r0)*cum next k hourly returns in bps.  Sign of r0 is arbitrary when |z0| is tiny (11-25 z0 = -0.05/-0.03), shown separately below.')
DAYS = {}
for nm, _ in PERPS:
    for x in ALL[nm]:
        if x['hr'] != PRINT_LABEL_HOUR or any(v is None for v in x['f']): continue
        DAYS.setdefault(x['day'], {'dow': x['dow'], 'v': {1: [], 2: [], 3: []}})
        for k in (1, 2, 3):
            DAYS[x['day']]['v'][k].append(1e4 * np.sign(x['r']) * sum(x['f'][:k]))
dl = sorted(DAYS)
print('   days with a complete label-16Z hour and 3 following hours: %d (%s)' % (len(dl), ', '.join(d[5:] for d in dl)))
for k in (1, 2, 3):
    per = {d: float(np.mean(DAYS[d]['v'][k])) for d in dl}
    by = {}
    for d in dl: by.setdefault(DAYS[d]['dow'], []).append(per[d])
    print('   k=%d  mean by weekday: %s' % (k, '  '.join('%s %+.1f (n=%d)' % (['Mon', 'Tue', 'Wed', 'Thu', 'Fri'][w], np.mean(v), len(v)) for w, v in sorted(by.items()) if w < 5)))
    wd = [d for d in dl if d in WEDS]
    obs = np.mean([per[d] for d in wd])
    n = len(wd)
    allv = np.array([per[d] for d in dl])
    cnt = 0; tot = 0
    for comb in itertools.combinations(range(len(dl)), n):
        tot += 1
        if allv[list(comb)].mean() >= obs - 1e-12: cnt += 1
    print('        Wednesday mean %+.1f bps (n=%d days, %d dates available); exact permutation P(mean of any %d of the %d days >= observed) = %.3f (%d/%d); mean of ALL %d days %+.1f' % (obs, n, len(wd), n, len(dl), cnt / tot, cnt, tot, len(dl), allv.mean()))
print('   restricted to events with |z0| >= 1 (sign is informative): per perp, drift_k bps')
for nm, _ in PERPS:
    for x in WROWS[nm]:
        if abs(x['z']) >= 1.0:
            print('     %-6s %s z0 %+.2f drift_1/2/3 %+.1f %+.1f %+.1f' % (nm, x['day'], x['z'], *x['drift']))
print('   hurdle for a perp trader entering at the close of the print hour: 24 bps fees + the perp spread crossed once (WTI median 2.5, Brent 4.5 bps) = about 26.5 / 28.5 bps')
for k in (1,):
    per = [np.mean(DAYS[d]['v'][k]) for d in dl if d in WEDS]
    print('   net of that hurdle, k=1 mean over the four dates: %+.1f bps (WTI hurdle) / %+.1f (Brent hurdle); per-date WTI nets %s' % (
        np.mean(per) - 26.5, np.mean(per) - 28.5, ' '.join('%+.1f' % (x['drift'][0] - 26.5) for x in WROWS['WTI'])))
