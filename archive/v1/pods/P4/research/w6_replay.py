# WEATHER-006 leak-free replay (PM P4, 2026-12-11 16Z; read-only on data/). The Dec 10 close note (§4) said the obs feed was
# not archived per snapshot. It is: every ledger commit of the `data` branch carries cache/ext.json with the latest ~36 obs
# reports, so for each snap frame we use ONLY the ext.json of the latest data commit at or before the frame, and only reports
# timestamped <= the frame. Running hourly max H (routine METARs = the station's modal report minute, 0.1 degC, -> rounded F)
# since 00:00 LST of the event day (p4_tail_no_maker_m1.day_start). Trigger: local time >= 15:00 LST and H is the TOP integer
# of a 2F "between" bracket. Logged: the next-up leg's YES ask/bid at every triggered frame; outcome = Kalshi result.
# Usage: git -C <SP>/dh log --format="%H %s" data --since=2026-12-08 > <SP>/commits.txt
#        python3 pods/P4/research/w6_replay.py <SP>
import gzip, json, sys, glob, bisect, subprocess, collections, datetime, math
sys.path.insert(0, '.')
from types import SimpleNamespace as NS
from strategies.p4_weather.p4_tail_no_maker_m1 import P4TailNoMaker, CITY_FEED
SP = sys.argv[1]
cm = sorted((l.split()[-1], l.split()[0]) for l in open(SP + '/commits.txt')); cts = [c[0] for c in cm]
S = P4TailNoMaker.__new__(P4TailNoMaker); S.p = NS(**P4TailNoMaker.PARAMS)
settled = {k[2:]: v[0] for k, v in json.load(open('data/meta/settled.json')).items()}
WINS = {}
for line in open("pods/P4/research/settled_day.py"):
    if line.strip().startswith('"DEC'):
        k, v = line.split(":", 1); WINS[k.strip().strip('"')] = eval(v.strip().rstrip(","))
def outcome(tk):
    ev, leg = tk.rsplit('-', 1); day = ev.split('-26')[1]; city = ev.split('-')[0][6:]
    if day in WINS: return 1.0 if WINS[day].get(city) == leg else 0.0
    return settled.get(tk)
def iso(t): return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
def ts(s): return datetime.datetime.fromisoformat(s).timestamp()
extc = {}
def hourly(feats):
    rows = [(ts(f['properties']['timestamp']), f['properties']['temperature']['value']) for f in feats
            if f['properties'].get('temperature', {}).get('value') is not None]
    mins = collections.Counter(datetime.datetime.fromtimestamp(t, datetime.timezone.utc).minute for t, _ in rows)
    if not mins: return []
    mm = mins.most_common(1)[0][0]
    return [(t, round(v * 9 / 5 + 32)) for t, v in rows if datetime.datetime.fromtimestamp(t, datetime.timezone.utc).minute == mm]
log = collections.defaultdict(list)   # (event) -> [(frame, H, leg, ya, yb, out)]
for f in sorted(glob.glob('data/snaps/2026-12-*/*.json.gz')):
    d = json.load(gzip.open(f)); now = d['ts']
    i = bisect.bisect_right(cts, iso(now)) - 1
    if i < 0: continue
    h = cm[i][1]
    if h not in extc:
        extc[h] = json.loads(subprocess.run(['git', '-C', SP + '/dh', 'show', h + ':cache/ext.json'], capture_output=True, text=True).stdout or '{}')
    ext = extc[h]; evs = collections.defaultdict(list)
    for m in d['markets']:
        if m.get('series') in CITY_FEED and m.get('strike'): evs[m['event']].append(m)
    for ev, ms in evs.items():
        key, off = CITY_FEED[ms[0]['series']]; s0 = S.day_start(ev, ms[0].get('close'), off)
        if s0 is None or not (s0 + 15 * 3600 <= now < s0 + 86400): continue
        obs = ((ext.get('obs_' + key[4:]) or {}).get('data') or {}).get('features') or []
        hs = [v for t, v in hourly(obs) if s0 <= t <= now]
        if not hs: continue
        H = max(hs)
        top = [m for m in ms if m['strike']['type'] == 'between' and m['strike']['cap'] == H]
        if not top: continue
        up = [m for m in ms if (m['strike']['type'] == 'between' and m['strike']['floor'] == H + 1)
              or (m['strike']['type'] == 'greater' and m['strike']['floor'] == H)]
        if not up: continue
        u = up[0]; tk = u['id'][2:]
        log[ev[2:]].append((iso(now), H, tk.rsplit('-', 1)[1], u.get('ya'), u.get('yb'), outcome(tk)))
trig = []
for ev in sorted(log):
    rows = log[ev]; print(ev)
    for r in rows: print('   ', r)
    first = rows[0]; cheap = next((r for r in rows if r[3] is not None and r[3] <= 0.40), None)
    trig.append((ev, first, cheap))
def fee(p): return math.ceil(0.07 * 100 * p * (1 - p)) / 100
print('\ncity-days triggered', len(trig))
for lab, k in (('first trigger', 1), ('first ask<=0.40', 2)):
    xs = [(t[k][5] - t[k][3] - fee(t[k][3])) for t in trig if t[k] and t[k][3] is not None and t[k][5] is not None]
    wins = sum(1 for t in trig if t[k] and t[k][5] == 1.0)
    print(f'{lab}: n {len(xs)}  YES {wins}  mean(settle - ask - taker fee) {sum(xs) / len(xs) if xs else float("nan"):+.3f}')
