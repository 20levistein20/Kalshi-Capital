# Blind probit-fit check of KXAAAGASD / KXDIESELD daily ladders, events 2026-12-21..24.
# stdlib only. Run: python3 -I -W ignore research/notes/p8-aaa-diesel-d-blind-2026-12-24.py
import gzip, json, glob, csv, os, re, math
from statistics import NormalDist
ROOT = '/home/claude/kalshi-capital'
INV = NormalDist().inv_cdf
SERIES = ['KXAAAGASD', 'KXDIESELD']
DAYS = ['21', '22', '23', '24']
LEAD_MIN_H = 9.0

# ---- load frames (only the two series), sorted by ts
frames = []
for f in glob.glob(ROOT + '/data/snaps/*/*.json.gz'):
    d = json.load(gzip.open(f))
    ms = [m for m in d.get('markets', []) if m.get('series') in SERIES]
    if ms:
        frames.append((d['ts'], f, ms))
frames.sort(key=lambda x: x[0])
print('frames with ladders:', len(frames))

MAXQ = 0
def fit(rungs):
    """rungs: list of (strike, yb, ya). returns (centre, sd, n) or None"""
    pts = []
    for k, yb, ya in rungs:
        if yb is None or ya is None:
            continue
        mid = (yb + ya) / 2
        if not (0.04 < round(mid, 9) < 0.96):
            continue
        if round(ya - yb, 9) > 0.04:
            continue
        pts.append((INV(1 - mid), k))
    global MAXQ
    MAXQ = max(MAXQ, len(pts))
    if len(pts) < 3:
        return None
    n = len(pts)
    mz = sum(z for z, _ in pts) / n
    mk = sum(k for _, k in pts) / n
    sxx = sum((z - mz) ** 2 for z, _ in pts)
    if sxx == 0:
        return None
    s = sum((z - mz) * (k - mk) for z, k in pts) / sxx
    mu = mk - s * mz
    return mu, s, n

# ---- prints
settled = json.load(open(ROOT + '/data/meta/settled.json'))
def csv_mid(series, date):
    fn = {'KXAAAGASD': 'gas', 'KXDIESELD': 'diesel'}[series]
    p = ROOT + '/research/notes/p4-aaa-history-2026-12-24/%s_prints.csv' % fn
    for r in csv.DictReader(open(p)):
        if r['date'] == date:
            return float(r['lo']), float(r['hi']), float(r['mid'])
    return None

def settled_bracket(series, ev):
    """YES at strike K means print > K (type 'greater'). Bracket = (highest YES strike, lowest NO strike)."""
    yes, no = [], []
    for key, (v, _) in settled.items():
        m = re.match(r'K:(%s)-(\w+)-T?([0-9.]+)$' % series, key)
        if m and m.group(2) == ev:
            (yes if v == 1.0 else no).append(float(m.group(3)))
    if not yes or not no or max(yes) >= min(no):
        return None
    return max(yes), min(no)

given = {('KXAAAGASD', '21'): 334.25, ('KXAAAGASD', '22'): 335.25, ('KXAAAGASD', '23'): 335.75, ('KXAAAGASD', '24'): 335.25,
         ('KXDIESELD', '22'): 501.75, ('KXDIESELD', '23'): 500.25, ('KXDIESELD', '24'): 498.75}

results = {}
lines = []
P = lambda s='': (print(s), lines.append(s))
P('PRINT SOURCES (cents; bracket midpoint)')
prints = {}
for s in SERIES:
    for d in DAYS:
        ev = '26DEC' + d
        br = settled_bracket(s, ev)
        if br:
            mid = round((br[0] + br[1]) / 2 * 100, 4); src = 'settled.json bracket (%.3f,%.3f]' % br
        else:
            r = csv_mid(s, '2026-12-' + d)
            mid = round(r[2] * 100, 4); src = 'p4 csv bracket [%.4f,%.4f]' % (r[0], r[1])
        prints[(s, d)] = (mid, src)
        g = given.get((s, d))
        flag = '' if g is None else (' matches given %.2f' % g if abs(g - mid) < 1e-6 else ' DISAGREES with given %.2f' % g)
        if g is None: flag = ' (not in caller list)'
        P('  %s 12-%s: %.2f  <- %s;%s' % (s, d, mid, src, flag))
P()

for s in SERIES:
    for d in DAYS:
        evid = 'K:%s-26DEC%s' % (s, d)
        MAXQ = 0; chosen = None; nframes = 0; closes = set(); firstseen = None; reasons = {}
        for ts, f, ms in frames:
            ladder = [m for m in ms if m.get('event') == evid]
            if not ladder:
                continue
            nframes += 1
            close = ladder[0]['close']; closes.add(close)
            if firstseen is None: firstseen = ts
            lead = (close - ts) / 3600
            if lead < LEAD_MIN_H:
                continue
            r = fit([(m['strike']['floor'], m.get('yb'), m.get('ya')) for m in ladder])
            if r is None:
                reasons['lead>=9h but <3 qualifying rungs'] = reasons.get('lead>=9h but <3 qualifying rungs', 0) + 1
                continue
            chosen = (ts, f, lead, r, len(ladder)); break
        results[(s, d)] = chosen
        if chosen is None:
            P('NO FRAME %s 12-%s: frames seen=%d, closes=%s, first seen ts=%s, reasons=%s, max qualifying rungs in any >=9h frame=%d' % (s, d, nframes, sorted(closes), firstseen, reasons, MAXQ))

P()
P('%-10s %-6s %-26s %7s %8s %7s %5s %7s %8s %7s %7s' % ('series', 'event', 'frame', 'leadh', 'centre_c', 'sd_c', 'rungs', 'ladder', 'print_c', 'err_c', 'z'))
summ = {}
for s in SERIES:
    for d in DAYS:
        c = results[(s, d)]
        if c is None:
            P('%-10s 12-%s  no qualifying frame' % (s, d)); continue
        ts, f, lead, (mu, sd, n), nl = c
        pr = prints[(s, d)][0]
        err = mu * 100 - pr; z = err / (sd * 100)
        summ.setdefault(s, []).append((err, z))
        P('%-10s 12-%s  %-26s %7.2f %8.2f %7.2f %5d %7d %8.2f %7.2f %7.2f' % (s, d, '/'.join(f.split('/')[-2:]), lead, mu * 100, sd * 100, n, nl, pr, err, z))
P()
for s in SERIES:
    v = summ.get(s, [])
    if not v: continue
    n = len(v)
    P('%s: n=%d mean err=%.2f c, rms err=%.2f c, mean z^2=%.3f, mean z=%.3f' % (
        s, n, sum(e for e, _ in v) / n, math.sqrt(sum(e * e for e, _ in v) / n), sum(z * z for _, z in v) / n, sum(z for _, z in v) / n))
open(ROOT + '/research/notes/p8-aaa-diesel-d-blind-2026-12-24.out.txt', 'w').write('\n'.join(lines) + '\n')
