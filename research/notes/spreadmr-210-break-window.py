"""SPREADMR-210 step 4: the daily 22:00-23:00Z CME maintenance break. The reference indices freeze, the perps keep
quoting. Measure (a) the mean mid-minus-ref gap by UTC hour pooled over the 10 non-HH perps and (b) a break-window fade:
entry at the FIRST open frame in [22:00,23:00)Z of an evening whose gap is >= +10 bp or <= -10 bp (fade), exit at the
first open frame at or after 01:00Z next day (2-4 h hold). This is a DESIGN-WINDOW description of 12-20..12-23 evenings
(in-sample, snooped by the step-3 listing); the forward test is the evaluation window starting 2026-12-24 02:00Z.
Costs: cross the quoted spread both ways + 12 bp per fill. Run: python3 -I research/notes/spreadmr-210-break-window.py"""
import gzip, json, statistics as st, datetime, collections
P = json.load(gzip.open('research/notes/spreadmr-210-perp-panel-20261224.json.gz', 'rt'))
F = P['frames']; COL = {c: i for i, c in enumerate(P['cols'])}
tick = sorted({k for r in F for k in r['p']}); nonhh = [k for k in tick if k != 'KXHHGASFUTURE']
UTC = datetime.UTC
def dt(ts): return datetime.datetime.fromtimestamp(ts, UTC)
rows = {k: [] for k in tick}
for r in F:
    for k in tick:
        q = r['p'].get(k)
        if not q or not q[COL['open']] or not q[COL['ref']] or not q[0] or not q[1]: continue
        b, a, ref = q[0], q[1], q[2]; mid = (a + b) / 2
        if (a - b) / mid * 1e4 > 30: continue
        rows[k].append((r['ts'], b, a, ref, (mid - ref) / ref * 1e4))
print('(a) mean gap (mid - ref, bp) by UTC hour, pooled non-HH (perp-hour means, then mean over perps), weekdays Mon-Thu local UTC date, all frames open')
prof = collections.defaultdict(lambda: collections.defaultdict(list))
for k in nonhh:
    for ts, b, a, ref, g in rows[k]:
        d = dt(ts)
        if d.weekday() <= 3 or (d.weekday() == 4 and d.hour < 22):
            prof[d.hour][k].append(g)
for h in range(24):
    ks = prof[h]
    if not ks: continue
    per = [st.mean(v) for v in ks.values()]
    print(f'  {h:02d}Z  perps {len(per):2d}  mean of perp means {st.mean(per):+6.1f}  (n frames {sum(len(v) for v in ks.values())})')
print('\n(b) break-window fade, per evening and perp')
tr = []
for k in nonhh:
    R = rows[k]
    days = sorted({dt(r[0]).date() for r in R})
    for day in days:
        win = [r for r in R if dt(r[0]).date() == day and dt(r[0]).hour == 22]
        if not win: continue
        ts, b, a, ref, g = win[0]
        if abs(g) < 10: continue
        ex = [r for r in R if r[0] >= datetime.datetime.combine(day + datetime.timedelta(days=1), datetime.time(1, 0), UTC).timestamp()]
        if not ex: continue
        e = ex[0]
        if e[0] - ts > 5 * 3600: continue
        d = -1 if g > 0 else 1
        mid = (a + b) / 2; mid2 = (e[1] + e[2]) / 2
        gross = d * (mid2 / mid - 1) * 1e4
        net = ((e[1] / a - 1) * 1e4 if d > 0 else (b / e[2] - 1) * 1e4) - 24.0
        tr.append((str(day), k, g, e[4], gross, net))
        print(f'  {day} {dt(ts):%H:%MZ}->{dt(e[0]):%d %H:%MZ} {k:16s} gap {g:+6.1f} -> {e[4]:+6.1f}   gross@mid {gross:+6.1f}  net {net:+6.1f}')
if tr:
    by = collections.defaultdict(list)
    for t in tr: by[t[0]].append(t[5])
    print(f'\nn {len(tr)} trades, {len(by)} evenings; mean gross {st.mean(t[4] for t in tr):+.1f} bp, mean net {st.mean(t[5] for t in tr):+.1f} bp')
    print('per-evening mean net:', {d: round(st.mean(v), 1) for d, v in by.items()})
    nd = [st.mean(v) for v in by.values()]
    print('mean of evening means', round(st.mean(nd), 1), ' (evening-level n =', len(nd), '; no CI claimed: 4 clusters cannot support one)')

print('\n(c) convergence part only: gap decay in the fade direction (entry gap minus exit gap, signed to the fade), i.e. what an index-hedged position would earn before costs')
conv = [(t[0], t[1], (t[2] - t[3]) * (1 if t[2] > 0 else -1)) for t in tr]
for c in conv: print(f'  {c[0]} {c[1]:16s} convergence {c[2]:+6.1f} bp')
ex12 = [c[2] for c in conv if c[0] != '2026-12-20']
print(f'all {len(conv)}: mean convergence {st.mean(c[2] for c in conv):+.1f} bp ;  excluding the 12-20 Sunday reopen evening ({len(ex12)}): {st.mean(ex12):+.1f} bp;  entry gap median |{st.median(abs(t[2]) for t in tr):.1f}| bp;  round trip fees 24 bp + two half quoted spreads (median spread {st.median((r[2]-r[1])/((r[1]+r[2])/2)*1e4 for k in nonhh for r in rows[k]):.1f} bp)')

print('\n(d) per perp: mean gap at 21Z / 22Z / 23Z / 00-01Z on Mon-Thu evenings (bp), and the number of evenings with a 22Z frame')
for k in nonhh:
    hh = collections.defaultdict(list)
    for ts, b, a, ref, g in rows[k]:
        d = dt(ts)
        if d.weekday() <= 3: hh[d.hour].append(g)
    ev = len({dt(r[0]).date() for r in rows[k] if dt(r[0]).hour == 22 and dt(r[0]).weekday() <= 3})
    f = lambda hs: st.mean([x for h in hs for x in hh[h]]) if any(hh[h] for h in hs) else float('nan')
    print(f'  {k:16s} 21Z {f([21]):+6.1f}  22Z {f([22]):+6.1f}  23Z {f([23]):+6.1f}  00-01Z {f([0,1]):+6.1f}   evenings with 22Z frames {ev}')
