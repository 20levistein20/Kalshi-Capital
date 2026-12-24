#!/usr/bin/env python3
"""LADDERFAIR-109 - favourite-side calibration of the six perp-linked daily ladders, cluster-correct.
Read-only on data/. Run: python3 -I research/notes/ladderfair-109-favourites.py   (deterministic; seed fixed)

DESIGN, FIXED BEFORE ANY OUTCOME WAS JOINED TO A PRICE (2026-12-24 ~04:20Z):
  * universe: KXWTI, KXBRENTD, KXGOLDD, KXSILVERD, KXCOPPERD, KXNATGASD, settle dates 12-21, 12-22, 12-23 (18 ladder-days).
    Settle time = 22:00Z for all but KXWTI (19:30Z, LADDERFAIR-104; not verified from rule text).
  * decision frames: for h in {8, 4, 2, 1} hours, the latest recorded frame with ts <= settle - h and ts >= settle - h - 1 h.
  * a "side" is YES (price ya, size yas) or NO (price na = 1 - yb, size ybs) of one `greater` rung; a favourite side is a
    side whose taker ask is in [0.85, 0.97] and whose same-side bid is quoted with ask - bid <= 0.05.
  * UNIT = cluster = (ladder-day, horizon).  Rungs of one ladder at one frame share one settle value, so each cluster
    contributes ONE representative favourite side: the one whose ask is closest to 0.90 (ties: lower strike).
    Horizons of one ladder-day are nested (same settle), so horizons are reported separately, never pooled into one n.
  * the same for longshot sides (ask in [0.03, 0.10], representative closest to 0.06) as the mirror.
  * fee: taker ceil(0.07*C*P*(1-P)) dollars on a 100-lot, / 100 (engine/fees.py convention, same as LADDERFAIR-108).
  * null: each cluster's side wins with probability = its own ask (a calibrated ladder); p-value by exact Poisson-binomial
    DP for P(wins >= observed) (favourites) / P(wins <= observed) (longshots).
  * outcomes: settle intervals (lo, hi] from public Kalshi get_market `result` (see INTERVAL); YES iff settle > K.
"""
import json, gzip, glob, math, os, sys, random, bisect
from datetime import datetime, timezone

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ---- settle intervals (lo, hi]; YES iff settle > K.  Sources: 12-21 = research/notes/ladderfair106_scorecard.out.txt and ledger settled.json;
# 12-22 WTI/Brent/gold/silver = research/notes/ladderfair-108-interim-2026-12-23.md section 2 (public get_market, fetched 2026-12-23);
# 12-22 copper (T5.46 yes from ledger settled.json, T5.48 no) and natgas (T3.160 yes, T3.165 no) and ALL of 12-23 = public get_market
# `result`, status finalized, fetched 2026-12-24T04:13:44Z-04:14:58Z in this session (listed in the .md / idea Sources).
INTERVAL = {
    ('WTI', '12-21'): (81.49, 81.99), ('BRENT', '12-21'): (88.50, 89.00), ('GOLD', '12-21'): (3618, 3628),
    ('SILVER', '12-21'): (42.00, 42.25), ('COPPER', '12-21'): (5.48, 5.50), ('NATGAS', '12-21'): (3.130, 3.135),
    ('WTI', '12-22'): (83.99, 84.49), ('BRENT', '12-22'): (91.50, 92.00), ('GOLD', '12-22'): (3590, 3600),
    ('SILVER', '12-22'): (41.50, 41.75), ('COPPER', '12-22'): (5.46, 5.48), ('NATGAS', '12-22'): (3.160, 3.165),
    ('WTI', '12-23'): (80.99, 81.49), ('BRENT', '12-23'): (88.00, 88.50), ('GOLD', '12-23'): (3619, 3629),
    ('SILVER', '12-23'): (42.00, 42.25), ('COPPER', '12-23'): (5.50, 5.52), ('NATGAS', '12-23'): (3.175, 3.180),
}
SPEC = {  # name: (series, event-code, perp, scale = 1/cs, settle offset from 22:00Z)
    'WTI': ('KXWTI', '18', 'KXWTIFUTURE', 100.0, -9000), 'BRENT': ('KXBRENTD', '17', 'KXBRENTFUTURE', 100.0, 0),
    'GOLD': ('KXGOLDD', '17', 'KXGOLDPERP', 1000.0, 0), 'SILVER': ('KXSILVERD', '17', 'KXSILVERPERP', 10.0, 0),
    'COPPER': ('KXCOPPERD', '17', 'KXCOPPERPERP', 1.0, 0), 'NATGAS': ('KXNATGASD', '17', 'KXHHGASFUTURE', 10.0, 0),
}
HORIZONS = [8.0, 4.0, 2.0, 1.0]
FAV = (0.85, 0.97)
LONG = (0.03, 0.10)
MAXSPR = 0.05


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime('%m-%d %H:%MZ')


def fee(p, C=100):
    return math.ceil(round(0.07 * C * p * (1 - p) * 100, 6)) / 100.0 / C


def pb_tail(ps, k, upper=True):
    """exact Poisson-binomial: P(W >= k) if upper else P(W <= k)"""
    dp = [1.0]
    for p in ps:
        nd = [0.0] * (len(dp) + 1)
        for i, v in enumerate(dp):
            nd[i] += v * (1 - p)
            nd[i + 1] += v * p
        dp = nd
    return sum(dp[k:]) if upper else sum(dp[:k + 1])


def binom_upper_zero(n, alpha=0.05):
    """one-sided exact upper bound on the failure rate after 0 failures in n"""
    return 1 - alpha ** (1.0 / n)


# ---- load frames
files = sorted(glob.glob(os.path.join(R, 'data', 'snaps', '2026-12-2[0-4]', '*.json.gz')))
FR = []
for f in files:
    d = json.load(gzip.open(f))
    if d.get('ok'):
        FR.append(d)
FR.sort(key=lambda d: d['ts'])
TS = [d['ts'] for d in FR]
cand = json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))['candles']


def v7(perp, t):
    c = [r for r in cand[perp] if t - 7 * 86400 < r[0] <= t]
    r2 = [math.log(b[4] / a[4]) ** 2 for a, b in zip(c, c[1:]) if abs(b[0] - a[0] - 3600) < 1 and a[4] > 0 and b[4] > 0]
    return math.sqrt(sum(r2) / len(r2) * 8760.0) if r2 else float('nan')


def Phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


rows = []   # one row per (ladder-day, horizon, rung-side)
audit = []
for nm, (ser, code, perp, scale, off) in SPEC.items():
    for ds in ('12-21', '12-22', '12-23'):
        mm, dd = ds.split('-')
        d0 = datetime(2026, int(mm), int(dd), tzinfo=timezone.utc)
        T = int(d0.timestamp()) + 22 * 3600 + off
        lo, hi = INTERVAL[(nm, ds)]
        for h in HORIZONS:
            tgt = T - h * 3600
            i = bisect.bisect_right(TS, tgt) - 1
            if i < 0 or tgt - TS[i] > 3600:
                audit.append((nm, ds, h, 'no frame'))
                continue
            fr = FR[i]
            tau = (T - fr['ts']) / 3600.0
            pp = fr['perps'].get('P:' + perp) or {}
            ref = pp.get('ref')
            lvl = ref * scale * pp.get('cs', 1) / (pp.get('cs', 1)) if ref else None
            # level in underlying units: ref / cs  (cs is the contract-size multiplier of the perp)
            lvl = ref / pp['cs'] if ref and pp.get('cs') else None
            vol = v7(perp, fr['ts'])
            ev = None
            ms = [m for m in fr['markets'] if m['series'] == ser and m.get('strike') and m['strike'].get('type') == 'greater'
                  and m['event'].startswith('K:%s-26DEC%s%s' % (ser, dd, code))]
            if not ms:
                audit.append((nm, ds, h, 'no event in frame'))
                continue
            for m in ms:
                K = float(m['strike']['floor'])
                assert K <= lo or K >= hi, ('rung inside interval', m['id'])
                yes_win = 1 if K <= lo else 0
                for side in ('YES', 'NO'):
                    if side == 'YES':
                        ask, bid, size = m.get('ya'), m.get('yb'), m.get('yas') or 0.0
                        win = yes_win
                    else:
                        yb = m.get('yb')
                        ask = None if yb is None else round(1 - yb, 4)
                        ya = m.get('ya')
                        bid = None if ya is None else round(1 - ya, 4)
                        size = m.get('ybs') or 0.0
                        win = 1 - yes_win
                    if ask is None or bid is None:
                        continue
                    if ask <= 0 or ask >= 1:
                        continue
                    # perp-implied fair for this side (zero drift lognormal, V7, calendar tau)
                    pf = None
                    if lvl and vol == vol and tau > 0:
                        sd = vol * math.sqrt(tau / 8760.0)
                        py = Phi((math.log(lvl / K) - 0.5 * sd * sd) / sd)
                        pf = py if side == 'YES' else 1 - py
                    rows.append(dict(nm=nm, ds=ds, h=h, K=K, side=side, ask=ask, bid=bid, size=size, win=win, pf=pf, tau=tau,
                                     frame=fr['ts'], spr=ask - bid))

out_lines = []


def out(*a):
    s = ' '.join(str(x) for x in a)
    print(s)


out('=' * 110)
out('0. DATA AUDIT')
out('frames used %d (%s to %s)' % (len(FR), iso(TS[0]), iso(TS[-1])))
out('ladder-days %d; clusters possible per horizon %d; missing frames/events: %s' % (len(INTERVAL), len(INTERVAL), audit or 'none'))
out('rung-sides loaded %d; with ask in favourite band %d; in longshot band %d' % (
    len(rows), sum(1 for r in rows if FAV[0] <= r['ask'] <= FAV[1]), sum(1 for r in rows if LONG[0] <= r['ask'] <= LONG[1])))
hrs = {}
for r in rows:
    hrs.setdefault((r['nm'], r['ds'], r['h']), r['tau'])
out('actual tau (h) by target horizon, min-max: ' + '; '.join('%g: %.2f-%.2f' % (h, min(v for (a, b, hh), v in hrs.items() if hh == h), max(v for (a, b, hh), v in hrs.items() if hh == h)) for h in HORIZONS))


def cluster_rep(band, centre):
    reps = {}
    for r in rows:
        if not (band[0] <= r['ask'] <= band[1]) or r['spr'] > MAXSPR + 1e-9 or r['size'] < 1:
            continue
        key = (r['nm'], r['ds'], r['h'])
        score = (abs(r['ask'] - centre), r['K'])
        if key not in reps or score < reps[key][0]:
            reps[key] = (score, r)
    return {k: v[1] for k, v in reps.items()}


def table(band, centre, label, upper):
    reps = cluster_rep(band, centre)
    out('-' * 110)
    out(label)
    out('%-4s %4s %5s %6s %6s %7s %8s %8s %8s %9s %8s' % ('h', 'n', 'wins', 'fails', 'meanask', 'meanfee', 'net/ct', 'perpfair', 'p-value', 'rule-of-3', 'datesN'))
    res = {}
    for h in HORIZONS:
        cl = [r for (nm, ds, hh), r in sorted(reps.items()) if hh == h]
        if not cl:
            out('%-4g  none' % h)
            continue
        n = len(cl)
        w = sum(r['win'] for r in cl)
        ma = sum(r['ask'] for r in cl) / n
        mf = sum(fee(r['ask']) for r in cl) / n
        net = sum(r['win'] - r['ask'] - fee(r['ask']) for r in cl) / n
        pfs = [r['pf'] for r in cl if r['pf'] is not None]
        pfm = sum(pfs) / len(pfs) if pfs else float('nan')
        pv = pb_tail([r['ask'] for r in cl], w, upper=upper)
        r3 = binom_upper_zero(n) if (n - w if upper else w) == 0 else float('nan')
        dts = len(set(r['ds'] for r in cl))
        out('%-4g %4d %5d %6d %6.3f %7.4f %8.4f %8.3f %8.3f %9.3f %8d' % (h, n, w, n - w, ma, mf, net, pfm, pv, r3, dts))
        res[h] = cl
    return reps, res


reps_f, res_f = table(FAV, 0.90, '1. FAVOURITE sides (ask 0.85-0.97, one representative per ladder-day x horizon, nearest 0.90). null = wins ~ Poisson-binomial(asks); p = P(wins >= observed)', True)
reps_l, res_l = table(LONG, 0.06, '2. LONGSHOT sides (ask 0.03-0.10, representative nearest 0.06). null likewise; p = P(wins <= observed)', False)

out('-' * 110)
out('3. FAVOURITE clusters listed (every representative), h = 4 and h = 2')
for h in (4.0, 2.0):
    for (nm, ds, hh), r in sorted(reps_f.items()):
        if hh == h:
            out('  h=%g %-6s %s K=%-8g %s ask %.2f bid %.2f size %6.0f perp-fair %s -> %s' % (
                h, nm, ds, r['K'], r['side'], r['ask'], r['bid'], r['size'], ('%.3f' % r['pf']) if r['pf'] is not None else 'n/a', 'WIN' if r['win'] else 'LOSS'))

out('-' * 110)
out('4. ALL favourite rung-sides (not clustered; nested rungs of one ladder are one subject, shown only for the price/outcome shape).')
out('%-7s %5s %6s %7s %8s' % ('h', 'sides', 'wins', 'meanask', 'net/ct'))
for h in HORIZONS:
    s = [r for r in rows if r['h'] == h and FAV[0] <= r['ask'] <= FAV[1] and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1]
    if s:
        out('%-7g %5d %6d %7.3f %8.4f' % (h, len(s), sum(r['win'] for r in s), sum(r['ask'] for r in s) / len(s), sum(r['win'] - r['ask'] - fee(r['ask']) for r in s) / len(s)))

out('-' * 110)
out('5. Ask-band decomposition of the favourite sides that were TAKEABLE (any rung, h=4,2,1 pooled, rungs not clusters): wins/n by ask bucket, ex NATGAS')
for lo_, hi_ in ((0.85, 0.90), (0.90, 0.95), (0.95, 0.97), (0.97, 0.995)):
    s = [r for r in rows if r['h'] in (4.0, 2.0, 1.0) and lo_ <= r['ask'] < hi_ and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1 and r['nm'] != 'NATGAS']
    if s:
        out('  ask [%.3f,%.3f): n %3d wins %3d  mean ask %.3f  win-rate %.3f  mean perp-fair %.3f' % (
            lo_, hi_, len(s), sum(r['win'] for r in s), sum(r['ask'] for r in s) / len(s), sum(r['win'] for r in s) / len(s),
            sum(r['pf'] for r in s if r['pf'] is not None) / max(1, sum(1 for r in s if r['pf'] is not None))))

out('-' * 110)
out('6. Availability: how many of the 18 ladder-days x 4 horizons had at least one takeable favourite side (spread <= 5c, size >= 1)?')
for h in HORIZONS:
    have = sum(1 for k in reps_f if k[2] == h)
    out('  h=%g: %d of %d ladder-days' % (h, have, len(INTERVAL)))
out('   size at the representative (contracts): ' + ', '.join('%.0f' % r['size'] for k, r in sorted(reps_f.items())[:0]))
sz = sorted(r['size'] for r in reps_f.values())
if sz:
    out('   representative top-of-book size over all horizons: min %.0f, median %.0f, max %.0f (n %d)' % (sz[0], sz[len(sz) // 2], sz[-1], len(sz)))

out('-' * 110)
out('7. Break-even failure rate for a favourite taker: q* = (1 - ask - fee)/(1 - ... ) i.e. win prob needed = ask + fee')
for a in (0.85, 0.90, 0.93, 0.95, 0.97):
    out('  ask %.2f: fee %.4f, break-even win prob %.4f -> break-even failure rate %.4f; payoff if win +%.4f, if lose -%.4f' % (a, fee(a), a + fee(a), 1 - a - fee(a), 1 - a - fee(a), a + fee(a)))

out('-' * 110)
out('8. Power: independent ladder-day clusters needed to show a true win probability >= ask + fee + margin (one-sided 5%, all wins observed)')
for a in (0.90, 0.93, 0.95):
    for margin in (0.01, 0.02, 0.03):
        q = 1 - (a + fee(a) + margin)    # true failure rate under the alternative
        # n such that 0 failures has probability >= 50% under the alternative AND bound below break-even: need (1-q)^n >= 0.5 and 1-0.05^(1/n) <= 1-(a+fee)
        be = 1 - (a + fee(a))
        n_bound = math.ceil(math.log(0.05) / math.log(1 - be))
        n_prob = math.ceil(math.log(0.5) / math.log(1 - q)) if q > 0 else 10 ** 9
        out('  ask %.2f margin %.2f: true fail %.3f; zero-failure proof of edge needs n >= %d (rule of three at break-even %.3f); P(0 fails in that n) under the alternative = %.2f' % (
            a, margin, q, n_bound, be, (1 - q) ** n_bound))


# ---------------------------------------------------------------- 9. PIT / z-score of the settle under the ladder's own fitted normal (centre c, width w)
out('=' * 110)
out('9. SETTLE z-SCORE under the ladder-implied normal (fit to two-sided rungs, mid in (0.03, 0.97), spread <= 5c, >= 4 anchors), one z per ladder-day x horizon')
out('   z = (settle interval midpoint - c) / w ; calibrated => mean 0, sd 1.  Interval half-width is the resolution: gold 5, silver 0.125, copper 0.01, natgas 0.0025, Brent/WTI 0.25')


def fit(anch):
    best = None
    ks = [a[0] for a in anch]
    c0 = sum(ks) / len(ks)
    span = max(ks) - min(ks)
    for ci in range(-40, 41):
        c = c0 + ci * span / 80.0
        for wi in range(1, 61):
            w = wi * span / 60.0
            err = sum((a[1] - (1 - Phi((a[0] - c) / w))) ** 2 for a in anch)
            if best is None or err < best[0]:
                best = (err, c, w)
    return best


zs = {}
for nm, (ser, code, perp, scale, off) in SPEC.items():
    for ds in ('12-21', '12-22', '12-23'):
        lo, hi = INTERVAL[(nm, ds)]
        mid_s = 0.5 * (lo + hi)
        for h in HORIZONS:
            rs = [r for r in rows if r['nm'] == nm and r['ds'] == ds and r['h'] == h and r['side'] == 'YES' and r['spr'] <= MAXSPR + 1e-9]
            an = [(r['K'], 0.5 * (r['ask'] + r['bid'])) for r in rs if 0.03 <= 0.5 * (r['ask'] + r['bid']) <= 0.97]
            if len(an) < 4:
                continue
            err, c, w = fit(an)
            rms = math.sqrt(err / len(an))
            if rms > 0.03:
                continue
            tau = rs[0]['tau']
            z = (mid_s - c) / w
            # perp-implied z: level ref/cs, sd = V7 * sqrt(tau)
            fr_ts = rs[0]['frame']
            fr = FR[bisect.bisect_right(TS, fr_ts) - 1]
            pp = fr['perps']['P:' + perp]
            lvl = pp['ref'] / pp['cs']
            sdp = v7(perp, fr_ts) * math.sqrt(tau / 8760.0) * lvl
            zp = (mid_s - lvl) / sdp
            zs[(nm, ds, h)] = (z, zp, c, w, lvl, tau, len(an), rms, mid_s)

out('%-7s %-6s %4s %5s %9s %9s %9s %7s %7s %8s' % ('series', 'date', 'h', 'nanch', 'centre', 'width', 'settle~', 'z_lad', 'z_perp', 'w/sd_perp'))
for k in sorted(zs):
    z, zp, c, w, lvl, tau, na_, rms, ms_ = zs[k]
    v = v7(SPEC[k[0]][2], 0) if False else None
    out('%-7s %-6s %4g %5d %9.4f %9.4f %9.4f %7.2f %7.2f' % (k[0], k[1], k[2], na_, c, w, ms_, z, zp))

import statistics as st
out('-' * 110)
out('%-4s %4s %9s %9s %9s %9s %9s' % ('h', 'n', 'mean z_l', 'sd z_l', 'mean|z_l|', 'mean z_p', 'sd z_p'))
for h in HORIZONS:
    zl = [v[0] for k, v in zs.items() if k[2] == h]
    zp = [v[1] for k, v in zs.items() if k[2] == h]
    if len(zl) > 2:
        out('%-4g %4d %9.2f %9.2f %9.2f %9.2f %9.2f' % (h, len(zl), st.mean(zl), st.pstdev(zl), st.mean(abs(x) for x in zl), st.mean(zp), st.pstdev(zp)))
out('  ex NATGAS (perp basis 2.5-4 sd, LADDERFAIR-106):')
for h in HORIZONS:
    zl = [v[0] for k, v in zs.items() if k[2] == h and k[0] != 'NATGAS']
    zp = [v[1] for k, v in zs.items() if k[2] == h and k[0] != 'NATGAS']
    if len(zl) > 2:
        out('%-4g %4d %9.2f %9.2f %9.2f %9.2f %9.2f' % (h, len(zl), st.mean(zl), st.pstdev(zl), st.mean(abs(x) for x in zl), st.mean(zp), st.pstdev(zp)))


# ---------------------------------------------------------------- 10. uncertainty: ladder-day bootstrap, date means, perp-fair gap, power (all descriptive; nothing here selects a rule)
out('=' * 110)
out('10. UNCERTAINTY (resample ladder-days with replacement, 20,000 draws, seed 109; ladder-days of one date are NOT independent, so these are optimistic)')
rnd = random.Random(109)


def boot(vals, nb=20000):
    n = len(vals)
    ms = sorted(sum(vals[rnd.randrange(n)] for _ in range(n)) / n for _ in range(nb))
    return ms[int(0.05 * nb)], ms[int(0.95 * nb)]


for h in HORIZONS:
    cl = [r for (nm, ds, hh), r in sorted(reps_f.items()) if hh == h]
    v = [r['win'] - r['ask'] - fee(r['ask']) for r in cl]
    lo_, hi_ = boot(v)
    vx = [r['win'] - r['ask'] - fee(r['ask']) for r in cl if r['nm'] != 'NATGAS']
    lx, hx = boot(vx)
    sd = st.pstdev(v)
    out('  h=%g favourites: n %d net/ct %+.4f 90%% ladder-day CI [%+.4f, %+.4f]; ex NATGAS n %d net %+.4f [%+.4f, %+.4f]; sd per cluster %.3f; fails %d' % (
        h, len(v), sum(v) / len(v), lo_, hi_, len(vx), sum(vx) / len(vx), lx, hx, sd, sum(1 for r in cl if not r['win'])))
out('  per date, h=4 favourites net/ct: ' + '; '.join('%s: %+.3f (n %d, fails %d)' % (
    ds, st.mean(r['win'] - r['ask'] - fee(r['ask']) for (nm, d2, hh), r in reps_f.items() if hh == 4.0 and d2 == ds),
    sum(1 for (nm, d2, hh) in reps_f if hh == 4.0 and d2 == ds), sum(1 for (nm, d2, hh), r in reps_f.items() if hh == 4.0 and d2 == ds and not r['win'])) for ds in ('12-21', '12-22', '12-23')))
out('  perp-implied fair minus ask at the h=4 representative, ex NATGAS: mean %+.4f (n %d); fair - ask - fee: %+.4f' % (
    st.mean(r['pf'] - r['ask'] for (nm, ds, hh), r in reps_f.items() if hh == 4.0 and nm != 'NATGAS'),
    sum(1 for (nm, ds, hh) in reps_f if hh == 4.0 and nm != 'NATGAS'),
    st.mean(r['pf'] - r['ask'] - fee(r['ask']) for (nm, ds, hh), r in reps_f.items() if hh == 4.0 and nm != 'NATGAS')))
out('  sensitivity (labels only, not selected): other representative rules at h=4')
for lab, band, ctr in (('band 0.80-0.97 nearest 0.85', (0.80, 0.97), 0.85), ('band 0.85-0.97 nearest 0.95', (0.85, 0.97), 0.95), ('band 0.90-0.99 nearest 0.94', (0.90, 0.99), 0.94)):
    rp = cluster_rep(band, ctr)
    cl = [r for (nm, ds, hh), r in rp.items() if hh == 4.0]
    out('    %-30s n %2d wins %2d mean ask %.3f net/ct %+.4f p(null) %.3f' % (lab, len(cl), sum(r['win'] for r in cl), st.mean(r['ask'] for r in cl),
        st.mean(r['win'] - r['ask'] - fee(r['ask']) for r in cl), pb_tail([r['ask'] for r in cl], sum(r['win'] for r in cl), True)))
out('  naive rung-level count at h=4 (what 106-style tables report): %d sides, %d wins, expected under asks %.1f; naive binomial-style p(wins >= obs) %.4f' % (
    len([r for r in rows if r['h'] == 4.0 and FAV[0] <= r['ask'] <= FAV[1] and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1]),
    sum(r['win'] for r in rows if r['h'] == 4.0 and FAV[0] <= r['ask'] <= FAV[1] and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1),
    sum(r['ask'] for r in rows if r['h'] == 4.0 and FAV[0] <= r['ask'] <= FAV[1] and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1),
    pb_tail([r['ask'] for r in rows if r['h'] == 4.0 and FAV[0] <= r['ask'] <= FAV[1] and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1],
            sum(r['win'] for r in rows if r['h'] == 4.0 and FAV[0] <= r['ask'] <= FAV[1] and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1), True)))
out('  rungs per cluster at h=4 (nesting factor): %.1f' % (len([r for r in rows if r['h'] == 4.0 and FAV[0] <= r['ask'] <= FAV[1] and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1]) / max(1, len([k for k in reps_f if k[2] == 4.0]))))

out('-' * 110)
out('11. POWER of a cluster-level favourite test (one-sided 5%, 80%): n = ((1.645 + 0.842) * sd / margin)^2, sd = per-cluster sd of the net payoff')
for sdv in (0.25, 0.29, 0.32):
    out('  sd %.2f: ' % sdv + ', '.join('margin +%dc -> n %d' % (m, math.ceil(((1.645 + 0.842) * sdv / (m / 100.0)) ** 2)) for m in (1, 2, 3, 5)))
out('  ladder-days available per calendar week ex NATGAS: 5 series x 5 weekdays = 25 (about 15-18 independent after metal/crude co-movement); weeks to n=300 clusters: %.0f' % (300 / 17.0))

out('-' * 110)
out('12. DATE-LEVEL z (ex NATGAS, one mean per settle date; the unit that matters for a drift claim)')
for h in (8.0, 4.0, 2.0):
    parts = []
    for ds in ('12-21', '12-22', '12-23'):
        zz = [v[0] for k, v in zs.items() if k[2] == h and k[1] == ds and k[0] != 'NATGAS']
        zq = [v[1] for k, v in zs.items() if k[2] == h and k[1] == ds and k[0] != 'NATGAS']
        if zz:
            parts.append('%s: z_lad %+.2f z_perp %+.2f (n %d)' % (ds, st.mean(zz), st.mean(zq), len(zz)))
    out('  h=%g  ' % h + ' | '.join(parts))
out('  min detectable date-level mean z (80%% power, one-sided 5%%), date sd 0.3: n dates 12 -> %.2f ; 20 -> %.2f ; 3 -> %.2f' % (
    (1.645 + 0.842) * 0.3 / math.sqrt(12), (1.645 + 0.842) * 0.3 / math.sqrt(20), (1.645 + 0.842) * 0.3 / math.sqrt(3)))

out('-' * 110)
out('13. Cost and capacity at the h=4 favourite representative (spread = ask - same-side bid; round trip if exited at the bid = spread + entry fee; held to settle = fee only)')
rp4 = [r for (nm, ds, hh), r in reps_f.items() if hh == 4.0]
out('  n %d: mean spread %.4f, median %.4f; mean entry fee %.4f; representative size min %.0f median %.0f max %.0f; clusters with size < 10: %d' % (
    len(rp4), st.mean(r['spr'] for r in rp4), st.median(r['spr'] for r in rp4), st.mean(fee(r['ask']) for r in rp4),
    min(r['size'] for r in rp4), st.median(r['size'] for r in rp4), max(r['size'] for r in rp4), sum(1 for r in rp4 if r['size'] < 10)))
cr = [r for r in rp4 if r['nm'] in ('WTI', 'BRENT')]
out('  POST-HOC LABEL ONLY (selected after seeing outcomes; NOT a rule): crude representatives at h=4: n %d wins %d, mean ask %.3f, mean perp-fair %.3f' % (
    len(cr), sum(r['win'] for r in cr), st.mean(r['ask'] for r in cr), st.mean(r['pf'] for r in cr)))
