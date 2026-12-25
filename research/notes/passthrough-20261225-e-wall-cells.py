"""PASSTHROUGH-410 script 3 (bell E, 2026-12-25): is there a TIME / TENOR cell where the AAA-diesel taker wall is materially lower than the usual ~2.3c? (candidate d)
Run: python3 -I -W ignore research/notes/passthrough-20261225-e-wall-cells.py   Reads data/snaps/*/*.json.gz and engine/fees.py read-only.
PRE-DECLARED (before the first number printed):
  Claim W: some (tenor x hours-to-close) or (series x UTC-hour-block) cell of the two-sided BODY (mid 0.25-0.75, size >= 25 on the lifted side) has a mean one-way taker wall
  (fee at C=25 per contract + half the quoted spread, cheaper of the YES-ask and NO-ask sides) at least 0.35c BELOW the pooled body wall, over at least 8 distinct
  event-days.  Kill: no such cell => the wall is not a timing lever.  A second table gives the wall in centre-shift units (cost / density) per rung using a probit fit of the same event-frame.
Unit of independence = (event) ; frames of one event are correlated.
"""
import sys, json, gzip, glob, math, collections, statistics as st, datetime as dt
sys.dont_write_bytecode = True
R = '/home/claude/kalshi-capital/'
sys.path.insert(0, R)
from engine.fees import kalshi_fee
from statistics import NormalDist
N = NormalDist()
SER = ('KXAAAGASD', 'KXAAAGASW', 'KXDIESELD', 'KXDIESELW')
C = 25
def fit(pts):
    z = [(k, N.inv_cdf(min(.97, max(.03, 1 - mid)))) for k, mid in pts if .05 <= mid <= .95]
    if len(z) < 3: return None
    xs = [a for a, _ in z]; zs = [b for _, b in z]
    mx, mz = st.mean(xs), st.mean(zs); sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0: return None
    sl = sum((x - mx) * (b - mz) for x, b in zip(xs, zs)) / sxx
    if sl <= 0: return None
    return mx - mz / sl, 1 / sl
def hb(tenor, h):
    if tenor == 'D': return '0-3h' if h <= 3 else '3-6h' if h <= 6 else '6-12h' if h <= 12 else '12-24h' if h <= 24 else '>24h'
    return '0-24h' if h <= 24 else '24-72h' if h <= 72 else '72-120h' if h <= 120 else '>120h'
body = []          # (series, tenor, event, hours_to_close, utc_hour, wall_c, half_c, fee_c, size)
rung_b = []        # (series, tenor, hb, z, cost_c, b_star_c)
for f in sorted(glob.glob(R + 'data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f)); ts = d['ts']; hour = dt.datetime.utcfromtimestamp(ts).hour
    ev = collections.defaultdict(list); ms = []
    for m in d['markets']:
        if m['series'] not in SER: continue
        if m.get('yb') is None or m.get('ya') is None: continue
        fl = (m.get('strike') or {}).get('floor')
        if fl is None: continue
        sp = m['ya'] - m['yb']
        if sp <= .04 + 1e-9: ev[m['event']].append((fl, (m['yb'] + m['ya']) / 2))
        ms.append((m, fl, sp))
    fits = {e: fit(p) for e, p in ev.items()}
    for m, fl, sp in ms:
        mid = (m['yb'] + m['ya']) / 2; h = (m['close'] - ts) / 3600.0
        if h <= 0: continue
        tenor = 'D' if m['series'].endswith('D') else 'W'
        # cheapest side (both sides have the same half-spread; the fee differs only through P(1-P), symmetric): lift YES ask if yas>=C, NO ask if ybs>=C
        opts = []
        if m.get('yas', 0) >= C: opts.append((kalshi_fee(m['ya'], C) / C * 100 + (m['ya'] - mid) * 100, (m['ya'] - mid) * 100, kalshi_fee(m['ya'], C) / C * 100, m['yas']))
        if m.get('ybs', 0) >= C and m.get('na') is not None: opts.append((kalshi_fee(m['na'], C) / C * 100 + (mid - m['yb']) * 100, (mid - m['yb']) * 100, kalshi_fee(m['na'], C) / C * 100, m['ybs']))
        if not opts: continue
        w, hf, fe, sz = min(opts)
        if .25 <= mid <= .75: body.append((m['series'], tenor, m['event'], h, hour, w, hf, fe, sz))
        fr = fits.get(m['event'])
        if fr and sp <= .04 + 1e-9 and .05 <= mid <= .95:
            c, s = fr; zz = (fl - c) / s
            dens = N.pdf(zz) / (s * 100.0)          # probability per cent of centre shift
            rung_b.append((m['series'], tenor, hb(tenor, h), abs(zz), w, w / 100.0 / dens if dens > 0 else float('nan'), s * 100.0))
print('two-sided body rung-frames (mid 0.25-0.75, size>=%d on the lifted side): %d, events %d' % (C, len(body), len({b[2] for b in body})))
pool = st.mean(b[5] for b in body); print('pooled body one-way wall: mean %.3fc, median %.3fc (fee mean %.3fc + half-spread mean %.3fc)' % (pool, st.median(b[5] for b in body), st.mean(b[7] for b in body), st.mean(b[6] for b in body)))
def table(title, keyf, minev=8):
    cells = collections.defaultdict(list)
    for b in body: cells[keyf(b)].append(b)
    print('\n== %s ==' % title)
    print('  cell                    frames  events  mean wall  median  half-spread  vs pooled  p10')
    hit = []
    for k in sorted(cells):
        v = cells[k]; evs = {x[2] for x in v}; ws = sorted(x[5] for x in v)
        d_ = st.mean(ws) - pool
        flag = ''
        if len(evs) >= minev and d_ <= -0.35: flag = '  <== CLAIM-W CELL'; hit.append(k)
        print('  %-22s %6d  %6d   %.3fc    %.3fc   %.3fc      %+.3fc    %.3fc%s' % (k, len(v), len(evs), st.mean(ws), st.median(ws), st.mean(x[6] for x in v), d_, ws[int(.1 * len(ws))], flag))
    return hit
h1 = table('A. tenor x hours to close', lambda b: '%s %s' % (b[1], hb(b[1], b[3])))
h2 = table('B. series x UTC hour block (4 h)', lambda b: '%s %02d-%02dZ' % (b[0], b[4] // 4 * 4, b[4] // 4 * 4 + 4))
print('\nclaim W cells (>=8 events and >=0.35c below pooled): A %s ; B %s' % (h1 or 'none', h2 or 'none'))
print('claim W %s' % ('SURVIVES in ' + str(h1 + h2) if (h1 or h2) else 'KILLED: no time/tenor cell of the body has a wall 0.35c below the pooled body'))
print('\n== C. wall in centre-shift units: median cost / (density per cent of centre shift) = break-even centre shift b* in CENTS, by |z| of the rung and hours to close ==')
print('   (b* is the centre error a model must have in the right direction, on average, to pay the wall; compare with the ladder sd column)')
cells = collections.defaultdict(list)
for s, t, hbk, az, w, b_, sd in rung_b:
    zb = '|z|<0.5' if az < .5 else '0.5-1.0' if az < 1.0 else '1.0-1.5' if az < 1.5 else '1.5+'
    cells[(t, hbk, zb)].append((b_, w, sd))
print('  tenor hours      |z|      n   median wall  median b*   median ladder sd')
for k in sorted(cells):
    v = cells[k]
    if len(v) < 15: continue
    print('  %-5s %-8s %-8s %5d  %.3fc       %.3fc     %.3fc' % (k[0], k[1], k[2], len(v), st.median(x[1] for x in v), st.median(x[0] for x in v), st.median(x[2] for x in v)))
print('\n   minimum over |z| buckets of median b*, by tenor x hours (the rung a model should use for a centre view):')
best = collections.defaultdict(list)
for (t, hbk, zb), v in cells.items():
    if len(v) >= 15: best[(t, hbk)].append((st.median(x[0] for x in v), zb, len(v)))
for k in sorted(best): 
    m = min(best[k]); print('   %-5s %-8s best bucket %-8s median b* %.3fc (n %d) ; all buckets: %s' % (k[0], k[1], m[1], m[0], m[2], ', '.join('%s %.3f' % (b, a) for a, b, _ in sorted(best[k], key=lambda x: x[1]))))
