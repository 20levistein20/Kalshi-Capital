#!/usr/bin/env python3
"""OVERREACT-824 arithmetic: (1) the fee/spread wall of the AAA daily ladder in CENTRE units, (2) the real closing book of KXAAAGASD-26DEC22
(the one event the ladder drifted on), (3) how rare a rise of that size is in the AAA history we hold, (4) the minimum detectable reversion
slope for the forward test.  Read-only on data/ and the PASSTHROUGH-406 fixture.  Deterministic.
Run: python3 -I research/notes/overreact_2026_12_22b_aaa_power.py > research/notes/overreact_2026_12_22b_aaa_power.out.txt
"""
import datetime, glob, gzip, json, math, os, sys
import numpy as np
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
UTC = datetime.timezone.utc
def iso(ts): return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')
def out(*a): print(*a); sys.stdout.flush()
def fee_per_contract(p, C=100):      # dollars per contract; ceil(0.07*C*p*(1-p)) to the cent on a C-lot order
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0 / C

SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])

out('1. THE WALL IN CENTRE UNITS')
out('A rung with fair p and taker price q pays fee f(q) = ceil(0.07*C*q*(1-q)) (C=100) plus the half spread h.')
out('If the ladder is a normal CDF of width w (dollars) its probability slope at probability p is phi(z)/w; a centre error e (dollars) is worth slope*e.')
w_fit = []
for s in SN:
    ev = {}
    for m in s['markets']:
        if m['series'] == 'KXAAAGASD' and m['event'].endswith('26DEC22') and m.get('yb') is not None and m.get('ya') is not None:
            ev[m['strike']['floor']] = (m['yb'] + m['ya']) / 2
    ks = sorted(ev)
    for k1, k2 in zip(ks, ks[1:]):
        if ev[k1] > 0.5 >= ev[k2] and k2 - k1 <= 0.011:
            w_fit.append((s['ts'], (ev[k1] - ev[k2]) / (k2 - k1)))
sl = np.array([x for _, x in w_fit])
out('D-22 frames with a 0.5 bracket: %d; probability slope at the median, per dollar: min %.0f, median %.0f, max %.0f  (i.e. %.2f of probability per cent of centre error)' % (len(sl), sl.min(), np.median(sl), sl.max(), np.median(sl) / 100))
out('\nbreak-even centre error (cents of AAA) = (fee + half spread) / slope, at the median slope and half spread 0.5c / 1.0c, for a rung priced q:')
for q in (0.10, 0.30, 0.50, 0.70, 0.90):
    f = fee_per_contract(q)
    row = []
    for h in (0.005, 0.01):
        be = (f + h) / (np.median(sl) / 100.0) / 100.0 * 100.0   # per-cent slope -> cents
        row.append('h=%.1fc: %.3f c' % (h * 100, ((f + h) / (np.median(sl) / 100.0))))
    out('  q=%.2f fee %.2fc  break-even centre error  %s' % (q, f * 100, ' ; '.join(row)))
out('  (fee+half-spread of 1.2-2.8c divided by roughly 0.9-1.0 probability per cent = 0.03-0.05 c of centre error)')

out('\n2. THE CLOSING BOOK OF KXAAAGASD-26DEC22 (last frames that hold it)')
last = [s for s in SN if any(m['series'] == 'KXAAAGASD' and m['event'].endswith('26DEC22') for m in s['markets'])][-3:]
for s in last:
    out(' frame %s' % iso(s['ts']))
    for m in sorted([m for m in s['markets'] if m['series'] == 'KXAAAGASD' and m['event'].endswith('26DEC22')], key=lambda m: m['strike']['floor']):
        out('   >%.3f  yes bid %s (size %s)  ask %s (size %s)  last %s  vol24 %.0f' % (m['strike']['floor'], m.get('yb'), m.get('ybs'), m.get('ya'), m.get('yas'), m.get('last'), m.get('vol24') or 0))
out('Connector get_market KXAAAGASD-26DEC22-3.3500 at 2026-12-22T11:37:41Z: status closed, result empty (not yet settled), last_price 0.93, open interest 42,249.53, volume 114,351.20, close 04:59Z, expected expiration 15:00Z.')
q_no = 0.10
be = q_no + fee_per_contract(q_no)
out('Buying NO on >3.350 at about 0.10 (YES bid 0.90): fee %.2fc per contract, all-in cost %.2fc, pays 100c if AAA <= 3.350.' % (fee_per_contract(q_no) * 100, be * 100))
out('   break-even P(AAA <= 3.350) = %.4f, i.e. the ladder\'s P(YES)=0.90 only has to be too high by %.1f points; the bet risks 10.6c to win 89.4c.' % (be, (0.90 - (1 - be)) * 100))

out('\n3. HOW OFTEN DOES AAA RISE BY THIS MUCH IN ONE DAY (fixture, consecutive-day changes, 40 of them, Dec 2025 - Dec 2026, mostly Sep-Dec)')
FIX = json.load(open(os.path.join(R, 'research', 'notes', 'passthrough-406-fixture-2026-12-22.json')))
vals = {}
for r in FIX['aaa']: vals.setdefault(r['date'], []).append(r['value'])
ser = {datetime.date.fromisoformat(d): float(np.median(v)) for d, v in vals.items()}
ds = sorted(ser)
ch = np.array([(ser[b] - ser[a]) * 100 for a, b in zip(ds, ds[1:]) if (b - a).days == 1])
def wilson(k, n, z=1.645):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h
for x in (0.0, 0.5, 1.0, 1.2):
    k = int((ch >= x).sum() if x > 0 else (ch > 0).sum())
    lo, hi = wilson(k, len(ch))
    out('  P(daily change >= %+.1f c): %d of %d = %.3f  (90%% Wilson %.3f-%.3f)' % (x, k, len(ch), k / len(ch), lo, hi))
out('  last 10 consecutive-day changes (Dec 11-21): ' + ', '.join('%.2f' % c for c in ch[-10:]) + ' c;  the D-22 ladder centre at close implied %+.2f c vs the 12-21 print (3.3403).' % ((3.3525 - 3.3403) * 100))
out('  Caveat: 40 changes, 62 of 119 fixture dates single-source, one falling regime; Sept 10 +5.25 c shows rises of that size exist in a rising one.')

out('\n4. MINIMUM DETECTABLE REVERSION SLOPE (forward test; y = print, c = last centre >= 60 min before close, A = previous print)')
out('   model: (y - c) = -gamma * (c - A) + e,  sd(e)=s_e, sd(c-A)=s_x, n independent event-days, one-sided 5% test, 80% power: MDE = 2.49 * s_e / (s_x * sqrt(n))')
out('   inputs: the only events with a recorded closing centre and a known print: D-20 (c-A = -0.66c, y-c = -0.01c), D-21 (c-A = -0.49c, y-c = +0.28c).  Two points do not give an sd; I therefore use a grid.')
for s_e in (0.2, 0.3, 0.5):
    for s_x in (0.5, 0.8):
        row = []
        for n in (7, 14, 28, 60):
            row.append('n=%d: %.2f' % (n, 2.49 * s_e / (s_x * math.sqrt(n))))
        out('   s_e=%.1fc s_x=%.1fc  MDE(gamma)  ' % (s_e, s_x) + '  '.join(row))
out('   value of gamma: the trade pays when slope*gamma*(c-A) > break-even centre error 0.03-0.05 c, i.e. for c-A = 1.0 c any gamma above about 0.05 pays; a test that can only see gamma > 0.2 can only accept or reject a trade 4x bigger than break-even.')
from scipy.stats import binom
out('   trigger frequency: of the 3 recorded events (D-20, D-21, D-22) |c-A| was 0.66, 0.49, 1.22 c; a trigger of |c-A| >= 0.8c fired once in 3 (D-22). If that rate (1/3, 3 observations: very uncertain) held, 28 forward days give %.0f trigger events on average (binomial 5-95%% range %d-%d); if the true rate is 1/10, %.1f (range %d-%d).' % (28/3, binom.ppf(0.05, 28, 1/3), binom.ppf(0.95, 28, 1/3), 2.8, binom.ppf(0.05, 28, 0.1), binom.ppf(0.95, 28, 0.1)))
out('   forward windows (pre-registered in the idea): n=14 events by 2027-01-05 and n=28 by 2027-01-19 (weekend events carry no wholesale move and are the control).')
