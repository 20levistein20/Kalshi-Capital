"""CROSSTENOR-617 (Hormuz weekly trio: WEEKLY total S vs PEAK single-day max M vs MAX day-of-peak on ONE PortWatch week).
Read-only on data/snaps. Causal: the clustering parameter is fitted ONLY on weeks whose PEAK and WEEKLY results were public before the frame;
frames used are those at or after 2026-12-22 15:00Z (all six fitted weeks finalised by then).
Question: given the WEEKLY ladder (law of S), what PEAK ladder (law of M) follows if the seven daily counts are a Dirichlet-multinomial split of S
(concentration a; a=inf is the plain multinomial 'calls land on random days'), a fitted on finalised weeks, and does the live PEAK ladder pay a taker net of fee?
Week table below was transcribed BY HAND from public Kalshi connector get_market results (fetched 2026-12-24T05:14-05:15Z; result field only, no settle value):
 week (Mon-Sun)        S bracket (WEEKLY rungs)           M bracket (PEAK rungs)
 Nov 9-15              S<=20   (T20 no)                   M>=6   (T5 yes)
 Nov 16-22             S<=20   (T20 no)                   M<=5   (T5 no)
 Nov 23-29             S<=15   (T15 no)                   M<=5   (T5 no)
 Nov30-Dec6            16..20  (T15 yes, T20 no)          M=7    (T6 yes, T7 no)
 Dec 7-13              26..27  (T25 yes, T27 no)          M>=11  (T10 yes; T9 yes)
 Dec14-20              26..30  (T25 yes, T30 no)          M=7    (T6 yes, T7 no)
"""
import gzip, json, glob, math, datetime
import numpy as np
rng = np.random.default_rng(617)
WEEKS = [  # (label, s_lo, s_hi, m_lo, m_hi)
 ('Nov9-15', 0, 20, 6, 99), ('Nov16-22', 0, 20, 0, 5), ('Nov23-29', 0, 15, 0, 5),
 ('Nov30-Dec6', 16, 20, 7, 7), ('Dec7-13', 26, 27, 11, 99), ('Dec14-20', 26, 30, 7, 7)]
ALPHAS = [0.1, 0.2, 0.3, 0.5, 0.75, 1, 1.5, 2, 3, 5, 10, 1e6]
NS = 20000
def sim_max(S, a):
    """draw M for total S: p ~ Dir(a*1_7), counts ~ Multinomial(S,p). a>=1e5 -> uniform multinomial."""
    if S == 0: return np.zeros(NS, dtype=int)
    if a >= 1e5: p = np.full((NS, 7), 1 / 7)
    else: p = rng.dirichlet(np.full(7, a), size=NS)
    c = np.array([rng.multinomial(S, pi) for pi in p]) if S <= 1 else None
    # vectorised multinomial via sequential binomials
    rem = np.full(NS, S); left = np.ones(NS); mx = np.zeros(NS, dtype=int)
    for j in range(6):
        q = np.clip(p[:, j] / np.maximum(left, 1e-12), 0, 1)
        k = rng.binomial(rem, q); mx = np.maximum(mx, k); rem = rem - k; left = left - p[:, j]
    mx = np.maximum(mx, rem)
    return mx
cache = {}
def Mdist(S, a):
    key = (S, a)
    if key not in cache:
        m = sim_max(S, a); cache[key] = np.bincount(m, minlength=S + 2) / NS
    return cache[key]
def week_ll(w, a):
    _, s0, s1, m0, m1 = w
    ps = []
    for S in range(max(s0, 1), s1 + 1):
        d = Mdist(S, a); ps.append(d[m0:min(m1, len(d) - 1) + 1].sum())
    return math.log(max(np.mean(ps), 1e-4))
print('== 1. clustering fitted on 6 finalised weeks (log-lik per week, S uniform inside its bracket) ==')
print('alpha   ' + ' '.join('%-10s' % w[0] for w in WEEKS) + '  total')
LL = {}
for a in ALPHAS:
    l = [week_ll(w, a) for w in WEEKS]; LL[a] = sum(l)
    print('%-7s ' % ('inf' if a >= 1e5 else a) + ' '.join('%-10.2f' % x for x in l) + '  %.2f' % LL[a])
best = max(LL, key=LL.get)
ok = [a for a in ALPHAS if LL[best] - LL[a] <= 1.92]
print('best alpha', best, ' 95%% profile-likelihood set (LL within 1.92):', ok)
print('plain multinomial (alpha=inf) log-lik %.2f vs best %.2f -> LR stat %.1f' % (LL[1e6], LL[best], 2 * (LL[best] - LL[1e6])))
# ---- ladder implied PEAK from WEEKLY ----
def fee_c(C, p): return math.ceil(round(0.07 * C * p * (1 - p) * 100, 6)) / 100.0 / C   # $ per contract incl. ceil per order
def surv_from(rungs):
    ks = sorted(rungs); sv = {}
    for k in ks:
        b, a = rungs[k]
        sv[k] = (a if b is None else b if a is None else (a + b) / 2)
        if sv[k] is None: del sv[k]
    ks = sorted(sv)
    # monotone non-increasing
    cur = 1.0
    for k in ks: cur = min(cur, sv[k]); sv[k] = cur
    def surv(k):
        if k < ks[0]: return 1.0
        if k >= ks[-1]: return sv[ks[-1]] * max(0, (70 - k) / (70 - ks[-1]))
        for x, y in zip(ks, ks[1:]):
            if x <= k <= y: return sv[x] + (sv[y] - sv[x]) * (k - x) / (y - x)
    pS = np.array([max(0, surv(s - 1) - surv(s)) for s in range(0, 70)]); return pS / pS.sum()
def implied_peak(pS, a, ms):
    out = {}
    tailM = {m: 0.0 for m in ms}
    for S in range(1, 70):
        if pS[S] < 1e-4: continue
        d = Mdist(S, a)
        for m in ms: tailM[m] += pS[S] * d[m + 1:].sum()
    return tailM
FR = sorted(glob.glob('data/snaps/*/*.json.gz'))
T0 = datetime.datetime(2026, 12, 22, 15, 0, tzinfo=datetime.UTC).timestamp()
frames = []
for f in FR:
    d = json.load(gzip.open(f))
    if d['ts'] < T0: continue
    W = {}; P = {}
    for m in d['markets']:
        if m['event'] == 'K:KXHORMUZWEEKLY-26DEC27': W[m['strike']['floor']] = (m.get('yb'), m.get('ya'))
        if m['event'] == 'K:KXHORMUZPEAK-26DEC27':
            P[m['strike']['floor']] = (m.get('yb'), m.get('ya'), m.get('ybs'), m.get('yas'))
    if len(W) >= 5 and P: frames.append((d['ts'], W, P))
print('\n== 2. frames with both ladders after 12-22 15:00Z (event KXHORMUZ{WEEKLY,PEAK}-26DEC27):', len(frames), '==')
MS = [3, 4, 5, 6, 7, 8, 9, 10]
sel = [a for a in (best, 1e6) ] + [a for a in ok if a not in (best, 1e6)]
print('alphas tried for implied PEAK:', sel)
rows = {a: [] for a in sel}
for ts, W, P in frames:
    pS = surv_from(W)
    for a in sel:
        tm = implied_peak(pS, a, MS)
        for m in MS:
            if m not in P: continue
            yb, ya, ybs, yas = P[m]
            q = tm[m]
            buy = (q - ya - fee_c(30, ya)) if ya is not None else None
            sell = ((yb - q) - fee_c(30, 1 - yb)) if yb is not None else None   # buy NO at 1-yb
            rows[a].append((ts, m, q, yb, ya, buy, sell))
last_ts = frames[-1][0]
print('last frame', datetime.datetime.fromtimestamp(last_ts, datetime.UTC).strftime('%m-%d %H:%MZ'))
for a in sel:
    print('\n-- alpha', 'inf' if a >= 1e5 else a, ': last-frame implied P(M>m) vs live PEAK book; edge per contract net of fee at C=30 (buy YES at ask / buy NO at 1-bid)')
    for ts, m, q, yb, ya, buy, sell in rows[a]:
        if ts == last_ts:
            print('  M>%d implied %.3f  book %s/%s  buyYES %s  buyNO %s' % (m, q, yb, ya, '%.3f' % buy if buy is not None else '-', '%.3f' % sell if sell is not None else '-'))
    best_pos = [r for r in rows[a] if (r[5] or -1) > 0 or (r[6] or -1) > 0]
    print('  frame-rungs with executable net>0 under this alpha: %d of %d; median |gap(implied - mid)| over two-sided rungs = %.3f' % (
        len(best_pos), len(rows[a]), np.median([abs(r[2] - (r[3] + r[4]) / 2) for r in rows[a] if r[3] is not None and r[4] is not None])))
# ---- market-implied alpha per frame ----
print('\n== 3. market-implied alpha per frame (grid minimising squared error of implied vs mid over two-sided PEAK rungs) ==')
GR = [0.1, 0.2, 0.3, 0.5, 0.75, 1, 1.5, 2, 3, 5, 10, 1e6]
imp = []
for ts, W, P in frames[::4] + [frames[-1]]:
    pS = surv_from(W); errs = {}
    for a in GR:
        tm = implied_peak(pS, a, MS); e = []
        for m in MS:
            if m in P and P[m][0] is not None and P[m][1] is not None: e.append((tm[m] - (P[m][0] + P[m][1]) / 2) ** 2)
        if len(e) >= 3: errs[a] = sum(e)
    if errs:
        a = min(errs, key=errs.get); imp.append(a)
        print(datetime.datetime.fromtimestamp(ts, datetime.UTC).strftime('%m-%d %H:%MZ'), 'market-implied alpha', a, ' rms %.3f' % math.sqrt(errs[a] / 6))
print('frames used', len(imp), 'median implied alpha', np.median(imp))

# ---- 4. causal backtest on the one week with both ladders recorded BEFORE its print: event 26DEC20 (Dec 14-20), alpha fitted on the FIVE earlier weeks only ----
print('\n== 4. backtest on KXHORMUZ{WEEKLY,PEAK}-26DEC20 (frames 12-19 23:36Z .. 12-22 14:xx; week outcome S 26..30, M = 7 exactly) ==')
LL5 = {a: sum(week_ll(w, a) for w in WEEKS[:5]) for a in ALPHAS}
b5 = max(LL5, key=LL5.get); ok5 = [a for a in ALPHAS if LL5[b5] - LL5[a] <= 1.92]
print('alpha fitted on 5 earlier weeks:', b5, ' 95% set', ok5)
RES = {3: 1, 4: 1, 5: 1, 6: 1, 7: 0, 8: 0, 9: 0, 10: 0}   # PEAK>m result for the Dec14-20 week (T5,T6 yes; T7,T8,T10 no from connector; T3,T4 yes by implication of T5)
T1 = datetime.datetime(2026, 12, 22, 15, 0, tzinfo=datetime.UTC).timestamp()
fr20 = []
for f in FR:
    d = json.load(gzip.open(f))
    if d['ts'] >= T1: break
    W = {}; P = {}
    for m in d['markets']:
        if m['event'] == 'K:KXHORMUZWEEKLY-26DEC20': W[m['strike']['floor']] = (m.get('yb'), m.get('ya'))
        if m['event'] == 'K:KXHORMUZPEAK-26DEC20': P[m['strike']['floor']] = (m.get('yb'), m.get('ya'), m.get('ybs'), m.get('yas'))
    if len(W) >= 5 and P: fr20.append((d['ts'], W, P))
print('frames', len(fr20))
for a in sorted(set([b5, 3, 1e6])):
    nb = ns = 0; pl_buy = []; pl_sell = []
    for ts, W, P in fr20:
        pS = surv_from(W); tm = implied_peak(pS, a, MS)
        for m in MS:
            if m not in P or m not in RES: continue
            yb, ya = P[m][0], P[m][1]; q = tm[m]
            if ya is not None and q - ya - fee_c(30, ya) > 0:
                nb += 1; pl_buy.append(RES[m] - ya - fee_c(30, ya))
            if yb is not None and (yb - q) - fee_c(30, 1 - yb) > 0:
                ns += 1; pl_sell.append((1 - RES[m]) - (1 - yb) - fee_c(30, 1 - yb))
    print('alpha %-6s signals: buyYES %d (mean realised net %.3f/ct), buyNO %d (mean realised net %.3f/ct); ONE week = one cluster' % (
        'inf' if a >= 1e5 else a, nb, np.mean(pl_buy) if pl_buy else float('nan'), ns, np.mean(pl_sell) if pl_sell else float('nan')))
# per-rung realised for buyYES at alpha b5
for a in [b5]:
    byr = {}
    for ts, W, P in fr20:
        pS = surv_from(W); tm = implied_peak(pS, a, MS)
        for m in MS:
            if m in P and m in RES and P[m][1] is not None and tm[m] - P[m][1] - fee_c(30, P[m][1]) > 0:
                byr.setdefault(m, []).append(RES[m] - P[m][1] - fee_c(30, P[m][1]))
    print('alpha', a, 'buyYES by rung (n frames, mean realised net):', {m: (len(v), round(float(np.mean(v)), 3)) for m, v in sorted(byr.items())})
mk = []
for ts, W, P in fr20[::6]:
    pS = surv_from(W); errs = {}
    for a in GR:
        tm = implied_peak(pS, a, MS); e = [(tm[m] - (P[m][0] + P[m][1]) / 2) ** 2 for m in MS if m in P and P[m][0] is not None and P[m][1] is not None]
        if len(e) >= 3: errs[a] = sum(e)
    if errs: mk.append(min(errs, key=errs.get))
print('market-implied alpha on the 26DEC20 event (every 6th frame): n', len(mk), 'median', np.median(mk) if mk else None)
