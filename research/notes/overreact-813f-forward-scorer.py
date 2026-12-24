#!/usr/bin/env python3
"""OVERREACT-813 and OVERREACT-813-F forward scorer (Quant P8, 2026-12-24 bell C; written BEFORE the window's data exists).

Run it unchanged after each close; it never needs editing to score a new event.  Read-only on data/, no network,
no randomness.  It scores TWO rules side by side on the same decision frames, and reports both (813 keeps its losses):

  813    registered rule, centre = last END-labelled hourly candle close at or before the decision frame x series scale
         (research/notes/overreact-813-forward-interim-2026-12-24.py, copied not re-tuned).
  813-F  same rule, ONE change: centre = the decision frame's own perp `ref` x scale  (perps['P:<perp>']['ref']).
         Sd stays the trailing 168 hourly log-return sd of candles up to the frame, hours-to-close as in 813.

Rule (both): decision frame = last snapshot at or before close - 4 h.  Every threshold rung `T<K>` with best YES bid
yb in [0.03, 0.10], a posted NO ask `na`, and z = ln(K / centre) / (sd1 * sqrt(hours to close)) >= 1.0: buy 1 NO at `na`,
hold to settlement; net = (1 - y) - na - fee(na), fee(p) = ceil(7 * p * (1 - p)) / 100 per contract at 100 lots.

813-F window: events whose DECISION frame is after 2026-12-24 15:00Z (registered in
research/notes/overreact-813-forward-interim-2026-12-24.md).  Events with an earlier decision frame are listed for the
selection plumbing check only: their outcomes are NOT shown under 813-F (they were read before 813-F was registered).
Evaluation date and kill lines are the 813 ones (20 subject-days, pooled +1.0c and a 90% subject bootstrap lower bound
above 0, 2027-01-15); this script reports, it does not decide.

Outcomes (never guessed): data/meta/settled.json, then monotonicity inside the event, then the connector reads in
overreact-813-forward-outcomes.json (ticker without the K: prefix -> [y, 'read at ...']).  A rung with no outcome is PENDING.

Usage:  python3 -I -W ignore research/notes/overreact-813f-forward-scorer.py [--all]
        --all also prints 813 (registered centre) rows for pre-window events (selection + outcome) for comparison.
"""
import gzip, json, glob, math, os, sys, collections, datetime, random

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(os.path.dirname(HERE))
UTC = datetime.timezone.utc
CLOSE_START = datetime.datetime(2026, 12, 22, tzinfo=UTC).timestamp()      # 813 window: events closed on/after
F_DECISION_AFTER = datetime.datetime(2026, 12, 24, 15, 0, tzinfo=UTC).timestamp()   # 813-F: decision frame after
H = 4.0
PERP = {'KXBRENTD': ('KXBRENTFUTURE', 100.0), 'KXSILVERD': ('KXSILVERPERP', 10.0), 'KXGOLDD': ('KXGOLDPERP', 1000.0),
        'KXCOPPERD': ('KXCOPPERPERP', 1.0), 'KXNATGASD': ('KXHHGASFUTURE', 10.0)}
SHOW_ALL = '--all' in sys.argv


def iso(ts): return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')


def fee(p, C=100):
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0 / C


def strike_of(t):
    tail = t.split('-')[-1]
    if not tail.startswith('T'):
        return None
    try:
        return float(tail[1:])
    except ValueError:
        return None


OUTCOMES = {}
try:
    OUTCOMES = json.load(open(os.path.join(HERE, 'overreact-813-forward-outcomes.json')))
except FileNotFoundError:
    pass
settled = json.load(open(os.path.join(R, 'data', 'meta', 'settled.json')))
candles = json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))['candles']

frames = []   # (ts, {id: market}, perps)
for f in sorted(glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))):
    d = json.load(gzip.open(f))
    ms = {m['id']: m for m in d['markets'] if m.get('series') in PERP}
    frames.append((d['ts'], ms, d.get('perps', {})))
newest = frames[-1][0]
close_of = {}
for ts, ms, _ in frames:
    for m in ms.values():
        close_of[m['event']] = m['close']
events = sorted(e for e, c in close_of.items() if CLOSE_START <= c <= newest)


def sd1_and_lastclose(series, t_dec):
    pk, cs = PERP[series]
    cl = [c for c in candles[pk] if c[0] <= t_dec]
    if len(cl) < 100:
        return None
    w = cl[-169:]
    rets = [math.log(w[i][4] / w[i - 1][4]) for i in range(1, len(w)) if w[i - 1][4] > 0 and w[i][4] > 0]
    mu = sum(rets) / len(rets)
    sd1 = math.sqrt(sum((r - mu) ** 2 for r in rets) / (len(rets) - 1))
    return sd1, cl[-1][4] * cs


def outcome(ev, K):
    known = {}
    for k, v in settled.items():
        if k.startswith(ev + '-'):
            s = strike_of(k)
            if s is not None:
                known[s] = int(round(v[0]))
    for k, v in OUTCOMES.items():
        if ('K:' + k).startswith(ev + '-') or k.startswith(ev + '-'):
            s = strike_of(k)
            if s is not None:
                known[s] = int(v[0])
    if K in known:
        return known[K]
    if any(s >= K and y == 1 for s, y in known.items()):
        return 1
    if any(s <= K and y == 0 for s, y in known.items()):
        return 0
    return None


rows = {'813': [], '813F': []}
print('OVERREACT-813 / 813-F forward scorer.  newest frame %s, %d frames, events closed since 12-22: %d' % (iso(newest), len(frames), len(events)))
print('813-F window: decision frame after %s\n' % iso(F_DECISION_AFTER))
for ev in events:
    c = close_of[ev]
    cand = [(ts, ms, pp) for ts, ms, pp in frames if ts <= c - H * 3600 and any(m['event'] == ev for m in ms.values())]
    if not cand:
        print('  %-26s close %s  NO frame at or before close-4h' % (ev, iso(c)))
        continue
    ts, ms, pp = cand[-1]
    ser = ev.split('-')[0][2:]
    pk, cs = PERP[ser]
    sc = sd1_and_lastclose(ser, ts)
    p = pp.get('P:' + pk)
    if sc is None:
        print('  %-26s no candle history' % ev); continue
    sd1, c813 = sc
    cF = p['ref'] * cs if p and p.get('ref') is not None else None
    hrs = (c - ts) / 3600.0
    inwin = ts > F_DECISION_AFTER
    sel = {'813': 0, '813F': 0}
    for m in ms.values():
        if m['event'] != ev:
            continue
        K = strike_of(m['id'])
        if K is None or m.get('yb') is None or m.get('na') is None:
            continue
        if not (0.03 <= m['yb'] <= 0.10):
            continue
        for rule, centre in (('813', c813), ('813F', cF)):
            if centre is None:
                continue
            z = math.log(K / centre) / (sd1 * math.sqrt(hrs))
            if z >= 1.0:
                y = outcome(ev, K)
                rows[rule].append(dict(ev=ev, id=m['id'], K=K, yb=m['yb'], ybs=m.get('ybs'), na=m['na'], z=z, y=y, inwin=inwin,
                                       ts=ts, hrs=hrs, centre=centre))
                sel[rule] += 1
    tag = 'IN 813-F window' if inwin else 'pre-window (plumbing only)'
    print('  %-26s close %s  decision %s (%.2f h)  813 centre %.4f  813-F centre %s  sd1 %.5f  qualifying 813 %d / 813-F %d  [%s]' % (
        ev, iso(c), iso(ts), hrs, c813, '%.4f' % cF if cF else 'n/a', sd1, sel['813'], sel['813F'], tag))


def net(r):
    return None if r['y'] is None else (1 - r['y']) - r['na'] - fee(r['na'])


def report(rule, label, only_window):
    rs = [r for r in rows[rule] if (r['inwin'] or not only_window)]
    print('\n%s rungs%s:' % (label, '' if not only_window else ' (decision frame in window)'))
    for r in rs:
        n = net(r)
        show = r['inwin'] or rule == '813'
        print('  %-34s K=%-9g yb %.3f (size %s) NO ask %.3f  centre %.4f  z %+.2f  y=%s  net %s%s' % (
            r['id'][2:], r['K'], r['yb'], '%.0f' % r['ybs'] if r['ybs'] is not None else '?', r['na'], r['centre'], r['z'],
            ('?' if r['y'] is None else r['y']) if show else 'hidden',
            ('PENDING' if n is None else '%+.2fc' % (100 * n)) if show else 'hidden', '' if r['inwin'] else '  [pre-window]'))
    done = [r for r in rs if r['y'] is not None and (r['inwin'] or rule == '813')]
    subj = collections.defaultdict(list)
    for r in done:
        subj[r['ev']].append(net(r))
    print('  scored: %d contracts on %d subject-days (decision needs >= 20 subject-days, 2027-01-15); pending %d' % (
        len(done), len(subj), sum(1 for r in rs if r['y'] is None)))
    if done:
        pooled = sum(sum(v) for v in subj.values()) / len(done)
        means = [sum(v) / len(v) for v in subj.values()]
        print('  pooled net %+.2fc/contract; NO won %d of %d; mean of subject-day means %+.2fc' % (
            100 * pooled, sum(1 - r['y'] for r in done), len(done), 100 * sum(means) / len(means)))
        if len(subj) >= 2:
            rnd = random.Random(813)
            keys = sorted(subj)
            bs = []
            for _ in range(2000):
                pick = [keys[rnd.randrange(len(keys))] for _ in keys]
                tot = sum(sum(subj[k]) for k in pick)
                cnt = sum(len(subj[k]) for k in pick)
                bs.append(tot / cnt)
            bs.sort()
            print('  subject-day bootstrap (seed 813, 2000): 5th pct %+.2fc (kill line needs pooled > +1.0c AND 5th pct > 0 at n >= 20)' % (100 * bs[100]))


report('813F', '813-F (frame-ref centre)', True)
if SHOW_ALL:
    report('813', '813 (registered hourly-close centre), all events since 12-22', False)
else:
    report('813', '813 (registered hourly-close centre), all events since 12-22', False)
