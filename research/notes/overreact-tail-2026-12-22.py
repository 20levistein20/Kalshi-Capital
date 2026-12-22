"""OVERREACT-808: do far-OTM (wing) ladder rungs overshoot a lognormal digital after a large perp move, and does it revert?

Read-only on data/ (and on engine/fees.py, imported without bytecode). No network, no Kalshi tool, no randomness except
numpy RandomState(SEED). Run from anywhere:  python3 -I research/notes/overreact-tail-2026-12-22.py
Deterministic: two runs are byte-identical.

STAGES (the order is part of the pre-registration):
  STAGE 1  census: uses ONLY frames <= k (the decision frame); prints counts, fit quality and the size of the signal.
           It never reads the exit quote, the next frame or any print. It was run and its output saved BEFORE any
           outcome code (stage 2/3) existed; stage 1's printed text is unchanged since (checked by diff).
  STAGE 2  statistical half: overshoot and reversion by |z| bucket, with the placebo (small-move frames).
  STAGE 3  tradable half: the ONE pre-registered rule R1 (taker) + its maker-entry variant, then the unregistered grid.
"""
import sys, os, json, gzip, glob, math, bisect, collections
sys.dont_write_bytecode = True
import importlib.util
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')) + '/'
YEAR = 365.25 * 86400.0
SEED = 20261222

# ----------------------------------------------------------------------------------------------------------------
# PRE-REGISTRATION (frozen before any outcome was computed; every number below is a constant of the rule)
# ----------------------------------------------------------------------------------------------------------------
PRE = dict(
    series=('KXGOLDD', 'KXGOLDW', 'KXWTI', 'KXBRENTD', 'KXBRENTW', 'KXSILVERD', 'KXCOPPERD', 'KXCOPPERW', 'KXNATGASD', 'KXNATGASW'),
    trigger_z=1.5,            # |ln(S_k/S_{k-1})| >= 1.5 * sigma_A * sqrt(dt); sigma_A = 7-day trading-hour realised vol of hourly candles
    min_hours_to_close=2.0,
    max_gap_s=35 * 60,        # frames k-1 -> k (and k -> k+H per hop) no more than 35 min apart
    wing_lo=0.02, wing_hi=0.12,   # wing token mid in [2c,12c] (YES mid in [.02,.12] or [.88,.98])
    anchor_mid=(0.02, 0.98), anchor_spread=0.03, min_anchors=5,
    stat_spread=0.03,         # two-sided and spread <= 3c at k-1 and k for the statistical half
    trade_spread=0.02,        # R1: spread <= 2c at k-1 and k
    theta=0.02,               # R1: min(|E_A|,|E_B|) >= 2.0c (= round-trip cost 1.0c spread + 2 x ~0.36c fee, rounded up)
    min_lots=25,              # R1: displayed lots on the entry side >= 25; fee/ct computed on an order of C = 25
    C=25,
    H=1,                      # exit at the next frame's bid (taker)
    post_delay_s=120.0,       # a maker order exists from ts_k + 120 s (a slow tick runs 91-121 s: LESSONS)
    maker_fraction=0.5,       # config/fund.json execution.maker_print_fraction
    n_boot=4000,
)
PERP = {'GOLD': 'KXGOLDPERP', 'SILVER': 'KXSILVERPERP', 'WTI': 'KXWTIFUTURE', 'BRENT': 'KXBRENTFUTURE',
        'COPPER': 'KXCOPPERPERP', 'NG': 'KXHHGASFUTURE'}


def out(*a):
    print(*a)


# ----------------------------------------------------------------------------------------------------------------
# load (read-only)
# ----------------------------------------------------------------------------------------------------------------
def _load_fees():
    spec = importlib.util.spec_from_file_location('kfees', ROOT + 'engine/fees.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


KF = _load_fees()


def fee_ct(p, C):
    """taker fee per contract (dollars) on one order of C lots at price p: ceil(0.07*C*p*(1-p) to the cent) / C."""
    raw = 0.07 * C * p * (1.0 - p)
    return (math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0) / C


SN = sorted((json.load(gzip.open(p, 'rt')) for p in glob.glob(ROOT + 'data/snaps/*/*.json.gz')), key=lambda s: s['ts'])
CAND = json.load(open(ROOT + 'data/cache/perp_candles.json'))['candles']
TAPE = json.load(open(ROOT + 'data/meta/perp_tape.json'))
NF = len(SN)
TS = [s['ts'] for s in SN]


def iso(ts):
    import datetime as d
    return d.datetime.fromtimestamp(ts, d.timezone.utc).strftime('%m-%d %H:%MZ')


def mk_frames():
    F = []
    for s in SN:
        lad = {}
        for m in s['markets']:
            if m['series'] not in PRE['series'] or not m.get('strike') or m['strike']['type'] != 'greater' or m.get('status') != 'active':
                continue
            e = lad.setdefault(m['event'], dict(und=m['und'], close=m['close'], series=m['series'], rungs={}))
            e['rungs'][m['id']] = dict(K=m['strike']['floor'], yb=m.get('yb'), ya=m.get('ya'), ybs=m.get('ybs') or 0.0, yas=m.get('yas') or 0.0, id=m['id'])
        F.append(lad)
    return F


FR = mk_frames()


def S_of(k, und):
    q = SN[k]['perps'].get('P:' + PERP[und])
    if not q or not q.get('open') or not q.get('ref'):
        return None
    return q['ref'] / q['cs']


_sig = {}


def sigma_A(und, k):
    """trailing 7-day trading-hour realised vol (annualised on the span used) of HOURLY candles complete at ts_k
    (start + 3600 <= ts_k); returns between consecutive hours only; flat candles (high == low = closed book) dropped.
    The cache ends 12-22 00:00 start: later frames use the last 7 days available (stale, not look-ahead)."""
    key = (und, k)
    if key in _sig:
        return _sig[key]
    rows = CAND[PERP[und]]
    xs = [r[0] for r in rows]
    j = bisect.bisect_right(xs, TS[k] - 3600) - 1
    lo = bisect.bisect_left(xs, xs[j] - 7 * 86400)
    num = n = 0
    for i in range(max(lo, 1), j + 1):
        a, b = rows[i - 1], rows[i]
        if xs[i] - xs[i - 1] > 3960 or a[2] == a[3] or b[2] == b[3] or a[4] <= 0 or b[4] <= 0:
            continue
        r = math.log(b[4] / a[4])
        num += r * r
        n += 1
    v = math.sqrt(num / (n * 3600.0 / YEAR)) if n >= 24 else None
    _sig[key] = v
    return v


def move_z(k, und):
    """(z, S_{k-1}, S_k) or None: perp open at both frames, gap <= 35 min, sigma_A available."""
    if k < 1 or TS[k] - TS[k - 1] > PRE['max_gap_s']:
        return None
    a, b = S_of(k - 1, und), S_of(k, und)
    s = sigma_A(und, k)
    if a is None or b is None or s is None:
        return None
    return math.log(b / a) / (s * math.sqrt((TS[k] - TS[k - 1]) / YEAR)), a, b


def two(r):
    return r is not None and r['yb'] is not None and r['ya'] is not None and r['ya'] > r['yb']


def mid(r):
    return 0.5 * (r['yb'] + r['ya'])


def Pd(c, K, t, s):
    return norm.cdf((math.log(c / K) - 0.5 * s * s * t) / (s * math.sqrt(t)))


def fit_B(A, S, t):
    """ladder-implied: price-space least squares of (c, sigma) on the anchors (free centre and width)."""
    Ks = np.array([a[0] for a in A])
    P = np.array([a[1] for a in A])
    try:
        r = least_squares(lambda x: np.array([Pd(x[0], K, t, x[1]) for K in Ks]) - P, [S, 0.3], bounds=([S * .9, .03], [S * 1.1, 3.0]))
    except Exception:
        return None
    return float(r.x[0]), float(r.x[1]), float(np.sqrt(np.mean(r.fun ** 2)))


def fit_A(A, S, t, s):
    """realised-vol model: sigma fixed at sigma_A, price-space least squares of the centre c only."""
    Ks = np.array([a[0] for a in A])
    P = np.array([a[1] for a in A])
    try:
        r = least_squares(lambda x: np.array([Pd(x[0], K, t, s) for K in Ks]) - P, [S], bounds=([S * .9], [S * 1.1]))
    except Exception:
        return None
    return float(r.x[0]), float(np.sqrt(np.mean(r.fun ** 2)))


def wing_tok(m):
    return 'YES' if m < 0.5 else 'NO'


def quotes(r, tok):
    """(bid, ask, bid_lots, ask_lots) of a token from the YES book; None where a side is empty."""
    if tok == 'YES':
        return r['yb'], r['ya'], r['ybs'], r['yas']
    return (None if r['ya'] is None else 1.0 - r['ya']), (None if r['yb'] is None else 1.0 - r['yb']), r['yas'], r['ybs']


_FITC = {}


def ctx_of(k, ev, funnel, tape_S=None):
    """Per ladder-event decision context at frame k from frames k-1 and k only (None + a funnel count when unusable)."""
    L1, L0 = FR[k].get(ev), FR[k - 1].get(ev)
    if not L1 or not L0:
        funnel['[ladder-frame] no ladder at both frames'] += 1
        return None
    und = L1['und']
    mz = move_z(k, und)
    if mz is None:
        funnel['[ladder-frame] perp closed / no sigma / gap'] += 1
        return None
    z, S0, S1 = mz
    if tape_S is not None:
        ts_ = tape_S(und, k)
        if ts_ is None:
            funnel['[ladder-frame] no tape rows'] += 1
            return None
        S0, S1 = ts_
    close = L1['close']
    if close - TS[k] < PRE['min_hours_to_close'] * 3600:
        funnel['[ladder-frame] < 2 h to close'] += 1
        return None
    return dict(L1=L1, L0=L0, und=und, z=z, S0=S0, S1=S1, close=close, t0=(close - TS[k - 1]) / YEAR, t1=(close - TS[k]) / YEAR,
                sA=sigma_A(und, k), rungs0=[q for q in L0['rungs'].values() if two(q)], k=k, ev=ev)


def excess(c, rid, sg, funnel, spread_cap):
    """Model-implied change and excess of rung rid (wing-token sign sg = +1 YES, -1 NO) over frames k-1 -> k; None if unusable."""
    r1, r0 = c['L1']['rungs'].get(rid), c['L0']['rungs'].get(rid)
    if not two(r1) or not two(r0):
        funnel['not two-sided at k-1 and k'] += 1
        return None
    m0, m1 = mid(r0), mid(r1)
    if r1['ya'] - r1['yb'] > spread_cap + 1e-9 or r0['ya'] - r0['yb'] > spread_cap + 1e-9:
        funnel['spread > cap at k-1 or k'] += 1
        return None
    A = [(q['K'], mid(q)) for q in c['rungs0'] if q['id'] != rid and PRE['anchor_mid'][0] <= mid(q) <= PRE['anchor_mid'][1]
         and q['ya'] - q['yb'] <= PRE['anchor_spread'] + 1e-9]
    if len(A) < PRE['min_anchors']:
        funnel['< 5 leave-one-out anchors'] += 1
        return None
    if not (min(a[0] for a in A) < r0['K'] < max(a[0] for a in A)):
        funnel['target not between anchors'] += 1
        return None
    fk = (c['k'], c['ev'], rid, c['S0'])
    if fk not in _FITC:
        _FITC[fk] = (fit_B(A, c['S0'], c['t0']), fit_A(A, c['S0'], c['t0'], c['sA']))
    fB, fA = _FITC[fk]
    if fB is None or fA is None or fB[2] > 0.04:
        funnel['fit failed / rms > 4c'] += 1
        return None
    d = {}
    for nm, (cc, s) in (('A', (fA[0], c['sA'])), ('B', (fB[0], fB[1]))):
        d[nm] = sg * (Pd(cc * c['S1'] / c['S0'], r0['K'], c['t1'], s) - Pd(cc, r0['K'], c['t0'], s))
    # held-out level error of each fit on THIS target at k-1 (leave-one-out): model price - actual mid, wing token
    loo = {'A': sg * (Pd(fA[0], r0['K'], c['t0'], c['sA']) - m0), 'B': sg * (Pd(fB[0], r0['K'], c['t0'], fB[1]) - m0)}
    dmid = sg * (m1 - m0)
    ks = sorted(a[0] for a in A)
    funnel['eligible wing target'] += 1
    return dict(k=c['k'], ev=c['ev'], id=rid, und=c['und'], ser=c['L1']['series'], z=c['z'], sg=sg, tok='YES' if sg > 0 else 'NO', K=r0['K'], m0=m0, m1=m1, dmid=dmid,
                dPA=d['A'], dPB=d['B'], EA=dmid - d['A'], EB=dmid - d['B'], looA=loo['A'], looB=loo['B'], sB=fB[1], sA=c['sA'],
                sp0=r0['ya'] - r0['yb'], sp1=r1['ya'] - r1['yb'], th=(c['close'] - TS[c['k']]) / 3600.0, nanch=len(A),
                pos=('top' if r0['K'] >= ks[-2] else ('bottom' if r0['K'] <= ks[1] else 'interior')), r1=r1, r0=r0)


def targets(k, ev, funnel, tape_S=None, spread_cap=None):
    """Wing targets of one ladder-event at decision frame k, using ONLY frames k-1 and k (see excess)."""
    spread_cap = PRE['stat_spread'] if spread_cap is None else spread_cap
    c = ctx_of(k, ev, funnel, tape_S)
    if c is None:
        return []
    res = []
    for rid, r1 in c['L1']['rungs'].items():
        funnel['rungs seen at k'] += 1
        r0 = c['L0']['rungs'].get(rid)
        if not two(r1) or not two(r0):
            funnel['not two-sided at k-1 and k'] += 1
            continue
        m1 = mid(r1)
        if not (PRE['wing_lo'] <= m1 <= PRE['wing_hi'] or 1 - PRE['wing_hi'] <= m1 <= 1 - PRE['wing_lo']):
            continue
        funnel['wing (mid 2-12c / 88-98c) and two-sided'] += 1
        x = excess(c, rid, 1.0 if m1 < 0.5 else -1.0, funnel, spread_cap)
        if x is not None:
            res.append(x)
    return res


def boot_ci(vals_by_cluster, fn=np.mean, n=None, lo=5, hi=95):
    """percentile cluster bootstrap: resample clusters (events) with replacement; vals_by_cluster = {cluster: np.array(values)}."""
    n = n or PRE['n_boot']
    keys = sorted(vals_by_cluster)
    if len(keys) < 3:
        return None
    rs = np.random.RandomState(SEED)
    arrs = [np.asarray(vals_by_cluster[c], dtype=float) for c in keys]
    ms = []
    for _ in range(n):
        idx = rs.randint(0, len(keys), len(keys))
        ms.append(fn(np.concatenate([arrs[i] for i in idx])))
    return float(np.percentile(ms, lo)), float(np.percentile(ms, hi))


def fmt_ci(ci, scale=100.0):
    return 'n/a (<3 clusters)' if ci is None else '[%+.2f, %+.2f]' % (scale * ci[0], scale * ci[1])


# ================================================================================================================
if __name__ == '__main__':
    out('OVERREACT-808 tail-rung overshoot study. frames=%d, %s .. %s. Output of overreact-tail-2026-12-22.py' % (NF, iso(TS[0]), iso(TS[-1])))
    out('')
    out('=' * 118)
    out('PRE-REGISTRATION (constants of the one rule R1, fixed before any outcome code existed)')
    out('=' * 118)
    out(__doc__.split('STAGES')[0].strip().split('\n')[0])
    out('Universe: threshold ("greater") ladders of', ', '.join(PRE['series']), '(daily and weekly); perps KXGOLDPERP KXSILVERPERP KXWTIFUTURE KXBRENTFUTURE KXCOPPERPERP KXHHGASFUTURE.')
    out('Trigger at decision frame k: perp open at k-1 and k, frame gap <= 35 min, ladder >= 2.0 h from its close, '
        '|z_k| >= %.1f with z_k = ln(S_k/S_{k-1}) / (sigma_A * sqrt(dt)), S = perp ref/cs at the snapshot, sigma_A = trailing 7-day trading-hour realised vol of hourly candles complete at ts_k.' % PRE['trigger_z'])
    out('Wing rung: token mid in [2c,12c] at k (YES mid in [.02,.12] -> YES is the wing token, [.88,.98] -> NO is), two-sided with spread <= 2c at k-1 and k (stat half: <= 3c).')
    out('Model-implied change (two vols): leave-one-out anchors at k-1 = other two-sided rungs of the same ladder with mid in [.02,.98], spread <= 3c, >= 5 of them, target strike strictly between anchor strikes.')
    out('   vol A = sigma_A (realised) with the centre c_A fitted to the anchors (price space);  vol B = the ladder-implied (c_B, sigma_B) fitted to the same anchors (price space, rms <= 4c).')
    out('   dP_X = P(c_X*S_k/S_{k-1}, K, t_k, sigma_X) - P(c_X, K, t_{k-1}, sigma_X)  (lognormal digital, zero drift, calendar time to close; the ladder-vs-perp basis is absorbed in c).')
    out('   E_X = (actual change of the wing-token mid k-1 -> k) - dP_X, in the wing token.  Overshoot = E_X has the sign of dP_X (the wing moved MORE than the model, in the model direction).')
    out('R1: trade when, at BOTH vols, E_X has the sign of dP_X and min(|E_A|,|E_B|) >= %.1fc; E_A and E_B same sign; entry side shows >= %d lots.' % (100 * PRE['theta'], PRE['min_lots']))
    out('    Fade: E > 0 (wing token too rich) -> buy the OTHER token at its ask; E < 0 -> buy the wing token at its ask. Order size C = %d. Exit: the same token at the frame-(k+1) BID (taker). '
        'Fee = ceil(0.07*C*P*(1-P) to the cent)/C per leg (exact). One position per ladder-frame = equal-weight mean over its qualifying rungs; lockout 1 frame per ladder.' % PRE['C'])
    out('    Cluster = ladder event (event id); 90%% percentile bootstrap over events, %d resamples, seed %d. Maker-entry variant: post-only at the token best bid (join) / bid+1 tick (inside, if spread >= 2c), '
        'from ts_k+%.0f s, filled only by recorded prints under engine/broker.py rules (50%% of a print, at-level prints consume the displayed queue first), maker fee 0 (series fee flag), exit as R1.' % (PRE['n_boot'], SEED, PRE['post_delay_s']))
    out('')

    # fee check against the engine's own function (read-only import)
    bad = 0
    for p100 in range(1, 100):
        for C in (1, 10, 25, 100):
            p = p100 / 100.0
            if abs(KF.kalshi_fee(p, C, 1.0) / C - fee_ct(p, C)) > 1e-12:
                bad += 1
    out('FEE CHECK: local fee_ct equals engine.fees.kalshi_fee on all 99 prices x C in (1,10,25,100): mismatches = %d' % bad)
    out('Taker fee per contract (cents) at C=25 / C=100 / C=1: p=0.03 %.3f/%.3f/%.1f   p=0.05 %.3f/%.3f/%.1f   p=0.10 %.3f/%.3f/%.1f   p=0.50 %.3f/%.3f/%.1f   p=0.95 %.3f/%.3f/%.1f' % tuple(
        100 * fee_ct(p, C) for p in (0.03, 0.05, 0.10, 0.50, 0.95) for C in (25, 100, 1)))
    out('')

    # ------------------------------------------------------------------------------------------------------------
    out('=' * 118)
    out('STAGE 1  CENSUS (frames <= k only; no exit quote, no next frame, no print is read)')
    out('=' * 118)
    out('frames %d; spacing median %.1f min; first %s last %s; frames per UTC date: %s' % (
        NF, np.median(np.diff(TS)) / 60.0, iso(TS[0]), iso(TS[-1]),
        dict(collections.Counter(iso(t)[:5] for t in TS))))
    out('perp "open" flag share over frames: ' + ', '.join('%s %.0f%%' % (u, 100 * np.mean([1 if S_of(k, u) is not None else 0 for k in range(NF)])) for u in PERP))
    out('sigma_A (annualised, trailing 7-day trading-hour) at the last frame: ' + ', '.join('%s %.1f%%' % (u, 100 * sigma_A(u, NF - 1)) for u in PERP))
    # calibration of z
    zs = collections.defaultdict(list)
    TRIG = []
    for k in range(1, NF):
        for und in PERP:
            mz = move_z(k, und)
            if mz is None:
                continue
            zs[und].append(mz[0])
            if abs(mz[0]) >= PRE['trigger_z']:
                TRIG.append((k, und, mz[0]))
    out('z calibration (frame returns / (sigma_A sqrt(dt)); 1.0 = hourly-candle vol matches the 30-min frame): ' + ', '.join(
        '%s n=%d sd %.2f' % (u, len(v), float(np.std(v))) for u, v in zs.items()))
    out('   so a candle-scale |z| >= 1.5 is about |z|/sd = %.1f true frame sd (median sd of z %.2f): the trigger is stricter than 1.5 frame sd, as pre-registered.' % (
        PRE['trigger_z'] / float(np.median([np.std(v) for v in zs.values()])), float(np.median([np.std(v) for v in zs.values()]))))
    out('underlying-frames with |z| >= %.1f: %d  (%s)' % (PRE['trigger_z'], len(TRIG), ', '.join('%s %d' % (u, sum(1 for t in TRIG if t[1] == u)) for u in PERP)))
    out('   by UTC date: %s' % dict(collections.Counter(iso(TS[t[0]])[:5] for t in TRIG)))

    # eligible wing targets: ALL frames (any z) for the statistical half, and the triggered subset
    funnel = collections.Counter()
    ALL = []
    for k in range(1, NF):
        for ev in FR[k]:
            ALL += targets(k, ev, funnel)
    out('')
    out('Funnel over ALL frames and ladders (wing targets for the statistical half; counts of rungs):')
    for kname, v in funnel.items():
        out('   %-46s %7d' % (kname, v))
    trig_set = {(t[0], t[1]) for t in TRIG}
    TR = [x for x in ALL if abs(x['z']) >= PRE['trigger_z']]
    out('')
    out('Eligible wing targets: %d rung-frames in %d ladder-frames, %d events; with |z| >= %.1f: %d rung-frames, %d ladder-frames, %d events' % (
        len(ALL), len({(x['k'], x['ev']) for x in ALL}), len({x['ev'] for x in ALL}), PRE['trigger_z'], len(TR),
        len({(x['k'], x['ev']) for x in TR}), len({x['ev'] for x in TR})))
    out('   by series (eligible rung-frames / events): ' + ', '.join('%s %d/%d' % (s, sum(1 for x in ALL if x['ser'] == s), len({x['ev'] for x in ALL if x['ser'] == s})) for s in PRE['series']))
    out('   by UTC date of k: %s' % dict(collections.Counter(iso(TS[x['k']])[:5] for x in ALL)))
    # leave-one-out held-out error of the level, by series and position
    out('')
    out('Leave-one-out held-out LEVEL error of each fitted fair on the wing target at k-1 (|model - mid|, cents; 100 x). Anchors exclude the target; only between-anchors targets are scored.')
    for lab, sel in (('all', ALL),) + tuple((s, [x for x in ALL if x['ser'] == s]) for s in PRE['series']) + tuple((p, [x for x in ALL if x['pos'] == p]) for p in ('bottom', 'interior', 'top')):
        if not sel:
            continue
        a = np.array([abs(x['looA']) for x in sel]) * 100
        b = np.array([abs(x['looB']) for x in sel]) * 100
        out('   %-10s n=%5d  MAE model A (sigma_A, c fitted) %5.2fc  bias %+5.2f   model B (ladder c,sigma) %5.2fc  bias %+5.2f   median wing mid %.1fc' % (
            lab, len(sel), a.mean(), 100 * np.mean([x['looA'] for x in sel]), b.mean(), 100 * np.mean([x['looB'] for x in sel]), 100 * np.median([min(x['m0'], 1 - x['m0']) for x in sel])))
    out('   (the level error of B, ~1c, is the resolution of the fitted fair: LESSONS says treat an edge above about twice the held-out error as a bug;'
        ' E is a CHANGE, in which a level error largely cancels, but it also bounds what E can mean.)')
    out('Realised vs ladder-implied vol on the eligible rung-frames: median sigma_A %.1f%%, median sigma_B %.1f%%, median ratio B/A %.2f' % (
        100 * np.median([x['sA'] for x in ALL]), 100 * np.median([x['sB'] for x in ALL]), np.median([x['sB'] / x['sA'] for x in ALL])))
    out('')
    out('Size of the signal at the triggered ladder-frames (|z| >= %.1f; all numbers use frames k-1, k only):' % PRE['trigger_z'])
    for nm in ('dmid', 'dPA', 'dPB', 'EA', 'EB'):
        a = np.array([x[nm] for x in TR]) * 100
        out('   %-5s (cents, wing token) mean %+6.2f  median %+6.2f  p10 %+6.2f  p90 %+6.2f  sd %5.2f' % (nm, a.mean(), np.median(a), np.percentile(a, 10), np.percentile(a, 90), a.std()))
    out('   share of triggered rung-frames where E has the sign of the model move (overshoot): A %.0f%%  B %.0f%%  both %.0f%%' % (
        100 * np.mean([x['EA'] * x['dPA'] > 0 for x in TR]), 100 * np.mean([x['EB'] * x['dPB'] > 0 for x in TR]),
        100 * np.mean([(x['EA'] * x['dPA'] > 0) and (x['EB'] * x['dPB'] > 0) for x in TR])))


    def sig_R1(x, theta, both=True):
        ok = x['EA'] * x['dPA'] > 0 and x['EB'] * x['dPB'] > 0 and x['EA'] * x['EB'] > 0 and min(abs(x['EA']), abs(x['EB'])) >= theta - 1e-12
        return ok

    out('Pre-registered signal count (R1 without the size and spread<=2c filters, no exit needed): theta -> rung-frames / ladder-frames / events')
    for th in (0.01, 0.015, 0.02, 0.03):
        s_ = [x for x in TR if sig_R1(x, th)]
        out('   theta %.1fc%s: %3d / %3d / %2d' % (100 * th, ' (R1)' if abs(th - PRE['theta']) < 1e-9 else '     ', len(s_), len({(x['k'], x['ev']) for x in s_}), len({x['ev'] for x in s_})))
    out('   the break-even arithmetic that sets theta: crossing a 1c spread (ask in, bid out) 1.0c + two taker fees at ~0.36c each (C=25) = 1.7c; R1 rounds up to 2.0c.')

    # ============================================================================================================
    # STAGE 2 + 3 below were written after STAGE 1's output above was saved (md5 of the stage-1 text is in the idea file).
    # ============================================================================================================
    def wmean(v, w):
        v, w = np.asarray(v, float), np.asarray(w, float)
        return float((v * w).sum() / w.sum())

    def wslope0(x, y, w):
        x, y, w = np.asarray(x, float), np.asarray(y, float), np.asarray(w, float)
        d = (w * x * x).sum()
        return float((w * x * y).sum() / d) if d > 0 else float('nan')

    def boot_stat(rows, stat, n=None, lo=5, hi=95, seed_off=0):
        """cluster (event) bootstrap of a statistic of a list of row dicts. `stat` is either a function of the rows (slow path)
        or a tuple (contrib, combine): contrib(row) -> tuple of numbers, combine(sums) -> statistic (fast path, event sums resampled)."""
        n = n or PRE['n_boot']
        by = collections.defaultdict(list)
        for r in rows:
            by[r['ev']].append(r)
        keys = sorted(by)
        if len(keys) < 3:
            return None
        rs = np.random.RandomState(SEED + seed_off)
        vals = []
        if isinstance(stat, tuple):
            contrib, combine = stat
            M = np.array([np.sum([contrib(r) for r in by[kk]], axis=0) for kk in keys], dtype=float)
            for _ in range(n):
                idx = rs.randint(0, len(keys), len(keys))
                v = combine(M[idx].sum(axis=0))
                if v == v:
                    vals.append(v)
        else:
            for _ in range(n):
                idx = rs.randint(0, len(keys), len(keys))
                v = stat([r for i in idx for r in by[keys[i]]])
                if v == v:
                    vals.append(v)
        if len(vals) < n * 0.8:
            return None
        return float(np.percentile(vals, lo)), float(np.percentile(vals, hi))

    def WM(f):
        """weighted mean of f(row) with row weight w -> (point function, fast-bootstrap spec)"""
        return (lambda rows: wmean([f(r) for r in rows], [r['w'] for r in rows]),
                ((lambda r: (f(r) * r['w'], r['w'])), (lambda s_: s_[0] / s_[1] if s_[1] > 0 else float('nan'))))

    def SL(fx, fy):
        """weighted through-origin slope of fy on fx"""
        return (lambda rows: wslope0([fx(r) for r in rows], [fy(r) for r in rows], [r['w'] for r in rows]),
                ((lambda r: (fx(r) * fy(r) * r['w'], fx(r) ** 2 * r['w'])), (lambda s_: s_[0] / s_[1] if s_[1] > 0 else float('nan'))))

    # ---- next-frame outcomes for every eligible wing rung-frame -----------------------------------------------
    _ctx_cache = {}
    dummy = collections.Counter()

    def ctx_cached(k, ev):
        if (k, ev) not in _ctx_cache:
            _ctx_cache[(k, ev)] = ctx_of(k, ev, dummy) if k < NF else None
        return _ctx_cache[(k, ev)]

    def tok_mid(r, sg):
        return mid(r) if sg > 0 else 1.0 - mid(r)

    attr = collections.Counter()
    for x in ALL:
        k, ev, rid, sg = x['k'], x['ev'], x['id'], x['sg']
        for H in (1, 2):
            x['dm%d' % H] = None
            kk = k + H
            if kk >= NF or any(TS[j + 1] - TS[j] > PRE['max_gap_s'] for j in range(k, kk)):
                attr['H%d: no frame / gap' % H] += 1
                continue
            rr = FR[kk].get(ev, {}).get('rungs', {}).get(rid)
            if not two(rr) or rr['ya'] - rr['yb'] > PRE['stat_spread'] + 1e-9:
                attr['H%d: rung not two-sided <=3c at k+H' % H] += 1
                continue
            x['dm%d' % H] = sg * (mid(rr) - mid(x['r1']))
        x['En'] = None
        c1 = ctx_cached(k + 1, ev) if k + 1 < NF else None
        if c1 is not None:
            e1 = excess(c1, rid, sg, dummy, PRE['stat_spread'])
            if e1 is not None:
                x['En'] = e1
            else:
                attr['E_next: no usable fit/quote at k+1'] += 1
        else:
            attr['E_next: ladder-frame k+1 unusable (perp closed, gap, <2h)'] += 1
    # weights: each ladder-frame counts once
    cnt_lf = collections.Counter((x['k'], x['ev']) for x in ALL)
    for x in ALL:
        x['w'] = 1.0 / cnt_lf[(x['k'], x['ev'])]
        x['absz'] = abs(x['z'])

    out('')
    out('=' * 118)
    out('STAGE 2  STATISTICAL HALF: does the wing overshoot the model after a big perp move, and does the excess revert?')
    out('=' * 118)
    out('Attrition of next-frame outcomes (rung-frames of the %d eligible): %s' % (len(ALL), dict(attr)))
    out('Unit: wing rung-frame, weight 1/(rungs in its ladder-frame) so a ladder-frame counts once; cluster = ladder event; 90%% percentile bootstrap over events (%d resamples).' % PRE['n_boot'])
    BK = [('|z|<0.5 (placebo)', 0.0, 0.5), ('0.5<=|z|<1.0', 0.5, 1.0), ('1.0<=|z|<1.5', 1.0, 1.5), ('|z|>=1.5 (trigger)', 1.5, 99.0), ('|z|>=1.0 (all large)', 1.0, 99.0), ('all frames', 0.0, 99.0)]

    def sel(lo, hi, base=None):
        return [x for x in (ALL if base is None else base) if lo <= x['absz'] < hi]

    def ci_s(R_, spec, off=0, scale=100.0):
        c = boot_stat(R_, spec[1], seed_off=off)
        return fmt_ci(c, scale)

    def n_lf(R_):
        return len({(x['k'], x['ev']) for x in R_}), len({x['ev'] for x in R_})

    out('')
    out('S1. Overshoot: mean of E_X signed along the model move, O_X = E_X * sign(dP_X), in cents of the wing token (> 0: the wing moved MORE than the lognormal in the model direction). '
        'Also mean |model move| and the share of rungs with the overshoot sign.')
    out('   %-22s %6s %5s %4s | %9s %-22s %7s | %9s %-22s %7s | %7s %7s' % ('bucket', 'rungs', 'lf', 'ev', 'O_A mean', '90% CI (events)', 'share>0', 'O_B mean', '90% CI (events)', 'share>0', '|dP_A|', '|dP_B|'))
    for nm, lo, hi in BK:
        R_ = sel(lo, hi)
        if not R_:
            continue
        sA_ = WM(lambda x: x['EA'] * np.sign(x['dPA']))
        sB_ = WM(lambda x: x['EB'] * np.sign(x['dPB']))
        a_, b_ = n_lf(R_)
        out('   %-22s %6d %5d %4d | %+9.2f %-22s %6.0f%% | %+9.2f %-22s %6.0f%% | %7.2f %7.2f' % (
            nm, len(R_), a_, b_, 100 * sA_[0](R_), ci_s(R_, sA_, 0), 100 * WM(lambda x: float(x['EA'] * x['dPA'] > 0))[0](R_),
            100 * sB_[0](R_), ci_s(R_, sB_, 1), 100 * WM(lambda x: float(x['EB'] * x['dPB'] > 0))[0](R_),
            100 * WM(lambda x: abs(x['dPA']))[0](R_), 100 * WM(lambda x: abs(x['dPB']))[0](R_)))
    out('   Reading: O > 0 with an interval above 0 would be the claimed convexity overshoot at that vol; O near 0 means the lognormal change at that vol matches how the wings repriced.')

    out('')
    out('S1b. Pass-through: through-origin slope of the ACTUAL wing-token mid change on the model-implied change (1.00 = the wing moves exactly as the lognormal says; > 1 = overshoot, the claimed convexity; < 1 = under-reaction). 90% CI over events.')
    out('   %-22s %6s %4s | %9s %-18s | %9s %-18s' % ('bucket', 'rungs', 'ev', 'slope A', 'CI', 'slope B', 'CI'))
    for nm, lo, hi in BK:
        R_ = sel(lo, hi)
        if len(R_) < 10:
            continue
        pa, pb = SL(lambda x: x['dPA'], lambda x: x['dmid']), SL(lambda x: x['dPB'], lambda x: x['dmid'])
        out('   %-22s %6d %4d | %9.2f %-18s | %9.2f %-18s' % (nm, len(R_), n_lf(R_)[1], pa[0](R_), ci_s(R_, pa, 50, 1.0), pb[0](R_), ci_s(R_, pb, 51, 1.0)))
    out('')
    out('S2. Reversion of the excess in the NEXT frame (k -> k+1). y1 = next-frame excess E_X(k+1) (the model-adjusted change = what a perp-hedged fade would earn in mid terms); '
        'y2 = raw next-frame mid change of the wing token. Through-origin slope b of y on E_X(k): b = -1 full reversion, 0 none, > 0 continuation. 90% CI over events.')
    out('   %-22s %6s %4s | %8s %-18s | %8s %-18s | %8s %-18s | %8s %-18s' % ('bucket', 'rungs', 'ev', 'b(y1,A)', 'CI', 'b(y1,B)', 'CI', 'b(y2,A)', 'CI', 'b(y2,B)', 'CI'))
    for nm, lo, hi in BK:
        R_ = [x for x in sel(lo, hi) if x['En'] is not None and x['dm1'] is not None]
        if len(R_) < 10:
            out('   %-22s n=%d (too few)' % (nm, len(R_)))
            continue
        specs = [SL(lambda x: x['EA'], lambda x: x['En']['EA']), SL(lambda x: x['EB'], lambda x: x['En']['EB']),
                 SL(lambda x: x['EA'], lambda x: x['dm1']), SL(lambda x: x['EB'], lambda x: x['dm1'])]
        cells = ['%+8.2f %-18s' % (sp[0](R_), ci_s(R_, sp, 10 + i, 1.0)) for i, sp in enumerate(specs)]
        out('   %-22s %6d %4d | %s' % (nm, len(R_), n_lf(R_)[1], ' | '.join(cells)))
    out('   Placebo logic: the |z|<0.5 row is the mechanical give-back of 1c-tick mid noise and bid-ask bounce with no perp shock; a real overreaction must show a MORE negative b in the large-move rows.')
    for lab, key in (('A', 'EA'), ('B', 'EB')):
        both = [x for x in ALL if x['En'] is not None and (x['absz'] >= 1.0 or x['absz'] < 0.5)]

        def dstat(rows, key=key):
            b_ = [r for r in rows if r['absz'] >= 1.0]
            s_ = [r for r in rows if r['absz'] < 0.5]
            if len(b_) < 5 or len(s_) < 5:
                return float('nan')
            return (wslope0([r[key] for r in b_], [r['En'][key] for r in b_], [r['w'] for r in b_]) - wslope0([r[key] for r in s_], [r['En'][key] for r in s_], [r['w'] for r in s_]))
        d0 = dstat(both)
        by_ev = collections.defaultdict(list)
        for r in both:
            by_ev[r['ev']].append(r)
        ci = boot_stat(both, dstat, n=1500, seed_off=20 if lab == 'A' else 21)
        out('   difference b(y1; |z|>=1.0) - b(y1; |z|<0.5) at vol %s: %+.2f  90%% CI %s  (negative = large-move excess reverts more than noise does; 1,500 resamples)' % (lab, d0, ('[%+.2f, %+.2f]' % ci) if ci else 'n/a'))

    out('')
    out('S3. Given an overshoot (E_X has the sign of dP_X) of at least q: mean NEXT-frame move in the direction of fading it, cents of the wing token (> 0 = it reverted). y1 model-adjusted, y2 raw.')
    out('   %-22s %4s %-5s %6s %5s %4s | %9s %-18s | %9s %-18s' % ('bucket', 'q(c)', 'vols', 'rungs', 'lf', 'ev', 'rev y1', 'CI', 'rev y2', 'CI'))
    for nm, lo, hi in (BK[3], BK[4], BK[0]):
        for q in (0.01, 0.015, 0.02):
            for vol in ('A', 'B', 'A&B'):
                def ok(x, vol=vol, q=q):
                    a = x['EA'] * x['dPA'] > 0 and abs(x['EA']) >= q - 1e-12
                    b = x['EB'] * x['dPB'] > 0 and abs(x['EB']) >= q - 1e-12
                    return (a and b and x['EA'] * x['EB'] > 0) if vol == 'A&B' else (a if vol == 'A' else b)
                R_ = [x for x in sel(lo, hi) if ok(x) and x['En'] is not None and x['dm1'] is not None]
                if not R_:
                    out('   %-22s %4.1f %-5s %6d' % (nm, 100 * q, vol, 0))
                    continue
                key = 'EB' if vol == 'B' else 'EA'
                s1 = WM(lambda x, key=key: -np.sign(x[key]) * x['En'][key])
                s2 = WM(lambda x, key=key: -np.sign(x[key]) * x['dm1'])
                a_, b_ = n_lf(R_)
                out('   %-22s %4.1f %-5s %6d %5d %4d | %+9.2f %-18s | %+9.2f %-18s' % (nm, 100 * q, vol, len(R_), a_, b_, 100 * s1[0](R_), ci_s(R_, s1, 30), 100 * s2[0](R_), ci_s(R_, s2, 31)))
    out('   (cost floor for any taker fade: spread crossed in and out plus two fees; printed in S5. A reversion below it is not a trade.)')

    out('')
    out('S3b. The other sign: UNDER-reaction (E_X opposite to the model move, |E_X| >= q): mean NEXT-frame move in the direction of the model move (catch-up), cents of the wing token. '
        'A catch-up is a lag of stale wing quotes behind the perp (a lead-lag idea, not an overreaction fade); shown so the sign of the deviation is not hidden.')
    out('   %-22s %4s %-5s %6s %5s %4s | %9s %-18s | %9s %-18s' % ('bucket', 'q(c)', 'vols', 'rungs', 'lf', 'ev', 'catch y1', 'CI', 'catch y2', 'CI'))
    for nm, lo, hi in (BK[3], BK[4], BK[0]):
        for q in (0.01, 0.02):
            for vol in ('A', 'B'):
                key, dkey = ('EA', 'dPA') if vol == 'A' else ('EB', 'dPB')
                R_ = [x for x in sel(lo, hi) if x[key] * x[dkey] < 0 and abs(x[key]) >= q - 1e-12 and x['En'] is not None and x['dm1'] is not None]
                if not R_:
                    out('   %-22s %4.1f %-5s %6d' % (nm, 100 * q, vol, 0))
                    continue
                s1 = WM(lambda x, key=key, dkey=dkey: np.sign(x[dkey]) * x['En'][key])
                s2 = WM(lambda x, dkey=dkey: np.sign(x[dkey]) * x['dm1'])
                a_, b_ = n_lf(R_)
                out('   %-22s %4.1f %-5s %6d %5d %4d | %+9.2f %-18s | %+9.2f %-18s' % (nm, 100 * q, vol, len(R_), a_, b_, 100 * s1[0](R_), ci_s(R_, s1, 40), 100 * s2[0](R_), ci_s(R_, s2, 41)))

    # ---- timing robustness: S read from the 2-minute tape at ts + 48 s -----------------------------------------
    def tape_S(und, k):
        rows = TAPE[PERP[und]]
        xs = [r[0] for r in rows]
        q = SN[0]['perps']['P:' + PERP[und]]['cs']

        def at(ts):
            i = bisect.bisect_right(xs, ts) - 1
            if i < 0 or i + 1 >= len(rows) or xs[i + 1] - xs[i] > 300:
                return None
            f = (ts - xs[i]) / (xs[i + 1] - xs[i])
            return (rows[i][4] * (1 - f) + rows[i + 1][4] * f) / q
        a, b = at(TS[k - 1] + 48.0), at(TS[k] + 48.0)
        return None if a is None or b is None else (a, b)

    fnl = collections.Counter()
    ALLT = []
    for k in range(1, NF):
        for ev in FR[k]:
            ALLT += targets(k, ev, fnl, tape_S=tape_S)
    cT = collections.Counter((x['k'], x['ev']) for x in ALLT)
    for x in ALLT:
        x['w'] = 1.0 / cT[(x['k'], x['ev'])]
        x['absz'] = abs(x['z'])
    out('')
    out('S4. Timing robustness: S_{k-1}, S_k read from the 2-min perp tape at ts+48 s (the ladder is fetched over the ~96 s after the tick start; the tape starts %s, so only later frames; z is still the snapshot z). Same overshoot statistic as S1.' % iso(TAPE['KXGOLDPERP'][0][0]))
    out('   %-22s %6s %5s %4s | %9s %-22s | %9s %-22s' % ('bucket', 'rungs', 'lf', 'ev', 'O_A mean', '90% CI (events)', 'O_B mean', '90% CI (events)'))
    for nm, lo, hi in (BK[0], BK[3], BK[4], BK[5]):
        R_ = [x for x in ALLT if lo <= x['absz'] < hi]
        if not R_:
            continue
        sA_ = WM(lambda x: x['EA'] * np.sign(x['dPA']))
        sB_ = WM(lambda x: x['EB'] * np.sign(x['dPB']))
        a_, b_ = n_lf(R_)
        out('   %-22s %6d %5d %4d | %+9.2f %-22s | %+9.2f %-22s' % (nm, len(R_), a_, b_, 100 * sA_[0](R_), ci_s(R_, sA_, 0), 100 * sB_[0](R_), ci_s(R_, sB_, 1)))

    # ============================================================================================================
    out('')
    out('=' * 118)
    out('STAGE 3  TRADABLE HALF: the pre-registered rule R1, its maker-entry variant, then the unregistered grid')
    out('=' * 118)
    C = PRE['C']

    # ---- S5: the cost floor ----------------------------------------------------------------------------------
    CF = []
    for x in ALL:
        if x['sp0'] > 0.02 + 1e-9 or x['sp1'] > 0.02 + 1e-9 or x['dm1'] is None:
            continue
        rr = FR[x['k'] + 1][x['ev']]['rungs'][x['id']]
        sp2 = rr['ya'] - rr['yb']
        pw = min(x['m1'], 1 - x['m1'])
        CF.append((pw, x['sp1'], sp2, fee_ct(pw, C), fee_ct(1 - pw, C)))
    CF = np.array(CF)
    out('S5. Cost floor of a taker round trip on these wings (buy at the ask at k, sell at the bid at k+1, mid unchanged), cents per contract, C = %d, %d rung-frames with spread <= 2c at k-1,k and a two-sided <=3c rung at k+1:' % (C, len(CF)))
    out('   wing-token mid median %.1fc; spread at k mean %.2fc, at k+1 mean %.2fc -> crossing cost (sp_k + sp_k+1)/2 = %.2fc; fee on the wing token (at its price) %.2fc per leg, on the rich token (~%.0fc) %.2fc per leg'
        % (100 * np.median(CF[:, 0]), 100 * CF[:, 1].mean(), 100 * CF[:, 2].mean(), 100 * ((CF[:, 1] + CF[:, 2]) / 2).mean(), 100 * CF[:, 3].mean(), 100 * (1 - np.median(CF[:, 0])), 100 * CF[:, 4].mean()))
    COST_FLOOR = 100 * (((CF[:, 1] + CF[:, 2]) / 2) + 2 * CF[:, 3]).mean()
    out('   all-in round trip, mid unchanged: %.2fc (wing token) / %.2fc (rich token) = %.0f%% of the median wing price. The reversion that pays has to be this large.' % (
        100 * (((CF[:, 1] + CF[:, 2]) / 2) + 2 * CF[:, 3]).mean(), 100 * (((CF[:, 1] + CF[:, 2]) / 2) + 2 * CF[:, 4]).mean(), 100 * (((CF[:, 1] + CF[:, 2]) / 2) + 2 * CF[:, 3]).mean() / np.median(CF[:, 0])))
    out('   Pre-registration arithmetic assumed 1.7c (1.0c spread + 2 x 0.36c fee); the measured floor is above it, so R1\'s theta = 2.0c sat BELOW the true break-even (it would have been over-generous to the rule).')
    out('   fee share of that cost: %.0f%% (the fee is cheap, as the premise says; the 1c tick and the spread are the cost)' % (100 * (2 * CF[:, 3]).mean() / (((CF[:, 1] + CF[:, 2]) / 2) + 2 * CF[:, 3]).mean()))

    # ---- prints for the maker variant -------------------------------------------------------------------------
    PRI = collections.defaultdict(set)
    for p in sorted(glob.glob(ROOT + 'data/episodes/*/steps.jsonl.gz')):
        with gzip.open(p, 'rt') as fh:
            for line in fh:
                for t in json.loads(line)['trades']:
                    PRI['K:' + t['t']].add((float(t['ts']), float(t['yp']), float(t['n']), t['side']))
    PRS = {m: sorted(v) for m, v in PRI.items()}

    def sig_dir(x, vols, theta):
        a = x['EA'] * x['dPA'] > 0 and abs(x['EA']) >= theta - 1e-12
        b = x['EB'] * x['dPB'] > 0 and abs(x['EB']) >= theta - 1e-12
        if vols == 'A&B':
            return (1 if x['EA'] > 0 else -1) if (a and b and x['EA'] * x['EB'] > 0) else 0
        if vols == 'A':
            return (1 if x['EA'] > 0 else -1) if a else 0
        return (1 if x['EB'] > 0 else -1) if b else 0

    def other(tok):
        return 'NO' if tok == 'YES' else 'YES'

    def build(zmin, zmax, theta, vols, H, mode='taker', spread_cap=0.02, min_lots=25, excl=None):
        """candidate rung trades -> (rows, exclusions). mode: taker | join | inside (maker entries)."""
        rows = []
        ex = excl if excl is not None else collections.Counter()
        for x in ALL:
            if not (zmin <= x['absz'] < zmax) or x['sp0'] > spread_cap + 1e-9 or x['sp1'] > spread_cap + 1e-9:
                continue
            d = sig_dir(x, vols, theta)
            if d == 0:
                continue
            k, ev, rid = x['k'], x['ev'], x['id']
            buy = other(x['tok']) if d > 0 else x['tok']
            bid, ask, bl, al = quotes(x['r1'], buy)
            kk = k + H
            if kk >= NF or any(TS[j + 1] - TS[j] > PRE['max_gap_s'] for j in range(k, kk)):
                ex['no frame k+H / gap'] += 1
                continue
            rr = FR[kk].get(ev, {}).get('rungs', {}).get(rid)
            if rr is None:
                ex['rung gone at k+H'] += 1
                continue
            xb, xa, _, _ = quotes(rr, buy)
            if xb is None:
                ex['no exit bid at k+H'] += 1
                continue
            mid0 = 0.5 * (bid + ask)
            mid1 = 0.5 * (xb + xa) if xa is not None else None
            row = dict(ev=ev, k=k, id=rid, buy=buy, d=d, EA=x['EA'], EB=x['EB'], z=x['z'], bid=bid, ask=ask, bl=bl, al=al, xb=xb, xa=xa, mid0=mid0, mid1=mid1)
            if mode == 'taker':
                if al < min_lots:
                    ex['entry ask < %d lots' % min_lots] += 1
                    continue
                row['entry'] = ask
                row['net'] = xb - ask - fee_ct(ask, C) - fee_ct(xb, C)
                row['qty'] = C
                row['gross'] = (mid1 - mid0) if mid1 is not None else None
            else:
                tick = 0.01
                if mode == 'join':
                    L, qa = bid, bl
                else:
                    if ask - bid < 2 * tick - 1e-9:
                        ex['inside: spread < 2 ticks'] += 1
                        continue
                    L, qa = bid + tick, 0.0
                got = 0.0
                npr = 0
                for (pts, yp, n_, sd) in PRS.get(rid, []):
                    if pts <= TS[k] + PRE['post_delay_s'] or pts > TS[kk]:
                        continue
                    px = yp if buy == 'YES' else 1.0 - yp
                    if sd != ('no' if buy == 'YES' else 'yes') or px > L + 1e-9:
                        continue
                    npr += 1
                    avail = PRE['maker_fraction'] * n_
                    if abs(px - L) < 1e-6:                      # at our level: the displayed queue is ahead of us
                        if qa >= avail:
                            qa -= avail
                            continue
                        avail -= qa
                        qa = 0.0
                    got += min(avail, C - got)
                    if got >= C:
                        break
                q = math.floor(min(C, got) + 1e-9)
                row['L'] = L
                row['hit_prints'] = npr
                if q < 1:
                    row['qty'] = 0
                    row['net'] = None
                else:
                    row['qty'] = q
                    row['entry'] = L
                    row['net'] = xb - L - fee_ct(xb, q)                   # maker fee 0 on these series
                    row['gross'] = (mid1 - L) if mid1 is not None else None
            rows.append(row)
        return rows, ex

    def lockout(rows, H):
        """one position per ladder at a time: drop a ladder-frame within H frames of the previous kept one on the same ladder."""
        by = collections.defaultdict(list)
        for r in rows:
            by[(r['ev'], r['k'])].append(r)
        kept, last = [], {}
        for (ev, k) in sorted(by):
            if ev in last and k <= last[ev] + H:
                continue
            last[ev] = k
            kept.append(((ev, k), by[(ev, k)]))
        return kept

    def summarize(name, rows, H, ex=None, mode='taker', show_ci=True):
        if mode != 'taker':
            att = lockout(rows, H)
            att_rows = [r for _, g in att for r in g]
            fl = [r for r in att_rows if r['qty'] and r['qty'] >= 1]
            ncl = len({r['ev'] for r in fl})
            if not fl:
                out('   %-58s attempts %3d rungs / %3d ladder-frames / %2d events; fills 0 (hit prints on %d attempts: %s)' % (
                    name, len(att_rows), len(att), len({r['ev'] for r in att_rows}), sum(1 for r in att_rows if r['hit_prints'] > 0), 'queue/size not met' if any(r['hit_prints'] for r in att_rows) else 'none'))
                return None
            w = np.array([r['qty'] for r in fl], float)
            net = np.array([r['net'] for r in fl])
            grs = np.array([r['gross'] if r['gross'] is not None else np.nan for r in fl])
            by = collections.defaultdict(list)
            for r in fl:
                by[r['ev']].append((r['net'] * r['qty'], r['qty']))
            ci = None
            if len(by) >= 3:
                keys = sorted(by)
                arr = [np.array(by[kk]) for kk in keys]
                rs = np.random.RandomState(SEED + 77)
                ms = []
                for _ in range(PRE['n_boot']):
                    idx = rs.randint(0, len(keys), len(keys))
                    sm = np.concatenate([arr[i] for i in idx]).sum(axis=0)
                    ms.append(sm[0] / sm[1])
                ci = (float(np.percentile(ms, 5)), float(np.percentile(ms, 95)))
            out('   %-58s attempts %3d rungs/%3d lf/%2d ev; FILLS %2d rungs, %4d contracts, %d events (fill rate %.0f%%); net %+6.2fc/ct, mid-to-mid vs limit %+6.2fc, 90%% CI %s' % (
                name, len(att_rows), len(att), len({r['ev'] for r in att_rows}), len(fl), int(w.sum()), ncl, 100 * len(fl) / len(att_rows),
                100 * (w * net).sum() / w.sum(), 100 * np.nansum(w * grs) / w[~np.isnan(grs)].sum() if (~np.isnan(grs)).any() else float('nan'), fmt_ci(ci)))
            return ((w * net).sum() / w.sum(), len(fl), ncl)
        kept = lockout(rows, H)
        if not kept:
            out('   %-58s n=0 ladder-frames' % name + ('   exclusions: %s' % dict(ex) if ex else ''))
            return None
        lf_net = [float(np.mean([r['net'] for r in g])) for _, g in kept]
        lf_gr = [float(np.mean([r['gross'] for r in g if r['gross'] is not None])) for _, g in kept if any(r['gross'] is not None for r in g)]
        byev = collections.defaultdict(list)
        for ((ev, k), g), v in zip(kept, lf_net):
            byev[ev].append(v)
        ci = boot_ci({e: np.array(v) for e, v in byev.items()}) if show_ci else None
        nrung = sum(len(g) for _, g in kept)
        out('   %-58s n=%3d rungs/%3d ladder-frames/%2d events; mid-to-mid %+6.2fc, net %+6.2fc/ct, win %3.0f%%, 90%% CI %s%s' % (
            name, nrung, len(kept), len(byev), 100 * np.mean(lf_gr) if lf_gr else float('nan'), 100 * np.mean(lf_net), 100 * np.mean([v > 0 for v in lf_net]), fmt_ci(ci),
            ('   exclusions %s' % dict(ex)) if ex else ''))
        return (float(np.mean(lf_net)), len(kept), len(byev))

    out('')
    out('S6. THE PRE-REGISTERED RULE R1 (taker; |z| >= %.1f, both vols overshoot with min|E| >= %.1fc, spread <= 2c, entry ask >= %d lots, hold 1 frame, exit at the next-frame bid, C = %d):' % (PRE['trigger_z'], 100 * PRE['theta'], PRE['min_lots'], C))
    ex = collections.Counter()
    r1rows, ex = build(PRE['trigger_z'], 99.0, PRE['theta'], 'A&B', 1, 'taker', excl=ex)
    R1 = summarize('R1 taker', r1rows, 1, ex)
    out('   Every R1 candidate (before lockout), in full:')
    for r in sorted(r1rows, key=lambda r: (r['k'], r['ev'], r['id'])):
        out('     %s %-26s %-18s buy %-3s  E_A %+5.1fc E_B %+5.1fc z %+5.2f  ask %.2f (%5.0f lots) -> exit bid %.2f   mid-to-mid %+5.1fc  net %+6.2fc' % (
            iso(TS[r['k']]), r['ev'][2:], r['id'].split('-')[-1], r['buy'], 100 * r['EA'], 100 * r['EB'], r['z'], r['ask'], r['al'], r['xb'],
            100 * r['gross'] if r['gross'] is not None else float('nan'), 100 * r['net']))
    out('   R1 fired %s ladder-frame(s) in %s event(s) in the whole recorded sample (3 UTC dates, ~2 trading days). With that n the rule is UNTESTED, not tested.' % (
        len(lockout(r1rows, 1)), len({r['ev'] for r in r1rows})))
    out('   R1 maker-entry variant (same signal and spread filter, no ask-size filter; fills only from recorded prints under the broker rules):')
    for md in ('join', 'inside'):
        mrows, _ = build(PRE['trigger_z'], 99.0, PRE['theta'], 'A&B', 1, md)
        summarize('R1 maker-entry (%s)' % md, mrows, 1, None, md)

    out('')
    out('S7. UNREGISTERED GRID (selected-cell warning: every cell is printed; none is a claim). taker, spread <= 2c, ask >= 25 lots, C = 25. rungs/ladder-frames/events after the 1-frame (or H-frame) ladder lockout.')
    out('   cells: |z| floor {1.0, 1.5} x theta {1.0, 1.5, 2.0}c x vols {A&B, A, B} x H {1, 2} = 36 taker cells, plus 18 placebo cells (|z| < 0.5, A&B, A, B x theta x H=1,2... printed below).')
    GRID = {}
    for H in (1, 2):
        for zmin in (1.0, 1.5):
            for vols in ('A&B', 'A', 'B'):
                for th in (0.01, 0.015, 0.02):
                    rows, ex_ = build(zmin, 99.0, th, vols, H, 'taker')
                    nm = 'z>=%.1f th %.1fc %-4s H=%d' % (zmin, 100 * th, vols, H)
                    GRID[nm] = summarize(nm, rows, H, None)
    out('   -- placebo: frames with NO big perp move (|z| < 0.5), same signal, same costs --')
    for H in (1, 2):
        for vols in ('A&B', 'A', 'B'):
            for th in (0.01, 0.015, 0.02):
                rows, ex_ = build(0.0, 0.5, th, vols, H, 'taker')
                summarize('PLACEBO |z|<0.5 th %.1fc %-4s H=%d' % (100 * th, vols, H), rows, H, None)
    out('   -- maker-entry variants of the |z| >= 1.0 cells, H = 1 --')
    for vols in ('A&B', 'A'):
        for th in (0.01, 0.02):
            for md in ('join', 'inside'):
                mrows, _ = build(1.0, 99.0, th, vols, 1, md)
                summarize('maker %-6s z>=1.0 th %.1fc %-4s H=1' % (md, 100 * th, vols), mrows, 1, None, md)
    out('   -- maker fill rate on ALL wing rung-frames with spread <= 2c (no signal), join at the best bid, 25 lots, window ts_k+120 s .. ts_k+1 --')
    allm = []
    for x in ALL:
        if x['sp0'] > 0.02 + 1e-9 or x['sp1'] > 0.02 + 1e-9 or x['dm1'] is None:
            continue
        for buy in ('YES', 'NO'):
            bid, ask, bl, al = quotes(x['r1'], buy)
            if bid is None or ask is None or min(x['m1'], 1 - x['m1']) < 0.02:
                continue
            L, qa, got = bid, bl, 0.0
            for (pts, yp, n_, sd) in PRS.get(x['id'], []):
                if pts <= TS[x['k']] + PRE['post_delay_s'] or pts > TS[x['k'] + 1]:
                    continue
                px = yp if buy == 'YES' else 1.0 - yp
                if sd != ('no' if buy == 'YES' else 'yes') or px > L + 1e-9:
                    continue
                av = PRE['maker_fraction'] * n_
                if abs(px - L) < 1e-6:
                    if qa >= av:
                        qa -= av
                        continue
                    av -= qa
                    qa = 0.0
                got += min(av, C - got)
            allm.append((1 if math.floor(min(C, got) + 1e-9) >= 1 else 0, bl))
    allm = np.array(allm)
    out('      quote-sides %d; filled (>= 1 contract) %d = %.1f%%; median displayed queue at our level %.0f lots (wing-rung bid sizes)' % (len(allm), allm[:, 0].sum(), 100 * allm[:, 0].mean(), np.median(allm[:, 1])))

    out('')
    out('S8. Power and verdict arithmetic.')
    base = build(1.0, 99.0, 0.01, 'A&B', 1, 'taker')[0]
    kept = lockout(base, 1)
    vals = np.array([float(np.mean([r['net'] for r in g])) for _, g in kept]) if kept else np.array([])
    if len(vals) > 3:
        sd = vals.std(ddof=1)
        out('   Loosest taker cell (|z|>=1.0, theta 1.0c, A&B, H=1): %d ladder-frames, mean net %+.2fc, sd of net per ladder-frame %.2fc. A 90%% interval of half-width 1.0c needs about n = (1.645 * sd / 1.0c)^2 = %.0f independent ladder-frames; '
            'a +1.0c mean net would need mid-to-mid reversion of about %.1fc (1.0c + the measured cost floor of %.2fc).' % (len(vals), 100 * vals.mean(), 100 * sd, (1.645 * sd / 0.01) ** 2, 1.0 + COST_FLOOR, COST_FLOOR))
    best = max(((v[0], nm) for nm, v in GRID.items() if v is not None and v[1] >= 3), default=None)
    out('   Best taker grid cell with >= 3 ladder-frames: %s (net %+.2fc/ct). Cells with n >= 3 ladder-frames and a positive mean net: %d of %d.' % (
        best[1] if best else 'n/a', 100 * best[0] if best else float('nan'), sum(1 for v in GRID.values() if v is not None and v[1] >= 3 and v[0] > 0), sum(1 for v in GRID.values() if v is not None and v[1] >= 3)))
    out('')
    out('END')
