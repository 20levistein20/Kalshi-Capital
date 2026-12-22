#!/usr/bin/env python3
"""OVERREACT-815 (proxy half): how stable is the TRUE vol ratio of a related pair, from 30 days of hourly perp candles?

READ-ONLY on data/cache/perp_candles.json.  No network, no writes, no credentials, no Kalshi tool.  Deterministic (bootstrap draws use
numpy RandomState(815)).   Run:  python3 -I research/notes/overreact-815-proxy.py     (needs numpy)

PRE-DECLARATIONS (fixed in this header before any output was read; nothing is tuned on outcomes):
  * pairs: WTI/Brent (KXWTIFUTURE / KXBRENTFUTURE), gold/silver (KXGOLDPERP / KXSILVERPERP), copper/gold (KXCOPPERPERP / KXGOLDPERP).
  * a return = log of two CONSECUTIVE hourly candle closes (ts = END label), as v7_asof of research/notes/ladderfair-108-vrp-2026-12-22.py.
    BAD PRINTS: any hour with |return| > 5% in either asset of the pair is dropped from BOTH series of that pair (Brent 2026-11-24 22:00Z -10.8% and the
    reversal; LADDERFAIR crude-vol note).  The count dropped is printed.
  * vol ratio of a window:  ell = ln( sqrt(mean r_A^2) / sqrt(mean r_B^2) ), each asset over ITS OWN returns in the window (per-hour vols, so windows of
    different length compare).  Anchor = ell over the trailing 7 calendar days at the decision time t (the "trailing 7-day realised ratio").
  * decision times: t = T - h, h in {8, 4} hours, T = the settle on the hourly grid: 22:00Z for all, except WTI = 19:00Z (hourly proxy for the 19:30Z ICE
    settle that LADDERFAIR-104 assumes, UNVERIFIED).  Two modes for the WTI/Brent pair: MATCHED = each asset has h hours to ITS settle (WTI decision t = 19:00-h,
    Brent decision 22:00-h: the two legs are 3 h apart in clock time and cannot be sent as a set); CLOCK = one decision time t = 19:00-h for both
    (the only tradeable-as-a-set version; Brent then has h+3 hours left).  Other pairs have one T so the modes coincide.
  * e = ell(fwd window (t,T]) - ell(anchor at t).  Gaussian sampling noise of ell over a window of n_A / n_B returns with hourly correlation rho:
    var = 0.25*(2/n_A + 2/n_B - 4 rho^2 n_ov/(n_A n_B)).  EMPIRICAL noise: split the same window's returns into odd and even clock hours; the two halves share the
    latent vol state, so var(ell_odd - ell_even)/4 is the sampling variance of the full-window ell (fat tails and cross-asset correlation included).
    latent var of e = var(e) - noise_fwd - noise_anchor; reported with both noise estimates (they bracket it).
  * COST-DERIVED SIGNAL THRESHOLD theta = 0.11 in ln-ratio (declared BEFORE reading any outcome): a body bracket of half-width a = 1 sd has dP/dln(sd) = 0.484 and
    two brackets (rich short, cheap long) cost 2 x 2.6c friction (research/ideas/LADDERFAIR-108.md: fees 1.3c + spread 1.3c per bracket) -> 5.2c / 0.484 = 10.7% -> 0.11.
  * PROXY PAIR TRADE (no ladder prices exist for the 30 days): a bracket on asset i is priced at its fair probability under sd = V7_i (trailing 7-day hourly vol) times
    the horizon, PLUS 2.6c friction, half-width 1 sd; outcome from the perp close at T.  This prices NO mispricing, so its mean is the pure friction and its sd is the
    sd that the power calculation needs.  It is not evidence of edge.
"""
import datetime
import json
import math
import os
import sys

import numpy as np
from math import erf, sqrt

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
UTC = datetime.timezone.utc
HRS = 8760.0
BADRET = 0.05
THETA = 0.11
FRIC = 0.026
RNG = np.random.RandomState(815)
NBOOT = 4000
import argparse
_ap = argparse.ArgumentParser()
_ap.add_argument('--asof', type=float, default=None, help='re-test: a later data cut (epoch s); the default reproduces the committed .out.txt')
_args = _ap.parse_args()
ASOF = _args.asof if _args.asof else 1797913601.0
CAND = {k: [c for c in v if c[0] <= ASOF] for k, v in json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))['candles'].items()}
PAIRS = [('WTI/Brent', 'KXWTIFUTURE', 'KXBRENTFUTURE'), ('gold/silver', 'KXGOLDPERP', 'KXSILVERPERP'), ('copper/gold', 'KXCOPPERPERP', 'KXGOLDPERP')]
NAME = {'KXWTIFUTURE': 'WTI', 'KXBRENTFUTURE': 'Brent', 'KXGOLDPERP': 'gold', 'KXSILVERPERP': 'silver', 'KXCOPPERPERP': 'copper'}


def out(*a):
    print(*a)


def iso(ts):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')


def Phi(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def hourly_returns(p):
    d = {int(c[0]): float(c[4]) for c in CAND[p]}
    return {t: math.log(d[t] / d[t - 3600]) for t in d if (t - 3600) in d and d[t] > 0 and d[t - 3600] > 0}, d


RET = {}
CLOSE = {}
for _, a, b in PAIRS:
    for p in (a, b):
        if p not in RET:
            RET[p], CLOSE[p] = hourly_returns(p)


def pair_returns(a, b):
    """returns dicts for a and b with bad-print hours removed from both; also the matched hours' correlation"""
    ra, rb = dict(RET[a]), dict(RET[b])
    bad = [t for t in set(ra) | set(rb) if abs(ra.get(t, 0.0)) > BADRET or abs(rb.get(t, 0.0)) > BADRET]
    for t in bad:
        ra.pop(t, None)
        rb.pop(t, None)
    common = sorted(set(ra) & set(rb))
    rho = float(np.corrcoef([ra[t] for t in common], [rb[t] for t in common])[0, 1])
    return ra, rb, sorted(bad), common, rho


def win(r, t0, t1):
    """returns (ts, value) with ts in (t0, t1], sorted"""
    return sorted((t, v) for t, v in r.items() if t0 < t <= t1)


def ell_of(wa, wb, common=True):
    """ln(vol_A/vol_B) per hour from two lists of (ts, ret); None if either has no variance.  common=True keeps only hours present in BOTH lists
    (so copper, which has no 23:00-00:00Z candles, is compared with gold on the same hours); the WTI/Brent MATCHED forward windows differ in clock time by
    construction and use common=False (each asset over its own window)."""
    if common:
        ka = set(t for t, _ in wa) & set(t for t, _ in wb)
        wa = [x for x in wa if x[0] in ka]
        wb = [x for x in wb if x[0] in ka]
    if not wa or not wb:
        return None
    va = sum(v * v for _, v in wa) / len(wa)
    vb = sum(v * v for _, v in wb) / len(wb)
    if va <= 0 or vb <= 0:
        return None
    return 0.5 * (math.log(va) - math.log(vb))


def gauss_noise(na, nb, nov, rho):
    if na < 1 or nb < 1:
        return float('nan')
    return 0.25 * (2.0 / na + 2.0 / nb - 4.0 * rho * rho * nov / (na * nb))


def parity(w, k):
    return [(t, v) for t, v in w if (t // 3600) % 2 == k]


def odd_even_noise(wa, wb, common=True):
    """var(ell_odd - ell_even)/4 for one window (single draw: the SQUARED difference over 4 is an unbiased one-sample estimator of the noise variance)"""
    e0 = ell_of(parity(wa, 0), parity(wb, 0), common)
    e1 = ell_of(parity(wa, 1), parity(wb, 1), common)
    if e0 is None or e1 is None:
        return None
    return (e0 - e1) ** 2 / 4.0


def boot_ci(x, f, n=NBOOT, block=1):
    """percentile 95% interval of statistic f over resamples of the list x (moving blocks of `block` consecutive items), clusters = dates"""
    x = list(x)
    m = len(x)
    if m < 6:
        return (float('nan'), float('nan'))
    vals = []
    for _ in range(n):
        idx = []
        while len(idx) < m:
            s = RNG.randint(0, m - block + 1)
            idx.extend(range(s, s + block))
        idx = idx[:m]
        v = f([x[i] for i in idx])
        if v == v:
            vals.append(v)
    if len(vals) < 100:
        return (float('nan'), float('nan'))
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


def fm(x, nd=3):
    return '  n/a' if x is None or x != x else ('%+.' + str(nd) + 'f') % x


# ============================================================ 0. audit
out('=' * 112)
out('0. DATA AUDIT (hourly candles, ts = END label; returns only between consecutive hours; bad prints dropped from both series of a pair)')
PR = {}
for nm, a, b in PAIRS:
    ra, rb, bad, common, rho = pair_returns(a, b)
    PR[nm] = (ra, rb, rho)
    xa = np.array([ra[t] for t in common])
    xb = np.array([rb[t] for t in common])
    k = lambda x: float(((x - x.mean()) ** 4).mean() / x.var() ** 2)
    out('%-12s returns %s %d, %s %d, matched %d (%s to %s); bad-print hours dropped %d %s; hourly corr rho %.3f; kurtosis %s %.1f, %s %.1f; 30d per-hour vol x sqrt(8760): %s %.3f, %s %.3f; ln ratio over all matched %+.3f' % (
        nm, NAME[a], len(ra), NAME[b], len(rb), len(common), iso(common[0]), iso(common[-1]), len(bad), ('(' + ', '.join(iso(t) for t in bad) + ')') if bad else '', rho,
        NAME[a], k(xa), NAME[b], k(xb), NAME[a], float(np.sqrt((xa ** 2).mean() * HRS)), NAME[b], float(np.sqrt((xb ** 2).mean() * HRS)),
        0.5 * math.log((xa ** 2).mean() / (xb ** 2).mean())))

# decision grid: weekday settle dates with a full 7-day history
d0 = datetime.date(2026, 11, 30)
d1 = (datetime.datetime.fromtimestamp(ASOF, UTC) - datetime.timedelta(hours=23)).date()      # last settle date whose 22:00Z close is inside the cut (default: 2026-12-21)
DATES = [d0 + datetime.timedelta(days=k) for k in range((d1 - d0).days + 1) if (d0 + datetime.timedelta(days=k)).weekday() < 5]
out('settle dates used (weekdays): %d from %s to %s' % (len(DATES), DATES[0], DATES[-1]))


def Tof(p, d):
    hh = 19 if p == 'KXWTIFUTURE' else 22
    return int(datetime.datetime(d.year, d.month, d.day, hh, tzinfo=UTC).timestamp())


# ============================================================ 1. stability of the true ratio: the 7-day anchor path and the daily ratio
out('=' * 112)
out('1. HOW MUCH DOES THE TRAILING 7-DAY REALISED RATIO MOVE?   ell7(d) = ln vol ratio over the 7 calendar days ending at the 22:00Z session close of date d')
out('(per-hour vols; the number the implied ratio r_t is asked to be compared with).  mean / sd / min / max over the %d dates, and the 1-day and 5-day change in ell7.' % len(DATES))
ELL7 = {}
for nm, a, b in PAIRS:
    ra, rb, rho = PR[nm]
    xs = []
    for d in DATES:
        T = int(datetime.datetime(d.year, d.month, d.day, 22, tzinfo=UTC).timestamp())
        e = ell_of(win(ra, T - 7 * 86400, T), win(rb, T - 7 * 86400, T))
        xs.append(e)
    ELL7[nm] = xs
    x = np.array(xs)
    ch1 = np.diff(x)
    ch5 = x[5:] - x[:-5]
    out('%-12s ell7 mean %+.3f (ratio %.2f) sd %.3f min %+.3f max %+.3f | 1-day change sd %.3f (max |.| %.3f) | 5-day change sd %.3f (max |.| %.3f)' % (
        nm, x.mean(), math.exp(x.mean()), x.std(ddof=1), x.min(), x.max(), ch1.std(ddof=1), np.abs(ch1).max(), ch5.std(ddof=1), np.abs(ch5).max()))
    out('             path: ' + ' '.join('%+.2f' % v for v in x))

# daily session windows: returns with end ts in (22:00 prev day, 22:00 day]
out('')
out('DAILY SESSION RATIO  ell_d = ln vol ratio over one session (22:00Z to 22:00Z, weekdays); variance decomposition and AR(1) of the LATENT ratio')
out('(total var = latent var + sampling noise; noise by two routes: Gaussian formula and odd/even-hour split of the same sessions; latent AR(1) from the autocovariances:')
out(' gamma_k = var_latent * phi^k for k >= 1, so phi = gamma_2/gamma_1 and var_latent = gamma_1/phi; half-life = ln 0.5 / ln phi days; 95% interval by moving-block bootstrap, block = 3 sessions)')
SESS = {}
for nm, a, b in PAIRS:
    ra, rb, rho = PR[nm]
    rows = []
    d = datetime.date(2026, 11, 23)
    while d <= d1:
        if d.weekday() < 5:
            T = int(datetime.datetime(d.year, d.month, d.day, 22, tzinfo=UTC).timestamp())
            wa, wb = win(ra, T - 86400, T), win(rb, T - 86400, T)
            if len(wa) >= 12 and len(wb) >= 12:
                e = ell_of(wa, wb)
                nov = len(set(t for t, _ in wa) & set(t for t, _ in wb))
                rows.append((d, e, gauss_noise(len(wa), len(wb), nov, rho), odd_even_noise(wa, wb), len(wa), len(wb)))
        d += datetime.timedelta(days=1)
    SESS[nm] = rows
    e = np.array([r[1] for r in rows])
    tot = float(e.var(ddof=1))
    ng = float(np.mean([r[2] for r in rows]))
    ne = float(np.mean([r[3] for r in rows if r[3] is not None]))
    em = e - e.mean()
    g = lambda k, x=em: float(np.mean(x[k:] * x[:len(x) - k]))
    g1, g2, g3 = g(1), g(2), g(3)
    phi = g2 / g1 if g1 > 0 else float('nan')

    def phi_of(x):
        x = np.array(x) - np.mean(x)
        c1 = float(np.mean(x[1:] * x[:-1]))
        c2 = float(np.mean(x[2:] * x[:-2]))
        return c2 / c1 if c1 > 0 and 0 < c2 / c1 < 1 else float('nan')
    ci_phi = boot_ci(list(e), phi_of, block=3)
    lat_g = (g1 / phi) if (phi == phi and 0 < phi < 1) else float('nan')
    out('%-12s sessions %d | mean ell %+.3f | total var %.4f (sd %.3f) | noise var: Gaussian %.4f (sd %.3f), odd/even %.4f (sd %.3f) | latent var = total - noise: %.4f (sd %.3f) .. %.4f (sd %.3f)' % (
        nm, len(rows), e.mean(), tot, math.sqrt(tot), ng, math.sqrt(ng), ne, math.sqrt(ne), max(tot - ne, 0), math.sqrt(max(tot - ne, 0)), max(tot - ng, 0), math.sqrt(max(tot - ng, 0))))
    out('             autocov gamma1 %+.5f gamma2 %+.5f gamma3 %+.5f | phi=g2/g1 %s (95%% %s..%s) | latent var from gamma1/phi %s | half-life %s days' % (
        g1, g2, g3, fm(phi), fm(ci_phi[0], 2), fm(ci_phi[1], 2), fm(lat_g, 4), fm(math.log(0.5) / math.log(phi), 1) if phi == phi and 0 < phi < 1 else 'not identified'))
    out('             lag-1 autocorrelation of ell_d %.2f (95%% bootstrap %s..%s); share of sessions with |ell_d - mean| > %.2f: %.2f' % (
        g1 / em.var(), *[fm(v, 2) for v in boot_ci(list(e), lambda x: float(np.corrcoef(np.array(x)[1:], np.array(x)[:-1])[0, 1]), block=3)], THETA, float(np.mean(np.abs(em) > THETA))))

# ============================================================ 2. forecast error of the 7-day anchor at the decision times
out('=' * 112)
out('2. DECISION-TIME FORECAST ERROR OF THE 7-DAY ANCHOR:  e = ell(fwd (t,T]) - ell(anchor at t),  t = T - h')
out('Questions: (a) bias (mean e: intraday seasonality / settle-clock mismatch), (b) sd(e) against the sampling noise of the window (so how much is latent variation = the part a')
out('rational market ratio could differ from the anchor with NO mispricing), (c) how often |e - mean| > theta = %.2f purely from that.' % THETA)
FWD = {}


def build(nm, a, b, h, mode):
    ra, rb, rho = PR[nm]
    own = (nm == 'WTI/Brent')          # the two forward windows end at different clock times: each asset over its own window
    out_rows = []
    for d in DATES:
        Ta, Tb = Tof(a, d), Tof(b, d)
        ta = Ta - h * 3600
        tb = (Tb - h * 3600) if mode == 'MATCHED' else ta
        fa, fb = win(ra, ta, Ta), win(rb, tb, Tb)
        aa, ab = win(ra, ta - 7 * 86400, ta), win(rb, tb - 7 * 86400, tb)
        if len(aa) < 80 or len(ab) < 80 or len(fa) < max(2, h // 2) or len(fb) < max(2, h // 2):
            continue
        ef, ea = ell_of(fa, fb, common=not own), ell_of(aa, ab)
        # same-window anchor: trailing 7 days, only the hours of the day that the forward window covers (own hour set per asset)
        ha = set((t // 3600) % 24 for t, _ in fa)
        hb = set((t // 3600) % 24 for t, _ in fb)
        sa = [x for x in aa if (x[0] // 3600) % 24 in ha]
        sb = [x for x in ab if (x[0] // 3600) % 24 in hb]
        es = ell_of(sa, sb, common=not own) if len(sa) >= 8 and len(sb) >= 8 else None
        if ef is None or ea is None or es is None:
            continue
        nov = len(set(t for t, _ in fa) & set(t for t, _ in fb))
        nova = len(set(t for t, _ in aa) & set(t for t, _ in ab))
        nz_g = gauss_noise(len(fa), len(fb), nov, rho)
        nz_e = odd_even_noise(fa, fb, common=not own)
        na_g = gauss_noise(len(aa), len(ab), nova, rho)
        ns_g = gauss_noise(len(sa), len(sb), len(set(t for t, _ in sa) & set(t for t, _ in sb)), rho)
        ca, cb = win(ra, ta - 86400, ta), win(rb, tb - 86400, tb)
        rec = ell_of(ca, cb) if len(ca) >= 10 and len(cb) >= 10 else None
        out_rows.append(dict(d=d, ef=ef, ea=ea, es=es, e=ef - ea, e_sw=ef - es, nz_g=nz_g, nz_e=nz_e, na_g=na_g, ns_g=ns_g, nf=(len(fa), len(fb)), rec=rec, ta=ta, tb=tb, Ta=Ta, Tb=Tb))
    return out_rows


for nm, a, b in PAIRS:
    for mode in (('MATCHED', 'CLOCK') if nm == 'WTI/Brent' else ('MATCHED',)):
        for h in (8, 4):
            rows = build(nm, a, b, h, mode)
            FWD[(nm, mode, h)] = rows
            e = np.array([r['e'] for r in rows])
            if len(e) < 6:
                out('%-12s %-7s h=%d: only %d dates' % (nm, mode, h, len(e)))
                continue
            vt = float(e.var(ddof=1))
            nzg = float(np.mean([r['nz_g'] for r in rows])) + float(np.mean([r['na_g'] for r in rows]))
            nze = float(np.mean([r['nz_e'] for r in rows if r['nz_e'] is not None])) + float(np.mean([r['na_g'] for r in rows]))
            lat_hi = math.sqrt(max(vt - nzg, 0.0))
            lat_lo = math.sqrt(max(vt - nze, 0.0))
            ci_mean = boot_ci(list(e), lambda x: float(np.mean(x)))
            share = float(np.mean(np.abs(e - e.mean()) > THETA))
            out('%-12s %-7s h=%d | dates %2d | ALL-HOURS anchor: mean e %+.3f [%s..%s] | sd(e) %.3f | noise sd: Gaussian %.3f, odd/even %.3f | latent sd %.3f (odd/even) .. %.3f (Gaussian) | share |e|>%.2f: %.2f (|e-mean|>%.2f: %.2f)' % (
                nm, mode, h, len(e), e.mean(), fm(ci_mean[0], 2), fm(ci_mean[1], 2), math.sqrt(vt), math.sqrt(nzg), math.sqrt(nze), lat_lo, lat_hi,
                THETA, float(np.mean(np.abs(e) > THETA)), THETA, share))
            esw = np.array([r['e_sw'] for r in rows])
            vs = float(esw.var(ddof=1))
            nsw_g = float(np.mean([r['nz_g'] for r in rows])) + float(np.mean([r['ns_g'] for r in rows]))
            nsw_e = float(np.mean([r['nz_e'] for r in rows if r['nz_e'] is not None])) + float(np.mean([r['ns_g'] for r in rows]))
            ci_sw = boot_ci(list(esw), lambda x: float(np.mean(x)))
            out('%-12s %-7s h=%d |          | SAME-WINDOW anchor (7 d, same hours of day): mean e %+.3f [%s..%s] | sd(e) %.3f | noise sd: Gaussian %.3f, odd/even %.3f | latent sd %.3f .. %.3f | share |e|>%.2f: %.2f' % (
                nm, mode, h, esw.mean(), fm(ci_sw[0], 2), fm(ci_sw[1], 2), math.sqrt(vs), math.sqrt(nsw_g), math.sqrt(nsw_e),
                math.sqrt(max(vs - nsw_e, 0.0)), math.sqrt(max(vs - nsw_g, 0.0)), THETA, float(np.mean(np.abs(esw) > THETA))))

# ============================================================ 3. does a deviation of a RECENT ratio from the anchor revert (the 'overreaction' reading of r_t)?
out('=' * 112)
out('3. MEAN REVERSION OF A RECENT-RATIO DEVIATION.  If the market ratio r_t simply tracked the last 24 h (a proxy for an overreacting ladder), does the forward ratio come back to the anchor?')
out('s = ell(trailing 24 h) - ell(anchor 7 d);  e = ell(fwd) - ell(anchor).  OLS e = a + b*s.  b = 1: the deviation is information (persists); b = 0: it is noise (full reversion).')
out('The 95%% interval resamples dates (clusters).  Two-sided signal rule |s| > theta = %.2f: mean of -sign(s)*e = the move TOWARD the anchor (positive = reversion), n signals.' % THETA)
for key in FWD:
    nm, mode, h = key
    rows = [r for r in FWD[key] if r['rec'] is not None]
    if len(rows) < 8:
        continue
    s = np.array([r['rec'] - r['ea'] for r in rows])
    e = np.array([r['e'] for r in rows])

    def slope(idx, s=s, e=e):
        ss, ee = s[idx], e[idx]
        v = ss.var()
        return float(np.cov(ss, ee, bias=True)[0, 1] / v) if v > 0 else float('nan')
    b = slope(np.arange(len(s)))
    vals = []
    for _ in range(NBOOT):
        idx = RNG.randint(0, len(s), len(s))
        v = slope(idx)
        if v == v:
            vals.append(v)
    lo, hi = np.percentile(vals, 2.5), np.percentile(vals, 97.5)
    sig = np.abs(s) > THETA
    tow = (-np.sign(s) * e)[sig]
    out('%-12s %-7s h=%d | dates %2d | sd(s) %.3f | b %+.2f [%+.2f..%+.2f] | corr %+.2f | signals %2d (%.0f%%): mean move toward anchor %s (sd %.3f); toward-anchor in %d of %d' % (
        nm, mode, h, len(s), s.std(ddof=1), b, lo, hi, float(np.corrcoef(s, e)[0, 1]), int(sig.sum()), 100 * sig.mean(),
        fm(float(tow.mean())) if len(tow) else 'n/a', float(tow.std(ddof=1)) if len(tow) > 1 else float('nan'), int((tow > 0).sum()), len(tow)))

# ============================================================ 4. proxy pair trade: sd of the hedged pair P&L (no mispricing priced) -> power
out('=' * 112)
out('4. PROXY PAIR TRADE AT FAIR VOL (priced at V7 x sqrt(h) with %.1fc friction per bracket, outcome = perp close at T): the sd that the power calculation needs' % (100 * FRIC))
out('short-vol bracket on A (1[|move| <= 1 sd] - price) + long-vol bracket on B ((1 - 1[|move| <= 1 sd]) - price); the pair pays 1[A in] - 1[B in] + const, so its sd is')
out('sqrt(p_A q_A + p_B q_B - 2 cov); signs are both ways (the sd does not depend on which side is rich).  Unit: one pair-date.')
PX = {}
for nm, a, b in PAIRS:
    ra, rb, rho = PR[nm]
    for h in (8, 4):
        mode = 'CLOCK' if nm == 'WTI/Brent' else 'MATCHED'
        rows = []
        for r in FWD.get((nm, mode, h), []):
            ins, pr = [], []
            ok = True
            for p, T, t0 in ((a, r['Ta'], r['ta']), (b, r['Tb'], r['tb'])):
                if t0 not in CLOSE[p] or T not in CLOSE[p]:
                    ok = False
                    break
                rr = ra if p == a else rb
                w = win(rr, t0 - 7 * 86400, t0)
                v7 = math.sqrt(sum(v * v for _, v in w) / len(w))          # per-hour sd
                hh = (T - t0) / 3600.0
                sd = v7 * math.sqrt(hh)
                mv = math.log(CLOSE[p][T] / CLOSE[p][t0])
                ins.append(1.0 if abs(mv) <= sd else 0.0)
                pr.append(2 * Phi(1.0) - 1.0)
            if ok:
                rows.append((r['d'], ins[0], ins[1], pr[0], pr[1]))
        if len(rows) < 6:
            continue
        ia = np.array([x[1] for x in rows]); ib = np.array([x[2] for x in rows])
        pa, pb = rows[0][3], rows[0][4]
        pnl = (ia - (pa + FRIC)) + ((1 - ib) - ((1 - pb) + FRIC))        # short-vol A + long-vol B at fair + friction
        pnl_rev = ((1 - ia) - ((1 - pa) + FRIC)) + (ib - (pb + FRIC))    # long-vol A + short-vol B
        phi_in = float(np.corrcoef(ia, ib)[0, 1]) if ia.std() > 0 and ib.std() > 0 else float('nan')
        PX[(nm, h)] = dict(sd=float(pnl.std(ddof=1)), n=len(pnl), phi=phi_in, mean=float(pnl.mean()), mean_rev=float(pnl_rev.mean()))
        out('%-12s h=%d | dates %2d | share inside A %.2f B %.2f (fair %.3f) | corr(1[A in], 1[B in]) %s | pair P&L mean (short A / long B) %+.1fc, (long A / short B) %+.1fc | sd per pair-date %.3f | single-bracket sd %.3f' % (
            nm, h, len(pnl), ia.mean(), ib.mean(), pa, fm(phi_in, 2), 100 * pnl.mean(), 100 * pnl_rev.mean(), pnl.std(ddof=1), math.sqrt(pa * (1 - pa))))
# the same sd from EVERY hourly decision time on every weekday (windows of h hours inside one session; overlapping, so the serial dependence is real: this
# estimates the sd of ONE trade, not an effective n), and from a bivariate normal with the measured hourly return correlation (analytic cross-check)
out('')
out('SD OF ONE PAIR TRADE from all hourly start times (windows of h hours ending 18:00-22:00Z, i.e. the last 4-8 h of a session; priced at V7 x sqrt(h); fair p = %.3f)' % (2 * Phi(1.0) - 1))
ALLSD = {}
for nm, a, b in PAIRS:
    ra, rb, rho = PR[nm]
    for h in (8, 4):
        ia, ib = [], []
        for d in range(0, 31):
            dd = datetime.date(2026, 11, 23) + datetime.timedelta(days=d)
            if dd.weekday() > 4 or dd > d1:
                continue
            T = int(datetime.datetime(dd.year, dd.month, dd.day, 22, tzinfo=UTC).timestamp())
            for e_h in (22, 21, 20, 19, 18):
                Te = T - (22 - e_h) * 3600
                t0 = Te - h * 3600
                if any(x not in CLOSE[p] for p in (a, b) for x in (t0, Te)):
                    continue
                oks = []
                for p, rr in ((a, ra), (b, rb)):
                    w = win(rr, t0 - 7 * 86400, t0)
                    if len(w) < 80:
                        break
                    sd = math.sqrt(sum(v * v for _, v in w) / len(w)) * math.sqrt(h)
                    oks.append(1.0 if abs(math.log(CLOSE[p][Te] / CLOSE[p][t0])) <= sd else 0.0)
                if len(oks) == 2:
                    ia.append(oks[0]); ib.append(oks[1])
        ia, ib = np.array(ia), np.array(ib)
        net = ia - ib
        # bivariate normal prediction for 1 sd half widths and corr = hourly rho (h-hour return corr ~ hourly corr under iid hours)
        g = np.linspace(-1, 1, 801)
        from math import exp, pi
        X, Y = np.meshgrid(g, g)
        dens = np.exp(-(X * X - 2 * rho * X * Y + Y * Y) / (2 * (1 - rho * rho))) / (2 * pi * sqrt(1 - rho * rho))
        pab = float(dens.sum() * (g[1] - g[0]) ** 2)
        pa_ = 2 * Phi(1.0) - 1
        sd_bn = math.sqrt(2 * pa_ * (1 - pa_) - 2 * (pab - pa_ * pa_))
        ALLSD[(nm, h)] = dict(sd=float(net.std(ddof=1)), n=len(net), cor=float(np.corrcoef(ia, ib)[0, 1]), sd_bn=sd_bn)
        out('%-12s h=%d | windows %3d | inside shares A %.2f B %.2f | corr %+.2f | sd of (1[A in]-1[B in]) %.3f | bivariate-normal sd at hourly rho %.2f: %.3f' % (
            nm, h, len(net), ia.mean(), ib.mean(), float(np.corrcoef(ia, ib)[0, 1]), net.std(ddof=1), rho, sd_bn))
sds = [v['sd'] for v in ALLSD.values()]
out('pair-trade sd range over pairs and horizons (all windows): %.3f .. %.3f; analytic at corr(in,in)=0: %.3f' % (min(sds), max(sds), math.sqrt(2 * (2 * Phi(1) - 1) * (2 - 2 * Phi(1)))))

out('')
out('EDGE NEEDED TO CLEAR COSTS AND DATES TO PROVE IT (one-sided 5% test, 80% power: N = ((1.645+0.842) sd / delta)^2 pair-trades; delta = true mean net of costs per pair-trade)')
sd_use = max(sds)
sd_lo = min(sds)
out('%-28s | %14s %14s' % ('true net edge per pair-trade', 'N at sd %.3f' % sd_lo, 'N at sd %.3f' % sd_use))
for dl in (0.01, 0.02, 0.03, 0.05, 0.10):
    out('%-28s | %14.0f %14.0f' % ('%.0fc' % (100 * dl), ((1.645 + 0.842) * sd_lo / dl) ** 2, ((1.645 + 0.842) * sd_use / dl) ** 2))
fire = []
for key, rows in FWD.items():
    rr = [r for r in rows if r['rec'] is not None]
    if rr:
        fire.append(float(np.mean([abs(r['rec'] - r['ea']) > THETA for r in rr])))
out('share of decision dates on which a trailing-24h ratio deviates from the anchor by more than theta = %.2f: %.2f .. %.2f (median %.2f over pair x mode x horizon)' % (THETA, min(fire), max(fire), float(np.median(fire))))
out('so a rule firing on that share needs N / share calendar dates; with one decision per date per pair, 2-3 pairs that co-move (gold in two of them).')
out('')
FRIC_PAIR = 0.055      # median pair friction measured on the real two-sided quotes (overreact-815-ladders.py section 3: 5.3-5.5c for WTI/Brent and gold/silver)
G_MEAN = 0.465         # mean g of the WIDE brackets, same section (0.455-0.468)
FIRE = float(np.median(fire))
K_PER_DATE = 2.0       # ASSUMPTION: at most 2 effectively independent pair-trades per calendar date (3 pairs, gold in two of them, 8 h and 4 h frames nested)
out('MAPPING D -> NET EDGE AND CALENDAR DATES (assumptions stated: friction %.1fc and g %.3f measured in the ladder script; firing share %.2f = the median above; %.0f independent pair-trades per date)' % (100 * FRIC_PAIR, G_MEAN, FIRE, K_PER_DATE))
out('%-10s %-10s | %-26s | %-28s' % ('net edge', 'D needed', 'pair-trades N (sd %.3f..%.3f)' % (sd_lo, sd_use), 'calendar dates = N/(share x per-date), weekdays; years at 252'))
for dl in (0.01, 0.02, 0.03, 0.05, 0.10):
    n1, n2 = ((1.645 + 0.842) * sd_lo / dl) ** 2, ((1.645 + 0.842) * sd_use / dl) ** 2
    dneed = (dl + FRIC_PAIR) / G_MEAN
    out('%-10s %-10.3f | %6.0f .. %-6.0f           | %6.0f .. %-6.0f dates (%.1f .. %.1f years)' % ('%.0fc' % (100 * dl), dneed, n1, n2, n1 / (FIRE * K_PER_DATE), n2 / (FIRE * K_PER_DATE), n1 / (FIRE * K_PER_DATE) / 252, n2 / (FIRE * K_PER_DATE) / 252))
