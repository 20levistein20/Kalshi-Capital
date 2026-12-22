#!/usr/bin/env python3
"""OVERREACT-824 forward scorer (pre-registered).  For every KXAAAGASD event with a recorded closing ladder and a known AAA print for that day and
for the previous day, compute
    c  = 0.5-crossing of the two-sided YES mids (adjacent rungs, spread <= 5c) in the LAST recorded frame at least 30 min before the 04:59Z close
    A  = previous day's AAA national average (print)
    y  = that day's AAA print
and report gamma_hat from  (y - c) = -gamma * (c - A) + e  (OLS through the origin and with intercept), n, trigger events (|c-A| >= 0.8 c),
and the verdict rule of research/ideas/OVERREACT-824.md.  Prints are read from the PASSTHROUGH-406 fixture (AAA page values, with sources) and from
research/notes/overreact_2026_12_22b_prints.json if it exists: {"YYYY-MM-DD": {"value": 3.3403, "source": "<url + stored-copy time>"}}.  A date with no print is skipped
and listed.  Read-only; run with python3 -I from the repo root.
"""
import datetime, glob, gzip, json, math, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.normpath(os.path.join(HERE, '..', '..'))
UTC = datetime.timezone.utc
PR = {}
fx = json.load(open(os.path.join(R, 'research', 'notes', 'passthrough-406-fixture-2026-12-22.json')))
tmp = {}
for r in fx['aaa']: tmp.setdefault(r['date'], []).append(r['value'])
for d, v in tmp.items(): PR[d] = float(np.median(v))
extra = os.path.join(HERE, 'overreact_2026_12_22b_prints.json')
if os.path.exists(extra):
    for d, o in json.load(open(extra)).items(): PR[d] = float(o['value'])
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
def centre(rungs):
    pts = sorted(rungs)
    for (k1, m1), (k2, m2) in zip(pts, pts[1:]):
        if m1 > 0.5 >= m2 and k2 - k1 <= 0.011:
            return k1 + (k2 - k1) * (m1 - 0.5) / (m1 - m2)
    return None
ev_last = {}
for s in SN:
    by = {}
    for m in s['markets']:
        if m['series'] == 'KXAAAGASD' and m.get('yb') is not None and m.get('ya') is not None and m['ya'] - m['yb'] <= 0.05:
            by.setdefault(m['event'], []).append((m['strike']['floor'], (m['yb'] + m['ya']) / 2, m['close']))
    for e, r in by.items():
        close = r[0][2]
        if s['ts'] <= close - 1800:
            c = centre([(k, mid) for k, mid, _ in r])
            if c is not None: ev_last[e] = (s['ts'], c)
rows = []
for e, (ts, c) in sorted(ev_last.items()):
    mm = re.search(r'-(\d\d)([A-Z]{3})(\d\d)$', e); d = datetime.date(2000 + int(mm.group(1)), {'DEC': 12, 'JAN': 1}[mm.group(2)], int(mm.group(3)))
    ds, dp = d.isoformat(), (d - datetime.timedelta(days=1)).isoformat()
    if ds in PR and dp in PR:
        rows.append((ds, c, PR[dp], PR[ds]))
    else:
        print('skipped (no print for %s%s): %s centre %.4f' % (ds if ds not in PR else '', ' ' + dp if dp not in PR else '', e, c))
print('events scored: %d' % len(rows))
for ds, c, A, y in rows:
    print('  %s  c=%.4f  A=%.4f  y=%.4f   c-A=%+.2f c   y-c=%+.2f c' % (ds, c, A, y, (c - A) * 100, (y - c) * 100))
if len(rows) >= 3:
    x = np.array([(c - A) * 100 for _, c, A, _ in rows]); z = np.array([(y - c) * 100 for _, c, _, y in rows])
    g0 = -float(x @ z / (x @ x)); print('gamma_hat (through origin) %.3f ; trigger events (|c-A|>=0.8c): %d' % (g0, int((abs(x) >= 0.8).sum())))
    if len(rows) >= 5:
        xc = x - x.mean(); g1 = -float(xc @ (z - z.mean()) / (xc @ xc)); res = z - (z.mean() + (-g1) * xc)
        se = float(res.std(ddof=2) / math.sqrt(xc @ xc)) if len(rows) > 2 else float('nan')
        print('gamma_hat (with intercept) %.3f  SE %.3f' % (g1, se))
n = len(rows)
print('VERDICT RULE: no verdict below n=14 scored events; at n>=14 SUPPORT-OVER if gamma_hat - 1.645 SE > 0.05; SUPPORT-UNDER if gamma_hat + 1.645 SE < -0.05; KILL if |gamma_hat| < 0.10 and SE <= 0.10; else INCONCLUSIVE. Current n=%d.' % n)
