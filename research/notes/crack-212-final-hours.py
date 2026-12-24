"""CRACK-212 step 3: the day-ahead retail ladders (KXAAAGASD gasoline, KXDIESELD diesel) in their final 12 hours:
same-frame ladder-implied centre vs a perp-implied centre, scored against the settled AAA print.

Run:  python3 -I research/notes/crack-212-final-hours.py     (read only on data/ and on the P4 print CSVs in research/notes)

Settlement convention (data/meta/rules.json, get_market 2026-12-24): KXAAAGASD / KXDIESELD for date D close at D 04:59Z and settle
on the AAA national average for D, strictly greater than the strike; the product perps track Pyth RRBOB / RDIESEL INDEX values
(get_perps_market underlying_ticker), a different quantity (wholesale index vs retail), so the 'perp-implied fair' is a model:
        perp_implied(t) = print(D-1) + beta * ( perp_ref(t) - perp_ref(anchor) )          [$/gal]
with anchor = the frame nearest 12:00Z on D-1 (AAA's D-1 print is public by then) and beta in {0, 0.25, 0.5, 1.0}.
beta = 1.0 is the most generous reading (full, same-day pass-through).

Ladder-implied centre from the frames at t <= close - h, h in {12, 8, 6, 4, 2} hours:
   c_bid  = probit fit using the YES bids (P(above K) >= yb)      c_ask = same with the YES asks      c_mid = two-sided rungs only.
   The true consensus lies between c_bid and c_ask; a frame is 'pinned' if c_ask - c_bid <= 0.30 cent.
Score: error = settled print mid - ladder centre mid (cents).  Print mid from the P4 CSVs (0.5c brackets from rung results, second hand).
"""
import csv
import datetime
import glob
import gzip
import json
import math
import statistics as st
import numpy as np
from scipy.stats import norm

R = '/home/claude/kalshi-capital/'
FR = sorted(glob.glob(R + 'data/snaps/*/*.json.gz'))
SER = {'KXAAAGASD': ('RBOB', 'gas_prints.csv'), 'KXDIESELD': ('DIESEL', 'diesel_prints.csv')}
PERP = {'RBOB': 'P:KXRBOBFUTURE', 'DIESEL': 'P:KXDIESELFUTURE'}
P4 = R + 'research/notes/p4-aaa-history-2026-12-24/'


def strike(mid):
    s = mid.split('-')[-1]
    return float(s[1:] if s.startswith('T') else s)


def fit(pts):
    if len(pts) < 3:
        return None
    K = np.array([k for k, _ in pts])
    z = norm.ppf(1 - np.array([p for _, p in pts]))
    sl, ic = np.linalg.lstsq(np.vstack([K, np.ones_like(K)]).T, z, rcond=None)[0]
    if sl <= 0:
        return None
    return -ic / sl, 1 / sl


prints = {}
for s, (pn, fn) in SER.items():
    prints[s] = {}
    for row in csv.DictReader(open(P4 + fn)):
        prints[s][row['date']] = float(row['mid'])

frames = []
for f in FR:
    d = json.load(gzip.open(f))
    ref = {nm: (d['perps'].get(k) or {}).get('ref') for nm, k in PERP.items()}
    md = {}
    for m in d['markets']:
        if m['series'] in SER:
            md.setdefault((m['series'], m['id'].split('-')[1]), []).append((strike(m['id']), m.get('yb'), m.get('ya'), m.get('last'), m.get('ybs'), m.get('yas')))
    frames.append(dict(t=d['ts'], ref=ref, md=md))


def utc(t):
    return datetime.datetime.fromtimestamp(t, datetime.UTC)


def centres(rungs):
    bid = [(k, b) for k, b, a, l, bs, as_ in rungs if b and 0.04 < b < 0.96]
    ask = [(k, a) for k, b, a, l, bs, as_ in rungs if a and 0.04 < a < 0.96]
    two = [(k, (b + a) / 2) for k, b, a, l, bs, as_ in rungs if b and a and a >= b and 0.04 < (a + b) / 2 < 0.96 and a - b <= 0.10]
    fb, fa, fm = fit(bid), fit(ask), fit(two)
    return (fb[0] if fb else None, fa[0] if fa else None, fm[0] if fm else None, fm[1] if fm else None)


def frame_before(t):
    best = None
    for i, fr in enumerate(frames):
        if fr['t'] <= t:
            best = i
    return best


EV = {'KXAAAGASD': ['26DEC21', '26DEC22', '26DEC23', '26DEC24'], 'KXDIESELD': ['26DEC21', '26DEC22', '26DEC23', '26DEC24']}
HOURS = (12, 8, 6, 4, 2)
BETAS = (0.0, 0.25, 0.5, 1.0)
tot = {}
cov = {}
print('Settlement: AAA national average for D, close D 04:59Z; perp ref = Pyth RRBOB / RDIESEL index (get_perps_market underlying_ticker).')
for s, evs in EV.items():
    pn = SER[s][0]
    print('\n' + '=' * 110)
    print(s, ' perp used:', pn)
    for e in evs:
        D = datetime.datetime.strptime('2026-12-' + e[-2:], '%Y-%m-%d').replace(tzinfo=datetime.UTC)
        close = D.replace(hour=4, minute=59).timestamp()
        prev = (D - datetime.timedelta(days=1)).strftime('%Y-%m-%d')
        pr = prints[s].get(D.strftime('%Y-%m-%d'))
        pp = prints[s].get(prev)
        ai = frame_before((D - datetime.timedelta(days=1)).replace(hour=12).timestamp())
        if ai is None or pp is None or not frames[ai]['ref'][pn]:
            print('  %s: no anchor' % e)
            continue
        print('  event %s  settled print %s  prev print %.4f  anchor frame %s ref %.4f' % (
            e, ('%.4f' % pr) if pr else 'NOT YET RESOLVED (connector result empty at 12:57Z; not read by me)', pp, utc(frames[ai]['t']).strftime('%m-%d %H:%MZ'), frames[ai]['ref'][pn]))
        print('     h   frame      c_bid   c_ask   c_mid  | pinned | perp-implied beta 0 / .25 / .5 / 1.0 | gap(b=1)-ladder (c) | err of ladder (c) | err b=0/.25/.5/1 (c)')
        for h in HOURS:
            i = frame_before(close - h * 3600)
            fr = frames[i]
            rungs = fr['md'].get((s, e))
            if not rungs or fr['ref'][pn] is None:
                print('   %2d  no frame' % h)
                continue
            cb, ca, cm, sd = centres(rungs)
            cov.setdefault((s, h), [0, 0])
            cov[(s, h)][1] += 1
            if cb is not None and ca is not None:
                cov[(s, h)][0] += 1
            if cb is None or ca is None:
                print('   %2d  %s  centre not computable (one-sided book: bid rungs %d, ask rungs %d)' % (
                    h, utc(fr['t']).strftime('%m-%d %H:%M'), sum(1 for r in rungs if r[1] and 0.04 < r[1] < 0.96), sum(1 for r in rungs if r[2] and 0.04 < r[2] < 0.96)))
                continue
            lc = (cb + ca) / 2
            imp = [pp + b * (fr['ref'][pn] - frames[ai]['ref'][pn]) for b in BETAS]
            gap = (imp[3] - lc) * 100
            if pr:
                el = (pr - lc) * 100
                eb = [(pr - x) * 100 for x in imp]
                tot.setdefault((s, h), []).append((e, el, eb, gap))
                es = ' / '.join('%+.2f' % x for x in eb)
                els = '%+.2f' % el
            else:
                es = els = 'n/a'
            print('   %2d  %s  %.4f  %.4f  %s | %s | %.4f / %.4f / %.4f / %.4f | %+.2f | %s | %s' % (
                h, utc(fr['t']).strftime('%m-%d %H:%M'), cb, ca, ('%.4f' % cm) if cm else '  --  ', 'yes' if (ca - cb) * 100 <= 0.30 else 'no ',
                imp[0], imp[1], imp[2], imp[3], gap, els, es))

print('\n' + '=' * 110)
print('Summary over the SETTLED events (n per cell is the number of events, not rung-frames): mean |error| in cents, ladder centre vs perp-implied')
for (s, h), v in sorted(tot.items()):
    m = lambda j: st.mean(abs(x[2][j]) for x in v)
    print('  %-10s h=%2d n=%d events | ladder |err| %.2f c | perp-implied |err| beta0 %.2f, .25 %.2f, .5 %.2f, 1.0 %.2f | sign(gap_b1) == sign(print-ladder) in %d of %d'
          % (s, h, len(v), st.mean(abs(x[1]) for x in v), m(0), m(1), m(2), m(3), sum(1 for x in v if (x[3] > 0) == (x[1] > 0)), len(v)))

print('\nCoverage: event-frames (4 events x 1 frame per hour mark) with a computable bid- AND ask-based centre, by hours before the 04:59Z close:')
for (s, h), (a, b) in sorted(cov.items()):
    print('  %-10s h=%2d  %d of %d' % (s, h, a, b))
print('\nWall at these quotes: a D-ladder rung near the centre moves about 1/(sd*2.507) per cent of centre shift with sd 0.3-0.5 c, i.e. 0.8-1.3 probability per cent;')
print('the taker fee at P=0.5 is 1.75c and the half-spread 0.5-1c, so a centre error of about 0.03-0.05 c is the break-even.  The error of the ladder centre vs the print is the number above;')
print('whether a perp-implied centre can be KNOWN to 0.05 c is what the beta columns test.')
