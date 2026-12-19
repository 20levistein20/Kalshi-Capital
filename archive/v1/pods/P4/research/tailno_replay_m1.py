# m1 variant: the observation day from the event ticker (p4_tail_no_maker_m1.day_start). Same usage.
# P4-06 filter funnel replay: every snap frame in data/snaps + the cache/ext.json of the latest data commit at or before it.
# Runs the bot's own obs_day_start, fc_max and quote_for (maker fee taken as 0: KXHIGH charges none).
# Usage: python3 pods/P4/research/tailno_replay.py <scratch dir holding dh/ (bare clone of data) and commits.txt>
import gzip, json, sys, glob, bisect, subprocess, collections, statistics, math
from types import SimpleNamespace as NS
sys.path.insert(0, '.')
from strategies.p4_weather.p4_tail_no_maker_m1 import P4TailNoMaker, CITY_FEED, fc_max, span
from engine.sdk import norm_cdf
SP = sys.argv[1]
cm = sorted((l.split()[-1], l.split()[0]) for l in open(SP + '/commits.txt'))
cts = [c[0] for c in cm]
S = P4TailNoMaker.__new__(P4TailNoMaker); S.p = NS(**{**P4TailNoMaker.PARAMS, **json.loads(sys.argv[2] if len(sys.argv) > 2 else "{}")}); p = S.p  # argv[2]: JSON param overrides
ctx = NS(cost_per=lambda mid, px, maker=False: 0.0)
tot = collections.Counter(); passed = collections.Counter(); gaps = []; extc = {}
for f in sorted(glob.glob('data/snaps/2026-12-*/*.json.gz')):
    d = json.load(gzip.open(f)); now = d['ts']
    iso = __import__('datetime').datetime.fromtimestamp(now, __import__("datetime").timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    i = bisect.bisect_right(cts, iso) - 1
    if i < 0: continue
    h = cm[i][1]
    if h not in extc:
        extc[h] = json.loads(subprocess.run(['git', '-C', SP + '/dh', 'show', h + ':cache/ext.json'], capture_output=True, text=True).stdout or '{}')
    ext = extc[h]; st = collections.Counter()
    for m in d['markets']:
        if m.get('series') not in CITY_FEED or not m.get('strike'): continue
        key, off = CITY_FEED[m['series']]; s0 = S.day_start(m.get('event'), m.get('close'), off)
        if s0 is None or now >= s0: continue
        st['in_window'] += 1
        mo = NS(**{k: m.get(k) for k in ('id', 'ya', 'yb', 'nb', 'nbs', 'na', 'strike')})
        ya, r = mo.ya, span(mo)
        if ya is None or r is None: st['one_sided'] += 1; continue
        if not (p.lo <= ya <= p.hi): st['out_band'] += 1; continue
        fc = fc_max((ext.get(key) or {}).get('data'), s0)
        if fc is None: st['in_band_no_fc'] += 1; continue
        fc += p.bias_f; lo, hi = r
        gap = max(0.0, (lo - fc) if lo is not None else 0.0, (fc - hi) if hi is not None else 0.0)
        if gap <= p.veto_f: st['in_band_veto_f'] += 1; continue
        a = 0.0 if lo is None else norm_cdf((lo - 0.5 - fc) / p.sigma_f)
        b = 1.0 if hi is None else norm_cdf((hi + 0.5 - fc) / p.sigma_f)
        if b - a > ya - p.nws_margin: st['in_band_nws_margin'] += 1; gaps.append(b - a - ya); continue
        q = S.quote_for(ctx, mo, fc)
        if q is None: st['in_band_edge_fail'] += 1; continue
        st['PASS'] += 1; passed[m['id'][2:]] += 1
    tot.update(st)
    print(f[-20:-8], dict(st))
print('TOTAL', dict(tot)); print('PASSED legs', dict(passed))
if gaps:
    print('nws_margin fails, model P(YES) - YES ask: n %d median %+.3f min %+.3f share>=0 %.2f' % (len(gaps), statistics.median(gaps), min(gaps), sum(g >= 0 for g in gaps) / len(gaps)))
