#!/usr/bin/env python3
"""P8-FAVFWD-2026-12-25-A - forward scoring of the FROZEN LADDERFAIR-109 favourite-side rule on settle date 2026-12-24.
Read-only on data/. Run: python3 -I research/notes/p8-favfwd-2026-12-25-A.py   (deterministic; bootstrap seed 109 as in the original)

This file is a copy of research/notes/ladderfair-109-favourites.py.  The selection rule, price band, horizons, fee formula,
null and representative-rung rule are UNCHANGED (the report body below is the original sections 0-13 verbatim, wrapped in a
function so it can be run for several date sets, plus string-formatting guards for empty sets).  The ONLY changes:

  (a) DATES AND OUTCOMES.  The hard-coded INTERVAL table is gone.  A rung's outcome is YES iff data/meta/settled.json
      holds payout 1.0 for its market id (every market id of the 24 ladder-days is present: checked in section B).  The
      settle print per event (data/meta/settle_values.json 'v') is used only for the cross-check and for the settle-interval
      midpoint of section 9 (the bracket (lo, hi] = highest YES rung, lowest NO rung of settled.json).  The date list is
      12-21, 12-22, 12-23 (ORIGINAL, design sample) and 12-24 (NEW, forward).  12-20 and 12-25 carry NO daily ladder event
      of the six series in any frame or in settle_values.json (section B), so they cannot be scored.
  (b) SETTLE CLOCK.  Event id (including the 2-digit code: 12-24 gold/silver/copper are ...2413) and the real event close are
      read from settle_values.json ('close').  T (the settle clock all horizons are measured back from) = that close for
      KXBRENTD, KXGOLDD, KXSILVERD, KXCOPPERD, KXNATGASD (12-21..12-23 = 22:00Z exactly as the frozen rule; 12-24 gold,
      silver, copper = 18:45Z; 12-24 Brent, natgas = 22:00Z).  KXWTI: the frozen rule uses 19:30Z (22:00Z - 9000 s), NOT the
      event close, which is 23:30Z in settle_values.json: the WTI books are fully resolved (no rung with a mid between 5c
      and 95c) from the first frame after ~19:30Z, i.e. 4 h before the 'close', so measuring h = 4, 2, 1 back from 23:30Z
      would sample frames AFTER the outcome is public.  Primary = frozen 19:30Z; the literal 23:30Z close and a one-hour-
      earlier 18:30Z clock (the 12-24 books resolve about an hour earlier than on 12-23) are reported as sensitivities
      for WTI 12-24 only (section G).  This clock choice was made after I had read the settle prints, on the book-resolution
      evidence in section C and because 19:30Z is the frozen rule's clock; it is not tuned on any P&L.

DESIGN OF THE ORIGINAL (verbatim), FIXED 2026-12-24 ~04:20Z BEFORE ANY 12-24 OUTCOME EXISTED:
  * universe: KXWTI, KXBRENTD, KXGOLDD, KXSILVERD, KXCOPPERD, KXNATGASD.
  * decision frames: for h in {8, 4, 2, 1} hours, the latest recorded frame with ts <= settle - h and ts >= settle - h - 1 h.
  * a "side" is YES (price ya, size yas) or NO (price na = 1 - yb, size ybs) of one `greater` rung; a favourite side is a
    side whose taker ask is in [0.85, 0.97] and whose same-side bid is quoted with ask - bid <= 0.05.
  * UNIT = cluster = (ladder-day, horizon): ONE representative favourite side, the ask closest to 0.90 (ties: lower strike).
  * the same for longshot sides (ask in [0.03, 0.10], representative closest to 0.06) as the mirror.
  * fee: taker ceil(0.07*C*P*(1-P)) dollars on a 100-lot, / 100.
  * null: each cluster's side wins with probability = its own ask; exact Poisson-binomial P(wins >= observed) (favourites).
"""
import json, gzip, glob, math, os, sys, random, bisect, re
import statistics as st
from datetime import datetime, timezone

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ORIGINAL hard-coded settle intervals (lo, hi]; kept ONLY for the consistency check (section B), never used for outcomes.
INTERVAL_HARD = {
    ('WTI', '12-21'): (81.49, 81.99), ('BRENT', '12-21'): (88.50, 89.00), ('GOLD', '12-21'): (3618, 3628),
    ('SILVER', '12-21'): (42.00, 42.25), ('COPPER', '12-21'): (5.48, 5.50), ('NATGAS', '12-21'): (3.130, 3.135),
    ('WTI', '12-22'): (83.99, 84.49), ('BRENT', '12-22'): (91.50, 92.00), ('GOLD', '12-22'): (3590, 3600),
    ('SILVER', '12-22'): (41.50, 41.75), ('COPPER', '12-22'): (5.46, 5.48), ('NATGAS', '12-22'): (3.160, 3.165),
    ('WTI', '12-23'): (80.99, 81.49), ('BRENT', '12-23'): (88.00, 88.50), ('GOLD', '12-23'): (3619, 3629),
    ('SILVER', '12-23'): (42.00, 42.25), ('COPPER', '12-23'): (5.50, 5.52), ('NATGAS', '12-23'): (3.175, 3.180),
}
SPEC = {  # name: (series, event-code [now read from settle_values.json], perp, scale = 1/cs, frozen settle offset from 22:00Z)
    'WTI': ('KXWTI', None, 'KXWTIFUTURE', 100.0, -9000), 'BRENT': ('KXBRENTD', None, 'KXBRENTFUTURE', 100.0, 0),
    'GOLD': ('KXGOLDD', None, 'KXGOLDPERP', 1000.0, 0), 'SILVER': ('KXSILVERD', None, 'KXSILVERPERP', 10.0, 0),
    'COPPER': ('KXCOPPERD', None, 'KXCOPPERPERP', 1.0, 0), 'NATGAS': ('KXNATGASD', None, 'KXHHGASFUTURE', 10.0, 0),
}
HORIZONS = [8.0, 4.0, 2.0, 1.0]
FAV = (0.85, 0.97)
LONG = (0.03, 0.10)
MAXSPR = 0.05
ORIG_DATES = ['12-21', '12-22', '12-23']
NEW_DATES = ['12-24']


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


def smean(xs):
    xs = list(xs)
    return st.mean(xs) if xs else float('nan')


# ---- load frames (12-20 .. 12-25; the original loaded 12-20 .. 12-24)
files = sorted(glob.glob(os.path.join(R, 'data', 'snaps', '2026-12-2[0-5]', '*.json.gz')))
FR = []
FILEOF = {}
for f in files:
    d = json.load(gzip.open(f))
    if d.get('ok'):
        FR.append(d)
        FILEOF[d['ts']] = os.path.relpath(f, R)
FR.sort(key=lambda d: d['ts'])
TS = [d['ts'] for d in FR]
cand = json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))['candles']
ST = json.load(open(os.path.join(R, 'data', 'meta', 'settled.json')))          # {market_id: [yes_payout, settle_ts]}
SV = json.load(open(os.path.join(R, 'data', 'meta', 'settle_values.json')))    # {'K:EVENT': {'v','close','series',...}}

EVRE = re.compile(r'^K:(KX[A-Z]+)-26DEC(\d\d)(\d\d)$')
SER2NM = {v[0]: k for k, v in SPEC.items()}
EV = {}   # (nm, 'MM-DD') -> (event id, settle_values record)
for k, rec in SV.items():
    m_ = EVRE.match(k)
    if m_ and m_.group(1) in SER2NM:
        EV[(SER2NM[m_.group(1)], '12-' + m_.group(2))] = (k, rec)


def v7(perp, t):
    c = [r for r in cand[perp] if t - 7 * 86400 < r[0] <= t]
    r2 = [math.log(b[4] / a[4]) ** 2 for a, b in zip(c, c[1:]) if abs(b[0] - a[0] - 3600) < 1 and a[4] > 0 and b[4] > 0]
    return math.sqrt(sum(r2) / len(r2) * 8760.0) if r2 else float('nan')


def Phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def frozen_T(nm, ds):
    mm, dd = ds.split('-')
    d0 = datetime(2026, int(mm), int(dd), tzinfo=timezone.utc)
    return int(d0.timestamp()) + 22 * 3600 + SPEC[nm][4]


def used_T(nm, ds):
    """settle clock: real event close from settle_values.json, except KXWTI (frozen 19:30Z; see docstring)"""
    return frozen_T(nm, ds) if nm == 'WTI' else int(EV[(nm, ds)][1]['close'])


def derived_interval(evid):
    rs = [(float(k.rsplit('-T', 1)[1]), v[0]) for k, v in ST.items() if k.startswith(evid + '-T')]
    yes = [K for K, p in rs if p >= 0.5]
    no = [K for K, p in rs if p < 0.5]
    assert yes and no, evid
    lo, hi = max(yes), min(no)
    assert lo < hi, (evid, lo, hi)          # YES set must be below the NO set (monotone ladder)
    return lo, hi


def build_rows(dates, clock=None, names=None):
    """original row builder; outcomes from settled.json; settle clock from used_T unless overridden"""
    rows = []
    audit = []
    for nm, (ser, code, perp, scale, off) in SPEC.items():
        if names and nm not in names:
            continue
        for ds in dates:
            dd = ds.split('-')[1]
            evid, rec = EV[(nm, ds)]
            T = (clock or {}).get((nm, ds), used_T(nm, ds))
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
                lvl = ref / pp['cs'] if ref and pp.get('cs') else None
                vol = v7(perp, fr['ts'])
                ms = [m for m in fr['markets'] if m['series'] == ser and m.get('strike') and m['strike'].get('type') == 'greater'
                      and m['event'] == evid]
                if not ms:
                    audit.append((nm, ds, h, 'no event in frame'))
                    continue
                for m in ms:
                    K = float(m['strike']['floor'])
                    pay = ST[m['id']][0]
                    assert pay in (0.0, 1.0), (m['id'], pay)
                    yes_win = 1 if pay == 1.0 else 0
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
                        pf = None
                        if lvl and vol == vol and tau > 0:
                            sd = vol * math.sqrt(tau / 8760.0)
                            py = Phi((math.log(lvl / K) - 0.5 * sd * sd) / sd)
                            pf = py if side == 'YES' else 1 - py
                        rows.append(dict(nm=nm, ds=ds, h=h, K=K, side=side, ask=ask, bid=bid, size=size, win=win, pf=pf, tau=tau,
                                         frame=fr['ts'], spr=ask - bid, mid=m['id'], T=T, tgt=tgt))
    return rows, audit


def rep_sides(rows, band, centre):
    """module-level copy of the original cluster_rep (same rule), for the sensitivity and listings"""
    reps = {}
    for r in rows:
        if not (band[0] <= r['ask'] <= band[1]) or r['spr'] > MAXSPR + 1e-9 or r['size'] < 1:
            continue
        key = (r['nm'], r['ds'], r['h'])
        score = (abs(r['ask'] - centre), r['K'])
        if key not in reps or score < reps[key][0]:
            reps[key] = (score, r)
    return {k: v[1] for k, v in reps.items()}


def report(label, DATES, rows, audit, INTERVAL, mode):
    PR = [mode != 'quiet']
    STATS = {}
    CI = {}


    def gate(skip):
        PR[0] = (mode != 'quiet') and not (skip and mode == 'new')


    def out(*a):
        s = ' '.join(str(x) for x in a)
        if PR[0]:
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
            STATS[(upper, h)] = (n, w, ma, mf, net, pv)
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

    gate(True)
    out('-' * 110)
    out('5. Ask-band decomposition of the favourite sides that were TAKEABLE (any rung, h=4,2,1 pooled, rungs not clusters): wins/n by ask bucket, ex NATGAS')
    for lo_, hi_ in ((0.85, 0.90), (0.90, 0.95), (0.95, 0.97), (0.97, 0.995)):
        s = [r for r in rows if r['h'] in (4.0, 2.0, 1.0) and lo_ <= r['ask'] < hi_ and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1 and r['nm'] != 'NATGAS']
        if s:
            out('  ask [%.3f,%.3f): n %3d wins %3d  mean ask %.3f  win-rate %.3f  mean perp-fair %.3f' % (
                lo_, hi_, len(s), sum(r['win'] for r in s), sum(r['ask'] for r in s) / len(s), sum(r['win'] for r in s) / len(s),
                sum(r['pf'] for r in s if r['pf'] is not None) / max(1, sum(1 for r in s if r['pf'] is not None))))

    gate(False)
    out('-' * 110)
    out('6. Availability: how many of the %d ladder-days x 4 horizons had at least one takeable favourite side (spread <= 5c, size >= 1)?' % len(INTERVAL))
    for h in HORIZONS:
        have = sum(1 for k in reps_f if k[2] == h)
        out('  h=%g: %d of %d ladder-days' % (h, have, len(INTERVAL)))
    out('   size at the representative (contracts): ' + ', '.join('%.0f' % r['size'] for k, r in sorted(reps_f.items())[:0]))
    sz = sorted(r['size'] for r in reps_f.values())
    if sz:
        out('   representative top-of-book size over all horizons: min %.0f, median %.0f, max %.0f (n %d)' % (sz[0], sz[len(sz) // 2], sz[-1], len(sz)))

    gate(True)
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


    gate(False)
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
        for ds in DATES:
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

    out('-' * 110)
    out('%-4s %4s %9s %9s %9s %9s %9s' % ('h', 'n', 'mean z_l', 'sd z_l', 'mean|z_l|', 'mean z_p', 'sd z_p'))
    for h in HORIZONS:
        zl = [v[0] for k, v in zs.items() if k[2] == h]
        zp = [v[1] for k, v in zs.items() if k[2] == h]
        if len(zl) > 2:
            out('%-4g %4d %9.2f %9.2f %9.2f %9.2f %9.2f' % (h, len(zl), smean(zl), st.pstdev(zl), smean(abs(x) for x in zl), smean(zp), st.pstdev(zp)))
    out('  ex NATGAS (perp basis 2.5-4 sd, LADDERFAIR-106):')
    for h in HORIZONS:
        zl = [v[0] for k, v in zs.items() if k[2] == h and k[0] != 'NATGAS']
        zp = [v[1] for k, v in zs.items() if k[2] == h and k[0] != 'NATGAS']
        if len(zl) > 2:
            out('%-4g %4d %9.2f %9.2f %9.2f %9.2f %9.2f' % (h, len(zl), smean(zl), st.pstdev(zl), smean(abs(x) for x in zl), smean(zp), st.pstdev(zp)))


    # ---------------------------------------------------------------- 10. uncertainty: ladder-day bootstrap, date means, perp-fair gap, power (all descriptive; nothing here selects a rule)
    out('=' * 110)
    out('10. UNCERTAINTY (resample ladder-days with replacement, 20,000 draws, seed 109; ladder-days of one date are NOT independent, so these are optimistic)')
    rnd = random.Random(109)


    def boot(vals, nb=20000):
        n = len(vals)
        if n == 0:
            return float('nan'), float('nan')
        ms = sorted(sum(vals[rnd.randrange(n)] for _ in range(n)) / n for _ in range(nb))
        return ms[int(0.05 * nb)], ms[int(0.95 * nb)]


    for h in HORIZONS:
        cl = [r for (nm, ds, hh), r in sorted(reps_f.items()) if hh == h]
        v = [r['win'] - r['ask'] - fee(r['ask']) for r in cl]
        if not cl:
            continue
        lo_, hi_ = boot(v)
        CI[h] = (lo_, hi_)
        vx = [r['win'] - r['ask'] - fee(r['ask']) for r in cl if r['nm'] != 'NATGAS']
        lx, hx = boot(vx)
        sd = st.pstdev(v)
        out('  h=%g favourites: n %d net/ct %+.4f 90%% ladder-day CI [%+.4f, %+.4f]; ex NATGAS n %d net %+.4f [%+.4f, %+.4f]; sd per cluster %.3f; fails %d' % (
            h, len(v), sum(v) / len(v), lo_, hi_, len(vx), smean(vx), lx, hx, sd, sum(1 for r in cl if not r['win'])))
    out('  per date, h=4 favourites net/ct: ' + '; '.join('%s: %+.3f (n %d, fails %d)' % (
        ds, smean(r['win'] - r['ask'] - fee(r['ask']) for (nm, d2, hh), r in reps_f.items() if hh == 4.0 and d2 == ds),
        sum(1 for (nm, d2, hh) in reps_f if hh == 4.0 and d2 == ds), sum(1 for (nm, d2, hh), r in reps_f.items() if hh == 4.0 and d2 == ds and not r['win'])) for ds in DATES))
    out('  perp-implied fair minus ask at the h=4 representative, ex NATGAS: mean %+.4f (n %d); fair - ask - fee: %+.4f' % (
        smean(r['pf'] - r['ask'] for (nm, ds, hh), r in reps_f.items() if hh == 4.0 and nm != 'NATGAS'),
        sum(1 for (nm, ds, hh) in reps_f if hh == 4.0 and nm != 'NATGAS'),
        smean(r['pf'] - r['ask'] - fee(r['ask']) for (nm, ds, hh), r in reps_f.items() if hh == 4.0 and nm != 'NATGAS')))
    out('  sensitivity (labels only, not selected): other representative rules at h=4')
    for lab, band, ctr in (('band 0.80-0.97 nearest 0.85', (0.80, 0.97), 0.85), ('band 0.85-0.97 nearest 0.95', (0.85, 0.97), 0.95), ('band 0.90-0.99 nearest 0.94', (0.90, 0.99), 0.94)):
        rp = cluster_rep(band, ctr)
        cl = [r for (nm, ds, hh), r in rp.items() if hh == 4.0]
        out('    %-30s n %2d wins %2d mean ask %.3f net/ct %+.4f p(null) %.3f' % (lab, len(cl), sum(r['win'] for r in cl), smean(r['ask'] for r in cl),
            smean(r['win'] - r['ask'] - fee(r['ask']) for r in cl), pb_tail([r['ask'] for r in cl], sum(r['win'] for r in cl), True)))
    out('  naive rung-level count at h=4 (what 106-style tables report): %d sides, %d wins, expected under asks %.1f; naive binomial-style p(wins >= obs) %.4f' % (
        len([r for r in rows if r['h'] == 4.0 and FAV[0] <= r['ask'] <= FAV[1] and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1]),
        sum(r['win'] for r in rows if r['h'] == 4.0 and FAV[0] <= r['ask'] <= FAV[1] and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1),
        sum(r['ask'] for r in rows if r['h'] == 4.0 and FAV[0] <= r['ask'] <= FAV[1] and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1),
        pb_tail([r['ask'] for r in rows if r['h'] == 4.0 and FAV[0] <= r['ask'] <= FAV[1] and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1],
                sum(r['win'] for r in rows if r['h'] == 4.0 and FAV[0] <= r['ask'] <= FAV[1] and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1), True)))
    out('  rungs per cluster at h=4 (nesting factor): %.1f' % (len([r for r in rows if r['h'] == 4.0 and FAV[0] <= r['ask'] <= FAV[1] and r['spr'] <= MAXSPR + 1e-9 and r['size'] >= 1]) / max(1, len([k for k in reps_f if k[2] == 4.0]))))

    gate(True)
    out('-' * 110)
    out('11. POWER of a cluster-level favourite test (one-sided 5%, 80%): n = ((1.645 + 0.842) * sd / margin)^2, sd = per-cluster sd of the net payoff')
    for sdv in (0.25, 0.29, 0.32):
        out('  sd %.2f: ' % sdv + ', '.join('margin +%dc -> n %d' % (m, math.ceil(((1.645 + 0.842) * sdv / (m / 100.0)) ** 2)) for m in (1, 2, 3, 5)))
    out('  ladder-days available per calendar week ex NATGAS: 5 series x 5 weekdays = 25 (about 15-18 independent after metal/crude co-movement); weeks to n=300 clusters: %.0f' % (300 / 17.0))

    gate(False)
    out('-' * 110)
    out('12. DATE-LEVEL z (ex NATGAS, one mean per settle date; the unit that matters for a drift claim)')
    for h in (8.0, 4.0, 2.0):
        parts = []
        for ds in DATES:
            zz = [v[0] for k, v in zs.items() if k[2] == h and k[1] == ds and k[0] != 'NATGAS']
            zq = [v[1] for k, v in zs.items() if k[2] == h and k[1] == ds and k[0] != 'NATGAS']
            if zz:
                parts.append('%s: z_lad %+.2f z_perp %+.2f (n %d)' % (ds, smean(zz), smean(zq), len(zz)))
        out('  h=%g  ' % h + ' | '.join(parts))
    out('  min detectable date-level mean z (80%% power, one-sided 5%%), date sd 0.3: n dates 12 -> %.2f ; 20 -> %.2f ; 3 -> %.2f' % (
        (1.645 + 0.842) * 0.3 / math.sqrt(12), (1.645 + 0.842) * 0.3 / math.sqrt(20), (1.645 + 0.842) * 0.3 / math.sqrt(3)))

    out('-' * 110)
    out('13. Cost and capacity at the h=4 favourite representative (spread = ask - same-side bid; round trip if exited at the bid = spread + entry fee; held to settle = fee only)')
    rp4 = [r for (nm, ds, hh), r in reps_f.items() if hh == 4.0]
    out('  n %d: mean spread %.4f, median %.4f; mean entry fee %.4f; representative size min %.0f median %.0f max %.0f; clusters with size < 10: %d' % (
        len(rp4), smean(r['spr'] for r in rp4), st.median(r['spr'] for r in rp4), smean(fee(r['ask']) for r in rp4),
        min(r['size'] for r in rp4), st.median(r['size'] for r in rp4), max(r['size'] for r in rp4), sum(1 for r in rp4 if r['size'] < 10)))
    cr = [r for r in rp4 if r['nm'] in ('WTI', 'BRENT')]
    out('  POST-HOC LABEL ONLY (selected after seeing outcomes; NOT a rule): crude representatives at h=4: n %d wins %d, mean ask %.3f, mean perp-fair %.3f' % (
        len(cr), sum(r['win'] for r in cr), smean(r['ask'] for r in cr), smean(r['pf'] for r in cr)))

    gate(False)
    return reps_f, reps_l, STATS, CI, zs


# =====================================================================================================================
# MAIN
# =====================================================================================================================
def P(*a):
    print(' '.join(str(x) for x in a))


SERSET = set(v[0] for v in SPEC.values())
ALL_EV = set(e for e, r in EV.values())

# ---- A. what exists
P('#' * 110)
P('A. INPUTS')
P('snap frames loaded %d (%s to %s); settled.json entries %d; settle_values.json events %d' % (len(FR), iso(TS[0]), iso(TS[-1]), len(ST), len(SV)))
P('daily ladder events of the six series in settle_values.json by settle date: ' + ', '.join(
    '%s: %d' % (ds, sum(1 for (nm, d), v in EV.items() if d == ds)) for ds in sorted(set(d for (nm, d) in EV))))
fr_events = {}
for d in FR:
    for m in d['markets']:
        if m['series'] in SERSET and m['event'] not in fr_events and EVRE.match(m['event']):
            fr_events[m['event']] = m['close']
unscored = sorted((e, iso(c)) for e, c in fr_events.items() if e not in ALL_EV)
P('events of the six series seen in frames but with NO settle value (not resolved, cannot be scored): %s' % (unscored or 'none'))
P('12-20 and 12-25: ladder events with settle date 12-20 / 12-25 in frames: %s; in settle_values: %s' % (
    sorted(e for e in fr_events if e[-4:-2] in ('20', '25')) or 'none', sorted(k for k in SV if re.match(r'^K:KX[A-Z]+-26DEC(20|25)', k) and SV[k].get('series') in SERSET) or 'none'))

# ---- B. consistency check, ORIGINAL 18 ladder-days
P('#' * 110)
P('B. CONSISTENCY CHECK: outcomes from settled.json vs the ORIGINAL hard-coded intervals (and vs settle_values.json prints), 18 ladder-days')
rungs_all = {}      # ladder-day -> {market id: K}, every `greater` rung ever listed in any frame
for d in FR:
    for m in d['markets']:
        if m['series'] in SERSET and m.get('strike') and m['strike'].get('type') == 'greater' and m['event'] in ALL_EV:
            rungs_all.setdefault(m['event'], {})[m['id']] = float(m['strike']['floor'])
rows_o, audit_o = build_rows(ORIG_DATES)
used_ids = {}
for r in rows_o:
    used_ids.setdefault((r['nm'], r['ds']), {})[r['mid']] = r['K']
tot_listed = tot_used = 0
mm_int = mm_sv = mm_inside = mm_idk = 0
mm_list = []
for (nm, ds), (lo, hi) in INTERVAL_HARD.items():
    evid, rec = EV[(nm, ds)]
    for mid, K in rungs_all.get(evid, {}).items():
        tot_listed += 1
        pay = ST[mid][0]
        if abs(float(mid.rsplit('-T', 1)[1]) - K) > 1e-9:
            mm_idk += 1
            mm_list.append((mid, 'id strike != frame strike'))
        if not (K <= lo or K >= hi):
            mm_inside += 1
            mm_list.append((mid, 'rung inside hard interval'))
            continue
        y_int = 1.0 if K <= lo else 0.0
        if y_int != pay:
            mm_int += 1
            mm_list.append((mid, 'interval says %g settled.json says %g' % (y_int, pay)))
        if (1.0 if rec['v'] > K else 0.0) != pay:
            mm_sv += 1
            mm_list.append((mid, 'settle print %s vs K %g says %g, settled.json %g' % (rec['v'], K, 1.0 if rec['v'] > K else 0.0, pay)))
    tot_used += len(used_ids.get((nm, ds), {}))
P('rungs ever listed in any frame for the 18 ladder-days: %d; rung-ids at the decision frames (rows built): %d' % (tot_listed, tot_used))
P('rungs missing from settled.json: %d' % sum(1 for e in rungs_all for mid in rungs_all[e] if mid not in ST))
P('MISMATCHES  settled.json vs hard interval: %d   settled.json vs settle print (v > K): %d   rung strictly inside hard interval: %d   id-strike != frame-strike: %d' % (mm_int, mm_sv, mm_inside, mm_idk))
for x in mm_list[:40]:
    P('   ', x)
# rung-side outcomes inside the built rows
rows_mm = 0
for r in rows_o:
    lo, hi = INTERVAL_HARD[(r['nm'], r['ds'])]
    yes_int = 1 if r['K'] <= lo else 0
    w_int = yes_int if r['side'] == 'YES' else 1 - yes_int
    rows_mm += (w_int != r['win'])
P('rung-sides built at the decision frames: %d; side outcomes that differ from the hard-coded-interval outcome: %d' % (len(rows_o), rows_mm))
P('%-7s %-6s %-22s %-24s %-24s %12s %s' % ('series', 'date', 'event', 'hard interval (lo,hi]', 'settled.json bracket', 'print v', 'v inside hard / derived'))
INT_O = {}
for nm in SPEC:
    for ds in ORIG_DATES:
        evid, rec = EV[(nm, ds)]
        lo, hi = derived_interval(evid)
        INT_O[(nm, ds)] = (lo, hi)
        hl, hh = INTERVAL_HARD[(nm, ds)]
        P('%-7s %-6s %-22s %-24s %-24s %12s %s / %s' % (nm, ds, evid, '(%g, %g]' % (hl, hh), '(%g, %g]' % (lo, hi), rec['v'],
                                                      hl < rec['v'] <= hh, lo < rec['v'] <= hi))
same = sum(1 for k in INT_O if INT_O[k] == INTERVAL_HARD[k])
enc = sum(1 for k in INT_O if INTERVAL_HARD[k][0] <= INT_O[k][0] and INT_O[k][1] <= INTERVAL_HARD[k][1])
P('derived bracket identical to the hard-coded interval: %d of 18; derived bracket inside the hard interval (tighter or equal): %d of 18' % (same, enc))
P('settle clock T (settle_values close) vs the frozen clock, original 18: ' + ('; '.join('%s %s %s vs %s' % (nm, ds, iso(int(EV[(nm, ds)][1]['close'])), iso(frozen_T(nm, ds))) for nm in SPEC for ds in ORIG_DATES
                                                                                if int(EV[(nm, ds)][1]['close']) != frozen_T(nm, ds)) or 'identical'))
P('   (only KXWTI differs: event close 23:30Z vs the frozen 19:30Z settle clock; the primary run keeps 19:30Z for KXWTI, see docstring and section C)')

# ---- C. clocks and when the books resolve (all 24 ladder-days)
P('#' * 110)
P('C. SETTLE CLOCKS USED and when each ladder-day book resolves (first frame with no rung whose YES mid is in 5c-95c)')
P('%-7s %-6s %-22s %9s %9s %9s %16s %16s %9s' % ('series', 'date', 'event', 'close(sv)', 'T used', 'T frozen', 'last live frame', 'first resolved', 'print v'))
for ds in ORIG_DATES + NEW_DATES:
    for nm in SPEC:
        evid, rec = EV[(nm, ds)]
        last_live = None
        first_res = None
        for d in FR:
            ms = [m for m in d['markets'] if m['event'] == evid and m.get('strike') and m['strike'].get('type') == 'greater']
            if not ms:
                continue
            live = any(m.get('yb') is not None and m.get('ya') is not None and 0.05 < 0.5 * (m['yb'] + m['ya']) < 0.95 for m in ms)
            if live:
                last_live = d['ts']
                first_res = None
            elif last_live is not None and first_res is None:
                first_res = d['ts']
        P('%-7s %-6s %-22s %9s %9s %9s %16s %16s %9s' % (nm, ds, evid, iso(int(rec['close']))[6:], iso(used_T(nm, ds))[6:], iso(frozen_T(nm, ds))[6:],
                                                     iso(last_live) if last_live else 'n/a', iso(first_res) if first_res else 'n/a', rec['v']))

# ---- D. ORIGINAL 18 recomputed
INT_N = {(nm, ds): derived_interval(EV[(nm, ds)][0]) for nm in SPEC for ds in NEW_DATES}
P('#' * 110)
P('D. ORIGINAL 18 LADDER-DAYS (12-21, 12-22, 12-23; the design sample) RECOMPUTED, outcomes from settled.json, frozen clocks. Sections 0-13 of the original script follow.')
reps_fo, reps_lo, STATS_O, CI_O, zs_o = report('ORIGINAL', ORIG_DATES, rows_o, audit_o, INT_O, 'full')

# ---- E. NEW 12-24
rows_n, audit_n = build_rows(NEW_DATES)
P('#' * 110)
P('E. NEW LADDER-DAYS: 12-24 (6 ladder-days: forward date for the frozen rule). Sections 0-4, 6, 9-10, 12-13 of the original script (5, 7, 8, 11 are date-independent and not repeated).')
P('   clocks used: ' + '; '.join('%s T=%s' % (nm, iso(used_T(nm, '12-24'))) for nm in SPEC) + '  (event ids: ' + ', '.join(EV[(nm, '12-24')][0] for nm in SPEC) + ')')
reps_fn, reps_ln, STATS_N, CI_N, zs_n = report('NEW', NEW_DATES, rows_n, audit_n, INT_N, 'new')

# ---- verdict tables
def vtable(title, STATS, CI):
    P('-' * 110)
    P(title)
    P('%-3s %9s %5s %9s %14s %24s %12s' % ('h', 'clusters', 'wins', 'mean ask', 'net c/contract', '90% ladder-day interval', 'p(W>=obs)'))
    for h in HORIZONS:
        if (True, h) not in STATS:
            P('%-3g  none' % h)
            continue
        n, w, ma, mf, net, pv = STATS[(True, h)]
        lo_, hi_ = CI.get(h, (float('nan'), float('nan')))
        P('%-3g %9d %5d %9.3f %+14.2f %24s %12.3f' % (h, n, w, ma, 100 * net, '[%+.2f, %+.2f]' % (100 * lo_, 100 * hi_), pv))


P('#' * 110)
P('F. VERDICT TABLES (favourite side, rule frozen; net = win - ask - fee, cents per contract, one contract held to settle; interval = bootstrap over ladder-days, seed 109, 20,000 draws)')
vtable('F1. ORIGINAL 18 ladder-days (design sample; recomputed)', STATS_O, CI_O)
vtable('F2. NEW 12-24, 6 ladder-days (forward; n is tiny: one date)', STATS_N, CI_N)
rows_c = rows_o + rows_n
rows_c.sort(key=lambda r: 0)  # stable no-op (keeps original-then-new order within each series)
PR_SAVE = sys.stdout
INT_C = dict(INT_O)
INT_C.update(INT_N)
reps_fc, reps_lc, STATS_C, CI_C, zs_c = report('COMBINED', ORIG_DATES + NEW_DATES, rows_c, audit_o + audit_n, INT_C, 'quiet')
vtable('F3. COMBINED 24 ladder-days (DESCRIPTIVE ONLY: 18 of them are the design sample; 4 dates, not independent)', STATS_C, CI_C)
P('-' * 110)
P('F4. longshot mirror (wins / clusters, mean ask, net c): ' + ' | '.join(
    '%s h=%g: %d/%d ask %.3f net %+.2f p %.3f' % (lab, h, S[(False, h)][1], S[(False, h)][0], S[(False, h)][2], 100 * S[(False, h)][4], S[(False, h)][5])
    for lab, S in (('ORIG', STATS_O), ('NEW', STATS_N)) for h in HORIZONS if (False, h) in S))
exn = {}
for lab, reps in (('ORIGINAL', reps_fo), ('NEW', reps_fn)):
    cl = [r for (nm, ds, hh), r in reps.items() if hh == 4.0 and nm != 'NATGAS']
    exn[lab] = cl
    P('F5. %s h=4 favourite clusters EX NATGAS (K1 inputs): n %d, misses %d, mean ask %.3f, mean net %+.2f c' % (
        lab, len(cl), sum(1 for r in cl if not r['win']), smean(r['ask'] for r in cl), 100 * smean(r['win'] - r['ask'] - fee(r['ask']) for r in cl)))

# ---- G. per-ladder-day chosen rungs, new date
P('#' * 110)
P('G. NEW 12-24: the representative rung chosen for EVERY ladder-day x horizon (favourites; then longshots), for a hand check against the named frame file.')
P('   frame = latest recorded frame with ts <= T - h (and >= T - h - 1 h); open data/snaps/<date>/<HHMM>.json.gz, find market id, read yb/ya/ybs/yas.')
P('   NO side: ask = 1 - yb, bid = 1 - ya, size = ybs.  YES side: ask = ya, bid = yb, size = yas.  result = settled.json payout of the YES contract.')
P('%-6s %-3s %-12s %-6s %-34s %-9s %-4s %5s %5s %7s %6s %-6s %s' % ('series', 'h', 'T used', 'frame', 'market id', 'file', 'side', 'ask', 'bid', 'size', 'tau', 'YESpay', 'outcome'))
for lab, reps in (('FAV', reps_fn), ('LONG', reps_ln)):
    P('-- %s' % lab)
    for (nm, ds, hh), r in sorted(reps.items(), key=lambda kv: (list(SPEC).index(kv[0][0]), -kv[0][2])):
        P('%-6s %-3g %-12s %-6s %-34s %-9s %-4s %5.2f %5.2f %7.0f %6.2f %-6g %s' % (
            nm, hh, iso(r['T'])[6:] + ' (-%gh)' % hh, iso(r['frame'])[6:], r['mid'], FILEOF[r['frame']].split('snaps/')[1], r['side'], r['ask'], r['bid'], r['size'], r['tau'],
            ST[r['mid']][0], 'WIN' if r['win'] else 'LOSS'))
    have = set((k[0], k[2]) for k in reps)
    P('   ladder-day x horizon cells with NO qualifying %s side: %s' % (lab, ', '.join('%s h=%g' % (nm, h) for nm in SPEC for h in HORIZONS if (nm, h) not in have) or 'none'))
P('   frame/horizon audit (missing frames or events): %s' % (audit_n or 'none'))

# ---- G2. independent re-read of every chosen rung from the named frame file
P('-' * 110)
P('G2. SELF-CHECK: re-open the named frame file, find the market id, recompute side/ask/bid/size and the outcome from settled.json, and check frame ts <= T - h and >= T - h - 1 h')
bad = 0
nchk = 0
for reps in (reps_fn, reps_ln):
    for (nm, ds, hh), r in reps.items():
        d = json.load(gzip.open(os.path.join(R, FILEOF[r['frame']])))
        m = [x for x in d['markets'] if x['id'] == r['mid']][0]
        if r['side'] == 'YES':
            ask, bid, size = m['ya'], m['yb'], m['yas']
        else:
            ask, bid, size = round(1 - m['yb'], 4), round(1 - m['ya'], 4), m['ybs']
        pay = ST[r['mid']][0]
        win = (pay == 1.0) if r['side'] == 'YES' else (pay == 0.0)
        ok = (abs(ask - r['ask']) < 1e-9 and abs(bid - r['bid']) < 1e-9 and abs(size - r['size']) < 1e-9 and win == bool(r['win'])
              and d['ts'] == r['frame'] and r['T'] - hh * 3600 - 3600 <= d['ts'] <= r['T'] - hh * 3600 and m['event'] == EV[(nm, ds)][0])
        nchk += 1
        bad += (not ok)
P('   chosen rungs re-read: %d, disagreements: %d' % (nchk, bad))

# ---- H. WTI 12-24 clock sensitivity
P('#' * 110)
P('H. KXWTI-26DEC2418 CLOCK SENSITIVITY (favourite representative per horizon under three settle clocks; only WTI changes; primary = 19:30Z)')
for lab, Tx in (('PRIMARY frozen 19:30Z', frozen_T('WTI', '12-24')), ('literal event close 23:30Z (frames after the book resolved: look-ahead)', int(EV[('WTI', '12-24')][1]['close'])),
                ('one hour earlier 18:30Z (hypothesis, books resolve ~1 h earlier on 12-24)', frozen_T('WTI', '12-24') - 3600)):
    rw, au = build_rows(NEW_DATES, clock={('WTI', '12-24'): Tx}, names=['WTI'])
    rp = rep_sides(rw, FAV, 0.90)
    cells = []
    for h in HORIZONS:
        r = rp.get(('WTI', '12-24', h))
        cells.append('h=%g: %s' % (h, ('%s %s K%g ask %.2f frame %s %s' % (r['side'], r['mid'].split('-')[-1], r['K'], r['ask'], iso(r['frame'])[6:], 'WIN' if r['win'] else 'LOSS')) if r else 'no rung%s' % (' (no frame)' if any(a[2] == h for a in au) else '')))
    P('  %s\n     ' % lab + '\n     '.join(cells))
    alt_rows = [r for r in rows_n if r['nm'] != 'WTI'] + rw
    _, _, S_alt, _, _ = report('ALT', NEW_DATES, alt_rows, [], INT_N, 'quiet')
    P('     -> all six ladder-days under this WTI clock: ' + '; '.join('h=%g n %d wins %d net %+.2f c' % (h, S_alt[(True, h)][0], S_alt[(True, h)][1], 100 * S_alt[(True, h)][4]) for h in HORIZONS if (True, h) in S_alt))

# ---- I. MDE
P('#' * 110)
P('I. MINIMUM DETECTABLE EFFECT of the cluster-level favourite test (one-sided 5%, 80% power): MDE = (1.645 + 0.842) * sd / sqrt(n), sd = per-cluster sd of the net payoff')
for lab, n in (('NEW 12-24 all six ladder-days', 6), ('NEW ex natgas', 5), ('ORIGINAL', 18), ('COMBINED', 24)):
    P('  %-30s n %2d: ' % (lab, n) + ', '.join('sd %.2f -> %.1f c' % (s_, 100 * (1.645 + 0.842) * s_ / math.sqrt(n)) for s_ in (0.25, 0.29, 0.32)))
for lab, reps in (('ORIGINAL', reps_fo), ('NEW', reps_fn)):
    for h in (4.0,):
        v = [r['win'] - r['ask'] - fee(r['ask']) for (nm, ds, hh), r in reps.items() if hh == h]
        P('  observed per-cluster sd of net payoff, %s h=%g: %.3f (n %d; with %d misses this under-states the true sd, which is why the planning sd 0.25-0.32 is used above)' % (
            lab, h, st.pstdev(v) if v else float('nan'), len(v), sum(1 for x in v if x < 0)))
P('  the original idea (LADDERFAIR-109) computes the n needed for +1c/+2c/+3c at sd 0.29: 5202 / 1301 / 578 clusters (section 11 of D).')
P('  date-level (K2/K3): ONE new settle date -> a date mean z has no sampling distribution (needs >= 2 dates, the idea requires >= 12): no date-level test can be run on 12-24 alone.')
P('  one win turned into a miss lowers a cluster-mean net by 1/n = %.1f c at n = 6 (%.1f c at n = 18, %.1f c at n = 24); a cluster win pays about +%.1f c, a miss about -%.1f c (mean ask 0.90).' % (
    100.0 / 6, 100.0 / 18, 100.0 / 24, 100 * (1 - 0.90 - fee(0.90)), 100 * (0.90 + fee(0.90))))
P('  exact bound with zero misses: after 0 misses in 6 clusters the one-sided 95%% upper bound on the true miss rate is %.1f%% (mean ask implies a miss rate of about 10%%); after 0 in 4: %.1f%%.' % (100 * binom_upper_zero(6), 100 * binom_upper_zero(4)))
