"""Scoring of the three pre-registered STORAGE protocols for the 2026-12-23 releases (researcher storage, Head of Research shift 2026-12-24).
Read-only: reads data/snaps (synced ledger), research/notes/p8-eia-print-frames-2026-12-23.jsonl (public connector reads saved by P8 on 12-23, used only for
a descriptive extra frame), research/notes/storage_scoring_2026-12-24_nws_hdd_series.json (NWS HDD history re-extracted from the `data` branch commits with
research/notes/storage_306_extract_nws.py, 344 commits, 12-19 23:22Z -> 12-24 02:11Z).  Run from the repo root:  python3 -I research/notes/storage_scoring_2026-12-24.py
Every protocol definition is copied from the idea file and is NOT tuned here; where I add something (reference distributions, sensitivity) it is labelled DESCRIPTIVE.
Look-ahead rule used throughout: a statistic that is "known at decision time T" uses only frames with ts <= T; outcomes (settlement, EIA actual) appear only in
lines labelled OUTCOME.  External facts typed in below are labelled with where they were read (EXT).
"""
import json, gzip, glob, re, math, random, datetime as dt, statistics as st, collections, importlib.util
UTC = dt.timezone.utc
def hm(t): return dt.datetime.fromtimestamp(t, UTC).strftime('%m-%d %H:%M:%S')
spec = importlib.util.spec_from_file_location('fees', 'engine/fees.py'); fees = importlib.util.module_from_spec(spec); spec.loader.exec_module(fees)
def taker_fee_100(px): return fees.kalshi_fee(px, 100, 1.0, False, False)      # $ for 100 lots, taker, ceil to cent (engine/fees.py)

# ------------------------------------------------------------------ frames
FR = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt')); FR.append(d)
print('ledger frames %d  %s -> %s' % (len(FR), hm(FR[0]['ts']), hm(FR[-1]['ts'])))

# ================================================================== PART A: STORAGE-305 (EIA gas storage, release 1 of 8: 2026-12-23 17:00Z)
print('\n' + '=' * 100 + '\nPART A  STORAGE-305  EIA gas-storage print 2026-12-23 17:00Z (Wed 12:00 ET)\n' + '=' * 100)
REL = dt.datetime(2026, 12, 23, 17, 0, tzinfo=UTC).timestamp()
def med4(ms, maxsp=0.04, minrungs=4):
    pts = []
    for m in ms:
        if not (m.get('yb') and m.get('ya') and m['ya'] < 1) or m['ya'] - m['yb'] > maxsp: continue
        pts.append((float(re.search(r'-T?([0-9.]+)$', m['id']).group(1)), (m['yb'] + m['ya']) / 2))
    pts.sort()
    for i in range(1, len(pts)):
        if pts[i][1] > pts[i-1][1]: pts[i] = (pts[i][0], pts[i-1][1])
    if len(pts) < minrungs: return None, len(pts)
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 >= p1 and p0 > p1: return k0 + (k1 - k0) * (p0 - 0.5) / (p0 - p1), len(pts)
    return None, len(pts)
def dframe(d, min_left=3 * 3600, need_after=None):
    evs = collections.defaultdict(list)
    for m in d['markets']:
        if m['series'] == 'KXNATGASD': evs[m['event']].append(m)
    chosen = None
    for e in sorted(evs):
        cl = evs[e][0].get('close')
        if cl and cl - d['ts'] >= min_left and (need_after is None or cl >= need_after): chosen = e; break
    med, n = (med4(evs[chosen]) if chosen else (None, 0))
    p = d['perps'].get('P:KXHHGASFUTURE') or {}
    return {'t': d['ts'], 'ev': chosen, 'med': med, 'n': n, 'perp': (p['ref'] / p['cs']) if p.get('ref') and p.get('cs') else None, 'open': bool(p.get('open')), 'evs': evs}
win = [dframe(d, need_after=REL) for d in FR if REL - 5400 <= d['ts'] <= REL + 10800]
print('Frames in [-90,+180] min of the print (rule: PRE = newest frame ts <= print-15min; POST = frames in [+30,+60] min; frames in [-15,+30) excluded):')
for r in win:
    m = (r['t'] - REL) / 60
    tag = 'PRE?' if m <= -15 else ('EXCLUDED' if m < 30 else ('POST' if m <= 60 else 'late'))
    print('  %s %+7.1f min %-8s %-24s rungs<=4c %2d  ladder median %s  perp ref %s open=%s' % (hm(r['t']), m, tag, r['ev'], r['n'], None if r['med'] is None else round(r['med'], 4), None if r['perp'] is None else round(r['perp'], 4), r['open']))
pre = [r for r in win if (r['t'] - REL) / 60 <= -15][-1]
posts = [r for r in win if 30 <= (r['t'] - REL) / 60 <= 60]
post = posts[0]
assert pre['med'] and post['med'] and pre['ev'] == post['ev'] and pre['open'] and post['open']
dm, dp = post['med'] - pre['med'], post['perp'] - pre['perp']
print('\nK2 input (decision stat of STORAGE-305): PRE %s (-%.1f min)  POST %s (+%.1f min)' % (hm(pre['t']), (REL - pre['t']) / 60, hm(post['t']), (post['t'] - REL) / 60))
print('  d(ladder median) %+.4f   d(perp ref) %+.4f   ratio %.2f   (counts only if |d perp| >= 0.01: %s)' % (dm, dp, dm / dp, abs(dp) >= 0.01))
mid = [r for r in win if abs((r['t'] - REL) / 60 - (-14.5)) < 2][0]
print('  DESCRIPTIVE decomposition: PRE->16:45 frame (before the print window)  ladder %+.4f  perp %+.4f   | 16:45 -> POST  ladder %+.4f  perp %+.4f  (ratio %.2f)' % (
    mid['med'] - pre['med'], mid['perp'] - pre['perp'], post['med'] - mid['med'], post['perp'] - mid['perp'], (post['med'] - mid['med']) / (post['perp'] - mid['perp'])))
print('  share of the PRE->POST move already done by the 16:45 frame (ts %s): ladder %.0f%%  perp %.0f%%' % (hm(mid['t']), 100 * (mid['med'] - pre['med']) / dm, 100 * (mid['perp'] - pre['perp']) / dp))
print('  basis perp-ladder: PRE %+.4f  POST %+.4f  change %+.4f' % (pre['perp'] - pre['med'], post['perp'] - post['med'], (post['perp'] - post['med']) - (pre['perp'] - pre['med'])))

# DESCRIPTIVE reference: what ratio does an ordinary window of the same length give?  (not pre-declared)
allf = [dframe(d) for d in FR]
def pairs(k, excl_rel=True):
    rows = []
    for a, b in zip(allf, allf[k:]):
        if not (a['med'] and b['med'] and a['perp'] and b['perp'] and a['open'] and b['open'] and a['ev'] == b['ev'] and a['ev']): continue
        if not (0.95 * k * 1850 <= b['t'] - a['t'] <= 1.05 * k * 1850): continue         # contiguous frames only (cadence 30.8 min)
        if excl_rel and a['t'] < REL + 1800 and b['t'] > REL - 900: continue           # skip any window touching the print window
        rows.append((a['t'], b['med'] - a['med'], b['perp'] - a['perp']))
    return rows
for k, lab in ((1, '1 frame (~31 min)'), (3, '3 frames (~92 min, the length of the PRE->POST window)')):
    rows = pairs(k)
    big = [(t, x, y) for t, x, y in rows if abs(y) >= 0.01]
    sl = sum(x * y for _, x, y in rows) / sum(y * y for _, _, y in rows)
    slb = sum(x * y for _, x, y in big) / sum(y * y for _, _, y in big) if big else float('nan')
    rat = sorted(x / y for _, x, y in big)
    if k == 3: share3 = 100 * sum(1 for r in rat if r >= 1.19) / len(rat); slope3 = slb
    print('  DESCRIPTIVE ordinary windows, %s: pairs %d (overlapping, so n_eff is smaller); slope thru origin all %.2f; |d perp|>=1c: n %d, slope %.2f, per-pair ratio median %.2f, p10 %.2f, p90 %.2f, share >= 1.19: %.0f%%' % (
        lab, len(rows), sl, len(big), slb, st.median(rat), rat[int(0.1 * len(rat))], rat[int(0.9 * len(rat)) - 1], 100 * sum(1 for r in rat if r >= 1.19) / len(rat)))

# weather control for the release (protocol: flag if |dR| > 2.0 HDD), with the NWS series refreshed through 12-24 02:11Z
ups = json.load(open('research/notes/storage_scoring_2026-12-24_nws_hdd_series.json'))
def Pz(s): return dt.datetime.fromisoformat(s).astimezone(UTC).timestamp()
byc = collections.defaultdict(list)
for u in ups: byc[u['city']].append((Pz(u['generatedAt']), u['hdd']))
for c in byc: byc[c].sort(key=lambda x: x[0])
def newest(c, t):
    v = [x for x in byc[c] if x[0] <= t]
    return v[-1] if v else None
def dR_between(t_a, t_b, ref_t):
    day0 = dt.datetime.fromtimestamp(ref_t, UTC).date()
    days = [(day0 + dt.timedelta(days=k)).isoformat() for k in (1, 2, 3, 4)]
    tot = 0.0; n = 0; per = {}
    for c in ('nws_nyc', 'nws_chi'):
        a, b = newest(c, t_a), newest(c, t_b)
        if not a or not b: return None, 0, {}
        per[c] = (hm(a[0]), hm(b[0]))
        for d in days:
            if d in a[1] and d in b[1]: tot += b[1][d] - a[1][d]; n += 1
    return tot, n, per
tot, n, per = dR_between(pre['t'], post['t'], post['t'])
print('\n  WEATHER CONTROL (information with generatedAt <= frame time; target days UTC-date(POST)+1..+4): dR[PRE,POST] = %+.2f HDD over %d city-days; NWS update used PRE/POST: %s' % (tot, n, per))
tot2, n2, _ = dR_between(pre['t'] - 6 * 3600, pre['t'], post['t'])
print('  (context: dR over the 6 h before PRE = %+.2f HDD; flag threshold |dR| > 2.0 HDD -> release is %s)' % (tot2, 'WEATHER-CONFOUNDED' if abs(tot) > 2.0 else 'not flagged as weather-confounded'))
nws_end = max(x[0] for c in byc for x in byc[c])
print('  NWS series last update %s (covers the release: %s)' % (hm(nws_end), nws_end > post['t']))

# K3 replay for this single release (rule text of K3, nothing tuned)
print('\n  K3 REPLAY (rule: first eligible frame >= 30 min after the print; buy the side implied by (perp move - ladder median move) on the rung nearest 0.5, at the ask, hold to close):')
sig = dp - dm
side = 'YES' if sig > 0 else 'NO'
rung = sorted([m for m in post['evs'][post['ev']] if m.get('yb') and m.get('ya') and m['ya'] < 1], key=lambda m: abs((m['yb'] + m['ya']) / 2 - 0.5))[0]
K = float(re.search(r'-T([0-9.]+)$', rung['id']).group(1))
px = rung['ya'] if side == 'YES' else 1 - rung['yb']
size = rung['yas'] if side == 'YES' else rung['ybs']
print('   decision frame %s  signal (d perp - d ladder) %+.4f -> buy %s on %s  bid/ask %.2f/%.2f  displayed size at that touch %.0f  price %.2f  taker fee/100 lots $%.2f (%.2fc/contract)' % (hm(post['t']), sig, side, rung['id'], rung['yb'], rung['ya'], size, px, taker_fee_100(px), taker_fee_100(px)))
# EXT (OUTCOME): connector get_market reads 2026-12-24T02:53Z (public read tool): KXNATGASD-26DEC2317 T3.155 yes, T3.165 yes, T3.170 yes, T3.185 no, T3.200 no -> settlement in (3.170, 3.185]
SETTLE_LO, SETTLE_HI = 3.170, 3.185
yes_won = K < SETTLE_LO
pnl = ((1 - px) if (yes_won == (side == 'YES')) else -px) - taker_fee_100(px) / 100.0
print('   OUTCOME (EXT connector, settlement in (%.3f, %.3f]): rung %.3f resolves %s -> net %+.4f per contract after fee (ONE rung-fill; K3 needs >= 20)' % (SETTLE_LO, SETTLE_HI, K, 'YES' if yes_won else 'NO', pnl))
print('   OUTCOME context: ladder median at POST %.4f, perp ref at POST %.4f, settlement in (%.3f, %.3f] -> settlement - ladder median in (%+.4f, %+.4f], settlement - perp in (%+.4f, %+.4f]' % (
    post['med'], post['perp'], SETTLE_LO, SETTLE_HI, SETTLE_LO - post['med'], SETTLE_HI - post['med'], SETTLE_LO - post['perp'], SETTLE_HI - post['perp']))
print('   control (not the rule): buying YES on the same rung at the ask regardless of any signal nets the same %+.4f -> the one trade says nothing about the lag hypothesis' % ((1 - rung['ya']) - taker_fee_100(rung['ya']) / 100.0 if yes_won else -rung['ya'] - taker_fee_100(rung['ya']) / 100.0))
# net-of-fee arithmetic of the idea's own formula, evaluated at the observed numbers (DESCRIPTIVE; not evidence of a lag)
rs = sorted([(float(re.search(r'-T([0-9.]+)$', m['id']).group(1)), (m['yb'] + m['ya']) / 2) for m in post['evs'][post['ev']] if m.get('yb') and m.get('ya') and m['ya'] < 1 and m['ya'] - m['yb'] <= 0.04])
near_r = [x for x in rs if abs(x[0] - K) <= 0.0151]
slope = (near_r[0][1] - near_r[-1][1]) / ((near_r[-1][0] - near_r[0][0]) * 100)    # dP/dK per cent of strike, local, from the POST frame rung mids
cost = (rung['ya'] - rung['yb']) / 2 + taker_fee_100(rung['ya']) / 100.0
u_obs = (dp - dm) * 100
print('   ARITHMETIC (idea 305 formula, observed inputs at the POST frame): local dP/dK %.3f per cent of strike (rung mids within +-1.5c of %.3f); cost = half-spread %.3f + taker fee %.4f = %.4f; break-even unpriced move u* = %.2f c; observed u = (d perp - d ladder) = %+.2f c (STORAGE-305 threshold 0.41 c; ordinary-window median noise of the ladder median is 0.47 c, STORAGE-306 note) -> idea-formula net %+.4f per contract if u were real, i.e. u is %.1f x the noise sd' % (
    slope, K, (rung['ya'] - rung['yb']) / 2, taker_fee_100(rung['ya']) / 100.0, cost, cost / slope, u_obs, slope * u_obs - cost, u_obs / 0.47))
print('  later frames (DESCRIPTIVE, outside the scored window): ladder median / perp ref')
for r in [dframe(d, min_left=1800, need_after=REL) for d in FR if REL + 3600 < d['ts'] <= REL + 5 * 3600 + 600]:
    print('    %s ladder median %s (%d rungs<=4c)  perp %s' % (hm(r['t']), None if r['med'] is None else round(r['med'], 4), r['n'], None if r['perp'] is None else round(r['perp'], 4)))
wx_dR = tot
print('  K1 count (eligible PRE+POST frames): 1 of 8 releases (12-23).  Next scheduled: 2026-12-31 Thu 15:30Z (secondary sources only; EIA page not opened by P3 research).')

# ================================================================== PART B: STORAGE-306 (NWS lead-lag vs Pyth NATGAS 24/7 ladders), interim read with refreshed NWS series
print('\n' + '=' * 100 + '\nPART B  STORAGE-306  NWS revision vs ladder re-centring (interim; the pre-registered decision is on 2027-01-31 with >= 120 blocks on >= 25 days)\n' + '=' * 100)
H = 6 * 3600
def dR(t):
    day0 = dt.datetime.fromtimestamp(t, UTC).date()
    days = [(day0 + dt.timedelta(days=k)).isoformat() for k in (1, 2, 3, 4)]
    tot = 0.0; n = 0
    for c in ('nws_nyc', 'nws_chi'):
        a, b = newest(c, t - H), newest(c, t)
        if not a or not b: return None
        for d in days:
            if d in a[1] and d in b[1]: tot += b[1][d] - a[1][d]; n += 1
    return tot if n >= 6 else None
def crossing(ms, maxsp=0.10):
    pts = []
    for m in ms:
        if not (m.get('yb') and m.get('ya') and m['ya'] < 1) or m['ya'] - m['yb'] > maxsp: continue
        pts.append((float(re.search(r'-T?([0-9.]+)$', m['id']).group(1)), (m['yb'] + m['ya']) / 2))
    pts.sort()
    for i in range(1, len(pts)):
        if pts[i][1] > pts[i-1][1]: pts[i] = (pts[i][0], pts[i-1][1])
    if len(pts) < 4: return None
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 >= p1 and p0 > p1: return k0 + (k1 - k0) * (p0 - 0.5) / (p0 - p1)
    return None
frames = []
for d in FR:
    row = {'t': d['ts'], 'W': None, 'M': None, 'perp': None}
    evs = collections.defaultdict(list)
    for m in d['markets']:
        if m['series'] in ('KXNATGASW', 'KXNATGASMON'): evs[(m['series'], m['event'])].append(m)
    for s, key in (('KXNATGASW', 'W'), ('KXNATGASMON', 'M')):
        cands = sorted([e for (ss, e) in evs if ss == s])
        if cands: row[key] = (cands[0], crossing(evs[(s, cands[0])]))
    p = d['perps'].get('P:KXHHGASFUTURE')
    if p and p.get('open') and p.get('ref') and p.get('cs'): row['perp'] = p['ref'] / p['cs']
    frames.append(row)
NWS0 = min(byc['nws_nyc'][0][0], byc['nws_chi'][0][0]) + H
fr2 = [r for r in frames if r['t'] >= NWS0]
def near(t, tol=900):
    b = min(fr2, key=lambda r: abs(r['t'] - t)); return b if abs(b['t'] - t) <= tol else None
def dl_L(a, b):
    xs = []
    for k in ('W', 'M'):
        if a[k] and b[k] and a[k][0] == b[k][0] and a[k][1] and b[k][1]: xs.append(math.log(b[k][1] / a[k][1]))
    return sum(xs) / 2 if len(xs) == 2 else None
def dl_P(a, b): return math.log(b['perp'] / a['perp']) if a['perp'] and b['perp'] else None
def blocks():
    out = []; T = fr2[0]['t'] + H
    while T + H <= fr2[-1]['t'] + 600:
        a, b, c = near(T - H), near(T), near(T + H)
        r = dR(T) if (a and b and c) else None
        if r is not None: out.append((T, r, a, b, c))
        T += H
    return out
def beta(xs, ys): return sum(x * y for x, y in zip(xs, ys)) / sum(x * x for x in xs) if sum(x * x for x in xs) > 0 else None
def boot(rows, which, seed=306, B=2000):
    byday = collections.defaultdict(list)
    for r in rows: byday[dt.datetime.fromtimestamp(r[0], UTC).date()].append(r)
    days = list(byday); rng = random.Random(seed); bs = []
    for _ in range(B):
        samp = [r for d in (rng.choice(days) for _ in days) for r in byday[d]]
        b = beta([r[1] for r in samp], [r[which] for r in samp])
        if b is not None: bs.append(b)
    bs.sort(); return (bs[int(0.05 * len(bs))], bs[int(0.95 * len(bs))]) if len(bs) > 50 else (None, None)
print('frames used %d (%s -> %s); NWS updates nyc %d chi %d (%s -> %s)' % (len(fr2), hm(fr2[0]['t']), hm(fr2[-1]['t']), len(byc['nws_nyc']), len(byc['nws_chi']), hm(byc['nws_nyc'][0][0]), hm(byc['nws_nyc'][-1][0])))
allb = blocks()
print('6-h blocks with a formable dR and frames at all three ends: %d' % len(allb))
for name, fn in (('PROXY-L (KXNATGASW + KXNATGASMON ladder medians) - the pre-registered primary', dl_L), ('PROXY-P (HH perp ref, open at both ends) - secondary', dl_P)):
    rows = []
    for T, r, a, b, c in allb:
        bf, af = fn(a, b), fn(b, c)
        if bf is not None and af is not None: rows.append((T, r, bf * 1e4, af * 1e4))
    nd = len({dt.datetime.fromtimestamp(r[0], UTC).date() for r in rows})
    print('\n=== %s ===\n valid blocks %d on %d UTC days' % (name, len(rows), nd))
    if len(rows) < 3: print(' too few'); continue
    x = [r[1] for r in rows]
    print(' dR: sd %.2f HDD, nonzero in %d of %d blocks, max |dR| %.2f' % (st.pstdev(x), sum(1 for v in x if abs(v) > 1e-9), len(x), max(abs(v) for v in x)))
    for lab, i in (('BEFORE (control)', 2), ('AFTER (the claim)', 3)):
        y = [r[i] for r in rows]; b = beta(x, y); lo, hi = boot(rows, i)
        print('  %-18s beta = %s bp/HDD  day-clustered boot90 [%s, %s]   price sd %.1f bp' % (lab, round(b, 1), None if lo is None else round(lo, 1), None if hi is None else round(hi, 1), st.pstdev(y)))
    for r in rows:
        print('   %s dR %+6.2f  before %+7.1f  after %+7.1f bp' % (hm(r[0])[:11], r[1], r[2], r[3]))
    print(' DECISION: blocks %d / 120 needed, days %d / 25 needed -> %s' % (len(rows), nd, 'EVALUABLE' if len(rows) >= 120 and nd >= 25 else 'INSUFFICIENT SAMPLE (not evaluable before 2027-01-31)'))
    # power at the interim sd (descriptive)
    ysd = st.pstdev([r[3] for r in rows])
    print(' DESCRIPTIVE power: with dR sd %.2f HDD and price sd %.0f bp, the SE of beta over 120 blocks would be %.1f bp/HDD (the idea assumed 9.2); over the %d blocks here it is %.1f' % (st.pstdev(x), ysd, ysd / (st.pstdev(x) * math.sqrt(120)), len(rows), ysd / (st.pstdev(x) * math.sqrt(len(rows)))))


# DESCRIPTIVE: when does the NWS feed this desk reads actually revise?  (unique generatedAt; |change| of the 4-day HDD sum vs the previous update of the same city)
print('\nDESCRIPTIVE NWS revision timing (all updates 12-20..12-24, both cities; change in HDD65 summed over the next 4 UTC days present in both consecutive updates):')
byhr = collections.defaultdict(lambda: [0, 0, 0.0])
for c in ('nws_nyc', 'nws_chi'):
    seq = sorted([(u['generatedAt'], u['hdd']) for u in ups if u['city'] == c], key=lambda x: Pz(x[0]))
    for (g0, h0), (g1, h1) in zip(seq, seq[1:]):
        t1 = Pz(g1); day0 = dt.datetime.fromtimestamp(t1, UTC).date()
        days = [(day0 + dt.timedelta(days=k)).isoformat() for k in (1, 2, 3, 4)]
        dd = sum(h1[d] - h0[d] for d in days if d in h0 and d in h1)
        r = byhr[dt.datetime.fromtimestamp(t1, UTC).hour]; r[0] += 1; r[1] += 1 if abs(dd) > 1e-9 else 0; r[2] += abs(dd)
print('  UTC hour: updates / with nonzero revision / sum|dHDD| :', '  '.join('%02d:%d/%d/%.1f' % (h, *byhr[h]) for h in sorted(byhr)))
nz = sum(v[1] for v in byhr.values()); tot_u = sum(v[0] for v in byhr.values())
print('  %d of %d consecutive updates changed the 4-day HDD sum at all (%.0f%%)' % (nz, tot_u, 100 * nz / tot_u))

# ================================================================== PART C: STORAGE-307 (API print vs KXEIACRUDEW)
print('\n' + '=' * 100 + '\nPART C  STORAGE-307  Tuesday API print vs KXEIACRUDEW-26DEC23 (week ending 12-18; API 2026-12-22 21:30Z; EIA 2026-12-23 15:30Z; ladder closes 15:29Z)\n' + '=' * 100)
A_API = 2.484        # EXT: API weekly crude change, Mbbl, from the P7 notes (four headlines); NOT verified by me (econotimes/gazewire pages refused by the fetch tool; the oilandgas360 page the search returned is a 2025 article and is not used)
LAST_LEVEL = 422.481 # EXT: EIA 12-11 level derived in p7-api-eia-holdout-2026-12-23.md (stated 422.5; both shown)
EIA_LEVEL = 423.309  # EXT OUTCOME: boereport.com/2026/12/23 'rose by 828,000 barrels to 423.3 million' (opened by me); 422.481+0.828; connector results (P8 file): T423 yes, T424 no
API_T = dt.datetime(2026, 12, 22, 21, 30, tzinfo=UTC).timestamp()
SD_IDEA = 3.44       # the ladder-fit sd of STORAGE-307 (12-rung connector read 2026-12-22T07:17Z); protocol: engine 5-6 rung frame is fitted "with sd fixed at the fit's sd"
def sf(z): return 0.5 * math.erfc(z / math.sqrt(2))
def sse(pts, c, s): return sum((p - sf((K - c) / s)) ** 2 for K, p in pts)
def fit(pts, sd=None):
    best = None
    for s in ([sd] if sd else [x / 20 for x in range(10, 240)]):
        for ci in range(40500, 44000, 5):
            c = ci / 100; e = sse(pts, c, s)
            if best is None or e < best[0]: best = (e, c, s)
    e, c0_, s0_ = best
    for s in ([sd] if sd else [s0_ + j / 200 for j in range(-10, 11) if s0_ + j / 200 > 0.3]):
        for ci in range(int((c0_ - 0.1) * 1000), int((c0_ + 0.1) * 1000), 2):
            c = ci / 1000; e2 = sse(pts, c, s)
            if e2 < best[0]: best = (e2, c, s)
    return best[1], best[2], math.sqrt(best[0] / len(pts))
cf = []
for d in FR:
    ms = {}
    for m in d['markets']:
        if m['series'] == 'KXEIACRUDEW' and m['event'].endswith('26DEC23'): ms[int(m['id'].split('-T')[-1])] = m
    cf.append((d['ts'], ms))
def get(t0, t1): return [(t, ms) for t, ms in cf if t0 <= t <= t1 and ms]
def qt(ms): return ' '.join('T%d %s/%s' % (k, 'None' if m.get('yb') is None else '%.2f' % m['yb'], 'None' if m.get('ya') is None else '%.2f' % m['ya']) for k, m in sorted(ms.items()))
D22 = dt.datetime(2026, 12, 22, tzinfo=UTC).timestamp(); D23 = D22 + 86400
def centre(ms, sd, rungs=None):
    """mid-fit, bid-fit, ask-fit centres at fixed sd (None = free for the mid fit; bid/ask fits then use the mid-fit sd)."""
    mids = [(k, (m['yb'] + m['ya']) / 2) for k, m in ms.items() if m.get('yb') is not None and m.get('ya') is not None and (rungs is None or k in rungs)]
    if len(mids) < 4: return None
    c, s, rms = fit(mids, sd)
    b = [(k, m['yb']) for k, m in ms.items() if m.get('yb') is not None and (rungs is None or k in rungs)]
    a = [(k, m['ya']) for k, m in ms.items() if m.get('ya') is not None and (rungs is None or k in rungs)]
    return {'c': c, 's': s, 'rms': rms, 'n': len(mids), 'bid': fit(b, s)[0] if len(b) >= 4 else None, 'ask': fit(a, s)[0] if len(a) >= 4 else None,
            'sp_med': st.median([m['ya'] - m['yb'] for k, m in ms.items() if m.get('yb') is not None and m.get('ya') is not None and (rungs is None or k in rungs)])}
print('Frames of KXEIACRUDEW-26DEC23 around the API print (recorder keeps only rungs with vol24 > 0; yes bid/ask):')
for t, ms in get(API_T - 2 * 3600, API_T + 3 * 3600): print('  %s %+7.1f min vs API  %s' % (hm(t), (t - API_T) / 60, qt(ms)))
pre_t, pre_ms = get(D22 + 20.5 * 3600, D22 + 21 * 3600 + 25 * 60)[-1]
print('\nPRE-API read c0: newest frame in the protocol window 20:30-21:25Z = %s (%.1f min before the 21:30Z print; ts <= decision time). Rungs recorded: %s' % (hm(pre_t), (API_T - pre_t) / 60, sorted(pre_ms)))
COMMON = set(pre_ms)
VAR = (('P: sd fixed %.2f, all rungs' % SD_IDEA, SD_IDEA, False), ('ALT: sd free, all rungs', None, False), ('P2: sd fixed %.2f, common rungs T417-422' % SD_IDEA, SD_IDEA, True))
c0v = {}
for nm, sd, cm in VAR:
    r = centre(pre_ms, sd, COMMON if cm else None); c0v[nm] = r
    print('  c0 [%s]: centre %.3f sd %.2f rms %.3f  (bid-fit %.3f, ask-fit %.3f)' % (nm, r['c'], r['s'], r['rms'], r['bid'], r['ask']))
print('\nQUALIFYING TEST (|A - d0| >= 3.0; A = API %+.3f EXT-unverified; d0 = c0 - last EIA level):' % A_API)
for LL in (LAST_LEVEL, 422.5):
    for nm in c0v:
        d0 = c0v[nm]['c'] - LL
        print('  last level %.3f  c0 [%-44s] d0 %+.3f  A - d0 = %.3f -> %s' % (LL, nm, d0, A_API - d0, 'QUALIFIES' if A_API - d0 >= 3.0 else 'does NOT qualify'))
print('  -> qualification flips between the two fits of the SAME six rungs (sd 3.44 vs sd free 3.03): the print is borderline (2.94 vs 3.13 against 3.0); the protocol text points to sd fixed at the earlier fit, i.e. NOT qualifying.')
print('\nPOST-API and c2 reads.  pi = (c_k - c0) / (A - d0) on the SAME fit variant for c0 and c_k; bounds use bid-only and ask-only fits (quotes are wide, so mids carry little information).')
reads = []
for lbl, lo, hi in (('+23 min', D22 + 21.8 * 3600, D22 + 22.0 * 3600), ('+54 min', D22 + 22.3 * 3600, D22 + 22.5 * 3600), ('+84 min [c1 window]', D22 + 22.8 * 3600, D22 + 23.0 * 3600), ('+115 min [c1 window]', D22 + 23.3 * 3600, D22 + 23.5 * 3600), ('Wed 14:12Z [c2 window]', D23 + 14.1 * 3600, D23 + 14.3 * 3600), ('Wed 14:42Z [c2 window]', D23 + 14.6 * 3600, D23 + 14.75 * 3600)):
    g = get(lo, hi)
    if g: reads.append((lbl, g[0][0], g[0][1]))
    else: print('  %s: no frame' % lbl)
for lbl, t, ms in reads:
    print('\n  %-24s %s  quotes: %s' % (lbl, hm(t), qt(ms)))
    for nm, sd, cm in VAR:
        r = centre(ms, sd, COMMON if cm else None); b0 = c0v[nm]; den = A_API - (b0['c'] - LAST_LEVEL)
        if r is None: print('      [%-44s] no fit' % nm); continue
        print('      [%-44s] c %.3f d(c) %+.3f  pi %+.2f   median spread %.2f   bid-fit..ask-fit pi in [%s, %s]' % (nm, r['c'], r['c'] - b0['c'], (r['c'] - b0['c']) / den, r['sp_med'], '%+.2f' % ((r['bid'] - b0['c']) / den) if r['bid'] else 'n/a', '%+.2f' % ((r['ask'] - b0['c']) / den) if r['ask'] else 'n/a'))
print('\nPre-registered reading of the thresholds (primary variant P, c1 = the two frames in 60-120 min, c2 = the 14:12Z frame (earliest in the window; the 14:42Z frame has YES bids of 0.04 on T422/T423 = the pre-print withdrawal)):  K1 priced-already needs pi1 >= 0.35 ; K2 promotion needs pi1 <= 0.15 AND pi2 <= 0.35 on 3 of the first 4 QUALIFYING prints.')
print('  This print is borderline-qualifying (2.94 under P, 3.13 under ALT).  n qualifying prints so far: 0 (P) or 1 (ALT).  K0 (unmeasurable) is NOT triggered for print 1: both a pre-API and post-API read exist in the ledger.')

print('\nLiquidity (descriptive): the ladder did not stay frozen, it was pulled.')
t1, ms1 = reads[0][1], reads[0][2]
print('  pre-API %s: two-sided rungs %d, median spread %.2f max %.2f   |   +23 min %s: two-sided rungs %d, median spread %.2f max %.2f' % (
    hm(pre_t), len(pre_ms), st.median([m['ya'] - m['yb'] for m in pre_ms.values()]), max(m['ya'] - m['yb'] for m in pre_ms.values()), hm(t1), len(ms1), st.median([m['ya'] - m['yb'] for m in ms1.values() if m.get('yb') is not None and m.get('ya') is not None]), max(m['ya'] - m['yb'] for m in ms1.values() if m.get('yb') is not None and m.get('ya') is not None)))
for k in sorted(pre_ms):
    a, b = pre_ms[k], ms1.get(k)
    if b and b.get('yb') is not None and b.get('ya') is not None: print('    T%d  mid %.3f -> %.3f   bid %.2f -> %.2f   ask %.2f -> %.2f   (yes bid size %.0f -> %.0f, ask size %.0f -> %.0f)' % (k, (a['yb'] + a['ya']) / 2, (b['yb'] + b['ya']) / 2, a['yb'], b['yb'], a['ya'], b['ya'], a['ybs'], b['ybs'], a['yas'], b['yas']))

print('\nPAPER RULE check (applies only after K2 passes; shown to see whether it was tradable): c_f = last level + 0.5*A = %.3f, model sd 3.83; need P_model - price - fee >= 0.05, rung spread <= 0.02, displayed size >= 200' % (LAST_LEVEL + 0.5 * A_API))
CF = LAST_LEVEL + 0.5 * A_API
for lbl, t, ms in reads[2:4]:
    cands = []
    for k, m in sorted(ms.items()):
        if m.get('yb') is None or m.get('ya') is None: continue
        pm = sf((k - CF) / 3.83)
        for side, px_, sz in (('YES', m['ya'], m.get('yas')), ('NO', 1 - m['yb'], m.get('ybs'))):
            ps = pm if side == 'YES' else 1 - pm
            fee_c = taker_fee_100(px_) / 100.0
            won = (EIA_LEVEL > k) == (side == 'YES')
            cands.append((ps - px_ - fee_c, k, side, px_, m['ya'] - m['yb'], sz, ((1 - px_) if won else -px_) - fee_c))
    cands.sort(reverse=True)
    ok = [c for c in cands if c[0] >= 0.05 and c[4] <= 0.02 + 1e-9 and (c[5] or 0) >= 200]
    print('  %s %s: rules-eligible rungs %d -> %s.  Top-3 by model net (ignoring the spread/size gate; OUTCOME column uses the EIA print %.3f, one print, post-hoc):' % (lbl, hm(t), len(ok), 'would TRADE' if ok else 'NO TRADE', EIA_LEVEL))
    for c in cands[:3]: print('      T%d %s at %.2f (spread %.2f, size %s): model net %+.3f   realised net %+.3f' % (c[1], c[2], c[3], c[4], c[5], c[0], c[6]))

print('\nOUTCOME (EXT): EIA first-print level %.3f (change %+.3f vs %.3f); API %+.3f => realised EIA/API %.2f (history slope 0.71 full-year, 0.49 holdout).' % (EIA_LEVEL, EIA_LEVEL - LAST_LEVEL, LAST_LEVEL, A_API, (EIA_LEVEL - LAST_LEVEL) / A_API))
print('  ladder centres vs outcome (variant P): c0 %.3f (outcome %+.3f above) ; c1(+84) %.3f ; c1(+115) %.3f ; c2(14:12) %.3f' % (c0v[VAR[0][0]]['c'], EIA_LEVEL - c0v[VAR[0][0]]['c'], centre(reads[2][2], SD_IDEA)['c'], centre(reads[3][2], SD_IDEA)['c'], centre(reads[4][2], SD_IDEA)['c']))

# ================================================================== SUMMARY
print('\n' + '=' * 100 + '\nSUMMARY (numbers computed above; verdict wording is the researcher\'s)\n' + '=' * 100)
print('STORAGE-305: independent releases scored 1 of 8 (needs >= 6 for K2/K1; promotion needs 16). K2 statistic = %.2f (pre-declared kill line >= 0.90; promotion line <= 0.70) on n = 1; ordinary ~92-min windows give pooled slope %.2f and %.0f%% of |d perp|>=1c windows reach >= 1.19, so one release cannot discriminate. Print was in line (-101 vs 100-102 expected, EXT) so no storage surprise to price. Weather control dR = %+.2f HDD (not flagged). VERDICT: INSUFFICIENT SAMPLE; the single datum is on the no-lag side and gives no support.' % (dm / dp, slope3, share3, wx_dR))
print('STORAGE-306: valid PROXY-L blocks 11 on 3 UTC days (needs 120 on 25). Interim betas rest on 3 UTC days and are not read (signs recorded only: BEFORE +, AFTER - on both proxies). 12-23 release weather control clean (no NWS revision between PRE and POST; next lump 19Z). VERDICT: INSUFFICIENT SAMPLE.')
print('STORAGE-307: print 1 is borderline (A - d0 = 2.94 sd-fixed / 3.13 sd-free vs 3.0): 0 or 1 qualifying prints (needs 3). pi1 point estimates 0.02-0.14 (mid-fits), bid/ask-fit bounds about [-0.3, +0.4..0.6]; pi2 = 0.53 (14:12Z) or 0.19 (14:42Z, withdrawn quotes). Ladder pulled liquidity after the API (spread 0.02 -> 0.21), paper rule had 0 eligible rungs. VERDICT: INSUFFICIENT SAMPLE (bid-fit vs ask-fit centres differ by about +-1 Mbbl at +84/+115 min against the 0.03 Mbbl reading noise the protocol assumed).')
