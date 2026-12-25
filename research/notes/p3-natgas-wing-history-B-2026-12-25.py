"""p3-natgas-wing-history-B-2026-12-25: does buying NO on far KXNATGASD wings (and YES on far favourites) pay after fees, on Kalshi's own history?
Measurement only; no bot; no edge claimed.  stdlib only (plus the repo's engine.panel / engine.fees, read-only), deterministic, no network.
Run from the repo root:  python3 -I research/notes/p3-natgas-wing-history-B-2026-12-25.py
Everything (event set, leads, wing/favourite cuts, fills, fee, statistics, bootstrap seed, headline cell, decision rule) is fixed in
p3-natgas-wing-history-B-2026-12-25.prereg.txt, written before any outcome was computed.
"""
import sys, math, random, collections, statistics as st, datetime
sys.path.insert(0, '.')
from engine import panel
from engine import fees as enginefees
Phi = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
UTC = datetime.timezone.utc
fmt = lambda ts: datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')
DATA = 'data'
LEADS = [24, 12, 6, 3, 1]
HEAD_LEAD, HEAD_CUT = 6, 'W1'
CANDLE_START = datetime.datetime(2026, 10, 21, tzinfo=UTC).timestamp()
WIN = 25 * 60
SPREAD_CAP, RMS_CAP, MID_LO, MID_HI = 0.10, 0.03, 0.03, 0.97
B = 10000
SEED = 20261225
CUTS = {  # name: (side, max yes-mid / min ask, distance in sd)
    'W1': dict(side='NO', mid_max=0.10, dist=1.5),
    'W2': dict(side='NO', mid_max=0.05, dist=2.0),
    'F1': dict(side='YES', ask_min=0.90, dist=1.5),
    'F2': dict(side='YES', ask_min=0.95, dist=2.0),
}
EPS = 1e-9

# ---------- Nelder-Mead normal fit (verbatim from p3-ladder-calibration-A-2026-12-25.py) ----------
def nm(f, x0, step, it=600):
    n = len(x0); S = [list(x0)] + [[x0[j] + (step[j] if j == i else 0) for j in range(n)] for i in range(n)]
    V = [f(s) for s in S]
    for _ in range(it):
        o = sorted(range(n + 1), key=lambda i: V[i]); S = [S[i] for i in o]; V = [V[i] for i in o]
        c = [sum(S[i][j] for i in range(n)) / n for j in range(n)]
        r = [c[j] + (c[j] - S[-1][j]) for j in range(n)]; fr = f(r)
        if fr < V[0]:
            e = [c[j] + 2 * (c[j] - S[-1][j]) for j in range(n)]; fe = f(e)
            S[-1], V[-1] = (e, fe) if fe < fr else (r, fr)
        elif fr < V[-2]: S[-1], V[-1] = r, fr
        else:
            k = [c[j] + 0.5 * (S[-1][j] - c[j]) for j in range(n)]; fk = f(k)
            if fk < V[-1]: S[-1], V[-1] = k, fk
            else:
                for i in range(1, n + 1):
                    S[i] = [S[0][j] + 0.5 * (S[i][j] - S[0][j]) for j in range(n)]; V[i] = f(S[i])
    i = min(range(n + 1), key=lambda i: V[i]); return S[i], V[i]
def fit(pts):
    pts = sorted(pts); K = [k for k, _ in pts]; P = [p for _, p in pts]
    mu0 = K[0]
    if P[0] >= 0.5 >= P[-1]:
        for i in range(len(K) - 1):
            if P[i] >= 0.5 >= P[i + 1]:
                mu0 = K[i] if P[i] == P[i + 1] else K[i] + (P[i] - 0.5) / (P[i] - P[i + 1]) * (K[i + 1] - K[i]); break
    elif P[0] < 0.5: mu0 = K[0]
    else: mu0 = K[-1]
    sd0 = max((K[-1] - K[0]) / 3, 1e-9); best = None
    for s0 in (sd0 * .3, sd0, sd0 * 3):
        f = lambda x: sum((1 - Phi((k - x[0]) / max(abs(x[1]), 1e-9)) - p) ** 2 for k, p in zip(K, P))
        x, v = nm(f, [mu0, s0], [sd0 * .2, sd0 * .2])
        if best is None or v < best[1]: best = (x, v)
    return best[0][0], abs(best[0][1]), math.sqrt(best[1] / len(K))


def fee_cents(P):
    """taker fee per contract in cents on a 100 lot: ceil_to_cent(0.07*1.0*100*P*(1-P)) / 100 * 100; asserted equal to engine/fees.py"""
    raw = 0.07 * 1.0 * 100 * max(0.0, P * (1.0 - P))
    f = math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0
    assert abs(f - enginefees.kalshi_fee(P, 100, 1.0)) < 1e-12, (P, f)
    return f  # dollars per 100 contracts == cents per contract

# ---------- load ----------
HM = panel.history_markets(DATA)
PR = panel.prints(DATA)
OC = panel.outcomes(DATA)
cov = panel.coverage(DATA)
print('p3-natgas-wing-history-B-2026-12-25  (python3 -I; stdlib + engine.panel/fees; read-only; no network)')
print('panel.coverage:', cov)
EVH = collections.defaultdict(list)       # history events: event -> [history_markets rows]
for mid, r in HM.items():
    if r['m'].get('series') == 'KXNATGASD': EVH[r['m']['event']].append(r)
EVC = {e: l[0]['m']['close'] for e, l in EVH.items()}
REC = {e: v for e, v in PR.items() if v.get('series') == 'KXNATGASD' and v.get('src') != 'history'}
for e, v in REC.items(): EVC[e] = v['close']
assert not (set(REC) & set(EVH)), 'event in both history and recorded'
# the event set E
E_all = sorted(EVC, key=lambda e: EVC[e])
E = [e for e in E_all if e in PR and EVC[e] >= CANDLE_START]
print('\nKXNATGASD events: %d in history (closes %s .. %s), %d recorded (%s)' % (
    len(EVH), fmt(min(EVC[e] for e in EVH)), fmt(max(EVC[e] for e in EVH)), len(REC), ', '.join(e[-9:] for e in sorted(REC))))
print('events with a print: %d of %d; events closing before 2026-10-21 (no candles exist for them): %d -> excluded, no quotes' % (
    sum(1 for e in E_all if e in PR), len(E_all), sum(1 for e in E_all if EVC[e] < CANDLE_START)))
print('EVENT SET E (print, close >= 2026-10-21): %d events = %d history + %d recorded' % (len(E), sum(1 for e in E if e in EVH), sum(1 for e in E if e in REC)))
closes = collections.Counter(datetime.datetime.fromtimestamp(EVC[e], UTC).strftime('%H:%MZ') for e in E)
print('close times in E:', dict(closes))

# ---------- quotes at each (event, lead) ----------
TARGET = {(e, L): EVC[e] - L * 3600 for e in E for L in LEADS}
want = collections.defaultdict(set)
for (e, L), t in TARGET.items():
    if e in EVH: want[float(t)].add(e)
HQ = collections.defaultdict(list)          # (event, ts) -> [market records]
for fr in panel.history_frames(DATA, start=min(want) if want else None, end=max(want) if want else None):
    es = want.get(fr['ts'])
    if not es: continue
    for m in fr['markets']:
        if m.get('series') == 'KXNATGASD' and m.get('event') in es: HQ[(m['event'], fr['ts'])].append(m)
RQ = {}
for e in E:
    if e in REC:
        RQ[e] = [fr for fr in panel.frames(DATA, start=EVC[e] - 24 * 3600 - WIN, end=EVC[e]) if fr.get('ok')]

def quotes(e, L):
    """list of dicts K, yb, ya, id, plus frame info; history: exact candle hour; recorded: latest frame <= target within 25 min"""
    t = TARGET[(e, L)]
    if e in EVH:
        ms = HQ.get((e, float(t)), []); info = ('candle', float(t), 0.0)
    else:
        cand = [fr for fr in RQ[e] if fr['ts'] <= t]
        if not cand or t - cand[-1]['ts'] > WIN: return None, None
        fr = cand[-1]; ms = [m for m in fr['markets'] if m.get('series') == 'KXNATGASD' and m.get('event') == e]
        info = ('recorded', fr['ts'], (t - fr['ts']) / 60.0)
    out = [dict(K=m['strike']['floor'], yb=m.get('yb'), ya=m.get('ya'), id=m['id']) for m in ms if (m.get('strike') or {}).get('floor') is not None]
    return out, info

def fitpts(qs, skip=None):
    return [(q['K'], (q['yb'] + q['ya']) / 2) for q in qs if q['yb'] is not None and q['ya'] is not None and q is not skip
            and q['ya'] - q['yb'] <= SPREAD_CAP + EPS and MID_LO < (q['yb'] + q['ya']) / 2 < MID_HI]
def dofit(pts):
    if len(pts) < 3: return None
    mu, sd, rms = fit(pts)
    return (mu, sd, rms) if rms <= RMS_CAP else None

# ---------- frame section (no outcomes) ----------
CELL = {}
print('\n' + '=' * 100 + '\nFRAME SECTION (quotes only, no outcomes)')
print('%-4s %6s %7s %9s %7s %12s | qualifying rungs (event-days with >=1): %s' % ('lead', 'E', 'frame', 'twosided', 'usable', 'n_fit_pts med', '  '.join('%s' % c for c in CUTS)))
for L in LEADS:
    nf = nt = nu = 0; npts = []; qd = collections.Counter(); qr = collections.Counter(); fl = collections.Counter(); notbuy = collections.Counter()
    for e in E:
        qs, info = quotes(e, L)
        c = dict(qs=qs, info=info, fit=None, status='no frame')
        if qs is not None:
            nf += 1
            two = [q for q in qs if q['yb'] is not None and q['ya'] is not None]
            c['two'] = two
            if two: nt += 1
            pts = fitpts(qs); c['pts'] = pts
            f = dofit(pts); c['fit'] = f
            c['status'] = 'usable' if f else ('two-sided rungs %d, fit points %d' % (len(two), len(pts)))
            if f:
                nu += 1; npts.append(len(pts))
                mu, sd, _ = f
                for name, cut in CUTS.items():
                    ok = []
                    for q in two:
                        mid = (q['yb'] + q['ya']) / 2; K = q['K']
                        if cut['side'] == 'NO':
                            if q['yb'] < 0.01 - EPS: 
                                if mid <= cut['mid_max'] + EPS and K >= mu + cut['dist'] * sd: notbuy[name] += 1
                                continue
                            if mid <= cut['mid_max'] + EPS and K >= mu + cut['dist'] * sd: ok.append(q)
                        else:
                            if q['ya'] >= 1.0 - EPS:
                                if q['ya'] >= cut['ask_min'] - EPS and K <= mu - cut['dist'] * sd: notbuy[name] += 1
                                continue
                            if q['ya'] >= cut['ask_min'] - EPS and K <= mu - cut['dist'] * sd: ok.append(q)
                    c[name] = ok
                    if ok: qd[name] += 1; qr[name] += len(ok)
        CELL[(e, L)] = c
    print('%-4d %6d %7d %9d %7d %12s | %s | rungs %s | not purchasable (bid 0 / ask 1.00): %s' % (
        L, len(E), nf, nt, nu, '%d' % st.median(npts) if npts else '-', ' '.join('%s:%d' % (c, qd[c]) for c in CUTS),
        ' '.join('%s:%d' % (c, qr[c]) for c in CUTS), dict(notbuy) or 'none'))

# ---------- cross-check: results vs prints (all KXNATGASD events, not only E) ----------
print('\n' + '=' * 100 + '\nCROSS-CHECK: every settlement result against the settlement print (YES iff print > strike)')
ids_by_event = collections.defaultdict(dict)
for mid, v in OC.items():
    if mid.startswith('K:KXNATGASD-') and '-T' in mid:
        ev, k = mid.rsplit('-T', 1); ids_by_event[ev][mid] = float(k)
for e, l in EVH.items():
    for r in l: ids_by_event[e].setdefault(r['id'], r['m']['strike']['floor'])
n_ev = n_r = 0; dis = []; ties = []; nores = []; nonbin = []; noprint = []; nores_ev = []; vdis = []; strikedis = []; outrange = []
for e in sorted(ids_by_event, key=lambda e: EVC.get(e, 0)):
    ids = ids_by_event[e]
    if e not in PR: noprint.append(e); continue
    v = PR[e]['v']; n_ev += 1
    for mid, K in ids.items():
        if mid in HM and abs(HM[mid]['m']['strike']['floor'] - K) > 1e-9: strikedis.append(mid)
        if mid in HM and HM[mid].get('v') is not None and abs(HM[mid]['v'] - v) > 1e-9: vdis.append((mid, HM[mid]['v'], v))
        if mid not in OC: nores.append(mid); continue
        res = OC[mid][0]; n_r += 1
        if res not in (0, 0.0, 1, 1.0): nonbin.append((mid, res)); continue
        if abs(v - K) < 1e-9: ties.append((mid, v, res))
        exp = 1.0 if v > K else 0.0
        if res != exp: dis.append((mid, v, K, res))
    if min(ids.values()) > v or max(ids.values()) < v: outrange.append((e, v, min(ids.values()), max(ids.values())))
for e in EVC:
    if e in PR and e not in ids_by_event: nores_ev.append(e)
print('events checked: %d (all KXNATGASD events with a print), rungs with a result checked: %d' % (n_ev, n_r))
print('DISAGREEMENTS (result != (print > strike)): %d' % len(dis)); [print('   ', d) for d in dis]
print('ties (print == strike): %d %s' % (len(ties), ties))
print('rungs with no result: %d %s' % (len(nores), nores[:5])); print('results that are not 0/1: %d %s' % (len(nonbin), nonbin[:5]))
print('events with results but NO print: %d %s' % (len(noprint), [(e, ) for e in noprint]))
print('events with a print but no rung results: %d %s' % (len(nores_ev), nores_ev))
print('history rungs whose own print field differs from panel.prints: %d %s' % (len(vdis), vdis[:3]))
print('history rungs whose strike field differs from the id: %d' % len(strikedis))
print('events whose print lies OUTSIDE the served strike range (history lists only the rungs the venue still serves): %d of %d' % (len(outrange), n_ev))
for o in outrange: print('    %s print %.3f served strikes %.3f .. %.3f  close %s' % (o[0][3:], o[1], o[2], o[3], fmt(EVC[o[0]])))
print('of E: %d events with print outside the served range' % sum(1 for o in outrange if o[0] in E))

# ---------- trades ----------
def build(L, name):
    cut = CUTS[name]; tr = []
    for e in E:
        c = CELL[(e, L)]
        if not c.get('fit'): continue
        mu, sd, _ = c['fit']
        for q in c.get(name, []):
            mid = (q['yb'] + q['ya']) / 2
            if q['id'] not in OC: continue
            res = OC[q['id']][0]
            if cut['side'] == 'NO':
                P = round(1.0 - q['yb'], 4); pay = 1.0 - res
            else:
                P = round(q['ya'], 4); pay = res
            fee = fee_cents(P)
            gross = 100.0 * (pay - P); net = gross - fee
            f2 = dofit(fitpts(c['qs'], skip=q))
            loo = None
            if f2:
                pn = Phi((q['K'] - f2[0]) / f2[1])
                pwin = pn if cut['side'] == 'NO' else 1.0 - pn
                loo = 100.0 * (pwin - P) - fee
            infit = any(abs(k - q['K']) < 1e-9 for k, _ in c['pts'])
            tr.append(dict(e=e, close=EVC[e], K=q['K'], mid=mid, P=P, fee=fee, net=net, gross=gross, loo=loo, res=res, lose=(pay == 0.0),
                           floor=(abs(q['yb'] - 0.01) < EPS if cut['side'] == 'NO' else abs(q['ya'] - 0.99) < EPS), infit=infit, z=(q['K'] - mu) / sd))
    return tr

def boot(vals):
    n = len(vals)
    if n < 2: return None, None
    rng = random.Random(SEED); m = []
    for _ in range(B): m.append(sum(rng.choices(vals, k=n)) / n)
    m.sort(); return m[int(math.floor(0.05 * B))], m[int(math.ceil(0.95 * B)) - 1]

def summ(vals):
    n = len(vals)
    if n == 0: return dict(n=0)
    mean = sum(vals) / n
    if n < 2: return dict(n=n, mean=mean, sd=None, t=None, lo=None, hi=None)
    sd = st.stdev(vals); t = mean / (sd / math.sqrt(n)) if sd > 1e-9 else None
    lo, hi = boot(vals); return dict(n=n, mean=mean, sd=sd, t=t, lo=lo, hi=hi)
def fs(s):
    if s['n'] == 0: return 'n=0'
    f = lambda x, d=2: '-' if x is None else ('%+.*f' % (d, x))
    return 'n=%d mean %s sd %s t %s  boot90 [%s, %s]' % (s['n'], f(s['mean']), f(s.get('sd')) .replace('+', ''), f(s.get('t')), f(s.get('lo')), f(s.get('hi')))

RESULT = {}
def report(L, name):
    tr = build(L, name); cut = CUTS[name]
    byday = collections.OrderedDict()
    for t in sorted(tr, key=lambda t: (t['close'], t['K'])): byday.setdefault(t['e'], []).append(t)
    days = list(byday)
    out = dict(tr=tr, days=days)
    hdr = '%s lead %2dh %s (%s)%s' % ('HEADLINE' if (L, name) == (HEAD_LEAD, HEAD_CUT) else 'cell', L, name,
          ('buy NO: yes-mid <= %.2f, K >= mu+%.1f sd' % (cut['mid_max'], cut['dist'])) if cut['side'] == 'NO' else ('buy YES: ask >= %.2f, K <= mu-%.1f sd' % (cut['ask_min'], cut['dist'])), '')
    print('\n' + '-' * 100 + '\n' + hdr)
    if not tr: print('  no qualifying rung-days'); RESULT[(L, name)] = out; return
    nrung = len(tr); nloss = sum(1 for t in tr if t['lose'])
    print('  event-days with a trade: %d of %d usable cells; rungs %d (median %d per day, max %d); rungs that LOST (NO hit / YES missed): %d; days with a loss: %d' % (
        len(days), sum(1 for e in E if CELL[(e, L)].get('fit')), nrung, st.median(len(v) for v in byday.values()), max(len(v) for v in byday.values()), nloss,
        sum(1 for v in byday.values() if any(t['lose'] for t in v))))
    print('  mean price paid %.4f, mean fee %.3fc, mean gross collect if win %.2fc, rungs at the 1c floor (collect at most 1c): %d (%.0f%%)' % (
        sum(t['P'] for t in tr) / nrung, sum(t['fee'] for t in tr) / nrung, sum(100 * (1 - t['P']) for t in tr) / nrung, sum(1 for t in tr if t['floor']),
        100.0 * sum(1 for t in tr if t['floor']) / nrung))
    esum = [sum(t['net'] for t in v) for v in byday.values()]; dmean = [sum(t['net'] for t in v) / len(v) for v in byday.values()]
    print('  REALISED net cents. event-sum (one contract per qualifying rung = one bet):   ' + fs(summ(esum)))
    print('  REALISED net cents. day-weighted per-contract edge (BAR statistic):           ' + fs(summ(dmean)))
    print('  REALISED net cents. rung-pooled per contract (reference): mean %+.2f over %d rungs; gross before fee %+.2f' % (
        sum(t['net'] for t in tr) / nrung, nrung, sum(t['gross'] for t in tr) / nrung))
    h = len(days) // 2
    ds = list(byday.values())
    print('  halves by date (event-sum mean): first %d days %s ; last %d days %s   [%s .. %s | %s .. %s]' % (
        h, ('%+.2f' % (sum(esum[:h]) / h)) if h else '-', len(days) - h, '%+.2f' % (sum(esum[h:]) / (len(days) - h)), fmt(ds[0][0]['close']), fmt(ds[h - 1][0]['close']) if h else '-', fmt(ds[h][0]['close']) if h < len(ds) else '-', fmt(ds[-1][0]['close'])))
    hd = [sum(x) / len(x) for x in (dmean[:h], dmean[h:]) if x]
    print('  halves by date (day-weighted per-contract): first %s last %s' % ('%+.2f' % hd[0] if h else '-', '%+.2f' % hd[-1]))
    so = sorted(zip(esum, days)); worst = so[:3]
    print('  TAIL (event-sum): worst day %+.2f (%s), sum of the three worst days %+.2f (%s); mean of positive days %+.2f; losing days %d: %s' % (
        so[0][0], so[0][1][2:], sum(x for x, _ in worst), ', '.join('%s %+.1f' % (d[-9:], x) for x, d in worst),
        (sum(x for x in esum if x > 0) / max(1, sum(1 for x in esum if x > 0))), sum(1 for x in esum if x < 0), ', '.join('%s %+.1f' % (d[-9:], x) for x, d in so if x < 0)))
    # LOO
    lt = [t for t in tr if t['loo'] is not None]
    print('  LOO: rungs with a valid leave-one-out fit %d of %d (%d of them were fit points, %d were not (mid<=0.03 or spread) so the fit is simply the full one)' % (
        len(lt), nrung, sum(1 for t in lt if t['infit']), sum(1 for t in lt if not t['infit'])))
    if lt:
        ld = collections.OrderedDict()
        for t in lt: ld.setdefault(t['e'], []).append(t)
        lsum = [sum(t['loo'] for t in v) for v in ld.values()]; lmean = [sum(t['loo'] for t in v) / len(v) for v in ld.values()]
        rsum_l = [sum(t['net'] for t in v) for v in ld.values()]; rmean_l = [sum(t['net'] for t in v) / len(v) for v in ld.values()]
        print('  LOO edge (fit P - price - fee), event-sum:                  ' + fs(summ(lsum)))
        print('  LOO edge, day-weighted per-contract (BAR statistic):        ' + fs(summ(lmean)))
        print('  same rungs, REALISED event-sum:                              ' + fs(summ(rsum_l)))
        print('  same rungs, REALISED day-weighted per-contract:              ' + fs(summ(rmean_l)))
        print('  LOO rung-pooled mean %+.2f c/ct ; market-mid view (mid-implied P - price - fee) rung-pooled mean %+.2f c/ct' % (
            sum(t['loo'] for t in lt) / len(lt),
            sum(100.0 * (((1.0 - t['mid']) if cut['side'] == 'NO' else t['mid']) - t['P']) - t['fee'] for t in lt) / len(lt)))
        out['loo_day'] = summ(lmean); out['loo_sum'] = summ(lsum)
    fl = [t for t in tr if t['floor']]; nf_ = [t for t in tr if not t['floor']]
    def pm(l, k):
        v = [t[k] for t in l if t[k] is not None]; return '%+.2f (n=%d)' % (sum(v) / len(v), len(v)) if v else '-'
    print('  1-tick floor: floor rungs realised %s LOO %s | above-floor rungs realised %s LOO %s' % (pm(fl, 'net'), pm(fl, 'loo'), pm(nf_, 'net'), pm(nf_, 'loo')))
    Pbar = sum(t['P'] for t in tr) / nrung; fbar = sum(t['fee'] for t in tr) / nrung
    print('  break-even: at mean price %.4f and fee %.3fc a bet that loses 100P and wins 100(1-P) needs a loss rate below %.2f%% ; observed rung loss rate %.2f%% (%d of %d)' % (
        Pbar, fbar, 100.0 * ((1 - Pbar) - fbar / 100.0), 100.0 * nloss / nrung, nloss, nrung))
    ls = [t for t in tr if t['lose']]
    if ls:
        print('  LOSS LEDGER (every rung that lost): ' + '; '.join('%s T%.3f paid %.2f mid %.3f fit-z %+.2f net %+.1f' % (t["e"][-9:], t['K'], t['P'], t['mid'], t['z'], t['net']) for t in ls))
    # POST HOC (not in the prereg): how much a bounded-win book can say from n days
    k = len(set(t['e'] for t in ls)); n = len(days)
    G = sum(x for x, v in zip(esum, byday.values()) if not any(t['lose'] for t in v)); ncl = sum(1 for v in byday.values() if not any(t['lose'] for t in v))
    G = G / ncl if ncl else float('nan')
    lo_, hi_ = 0.0, 1.0
    for _ in range(100):   # exact one-sided 95% upper bound p on the share of days with a loss: P(X <= k | n, p) = 0.05
        mid_ = (lo_ + hi_) / 2
        cdf = sum(math.comb(n, i) * mid_ ** i * (1 - mid_) ** (n - i) for i in range(k + 1))
        if cdf > 0.05: lo_ = mid_
        else: hi_ = mid_
    print('  POST HOC (not in prereg): clean-day gain G %+.2f c; a day with ONE rung hit gets G - 100; break-even share of such days = G/100 = %.1f%%; observed %d of %d days with a loss, one-sided 95%% upper bound on that share %.1f%%' % (
        G, G, k, n, 100 * hi_))
    out.update(esum=esum, dmean=dmean, real_day=summ(dmean), real_sum=summ(esum), halves=(dmean[:h], dmean[h:]), nrung=nrung)
    RESULT[(L, name)] = out

print('\n' + '=' * 100 + '\nOUTCOME SECTION: 20 cells (5 leads x W1 W2 F1 F2). Headline = lead %dh %s (pre-named). All other cells are descriptive.' % (HEAD_LEAD, HEAD_CUT))
for name in CUTS:
    for L in LEADS: report(L, name)

# ---------- recorded-only and history-only for the headline ----------
print('\n' + '=' * 100 + '\nHEADLINE CELL SPLIT BY SOURCE (lead %dh %s)' % (HEAD_LEAD, HEAD_CUT))
tr = RESULT[(HEAD_LEAD, HEAD_CUT)]['tr']
for lab, pred in (('history candles', lambda e: e in EVH), ('recorded frames', lambda e: e in REC)):
    d = collections.OrderedDict()
    for t in tr:
        if pred(t['e']): d.setdefault(t['e'], []).append(t['net'])
    print('  %-16s days %d, rungs %d, event-sum mean %s' % (lab, len(d), sum(len(v) for v in d.values()), ('%+.2f' % (sum(sum(v) for v in d.values()) / len(d))) if d else '-'))

# ---------- decision ----------
print('\n' + '=' * 100 + '\nDECISION RULE (pre-registered) at the headline cell: n_days >= 60 AND realised day-weighted > 1.0c with boot lower > 0 AND LOO day-weighted > 1.0c with lower > 0 AND both halves positive')
R = RESULT[(HEAD_LEAD, HEAD_CUT)]
if not R.get('tr'): print('headline: no trades -> bar NOT met')
else:
    rd, ld_, hv = R['real_day'], R.get('loo_day'), R['halves']
    c = [('n_days %d >= 60' % len(R['days']), len(R['days']) >= 60),
         ('realised day-weighted %+.2f > 1.0' % rd['mean'], rd['mean'] > 1.0),
         ('realised lower end %s > 0' % ('%+.2f' % rd['lo'] if rd['lo'] is not None else '-'), rd['lo'] is not None and rd['lo'] > 0),
         ('LOO day-weighted %s > 1.0' % ('%+.2f' % ld_['mean'] if ld_ else '-'), bool(ld_) and ld_['mean'] > 1.0),
         ('LOO lower end %s > 0' % ('%+.2f' % ld_['lo'] if ld_ and ld_['lo'] is not None else '-'), bool(ld_) and ld_['lo'] is not None and ld_['lo'] > 0),
         ('both halves positive (%s)' % ', '.join('%+.2f' % (sum(h) / len(h)) for h in hv if h), all(sum(h) / len(h) > 0 for h in hv if h))]
    for s, ok in c: print('  [%s] %s' % ('x' if ok else ' ', s))
    print('BAR %s' % ('MET' if all(ok for _, ok in c) else 'NOT MET'))
print('\nmultiple comparisons: 20 cells x (realised, LOO); 1 pre-named headline; non-headline cells need p < 0.0025 and are descriptive here')
