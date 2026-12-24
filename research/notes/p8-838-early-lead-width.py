"""P8-838 (researcher, desk P8): execute the measurement pre-registered in research/ideas/OVERREACT-838.md.

Question: at 12-20 h before the 04:59Z close, is the quoted width (probit sd) of the AAA day-ahead ladders
KXAAAGASD / KXDIESELD narrower than the realised error of its centre against the eventual AAA print, i.e. is
E[z^2] > 1 with z = (print - centre) / quoted sd, by enough to pay the 'outside' bracket after the taker fee
and half-spreads?

Inputs (read only): data/snaps/*/*.json.gz (ladder frames, synced ledger), research/notes/p4-aaa-history-2026-12-24/{gas,diesel}_prints.csv
(print bracket (lo,hi], the TARGET only: it is never an input to a frame's fit), engine/fees.py (kalshi_fee).
Nothing is written; run:  python3 -I research/notes/p8-838-early-lead-width.py   (repo root)

Unit of evidence = ONE CALENDAR DATE. Gas and diesel of one date are averaged within the date, never pooled as two clusters.
Variants (at most 3, ALL printed; V0 is the idea's pre-registered statistic and the only one the verdict uses):
  V0  pre-registered: per-event mean z^2 over every fitted frame with lead 12-20 h (as overreact-837-d-width.py), sd floor 0.15c
  V1  decision frame only: first fitted frame at least 12 h before the close, sd floor 0.15c
  V2  as V0 but sd floor 0.30c (guards against collapsed 3-rung fits inflating z)
Fit rules (unchanged from the idea): probit of rung mids 0.04-0.96, spread <= 4c, >= 3 rungs.
"""
import csv, datetime, glob, gzip, json, math, random, re, sys, collections, itertools, statistics as st
sys.path.insert(0, '.')
from engine.fees import kalshi_fee
from statistics import NormalDist
N = NormalDist()
C = 100  # lot size for the fee (the fee is per order, rounded up to the cent)

def prints(n):
    r = list(csv.DictReader(open(f'research/notes/p4-aaa-history-2026-12-24/{n}_prints.csv')))
    return {datetime.date.fromisoformat(x['date']): (float(x['lo']), float(x['hi'])) for x in r}
PR = {'KXAAAGASD': prints('gas'), 'KXDIESELD': prints('diesel')}
SER = {'KXAAAGASD': 'gas', 'KXDIESELD': 'diesel'}

ev = collections.defaultdict(lambda: collections.defaultdict(list))
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt'))
    for m in d['markets']:
        if m['series'] in PR and m.get('yb') is not None and m.get('ya') is not None and m.get('strike'):
            ev[(m['series'], m['event'])][d['ts']].append(dict(k=m['strike']['floor'], yb=m['yb'], ya=m['ya'], ybs=m.get('ybs') or 0.0,
                                                               yas=m.get('yas') or 0.0, close=m['close']))
def evdate(e):
    mo = re.search(r'-26([A-Z]{3})(\d\d)$', e)
    return datetime.date(2026, {'DEC': 12, 'NOV': 11}[mo.group(1)], int(mo.group(2)))

def fit(rows, floor):
    pts = [(r['k'], (r['yb'] + r['ya']) / 2) for r in rows if 0.04 < (r['yb'] + r['ya']) / 2 < 0.96 and r['ya'] - r['yb'] <= 0.04]
    if len(pts) < 3: return None
    xs = [N.inv_cdf(1 - m) for _, m in pts]; ys = [k for k, _ in pts]
    mx = sum(xs) / len(xs); my = sum(ys) / len(ys); sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0: return None
    s = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    if s <= 0: return None
    return (my - s * mx) * 100, max(s * 100, floor), len(pts)   # centre c, sd s (cents), rungs used

HOLIDAY = lambda d: datetime.date(2026, 12, 25) <= d <= datetime.date(2026, 12, 28)

# ---------------------------------------------------------------- inventory of events
print('=== 0. event inventory (every KXAAAGASD / KXDIESELD event in data/snaps) ===')
scored = {}   # (ser,date) -> frames
inv = []
for (ser, e), fr in sorted(ev.items(), key=lambda kv: (evdate(kv[0][1]), kv[0][0])):
    ds = evdate(e); close = list(fr.values())[0][0]['close']
    leads = sorted((close - ts) / 3600 for ts in fr)
    early = [t for t in fr if (close - t) / 3600 >= 12]
    fitted = [t for t in sorted(fr) if (close - t) / 3600 >= 12 and fit(fr[t], 0.15)]
    has_print = ds in PR[ser]
    if not has_print: why = 'PENDING: no print in the P4 csv yet (not scored, not guessed)'
    elif not early: why = 'EXCLUDED: no frame at lead >= 12 h (earliest frame at %.1f h; recorder started after the listing)' % max(leads)
    elif not fitted: why = 'EXCLUDED: %d frames at lead >= 12 h but none passes the fit rule (>=3 two-sided rungs, mid .04-.96, spread <= 4c)' % len(early)
    else: why = 'SCORED'
    inv.append((ser, ds, why))
    print('%-9s %s frames %2d lead %.1f..%.1f h  frames>=12h %d fitted %d print %s -> %s' % (ser, ds, len(fr), min(leads), max(leads), len(early), len(fitted), 'yes' if has_print else 'no', why))
    if why == 'SCORED': scored[(ser, ds)] = fr

# ---------------------------------------------------------------- per-event statistics, per variant
def variant(floor, decision_only):
    out = {}
    for (ser, ds), fr in scored.items():
        lo, hi = PR[ser][ds]; y = (lo + hi) / 2 * 100
        close = list(fr.values())[0][0]['close']
        frames = []
        for ts in sorted(fr):
            lead = (close - ts) / 3600
            r = fit(fr[ts], floor)
            if r and lead >= 12:
                c, s, n = r; frames.append((lead, c, s, n, y, (y - c) / s))
        use = frames[:1] if decision_only else [f for f in frames if f[0] < 20]
        if not use: continue
        out[(ser, ds)] = dict(z2=st.mean(f[5] ** 2 for f in use), nfr=len(use), lead=use[0][0], c=use[0][1], s=use[0][2], y=y,
                              err=use[0][4] - use[0][1], z=use[0][5])
    return out
VARS = {'V0': variant(0.15, False), 'V1': variant(0.15, True), 'V2': variant(0.30, False)}

# ---------------------------------------------------------------- bootstrap / chi2 helpers
def pct(sorted_vals, q):
    i = q * (len(sorted_vals) - 1); lo = int(math.floor(i)); hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (i - lo)
def boot_ci(vals, rng, B=20000):
    n = len(vals)
    if n <= 5:   # exhaustive: all n^n equally likely resamples
        ms = sorted(sum(c) / n for c in itertools.product(vals, repeat=n))
    else:
        ms = sorted(sum(rng.choice(vals) for _ in range(n)) / n for _ in range(B))
    return pct(ms, 0.05), pct(ms, 0.95)
def gam_p(a, x):   # regularised lower incomplete gamma, series
    if x <= 0: return 0.0
    term = s = 1.0 / a; n = 0
    while abs(term) > 1e-14 * abs(s) and n < 5000:
        n += 1; term *= x / (a + n); s += term
    return s * math.exp(-x + a * math.log(x) - math.lgamma(a))
def chi2_q(df, p):
    lo, hi = 0.0, 200.0
    for _ in range(200):
        m = (lo + hi) / 2
        if gam_p(df / 2, m / 2) < p: lo = m
        else: hi = m
    return (lo + hi) / 2

rng = random.Random(838)
print('\n=== 1. z^2 by date (gas and diesel of one date averaged; one date = one cluster) ===')
summary = {}
for v, res in VARS.items():
    print('\n-- %s --' % v)
    for (ser, ds), r in sorted(res.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        print('  %-6s %s lead %.1fh c=%.2f sd=%.2fc print=%.2f err=%+.2fc z=%+.2f  z2(stat)=%.2f  frames=%d' % (SER[ser], ds, r['lead'], r['c'], r['s'], r['y'], r['err'], r['z'], r['z2'], r['nfr']))
    bydate = collections.defaultdict(list)
    for (ser, ds), r in res.items(): bydate[ds].append((ser, r))
    dates = sorted(bydate)
    dz2 = [st.mean(r['z2'] for _, r in bydate[d]) for d in dates]
    for d, x in zip(dates, dz2):
        print('  date %s%s: z^2 = %.2f (%s)' % (d, ' [holiday-week, reported separately]' if HOLIDAY(d) else '', x, '+'.join(SER[s_] for s_, _ in bydate[d])))
    main = [(d, x) for d, x in zip(dates, dz2) if not HOLIDAY(d)]
    vals = [x for _, x in main]
    m = st.mean(vals); lo, hi = boot_ci(vals, rng)
    print('  DATES scored n=%d | date-level mean z^2 = %.2f (sqrt %.2f) | 90%% bootstrap (exhaustive, n<=5) [%.2f, %.2f] | median %.2f' % (len(vals), m, math.sqrt(m), lo, hi, st.median(vals)))
    loo = [st.mean(vals[:i] + vals[i + 1:]) for i in range(len(vals))]
    print('  leave-one-date-out means: %s  (smallest = drop the largest date -> %.2f)' % (['%.2f' % x for x in loo], min(loo)))
    summary[v] = dict(vals=vals, mean=m, lo=lo, hi=hi, dates=[d for d, _ in main])
    if v == 'V1':
        for sname in ('KXAAAGASD', 'KXDIESELD'):
            zz = [r['z'] ** 2 for (s_, ds), r in res.items() if s_ == sname and not HOLIDAY(ds)]
            if zz:
                S = sum(zz); df = len(zz)
                print('  %s-only (one z per date, decision frame), n=%d: sum z^2=%.2f; normal-theory 90%% CI for E[z^2] = [%.2f, %.2f] (assumes z ~ N(0,s^2): optimistic given one 3-sigma date)' % (SER[sname], df, S, S / chi2_q(df, 0.95), S / chi2_q(df, 0.05)))

# ---------------------------------------------------------------- centre error vs quoted sd (cents)
print('\n=== 2. centre error vs ladder-implied sd at the decision frame (V1), cents ===')
res = VARS['V1']
bydate = collections.defaultdict(list)
for (ser, ds), r in res.items(): bydate[ds].append((ser, r))
errs = []; sds = []
for ds in sorted(bydate):
    es = [r['err'] for _, r in bydate[ds]]; ss = [r['s'] for _, r in bydate[ds]]
    nv = []   # naive reference: previous date's print (reference only; assumed published before the 13:00Z listing)
    for ser, r in bydate[ds]:
        pm = PR[ser].get(ds - datetime.timedelta(days=1))
        if pm: nv.append(r['y'] - (pm[0] + pm[1]) / 2 * 100)
    print('  %s centre error (print-centre) %s: %s | quoted sd %s | naive (print - prior-day print): %s' % (ds, [SER[s_] for s_, _ in bydate[ds]], ['%+.2f' % e for e in es], ['%.2f' % s for s in ss], ['%+.2f' % e for e in nv]))
    errs.append(st.mean(es)); sds.append(st.mean(ss))
rms = lambda xs: math.sqrt(sum(x * x for x in xs) / len(xs))
print('  date-level (n=%d): RMS centre error %.2fc vs RMS quoted sd %.2fc (ratio %.2f); mean |error| %.2fc; mean signed error %+.2fc' % (len(errs), rms(errs), rms(sds), rms(errs) / rms(sds), st.mean(abs(e) for e in errs), st.mean(errs)))
print('  (error also carries up to +-0.25c of print-bracket rounding because the print is a 0.5c bracket and its mid is used)')

# ---------------------------------------------------------------- outside bracket: fee + half-spread + sizes, at the decision frame
print('\n=== 3. the long-width (outside) bracket at the decision frame: NO@K1 + YES@K2 at the asks, 100 lots, taker fee from engine/fees.py ===')
def p_out(c, s, K1, K2, m):   # model P(print <= K1 or > K2) if the true sd is m x quoted (K in dollars, c and s in cents)
    return 1 - (N.cdf((K2 * 100 - c) / (m * s)) - N.cdf((K1 * 100 - c) / (m * s)))
bk = {}
for (ser, ds), fr in sorted(scored.items(), key=lambda kv: (kv[0][1], kv[0][0])):
    lo_, hi_ = PR[ser][ds]
    close = list(fr.values())[0][0]['close']
    for ts in sorted(fr):
        if (close - ts) / 3600 < 12: break
        r = fit(fr[ts], 0.15)
        if not r: continue
        c, s, n = r
        rows = sorted(fr[ts], key=lambda q: q['k'])
        below = [q for q in rows if q['k'] * 100 <= c]; above = [q for q in rows if q['k'] * 100 > c]
        if not below or not above: continue
        a, b = below[-1], above[0]
        yes = lambda K: 1 if K <= lo_ else (0 if K >= hi_ else None)
        y1, y2 = yes(a['k']), yes(b['k'])
        if y1 is None or y2 is None: print('  %s %s strike inside the print bracket: undecided' % (SER[ser], ds)); break
        out = 1 if (y1 == 0 or y2 == 1) else 0
        no_ask = 1 - a['yb']; yes_ask = b['ya']; cost = no_ask + yes_ask
        fee = (kalshi_fee(no_ask, C) + kalshi_fee(yes_ask, C)) / C
        hs = ((a['ya'] - a['yb']) + (b['ya'] - b['yb'])) / 4   # mean half-spread per leg ($); it is already INSIDE the ask prices
        imp = (1 - (a['yb'] + a['ya']) / 2) + (b['yb'] + b['ya']) / 2
        net = out - cost - fee
        size = min(a['ybs'], b['yas'])
        mp = p_out(c, s, a['k'], b['k'], 1.0)
        be = float('nan')
        if p_out(c, s, a['k'], b['k'], 8.0) - cost - fee >= 0:
            if mp - cost - fee >= 0: be = 1.0
            else:
                l_, h_ = 1.0, 8.0
                for _ in range(80):
                    mm = (l_ + h_) / 2
                    if p_out(c, s, a['k'], b['k'], mm) - cost - fee < 0: l_ = mm
                    else: h_ = mm
                be = (l_ + h_) / 2
        bk[(ser, ds)] = dict(net=net, imp=imp, out=out, size=size, cost=cost, fee=fee, hs=hs, be=be, c=c, s=s, K1=a['k'], K2=b['k'], wall=fee + 2 * hs)
        print('  %-6s %s lead %.1fh K1 %.3f K2 %.3f centre %.2f sd %.2fc | ask cost %.3f + fee %.3f | half-spread/leg %.3f -> wall %.3f | outside paid %d net %+.3f | mid-implied P(out) %.3f probit P(out) %.3f | break-even sd x%.2f | min ask-leg size %.1f' % (
            SER[ser], ds, (close - ts) / 3600, a['k'], b['k'], c, s, cost, fee, hs, fee + 2 * hs, out, net, imp, mp, be, size))
        break
dates = sorted({ds for _, ds in bk if not HOLIDAY(ds)})
dnet = []; dimp = []; dwall = []
for ds in dates:
    rs_ = [v for (s_, d_), v in bk.items() if d_ == ds]
    dnet.append(st.mean(v['net'] for v in rs_)); dimp.append(st.mean(v['imp'] for v in rs_)); dwall.append(st.mean(v['wall'] for v in rs_))
n = len(dates)
print('  date-level (twins averaged), net per $1 pair %s ; mean %+.3f ; mid-implied P(out) %s' % (['%+.3f' % x for x in dnet], st.mean(dnet), ['%.3f' % x for x in dimp]))
print('  wall (taker fee + two half-spreads) per pair by date: %s -> mean %.3f; a fairly priced ladder loses this on average' % (['%.3f' % x for x in dwall], st.mean(dwall)))
pall = 1.0
for x in dimp: pall *= x
print('  P(all %d dates outside | mid-implied probabilities, independent) = %.3f ; Clopper-Pearson one-sided 95%% lower bound on the true hit rate from %d/%d = %.3f vs mean implied %.3f' % (n, pall, n, n, 0.05 ** (1 / n), st.mean(dimp)))
print('  realised net per pair = three binary wins, one of them (12-22) a regime turn; a payoff test needs ~200 dates for +10c (idea file): NOT evidence of edge (LESSONS P8-10).')
cap_ok = [ds for ds in dates if any(v['size'] >= 25 for (s_, d_), v in bk.items() if d_ == ds)]
cap_both = [ds for ds in dates if all(v['size'] >= 25 for (s_, d_), v in bk.items() if d_ == ds)]
print('  K2 interim (both ask legs >= 25 contracts at the decision frame): %d of %d dates have it on at least one twin (%s), %d on every twin; min ask-leg size by event: %s' % (
    len(cap_ok), n, [str(d) for d in cap_ok], len(cap_both), {'%s%s' % (SER[s_][:3], d_.day): v['size'] for (s_, d_), v in sorted(bk.items(), key=lambda kv: kv[0][1])}))

print('\n=== 4. model-free hurdle: hit rate the outside bracket needs vs what 3 dates can show (no Gaussian assumption) ===')
by_d = collections.defaultdict(list)
for (s2, d2), x in bk.items():
    if not HOLIDAY(d2): by_d[d2].append(x)
req = {d2: st.mean(x['cost'] + x['fee'] for x in xs) for d2, xs in by_d.items()}
imp_d = {d2: st.mean(x['imp'] for x in xs) for d2, xs in by_d.items()}
print('  required P(outside) to break even (ask cost + taker fee per $1 pair), by date: %s ; mean %.3f' % ({str(d): round(v, 3) for d, v in sorted(req.items())}, st.mean(req.values())))
print('  mid-implied P(outside) by date:                                                     %s ; mean %.3f' % ({str(d): round(v, 3) for d, v in sorted(imp_d.items())}, st.mean(imp_d.values())))
print('  gap required - implied (the wall, in probability): mean %.3f ; observed hit rate 3/3 = 1.00 with one-sided 95%% lower bound %.3f < mean required %.3f -> the data cannot show the hit rate clears the wall' % (st.mean(req[d] - imp_d[d] for d in req), 0.05 ** (1 / len(req)), st.mean(req.values())))
print('  required width multiple from the idea\'s own table (overreact-837-breakeven.out.txt, centre mid-bracket, 1-2c half-spread): x1.13-1.18 at quoted sd 0.30c, x1.18-1.26 at 0.50c, x1.28-1.42 at 0.75c.')
print('  measured date-level sqrt(mean z^2): V0 %.2f [%.2f, %.2f], V1 %.2f, V2 %.2f -> point estimate is above the hurdle, the interval spans 1.0 and the hurdle.' % (
    math.sqrt(summary['V0']['mean']), math.sqrt(summary['V0']['lo']), math.sqrt(summary['V0']['hi']), math.sqrt(summary['V1']['mean']), math.sqrt(summary['V2']['mean'])))
print('  Note: a Gaussian re-pricing of the bracket with the fitted centre/sd was NOT used: the probit P(out) differs from the rung-mid P(out) by 0.05-0.24 (section 3), so it would manufacture an edge or a loss from fit error alone.')
print('  Net-of-wall edge supported by the data: NONE. Point estimate if the width were really 2x quoted: gross about +0.2 per pair (idea file), unproven.')

# ---------------------------------------------------------------- the pending dates (no print read; look-ahead free)
print('\n=== 5. pending dates: decision-frame fit recorded now (print not read), scored only when the print enters the P4 csv ===')
for (ser, ds, why) in inv:
    if why.startswith('PENDING'):
        fr = [v for (s_, e), v in ev.items() if s_ == ser and evdate(e) == ds][0]
        close = list(fr.values())[0][0]['close']
        rec_f = [(ts, fit(fr[ts], 0.15)) for ts in sorted(fr) if (close - ts) / 3600 >= 12 and fit(fr[ts], 0.15)]
        if rec_f:
            ts, (c, s, n_) = rec_f[0]
            print('  %s %s decision frame lead %.1fh centre %.2fc sd %.2fc (%d rungs) -> z^2 when the print is recorded' % (SER[ser], ds, (close - ts) / 3600, c, s, n_))
        else:
            f0 = sorted(fr)[0]
            print('  %s %s: no fitted frame at lead >= 12 h (first-frame rung spreads %s) -> would be EXCLUDED, not scored' % (SER[ser], ds, ['%.2f' % (r['ya'] - r['yb']) for r in sorted(fr[f0], key=lambda q: q['k'])]))

# ---------------------------------------------------------------- what could 15 dates resolve? (light-tailed best case)
print('\n=== 6. resolution of the pre-registered K1 rule at n=15 dates (simulation, z ~ N(0, true E[z^2]); light-tailed = optimistic) ===')
print('  K1: KILL if mean z^2 < 1.3 or 90% bootstrap lower bound < 1.0 ; SUPPORTED if mean >= 2.0 and lower bound >= 1.3 ; else unresolved')
rs = random.Random(8380)
for true in (1.0, 1.5, 2.0, 3.0, 4.5):
    k = s_ = u = 0; sims = 300
    for _ in range(sims):
        zs = [rs.gauss(0, math.sqrt(true)) ** 2 for _ in range(15)]
        m = sum(zs) / 15
        bs = sorted(sum(rs.choice(zs) for _ in range(15)) / 15 for _ in range(300))
        lo_ = pct(bs, 0.05)
        if m < 1.3 or lo_ < 1.0: k += 1
        elif m >= 2.0 and lo_ >= 1.3: s_ += 1
        else: u += 1
    print('  true E[z^2]=%.1f: killed %.0f%%  supported %.0f%%  unresolved %.0f%%  (%d sims)' % (true, 100 * k / sims, 100 * s_ / sims, 100 * u / sims, sims))

# ---------------------------------------------------------------- verdict by the idea's own rule
print('\n=== 7. VERDICT by the idea\'s own pre-registered rule ===')
s0 = summary['V0']; n0 = len(s0['vals'])
print('  V0 scored dates (non-holiday): %d: %s ; z^2 by date %s ; mean %.2f ; 90%% bootstrap [%.2f, %.2f]' % (n0, [str(d) for d in s0['dates']], ['%.2f' % x for x in s0['vals']], s0['mean'], s0['lo'], s0['hi']))
for v in ('V1', 'V2'):
    print('  variant %s: n=%d mean %.2f [%.2f, %.2f] (sensitivity only, not used for the verdict)' % (v, len(summary[v]['vals']), summary[v]['mean'], summary[v]['lo'], summary[v]['hi']))
print('  K1 is armed at 2027-01-20 or the 15th scored date; a seat needs >= 20 scored dates and K1 supported. Scored dates now: %d of 15.' % n0)
print('  K1 literal read on today\'s numbers (NOT armed): mean >= 2.0: %s; lower bound %.2f %s 1.3 -> not supported; lower bound %.2f %s 1.0 -> kill clause would%s fire.' % ('yes' if s0['mean'] >= 2.0 else 'no', s0['lo'], '<' if s0['lo'] < 1.3 else '>=', s0['lo'], '<' if s0['lo'] < 1.0 else '>=', '' if s0['lo'] < 1.0 else ' not'))
print('  VERDICT: INCONCLUSIVE (n=%d dates, minimum 15 for K1 and 20 for a seat; one date, the 12-22 regime turn, carries the mean; gas and diesel of 12-22 are one cluster).' % n0)
print('  No edge claimed, no seat requested.')
