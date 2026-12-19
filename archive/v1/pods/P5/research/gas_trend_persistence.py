# Gas trend-persistence study (P5 research, 2026-12-13). Read-only on data/. Stdlib only. No orders.
#
# Usage, from the repo root:  python3 pods/P5/research/gas_trend_persistence.py
#
# INPUTS
#  1. SETTLED: level brackets (lo, hi] for the AAA U.S. regular average, reconstructed from Kalshi `result` fields read with
#     the public get_market tool on 2026-12-13 22:10-22:19Z (every ticker and result is listed in the report, table 1).
#     Rule (read on every market): YES iff the AAA average is "strictly greater than $x on <date>", so a YES at x and a NO
#     at y give x < level <= y. Midpoints are used as point values; bracket width is propagated by a Monte Carlo draw.
#     The Dec 14 row is NOT settled: it is the live D-26DEC14 ladder at 22:18:12Z (3.4150 93/94, 3.4200 1/2).
#  2. LIVE: KXAAAGASM-26DEC31 quotes from get_market at 2026-12-13T22:18:50Z (3.20, 3.30, 3.400) and get_event_odds at
#     22:17:53Z (3.50). Hard-coded below with their fetched_at; the shell cannot reach Kalshi.
#  3. ARCHIVE: data/snaps/<day>/*.json.gz (engine slow-tick frames), read only, for the market-implied 50% level of the
#     W-26DEC14 and M-26DEC31 ladders over time (series matched exactly, never by prefix).
#
# PRE-DECLARED FAIRS (written before the live M quotes were compared):
#  X0  = midpoint of the live Dec 14 bracket; h = 17 days (Dec 14 -> Dec 31).
#  A: Dec31 ~ N(X0, sA^2),           sA = RMS(weekly change) * sqrt(h/7)        (random walk, zero drift)
#  B: Dec31 ~ N(X0 + phi*r*h, sB^2), phi = AR(1) slope of weekly changes, through the origin;
#                                     r = mean daily change over the last 14 days (Nov 30 -> Dec 14);
#                                     sB = RMS(AR residual) * sqrt(h/7)
#  P(YES at strike x) = 1 - Phi((x - mean) / s). Taker fee = ceil(0.07*C*P*(1-P)) cents on C contracts (C = 100 here).
import glob, gzip, json, math, os, random, statistics as st
from datetime import date

WEEKLY = [  # date, lo, hi, source
    ('2026-10-12', 4.34, 4.36, 'W'), ('2026-10-19', 4.28, 4.30, 'W'), ('2026-10-26', 4.28, 4.30, 'W'),
    ('2026-11-02', 4.16, 4.18, 'W'), ('2026-11-09', 4.00, 4.02, 'W'), ('2026-11-16', 3.80, 3.82, 'W'),
    ('2026-11-23', 3.62, 3.64, 'W'), ('2026-11-30', 3.50, 3.52, 'W'), ('2026-12-07', 3.475, 3.480, 'W+D'),
    ('2026-12-14', 3.415, 3.420, 'LIVE D ladder, unsettled'),
]
DAILY = [
    ('2026-12-07', 3.475, 3.480), ('2026-12-08', 3.455, 3.460), ('2026-12-09', 3.460, 3.465),
    ('2026-12-10', 3.460, 3.465), ('2026-12-11', 3.450, 3.455), ('2026-12-12', 3.430, 3.435),
    ('2026-12-13', 3.420, 3.425), ('2026-12-14', 3.415, 3.420),  # last row live, unsettled
]
LIVE_M = [  # strike, yes_bid, bid_size, yes_ask, ask_size, fetched_at
    (3.20, 0.76, 5787.00, 0.79, 2950.00, '2026-12-13T22:18:50.538Z'),
    (3.30, 0.30, 2046.00, 0.32, 2000.00, '2026-12-13T22:18:50.525Z'),
    (3.40, 0.08, 4103.12, 0.09, 5646.43, '2026-12-13T22:18:50.552Z'),
    (3.50, 0.03, 12608.04, 0.04, 6818.00, '2026-12-13T22:17:53.437Z'),
]
H = 17
C = 100

Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
mid = lambda lo, hi: (lo + hi) / 2


def fee_c(p, c=C):
    return math.ceil(round(0.07 * c * p * (1 - p) * 100, 6)) / 100.0  # dollars on the order


def changes(levels):
    return [b - a for a, b in zip(levels, levels[1:])]


def pearson(x, y):
    mx, my = st.mean(x), st.mean(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x); syy = sum((b - my) ** 2 for b in y)
    return sxy / math.sqrt(sxx * syy)


def ar_origin(d):
    x, y = d[:-1], d[1:]
    phi = sum(a * b for a, b in zip(x, y)) / sum(a * a for a in x)
    res = [b - phi * a for a, b in zip(x, y)]
    n = len(x)
    s2 = sum(r * r for r in res) / (n - 1)
    se = math.sqrt(s2 / sum(a * a for a in x))
    return phi, se, math.sqrt(sum(r * r for r in res) / n), n


def ar_intercept(d):
    x, y = d[:-1], d[1:]
    mx, my = st.mean(x), st.mean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    a0 = my - b * mx
    res = [c - a0 - b * a for a, c in zip(x, y)]
    n = len(x)
    se = math.sqrt(sum(r * r for r in res) / (n - 2) / sxx)
    return a0, b, se, n


def section(t):
    print('\n## ' + t)


def main():
    random.seed(20261213)
    section('1. Level series (midpoints of settled brackets; last row live)')
    lv = [mid(lo, hi) for _, lo, hi, _ in WEEKLY]
    for (d, lo, hi, s), m in zip(WEEKLY, lv):
        print(f'{d}  ({lo:.3f}, {hi:.3f}]  mid {m:.4f}  {s}')
    dw = changes(lv)
    print('weekly changes (c):', ' '.join(f'{100 * x:+.2f}' for x in dw))
    dl = [mid(lo, hi) for _, lo, hi in DAILY]
    dd = changes(dl)
    print('daily changes Dec 7->14 (c):', ' '.join(f'{100 * x:+.2f}' for x in dd))

    section('2. Persistence of weekly changes')
    for label, d in (('settled only (Oct 12 - Dec 7)', dw[:-1]), ('incl. live Dec 14', dw)):
        n = len(d)
        r1 = pearson(d[:-1], d[1:])
        phi0, se0, rms_res0, m0 = ar_origin(d)
        a0, b1, se1, m1 = ar_intercept(d)
        print(f'[{label}] n changes {n}, mean {100 * st.mean(d):+.2f}c/wk, sd {100 * st.stdev(d):.2f}c, '
              f'RMS {100 * math.sqrt(sum(x * x for x in d) / n):.2f}c')
        print(f'   lag-1 Pearson r = {r1:+.3f} (n pairs {n - 1}; naive SE 1/sqrt(n) = {1 / math.sqrt(n - 1):.2f})')
        print(f'   AR through origin: phi = {phi0:.3f} (SE {se0:.3f}), residual RMS {100 * rms_res0:.2f}c, pairs {m0}')
        print(f'   AR with intercept: a = {100 * a0:+.2f}c, b = {b1:+.3f} (SE {se1:.3f}), pairs {m1}')
    # bracket quantisation: redraw every level uniformly inside its bracket
    rs, phis = [], []
    for _ in range(5000):
        L = [random.uniform(lo, hi) for _, lo, hi, _ in WEEKLY]
        d = changes(L)
        rs.append(pearson(d[:-1], d[1:])); phis.append(ar_origin(d)[0])
    rs.sort(); phis.sort()
    q = lambda a, p: a[int(p * (len(a) - 1))]
    print(f'   bracket-width MC (5000 draws, incl. Dec 14): r 5/50/95% = {q(rs, .05):+.3f}/{q(rs, .5):+.3f}/{q(rs, .95):+.3f}; '
          f'phi 5/50/95% = {q(phis, .05):.3f}/{q(phis, .5):.3f}/{q(phis, .95):.3f}')

    section('3. One-week-ahead out-of-sample check (leave-one-out phi, origin AR)')
    d = dw
    e_rw, e_ar = [], []
    for t in range(1, len(d)):
        x = [d[i] for i in range(len(d) - 1) if i + 1 != t]
        y = [d[i + 1] for i in range(len(d) - 1) if i + 1 != t]
        phi = sum(a * b for a, b in zip(x, y)) / sum(a * a for a in x)
        e_rw.append(d[t]); e_ar.append(d[t] - phi * d[t - 1])
        print(f'   target {WEEKLY[t + 1][0]}: actual {100 * d[t]:+6.2f}c  RW err {100 * d[t]:+6.2f}  '
              f'AR(phi_loo={phi:.2f}) err {100 * (d[t] - phi * d[t - 1]):+6.2f}')
    rm = lambda e: 100 * math.sqrt(sum(x * x for x in e) / len(e))
    print(f'   RMSE: random walk {rm(e_rw):.2f}c, AR {rm(e_ar):.2f}c, n = {len(e_rw)}')
    wins = sum(abs(b) < abs(a) for a, b in zip(e_rw, e_ar))
    print(f'   AR closer than RW in {wins}/{len(e_rw)} weeks')

    section('4. Horizon ~17 days: realised 2-week-ahead vs prior 2-week change (overlapping, same regime)')
    rows = []
    for t in range(2, len(lv) - 2):
        prior = lv[t] - lv[t - 2]; fut = lv[t + 2] - lv[t]
        rows.append((WEEKLY[t][0], prior, fut))
        print(f'   from {WEEKLY[t][0]}: prior 2wk {100 * prior:+6.2f}c  next 2wk {100 * fut:+6.2f}c  ratio {fut / prior if prior else float("nan"):+.2f}')
    ratio = sum(p * f for _, p, f in rows) / sum(p * p for _, p, f in rows)
    print(f'   origin slope next2wk ~ prior2wk = {ratio:.3f}, n = {len(rows)} (overlapping windows, effective n ~ {len(rows) // 2})')

    section('5. Fairs for KXAAAGASM-26DEC31 (Dec 31 AAA value), pre-declared rules')
    X0 = mid(DAILY[-1][1], DAILY[-1][2])
    phi0, se0, rms_res, _ = ar_origin(dw)
    rms_w = math.sqrt(sum(x * x for x in dw) / len(dw))
    r = (lv[-1] - lv[-3]) / 14
    sA = rms_w * math.sqrt(H / 7); sB = rms_res * math.sqrt(H / 7)
    mA = X0; mB = X0 + phi0 * r * H
    print(f'   X0 {X0:.4f}; h {H} d; recent rate r {100 * r:+.3f}c/day (Nov 30 -> Dec 14)')
    print(f'   A: mean {mA:.4f}, sd {100 * sA:.2f}c   |  B: phi {phi0:.3f}, drift {100 * phi0 * r * H:+.2f}c, mean {mB:.4f}, sd {100 * sB:.2f}c')
    # daily-sigma variant (diagnostic only, not a pre-declared fair)
    sd_d = st.stdev(dd)
    print(f'   diagnostic: daily changes Dec 7-14 mean {100 * st.mean(dd):+.3f}c sd {100 * sd_d:.3f}c (n {len(dd)}); '
          f'iid sqrt(17) scaling -> {100 * sd_d * math.sqrt(H):.2f}c')
    # market-implied normal from the two near-money mids (probit through 3.20 and 3.30)
    z = lambda p: _ninv(p)
    p20 = (LIVE_M[0][1] + LIVE_M[0][3]) / 2; p30 = (LIVE_M[1][1] + LIVE_M[1][3]) / 2
    s_m = 0.10 / (z(1 - p30) - z(1 - p20)); m_m = 3.20 - s_m * z(1 - p20)
    print(f'   market-implied (probit through 3.20 and 3.30 mids): mean {m_m:.4f}, sd {100 * s_m:.2f}c, '
          f'implied drift {100 * (m_m - X0):+.2f}c = {100 * (m_m - X0) / H:+.3f}c/day')
    print('\n   | strike | YES bid (size) / ask (size) | fetched_at | mid | fair A | fair B | B edge YES@ask | B edge NO@1-bid | fee/ct @C=100 |')
    for k, yb, ybs, ya, yas, fa in LIVE_M:
        pa = 1 - Phi((k - mA) / sA); pb = 1 - Phi((k - mB) / sB)
        m = (yb + ya) / 2
        ey = pb - ya; en = (1 - pb) - (1 - yb)
        fy = fee_c(ya) / C; fn = fee_c(1 - yb) / C
        print(f'   | {k:.2f} | {yb:.2f} ({ybs:g}) / {ya:.2f} ({yas:g}) | {fa} | {m:.3f} | {pa:.3f} | {pb:.3f} | '
              f'{100 * (ey - fy):+.1f}c | {100 * (en - fn):+.1f}c | {100 * fy:.0f}c / {100 * fn:.0f}c |')

    section('6. Archive: market-implied 50% level of W-26DEC14 and M-26DEC31 by day (last frame of each day)')
    for day in sorted(os.path.basename(p) for p in glob.glob('data/snaps/*') if os.path.isdir(p)):
        files = sorted(glob.glob(f'data/snaps/{day}/*.json.gz'))
        if not files:
            continue
        for f in (files[0], files[-1]):
            ms = json.load(gzip.open(f))['markets']
            out = []
            for ser, ev in (('KXAAAGASW', 'K:KXAAAGASW-26DEC14'), ('KXAAAGASM', 'K:KXAAAGASM-26DEC31'),
                            ('KXAAAGASD', None)):
                lad = [m for m in ms if m.get('series') == ser and (ev is None or m.get('event') == ev)
                       and m.get('yb') is not None and m.get('ya') is not None and m['ya'] - m['yb'] <= 0.06]
                if ev is None:
                    evs = sorted({m['event'] for m in lad})
                    if not evs:
                        out.append('D -'); continue
                    lad = [m for m in lad if m['event'] == evs[0]]
                    tag = 'D ' + evs[0].split('-')[-1]
                else:
                    tag = ser[-1]
                pts = sorted((m['strike']['floor'], (m['yb'] + m['ya']) / 2) for m in lad if m.get('strike', {}).get('floor'))
                x50 = None
                for (k1, p1), (k2, p2) in zip(pts, pts[1:]):
                    if p1 >= 0.5 >= p2 and p1 != p2:
                        x50 = k1 + (p1 - 0.5) / (p1 - p2) * (k2 - k1)
                        break
                out.append(f'{tag} {x50:.4f} ({len(pts)} strikes)' if x50 else f'{tag} no crossing ({len(pts)} strikes)')
            print(f'   {day} {os.path.basename(f)[:4]}Z: ' + ' | '.join(out))


def backcast():
    # Fair-B MEAN with only information settled before the market frame (phi from weekly changes settled by then,
    # r = (last settled Monday - the Monday two weeks earlier)/14, X0 = latest settled daily/weekly value).
    section('7. Backcast: fair-B mean (as-of info only) vs the market 50% level in the same frame')
    lv = {d: mid(lo, hi) for d, lo, hi, _ in WEEKLY}
    dl = {d: mid(lo, hi) for d, lo, hi in DAILY}
    mons = [d for d, *_ in WEEKLY]

    def fb(asof_mon, x0, h):
        i = mons.index(asof_mon)
        L = [lv[m] for m in mons[:i + 1]]
        phi = ar_origin(changes(L))[0]
        r = (L[-1] - L[-3]) / 14
        return phi, r, x0 + phi * r * h
    cases = [  # label, as-of Monday, X0 (settled), horizon days, market 50% level, market source, realised
        ('W-26DEC07 from Dec 1', '2026-11-30', lv['2026-11-30'], 7, 3.5013,
         'MACRO-008 doc, Dec 2 00:09-01:41Z probit mean 3.5008-3.5018 (not re-read)', lv['2026-12-07']),
        ('W-26DEC14 from Dec 8 settle', '2026-12-07', dl['2026-12-08'], 6, 3.4365, 'snap 12-09 0136Z (sec. 6)',
         lv['2026-12-14']),
        ('W-26DEC14 from Dec 10 settle', '2026-12-07', dl['2026-12-10'], 4, 3.4299, 'snap 12-10 2356Z (sec. 6)',
         lv['2026-12-14']),
        ('M-26DEC31 from Dec 8 settle', '2026-12-07', dl['2026-12-08'], 23, 3.4019, 'snap 12-09 0136Z (sec. 6)', None),
        ('M-26DEC31 from Dec 10 settle', '2026-12-07', dl['2026-12-10'], 21, 3.3583, 'snap 12-10 2356Z (sec. 6)', None),
    ]
    for lab, mon, x0, h, mkt, src, real in cases:
        phi, r, m = fb(mon, x0, h)
        tail = (f'realised {real:.4f}: fairB err {100 * (m - real):+.2f}c, market err {100 * (mkt - real):+.2f}c'
                if real is not None else 'unsettled (Dec 31)')
        print(f'   {lab}: X0 {x0:.4f}, phi {phi:.3f}, r {100 * r:+.3f}c/d, h {h}d -> fairB {m:.4f} | market {mkt:.4f} '
              f'[{src}] | {tail}')


def _ninv(p):
    lo, hi = -10.0, 10.0
    for _ in range(100):
        m = (lo + hi) / 2
        if Phi(m) < p:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def sensitivity():
    section('8. Specification sensitivity of the Dec 31 mean (not pre-declared; shows model uncertainty)')
    lv = [mid(lo, hi) for _, lo, hi, _ in WEEKLY]
    d = changes(lv)
    X0 = lv[-1]
    a0, b1, _, _ = ar_intercept(d)
    k = H / 7
    cum, prev, j = 0.0, d[-1], 0
    while j < k:
        nxt = a0 + b1 * prev
        cum += nxt * min(1.0, k - j); prev = nxt; j += 1
    print(f'   AR with intercept iterated {k:.2f} wk: drift {100 * cum:+.2f}c -> mean {X0 + cum:.4f}')
    for lab, r in (('last 1 wk rate', (lv[-1] - lv[-2]) / 7), ('last 2 wk rate', (lv[-1] - lv[-3]) / 14),
                   ('daily Dec 7-14 rate', (DAILY[-1][1] + DAILY[-1][2] - DAILY[0][1] - DAILY[0][2]) / 2 / 7),
                   ('last 4 wk rate', (lv[-1] - lv[-5]) / 28)):
        for phi in (0.5, 0.87, 1.0):
            print(f'   {lab} {100 * r:+.3f}c/d x phi {phi:.2f}: mean {X0 + phi * r * H:.4f}')


if __name__ == '__main__':
    main()
    backcast()
    sensitivity()
