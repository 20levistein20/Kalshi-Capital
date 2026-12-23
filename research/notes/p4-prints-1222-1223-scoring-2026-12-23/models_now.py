"""Where every pre-registered model centre sits NOW (12-23 ~16:15Z), and a check that the stored forecasts are reproduced.
Run from the repo root:  python3 -I research/notes/p4-prints-1222-1223-scoring-2026-12-23/models_now.py
Part A  re-implements PASSTHROUGH-405 (R, E, S) and PASSTHROUGH-406 (EB, P4 prior, EA, SA) as written, with the candle file CUT at 12-22 00:00Z
        (what the authors had) and the 12-21 origin print they used, and compares with the stored 12-22/12-23/12-28/12-31 numbers.
Part B  the same rules re-originated mechanically on the settled 12-23 print (3.3575 = bin midpoint) with all data up to the latest frame.
        Part B numbers are NEW, not pre-registered; the pre-registered 12-28 numbers stay the ones in the idea files.
Convention (both authors): RBOB perp daily close = last candle with ts <= 22:00Z of the day (candle ts read as the END of the hour), weekends forward-filled.
"""
import json, gzip, glob, bisect, datetime as dt, csv, os, statistics as st
UTC = dt.timezone.utc; D = dt.date
H = os.path.dirname(os.path.abspath(__file__)) + '/'
cd = json.load(open('data/cache/perp_candles.json'))
RB_ALL = [(c[0], c[4]) for c in cd['candles']['KXRBOBFUTURE']]
CUT = dt.datetime(2026, 12, 22, 0, tzinfo=UTC).timestamp()
FX = json.load(open('research/notes/passthrough-406-fixture-2026-12-22.json'))
nyh = {}
for ws, vals in FX['nyh_conventional_daily']['rows']:
    w0 = D.fromisoformat(ws)
    for i, v in enumerate(vals):
        if v is not None: nyh[w0 + dt.timedelta(i)] = v
nk = sorted(nyh); LAST_NYH = max(nyh)

def make(rb):
    ts = [t for t, _ in rb]
    def perp22(d, hour=22):
        t = dt.datetime(d.year, d.month, d.day, hour, tzinfo=UTC).timestamp(); i = bisect.bisect_right(ts, t) - 1
        return rb[i][1] if i >= 0 else None
    ov = [d for d in sorted(nyh) if perp22(d) is not None and d >= D(2026, 12, 10)]
    basis = sum(perp22(d) - nyh[d] for d in ov) / len(ov)
    def W(d):
        if d <= LAST_NYH: return nyh[nk[bisect.bisect_right(nk, d) - 1]]
        return perp22(d) - basis
    return perp22, basis, W
rb_cut = [x for x in RB_ALL if x[0] <= CUT]
perp22c, BASIS, Wc = make(rb_cut)
print('BASIS (perp 22Z close minus NYH, 12-10..12-15 days with both; candles cut at 12-22 00Z) = %.4f' % BASIS)

def eb(origin, A0, W, L, ku, kd, m, target, m0=None):
    """exponential gap closing (406 EB/EA/P4-prior): wholesale W(min(date-L, origin)) i.e. nothing after the origin date is used"""
    a = A0; h = (target - origin).days
    for j in range(1, h + 1):
        w = W(min(origin + dt.timedelta(j) - dt.timedelta(L), origin))
        t = w + (m if m0 is None else m0); a += (ku if t > a else kd) * (t - a)
    return a
def slew(origin, A0, W, L, up, dn, m0, target):
    a = A0; h = (target - origin).days
    for j in range(1, h + 1):
        w = W(min(origin + dt.timedelta(j) - dt.timedelta(L), origin)); t = w + m0
        a += max(-dn, min(up, t - a))
    return a
def rules406(origin, A0, W, targets, tag):
    out = {}
    for name, f in (
        ('EB L0 .15/.05 m.90', lambda t: eb(origin, A0, W, 0, .15, .05, .90, t)),
        ('P4 prior L6 .05/.022 m.92', lambda t: eb(origin, A0, W, 6, .05, .022, .92, t)),
        ('EA L5 .20/.08 origin margin', lambda t: eb(origin, A0, W, 5, .20, .08, None, t, m0=A0 - W(origin - dt.timedelta(5)))),
        ('SA L5 slew 6.0/1.5c origin margin', lambda t: slew(origin, A0, W, 5, .06, .015, A0 - W(origin - dt.timedelta(5)), t)),
        ('RW', lambda t: A0)):
        out[name] = [f(t) for t in targets]
    return out
T = [D(2026, 12, 22), D(2026, 12, 23), D(2026, 12, 28), D(2026, 12, 31)]
STORED406 = {'EB L0 .15/.05 m.90': [3.3324, None, 3.2929, 3.2773], 'P4 prior L6 .05/.022 m.92': [3.3358, None, 3.3176, 3.3102],
             'EA L5 .20/.08 origin margin': [3.3488, None, 3.3878, 3.3976], 'SA L5 slew 6.0/1.5c origin margin': [3.3828, None, 3.4079, 3.4079], 'RW': [3.3403, None, 3.3403, 3.3403]}
print('\n## A. 406 rules from the 12-21 print 3.3403 (candles cut at 12-22 00Z): reproduced vs stored   [targets 12-22, 12-23, 12-28, 12-31]')
r = rules406(D(2026, 12, 21), 3.3403, Wc, T, 'A')
for k, v in r.items():
    print('  %-36s' % k, ' '.join('%.4f' % x for x in v), ' | stored', STORED406[k], '| max |diff| %.4f' % max(abs(x - s) for x, s in zip(v, STORED406[k]) if s is not None))

# ---- 405: lag-6 target = RBOB22(d-6)+margin ; exponential E and slew S ; origin 3.3424 at 12-21 22Z ; clamp to the last candle in the file
def run405(rb, A0, origin_date, margin, kind, days_out, sup=0.0115, sdn=0.0115, kup=0.05, kdn=0.022, L=6, flat=None):
    ts = [t for t, _ in rb]
    def rbat(t):
        t = min(t, ts[-1]); i = bisect.bisect_right(ts, t) - 1; return rb[i][1]
    a = A0; path = {}
    for n in range(1, days_out + 1):
        t = dt.datetime(origin_date.year, origin_date.month, origin_date.day, 22, tzinfo=UTC) + dt.timedelta(days=n - L)
        if flat is not None and t.timestamp() > ts[-1]: tgt = flat + margin
        else: tgt = rbat(t.timestamp()) + margin
        if kind == 'E': k = kup if tgt > a else kdn; a += k * (tgt - a)
        else: a = min(a + sup, tgt) if tgt > a else max(a - sdn, tgt)
        path[n] = a
    return path
print('\n## A. 405 rules from the 12-21 origin 3.3424 (candles cut): offsets 1 (12-22), 2 (12-23), 7 (12-28), 10 (12-31) vs stored')
S405 = {'E m0.75': [3.3385, 3.3356, 3.3237, 3.3179], 'E m0.93': [3.3426, 3.3448, 3.3579, 3.3658], 'E m1.014': [3.3468, 3.3530, 3.3833, 3.3995], 'S slew 1.15': [3.3539, 3.3654, 3.4229, 3.4574]}
for name, (kind, m) in {'E m0.75': ('E', .75), 'E m0.93': ('E', .93), 'E m1.014': ('E', 1.014), 'S slew 1.15': ('S', 1.014)}.items():
    p = run405(rb_cut, 3.3424, D(2026, 12, 21), m, kind, 10)
    v = [p[1], p[2], p[7], p[10]]
    print('  %-12s' % name, ' '.join('%.4f' % x for x in v), ' | stored', S405[name], '| max |diff| %.4f' % max(abs(x - s) for x, s in zip(v, S405[name])))

# ---- B. re-origin on the settled 12-23 print with all data
perp22f, BASISf, Wf = make(RB_ALL)
fr = sorted(glob.glob('data/snaps/2026-12-23/*.json.gz'))[-1]; d = json.load(gzip.open(fr, 'rt')); live = d['perps']['P:KXRBOBFUTURE']['ref']
print('\n## B. Re-origin on the 12-23 print 3.3575 (bin mid). latest frame %s RBOB ref %.4f ; candle 22Z closes: 12-18 %.4f 12-19..20 ff 12-21 %.4f 12-22 %.4f ; BASIS %.4f'
      % (fr[-12:-8], live, perp22f(D(2026, 12, 18)), perp22f(D(2026, 12, 21)), perp22f(D(2026, 12, 22)), BASISf))
A23 = 3.3575; org = D(2026, 12, 23); T2 = [D(2026, 12, 24), D(2026, 12, 28), D(2026, 12, 31)]
# 406 rules: W(origin) = perp at the latest ref (the 12-23 22Z close does not exist yet) -> two variants
def WlistLive(live_ref):
    def W(d):
        if d >= org: return live_ref - BASISf
        return Wf(d)
    return W
rows = {}
for lab, W in (('wholesale(12-23)=live ref %.4f' % live, WlistLive(live)), ('wholesale(12-23)=12-22 22Z close %.4f' % perp22f(D(2026, 12, 22)), WlistLive(perp22f(D(2026, 12, 22))))):
    print('  406 rules, ' + lab + '   [12-24, 12-28, 12-31]')
    for k, v in rules406(org, A23, W, T2, 'B').items():
        print('    %-36s' % k, ' '.join('%.4f' % x for x in v)); rows.setdefault(k, []).append(v)
print('  405 rules from 12-23 origin (RBOB known to the last candle 12-23 00Z; beyond: flat at the live ref %.4f, and in brackets flat at the last candle %.4f):' % (live, RB_ALL[-1][1]))
for name, (kind, m) in {'E m0.75': ('E', .75), 'E m0.93': ('E', .93), 'E m1.014': ('E', 1.014), 'S slew 1.15 (m 1.014)': ('S', 1.014)}.items():
    p = run405(RB_ALL, A23, org, m, kind, 8, flat=live); q = run405(RB_ALL, A23, org, m, kind, 8)
    print('    %-24s 12-24 %.4f  12-28 %.4f (%.4f)  12-31 %.4f (%.4f)' % (name, p[1], p[5], q[5], p[8], q[8]))
# persistence P: A + 0.65 * trailing-7d change (p4-aaa-history-momentum note, rule P, beta 0.65)
ser = {r['date']: float(r['mid']) for r in csv.DictReader(open(H + 'gas_prints_ext.csv'))}
k = sorted(ser); t7 = ser[k[-1]] - ser[k[-8]]
print('  persistence P (A + 0.65 x trailing-7d change): trailing 7d %.2fc -> %.4f (note defined P from 3.3425 with -7.25c -> 3.295; trailing-7d change now %.2fc)' % (t7 * 100, A23 + 0.65 * t7, t7 * 100))
print('  random walk R: %.4f' % A23)
# ---- machine-readable table for now_table.py : centres for 12-28 and 12-31, pre-registered (stored) and re-originated
NOW = {'rb_ref': live, 'A23': A23}
for lab, W in (('live', WlistLive(live)), ('r22', WlistLive(perp22f(D(2026, 12, 22))))):
    for k2, v in rules406(org, A23, W, T2, 'B').items(): NOW['%s | %s' % (k2, lab)] = {'12-28': v[1], '12-31': v[2]}
for name, (kind, m) in {'405 E m0.75': ('E', .75), '405 E m0.93': ('E', .93), '405 E m1.014': ('E', 1.014), '405 S slew 1.15': ('S', 1.014)}.items():
    p = run405(RB_ALL, A23, org, m, kind, 8, flat=live); NOW[name] = {'12-28': p[5], '12-31': p[8]}
NOW['P persistence 0.65 x trailing 7d'] = {'12-28': A23 + 0.65 * t7, '12-31': A23 + 0.65 * t7}
NOW['R random walk'] = {'12-28': A23, '12-31': A23}
json.dump({'rows406': rows, 'now': NOW}, open(H + 'models_now.json', 'w'), indent=1)
