"""PASSTHROUGH-406 analysis: out-of-sample test of the wholesale -> AAA gasoline pass-through lag and up/down speed.
Research only, read-only, deterministic (numpy, fixed seed). Run from the repo root:
    python3 -I research/notes/passthrough-406-lag-oos-2026-12-22.py > research/notes/passthrough-406-lag-oos-2026-12-22.out.txt

INPUTS (all files in the repo, nothing is fetched here)
  research/notes/passthrough-406-fixture-2026-12-22.json   AAA national average prints (with source URL per value), EIA NYH
        conventional gasoline daily spot (+ its weekly page for a transcription check), Kalshi get_market results.
  research/notes/passthrough-405-aaa-results.json            the PASSTHROUGH-405 author's Kalshi rung results (12-10..12-18)
  data/cache/perp_candles.json                               RBOB perp hourly candles (12-10 .. 12-22 00Z): wholesale AFTER 12-15
  data/snaps/2026-12-22/*.json.gz                            live ladder frames (D-22 anchor, W-28, M-31)

PRE-REGISTRATION (written before any out-of-sample number was computed; no parameter is changed after OOS scoring)
  Cut-off C = 2026-11-30. FIT uses only AAA observations dated <= C (the window also needs wholesale dated before C-L only).
  Wholesale W(d) = EIA NYH conventional spot, last print on or before d (weekends and holidays forward-filled); after the last
  NYH print (12-15) W(d) = RBOB perp 22Z close - BASIS (BASIS = mean perp-minus-NYH over the days where both exist).
  Pair = (t0, t1) both observed AAA dates, t1 - t0 = h days; forecast of A(t1) from A(t0) and wholesale (the origin print is data).
  Rules (daily recursion from d = t0+1 to t1; T_d = W(d - L) + margin):
    EB  exponential, fixed margin m   : A_d = A_{d-1} + k_{up|dn} * (T_d - A_{d-1})     params L, k_up, k_dn, m   (P4-06's form)
    EA  exponential, origin margin    : same with margin = A(t0) - W(t0 - L)             params L, k_up, k_dn
    SA  slew (rate cap), origin margin: A_d = A_{d-1} + clip(T_d - A_{d-1}, -s_dn, +s_up)  params L, s_up, s_dn (405's shape)
    RW  random walk A(t1) = A(t0);   TR  half-slope trend A(t0) + 0.5*h*(A(t0)-A(t0-7))/7 (where A(t0-7) is observed).
  Selection: for each rule, the grid point with the lowest sum of squared errors (ratios printed below are RMSE ratios = sqrt(SSE/SSE_RW)) over FIT pairs with h = 7 (the weekly-ladder
  horizon). Diagnostics (not used to select): h = 1..3 and h = 10 pairs, blocked leave-one-month-out CV in the fit window,
  per-episode lag profile, block-bootstrap of k_up/k_dn, model-free OLS asymmetry.
  Added AFTER the first run (reported next to, never instead of, the pre-registered results; labelled "post-run" in the output):
  a second cut-off 2026-08-31, an AR7 momentum baseline, a stale-wholesale ablation, 405's slew rule exactly as written, and the
  margin / ladder-implied-margin sensitivity.  NO LOOK-AHEAD: at origin t0 only wholesale dated <= t0 is used (W(d-L) is capped at t0).
  OOS = pairs with t0 >= C and t1 <= 2026-12-21 (the 12-10..12-21 episode PASSTHROUGH-405 used is inside it), plus the fixed-origin
  path from 12-10. A rule is SUPPORTED OOS only if RMSE(h=7)/RMSE(RW) < 0.80 and its fit-window CV ratio < 1.00; REJECTED if the OOS
  ratio >= 1.00. One wholesale episode = one cluster, so no OOS result here can reach significance by itself.
"""
import json, math, glob, gzip, bisect, datetime as dt, itertools
import numpy as np

UTC = dt.timezone.utc
D = dt.date
CUT = D(2026, 11, 30)
LAST_AAA = D(2026, 12, 21)
FX = json.load(open('research/notes/passthrough-406-fixture-2026-12-22.json'))
P405 = json.load(open('research/notes/passthrough-405-aaa-results.json'))
rng = np.random.default_rng(406)


def hdr(s):
    print('\n' + s)


# ------------------------------------------------------------------------------------------------------------------ 1. AAA
hdr('## 1. AAA national average regular gasoline: dated prints from public AAA pages (fixture, per-value sources)')
by = {}
for r in FX['aaa']:
    d = D.fromisoformat(r['date'])
    if d.year != 2026:
        continue
    by.setdefault(d, []).append(r)
obs, conflicts, single = {}, [], []
for d, rs in sorted(by.items()):
    vals = [r['value'] for r in rs]
    if max(vals) - min(vals) > 0.00065:
        conflicts.append((d, sorted(set(vals))))
    # canonical = the value with the most decimals (4 dp page figures beat 3 dp press-release figures), else the first
    best = sorted(rs, key=lambda r: (-len(('%.4f' % r['value']).rstrip('0').split('.')[1]), r['src']))[0]
    obs[d] = best['value']
    if len({r['src'] for r in rs}) < 2:
        single.append(d)
print(f"  records {len(FX['aaa'])} (2026 only: {sum(len(v) for v in by.values())}); distinct 2026 dates {len(obs)}; "
      f"{min(obs)} .. {max(obs)}")
print(f"  dates whose records disagree by > 0.65c: {len(conflicts)} {conflicts}")
print(f"  dates seen in >= 2 distinct source documents: {len(obs) - len(single)}; single-source dates: {len(single)}")
print('  single-source dates:', ', '.join(str(d)[5:] for d in single))

# Kalshi cross-check: strike results must bracket the page values (settlement source = AAA)
hdr('  Kalshi get_market results vs the page values (strictly-greater rule; rungs I read on 2026-12-22 06:29-06:43Z)')
bad = 0
rows = FX['kalshi_results']['rows']
for r in rows:
    tk = r['ticker'].split('-')
    ds = tk[1][2:]
    d = dt.datetime.strptime('26' + ds, '%y%b%d').date()
    k = float(tk[2])
    if d in obs:
        pred = 1 if obs[d] > k else 0
        ok = pred == r['result']
        bad += not ok
        print(f"   {r['ticker']:28s} result {r['result']}  page print {obs[d]:.4f}  implied {pred}  {'OK' if ok else 'MISMATCH'}")
    else:
        print(f"   {r['ticker']:28s} result {r['result']}  (no page print for that date)")
# the 405 author's rungs, same test
for tk, res in P405['results'].items():
    p = tk.split('-')
    d = dt.datetime.strptime('26' + p[1][2:], '%y%b%d').date()
    k = float(p[2])
    if d in obs:
        pred = 1 if obs[d] > k else 0
        bad += pred != res
        if pred != res:
            print('   405 rung MISMATCH', tk, res, obs[d])
n405 = sum(1 for tk in P405['results'] if dt.datetime.strptime('26' + tk.split('-')[1][2:], '%y%b%d').date() in obs)
print(f"  mismatches {bad} of {len(rows)} (mine) + {n405} (405 rungs with a page print on the same date)")

# ------------------------------------------------------------------------------------------------------------------ 2. wholesale
hdr('## 2. Wholesale: EIA NYH conventional gasoline spot (daily) + RBOB perp after the last NYH print')
nyh = {}
for ws, vals in FX['nyh_conventional_daily']['rows']:
    w0 = D.fromisoformat(ws)
    for i, v in enumerate(vals):
        if v is not None:
            nyh[w0 + dt.timedelta(i)] = v
print(f"  NYH daily prints {len(nyh)}: {min(nyh)} .. {max(nyh)}")
mism = []
for wk, v in FX['nyh_conventional_weekly_check']['weeks'].items():
    fri = D.fromisoformat(wk)
    mon = fri - dt.timedelta(4)
    xs = [nyh[mon + dt.timedelta(i)] for i in range(5) if (mon + dt.timedelta(i)) in nyh]
    if not xs:
        continue
    if abs(sum(xs) / len(xs) - v) > 0.0006:
        mism.append((wk, round(sum(xs) / len(xs), 4), v))
nchk = sum(1 for wk in FX['nyh_conventional_weekly_check']['weeks'] if D.fromisoformat(wk) - dt.timedelta(4) in {d - dt.timedelta(d.weekday()) for d in nyh})
print(f"  transcription check vs the EIA weekly page: {nchk} weeks compared, mismatches > 0.06c: {mism}")
cd = json.load(open('data/cache/perp_candles.json'))
rb = [(c[0], c[4]) for c in cd['candles']['KXRBOBFUTURE']]
rbts = [t for t, _ in rb]


def perp22(d):
    ts = dt.datetime(d.year, d.month, d.day, 22, tzinfo=UTC).timestamp()
    i = bisect.bisect_right(rbts, ts) - 1
    return rb[i][1] if i >= 0 else None


LAST_NYH = max(nyh)
ov = [d for d in sorted(nyh) if perp22(d) is not None and d >= D(2026, 12, 10)]
BASIS = sum(perp22(d) - nyh[d] for d in ov) / len(ov)
print('  perp 22Z close minus NYH conventional, days both exist:', ', '.join(f"{str(d)[5:]} {perp22(d)-nyh[d]:+.4f}" for d in ov), f"-> BASIS {BASIS:+.4f}")
print(f"  perp candles {len(rb)}: {dt.datetime.fromtimestamp(rb[0][0], UTC):%m-%d %H}Z .. {dt.datetime.fromtimestamp(rb[-1][0], UTC):%m-%d %H}Z (fetched {dt.datetime.fromtimestamp(cd['ts'], UTC):%m-%d %H:%M}Z)")
nk = sorted(nyh)


def W(d):
    if d <= LAST_NYH:
        i = bisect.bisect_right(nk, d) - 1
        return nyh[nk[i]]
    return perp22(d) - BASIS


# ------------------------------------------------------------------------------------------------------------------ 3. pairs
hdr('## 3. Pairs of observed AAA dates (origin print -> later print)')
od = sorted(obs)
A = {d: obs[d] for d in od}


def pairs(h, lo=None, hi=None, t0_min=None):
    out = []
    for d in od:
        e = d + dt.timedelta(h)
        if e in A and (lo is None or d >= lo) and (hi is None or e <= hi) and (t0_min is None or d >= t0_min):
            out.append((d, e))
    return out


FIT7 = pairs(7, hi=CUT)
OOS7 = pairs(7, hi=LAST_AAA, t0_min=CUT)
print(f"  fit pairs h=7 (t1 <= {CUT}): {len(FIT7)}, first {FIT7[0][0]} last t1 {FIT7[-1][1]}; non-overlapping Thursday pairs: "
      f"{sum(1 for a, b in FIT7 if a.weekday() == 3)}")
print(f"  OOS pairs h=7 (t0 >= {CUT}, t1 <= {LAST_AAA}): {len(OOS7)}")
for h in (1, 2, 3, 10):
    print(f"  h={h}: fit pairs {len(pairs(h, hi=CUT))}, OOS pairs {len(pairs(h, hi=LAST_AAA, t0_min=CUT))}")
print('  AAA moves: biggest 7-day rises in the fit window:',
      sorted([(round((A[b] - A[a]) * 100, 1), str(a)[5:]) for a, b in FIT7], reverse=True)[:5])
print('             biggest 7-day falls in the fit window:',
      sorted([(round((A[b] - A[a]) * 100, 1), str(a)[5:]) for a, b in FIT7])[:5])
print(f"  7-day change in the fit window: mean {np.mean([(A[b]-A[a])*100 for a,b in FIT7]):+.2f}c  sd {np.std([(A[b]-A[a])*100 for a,b in FIT7]):.2f}c; "
      f"up weeks {sum(A[b]>A[a] for a,b in FIT7)} down weeks {sum(A[b]<A[a] for a,b in FIT7)}")

# ------------------------------------------------------------------------------------------------------------------ 4. models
KS = np.array([0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.10, 0.12, 0.15, 0.20, 0.30, 0.50, 1.0])
MS = np.round(np.arange(0.70, 1.601, 0.02), 2)
SS = np.array([0.2, 0.4, 0.6, 0.8, 1.0, 1.15, 1.5, 2.0, 3.0, 4.0, 6.0, 10.0]) / 100.0
LS = list(range(0, 11))


def lagged(prs, L):
    """per pair: W(d-L) for d = t0+1..t1 (array; capped at the origin date t0) and the origin margin A(t0)-W(t0-L)"""
    out = []
    for a, b in prs:
        h = (b - a).days
        # NO LOOK-AHEAD: wholesale known at the origin is W(<= t0); where d - L > t0 the last known level is held
        w = np.array([W(min(a + dt.timedelta(j) - dt.timedelta(L), a)) for j in range(1, h + 1)])
        out.append((A[a], A.get(b, float('nan')), w, A[a] - W(a - dt.timedelta(L))))
    return out


def grid(model):
    if model == 'EB':
        ku, kd, m = np.meshgrid(KS, KS, MS, indexing='ij')
        return ku.ravel(), kd.ravel(), m.ravel()
    if model == 'EA':
        ku, kd = np.meshgrid(KS, KS, indexing='ij')
        return ku.ravel(), kd.ravel(), None
    su, sd = np.meshgrid(SS, SS, indexing='ij')
    return su.ravel(), sd.ravel(), None


def predict(model, lp, g):
    """predicted A(t1) for each pair and grid point: array (P, G)"""
    p1, p2, p3 = g
    G = len(p1)
    res = np.empty((len(lp), G))
    for i, (a0, a1, w, m0) in enumerate(lp):
        a = np.full(G, a0)
        for wd in w:
            if model == 'EB':
                t = wd + p3
                a = a + np.where(t > a, p1, p2) * (t - a)
            elif model == 'EA':
                t = wd + m0
                a = a + np.where(t > a, p1, p2) * (t - a)
            elif model == 'SB':
                t = wd + p3
                a = a + np.clip(t - a, -p2, p1)
            else:
                t = wd + m0
                a = a + np.clip(t - a, -p2, p1)
        res[i] = a
    return res


def sse_table(model, prs):
    """best SSE per lag and the argmin grid index"""
    g = grid(model)
    y = np.array([A[b] for a, b in prs])
    tab = {}
    for L in LS:
        pr = predict(model, lagged(prs, L), g)
        sse = ((pr - y[:, None]) ** 2).sum(0)
        i = int(sse.argmin())
        tab[L] = (float(sse[i]), i, sse)
    return tab, g


def params_at(model, g, i):
    if model == 'EB':
        return dict(k_up=float(g[0][i]), k_dn=float(g[1][i]), m=float(g[2][i]))
    if model == 'EA':
        return dict(k_up=float(g[0][i]), k_dn=float(g[1][i]))
    return dict(s_up_c=float(g[0][i] * 100), s_dn_c=float(g[1][i] * 100))


y7 = np.array([A[b] for a, b in FIT7])
rw_sse = float(sum((A[b] - A[a]) ** 2 for a, b in FIT7))
rw_rmse = math.sqrt(rw_sse / len(FIT7)) * 100
hdr(f"## 4. FIT (data dated <= {CUT}): lag profile and best parameters, h=7 pairs, n={len(FIT7)}")
print(f"  RW (hold the origin print) RMSE {rw_rmse:.2f}c on these pairs")
best = {}
for model, label in (('EB', 'exponential, fixed margin'), ('EA', 'exponential, origin margin'), ('SA', 'slew, origin margin')):
    tab, g = sse_table(model, FIT7)
    Lb = min(LS, key=lambda L: tab[L][0])
    best[model] = (Lb, params_at(model, g, tab[Lb][1]), g, tab)
    print(f"\n  {model} {label}: best L={Lb} {best[model][1]}  RMSE {math.sqrt(tab[Lb][0]/len(FIT7))*100:.2f}c  ratio to RW {math.sqrt(tab[Lb][0]/rw_sse):.3f}")
    print('    RMSE ratio to RW by lag L (each lag at its own best parameters):', ' '.join(f"L{L}:{math.sqrt(tab[L][0]/rw_sse):.3f}" for L in LS))
    # shape of the lag optimum: lags within 2% of the best SSE
    near = [L for L in LS if tab[L][0] <= tab[Lb][0] * 1.02]
    print(f"    lags within 2% of the best SSE: {near}")

# ------------------------------------------------------------------------------------------------------------------ 5. CV in fit window
hdr('## 5. Blocked leave-one-month-out CV inside the fit window (h=7 pairs; refit on the other months, score the held-out month)')
months = sorted({a.month for a, b in FIT7})
for model in ('EB', 'EA', 'SA'):
    se_m, se_r, n = 0.0, 0.0, 0
    for mo in months:
        tr = [p for p in FIT7 if p[0].month != mo]
        te = [p for p in FIT7 if p[0].month == mo]
        if not te or len(tr) < 15:
            continue
        tab, g = sse_table(model, tr)
        Lb = min(LS, key=lambda L: tab[L][0])
        pr = predict(model, lagged(te, Lb), g)[:, tab[Lb][1]]
        y = np.array([A[b] for a, b in te])
        se_m += float(((pr - y) ** 2).sum())
        se_r += float(sum((A[b] - A[a]) ** 2 for a, b in te))
        n += len(te)
    print(f"  {model}: CV RMSE {math.sqrt(se_m/n)*100:.2f}c vs RW {math.sqrt(se_r/n)*100:.2f}c  ratio {math.sqrt(se_m/se_r):.3f}  (n={n}, {len(months)} month folds)")

# ------------------------------------------------------------------------------------------------------------------ 6. stability
hdr('## 6. Is the lag stable? RMSE ratio to RW by lag, per episode (EA at the global fit-window k_up/k_dn; h=7 pairs by t0)')
Lb, pb, g, tab = best['EA']
gi = np.where((np.isclose(g[0], pb['k_up'])) & (np.isclose(g[1], pb['k_dn'])))[0][0]
eps = [('Feb-Mar (spike up)', D(2026, 2, 1), D(2026, 3, 31)), ('Apr-May (peak)', D(2026, 4, 1), D(2026, 5, 31)),
       ('Jun (fall)', D(2026, 6, 1), D(2026, 6, 30)), ('Jul-Aug (rebound/plateau)', D(2026, 7, 1), D(2026, 8, 31)),
       ('Sep (second spike)', D(2026, 9, 1), D(2026, 9, 30)), ('Oct-Nov (fall)', D(2026, 10, 1), D(2026, 11, 23))]
print(f"  global EA parameters k_up {pb['k_up']} k_dn {pb['k_dn']} (lag-profile per episode uses those speeds; L on the columns)")
print('   episode                      n   RW rmse  ' + ' '.join(f'L{L:<4d}' for L in LS) + '  bestL')
for name, lo, hi in eps:
    prs = [p for p in FIT7 if lo <= p[0] <= hi]
    if len(prs) < 3:
        continue
    y = np.array([A[b] for a, b in prs])
    rw = float(sum((A[b] - A[a]) ** 2 for a, b in prs))
    row = []
    for L in LS:
        pr = predict('EA', lagged(prs, L), (g[0][gi:gi + 1], g[1][gi:gi + 1], None))[:, 0]
        row.append(math.sqrt(float(((pr - y) ** 2).sum()) / rw))
    print(f"   {name:26s} {len(prs):3d}  {math.sqrt(rw/len(prs))*100:5.2f}c  " + ' '.join(f'{x:5.2f}' for x in row) + f"   L{int(np.argmin(row))}")

# per-episode speeds at the global lag (EA)
print(f"\n  best (k_up, k_dn) per episode at the global lag L={Lb} (EA; ratio = RMSE / RMSE of RW):")
for name, lo, hi in eps:
    prs = [p for p in FIT7 if lo <= p[0] <= hi]
    if len(prs) < 3:
        continue
    y = np.array([A[b] for a, b in prs])
    rw = float(sum((A[b] - A[a]) ** 2 for a, b in prs))
    pr = predict('EA', lagged(prs, Lb), g)
    sse = ((pr - y[:, None]) ** 2).sum(0)
    i = int(sse.argmin())
    print(f"   {name:26s} k_up {g[0][i]:.2f} k_dn {g[1][i]:.2f}  ratio {math.sqrt(sse[i]/rw):.2f}  (n={len(prs)})")

# ------------------------------------------------------------------------------------------------------------------ 7. asymmetry
hdr('## 7. Rockets and feathers: is k_up > k_dn? block bootstrap (blocks of 4 consecutive pairs, 400 resamples) and a model-free OLS')
Lb, pb, g, tab = best['EA']
lpL = lagged(FIT7, Lb)
y = np.array([A[b] for a, b in FIT7])
pr_all = predict('EA', lpL, g)
ratios, ups, dns = [], [], []
nblk = int(math.ceil(len(FIT7) / 4))
starts = np.arange(0, len(FIT7) - 3)
for _ in range(400):
    idx = []
    for s in rng.choice(starts, size=nblk):
        idx.extend(range(s, s + 4))
    idx = np.array(idx[:len(FIT7)])
    sse = ((pr_all[idx] - y[idx, None]) ** 2).sum(0)
    i = int(sse.argmin())
    ups.append(g[0][i]); dns.append(g[1][i]); ratios.append(g[0][i] / g[1][i])
ups, dns, ratios = map(np.array, (ups, dns, ratios))
print(f"  EA at L={Lb}: point k_up {pb['k_up']} k_dn {pb['k_dn']};  bootstrap k_up 5-50-95%: {np.percentile(ups,5):.2f} {np.percentile(ups,50):.2f} {np.percentile(ups,95):.2f}; "
      f"k_dn: {np.percentile(dns,5):.2f} {np.percentile(dns,50):.2f} {np.percentile(dns,95):.2f}; P(k_up > k_dn) = {np.mean(ups>dns):.2f}; P(k_up < k_dn) = {np.mean(ups<dns):.2f}")
print('  (the calibration note on EIA weekly 2019-26 found k_up 0.051 / k_dn 0.022 with exponential adjustment toward NYH spot + margin)')
# model-free OLS: 7-day AAA change on the 7-day change in lagged wholesale, up and down separately, non-overlapping Thursday pairs only
for L in (0, 3, 5, 6, 7, 9):
    th = [p for p in FIT7 if p[0].weekday() == 3]
    xs = np.array([W(b - dt.timedelta(L)) - W(a - dt.timedelta(L)) for a, b in th])
    ys = np.array([A[b] - A[a] for a, b in th])
    X = np.column_stack([np.clip(xs, 0, None), np.clip(xs, None, 0)])
    beta, *_ = np.linalg.lstsq(X, ys, rcond=None)
    res = ys - X @ beta
    r2 = 1 - (res ** 2).sum() / ((ys - ys.mean()) ** 2).sum()
    bs = []
    for _ in range(300):
        ii = rng.integers(0, len(th), len(th))
        bb, *_ = np.linalg.lstsq(X[ii], ys[ii], rcond=None)
        bs.append(bb)
    bs = np.array(bs)
    print(f"  OLS 7d dAAA = b_up*dW+ + b_dn*dW-  (dW = 7-day change of NYH at lag {L}); Thursday pairs n={len(th)}: b_up {beta[0]:.2f} [{np.percentile(bs[:,0],5):.2f},{np.percentile(bs[:,0],95):.2f}]  "
          f"b_dn {beta[1]:.2f} [{np.percentile(bs[:,1],5):.2f},{np.percentile(bs[:,1],95):.2f}]  R2 {r2:.2f}")

# ------------------------------------------------------------------------------------------------------------------ 8. OOS
hdr(f"## 8. OUT-OF-SAMPLE (parameters frozen from section 4): pairs with t0 >= {CUT}, t1 <= {LAST_AAA}")
rows_oos = {}


def score(prs, label):
    y = np.array([A[b] for a, b in prs])
    r0 = np.array([A[a] for a, b in prs])
    rw = math.sqrt(float(((r0 - y) ** 2).mean())) * 100
    print(f"  {label}: n={len(prs)}  RW rmse {rw:.2f}c")
    out = {}
    for model in ('EB', 'EA', 'SA'):
        L, p, g, tab = best[model]
        gi = int(tab[L][1])
        pr = predict(model, lagged(prs, L), tuple(None if x is None else x[gi:gi + 1] for x in g))[:, 0]
        e = float(np.sqrt(((pr - y) ** 2).mean())) * 100
        out[model] = e
        sg = np.sign(pr - r0) == np.sign(y - r0)
        print(f"    {model} (L={L}, {p}): rmse {e:.2f}c  ratio to RW {e/rw:.3f}  mean error {np.mean(pr-y)*100:+.2f}c  sign of change right {sg.sum()}/{len(prs)}")
    # trend baseline on pairs where A(t0-7) is observed
    tr = [(a, b) for a, b in prs if (a - dt.timedelta(7)) in A]
    if tr:
        yt = np.array([A[b] for a, b in tr])
        pt = np.array([A[a] + 0.5 * (b - a).days * (A[a] - A[a - dt.timedelta(7)]) / 7 for a, b in tr])
        rwt = np.sqrt(((np.array([A[a] for a, b in tr]) - yt) ** 2).mean()) * 100
        print(f"    TR half-slope trend (n={len(tr)}): rmse {np.sqrt(((pt-yt)**2).mean())*100:.2f}c vs RW on the same pairs {rwt:.2f}c")
    return rw, out


rw7, oos7 = score(OOS7, 'h=7')
for h in (1, 2, 3):
    score(pairs(h, hi=LAST_AAA, t0_min=CUT), f'h={h}')

# the 405 episode: fixed origin 12-10, daily path to 12-21
hdr('## 9. The PASSTHROUGH-405 episode: fixed origin 12-10 (3.4631), daily path to 12-21 against the daily AAA prints')
o = D(2026, 12, 10)
days = [o + dt.timedelta(j) for j in range(1, 12)]
act = [A[d] for d in days]
print('  day     actual   RW      ' + '  '.join(f'{m}(L{best[m][0]})' for m in ('EB', 'EA', 'SA')) + '   405-slew(L6, 1.15c)')
paths = {}
for model in ('EB', 'EA', 'SA'):
    L, p, g, tab = best[model]
    gi = int(tab[L][1])
    gg = tuple(None if x is None else x[gi:gi + 1] for x in g)
    ps = []
    for j in range(1, 12):
        pr = predict(model, lagged([(o, o + dt.timedelta(j))], L), gg)[0, 0]
        ps.append(pr)
    paths[model] = ps
# 405's rule from the same origin: lag 6, slew 1.15c/day up and down, margin = origin margin at lag 6
s405 = []
for j in range(1, 12):
    pr = predict('SA', lagged([(o, o + dt.timedelta(j))], 6), (np.array([0.0115]), np.array([0.0115]), None))[0, 0]
    s405.append(pr)
for i, d in enumerate(days):
    print(f"  {str(d)[5:]}  {act[i]:.4f}  {A[o]:.4f}  " + '  '.join(f"{paths[m][i]:.4f}   " for m in ('EB', 'EA', 'SA')) + f"  {s405[i]:.4f}")
for name, ps in (('RW', [A[o]] * 11), ('EB', paths['EB']), ('EA', paths['EA']), ('SA', paths['SA']), ('405 slew', s405)):
    e = np.array(ps) - np.array(act)
    print(f"  path RMSE {name:9s} {np.sqrt((e**2).mean())*100:.2f}c   mean error {e.mean()*100:+.2f}c   error at 12-21 {e[-1]*100:+.2f}c")
print('  405 slew rule on the FIT window h=7 pairs (L=6, s=1.15c/day both ways, origin margin), tested by something other than itself:')
lp = lagged(FIT7, 6)
pr = predict('SA', lp, (np.array([0.0115]), np.array([0.0115]), None))[:, 0]
print(f"    RMSE {math.sqrt(float(((pr-y)**2).mean()))*100:.2f}c vs RW {rw_rmse:.2f}c  ratio {math.sqrt(float(((pr-y)**2).sum())/rw_sse):.3f};  best SA in the fit window: ratio {math.sqrt(best['SA'][3][best['SA'][0]][0]/rw_sse):.3f}")

# ------------------------------------------------------------------------------------------------------------------ 10. episode lag check in December
hdr('## 10. Does December identify the lag? RMSE ratio to RW by L, OOS h=7 pairs, fit-window EA speeds (descriptive; one wholesale episode)')
Lb, pb, g, tab = best['EA']
gi = int(tab[Lb][1])
gg = tuple(None if x is None else x[gi:gi + 1] for x in g)
y = np.array([A[b] for a, b in OOS7]); rw = float(sum((A[b] - A[a]) ** 2 for a, b in OOS7))
print('  L:     ' + ' '.join(f'{L:5d}' for L in LS))
print('  ratio: ' + ' '.join(f"{math.sqrt(float(((predict('EA', lagged(OOS7, L), gg)[:,0]-y)**2).sum())/rw):5.2f}" for L in LS))
print(f"  daily NYH/perp-proxy wholesale in the window: 12-07 {W(D(2026,12,7)):.3f}, 12-09 {W(D(2026,12,9)):.3f}, 12-10 {W(D(2026,12,10)):.3f}, 12-11 {W(D(2026,12,11)):.3f}, 12-15 {W(D(2026,12,15)):.3f} "
      f"(NYH); proxy 12-16 {W(D(2026,12,16)):.3f}, 12-17 {W(D(2026,12,17)):.3f}, 12-18 {W(D(2026,12,18)):.3f}, 12-21 {W(D(2026,12,21)):.3f}, 12-22 {W(D(2026,12,22)):.3f} (perp - basis)")



# ------------------------------------------------------------------------------------------------------------------ 10b. post-run
hdr('## 10b. (POST-RUN additions; reported next to the pre-registered results, not instead of them)')


def frozen(model, prs):
    L, p, g, tab = best[model]
    gi = int(tab[L][1])
    gg = tuple(None if x is None else x[gi:gi + 1] for x in g)
    return predict(model, lagged(prs, L), gg)[:, 0]


def rmse_c(pred, prs):
    return float(np.sqrt(((np.asarray(pred) - np.array([A[b] for a, b in prs])) ** 2).mean())) * 100


def rw_c(prs):
    return float(np.sqrt(np.mean([(A[a] - A[b]) ** 2 for a, b in prs]))) * 100


# (a) AR7 momentum baseline: 7-day change = phi * previous 7-day change
x = np.array([A[a] - A[a - dt.timedelta(7)] for a, b in FIT7 if (a - dt.timedelta(7)) in A])
yy = np.array([A[b] - A[a] for a, b in FIT7 if (a - dt.timedelta(7)) in A])
phi = float((x * yy).sum() / (x * x).sum())
pf = [(a, b) for a, b in FIT7 if (a - dt.timedelta(7)) in A]
po = [(a, b) for a, b in OOS7 if (a - dt.timedelta(7)) in A]
print(f"  (a) AR7 momentum baseline (AAA only, no wholesale): phi = {phi:.3f} fitted on {len(pf)} fit-window pairs")
for nm, prs in (('fit window', pf), ('OOS', po)):
    ar = [A[a] + phi * (A[a] - A[a - dt.timedelta(7)]) for a, b in prs]
    print(f"      {nm:10s} n={len(prs):2d}: RW {rw_c(prs):5.2f}c  AR7 {rmse_c(ar, prs):5.2f}c  EB {rmse_c(frozen('EB', prs), prs):5.2f}c  EA {rmse_c(frozen('EA', prs), prs):5.2f}c  SA {rmse_c(frozen('SA', prs), prs):5.2f}c")

# (b) stale-wholesale ablation: EB refit with wholesale frozen 30 days before the origin (the model keeps the gap-closing form, loses current wholesale)
def lagged_stale(prs, stale=30):
    out = []
    for a, b in prs:
        h = (b - a).days
        out.append((A[a], A.get(b, float('nan')), np.full(h, W(a - dt.timedelta(stale))), 0.0))
    return out


ls = lagged_stale(FIT7)
prs_ = predict('EB', ls, grid('EB'))
sse_s = ((prs_ - np.array([A[b] for a, b in FIT7])[:, None]) ** 2).sum(0)
gi_s = int(sse_s.argmin())
gs = grid('EB')
print(f"  (b) EB with STALE wholesale (W 30 days before the origin, refit): best {dict(k_up=float(gs[0][gi_s]), k_dn=float(gs[1][gi_s]), m=float(gs[2][gi_s]))}  fit ratio to RW {math.sqrt(sse_s[gi_s]/rw_sse):.3f} "
      f"(current-wholesale EB: {math.sqrt(best['EB'][3][best['EB'][0]][0]/rw_sse):.3f})")
po_s = predict('EB', lagged_stale(OOS7), tuple(None if q is None else q[gi_s:gi_s + 1] for q in gs))[:, 0]
print(f"      OOS h=7: stale-wholesale EB {rmse_c(po_s, OOS7):.2f}c vs current-wholesale EB {rmse_c(frozen('EB', OOS7), OOS7):.2f}c vs RW {rw_c(OOS7):.2f}c")

# (c) 405's slew rule exactly as written (lag 6, 1.15c/day up and down, margin 1.014 vs the perp = 1.014 + BASIS vs NYH)
m405 = 1.014 + BASIS
for nm, prs in (('fit window h=7', FIT7), ('OOS h=7', OOS7)):
    pr = predict('SB', lagged(prs, 6), (np.array([0.0115]), np.array([0.0115]), np.array([m405])))[:, 0]
    print(f"  (c) 405 slew as written (L=6, 1.15c/day, margin {m405:.3f} vs NYH): {nm} n={len(prs)}: RMSE {rmse_c(pr, prs):.2f}c vs RW {rw_c(prs):.2f}c  ratio {rmse_c(pr, prs)/rw_c(prs):.3f}; "
          f"mean error {np.mean(pr - np.array([A[b] for a, b in prs]))*100:+.2f}c")

# (d) second cut-off 2026-08-31
C2 = D(2026, 8, 31)
F2 = pairs(7, hi=C2)
O2 = pairs(7, hi=LAST_AAA, t0_min=C2)
print(f"  (d) second cut-off {C2}: fit pairs {len(F2)} (Feb-Aug, includes the Mar spike up, the May-Jun fall and the Jul rebound), OOS pairs {len(O2)} (Sep spike, Oct-Nov fall, Dec)")
y2 = np.array([A[b] for a, b in O2])
rw2 = rw_c(O2)
for model in ('EB', 'EA', 'SA'):
    tab2, g2 = sse_table(model, F2)
    L2 = min(LS, key=lambda L: tab2[L][0])
    i2 = int(tab2[L2][1])
    gg2 = tuple(None if q is None else q[i2:i2 + 1] for q in g2)
    pr = predict(model, lagged(O2, L2), gg2)[:, 0]
    fr = math.sqrt(tab2[L2][0] / sum((A[b] - A[a]) ** 2 for a, b in F2))
    sub = {}
    for nm, f in (('Sep t0', lambda a: a.month == 9), ('Oct-Nov t0', lambda a: a.month in (10, 11)), ('Dec t0', lambda a: a.month == 12)):
        idx = [i for i, (a, b) in enumerate(O2) if f(a)]
        if idx:
            sub[nm] = (np.sqrt(((pr[idx] - y2[idx]) ** 2).mean()) * 100, rw_c([O2[i] for i in idx]), len(idx))
    print(f"      {model}: L={L2} {params_at(model, g2, i2)} fit ratio {fr:.3f}; OOS RMSE {rmse_c(pr, O2):.2f}c vs RW {rw2:.2f}c (ratio {rmse_c(pr, O2)/rw2:.3f}); "
          + '; '.join(f"{k} {v[0]:.2f} vs RW {v[1]:.2f} (n={v[2]})" for k, v in sub.items()))

# (e) all-data refit (descriptive only: shows how far the parameters move when December is included)
FALL = pairs(7, hi=LAST_AAA)
for model in ('EB',):
    tab3, g3 = sse_table(model, FALL)
    L3 = min(LS, key=lambda L: tab3[L][0])
    rwa = sum((A[b] - A[a]) ** 2 for a, b in FALL)
    print(f"  (e) EB refit on ALL pairs through 12-21 (n={len(FALL)}): L={L3} {params_at(model, g3, tab3[L3][1])} ratio {math.sqrt(tab3[L3][0]/rwa):.3f}  (pre-cutoff: L={best['EB'][0]} {best['EB'][1]})")

# (f) the EB asymmetry bootstrap
LbB, pbB, gB, tabB = best['EB']
prB = predict('EB', lagged(FIT7, LbB), gB)
yB = np.array([A[b] for a, b in FIT7])
ups, dns, ms_ = [], [], []
for _ in range(400):
    idx = []
    for s0 in rng.choice(np.arange(0, len(FIT7) - 3), size=int(math.ceil(len(FIT7) / 4))):
        idx.extend(range(s0, s0 + 4))
    idx = np.array(idx[:len(FIT7)])
    sse = ((prB[idx] - yB[idx, None]) ** 2).sum(0)
    i = int(sse.argmin())
    ups.append(gB[0][i]); dns.append(gB[1][i]); ms_.append(gB[2][i])
ups, dns, ms_ = map(np.array, (ups, dns, ms_))
print(f"  (f) EB at L={LbB}: bootstrap k_up 5/50/95% {np.percentile(ups,5):.2f}/{np.percentile(ups,50):.2f}/{np.percentile(ups,95):.2f}; k_dn {np.percentile(dns,5):.2f}/{np.percentile(dns,50):.2f}/{np.percentile(dns,95):.2f}; "
      f"margin {np.percentile(ms_,5):.2f}/{np.percentile(ms_,50):.2f}/{np.percentile(ms_,95):.2f}; P(k_up > k_dn) = {np.mean(ups>dns):.2f}")

# (g) retail margin over the year: AAA minus NYH-equivalent wholesale 6 days earlier
print('  (g) retail margin A(t) - W(t-6) by month (all observed dates; W after 12-15 = perp - basis):')
bym = {}
for d in od:
    bym.setdefault(d.month, []).append(A[d] - W(d - dt.timedelta(6)))
print('      ' + '  '.join(f"{mo:02d}: med {np.median(v):.2f} [{min(v):.2f},{max(v):.2f}] n={len(v)}" for mo, v in sorted(bym.items())))

# (i) the live prior of P4-06 / the EIA calibration (k_up 0.05, k_dn 0.022, lag 6) on the same pairs; margin 0.92 vs NYH (calibration) and 0.75 + BASIS (P4-06's perp margin in NYH terms)
for mname, mval in (('0.92 (EIA calibration, vs NYH)', 0.92), (f'{0.75 + BASIS:.3f} (P4-06 0.75 vs perp, in NYH terms)', 0.75 + BASIS)):
    out = []
    for nm, prs in (('fit h=7', FIT7), ('OOS h=7', OOS7)):
        pr = predict('EB', lagged(prs, 6), (np.array([0.05]), np.array([0.022]), np.array([mval])))[:, 0]
        out.append(f"{nm}: {rmse_c(pr, prs):.2f}c vs RW {rw_c(prs):.2f}c (ratio {rmse_c(pr, prs)/rw_c(prs):.3f})")
    fs = [predict('EB', lagged([(LAST_AAA, t)], 6), (np.array([0.05]), np.array([0.022]), np.array([mval])))[0, 0] for t in (D(2026, 12, 22), D(2026, 12, 23), D(2026, 12, 28), D(2026, 12, 31))]
    print(f"  (i) P4 prior speeds k_up 0.05 / k_dn 0.022, L=6, margin {mname}: " + '; '.join(out) + f"; forecasts 12-22 {fs[0]:.4f}, 12-23 {fs[1]:.4f}, 12-28 {fs[2]:.4f}, 12-31 {fs[3]:.4f} (origin 12-21 print)")
# base rate of 7-day moves in the fit window
chg = np.array([(A[b] - A[a]) * 100 for a, b in FIT7])
print(f"  (j) base rates, fit-window 7-day AAA changes (n={len(chg)}, overlapping): P(<= -4c) = {np.mean(chg <= -4):.2f}, P(>= +4c) = {np.mean(chg >= 4):.2f}, P(|chg| < 4c) = {np.mean(np.abs(chg) < 4):.2f}; "
      f"Oct-Nov origins only (n={sum(1 for a, b in FIT7 if a.month in (10, 11))}): P(<= -4c) = {np.mean([c <= -4 for c, (a, b) in zip(chg, FIT7) if a.month in (10, 11)]):.2f}")

# (h) daily lag cross-correlation: 1-day AAA change vs the 1-day NYH change L days earlier (descriptive; h=1 pairs only)
print('  (h) daily cross-correlation corr(dAAA(t-1->t), dW(t-L-1->t-L)), h=1 pairs; fit window n=%d, all pairs n=%d (the all-pairs column includes December, descriptive only):' % (len(pairs(1, hi=CUT)), len(pairs(1, hi=LAST_AAA))))
for nm, prs in (('fit', pairs(1, hi=CUT)), ('all', pairs(1, hi=LAST_AAA))):
    row = []
    for Lx in range(0, 11):
        xs = np.array([W(b - dt.timedelta(Lx)) - W(a - dt.timedelta(Lx)) for a, b in prs])
        ys = np.array([A[b] - A[a] for a, b in prs])
        row.append(float(np.corrcoef(xs, ys)[0, 1]) if xs.std() > 0 else float('nan'))
    print(f"      {nm}: " + ' '.join(f"L{Lx}:{r:+.2f}" for Lx, r in enumerate(row)))

# ------------------------------------------------------------------------------------------------------------------ 11. forecasts and ladder
hdr('## 11. Frozen-rule forecasts from the 12-21 print (3.3403) and the live ladder')
frames = sorted(glob.glob('data/snaps/2026-12-22/*.json.gz'))
last = json.load(gzip.open(frames[-1], 'rt'))
print(f"  latest frame {frames[-1]}  {dt.datetime.fromtimestamp(last['ts'], UTC):%Y-%m-%d %H:%M:%S}Z")


def val(m):
    yb, ya = m.get('yb'), m.get('ya')
    return (yb + ya) / 2 if yb is not None and ya is not None else None


N = __import__('statistics').NormalDist()
probit = lambda p: N.inv_cdf(min(max(p, 1e-4), 1 - 1e-4))


def cross(rs):
    rs = sorted(rs)
    for i, (k, v) in enumerate(rs):
        if v is None or v >= 0.5:
            continue
        if i == 0 or rs[i - 1][1] is None or rs[i - 1][1] < 0.5:
            return None
        ka, va = rs[i - 1]
        za, zb = probit(va), probit(v)
        return ka + (k - ka) * za / (za - zb)
    return None


def ladder(fr, ev):
    return [(m['strike']['floor'], val(m)) for m in fr['markets'] if m.get('event') == ev and m.get('strike', {}).get('floor') is not None]


lad = {}
for e in ('K:KXAAAGASW-26DEC28', 'K:KXAAAGASM-26DEC31'):
    lad[e] = cross(ladder(last, e))
    print(f"  {e}: 0.5-crossing {lad[e]:.4f} (latest frame)")
d22 = None
for f in frames:
    fr = json.load(gzip.open(f, 'rt'))
    rs = ladder(fr, 'K:KXAAAGASD-26DEC22')
    if rs and any(v is not None for _, v in rs):
        c = cross(rs)
        if c:
            d22 = (f, c)
print(f"  D-22 anchor (last frame in which the 12-22 daily ladder is quoted): {d22[0][-15:]}  crossing {d22[1]:.4f} = {(d22[1]-A[LAST_AAA])*100:+.2f}c vs the 12-21 print")
org = A[LAST_AAA]
targets = [D(2026, 12, 22), D(2026, 12, 23), D(2026, 12, 28), D(2026, 12, 31)]
print(f"  origin = 12-21 print {org:.4f}; wholesale known to 12-15 (NYH) then perp - basis {BASIS:.3f} to 12-22 00Z (= the 12-21 close); no later wholesale is used")
fc = {}
for model in ('EB', 'EA', 'SA'):
    L, p, g, tab = best[model]
    vals = [frozen(model, [(LAST_AAA, t)])[0] for t in targets] if False else None
    gi = int(tab[L][1])
    gg = tuple(None if q is None else q[gi:gi + 1] for q in g)
    vals = [predict(model, lagged([(LAST_AAA, t)], L), gg)[0, 0] for t in targets]
    fc[model] = vals
    print(f"  {model} L={L} {p}: " + '  '.join(f"{str(t)[5:]} {v:.4f} ({(v-org)*100:+.1f}c)" for t, v in zip(targets, vals)))
print(f"  RW: {org:.4f} everywhere;   ladder: D22 {d22[1]:.4f}, W28 {lad['K:KXAAAGASW-26DEC28']:.4f}, M31 {lad['K:KXAAAGASM-26DEC31']:.4f}")
Lb_, pb_, g_, tab_ = best['EB']
gi_ = int(tab_[Lb_][1])
print(f"  EB fixed-margin target now: W(12-21 close, NYH-equiv) {W(LAST_AAA):.3f} + m {pb_['m']} = {W(LAST_AAA)+pb_['m']:.3f}; AAA {org:.4f}; gap {(W(LAST_AAA)+pb_['m']-org)*100:+.1f}c; observed margin vs W(12-21) {org-W(LAST_AAA):.3f}")


def eb28(m, kd, ku=None, L=None, target=D(2026, 12, 28)):
    ku = pb_['k_up'] if ku is None else ku
    L = Lb_ if L is None else L
    return predict('EB', lagged([(LAST_AAA, target)], L), (np.array([ku]), np.array([kd]), np.array([m])))[0, 0]


print('  sensitivity of the EB 12-28 forecast (rows margin vs NYH-equivalent, columns k_dn; k_up fixed at the fit):')
print('       m \\ k_dn  ' + ' '.join(f'{k:6.2f}' for k in (0.02, 0.03, 0.05, 0.08, 0.12)))
for m in (0.90, 1.00, 1.10, 1.20, 1.30):
    print(f"       {m:5.2f}      " + ' '.join(f"{eb28(m, k):6.3f}" for k in (0.02, 0.03, 0.05, 0.08, 0.12)))
lo, hi = 0.5, 1.8
tgt = lad['K:KXAAAGASW-26DEC28']
for _ in range(60):
    mid = (lo + hi) / 2
    if eb28(mid, pb_['k_dn']) < tgt:
        lo = mid
    else:
        hi = mid
m_imp = (lo + hi) / 2
print(f"  margin vs NYH-equivalent wholesale at which EB reproduces the W-28 ladder centre {tgt:.4f} (k fixed at the fit): {m_imp:.3f}  (fit-window m {pb_['m']}; "
      f"in perp terms {m_imp-BASIS:.3f}; P4's implied-margin note read 0.93 vs the perp)")
lo, hi = 0.5, 1.8
for _ in range(60):
    mid = (lo + hi) / 2
    if eb28(mid, pb_['k_dn'], target=D(2026, 12, 22)) < d22[1]:
        lo = mid
    else:
        hi = mid
print(f"  same for the D-22 anchor {d22[1]:.4f} (+1.2c vs the 12-21 print): m = {(lo+hi)/2:.3f}")

# ------------------------------------------------------------------------------------------------------------------ 12. edge arithmetic
hdr('## 12. Edge net of fees on the W-28 ladder (latest frame), EB only (the one rule that passed its pre-registered tests)')
sd_cv = None
se_m, n = 0.0, 0
for mo in months:
    tr = [p for p in FIT7 if p[0].month != mo]
    te = [p for p in FIT7 if p[0].month == mo]
    if not te or len(tr) < 15:
        continue
    tb, g2 = sse_table('EB', tr)
    Lx = min(LS, key=lambda L: tb[L][0])
    pr = predict('EB', lagged(te, Lx), g2)[:, tb[Lx][1]]
    se_m += float(((pr - np.array([A[b] for a, b in te])) ** 2).sum()); n += len(te)
sd_cv = math.sqrt(se_m / n)
sd_oos = rmse_c(frozen('EB', OOS7), OOS7) / 100
rsw = sorted((k, v) for k, v in ladder(last, 'K:KXAAAGASW-26DEC28') if v is not None)
for (ka, va), (kb, vb) in zip(rsw, rsw[1:]):
    if va >= 0.5 > vb:
        slope = (va - vb) / (kb - ka)
        SD_L = 1 / (slope * math.sqrt(2 * math.pi))
print(f"  EB h=7 error scales: leave-one-month-out CV RMSE {sd_cv*100:.2f}c, December OOS RMSE {sd_oos*100:.2f}c; ladder-implied sd at W-28 {SD_L*100:.2f}c (slope {slope:.1f}/$)")
c_l = lad['K:KXAAAGASW-26DEC28']
eb_c = fc['EB'][2]
w_p = SD_L ** 2 / (SD_L ** 2 + sd_cv ** 2)
sd_post = 1 / math.sqrt(1 / SD_L ** 2 + 1 / sd_cv ** 2)
cen_p = c_l + w_p * (eb_c - c_l)
print(f"  EB 12-28 centre {eb_c:.4f} vs ladder {c_l:.4f}: {(eb_c-c_l)*100:+.2f}c = {(eb_c-c_l)/SD_L:+.1f} ladder-sd's;  precision weight w = {w_p:.3f} -> S1 centre {cen_p:.4f} sd {sd_post*100:.2f}c")


def fee(p, C=100):
    return math.ceil(round(0.07 * C * p * (1 - p) * 100, 6)) / 100.0   # dollars for C contracts, rounded UP to the cent = cents per contract


mkt = {m['strike']['floor']: m for m in last['markets'] if m.get('event') == 'K:KXAAAGASW-26DEC28'}
SC = {'S1 precision-weighted (conservative)': (cen_p, sd_post), 'S2 EB right (sd = Dec OOS rmse)': (eb_c, sd_oos), 'S3 ladder right': (c_l, SD_L)}
print('  scenarios (centre, sd): ' + '; '.join(f"{k}: {v[0]:.4f}, {v[1]*100:.2f}c" for k, v in SC.items()))
print('   K     yes bid/ask  (sizes)         fair P(YES) S1 / S2 / S3        NET c/contract after taker fee: buy-NO S1 / S2 / S3        buy-YES S1 / S2 / S3')
best_rows = []
for K in sorted(mkt):
    m = mkt[K]
    if m.get('yb') is None or m.get('ya') is None or not (0.03 <= (m['yb'] + m['ya']) / 2 <= 0.97):
        continue
    ya, yb = m['ya'], m['yb']
    fairs = [1 - N.cdf((K - c) / s) for c, s in SC.values()]
    nets_no = [((1 - f) - (1 - yb) - fee(1 - yb) / 100) * 100 for f in fairs]
    nets_yes = [(f - ya - fee(ya) / 100) * 100 for f in fairs]
    best_rows.append((K, nets_no, nets_yes, m))
    print(f"   {K:.2f}  {yb:.2f}/{ya:.2f} ({m.get('ybs')},{m.get('yas')})  {fairs[0]:.3f} / {fairs[1]:.3f} / {fairs[2]:.3f}      NO {nets_no[0]:+6.2f} / {nets_no[1]:+6.2f} / {nets_no[2]:+6.2f}          YES {nets_yes[0]:+6.2f} / {nets_yes[1]:+6.2f} / {nets_yes[2]:+6.2f}")
print('  taker fee per contract at 100 lots, rounded up: ' + ', '.join(f"p={p}: {fee(p):.2f}c" for p in (0.5, 0.35, 0.25, 0.15, 0.07)))
print('  break-even probability that EB (S2) is right and the ladder (S3) is wrong, per rung and side: q* = -EV3 / (EV2 - EV3)')
for K, no, yes, m in best_rows:
    for side, ev in (('NO', no), ('YES', yes)):
        if ev[1] > 0 and ev[2] < 0:
            print(f"     {K:.2f} {side}: EV if EB right {ev[1]:+.2f}c, EV if ladder right {ev[2]:+.2f}c -> q* = {-ev[2]/(ev[1]-ev[2]):.2f}")


# a third scenario: 405's slew path (published value 3.4229 for 12-28, same sd as EB's December RMSE) and a mixture of the three
SC4 = (3.4229, sd_oos)
print('  S4 = the PASSTHROUGH-405 slew path (centre 3.4229, sd = December OOS rmse). EV per contract (cents) of buying NO on one rung, mixing S2 (EB right), S3 (ladder right), S4 (405 right):')
print('   K     NO ask  EV|S2   EV|S3   EV|S4   | mixture q=(EB, ladder, S): (0.25,0.55,0.20)   (0.10,0.80,0.10)   (0.05,0.90,0.05)')
for K, no, yes, m in best_rows:
    f4 = 1 - N.cdf((K - SC4[0]) / SC4[1])
    ev4 = ((1 - f4) - (1 - m['yb']) - fee(1 - m['yb']) / 100) * 100
    evs = [no[1], no[2], ev4]
    mix = [sum(q * e for q, e in zip(qs, evs)) for qs in ((0.25, 0.55, 0.20), (0.10, 0.80, 0.10), (0.05, 0.90, 0.05))]
    print(f"   {K:.2f}  {1-m['yb']:.2f}   {evs[0]:+6.2f}  {evs[1]:+6.2f}  {evs[2]:+6.2f}  |                      {mix[0]:+6.2f}          {mix[1]:+6.2f}          {mix[2]:+6.2f}")
print('  (the mixture weights are judgement, not measured: no data in the ledger can assign them; they are shown only to make the sign dependence explicit)')

# ------------------------------------------------------------------------------------------------------------------ 13. MDE
hdr('## 13. Independent observations and minimum detectable edge')
cost = fee(0.5) + 0.5
print(f"  fit window: {len(FIT7)} overlapping 7-day pairs, {sum(1 for a,b in FIT7 if a.weekday()==3)} non-overlapping Thursday pairs, about 5-6 wholesale episodes (Mar up, May-Jun down, Jul up, Sep up, Oct-Nov down)")
print(f"  OOS window: one wholesale episode (12-10..12-21); {len(OOS7)} overlapping 7-day pairs from origins 11-30..12-14 are ONE cluster (non-overlapping 7-day pairs after 11-30: 2)")
for nm, s in (('EB CV rmse', sd_cv), ('EB Dec OOS rmse', sd_oos), ('ladder sd', SD_L)):
    ks = np.array([4, 8, 13, 26])
    print(f"  weekly centre-error sd {s*100:.2f}c ({nm}): 2-SE detectable bias with k independent weeklies (k=4, 8, 13, 26): " + ', '.join(f"{2*s*100/math.sqrt(k):.1f}c" for k in ks)
          + f"; break-even bias = (fee {fee(0.5):.2f}c + half spread 0.5c)/11c-per-cent = {cost/11.0:.2f}c")
print('  scored head-to-head (EB vs ladder centre vs RW) on k Monday weeklies: EB-vs-ladder disagreement is ' + f"{abs(eb_c-c_l)*100:.1f}c; "
      f"a sign test of 'EB closer than the ladder' needs k >= 5 wins out of 5 for p = {0.5**5:.3f} (4 of 4: p = {0.5**4:.4f})")
