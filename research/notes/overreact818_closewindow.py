"""OVERREACT-818: the closing-window pin on the 22:00Z daily commodity ladders (read-only; stdout only).

Run from anywhere:  python3 -I research/notes/overreact818_closewindow.py   (about 20 s, deterministic)
Reads only data/snaps, data/episodes, data/meta/perp_tape.json, data/cache/perp_candles.json, data/cache/kalshi_series.json,
research/notes/basismr303_tape_merged.json.gz (merged perp tape archive) and the settled brackets in
research/notes/p8-settled-brackets-2026-12-22.out.txt (constants BRACKET below; boundary rungs re-fetched from the public
get_market by this note's author, see the idea file). Writes nothing. No network, no Kalshi tool.

QUESTIONS (fixed before any outcome was joined)
  Q1 pin geometry: in the last 90 min, how wide is the ladder relative to the perp's own sigma*sqrt(tau)? beta per tau bucket
     (beta = 1: ladder as wide as the perp vol says; beta < 1: flatter than the perp vol = a pin or floor; > 1 steeper), with the vol
     taken (a) flat (7-day traded-hour RMS, what every P8 bot uses) and (b) hour-of-day adjusted from the candles of the days BEFORE the event,
     and the level corrected by the causal settlement-source offset b_hat (median ladder-centre minus ref over the event's fits 1.5-8 h before close).
  Q2 maker: a maker takes the other side of every print. Per tau bucket and |z| bucket, what does the maker earn at 5 and 10 min
     (model markout, same-rung print markout) and to settlement, against the spread it can capture?
  Q3 inventory rule: restrict to |z_L| >= 1.5 (strike more than 1.5 sd from the basis-corrected perp): contracts, spread, adverse selection.
  Q4 power: what could ANY outcome-based calibration test detect at the cluster counts the fund will have?
"""
import sys, os, json, gzip, glob, math, collections, datetime
sys.dont_write_bytecode = True
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
U = datetime.timezone.utc
def Z(t): return datetime.datetime.fromtimestamp(t, U).strftime('%m-%d %H:%M:%SZ')
def hdr(s): print('\n' + '=' * 110 + '\n' + s + '\n' + '=' * 110)

# ---------------------------------------------------------------- pre-registered constants
SERIES = {'KXGOLDD': 'KXGOLDPERP', 'KXSILVERD': 'KXSILVERPERP', 'KXBRENTD': 'KXBRENTFUTURE', 'KXCOPPERD': 'KXCOPPERPERP', 'KXNATGASD': 'KXHHGASFUTURE'}
# KXWTI is excluded on purpose: its rules text settles on the CME daily settlement price (decided ~19:30Z), not a 22:00Z minute candle.
WIN_MIN = 90.0
BUCKETS = [(60, 90), (30, 60), (15, 30), (0, 15)]
HORIZONS_MIN = (5, 10)
TAPE_LAG, TAPE_MAX_AGE = 10.0, 150.0
FRAME_LAG, FRAME_MAX_AGE = 240.0, 45 * 60.0
MIN_ANCHORS = 4
MIN_EV_PRINTS_BETA = 8
CANDLE_WIN_S = 7 * 86400.0
MIN_RET = 24
Z_FAR = 1.5
DAY = sys.argv[1] if len(sys.argv) > 1 else '26DEC2117'
BRACKET_ALL = {'26DEC2117': {'KXBRENTD': (88.5, 89.0), 'KXCOPPERD': (5.48, 5.5), 'KXGOLDD': (3618.0, 3628.0), 'KXSILVERD': (42.0, 42.25), 'KXNATGASD': (3.13, 3.135)}}
BRACKET = BRACKET_ALL.get(DAY, {})

# ---------------------------------------------------------------- load
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
STEPS = []
for p in sorted(glob.glob(os.path.join(R, 'data', 'episodes', '*', 'steps.jsonl.gz'))):
    for l in gzip.open(p, 'rt'): STEPS.append(json.loads(l))
STEPS.sort(key=lambda s: float(s['ts']))
TS = [s['ts'] for s in SN]
TSA = np.array(TS)
assert [float(s['ts']) for s in STEPS] == TS
TAPE = {}
mg = json.load(gzip.open(os.path.join(R, 'research', 'notes', 'basismr303_tape_merged.json.gz'), 'rt'))
lv = json.load(open(os.path.join(R, 'data', 'meta', 'perp_tape.json')))
for src in (mg, lv):
    for k, rows in src.items():
        if k.startswith('_'): continue
        m = TAPE.setdefault(k, {})
        for r in rows: m[r[0]] = r
for k in TAPE: TAPE[k] = [TAPE[k][t] for t in sorted(TAPE[k])]
TT = {k: np.array([r[0] for r in v], float) for k, v in TAPE.items()}
CS = {}
for s in SN:
    for pid, p in s['perps'].items(): CS.setdefault(p['ticker'], p.get('cs') or 1)
CAND = {k: sorted(v, key=lambda r: r[0]) for k, v in json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))['candles'].items()}
SER_TABLE = json.load(open(os.path.join(R, 'data', 'cache', 'kalshi_series.json')))['v']

def ref_at(perp, ts):
    tt = TT[perp]; j = int(np.searchsorted(tt, ts - TAPE_LAG, side='right')) - 1
    if j < 1 or ts - tt[j] > TAPE_MAX_AGE or tt[j] - tt[j - 1] > 150: return None
    return TAPE[perp][j][4] / CS.get(perp, 1)

_V = {}
def sig_hour(perp, ts):
    key = (perp, int(ts // 3600))
    if key in _V: return _V[key]
    arr = [r for r in CAND[perp] if r[0] + 3600 <= ts + 1e-9 and r[0] >= ts - CANDLE_WIN_S]
    rets = [math.log(b[4] / a[4]) for a, b in zip(arr, arr[1:]) if abs(b[0] - a[0] - 3600) < 1e-6 and a[3] < a[2] and b[3] < b[2] and a[4] > 0 and b[4] > 0]
    out = math.sqrt(sum(x * x for x in rets) / len(rets)) if len(rets) >= MIN_RET else None
    _V[key] = (out, len(rets)); return _V[key]

def fee_c(p, C=100):
    """taker fee in DOLLARS per contract on a C-lot: ceil-to-cent(0.07*C*p*(1-p)) / C (engine/fees.py rule)."""
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0 / C

# ---------------------------------------------------------------- rungs, events, ladder fits
RUNG = {}
for s in SN:
    for m in s['markets']:
        if m['series'] in SERIES and m.get('strike') and m['strike'].get('type') == 'greater' and m['strike'].get('floor') is not None:
            RUNG.setdefault(m['id'], dict(K=float(m['strike']['floor']), ev=m['event'], close=m['close'], ser=m['series']))
EV = {}
for rid, g in RUNG.items():
    if g['ev'].endswith('-' + DAY): EV.setdefault(g['ev'], g['close'])
assert len(EV) == 5, EV

def fit_norm(A):
    K = np.array([a[0] for a in A]); P = np.array([a[1] for a in A]); rng_ = K[-1] - K[0]
    if rng_ <= 0: return None
    o = np.argsort(P); c0 = float(np.interp(0.5, P[o], K[o])); pad = max(rng_, 0.01 * abs(c0))
    lo = [K[0] - pad, 1e-4 * abs(c0)]; hi = [K[-1] + pad, 0.5 * abs(c0)]; best = None
    for wd_ in (4.0, 1.5, 8.0, 16.0):
        w0 = min(max(rng_ / wd_, 2e-4 * abs(c0)), hi[1] * 0.99)
        try: r = least_squares(lambda x: norm.cdf((x[0] - K) / x[1]) - P, [min(max(c0, lo[0] + 1e-9), hi[0] - 1e-9), w0], bounds=(lo, hi))
        except Exception: continue
        if best is None or r.cost < best.cost: best = r
    if best is None: return None
    c, w = best.x
    onb = abs(c - lo[0]) < 1e-6 * pad or abs(c - hi[0]) < 1e-6 * pad or w <= lo[1] * 1.0001 or w >= hi[1] * 0.9999
    return None if (onb or not best.success) else dict(c=float(c), w=float(w), n=len(A))

FIT = {}
for i, s in enumerate(SN):
    for e, cl in EV.items():
        if not (s['ts'] < cl): continue
        rows = [m for m in s['markets'] if m['event'] == e and m.get('strike') and m['strike'].get('type') == 'greater' and m['strike'].get('floor') is not None]
        if not rows: continue
        ser = rows[0]['series']
        pp = s['perps'].get('P:' + SERIES[ser]) or {}
        if not pp.get('open') or not pp.get('ref'): continue
        A = []
        for m in rows:
            yb, ya = m.get('yb'), m.get('ya')
            if yb is None or ya is None or not (ya > yb) or ya - yb > 0.05 + 1e-9: continue
            mid = (yb + ya) / 2
            if 0.03 <= mid <= 0.97: A.append((float(m['strike']['floor']), mid))
        A.sort()
        if len(A) < MIN_ANCHORS: continue
        f = fit_norm(A)
        if f: f.update(S=pp['ref'] / (pp.get('cs') or 1), ts=s['ts'], i=i, close=cl, ser=ser); FIT[(e, i)] = f

def fit_for(e, ts):
    fi = int(np.searchsorted(TSA, ts - FRAME_LAG, side='right')) - 1
    for ii in range(fi, max(fi - 3, -1), -1):
        f = FIT.get((e, ii))
        if f and ts - f['ts'] <= FRAME_MAX_AGE: return f
    return None

# causal basis offset: median (ladder centre - perp ref) over the event's own fits 1.5 h .. 8 h before the close
BHAT = {}
for e, cl in EV.items():
    offs = [f['c'] - f['S'] for (ee, i), f in FIT.items() if ee == e and 5400 < cl - f['ts'] <= 8 * 3600]
    BHAT[e] = (float(np.median(offs)), len(offs)) if len(offs) >= 3 else (0.0, len(offs))
BSD = {e: (float(np.std([f['c'] - f['S'] for (ee, i), f in FIT.items() if ee == e and 5400 < cl - f['ts'] <= 8 * 3600], ddof=1)) if BHAT[e][1] >= 3 else 0.0) for e, cl in EV.items()}

# hour-of-day vol ratio rho_h = RMS(return of the hour starting h:00Z) / RMS(all traded hours), from candles that STARTED before
# 00:00Z of the event's calendar day (so the event day's own hours never enter)
_RHO = {}
def rho_table(perp, day0):
    key = (perp, day0)
    if key in _RHO: return _RHO[key]
    arr = [r for r in CAND[perp] if r[0] < day0]
    byh = collections.defaultdict(list); allr = []
    for a, b in zip(arr, arr[1:]):
        if abs(b[0] - a[0] - 3600) > 1e-6 or not (a[3] < a[2] and b[3] < b[2]) or a[4] <= 0 or b[4] <= 0: continue
        r_ = math.log(b[4] / a[4]); byh[datetime.datetime.fromtimestamp(b[0], U).hour].append(r_); allr.append(r_)
    base = math.sqrt(sum(x * x for x in allr) / len(allr))
    out = {h: (math.sqrt(sum(x * x for x in v) / len(v)) / base, len(v)) for h, v in byh.items() if len(v) >= 15}
    _RHO[key] = out; return out

def sd_to_close(perp, ts, close, S, seasonal):
    """sd of the underlying from ts to close: sigma_flat * S * sqrt(sum over the hour segments of rho_h^2 * hours)."""
    sg = sig_hour(perp, ts)[0]
    if sg is None: return None
    if not seasonal: return sg * S * math.sqrt((close - ts) / 3600.0)
    day0 = (int(close) // 86400) * 86400
    tab = rho_table(perp, day0); t = ts; acc = 0.0
    while t < close - 1e-9:
        hr_end = (int(t) // 3600 + 1) * 3600; seg = min(hr_end, close) - t
        h = datetime.datetime.fromtimestamp(t, U).hour
        if h not in tab: return None
        acc += (tab[h][0] ** 2) * seg / 3600.0; t += seg
    return sg * S * math.sqrt(acc)

def spread_at(rid_, ts):
    t = rid_[2:]
    fi = int(np.searchsorted(TSA, ts - FRAME_LAG, side='right')) - 1
    for ii in range(fi, max(fi - 2, -1), -1):
        b = STEPS[ii]['books'].get(t)
        if b and b['yes'] and b['no']:
            yb = max(x[0] for x in b['yes']); ya = 1 - max(x[0] for x in b['no'])
            if ya > yb: return yb, ya, ts - TS[ii]
    return None

# ---------------------------------------------------------------- prints
prints_all = {}
for k, s in enumerate(STEPS):
    for p in s.get('trades') or []:
        prints_all.setdefault((p['t'], p['ts'], p['yp'], p['n'], p['side']), k)
ALLPR = collections.defaultdict(list)
for (t, ts, yp, n, side), k in prints_all.items(): ALLPR['K:' + t].append((ts, yp, n, side))
for v in ALLPR.values(): v.sort()
PR = []
for (t, ts, yp, n, side), k in prints_all.items():
    g = RUNG.get('K:' + t)
    if not g or g['ev'] not in EV: continue
    tau_min = (g['close'] - ts) / 60.0
    if not (0 < tau_min <= WIN_MIN): continue
    PR.append(dict(rid='K:' + t, ts=ts, yp=yp, n=n, side=side, K=g['K'], ev=g['ev'], ser=g['ser'], close=g['close'], tau=tau_min, perp=SERIES[g['ser']]))
PR.sort(key=lambda r: (r['ts'], r['rid'], r['yp']))

def outcome(ser, K):
    if ser not in BRACKET: return None
    L, Uu = BRACKET[ser]
    if K <= L + 1e-12: return 1.0
    if K >= Uu - 1e-12: return 0.0
    return None

FUN = collections.Counter(); ROWS = []
for r in PR:
    FUN['prints in window'] += 1
    S = ref_at(r['perp'], r['ts'])
    if S is None: FUN['no tape'] += 1; continue
    sdf = sd_to_close(r['perp'], r['ts'], r['close'], S, False)
    sds = sd_to_close(r['perp'], r['ts'], r['close'], S, True)
    if sdf is None or sds is None: FUN['no vol or no hour ratio'] += 1; continue
    b_hat, nb = BHAT[r['ev']]
    if nb < 3: FUN['no causal basis offset (b_hat = 0)'] += 1
    row = dict(r, S=S, sdf=sdf, sds=sds, b=b_hat, sdp=math.sqrt(sds ** 2 + BSD[r['ev']] ** 2), z_ref=(S - r['K']) / sdf, z_seas=(S - r['K']) / sds, z_B=(S + b_hat - r['K']) / sds, out=outcome(r['ser'], r['K']))
    row['z_L'] = row['z_B']
    for h in HORIZONS_MIN:
        th = r['ts'] + 60 * h
        row[f'mk{h}_model'] = None; row[f'mk{h}_print'] = None
        if r['tau'] - h > 0.5:
            S2 = ref_at(r['perp'], th + TAPE_LAG)
            sd2 = sd_to_close(r['perp'], th, r['close'], S2, True) if S2 is not None else None
            if sd2: row[f'mk{h}_model'] = norm.cdf((S2 + b_hat - r['K']) / sd2) - norm.cdf(row['z_B'])
        pl = [(b, c_) for (a, b, c_, d) in ALLPR[r['rid']] if th - 120 <= a <= th + 120 and a < r['close']]
        if pl: row[f'mk{h}_print'] = sum(b * c_ for b, c_ in pl) / sum(c_ for b, c_ in pl) - r['yp']
    row['spread'] = spread_at(r['rid'], r['ts'])
    ROWS.append(row)

def bucket_of(t):
    for lo, hi in BUCKETS:
        if lo < t <= hi: return (lo, hi)
def msign(x): return 1.0 if x['side'] == 'no' else -1.0     # maker bought YES if the taker sold YES (side 'no')
def zl(x): return abs(x['z_L']) if 'z_L' in x else None

# ---------------------------------------------------------------- 0
hdr('0. INVENTORY AND CHECKS')
print(f"frames {len(SN)} ({Z(TS[0])} .. {Z(TS[-1])}); steps {len(STEPS)}; distinct prints {len(prints_all)}; tape series {len(TAPE)}; candle series {len(CAND)}")
print('events (12-21 daily, close 22:00Z):', ', '.join(e.split(':')[1] for e in sorted(EV)))
print('series fee type (kalshi_series.json): ' + ', '.join(f"{s}={SER_TABLE.get(s, {}).get('f')} x{SER_TABLE.get(s, {}).get('m')}" for s in SERIES) + '  -> engine/fees.py charges a maker only for maker-fee series: maker fee 0 here')
print('prints funnel:', dict(FUN)); print(f"rows with tape + vol + hour ratios: {len(ROWS)}")
print('causal basis offset b_hat = median(ladder centre - perp ref) over the event fits 1.5-8 h before close (n fits): ' + ', '.join(f"{e.split(':')[1].split('-')[0]} {BHAT[e][0]:+.4f} ({BHAT[e][1]})" for e in sorted(EV)))
print('hour-of-day vol ratio rho_h (RMS return of the hour / RMS of all traded hours; candles before 12-21 00:00Z only; n days in brackets):')
for s_, perp in SERIES.items():
    tb = rho_table(perp, 1797811200)
    print(f"  {s_:10s} " + ' '.join(f"{h}Z:{tb[h][0]:.2f}({tb[h][1]})" for h in (19, 20, 21) if h in tb))
cnt = collections.defaultdict(lambda: [0, 0.0])
for x in ROWS: cnt[x['ser']][0] += 1; cnt[x['ser']][1] += x['n']
print('window prints / contracts by series: ' + ', '.join(f"{k} {v[0]} / {v[1]:.0f}" for k, v in sorted(cnt.items())))
print('hourly vol (7d, traded hours) at 21:00Z 12-21: ' + ', '.join(f"{s}={sig_hour(SERIES[s], 1797886800.0)[0]:.5f} (n {sig_hour(SERIES[s], 1797886800.0)[1]})" for s in SERIES))
print(f"ladder fits ({MIN_ANCHORS}+ two-sided rungs, spread <= 5c, mid 3-97c): {len(FIT)} event-frames; within 90 min of the close: {sum(1 for (e, i), f in FIT.items() if f['close'] - TS[i] <= 5400)} (too few to correct each print, hence the causal offset b_hat)")
for e in sorted(EV):
    fs = [(Z(TS[i])[6:11], f['n'], round(f['c'], 4), round(f['w'], 4)) for (ee, i), f in sorted(FIT.items(), key=lambda kv: kv[0][1]) if ee == e and EV[e] - TS[i] <= 3 * 3600]
    print(f"  {e.split(':')[1]:22s} fits in last 3 h (frame, anchors, centre, width): {fs}")

# ---------------------------------------------------------------- 1
hdr('1. WHY A PERP-ONLY FAIR CANNOT BE USED INSIDE THE LAST HOUR: delta of the ATM digital against the settlement-basis uncertainty')
print('sd = sigma_hour*S*sqrt(tau), sigma = 7-day traded-hour RMS at 21:00Z 12-21. ATM digital delta = phi(0)/sd per unit of underlying.')
BASIS = {'KXBRENTD': (-0.82, -0.32), 'KXNATGASD': (-0.087, -0.082), 'KXGOLDD': (-0.8, 9.2), 'KXSILVERD': (-0.10, 0.15), 'KXCOPPERD': (-0.0186, 0.0014)}
print(f"{'series':10s} {'S':>9s} {'tau':>4s} {'sd':>9s} {'delta c/unit':>12s} {'1c of price =':>14s} {'settle-ref bracket 12-21':>26s} {'swing across bracket, c':>24s}")
for s, perp in SERIES.items():
    sg = sig_hour(perp, 1797886800.0)[0]; S = ref_at(perp, 1797886800.0)
    for tm in (60, 30, 15, 5):
        sd = sg * S * math.sqrt(tm / 60.0); d = norm.pdf(0) / sd; lo, hi = BASIS[s]
        print(f"{s:10s} {S:9.4f} {tm:4d} {sd:9.4f} {100 * d:12.2f} {0.01 / d:14.5f} {str((lo, hi)):>26s} {100 * d * (hi - lo):24.1f}")
print('(brackets: settle minus perp ref/cs implied by the settled bracket on 12-21, one day; the gold and silver ones are wide because the bracket is wide, not because the basis is.)')

# ---------------------------------------------------------------- 2
hdr('2. Q1 PIN GEOMETRY: beta by minutes-to-close bucket')
print('variant A: price = Phi(alpha_event + beta*z_ref), z_ref = (S-K)/(flat 7d sigma*S*sqrt(tau))      (what the P8 bots assume; event intercepts absorb the basis)')
print('variant B: price = Phi(alpha_event + beta*z_seas), z_seas = (S-K)/(hour-adjusted sd)             (event intercepts absorb the basis)')
print('variant C: price = Phi(beta*z_B), z_B = (S+b_hat-K)/(hour-adjusted sd), NO free intercept        (the pre-registered pin test: causal basis, causal seasonality)')
def fit_beta(rows, key, free_alpha=True):
    evs = sorted({x['ev'] for x in rows})
    if len(evs) < (2 if free_alpha else 1): return None
    idx = {e: j for j, e in enumerate(evs)}
    z = np.array([x[key] for x in rows]); p = np.array([x['yp'] for x in rows]); ei = np.array([idx[x['ev']] for x in rows])
    w = np.sqrt(np.array([min(x['n'], 50.0) for x in rows]))
    best = None
    for b0 in (0.3, 1.0, 2.0):
        if free_alpha: r_ = least_squares(lambda th: w * (norm.cdf(th[1 + ei] + th[0] * z) - p), [b0] + [0.0] * len(evs))
        else: r_ = least_squares(lambda th: w * (norm.cdf(th[0] * z) - p), [b0])
        if best is None or r_.cost < best.cost: best = r_
    return best.x[0], len(rows), len(evs)
def beta_row(bk, key, free):
    rows = [x for x in ROWS if bucket_of(x['tau']) == bk and 0.02 <= x['yp'] <= 0.98]
    cn = collections.Counter(x['ev'] for x in rows); rows = [x for x in rows if cn[x['ev']] >= MIN_EV_PRINTS_BETA]
    fb = fit_beta(rows, key, free)
    if not fb: return f"{str(bk):>10s} too few events"
    b, n, ne = fb; loo = []
    for e in sorted({x['ev'] for x in rows}):
        f2 = fit_beta([x for x in rows if x['ev'] != e], key, free)
        if f2: loo.append(f2[0])
    mres = np.average([x['yp'] - norm.cdf(b * x[key]) for x in rows], weights=[x['n'] for x in rows]) if not free else float('nan')
    return f"{str(bk):>10s} {n:7d} {ne:6d} {sum(x['n'] for x in rows):10.0f} {b:7.3f} {('%.3f .. %.3f' % (min(loo), max(loo))) if loo else 'n/a':>26s} {np.mean([abs(x[key]) for x in rows]):9.2f}" + ('' if free else f"   mean(price - Phi(beta z)) {100 * mres:+.2f}c")
for lab, key, free in (('A flat sigma', 'z_ref', True), ('B hour-adjusted sigma', 'z_seas', True), ('C hour-adjusted + causal basis, no intercept', 'z_B', False)):
    print(f"\nvariant {lab}\n{'bucket':>10s} {'prints':>7s} {'events':>6s} {'contracts':>10s} {'beta':>7s} {'leave-one-event-out (min..max)':>26s} {'mean |z|':>9s}")
    for bk in BUCKETS: print(beta_row(bk, key, free))
print('Reading: beta < 1 = ladder flatter than the model (a pin / floor); beta > 1 = steeper. Beta also absorbs any error in sigma; it cannot separate the two.')
print('\nladder fitted width / flat perp-vol sd, and / hour-adjusted sd, at each recorded frame within 3 h of the close:')
for e in sorted(EV):
    out = []
    for (ee, i), f in sorted(FIT.items(), key=lambda kv: kv[0][1]):
        if ee != e or EV[e] - TS[i] > 3 * 3600: continue
        pf = SERIES[f['ser']]
        sdf_ = sd_to_close(pf, TS[i], EV[e], f['S'], False); sds_ = sd_to_close(pf, TS[i], EV[e], f['S'], True)
        out.append(f"{(EV[e] - TS[i]) / 60:.0f}min:{f['w'] / sdf_:.2f}/{f['w'] / sds_:.2f}")
    print(f"  {e.split(':')[1]:22s} {' '.join(out) if out else '(no fit)'}")

# ---------------------------------------------------------------- 3
hdr('3. Q2 MAKER: the other side of every window print (maker fee 0). m = +1 if the taker sold YES (side no), -1 if the taker bought YES. Markouts in cents per contract to the maker.')
def summarize(label, rows, key):
    v = [(msign(x) * x[key], x['n'], x['ev']) for x in rows if x.get(key) is not None]
    if not v: print(f"  {label:20s} {key:11s} n 0"); return
    a = np.array([t[0] for t in v]); w = np.array([t[1] for t in v]); evs = sorted({t[2] for t in v})
    cm = [float(np.average(a[[j for j, t in enumerate(v) if t[2] == e]], weights=w[[j for j, t in enumerate(v) if t[2] == e]])) for e in evs]
    print(f"  {label:20s} {key:11s} prints {len(v):4d} contracts {w.sum():8.0f} events {len(evs)}  contract-weighted {100 * np.average(a, weights=w):+7.2f}c  event-mean {100 * np.mean(cm):+7.2f}c  [event range {100 * min(cm):+.1f} .. {100 * max(cm):+.1f}]")
for bk in BUCKETS:
    rows = [x for x in ROWS if bucket_of(x['tau']) == bk and 0.03 <= x['yp'] <= 0.97]
    print(f"bucket {bk} min to close: window prints at 3-97c {len(rows)}")
    for lab, rr in (('all rungs', rows), ('ATM |z_L|<0.5', [x for x in rows if zl(x) is not None and zl(x) < 0.5]), (f'far |z_L|>={Z_FAR}', [x for x in rows if zl(x) is not None and zl(x) >= Z_FAR])):
        for key in ('mk5_model', 'mk10_model', 'mk5_print', 'mk10_print'): summarize(lab, rr, key)
print('\nsettlement-hold P&L of the maker (resolved rungs only, fee 0, cents per contract) = m*(outcome - price). Clusters are the events.')
for bk in BUCKETS + [(0, 90)]:
    rows = [x for x in ROWS if (bk == (0, 90) or bucket_of(x['tau']) == bk) and x['out'] is not None and 0.03 <= x['yp'] <= 0.97]
    for lab, rr in (('all', rows), ('ATM |z_L|<0.5', [x for x in rows if zl(x) is not None and zl(x) < 0.5]), (f'far |z_L|>={Z_FAR}', [x for x in rows if zl(x) is not None and zl(x) >= Z_FAR])):
        if not rr: print(f"  bucket {str(bk):>9s} {lab:18s} n 0"); continue
        a = np.array([msign(x) * (x['out'] - x['yp']) for x in rr]); w = np.array([x['n'] for x in rr]); evs = sorted({x['ev'] for x in rr})
        cm = [float(np.average(a[[j for j, x in enumerate(rr) if x['ev'] == e]], weights=w[[j for j, x in enumerate(rr) if x['ev'] == e]])) for e in evs]
        print(f"  bucket {str(bk):>9s} {lab:18s} prints {len(rr):4d} contracts {w.sum():8.0f} events {len(evs)}  contract-weighted {100 * np.average(a, weights=w):+7.2f}c  event-mean {100 * np.mean(cm):+7.2f}c  [{100 * min(cm):+.1f} .. {100 * max(cm):+.1f}]")

# ---------------------------------------------------------------- 4
hdr('4. WHAT THE MAKER CAN CAPTURE: recorded spread (YES bid/ask from the 30-min books at the newest step before the print)')
for lab, flt in (('ATM |z_L|<0.5', lambda x: zl(x) is not None and zl(x) < 0.5), (f'far |z_L|>={Z_FAR}', lambda x: zl(x) is not None and zl(x) >= Z_FAR), ('all', lambda x: True)):
    rr = [x for x in ROWS if flt(x) and x['spread'] and 0.03 <= x['yp'] <= 0.97]
    if not rr: print(f"  {lab}: none"); continue
    sp = np.array([x['spread'][1] - x['spread'][0] for x in rr]); ag = np.array([x['spread'][2] for x in rr]) / 60
    print(f"  {lab:18s} prints {len(rr):4d} spread c: median {100 * np.median(sp):.1f} p25 {100 * np.percentile(sp, 25):.1f} p75 {100 * np.percentile(sp, 75):.1f}; share at 1c {np.mean(sp < 0.0151):.2f}; book age median {np.median(ag):.0f} min")
print('taker fee per contract (c, 100-lot): ' + ', '.join(f"{p:.2f}:{100 * fee_c(p):.2f}" for p in (0.03, 0.05, 0.10, 0.20, 0.30, 0.50)))

# ---------------------------------------------------------------- 5
hdr(f'5. Q3 INVENTORY RULE: quote only rungs with |z_L| >= {Z_FAR} (strike distance from the basis-corrected perp over sigma*sqrt(tau) at the print time)')
far = [x for x in ROWS if zl(x) is not None and zl(x) >= Z_FAR and 0.02 <= x['yp'] <= 0.98]
print(f"far prints in the window: {len(far)}; contracts {sum(x['n'] for x in far):.0f}; events {len({x['ev'] for x in far})}; rungs {len({x['rid'] for x in far})}")
for bk in BUCKETS:
    rr = [x for x in far if bucket_of(x['tau']) == bk]
    if rr: print(f"  {bk}: prints {len(rr)}, contracts {sum(x['n'] for x in rr):.0f}, price range {min(x['yp'] for x in rr):.2f}..{max(x['yp'] for x in rr):.2f}, events {len({x['ev'] for x in rr})}")
tot = sum(x['n'] * min(((x['spread'][1] - x['spread'][0]) / 2 if x['spread'] else 0.005), 0.01) for x in far)
print(f"upper bound on the gross spread a maker would earn if it filled EVERY far print at half the recorded spread (capped 1c): ${tot:.2f} on the 5 ladders in one day")
dist = collections.Counter()
for x in ROWS:
    if zl(x) is not None: za = zl(x); dist['<0.5' if za < 0.5 else '<1' if za < 1 else '<1.5' if za < 1.5 else '<2.5' if za < 2.5 else '>=2.5'] += x['n']
print('window contracts printed by |z_L| bucket:', {k: round(v) for k, v in dist.items()})

# ---------------------------------------------------------------- 6
hdr('6. Q4 OUTCOME CALIBRATION ON 12-21 AND THE POWER OF ANY OUTCOME TEST')
res = [x for x in ROWS if x['out'] is not None and 0.03 <= x['yp'] <= 0.97]
print(f"window prints on resolved rungs (3-97c): {len(res)} prints, {sum(x['n'] for x in res):.0f} contracts, {len({x['ev'] for x in res})} events (clusters)")
for bk in BUCKETS:
    rr = [x for x in res if bucket_of(x['tau']) == bk]
    if not rr: continue
    w = np.array([x['n'] for x in rr]); o = np.array([x['out'] for x in rr]); p = np.array([x['yp'] for x in rr])
    pm = np.array([norm.cdf(x['z_L']) if 'z_L' in x else np.nan for x in rr]); ok = ~np.isnan(pm)
    line = f"  {bk}: prints {len(rr):4d}  Brier(print price) {np.average((p - o) ** 2, weights=w):.4f}"
    if ok.any(): line += f"   Brier(model Phi(z_L)) {np.average((pm[ok] - o[ok]) ** 2, weights=w[ok]):.4f} vs price on the same rows {np.average((p[ok] - o[ok]) ** 2, weights=w[ok]):.4f} (n {ok.sum()})"
    print(line)
print('\nMDE of an outcome test of "the ATM rung is mis-priced by d cents" (one-sided 5%, 80% power: 2.49 se). Binary outcome sd = 0.50 at the ATM rung; ONE independent outcome per event.')
print(f"{'d (c)':>6s} {'clusters (raw outcome)':>24s} {'days at 5 events/day':>22s}   {'clusters if outcome net of a perfect model, sd 0.30':>52s}")
for d in (1.0, 2.0, 3.0, 5.0):
    nn = (2.49 * 0.50 / (d / 100)) ** 2; n2 = (2.49 * 0.30 / (d / 100)) ** 2
    print(f"{d:6.1f} {nn:24.0f} {nn / 5:22.0f}   {n2:52.0f}")
print('Sign test the fund CAN run: k same-sign clusters of k reaches one-sided p < 0.05 only at k >= 5 (5 of 5: p = 0.031); it detects direction, not size.')
sd5 = np.array([msign(x) * x['mk5_model'] for x in ROWS if x.get('mk5_model') is not None and zl(x) is not None and zl(x) < 0.5 and 0.03 <= x['yp'] <= 0.97])
if len(sd5) > 2:
    s_ = sd5.std(ddof=1)
    print(f"ATM 5-min model markout per print: n {len(sd5)}, mean {100 * sd5.mean():+.2f}c, sd {100 * s_:.1f}c. 80%-power MDE = 2.49*sd/sqrt(k) with k INDEPENDENT event-buckets: k=10 -> {249 * s_ / math.sqrt(10):.1f}c, k=100 -> {249 * s_ / 10:.1f}c, k=1000 -> {249 * s_ / math.sqrt(1000):.1f}c")

# ---------------------------------------------------------------- 7
hdr(f'7. THE TAKER SIDE OF THE FAR RUNGS (|z_B| >= {Z_FAR}): who paid whom, to settlement. Token bought = the side the taker took; price paid = the print price of that token; fee = taker fee on a 100-lot')
def tok_price(x): return x['yp'] if x['side'] == 'yes' else 1 - x['yp']
def tok_win(x): return x['out'] if x['side'] == 'yes' else 1 - x['out']
def fav_side(x): return 'yes' if x['z_B'] > 0 else 'no'          # the side the basis-corrected perp favours
FAR = [x for x in ROWS if zl(x) is not None and zl(x) >= Z_FAR and x['out'] is not None and 0.02 <= x['yp'] <= 0.98]
def tline(label, rr):
    if not rr: print(f"  {label:44s} n 0"); return
    w = np.array([x['n'] for x in rr]); pr = np.array([tok_price(x) for x in rr]); wn = np.array([tok_win(x) for x in rr])
    fee = np.array([fee_c(pp) for pp in pr]); net = wn - pr - fee
    evs = sorted({x['ev'] for x in rr}); cm = [float(np.average(net[[j for j, x in enumerate(rr) if x['ev'] == e]], weights=w[[j for j, x in enumerate(rr) if x['ev'] == e]])) for e in evs]
    print(f"  {label:44s} prints {len(rr):4d} contracts {w.sum():7.0f} events {len(evs)}  mean price {np.average(pr, weights=w):.3f} win rate {np.average(wn, weights=w):.3f}  gross {100 * np.average(wn - pr, weights=w):+6.2f}c fee {100 * np.average(fee, weights=w):.2f}c NET {100 * np.average(net, weights=w):+6.2f}c  event-mean NET {100 * np.mean(cm):+6.2f}c [{100 * min(cm):+.1f} .. {100 * max(cm):+.1f}]")
for bk in BUCKETS + [(0, 90)]:
    rr = [x for x in FAR if bk == (0, 90) or bucket_of(x['tau']) == bk]
    print(f"bucket {bk} min:")
    tline('taker bought the perp-favoured token', [x for x in rr if x['side'] == fav_side(x)])
    tline('taker bought the perp-unfavoured token (longshot)', [x for x in rr if x['side'] != fav_side(x)])
print('\nfavoured-token buys, 0-90 min, by price paid:')
rr = [x for x in FAR if x['side'] == fav_side(x)]
for lo, hi in ((0.0, 0.5), (0.5, 0.9), (0.9, 0.97), (0.97, 1.01)):
    tline(f'price paid in [{lo:.2f}, {hi:.2f})', [x for x in rr if lo <= tok_price(x) < hi])
print('\nlosers among favoured-token buys (0-90 min): ' + ', '.join(f"{x['rid'].split('-')[-1]}@{Z(x['ts'])[6:11]} tau{x['tau']:.0f} paid {tok_price(x):.2f} n {x['n']:.0f}" for x in rr if tok_win(x) == 0)[:900])
print('\nlongshot-token buys that won (0-90 min): ' + ', '.join(f"{x['rid'].split('-')[-1]}@{Z(x['ts'])[6:11]} paid {tok_price(x):.2f} n {x['n']:.0f}" for x in FAR if x['side'] != fav_side(x) and tok_win(x) == 1)[:600])
fav = [x for x in FAR if x['side'] == fav_side(x)]
if fav:
    w_ = np.array([x['n'] for x in fav]); pl_ = np.array([1 - norm.cdf(abs(x['z_B'])) for x in fav]); pr_ = np.array([tok_price(x) for x in fav])
    print(f"\nmodel check on the favoured-token buys (0-90 min): contract-weighted mean price paid {np.average(pr_, weights=w_):.3f}; the hour-adjusted, basis-corrected Gaussian says P(favourite loses) = {100 * np.average(pl_, weights=w_):.2f}% (break-even loss rate = 1 - price - fee = {100 * (1 - np.average(pr_, weights=w_) - np.average([fee_c(q) for q in pr_], weights=w_)):.2f}%)")
    cl = collections.defaultdict(list)
    for x in fav: cl[(x['ev'], x['rid'])].append(1 - norm.cdf(abs(x['z_B'])))
    for lab, key_ in (('flat 7d sigma, no hour ratio, no basis pad', 'sdf'), ('hour-adjusted sigma', 'sds'), ('hour-adjusted sigma + basis-offset sd (sd of the fit offsets 1.5-8 h out) added in quadrature', 'sdp')):
        pl2 = np.array([1 - norm.cdf(abs(x['S'] + x['b'] - x['K']) / x[key_]) for x in fav])
        print(f"  model P(favourite loses), contract-weighted, {lab}: {100 * np.average(pl2, weights=w_):.2f}%")
    print('  basis-offset sd used (price units): ' + ', '.join(f"{e.split(':')[1].split('-')[0]} {BSD[e]:.4f}" for e in sorted(EV)))
    print(f"clusters (event, rung) on the favoured side: {len(cl)}; expected number of losing clusters under the model if each is judged at its mean z: {sum(np.mean(v) for v in cl.values()):.2f}; observed 0. Zero losses in k independent clusters bounds the loss rate only to 1 - 0.05^(1/k): k=4 events -> {100 * (1 - 0.05 ** 0.25):.1f}%")
print(f"\nMDE for a forward test of 'buy the perp-favoured far token at the print price': one cluster per event; outcome sd about sqrt(q(1-q)) with q ~ 0.95 = 0.22; 80%-power MDE = 2.49*0.22/sqrt(k): k=5 -> {249 * 0.22 / math.sqrt(5):.1f}c, k=25 -> {249 * 0.22 / 5:.1f}c, k=85 (about 17 trading days x 5 events) -> {249 * 0.22 / math.sqrt(85):.1f}c, k=250 -> {249 * 0.22 / math.sqrt(250):.1f}c")
print('\nEND')
