"""P7 census of KXHORMUZNORM (7-day MA of Hormuz transit calls above 60, by deadline). Paper-only, read-only.

Reads engine.panel.frames('data') (engine-recorded frames from 2026-12-19; NOT the hold-out history, no holdout
argument is passed anywhere), data/meta/rules.json and data/meta/settle_values.json (read only), engine.fees.
Deterministic: every frame is cut at END_TS (fixed below), so later recorder frames do not change the output.
No look-ahead: each statistic at time t uses only frames with ts <= t. No outcome is hard-coded (no KXHORMUZNORM
rung has settled; weekly prints come from settle_values.json, filtered to events that closed before END_TS).
Run: cd /home/claude/kalshi-capital && python3 research/notes/code/p7_hormuznorm_census.py
"""
import sys, json, math, time, calendar, collections, statistics
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, '/home/claude/kalshi-capital')
from engine import panel, fees

D = '/home/claude/kalshi-capital/data'
END_TS = float(calendar.timegm((2027, 1, 1, 5, 50, 0)))   # last frame used: 2027-01-01 05:43Z (fixed cut, for determinism)
SER = 'KXHORMUZNORM'
ET = ZoneInfo('America/New_York')
TRIED = collections.OrderedDict()


def tried(name, n=1):
    TRIED[name] = TRIED.get(name, 0) + n


def T(x):
    return time.strftime('%m-%d %H:%MZ', time.gmtime(x))


def TD(x):
    return time.strftime('%Y-%m-%d %H:%MZ', time.gmtime(x))


def f3(x):
    return 'nan' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x:.3f}'


def median(v):
    v = [x for x in v if x is not None and not (isinstance(x, float) and math.isnan(x))]
    return statistics.median(v) if v else float('nan')


def rank(v):
    o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
            j += 1
        for k in range(i, j + 1):
            r[o[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def pearson(a, b):
    n = len(a)
    if n < 3:
        return float('nan')
    ma, mb = sum(a) / n, sum(b) / n
    sa = math.sqrt(sum((x - ma) ** 2 for x in a)); sb = math.sqrt(sum((x - mb) ** 2 for x in b))
    if sa == 0 or sb == 0:
        return float('nan')
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb)


def spearman(a, b):
    return pearson(rank(a), rank(b)) if len(a) >= 3 else float('nan')


# ---------------------------------------------------------------- load
norm = collections.defaultdict(list)     # rung id -> [row dict]
meta = {}                                # rung id -> last static market dict
ladders = collections.defaultdict(lambda: collections.defaultdict(list))  # series -> event -> [(ts, {K: (yb, ya)}, close)]
frame_ts = []                            # ts of frames holding NORM rows
all_ts = []
cce_count = collections.Counter()
for fr in panel.frames(D):
    ts = fr['ts']
    if ts > END_TS:
        break
    all_ts.append(ts)
    hit = False
    per = collections.defaultdict(dict)
    for m in fr['markets']:
        s = m.get('series')
        if s == SER:
            hit = True
            norm[m['id']].append(dict(ts=ts, yb=m.get('yb'), ya=m.get('ya'), ybs=m.get('ybs') or 0.0, yas=m.get('yas') or 0.0,
                                     nb=m.get('nb'), na=m.get('na'), last=m.get('last'), vol=m.get('vol'), vol24=m.get('vol24'),
                                     oi=m.get('oi'), m=m))
            meta[m['id']] = m
            cce_count[m.get('cce')] += 1
        elif s in ('KXHORMUZWEEKLY', 'KXHORMUZPEAK'):
            K = (m.get('strike') or {}).get('floor')
            if K is not None:
                per[(s, m['event'])][K] = (m.get('yb'), m.get('ya'), m.get('close'))
    if hit:
        frame_ts.append(ts)
    for (s, ev), d in per.items():
        ladders[s][ev].append((ts, d))
N_FR = len(frame_ts)


def short(rid):
    return rid.split('-')[-1]


def deadline(rid):
    """00:00 ET on the 1st of the month in the ticker suffix B<YY><MM><DD>01 (the rule text says 'before <date> (ET)')."""
    s = short(rid)   # B270101
    y, mo = 2000 + int(s[1:3]), int(s[3:5])
    return datetime(y, mo, 1, 0, 0, tzinfo=ET).timestamp()


RUNGS = sorted(norm, key=deadline)
oc = panel.outcomes(D)
print('=' * 100)
print('P7 KXHORMUZNORM census. Frames cut at', TD(END_TS), '| frames in panel up to the cut:', len(all_ts), '| frames with NORM rows:', N_FR,
      '| first', TD(frame_ts[0]), '| last', TD(frame_ts[-1]))
print('NORM rows', sum(len(v) for v in norm.values()), '| rungs', len(RUNGS), '| rungs with a recorded outcome in panel.outcomes():',
      sum(1 for r in RUNGS if r in oc), '| can_close_early (cce) on NORM rows:', dict(cce_count))

# ---------------------------------------------------------------- 1. rule text, rungs
print('\n' + '=' * 100 + '\n1. SETTLEMENT RULE (data/meta/rules.json, verbatim) AND RUNGS')
rules = json.load(open(D + '/meta/rules.json'))
txt = collections.defaultdict(list)
for r in RUNGS:
    txt[rules.get(r)].append(short(r))
tmpl = collections.Counter()
for r in RUNGS:
    t = rules.get(r) or ''
    # strip the date so the template is comparable across rungs
    i = t.find('before ')
    tmpl[t[:i] + 'before <DATE> (ET)' + t[t.find(' (ET)') + 5:]] += 1
print('rule templates (date masked):', len(tmpl))
for t, n in tmpl.items():
    print(f'  [{n} rungs] {t}')
print('sample, verbatim, rung', short(RUNGS[0]), ':', rules.get(RUNGS[0]))
print('rules.json holds one string per rung (no secondary-rule field); every NORM rung has one:', all(isinstance(rules.get(r), str) for r in RUNGS))
print('Readings the text supports (no more): YES iff the 7-day MA is above 60 at some time after the rung\'s Issuance (its own open time) and before 00:00 ET on the date;')
print('   a touch / running-max event. The text has no "otherwise No" clause and no early-resolution clause; the venue flag can_close_early is 1 on all rows.')
print('\nRung table (deadline = 00:00 ET on the date; open/close/exp from the last recorded frame; volume = lifetime contracts in the last frame)')
hdr = f"{'rung':8} {'deadline(UTC)':17} {'open':17} {'close':17} {'exp':17} {'tick':6} {'first quote':12} {'last quote':12} {'frames':>6} {'vol_last':>11} {'vol_in_win':>10} {'oi_last':>10} {'bid_frames':>10}"
print(hdr)
tot_win = 0.0; tot_win_1229 = 0.0
TS_1229 = float(calendar.timegm((2026, 12, 30, 0, 0, 0)))
per_rung_win = {}
for r in RUNGS:
    rows = norm[r]; m = meta[r]
    q = [x for x in rows if x['ya'] is not None or x['yb'] is not None]
    v0 = rows[0]['vol']; v1 = rows[-1]['vol']
    w = (v1 - v0) if v0 is not None and v1 is not None else float('nan')
    rr = [x for x in rows if x['ts'] < TS_1229]
    w1229 = (rr[-1]['vol'] - rr[0]['vol']) if len(rr) > 1 else 0.0
    per_rung_win[r] = w
    tot_win += w; tot_win_1229 += w1229
    print(f"{short(r):8} {TD(deadline(r)):17} {TD(m['open']):17} {TD(m['close']):17} {TD(m['exp']):17} {m['tick']:<6} {T(q[0]['ts']):12} {T(q[-1]['ts']):12} {len(rows):>6} {rows[-1]['vol']:>11,.0f} {w:>10,.0f} {rows[-1]['oi']:>10,.0f} {sum(1 for x in rows if x['yb'] is not None):>10}")
print(f'sum of in-window volume (last vol - first-seen vol, all rungs): {tot_win:,.0f}; up to 12-29 23:59Z: {tot_win_1229:,.0f}  (a rung first seen after 12-19 23:36Z misses its earlier volume)')
print(f'lifetime volume, all rungs (last frame): {sum(norm[r][-1]["vol"] for r in RUNGS):,.0f}; open interest, all rungs: {sum(norm[r][-1]["oi"] for r in RUNGS):,.0f}')
print('\nVolume by UTC day (contracts; per rung: last vol of the day minus last vol of the previous recorded day, first-seen vol as the base):')
days = sorted({time.strftime('%m-%d', time.gmtime(x['ts'])) for r in RUNGS for x in norm[r]})
dv = collections.defaultdict(lambda: collections.defaultdict(float))
for r in RUNGS:
    prev = norm[r][0]['vol']; curd = None; lastv = prev
    for x in norm[r]:
        d = time.strftime('%m-%d', time.gmtime(x['ts']))
        if curd is not None and d != curd:
            dv[curd][r] += lastv - prev; prev = lastv
        curd = d; lastv = x['vol']
    dv[curd][r] += lastv - prev
print(f"{'day':6} {'all rungs':>10} {'Jan-27':>9} {'Apr-27':>8} {'Jul-27':>8} {'Jan-28':>8} {'other':>9}")
for d in days:
    row = dv[d]; tot = sum(row.values())
    g = lambda s: sum(v for r, v in row.items() if short(r) == s)
    sel = g('B270101') + g('B270401') + g('B270701') + g('B280101')
    print(f"{d:6} {tot:10,.0f} {g('B270101'):9,.0f} {g('B270401'):8,.0f} {g('B270701'):8,.0f} {g('B280101'):8,.0f} {tot-sel:9,.0f}")
notional = {}
for r in RUNGS:
    tot = 0.0
    for a, b in zip(norm[r], norm[r][1:]):
        dvol = (b['vol'] or 0.0) - (a['vol'] or 0.0)
        px = b['last'] if b['last'] is not None else (b['ya'] or 0.0)
        if dvol > 0:
            tot += dvol * px
    notional[r] = tot
print(f"Approximate dollars traded in the window = sum over frame steps of (vol step x last price of the later frame): all rungs ${sum(notional.values()):,.0f}; Jan-27 ${notional[RUNGS[0]]:,.0f}; "
      f"Apr-27 ${sum(v for r, v in notional.items() if short(r) == 'B270401'):,.0f}; Jul-27 ${sum(v for r, v in notional.items() if short(r) == 'B270701'):,.0f}; Jan-28 ${sum(v for r, v in notional.items() if short(r) == 'B280101'):,.0f}. "
      f"Contracts in window {tot_win:,.0f}; dollars per contract {sum(notional.values())/tot_win:.3f}")
big = []
for r in RUNGS:
    for a, b in zip(norm[r], norm[r][1:]):
        if (b['vol'] or 0) - (a['vol'] or 0) >= 50000:
            big.append((b['ts'], short(r), (b['vol'] - a['vol']), b['last'], a['yb'], a['ya'], b['yb'], b['ya']))
print('frame steps with a volume step of 50,000 contracts or more (ts, rung, step, last, before yb/ya, after yb/ya):')
for x in big:
    print(f'  {T(x[0])} {x[1]} +{x[2]:,.0f} last {x[3]} | before {x[4]}/{x[5]} | after {x[6]}/{x[7]}')
print('Recorder gap: rungs whose rows stop before the last NORM frame:')
for r in RUNGS:
    if norm[r][-1]['ts'] < frame_ts[-1] - 3600:
        print(f'  {short(r)}: last row {TD(norm[r][-1]["ts"])} (frames missing: {N_FR - len(norm[r])} of {N_FR}); the venue listed it active on the connector at 2027-01-01 05:52Z (one get_market read, quoted in the note)')
late = [r for r in RUNGS if len(norm[r]) < N_FR]
print('rungs with fewer rows than frames (started later or missing frames):', {short(r): N_FR - len(norm[r]) for r in late})
# issuance differences
opens = collections.defaultdict(list)
for r in RUNGS:
    opens[TD(meta[r]['open'])].append(short(r))
print('open time (Issuance) groups:', dict(opens))

# ---------------------------------------------------------------- helpers for quotes
def two_sided(x, min_size=0.0):
    return x['yb'] is not None and x['ya'] is not None and x['ybs'] > min_size and x['yas'] > min_size and x['ya'] > x['yb']


def live_rows(ts_index):
    """Per frame index: {rung: row} for rungs whose deadline has not passed at the frame's ts."""
    out = collections.defaultdict(dict)
    for r in RUNGS:
        dl = deadline(r)
        for x in norm[r]:
            if x['ts'] < dl:
                out[x['ts']][r] = x
    return out


LIVE = live_rows(None)
FT = sorted(LIVE)

# ---------------------------------------------------------------- 2. term structure
print('\n' + '=' * 100 + '\n2. TERM STRUCTURE COHERENCE')
print('Claim tested: YES(earlier deadline) <= YES(later deadline). Violation = bid of earlier YES > ask of later YES (sell YES_i / buy NO_i at 1-yb_i, buy YES_j at ya_j:')
print('payout >= 1 in every state, cost 1 + ya_j - yb_i). Rungs whose deadline has passed at the frame time are excluded. Fee = engine.fees.fee (taker, ceil to the cent per leg per order).')
tried('term: bid_i > ask_j, all pairs, all frames')
cfg = {}
try:
    cfg = json.load(open('/home/claude/kalshi-capital/config/fund.json'))
except Exception:
    pass
viol = []          # (ts, i, j, yb_i, ya_j, size_i, size_j)
closest = []       # (gross, ts, i, j)
pair_frames = 0
mid_inv = 0; mid_pairs = 0
for ts in FT:
    rows = LIVE[ts]
    rs = [r for r in RUNGS if r in rows]
    for a in range(len(rs)):
        for b in range(a + 1, len(rs)):
            i, j = rs[a], rs[b]
            xi, xj = rows[i], rows[j]
            if xi['yb'] is None or xj['ya'] is None:
                continue
            pair_frames += 1
            g = xi['yb'] - xj['ya']
            closest.append((g, ts, i, j))
            if g > 1e-9:
                viol.append((ts, i, j, xi['yb'], xj['ya'], xi['ybs'], xj['yas']))
            if xi['yb'] is not None and xi['ya'] is not None and xj['yb'] is not None and xj['ya'] is not None:
                mid_pairs += 1
                if (xi['yb'] + xi['ya']) / 2 > (xj['yb'] + xj['ya']) / 2 + 1e-9:
                    mid_inv += 1
print(f'frames with NORM rungs: {len(FT)}; (earlier,later) pair-frames with a bid on the earlier rung and an ask on the later: {pair_frames:,}')
print(f'VIOLATIONS (bid_i > ask_j): {len(viol)} pair-frames in {len(set(v[0] for v in viol))} frames; mid inversions (mid_i > mid_j): {mid_inv} of {mid_pairs:,} two-sided pair-frames')
closest.sort(key=lambda x: (-x[0], x[1]))
print('closest approaches, first frame of each distinct (earlier,later) pair (gross = yb_i - ya_j, cents; positive = violation):')
seen = set()
for g, ts, i, j in closest:
    if (i, j) in seen:
        continue
    seen.add((i, j))
    if len(seen) > 6:
        break
    x = LIVE[ts]
    nfr = sum(1 for c in closest if c[2] == i and c[3] == j and abs(c[0] - g) < 1e-9)
    print(f'  {T(ts)} {short(i)} bid {x[i]["yb"]:.3f} (size {x[i]["ybs"]:,.0f}) vs {short(j)} ask {x[j]["ya"]:.3f} (size {x[j]["yas"]:,.0f}) gross {100*g:+.2f}c (same gross in {nfr} frames)')
invs = []
for ts in FT:
    rows = LIVE[ts]; rs = [r for r in RUNGS if r in rows and two_sided(rows[r])]
    for a in range(len(rs)):
        for b in range(a + 1, len(rs)):
            xi, xj = rows[rs[a]], rows[rs[b]]
            if (xi['yb'] + xi['ya']) / 2 > (xj['yb'] + xj['ya']) / 2 + 1e-9:
                invs.append((ts, rs[a], rs[b]))
print('mid inversions (mid_i > mid_j), all frames:', [(T(t), short(i), short(j)) for t, i, j in invs[:12]])
eq = sum(1 for c in closest if abs(c[0]) < 1e-9)
print(f'pair-frames with bid_i == ask_j exactly (locked, zero gross): {eq}; share of pair-frames with gross > -1c: {sum(1 for c in closest if c[0] > -0.0099)/len(closest):.4f}')
best = None
if viol:
    eps = []   # episodes: consecutive frames of the same pair
    byp = collections.defaultdict(list)
    for v in viol:
        byp[(v[1], v[2])].append(v)
    nep = 0
    for p, vs in byp.items():
        vs.sort()
        nep += 1 + sum(1 for a, b in zip(vs, vs[1:]) if b[0] - a[0] > 3700)
    print(f'distinct pairs that ever violated: {len(byp)}; episodes (gaps > 1 h split): {nep}')
    for v in sorted(viol, key=lambda x: -(x[3] - x[4]))[:8]:
        ts, i, j, yb, ya, si, sj = v
        q = min(si, sj)
        mi = meta[i]; mj = meta[j]
        fee_q = fees.fee(cfg, mi, 1 - yb, q) + fees.fee(cfg, mj, ya, q)
        net = q * (yb - ya) - fee_q
        fee_100 = fees.fee(cfg, mi, 1 - yb, 100) + fees.fee(cfg, mj, ya, 100)
        net100 = 100 * (yb - ya) - fee_100
        print(f'  {T(ts)} sell-YES {short(i)} bid {yb:.3f} x {si:,.0f} / buy-YES {short(j)} ask {ya:.3f} x {sj:,.0f}: gross {100*(yb-ya):.2f}c/ct; at q=min size {q:,.0f}: fees ${fee_q:,.2f}, net ${net:,.2f}; at q=100: net ${net100:,.2f}')
    best = True
else:
    print('no violation in any recorded frame, so no lock exists; fee arithmetic at the closest approach:')
    done = set()
    for g, ts, i, j in closest:
        if (i, j) in done:
            continue
        done.add((i, j))
        if len(done) > 3:
            break
        x = LIVE[ts]; yb = x[i]['yb']; ya = x[j]['ya']
        out = []
        for q in (1, 100, min(x[i]['ybs'], x[j]['yas'])):
            fq = fees.fee(cfg, meta[i], 1 - yb, q) + fees.fee(cfg, meta[j], ya, q)
            out.append(f'q={q:,.0f}: gross ${q*g:,.2f} fees ${fq:,.2f} net ${q*g-fq:,.2f}')
        print(f'  {T(ts)} {short(i)}/{short(j)} gross {100*g:+.2f}c/ct | ' + ' | '.join(out))
    # near-lock: the fee-inclusive net of the best closest approach is negative by construction
# crossed or equal quotes within one rung
cross = sum(1 for r in RUNGS for x in norm[r] if x['yb'] is not None and x['ya'] is not None and x['yb'] >= x['ya'])
print('crossed/locked quotes inside one rung (yb >= ya):', cross)
print('NO-side identity nb == 1 - ya in every row:', all(abs(x['nb'] - (1 - x['ya'])) < 1e-9 for r in RUNGS for x in norm[r] if x['nb'] is not None and x['ya'] is not None),
      '| na == 1 - yb:', all(abs(x['na'] - (1 - x['yb'])) < 1e-9 for r in RUNGS for x in norm[r] if x['na'] is not None and x['yb'] is not None))

# ---- hazard shape
print('\nHazard implied between deadlines. F = mid of a two-sided rung; h = (F_j - F_i)/(1 - F_i) over gap g days; monthly-equivalent hm = 1-(1-h)^(30.4375/g).')
print('Band: h_lo = (yb_j - ya_i)/(1 - ya_i), h_hi = (ya_j - yb_i)/(1 - yb_i) (worst case inside the quotes). First interval = frame time -> first deadline is not used in the shape stats.')
tried('hazard: monthly-equivalent per interval, 13 daily snapshots')


def hm_of(h, g):
    if h is None:
        return None
    if h >= 1:
        return 1.0
    if h <= 0:
        return h * 30.4375 / g   # linear scaling keeps the sign (a non-positive hazard)
    return 1 - (1 - h) ** (30.4375 / g)


def snapshot_at(ts_cut, tol=2700.0):
    c = [t for t in FT if t <= ts_cut and ts_cut - t <= tol]
    return c[-1] if c else None


DAY0 = float(calendar.timegm((2026, 12, 20, 0, 0, 0)))
BOUNDS = [DAY0 + 86400 * k for k in range(13)]     # 12-20 00Z ... 01-01 00Z
SNAPS = [(b, snapshot_at(b)) for b in BOUNDS]
END_FR = FT[-1]


def hazards(ts):
    rows = LIVE[ts]
    vr = [r for r in RUNGS if r in rows and two_sided(rows[r])]
    out = []
    for k in range(len(vr)):
        j = vr[k]; xj = rows[j]; Fj = (xj['yb'] + xj['ya']) / 2
        if k == 0:
            i = None; Fi = 0.0; g = (deadline(j) - ts) / 86400.0; lo_i = hi_i = 0.0
            h = Fj; lo = xj['yb']; hi = xj['ya']
        else:
            i = vr[k - 1]; xi = rows[i]; Fi = (xi['yb'] + xi['ya']) / 2
            g = (deadline(j) - deadline(i)) / 86400.0
            h = (Fj - Fi) / (1 - Fi); lo = (xj['yb'] - xi['ya']) / (1 - xi['ya']); hi = (xj['ya'] - xi['yb']) / (1 - xi['yb'])
        out.append(dict(j=j, i=i, F=Fj, g=g, h=h, hm=hm_of(h, g), lo=hm_of(lo, g), hi=hm_of(hi, g), t_to=(deadline(j) - ts) / 86400.0,
                        spread=xj['ya'] - xj['yb']))
    return out


def show_h(ts, label):
    hz = hazards(ts)
    print(f'\n  snapshot {label} (frame {TD(ts)}): rungs used {len(hz)}')
    print(f"  {'interval':>16} {'F(mid)':>7} {'gap_d':>6} {'h':>8} {'hm %/mo':>8} {'band lo':>8} {'band hi':>8} {'cum avg %/mo':>12}")
    for x in hz:
        lab = ('now->' if x['i'] is None else short(x['i']) + '->') + short(x['j'])
        cum = (-math.log(1 - x['F']) / (x['t_to'] / 30.4375)) if 0 < x['F'] < 1 else float('nan')
        print(f"  {lab:>16} {x['F']:7.4f} {x['g']:6.0f} {x['h']:8.4f} {100*x['hm']:8.2f} {100*x['lo']:8.2f} {100*x['hi']:8.2f} {100*cum:12.2f}")
    return hz


for b, ts in (SNAPS[0], SNAPS[6], (END_TS, END_FR)):
    if ts:
        show_h(ts, T(b) if b != END_TS else 'END')
# aggregate over daily snapshots
agg = collections.defaultdict(list); kinks = 0; neg = 0; tot_int = 0; rhos = []; kink_detail = collections.Counter()
for b, ts in SNAPS:
    if ts is None:
        continue
    hz = hazards(ts)[1:]      # drop frame->first deadline
    hzs = hz
    for a in hzs:
        agg[(short(a['i']) + '->' + short(a['j']))].append(a['hm'])
        tot_int += 1
        if a['hi'] < 0:
            neg += 1
    for a, c in zip(hzs, hzs[1:]):
        if c['lo'] > a['hi'] or c['hi'] < a['lo']:
            kinks += 1; kink_detail[short(c['i']) + '->' + short(c['j'])] += 1
    if len(hzs) >= 5:
        rhos.append(spearman([x['t_to'] for x in hzs], [x['hm'] for x in hzs]))
print('\nAggregate over the 13 daily 00Z snapshots (intervals from Jan-27 onward, each interval only between two-sided rungs):')
print(f"  {'interval':>14} {'n':>3} {'median hm %/mo':>15} {'min':>7} {'max':>7}")
for k in sorted(agg, key=lambda s: s):
    v = agg[k]
    print(f'  {k:>14} {len(v):>3} {100*median(v):15.2f} {100*min(v):7.2f} {100*max(v):7.2f}')
print(f'  intervals where the whole band (h_hi) is below 0 (a genuine inversion inside the quotes): {neg} of {tot_int}')
print(f'  adjacent-interval KINKS (bands do not overlap, i.e. hazard change larger than the quotes allow): {kinks} of {max(1, tot_int)} adjacent pairs; by interval: {dict(kink_detail)}')
print(f'  Spearman(hm, horizon) per snapshot: median {median(rhos):.2f}, min {min(rhos):.2f}, max {max(rhos):.2f} over {len(rhos)} snapshots (positive = hazard rises with horizon = back-loaded; negative = front-loaded)')
print('  n_eff: the 13 snapshots are one static curve observed daily (quotes change by 0-2 ticks), not 13 independent curves.')

# ---------------------------------------------------------------- 3. quote and book
print('\n' + '=' * 100 + '\n3. QUOTE AND BOOK (per rung, all frames before the rung\'s deadline)')
print("NO book: the recorder stores only YES bid/ask with sizes; NO bid = 1 - YES ask (size = YES ask size) and NO ask = 1 - YES bid (size = YES bid size) by the identity checked above, so 'NO two-sided' == 'YES two-sided'.")
print(f"{'rung':8} {'n':>4} {'%bid':>6} {'%ask':>6} {'%2sided':>8} {'%2s>=100':>9} {'spr med c':>9} {'spr p10':>7} {'spr p90':>7} {'bidsz med':>10} {'bidsz p10':>9} {'asksz med':>10} {'asksz p10':>9} {'1st half %2s':>12} {'2nd half %2s':>12}")
book = {}
for r in RUNGS:
    rows = [x for x in norm[r] if x['ts'] < deadline(r)]
    n = len(rows)
    hb = sum(1 for x in rows if x['yb'] is not None and x['ybs'] > 0)
    ha = sum(1 for x in rows if x['ya'] is not None and x['yas'] > 0)
    ts2 = [x for x in rows if two_sided(x)]
    ts2b = [x for x in rows if two_sided(x, 100.0)]
    spr = sorted(100 * (x['ya'] - x['yb']) for x in ts2)
    bs = sorted(x['ybs'] for x in ts2); as_ = sorted(x['yas'] for x in ts2)
    mid = len(rows) // 2
    h1 = sum(1 for x in rows[:mid] if two_sided(x)) / max(1, mid); h2 = sum(1 for x in rows[mid:] if two_sided(x)) / max(1, n - mid)

    def pct(v, p):
        return v[min(len(v) - 1, int(p * len(v)))] if v else float('nan')
    book[r] = dict(two=len(ts2) / n)
    print(f"{short(r):8} {n:>4} {100*hb/n:6.1f} {100*ha/n:6.1f} {100*len(ts2)/n:8.1f} {100*len(ts2b)/n:9.1f} {median(spr):9.2f} {pct(spr,0.1):7.2f} {pct(spr,0.9):7.2f} {median(bs):10,.0f} {pct(bs,0.1):9,.0f} {median(as_):10,.0f} {pct(as_,0.1):9,.0f} {100*h1:12.1f} {100*h2:12.1f}")
allrows = [x for r in RUNGS for x in norm[r] if x['ts'] < deadline(r)]
print(f'all rung-frames: {len(allrows):,}; two-sided (bid and ask, sizes > 0): {100*sum(1 for x in allrows if two_sided(x))/len(allrows):.1f}%; no YES bid: {100*sum(1 for x in allrows if x["yb"] is None)/len(allrows):.1f}%')
nb_days = collections.defaultdict(lambda: [0, 0])
for r in RUNGS:
    for x in norm[r]:
        if x['ts'] < deadline(r):
            d = time.strftime('%m-%d', time.gmtime(x['ts']))
            nb_days[d][0] += 1; nb_days[d][1] += 1 if two_sided(x) else 0
print('two-sided share of rung-frames by UTC day:', {d: round(100 * v[1] / v[0], 1) for d, v in sorted(nb_days.items())})
print('\nOne-sided episodes (frames with no YES bid), by rung, first/last frame and count:')
for r in RUNGS:
    nob = [x for x in norm[r] if x['ts'] < deadline(r) and x['yb'] is None]
    if nob:
        print(f'  {short(r)}: {len(nob)} frames, {T(nob[0]["ts"])} .. {T(nob[-1]["ts"])}')

# ---- mid path
print('\n' + '-' * 100 + '\nMid path: last two-sided frame at or before 00:00Z (within 45 min) of each UTC day; Jan-27 has no bid after 12-27 so its mid is nan there.')
tried('path: 15 rungs x (net, efficiency, lag-1 autocorr, max-day share) classification', len(RUNGS))
hdr = f"{'rung':8}" + ''.join(f'{time.strftime("%d", time.gmtime(b)):>6}' for b in BOUNDS) + f"{'END':>7}"
print('day of month (00Z) ->')
print(hdr)
paths = {}
for r in RUNGS:
    vals = []
    for b, ts in SNAPS:
        x = LIVE[ts].get(r) if ts else None
        vals.append((x['yb'] + x['ya']) / 2 if x and two_sided(x) else float('nan'))
    xe = LIVE[END_FR].get(r)
    endv = (xe['yb'] + xe['ya']) / 2 if xe and two_sided(xe) else float('nan')
    paths[r] = vals
    print(f'{short(r):8}' + ''.join(f'{100*v:6.1f}' if not math.isnan(v) else f'{"nan":>6}' for v in vals) + (f'{100*endv:7.1f}' if not math.isnan(endv) else f'{"nan":>7}'))
print('(mid in cents)')
print('\nDaily change in mid (cents) between consecutive snapshots:')
print(f"{'rung':8}" + ''.join(f'{time.strftime("%d", time.gmtime(b)):>6}' for b in BOUNDS[1:]))
changes = {}
for r in RUNGS:
    p = paths[r]; d = []
    for a, b in zip(p, p[1:]):
        d.append(b - a if not (math.isnan(a) or math.isnan(b)) else float('nan'))
    changes[r] = d
    print(f'{short(r):8}' + ''.join(f'{100*v:6.1f}' if not math.isnan(v) else f'{"nan":>6}' for v in d))
# curve-level index: equal-weight mean daily change over rungs with a valid change that day (Mar-27 .. Jan-29, Jan-27 excluded: one-sided)
idx = []
for k in range(len(BOUNDS) - 1):
    v = [changes[r][k] for r in RUNGS if short(r) not in ('B270101',) and not math.isnan(changes[r][k])]
    idx.append((sum(v) / len(v), len(v)) if v else (float('nan'), 0))
print('\nCurve-level index: equal-weight mean daily change (cents) across rungs Feb-27..Jan-29 with a valid change that day, and how many rungs:')
print('   ' + ' '.join(f'{time.strftime("%d", time.gmtime(b)):>6}' for b in BOUNDS[1:]))
print('   ' + ' '.join(f'{100*a:6.2f}' if not math.isnan(a) else '   nan' for a, n in idx))
print('   ' + ' '.join(f'{n:6d}' for a, n in idx))
idx_chg = [a for a, n in idx]
print(f'   cumulative over the window {100*sum(a for a in idx_chg if not math.isnan(a)):+.2f}c; days < 0: {sum(1 for a in idx_chg if a < -1e-9)}, > 0: {sum(1 for a in idx_chg if a > 1e-9)}, = 0: {sum(1 for a in idx_chg if abs(a) <= 1e-9)}; first 6 days {100*sum(a for a in idx_chg[:6] if not math.isnan(a)):+.2f}c, last 6 days {100*sum(a for a in idx_chg[6:] if not math.isnan(a)):+.2f}c')
tried('path: curve-level index', 1)
# the Jun-27 thin-bid check
jr = [r for r in RUNGS if short(r) == 'B270601'][0]
print('\nJun-27 rung around its 12-26 drop (frame, yb x size, ya x size):')
for x in norm[jr]:
    if calendar.timegm((2026, 12, 25, 22, 0, 0)) <= x['ts'] <= calendar.timegm((2026, 12, 26, 2, 0, 0)):
        print(f"   {T(x['ts'])} {x['yb']} x {x['ybs']:,.0f} | {x['ya']} x {x['yas']:,.0f}")
print('\nPath classification (pre-declared rule: TREND if |net| >= 3c and |net|/sum|d| >= 0.6; JUMP if one day is >= 50% of sum d^2 and |d| >= 3c;')
print('   otherwise INSIDE-SPREAD/NOISE if every |d| <= the median spread; lag-1 autocorr of d < -0.3 with n >= 8 = mean-reverting/bounce):')
print(f"{'rung':8} {'n_d':>4} {'net c':>7} {'sum|d| c':>9} {'eff':>5} {'max|d| c':>8} {'maxshare':>8} {'ac1':>6} {'med spr c':>9}  class")
klass = {}
for r in RUNGS:
    d = [x for x in changes[r] if not math.isnan(x)]
    vals = [v for v in paths[r] if not math.isnan(v)]
    if len(d) < 6:
        print(f'{short(r):8} {len(d):>4}   too few valid daily changes (two-sided mids missing)'); klass[r] = 'n/a'; continue
    net = vals[-1] - vals[0]; tv = sum(abs(x) for x in d); eff = abs(net) / tv if tv > 0 else float('nan')
    ss = sum(x * x for x in d); mx = max(abs(x) for x in d); ms = max(x * x for x in d) / ss if ss > 0 else float('nan')
    ac = pearson(d[:-1], d[1:]) if len(d) >= 8 else float('nan')
    spr = [x['ya'] - x['yb'] for x in norm[r] if two_sided(x) and x['ts'] < deadline(r)]
    sm = median(spr)
    if abs(net) >= 0.03 and eff >= 0.6:
        c = 'TREND'
    elif ms >= 0.5 and mx >= 0.03:
        c = 'JUMP'
    elif mx <= sm + 1e-9 and (math.isnan(ac) or ac >= -0.3):
        c = 'INSIDE-SPREAD (no move beyond one spread)'
    elif mx <= sm + 1e-9:
        c = 'INSIDE-SPREAD, bounce-like (ac1<-0.3)'
    else:
        c = 'DRIFT/MIXED'
    klass[r] = c
    print(f'{short(r):8} {len(d):>4} {100*net:7.2f} {100*tv:9.2f} {eff:5.2f} {100*mx:8.2f} {ms:8.2f} {ac:6.2f} {100*sm:9.2f}  {c}')
# frame-level moves
print('\nFrame-level mid moves (consecutive two-sided frames of one rung) of 1.5c or more:')
flags = []
for r in RUNGS:
    prev = None
    for x in norm[r]:
        if x['ts'] >= deadline(r) or not two_sided(x):
            continue
        mid = (x['yb'] + x['ya']) / 2
        if prev is not None and abs(mid - prev[1]) >= 0.015 - 1e-12:
            flags.append((r, prev[0], x['ts'], prev[1], mid))
        prev = (x['ts'], mid)
for r, t0, t1, a, b in flags:
    print(f'  {short(r)}: {T(t0)} -> {T(t1)}  {100*a:.1f}c -> {100*b:.1f}c  ({100*(b-a):+.1f}c, frame gap {(t1-t0)/60:.0f} min)')
print(f'  {len(flags)} moves; the largest |move| in any frame pair: {100*max([abs(b-a) for _,_,_,a,b in flags] or [0]):.1f}c; spreads of those rungs are 1-2c, so these are one-tick shifts of the mid')
tried('jump dating: frame-level moves >= 1.5c vs weekly/PEAK centre', len(flags))

# ---------------------------------------------------------------- 4. weekly ladder centre and PEAK
print('\n' + '=' * 100 + '\n4. HORMUZ WEEKLY / PEAK LADDER CENTRE AND THE NORM RUNGS')
sv = json.load(open(D + '/meta/settle_values.json'))
prints = {k: v['v'] for k, v in sv.items() if v.get('series') in ('KXHORMUZWEEKLY', 'KXHORMUZPEAK') and v['close'] <= END_TS}


def centre(d, ts):
    """Implied mean = lo + sum over integer K in [lo, hi) of P(X > K), P from the mid of two-sided rungs, linear in K between quoted rungs, >= 4 rungs."""
    q = {K: (v[0] + v[1]) / 2 for K, v in d.items() if v[0] is not None and v[1] is not None and v[1] > v[0]}
    if len(q) < 4:
        return None
    ks = sorted(q); lo, hi = ks[0], ks[-1]; tot = 0.0
    for K in range(int(lo), int(hi)):
        a = max(k for k in ks if k <= K); b = min(k for k in ks if k >= K)
        p = q[a] if a == b else q[a] + (q[b] - q[a]) * (K - a) / (b - a)
        tot += p
    return lo + tot


cent = {}   # (series, event) -> [(ts, centre, close)]
for s in ('KXHORMUZWEEKLY', 'KXHORMUZPEAK'):
    for ev, fl in ladders[s].items():
        out = []
        for ts, d in fl:
            c = centre({K: v for K, v in d.items()}, ts)
            if c is not None:
                out.append((ts, c, list(d.values())[0][2]))
        cent[(s, ev)] = out
print("Reproduction check against the 12-29 freeze note (KXHORMUZWEEKLY-27JAN03 implied mean 17.89 at frame 12-29 19:13Z):")
c = [x for x in cent[('KXHORMUZWEEKLY', 'K:KXHORMUZWEEKLY-27JAN03')] if abs(x[0] - calendar.timegm((2026, 12, 29, 19, 13, 0))) < 900]
print('  this script:', [(T(x[0]), round(x[1], 2)) for x in c])
print('\nCentre per event (transit calls, weekly sum / highest single day), first valid frame, 2026-12-29 00Z-ish, and last frame before the cut; print if settled before the cut:')
for (s, ev), v in sorted(cent.items()):
    if not v:
        continue
    pr = prints.get(ev)
    print(f'  {ev:32} first {T(v[0][0])} {v[0][1]:6.2f} | last {T(v[-1][0])} {v[-1][1]:6.2f} | frames {len(v):>4} | print {pr}')
wk_prints = sorted((v['close'], v['v']) for k, v in sv.items() if v.get('series') == 'KXHORMUZWEEKLY' and v['close'] <= END_TS)
print('Weekly prints settled by the cut (close UTC, calls, calls/7 = daily MA over that week if PortWatch counts match):', [(TD(c), p, round(p / 7, 2)) for c, p in wk_prints])

# NORM moves vs centre moves, frame level
tried('base rate of centre moves >= 0.5 per frame pair (weekly)')
fr_moves = []
for (s, ev), v in cent.items():
    if s != 'KXHORMUZWEEKLY':
        continue
    for a, b in zip(v, v[1:]):
        if b[0] - a[0] < 5400:
            fr_moves.append((b[0], b[1] - a[1], ev))
big = [m for m in fr_moves if abs(m[1]) >= 0.5]
print(f'\nweekly-centre frame-pair moves: {len(fr_moves)}; of them |move| >= 0.5 calls: {len(big)} ({100*len(big)/max(1,len(fr_moves)):.1f}%); that is the base rate any NORM move is compared with.')
print('Jump dating: each flagged NORM move (above) with the weekly centre change of every open event over the pair window, the 2 h before and the 2 h after:')
print(f"{'rung':7} {'NORM pair':22} {'dNORM c':>7} | weekly-centre change (calls) before 2h / in pair / after 2h, per open event | centre moved first?")


def cchg(v, t0, t1):
    a = [x for x in v if x[0] <= t0]; b = [x for x in v if x[0] <= t1]
    if not a or not b:
        return None
    return b[-1][1] - a[-1][1]


first_cnt = 0; same_cnt = 0; after_cnt = 0; none_cnt = 0
for r, t0, t1, a, b in flags:
    parts = []; any_before = False; any_in = False; any_after = False
    for (s, ev), v in sorted(cent.items()):
        if s != 'KXHORMUZWEEKLY' or not v or v[0][0] > t0 or v[-1][0] < t1:
            continue
        bef = cchg(v, t0 - 7200, t0); inn = cchg(v, t0, t1); aft = cchg(v, t1, t1 + 7200)
        parts.append(f'{ev[-6:]}: {bef if bef is not None else float("nan"):+.2f}/{inn if inn is not None else float("nan"):+.2f}/{aft if aft is not None else float("nan"):+.2f}')
        any_before |= bef is not None and abs(bef) >= 0.5
        any_in |= inn is not None and abs(inn) >= 0.5
        any_after |= aft is not None and abs(aft) >= 0.5
    tag = 'before' if any_before and not any_in else ('same pair' if any_in else ('after' if any_after else 'no centre move >= 0.5'))
    first_cnt += tag == 'before'; same_cnt += tag == 'same pair'; after_cnt += tag == 'after'; none_cnt += tag.startswith('no')
    print(f'{short(r):7} {T(t0)}->{T(t1)[6:]:>6} {100*(b-a):+7.1f} | {" ; ".join(parts) if parts else "no open weekly ladder"} | {tag}')
print(f'summary of {len(flags)} NORM moves: centre moved >= 0.5 first {first_cnt}, in the same pair {same_cnt}, only after {after_cnt}, no centre move in the window {none_cnt}')

# daily lead/lag
print('\nDaily lead/lag: Spearman of d(NORM mid)[day t] against d(centre)[day t-L] for the front weekly ladder (same event at both snapshots) and PEAK; L=+1 means the centre moved a day earlier.')
tried('lead/lag: {Apr,Jul,Jan-28,curve index} x {WEEKLY,PEAK} x L in {-1,0,+1}', 24)
pairs_dates = [ts for _, ts in SNAPS]


def daily_centre_changes(series):
    out = []   # per day index k (change from snapshot k to k+1): value or nan
    for k in range(len(SNAPS) - 1):
        t0, t1 = SNAPS[k][1], SNAPS[k + 1][1]
        best = float('nan')
        if t0 is not None and t1 is not None:
            cands = []
            for (s, ev), v in cent.items():
                if s != series or not v:
                    continue
                a = [x for x in v if x[0] <= t0]; b = [x for x in v if x[0] <= t1]
                if a and b and a[-1][2] is not None and a[-1][0] >= t0 - 2700 and b[-1][0] >= t1 - 2700:
                    cands.append((a[-1][2], b[-1][1] - a[-1][1]))   # (close, change): front = earliest close
            if cands:
                best = sorted(cands)[0][1]
        out.append(best)
    return out


print('  daily change in the front ladder centre (calls), snapshots 12-20 .. 01-01:')
for s in ('KXHORMUZWEEKLY', 'KXHORMUZPEAK'):
    dc = daily_centre_changes(s)
    print(f'   {s:15}', ' '.join(f'{x:+5.2f}' if not math.isnan(x) else '  nan' for x in dc))
res_ll = {}
for s in ('KXHORMUZWEEKLY', 'KXHORMUZPEAK'):
    dc = daily_centre_changes(s)
    for rn in ('B270401', 'B270701', 'B280101', 'INDEX'):
        dm = idx_chg if rn == 'INDEX' else changes[[r for r in RUNGS if short(r) == rn][0]]
        for L in (-1, 0, 1):
            xs, ys = [], []
            for k in range(len(dm)):
                kc = k - L
                if 0 <= kc < len(dc) and not math.isnan(dm[k]) and not math.isnan(dc[kc]):
                    xs.append(dc[kc]); ys.append(dm[k])
            nz = sum(1 for y in ys if abs(y) > 1e-9)
            rho = spearman(xs, ys) if len(xs) >= 6 and nz >= 3 else float('nan')
            res_ll[(s, rn, L)] = (len(xs), nz, rho)
print(f"  {'centre':15} {'rung':7} {'L':>3} {'n days':>6} {'n d!=0':>6} {'spearman':>9}")
for k, (n, nz, rho) in res_ll.items():
    print(f'  {k[0]:15} {k[1]:7} {k[2]:+3d} {n:>6} {nz:>6} {f3(rho):>9}')
print('  decision rule fixed before the run: "lead" needs |rho| >= 0.80 (Bonferroni over 24 cells at n about 12) AND >= 20 independent weekly events; with 3 weekly events in the window the best verdict is "cannot tell".')
ev_ind = len([1 for (s, ev), v in cent.items() if s == 'KXHORMUZWEEKLY' and v])
print(f'  independent weekly events with a centre in the window: {ev_ind}; weekly prints available: {len(wk_prints)}. Daily centre changes inside one event are the week filling up with recorded days, not 12 independent signals.')

# ---------------------------------------------------------------- 5. arithmetic
print('\n' + '=' * 100 + '\n5. WHAT THE WEEKLY LADDER CAN SAY ABOUT THE 60 THRESHOLD (arithmetic only; no forecast)')
wkc = [(ev, v) for (s, ev), v in cent.items() if s == 'KXHORMUZWEEKLY' and v]
ev_front = sorted(wkc, key=lambda x: x[1][-1][2] or 0)
print('Units: the weekly ladder is the SUM of daily transit calls over 7 days (title: "more than N transit calls ... from Dec 14 to Dec 20"); the NORM threshold is the 7-day moving AVERAGE above 60.')
print('If both count the same PortWatch daily series (not verified here), a weekly sum S is a 7-day MA of S/7; 60 corresponds to a weekly sum of 420.')
ev, v = [x for x in ev_front if x[1][-1][0] >= END_FR - 5400][0]
cnow = v[-1][1]; ma = cnow / 7.0
top = max(K for K in [m for m in [k for k in ladders['KXHORMUZWEEKLY'][ev][-1][1]]])
print(f'Front weekly event at END ({ev}, frame {T(v[-1][0])}): implied centre {cnow:.2f} calls -> MA about {ma:.2f} per day; highest listed weekly rung {top:.0f} calls ({top/7:.2f}/day); 60/day needs x{60/ma:.1f} the current MA; a weekly sum of 420 is {420/top:.1f}x the top rung.')
pk = [(e2, v2) for (s2, e2), v2 in cent.items() if s2 == 'KXHORMUZPEAK' and v2 and v2[-1][0] >= END_FR - 5400]
pktop = max(ladders['KXHORMUZPEAK'][pk[0][0]][-1][1]) if pk else float('nan')
print(f'Highest listed PEAK (single-day) rung at END: {pktop:.0f} calls in a day (60/day is {60/pktop:.1f}x that); PEAK centre {pk[0][1][-1][1]:.2f}.' if pk else 'no PEAK ladder at END')
print(f'So the weekly ladder has no rung within a factor of {420/top:.1f} of the NORM threshold (weekly 420 vs top rung {top:.0f}): it measures the level today, not the recovery.')
print(f"\nRequired path to touch 60 by each deadline from END ({TD(END_FR)}), starting at MA {ma:.2f}/day (arithmetic of the requirement, not a forecast):")
print(f"{'rung':8} {'days left':>9} {'YES mid':>8} {'YES bid/ask':>12} {'doubling time d (const exp)':>28} {'ramp +MA/day per week (linear)':>32}")
for r in RUNGS:
    x = LIVE[END_FR].get(r)
    if not x:
        continue
    dleft = (deadline(r) - END_FR) / 86400.0
    dt = dleft * math.log(2) / math.log(60 / ma)
    ramp = (60 - ma) / (dleft / 7.0)
    md = (x['yb'] + x['ya']) / 2 if two_sided(x) else float('nan')
    print(f"{short(r):8} {dleft:9.0f} {100*md:8.2f} {('%s/%s' % ((f'{100*x['yb']:.1f}' if x['yb'] is not None else '-'), f'{100*x['ya']:.1f}')):>12} {dt:28.1f} {ramp:32.2f}")
print('\nWeekly level through the window (front-event centre at each 00Z snapshot; the week resets at each event roll):')
for b, ts in SNAPS:
    if ts is None:
        continue
    best = None
    for (s, ev), vv in cent.items():
        if s != 'KXHORMUZWEEKLY' or not vv:
            continue
        a = [x for x in vv if x[0] <= ts]
        if a and a[-1][0] >= ts - 2700 and a[-1][2] and a[-1][2] > ts:
            if best is None or a[-1][2] < best[2]:
                best = (ev, a[-1][1], a[-1][2])
    if best:
        print(f'  {T(ts)} front event {best[0][-8:]} centre {best[1]:6.2f} (MA {best[1]/7:.2f}/day, hours to close {(best[2]-ts)/3600:6.1f})')
print('Prints (calls -> MA/day): ' + '; '.join(f'{p:.0f} -> {p/7:.2f}' for c, p in wk_prints) + f'; front open week now {cnow:.2f} -> {ma:.2f}. Weeks seen: {len(wk_prints)} settled, 1 open. Direction of the level over the three weeks: ' + ('down' if cnow < wk_prints[0][1] else 'up'))
print('A "simple recovery-speed assumption" has no data behind it in this repo: no counts of days before 12-14 are recorded here (PortWatch not fetched, licence), so the speed of any recovery, and the date it could start, are unobserved.')

# ---------------------------------------------------------------- footer
print('\n' + '=' * 100)
print('TRIED CELLS (every table or test above counts; none is a selected winner):')
for k, v in TRIED.items():
    print(f'  {v:>3}  {k}')
print(f'  total tried cells: {sum(TRIED.values())}')
