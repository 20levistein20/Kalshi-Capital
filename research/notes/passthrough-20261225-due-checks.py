"""PASSTHROUGH family, bell A 2026-12-25 -- DUE CHECKS + census. Read only (data/snaps, data/meta/settled.json, repo CSVs).
Run: python3 -I -W ignore research/notes/passthrough-20261225-due-checks.py  (from repo root)
Nothing here uses an outcome that follows its decision. It does NOT edit data/ or any bot.
Part A  what settled rungs the ledger holds now (vs the 25 PASSTHROUGH-407 counted on 12-24)
Part B  PASSTHROUGH-407 model-free Monday-weekly test: decision-frame centres for 12-28 (registered BEFORE the print), rule = 407's `fit`
Part C  D-25 (Christmas) closing-ladder registration: last frame centre before close, to be scored on the 12-25 print
Part D  census of AAA-family series: close vs expected expiry, two-sidedness, displayed touch size (what a timing/stale-quote idea could ever trade)"""
import json, gzip, glob, csv, collections, datetime as dt, statistics as st, math
from statistics import NormalDist
R = '/home/claude/kalshi-capital/'; N = NormalDist()
UTC = dt.timezone.utc
def T(ts): return dt.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')
frames = []
for f in sorted(glob.glob(R + 'data/snaps/*/*.json.gz')):
    frames.append((f, json.load(gzip.open(f))))
print('frames', len(frames), T(frames[0][1]['ts']), '..', T(frames[-1][1]['ts']))

print('\n== A. settled AAA/diesel rungs in data/meta/settled.json ==')
S = json.load(open(R + 'data/meta/settled.json'))
aaa = {k: v for k, v in S.items() if 'KXAAA' in k or 'KXDIESEL' in k}
ev = collections.defaultdict(list)
for k, v in aaa.items(): ev[k.split('-')[0] + '-' + k.split('-')[1]].append(v[0])
print('AAA/diesel settled rungs:', len(aaa), 'events:', len(ev), '(PASSTHROUGH-407 on 12-24: 25 rungs / 6 events; gas D 12-22, 12-23, diesel D 12-21..23, diesel W 12-21)')
for e, v in sorted(ev.items()): print('  ', e, 'rungs', len(v), 'yes', int(sum(v)))
print('weekly/monthly GAS events settled: ', [e for e in ev if e.startswith('K:KXAAAGASW') or e.startswith('K:KXAAAGASM')] or 'none')
print('=> 405 / 406 / 407 / 616 scores need the 12-28 print (W-28 closes 12-28 04:59Z, settles ~15Z): not yet decidable at 2026-12-25 00:15Z')

print('\n== B. PASSTHROUGH-407 decision-frame centres for the 12-28 Monday weeklies (rule: two-sided rungs, spread <= 4c, mid .05-.95, >=3 rungs, probit z fit) ==')
def fit(pts):
    q = [(k, N.inv_cdf(min(.97, max(.03, 1 - m)))) for k, m in pts if .05 <= m <= .95]
    if len(q) < 3: return None
    xs = [p[0] for p in q]; zs = [p[1] for p in q]; mx, mz = st.mean(xs), st.mean(zs)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0: return None
    sl = sum((x - mx) * (z - mz) for x, z in zip(xs, zs)) / sxx
    if sl <= 0: return None
    return mx - mz / sl, 1 / sl, len(q)
def evfit(d, evk):
    pts = []
    for m in d['markets']:
        if m['event'] != evk or m.get('yb') is None or m.get('ya') is None or m['ya'] - m['yb'] > .04 + 1e-9: continue
        fl = (m.get('strike') or {}).get('floor')
        if fl is not None: pts.append((fl, (m['yb'] + m['ya']) / 2))
    return fit(pts)
for nm, evk in (('gas', 'K:KXAAAGASW-26DEC28'), ('diesel', 'K:KXDIESELW-26DEC28')):
    close = None
    for f, d in frames:
        for m in d['markets']:
            if m['event'] == evk: close = m['close']; break
        if close: break
    hh = lambda d: (close - d['ts']) / 3600
    a = next(((f, d, evfit(d, evk)) for f, d in frames if hh(d) <= 96 and evfit(d, evk)), None)   # first frame with lead <= 96 h
    b = next(((f, d, evfit(d, evk)) for f, d in frames if hh(d) >= 96 and evfit(d, evk)), None)   # earliest frame with lead >= 96 h
    for lab, r in (('A first frame with lead <= 96h (matches "about Thursday 05:00Z")', a), ('B earliest frame with lead >= 96h and a fit (literal reading)', b)):
        if r: print('%-6s %s | %s lead %.1fh | centre %.2fc sd %.2fc n_rungs %d' % (nm, lab, T(r[1]['ts']), hh(r[1]), r[2][0] * 100, r[2][1] * 100, r[2][2]))
        else: print(nm, lab, 'none')
    last = next(((d, evfit(d, evk)) for f, d in reversed(frames) if evfit(d, evk)), None)
    print('%-6s latest frame with a fit: %s lead %.1fh centre %.2fc sd %.2fc (information only, not the registered frame)' % (nm, T(last[0]['ts']), hh(last[0]), last[1][0] * 100, last[1][1] * 100))
print('NOTE: 407 text is ambiguous between A and B; both are recorded before any 12-28 print exists, the scorer must pick ONE (A is the one 407 describes as "about Thursday 05:00Z") and say so.')

print('\n== C. D-25 (Christmas Day) closing-ladder registration (event closes 12-25 04:59Z; print published later) ==')
pr = {}
for nm in ('gas', 'diesel'):
    pr[nm] = {r['date']: float(r['mid']) * 100 for r in csv.DictReader(open(R + 'research/notes/p4-aaa-history-2026-12-24-d24/%s_prints.csv' % nm))}
for nm, evk in (('gas', 'K:KXAAAGASD-26DEC25'), ('diesel', 'K:KXDIESELD-26DEC25')):
    seq = [(f, d, evfit(d, evk)) for f, d in frames]
    seq = [x for x in seq if x[2]]
    f, d, r = seq[-1] if seq else (None, None, None)
    s0 = pr[nm].get('2026-12-24')
    if r:
        cl = next(m['close'] for m in d['markets'] if m['event'] == evk)
        print('%-6s last frame with a fit %s (lead %.2fh) centre %.2fc sd %.2fc n_rungs %d | S0 (12-24 print mid) %.2fc | centre - S0 %+.2fc' % (nm, T(d['ts']), (cl - d['ts']) / 3600, r[0] * 100, r[1] * 100, r[2], s0, r[0] * 100 - s0))
    else:
        print(nm, 'no fit in any frame (strict: needs 3 two-sided rungs spread <=4c)')
print('-- late-frame registration (the strict fit above fails after 13:41Z/15:44Z because the near-money rungs thin out; this is a looser, DECLARED-NOW reading of the LAST frame, linear crossing of P(YES)=0.5 using mid if two-sided else the lone quote) --')
for nm, evk in (('gas', 'K:KXAAAGASD-26DEC25'), ('diesel', 'K:KXDIESELD-26DEC25')):
    f, d = frames[-1]; pts = []
    for m in d['markets']:
        if m['event'] != evk: continue
        yb, ya = m.get('yb'), m.get('ya'); fl = (m.get('strike') or {}).get('floor')
        p_ = (yb + ya) / 2 if yb is not None and ya is not None else (yb if yb is not None else ya)
        if p_ is not None and fl is not None: pts.append((fl, p_))
    pts.sort(); cen = None
    for (k1, p1), (k2, p2) in zip(pts, pts[1:]):
        if p1 >= .5 > p2: cen = (k1 + (k2 - k1) * (p1 - .5) / (p1 - p2)) * 100; lo, hi = k1, k2; break
    s0 = pr[nm]['2026-12-24']
    print('%-6s last frame %s: P(YES) by strike %s' % (nm, T(d['ts']), [(round(k, 3), round(q, 3)) for k, q in pts if .02 < q < .995]))
    print('       crossing %.3fc (between %.3f and %.3f) ; S0 %.2fc ; centre - S0 %+.2fc ; mass in the bin (%.3f,%.3f]: %.2f' % (cen, lo, hi, s0, cen - s0, lo, hi, dict(pts)[lo] - dict(pts)[hi]))
print('Pre-declared reading (written before the 12-25 print exists): the closing-ladder-is-sharp claim (CRACK-208 / OVERREACT-837, n=6) has its first HOLIDAY cluster here.')
print('  Break flag: |12-25 print mid - last-frame centre| > 0.5c on either fuel, or the print outside the half-cent bin the ladder puts >= 0.8 on. Otherwise nothing.')

print('\n== D. AAA-family series census at the latest frame: when does the book close vs expected expiry, and how deep is the touch ==')
f, d = frames[-1]
by = collections.defaultdict(list)
for m in d['markets']:
    if m['series'].startswith('KXAAA') or m['series'].startswith('KXDIESEL'): by[m['series']].append(m)
def isstate(s): return len(s) > 8 and s.startswith('KXAAAGAS') and s[8:10] in ('CD',) or s.startswith('KXAAAGASMAX') and len(s) == 13 or s.startswith('KXAAAGASMTX') or s.startswith('KXAAAGASEOY')
print('%-16s %4s %-12s %-12s %6s %8s %12s' % ('series', 'n', 'close', 'exp', 'two-sd', 'vol24max', 'sum ask$ at touch (<=0.10 asks)'))
rows = []
for s, l in sorted(by.items()):
    m0 = l[0]
    two = sum(1 for m in l if m.get('yb') is not None and m.get('ya') is not None)
    dollars = sum((m.get('yas') or 0) * (m['ya']) for m in l if m.get('ya') is not None and m['ya'] <= .10)
    rows.append((s, len(l), T(m0['close']), T(m0['exp']) if m0.get('exp') else '-', two, max(m['vol24'] for m in l), dollars))
st_rows = [r for r in rows if r[0].startswith('KXAAAGASCD')]
for r in rows:
    if r[0].startswith('KXAAAGASCD'): continue
    print('%-16s %4d %-12s %-12s %6d %8.0f %12.0f' % r)
print('state KXAAAGASCD<ST> books: %d series, %d rungs, two-sided rungs %d, max vol24 %.0f, median vol24 %.0f, total ask$ at touch (asks<=0.10) $%.0f' % (len(st_rows), sum(r[1] for r in st_rows), sum(r[4] for r in st_rows), max(r[5] for r in st_rows), st.median(r[5] for r in st_rows), sum(r[6] for r in st_rows)))
print('All state CD close fields read 01-01 15:00Z with expected expiry 12-25 15:00Z (close after expiry: a placeholder, not a trading halt time). The national D/W/M books close 04:59Z; MAX/MIN (year) 06:25Z; state monthly MAX<ST> 14:55Z on 12-31.')
print('State monthly MAX books (close 12-31 14:55Z) close AFTER any 12-31 print is public if AAA posts by ~09:30Z (UNVERIFIED: AAA page fetch refused PROVENANCE_REQUIRED); month high is the 12-01 level in a 55-day fall, so the 12-31 print cannot set it: no stale-quote payoff.')

print('\n== E. day-of-week and holiday behaviour of the AAA daily change (gas, 59 prints 10-27..12-24 + ext back to 10-30): descriptive, and the power it could ever have ==')
g = pr['gas']; ds = sorted(g)
ch = [(ds[i], g[ds[i]] - g[ds[i - 1]]) for i in range(1, len(ds)) if (dt.date.fromisoformat(ds[i]) - dt.date.fromisoformat(ds[i - 1])).days == 1]
byd = collections.defaultdict(list)
for dte, c in ch: byd[dt.date.fromisoformat(dte).strftime('%a')].append(c)
tot = [c for _, c in ch]
print('n changes', len(ch), 'mean %.2fc sd %.2fc' % (st.mean(tot), st.stdev(tot)))
for k in ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'):
    v = byd[k]; print('  %s n=%2d mean %+.2fc sd %.2fc' % (k, len(v), st.mean(v), st.stdev(v)))
se = st.stdev(tot) / math.sqrt(8)
print('one-weekday mean has SE %.2fc with n~8; a 2.35c-wall bet needs a centre bias of ~0.1c (PASSTHROUGH-407): the weekday cells cannot resolve it (need ~1,150 clusters)' % se)
for h in ('2026-11-26', '2026-11-27', '2026-11-28'):
    if h in g and (dt.date.fromisoformat(h) - dt.timedelta(days=1)).isoformat() in g:
        print('  Thanksgiving window', h, 'change %+.2fc' % (g[h] - g[(dt.date.fromisoformat(h) - dt.timedelta(days=1)).isoformat()]))
# post-hoc contrast, one of 7 weekday looks (Bonferroni x7), one monotone-decline regime: Monday vs all other days
mon = byd['Mon']; oth = [c for k, v in byd.items() if k != 'Mon' for c in v]
se2 = math.sqrt(st.variance(mon) / len(mon) + st.variance(oth) / len(oth))
t = (st.mean(mon) - st.mean(oth)) / se2
print('Monday vs other days: %+.2fc vs %+.2fc, diff %+.2fc, Welch t %.2f (n %d vs %d); Bonferroni x7 about p=%.2f if |t|~2.6; post-hoc, ONE regime (every week fell), NOT a finding' % (st.mean(mon), st.mean(oth), st.mean(mon) - st.mean(oth), t, len(mon), len(oth), min(1, 7 * 2 * (1 - NormalDist().cdf(abs(t))))))
print('Monday print change sd 0.52c vs 1.23c overall: if real it is a WIDTH effect on one day a week; the W/M/D books already price a single sd, and the cheapest wall is 2.1-2.8c (PASSTHROUGH-408): a width edge needs sd mis-pricing of ~0.1-0.2c on the closing ladder, below its own 0.4c fit error.')
