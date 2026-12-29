#!/usr/bin/env python3
"""p4-monthend-freeze-2026-12-29.py -- desk P4 quant: FREEZE the score of the 2026-12-31 AAA month-end ladders BEFORE the print exists.
PAPER MONEY, read-only. Nothing here is an edge claim. **n_eff = 1 expiry (2026-12-31): a settled win or loss proves nothing.**

Two modes (run from the repo root, python3 -I):
  python3 -I research/notes/p4-monthend-freeze-2026-12-29.py > research/notes/p4-monthend-freeze-2026-12-29.out.txt     # FREEZE
  python3 -I research/notes/p4-monthend-freeze-2026-12-29.py --score                                                   # SCORE (reads the frozen .out.txt)
The freeze reads only ledger frames up to CUTOFF and prints up to LAST_PRINT_DATE, so a re-run on any later day prints a
byte-identical table (the table md5 is printed and is also written in the .md). `--score` NEVER recomputes the table: it reads the
frozen block from the .out.txt, checks its md5 against the md5 line in the same file and against the one in the .md, then reads
data/meta/settle_values.json for the 12-31 print and scores. It says PENDING until the 12-31 print is there.

PRE-DECLARED (all of this is fixed before any number of this script was printed; the freeze run is the first one that prints the
benchmark, the fit or an edge; changes after a run are limited to bug fixes and are listed in the .md):
 SERIES  M = KXAAAGASM-26DEC31 (gas month-end ladder, YES iff the 12-31 AAA print > strike) and
         MON = KXDIESELMON-26DEC31 (diesel month-end ladder, same). MAXM / MINM are fitted only if they have >= 2 two-sided rungs
         (printed as a count; if fewer, a single-rung read and one model-free bound, no benchmark, no score of a distribution).
 QUOTES  per series: the newest full frame with ts <= CUTOFF that lists the event. Per rung: its bid/ask/sizes in THAT frame; its
         frame ts and age (age = FREEZE_CLOCK - frame ts). A rung is TWO-SIDED when yb and ya are both present (ya >= yb). For a
         rung that is not two-sided the last frame in which it was two-sided (since 2026-12-21) is printed as information only.
 MARKET FIT  knots (K, S) with S = YES mid of a two-sided rung ('2S'); a one-sided rung is an IMPUTED knot ('IMP'): bid-only ->
         S = (yb + 1)/2, ask-only -> S = ya/2 (the missing side replaced by the boundary 1 or 0). Monotone (non-increasing in K)
         least-squares fit of S on K by pool-adjacent-violators, equal weights, so F = 1 - S is the market-implied CDF of the print;
         S is linear between knots and flat beyond the outermost knots. Percentiles 5/10/50/90/95 (percentile p solves S = 1 - p).
         A percentile is flagged IMP if a bracketing knot is imputed, WIDE if the bracketing strikes are > 2c apart, EXTRAP if it falls
         beyond the outermost knots. The 90% interval of the fit is [P05, P95]; P10/P90 are reported too. Model-free bounds on each
         percentile from bid/ask alone (S(K) in [yb, ya], a missing side = 0 / 1) are printed beside the fit.
 BENCHMARK (NAMED IN ADVANCE, ONE): B = the LAST-PRINT MODEL: S31 = S28 + drift + e, S28 = the 12-28 print, e = an empirical 3-day
         change minus the window mean. Window = every calendar-date pair (d, d+3) with both prints available, d from the first row of
         research/notes/p4-aaa-history-2026-12-24/{gas,diesel}_prints.csv (bracket mids, all 58 rows 10-27..12-23, none dropped) to
         12-25, with the ledger's exact prints 12-24..12-28 (data/meta/settle_values.json, KXAAAGASD / KXDIESELD events) appended.
         The window is not tuned: all of it. Exactly two variants and no others:
           Z  zero drift:   drift = 0.
           T  trailing 10-day mean drift:  drift = 3 * (S28 - S18)/10 (the mean of the ten daily changes 12-19..12-28, telescoped).
         P_B(S31 > K) = share of the sample S28 + drift + e_i above K (step ECDF); percentiles by linear interpolation of the sample.
         A benchmark probability of 0 or 1 is a RESOLUTION LIMIT of a ~60-pair, ~20-independent sample (marked +), not a measured 0 or 1.
 WHY THIS BENCHMARK: the market mid is the thing being scored, so it cannot also be the standard; the ladder leave-one-out fair is
         built from the same quotes (circular) and CROSSTENOR-614/p4-month-path found it misfits by 2-4c in shape, as large as any edge;
         the last-print model uses only a number that exists independently of these ladders (the printed 12-28 AAA value) and a history
         fixed in advance. Its cost, stated: it ignores the daily ladders of 12-29/12-30 and the weekend, so it is expected to be WIDER
         than the market; a gap to the market is therefore not evidence against the market.
 EDGE    taker, one contract-weighted lot C = min(100, displayed touch size) (100 if no quote): fee/contract = ceil(0.07*C*p*(1-p)*100)/100/C
         on the traded price p; net = P_B - price - fee (buys) or price - P_B - fee (sells) = gross edge vs mid - half spread - fee.
         If the touch needed does not exist the cell is NOT EXECUTABLE and an AS-IF net is printed at the best conceivable price
         (YES bid 0.01 -> NO ask 0.99). Package of CROSSTENOR-616 = buy M YES>3.30 + buy M NO>3.40 (payoff 1 + 1[3.30 < S <= 3.40]);
         SPREADMR-215 residual = sell KXDIESELMON YES>5.00 at the bid.
 KILL RULES (frozen): K-A 'wrong if the 12-31 print lands outside the frozen 90% interval [P05, P95] of the market fit' (per series);
         K-B 'the package returns less than the fee': realized gross return per contract (payoff - cost at the frozen touch prices)
         < the frozen fee per contract. Either is one observation of n_eff = 1: it can never confirm an edge or establish a miss rate.
 SCORE (frozen): PIT of the print under the market fit and under B(Z), B(T); inside P05-P95 / P10-P90 of the fit; |print - median| of
         each; mean Brier over the rungs for market (frozen fitted S), B(Z), B(T) (nested rungs are ONE bet); realized package returns.
 LOOKS   every printed cell is tallied by look(); the total is printed at the end. Looks BEFORE this docstring (quote dumps of the latest
         frames of M/MON/MAXM/MINM/DIESELW/DIESELYE, a read of the CSV sources) are listed in the .md.
"""
import sys, os, json, csv, math, hashlib, datetime, re
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
DATA = os.path.join(REPO, 'data')
NAME = 'p4-monthend-freeze-2026-12-29'
OUT_PATH = os.path.join(HERE, NAME + '.out.txt')
MD_PATH = os.path.join(HERE, NAME + '.md')
HIST_DIR = os.path.join(REPO, 'research', 'notes', 'p4-aaa-history-2026-12-24')
UTC = datetime.timezone.utc

# ---- the two declared instants. CUTOFF: no frame after it is read. FREEZE_CLOCK: the instant ages are measured against.
CUTOFF_ISO = '2026-12-29T11:45:00Z'
FREEZE_CLOCK_ISO = '2026-12-29T12:05:00Z'
LAST_PRINT_DATE = '2026-12-28'
TARGET_DATE = '2026-12-31'
H = 3                      # days from the last print to the target print
LOOKBACK_ISO = '2026-12-21T00:00:00Z'
PLEVELS = [0.05, 0.10, 0.50, 0.90, 0.95]
LOT_CAP = 100
HYP_YES_BID = 0.01         # best conceivable YES bid when none exists; NO ask = 0.99


def to_ts(iso):
    return datetime.datetime.strptime(iso, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=UTC).timestamp()


def iso(ts):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime('%Y-%m-%dT%H:%M:%SZ')


CUTOFF_TS = to_ts(CUTOFF_ISO)
FREEZE_TS = to_ts(FREEZE_CLOCK_ISO)
LOOKBACK_TS = to_ts(LOOKBACK_ISO)

SPECS = {
    'gas': dict(label='KXAAAGASM-26DEC31', series='KXAAAGASM', event='K:KXAAAGASM-26DEC31', csv='gas_prints.csv',
                daily_key='K:KXAAAGASD-26DEC%02d', print_keys=['K:KXAAAGASM-26DEC31', 'K:KXAAAGASD-26DEC31'], unit='$/gal'),
    'diesel': dict(label='KXDIESELMON-26DEC31', series='KXDIESELMON', event='K:KXDIESELMON-26DEC31', csv='diesel_prints.csv',
                   daily_key='K:KXDIESELD-26DEC%02d', print_keys=['K:KXDIESELMON-26DEC31', 'K:KXDIESELD-26DEC31'], unit='$/gal'),
}

LOOKS = []


def look(cat, n=1):
    LOOKS.append((cat, n))


# ------------------------------------------------------------------------------------------------ small numerics
def lot_fee(p, C):
    """Taker fee per contract (dollars) on a lot of C at price p: ceil(0.07*C*p*(1-p)*100)/100/C."""
    if C <= 0 or p is None:
        return 0.0
    raw = round(0.07 * C * p * (1.0 - p) * 100.0, 9)
    return math.ceil(raw) / 100.0 / C


def quantile7(xs, p):
    xs = sorted(xs)
    n = len(xs)
    h = (n - 1) * p
    lo = int(math.floor(h))
    hi = min(lo + 1, n - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (h - lo)


def pava_nonincreasing(vals):
    """Least-squares non-increasing fit, equal weights."""
    blocks = []  # [sum, count]
    for v in vals:
        blocks.append([v, 1])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] < blocks[-1][0] / blocks[-1][1] - 1e-15:
            s, c = blocks.pop()
            blocks[-1][0] += s
            blocks[-1][1] += c
    out = []
    for s, c in blocks:
        out.extend([s / c] * c)
    return out


def S_at(knots, x):
    """Survival function of the market fit: linear between knots, flat beyond."""
    if x <= knots[0][0]:
        return knots[0][1]
    if x >= knots[-1][0]:
        return knots[-1][1]
    for (k0, s0, _), (k1, s1, _) in zip(knots, knots[1:]):
        if k0 <= x <= k1:
            return s0 + (s1 - s0) * (x - k0) / (k1 - k0) if k1 > k0 else s1
    return knots[-1][1]


def fit_quantile(knots, p):
    """Solve S(x) = 1 - p. Returns (x, flag, bracket)."""
    s = 1.0 - p
    if s > knots[0][1] + 1e-12:
        return knots[0][0], 'EXTRAP-LOW(<=%.2f)' % knots[0][0], None
    if s < knots[-1][1] - 1e-12:
        return knots[-1][0], 'EXTRAP-HIGH(>=%.2f)' % knots[-1][0], None
    for (k0, s0, t0), (k1, s1, t1) in zip(knots, knots[1:]):
        if s0 >= s >= s1:
            x = k0 if s0 == s1 else k0 + (k1 - k0) * (s0 - s) / (s0 - s1)
            flags = []
            if t0 != '2S' or t1 != '2S':
                flags.append('IMP')
            if (k1 - k0) > 0.02 + 1e-9:
                flags.append('WIDE(%.0fc)' % ((k1 - k0) * 100))
            return x, ('+'.join(flags) if flags else 'OK'), [k0, k1]
    return knots[-1][0], 'EXTRAP-HIGH', None


def id_bounds(rungs, p):
    """Model-free bounds on the p-quantile from bid/ask alone: S(K) in [yb, ya] (missing yb -> 0, missing ya -> 1)."""
    s = 1.0 - p
    lo = None
    hi = None
    for r in sorted(rungs, key=lambda r: r['K']):
        yb = r['yb'] if r['yb'] is not None else 0.0
        ya = r['ya'] if r['ya'] is not None else 1.0
        if yb > s + 1e-12:
            lo = r['K']          # S(K) >= yb > s  =>  quantile > K
        if ya < s - 1e-12 and hi is None:
            hi = r['K']          # S(K) <= ya < s  =>  quantile <= K
    return lo, hi


def clean(o, nd=6):
    if isinstance(o, float):
        return round(o, nd)
    if isinstance(o, dict):
        return {k: clean(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v, nd) for v in o]
    return o


def c2(x, nd=2):
    return 'n/a' if x is None else ('%+.' + str(nd) + 'f') % (x * 100.0)


# ------------------------------------------------------------------------------------------------ history and the benchmark
def load_prints(kind):
    spec = SPECS[kind]
    S = {}
    with open(os.path.join(HIST_DIR, spec['csv'])) as f:
        for r in csv.DictReader(f):
            S[r['date']] = float(r['mid'])
    csv_last = max(S)
    assert csv_last == '2026-12-23', csv_last
    sv = json.load(open(os.path.join(DATA, 'meta', 'settle_values.json')))
    ledger = {}
    for dd in range(24, 29):
        key = spec['daily_key'] % dd
        assert key in sv, 'ledger print missing: ' + key
        S['2026-12-%02d' % dd] = float(sv[key]['v'])
        ledger['2026-12-%02d' % dd] = float(sv[key]['v'])
    assert max(S) == LAST_PRINT_DATE
    return S, ledger, sv, len(S) - len(ledger)


def plus(ds, n):
    return (datetime.date.fromisoformat(ds) + datetime.timedelta(days=n)).isoformat()


def build_bench(kind):
    S, ledger, sv, n_csv = load_prints(kind)
    dates = sorted(S)
    pairs = [(d, S[plus(d, H)] - S[d]) for d in dates if plus(d, H) in S]
    ch = [c for _, c in pairs]
    m3 = st.mean(ch)
    sd = st.stdev(ch)
    e = [c - m3 for c in ch]
    s28 = S[LAST_PRINT_DATE]
    s18 = S['2026-12-18']
    driftT = H * (s28 - s18) / 10.0
    out = dict(
        s28=s28, s18=s18, n_prints=len(S), n_csv=n_csv, first_date=dates[0], last_date=dates[-1],
        n_pairs=len(pairs), first_pair=pairs[0][0], last_pair=pairs[-1][0], n_eff=len(pairs) // H,
        mean3=m3, sd3=sd, drift_T=driftT, e=e, ledger=ledger,
        p_mean_daily_10=(s28 - s18) / 10.0,
        ledger_vs_csv=None,
    )
    out['sample'] = {'Z': sorted(s28 + x for x in e), 'T': sorted(s28 + driftT + x for x in e)}
    return out


def pb_gt(sample, K):
    c = sum(1 for v in sample if v > K + 1e-12)
    return c / len(sample), c


def ecdf_le(sample, x):
    return sum(1 for v in sample if v <= x + 1e-12) / float(len(sample))


# ------------------------------------------------------------------------------------------------ frames
def scan(spec):
    from engine import panel
    best = None
    last2s = {}
    nframes = 0
    for fr in panel.frames(DATA, start=LOOKBACK_TS, end=CUTOFF_TS):
        if not fr.get('ok', True):
            continue
        ms = [m for m in fr.get('markets', []) if m.get('series') == spec['series'] and m.get('event') == spec['event']
              and m.get('status', 'active') == 'active' and m.get('strike') and m['strike'].get('floor') is not None]
        if not ms:
            continue
        nframes += 1
        for m in ms:
            if m.get('yb') is not None and m.get('ya') is not None:
                last2s[round(m['strike']['floor'], 4)] = (fr['ts'], m['yb'], m['ya'])
        best = (fr['ts'], ms)
    assert best is not None, 'no frame for ' + spec['event']
    return best, last2s, nframes


def side_series(tag, ts):
    """Same-frame rungs of the path tails (MAXM / MINM), read from the frame at ts."""
    from engine import panel
    for fr in panel.frames(DATA, start=ts, end=ts):
        return [m for m in fr.get('markets', []) if m.get('series') == tag and m.get('status', 'active') == 'active']
    return []


def rung_rows(ms, last2s, ts):
    rows = []
    for m in sorted(ms, key=lambda m: m['strike']['floor']):
        K = round(m['strike']['floor'], 4)
        yb, ya = m.get('yb'), m.get('ya')
        ybs, yas = float(m.get('ybs') or 0.0), float(m.get('yas') or 0.0)
        if yb is not None and ya is not None and ya >= yb:
            kind, mid = '2S', (yb + ya) / 2.0
        elif yb is not None and ya is None:
            kind, mid = 'IMP', (yb + 1.0) / 2.0
        elif yb is None and ya is not None:
            kind, mid = 'IMP', ya / 2.0
        else:
            kind, mid = 'NONE', None
        l2 = last2s.get(K)
        rows.append(dict(K=K, yb=yb, ya=ya, ybs=ybs, yas=yas, kind=kind, mid=mid, id=m['id'], oi=float(m.get('oi') or 0.0),
                         vol24=float(m.get('vol24') or 0.0),
                         last2s_ts=(l2[0] if (l2 and kind != '2S') else None),
                         last2s_q=([l2[1], l2[2]] if (l2 and kind != '2S') else None)))
    return rows


# ------------------------------------------------------------------------------------------------ the freeze
def freeze():
    out = []

    def P(s=''):
        out.append(s)

    from engine.fees import kalshi_fee
    P('=' * 118)
    P('P4 MONTH-END FREEZE for the 2026-12-31 AAA print (KXAAAGASM / KXDIESELMON) -- desk P4 quant, PAPER MONEY, read-only')
    P('**n_eff = 1 expiry (2026-12-31). Nothing here can be an edge claim; a settled win or loss proves nothing.**')
    P('=' * 118)
    P('script %s.py   data cutoff (no later frame is read) %s   age clock %s   last print used %s   target print %s   horizon %d days'
      % (NAME, CUTOFF_ISO, FREEZE_CLOCK_ISO, LAST_PRINT_DATE, TARGET_DATE, H))
    sv = json.load(open(os.path.join(DATA, 'meta', 'settle_values.json')))
    for kind, spec in SPECS.items():   # run-time facts go to stderr, never into the file (the file must be reproducible)
        have29 = (spec['daily_key'] % 29) in sv
        have31 = [k for k in spec['print_keys'] if k in sv]
        sys.stderr.write('pre-print check %s: 12-29 daily print in settle_values: %s (not read by the freeze); 12-31 print present: %s; wall clock %s\n'
                         % (kind, have29, bool(have31), datetime.datetime.now(UTC).strftime('%Y-%m-%dT%H:%M:%SZ')))
    P()
    P('NAMED BENCHMARK: B = last-print model (12-28 print + empirical 3-day change), variants Z (zero drift) and T (trailing 10-day mean drift) only.')
    P('  Not named: the market mid (it is what is scored), the ladder leave-one-out fair (circular, 2-4c shape misfit per p4-month-path-2026-12-25).')
    P('  Cost of the choice, stated: B ignores the 12-29/12-30 daily ladders, so it is expected to be WIDER than the market; a gap to the market is not evidence against it.')
    P()

    frozen = {'freeze_id': NAME, 'n_eff': '1 expiry (2026-12-31)', 'cutoff_iso': CUTOFF_ISO, 'freeze_clock_iso': FREEZE_CLOCK_ISO,
              'last_print_date': LAST_PRINT_DATE, 'target_date': TARGET_DATE, 'horizon_days': H,
              'fee_rule': 'taker 0.07*p*(1-p) per contract, ceil to the cent per lot of C=min(100, touch size)', 'plevels': PLEVELS, 'series': {}}
    detail = []
    for kind, spec in SPECS.items():
        (fts, ms), last2s, nframes = scan(spec)
        age_min = (FREEZE_TS - fts) / 60.0
        rows = rung_rows(ms, last2s, fts)
        B = build_bench(kind)
        P('-' * 118)
        P('%s  [%s]' % (spec['label'], kind))
        P('-' * 118)
        P('1. QUOTES: frame ts %s (the newest of %d frames listing the event since %s), age at the freeze clock %.1f min, %d rungs listed (%d two-sided)'
          % (iso(fts), nframes, LOOKBACK_ISO, age_min, len(rows), sum(1 for r in rows if r['kind'] == '2S')))
        P('   every rung below was read from THAT frame (same ts, same age). sizes = contracts displayed at the touch.')
        P('   %-7s %-5s %6s %9s %6s %9s %7s   %s' % ('strike', 'kind', 'YESbid', 'size', 'YESask', 'size', 'mid', 'last two-sided frame (info only, not in the fit)'))
        for r in rows:
            look('quote cells (rungs read)')
            l2 = ''
            if r['kind'] != '2S':
                l2 = ('%s %s/%s (age %.0f min)' % (iso(r['last2s_ts']), r['last2s_q'][0], r['last2s_q'][1], (FREEZE_TS - r['last2s_ts']) / 60.0)
                      if r['last2s_ts'] else 'none since ' + LOOKBACK_ISO[:10])
            P('   %-7.2f %-5s %6s %9.1f %6s %9.1f %7s   %s' % (r['K'], r['kind'], 'none' if r['yb'] is None else '%.2f' % r['yb'], r['ybs'],
                                                              'none' if r['ya'] is None else '%.2f' % r['ya'], r['yas'],
                                                              'n/a' if r['mid'] is None else '%.3f' % r['mid'], l2))
        # ---- market fit
        kn = [(r['K'], r['mid'], r['kind']) for r in rows if r['mid'] is not None]
        fitted = pava_nonincreasing([k[1] for k in kn])
        pooled = sum(1 for a, b in zip([k[1] for k in kn], fitted) if abs(a - b) > 1e-12)
        knots = [(k[0], f, k[2]) for k, f in zip(kn, fitted)]
        fit_q = {}
        bounds = {}
        for p in PLEVELS:
            x, fl, br = fit_quantile(knots, p)
            lo, hi = id_bounds(rows, p)
            fit_q['%.2f' % p] = dict(x=x, flag=fl, bracket=br)
            bounds['%.2f' % p] = [lo, hi]
            look('market-fit percentiles')
        P()
        P('2. MARKET-IMPLIED DISTRIBUTION of the 12-31 print (monotone PAVA fit of S = YES mid; F = 1 - S); knots %d (%d two-sided, %d imputed), pooled by PAVA: %d'
          % (len(knots), sum(1 for k in knots if k[2] == '2S'), sum(1 for k in knots if k[2] != '2S'), pooled))
        P('   mass left of the lowest knot (%.2f): %.4f   mass right of the highest knot (%.2f): %.4f   [EXTRAPOLATED tails: location not identified]'
          % (knots[0][0], 1 - knots[0][1], knots[-1][0], knots[-1][1]))
        P('   %-6s %9s  %-18s %s' % ('pct', 'fit', 'flag', 'model-free bounds from bid/ask alone'))
        for p in PLEVELS:
            q = fit_q['%.2f' % p]
            lo, hi = bounds['%.2f' % p]
            P('   P%02d    %9.4f  %-18s [%s, %s]' % (round(p * 100), q['x'], q['flag'], 'open' if lo is None else '%.2f' % lo, 'open' if hi is None else '%.2f' % hi))
        P('   MEDIAN %.4f   P10 %.4f   P90 %.4f   90%% interval [P05, P95] = [%.4f, %.4f]   80%% interval [P10, P90] = [%.4f, %.4f]'
          % (fit_q['0.50']['x'], fit_q['0.10']['x'], fit_q['0.90']['x'], fit_q['0.05']['x'], fit_q['0.95']['x'], fit_q['0.10']['x'], fit_q['0.90']['x']))
        # ---- benchmark
        P()
        P('3. BENCHMARK (named, one): last print %s = %.4f; 3-day changes from the history window' % (LAST_PRINT_DATE, B['s28']))
        P('   window: prints %s .. %s (%d rows: %d csv bracket mids %s..2026-12-23 + %d ledger exact prints 12-24..12-28); %d calendar-date pairs (d, d+%d), d = %s .. %s;'
          % (B['first_date'], B['last_date'], B['n_prints'], B['n_csv'], B['first_date'], len(B['ledger']), B['n_pairs'], H, B['first_pair'], B['last_pair']))
        P('   overlapping, so effective independent changes ~ %d. 3-day change: mean %s c (subtracted; NOT a variant), sd %.2f c (sample sd, n-1).'
          % (B['n_eff'], c2(B['mean3'], 2), B['sd3'] * 100))
        P('   variant Z: drift 0.00 c.   variant T: drift = 3 * (%.4f - %.4f)/10 = %s c over 3 days (%s c/day).'
          % (B['s28'], B['s18'], c2(B['drift_T'], 2), c2(B['p_mean_daily_10'], 2)))
        bq = {}
        for v in ('Z', 'T'):
            bq[v] = {'%.2f' % p: quantile7(B['sample'][v], p) for p in PLEVELS}
            look('benchmark percentiles', len(PLEVELS))
        P('   %-9s %9s %9s %9s %9s %9s' % ('', 'P05', 'P10', 'MEDIAN', 'P90', 'P95'))
        for v in ('Z', 'T'):
            q = bq[v]
            P('   B(%s)     %9.4f %9.4f %9.4f %9.4f %9.4f' % (v, q['0.05'], q['0.10'], q['0.50'], q['0.90'], q['0.95']))
        P('   market    %9.4f %9.4f %9.4f %9.4f %9.4f   <- market fit' % (fit_q['0.05']['x'], fit_q['0.10']['x'], fit_q['0.50']['x'], fit_q['0.90']['x'], fit_q['0.95']['x']))
        P('   MEDIAN: market %.4f   B(Z) %.4f   B(T) %.4f   (market - B(Z) = %s c, market - B(T) = %s c); sd of the benchmark %.2f c'
          % (fit_q['0.50']['x'], bq['Z']['0.50'], bq['T']['0.50'], c2(fit_q['0.50']['x'] - bq['Z']['0.50']), c2(fit_q['0.50']['x'] - bq['T']['0.50']), B['sd3'] * 100))
        # ---- rung gaps
        P()
        P('   rung table: P(print > K): market mid, market fit, B(Z), B(T) (+ = resolution limit 0 or 1 of the benchmark sample); gap = B - mid. Descriptive, NOT a trade list.')
        P('   %-7s %-5s %7s %7s %7s %7s %9s %9s' % ('strike', 'kind', 'mid', 'fit S', 'B(Z)', 'B(T)', 'gapZ c', 'gapT c'))
        rung_out = []
        for r, kfit in zip([r for r in rows if r['mid'] is not None], knots):
            pz, cz = pb_gt(B['sample']['Z'], r['K'])
            pt, ct = pb_gt(B['sample']['T'], r['K'])
            look('rung gaps (B(Z), B(T) vs mid)', 2)
            nz = len(B['sample']['Z'])
            P('   %-7.2f %-5s %7.3f %7.3f %6.3f%s %6.3f%s %+9.2f %+9.2f' % (r['K'], r['kind'], r['mid'], kfit[1], pz, '+' if cz in (0, nz) else ' ', pt,
                                                                           '+' if ct in (0, nz) else ' ', (pz - r['mid']) * 100, (pt - r['mid']) * 100))
            rung_out.append(dict(K=r['K'], yb=r['yb'], ya=r['ya'], ybs=r['ybs'], yas=r['yas'], kind=r['kind'], mid=r['mid'], fit_S=kfit[1],
                                 pZ=pz, pT=pt, resZ=cz in (0, nz), resT=ct in (0, nz)))
        # ---- edges
        edges = {}
        P()
        P('4. PRE-DECLARED PACKAGE EDGES, net of the taker fee and the half spread (cents per contract; fee rounded up per lot C = min(100, touch size))')
        rq = {r['K']: r for r in rows}
        Bs = B['sample']

        def leg(name, K, side, variant):
            r = rq[K]
            if side == 'buy_yes':
                price, size = r['ya'], r['yas']
                px_ok = r['ya'] is not None and r['yas'] > 0
            elif side == 'buy_no':
                price = (1.0 - r['yb']) if r['yb'] is not None else None
                size = r['ybs']
                px_ok = r['yb'] is not None and r['ybs'] > 0
            else:  # sell_yes at the bid == buy NO at 1 - yb
                price = r['yb']
                size = r['ybs']
                px_ok = r['yb'] is not None and r['ybs'] > 0
            pgt, _ = pb_gt(Bs[variant], K)
            if side == 'buy_yes':
                fair = pgt
                mid_pos = r['mid']
            elif side == 'buy_no':
                fair = 1.0 - pgt
                mid_pos = (1.0 - r['mid']) if r['mid'] is not None else None
            else:
                fair = None
                mid_pos = None
            C = int(min(LOT_CAP, max(1, math.floor(size)))) if px_ok else LOT_CAP
            if px_ok:
                p_used = price
            else:
                p_used = (1.0 - HYP_YES_BID) if side in ('buy_no',) else (HYP_YES_BID if side == 'sell_yes' else None)
            if side == 'buy_yes':
                gross_vs = fair - p_used
            elif side == 'buy_no':
                gross_vs = fair - p_used
            else:
                gross_vs = p_used - pgt
            fee = lot_fee(p_used if side != 'buy_no' else p_used, C)
            assert abs(fee * C - kalshi_fee(p_used, C)) < 1e-9
            net = gross_vs - fee
            half = None
            gross_mid = None
            if px_ok and r['kind'] == '2S':
                if side == 'buy_yes':
                    half = price - r['mid']
                    gross_mid = pgt - r['mid']
                elif side == 'buy_no':
                    half = price - (1.0 - r['mid'])
                    gross_mid = (1.0 - pgt) - (1.0 - r['mid'])
                else:
                    half = r['mid'] - price
                    gross_mid = r['mid'] - pgt
            look('edge cells (leg x variant)')
            return dict(name=name, K=K, side=side, variant=variant, executable=bool(px_ok), price=p_used, touch_size=size if px_ok else 0.0, C=C, P_gt=pgt,
                        gross_vs_mid=gross_mid, half_spread=half, fee=fee, net=net)

        def show_leg(e):
            tag = '' if e['executable'] else '  ** NOT EXECUTABLE (no quote): AS-IF at the best conceivable price **'
            P('   %-24s var %s  price %.4f  touch %8.1f  C %3d  P_B(>K) %.3f  gross-vs-mid %8s c  half-spread %8s c  fee %.3f c  NET %+8.2f c%s'
              % (e['name'], e['variant'], e['price'], e['touch_size'], e['C'], e['P_gt'], c2(e['gross_vs_mid']) if e['gross_vs_mid'] is not None else 'n/a',
                 c2(e['half_spread']) if e['half_spread'] is not None else 'n/a', e['fee'] * 100, e['net'] * 100, tag))

        if kind == 'gas':
            P('   CROSSTENOR-616 package = buy M YES>3.30 + buy M NO>3.40 (payoff 1 + 1[3.30 < print <= 3.40]); each leg and the package, both variants:')
            edges['legA'], edges['legB'], edges['package'] = {}, {}, {}
            for v in ('Z', 'T'):
                a = leg('buy YES > 3.30', 3.3, 'buy_yes', v)
                b = leg('buy NO  > 3.40', 3.4, 'buy_no', v)
                show_leg(a)
                show_leg(b)
                pin = pb_gt(Bs[v], 3.3)[0] - pb_gt(Bs[v], 3.4)[0]
                cost = a['price'] + b['price']
                fee_t = a['fee'] + b['fee']
                net = 1.0 + pin - cost - fee_t
                look('package cells (variant)')
                P('   PACKAGE (var %s): P_B(3.30 < S <= 3.40) = %.3f   cost %.4f + %.4f = %.4f   fees %.3f c   expected payoff %.4f   NET %+8.2f c per contract   executable: %s'
                  % (v, pin, a['price'], b['price'], cost, fee_t * 100, 1.0 + pin, net * 100, 'YES' if (a['executable'] and b['executable']) else 'NO (a leg has no quote: AS-IF)'))
                edges['legA'][v], edges['legB'][v] = a, b
                edges['package'][v] = dict(P_in=pin, cost=cost, fee=fee_t, net=net, executable=bool(a['executable'] and b['executable']))
            P('   (taker only; the package is a bracket on (3.30, 3.40]: it pays 2 inside, 1 outside; CROSSTENOR-616 K1 found no executable NO leg in 21 post-12-28 frames.)')
        else:
            P('   SPREADMR-215 single residual = sell YES>5.00 on KXDIESELMON-26DEC31 at the bid (== buy NO at 1 - bid):')
            edges['sell5'] = {}
            for v in ('Z', 'T'):
                s = leg('sell YES > 5.00', 5.0, 'sell_yes', v)
                show_leg(s)
                edges['sell5'][v] = s
            P('   (benchmark P_B(S > 5.00) = 0 is a RESOLUTION LIMIT of the sample, not a measured zero: any tail edge below ~1/n_eff = %d%% is unresolved.)' % round(100.0 / B['n_eff']))

        pred = dict(market_median=fit_q['0.50']['x'], bench_Z_median=bq['Z']['0.50'], bench_T_median=bq['T']['0.50'],
                    interval90=[fit_q['0.05']['x'], fit_q['0.95']['x']], interval80=[fit_q['0.10']['x'], fit_q['0.90']['x']],
                    id_bounds_p05=bounds['0.05'], id_bounds_p95=bounds['0.95'])
        frozen['series'][kind] = dict(
            label=spec['label'], print_keys=spec['print_keys'], frame_ts=fts, frame_iso=iso(fts), age_min=age_min,
            last_print=dict(date=LAST_PRINT_DATE, value=B['s28']),
            rungs=rung_out, knots=[[k[0], k[1], k[2]] for k in knots], fit_q=fit_q, bounds=bounds,
            tail_mass=dict(left_of=knots[0][0], left=1 - knots[0][1], right_of=knots[-1][0], right=knots[-1][1]),
            bench=dict(first_date=B['first_date'], last_date=B['last_date'], n_prints=B['n_prints'], n_pairs=B['n_pairs'], n_eff=B['n_eff'],
                       mean3_c=B['mean3'] * 100, sd3_c=B['sd3'] * 100, drift_T_c=B['drift_T'] * 100, q=bq,
                       sample_Z=B['sample']['Z'], sample_T=B['sample']['T']),
            edges=edges, predictions=pred)
        detail.append((kind, B))
        P()

    # ---- path tails
    P('-' * 118)
    P('5. MAXM / MINM TAILS (path markets, same frame as M): fitted only with >= 2 two-sided rungs')
    P('-' * 118)
    mfts = frozen['series']['gas']['frame_ts']
    tails = {}
    for tag in ('KXAAAGASMAXM', 'KXAAAGASMINM'):
        ms = side_series(tag, mfts)
        two = [m for m in ms if m.get('yb') is not None and m.get('ya') is not None]
        look('tail census (series)')
        P('   %s: %d rungs listed, %d two-sided -> %s' % (tag, len(ms), len(two), 'FIT POSSIBLE' if len(two) >= 2 else 'NO FIT (fewer than 2 two-sided rungs)'))
        assert len(two) < 2, 'two-sided rungs appeared: the pre-declared tail fit would have to be written; declare and re-freeze'
        tails[tag] = dict(n=len(ms), n_two_sided=len(two), two_sided=[dict(id=m['id'], cap=(m['strike'] or {}).get('cap'), floor=(m['strike'] or {}).get('floor'),
                                                                         yb=m['yb'], ya=m['ya'], ybs=m.get('ybs'), yas=m.get('yas')) for m in two])
        for m in two:
            P('      two-sided: %s  YES %.2f/%.2f  sizes %s/%s' % (m['id'], m['yb'], m['ya'], m.get('ybs'), m.get('yas')))
    gas = frozen['series']['gas']
    s330 = [r for r in gas['rungs'] if abs(r['K'] - 3.30) < 1e-9][0]
    minm = tails['KXAAAGASMINM']['two_sided']
    if minm:
        q = minm[0]
        bound = 1.0 - s330['fit_S']
        mid_minm = (q['yb'] + q['ya']) / 2.0
        look('MINM bound check')
        P('   MINM 3.30 ("goes below 3.30 by Dec 31") YES %.2f/%.2f mid %.3f.  Model-free bound from the M ladder: P(min < 3.30) >= P(print < 3.30) ~ 1 - S_M(3.30) = %.3f -> %s'
          % (q['yb'], q['ya'], mid_minm, bound, 'CONSISTENT' if mid_minm >= bound - 1e-9 else 'VIOLATED (quote below the bound)'))
        tails['minm_bound'] = dict(minm_mid=mid_minm, bound=bound, consistent=bool(mid_minm >= bound - 1e-9))
    P('   No distribution, benchmark or edge is frozen for MAXM / MINM (no two-sided pair to fit); DIESELYE/MINY/MAXY and KXDIESELW-27JAN04 are outside this freeze')
    P('   (KXDIESELW-27JAN04 settles on the Jan 4 print, not the 12-31 print).')
    frozen['tails'] = tails

    kill = [
        'K-A (per series): WRONG if the 12-31 print lands OUTSIDE the frozen 90% interval [P05, P95] of the market fit (strictly below P05 or above P95).',
        'K-B (per package): the package RETURNS LESS THAN THE FEE if realized gross return per contract (payoff - cost at the frozen touch prices) < the frozen fee per contract.',
        'Either rule is ONE observation of n_eff = 1. A pass is not evidence of edge; a miss is not a miss rate. Nothing is tuned after the print.',
    ]
    frozen['kill_rules'] = kill
    frozen = clean(frozen)

    # ---- the frozen block
    blk = []
    blk.append('FROZEN PREDICTION TABLE  %s   (cutoff %s, age clock %s)   **n_eff = 1 expiry**' % (NAME, CUTOFF_ISO, FREEZE_CLOCK_ISO))
    for kind in SPECS:
        s = frozen['series'][kind]
        pr = s['predictions']
        blk.append('[%s] frame %s (age %.1f min)  last print %s = %.4f' % (s['label'], s['frame_iso'], s['age_min'], s['last_print']['date'], s['last_print']['value']))
        blk.append('   predicted 12-31 print: market median %.4f | B(Z) median %.4f | B(T) median %.4f' % (pr['market_median'], pr['bench_Z_median'], pr['bench_T_median']))
        blk.append('   market fit: P05 %.4f P10 %.4f P50 %.4f P90 %.4f P95 %.4f   90%% interval [%.4f, %.4f]   flags %s'
                   % tuple([s['fit_q'][k]['x'] for k in ('0.05', '0.10', '0.50', '0.90', '0.95')] + [pr['interval90'][0], pr['interval90'][1],
                                                                                                    ','.join(s['fit_q'][k]['flag'] for k in ('0.05', '0.10', '0.50', '0.90', '0.95'))]))
        blk.append('   model-free bounds: P05 in %s, P95 in %s' % (pr['id_bounds_p05'], pr['id_bounds_p95']))
        for v in ('Z', 'T'):
            q = s['bench']['q'][v]
            blk.append('   B(%s): P05 %.4f P10 %.4f P50 %.4f P90 %.4f P95 %.4f   sd of 3-day change %.2f c, drift %s c' % (
                v, q['0.05'], q['0.10'], q['0.50'], q['0.90'], q['0.95'], s['bench']['sd3_c'], '0.00' if v == 'Z' else '%+.2f' % s['bench']['drift_T_c']))
        for r in s['rungs']:
            blk.append('   rung %.2f %-3s bid %-5s ask %-5s mid %.3f fitS %.3f B(Z) %.3f B(T) %.3f' % (
                r['K'], r['kind'], r['yb'], r['ya'], r['mid'], r['fit_S'], r['pZ'], r['pT']))
        for nm, d in s['edges'].items():
            for v in ('Z', 'T'):
                e = d[v]
                if 'net' in e and 'side' in e:
                    blk.append('   edge %s var %s: price %.4f C %d net %+.4f executable %s' % (nm, v, e['price'], e['C'], e['net'], e['executable']))
                else:
                    blk.append('   edge %s var %s: P_in %.4f cost %.4f fee %.5f net %+.4f executable %s' % (nm, v, e['P_in'], e['cost'], e['fee'], e['net'], e['executable']))
    for k in kill:
        blk.append(k)
    blk.append('--- JSON BEGIN ---')
    blk.append(json.dumps(frozen, sort_keys=True, indent=1))
    blk.append('--- JSON END ---')
    block_text = '\n'.join(blk) + '\n'
    md5 = hashlib.md5(block_text.encode()).hexdigest()
    P('=' * 118)
    P('6. FROZEN TABLE (everything between the markers is hashed; --score reads it back and never recomputes it)')
    P('=' * 118)
    P('=== FROZEN TABLE BEGIN ===')
    P(block_text.rstrip('\n'))
    P('=== FROZEN TABLE END ===')
    P('FROZEN TABLE MD5: %s' % md5)
    P()
    P('KILL RULES (frozen, repeated outside the hash for the reader):')
    for k in kill:
        P('  - ' + k)
    P()
    tot = sum(n for _, n in LOOKS)
    by = {}
    for w, n in LOOKS:
        by[w] = by.get(w, 0) + n
    P('7. LOOKS PRINTED IN THIS RUN (cells/cuts): %d total' % tot)
    for k in sorted(by):
        P('   %-40s %d' % (k, by[k]))
    P('   cuts of the data chosen: 1 window (all rows), 2 drift variants, 1 horizon (3 days), 2 series, 1 frame each (the newest <= cutoff), 1 fit rule, 1 lot rule; 0 alternatives tried after a print.')
    P('   **n_eff = 1 expiry (2026-12-31); the %d cells above are one bet seen %d ways.**' % (tot, tot))
    text = '\n'.join(out) + '\n'
    sys.stdout.write(text)
    return md5


# ------------------------------------------------------------------------------------------------ scoring (reads the frozen block)
def read_frozen(path):
    txt = open(path).read()
    m = re.search(r'=== FROZEN TABLE BEGIN ===\n(.*?)\n=== FROZEN TABLE END ===\n', txt, re.S)
    assert m, 'frozen block not found in ' + path
    block = m.group(1) + '\n'
    md5 = hashlib.md5(block.encode()).hexdigest()
    m2 = re.search(r'^FROZEN TABLE MD5: ([0-9a-f]{32})$', txt, re.M)
    assert m2, 'md5 line not found'
    j = re.search(r'--- JSON BEGIN ---\n(.*?)\n--- JSON END ---', block, re.S)
    return json.loads(j.group(1)), md5, m2.group(1)


def md5_in_md():
    if not os.path.exists(MD_PATH):
        return None
    m = re.search(r'Frozen table md5:\s*`?([0-9a-f]{32})`?', open(MD_PATH).read())
    return m.group(1) if m else None


def S_from_knots(knots, x):
    return S_at([(k[0], k[1], k[2]) for k in knots], x)


def score(selftest=None):
    print('=' * 100)
    print('P4 MONTH-END SCORE (reads the FROZEN table; never recomputes it)   **n_eff = 1 expiry: nothing here is an edge claim**')
    print('=' * 100)
    if not os.path.exists(OUT_PATH):
        print('PENDING: the frozen file %s does not exist yet.' % OUT_PATH)
        return
    fz, md5_calc, md5_line = read_frozen(OUT_PATH)
    md5_md = md5_in_md()
    ok = (md5_calc == md5_line) and (md5_md is None or md5_md == md5_calc)
    print('frozen block md5 recomputed from the .out.txt: %s' % md5_calc)
    print('md5 line in the .out.txt:                       %s  %s' % (md5_line, 'MATCH' if md5_calc == md5_line else 'MISMATCH'))
    print('md5 in the .md:                                 %s  %s' % (md5_md, 'MATCH' if md5_md == md5_calc else ('NOT IN THE .md' if md5_md is None else 'MISMATCH')))
    if not ok:
        print('TAMPER CHECK FAILED: the frozen table is not the one that was committed. Do not score; investigate.')
        return
    print('freeze: cutoff %s, age clock %s, last print %s' % (fz['cutoff_iso'], fz['freeze_clock_iso'], fz['last_print_date']))
    sv = json.load(open(os.path.join(DATA, 'meta', 'settle_values.json')))
    any_scored = False
    for kind in SPECS:
        s = fz['series'][kind]
        pr = None
        src = None
        if selftest and kind in selftest:
            pr, src = selftest[kind], 'SELFTEST SYNTHETIC PRINT (NOT A SCORE)'
        else:
            found = [(k, float(sv[k]['v'])) for k in s['print_keys'] if k in sv]
            if found:
                pr, src = found[0][1], 'settle_values.json %s' % found[0][0]
                if any(abs(v - pr) > 1e-9 for _, v in found):
                    print('   WARNING: settle_values keys disagree: %s' % found)
        print('-' * 100)
        print('%s' % s['label'])
        if pr is None:
            print('PENDING: the 12-31 print is not in data/meta/settle_values.json (looked for %s). Nothing to score yet; the frozen table above is untouched.' % ', '.join(s['print_keys']))
            continue
        any_scored = True
        print('print = %.4f   (source: %s)' % (pr, src))
        p = s['predictions']
        lo, hi = p['interval90']
        a, b = p['interval80']
        inside90 = lo <= pr <= hi
        inside80 = a <= pr <= b
        outside_id = None
        l05, u05 = p['id_bounds_p05']
        l95, u95 = p['id_bounds_p95']
        if l05 is not None and pr < l05:
            outside_id = 'BELOW the model-free lower bound of P05 (%.2f)' % l05
        if u95 is not None and pr > u95:
            outside_id = 'ABOVE the model-free upper bound of P95 (%.2f)' % u95
        print('K-A  frozen 90%% interval of the market fit [%.4f, %.4f]: print is %s -> %s' % (lo, hi, 'INSIDE' if inside90 else 'OUTSIDE',
                                                                                          'rule NOT triggered' if inside90 else 'RULE TRIGGERED ("wrong")'))
        print('     frozen 80%% interval [%.4f, %.4f]: %s.   model-free outer bounds (P05 lower %s, P95 upper %s): %s' % (
            a, b, 'inside' if inside80 else 'outside', l05, u95, outside_id or 'print inside them'))
        sample = {'Z': s['bench']['sample_Z'], 'T': s['bench']['sample_T']}
        pit_m = 1.0 - S_from_knots(s['knots'], pr)
        print('PIT (CDF at the print): market %.3f | B(Z) %.3f | B(T) %.3f      (0.5 = print at the median; < 0.05 or > 0.95 = outer tail)' % (
            pit_m, ecdf_le(sample['Z'], pr), ecdf_le(sample['T'], pr)))
        print('median error (print - median, c): market %+.2f | B(Z) %+.2f | B(T) %+.2f' % (
            (pr - p['market_median']) * 100, (pr - p['bench_Z_median']) * 100, (pr - p['bench_T_median']) * 100))
        br = {'mkt': [], 'Z': [], 'T': []}
        for r in s['rungs']:
            o = 1.0 if pr > r['K'] else 0.0
            br['mkt'].append((r['fit_S'] - o) ** 2)
            br['Z'].append((r['pZ'] - o) ** 2)
            br['T'].append((r['pT'] - o) ** 2)
        print('mean Brier over the %d rungs (nested rungs = ONE bet): market %.5f | B(Z) %.5f | B(T) %.5f   (lower is better; one expiry)' % (
            len(s['rungs']), sum(br['mkt']) / len(br['mkt']), sum(br['Z']) / len(br['Z']), sum(br['T']) / len(br['T'])))
        # package
        if kind == 'gas':
            e = s['edges']['package']['Z']
            ex = s['edges']['package']['T']
            pay = (1.0 if pr > 3.30 else 0.0) + (1.0 if pr <= 3.40 else 0.0)
            gross = pay - e['cost']
            print('K-B  CROSSTENOR-616 package (frozen cost %.4f, fee %.5f/ct, %s): payoff %.0f, gross return %+.2f c vs fee %.3f c -> %s; realized net %+.2f c per contract'
                  % (e['cost'], e['fee'], 'EXECUTABLE' if e['executable'] else 'NOT executable: scored as-if', pay, gross * 100, e['fee'] * 100,
                     'RETURNS LESS THAN THE FEE' if gross < e['fee'] else 'returns more than the fee', (gross - e['fee']) * 100))
            print('     frozen expected net per contract: B(Z) %+.2f c, B(T) %+.2f c (one realization of a bracket paying 2 or 1 is not a test of either)' % (e['net'] * 100, ex['net'] * 100))
        else:
            e = s['edges']['sell5']['Z']
            ex = s['edges']['sell5']['T']
            ret = e['price'] - (1.0 if pr > 5.00 else 0.0)
            print('K-B  SPREADMR-215 sell YES>5.00 (frozen bid %.4f, fee %.5f/ct, %s): gross return %+.2f c vs fee %.3f c -> %s; realized net %+.2f c per contract'
                  % (e['price'], e['fee'], 'EXECUTABLE' if e['executable'] else 'NOT executable: scored as-if', ret * 100, e['fee'] * 100,
                     'RETURNS LESS THAN THE FEE' if ret < e['fee'] else 'returns more than the fee', (ret - e['fee']) * 100))
            print('     frozen expected net per contract: B(Z) %+.2f c, B(T) %+.2f c' % (e['net'] * 100, ex['net'] * 100))
        print('**n_eff = 1 expiry: a pass proves nothing, a miss is not a miss rate; no edge claim follows from this line.**')
    if not any_scored:
        print('=' * 100)
        print('PENDING (no 12-31 print yet). Re-run `python3 -I research/notes/p4-monthend-freeze-2026-12-29.py --score` after the print is in data/meta/settle_values.json.')
    # MINM information
    for k in ('K:KXAAAGASMINM-26DEC31', 'K:KXAAAGASMAXM-26DEC31'):
        if k in sv:
            print('info: %s = %s (the month min/max print; frozen MINM 3.30 quote in the table, not scored as a distribution)' % (k, sv[k].get('v')))


def main():
    args = sys.argv[1:]
    if '--score' in args:
        selftest = None
        if '--selftest-print' in args:
            i = args.index('--selftest-print')
            selftest = {}
            for kv in args[i + 1].split(','):
                k, v = kv.split('=')
                selftest[k] = float(v)
            print('!!! SELFTEST: synthetic prints %s — this output is NOT a score and must not be quoted as one !!!' % selftest)
        score(selftest)
        return
    freeze()


if __name__ == '__main__':
    if REPO not in sys.path:
        sys.path.insert(0, REPO)
    main()
