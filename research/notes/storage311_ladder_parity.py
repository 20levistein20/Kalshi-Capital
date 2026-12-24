"""STORAGE-311 step 1: parity / monotonicity / shape census of the recorded EIA release ladders.
Read-only on data/snaps. Usage: python3 -I storage311_ladder_parity.py <repo>
Prints: per event, frames, rungs; crossed-adjacent-threshold counts (riskless arb test), normal fit per frame."""
import sys, json, gzip, glob, math, datetime, re, collections
repo = sys.argv[1]
sys.path.insert(0, repo)
from engine.fees import kalshi_fee
UTC = datetime.UTC
fs = sorted(glob.glob(repo + '/data/snaps/*/*.json.gz'))
SER = ('KXEIACRUDEW', 'KXSPRLVL', 'KXEIAGASINVM')
ev = collections.defaultdict(list)   # event -> [(ts, [markets])]
for f in fs:
    d = json.load(gzip.open(f))
    by = collections.defaultdict(list)
    for m in d['markets']:
        if m.get('series') in SER and m.get('strike'):
            by[m['event']].append(m)
    for e, ms in by.items():
        ev[e].append((d['ts'], ms))
print('files', len(fs))
def Phi(x): return 0.5*(1+math.erf(x/math.sqrt(2)))
def fit(points):
    """points [(K, p)] -> (mu, sd) least squares on a grid"""
    best = None
    for mu10 in range(3800, 4400, 1):
        mu = mu10/10.0
        for sd10 in range(5, 120, 1):
            sd = sd10/10.0
            err = sum((Phi((mu-K)/sd)-p)**2 for K, p in points)
            if best is None or err < best[0]:
                best = (err, mu, sd)
    return best
tot = collections.Counter()
for e in sorted(ev):
    frames = ev[e]
    ncross = 0; nframes_cross = 0; best_net = []
    for ts, ms in frames:
        ms = sorted(ms, key=lambda m: m['strike']['floor'])
        crossed_here = False
        for i in range(len(ms)):
            for j in range(i+1, len(ms)):
                lo, hi = ms[i], ms[j]   # P(>lo) >= P(>hi): buy YES lo at ask, sell YES hi at bid
                if lo.get('ya') is None or hi.get('yb') is None: continue
                gross = hi['yb'] - lo['ya']
                if gross > 0:
                    # sell YES hi at bid == buy NO hi at 1-bid
                    fee = kalshi_fee(lo['ya'], 100)/100 + kalshi_fee(hi['yb'], 100)/100
                    size = min(lo.get('yas') or 0, hi.get('ybs') or 0)
                    ncross += 1; crossed_here = True
                    best_net.append((gross - fee, gross, size, lo['id'], hi['id'], ts))
        nframes_cross += crossed_here
    print('\nEVENT', e, 'frames', len(frames), 'rungs/frame max', max(len(m) for _, m in frames),
          'crossed pairs', ncross, 'frames with a crossed pair', nframes_cross)
    for x in sorted(best_net, reverse=True)[:5]:
        print('   crossed', [round(x[0], 4), round(x[1], 4), x[2]], x[3], x[4], datetime.datetime.fromtimestamp(x[5], UTC).strftime('%m-%d %H:%MZ'))
    tot['pairs'] += ncross; tot['frames'] += len(frames)
    # shape census: normal fit on rung mids with spread <= 6c, 3+ rungs
    out = []
    for ts, ms in frames:
        pts = [(m['strike']['floor'], (m['yb']+m['ya'])/2) for m in ms if m.get('yb') is not None and m.get('ya') is not None and m['ya']-m['yb'] <= 0.06 and 0.03 < (m['yb']+m['ya'])/2 < 0.97]
        if len(pts) >= 3:
            err, mu, sd = fit(pts)
            out.append((ts, len(pts), mu, sd, math.sqrt(err/len(pts))))
    print('   normal fits (rungs spread<=6c, 3+ rungs inside .03-.97):', len(out))
    for r in out[::max(1, len(out)//8)] + ([out[-1]] if out else []):
        print('     ', datetime.datetime.fromtimestamp(r[0], UTC).strftime('%m-%d %H:%MZ'), 'n', r[1], 'mu %.2f sd %.2f rms %.3f' % r[2:])
print('\nTOTAL crossed pairs', tot['pairs'], 'over frames', tot['frames'])
