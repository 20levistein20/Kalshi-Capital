#!/usr/bin/env python3
"""agentA: independent holdout verification of the KXCOPPERD ladder PIT width (24 h std z ~1.34-1.52).
Fresh re-implementation; read-only; reads data only via engine.panel. Run: python3 <this> from repo root."""
import sys, math, bisect, collections, datetime, calendar
sys.path.insert(0, '/home/claude/kalshi-capital')
import numpy as np
from scipy import stats as sps
from scipy.optimize import least_squares
from scipy.special import ndtr
from engine import panel

DATA = '/home/claude/kalshi-capital/data'
SHIFT = 0.005
SD_LO, SD_HI = 5e-4, 0.2
MAXGAP = 5400.0
SPLIT = calendar.timegm((2026, 10, 15, 0, 0, 0))
HORIZONS = (2, 4, 8, 24)
Z = 1.645
WD = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

def utc(t, fmt='%Y-%m-%d %H:%MZ'):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime(fmt)

# ---------------- fit
def fit(Ks, ms, starts=(0.001, 0.003, 0.01, 0.03)):
    Ks = np.asarray(Ks, float); ms = np.asarray(ms, float)
    o = np.argsort(Ks); Ks = Ks[o]; ms = ms[o]
    L0 = float(Ks[np.argmin(abs(ms - 0.5))])
    lo = [Ks.min() * 0.8, SD_LO]; hi = [Ks.max() * 1.2, SD_HI]
    def res(x):
        return ndtr(np.log(max(x[0], 1e-9) / Ks) / max(x[1], 1e-6)) - ms
    best = None
    for s0 in starts:
        r = least_squares(res, [L0, s0], bounds=(lo, hi))
        c = float(np.sum(r.fun ** 2))
        if best is None or c < best[0] - 1e-15:
            best = (c, r.x)
    L, sd = float(best[1][0]), float(best[1][1])
    atb = (abs(L - lo[0]) <= 1e-6 * lo[0] or abs(L - hi[0]) <= 1e-6 * hi[0]
           or abs(sd - SD_LO) <= 1e-6 * SD_LO or abs(sd - SD_HI) <= 1e-6 * SD_HI)
    return L, sd, atb

def two_sided(m):
    return m.get('yb') is not None and m.get('ya') is not None and m['ya'] >= m['yb']

def ref_filter(m):  # the reference's extra filter (spread<=10c, mid in [.02,.98])
    return two_sided(m) and (m['ya'] - m['yb']) <= 0.10 + 1e-12 and 0.02 <= (m['ya'] + m['yb']) / 2 <= 0.98

# ---------------- data
hm = panel.history_markets(DATA)
pr = panel.prints(DATA)
ev = {}
for mid, rec in hm.items():
    m = rec['m']
    if m.get('series') != 'KXCOPPERD':
        continue
    e = ev.setdefault(m['event'], dict(close=float(m['close']), K={}))
    st = m.get('strike') or {}
    if st.get('type') == 'greater' and st.get('floor') is not None:
        e['K'][mid] = float(st['floor'])
for eid, e in ev.items():
    p = pr.get(eid)
    e['print'] = float(p['v']) if p and p.get('v') is not None else None
frames = collections.defaultdict(list)
first = last = None; nfr = 0
for f in panel.history_frames(DATA):
    nfr += 1
    first = f['ts'] if first is None else first; last = f['ts']
    per = {}
    for m in f['markets']:
        if m.get('series') == 'KXCOPPERD':
            per.setdefault(m['event'], {})[m['id']] = m
    for eid, d in per.items():
        frames[eid].append((float(f['ts']), d))
for eid in frames:
    frames[eid].sort(key=lambda x: x[0])

out = []
out.append(f'# data: KXCOPPERD events {len(ev)}, with print {sum(1 for e in ev.values() if e["print"] is not None)}, '
           f'with >=1 history frame {sum(1 for k in ev if k in frames)}; history frames {nfr} ({utc(first)} .. {utc(last)}); '
           f'split {utc(SPLIT)}')
out.append(f'# closes: first {utc(min(e["close"] for e in ev.values()))} last {utc(max(e["close"] for e in ev.values()))}; '
           f'time-of-day UTC of closes: {dict(collections.Counter(utc(e["close"],"%H:%M") for e in ev.values()))}')

def score(variant):
    """variant 'two' (task spec: all two-sided rungs) or 'ref' (reference filter). returns dict h -> list of records"""
    keep = two_sided if variant == 'two' else ref_filter
    R = {h: [] for h in HORIZONS}
    for eid, e in sorted(ev.items(), key=lambda kv: kv[1]['close']):
        fl = frames.get(eid)
        for h in HORIZONS:
            rec = dict(eid=eid, close=e['close'], h=h, status=None)
            if not fl or e['print'] is None:
                rec['status'] = 'noframes' if not fl else 'noprint'; R[h].append(rec); continue
            tgt = e['close'] - 3600.0 * h
            ts = [t for t, _ in fl]
            i = bisect.bisect_right(ts, tgt) - 1
            if i < 0: rec['status'] = 'nofr'; R[h].append(rec); continue
            if tgt - ts[i] > MAXGAP: rec['status'] = 'gap'; R[h].append(rec); continue
            assert ts[i] <= tgt
            d = fl[i][1]
            rg = sorted([(e['K'][mid], (m['yb'] + m['ya']) / 2) for mid, m in d.items() if mid in e['K'] and keep(m)])
            rec['nr'] = len(rg); rec['fts'] = ts[i]
            if len(rg) < 5: rec['status'] = 'lt5'; R[h].append(rec); continue
            L, sd, atb = fit([k + SHIFT for k, _ in rg], [mm for _, mm in rg])
            rec.update(L=L, sd=sd)
            if atb: rec['status'] = 'bound'; R[h].append(rec); continue
            rec['z'] = (math.log(e['print']) - math.log(L)) / sd
            rec['status'] = 'ok'; rec['print'] = e['print']
            R[h].append(rec)
    return R

def stats(zs):
    n = len(zs)
    if n < 2: return None
    z = np.array(zs); sd = float(np.std(z, ddof=1)); m = float(z.mean())
    lo = sd * math.sqrt((n - 1) / sps.chi2.ppf(0.975, n - 1)); hi = sd * math.sqrt((n - 1) / sps.chi2.ppf(0.025, n - 1))
    t = m / (sd / math.sqrt(n))
    tail = int(np.sum(abs(z) > Z)); neg = int(np.sum(z < 0))
    # Clopper-Pearson for neg share and tail share
    def cp(k):
        a = sps.beta.ppf(0.025, k, n - k + 1) if k > 0 else 0.0
        b = sps.beta.ppf(0.975, k + 1, n - k) if k < n else 1.0
        return a, b
    return dict(n=n, mean=m, t=t, sd=sd, lo=lo, hi=hi, rms=float(np.sqrt(np.mean(z ** 2))), tail=tail / n, tailk=tail, tailci=cp(tail),
                neg=neg / n, negk=neg, negci=cp(neg))

def grp(r):
    return 'HOLDOUT' if r['close'] < SPLIT else 'ORIGINAL'

def report(variant, R):
    out.append(f'\n## VARIANT {variant}: ' + ('all two-sided rungs (task spec), >=5 rungs' if variant == 'two' else 'reference filter (two-sided, spread<=10c, mid in [.02,.98]), >=5 rungs'))
    out.append('| h | group | events w/ frame | usable fit | at bound (excl.) | <5 rungs | no frame/gap | mean z | t | std z [95% chi2] | RMS z | share abs z>1.645 [CP95] | share z<0 [CP95] |')
    out.append('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    for h in HORIZONS:
        for g in ('HOLDOUT', 'ORIGINAL', 'ALL'):
            rs = [r for r in R[h] if (g == 'ALL' or grp(r) == g)]
            wf = [r for r in rs if r['status'] not in ('noframes', 'nofr', 'noprint')]
            ok = [r for r in wf if r['status'] == 'ok']
            nb = sum(1 for r in wf if r['status'] == 'bound'); nl = sum(1 for r in wf if r['status'] == 'lt5'); ng = sum(1 for r in wf if r['status'] == 'gap')
            nn = len(rs) - len(wf)
            s = stats([r['z'] for r in ok])
            fb = f'{nb}/{nb+len(ok)}'
            if s:
                out.append(f"| {h} | {g} | {len(wf)} | {len(ok)} | {fb} ({nb/max(1,nb+len(ok)):.1%}) | {nl} | {nn}+{ng} | {s['mean']:+.2f} | {s['t']:+.2f} | {s['sd']:.2f} [{s['lo']:.2f}, {s['hi']:.2f}] | {s['rms']:.2f} | {s['tail']:.3f} ({s['tailk']}/{s['n']}) [{s['tailci'][0]:.2f},{s['tailci'][1]:.2f}] | {s['neg']:.2f} ({s['negk']}/{s['n']}) [{s['negci'][0]:.2f},{s['negci'][1]:.2f}] |")
            else:
                out.append(f'| {h} | {g} | {len(wf)} | {len(ok)} | {fb} | {nl} | {nn}+{ng} | - | - | - | - | - | - |')

def weekday(R, variant):
    out.append(f'\n### Weekday split of std z at 24 h, variant {variant} (EXPLORATORY: 4 weekday cells, + ALL; 4 splits looked at, no pre-registration, no multiplicity correction)')
    out.append('| weekday of close | group | n | mean z | std z [95% chi2] | RMS z | share abs z>1.645 |')
    out.append('|---|---|---|---|---|---|---|')
    ok = [r for r in R[24] if r['status'] == 'ok']
    for g in ('ALL', 'HOLDOUT', 'ORIGINAL'):
        for wd in range(7):
            zs = [r['z'] for r in ok if datetime.datetime.fromtimestamp(r['close'], datetime.timezone.utc).weekday() == wd and (g == 'ALL' or grp(r) == g)]
            if not zs: continue
            s = stats(zs)
            if s: out.append(f"| {WD[wd]} | {g} | {s['n']} | {s['mean']:+.2f} | {s['sd']:.2f} [{s['lo']:.2f}, {s['hi']:.2f}] | {s['rms']:.2f} | {s['tail']:.2f} |")
            else: out.append(f'| {WD[wd]} | {g} | {len(zs)} | {zs[0]:+.2f} | - | - | - |')
    # test: Monday vs rest, Levene / F
    mon = [r['z'] for r in ok if datetime.datetime.fromtimestamp(r['close'], datetime.timezone.utc).weekday() == 0]
    rest = [r['z'] for r in ok if datetime.datetime.fromtimestamp(r['close'], datetime.timezone.utc).weekday() != 0]
    if len(mon) > 2 and len(rest) > 2:
        lv = sps.levene(mon, rest, center='median')
        out.append(f"\nMon vs Tue-Thu (ALL, 1 extra split): std {np.std(mon,ddof=1):.2f} (n={len(mon)}) vs {np.std(rest,ddof=1):.2f} (n={len(rest)}); Levene(median) p={lv.pvalue:.3f}")
    byw = [[r['z'] for r in ok if datetime.datetime.fromtimestamp(r['close'], datetime.timezone.utc).weekday() == wd] for wd in range(7)]
    byw = [x for x in byw if len(x) > 2]
    lv = sps.levene(*byw, center='median')
    out.append(f"Levene(median) equal spread across the {len(byw)} weekdays (ALL): p={lv.pvalue:.3f}")

def top10(R, variant):
    out.append(f'\n### Top 10 |z| at 24 h, variant {variant}')
    out.append('| event | close | wd | group | print | fitted centre L | sd | rungs used | z |')
    out.append('|---|---|---|---|---|---|---|---|---|')
    ok = sorted([r for r in R[24] if r['status'] == 'ok'], key=lambda r: -abs(r['z']))[:10]
    for r in ok:
        out.append(f"| {r['eid']} | {utc(r['close'])} | {WD[datetime.datetime.fromtimestamp(r['close'], datetime.timezone.utc).weekday()]} | {grp(r)} | {r['print']:.2f} | {r['L']:.4f} | {r['sd']:.4f} | {r['nr']} | {r['z']:+.2f} |")

RV = {}
for v in ('ref', 'two'):
    RV[v] = score(v)
    report(v, RV[v]); weekday(RV[v], v); top10(RV[v], v)

# robustness: std z without top-2 |z|, 24h
for v in ('ref', 'two'):
    ok = [r for r in RV[v][24] if r['status'] == 'ok']
    for g in ('HOLDOUT', 'ORIGINAL', 'ALL'):
        zs = sorted([r['z'] for r in ok if g == 'ALL' or grp(r) == g], key=abs)
        out.append(f'\n[robust {v} {g}] 24h std z all {np.std(zs,ddof=1):.2f}; drop top-1 |z| {np.std(zs[:-1],ddof=1):.2f}; drop top-2 {np.std(zs[:-2],ddof=1):.2f}; MAD-based sd {1.4826*np.median(abs(np.array(zs)-np.median(zs))):.2f}')
# group difference test in std (24h): F test and Levene
for v in ('ref', 'two'):
    ok = [r for r in RV[v][24] if r['status'] == 'ok']
    a = [r['z'] for r in ok if grp(r) == 'HOLDOUT']; b = [r['z'] for r in ok if grp(r) == 'ORIGINAL']
    F = np.var(a, ddof=1) / np.var(b, ddof=1)
    p = 2 * min(sps.f.cdf(F, len(a) - 1, len(b) - 1), sps.f.sf(F, len(a) - 1, len(b) - 1))
    lv = sps.levene(a, b, center='median')
    out.append(f'[{v}] 24h HOLDOUT vs ORIGINAL variance ratio {F:.2f}, F-test p={p:.3f}, Levene p={lv.pvalue:.3f}')

# ---------------- extras (descriptive diagnostics, added after seeing the main table; not part of the asked tables)
out.append('\n## EXTRAS (post hoc, descriptive)')
v = 'two'
miss = [r for r in RV[v][24] if r['status'] != 'ok']
out.append('24 h non-usable events (variant two): ' + '; '.join(f"{r['eid']} {utc(r['close'])} status={r['status']}" for r in miss))
ok24 = [r for r in RV[v][24] if r['status'] == 'ok']
for g in ('HOLDOUT', 'ORIGINAL'):
    thu = sorted([r for r in ok24 if grp(r) == g and datetime.datetime.fromtimestamp(r['close'], datetime.timezone.utc).weekday() == 3], key=lambda r: -abs(r['z']))
    out.append(f'{g} Thursday z (24h): ' + ', '.join(f"{r['z']:+.2f}" for r in thu))
nonthu = [r['z'] for r in ok24 if datetime.datetime.fromtimestamp(r['close'], datetime.timezone.utc).weekday() != 3]
thu_all = [r['z'] for r in ok24 if datetime.datetime.fromtimestamp(r['close'], datetime.timezone.utc).weekday() == 3]
out.append(f'24h std z Mon-Wed only n={len(nonthu)}: {np.std(nonthu,ddof=1):.2f}; Thu only n={len(thu_all)}: {np.std(thu_all,ddof=1):.2f}; Levene(median) Thu vs Mon-Wed p={sps.levene(thu_all, nonthu, center="median").pvalue:.3f}')
zs = sorted([r['z'] for r in ok24], key=abs)
for k in (0, 1, 2, 3):
    zz = zs[:len(zs)-k] if k else zs
    out.append(f'24h ALL std z after dropping {k} largest |z|: {np.std(zz,ddof=1):.2f} (n={len(zz)})')
# placebo detail: 4 h holdout largest |z|
out.append('Largest |z| at 4 h, HOLDOUT (variant two): ' + ', '.join(f"{r['eid'].split('-')[-1]}({r['z']:+.2f}, nr={r['nr']})" for r in sorted([r for r in RV[v][4] if r['status']=='ok' and grp(r)=='HOLDOUT'], key=lambda r: -abs(r['z']))[:5]))
for h in (2, 4, 8, 24):
    a = [r['z'] for r in RV[v][h] if r['status']=='ok' and grp(r)=='HOLDOUT']; b = [r['z'] for r in RV[v][h] if r['status']=='ok' and grp(r)=='ORIGINAL']
    out.append(f'h={h}: HOLDOUT/ORIGINAL var ratio {np.var(a,ddof=1)/np.var(b,ddof=1):.2f}, Levene p={sps.levene(a,b,center="median").pvalue:.3f}; median rungs used H/O {np.median([r["nr"] for r in RV[v][h] if r["status"]=="ok" and grp(r)=="HOLDOUT"]):.0f}/{np.median([r["nr"] for r in RV[v][h] if r["status"]=="ok" and grp(r)=="ORIGINAL"]):.0f}; median fitted sd H/O {np.median([r["sd"] for r in RV[v][h] if r["status"]=="ok" and grp(r)=="HOLDOUT"]):.4f}/{np.median([r["sd"] for r in RV[v][h] if r["status"]=="ok" and grp(r)=="ORIGINAL"]):.4f}')
# half-session close
hs = [r for r in RV[v][24] if utc(r['close'], '%H:%M') not in ('21:00', '22:00')]
out.append('half-session close events: ' + '; '.join(f"{r['eid']} {utc(r['close'])} z24={r.get('z')}" for r in hs))
# frame ts of each 24h Monday event (Sunday evening)
mons = [r for r in ok24 if datetime.datetime.fromtimestamp(r['close'], datetime.timezone.utc).weekday() == 0]
out.append('Mon-close 24 h frame ts weekdays: ' + str(collections.Counter(WD[datetime.datetime.fromtimestamp(r['fts'], datetime.timezone.utc).weekday()] + ' ' + utc(r['fts'], '%H:%MZ') for r in mons)))

print('\n'.join(out))
