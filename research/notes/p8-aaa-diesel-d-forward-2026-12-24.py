"""P8 quant 2026-12-24 15:2xZ (bell D): forward update of the AAA gas and diesel DAILY ladder centre-vs-print series
with the 12-24 print (gas settled 14:16Z, diesel 14:12Z), extending overreact-837-aaa-d-priced.py (gas only, 12-21..12-23).
Rule (unchanged from that script, nothing tuned): earliest recorded frame at least 9 h before the event close with a
probit fit on >=3 rungs (YES mid 0.04-0.96, spread <= 4c); centre = fitted mean of the settle; err = centre - print bracket mid.
Prints: gas/diesel_prints.csv bracket midpoints for 12-21..12-23 (as in the earlier note) and 12-24 from data/meta/settled.json
(gas: K:KXAAAGASD-26DEC24-3.3500 YES, -3.3550 NO -> [3.350,3.355) mid 3.3525; diesel: T4.985 YES, T4.990 NO -> [4.985,4.990) mid 4.9875).
Also prints 'naive' = previous print + trailing-7 mean change (known at the time), same as the earlier script.
stdlib only. Run: python3 -I -W ignore research/notes/p8-aaa-diesel-d-forward-2026-12-24.py"""
import csv, gzip, glob, json, datetime, statistics as st, collections
from statistics import NormalDist
N = NormalDist()
def load(n):
    r = list(csv.DictReader(open(f'research/notes/p4-aaa-history-2026-12-24/{n}_prints.csv')))
    return {datetime.date.fromisoformat(x['date']): float(x['mid']) * 100 for x in r}
PR = {'gas': load('gas'), 'diesel': load('diesel')}
PR['gas'][datetime.date(2026, 12, 24)] = 335.25
PR['diesel'][datetime.date(2026, 12, 24)] = 498.75
SER = {'gas': 'KXAAAGASD', 'diesel': 'KXDIESELD'}
frames = sorted(glob.glob('data/snaps/*/*.json.gz'))
def fit(rows):
    pts = [(k, mid) for k, mid, sp, _ in rows if 0.04 < mid < 0.96 and sp <= 0.04]
    if len(pts) < 3: return None
    xs = [N.inv_cdf(1 - m) for k, m in pts]; ys = [k for k, m in pts]
    mx = sum(xs) / len(xs); my = sum(ys) / len(ys); sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0: return None
    s = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return (my - s * mx) * 100, s * 100, len(pts)
ev = {k: collections.defaultdict(lambda: collections.defaultdict(list)) for k in SER}
for f in frames:
    d = json.load(gzip.open(f, 'rt'))
    for m in d['markets']:
        for k, s in SER.items():
            if m['series'] == s and m.get('yb') is not None and m.get('ya') is not None:
                ev[k][m['event']][d['ts']].append((m['strike']['floor'], (m['yb'] + m['ya']) / 2, m['ya'] - m['yb'], m['close']))
rows = []
for k in SER:
    P = PR[k]; dates = sorted(P)
    ch = {dates[i]: P[dates[i]] - P[dates[i - 1]] for i in range(1, len(dates))}
    for e in sorted(ev[k]):
        ds = datetime.date(2026, 12, int(e[-2:]))
        if ds not in P or ds < datetime.date(2026, 12, 21): continue
        prev = ds - datetime.timedelta(1)
        close = list(ev[k][e].values())[0][0][3]
        for ts in sorted(ev[k][e]):
            if (close - ts) / 3600 < 9: break
            r = fit(ev[k][e][ts])
            if r:
                tr = st.mean(ch[prev - datetime.timedelta(j)] for j in range(7) if (prev - datetime.timedelta(j)) in ch)
                naive = P[prev] + tr
                rows.append((k, e[-5:], ds.strftime('%a'), (close - ts) / 3600, r[0], r[1], r[2], P[ds], P[prev], naive))
                break
print('series event wd lead_h centre  print  last  naive | err(centre-print) err(naive-print) [cents]  (fit sd, rungs)')
for k, e, wd, lh, c, s, n, p, last, nv in rows:
    print(f'{k:6s} {e} {wd} {lh:5.1f} {c:7.2f} {p:7.2f} {last:7.2f} {nv:7.2f} | {c-p:+.2f} {nv-p:+.2f}  (sd {s:.2f}c, {n} rungs)')
for k in SER:
    r = [x for x in rows if x[0] == k]
    ec = [x[4] - x[7] for x in r]; en = [x[9] - x[7] for x in r]
    print(f'{k}: n={len(r)} mean err centre {st.mean(ec):+.2f}c  rms {((sum(x*x for x in ec))/len(ec))**.5:.2f}c | naive mean {st.mean(en):+.2f}c rms {((sum(x*x for x in en))/len(en))**.5:.2f}c')
    z = [(x[4] - x[7]) / x[5] for x in r]
    print(f'   z=(centre-print)/fit sd: {[round(v,2) for v in z]}  mean z^2 {st.mean([v*v for v in z]):.2f}  (bracket mid is the print; bracket half-width 0.25c adds noise)')
