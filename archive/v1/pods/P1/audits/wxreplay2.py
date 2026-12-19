# P1-06 filter funnel replay, v2: the bot is built the way the engine builds it, cls(roster params).
# v1 (wxreplay.py) used the class PARAMS; the roster seats P1-06 with params {"prefixes": ["KXLOW"]} (lows only,
# the committee's split with P4's KXHIGH tail book), so v1 counted KXHIGH legs the live bot never sees.
# Usage: python3 pods/P1/audits/wxreplay2.py <bare clone of the data branch with history covering the frames>
# ext.json for a frame = the first data commit after the frame (the feeds the tick itself fetched).
import gzip, json, sys, glob, os, collections, statistics, subprocess
sys.path.insert(0, '.')
from strategies.p1_tail.p1_wx_tail_no import WeatherTailNo, _event_day

DH = sys.argv[1]
roster = json.load(open('fund/roster.json'))
bots = roster['bots'] if 'bots' in roster else roster
b = next(v for v in (bots if isinstance(bots, list) else bots.values()) if v.get('id') == 'P1-06')
S = WeatherTailNo(b.get('params')); p = S.p
print('roster params', b.get('params'), '-> prefixes', p.prefixes)
cl = [l.split() for l in subprocess.run(['git', '-C', DH, 'log', '--reverse', '--format=%H %ct'],
                                       capture_output=True, text=True).stdout.splitlines()]
t_first = int(cl[0][1])
tot = collections.Counter(); passed = collections.Counter(); gap = []; nf = 0; ext_cache = {}
for f in sorted(glob.glob('data/snaps/2026-12-*/*.json.gz')):
    d = json.load(gzip.open(f)); now = d['ts']
    after = [c for c, t in cl if int(t) > now]
    if now < t_first or not after:
        continue
    c = after[0]
    if c not in ext_cache:
        ext_cache[c] = json.loads(subprocess.run(['git', '-C', DH, 'show', f'{c}:cache/ext.json'],
                                                 capture_output=True).stdout or b'{}')
    ext = {k: {'ts': v.get('ts'), 'data': v.get('data')} for k, v in ext_cache[c].items() if v.get('data') is not None}
    ctx = type('C', (), {'ext': ext})(); st = collections.Counter(); nf += 1
    for m in d['markets']:
        ser = m.get('series') or ''
        if not ser.startswith(tuple(p.prefixes)):
            continue
        code, pre = S.city(ser)
        if code is None or not m.get('strike'):
            continue
        day0 = _event_day(m); off, region, key = S.CITY[code]; cutoff = day0 + off * 3600
        if not (cutoff - p.max_lead_h * 3600 <= now < cutoff - p.min_lead_s):
            continue
        st['in_window'] += 1
        if key is None:
            st['no_feed_city'] += 1; continue
        if m.get('ya') is None or m.get('yb') is None:
            st['one_sided'] += 1; continue
        L = m['nb'] if m.get('nb') is not None else round(1 - m['ya'], 4)   # snaps drop nbs: no improve-a-tick
        y = 1 - L
        if not (p.lo <= y <= p.hi):
            st['out_band'] += 1; continue
        e = S.forecast_extreme(ctx, key, day0, off, pre == 'KXHIGH')
        if e is None:
            st['in_band_no_fc'] += 1; continue
        mu = e + p.bias_f if pre == 'KXHIGH' else e - p.bias_f
        py = S.model_yes(m['strike'], mu, max(p.sigma_min, p.sigma_f))
        if py is None or py > m['yb'] - p.cal_gap:
            st['in_band_gate_fail'] += 1
            if py is not None:
                gap.append(m['yb'] - py)
            continue
        st['PASS'] += 1; passed[m['id'][2:]] += 1
    tot.update(st)
    print(f[-16:-8], dict(st))
print('frames', nf, 'TOTAL', dict(tot)); print('PASSED legs', dict(passed))
if gap:
    print('in-band gate fails, yb - model: n %d median %.3f max %.3f share <= 0: %.2f' % (
        len(gap), statistics.median(gap), max(gap), sum(x <= 0 for x in gap) / len(gap)))
