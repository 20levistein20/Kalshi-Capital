# Does the NWS normal carry information beyond the ladder mid? (PM P4, 2026-12-11; read-only on data/)
# For every snap frame before each KXHIGH day starts (Dec 9 and Dec 10 events, winners from settled_day.WINS),
# score the two-sided mid and the NWS-normal bucket prob N(fc + bias, sigma) (the P4-08 / P4-06 model, fc = the
# bot's own fc_max on the cache/ext.json of the latest data commit at or before the frame) against the outcome.
# Also: the last pre-day fc vs the winning bucket (the sigma_f / bias_f evidence for the pre-registered W51 test).
# Usage: python3 pods/P4/research/nws_vs_market_cal.py <scratch dir with dh/ (bare clone of data) and commits.txt>
import gzip, json, sys, glob, bisect, subprocess, collections, math, importlib.util
sys.path.insert(0, '.')
from types import SimpleNamespace as NS
from strategies.p4_weather.p4_tail_no_maker_m1 import P4TailNoMaker, CITY_FEED, fc_max, span
from engine.sdk import norm_cdf
WINS = {}
for line in open("pods/P4/research/settled_day.py"):          # reuse the winner table without running the script
    if line.strip().startswith('"DEC'):
        k, v = line.split(":", 1); WINS[k.strip().strip('"')] = eval(v.strip().rstrip(","))
SP = sys.argv[1]
cm = sorted((l.split()[-1], l.split()[0]) for l in open(SP + '/commits.txt')); cts = [c[0] for c in cm]
S = P4TailNoMaker.__new__(P4TailNoMaker)
SIG = (1.5, 2.0, 3.0)
BIAS = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0   # argv[2]: bias_f added to fc (IN-SAMPLE if fitted here)
def pm(lo, hi, fc, s):
    a = 0.0 if lo is None else norm_cdf((lo - 0.5 - fc) / s)
    b = 1.0 if hi is None else norm_cdf((hi + 0.5 - fc) / s)
    return min(max(b - a, 0.005), 0.995)
agg = collections.defaultdict(lambda: collections.defaultdict(float))   # (lead bucket) -> sums
cd = collections.defaultdict(lambda: collections.defaultdict(float))    # city-day -> sums
lastfc = {}; extc = {}
for f in sorted(glob.glob('data/snaps/2026-12-*/*.json.gz')):
    d = json.load(gzip.open(f)); now = d['ts']
    iso = __import__('datetime').datetime.fromtimestamp(now, __import__('datetime').timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    i = bisect.bisect_right(cts, iso) - 1
    if i < 0: continue
    h = cm[i][1]
    if h not in extc:
        extc[h] = json.loads(subprocess.run(['git', '-C', SP + '/dh', 'show', h + ':cache/ext.json'], capture_output=True, text=True).stdout or '{}')
    ext = extc[h]
    for m in d['markets']:
        ser, ev = m.get('series'), m.get('event') or ''
        day = ev.rsplit('-', 1)[-1][2:]
        if ser not in CITY_FEED or day not in WINS or not m.get('strike'): continue
        city = ser[6:]; win = WINS[day].get(city)
        key, off = CITY_FEED[ser]; s0 = S.day_start(ev, m.get('close'), off)
        if s0 is None or now >= s0 or m.get('ya') is None or m.get('yb') is None: continue
        r = span(NS(strike=m['strike']))
        fc = fc_max((ext.get(key) or {}).get('data'), s0)
        if r is None or fc is None: continue
        fc += BIAS
        lastfc[(city, day)] = (now, fc)
        y = 1.0 if m['id'].endswith('-' + win) else 0.0
        mid = (m['ya'] + m['yb']) / 2
        lead = (s0 - now) / 3600; lb = '0-12h' if lead < 12 else '12-24h' if lead < 24 else '24h+'
        for a in (agg[lb], agg['ALL'], cd[(city, day)]):
            a['n'] += 1; a['mid'] += (mid - y) ** 2
            for s in SIG:
                p = pm(*r, fc, s); a[f'n{s}'] += (p - y) ** 2
            p3 = pm(*r, fc, 3.0)                      # does model - mid predict outcome - mid?
            a['xy'] += (p3 - mid) * (y - mid); a['xx'] += (p3 - mid) ** 2
print('Brier per bucket-frame (lower is better); slope = OLS of (y - mid) on (N3 - mid) through 0')
hdr = f"{'':16s} {'frames':>6s} {'mid':>7s} " + ' '.join(f'{"N"+str(s):>7s}' for s in SIG) + f" {'slope':>6s}"
print(hdr)
def row(name, a):
    print(f"{name:16s} {a['n']:6.0f} {a['mid']/a['n']:7.4f} " + ' '.join(f"{a[f'n{s}']/a['n']:7.4f}" for s in SIG)
          + f" {a['xy']/a['xx'] if a['xx'] else float('nan'):6.2f}")
for k in ('24h+', '12-24h', '0-12h', 'ALL'):
    if agg[k]['n']: row(k, agg[k])
print()
for k in sorted(cd): row(f'{k[0]} {k[1]}', cd[k])
print('\nLast pre-day NWS fc_max vs the winning bucket (err = fc - nearest edge of the winner; 0 if inside)')
errs = []
for (city, day), (t, fc) in sorted(lastfc.items()):
    w = WINS[day][city]; kind, v = w[0], float(w[1:])
    if kind == 'T':   # tail winners (both Dec 10 tails were the upper '>X'): report fc vs the threshold, not in the rms
        print(f'{city:5s} {day} fc {fc:5.1f}  winner {w} (upper tail, >{v:.0f}F)'); continue
    lo, hi = math.ceil(v - 0.5), math.floor(v + 0.5)
    e = 0.0 if lo <= fc <= hi else (fc - hi if fc > hi else fc - lo)
    errs.append((fc - v, e)); print(f'{city:5s} {day} fc {fc:5.1f}  winner {w} ({lo}-{hi})  fc - centre {fc - v:+5.1f}')
if errs:
    c = [x[0] for x in errs]; n = len(c)
    print(f'n {n}  mean(fc - centre) {sum(c)/n:+.2f}F  rms {math.sqrt(sum(x*x for x in c)/n):.2f}F  (a 2F bucket adds ~0.6F uniform spread)')
