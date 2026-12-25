#!/usr/bin/env python3
"""P6 quant: model-free MEDIAN of the Dec-31 gold ladders (KXGOLDMON vs KXGOLDDIRY, same 12-31 5 PM EST print)
against the gold perp ref and against each other, per 30-min frame. Outcome-free; read-only; prints markdown.

Reads only data/snaps/*/*.json.gz. Writes nothing.  Rerun:  python3 -I research/notes/code/p6_yearend_median_gap.py
Definitions (fixed before looking at any outcome):
  * rungs of an event: markets whose event id contains the tag, strike.type == 'greater', yb and ya both quoted,
    ya >= yb, ya - yb <= 0.10; mid = (yb+ya)/2 in [0.02, 0.98]. Sorted by strike.
  * median M = strike where mid crosses 0.5, linear interpolation between the first adjacent pair with
    mid_i >= 0.5 > mid_{i+1} (needs both). Non-monotone frames are counted, not repaired.
  * spot = perp ref / cs (cs 0.001). d = M - spot.  gap = M_DIRY - M_MON.
  * zero-drift lognormal median sits below spot by spot*sd^2/2 (sd = 0.25*sqrt(h_trading/8760)); reported as `adj`.
  * live = outside weekend closure Fri 22:00Z - Sun 23:00Z; HOL = 12-24 18:30Z to 12-25 22:00Z (CME early close/holiday).
"""
import glob, gzip, json, math, statistics, calendar, datetime as dt
MON, DIRY = 'KXGOLDMON-26DEC3117', 'KXGOLDDIRY-26DEC31H1700'
CLOSE = 1798754400.0

def closed(ts):
    d = dt.datetime.utcfromtimestamp(ts); w = d.weekday(); h = d.hour + d.minute/60
    return (w == 4 and h >= 22) or w == 5 or (w == 6 and h < 23)

def trading_hours(ts, close=CLOSE, step=1800):
    n = 0; t = ts
    while t < close:
        if not closed(t): n += step
        t += step
    return n/3600

def median_of(rungs):
    r = sorted(rungs)
    for (k0, m0), (k1, m1) in zip(r, r[1:]):
        if m0 >= 0.5 > m1:
            return k0 + (m0-0.5)/(m0-m1)*(k1-k0)
    return None

def rungs(mk, tag):
    out = []
    for m in mk:
        if tag not in m['event'] or m['strike'].get('type') != 'greater': continue
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or ya < yb or ya-yb > 0.10: continue
        mid = (yb+ya)/2
        if 0.02 <= mid <= 0.98: out.append((m['strike']['floor'], mid))
    return out

rows = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f)); ts = d['ts']
    g = d['perps'].get('P:KXGOLDPERP')
    if not g or not g.get('ref'): continue
    spot = g['ref']/g['cs']
    rm, rd = rungs(d['markets'], MON), rungs(d['markets'], DIRY)
    nm = sum(1 for a, b in zip(sorted(rm), sorted(rm)[1:]) if b[1] > a[1]+1e-9)
    nd = sum(1 for a, b in zip(sorted(rd), sorted(rd)[1:]) if b[1] > a[1]+1e-9)
    Mm, Md = median_of(rm), median_of(rd)
    h = trading_hours(ts)
    adj = spot*(0.25*math.sqrt(h/8760))**2/2
    hol = 1798137000 <= ts < 1798236000  # 12-24 18:30Z .. 12-25 22:00Z
    rows.append(dict(ts=ts, live=not closed(ts), hol=hol, spot=spot, Mm=Mm, Md=Md, h=h, adj=adj, nm=len(rm), nd=len(rd), nonmono=(nm+nd) > 0))

def q(x, p):
    x = sorted(x); i = (len(x)-1)*p; lo = math.floor(i); hi = math.ceil(i)
    return x[lo]+(x[hi]-x[lo])*(i-lo)
def summ(name, x):
    if not x: print(f'| {name} | 0 | | | | |'); return
    print(f'| {name} | {len(x)} | {statistics.median(x):+.1f} | {q(x,.1):+.1f} | {q(x,.9):+.1f} | {sum(1 for v in x if v>0)/len(x):.2f} |')

print('frames', len(rows), 'first', dt.datetime.utcfromtimestamp(rows[0]['ts']), 'last', dt.datetime.utcfromtimestamp(rows[-1]['ts']))
print('live', sum(r['live'] for r in rows), 'live non-HOL', sum(r['live'] and not r['hol'] for r in rows),
      'non-monotone frames (live)', sum(r['nonmono'] for r in rows if r['live']))
for label, sel in (('live non-HOL', lambda r: r['live'] and not r['hol']), ('HOL', lambda r: r['live'] and r['hol']), ('closure', lambda r: not r['live'])):
    S = [r for r in rows if sel(r)]
    print(f'\n### {label}: dollars; columns n, median, p10, p90, share>0')
    print('| series | n | median | p10 | p90 | share>0 |\n|---|---|---|---|---|---|')
    summ('MON median - spot', [r['Mm']-r['spot'] for r in S if r['Mm']])
    summ('DIRY median - spot', [r['Md']-r['spot'] for r in S if r['Md']])
    summ('MON median - spot + adj (lognormal-corrected)', [r['Mm']-r['spot']+r['adj'] for r in S if r['Mm']])
    summ('DIRY median - spot + adj', [r['Md']-r['spot']+r['adj'] for r in S if r['Md']])
    summ('DIRY median - MON median', [r['Md']-r['Mm'] for r in S if r['Md'] and r['Mm']])
print('\n### per UTC day, live non-HOL (median of DIRY-MON, MON-spot, DIRY-spot; n)')
byday = {}
for r in rows:
    if r['live'] and not r['hol'] and r['Md'] and r['Mm']:
        byday.setdefault(dt.datetime.utcfromtimestamp(r['ts']).strftime('%m-%d'), []).append(r)
for k, v in byday.items():
    print(k, len(v), f"DIRY-MON {statistics.median(x['Md']-x['Mm'] for x in v):+.1f}  MON-spot {statistics.median(x['Mm']-x['spot'] for x in v):+.1f}  DIRY-spot {statistics.median(x['Md']-x['spot'] for x in v):+.1f}  h {statistics.median(x['h'] for x in v):.0f}")
