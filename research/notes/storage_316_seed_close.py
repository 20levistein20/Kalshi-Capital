"""STORAGE-316 (Researcher (storage), 2026-12-24): is the KXEIACRUDEW seed ladder "anchored" (stale) between prints, and what does the
close teach? Read-only. Run from the repo root:   python3 -I research/notes/storage_316_seed_close.py
No network. Inputs (all in the repo):
  data/snaps/*/*.json.gz                                  ledger frames (read only)
  research/notes/p8-eia-print-frames-2026-12-23.jsonl     connector get_event_odds / get_market reads of KXEIACRUDEW-26DEC23 on 12-23
                                                          (15:20:35Z 12-rung read: last prices; 15:54-15:55Z get_market: settled results)
  research/notes/storage_316_eiacrudew_26dec30_read.json connector read 2026-12-24T10:23:16Z (this session)
  research/notes/storage_316_sprlvl_26dec30_read.json    same time
  research/notes/inventory-715-eiacrudew-26dec30-event-20261224.json   connector read 2026-12-24T04:18:06Z (another researcher)
  research/notes/storage-314-spr-weekly-2026.csv          SPR weekly levels
Levels typed from pages (provenance in STORAGE-316.md): crude 12-11 = 422.5 (oilandgas360, opened this session: "422.5 ... decreased by 2.1");
12-18 print +0.828 to 423.309 is from repo note p7-eia-spr-scored-2026-12-23.md (secondary; EIA Table 1 not opened by anyone). The settled
results of the 12 rungs (get_market 'result') are connector data and bracket the print: 423 < level <= 424.
"""
import glob, gzip, json, math, os, statistics as st, importlib.util, datetime

ROOT = os.getcwd()
spec = importlib.util.spec_from_file_location('fees', os.path.join(ROOT, 'engine/fees.py'))
fees = importlib.util.module_from_spec(spec); spec.loader.exec_module(fees)
Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
UTC = datetime.timezone.utc
def hhmm(ts): return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')

def fit(ks, mids, above=True, mu_lo=None, mu_hi=None, sds=None):
    """grid least squares of mids on a normal ladder; deterministic."""
    mu_lo = ks[0] - 6 if mu_lo is None else mu_lo
    mu_hi = ks[-1] + 6 if mu_hi is None else mu_hi
    sds = sds or [x / 10 for x in range(10, 90)]
    best = None
    n = int(round((mu_hi - mu_lo) / 0.01))
    for i in range(n + 1):
        mu = mu_lo + i * 0.01
        for sd in sds:
            e = 0.0
            for k, p in zip(ks, mids):
                q = (1 - Phi((k - mu) / sd)) if above else Phi((k - mu) / sd)
                e += (q - p) ** 2
            if best is None or e < best[0]: best = (e, mu, sd)
    return math.sqrt(best[0] / len(ks)), best[1], best[2]

# ---------------------------------------------------------------- 0. ledger census
frames = sorted(glob.glob(os.path.join(ROOT, 'data/snaps/*/*.json.gz')))
print('== 0. LEDGER CENSUS (data/snaps)')
rows = {}
tsmin = tsmax = None
for f in frames:
    d = json.load(gzip.open(f))
    ts = d['ts']; tsmin = ts if tsmin is None else min(tsmin, ts); tsmax = ts if tsmax is None else max(tsmax, ts)
    for m in d['markets']:
        if m['series'] in ('KXEIACRUDEW', 'KXSPRLVL', 'KXOILRIGS'):
            r = rows.setdefault(m['event'], {'frames': set(), 'ids': set(), 'first': ts, 'last': ts, 'two4': 0})
            r['frames'].add(f); r['ids'].add(m['id']); r['last'] = ts
print('frames %d, %s -> %s' % (len(frames), hhmm(tsmin), hhmm(tsmax)))
for ev, r in sorted(rows.items()):
    print('  %-26s frames %3d  rung ids %2d  first %s  last %s' % (ev, len(r['frames']), len(r['ids']), hhmm(r['first']), hhmm(r['last'])))
print('  independent WPSR prints inside the ledger: 1 settled (12-23 15:30Z) + 1 pending (12-30); independent rig prints: 1 (12-23 18:00Z) + 1 pending')

# ---------------------------------------------------------------- 1. centre path of KXEIACRUDEW-26DEC23 in the ledger
print('\n== 1. CENTRE PATH, K:KXEIACRUDEW-26DEC23 (frames with >=4 two-sided rungs, spread <= 6c; free normal fit of mids)')
path = []
for f in frames:
    d = json.load(gzip.open(f))
    rg = []
    for m in d['markets']:
        if m['event'] == 'K:KXEIACRUDEW-26DEC23':
            yb, ya = m.get('yb'), m.get('ya')
            if yb is not None and ya is not None and ya - yb <= 0.0601 and 0 < yb and ya < 1:
                rg.append((int(m['id'].split('-T')[-1]), (yb + ya) / 2))
    if len(rg) >= 4:
        rg.sort()
        rms, mu, sd = fit([k for k, _ in rg], [p for _, p in rg], mu_lo=418, mu_hi=426, sds=[x / 10 for x in range(20, 60)])
        path.append((d['ts'], len(rg), mu, sd, rms))
print('fit frames:', len(path))
if path:
    print('  first %s n=%d centre %.2f sd %.1f rms %.3f' % (hhmm(path[0][0]), path[0][1], path[0][2], path[0][3], path[0][4]))
    print('  last  %s n=%d centre %.2f sd %.1f rms %.3f' % (hhmm(path[-1][0]), path[-1][1], path[-1][2], path[-1][3], path[-1][4]))
    cs = [p[2] for p in path]
    print('  centre min %.2f max %.2f  span %.1f h  (API print 12-22 21:30Z: last fit before it %s)' % (min(cs), max(cs), (path[-1][0] - path[0][0]) / 3600, hhmm(path[-1][0])))
SEED23 = path[0][2] if path else 422.0

# ---------------------------------------------------------------- 2. the two 12-rung seeds now vs level
print('\n== 2. SEEDS vs LAST LEVEL (crude 12-23 vs 12-30; SPR 12-23 vs 12-30)')
def event_rungs(fn):
    d = json.load(open(os.path.join(ROOT, fn)))
    out = {}
    for m in d['markets']:
        k = int(m['ticker'].split('-T')[-1])
        b = m['yes_bid_dollars']; a = m['yes_ask_dollars']
        out[k] = (None if b is None else float(b), None if a is None else float(a), float(m['yes_bid_size_fp'] or 0), float(m['yes_ask_size_fp'] or 0), float(m['last_price_dollars'] or 0))
    return out, d['fetched_at']
c30a, t_a = event_rungs('research/notes/inventory-715-eiacrudew-26dec30-event-20261224.json')
c30b, t_b = event_rungs('research/notes/storage_316_eiacrudew_26dec30_read.json')
for tag, rg, t in (('12-30 crude 04:18Z', c30a, t_a), ('12-30 crude 10:23Z', c30b, t_b)):
    ks = sorted(rg); mids = [(rg[k][0] + rg[k][1]) / 2 for k in ks]
    rms, mu, sd = fit(ks, mids, mu_lo=418, mu_hi=426, sds=[x / 10 for x in range(20, 60)])
    sp = sorted(set(round(rg[k][1] - rg[k][0], 2) for k in ks))
    print('  %s (fetched %s): centre %.2f sd %.1f rms %.4f  spreads %s  sizes bid/ask %s' % (tag, t[:19], mu, sd, rms, sp, sorted(set((rg[k][2], rg[k][3]) for k in ks))))
    if tag.endswith('10:23Z'): SEED30 = mu; SD30 = sd
print('  quotes identical at 04:18Z and 10:23Z (prices only): %s ; sizes differ on: %s' % (all(c30a[k][:2] == c30b[k][:2] for k in c30a), [(k, c30a[k][2:4], c30b[k][2:4]) for k in sorted(c30a) if c30a[k][2:4] != c30b[k][2:4]]))
L1211, D1211 = 422.481, -2.074      # level wk ending 12-11 (422.5 opened; 422.481 from repo note) and its change (-2.074 repo note; page says -2.1)
L1218, D1218 = 423.309, +0.828      # level wk ending 12-18 (repo note, secondary); settled bracket 423 < L <= 424 is connector data
print('  last level at listing: 12-23 event %.3f (chg %+.3f)  |  12-30 event %.3f (chg %+.3f)' % (L1211, D1211, L1218, D1218))
print('  seed centre - last level : %+.2f (12-23)   %+.2f (12-30)' % (SEED23 - L1211, SEED30 - L1218))
print('  seed centre - 422.0      : %+.2f (12-23)   %+.2f (12-30)   <- "anchored at 422" residuals' % (SEED23 - 422.0, SEED30 - 422.0))
print('  seed centre - (last + last change): %+.2f (12-23)   %+.2f (12-30)  <- persistence-of-draw residuals' % (SEED23 - (L1211 + D1211), SEED30 - (L1218 + D1218)))
k_fit = ((SEED23 - L1211) + (SEED30 - L1218)) / 2
print('  best constant offset k (seed = last + k): %+.2f -> residuals %+.2f, %+.2f' % (k_fit, (SEED23 - L1211) - k_fit, (SEED30 - L1218) - k_fit))
print('  -> with n=2 listings "anchored" (rms %.2f) and "last level + constant" (rms %.2f) both fit; they differ only if the level moves far from 422' % (
    math.sqrt(((SEED23 - 422.0) ** 2 + (SEED30 - 422.0) ** 2) / 2), math.sqrt((((SEED23 - L1211) - k_fit) ** 2 + ((SEED30 - L1218) - k_fit) ** 2) / 2)))
print('  strike grid: 12-23 event 417..428 (centre 422.5), 12-30 event 418..429 (centre 423.5): grid follows the level (+1.0 after a +0.8 print) while the 12-30 seed centre moved %+.2f' % (SEED30 - SEED23))

# SPR seeds
spr = {}
for ln in open(os.path.join(ROOT, 'research/notes/storage-314-spr-weekly-2026.csv')):
    p = ln.strip().split(',')
    if len(p) == 2 and p[0][:2] == '20':
        try: spr[p[0]] = float(p[1])
        except ValueError: pass
dts = sorted(spr)
print('  SPR levels: ' + ', '.join('%s %.1f' % (x[5:], spr[x]) for x in dts[-4:]))
s30, ts30 = event_rungs('research/notes/storage_316_sprlvl_26dec30_read.json')
ks = [k for k in sorted(s30) if s30[k][0] is not None and s30[k][1] is not None]
mids = [(s30[k][0] + s30[k][1]) / 2 for k in ks]
rms, mu, sd = fit(ks, mids, mu_lo=250, mu_hi=262, sds=[x / 10 for x in range(3, 30)])
print('  SPR 12-30 (fetched %s): two-sided rungs %s -> centre %.2f sd %.1f; last level %.1f, last draw %+.1f -> persistence level %.1f' % (
    ts30[:19], ks, mu, sd, spr[dts[-1]], spr[dts[-1]] - spr[dts[-2]], 2 * spr[dts[-1]] - spr[dts[-2]]))
print('  -> the SPR seed IS level-aware (persistence of the last draw); the crude seed is not persistence (it sits %.2f below the 12-30 level +last change %.2f)' % (
    SEED30 - (L1218 + D1218), L1218 + D1218))

# ---------------------------------------------------------------- 3. what the close taught: seed vs last-trade ladder, 12-23 event
print('\n== 3. CLOSE EFFICIENCY, KXEIACRUDEW-26DEC23 (one event; 12 rungs are one subject)')
last = {}; res = {}
for ln in open(os.path.join(ROOT, 'research/notes/p8-eia-print-frames-2026-12-23.jsonl')):
    r = json.loads(ln); resp = r['response']
    if r['tool'] == 'get_event_odds' and r['args']['event_ticker'] == 'KXEIACRUDEW-26DEC23' and isinstance(resp, dict) and resp.get('markets') and not last:
        stamp = r['stamp_utc']
        for m in resp['markets']:
            last[int(m['ticker'].split('-T')[-1])] = (float(m['last_price_dollars']), m['yes_bid_dollars'], m['yes_ask_dollars'])
    if r['tool'] == 'get_market' and isinstance(resp, dict) and resp.get('result') in ('yes', 'no') and 'KXEIACRUDEW-26DEC23' in resp['ticker']:
        res[int(resp['ticker'].split('-T')[-1])] = 1.0 if resp['result'] == 'yes' else 0.0
ks = sorted(res)
print('  settled results (get_market status determined): ' + ' '.join('T%d=%s' % (k, 'Y' if res[k] else 'N') for k in ks) + '  -> 423 < level <= 424')
print('  12-rung read at %s (8.5 min before the 15:29Z close): YES bid present on %d of 12 rungs, ask on %d' % (stamp[11:19] + 'Z', sum(last[k][1] is not None for k in ks), sum(last[k][2] is not None for k in ks)))
print('  last-trade prices:  ' + ' '.join('T%d %.2f' % (k, last[k][0]) for k in ks))
core = [k for k in ks if 420 <= k <= 428]
rms, mu, sd = fit(core, [last[k][0] for k in core], mu_lo=418, mu_hi=428, sds=[x / 10 for x in range(3, 60)])
print('  normal fit to last trades on rungs 420..428: centre %.2f sd %.1f rms %.3f (last trades are asynchronous; T417-T419 skipped: stale 0.73-0.98)' % (mu, sd, rms))
CL = mu
def brier(prob): return st.mean((prob[k] - res[k]) ** 2 for k in ks)
seed_p = {k: 1 - Phi((k - SEED23) / 3.44) for k in ks}
last_p = {k: last[k][0] for k in ks}
print('  Brier over the 12 rungs: seed ladder (centre %.2f, sd 3.44) %.4f | last trades %.4f | flat 0.5 %.4f' % (SEED23, brier(seed_p), brier(last_p), brier({k: .5 for k in ks})))
lo, hi = 423.0, 424.0
print('  centre moved seed %.2f -> close %.2f (%+.2f); settled bracket (%.0f, %.0f]: seed missed by %.2f-%.2f, close fit by %.2f-%.2f' % (
    SEED23, CL, CL - SEED23, lo, hi, lo - SEED23, hi - SEED23, max(lo - CL, CL - hi, 0), max(abs(lo - CL), abs(hi - CL))))

# ---------------------------------------------------------------- 4. economics on the real 12-30 book
print('\n== 4. BREAKEVEN FRONTIER on the live 12-30 crude book (read %s): 200 lots per rung per side, 10c spreads, taker fee ceil(0.07*C*P*(1-P)) per order' % t_b[:19])
book = c30b
def best_net(c_f, s_f, lots=200, floor=0.0):
    tot = 0.0; n = 0; bestr = (None, -9)
    for k in sorted(book):
        b, a = book[k][0], book[k][1]
        pf = 1 - Phi((k - c_f) / s_f)
        for side, p_win, px in (('YES', pf, a), ('NO', 1 - pf, 1 - b)):
            fee = fees.kalshi_fee(px, lots)
            net = lots * (p_win - px) - fee
            if net > floor * lots:
                tot += net; n += 1
            if net / lots > bestr[1]: bestr = ('%s T%d @%.2f' % (side, k, px), net / lots)
    return tot, n, bestr
print('  fee for 200 lots: at 0.50 $%.2f (%.2fc/ct), at 0.55 $%.2f, at 0.10 $%.2f; half-spread 5c + fee 1.75c = 6.75c is the hurdle per contract at the touch' % (
    fees.kalshi_fee(.5, 200), fees.kalshi_fee(.5, 200) / 2, fees.kalshi_fee(.55, 200), fees.kalshi_fee(.10, 200)))
print('  seed centre %.2f; m = (true centre) - (seed centre), sd_f = true sd of the weekly print around its centre' % SEED30)
print('  %6s | %s' % ('m', ' | '.join('sd_f %.1f: totalEV$ rungs best(c/ct)' % s for s in (3.8, 5.0, 6.0))))
for m in (0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, -1.0, -2.0, -4.0):
    cells = []
    for s in (3.8, 5.0, 6.0):
        tot, n, b = best_net(SEED30 + m, s)
        cells.append('%8.1f %2d %5.1f %s' % (tot, n, 100 * b[1], (b[0] or '')[:12]))
    print('  %+5.1f | %s' % (m, ' | '.join(cells)))
for s in (3.8, 5.0, 6.0):
    m_star = None
    for i in range(0, 801):
        m = i * 0.01
        if best_net(SEED30 + m, s)[2][1] > 0: m_star = m; break
    m5 = None
    for i in range(0, 801):
        m = i * 0.01
        if best_net(SEED30 + m, s)[2][1] >= 0.05: m5 = m; break
    print('  sd_f %.1f: smallest |centre misfit| with any rung net > 0: %s Mbbl; with a rung net >= 5c/ct: %s Mbbl' % (s, m_star, m5))

# ---------------------------------------------------------------- 5. base rate of a misfit that big (secondary data, see note)
print('\n== 5. HOW OFTEN WOULD |last level - 422.05| EXCEED m* (only matters if the seed were anchored; 2026 weekly changes typed by another researcher from mql5, NOT re-opened by me)')
wk = [-3.832, 3.391, 3.602, -2.295, -3.455, 8.530, -9.014, 15.989, 3.475, 3.824, 6.156, 6.926, 5.451, 3.081, -0.913, 1.925, -6.234, -2.313, -4.306,
      -7.863, -3.327, -7.974, -7.227, -8.263, -6.088, -3.775, 2.998, -1.692, 2.010, -7.167, 2.479, 17.423, 4.405, 0.095, -4.450, -0.391, -0.640,
      2.969, 0.922, -3.186, -8.557, -3.060, -1.892, -0.865, 4.657, 3.380, 1.109, 3.288, 2.362, -2.074]
lv = [0.0] * len(wk); lv[-1] = L1211
for i in range(len(wk) - 2, -1, -1): lv[i] = lv[i + 1] - wk[i + 1]
print('  reconstructed 2026 end-of-week levels (n=%d): min %.1f max %.1f sd %.1f; share within 3 Mbbl of 422.05: %.0f%%; within 6: %.0f%%' % (
    len(lv), min(lv), max(lv), st.pstdev(lv), 100 * sum(abs(x - SEED30) <= 3 for x in lv) / len(lv), 100 * sum(abs(x - SEED30) <= 6 for x in lv) / len(lv)))
print('  -> the level sat outside 422 +- 6 in %d of %d weeks of 2026; a ladder anchored at 422 all year would have been wrong by far more than any spread; with the strike grids following the level, the seed is almost certainly level-aware too. Anchored is a priori improbable.' % (sum(abs(x - SEED30) > 6 for x in lv), len(lv)))
