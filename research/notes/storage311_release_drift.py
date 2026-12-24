"""STORAGE-311 step 3: post-release drift / reversion of the perps around scheduled EIA releases, hourly candles in
data/cache/perp_candles.json (read-only). Usage: python3 -I storage311_release_drift.py <repo>
Release times (UTC): WPSR Wednesdays 15:30Z (EIA schedule page: no December 2026 exception; opened 2026-12-24),
gas storage Thursdays 15:30Z, 2026-12-23 17:00Z (EIA schedule page per STORAGE-305). 11-25 gas release is NOT included
(Thanksgiving week time not verified by me). Hourly candle starting at hh:00 holds the release if hh:00 <= t < hh+1."""
import sys, json, math, datetime, statistics as st
repo = sys.argv[1]
UTC = datetime.UTC
C = json.load(open(repo + '/data/cache/perp_candles.json'))['candles']
def series(k): return {int(r[0]): r for r in C[k]}
def T(y, m, d, h, mi=0): return int(datetime.datetime(y, m, d, h, mi, tzinfo=UTC).timestamp())
REL = {
 'KXWTIFUTURE': [T(2026,11,25,15,30), T(2026,12,2,15,30), T(2026,12,9,15,30), T(2026,12,16,15,30), T(2026,12,23,15,30)],
 'KXHHGASFUTURE': [T(2026,12,3,15,30), T(2026,12,10,15,30), T(2026,12,17,15,30), T(2026,12,23,17,0)],
}
def ret(s, t0, t1):
    a = s.get(t0); b = s.get(t1)
    if not a or not b: return None
    return math.log(b[4]/a[1])    # open of first candle to close of last candle
def hr(t): return t - t % 3600
for k, rels in REL.items():
    s = series(k)
    print('\n==', k, 'releases', len(rels))
    cont = []
    for t in rels:
        h0 = hr(t)
        r0 = ret(s, h0, h0)                      # candle containing the release
        r1 = ret(s, h0 + 3600, h0 + 3*3600)      # next 3 hours, from the next candle's open
        if r0 is None or r1 is None: print('  missing', t); continue
        # same-hour control on all other weekdays (Mon-Fri) in the file
        cont.append((t, r0, r1))
        print('  %s  release-hour ret %+.2f%%  next-3h ret %+.2f%%  continuation sign %s' % (datetime.datetime.fromtimestamp(t, UTC).strftime('%m-%d %H:%MZ'), 100*r0, 100*r1, '+' if r0*r1 > 0 else '-'))
    # control: same clock hour, weekdays Mon-Fri that are not release days
    hh = datetime.datetime.fromtimestamp(rels[0], UTC).hour
    relhours = {hr(t) for t in rels}
    ctrl0, ctrl3 = [], []
    for t in sorted(s):
        d = datetime.datetime.fromtimestamp(t, UTC)
        if d.hour == hh and d.weekday() < 5 and t not in relhours:
            r0 = ret(s, t, t); r1 = ret(s, t+3600, t+3*3600)
            if r0 is not None and r1 is not None: ctrl0.append(r0); ctrl3.append(r1)
    rel0 = [x[1] for x in cont]; rel3 = [x[2] for x in cont]
    rms = lambda v: math.sqrt(sum(x*x for x in v)/len(v))
    print('  release-hour rms %.2f%% (n=%d) vs same hour other weekdays %.2f%% (n=%d)' % (100*rms(rel0), len(rel0), 100*rms(ctrl0), len(ctrl0)))
    print('  next-3h rms %.2f%% (release) vs %.2f%% (control)' % (100*rms(rel3), 100*rms(ctrl3)))
    # drift statistic: sign(r0)*r1 ; control: same statistic on non-release days
    dr = [math.copysign(1, a)*b for _, a, b in cont]
    cd = [math.copysign(1, a)*b for a, b in zip(ctrl0, ctrl3)]
    n = len(dr)
    m = st.mean(dr); sd = st.stdev(dr); se = sd/math.sqrt(n)
    print('  continuation statistic sign(r0)*r3: release mean %+.3f%% sd %.3f%% se %.3f%% n=%d  (control mean %+.3f%% n=%d)' % (100*m, 100*sd, 100*se, n, 100*st.mean(cd), len(cd)))
    # cost: 12 bps per fill, round trip 24 bps (config/fund.json fees.taker_bps)
    cost = 0.0024
    se_ctrl_sd = st.stdev(cd)
    print('  round-trip cost 24 bps. Releases needed for a 95%% CI half-width of 24 bps at control-day sd %.2f%%: n = %.0f ; MDE at n=%d (80%% power, 2-sided 5%%): %.2f%%' % (100*se_ctrl_sd, (1.96*se_ctrl_sd/cost)**2, n, 2.8*se_ctrl_sd/math.sqrt(n)*100))

print('\n==== robustness: windows (hours after the release candle), permutation test vs same-hour non-release weekdays ====')
import random
random.seed(311)
def stat(s, hh, t, w):
    r0 = ret(s, t, t); r1 = ret(s, t+3600, t+w*3600)
    return None if r0 is None or r1 is None else math.copysign(1, r0)*r1
for k, rels in REL.items():
    s = series(k); hh = datetime.datetime.fromtimestamp(rels[0], UTC).hour
    relh = {hr(t) for t in rels}
    for w in (1, 2, 3, 4):
        rel = [stat(s, hh, hr(t), w) for t in rels]
        ctl = [stat(s, hh, t, w) for t in sorted(s) if datetime.datetime.fromtimestamp(t, UTC).hour == hh and datetime.datetime.fromtimestamp(t, UTC).weekday() < 5 and t not in relh]
        rel = [x for x in rel if x is not None]; ctl = [x for x in ctl if x is not None]
        obs = st.mean(rel); pool = rel + ctl; cnt = 0; N = 20000
        for _ in range(N):
            smp = random.sample(pool, len(rel))
            if st.mean(smp) <= obs: cnt += 1
        print('%-14s w=%dh  release mean %+.3f%% (n=%d, neg in %d)  control mean %+.3f%% (n=%d)  permutation P(mean <= obs) = %.3f' % (k, w, 100*obs, len(rel), sum(x < 0 for x in rel), 100*st.mean(ctl), len(ctl), cnt/N))
print('\nPooled both instruments, w=3h: release stats =', end=' ')
vals = []
for k, rels in REL.items():
    s = series(k); hh = datetime.datetime.fromtimestamp(rels[0], UTC).hour
    vals += [stat(s, hh, hr(t), 3) for t in rels]
vals = [v for v in vals if v is not None]
print('n=%d mean %+.3f%% sd %.3f%% t=%.2f' % (len(vals), 100*st.mean(vals), 100*st.stdev(vals), st.mean(vals)/(st.stdev(vals)/math.sqrt(len(vals)))))
