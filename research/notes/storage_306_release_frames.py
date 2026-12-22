"""STORAGE-306 / STORAGE-305 scorer for one EIA gas-storage release: lists exactly which recorded frames score it and computes the STORAGE-305 K2 inputs.
Read-only (python3 -I from the repo root).  Usage: python3 -I research/notes/storage_306_release_frames.py 2026-12-23T17:00:00Z [--dry]
Rules (copied from STORAGE-305, nothing tuned): eligible PRE frame = newest frame with ts <= release - 15 min; eligible POST frames = frames with ts in [release+30, release+60] min;
a ladder reading needs >= 4 two-sided rungs, spread <= 4c, bracketing 0.5 (median = linear crossing of mids, monotone-fixed); event = the KXNATGASD event closing the same UTC day
as the release if it has >= 3 h left at the frame, else the next listed D event; perp = KXHHGASFUTURE ref/cs, must be `open` at PRE and POST.
Frames whose ts lies within [release-15, release+30) min are printed and EXCLUDED (the recorder stamps a frame at tick start and fetches quotes over the next 91-121 s; LESSONS).
Weather control: dR over [PRE, POST] from storage_306_nws_hdd_series.json (re-run storage_306_extract_nws.py after the release to refresh it), same definition as storage_306_nws_leadlag.py.
--dry only labels the output as a mechanics check on a non-release time."""
import json, gzip, glob, re, math, sys, datetime as dt, collections
UTC = dt.timezone.utc
rel = dt.datetime.fromisoformat(sys.argv[1].replace('Z', '+00:00')).timestamp()
dry = '--dry' in sys.argv
def med4(ms):
    pts = []
    for m in ms:
        if not (m.get('yb') and m.get('ya') and m['ya'] < 1) or m['ya'] - m['yb'] > 0.04: continue
        pts.append((float(re.search(r'-T?([0-9.]+)$', m['id']).group(1)), (m['yb'] + m['ya']) / 2))
    pts.sort()
    for i in range(1, len(pts)):
        if pts[i][1] > pts[i-1][1]: pts[i] = (pts[i][0], pts[i-1][1])
    if len(pts) < 4: return None, len(pts)
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 >= p1 and p0 > p1: return k0 + (k1 - k0) * (p0 - 0.5) / (p0 - p1), len(pts)
    return None, len(pts)
fr = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt'))
    if not (rel - 5400 <= d['ts'] <= rel + 10800): continue
    evs = collections.defaultdict(list)
    for m in d['markets']:
        if m['series'] == 'KXNATGASD': evs[m['event']].append(m)
    chosen = None
    for e in sorted(evs):
        cl = evs[e][0].get('close')
        if cl and cl - d['ts'] >= 3 * 3600 and cl >= rel: chosen = e; break
    med, n = (med4(evs[chosen]) if chosen else (None, 0))
    p = d['perps'].get('P:KXHHGASFUTURE') or {}
    fr.append({'t': d['ts'], 'ev': chosen, 'med': med, 'n': n, 'perp': (p['ref'] / p['cs']) if p.get('ref') and p.get('cs') else None, 'open': bool(p.get('open'))})
print(('DRY RUN (not a release) ' if dry else '') + 'release', dt.datetime.fromtimestamp(rel, UTC).strftime('%Y-%m-%d %H:%MZ'), ' frames in [-90, +180] min:', len(fr))
for r in fr:
    m = (r['t'] - rel) / 60
    tag = 'PRE-eligible?' if m <= -15 else ('EXCLUDED (print window)' if m < 30 else ('POST-eligible' if m <= 60 else 'late'))
    print('  %s  %+6.1f min  %-9s event %-24s rungs<=4c %2d  median %s  perp %s open=%s' % (dt.datetime.fromtimestamp(r['t'], UTC).strftime('%m-%d %H:%M:%S'), m, tag, r['ev'], r['n'], None if r['med'] is None else round(r['med'], 4), None if r['perp'] is None else round(r['perp'], 4), r['open']))
pre = [r for r in fr if (r['t'] - rel) / 60 <= -15]
post = [r for r in fr if 30 <= (r['t'] - rel) / 60 <= 60]
if not pre or not post: print('K1 reading: no eligible PRE/POST frame pair'); sys.exit()
p0 = pre[-1]
print('PRE frame', dt.datetime.fromtimestamp(p0['t'], UTC).strftime('%H:%M:%S'), 'eligible' if (p0['med'] and p0['open'] and p0['perp']) else 'NOT eligible (median/perp missing)')
for q in post:
    ok = all([p0['med'], q['med'], p0['perp'], q['perp'], p0['open'], q['open'], p0['ev'] == q['ev']])
    if not ok: print('  POST', dt.datetime.fromtimestamp(q['t'], UTC).strftime('%H:%M:%S'), 'NOT eligible'); continue
    dm, dp = q['med'] - p0['med'], q['perp'] - p0['perp']
    print('  POST %s  d(ladder median) %+.4f  d(perp ref) %+.4f  %s' % (dt.datetime.fromtimestamp(q['t'], UTC).strftime('%H:%M:%S'), dm, dp, ('ratio %.2f (STORAGE-305 K2 counts it only if |d perp| >= 0.01)' % (dm / dp) if abs(dp) >= 0.01 else '|d perp| < 1c: not counted')))
# weather control over [PRE, POST]
ups = json.load(open('research/notes/storage_306_nws_hdd_series.json'))
def Pz(s): return dt.datetime.fromisoformat(s).astimezone(UTC).timestamp()
byc = collections.defaultdict(list)
for u in ups: byc[u['city']].append((Pz(u['generatedAt']), u['hdd']))
def newest(c, t):
    v = sorted([x for x in byc[c] if x[0] <= t], key=lambda x: x[0]); return v[-1] if v else None
t_b = post[-1]['t']; t_a = p0['t']
days = [(dt.datetime.fromtimestamp(t_b, UTC).date() + dt.timedelta(days=k)).isoformat() for k in (1, 2, 3, 4)]
tot = 0; n = 0
for c in ('nws_nyc', 'nws_chi'):
    a, b = newest(c, t_a), newest(c, t_b)
    if not a or not b: tot = None; break
    for d in days:
        if d in a[1] and d in b[1]: tot += b[1][d] - a[1][d]; n += 1
print('weather control dR over [PRE, last POST]:', None if tot is None else '%+.2f HDD over %d city-days (typical 6-h sd 0.79 HDD, n=3 blocks; flag the release as weather-confounded if |dR| > 2.0)' % (tot, n), '(extract last updated through', dt.datetime.fromtimestamp(max(x[0] for c in byc for x in byc[c]), UTC).strftime('%m-%d %H:%MZ') + ')')
