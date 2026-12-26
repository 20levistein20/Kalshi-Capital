"""PASSTHROUGH-412 (desk P4, quant): calibration and favourite/longshot structure of the national AAA gasoline ladders
KXAAAGASD (daily) and KXAAAGASW (weekly) on Kalshi's own history (engine.panel.history_frames: hourly candle frames),
instead of the 12 events of PASSTHROUGH-408.  PAPER money, measurement only, no bot, no edge claimed.
stdlib + engine imports only, deterministic (fixed seed), read-only on data/, no network.
Run from the repo root:  python3 -I -W ignore research/notes/p4-gas-calib-history-2026-12-26.py

PRE-DECLARED METHOD (this docstring was written before any price, outcome or statistic was computed; before writing it
I had looked only at COUNTS: how many events/rungs exist, the close clock times (03:59 or 04:59Z), the candle row layout,
and one printed frame record - no price distribution, no outcome, no print-vs-ladder number):
 1. Sample: every settled event of KXAAAGASD and KXAAAGASW in panel.history_markets that has at least one hourly candle
    frame.  Events without candles are counted and listed as dropped.  Outcome = history `res` (YES payout), print =
    panel.prints()[event]['v'].  Frames from panel.history_frames only.  yb/ya are the CLOSING best bid/ask of the hour,
    sizes are 0 (DEPTH UNKNOWN), no perps.  Fills are assumed AT THE TOUCH (buy YES at ya, buy NO at 1-yb) - that
    already pays half the quoted spread against the mid, so "half the spread" is NOT charged a second time.
 2. Unit of independence = the CLOSE DAY (event).  All rungs of one close in one cell are averaged into ONE number (nested
    rungs are one bet).  Cluster tests are by event (= close day) and, as a second check, by ISO calendar week of the close
    (the weekly series has one event per week, so there the two coincide).
 3. Horizons: for each event the frame whose ts is closest to close - h, h in {24,12,6,3,1} hours, accepted only if
    |ts-(close-h)| <= 30 min and ts <= close (frames are hour-end stamps; no frame after the close is used).  If an event
    has no such frame it is absent at that horizon (a daily ladder opens ~16h before the close, so 24h is mostly empty).
 4. Price cells (cents of the price paid, [lo,hi), last cell includes 99): 1-5, 5-10, 10-25, 25-50, 50-75, 75-90, 90-95,
    95-99.  Sides: buy YES at ya; buy NO at na = 1-yb.  Per series x horizon x cell x side = 2*5*8*2 = 160 declared cells.
    A quote needs its own side present (ya for YES, yb for NO) and 0<price<1.
 5. Per-contract net = payout - price - fee, payout = res (YES) or 1-res (NO); fee = engine.fees.kalshi_fee(price, C=30)/30
    (ceil(0.07*C*p*(1-p)) cents per ORDER of 30, as in PASSTHROUGH-408; sizes unknown so C=30 is an assumption), D/W series
    maker fee is 0 but we only TAKE.  Reported per cell: n_events (close days), n_rungs, events that LOST (event-mean net<0),
    gross mean, net mean (equal weight per event), and a one-sided sign-flip permutation p-value (H1: mean net > 0) on the
    event-level values (exact enumeration when n<=16, else 20000 random sign vectors, seed 412), plus the same p clustered by
    ISO week.  A cell is TESTED only if n_events >= 10; m = number of tested cells = the Bonferroni divisor (also shown
    against the full 160).  Bonferroni threshold = 0.05/m on the close-day p.
 6. Halves: the series' events (those with frames) sorted by close date, first ceil(n/2) = first half, rest = second half
    (fixed per series, not per cell).  A cell COUNTS only if its net mean is > 0 in BOTH halves (a half with no event in
    the cell = fails).  SURVIVOR = counts AND close-day p < 0.05/m.  ROBUST survivor additionally has week-cluster p < 0.05/m.
 7. Ladder centre: per event and horizon, rungs with both yb and ya; mid=(yb+ya)/2; centre = linear interpolation of the
    strike where the mid first crosses 0.5 going up in strike (adjacent pair mid_i>=0.5>mid_{i+1}); no crossing -> event
    absent at that horizon.  error = (print - centre) in cents.  Per series x horizon: n, bias (mean), sd, t of the mean by
    close day, two-sided sign-flip p by close day and by ISO week, Bonferroni over the 10 series x horizon tests.
 8. Stale quotes: `volh` (the hour's traded volume, candle row[4]) == 0 or missing flags the closing quote of that hour
    as stale (a standing book with no trade in the hour).  Reported: the share of rung-quotes at each horizon frame that
    are stale, the number of (event, hour) frames in the whole history whose rungs all had zero volume, a cross-check on the
    raw candle files, and the stale share inside each cell that counts.
 9. POST-HOC ADDENDUM (written AFTER the cell table was seen, so it is exploratory and labelled so): the 9 nominal survivors are
    all 90-100c asks that never lost, where a sign-flip test is not informative (payoff +1..7c on a win, -90c+ on a loss),
    so section POST-HOC adds (a) per surviving-type cell the exact one-sided 95% upper bound on the loss probability against the
    break-even loss rate, (b) a price-by-price breakdown of the 95-99c asks, (c) why the ladder centre is missing at short
    horizons.  None of it changes a pre-declared number.
10. Verdict language: sizes are unknown; a result is a LEAD to confirm on recorded frames, not a seat.  A null is reported
    as a null.
"""
import sys, os, json, math, glob, random, datetime, collections, statistics as st
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel
from engine import fees

DATA = Path('data')
SERIES = ('KXAAAGASD', 'KXAAAGASW')
HORIZONS = (24, 12, 6, 3, 1)
CELLS = [(1, 5), (5, 10), (10, 25), (25, 50), (50, 75), (75, 90), (90, 95), (95, 100)]
CLIP = 30
MIN_EV = 10
TOL = 1800
UTC = datetime.timezone.utc
U = lambda ts: datetime.datetime.fromtimestamp(ts, UTC)
week = lambda ts: '%d-W%02d' % U(ts).isocalendar()[:2]
rng = random.Random(412)


def fee_pc(p):
    return fees.kalshi_fee(p, CLIP) / CLIP


def cell_of(p):
    c = int(round(p * 100))
    for i, (lo, hi) in enumerate(CELLS):
        if lo <= c < hi:
            return i
    return None


def signflip_p(vals, two_sided=False, nmc=20000):
    """p of the sign-flip permutation test of mean(vals) (H0: symmetric about 0)."""
    n = len(vals)
    if n == 0:
        return float('nan')
    obs = sum(vals) / n
    cnt = tot = 0
    if n <= 16:
        for mask in range(1 << n):
            s = sum(v if (mask >> i) & 1 else -v for i, v in enumerate(vals)) / n
            tot += 1
            cnt += (abs(s) >= abs(obs) - 1e-12) if two_sided else (s >= obs - 1e-12)
    else:
        for _ in range(nmc):
            s = sum(v if rng.random() < 0.5 else -v for v in vals) / n
            tot += 1
            cnt += (abs(s) >= abs(obs) - 1e-12) if two_sided else (s >= obs - 1e-12)
    return cnt / tot


def by_week(items):
    """items: [(close_ts, value)] -> list of weekly means."""
    d = collections.defaultdict(list)
    for t, v in items:
        d[week(t)].append(v)
    return [sum(v) / len(v) for v in d.values()]


# ------------------------------------------------------------------ load
hm = panel.history_markets(DATA)
pr = panel.prints(DATA)
ev_meta = {}          # event -> dict(series, close, res{id:res}, strike{id:K})
for mid, ln in hm.items():
    m = ln['m']
    if m.get('series') not in SERIES or ln.get('res') is None:
        continue
    e = ev_meta.setdefault(m['event'], {'series': m['series'], 'close': m['close'], 'res': {}, 'K': {}})
    e['res'][mid] = ln['res']
    e['K'][mid] = (m.get('strike') or {}).get('floor')
frames = collections.defaultdict(dict)    # event -> {ts: [rec,...]}
nfr_all = 0
for fr in panel.history_frames(DATA):
    for r in fr['markets']:
        if r.get('series') in SERIES and r['event'] in ev_meta and r['id'] in ev_meta[r['event']]['res']:
            frames[r['event']].setdefault(fr['ts'], []).append(r)
print('=== SAMPLE ===')
for s in SERIES:
    all_e = [e for e in ev_meta if ev_meta[e]['series'] == s]
    with_f = [e for e in all_e if e in frames]
    print('%s: settled events in history %d; with >=1 hourly candle frame %d; dropped (no candles) %d' % (s, len(all_e), len(with_f), len(all_e) - len(with_f)))
    if all_e:
        cl = sorted(ev_meta[e]['close'] for e in with_f)
        print('   close range of events used: %s .. %s ; events with a print in panel.prints: %d' % (U(cl[0]).date(), U(cl[-1]).date(), sum(1 for e in with_f if e in pr)))
    print('   dropped:', ', '.join(sorted(e.split('-')[1] for e in all_e if e not in frames)) or 'none')

# halves per series
half = {}
for s in SERIES:
    es = sorted((e for e in frames if ev_meta[e]['series'] == s), key=lambda e: ev_meta[e]['close'])
    k = (len(es) + 1) // 2
    for i, e in enumerate(es):
        half[e] = 1 if i < k else 2
    if es:
        print('%s halves: first %d events %s..%s ; second %d events %s..%s' % (s, k, U(ev_meta[es[0]]['close']).date(), U(ev_meta[es[k - 1]]['close']).date(),
              len(es) - k, U(ev_meta[es[k]]['close']).date() if len(es) > k else '-', U(ev_meta[es[-1]]['close']).date()))


def pick(e, h):
    """frame list at the horizon h for event e, or None."""
    close = ev_meta[e]['close']
    tgt = close - h * 3600
    best = None
    for ts in frames[e]:
        if ts > close:
            continue
        d = abs(ts - tgt)
        if d <= TOL and (best is None or d < best[0]):
            best = (d, ts)
    return (best[1], frames[e][best[1]]) if best else None


# ------------------------------------------------------------------ quotes at horizons
quotes = {}    # (series, h, event) -> (ts, [(rec)])
for e in frames:
    for h in HORIZONS:
        p = pick(e, h)
        if p:
            quotes[(ev_meta[e]['series'], h, e)] = p
print('\n=== EVENTS AVAILABLE AT EACH HORIZON (close-day n) ===')
print('series   ' + ' '.join('%6dh' % h for h in HORIZONS))
for s in SERIES:
    print('%-9s' % s + ' '.join('%7d' % sum(1 for k in quotes if k[0] == s and k[1] == h) for h in HORIZONS))

# ------------------------------------------------------------------ cells
cell_rows = []   # dict per cell
for s in SERIES:
    for h in HORIZONS:
        for side in ('YES', 'NO'):
            percell = [collections.defaultdict(list) for _ in CELLS]     # cell -> event -> [(net, gross, stale)]
            for (ss, hh, e), (ts, recs) in quotes.items():
                if ss != s or hh != h:
                    continue
                res = ev_meta[e]['res']
                for r in recs:
                    if r['id'] not in res:
                        continue
                    if side == 'YES':
                        px = r.get('ya')
                        pay = res[r['id']]
                    else:
                        yb = r.get('yb')
                        px = None if yb is None else round(1.0 - yb, 6)
                        pay = 1.0 - res[r['id']]
                    if px is None or not (0 < px < 1):
                        continue
                    ci = cell_of(px)
                    if ci is None:
                        continue
                    fe = fee_pc(px)
                    stale = (r.get('volh') or 0) == 0
                    percell[ci][e].append((pay - px - fe, pay - px, stale))
            for ci, d in enumerate(percell):
                evs = sorted(d, key=lambda e: ev_meta[e]['close'])
                if not evs:
                    cell_rows.append(dict(s=s, h=h, side=side, ci=ci, n=0))
                    continue
                ev_net = [(ev_meta[e]['close'], sum(x[0] for x in d[e]) / len(d[e]), e) for e in evs]
                ev_gross = [sum(x[1] for x in d[e]) / len(d[e]) for e in evs]
                nr = sum(len(d[e]) for e in evs)
                stale = sum(x[2] for e in evs for x in d[e])
                row = dict(s=s, h=h, side=side, ci=ci, n=len(evs), nr=nr, stale=stale,
                           net=sum(v for _, v, _ in ev_net) / len(evs), gross=sum(ev_gross) / len(evs),
                           lost=sum(1 for _, v, _ in ev_net if v < 0), ev_net=ev_net)
                for hv in (1, 2):
                    vs = [v for _, v, e in ev_net if half[e] == hv]
                    row['n%d' % hv] = len(vs)
                    row['net%d' % hv] = (sum(vs) / len(vs)) if vs else None
                cell_rows.append(row)
tested = [r for r in cell_rows if r['n'] >= MIN_EV]
m = len(tested)
for r in tested:
    r['p'] = signflip_p([v for _, v, _ in r['ev_net']])
    r['pw'] = signflip_p(by_week([(t, v) for t, v, _ in r['ev_net']]))
    r['counts'] = all(r['net%d' % hv] is not None and r['net%d' % hv] > 0 for hv in (1, 2))
    r['surv'] = r['counts'] and r['p'] < 0.05 / m
    r['rob'] = r['surv'] and r['pw'] < 0.05 / m
print('\n=== CELLS ===')
print('declared cells (series x horizon x side x price cell) = %d ; cells with >=1 event = %d ; TESTED (n_events >= %d) m = %d ; Bonferroni 0.05/m = %.5f (0.05/160 = %.5f)'
      % (2 * len(HORIZONS) * 2 * len(CELLS), sum(1 for r in cell_rows if r['n'] > 0), MIN_EV, m, 0.05 / m, 0.05 / 160))
print('fee per contract uses C=%d lots per order (rounded up to the cent per order); fills at the touch; sizes UNKNOWN.' % CLIP)
print('\nseries     h side  cell   n_ev n_rung lost  gross_c   net_c  net_h1_c(n) net_h2_c(n)  p_day   p_week  stale%  both+ SURV')
fmtc = lambda x: '   -  ' if x is None else '%+6.2f' % (100 * x)
for r in sorted(tested, key=lambda r: (r['s'], -r['h'], r['side'], r['ci'])):
    print('%-9s %2d %-4s %-6s %4d %6d %4d %+7.2f %+7.2f   %s(%2d)  %s(%2d)   %.4f  %.4f  %5.1f   %s   %s%s' % (
        r['s'], r['h'], r['side'], '%d-%d' % CELLS[r['ci']], r['n'], r['nr'], r['lost'], 100 * r['gross'], 100 * r['net'],
        fmtc(r['net1']), r['n1'], fmtc(r['net2']), r['n2'], r['p'], r['pw'], 100.0 * r['stale'] / r['nr'],
        'Y' if r['counts'] else '.', 'SURV' if r['surv'] else '.', '+ROBUST' if r['rob'] else ''))
print('\nuntested cells (n_events < %d) with >=1 event: %d (not shown)' % (MIN_EV, sum(1 for r in cell_rows if 0 < r['n'] < MIN_EV)))
print('\n--- summary of tested cells ---')
print('tested m=%d; net mean > 0: %d; net > 0 in BOTH halves ("counts"): %d; p_day < 0.05 (uncorrected): %d; p_day < 0.05/m: %d; SURVIVORS: %d; ROBUST: %d'
      % (m, sum(1 for r in tested if r['net'] > 0), sum(1 for r in tested if r['counts']), sum(1 for r in tested if r['p'] < 0.05),
         sum(1 for r in tested if r['p'] < 0.05 / m), sum(1 for r in tested if r['surv']), sum(1 for r in tested if r['rob'])))
print('expected number of tested cells with p_day<0.05 if all null: %.1f' % (0.05 * m))
print('\ncells with net>0 in both halves (all, uncorrected view):')
for r in sorted((r for r in tested if r['counts']), key=lambda r: r['p']):
    print('   %-9s %2dh %-3s %-6s n_ev=%d lost=%d net=%+.2fc p_day=%.4f p_week=%.4f stale=%.0f%%' % (
        r['s'], r['h'], r['side'], '%d-%d' % CELLS[r['ci']], r['n'], r['lost'], 100 * r['net'], r['p'], r['pw'], 100.0 * r['stale'] / r['nr']))
print('\nthe 8 largest net means among tested cells (any half pattern):')
for r in sorted(tested, key=lambda r: -r['net'])[:8]:
    print('   %-9s %2dh %-3s %-6s n_ev=%d lost=%d net=%+.2fc p_day=%.4f p_week=%.4f both_halves=%s' % (
        r['s'], r['h'], r['side'], '%d-%d' % CELLS[r['ci']], r['n'], r['lost'], 100 * r['net'], r['p'], r['pw'], r['counts']))

# pooled calibration view (descriptive only, not a test): realised YES frequency vs mid by price band, close-day weighted
print('\n=== DESCRIPTIVE: pooled over horizons 12h..1h, mean (payout - mid) by mid cell, YES side, per series (events x horizon obs, not independent) ===')
for s in SERIES:
    acc = collections.defaultdict(list)
    for (ss, h, e), (ts, recs) in quotes.items():
        if ss != s or h == 24:
            continue
        for r in recs:
            if r.get('yb') is None or r.get('ya') is None or r['id'] not in ev_meta[e]['res']:
                continue
            mid = (r['yb'] + r['ya']) / 2
            ci = cell_of(mid)
            if ci is not None:
                acc[ci].append(ev_meta[e]['res'][r['id']] - mid)
    print(s, ' '.join('%d-%d:%+.1fc(n%d)' % (CELLS[c][0], CELLS[c][1], 100 * sum(v) / len(v), len(v)) for c, v in sorted(acc.items())))

# ------------------------------------------------------------------ ladder centre
print('\n=== LADDER CENTRE: error = print - centre (cents), centre = strike where the two-sided mid crosses 0.5 ===')
ctab = []
for s in SERIES:
    for h in HORIZONS:
        errs = []
        nocross = 0
        for (ss, hh, e), (ts, recs) in sorted(quotes.items(), key=lambda kv: ev_meta[kv[0][2]]['close']):
            if ss != s or hh != h:
                continue
            pts = sorted((ev_meta[e]['K'][r['id']], (r['yb'] + r['ya']) / 2) for r in recs
                         if r.get('yb') is not None and r.get('ya') is not None and ev_meta[e]['K'].get(r['id']) is not None)
            ctr = None
            for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
                if p0 >= 0.5 > p1:
                    ctr = k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0)
                    break
            if ctr is None or e not in pr:
                nocross += 1
                continue
            errs.append((ev_meta[e]['close'], 100.0 * (pr[e]['v'] - ctr)))
        if len(errs) >= 3:
            v = [x for _, x in errs]
            n = len(v)
            mu = sum(v) / n
            sd = st.stdev(v)
            t = mu / (sd / math.sqrt(n)) if sd > 0 else float('nan')
            pd = signflip_p(v, True)
            pw = signflip_p(by_week(errs), True)
            ctab.append(dict(s=s, h=h, n=n, mu=mu, sd=sd, t=t, p=pd, pw=pw, nw=len(by_week(errs)), med=st.median(v), nocross=nocross))
        else:
            ctab.append(dict(s=s, h=h, n=len(errs), nocross=nocross))
print('Bonferroni over %d series x horizon tests: threshold %.4f' % (len(ctab), 0.05 / len(ctab)))
print('series      h    n  no-cross  bias_c    sd_c  median_c   t_day   p_day   n_wk  p_week  significant(p_day<0.05/10)')
for r in ctab:
    if 'mu' in r:
        print('%-9s %3d %4d %6d %+8.2f %7.2f %+8.2f %+7.2f  %.4f  %4d  %.4f  %s' % (r['s'], r['h'], r['n'], r['nocross'], r['mu'], r['sd'], r['med'], r['t'], r['p'], r['nw'], r['pw'], 'YES' if r['p'] < 0.05 / len(ctab) else 'no'))
    else:
        print('%-9s %3d %4d %6d   (too few)' % (r['s'], r['h'], r['n'], r['nocross']))

# ------------------------------------------------------------------ stale quotes
print('\n=== STALE QUOTES (volh == 0 or missing: no trade in that hour; the closing bid/ask is a standing book, flagged not removed) ===')
print('rung-quotes at the horizon frames used:')
print('series      h  rung-quotes  stale  stale%   (event-frames where ALL rungs stale)')
for s in SERIES:
    for h in HORIZONS:
        tot = stl = allst = nf = 0
        for (ss, hh, e), (ts, recs) in quotes.items():
            if ss != s or hh != h:
                continue
            tot += len(recs)
            k = sum(1 for r in recs if (r.get('volh') or 0) == 0)
            stl += k
            nf += 1
            allst += (k == len(recs))
        if tot:
            print('%-9s %3d %9d %7d %6.1f%%   %d of %d' % (s, h, tot, stl, 100.0 * stl / tot, allst, nf))
tot_ef = tot_all = tot_q = tot_sq = 0
for e in frames:
    for ts, recs in frames[e].items():
        tot_ef += 1
        tot_all += all((r.get('volh') or 0) == 0 for r in recs)
        tot_q += len(recs)
        tot_sq += sum(1 for r in recs if (r.get('volh') or 0) == 0)
print('whole history, both series: (event,hour) frames %d, of which every rung had zero volume that hour: %d (%.1f%%); rung-quotes %d, stale %d (%.1f%%)'
      % (tot_ef, tot_all, 100.0 * tot_all / tot_ef, tot_q, tot_sq, 100.0 * tot_sq / tot_q))
rawn = rawz = 0
for f in sorted(glob.glob('data/meta/panel/history/candles/*.jsonl')):
    with open(f) as fh:
        for ln in fh:
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if r.get('id', '').startswith(('K:KXAAAGASD-', 'K:KXAAAGASW-')):
                for row in r.get('c') or []:
                    if isinstance(row, list) and len(row) > 4:
                        rawn += 1
                        rawz += (row[4] or 0) == 0
print('cross-check on raw candle files (data/meta/panel/history/candles, rows [ts_end,yb,ya,last,vol,oi]) for both series: rows %d, vol==0 rows %d (%.1f%%)'
      % (rawn, rawz, 100.0 * rawz / rawn if rawn else float('nan')))
print('\nstale share inside cells that "count" (net>0 in both halves) is in the list above (stale=...%).')

# ================================================================== POST-HOC (exploratory, added after the cell table was seen)
print('\n=== POST-HOC (a): the nominal survivors, loss-probability bound vs break-even (event level: an event "loses" if its mean net in the cell < 0) ===')
print('P(loss) 95% one-sided upper bound (exact; k=0: 1-0.05^(1/n)); break-even loss rate = w/(w+L), w = mean net of winning events, L = mean |net| of losing events (if k=0, L is taken as the cell mean price paid: a whole lost contract).')
def ub(k, n):
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2
        cdf = sum(math.comb(n, i) * mid ** i * (1 - mid) ** (n - i) for i in range(k + 1))
        if cdf > 0.05:
            lo = mid
        else:
            hi = mid
    return lo
print('cell                         n_ev lost  net_c  win_c  UB_loss%  breakeven_loss%  bound<breakeven?')
for r in sorted((r for r in tested if r['surv']), key=lambda r: (r['s'], -r['h'], r['side'], r['ci'])):
    wins = [v for _, v, _ in r['ev_net'] if v >= 0]
    w = sum(wins) / len(wins)
    losses = [-v for _, v, _ in r['ev_net'] if v < 0]
    pricemid = (CELLS[r['ci']][0] + min(CELLS[r['ci']][1], 100)) / 200.0
    L = (sum(losses) / len(losses)) if losses else pricemid
    be = w / (w + L)
    u = ub(r['lost'], r['n'])
    print('%-9s %2dh %-3s %-6s %6d %4d %+6.2f %6.2f %8.1f %12.1f   %s' % (r['s'], r['h'], r['side'], '%d-%d' % CELLS[r['ci']], r['n'], r['lost'],
          100 * r['net'], 100 * w, 100 * u, 100 * be, 'YES' if u < be else 'NO'))

print('\n=== POST-HOC (b): all 95-99c touch buys (YES at ya and NO at 1-yb), horizons 12,6,3,1h, KXAAAGASD, by price paid ===')
byp = collections.defaultdict(list)
cd_any = collections.defaultdict(lambda: [0, 0])      # close day -> [n quotes, n lost rungs] in the 95-99 cells
for (ss, h, e), (ts, recs) in quotes.items():
    if ss != 'KXAAAGASD' or h == 24:
        continue
    res = ev_meta[e]['res']
    for r in recs:
        if r['id'] not in res:
            continue
        for side in ('YES', 'NO'):
            if side == 'YES':
                px, pay = r.get('ya'), res[r['id']]
            else:
                px, pay = (None if r.get('yb') is None else round(1 - r['yb'], 6)), 1 - res[r['id']]
            if px is None or not (0.95 <= px < 1):
                continue
            c = int(round(px * 100))
            byp[c].append((pay - px - fee_pc(px), pay))
            cd_any[e][0] += 1
            cd_any[e][1] += (pay < 0.5)
print('price_c   n_quotes(rung-hour-side)   lost   mean_net_c')
for c in sorted(byp):
    v = byp[c]
    print('%5d %14d %14d %+10.2f' % (c, len(v), sum(1 for _, p in v if p < 0.5), 100 * sum(x for x, _ in v) / len(v)))
nd = len(cd_any)
nl = sum(1 for e in cd_any if cd_any[e][1] > 0)
print('close days with >=1 such 95-99c touch quote at 12..1h: %d ; of which a quote LOST on that day: %d ; quote-level: %d quotes, %d lost' % (
    nd, nl, sum(v[0] for v in cd_any.values()), sum(v[1] for v in cd_any.values())))
if nd:
    print('exact 95%% one-sided upper bound on P(a close day contains a losing 95-99c buy) with %d of %d: %.1f%%' % (nl, nd, 100 * ub(nl, nd)))

print('\n=== POST-HOC (c): why the ladder centre is missing (events at the horizon with no 0.5 crossing), KXAAAGASD ===')
print('  h   events  crossing  all_mids>=0.5  all_mids<0.5  other(non-monotone / <2 two-sided rungs)  median two-sided rungs')
for h in (12, 6, 3, 1):
    cr = hi = lo = oth = 0
    nr = []
    for (ss, hh, e), (ts, recs) in quotes.items():
        if ss != 'KXAAAGASD' or hh != h:
            continue
        pts = sorted((ev_meta[e]['K'][r['id']], (r['yb'] + r['ya']) / 2) for r in recs
                     if r.get('yb') is not None and r.get('ya') is not None and ev_meta[e]['K'].get(r['id']) is not None)
        nr.append(len(pts))
        if any(p0 >= 0.5 > p1 for (_, p0), (_, p1) in zip(pts, pts[1:])):
            cr += 1
        elif len(pts) >= 2 and all(p >= 0.5 for _, p in pts):
            hi += 1
        elif len(pts) >= 2 and all(p < 0.5 for _, p in pts):
            lo += 1
        else:
            oth += 1
    print('%3d %7d %9d %14d %13d %20d %26.1f' % (h, cr + hi + lo + oth, cr, hi, lo, oth, st.median(nr)))
print('\nSIZES ARE UNKNOWN (candle frames carry no depth); every number above is a LEAD about quotes and outcomes, not a seat.')
