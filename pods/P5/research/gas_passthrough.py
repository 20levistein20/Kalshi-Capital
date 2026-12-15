# Wholesale pass-through ("rockets and feathers") fair for the AAA gas ladders. P5 research, 2026-12-15.
# Read-only on data/. Stdlib only. No orders, no network.
#
# Usage, from the repo root:  python3 pods/P5/research/gas_passthrough.py
#
# INPUTS (pods/P5/research/data_gas_wholesale/, every row carries its source URL)
#  wholesale_nyh_conventional_daily.csv  EIA NY Harbor conventional regular spot (FRED DGASNYH), daily, Jun 1 - Dec 8 2026.
#  retail_aaa_points.csv                 AAA U.S. regular national average: AAA's own posts (exact or rounded), the AAA page
#                                        header, and settled Kalshi KXAAAGASW/D brackets (midpoints), Sep 1 - Dec 14 2026.
#  kalshi_live_20261215T0239Z.csv        live ladders read with public get_market / get_event_odds.
#  data/snaps/<day>/*.json.gz            engine archive frames (read only) for the ladders' 50% levels, Dec 9-15.
#
# PRE-DECLARED MODEL (written before any fit was run; not changed afterwards)
#  Wholesale availability (no look-ahead). EIA/FRED publish DGASNYH once a week (Wednesday; the Dec 9 release held data
#   through Tue Dec 8). Rule: a value dated d is released on the first Wednesday >= d + 1 day, and an origin dated t may
#   use it only if that release date is < t.  ("strict").  A sensitivity variant "lag1" uses any value dated < t; it is
#   evaluable only where those values exist (to Dec 8) and is never the headline.
#  Wbar_t = mean of the last 5 available DGASNYH values.  Margin m_t = R_t - Wbar_t  (retail minus wholesale, $/gal).
#  Retail grid: all retail points sorted by date, thinned greedily so consecutive points are >= 3 days apart.
#  PT    : (R_next - R_t)/h = a + b*m_t                        WLS, weight h (h = days between grid points)
#  PT-DL : (R_next - R_t)/h = a + b*m_t + c*(Wbar_t - Wbar_{t-7})   same weights (sensitivity, not the headline)
#  Forecast of the AAA value on target date T from origin t:  R_t + (T - t) * (a + b*m_t)   (constant rate over h).
#  Walk-forward: at origin t, fit only on grid pairs whose end date is <= t (needs >= 4 pairs).
#  Benchmarks: random walk RW (R_t); trend TR (R_t + 7*(R_t - R_{t-14})/14, R_{t-14} = retail point within 3 days of t-14);
#   the Kalshi ladder's 50% crossing (linear interpolation of mids, spread <= 6c) where the archive has it.
#  Predictive sd for probabilities: sigma_h = RMSE of PT's weekly walk-forward errors * sqrt(h/7).
#  P(YES at x) = 1 - Phi((x - mean)/sigma_h).  Taker fee = ceil(0.07*C*P*(1-P)) cents on C contracts (C = 100).
import csv, glob, gzip, json, math, os
from datetime import date, datetime, timedelta, timezone

D = 'pods/P5/research/data_gas_wholesale'
Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
pd = lambda s: date.fromisoformat(s)


def load():
    W = {}
    for r in csv.DictReader(open(f'{D}/wholesale_nyh_conventional_daily.csv')):
        W[pd(r['date'])] = float(r['dgasnyh_usd_gal'])
    R = {}
    for r in csv.DictReader(open(f'{D}/retail_aaa_points.csv')):
        R[pd(r['date'])] = (float(r['value']), r['kind'])
    return W, R


def release(d):
    x = d + timedelta(days=1)
    while x.weekday() != 2:  # Wednesday
        x += timedelta(days=1)
    return x


def wbar(W, t, mode='strict', k=5):
    if mode == 'strict':
        av = sorted(d for d in W if release(d) < t)
    else:
        av = sorted(d for d in W if d < t)
    if len(av) < k:
        return None, None
    xs = av[-k:]
    return sum(W[d] for d in xs) / k, xs[-1]


def grid(R):
    ds = sorted(R)
    g = [ds[0]]
    for d in ds[1:]:
        if (d - g[-1]).days >= 3:
            g.append(d)
    return g


def wls(X, y, w):
    # X rows include the intercept column; returns beta, se, s
    k = len(X[0]); n = len(y)
    A = [[sum(w[i] * X[i][p] * X[i][q] for i in range(n)) for q in range(k)] for p in range(k)]
    bvec = [sum(w[i] * X[i][p] * y[i] for i in range(n)) for p in range(k)]
    Ai = inv(A)
    beta = [sum(Ai[p][q] * bvec[q] for q in range(k)) for p in range(k)]
    res = [y[i] - sum(beta[p] * X[i][p] for p in range(k)) for i in range(n)]
    s2 = sum(w[i] * res[i] ** 2 for i in range(n)) / max(1, n - k) / (sum(w) / n)
    se = [math.sqrt(max(0.0, s2 * Ai[p][p] * (sum(w) / n))) for p in range(k)]
    return beta, se, math.sqrt(s2)


def inv(A):
    n = len(A)
    M = [row[:] + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(A)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        pv = M[c][c]
        M[c] = [v / pv for v in M[c]]
        for r in range(n):
            if r != c:
                f = M[r][c]
                M[r] = [a - f * b for a, b in zip(M[r], M[c])]
    return [row[n:] for row in M]


def pairs(W, R, g, end_le=None, dl=False, mode='strict'):
    out = []
    for a, b in zip(g, g[1:]):
        if end_le is not None and b > end_le:
            continue
        wb, _ = wbar(W, a, mode)
        if wb is None:
            continue
        h = (b - a).days
        x = [1.0, R[a][0] - wb]
        if dl:
            wb7, _ = wbar(W, a - timedelta(days=7), mode)
            if wb7 is None:
                continue
            x.append(wb - wb7)
        out.append((a, b, h, x, (R[b][0] - R[a][0]) / h))
    return out


def fit(P):
    X = [p[3] for p in P]; y = [p[4] for p in P]; w = [p[2] for p in P]
    return wls(X, y, w)


def near(R, t, tol=3):
    c = [d for d in R if abs((d - t).days) <= tol]
    return min(c, key=lambda d: abs((d - t).days)) if c else None


def section(t):
    print('\n## ' + t)


def _ninv(p):
    lo, hi = -10.0, 10.0
    for _ in range(100):
        m = (lo + hi) / 2
        if Phi(m) < p:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def ladder50(lad):
    pts = sorted(lad)
    for (k1, p1), (k2, p2) in zip(pts, pts[1:]):
        if p1 >= 0.5 >= p2 and p1 != p2:
            return k1 + (p1 - 0.5) / (p1 - p2) * (k2 - k1)
    return None


def main():
    W, R = load()
    g = grid(R)
    section('1. Data')
    print(f'   wholesale DGASNYH: {len(W)} daily values {min(W)} .. {max(W)}')
    print(f'   retail points: {len(R)} ({min(R)} .. {max(R)}); grid after >=3-day thinning: {len(g)} points')
    print('   date        R (AAA)   kind               Wbar strict (last d)   margin   | Wbar lag1  margin')
    for d in sorted(R):
        wb, last = wbar(W, d)
        wb1, last1 = wbar(W, d, 'lag1')
        m = R[d][0] - wb if wb else float('nan')
        m1 = R[d][0] - wb1 if wb1 else float('nan')
        print(f'   {d}  {R[d][0]:.4f}  {R[d][1]:<18} {wb:.4f} ({last})  {m:+.4f} | {wb1:.4f} ({last1}) {m1:+.4f}'
              f'{"  grid" if d in g else ""}')

    section('2. Full-sample fits (all grid pairs; in-sample, for coefficients only)')
    for lab, dl in (('PT', False), ('PT-DL', True)):
        P = pairs(W, R, g, dl=dl)
        beta, se, s = fit(P)
        names = ['a', 'b(margin)', 'c(dWbar7)'][:len(beta)]
        print(f'   {lab}: n pairs {len(P)}, total days {sum(p[2] for p in P)}; ' + ', '.join(
            f'{nm} = {100 * bt:+.3f}c/d per $ (SE {100 * sd:.3f})' if nm != 'a' else f'a = {100 * bt:+.3f}c/d (SE {100 * sd:.3f})'
            for nm, bt, sd in zip(names, beta, se)) + f'; resid sd (per-day-weighted) {100 * s:.3f}c/d')
        if not dl:
            b = beta[1]
            mstar = -beta[0] / b if b else float('nan')
            print(f'      implied equilibrium margin a/-b = {mstar:.3f} $/gal; half-life of a margin gap = '
                  f'{math.log(2) / -b if b < 0 else float("nan"):.1f} days (if b < 0)')
    Pall = pairs(W, R, g)
    print('   pairs (start, end, h, margin, rate c/d):')
    for a, b, h, x, y in Pall:
        print(f'      {a} -> {b}  h {h:2d}  m {x[1]:+.3f}  rate {100 * y:+.3f}')

    section('3. Walk-forward, Monday origins -> next Monday (Kalshi KXAAAGASW settlement), errors in cents')
    mons = sorted(d for d in R if R[d][1].startswith('kalshi') and d.weekday() == 0)
    rows = []
    for t in mons:
        T = t + timedelta(days=7)
        if T not in R:
            continue
        P = pairs(W, R, g, end_le=t)
        Pd = pairs(W, R, g, end_le=t, dl=True)
        if len(P) < 4:
            print(f'   {t}: only {len(P)} training pairs, skipped'); continue
        bt, _, _ = fit(P)
        wb, _ = wbar(W, t)
        m = R[t][0] - wb
        f_pt = R[t][0] + 7 * (bt[0] + bt[1] * m)
        f_dl = None
        if len(Pd) >= 5:
            bd, _, _ = fit(Pd)
            wb7, _ = wbar(W, t - timedelta(days=7))
            f_dl = R[t][0] + 7 * (bd[0] + bd[1] * m + bd[2] * (wb - wb7))
        t14 = near(R, t - timedelta(days=14))
        f_tr = R[t][0] + 7 * (R[t][0] - R[t14][0]) / (t - t14).days if t14 else None
        real = R[T][0]
        rows.append((t, T, real, f_pt, f_dl, f_tr, R[t][0], len(P), bt, m))
        print(f'   {t} -> {T}: real {real:.4f} | PT {f_pt:.4f} err {100 * (f_pt - real):+6.2f} (n {len(P)}, '
              f'a {100 * bt[0]:+.2f} b {100 * bt[1]:+.2f}, m {m:+.3f}) | PT-DL '
              + (f'{f_dl:.4f} err {100 * (f_dl - real):+6.2f}' if f_dl else '  -   ')
              + f' | RW err {100 * (R[t][0] - real):+6.2f} | TR ' + (f'err {100 * (f_tr - real):+6.2f}' if f_tr else '-'))
    rm = lambda e: 100 * math.sqrt(sum(x * x for x in e) / len(e)) if e else float('nan')
    e_pt = [r[3] - r[2] for r in rows]; e_rw = [r[6] - r[2] for r in rows]
    e_dl = [r[4] - r[2] for r in rows if r[4]]; e_rw_dl = [r[6] - r[2] for r in rows if r[4]]
    e_tr = [r[5] - r[2] for r in rows if r[5]]; e_pt_tr = [r[3] - r[2] for r in rows if r[5]]
    print(f'   RMSE (n {len(rows)}): PT {rm(e_pt):.2f}c, RW {rm(e_rw):.2f}c; PT closer than RW in '
          f'{sum(abs(a) < abs(b) for a, b in zip(e_pt, e_rw))}/{len(rows)}')
    print(f'   PT-DL (n {len(e_dl)}): {rm(e_dl):.2f}c vs RW {rm(e_rw_dl):.2f}c on the same weeks')
    print(f'   TR (n {len(e_tr)}): {rm(e_tr):.2f}c vs PT {rm(e_pt_tr):.2f}c on the same weeks; PT closer than TR in '
          f'{sum(abs(a) < abs(b) for a, b in zip(e_pt_tr, e_tr))}/{len(e_tr)}')
    mean_e = sum(e_pt) / len(e_pt)
    print(f'   PT mean error (bias) {100 * mean_e:+.2f}c; sigma_7 for probabilities = PT RMSE {rm(e_pt):.2f}c')
    return W, R, g, rm(e_pt) / 100


def frames():
    out = []
    for day in sorted(os.listdir('data/snaps')):
        for f in sorted(glob.glob(f'data/snaps/{day}/*.json.gz')):
            hhmm = os.path.basename(f)[:4]
            ts = datetime(int(day[:4]), int(day[5:7]), int(day[8:10]), int(hhmm[:2]), int(hhmm[2:]), tzinfo=timezone.utc)
            out.append((ts, f))
    return out


def archive(W, R, g, sig7):
    section('4. Archive frames (data/snaps, read-only): PT fair vs the ladder 50% level, last frame of each UTC day')
    print('   origin = latest AAA date d with d 15:00Z <= frame (settled Kalshi D bracket); wholesale strict as of frame date')
    by_day = {}
    for ts, f in frames():
        by_day.setdefault(ts.date(), []).append((ts, f))
    sc = []
    for day in sorted(by_day):
        ts, f = by_day[day][-1]
        ms = json.load(gzip.open(f))['markets']
        known = [d for d in R if datetime(d.year, d.month, d.day, 15, tzinfo=timezone.utc) <= ts]
        t = max(known)
        P = pairs(W, R, g, end_le=t)
        bt, _, _ = fit(P)
        wb, last = wbar(W, ts.date())
        rate = bt[0] + bt[1] * (R[t][0] - wb)
        line = [f'   {ts:%m-%d %H%M}Z origin {t} R {R[t][0]:.4f} Wbar {wb:.3f} (to {last}) rate {100 * rate:+.2f}c/d']
        evs = sorted({m['event'] for m in ms if m.get('series') in ('KXAAAGASW', 'KXAAAGASM', 'KXAAAGASD')})
        for ev in evs:
            tok = ev.split('-')[-1]
            T = datetime.strptime(tok, '%y%b%d').date()
            if T <= t:
                continue
            lad = [(m['strike']['floor'], (m['yb'] + m['ya']) / 2) for m in ms if m.get('event') == ev
                   and m.get('yb') is not None and m.get('ya') is not None and m['ya'] - m['yb'] <= 0.06
                   and m.get('strike', {}).get('floor')]
            x50 = ladder50(lad)
            fair = R[t][0] + (T - t).days * rate
            real = R.get(T)
            tag = ev.replace('K:KXAAAGAS', '')
            if x50 is None:
                line.append(f'{tag}: fair {fair:.4f} mkt -'); continue
            s = f'{tag}: fair {fair:.4f} mkt {x50:.4f} (gap {100 * (fair - x50):+.2f}c)'
            if real:
                s += f' real {real[0]:.4f} errF {100 * (fair - real[0]):+.2f} errM {100 * (x50 - real[0]):+.2f}'
                sc.append((tag, abs(fair - real[0]), abs(x50 - real[0])))
            line.append(s)
        print(' | '.join(line))
    if sc:
        f_rm = math.sqrt(sum(a * a for _, a, _ in sc) / len(sc)); m_rm = math.sqrt(sum(b * b for _, _, b in sc) / len(sc))
        print(f'   scored rows (settled targets): n {len(sc)}; RMSE fair {100 * f_rm:.2f}c vs market {100 * m_rm:.2f}c; '
              f'fair closer in {sum(a < b for _, a, b in sc)}/{len(sc)} (rows share targets: not independent)')


def live(W, R, g, sig7):
    section('5. Live comparison (ladders read 2026-12-15 02:39:33-48Z)')
    rows = list(csv.DictReader(open(f'{D}/kalshi_live_20261215T0239Z.csv')))
    t = date(2026, 12, 14)
    P = pairs(W, R, g, end_le=t)
    bt, se, _ = fit(P)
    # lag1 BRIDGE (sensitivity only, an assumption): DGASNYH for Dec 9-11 is not published until Dec 16. Bridge
    # DGASNYH(d) = DGASNYH(Dec 8) + [F(d) - F(Dec 8)] with NYMEX RBOB front-month levels from other_wholesale_points.csv:
    # F(Dec 9) ~ 2.45 (Trading Economics, rounded "around"), F(Dec 10) = 2.4785 (derived), F(Dec 11) = 2.3563 (S&P settle).
    # F(Dec 8) was not found; TE says Dec 9's 2.45 was "near their lowest level in a week", so F(Dec 8) >= ~2.45. Grid 2.45-2.55.
    F = {date(2026, 12, 9): 2.45, date(2026, 12, 10): 2.4785, date(2026, 12, 11): 2.3563}
    bridges = []
    for f8 in (2.45, 2.50, 2.55):
        vals = [W[date(2026, 12, 7)], W[date(2026, 12, 8)]] + [W[date(2026, 12, 8)] + F[d] - f8 for d in sorted(F)]
        bridges.append((f'lag1 bridged, F(Dec 8) = {f8:.2f} (assumption)', sum(vals) / 5))
    for mode, wb_override in [('strict (headline)', None)] + bridges:
        wb, last = wbar(W, t + timedelta(days=1))  # frame date Dec 15
        if wb_override is not None:
            wb, last = wb_override, 'bridge'
        m = R[t][0] - wb
        rate = bt[0] + bt[1] * m
        print(f'   [{mode}] origin {t} R {R[t][0]:.4f}, Wbar {wb:.4f} ({last}), margin {m:+.4f}, '
              f'a {100 * bt[0]:+.3f} (SE {100 * se[0]:.3f}), b {100 * bt[1]:+.3f} (SE {100 * se[1]:.3f}) c/d per $, n {len(P)}; '
              f'rate {100 * rate:+.3f}c/d')
        for ev, T in (('KXAAAGASD-26DEC15', date(2026, 12, 15)), ('KXAAAGASW-26DEC21', date(2026, 12, 21)),
                      ('KXAAAGASM-26DEC31', date(2026, 12, 31))):
            h = (T - t).days
            mean = R[t][0] + h * rate
            sg = sig7 * math.sqrt(h / 7)
            lad = [(float(r['strike']), (float(r['yes_bid'] or 0) + float(r['yes_ask'] or 1)) / 2) for r in rows
                   if r['ticker'].startswith(ev) and r['yes_bid'] and r['yes_ask'] and float(r['yes_ask']) - float(r['yes_bid']) <= 0.06]
            x50 = ladder50(lad)
            print(f'      {ev} (h {h}d): PT mean {mean:.4f}, sd {100 * sg:.2f}c | ladder 50% {x50:.4f} | gap {100 * (mean - x50):+.2f}c'
                  f' = {(mean - x50) / sg:+.2f} sd')
            # diagnostic (not pre-declared): market-implied normal by probit through the two strikes straddling 50%
            st_ = sorted(lad)
            for (k1, p1), (k2, p2) in zip(st_, st_[1:]):
                if p1 >= 0.5 >= p2 and 0.03 < p2 and p1 < 0.97:
                    z1, z2 = _ninv(1 - p1), _ninv(1 - p2)
                    s_m = (k2 - k1) / (z2 - z1); m_m = k1 - s_m * z1
                    ps = ' '.join(f'{k:.2f}:{1 - Phi((k - mean) / s_m):.3f}' for k, _ in st_)
                    print(f'         diagnostic: market probit ({k1:.2f}/{k2:.2f}) mean {m_m:.4f} sd {100 * s_m:.2f}c; '
                          f'PT mean with the market sd -> P(YES) {ps}')
                    break
            if wb_override is not None:
                continue
            if ev.startswith('KXAAAGASD'):
                print('         (no strike probabilities: the D book is 98/99 vs 1/2, i.e. the Dec 15 print is effectively known to the '
                      'market, and a sqrt-scaled 1-day sd from a weekly RMSE is not a valid 1-day sd)')
                continue
            for r in rows:
                if not r['ticker'].startswith(ev) or not r['yes_bid'] or not r['yes_ask']:
                    continue
                k = float(r['strike']); yb = float(r['yes_bid']); ya = float(r['yes_ask'])
                p = 1 - Phi((k - mean) / sg)
                fy = math.ceil(round(0.07 * 100 * ya * (1 - ya) * 100, 6)) / 100 / 100
                fn = math.ceil(round(0.07 * 100 * yb * (1 - yb) * 100, 6)) / 100 / 100
                print(f'         {k:.3f}: YES {yb:.2f}/{ya:.2f} ({float(r["yes_bid_size"]):g}/{float(r["yes_ask_size"]):g}) mid {(yb + ya) / 2:.3f}'
                      f' | PT P(YES) {p:.3f} | buy YES@ask net {100 * (p - ya - fy):+.1f}c | buy NO@(1-bid) net {100 * ((1 - p) - (1 - yb) - fn):+.1f}c')


def killmap(W, R, g, sig7):
    # For the pre-registered forward test: at which realised AAA values does the frozen R0 PT fair beat the R0 mids on Brier?
    section('6. Forward-test thresholds from the R0 read (frozen PT, strict wholesale, origin Dec 14)')
    rows = list(csv.DictReader(open(f'{D}/kalshi_live_20261215T0239Z.csv')))
    t = date(2026, 12, 14)
    bt, _, _ = fit(pairs(W, R, g, end_le=t))
    wb, _ = wbar(W, t + timedelta(days=1))
    rate = bt[0] + bt[1] * (R[t][0] - wb)
    # strikes: spread <= 6c and mid 5-95c at R0 (W-3.32 excluded: 62/71 on 2x10 lots)
    for ev, T, ks in (('KXAAAGASW-26DEC21', date(2026, 12, 21), (3.28, 3.30, 3.34, 3.36, 3.38, 3.40)),
                      ('KXAAAGASM-26DEC31', date(2026, 12, 31), (3.20, 3.30, 3.40))):
        h = (T - t).days
        mean = R[t][0] + h * rate; sg = sig7 * math.sqrt(h / 7)
        q = {float(r['strike']): (float(r['yes_bid']) + float(r['yes_ask'])) / 2 for r in rows if r['ticker'].startswith(ev)
             and r['yes_bid'] and r['yes_ask'] and float(r['yes_ask']) - float(r['yes_bid']) <= 0.06}
        lad = sorted((k, q[k]) for k in q)
        x50 = ladder50([(k, p) for k, p in lad if p is not None])
        win = []
        x = 3.00
        while x <= 3.60001:
            bp = sum(((1 - Phi((k - mean) / sg)) - (1.0 if x > k else 0.0)) ** 2 for k in ks)
            bm = sum((q[k] - (1.0 if x > k else 0.0)) ** 2 for k in ks)
            win.append((round(x, 4), bp < bm))
            x += 0.0025
        segs, cur = [], None
        for x, w in win:
            if cur is None or cur[2] != w:
                cur = [x, x, w]; segs.append(cur)
            else:
                cur[1] = x
        print(f'   {ev}: PT mean {mean:.4f} sd {100 * sg:.2f}c | ladder 50% {x50:.4f} | point midpoint {(mean + x50) / 2:.4f} '
              f'(realised above it -> PT closer) | 2-sd band [{mean - 2 * sg:.4f}, {mean + 2 * sg:.4f}]')
        print(f'      Brier over strikes {ks}: PT beats mids for realised in ' +
              ', '.join(f'[{a:.4f}, {b:.4f}]' for a, b, w in segs if w) + '; loses in ' +
              ', '.join(f'[{a:.4f}, {b:.4f}]' for a, b, w in segs if not w) + ' (2.5 mill grid; AAA prints to 0.1c)')


if __name__ == '__main__':
    W, R, g, sig7 = main()
    archive(W, R, g, sig7)
    live(W, R, g, sig7)
    killmap(W, R, g, sig7)
