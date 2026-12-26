"""P8 trader 2026-12-26 14:0xZ (bell F): the 12-24 forward script with prints READ FROM THE LEDGER instead of hard-coded, so it
scores 12-25 (never scored) and the 12-26 print once data/meta/settled.json holds it (AAA posts about 10:00Z, rungs settle about 14:15Z).
Rule is UNCHANGED from p8-aaa-diesel-d-forward-2026-12-24.py (nothing tuned): earliest recorded frame at least 9 h before the close
with a probit fit on >=3 rungs (YES mid 0.04-0.96, spread <= 4c); centre = fitted mean; err = centre - print bracket mid; 'naive' = previous
print + trailing-7 mean change. Print = midpoint of the bracket between the highest YES rung and the next rung (settled.json result 1.0/0.0).
Events with no complete bracket in settled.json are skipped and listed. stdlib only.
Run: python3 -I -W ignore research/notes/p8-aaa-diesel-d-forward-2026-12-26.py"""
import csv, gzip, glob, json, datetime, statistics as st, collections
from statistics import NormalDist
N = NormalDist()
def load(n):
    r = list(csv.DictReader(open(f'research/notes/p4-aaa-history-2026-12-24/{n}_prints.csv')))
    return {datetime.date.fromisoformat(x['date']): float(x['mid']) * 100 for x in r}
PR = {'gas': load('gas'), 'diesel': load('diesel')}
SER = {'gas': 'KXAAAGASD', 'diesel': 'KXDIESELD'}
SETTLED = json.load(open('data/meta/settled.json'))
skipped = []
for k, s in SER.items():
    ev_r = collections.defaultdict(dict)
    for key, v in SETTLED.items():
        if key.startswith(f'K:{s}-26DEC'):
            ev, strike = key[2:].rsplit('-', 1)
            ev_r[ev][float(strike.lstrip('T'))] = v[0]
    for ev, rr in ev_r.items():
        d = datetime.date(2026, 12, int(ev[-2:])); ks = sorted(rr)
        yes = [x for x in ks if rr[x] == 1.0]; no = [x for x in ks if rr[x] == 0.0]
        if yes and no and max(yes) < min(no) and all(rr[x] == 1.0 for x in ks if x <= max(yes)) and all(rr[x] == 0.0 for x in ks if x >= min(no)):
            PR[k][d] = (max(yes) + min(no)) / 2 * 100
        else:
            skipped.append((k, d.isoformat(), len(ks)))
print('prints used (cents):', {k: {d.isoformat(): round(v, 3) for d, v in sorted(PR[k].items()) if d >= datetime.date(2026, 12, 21)} for k in PR})
print('events skipped (no complete bracket in settled.json yet):', skipped)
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
