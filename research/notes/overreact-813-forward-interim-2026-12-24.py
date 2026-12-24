#!/usr/bin/env python3
"""OVERREACT-813 forward window, INTERIM read (2026-12-24, Quant P8, bell E).

Applies the rule pre-registered in research/ideas/OVERREACT-813.md (section "Pre-registered rule") unchanged, to
every perp-anchored daily ladder event that CLOSED on or after 2026-12-22 and has closed by the newest ledger
frame.  It does not decide anything: the pre-registered evaluation is 2027-01-15 with >= 20 subject-days.

Rule (copied, not re-tuned): at the last frame at or before close - 4 h, every threshold rung with best YES bid
b in [0.03, 0.10], a posted NO ask, and z = ln(K / perp ref) / (sd of hourly log returns over the trailing 168
candles * sqrt(hours to close)) >= 1.0: buy 1 NO at the NO ask, hold to settlement.  Net = (1 - y) - na - fee(na).
Perp map and candle scaling are the 813 script's (AAA and WTI excluded there: no perp centre / 19:30Z settle).

Outcomes: data/meta/settled.json first, then monotonicity inside the event (a higher strike settled YES -> YES;
a lower strike settled NO -> NO), else the OUTCOMES dict below, filled from public connector get_market reads
(time of read recorded next to each).  A rung with no outcome is listed as PENDING, never guessed.
No network, no randomness.
"""
import gzip, json, glob, math, os, collections, datetime

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UTC = datetime.timezone.utc
START = datetime.datetime(2026, 12, 22, tzinfo=UTC).timestamp()
H = 4.0
PERP = {'KXBRENTD': ('KXBRENTFUTURE', 100.0), 'KXSILVERD': ('KXSILVERPERP', 10.0), 'KXGOLDD': ('KXGOLDPERP', 1000.0),
        'KXCOPPERD': ('KXCOPPERPERP', 1.0), 'KXNATGASD': ('KXHHGASFUTURE', 10.0)}
# connector get_market `result` for rungs the ledger does not settle (ticker without the K: prefix) -> (y, read at)
OUTCOMES = {}
try:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'overreact-813-forward-outcomes.json')) as f:
        OUTCOMES = json.load(f)
except FileNotFoundError:
    pass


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


candles = json.load(open(os.path.join(R, 'data', 'cache', 'perp_candles.json')))['candles']


def perp_centre(series, t_dec):
    pk, cs = PERP[series]
    cl = [c for c in candles[pk] if c[0] <= t_dec]
    if len(cl) < 100:
        return None
    window = cl[-169:]
    rets = [math.log(window[i][4] / window[i - 1][4]) for i in range(1, len(window)) if window[i - 1][4] > 0 and window[i][4] > 0]
    mu = sum(rets) / len(rets)
    sd1 = math.sqrt(sum((r - mu) ** 2 for r in rets) / (len(rets) - 1))
    return cl[-1][4] * cs, sd1


frames = []
for f in sorted(glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))):
    d = json.load(gzip.open(f))
    ms = {m['id']: m for m in d['markets'] if m.get('series') in PERP}
    frames.append((d['ts'], ms))
newest = frames[-1][0]
close_of = {}
for ts, ms in frames:
    for m in ms.values():
        close_of[m['event']] = m['close']
events = sorted(e for e, c in close_of.items() if START <= c <= newest)
settled = json.load(open(os.path.join(R, 'data', 'meta', 'settled.json')))


def outcome(ev, K, tick):
    known = {}
    for k, v in settled.items():
        if k.startswith(ev + '-'):
            s = strike_of(k)
            if s is not None:
                known[s] = int(round(v[0]))
    for k, v in OUTCOMES.items():
        if ('K:' + k).startswith(ev + '-'):
            s = strike_of(k)
            if s is not None:
                known[s] = int(v[0])
    if K in known:
        return known[K], 'direct'
    if any(s >= K and y == 1 for s, y in known.items()):
        return 1, 'mono'
    if any(s <= K and y == 0 for s, y in known.items()):
        return 0, 'mono'
    return None, 'pending'


print('OVERREACT-813 forward window, interim. newest frame %s; frames %d; events closed %s..%s: %d' % (
    iso(newest), len(frames), iso(START), iso(newest), len(events)))
rows = []
for ev in events:
    c = close_of[ev]
    cand = [(ts, ms) for ts, ms in frames if ts <= c - H * 3600 and any(m['event'] == ev for m in ms.values())]
    if not cand:
        print('  %-26s close %s  no frame at or before close-4h' % (ev, iso(c)))
        continue
    ts, ms = cand[-1]
    ser = ev.split('-')[0][2:]
    pc = perp_centre(ser, ts)
    if pc is None:
        print('  %-26s no perp centre' % ev)
        continue
    centre, sd1 = pc
    hrs = (c - ts) / 3600.0
    nq = 0
    for m in ms.values():
        if m['event'] != ev:
            continue
        K = strike_of(m['id'])
        if K is None or m.get('yb') is None or m.get('na') is None:
            continue
        z = math.log(K / centre) / (sd1 * math.sqrt(hrs))
        if 0.03 <= m['yb'] <= 0.10 and z >= 1.0:
            y, how = outcome(ev, K, m.get('tick'))
            rows.append(dict(ev=ev, id=m['id'], K=K, yb=m['yb'], na=m['na'], ybs=m.get('ybs'), z=z, y=y, how=how, ts=ts, hrs=hrs))
            nq += 1
    print('  %-26s close %s  decision frame %s (%.2f h)  centre %.4f  sd1 %.5f  qualifying %d' % (ev, iso(c), iso(ts), hrs, centre, sd1, nq))

print('\nqualifying rungs (rule unchanged):')
for r in rows:
    net = None if r['y'] is None else (1 - r['y']) - r['na'] - fee(r['na'])
    print('  %-34s K=%-9g yb %.3f (size %s) NO ask %.3f  z %+.2f  y=%s (%s)  net %s' % (
        r['id'][2:], r['K'], r['yb'], '%.0f' % r['ybs'] if r['ybs'] is not None else '?', r['na'], r['z'],
        '?' if r['y'] is None else r['y'], r['how'], 'PENDING' if net is None else '%+.2fc' % (100 * net)))
done = [r for r in rows if r['y'] is not None]
subj = collections.defaultdict(list)
for r in done:
    subj[r['ev']].append((1 - r['y']) - r['na'] - fee(r['na']))
print('\nscored: %d contracts on %d subject-days (pre-registered decision needs >= 20 subject-days, evaluated 2027-01-15)' % (len(done), len(subj)))
if done:
    print('  pooled BUY-NO net %+.2fc/contract; NO won %d of %d' % (100 * sum(sum(v) for v in subj.values()) / len(done), sum(1 - r['y'] for r in done), len(done)))
    print('  per subject-day mean (c): ' + '; '.join('%s %+.2f' % (k[2:], 100 * sum(v) / len(v)) for k, v in sorted(subj.items())))
print('  pending (no outcome yet): %d' % sum(1 for r in rows if r['y'] is None))

# ---------------------------------------------------------------- DIAGNOSTIC ONLY (post hoc, not the registered rule)
# The registered centre is the last END-labelled hourly candle close, up to ~46 min older than the 17:46Z decision
# frame.  Print, for each qualifying rung, z recomputed with the frame's own perp `ref` (same sd1, same hours) and
# the centre staleness in bp.  This is written AFTER the outcomes were read, so it is no evidence for any variant.
print('\nDIAGNOSTIC (post hoc): registered z (hourly-close centre) vs z on the decision frame\'s perp ref')
for r in rows:
    ser = r['ev'].split('-')[0][2:]
    pk, cs = PERP[ser]
    f = json.load(gzip.open(sorted(glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz')))[[t for t, _ in frames].index(r['ts'])]))
    p = f['perps'].get('P:' + pk)
    if not p or p.get('ref') is None:
        print('  %-34s no perp ref in frame' % r['id'][2:]); continue
    ref = p['ref'] * cs
    centre, sd1 = perp_centre(ser, r['ts'])
    hrs = r['hrs']
    z2 = math.log(r['K'] / ref) / (sd1 * math.sqrt(hrs))
    print('  %-34s hourly-close centre %.4f  frame ref %.4f  staleness %+6.1f bp  z %+.2f -> %+.2f  %s  y=%s' % (
        r['id'][2:], centre, ref, 1e4 * math.log(ref / centre), r['z'], z2, 'still qualifies' if z2 >= 1.0 else 'WOULD NOT qualify', r['y']))
