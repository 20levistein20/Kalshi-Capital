"""P4 forward scorer for OVERREACT-838 (early-lead width of the AAA day-ahead ladders KXAAAGASD / KXDIESELD).

PAPER ONLY, read only. Inputs: the synced ledger through `engine.panel.frames` (same frame dicts as data/snaps),
data/meta/settle_values.json (print per event, field 'v', dollars), the P4 print csv + the saved p8 output (ONLY for the
in-sample reproduction), engine/fees.py (kalshi_fee).  Nothing is written.  Run from the repo root:
    python3 -I research/notes/p4-fwd-838-2026-12-25.py

DEFINITIONS ARE COPIED UNCHANGED from research/notes/p8-838-early-lead-width.py: fit(), the z = (print - centre)/sd statistic,
the V0 / V1 / V2 variants (V0 = per-event mean z^2 over every fitted frame with 12 <= lead < 20 h, the pre-registered
statistic; V1 = first fitted frame at lead >= 12 h; V2 = V0 with sd floor 0.30c), the bracket legs NO@K1 / YES@K2 at the asks,
K2 = both legs >= 25 contracts at the decision frame, one calendar date = one cluster (gas and diesel averaged within the date).

ONLY CHANGES vs the p8 script (nothing else is altered):
  (a) evdate(): the p8 regex hard-codes year '26' and months DEC/NOV; here any 'YYMONDD' suffix parses (forward events can be 2027).
  (b) the forward print comes from data/meta/settle_values.json field 'v' (as the task instructs), NOT from the p4 csv bracket mid.
      The in-sample reproduction still uses the csv bracket mid, exactly as p8 did (section A); a sensitivity row with 'v' is printed.
  (c) frames are read with engine.panel.frames (identical dicts, but does not roll off after 14 days) instead of globbing data/snaps.
  (d) bootstrap is seeded per call (Random(838)) so the output does not depend on call order; n <= 5 stays exhaustive as in p8.
The holiday-week tag (2026-12-25..28: reported separately, never pooled with the other dates) is kept as in the idea file.
"""
import csv, datetime, itertools, json, math, random, re, sys, collections, statistics as st
sys.path.insert(0, '.')
from engine.fees import kalshi_fee
from engine import panel
from statistics import NormalDist
N = NormalDist()
C = 100
FREEZE = datetime.date(2026, 12, 24)          # idea frozen; forward sample = events dated after it, starting D-25
FWD0 = datetime.date(2026, 12, 25)
SER = {'KXAAAGASD': 'gas', 'KXDIESELD': 'diesel'}
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
P8_OUT = 'research/notes/p8-838-early-lead-width.out.txt'

def prints(n):
    r = list(csv.DictReader(open(f'research/notes/p4-aaa-history-2026-12-24/{n}_prints.csv')))
    return {datetime.date.fromisoformat(x['date']): (float(x['lo']), float(x['hi'])) for x in r}
PR = {'KXAAAGASD': prints('gas'), 'KXDIESELD': prints('diesel')}
SV = json.load(open('data/meta/settle_values.json'))

ev = collections.defaultdict(lambda: collections.defaultdict(list))
for d in panel.frames('data'):
    for m in d['markets']:
        if m['series'] in SER and m.get('yb') is not None and m.get('ya') is not None and m.get('strike'):
            ev[(m['series'], m['event'])][d['ts']].append(dict(k=m['strike']['floor'], yb=m['yb'], ya=m['ya'], ybs=m.get('ybs') or 0.0,
                                                               yas=m.get('yas') or 0.0, close=m['close']))
def evdate(e):                                  # change (a)
    mo = re.search(r'-(\d\d)([A-Z]{3})(\d\d)$', e)
    return datetime.date(2000 + int(mo.group(1)), MON[mo.group(2)], int(mo.group(3)))

def fit(rows, floor):                           # unchanged from p8
    pts = [(r['k'], (r['yb'] + r['ya']) / 2) for r in rows if 0.04 < (r['yb'] + r['ya']) / 2 < 0.96 and r['ya'] - r['yb'] <= 0.04]
    if len(pts) < 3: return None
    xs = [N.inv_cdf(1 - m) for _, m in pts]; ys = [k for k, _ in pts]
    mx = sum(xs) / len(xs); my = sum(ys) / len(ys); sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0: return None
    s = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    if s <= 0: return None
    return (my - s * mx) * 100, max(s * 100, floor), len(pts)   # centre c, sd s (cents), rungs used

HOLIDAY = lambda d: datetime.date(2026, 12, 25) <= d <= datetime.date(2026, 12, 28)

def pct(sorted_vals, q):
    i = q * (len(sorted_vals) - 1); lo = int(math.floor(i)); hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (i - lo)
def boot_ci(vals, B=20000):                     # change (d): own seeded rng
    rng = random.Random(838); n = len(vals)
    if n <= 5:
        ms = sorted(sum(c) / n for c in itertools.product(vals, repeat=n))
    else:
        ms = sorted(sum(rng.choice(vals) for _ in range(n)) / n for _ in range(B))
    return pct(ms, 0.05), pct(ms, 0.95)

def frame_ctx(fr):
    return list(fr.values())[0][0]['close']

def frames_of(fr, floor):
    """[(lead_h, c, s, n_rungs, ts)] for every fitted frame with lead >= 12 h, in time order (the fit sees ONE frame only)."""
    close = frame_ctx(fr); out = []
    for ts in sorted(fr):
        lead = (close - ts) / 3600
        r = fit(fr[ts], floor)
        if r and lead >= 12: out.append((lead, r[0], r[1], r[2], ts))
    return out

def stat_event(fr, y, floor, decision_only):
    """p8 variant(): per-event dict, or None. y = print in cents."""
    frames = [(l, c, s, n, y, (y - c) / s) for (l, c, s, n, _) in frames_of(fr, floor)]
    use = frames[:1] if decision_only else [f for f in frames if f[0] < 20]
    if not use: return None
    return dict(z2=st.mean(f[5] ** 2 for f in use), nfr=len(use), lead=use[0][0], c=use[0][1], s=use[0][2], y=y, err=use[0][4] - use[0][1], z=use[0][5])

def bracket(fr):
    """p8 section 3 logic at the decision frame: first fitted frame with lead >= 12 h that has a rung below and above the centre.
    Prices and sizes only: no print is read here."""
    close = frame_ctx(fr)
    for ts in sorted(fr):
        if (close - ts) / 3600 < 12: return None
        r = fit(fr[ts], 0.15)
        if not r: continue
        c, s, n = r
        rows = sorted(fr[ts], key=lambda q: q['k'])
        below = [q for q in rows if q['k'] * 100 <= c]; above = [q for q in rows if q['k'] * 100 > c]
        if not below or not above: continue
        a, b = below[-1], above[0]
        no_ask = 1 - a['yb']; yes_ask = b['ya']; cost = no_ask + yes_ask
        fee = (kalshi_fee(no_ask, C) + kalshi_fee(yes_ask, C)) / C
        hs = ((a['ya'] - a['yb']) + (b['ya'] - b['yb'])) / 4
        imp = (1 - (a['yb'] + a['ya']) / 2) + (b['yb'] + b['ya']) / 2
        return dict(ts=ts, lead=(close - ts) / 3600, c=c, s=s, n=n, K1=a['k'], K2=b['k'], cost=cost, fee=fee, hs=hs, imp=imp,
                    sz1=a['ybs'], sz2=b['yas'], size=min(a['ybs'], b['yas']), wall=fee + 2 * hs)
    return None

# ======================================================================================================================
print('P4 forward scorer, OVERREACT-838. Paper only; read-only; no edge claimed; n is tiny.')
print('Frames via engine.panel.frames; latest frame ts in ledger = %d (%s)' % (
    max(ts for fr in ev.values() for ts in fr), datetime.datetime.fromtimestamp(max(ts for fr in ev.values() for ts in fr), datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')))
evs = sorted(ev, key=lambda k: (evdate(k[1]), k[0]))

# ------------------------------------------------------------------ A. in-sample reproduction against the saved p8 output
print('\n=== A. IN-SAMPLE REPRODUCTION of %s (events dated <= %s, prints = p4 csv bracket mid, as in p8) ===' % (P8_OUT, FREEZE - datetime.timedelta(days=1)))
ins = {}
for (ser, e) in evs:
    ds = evdate(e)
    if ds < FWD0 and ds in PR[ser] and frames_of(ev[(ser, e)], 0.15):   # p8 SCORED rule: print present, a fitted frame at lead >= 12 h
        ins[(ser, ds)] = ev[(ser, e)]
gen = []                                         # lines generated with p8's exact formats
summ = {}
for v, (floor, dec) in {'V0': (0.15, False), 'V1': (0.15, True), 'V2': (0.30, False)}.items():
    res = {}
    for (ser, ds), fr in ins.items():
        lo, hi = PR[ser][ds]; r = stat_event(fr, (lo + hi) / 2 * 100, floor, dec)
        if r: res[(ser, ds)] = r
    gen.append('-- %s --' % v)
    for (ser, ds), r in sorted(res.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        gen.append('  %-6s %s lead %.1fh c=%.2f sd=%.2fc print=%.2f err=%+.2fc z=%+.2f  z2(stat)=%.2f  frames=%d' % (SER[ser], ds, r['lead'], r['c'], r['s'], r['y'], r['err'], r['z'], r['z2'], r['nfr']))
    bydate = collections.defaultdict(list)
    for (ser, ds), r in res.items(): bydate[ds].append((ser, r))
    dates = sorted(bydate); dz2 = [st.mean(r['z2'] for _, r in bydate[d]) for d in dates]
    for d, x in zip(dates, dz2):
        gen.append('  date %s%s: z^2 = %.2f (%s)' % (d, ' [holiday-week, reported separately]' if HOLIDAY(d) else '', x, '+'.join(SER[s_] for s_, _ in bydate[d])))
    vals = [x for d, x in zip(dates, dz2) if not HOLIDAY(d)]
    m = st.mean(vals); lo_, hi_ = boot_ci(vals)
    gen.append('  DATES scored n=%d | date-level mean z^2 = %.2f (sqrt %.2f) | 90%% bootstrap (exhaustive, n<=5) [%.2f, %.2f] | median %.2f' % (len(vals), m, math.sqrt(m), lo_, hi_, st.median(vals)))
    loo = [st.mean(vals[:i] + vals[i + 1:]) for i in range(len(vals))]
    gen.append('  leave-one-date-out means: %s  (smallest = drop the largest date -> %.2f)' % (['%.2f' % x for x in loo], min(loo)))
    summ[v] = dict(res=res, dates=dates, dz2=dz2, mean=m)
# saved lines: section 1 of the p8 out, V0/V1/V2 blocks, minus the two 'gas-only/diesel-only' normal-theory lines (not reproduced here)
saved = open(P8_OUT).read().split('\n')
i0 = saved.index('-- V0 --'); i1 = [i for i, l in enumerate(saved) if l.startswith('=== 2.')][0]
sv_lines = [l for l in saved[i0:i1] if l.strip() and 'gas-only' not in l and 'diesel-only' not in l]
mism = 0
if len(sv_lines) != len(gen): print('  LINE COUNT DIFFERS: saved %d vs reproduced %d' % (len(sv_lines), len(gen)))
for a, b in itertools.zip_longest(sv_lines, gen):
    if a != b:
        mism += 1; print('  MISMATCH\n    saved : %s\n    now   : %s' % (a, b))
print('  compared %d saved lines of p8 section 1 (V0, V1, V2: per-event, per-date, date-level mean+bootstrap, leave-one-out): %d mismatching' % (len(gen), mism))
v0 = summ['V0']
print('  V0 per-event z^2 at 12-20 h:')
for (ser, ds), r in sorted(v0['res'].items(), key=lambda kv: (kv[0][1], kv[0][0])):
    print('    %-6s %s  z^2 = %.4f  (z %+.3f, centre %.2f, sd %.2fc, print %.3f, frames %d)' % (SER[ser], ds, r['z2'], r['z'], r['c'], r['s'], r['y'], r['nfr']))
pooled = st.mean(r['z2'] for r in v0['res'].values())
print('  pooled per-event mean z^2 = %.4f over %d events (idea file: 4.48)  | per-date: %s (idea file: 1.3, 10.1, 0.4) | date-level mean %.4f' % (
    pooled, len(v0['res']), ', '.join('%s %.4f' % (d, x) for d, x in zip(v0['dates'], v0['dz2'])), v0['mean']))
print('  headline match (2-dec for pooled, 1-dec truncated/rounded for per-date as quoted): pooled %s ; per-date %s' % (
    'OK' if round(pooled, 2) == 4.48 else 'MISMATCH', 'OK' if [round(x, 1) for x in v0['dz2']] == [1.3, 10.1, 0.4] or [math.floor(x * 10) / 10 for x in v0['dz2']] == [1.3, 10.1, 0.3] else 'CHECK: %s' % ['%.4f' % x for x in v0['dz2']]))
# K2 baseline in-sample (sizes at the decision frame), reproduced from p8 section 3 logic with the csv print
print('  in-sample K2 sizes at the decision frame (min of NO@K1 bid-side size, YES@K2 ask size), p8 section 3 logic:')
for (ser, ds), fr in sorted(ins.items(), key=lambda kv: (kv[0][1], kv[0][0])):
    b = bracket(fr)
    if b: print('    %-6s %s lead %.1fh K1 %.3f K2 %.3f legs %.1f / %.1f -> min %.1f %s' % (SER[ser], ds, b['lead'], b['K1'], b['K2'], b['sz1'], b['sz2'], b['size'], '>=25' if b['size'] >= 25 else '<25'))
# sensitivity: print definition (csv bracket mid vs settle_values v)
print('  sensitivity (NOT the reproduction): in-sample V0/V1 z^2 with the settle_values print v instead of the csv bracket mid (v must lie in (lo, hi]):')
for (ser, ds), fr in sorted(ins.items(), key=lambda kv: (kv[0][1], kv[0][0])):
    k = 'K:%s-%s' % (ser, ds.strftime('%y%b%d').upper())
    if k not in SV: print('    %-6s %s no settle value' % (SER[ser], ds)); continue
    vv = SV[k]['v']; lo, hi = PR[ser][ds]
    r0 = stat_event(fr, vv * 100, 0.15, False); r1 = stat_event(fr, vv * 100, 0.15, True)
    print('    %-6s %s v=%.4f bracket (%.3f, %.3f] %s | V0 z^2 %.2f (csv mid: %.2f) | V1 z^2 %.2f' % (SER[ser], ds, vv, lo, hi, 'inside' if lo < vv <= hi else 'OUTSIDE', r0['z2'], v0['res'][(ser, ds)]['z2'], r1['z2']))

# ------------------------------------------------------------------ B. forward events: pre-print fit, then (if settled) z
print('\n=== B. FORWARD EVENTS (dated >= %s). Fit uses only frames at or before the decision frame; the print is read AFTER the fit ===' % FWD0)
print('  decision frame (V1 / K1 text) = first frame with a fit that is >= 12 h before the close; "first frame in 12-20 h" is printed too, they can differ')
fwd = {}
pre = {}
nofit = []
for (ser, e) in evs:
    ds = evdate(e)
    if ds < FWD0: continue
    fr = ev[(ser, e)]; close = frame_ctx(fr)
    in_b = [ts for ts in sorted(fr) if 12 <= (close - ts) / 3600 < 20]
    fl = frames_of(fr, 0.15)
    closed = any((close - ts) / 3600 < 12 for ts in fr)     # a frame below 12 h exists -> the bucket cannot grow
    def npass(rows):
        return sum(1 for r in rows if 0.04 < (r['yb'] + r['ya']) / 2 < 0.96 and r['ya'] - r['yb'] <= 0.04)
    if not in_b or not fl or not bracket(fr):
        pre[(ser, ds)] = None
        status = 'EXCLUDED (bucket closed; p8 rule: not scored, not replaced)' if closed else 'NOT YET FITTED (12-20 h bucket still open; a later bucket frame may fit, then it is scored)'
        nofit.append((ser, ds, 'excluded' if closed else 'open'))
        print('  %-6s %s: %d frames in 12-20 h (latest frame lead %.2fh), rungs passing the fit rule per bucket frame %s (need >= 3, plus a rung each side of the centre) -> %s' % (
            SER[ser], ds, len(in_b), (close - max(fr)) / 3600, [npass(fr[t]) for t in in_b], status))
        continue
    first_ts = in_b[0]; bdec = bracket(fr)
    lead, c, s, nr, ts = fl[0]
    pre[(ser, ds)] = dict(ts=ts, lead=lead, c=c, s=s, n=nr)
    note = '' if ts == first_ts else ' [first frame in the bucket (lead %.2fh) did NOT fit: %s; decision frame is the first FITTED one]' % ((close - first_ts) / 3600, '%d rung(s) pass the fit rule' % npass(fr[first_ts]))
    if bdec['ts'] != ts: note += ' [bracket legs are taken from the first fitted frame that has a rung on each side of the centre, lead %.2fh, as in p8 section 3]' % bdec['lead']
    print('  %-6s %s PRE-PRINT fit at frame %s (lead %.2fh, %d rungs): centre %.2fc (= $%.4f) width sd %.2fc | decision frame has bracket K1 %.3f / K2 %.3f, leg sizes NO@K1 %.1f, YES@K2 %.1f -> min %.1f (K2 %s) | ask cost %.3f fee %.3f mid-implied P(outside) %.3f%s' % (
        SER[ser], ds, datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime('%m-%dT%H:%MZ'), lead, nr, c, c / 100, s, bdec['K1'], bdec['K2'], bdec['sz1'], bdec['sz2'], bdec['size'],
        'PASS >=25' if bdec['size'] >= 25 else 'fail <25', bdec['cost'], bdec['fee'], bdec['imp'], note))
    print('         bucket frames fitted so far: %d of %d; frames used by the fit: this one frame only (rungs of one snapshot); frames after the decision frame never enter it' % (len([f for f in fl if f[0] < 20]), len(in_b)))
    # now the print
    key = 'K:%s-%s' % (ser, ds.strftime('%y%b%d').upper())
    sv = SV.get(key)
    if sv is None:
        print('         PENDING: %s not in data/meta/settle_values.json (not guessed)' % key)
        fwd[(ser, ds)] = dict(pending=True, K2=bdec['size'] >= 25, size=bdec['size'], lead=lead)
        continue
    assert sv['ts'] > close, 'settle value must be recorded after the close'
    y = sv['v'] * 100
    r0 = stat_event(fr, y, 0.15, False); r1 = stat_event(fr, y, 0.15, True); r2 = stat_event(fr, y, 0.30, False)
    y1 = bdec['K1'] < sv['v']; y2 = bdec['K2'] < sv['v']          # 'greater' contracts: YES iff print > strike
    out = 1 if ((not y1) or y2) else 0
    print('         SETTLED %s v=%.4f (settle ts %d, close %d): decision-frame z = (%.2f - %.2f)/%.2f = %+.3f  z^2 = %.3f | V0 z^2 (mean over %d fitted 12-20 h frames) = %.3f | V2 (sd floor .30) %.3f | outside bracket paid %d' % (
        key, sv['v'], sv['ts'], close, y, c, s, r1['z'], r1['z2'], r0['nfr'], r0['z2'], r2['z2'], out))
    fwd[(ser, ds)] = dict(pending=False, z=r1['z'], z2v1=r1['z2'], z2=r0['z2'], z2v2=r2['z2'], K2=bdec['size'] >= 25, size=bdec['size'], lead=lead, out=out)

# ------------------------------------------------------------------ B2. D-24 (listed before the freeze; NOT in the forward ledger)
print('\n=== B2. INFORMATION ONLY, NOT IN THE FORWARD LEDGER: D-24 (listed 12-23 13:00Z, before the freeze; p8 recorded its pre-print fit while the print was unknown) ===')
for ser in SER:
    k = [e for (s_, e) in ev if s_ == ser and evdate(e) == FREEZE]
    if not k: print('  %s D-24 not in ledger' % SER[ser]); continue
    fr = ev[(ser, k[0])]; fl = frames_of(fr, 0.15)
    if not fl: print('  %s D-24 no fit' % SER[ser]); continue
    lead, c, s, nr, ts = fl[0]; sv = SV.get(k[0])
    if sv is None: print('  %s D-24 pending' % SER[ser]); continue
    y = sv['v'] * 100; r1 = stat_event(fr, y, 0.15, True); r0 = stat_event(fr, y, 0.15, False)
    print('  %-6s %s decision-frame fit lead %.1fh centre %.2f sd %.2fc (%d rungs) | v=%.4f z=%+.2f V1 z^2=%.2f V0 z^2=%.2f (%d frames) | p8 .out recorded pre-print: %s' % (
        SER[ser], FREEZE, lead, c, s, nr, sv['v'], r1['z'], r1['z2'], r0['z2'], r0['nfr'],
        [l.strip() for l in saved if l.strip().startswith('%s %s decision frame' % (SER[ser], FREEZE))][0].split('->')[0]))

# ------------------------------------------------------------------ C. running forward ledger vs K1 / K2
print('\n=== C. RUNNING FORWARD LEDGER vs K1 / K2 (one date = gas + diesel cluster; holiday-week dates 12-25..12-28 reported separately, never pooled) ===')
def ledger(label, test):
    bydate = collections.defaultdict(list)
    for (ser, ds), r in fwd.items():
        if test(ds): bydate[ds].append((ser, r))
    scored = {d: v for d, v in bydate.items() if all(not r['pending'] for _, r in v)}
    part = {d: v for d, v in bydate.items() if any(not r['pending'] for _, r in v) and d not in scored}
    pend = sorted(d for d in bydate if d not in scored)
    print('  [%s] forward dates with a decision frame: %d (%s); fully scored %d; pending (>=1 twin without a print): %s' % (label, len(bydate), ', '.join(str(d) for d in sorted(bydate)) or '-', len(scored), ', '.join(str(d) for d in pend) or '-'))
    for stat, nm in (('z2', 'V0'), ('z2v1', 'V1'), ('z2v2', 'V2')):
        dz = {d: st.mean(r[stat] for s_, r in v if not r['pending']) for d, v in scored.items()}
        # a date with one scored twin and one pending twin is NOT scored (never score half a cluster)
        print('    %s per date z^2: %s' % (nm, ', '.join('%s %.2f' % (d, dz[d]) for d in sorted(dz)) or '-'))
        if nm == 'V0':
            vals = [dz[d] for d in sorted(dz)]
            if len(vals) >= 3:
                lo_, hi_ = boot_ci(vals)
                print('    V0 date-level mean z^2 = %.2f over %d dates, 90%% date-bootstrap [%.2f, %.2f]' % (st.mean(vals), len(vals), lo_, hi_))
            elif vals: print('    V0 date-level mean z^2 = %.2f over %d date(s); bootstrap interval needs >= 3 dates: NOT computed' % (st.mean(vals), len(vals)))
            else: print('    V0 date-level mean z^2: no scored date yet')
    k2_any = [d for d, v in scored.items() if any(r['K2'] for _, r in v)]; k2_all = [d for d, v in scored.items() if all(r['K2'] for _, r in v)]
    n = len(scored)
    print('    K2 (both ask legs >= 25 at the decision frame), scored dates: on at least one twin %d of %d, on every twin %d of %d; per event (min leg): %s' % (
        len(k2_any), n, len(k2_all), n, {'%s%s' % (SER[s_][:3], d_.day): r['size'] for (s_, d_), r in sorted(fwd.items(), key=lambda kv: (kv[0][1], kv[0][0])) if d_ in scored}))
    allk = {d: v for d, v in bydate.items()}
    print('    K2 informational over ALL forward dates with a decision frame (incl. pending, frame-only): any twin %d of %d, every twin %d of %d; per event (min leg): %s' % (
        sum(any(r['K2'] for _, r in v) for v in allk.values()), len(allk), sum(all(r['K2'] for _, r in v) for v in allk.values()), len(allk),
        {'%s%s' % (SER[s_][:3], d_.day): r['size'] for (s_, d_), r in sorted(fwd.items(), key=lambda kv: (kv[0][1], kv[0][0])) if d_ in allk}))
    return scored
print('  forward events without a decision frame: %s' % (', '.join('%s %s %s' % (SER[a], b, c) for a, b, c in nofit) or '-'))
sc_main = ledger('K1 main sample: non-holiday forward dates', lambda d: not HOLIDAY(d))
sc_hol = ledger('holiday-week forward dates 12-25..12-28, separate', HOLIDAY)
print('  K1 status: NOT armed (armed at 2027-01-20 or the 15th scored date). Forward non-holiday scored dates: %d of 15 (the idea file does not say whether the 3 in-sample dates count toward 15; if they do the clock is %d of 15). No kill/support call is made.' % (len(sc_main), 3 + len(sc_main)))
print('  K1 thresholds for reference: KILL if mean z^2 < 1.3 or 90% lower bound < 1.0; SUPPORTED if mean >= 2.0 and lower bound >= 1.3. K2: kill if fewer than half of scored dates have both legs >= 25.')
print('  Claim: none. A date-level mean of < 3 dates carries no interval; one turn day moves it by several units (in-sample, one date carried 10.1).')
