#!/usr/bin/env python3 -I
"""MAKER-810 control: the same one-frame resting-exit policy applied to EVERY two-sided mid-zone rung-frame in data/snaps,
split by a pre-declared PRE-QUOTE state (the token bid's change over the previous frame, known at decision time).
PRE-DECLARED (before any number printed):
 unit      : (market, frame i, token side in {Y,N}); eligible if 0.10 <= token bid <= 0.90, spread (ask-bid) <= 0.03,
             frames i-1, i, i+1 consecutive (each gap <= 45 min), market present in all three, series in the universe
             (commodities, any desk).  Position size C = 100 lots (fee on the 100-lot order).
 policy    : rest a sell at the token ask a0 for one frame; certain fill if the next frame's token bid >= a0;
             print fill: recorded taker prints in (ts_i, ts_i+1] buying the token at >= a0, 50% of size minus the displayed
             ask size (queue ahead), capped at 1 (a floor: the tape holds 3-25% of volume).  Unfilled -> taker exit at b1 + fee.
 baseline  : taker exit at b0 + fee now.   delta = policy - baseline, cents per contract.
 states    : S_down = bid fell >= 2c over the previous frame; S_flat = |change| < 2c; S_up = rose >= 2c.
 clusters  : (event, calendar day). 95% bootstrap over clusters (4000 draws, seed 810).  Frames in a cluster are NOT independent.
"""
import gzip, json, glob, math, collections, random, bisect
R = '/home/claude/kalshi-capital/data/'
def tfee(c, p): return math.ceil(round(0.07 * c * p * (1 - p), 6) * 100 - 1e-9) / 100.0
frames = []
for f in sorted(glob.glob(R + 'snaps/*/*.json.gz')):
    d = json.load(gzip.open(f)); frames.append((d['ts'], {m['id']: m for m in d['markets']}))
ts = [t for t, _ in frames]
seen = set(); prints = collections.defaultdict(list)
for f in sorted(glob.glob(R + 'episodes/*/steps.jsonl.gz')):
    for line in gzip.open(f, 'rt'):
        for t in json.loads(line)['trades']:
            k = (t['t'], t['ts'], t['yp'], t['n'], t['side'])
            if k in seen: continue
            seen.add(k); prints[t['t']].append((t['ts'], t['yp'], t['n'], t['side']))
for k in prints: prints[k].sort()
C = 100.0
cells = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0, 0, 0.0]))  # state-> cluster -> [dcert*,dprint*,fillc,fillp,n,anyprint]
for i in range(1, len(frames) - 1):
    if ts[i] - ts[i - 1] > 2700 or ts[i + 1] - ts[i] > 2700: continue
    day = __import__('datetime').datetime.fromtimestamp(ts[i], __import__('datetime').UTC).strftime('%m-%d')
    for mid_, m0 in frames[i][1].items():
        if m0.get('cat') != 'commodities': continue
        mp, m1 = frames[i - 1][1].get(mid_), frames[i + 1][1].get(mid_)
        if not mp or not m1: continue
        mk = mid_[2:]
        for side in ('Y', 'N'):
            kb, ka = ('yb', 'ya') if side == 'Y' else ('nb', 'na')
            b0, a0, bp, b1 = m0.get(kb), m0.get(ka), mp.get(kb), m1.get(kb)
            if None in (b0, a0, bp, b1): continue
            if not (0.10 <= b0 <= 0.90) or a0 - b0 > 0.0301: continue
            qa = (m0.get('yas') if side == 'Y' else m0.get('ybs')) or 0.0
            chg = b0 - bp
            st = 'S_down' if chg <= -0.0199 else ('S_up' if chg >= 0.0199 else 'S_flat')
            fc = 1.0 if b1 >= a0 - 1e-9 else 0.0
            vol = 0.0
            lo = bisect.bisect_right([p[0] for p in prints.get(mk, [])], ts[i]) if mk in prints else 0
            for (pts, yp, n, s) in prints.get(mk, []):
                if not (ts[i] < pts <= ts[i + 1]): continue
                if side == 'Y' and s == 'yes' and yp >= a0 - 1e-9: vol += n
                if side == 'N' and s == 'no' and (1 - yp) >= a0 - 1e-9: vol += n
            fp = max(fc, min(1.0, max(0.0, 0.5 * vol - qa) / C))
            base = C * b0 - tfee(C, b0)
            def pol(f):
                rest = (1 - f) * C
                return f * C * a0 + rest * b1 - (tfee(rest, b1) if rest > 0 else 0.0)
            ck = (m0['event'], day)
            c = cells[st][ck]; c[0] += 100 * (pol(fc) - base) / C; c[1] += 100 * (pol(fp) - base) / C; c[2] += fc; c[3] += fp; c[4] += 1; c[5] += 1.0 if vol > 0 else 0.0
            a = cells['ALL'][ck]; a[0] += 100 * (pol(fc) - base) / C; a[1] += 100 * (pol(fp) - base) / C; a[2] += fc; a[3] += fp; a[4] += 1; a[5] += 1.0 if vol > 0 else 0.0
rnd = random.Random(810)
print('state   units  clusters  anyprint>=ask(ignoring queue)  fill_cert  fill_print  delta_cert c/ct [95%]            delta_print c/ct [95%]')
for st in ('ALL', 'S_down', 'S_flat', 'S_up'):
    cl = list(cells[st].values()); n = sum(c[4] for c in cl)
    def stat(idx, cl_):
        return sum(c[idx] for c in cl_) / max(1, sum(c[4] for c in cl_))
    def boot(idx):
        v = []
        for _ in range(4000):
            s = [cl[rnd.randrange(len(cl))] for _ in cl]; v.append(stat(idx, s))
        v.sort(); return v[100], v[3900]
    lc, hc = boot(0); lp, hp = boot(1)
    print('%-7s %6d %8d   %.3f   %.3f      %.3f     %+6.2f [%+6.2f,%+6.2f]      %+6.2f [%+6.2f,%+6.2f]' % (
        st, n, len(cl), stat(5, cl), stat(2, cl), stat(3, cl), stat(0, cl), lc, hc, stat(1, cl), lp, hp))
