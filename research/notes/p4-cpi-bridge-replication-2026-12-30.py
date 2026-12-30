"""P4 replication: KXUSGASCPI (BLS gasoline CPI) vs AAA monthly mean. Read-only, paper. First straightforward implementation, nothing tuned."""
import sys, re, math, datetime as dt, collections
sys.path.insert(0, '.')
from engine import panel

P = panel.prints('data'); H = panel.history_markets('data')
def edate(k):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)$', k); return dt.datetime.strptime(m.group(1)+m.group(2)+m.group(3), '%y%b%d').date()
def series_prints(s):
    out = {}
    for k, v in P.items():
        if re.match(r'K:%s-\d\d[A-Z]{3}\d\d$' % s, k): out[edate(k)] = v['v']
    return out

D = series_prints('KXAAAGASD'); W = series_prints('KXAAAGASW'); M = series_prints('KXAAAGASM')
print('ASSUMPTIONS / DATA NOTES'); 
print(f'- KXAAAGASD prints: {len(D)} days, {min(D)} .. {max(D)}; gaps inside that range: ',
      [str(min(D)+dt.timedelta(i)) for i in range((max(D)-min(D)).days+1) if min(D)+dt.timedelta(i) not in D] or 'none')
print(f'- KXAAAGASW Monday prints: {len(W)}, {min(W)} .. {max(W)}; KXAAAGASM month-end prints: {len(M)}, {min(M)} .. {max(M)}')
# Overlap consistency
print('- Overlap check, daily print vs weekly/monthly print on same date (diff = daily - other):')
for name, S in (('weekly', W), ('monthly', M)):
    diffs = [(d, D[d], S[d]) for d in sorted(S) if d in D]
    bad = [(str(d), a, b) for d, a, b in diffs if abs(a-b) > 1e-9]
    print(f'    {name}: {len(diffs)} overlapping dates, {len(bad)} differ', bad[:10])
missingW = [str(d) for d in (min(W)+dt.timedelta(7*i) for i in range((max(W)-min(W)).days//7+1)) if d not in W]
print('- Missing Monday weekly prints in range:', missingW)

# ---- daily series: interpolate before first daily print
first_d = min(D)
anch = {}
anch.update(W); anch.update(M)
anch = {d: v for d, v in anch.items() if d < first_d}
anch[first_d] = D[first_d]       # daily print itself is the right-hand anchor for the gap (Mar 16 and Mar 23 weeklies are missing)
ad = sorted(anch)
daily = {}; src = {}
d0 = dt.date(2026, 1, 1)
for i in range((max(D)-d0).days+1):
    d = d0 + dt.timedelta(i)
    if d in D: daily[d] = D[d]; src[d] = 'daily'
    else:
        lo = max(a for a in ad if a <= d); hi = min(a for a in ad if a >= d)
        if lo == hi: daily[d] = anch[lo]
        else: daily[d] = anch[lo] + (anch[hi]-anch[lo])*(d-lo).days/(hi-lo).days
        src[d] = 'interp'
print(f'- Anchors used for interpolation (before {first_d}): ', [(str(a), anch[a]) for a in ad if a >= dt.date(2026,2,20)])
print('- Interpolated days by month (of days in month):')
mean = {}; ninterp = {}; ndays = {}
for y, mo in [(2026, m) for m in range(1, 13)]:
    ds = [d for d in daily if d.month == mo]
    complete = len(ds) == (dt.date(y+(mo==12), mo % 12+1, 1) - dt.date(y, mo, 1)).days
    ni = sum(1 for d in ds if src[d] == 'interp')
    print(f'    2026-{mo:02d}: {ni:2d} interpolated / {len(ds)} days present, complete={complete}')
    if complete and ds and mo >= 3: mean[mo] = sum(daily[d] for d in ds)/len(ds); ninterp[mo] = ni; ndays[mo] = len(ds)
print(f'- Total interpolated days used in complete months Mar..Nov: {sum(ninterp.values())}')
print('- Month 2026-12 is incomplete (through', max(D), ') and is excluded; Jan/Feb are interpolated but have no CPI event on file and are not used.')
print('- March interpolation is crude: weekly prints on Mar 16 and Mar 23 are missing, so Mar 9 (3.478) -> Mar 26 (3.981) is a straight line.')

# ---- CPI
cpi = {}; rel = {}
ev = sorted({k for k in P if k.startswith('K:KXUSGASCPI-')}, key=edate)
for e in ev:
    titles = collections.Counter(m['m'].get('title') for k, m in H.items() if k.startswith(e+'-'))
    mons = {re.search(r'for (\w+) (\d{4})', t).groups() for t in titles if t}
    assert len(mons) == 1, (e, mons)
    mname, yr = mons.pop(); mo = dt.datetime.strptime(mname, '%B').month
    cpi[mo] = P[e]['v']; rel[mo] = (e, edate(e), int(yr))
print('- CPI events:', len(ev), '; reference months:', {m: (rel[m][0], str(rel[m][1])) for m in sorted(cpi)})
print('- Release date is 10-14 days after reference-month end, so CPI_{m-1} is public before month m ends: no look-ahead in the forecast.')
print('- Forecast uses only CPI_{m-1}, AAAmean_{m-1}, AAAmean_m (AAA data through month m end).')
print('- Percent changes are simple (not log). Percent error = (forecast - actual)/actual*100. Error = forecast - actual.')

months = sorted(mean)
print('\nTABLE 1: AAA daily-price calendar-month mean')
print('month   days interp  AAA_mean')
for m in months: print(f'2026-{m:02d}  {ndays[m]:3d}  {ninterp[m]:3d}   {mean[m]:.4f}')
print('\nTABLE 2: CPI print vs AAA mean')
print('ref_month  event_id               CPI_print  AAA_mean   k=CPI/AAA')
for m in months:
    if m in cpi: print(f'2026-{m:02d}    {rel[m][0]:22s} {cpi[m]:9.3f}  {mean[m]:8.4f}  {cpi[m]/mean[m]:9.3f}')
print('missing CPI for complete AAA months:', [m for m in months if m not in cpi], '| CPI months without AAA mean:', [m for m in cpi if m not in mean])
ks = [cpi[m]/mean[m] for m in months if m in cpi]
print(f'k mean={sum(ks)/len(ks):.3f} min={min(ks):.3f} max={max(ks):.3f}')

pairs = [m for m in months if m in cpi and m-1 in cpi and m-1 in mean]
print('\nTABLE 3: forecast CPI_m = CPI_{m-1} * AAAmean_m / AAAmean_{m-1}  (naive = CPI_{m-1})')
print('month   CPI_actual  forecast   err_pts  err_pct |  naive    nerr_pts nerr_pct')
fe=[];fp=[];ne=[];npc=[]
for m in pairs:
    f = cpi[m-1]*mean[m]/mean[m-1]; e = f-cpi[m]; ep = e/cpi[m]*100
    n = cpi[m-1]; en = n-cpi[m]; enp = en/cpi[m]*100
    fe.append(e); fp.append(ep); ne.append(en); npc.append(enp)
    print(f'2026-{m:02d}  {cpi[m]:9.3f}  {f:9.3f}  {e:+8.3f}  {ep:+7.2f}% | {n:8.3f}  {en:+8.3f}  {enp:+7.2f}%')
rm = lambda x: math.sqrt(sum(v*v for v in x)/len(x))
print(f'n={len(pairs)}  RMSE bridge = {rm(fe):.3f} pts ({rm(fp):.2f}% RMS pct err); mean err {sum(fe)/len(fe):+.3f} pts')
print(f'      RMSE naive  = {rm(ne):.3f} pts ({rm(npc):.2f}% RMS pct err); mean err {sum(ne)/len(ne):+.3f} pts')
print(f'      bridge/naive RMSE ratio = {rm(fe)/rm(ne):.3f}; MAE bridge {sum(abs(v) for v in fe)/len(fe):.3f}, naive {sum(abs(v) for v in ne)/len(ne):.3f}')
print(f'      bridge beats naive in {sum(abs(a)<abs(b) for a,b in zip(fe,ne))} of {len(fe)} months')

x = [(mean[m]/mean[m-1]-1)*100 for m in pairs]; y = [(cpi[m]/cpi[m-1]-1)*100 for m in pairs]
n = len(x); mx = sum(x)/n; my = sum(y)/n
sxx = sum((a-mx)**2 for a in x); syy = sum((b-my)**2 for b in y); sxy = sum((a-mx)*(b-my) for a, b in zip(x, y))
r = sxy/math.sqrt(sxx*syy); slope = sxy/sxx; icpt = my-slope*mx
ssr = sum((b-(icpt+slope*a))**2 for a, b in zip(x, y)); s2 = ssr/(n-2); se = math.sqrt(s2/sxx); seint = math.sqrt(s2*(1/n+mx*mx/sxx))
print('\nTABLE 4: monthly % changes (pairs)')
print('month   dAAAmean%   dCPI%')
for m, a, b in zip(pairs, x, y): print(f'2026-{m:02d}  {a:+9.3f}  {b:+8.3f}')
print(f'\ncorrelation r = {r:.4f}  (n={n}; r^2={r*r:.4f})')
print(f'OLS dCPI% = a + b*dAAA%:  b = {slope:.4f}  SE(b) = {se:.4f}  t = {slope/se:.2f}  (df={n-2});  a = {icpt:+.4f} SE(a) = {seint:.4f}; resid sd = {math.sqrt(s2):.4f} pct pts')
print(f'(b=1 would be the bridge forecast; (b-1)/SE = {(slope-1)/se:+.2f})')

print('\nSUMMARY (exact numbers)')
print(f'interpolated days in Mar..Nov means: {sum(ninterp.values())} (all in March: {ninterp[3]} of 31)')
print('k by month: ' + ', '.join(f'{m:02d}:{cpi[m]/mean[m]:.3f}' for m in months if m in cpi))
print(f'RMSE bridge {rm(fe):.3f} pts / {rm(fp):.2f}%; RMSE naive {rm(ne):.3f} pts / {rm(npc):.2f}%')
print(f'corr {r:.4f}; slope {slope:.4f} (SE {se:.4f}); intercept {icpt:+.4f}; n={n}')
