"""P8 / OVERREACT-806 trigger census on EVERY frame now in data/snaps (independent re-derivation, stdlib only).

Read-only on data/. No network. Deterministic. Run:  python3 -I research/notes/p8-806-trigger-census-2026-12-22.py
It writes nothing; redirect stdout to p8-806-trigger-census-2026-12-22.out.txt.

THE FROZEN RULE (research/ideas/OVERREACT-806.md, 'Kill condition' paragraph), as implemented here (the most literal reading):
  ladder  = one Kalshi event of series KXGOLDD KXSILVERD KXWTI KXBRENTD KXCOPPERD KXNATGASD; rungs = active 'greater' markets
            with BOTH yes-bid and yes-ask present and ask > bid ('two-sided'); prices converted to INTEGER CENTS (the earlier
            scripts compared float differences such as 0.35-0.32 > 0.03, which wrongly rejects exact 3c spreads).
  anchors = two-sided rungs with mid 3..97c inclusive and spread <= 5c; needs >= 5 anchors.
  fit     = free-centre lognormal digital P(above K) = Phi((ln(c/K) - s^2 t/2)/(s sqrt t)), t = max(close-ts,60)/365.25d,
            least squares on (c, s), c in [0.9 S, 1.1 S], s in [0.03, 3.0], start (S, 0.3). NO rms cap (the earlier script dropped fits
            with rms > 4c; section 1 prints the max fit rms over every signal's two frames to show the cap is moot for the triggers).
  S       = perp ref / cs of the same snapshot (variant 'ref'); variant 'mid' uses (bid+ask)/2 / cs.   b = ln(c/S).
  d       = b_k - b_{k-1}, k-1 = the immediately preceding recorded frame, gap <= 2700 s, both ladders fitted.
  rung    = among rungs with mid 30..70c, spread <= 3c, yes-bid size >= 25: the one nearest 50c (ties: lower strike).
  overshoot = 100*|P(c_k;K) - P(c_k e^{-d};K)| at the frame-k fit sigma and t   (cents); trigger if >= 4.0.
  perp share = dS/dc with dS = ln(S_k/S_{k-1}), dc = ln(c_k/c_{k-1}) (signed): perp 'explains' the move if share >= 0.5; trigger needs
            share < 0.5 (perp moved less than half of the ladder-centre move, or against it). A share > 1 (perp moved MORE than the ladder,
            same direction) is 'explained' under this reading. dc == 0 -> undefined, counted, no trigger.
            THE ONE ALTERNATIVE READING (section 8) is the earlier script's classification: confirmed only if dS*d > 0 and |dS| >= 0.5|dc|
            (d = dc - dS), i.e. confirmed means share in [0.5, 1); share >= 1 or < 0.5 counts as unconfirmed (traded).
  other   = >= 2.0 h (7200 s) from close at frame k; perp open at k-1 and k; one open position per ladder: after an entry at frame
            index k the ladder is locked through frame index k+1 (the exit frame), next entry allowed at k+2 or later.
  trade   = side YES if d < 0 else NO; buy 25 lots at the frame-k ask (YES: ask; NO: 100 - yes bid), sell at the NEXT recorded frame's
            bid of the same market (YES: yes bid; NO: 100 - yes ask). No bid / market missing / not active next frame -> UNMARKED.
  fees    = ceil_to_cent(0.07 * 25 * p * (1-p)) dollars per FILL, at entry and at exit (integer arithmetic), /25 per contract.
"""
import gzip, glob, json, math, os, random, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
YEAR = 365.25 * 86400
SERIES = ('KXGOLDD', 'KXSILVERD', 'KXWTI', 'KXBRENTD', 'KXCOPPERD', 'KXNATGASD')
PERP = {'GOLD': 'KXGOLDPERP', 'SILVER': 'KXSILVERPERP', 'WTI': 'KXWTIFUTURE', 'BRENT': 'KXBRENTFUTURE',
        'COPPER': 'KXCOPPERPERP', 'NG': 'KXHHGASFUTURE'}
LOTS = 25
GAP_MAX = 2700.0
MIN_TTC = 7200.0
OVER_MIN_C = 4.0
SHARE_MAX = 0.5
UMIN, UMAX = math.log(0.9), math.log(1.1)
SMIN, SMAX = 0.03, 3.0
BOOT_SEED, BOOT_N = 20261222, 10000
CUT_FILE = 'data/snaps/2026-12-21/2350.json.gz'      # last frame the earlier note (12-21 23:50Z) used


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime('%m-%d %H:%MZ')


def udate(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime('%Y-%m-%d')


def ncdf(z):
    return 0.5 * math.erfc(-z / math.sqrt(2.0))


def npdf(z):
    return math.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)


def pab(c, K, t, s):
    return ncdf((math.log(c / K) - 0.5 * s * s * t) / (s * math.sqrt(t)))


def fee_cents(pc):
    """ceil-to-cent fee in cents for one fill of LOTS contracts at price pc cents: ceil(0.07*LOTS*p*(1-p) dollars)."""
    num = 7 * LOTS * pc * (100 - pc)            # = fee in cents * 10000
    return -((-num) // 10000)


def cents(x):
    c = int(round(x * 100))
    assert abs(x * 100 - c) < 1e-6, x
    return c


# ------------------------------------------------------------------ the fit (stdlib Levenberg-Marquardt, box by projection)
def fit_ladder(anch, S, t, s0=0.3):
    """anch = [(K, P)]; returns dict(u, s, rms, iters, bound) or None if it did not converge. b = u = ln(c/S)."""
    sq = math.sqrt(t)
    L = [math.log(S / K) for K, _ in anch]
    P = [p for _, p in anch]
    n = len(P)

    def resid(u, s):
        return [ncdf((l + u - 0.5 * s * s * t) / (s * sq)) - p for l, p in zip(L, P)]

    u, s = 0.0, s0
    r = resid(u, s)
    f = sum(x * x for x in r)
    lam = 1e-3
    for it in range(1, 5001):
        a11 = a12 = a22 = g1 = g2 = 0.0
        for l, ri in zip(L, r):
            z = (l + u - 0.5 * s * s * t) / (s * sq)
            ph = npdf(z)
            ju = ph / (s * sq)
            js = ph * (-(l + u) / (s * s * sq) - 0.5 * sq)
            a11 += ju * ju; a12 += ju * js; a22 += js * js
            g1 += ju * ri; g2 += js * ri
        improved = False
        while lam < 1e15:
            m11 = a11 + lam * (a11 + 1e-12)
            m22 = a22 + lam * (a22 + 1e-12)
            det = m11 * m22 - a12 * a12
            if det <= 0:
                lam *= 4.0
                continue
            du = (-g1 * m22 + g2 * a12) / det
            ds = (-g2 * m11 + g1 * a12) / det
            du = max(-0.02, min(0.02, du))                # step limit: the surface is a steep probit, a free LM step can jump to a flat corner
            ds = max(-0.1 * s, min(0.1 * s, ds))
            u2 = min(UMAX, max(UMIN, u + du))
            s2 = min(SMAX, max(SMIN, s + ds))
            r2 = resid(u2, s2)
            f2 = sum(x * x for x in r2)
            if f2 < f:
                small = (f - f2) <= 1e-13 * f + 1e-20
                u, s, r, f = u2, s2, r2, f2
                lam = max(lam / 3.0, 1e-12)
                improved = True
                if small:
                    return dict(u=u, s=s, rms=math.sqrt(f / n), iters=it, bound=_bound(u, s))
                break
            lam *= 4.0
        if not improved:                       # no descent direction at any damping: a (projected) stationary point
            return dict(u=u, s=s, rms=math.sqrt(f / n), iters=it, bound=_bound(u, s))
    return None                                # iteration cap: not converged


def _bound(u, s):
    b = []
    if u <= UMIN + 1e-9: b.append('c@0.9S')
    if u >= UMAX - 1e-9: b.append('c@1.1S')
    if s <= SMIN + 1e-9: b.append('s@min')
    if s >= SMAX - 1e-9: b.append('s@max')
    return ','.join(b)


# ------------------------------------------------------------------ data
def load_frames():
    fs = sorted(glob.glob(os.path.join(ROOT, 'data', 'snaps', '*', '*.json.gz')))
    out = []
    for f in fs:
        s = json.load(gzip.open(f))
        out.append((s['ts'], f, s))
    out.sort(key=lambda x: x[0])
    return out


def build(frames):
    """per frame: ladders {event: dict(series, und, close, rungs[(K,ybc,yac,ybs,yas,id)])}, by_id raw market, perps."""
    F = []
    for ts, f, s in frames:
        lad = {}
        by_id = {m['id']: m for m in s['markets']}
        for m in s['markets']:
            if m['series'] not in SERIES or not m.get('strike') or m['strike']['type'] != 'greater': continue
            if m.get('status') != 'active' or m.get('yb') is None or m.get('ya') is None: continue
            yb, ya = cents(m['yb']), cents(m['ya'])
            if ya <= yb: continue
            e = lad.setdefault(m['event'], dict(series=m['series'], und=m['und'], close=set(), rungs=[]))
            e['close'].add(m['close'])
            e['rungs'].append((m['strike']['floor'], yb, ya, m.get('ybs') or 0.0, m.get('yas') or 0.0, m['id']))
        for e in lad.values():
            e['rungs'].sort()
            e['close'] = min(e['close'])
        F.append(dict(ts=ts, file=f, lad=lad, by_id=by_id, perps=s.get('perps') or {}))
    return F


def perp_S(fr, und, variant):
    """(S or None, open flag). ref variant: ref/cs; mid variant: (bid+ask)/2/cs."""
    q = fr['perps'].get('P:' + PERP[und])
    if not q: return None, False
    op = bool(q.get('open'))
    cs = q.get('cs')
    if not cs: return None, op
    if variant == 'ref':
        v = q.get('ref')
    else:
        b, a = q.get('bid'), q.get('ask')
        v = (b + a) / 2.0 if (b and a) else None
    if not v or v <= 0: return None, op
    return v / cs, op


def fit_frames(F, variant):
    """(event, k) -> record with fit status. status: 'noanch' (<5 anchors), 'noS', 'nofit' (no convergence), 'ok'."""
    R = {}
    for k, fr in enumerate(F):
        for ev, e in fr['lad'].items():
            S, op = perp_S(fr, e['und'], variant)
            anch = [(K, (yb + ya) / 200.0) for K, yb, ya, *_ in e['rungs'] if 6 <= yb + ya <= 194 and ya - yb <= 5]
            rec = dict(ev=ev, k=k, ts=fr['ts'], series=e['series'], und=e['und'], close=e['close'], S=S, open=op,
                       nanch=len(anch), status=None, fit=None)
            if len(anch) < 5:
                rec['status'] = 'noanch'
            elif S is None:
                rec['status'] = 'noS'
            else:
                t = max(e['close'] - fr['ts'], 60.0) / YEAR
                ft = fit_ladder(anch, S, t)
                if ft is None:
                    rec['status'] = 'nofit'
                else:
                    rec['status'] = 'ok'; rec['fit'] = ft; rec['t'] = t
                    rec['c'] = S * math.exp(ft['u'])
            R[(ev, k)] = rec
    return R


# ------------------------------------------------------------------ census
GATES = ['G0 ladder-frame (>=1 two-sided greater rung)',
         'G1 >= 5 anchors (mid 3-97c, spread <= 5c)',
         'G2 perp S available and fit converged',
         'G3 prev recorded frame, gap <= 2700 s, also fitted -> d defined',
         'G4 >= 2.0 h to close',
         'G5 perp open at k-1 and k',
         'G6 ATM rung (mid 30-70c, spread <= 3c, bid size >= 25)',
         'G7 overshoot >= 4.0c',
         'G8 perp share < 0.5 (unconfirmed) -> SIGNAL',
         'G9 no open position on the ladder -> ENTRY']


def pick_atm(rungs):
    best = None
    for K, yb, ya, ybs, yas, rid in rungs:
        s2 = yb + ya
        if not (60 <= s2 <= 140) or ya - yb > 3 or ybs < 25: continue
        key = (abs(s2 - 100), K)
        if best is None or key < best[0]: best = (key, (K, yb, ya, ybs, yas, rid))
    return best[1] if best else None


def outcome(F, k, rung, side):
    """realised outcome at the NEXT recorded frame for a position opened at frame k on `rung`."""
    K, yb0, ya0, ybs0, yas0, rid = rung
    entry = ya0 if side == 'YES' else 100 - yb0
    o = dict(entry=entry, ask_size=(yas0 if side == 'YES' else ybs0), mid0=(yb0 + ya0) / 2.0, status=None)
    if k + 1 >= len(F):
        o['status'] = 'pending'; return o
    nf = F[k + 1]
    o['gap'] = nf['ts'] - F[k]['ts']
    m = nf['by_id'].get(rid)
    if m is None: o['status'] = 'unmarked: market absent next frame'; return o
    if m.get('status') != 'active': o['status'] = 'unmarked: not active next frame'; return o
    yb1 = cents(m['yb']) if m.get('yb') is not None else None
    ya1 = cents(m['ya']) if m.get('ya') is not None else None
    o['yb1'], o['ya1'] = yb1, ya1
    if yb1 is not None and ya1 is not None:
        mid1 = (yb1 + ya1) / 2.0
        o['rev'] = (mid1 - o['mid0']) if side == 'YES' else (o['mid0'] - mid1)
    bid = yb1 if side == 'YES' else (100 - ya1 if ya1 is not None else None)
    if bid is None or bid <= 0:
        o['status'] = 'unmarked: no bid next frame'; return o
    o['exit'] = bid
    o['net'] = bid - entry - (fee_cents(entry) + fee_cents(bid)) / float(LOTS)
    o['fees'] = (fee_cents(entry) + fee_cents(bid)) / float(LOTS)
    o['status'] = 'marked'
    return o


def census(F, R, share_rule='literal'):
    """returns dict(stage counts, fail table, signals(list), trig(list), skipped(list))."""
    def fit_ok(rec):
        return rec is not None and rec['status'] == 'ok'
    stage_n = {s: Counter() for s in range(len(GATES))}
    stage_ev = {s: defaultdict(set) for s in range(len(GATES))}
    dcnt = Counter()
    cand = []                                             # reached G7+ (overshoot computed)
    for (ev, k), rec in sorted(R.items(), key=lambda x: (x[0][1], x[0][0])):
        ser = rec['series']
        def reach(s):
            stage_n[s][ser] += 1; stage_ev[s][ser].add(ev)
        reach(0)
        if rec['nanch'] < 5: continue
        reach(1)
        if not fit_ok(rec): continue
        reach(2)
        prev = R.get((ev, k - 1)) if k >= 1 else None
        if not fit_ok(prev) or rec['ts'] - prev['ts'] > GAP_MAX: continue
        reach(3)
        if rec['close'] - rec['ts'] < MIN_TTC: continue
        reach(4)
        if not (rec['open'] and prev['open']): continue
        reach(5)
        rung = pick_atm(F[k]['lad'][ev]['rungs'])
        if rung is None: continue
        reach(6)
        b1, b0 = rec['fit']['u'], prev['fit']['u']
        d = b1 - b0
        K = rung[0]
        t, sg, c = rec['t'], rec['fit']['s'], rec['c']
        over = 100.0 * abs(pab(c, K, t, sg) - pab(c * math.exp(-d), K, t, sg))
        if over < OVER_MIN_C: continue
        reach(7)
        dS = math.log(rec['S'] / prev['S'])
        dc = math.log(c / prev['c'])
        if dc == 0.0:
            dcnt['dc==0 (share undefined)'] += 1; continue
        share = dS / dc
        side = 'YES' if d < 0 else 'NO'
        row = dict(ev=ev, k=k, ts=rec['ts'], series=ser, und=rec['und'], side=side, rung=rung, K=K, over=over, share=share,
                   d=d, dS=dS, dc=dc, ttc_h=(rec['close'] - rec['ts']) / 3600.0, sigma=sg, rms=rec['fit']['rms'],
                   rms_prev=prev['fit']['rms'],
                   confirmed=((share >= SHARE_MAX) if share_rule == 'literal' else (dS * d > 0 and abs(dS) >= SHARE_MAX * abs(dc))))
        cand.append(row)
        if row['confirmed']: continue
        reach(8)
    # lockout per ladder on the unconfirmed signals; and, separately, counterfactual lockout among the confirmed (skipped) ones
    def lock(rows):
        out, last = [], {}
        for r in sorted(rows, key=lambda r: (r['ev'], r['k'])):
            if r['ev'] in last and r['k'] <= last[r['ev']] + 1: continue
            last[r['ev']] = r['k']; out.append(r)
        return out
    sig = [r for r in cand if not r['confirmed']]
    trig = lock(sig)
    for r in trig:
        stage_n[9][r['series']] += 1; stage_ev[9][r['series']].add(r['ev'])
    skipped = [r for r in cand if r['confirmed']]
    skipped_nonoverlap = lock(skipped)
    for r in cand:
        r['out'] = outcome(F, r['k'], r['rung'], r['side'])
    return dict(stage_n=stage_n, stage_ev=stage_ev, sig=sig, trig=trig, skipped=skipped, skipped_nonoverlap=skipped_nonoverlap,
                dcnt=dcnt)


# ------------------------------------------------------------------ statistics
def mean(x): return sum(x) / len(x) if x else float('nan')


def boot(rows, key, seed=BOOT_SEED, B=BOOT_N):
    """ladder-clustered bootstrap of the pooled mean of key (cents): resample whole ladders with replacement."""
    cl = defaultdict(list)
    for r in rows:
        v = key(r)
        if v is not None: cl[r['ev']].append(v)
    keys = sorted(cl)
    if len(keys) < 2: return None, len(keys)
    rng = random.Random(seed)
    sums = [sum(cl[k]) for k in keys]; cnts = [len(cl[k]) for k in keys]
    m = len(keys); ms = []
    for _ in range(B):
        sm = ct = 0
        for _ in range(m):
            i = rng.randrange(m); sm += sums[i]; ct += cnts[i]
        ms.append(sm / ct)
    ms.sort()
    return (ms[int(0.05 * B)], ms[int(0.95 * B) - 1]), len(keys)


def summarize(name, rows, show_boot=True):
    marked = [r for r in rows if r['out']['status'] == 'marked']
    pend = [r for r in rows if r['out']['status'] == 'pending']
    unm = [r for r in rows if r['out']['status'].startswith('unmarked')]
    revs = [r['out']['rev'] for r in rows if 'rev' in r['out']]
    nets = [r['out']['net'] for r in marked]
    print('  %-34s triggers %3d | marked %3d unmarked %2d pending %d | ladders %2d | mid-to-mid (n=%d) %s | net/ct (n=%d) %s | win %s' % (
        name, len(rows), len(marked), len(unm), len(pend), len(set(r['ev'] for r in rows)),
        len(revs), ('%+.2fc' % mean(revs)) if revs else 'n/a', len(nets), ('%+.2fc' % mean(nets)) if nets else 'n/a',
        ('%d/%d' % (sum(1 for x in nets if x > 0), len(nets))) if nets else 'n/a'))
    if show_boot and nets:
        ci, ncl = boot(marked, lambda r: r['out']['net'])
        flag = '  ** NOT TESTABLE: %d ladder clusters < 12 **' % ncl if ncl < 12 else ''
        print('      ladder-clustered bootstrap 90%% (seed %d, B=%d) of net/ct: %s over %d clusters%s' % (
            BOOT_SEED, BOOT_N, ('[%+.2fc, %+.2fc]' % ci) if ci else 'n/a', ncl, flag))
    return marked, unm, pend


def trig_table(rows):
    print('  %-12s %-20s %-4s %6s %4s %7s %6s %9s %7s %6s | %-32s %5s %7s %7s' % (
        'frame ts', 'event', 'side', 'strike', 'ask', 'askSz', 'ovrsht', 'share', 'd%', 'ttc_h', 'next-frame exit', 'bid', 'mid2mid', 'net/ct'))
    for r in sorted(rows, key=lambda r: (r['ts'], r['ev'])):
        o = r['out']
        print('  %-12s %-20s %-4s %6g %3dc %7.2f %5.2fc %9.4f %+7.3f %6.1f | %-32s %5s %7s %7s%s' % (
            iso(r['ts']), r['ev'][2:], r['side'], r['K'], o['entry'], o['ask_size'], r['over'], r['share'], 100 * r['d'], r['ttc_h'],
            o['status'], ('%dc' % o['exit']) if 'exit' in o else '-', ('%+.1fc' % o['rev']) if 'rev' in o else '-',
            ('%+.2fc' % o['net']) if 'net' in o else '-', ('  [ask size < 25]' if o['ask_size'] < LOTS else '')))


def funnel_print(C, label):
    print('\n  %s -- cumulative ladder-FRAMES surviving each gate (ladders = distinct events with >= 1 surviving frame)' % label)
    cols = list(SERIES) + ['TOTAL']
    print('  %-52s' % 'gate' + ''.join('%14s' % c for c in cols))
    for s, g in enumerate(GATES):
        cells = []
        for c in cols:
            if c == 'TOTAL':
                n = sum(C['stage_n'][s].values()); e = len(set().union(*C['stage_ev'][s].values())) if C['stage_ev'][s] else 0
            else:
                n = C['stage_n'][s][c]; e = len(C['stage_ev'][s].get(c, ()))
            cells.append('%14s' % ('%d (%d)' % (n, e)))
        print('  %-52s' % g + ''.join(cells))
    print('  (cell = ladder-frames (ladders); G8 row = unconfirmed under the reading in use.) Skipped perp-confirmed signals (passed G7, classed confirmed under the reading in use): %d frames, %d ladders. dc==0: %s' % (
        len(C['skipped']), len(set(r['ev'] for r in C['skipped'])), dict(C['dcnt']) or 0))


def fit_fail_print(R, label):
    print('\n  %s -- fit outcomes per ladder-frame (series x status)' % label)
    cols = list(SERIES) + ['TOTAL']
    rows = {}
    for rec in R.values():
        ser = rec['series']
        c = rows.setdefault(ser, Counter())
        c['ladder-frames'] += 1
        c['status ' + rec['status']] += 1
        if rec['status'] == 'ok':
            if rec['fit']['bound']: c['converged at a box bound'] += 1
            if rec['fit']['rms'] > 0.04: c['fit rms > 4c (earlier script drops)'] += 1
        if rec['status'] == 'ok' and not rec['open']: c['ok but perp closed'] += 1
    keys = ['ladder-frames', 'status noanch', 'status noS', 'status nofit', 'status ok', 'converged at a box bound',
            'fit rms > 4c (earlier script drops)', 'ok but perp closed']
    print('  %-30s' % 'count' + ''.join('%12s' % c for c in cols))
    for kx in keys:
        vals = [rows.get(c, Counter())[kx] for c in SERIES]
        print('  %-30s' % kx + ''.join('%12d' % v for v in vals) + '%12d' % sum(vals))
    allrms = sorted(rec['fit']['rms'] for rec in R.values() if rec['status'] == 'ok')
    print('  fit rms (cents) over converged fits: n=%d  median %.2f  p90 %.2f  max %.2f' % (
        len(allrms), 100 * allrms[len(allrms) // 2], 100 * allrms[int(0.9 * (len(allrms) - 1))], 100 * allrms[-1]))
    print('  fit failure = status nofit (no convergence): %d; no fit attempted: %d (<5 anchors) + %d (no S)' % (
        sum(r['status'] == 'nofit' for r in R.values()), sum(r['status'] == 'noanch' for r in R.values()),
        sum(r['status'] == 'noS' for r in R.values())))


def cluster_print(trig):
    print('  triggers by ladder:')
    for ev, n in sorted(Counter(r['ev'] for r in trig).items()):
        print('    %-24s %d' % (ev[2:], n))
    print('  triggers by UTC date:')
    for d, n in sorted(Counter(udate(r['ts']) for r in trig).items()):
        print('    %s %d' % (d, n))
    print('  triggers by series:')
    for d, n in sorted(Counter(r['series'] for r in trig).items()):
        print('    %-10s %d' % (d, n))
    print('  triggers by (UTC date, underlying): %s' % sorted(Counter((udate(r['ts']), r['und']) for r in trig).items()))
    print('  distinct ladders: %d   distinct UTC dates: %d   distinct underlyings: %d' % (
        len(set(r['ev'] for r in trig)), len(set(udate(r['ts']) for r in trig)), len(set(r['und'] for r in trig))))


# ------------------------------------------------------------------ main
def main():
    frames = load_frames()
    F = build(frames)
    ts_list = [fr['ts'] for fr in F]
    cut_ts = None
    for fr in F:
        if fr['file'].endswith(CUT_FILE.replace('data/snaps/', '')): cut_ts = fr['ts']
    print('P8 / OVERREACT-806 TRIGGER CENSUS  (read-only, stdlib, deterministic)')
    print('=' * 100)
    print('frames: %d  first %s  last %s  (UTC)' % (len(F), iso(ts_list[0]), iso(ts_list[-1])))
    gaps = Counter(int(round((b - a) / 60.0)) for a, b in zip(ts_list, ts_list[1:]))
    print('frame gaps (min -> count): %s ; gaps > 2700 s: %s' % (sorted(gaps.items()), [(iso(a), iso(b), round((b - a) / 60.0, 1)) for a, b in zip(ts_list, ts_list[1:]) if b - a > GAP_MAX]))
    print('earlier-note cutoff frame %s ts %s = frame index %d; frames after it: %d' % (CUT_FILE, iso(cut_ts), ts_list.index(cut_ts), sum(1 for t in ts_list if t > cut_ts)))
    ladders = defaultdict(set)
    for fr in F:
        for ev, e in fr['lad'].items(): ladders[e['series']].add(ev)
    print('ladders seen: %d  %s' % (sum(len(v) for v in ladders.values()), {k: sorted(x[2:] for x in v) for k, v in sorted(ladders.items())}))
    # data integrity: snapshot perp ref vs 2-min tape row at round(ts); snapshot open flag vs 30-min bar flag
    try:
        tape = json.load(open(os.path.join(ROOT, 'data/meta/perp_tape.json')))
        bars = json.load(open(os.path.join(ROOT, 'data/meta/perp_bars.json')))
        eq = ne = miss = 0
        oe = on = om = 0
        for fr in F:
            for und, tk in PERP.items():
                q = fr['perps'].get('P:' + tk)
                if not q: continue
                rows = tape.get(tk, [])
                hit = [r for r in rows if r[0] == round(fr['ts'])]
                if hit:
                    if abs(hit[0][4] - q['ref']) < 1e-9: eq += 1
                    else: ne += 1
                else: miss += 1
                slot = int(fr['ts'] // 1800) * 1800
                bh = [b for b in bars.get(tk, []) if b[0] == slot]
                if bh and len(bh[0]) > 4:
                    if bool(bh[0][4]) == bool(q.get('open')): oe += 1
                    else: on += 1
                else: om += 1
        print('integrity: snapshot perp ref == tape ref at same ts: %d equal, %d differ, %d frames outside the 24 h tape; snapshot open flag vs 30-min bar flag: %d agree, %d disagree, %d no bar' % (eq, ne, miss, oe, on, om))
    except Exception as ex:                                  # integrity block is advisory
        print('integrity block skipped:', type(ex).__name__, ex)
    # raw float-vs-integer spread pitfall in the earlier scripts
    nf = 0; ntot = 0
    for fr in F:
        for m in fr['by_id'].values():
            if m['series'] in SERIES and m.get('yb') is not None and m.get('ya') is not None:
                ntot += 1
                if cents(m['ya']) - cents(m['yb']) == 3 and (m['ya'] - m['yb']) > 0.03: nf += 1
    print('rung-frames with an exact 3c spread that the earlier float test `ya-yb <= 0.03` rejects: %d of %d two-sided series rows' % (nf, ntot))

    # ---------------- fits
    R_ref = fit_frames(F, 'ref')
    R_mid = fit_frames(F, 'mid')
    print('\n' + '=' * 100)
    print('(1) FIT OUTCOMES AND FUNNEL')
    print('=' * 100)
    fit_fail_print(R_ref, 'variant ref (S = perp ref/cs)')
    C = census(F, R_ref)
    funnel_print(C, 'PRIMARY reading, S = ref')
    allc = C['sig'] + C['skipped']
    print('  fit rms at frames k and k-1 over all %d frames that passed G7 (signals + skipped): max %.2fc ; frames with rms > 4c at k or k-1: %d (an rms <= 4c cap would remove none of them)' % (
        len(allc), 100 * max(max(r['rms'], r['rms_prev']) for r in allc), sum(1 for r in allc if max(r['rms'], r['rms_prev']) > 0.04)))
    # ---------------- triggers
    print('\n' + '=' * 100)
    print('(2) TRIGGERS (ENTRIES) AND THE NEXT-FRAME OUTCOME  -- primary reading, S = ref, 25 lots, taker both ways')
    print('=' * 100)
    trig = C['trig']
    trig_table(trig)
    print()
    marked, unm, pend = summarize('ALL triggers', trig)
    print('  unmarked triggers (no bid etc.): %d %s' % (len(unm), [(iso(r['ts']), r['ev'][2:], r['out']['status']) for r in unm]))
    print('  triggers whose displayed ask size < %d lots (entry would be a partial fill; census assumes the full %d fill at the ask): %d of %d' % (
        LOTS, LOTS, sum(1 for r in trig if r['out']['ask_size'] < LOTS), len(trig)))
    print('  triggers with next-frame gap > 2700 s (held longer than one slow tick): %d' % sum(1 for r in trig if r['out'].get('gap', 0) > GAP_MAX))
    print('  signals blocked by the one-open-position lockout: %d of %d unconfirmed signals' % (len(C['sig']) - len(trig), len(C['sig'])))
    print('  mean fees per contract (entry + exit, 25-lot ceil): %s' % ('%.2fc' % mean([r['out']['fees'] for r in marked]) if marked else 'n/a'))
    print('  mean entry spread %.2fc; mean overshoot %.2fc; overshoot > 12c (input-error flag in the idea file): %d' % (
        mean([r['rung'][2] - r['rung'][1] for r in trig]) if trig else float('nan'), mean([r['over'] for r in trig]) if trig else float('nan'),
        sum(1 for r in trig if r['over'] > 12.0)))
    by_side = Counter(r['side'] for r in trig)
    print('  by side: %s ; by series: %s' % (dict(by_side), dict(Counter(r['series'] for r in trig))))
    print('  (also logged: unconfirmed SIGNALS before the lockout = %d, i.e. consecutive-frame repeats on one ladder are dropped)' % len(C['sig']))

    # ---------------- skipped
    print('\n' + '=' * 100)
    print('(3) SKIPPED PERP-CONFIRMED TRIGGERS (passed every gate incl. overshoot >= 4c, but perp share >= 0.5) -- kill condition 2 counterfactual')
    print('=' * 100)
    trig_table(C['skipped'])
    print()
    summarize('ALL skipped frames (every logged one)', C['skipped'])
    summarize('skipped, one per ladder (own lockout)', C['skipped_nonoverlap'])
    sk_rev = [r['out']['rev'] for r in C['skipped'] if 'rev' in r['out']]
    ci, ncl = boot([r for r in C['skipped'] if 'rev' in r['out']], lambda r: r['out']['rev'])
    print('  mean MID reversion of every skipped frame: %s (n=%d, ladders %d); bootstrap 90%% %s ; kill-2 threshold is >= +1.00c' % (
        ('%+.2fc' % mean(sk_rev)) if sk_rev else 'n/a', len(sk_rev), ncl, ('[%+.2fc, %+.2fc]' % ci) if ci else 'n/a'))
    sk_rev2 = [r['out']['rev'] for r in C['skipped_nonoverlap'] if 'rev' in r['out']]
    print('  mean MID reversion, one per ladder: %s (n=%d)' % (('%+.2fc' % mean(sk_rev2)) if sk_rev2 else 'n/a', len(sk_rev2)))
    print('  skipped frames that sit inside a real position\'s lockout window (would not even be logged by a bot with that position open): %d' % sum(
        1 for r in C['skipped'] if any(t['ev'] == r['ev'] and t['k'] + 1 >= r['k'] >= t['k'] for t in trig)))

    print('\n  perp-share bins over ALL %d frames that passed G7 (overlapping frames, no lockout, 25 lots, next-frame outcome; descriptive, bins chosen BEFORE looking):' % len(C['sig'] + C['skipped']))
    allc = C['sig'] + C['skipped']
    for name, lo, hi in (('share < 0 (perp moved against the ladder)', -1e18, 0.0), ('0 <= share < 0.5', 0.0, 0.5), ('0.5 <= share < 1 (perp explains half to all)', 0.5, 1.0), ('share >= 1 (perp moved MORE than the ladder, same way)', 1.0, 1e18)):
        sub = [r for r in allc if lo <= r['share'] < hi]
        rv = [r['out']['rev'] for r in sub if 'rev' in r['out']]; nt = [r['out']['net'] for r in sub if 'net' in r['out']]
        print('    %-58s n=%2d ladders=%2d  mid-to-mid %s (n=%d)  net/ct %s (n=%d)' % (name, len(sub), len(set(r['ev'] for r in sub)),
              ('%+.2fc' % mean(rv)) if rv else 'n/a', len(rv), ('%+.2fc' % mean(nt)) if nt else 'n/a', len(nt)))

    # ---------------- clusters
    print('\n' + '=' * 100)
    print('(4) CLUSTERS AND LADDER-CLUSTERED BOOTSTRAP')
    print('=' * 100)
    cluster_print(trig)
    if marked:
        for name, key in (('net per contract', lambda r: r['out']['net']), ('mid-to-mid reversion', lambda r: r['out'].get('rev'))):
            rr = marked if name.startswith('net') else [r for r in trig if 'rev' in r['out']]
            ci, ncl = boot(rr, key)
            vals = [key(r) for r in rr if key(r) is not None]
            print('  %-22s mean %+.3fc  n=%d  90%% cluster bootstrap (seed %d, B=%d, resample ladders) %s over %d ladder clusters%s' % (
                name, mean(vals), len(vals), BOOT_SEED, BOOT_N, ('[%+.2fc, %+.2fc]' % ci) if ci else 'n/a', ncl,
                '   ** NOT TESTABLE: n clusters < 12 **' if ncl < 12 else ''))
        # leave-one-ladder-out
        evs = sorted(set(r['ev'] for r in marked))
        print('  leave-one-ladder-out mean net/ct:')
        for e in evs:
            rest = [r['out']['net'] for r in marked if r['ev'] != e]
            print('    drop %-22s -> %s (n=%d)' % (e[2:], ('%+.2fc' % mean(rest)) if rest else 'n/a', len(rest)))
    print('  kill-1 progress: entries needed 40 over >= 5 UTC days and >= 12 ladders; here %d marked/%d entries, %d UTC dates, %d ladders' % (
        len(marked), len(trig), len(set(udate(r['ts']) for r in trig)), len(set(r['ev'] for r in trig))))

    # ---------------- OOS split
    print('\n' + '=' * 100)
    print('(5) OUT-OF-SAMPLE SPLIT at the earlier note\'s last frame (%s)' % iso(cut_ts))
    print('=' * 100)
    pre = [r for r in trig if r['ts'] <= cut_ts]; post = [r for r in trig if r['ts'] > cut_ts]
    skpre = [r for r in C['skipped'] if r['ts'] <= cut_ts]; skpost = [r for r in C['skipped'] if r['ts'] > cut_ts]
    summarize('triggers on frames <= cutoff', pre, show_boot=True)
    summarize('triggers on frames > cutoff (12-22)', post, show_boot=True)
    summarize('skipped confirmed <= cutoff', skpre, show_boot=False)
    summarize('skipped confirmed > cutoff', skpost, show_boot=False)
    nfr_post = sum(1 for t in ts_list if t > cut_ts)
    ev_post = len(set(ev for (ev, k) in R_ref if F[k]['ts'] > cut_ts))
    print('  frames after cutoff: %d; ladder-frames after cutoff reaching G5 (d defined, >= 2 h, perp open): %d' % (
        nfr_post, sum(1 for (ev, k), rec in R_ref.items() if rec['ts'] > cut_ts and rec['status'] == 'ok' and rec['close'] - rec['ts'] >= MIN_TTC and rec['open']
                      and R_ref.get((ev, k - 1)) is not None and R_ref[(ev, k - 1)]['status'] == 'ok' and R_ref[(ev, k - 1)]['open'] and rec['ts'] - R_ref[(ev, k - 1)]['ts'] <= GAP_MAX)))
    print('  perp-open frames after cutoff per underlying: %s' % {u: sum(1 for fr in F if fr['ts'] > cut_ts and (fr['perps'].get('P:' + tk) or {}).get('open')) for u, tk in PERP.items()})

    # ---------------- second input
    print('\n' + '=' * 100)
    print('(6) SECOND INPUT (LESSONS rule 1): perp MID/cs instead of perp REF/cs as S -- whole pipeline repeated (refit, b, d, share, overshoot)')
    print('=' * 100)
    C2 = census(F, R_mid)
    fit_fail_print(R_mid, 'variant mid (S = (bid+ask)/2/cs)')
    funnel_print(C2, 'PRIMARY reading, S = perp MID')
    print()
    trig_table(C2['trig'])
    print()
    m1, u1, p1 = summarize('S = ref (primary)', trig)
    m2, u2, p2 = summarize('S = mid (second input)', C2['trig'])
    ka = set((r['ev'], r['k']) for r in trig); kb = set((r['ev'], r['k']) for r in C2['trig'])
    print('  trigger set: ref-only %d, mid-only %d, both %d' % (len(ka - kb), len(kb - ka), len(ka & kb)))
    for tag, s in (('ref-only', ka - kb), ('mid-only', kb - ka)):
        for (ev, k) in sorted(s, key=lambda x: (x[1], x[0])):
            src = trig if tag == 'ref-only' else C2['trig']
            r = [x for x in src if x['ev'] == ev and x['k'] == k][0]
            print('    %-8s %s %-20s %-4s over %.2fc share %.3f net %s' % (tag, iso(r['ts']), ev[2:], r['side'], r['over'], r['share'],
                  ('%+.2fc' % r['out']['net']) if 'net' in r['out'] else r['out']['status']))
    same = [(r['out']['net']) for r in trig if (r['ev'], r['k']) in kb and 'net' in r['out']]
    print('  net/ct on the common set: ref-run %s' % (('%+.3fc (n=%d)' % (mean(same), len(same))) if same else 'n/a'))
    n1 = [r['out']['net'] for r in m1]; n2 = [r['out']['net'] for r in m2]
    print('  SIGN: ref mean net %s ; mid mean net %s -> %s' % (('%+.3fc' % mean(n1)) if n1 else 'n/a', ('%+.3fc' % mean(n2)) if n2 else 'n/a',
          'same sign' if n1 and n2 and (mean(n1) > 0) == (mean(n2) > 0) else 'SIGN DIFFERS or n/a'))
    for lab, flt in (('all ladder-frames', lambda rec: True), ('perp OPEN ladder-frames', lambda rec: rec['open'])):
        ratio = sorted(R_ref[key]['S'] / R_mid[key]['S'] - 1.0 for key, rec in R_ref.items() if R_ref[key]['S'] and R_mid[key]['S'] and flt(rec))
        print('  ref/mid - 1, %s: n=%d median %+.5f%% min %+.4f%% max %+.4f%% (mean |.| %.4f%%)' % (
            lab, len(ratio), 100 * ratio[len(ratio) // 2], 100 * ratio[0], 100 * ratio[-1], 100 * mean([abs(x) for x in ratio])))
    near = [r for r in trig if abs(r['share'] - SHARE_MAX) < 0.05]
    print('  primary triggers within 0.05 of the 0.5 share threshold (fragile to the choice of S): %d %s' % (len(near), [(iso(r['ts']), r['ev'][2:], round(r['share'], 4)) for r in near]))

    # ---------------- engine depth
    print('\n' + '=' * 100)
    print('(7) FIRST POSSIBLE ENTRY AFTER A SEAT, GIVEN THE HISTORY THE ENGINE HOLDS')
    print('=' * 100)
    cfg = json.load(open(os.path.join(ROOT, 'config', 'fund.json')))
    H = cfg['tick']['history_ticks']; SL = cfg['tick']['slow_minutes']
    print('  config/fund.json tick.history_ticks = %d, slow_minutes = %d (engine/runner.py: last %d recorded snapshots with ts < now, plus the live frame appended)' % (H, SL, H))
    print('  => ctx.hist holds up to %d prior recorded frames + the live frame = %d frames (~%.1f h); the rule needs 2 frames (k-1, k).' % (H, H + 1, H * SL / 60.0))
    print('  => no warm-up: frame k-1 is the previous slow-tick snapshot, recorded whether or not the bot existed. engine/runner.py seats a bot BEFORE the strategy loop of the same tick,')
    print('     so the first slow tick that includes the bot in roster can already fire on its first on_tick (needs only the perp open at k-1 and k, S at k-1 from ctx.perp_hist (24 h tape) or from the fit).')
    print('  => earliest entry = the seat tick itself if that tick is a slow tick (fills stamped at tick start, ask read ~96 s later); otherwise the next slow tick, i.e. <= %d min after seating.' % SL)
    print('  caveats: (a) hist frames k-1 are the RECORDED (compacted) frames -- engine drops markets with vol24 == 0 -- while the live frame k is unfiltered; the census uses recorded frames for both.')
    print('           (b) hist frames carry markets only; S at k-1 and the perp open flag at k-1 must come from ctx.perp_hist (tape rows have no open flag; the 30-min bars do).')
    n_slow = len(F)
    print('  empirical rate in this archive (primary reading): %d entries over %d slow frames = %.3f per slow tick; per UTC date: %s' % (
        len(trig), n_slow, len(trig) / float(n_slow), sorted(Counter(udate(r['ts']) for r in trig).items())))
    print('  distinct frames with >= 1 entry: %d of %d (%.1f%%)' % (len(set(r['k'] for r in trig)), n_slow, 100.0 * len(set(r['k'] for r in trig)) / n_slow))

    # ---------------- alternative reading
    print('\n' + '=' * 100)
    print('(8) THE ONE ALTERNATIVE READING: the earlier script\'s perp classification (confirmed only if dS*d > 0 and |dS| >= 0.5|dc|, i.e. share in [0.5, 1)); everything else identical')
    print('=' * 100)
    CA = census(F, R_ref, share_rule='earlier')
    funnel_print(CA, 'ALTERNATIVE reading (earlier-script perp classification), S = ref')
    print()
    trig_table(CA['trig'])
    print()
    mA, uA, pA = summarize('alt: triggers', CA['trig'])
    summarize('alt: skipped confirmed', CA['skipped'], show_boot=False)
    summarize('alt: triggers on frames <= cutoff', [r for r in CA['trig'] if r['ts'] <= cut_ts])
    summarize('alt: triggers on frames > cutoff', [r for r in CA['trig'] if r['ts'] > cut_ts], show_boot=False)
    cluster_print(CA['trig'])
    print('  alt: mean MID reversion of the skipped (confirmed) frames: %s (n=%d)' % (('%+.2fc' % mean([r['out']['rev'] for r in CA['skipped'] if 'rev' in r['out']])) if any('rev' in r['out'] for r in CA['skipped']) else 'n/a', sum(1 for r in CA['skipped'] if 'rev' in r['out'])))
    alt_extra = [r for r in CA['sig'] if r['share'] >= 1.0]
    print('  alt-only signals are those with share >= 1 (perp moved MORE than the ladder, same direction; the ladder lagged the perp): %d of %d alt signals' % (len(alt_extra), len(CA['sig'])))
    ka = set((r['ev'], r['k']) for r in trig); kb = set((r['ev'], r['k']) for r in CA['trig'])
    print('  trigger set vs primary: primary-only %d, alt-only %d, both %d' % (len(ka - kb), len(kb - ka), len(ka & kb)))
    print('\nEND')


if __name__ == '__main__':
    main()
