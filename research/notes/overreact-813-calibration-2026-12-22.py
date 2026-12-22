#!/usr/bin/env python3
"""OVERREACT-813: favourite-longshot calibration of SETTLED commodity markets from public Kalshi history.
Reads ONLY research/notes/overreact-813-raw/ (connector results transcribed to JSON lines) and data/ (read-only:
data/snaps frames and data/cache/perp_candles.json).  No network, no randomness except a seeded bootstrap.
Run from anywhere:  python3 -I research/notes/overreact-813-calibration-2026-12-22.py
Every number in research/ideas/OVERREACT-813.md and research/notes/overreact-813-calibration-2026-12-22.md is a line of this output.
Stdlib only.
"""
import collections, datetime, glob, gzip, json, math, os, random, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
RAW = os.path.join(R, 'research', 'notes', 'overreact-813-raw')
UTC = datetime.timezone.utc
BOOT_B = 5000
SEED = 811


def out(*a):
    print(*a)


def fee(p, C=100):
    """taker fee in dollars PER CONTRACT: ceil(0.07*C*p*(1-p)) rounded up to the cent on a C-contract order / C."""
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0 / C


def iso(ts): return datetime.datetime.fromtimestamp(ts, UTC).strftime('%Y-%m-%d %H:%MZ')
def parse_iso(s): return datetime.datetime.strptime(s[:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=UTC).timestamp()


# ------------------------------------------------------------------ load raw connector results
def load_jsonl(name):
    rows = []
    with open(os.path.join(RAW, name)) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


mk = load_jsonl('markets.jsonl')
probes = load_jsonl('probes.jsonl')
seen = {}
for m in mk:
    assert m['status'] == 'finalized', m['ticker']
    assert m['result'] in ('yes', 'no'), m['ticker']
    lp = float(m['last_price_dollars'])
    assert 0 < lp < 1, m['ticker']
    assert m['ticker'] not in seen, 'duplicate ' + m['ticker']
    seen[m['ticker']] = m
mk = [seen[t] for t in sorted(seen)]


def series_of(t): return t.split('-')[0]


def strike_of(t):
    """threshold strike from the ticker tail; None for non-threshold markets"""
    tail = t.split('-')[-1]
    s = tail.lstrip('T')
    s = s.replace('P', '.')
    try:
        return float(s)
    except ValueError:
        return None


FAMILY = {
    'KXAAAGASD': 'retail fuel (AAA gas/diesel)', 'KXAAAGASW': 'retail fuel (AAA gas/diesel)', 'KXAAAGASM': 'retail fuel (AAA gas/diesel)',
    'KXDIESELD': 'retail fuel (AAA gas/diesel)', 'KXDIESELW': 'retail fuel (AAA gas/diesel)', 'KXDIESELMON': 'retail fuel (AAA gas/diesel)',
    'KXAAAGASMINM': 'path (monthly min)',
    'KXWTI': 'exchange/Pyth commodity ladders', 'KXBRENTD': 'exchange/Pyth commodity ladders', 'KXBRENTMON': 'exchange/Pyth commodity ladders',
    'KXGOLDD': 'exchange/Pyth commodity ladders', 'KXSILVERD': 'exchange/Pyth commodity ladders', 'KXSILVERMON': 'exchange/Pyth commodity ladders',
    'KXCOPPERD': 'exchange/Pyth commodity ladders', 'KXNATGASD': 'exchange/Pyth commodity ladders', 'KXNATGASMON': 'exchange/Pyth commodity ladders',
}
for m in mk:
    m['series'] = series_of(m['ticker'])
    assert m['series'] in FAMILY, m['series']
    m['family'] = FAMILY[m['series']]
    m['last'] = float(m['last_price_dollars'])
    m['y'] = 1 if m['result'] == 'yes' else 0
    m['K'] = strike_of(m['ticker'])
    m['close_ts'] = parse_iso(m['close_time'])
    m['ev'] = m['event_ticker']
    m['cents'] = int(round(m['last'] * 100))

evs = sorted(set(m['ev'] for m in mk))
out('=' * 100)
out('OVERREACT-813 calibration script. Raw: markets.jsonl %d finalized markets, %d events; probes.jsonl %d lines' % (len(mk), len(evs), len(probes)))
out('=' * 100)

# ------------------------------------------------------------------ 0. integrity: monotone results inside each threshold event
out('\n[0] INTEGRITY (threshold events: YES at K implies YES at every lower K; min-path event: YES at K implies YES at every higher K)')
bracket = {}
bad = 0
for e in evs:
    ms = [m for m in mk if m['ev'] == e and m['K'] is not None]
    path = series_of(e) == 'KXAAAGASMINM'
    ms.sort(key=lambda m: m['K'])
    ys = [m['y'] for m in ms]
    ok = all(ys[i] >= ys[i + 1] for i in range(len(ys) - 1)) if not path else all(ys[i] <= ys[i + 1] for i in range(len(ys) - 1))
    if not ok:
        bad += 1
        out('  NON-MONOTONE', e, [(m['K'], m['y']) for m in ms])
    if not path:
        yes_k = [m['K'] for m in ms if m['y'] == 1]
        no_k = [m['K'] for m in ms if m['y'] == 0]
        bracket[e] = (max(yes_k) if yes_k else None, min(no_k) if no_k else None)
out('  events checked %d, non-monotone %d' % (len(evs), bad))
assert bad == 0
out('  settle bracket (lo = highest YES strike, hi = lowest NO strike) per threshold event:')
for e in evs:
    if e in bracket:
        lo, hi = bracket[e]
        out('   %-24s n=%2d  lo=%s hi=%s' % (e, sum(1 for m in mk if m['ev'] == e), lo, hi))

# ------------------------------------------------------------------ 1. reachability
out('\n[1] REACHABILITY: what the public connector returned per series (settled markets are reachable ONLY by get_market on a guessed ticker)')
by_series = collections.defaultdict(list)
for m in mk:
    by_series[m['series']].append(m)
n404 = collections.Counter()
for p in probes:
    if p['call'] in ('get_market', 'get_event_odds') and p['outcome'].startswith(('HTTP 404', 'all HTTP 404')):
        parts = p['arg'].split('|')
        s = series_of(parts[0])
        n404[s] += len(parts)
MON = {m: i + 1 for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'])}


def probe_date(arg):
    tok = arg.split('|')[0].split('-')
    for t in tok[1:3]:
        mm = re.match(r'^(\d\d)([A-Z]{3})(\d\d)', t)
        if mm and mm.group(2) in MON:
            a, b = int(mm.group(1)), int(mm.group(3))
            yy, dd = (a, b) if a == 26 else (b, a)
            return '20%02d-%02d-%02d' % (yy, MON[mm.group(2)], dd)
    return None


earliest_probe = {}
for p in probes:
    if p['call'] in ('get_market', 'get_event_odds') and p['outcome'].startswith(('HTTP 404', 'all HTTP 404', 'event metadata')):
        d = probe_date(p['arg'])
        s_ = series_of(p['arg'].split('|')[0])
        if d and (s_ not in earliest_probe or d < earliest_probe[s_]):
            earliest_probe[s_] = d
for m in mk:
    d = iso(m['close_ts'])[:10]
    if m['series'] not in earliest_probe or d < earliest_probe[m['series']]:
        earliest_probe[m['series']] = d
hdr = '  %-13s %6s %7s %-11s %-11s %8s %9s  %s'
out(hdr % ('series', 'events', 'markets', 'first close', 'last close', '404s', 'hit rate', 'earliest event date probed'))
tot = [0, 0, 0]
for s in sorted(by_series):
    ms = by_series[s]
    es = set(m['ev'] for m in ms)
    closes = sorted(m['close_ts'] for m in ms)
    hits = len(ms)
    nf = n404.get(s, 0)
    out(hdr % (s, len(es), hits, iso(closes[0])[:10], iso(closes[-1])[:10], nf, '%.0f%%' % (100.0 * hits / (hits + nf)), earliest_probe.get(s, '')))
    tot[0] += len(es); tot[1] += hits; tot[2] += nf
out(hdr % ('ALL SERIES', tot[0], tot[1], '', '', tot[2], '%.0f%%' % (100.0 * tot[1] / (tot[1] + tot[2])), ''))
other404 = {s: c for s, c in n404.items() if s not in by_series}
out('  series probed with ONLY 404s (no market reached): ' + ', '.join('%s %d (earliest date probed %s)' % (s, other404[s], earliest_probe.get(s, '?')) for s in sorted(other404)))
firsts = collections.defaultdict(list)
for e in evs:
    firsts[series_of(e)].append(e)
out('  events per series: ' + '; '.join('%s: %s' % (s, ', '.join(x.split('-', 1)[1] for x in sorted(v))) for s, v in sorted(firsts.items())))
out('  search_markets (3 queries saved in raw/): all events returned were OPEN; the tool never listed a settled event, so settled history cannot be enumerated.')
out('  get_event_odds on a settled event returns event metadata and markets [] (coverage scope "open outcomes"), so it confirms an event exists but not its strikes.')
out('  get_market_orderbook on a finalized market returns empty yes/no books; there is no price history, no trade timestamp, no quote history.')

# ------------------------------------------------------------------ calibration machinery
bucket_edges = [(1, 4, '1-4c'), (5, 9, '5-9c'), (10, 19, '10-19c'), (20, 29, '20-29c'), (30, 39, '30-39c'), (40, 49, '40-49c'),
                (50, 59, '50-59c'), (60, 69, '60-69c'), (70, 79, '70-79c'), (80, 89, '80-89c'), (90, 94, '90-94c'), (95, 99, '95-99c')]


def bucket(c):
    for lo, hi, lab in bucket_edges:
        if lo <= c <= hi:
            return lab
    raise ValueError(c)


def yes_net(m):
    """taker buys YES at the price: +1 if YES wins, minus price, minus fee"""
    p = m['price']
    return m['y'] - p - fee(p)


def no_net(m):
    p = m['price']
    return (1 - m['y']) - (1 - p) - fee(p)


def boot_ci(rows, fn, rng):
    """cluster bootstrap over events: resample events with replacement, pooled mean of fn over the resampled markets"""
    byev = collections.defaultdict(list)
    for r in rows:
        byev[r['ev']].append(fn(r))
    keys = sorted(byev)
    if len(keys) < 2:
        return None
    est = []
    for _ in range(BOOT_B):
        s = 0.0; n = 0
        for _k in range(len(keys)):
            v = byev[keys[rng.randrange(len(keys))]]
            s += sum(v); n += len(v)
        est.append(s / n)
    est.sort()
    return est[int(0.05 * BOOT_B)], est[int(0.95 * BOOT_B) - 1]


def table(rows, title, rng, clus='evt'):
    out('\n' + title)
    h = '  %-8s %5s %7s %9s %9s %12s %12s  %s'
    out(h % ('bucket', 'n mkt', 'n ' + clus, 'mean px', 'YES freq', 'BUY-YES net', 'BUY-NO net', 'BUY-NO 90% cluster-bootstrap CI (c/contract)'))
    for lo, hi, lab in bucket_edges:
        rs = [r for r in rows if lo <= int(round(r['price'] * 100)) <= hi]
        if not rs:
            continue
        n = len(rs); ne = len(set(r['ev'] for r in rs))
        mp = sum(r['price'] for r in rs) / n
        yf = sum(r['y'] for r in rs) / n
        yn = 100 * sum(yes_net(r) for r in rs) / n
        nn = 100 * sum(no_net(r) for r in rs) / n
        ci = boot_ci(rs, no_net, rng)
        cis = 'n/a (%d cluster)' % ne if ci is None else '[%+.2f, %+.2f]' % (100 * ci[0], 100 * ci[1])
        out(h % (lab, n, ne, '%.3f' % mp, '%.3f' % yf, '%+.2fc' % yn, '%+.2fc' % nn, cis))
    n = len(rows)
    if n:
        out('  TOTAL    %5d %7d' % (n, len(set(r['ev'] for r in rows))))


for m in mk:
    m['price'] = m['last']

rng = random.Random(SEED)

# ------------------------------------------------------------------ 2. terminal-last calibration
out('\n[2] CALIBRATION ON THE CONNECTOR\'S `last_price_dollars` OF FINALIZED MARKETS (n=%d markets, %d clusters = events)' % (len(mk), len(evs)))
out('    TIMING CAVEAT: get_market returns no trade timestamp. `last` is the last print before the market stopped trading; for AAA ladders the')
out('    number is known to the participants at close, so the print converges to 0.01/0.99. The share of terminal prints below is the first thing to read.')
term = [m for m in mk if m['cents'] in (1, 99)]
out('    prints at exactly 1c or 99c: %d of %d markets (%.1f%%); of those, outcome = side the print points to: %d of %d (%.1f%%)' % (
    len(term), len(mk), 100.0 * len(term) / len(mk), sum(1 for m in term if (m['cents'] == 99) == (m['y'] == 1)), len(term),
    100.0 * sum(1 for m in term if (m['cents'] == 99) == (m['y'] == 1)) / len(term)))
nonterm = [m for m in mk if m['cents'] not in (1, 99)]
out('    prints strictly between 2c and 98c ("live" prints): %d markets in %d events' % (len(nonterm), len(set(m['ev'] for m in nonterm))))
by_fam_live = collections.Counter(m['family'] for m in nonterm)
out('    live prints by family: ' + '; '.join('%s %d' % (k, v) for k, v in sorted(by_fam_live.items())))
table(mk, '  2a. ALL finalized markets in the sample', rng)
for fam in sorted(set(m['family'] for m in mk)):
    rows = [m for m in mk if m['family'] == fam]
    out('\n  family: %s  (n=%d markets, %d events)' % (fam, len(rows), len(set(r['ev'] for r in rows))))
    table(rows, '  2b. ' + fam, rng)

# ------------------------------------------------------------------ 2c. wings vs money (distance from the settle bracket)
out('\n[2c] WINGS vs MONEY: distance of the strike from the midpoint of the settle bracket, in % of the midpoint (threshold events whose bracket is <= 2% wide)')
dist_rows = []
skipped = collections.Counter()
for m in mk:
    e = m['ev']
    if e not in bracket or m['K'] is None:
        skipped['path/none'] += 1
        continue
    lo, hi = bracket[e]
    if lo is None or hi is None:
        skipped['one-sided bracket'] += 1
        continue
    mid = 0.5 * (lo + hi)
    if (hi - lo) / mid > 0.02:
        skipped['bracket wider than 2%'] += 1
        continue
    m['dist'] = abs(m['K'] - mid) / mid * 100.0
    dist_rows.append(m)
out('    skipped: ' + ', '.join('%s %d' % (k, v) for k, v in sorted(skipped.items())) + '; kept %d markets in %d events' % (len(dist_rows), len(set(m['ev'] for m in dist_rows))))
for lab, lo, hi in [('near (<1%)', 0, 1), ('mid (1-3%)', 1, 3), ('far (>=3%)', 3, 1e9)]:
    rs = [m for m in dist_rows if lo <= m['dist'] < hi]
    if not rs:
        continue
    out('  %-12s n=%3d  events=%2d  live prints (2-98c) %2d  YES freq %.3f  mean px %.3f  BUY-NO net %+.2fc  BUY-YES net %+.2fc' % (
        lab, len(rs), len(set(r['ev'] for r in rs)), sum(1 for r in rs if r['cents'] not in (1, 99)),
        sum(r['y'] for r in rs) / len(rs), sum(r['price'] for r in rs) / len(rs),
        100 * sum(no_net(r) for r in rs) / len(rs), 100 * sum(yes_net(r) for r in rs) / len(rs)))
out('  wing = the far/mid classes; "% of midpoint" is not volatility-scaled: the same % distance is many more daily s.d. for AAA gas than for Brent/silver/gas futures, so the split is descriptive only.')

# ------------------------------------------------------------------ 2d. longshot buyers on the live prints
out('\n[2d] LIVE-PRINT LONGSHOTS (2c-10c) and FAVOURITES (90c-98c), connector sample')
for lab, lo, hi in [('YES-side longshots 2-10c', 2, 10), ('YES-side favourites 90-98c', 90, 98)]:
    rs = [m for m in mk if lo <= m['cents'] <= hi]
    if rs:
        ne = len(set(r['ev'] for r in rs))
        ci = boot_ci(rs, no_net, random.Random(SEED))
        out('  %-28s n=%2d markets %2d events  YES won %d (%.1f%%)  mean px %.3f  BUY-NO net %+.2fc  BUY-YES net %+.2fc  BUY-NO CI %s' % (
            lab, len(rs), ne, sum(r['y'] for r in rs), 100.0 * sum(r['y'] for r in rs) / len(rs), sum(r['price'] for r in rs) / len(rs),
            100 * sum(no_net(r) for r in rs) / len(rs), 100 * sum(yes_net(r) for r in rs) / len(rs),
            'n/a' if ci is None else '[%+.2f, %+.2f]' % (100 * ci[0], 100 * ci[1])))
live_long = [m for m in mk if 2 <= m['cents'] <= 10]
out('  the live longshot markets, one per line (event, strike, last, result, volume, OI):')
for m in sorted(live_long, key=lambda x: (x['ev'], x['K'] or 0)):
    out('    %-24s K=%-8s last %.2f  %-3s vol %9.0f  oi %9.0f' % (m['ev'], m['K'], m['last'], m['result'], float(m['volume_fp']), float(m['open_interest_fp'])))

# ------------------------------------------------------------------ 3. ledger frames: price at fixed horizons before close, outcomes from fresh connector brackets
out('\n[3] HORIZON TABLE FROM THE LEDGER (data/snaps frames, `last` = last trade as of the frame) for the 12 events closed 12-20/12-21 whose settle bracket is in markets.jsonl')
LEDGER_EVENTS = ['K:KXAAAGASD-26DEC20', 'K:KXAAAGASD-26DEC21', 'K:KXAAAGASW-26DEC21', 'K:KXDIESELD-26DEC20', 'K:KXDIESELD-26DEC21', 'K:KXDIESELW-26DEC21',
                 'K:KXBRENTD-26DEC2117', 'K:KXCOPPERD-26DEC2117', 'K:KXGOLDD-26DEC2117', 'K:KXNATGASD-26DEC2117', 'K:KXSILVERD-26DEC2117', 'K:KXWTI-26DEC2118']
SUBJECT = {  # D and W ladders of one date are ONE settled number
    'K:KXAAAGASD-26DEC20': 'gas 12-20', 'K:KXAAAGASD-26DEC21': 'gas 12-21', 'K:KXAAAGASW-26DEC21': 'gas 12-21',
    'K:KXDIESELD-26DEC20': 'diesel 12-20', 'K:KXDIESELD-26DEC21': 'diesel 12-21', 'K:KXDIESELW-26DEC21': 'diesel 12-21',
    'K:KXBRENTD-26DEC2117': 'brent 12-21', 'K:KXCOPPERD-26DEC2117': 'copper 12-21', 'K:KXGOLDD-26DEC2117': 'gold 12-21',
    'K:KXNATGASD-26DEC2117': 'natgas 12-21', 'K:KXSILVERD-26DEC2117': 'silver 12-21', 'K:KXWTI-26DEC2118': 'wti 12-21'}
files = sorted(glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz')))
frames = []
for f in files:
    d = json.load(gzip.open(f))
    frames.append((d['ts'], {m['id']: m for m in d['markets'] if m['event'] in LEDGER_EVENTS}))
out('  frames read: %d (%s to %s); ledger events %d, subjects %d' % (len(frames), iso(frames[0][0]), iso(frames[-1][0]), len(LEDGER_EVENTS), len(set(SUBJECT.values()))))
conn_bracket = {}
for e in LEDGER_EVENTS:
    conn_bracket[e] = bracket[e[2:]]
    assert None not in conn_bracket[e], e


def outcome_from_bracket(e, K):
    lo, hi = conn_bracket[e]
    if K <= lo:
        return 1
    if K >= hi:
        return 0
    return None  # strictly between lo and hi: undetermined (should not happen for adjacent probes)


undetermined = 0
nolast = {}
horiz_rows = {h: [] for h in (4, 2, 1)}
close_of = {}
for ts, ms in frames:
    for i, m in ms.items():
        close_of[m['event']] = m['close']
for h in (4, 2, 1):
    for e in LEDGER_EVENTS:
        c = close_of[e]
        cand = [(ts, ms) for ts, ms in frames if ts <= c - h * 3600 and any(mm['event'] == e for mm in ms.values())]
        if not cand:
            continue
        ts, ms = cand[-1]
        for i, m in sorted(ms.items()):
            if m['event'] != e:
                continue
            if m.get('last') is None:
                if m.get('na') is not None:
                    nolast.setdefault(h, []).append((e, m['strike']['floor'], m.get('yb'), m.get('na')))
                continue
            K = m['strike']['floor']
            y = outcome_from_bracket(e, K)
            if y is None:
                undetermined += 1
                continue
            horiz_rows[h].append({'ev': SUBJECT[e], 'event': e, 'K': K, 'price': float(m['last']), 'cents': int(round(m['last'] * 100)), 'y': y,
                                  'hrs': (c - ts) / 3600.0, 'yb': m.get('yb'), 'na': m.get('na'), 'ybs': m.get('ybs')})
out('  rungs whose outcome is undetermined by the connector bracket (strike strictly inside (lo, hi)): %d (dropped)' % undetermined)
for h in (4, 2, 1):
    rows = horiz_rows[h]
    out('  horizon %dh: %d rung-prints, actual hours to close %.2f-%.2f' % (h, len(rows), min(r['hrs'] for r in rows), max(r['hrs'] for r in rows)))
    # cluster = subject (D and W of one date share a settled number)
    table(rows, '  [3-%dh] last trade as of the frame %d h before close; cluster = settled subject (D and W of one date merged)' % (h, h), random.Random(SEED), clus='subj')

# ------------------------------------------------------------------ 3b. how stale is a terminal print? compare the ledger last at 1h with the connector terminal last
out('\n[3b] SAME 12-20/12-21 MARKETS: ledger last at the final frame at or before close-1h vs the connector terminal last')
cmp_rows = []
mk_by_t = {m['ticker']: m for m in mk}
for e in LEDGER_EVENTS:
    for r in horiz_rows[1]:
        pass
n_cmp = 0
for ts, ms in frames:
    pass
last_seen = {}
for ts, ms in frames:
    for i, m in ms.items():
        if ts <= m['close'] - 3600 and m.get('last') is not None:
            last_seen[i] = m['last']
diffs = []
for t, m in sorted(mk_by_t.items()):
    key = 'K:' + t
    if key in last_seen and m['ev'] in [x[2:] for x in LEDGER_EVENTS]:
        diffs.append((t, last_seen[key], m['last'], m['y']))
for d in diffs:
    out('   %-36s ledger last (<= close-1h) %.2f  connector terminal last %.2f  result %d' % (d[0], d[1], d[2], d[3]))
out('   n compared %d; mean |difference| %.3f; markets where the connector terminal last is 1c/99c but the ledger last at close-1h was between 3c and 97c: %d' % (
    len(diffs), sum(abs(d[1] - d[2]) for d in diffs) / max(1, len(diffs)), sum(1 for d in diffs if 0.03 <= d[1] <= 0.97 and d[2] in (0.01, 0.99))))

# ------------------------------------------------------------------ 4. pre-registered rule evaluated where the data allow
out('\n[4] PRE-REGISTERED RULE (parameters fixed in this file before its first run, but AFTER the author had read the raw get_market results, so 4a is IN-SAMPLE; 4b uses prices with a true timestamp): BUY NO (taker) on any threshold rung whose YES price is 3c-10c, at least H=4 h before close,')
out('    and whose strike lies at least z>=1.0 one-horizon s.d. above the perp-implied centre (centre = perp ref at the decision time; s.d. = trailing 168-candle hourly log-return s.d. * sqrt(H)).')
with open(os.path.join(R, 'data', 'cache', 'perp_candles.json')) as f:
    candles = json.load(f)['candles']
PERP = {'KXBRENTMON': ('KXBRENTFUTURE', 100.0), 'KXSILVERMON': ('KXSILVERPERP', 10.0), 'KXNATGASMON': ('KXHHGASFUTURE', 10.0),
        'KXBRENTD': ('KXBRENTFUTURE', 100.0), 'KXSILVERD': ('KXSILVERPERP', 10.0), 'KXGOLDD': ('KXGOLDPERP', 1000.0), 'KXCOPPERD': ('KXCOPPERPERP', 1.0),
        'KXNATGASD': ('KXHHGASFUTURE', 10.0)}


def perp_centre(series, t_dec):
    pk, cs = PERP[series]
    cl = [c for c in candles[pk] if c[0] <= t_dec]   # candle ts is the END label of the hour
    if len(cl) < 100:
        return None
    last = cl[-1]
    window = cl[-169:]
    rets = [math.log(window[i][4] / window[i - 1][4]) for i in range(1, len(window)) if window[i - 1][4] > 0 and window[i][4] > 0]
    mu = sum(rets) / len(rets)
    sd1 = math.sqrt(sum((r - mu) ** 2 for r in rets) / (len(rets) - 1))
    return last[4] * cs, sd1, last[0]


H = 4
cand = []
for m in mk:
    if m['series'] not in PERP or m['K'] is None:
        continue
    t_dec = m['close_ts'] - H * 3600
    pc = perp_centre(m['series'], t_dec)
    if pc is None:
        continue
    centre, sd1, cts = pc
    z = math.log(m['K'] / centre) / (sd1 * math.sqrt(H))
    m['z'] = z
    m['centre'] = centre
    cand.append(m)
out('  markets with a perp centre at close-%dh: %d (events %d); the candle store starts 2026-11-22/23, so 7-day s.d. windows exist only from about 11-30' % (H, len(cand), len(set(m['ev'] for m in cand))))
hit = [m for m in cand if 3 <= m['cents'] <= 10 and m['z'] >= 1.0]
out('  qualifying (3-10c terminal print AND z >= 1.0): %d markets, %d events, %d distinct dates' % (len(hit), len(set(m['ev'] for m in hit)), len(set(m['ev'].split('-')[1][:5] for m in hit))))
for m in sorted(hit, key=lambda x: (x['ev'], x['K'])):
    out('    %-24s K=%-8s last %.2f  centre %.3f  z %+.2f  result %-3s  BUY-NO net %+.2fc' % (m['ev'], m['K'], m['last'], m['centre'], m['z'], m['result'], 100 * no_net(m)))
if hit:
    out('  pooled BUY-NO net %+.2fc/contract over %d markets; NO won %d of %d' % (100 * sum(no_net(m) for m in hit) / len(hit), len(hit), sum(1 - m['y'] for m in hit), len(hit)))
    byd = collections.defaultdict(list)
    for m in hit:
        byd[m['ev']].append(no_net(m))
    out('  per-event mean BUY-NO net (c): ' + '; '.join('%s %+.2f' % (k, 100 * sum(v) / len(v)) for k, v in sorted(byd.items())))
out('  READING [4a]: the timing of every connector `last` is unknown, so "at least H hours before close" cannot be enforced; the list above is the rule applied to the terminal print as if it were a 4 h print, and it is in-sample (parameters chosen after the raw results were read). It is %d markets on %d settlement dates: counts as no evidence.' % (len(hit), len(set(m['ev'].split('-')[1][:5] for m in hit))))

# ------------------------------------------------------------------ 4b. rule on ledger prices that are dated (frame at about close-4h)
out('\n[4b] SAME RULE ON DATED PRICES: ledger `last` at the frame about 4 h before close (12-21 ladders with a perp: Brent, silver, gold, copper, natgas); AAA and WTI excluded (no perp centre / 19:30Z settle)')
rows4 = []
for r in horiz_rows[4]:
    ser = r['event'].split('-')[0][2:]
    if ser not in PERP:
        continue
    t_dec = close_of[r['event']] - r['hrs'] * 3600
    pc = perp_centre(ser, t_dec)
    if pc is None:
        continue
    centre, sd1, cts = pc
    r2 = dict(r); r2['series'] = ser; r2['centre'] = centre
    r2['z'] = math.log(r['K'] / centre) / (sd1 * math.sqrt(r['hrs']))
    rows4.append(r2)
out('  rung-prints with a perp centre: %d in %d settled subjects' % (len(rows4), len(set(r['ev'] for r in rows4))))
q = [r for r in rows4 if 3 <= r['cents'] <= 10 and r['z'] >= 1.0]
out('  qualifying (last 3-10c AND z >= 1.0 at about close-4h): %d markets, %d subjects' % (len(q), len(set(r['ev'] for r in q))))
for r in sorted(q, key=lambda x: (x['event'], x['K'])):
    out('    %-24s K=%-8s last %.2f  centre %.3f  z %+.2f  result %d  BUY-NO net %+.2fc' % (r['event'], r['K'], r['price'], r['centre'], r['z'], r['y'], 100 * no_net(r)))
if q:
    out('  pooled BUY-NO net %+.2fc/contract; NO won %d of %d' % (100 * sum(no_net(r) for r in q) / len(q), sum(1 - r['y'] for r in q), len(q)))
allq = [r for r in rows4 if 3 <= r['cents'] <= 10]
out('  for comparison, ALL 3-10c rung-prints at about close-4h with a perp (no z filter): %d markets, %d subjects, YES won %d, BUY-NO net %+.2fc' % (
    len(allq), len(set(r['ev'] for r in allq)), sum(r['y'] for r in allq), 100 * sum(no_net(r) for r in allq) / max(1, len(allq))))

# ------------------------------------------------------------------ 4c. the tradable version: buy NO at the NO ask when the YES bid is 3c-10c (what a taker seller of the wing would really pay)
out('\n[4c] TRADABLE LONGSHOT SELL: ledger frames, buy NO at the quoted NO ask (= 1 - best YES bid) on rungs whose best YES bid is 3c-10c; cluster = settled subject')
for h in (4, 2, 1):
    rs = [r for r in horiz_rows[h] if r.get('yb') is not None and r.get('na') is not None and 0.03 <= r['yb'] <= 0.10]
    # a NO taker pays the NO ask
    def nn(r): return (1 - r['y']) - r['na'] - fee(r['na'])
    allw = [r for r in horiz_rows[h] if r.get('na') is not None and r['na'] >= 0.90]
    out('  horizon %dh: rungs with YES bid 3-10c and a NO ask: %d (subjects %d), YES won %d; mean NO ask %.3f; BUY-NO net at the ask %+.2fc/contract' % (
        h, len(rs), len(set(r['ev'] for r in rs)), sum(r['y'] for r in rs), (sum(r['na'] for r in rs) / len(rs)) if rs else float('nan'),
        100 * sum(nn(r) for r in rs) / len(rs) if rs else float('nan')))
    if rs:
        ci = boot_ci([dict(r, price=r['na']) for r in rs], lambda r: nn(r), random.Random(SEED))
        out('      90%% subject-bootstrap CI: %s ; per rung: ' % ('n/a (1 subject)' if ci is None else '[%+.2f, %+.2f]' % (100 * ci[0], 100 * ci[1])) +
            '; '.join('%s K=%s bid %.2f ask(NO) %.2f y=%d' % (r['event'].split('-')[1][:7] + '/' + r['event'].split('-')[0][4:], r['K'], r['yb'], r['na'], r['y']) for r in sorted(rs, key=lambda x: (x['event'], x['K']))))
    if rs:
        out('      YES-bid size (contracts) on those rungs: ' + ', '.join('%.0f' % (r['ybs'] or 0) for r in sorted(rs, key=lambda x: (x['event'], x['K']))))
    wings_no_bid = [r for r in horiz_rows[h] if r['cents'] <= 10 and (r.get('yb') is None)]
    out('      rungs whose last trade is 1-10c and that carry NO YES bid at all (nobody to sell the wing to): %d of %d rungs with a last trade at or below 10c' % (len(wings_no_bid), sum(1 for r in horiz_rows[h] if r['cents'] <= 10)))

# ------------------------------------------------------------------ 5. power / what sample would speak
out('\n[5] POWER: independent clusters needed for the longshot-seller rule to show +1c/contract at 2 standard errors')
out('    per-contract BUY-NO payoff s.d. at YES price p is sqrt(p(1-p)); clusters are events, rungs inside one ladder are NOT independent, so each ladder counts as ONE draw per rung price band.')
for p in (0.03, 0.05, 0.08, 0.10):
    sd = math.sqrt(p * (1 - p)) * 100
    for edge in (1.0, 2.0):
        n = (2 * sd / edge) ** 2
        out('    p=%.2f  sd %.1fc  edge +%.0fc  independent contracts needed %6.0f' % (p, sd, edge, n))
live = [m for m in mk if m['cents'] not in (1, 99)]
out('    if one independent settled ladder contributes about 1 rung per price band per day, at 3 independent commodity ladders/day the fund collects about 3 contracts/day per band:')
out('    p=0.05, +1c, 2 SE needs about %.0f contracts = %.0f ladder-days (%.1f years of 3 ladders/day).' % (
    (2 * math.sqrt(0.05 * 0.95) * 100) ** 2, (2 * math.sqrt(0.05 * 0.95) * 100) ** 2 / 3, (2 * math.sqrt(0.05 * 0.95) * 100) ** 2 / 3 / 365.0))
out('    for a bias of the size the Kalshi paper implies (5c contract winning 3%% of the time = +2c to the NO seller before fees; fee at 95c NO = %.2fc) the number is smaller:' % (100 * fee(0.05)))
sd = math.sqrt(0.03 * 0.97) * 100
edge = 2.0 - 100 * fee(0.05)
out('    edge net of fee +%.2fc, sd %.1fc -> %.0f contracts for 2 SE.' % (edge, sd, (2 * sd / edge) ** 2))

out('\nDONE')
