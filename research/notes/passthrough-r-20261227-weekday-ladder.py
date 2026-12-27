#!/usr/bin/env python3
"""passthrough-r-20261227-weekday-ladder.py -- PAPER MONEY research, read-only (engine.panel; writes nothing).

QUESTION (declared before any number below was computed; PASSTHROUGH-430)
  Is the AAA daily ladder's centre error (exact print minus ladder centre) different on a particular weekday of the
  PRINT date, by enough to pay the Kalshi taker wall? The only existing hint is PASSTHROUGH-415 section 5: diesel
  Mondays at the 12 h frame -0.43c vs other days (se 0.12, n 9), "post-hoc, not retested". This script (1) rebuilds it on
  every daily event the ledger holds, (2) puts it in its family (2 fuels x 4 frames x 7 weekdays = 56 cells) with a
  FAMILY-WISE permutation p, (3) splits it in time, (4) turns it into a taker rule held to settlement net of fee, with
  the mirror side and the other weekdays beside it.

DATA  panel.history_frames (Kalshi hourly candle frames, 2026-08-21..2026-12-19: yb/ya = CLOSING bid/ask of the hour,
  sizes 0) + panel.frames (recorded 30 min frames, 2026-12-19..): KXAAAGASD (gas), KXDIESELD (diesel), 'greater'
  rungs.  Truth: panel.prints(data)['v'] (exact 4-decimal AAA print of the event date) and panel.outcomes for rung results.
  Event = (series, ticker date). The ticker date is the AAA print date; its weekday is the weekday used everywhere.
FRAMES  For each event the last frame with (close - ts) >= L hours: L12 (12), L6 (6), L3 (3), L1 (0.5; in practice the
  candle ending ~0.98 h before the close).  Rungs: two-sided = 0.01 <= yb <= ya <= 0.99.  Need >= 3 two-sided rungs
  and a 0.5 crossing (first adjacent pair, ascending K, mid_lo >= 0.5 > mid_hi, linear interpolation), else the event-frame
  is skipped and counted.  e = 100 * (print - centre), cents.  e < 0: the print came in BELOW the ladder's centre.
TESTS  Per fuel x frame x weekday: n, mean e, se (sd/sqrt n), Welch t of that weekday against the other six.  FAMILY-WISE:
  the weekday label is permuted across CALENDAR DATES (all fuels and frames of one date move together, so the cross-fuel
  correlation is kept; counts per weekday are kept), 5000 permutations, statistic = max |Welch t| over all 56 cells.
  Also the same family restricted to the 14 cells of the 12 h frame (the frame the lead came from).
RULE (taker, held to settlement, one bet per event, events of one close day = one day)
  At frame L, every two-sided rung with spread <= 5c and mid in 25-75c; the EVENT's net is the mean over those rungs
  (nested rungs are one bet).  Side YES: buy at ya.  Side NO: buy at 1 - yb.  Net per contract = payout - price -
  ceil(0.07*100*P*(1-P))/100 (100 lot, series fee multiplier), in cents, payout from panel.outcomes.  Both sides are
  shown for every weekday: the sign that "pays" is not chosen here.
RUN  python3 -I -W ignore research/notes/passthrough-r-20261227-weekday-ladder.py   (repo root; ~1 min)
"""
import datetime as dt
import math
import random
import statistics
import sys
from collections import defaultdict

sys.path.insert(0, '.')
import numpy as np  # noqa: E402
from engine import panel  # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

D = 'data'
SERIES = {'KXAAAGASD': 'gas', 'KXDIESELD': 'diesel'}
FRAMES = [('L12', 12.0), ('L6', 6.0), ('L3', 3.0), ('L1', 0.5)]
MON = {'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MAY': 5, 'JUN': 6, 'JUL': 7, 'AUG': 8, 'SEP': 9, 'OCT': 10, 'NOV': 11, 'DEC': 12}
DOW = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
NPERM = 5000
SEED = 20261227
out = []


def P(s=''):
    out.append(s)
    print(s)


def evdate(ev):
    t = ev.split('-')[-1]
    return dt.date(2000 + int(t[:2]), MON[t[2:5]], int(t[5:7]))


prints = {}
for k, v in panel.prints(D).items():
    s = v.get('series')
    if s in SERIES and v.get('v') is not None:
        prints[(SERIES[s], evdate(k))] = float(v['v'])
results = {}
for mid, v in panel.outcomes(D).items():
    if isinstance(v, (list, tuple)) and v and v[0] in (0.0, 1.0):
        results[mid] = float(v[0])

# ---- frames per event
frames = defaultdict(dict)
close, fuel = {}, {}


def take(fr):
    ts = fr.get('ts')
    if ts is None or not fr.get('ok', True):
        return
    for m in fr['markets']:
        s = m.get('series')
        if s not in SERIES or (m.get('strike') or {}).get('type') != 'greater':
            continue
        if not m.get('close') or m['close'] <= ts or m['strike'].get('floor') is None:
            continue
        e = m['event']
        close[e] = m['close']
        fuel[e] = SERIES[s]
        frames[e].setdefault(ts, {})[m['id']] = m


for fr in panel.history_frames(D):
    take(fr)
for fr in panel.frames(D):
    take(fr)
events = sorted(frames, key=lambda e: (close[e], e))


def two_sided(m):
    yb, ya = m.get('yb'), m.get('ya')
    return yb is not None and ya is not None and 0.01 <= yb <= ya <= 0.99


def centre_of(rungs):
    pts = sorted((m['strike']['floor'], (m['yb'] + m['ya']) / 2) for m in rungs.values() if two_sided(m))
    if len(pts) < 3:
        return None, 'thin'
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 > p1:
            return k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0), 'ok'
    return None, 'nocross'


def pick_frame(e, L):
    ts = [t for t in frames[e] if close[e] - t >= L * 3600 - 1e-6]
    return max(ts) if ts else None


rows = {}      # (frame, fuel) -> list of dict
skips = defaultdict(lambda: defaultdict(int))
for fname, L in FRAMES:
    for e in events:
        f = fuel[e]
        d = evdate(e)
        pr = prints.get((f, d))
        if pr is None:
            skips[(fname, f)]['no_print'] += 1
            continue
        t = pick_frame(e, L)
        if t is None:
            skips[(fname, f)]['no_frame'] += 1
            continue
        c, why = centre_of(frames[e][t])
        if c is None:
            skips[(fname, f)][why] += 1
            continue
        rows.setdefault((fname, f), []).append({'e': e, 'date': d, 'dow': d.weekday(), 'err': 100.0 * (pr - c),
                                                'lead': (close[e] - t) / 3600.0, 't': t, 'c': c, 'print': pr})

P('passthrough-r-20261227-weekday-ladder: AAA daily ladder centre error by print weekday (paper money; read-only)')
P(f'daily events with frames: {len(events)} (gas {sum(1 for e in events if fuel[e]=="gas")}, diesel {sum(1 for e in events if fuel[e]=="diesel")}); '
  f'event dates {min(evdate(e) for e in events)} .. {max(evdate(e) for e in events)}')
P('frame history: candles (closing bid/ask of the hour, sizes 0) to 2026-12-19, recorded frames after; STATE THIS IN ANY USE.')
P('')
P('=== COVERAGE (events used per fuel x frame; skipped by reason) ===')
for (fname, L) in FRAMES:
    for f in ('gas', 'diesel'):
        r = rows.get((fname, f), [])
        sk = ', '.join(f'{k} {v}' for k, v in sorted(skips[(fname, f)].items())) or 'none'
        if r:
            P(f'  {fname:3} {f:6} n {len(r):3}  dates {min(x["date"] for x in r)}..{max(x["date"] for x in r)}  lead {min(x["lead"] for x in r):.2f}-{max(x["lead"] for x in r):.2f} h  skipped: {sk}')
        else:
            P(f'  {fname:3} {f:6} n   0  skipped: {sk}')


def mean(x): return sum(x) / len(x)


def sd(x):
    m = mean(x)
    return math.sqrt(sum((a - m) ** 2 for a in x) / (len(x) - 1)) if len(x) > 1 else float('nan')


def welch(a, b):
    """mean(a) - mean(b), Welch t."""
    if len(a) < 2 or len(b) < 2:
        return float('nan'), float('nan')
    va, vb = sd(a) ** 2 / len(a), sd(b) ** 2 / len(b)
    s = math.sqrt(va + vb)
    return mean(a) - mean(b), (mean(a) - mean(b)) / s if s > 0 else float('nan')


# ---- weekday tables
P('')
P('=== WEEKDAY TABLE: mean e (cents) = 100*(print - ladder centre); t = Welch t of that weekday vs the other six ===')
cells = {}
for (fname, L) in FRAMES:
    for f in ('gas', 'diesel'):
        r = rows.get((fname, f), [])
        P(f'-- {fname} {f}: n {len(r)}, all-day mean e {mean([x["err"] for x in r]):+.3f} (se {sd([x["err"] for x in r]) / math.sqrt(len(r)):.3f}), RMSE {math.sqrt(mean([x["err"] ** 2 for x in r])):.3f}c')
        line1, line2 = [], []
        for w in range(7):
            a = [x['err'] for x in r if x['dow'] == w]
            b = [x['err'] for x in r if x['dow'] != w]
            if len(a) >= 2:
                df, t = welch(a, b)
                cells[(fname, f, w)] = (len(a), mean(a), df, t)
                line1.append(f'{DOW[w]} n{len(a):2d} {mean(a):+.3f}')
                line2.append(f'{DOW[w]} t{t:+.2f}')
            else:
                line1.append(f'{DOW[w]} n{len(a):2d}   -   ')
                line2.append(f'{DOW[w]}  -   ')
        P('     ' + ' | '.join(line1))
        P('     ' + ' | '.join(line2))


# ---- family-wise permutation: shuffle weekday labels over calendar dates
def family_stat(labels_by_date, frame_subset=None):
    best = 0.0
    arg = None
    for (fname, f), r in rows.items():
        if frame_subset and fname not in frame_subset:
            continue
        for w in range(7):
            a = [x['err'] for x in r if labels_by_date[x['date']] == w]
            b = [x['err'] for x in r if labels_by_date[x['date']] != w]
            if len(a) >= 2 and len(b) >= 2:
                _, t = welch(a, b)
                if t == t and abs(t) > best:
                    best, arg = abs(t), (fname, f, w)
    return best, arg


alld = sorted({x['date'] for r in rows.values() for x in r})
true_lab = {d: d.weekday() for d in alld}
rng = random.Random(SEED)
obs_all, arg_all = family_stat(true_lab)
obs_12, arg_12 = family_stat(true_lab, {'L12'})
# observed t for the single pre-hinted cell
hint = cells.get(('L12', 'diesel', 0))
P('')
P('=== FAMILY-WISE PERMUTATION (weekday labels shuffled over calendar dates, both fuels and all frames move together) ===')
P(f'dates in pool {len(alld)}; permutations {NPERM}; seed {SEED}')
labs = [true_lab[d] for d in alld]
ge_all = ge_12 = ge_hint = 0
ge_hint_abs = abs(hint[3]) if hint else None
for i in range(NPERM):
    rng.shuffle(labs)
    lab = dict(zip(alld, labs))
    a, _ = family_stat(lab)
    b, _ = family_stat(lab, {'L12'})
    ge_all += a >= obs_all - 1e-12
    ge_12 += b >= obs_12 - 1e-12
    if hint:
        r = rows[('L12', 'diesel')]
        aa = [x['err'] for x in r if lab[x['date']] == 0]
        bb = [x['err'] for x in r if lab[x['date']] != 0]
        if len(aa) >= 2:
            _, t = welch(aa, bb)
            ge_hint += abs(t) >= ge_hint_abs - 1e-12
P(f'observed max |t| over all 56 cells: {obs_all:.2f} at {arg_all}; family-wise p = {(ge_all + 1) / (NPERM + 1):.4f}')
P(f'observed max |t| over the 14 cells of L12: {obs_12:.2f} at {arg_12}; family-wise p = {(ge_12 + 1) / (NPERM + 1):.4f}')
if hint:
    P(f'the pre-hinted cell alone (L12 diesel Monday): n {hint[0]}, mean e {hint[1]:+.3f}c, Monday minus other days {hint[2]:+.3f}c, Welch t {hint[3]:+.2f}; '
      f'single-cell permutation p = {(ge_hint + 1) / (NPERM + 1):.4f} (this cell was chosen after seeing the same data: NOT the p that counts)')

# ---- the Monday diesel cell in detail
P('')
P('=== L12 DIESEL MONDAYS IN DETAIL ===')
for fname in ('L12', 'L6', 'L3', 'L1'):
    r = [x for x in rows.get((fname, 'diesel'), []) if x['dow'] == 0]
    r.sort(key=lambda x: x['date'])
    if not r:
        continue
    P(f'-- {fname} diesel Mondays n {len(r)}: ' + ' '.join(f'{x["date"].strftime("%m-%d")}:{x["err"]:+.2f}' for x in r))
    h = len(r) // 2
    e1, e2 = [x['err'] for x in r[:h]], [x['err'] for x in r[h:]]
    P(f'   first {h}: mean {mean(e1):+.3f}  second {len(r) - h}: mean {mean(e2):+.3f}; all {mean([x["err"] for x in r]):+.3f} se {sd([x["err"] for x in r]) / math.sqrt(len(r)):.3f}; '
      f'sign negative on {sum(1 for x in r if x["err"] < 0)} of {len(r)}')
    allr = sorted(rows[(fname, 'diesel')], key=lambda x: x['date'])
    # leave-one-out and exclusion of 2026-12-24/25 (holiday), first 10 days
    loo = [mean([y['err'] for y in r if y is not x]) for x in r]
    P(f'   leave-one-Monday-out mean range {min(loo):+.3f} .. {max(loo):+.3f}')
# weekday of gas, same frame, for the cross-fuel read
r = [x for x in rows.get(('L12', 'gas'), []) if x['dow'] == 0]
P(f'-- L12 gas Mondays n {len(r)}: ' + ' '.join(f'{x["date"].strftime("%m-%d")}:{x["err"]:+.2f}' for x in sorted(r, key=lambda x: x['date'])))
# is the Monday diesel e related to the day-before print change (the quoter's anchor)?
P('')
P('Does e on diesel Mondays track the weekend print change? (print(Mon) - print(Fri) in cents vs e), L12')
rm = [x for x in rows.get(('L12', 'diesel'), []) if x['dow'] == 0]
xs, ys = [], []
for x in rm:
    pf = prints.get(('diesel', x['date'] - dt.timedelta(3)))
    pu = prints.get(('diesel', x['date'] - dt.timedelta(1)))
    if pf is not None and pu is not None:
        xs.append(100 * (pu - pf))
        ys.append(x['err'])
if len(xs) >= 4:
    mx, my = mean(xs), mean(ys)
    sxx = sum((a - mx) ** 2 for a in xs)
    sl = sum((a - mx) * (b - my) for a, b in zip(xs, ys)) / sxx
    ic = my - sl * mx
    res = sum((b - ic - sl * a) ** 2 for a, b in zip(xs, ys))
    se = math.sqrt(res / (len(xs) - 2) / sxx)
    P(f'   n {len(xs)}: slope of e on the Fri->Sun print change {sl:+.3f} (se {se:.3f}); mean Fri->Sun change {mx:+.2f}c')

# ---- the trade rule
P('')
P('=== TAKER RULE, HELD TO SETTLEMENT (net of fee; one bet per event; close days) ===')
P('rungs = two-sided, spread <= 5c, mid 25-75c, mean over the event\'s rungs; YES at ya, NO at 1-yb; net cents per contract, 100-lot fee (ceil(0.07*C*P*(1-P)), series fee mult from the record).')


def fee_c(px, mult):
    return kalshi_fee(px, 100, mult) / 100.0


def trade_rows(fname, f):
    out_rows = []
    for x in rows.get((fname, f), []):
        rung = [m for m in frames[x['e']][x['t']].values()
                if two_sided(m) and (m['ya'] - m['yb']) <= 0.05 + 1e-9 and m['id'] in results and 0.25 <= (m['yb'] + m['ya']) / 2 <= 0.75]
        if not rung:
            continue
        ys, ns, mids, hits = [], [], [], []
        for m in rung:
            mult = (m.get('fee') or ['k', 1.0])[1] or 1.0
            pay = results[m['id']]
            ys.append((pay - m['ya'] - fee_c(m['ya'], mult)) * 100)
            px = 1 - m['yb']
            ns.append(((1 - pay) - px - fee_c(px, mult)) * 100)
            mids.append((m['yb'] + m['ya']) / 2)
            hits.append(pay)
        cl = dt.datetime.utcfromtimestamp(close[x['e']]).date().isoformat()
        out_rows.append({'date': x['date'], 'dow': x['dow'], 'yes': mean(ys), 'no': mean(ns), 'cday': cl, 'mid': mean(mids),
                         'nr': len(rung), 'hit': mean(hits), 'c': x['c'], 'err': x['err']})
    return out_rows


def by_day(vals):
    d = defaultdict(list)
    for cday, v in vals:
        d[cday].append(v)
    return [mean(v) for v in d.values()]


def tstat(v):
    return mean(v) / (sd(v) / math.sqrt(len(v))) if len(v) >= 3 and sd(v) > 0 else float('nan')


for fname in ('L12', 'L6', 'L3', 'L1'):
    for f in ('diesel', 'gas'):
        tr = trade_rows(fname, f)
        P(f'-- {fname} {f}: events {len(tr)}; mean rung mid {mean([x["mid"] for x in tr]) * 100:.1f}c')
        P('   weekday   n | YES net/event   t  days | NO net/event    t  losing-days(NO)')
        for w in range(7):
            s = [x for x in tr if x['dow'] == w]
            if len(s) < 2:
                continue
            ys = [(x['cday'], x['yes']) for x in s]
            ns = [(x['cday'], x['no']) for x in s]
            yd, nd = by_day(ys), by_day(ns)
            P(f'   {DOW[w]:7} {len(s):3d} | {mean(yd):+8.2f}c {tstat(yd):+6.2f} {len(yd):3d} | {mean(nd):+8.2f}c {tstat(nd):+6.2f}  {sum(1 for v in nd if v < 0)}')
        yd, nd = by_day([(x['cday'], x['yes']) for x in tr]), by_day([(x['cday'], x['no']) for x in tr])
        P(f'   ALL     {len(tr):3d} | {mean(yd):+8.2f}c {tstat(yd):+6.2f} {len(yd):3d} | {mean(nd):+8.2f}c {tstat(nd):+6.2f}')

# Monday cells in detail: the two Monday leads (diesel negative, gas positive), halves in time, both sides
P('')
P('=== MONDAY CELLS BY FRAME AND HALF OF THE SAMPLE (event-mean rule; first/second half = by date) ===')
for f, side, label in (('diesel', 'no', 'diesel Monday NO (hint: print below centre)'), ('gas', 'yes', 'gas Monday YES (hint: print above centre)')):
    for fname in ('L12', 'L6', 'L3', 'L1'):
        tr = sorted([x for x in trade_rows(fname, f) if x['dow'] == 0], key=lambda x: x['date'])
        if len(tr) < 4:
            continue
        v = [x[side] for x in tr]
        h = len(v) // 2
        oth = [x[side] for x in trade_rows(fname, f) if x['dow'] != 0]
        P(f'   {label:44} {fname}: n {len(v):2d} mean {mean(v):+7.2f}c t {tstat(v):+5.2f} | first {h} {mean(v[:h]):+7.2f}c, second {len(v) - h} {mean(v[h:]):+7.2f}c | '
          f'losing {sum(1 for u in v if u < 0)} worst {min(v):+.1f}c | other weekdays same rule {mean(oth):+6.2f}c (t {tstat(oth):+.2f}, n {len(oth)})')
P('   per-Monday e (cents) at L1 and L12, gas:')
for fname in ('L12', 'L1'):
    r = sorted([x for x in rows.get((fname, 'gas'), []) if x['dow'] == 0], key=lambda x: x['date'])
    P(f'   gas {fname} Mondays n {len(r)}: ' + ' '.join(f'{x["date"].strftime("%m-%d")}:{x["err"]:+.2f}' for x in r) +
      f'   (all-day gas {fname} mean {mean([x["err"] for x in rows[(fname, "gas")]]):+.3f})')

# holidays (descriptive only: one date each)
P('')
P('=== HOLIDAY AND MONTH-START DATES (descriptive, n = 1 each; e in cents) ===')
HOL = {'2026-09-07': 'Labor Day (Mon)', '2026-10-12': 'Columbus Day (Mon)', '2026-11-11': 'Veterans Day (Wed)', '2026-11-26': 'Thanksgiving (Thu)',
       '2026-11-27': 'Black Friday', '2026-12-24': 'Christmas Eve', '2026-12-25': 'Christmas', '2026-12-26': 'day after Christmas'}
for f in ('gas', 'diesel'):
    for fname in ('L12', 'L1'):
        r = {x['date'].isoformat(): x for x in rows.get((fname, f), [])}
        P(f'   {f:6} {fname}: ' + '; '.join(f'{HOL[k]} {r[k]["err"]:+.2f}' for k in HOL if k in r) +
          f'   [all-day sd {sd([x["err"] for x in rows[(fname, f)]]):.2f}]')

# ---- (1) decomposition: is the Monday error the ladder's drift or the print's drift?
P('')
P('=== DECOMPOSITION: realised change y-A and ladder-implied change c-A (cents), A = print of the day before the event date ===')
P('(A is posted the morning before, so it is known at every frame used.)  Monday minus mean of the other six weekdays.')
for fname in ('L12', 'L1'):
    for f in ('gas', 'diesel'):
        r = rows.get((fname, f), [])
        q = []
        for x in r:
            A = prints.get((f, x['date'] - dt.timedelta(1)))
            if A is None:
                continue
            q.append((x['dow'], 100 * (x['print'] - A), 100 * (x['c'] - A), x['err']))
        mo = [z for z in q if z[0] == 0]
        ot = [z for z in q if z[0] != 0]
        if len(mo) < 3:
            continue
        P(f'   {fname} {f:6} Mondays n {len(mo):2d}: y-A {mean([z[1] for z in mo]):+.2f} (others {mean([z[1] for z in ot]):+.2f}, diff {mean([z[1] for z in mo]) - mean([z[1] for z in ot]):+.2f}) | '
          f'c-A {mean([z[2] for z in mo]):+.2f} (others {mean([z[2] for z in ot]):+.2f}, diff {mean([z[2] for z in mo]) - mean([z[2] for z in ot]):+.2f}) | e diff {mean([z[3] for z in mo]) - mean([z[3] for z in ot]):+.2f}')

# ---- (2) Monday dummy with a trend control (OLS, HC1 se)
P('')
P('=== MONDAY DUMMY WITH A TREND CONTROL: e = a + b*(A - print 5 days earlier, cents) + m*Monday  (OLS, HC1 se) ===')
for fname in ('L12', 'L6', 'L3', 'L1'):
    for f in ('gas', 'diesel'):
        X, Y = [], []
        for x in rows.get((fname, f), []):
            A = prints.get((f, x['date'] - dt.timedelta(1)))
            B = prints.get((f, x['date'] - dt.timedelta(6)))
            if A is None or B is None:
                continue
            X.append([1.0, 100 * (A - B), 1.0 if x['dow'] == 0 else 0.0])
            Y.append(x['err'])
        X, Y = np.array(X), np.array(Y)
        n = len(Y)
        if n < 20 or X[:, 2].sum() < 4:
            continue
        XtXi = np.linalg.inv(X.T @ X)
        beta = XtXi @ X.T @ Y
        res = Y - X @ beta
        meat = (X * res[:, None]).T @ (X * res[:, None])
        V = XtXi @ meat @ XtXi * n / (n - 3)
        se = np.sqrt(np.diag(V))
        P(f'   {fname} {f:6} n {n:3d} Mondays {int(X[:, 2].sum()):2d}: trend coef {beta[1]:+.4f} (se {se[1]:.4f}); Monday m {beta[2]:+.3f}c (HC1 se {se[2]:.3f}, t {beta[2] / se[2]:+.2f})')

# ---- (3) family-wise permutation on the TRADE statistic (event-mean NO net, Welch t of a weekday vs the other six)
P('')
P('=== FAMILY-WISE PERMUTATION ON THE TRADE STATISTIC (event-mean NO net, 56 cells; YES is the negative of it up to the fee) ===')
trs = {(fn, f): trade_rows(fn, f) for fn, _ in FRAMES for f in ('gas', 'diesel')}


def trade_family(lab):
    best, arg = 0.0, None
    for (fn, f), tr in trs.items():
        for w in range(7):
            a = [x['no'] for x in tr if lab[x['date']] == w]
            b = [x['no'] for x in tr if lab[x['date']] != w]
            if len(a) >= 2 and len(b) >= 2:
                _, t = welch(a, b)
                if t == t and abs(t) > best:
                    best, arg = abs(t), (fn, f, w)
    return best, arg


tl = {x['date']: x['date'].weekday() for tr in trs.values() for x in tr}
obs_t, arg_t = trade_family(tl)
dts = sorted(tl)
labs = [tl[d] for d in dts]
rng2 = random.Random(SEED + 1)
ge = 0
NP2 = 2000
for i in range(NP2):
    rng2.shuffle(labs)
    b, _ = trade_family(dict(zip(dts, labs)))
    ge += b >= obs_t - 1e-12
P(f'observed max |t| {obs_t:.2f} at {arg_t}; family-wise p = {(ge + 1) / (NP2 + 1):.4f} ({NP2} permutations)')

# ---- (4) capacity and power of the trade, from the data
P('')
P('=== CAPACITY AND POWER OF THE MONDAY TRADE ===')
for f, fname in (('diesel', 'L12'), ('gas', 'L12'), ('gas', 'L1')):
    allm = [x for x in rows.get((fname, f), []) if x['dow'] == 0]
    tr_all = trade_rows(fname, f)
    tm = [x for x in tr_all if x['dow'] == 0]
    nets = [x['no'] for x in tr_all]
    P(f'   {fname} {f}: Mondays with a centre {len(allm)}, of which with a rung in the 25-75c / spread<=5c band {len(tm)} ({100 * len(tm) / max(1, len(allm)):.0f}%); '
      f'per-event sd of the net over all weekdays {sd(nets):.1f}c; qualifying Mondays for a +3c net at 2 se: {math.ceil((2 * sd(nets) / 3.0) ** 2)} '
      f'(= about {math.ceil((2 * sd(nets) / 3.0) ** 2 * len(allm) / max(1, len(tm)))} Mondays at this qualifying share)')
# paired weekly contrast for the forward test: Monday e minus mean e of the other days of the same ISO week
P('')
P('=== THE FORWARD MEASUREMENT (centre error only, no trade): Monday e minus mean e of Tue..Sun of the same ISO week ===')
for fname in ('L12', 'L1'):
    for f in ('gas', 'diesel'):
        r = rows.get((fname, f), [])
        wk = defaultdict(lambda: {'m': None, 'o': []})
        for x in r:
            iso = x['date'].isocalendar()
            k = (iso[0], iso[1])
            if x['dow'] == 0:
                wk[k]['m'] = x['err']
            else:
                wk[k]['o'].append(x['err'])
        c = [(v['m'] - mean(v['o']), k) for k, v in wk.items() if v['m'] is not None and len(v['o']) >= 3]
        if len(c) >= 3:
            v = [z[0] for z in c]
            P(f'   {fname} {f:6} weeks {len(v):2d}: mean contrast {mean(v):+.3f}c, sd {sd(v):.3f}, se {sd(v) / math.sqrt(len(v)):.3f}; Mondays needed for 2 se at the observed mean: {math.ceil((2 * sd(v) / abs(mean(v))) ** 2) if mean(v) else -1}; '
              f'at HALF the observed mean: {math.ceil((2 * sd(v) / (abs(mean(v)) / 2)) ** 2) if mean(v) else -1}')

# ---- (5) regime split of the Monday e: Aug-Oct vs Nov-Dec
P('')
P('=== MONDAY e BY PERIOD (Aug-Oct vs Nov-Dec), same rows ===')
for fname in ('L12', 'L6', 'L1'):
    for f in ('gas', 'diesel'):
        r = [x for x in rows.get((fname, f), []) if x['dow'] == 0]
        a = [x['err'] for x in r if x['date'] <= dt.date(2026, 10, 31)]
        b = [x['err'] for x in r if x['date'] > dt.date(2026, 10, 31)]
        ra = [x['err'] for x in rows.get((fname, f), []) if x['dow'] != 0 and x['date'] <= dt.date(2026, 10, 31)]
        rb = [x['err'] for x in rows.get((fname, f), []) if x['dow'] != 0 and x['date'] > dt.date(2026, 10, 31)]
        P(f'   {fname} {f:6} Aug-Oct Mondays n {len(a):2d} {mean(a) if a else float("nan"):+.3f} (other days {mean(ra):+.3f}) | Nov-Dec Mondays n {len(b):2d} {mean(b) if b else float("nan"):+.3f} (other days {mean(rb):+.3f})')

# ---- (6) the print itself by weekday (all 126+ days): size and sign of the one-day change
P('')
P('=== THE PRINT ITSELF: one-day change by weekday of the print date (cents), all dates with two consecutive prints ===')
for f in ('gas', 'diesel'):
    chg = defaultdict(list)
    for (ff, d), v in prints.items():
        if ff == f and (f, d - dt.timedelta(1)) in prints:
            chg[d.weekday()].append(100 * (v - prints[(f, d - dt.timedelta(1))]))
    P(f'   {f:6} mean change / mean |change| / n: ' + ' | '.join(f'{DOW[w]} {mean(chg[w]):+.2f}/{mean([abs(z) for z in chg[w]]):.2f}/{len(chg[w])}' for w in range(7)))

# break-even size: what centre shift pays the wall?
P('')
P('=== WALL ARITHMETIC (cents): fee at 50c = %.2fc per contract on 100 lots; half the 5c spread cap = 2.5c; the rule rows already net both ===' % (100 * fee_c(0.5, 1.0)))

open('research/notes/passthrough-r-20261227-weekday-ladder.out.txt', 'w').write('\n'.join(out) + '\n')
