"""storage-20261225-releaseday-var: is the close-to-close variance of the settlement print larger on EIA release days?
Run from repo root:  python3 -I research/notes/storage-20261225-releaseday-var.py
DECLARED BEFORE FIRST RUN (rules):
 * Unit: one close-to-close log return of the daily-ladder settlement print (panel.prints, history + recorded), taken only
   when the previous print is 24h +-3h earlier (so Mon-after-weekend and holiday gaps are dropped).
 * Gas (KXNATGASD, 5pm ET Pyth NATGAS index): release day = Thursday; Wed 2026-11-25 (Thanksgiving week) and Wed 2026-12-23
   replace Thu 11-26 / Thu 12-24 (SECONDARY dates, STORAGE-312/313; EIA schedule page was blocked for me).
   Controls = Tue and Wed returns of non-release days. 
 * Crude (KXWTI daily, KXBRENTD): release day = Wednesday unless the week holds a US federal holiday Mon-Thu
   (09-07, 10-12, 11-11, 11-26, 12-25 -> shifted release, those weeks dropped from BOTH groups). Controls = Tue and Thu.
 * Statistic: VR = mean(r^2 | release) / mean(r^2 | control); permutation p (20000, seed 1) one-sided VR_obs; bootstrap 90% CI
   (clustered by week: resample whole weeks). e = sqrt(max(mean r2_rel - mean r2_ctl, 0)) is the excess sd per release in % .
 * The 313 break-even: excess e needs >= 1.2% on gas (rho_hat >= 1.17) to matter; reported against that.
"""
import sys, math, random, datetime as dt
from zoneinfo import ZoneInfo
sys.path.insert(0, '.')
from engine import panel
ET = ZoneInfo('America/New_York')
P = panel.prints('data')
HOL = {dt.date(2026,9,7), dt.date(2026,10,12), dt.date(2026,11,11), dt.date(2026,11,26), dt.date(2026,12,25)}

def series(s):
    ks = sorted([k for k in P if P[k]['series'] == s], key=lambda k: P[k]['close'])
    return [(dt.datetime.fromtimestamp(P[k]['close'], dt.UTC).astimezone(ET), P[k]['v'], k) for k in ks]

def rets(s):
    a = series(s); out = []
    for (t0, v0, _), (t1, v1, k) in zip(a, a[1:]):
        gap = (t1 - t0).total_seconds() / 3600
        if abs(gap - 24) <= 3 and v0 > 0 and v1 > 0:
            out.append((t1.date(), math.log(v1 / v0) * 100, k))
    return out, len(a)

def week_of(d):
    return d - dt.timedelta(days=d.weekday())

def holiday_week(d):
    w = week_of(d)
    return any((w + dt.timedelta(days=i)) in HOL for i in range(5))

def run(name, s, is_release, ctrl_days, drop_hol=False, verbose=True):
    r, n = rets(s)
    R, C = [], []
    for d, x, k in r:
        if drop_hol and holiday_week(d):
            continue
        g = is_release(d)
        if g is True: R.append((d, x))
        elif g is False and d.weekday() in ctrl_days: C.append((d, x))
    m2 = lambda L: sum(x*x for _, x in L) / len(L)
    VR = m2(R) / m2(C)
    e = math.sqrt(max(m2(R) - m2(C), 0))
    rnd = random.Random(1)
    pool = [x for _, x in R + C]; nr = len(R); cnt = 0
    for _ in range(20000):
        rnd.shuffle(pool)
        a = sum(v*v for v in pool[:nr]) / nr; b = sum(v*v for v in pool[nr:]) / (len(pool) - nr)
        cnt += a / b >= VR
    # week-clustered bootstrap
    wk = {}
    for d, x in R: wk.setdefault(week_of(d), [[], []])[0].append(x)
    for d, x in C: wk.setdefault(week_of(d), [[], []])[1].append(x)
    W = list(wk.values()); bs = []
    for _ in range(4000):
        rr, cc = [], []
        for _ in W:
            w = rnd.choice(W); rr += w[0]; cc += w[1]
        if rr and cc and sum(v*v for v in cc) > 0:
            bs.append((sum(v*v for v in rr)/len(rr)) / (sum(v*v for v in cc)/len(cc)))
    bs.sort()
    ci = (bs[int(.05*len(bs))], bs[int(.95*len(bs))])
    print(f"{name}: prints {n}, usable 1-day returns release n={len(R)} control n={len(C)} | rms release {math.sqrt(m2(R)):.3f}% control {math.sqrt(m2(C)):.3f}% | VR {VR:.2f} perm p(one-sided) {cnt/20000:.3f} | week-boot 90% CI [{ci[0]:.2f}, {ci[1]:.2f}] | e {e:.2f}%")
    if verbose:
        print("   release returns (date, %):", ' '.join(f"{d.strftime('%m%d')}:{x:+.1f}" for d, x in R))
        top = sorted(R + C, key=lambda t: -abs(t[1]))[:4]
        print("   largest |r|:", ' '.join(f"{d.strftime('%m%d%a')}:{x:+.1f}" for d, x in top))
    return R, C

GAS_REL = {dt.date(2026,11,25), dt.date(2026,12,23)}
def gas_rel(d):
    if d in GAS_REL: return True
    if d in (dt.date(2026,11,26), dt.date(2026,12,24)): return None
    if d.weekday() == 3: return True
    if d.weekday() in (1, 2): return False
    return None
def crude_rel(d):
    if d.weekday() == 2: return True
    if d.weekday() in (1, 3): return False
    return None

print("== GAS KXNATGASD (Thu release vs Tue/Wed controls)")
run("gas all",            'KXNATGASD', gas_rel, (1, 2))
run("gas drop 11-25/12-23/12-24 (standard Thursdays only)", 'KXNATGASD', lambda d: None if d in GAS_REL or d==dt.date(2026,12,24) else gas_rel(d), (1,2))
run("gas, Thu-only vs Tue-only control", 'KXNATGASD', gas_rel, (1,))
run("gas, first half (Aug-Oct)", 'KXNATGASD', lambda d: gas_rel(d) if d < dt.date(2026,11,1) else None, (1,2), verbose=False)
run("gas, second half (Nov-Dec)", 'KXNATGASD', lambda d: gas_rel(d) if d >= dt.date(2026,11,1) else None, (1,2), verbose=False)
print("== CRUDE (Wed release vs Tue/Thu controls)")
for s, nm in (('KXWTI', 'WTI'), ('KXBRENTD', 'Brent')):
    run(nm + " all Wed",       s, crude_rel, (1, 3))
    run(nm + " holiday weeks dropped", s, crude_rel, (1, 3), drop_hol=True)
print("== PLACEBO: fake release day on gas = Tuesday vs Wed control; crude = Tuesday vs Thu")
run("gas placebo Tue vs Wed", 'KXNATGASD', lambda d: True if d.weekday()==1 else (False if d.weekday()==2 else None), (2,), verbose=False)
run("WTI placebo Tue vs Thu", 'KXWTI', lambda d: True if d.weekday()==1 else (False if d.weekday()==3 else None), (3,), verbose=False)
