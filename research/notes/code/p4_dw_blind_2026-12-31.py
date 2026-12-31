"""Blind replication of research/notes/p4-dw-same-print-prereg-2026-12-31.txt, Test 1 (identity lock) + gap table.
Run from the repo root: python3 research/notes/code/p4_dw_blind_2026-12-31.py   (plain python3: engine must be importable).
Test 2 and the history-hourly part of the pre-registration are NOT run here (task scope: Test 1 + gap table on recorded frames).
Recorded frames only: panel.frames('data', fine=True). Hold-out untouched (no holdout arg, no history_* reader).

Definitions (all fixed before looking at any D-vs-W price):
  pair      = event of series X-D and event of series X-W (X in KXAAAGAS, KXDIESEL) with the SAME date token, both in the frame,
              status active, same close, ts < close. Rung = same strike floor (type 'greater'), key round(floor, 4).
  direction A->B: buy YES on A at ya_A (size yas_A), buy NO on B at na_B = 1 - yb_B (size ybs_B).  Exactly one leg pays $1.
  lock_net  = 1 - (ya_A + na_B) - fee(ya_A) - fee(na_B)   [per contract, $]; fee(p)=ceil_cent(0.07*p*(1-p)) on a 100 lot / 100.
  gross gap = ya_A - yb_B (cents).  gap <= 0 means a gross lock before fees.
  STRICT   quote pair: both books have BOTH yb and ya at that K (the pre-registration's "two-sided quote at the same K").
  RELAXED  quote pair: only the two legs the direction needs exist (ya_A and yb_B); other side of either book may be empty.
  size gate: yas_A >= 1 and ybs_B >= 1 (displayed).
  PRIMARY frames: ts on UTC days 2026-12-21 and 2026-12-28 (12-29..31 have no W event with a D date token: shown below).
  SUPPLEMENTARY (labelled): every frame 2026-12-19..2026-12-28 in which the pair is listed (the W event is listed days before close).
"""
import sys, math, datetime as dt, collections, statistics, json
from engine import panel
from engine import fees as engfees

DATA = 'data'
UTC = dt.timezone.utc
def ts_of(y, m, d, h=0): return dt.datetime(y, m, d, h, tzinfo=UTC).timestamp()
def day_of(ts): return dt.datetime.fromtimestamp(ts, UTC).strftime('%Y-%m-%d')

BASES = {'KXAAAGAS': ('KXAAAGASD', 'KXAAAGASW'), 'KXDIESEL': ('KXDIESELD', 'KXDIESELW')}
SER = {s: (b, 'D' if s.endswith('D') else 'W') for b, p in BASES.items() for s in p}

def cents(x):
    if x is None: return None
    c = round(x * 100)
    if abs(x * 100 - c) > 1e-6: raise ValueError('off-cent price %r' % x)
    return c

def fee_cents_lot100(c):          # cents charged on a 100 lot at price c cents: ceil(0.07*100*p(1-p)*100 - tiny) with integer maths
    return -(-(7 * c * (100 - c)) // 100)          # ceil(7*c*(100-c)/100)
def fee_pc(c): return fee_cents_lot100(c) / 100.0   # cents per contract

# cross-check own fee against engine's on every price 1..99
for c in range(1, 100):
    assert abs(fee_cents_lot100(c) - engfees.kalshi_fee(c / 100.0, 100) * 100) < 1e-6, c

PRIMARY_DAYS = {'2026-12-21', '2026-12-28'}
SUPP_START, SUPP_END = ts_of(2026, 12, 19), ts_of(2026, 12, 29)

def hbucket(h):
    for lo, hi, name in ((0, 1, '0-1h'), (1, 3, '1-3h'), (3, 6, '3-6h'), (6, 12, '6-12h'), (12, 24, '12-24h'), (24, 1e9, '24h+')):
        if lo <= h < hi: return name
def pband(c):
    for lo, hi, name in ((0, 5, '<5c'), (5, 25, '5-25c'), (25, 75, '25-75c'), (75, 95, '75-95c'), (95, 101, '>=95c')):
        if lo <= c < hi: return name
BANDS = ['<5c', '5-25c', '25-75c', '75-95c', '>=95c']
HBS = ['0-1h', '1-3h', '3-6h', '6-12h', '12-24h', '24h+']

class Acc:
    def __init__(self, label):
        self.label = label
        self.frames_total = collections.Counter()      # (day, 'fine'/'full')
        self.frames_pairlisted = collections.Counter() # frames with >=1 pair with both events present
        self.frames_strict = collections.Counter()
        self.frames_relaxed = collections.Counter()
        self.frames_lock_strict = collections.Counter()
        self.frames_lock_relaxed = collections.Counter()
        self.obs = {'strict': [], 'relaxed': []}   # dicts per (frame, rung, direction)
        self.mismatch_na = 0; self.mismatch_nb = 0; self.checked_n = 0
        self.pair_frames = collections.Counter()   # (pair label, 'fine'/'full')

def process(frames, acc, selector):
    for fr in frames:
        ts = fr['ts']
        if not selector(ts): continue
        kind = 'fine' if fr.get('fine') else 'full'
        acc.frames_total[(day_of(ts), kind)] += 1
        evs = collections.defaultdict(dict)   # event -> {K: market}
        info = {}
        for m in fr['markets']:
            s = m.get('series')
            if s not in SER: continue
            if m.get('status') != 'active': continue
            st = m.get('strike') or {}
            if st.get('type') != 'greater' or st.get('cap') is not None or st.get('floor') is None: continue
            evs[m['event']][round(st['floor'], 4)] = m
            info[m['event']] = (s, m['close'])
        listed = strict = relaxed = lk_s = lk_r = False
        for ev, mk in evs.items():
            s, close = info[ev]
            base, kdw = SER[s]
            if kdw != 'D': continue
            token = ev.rsplit('-', 1)[1]
            wev = 'K:%s-%s' % (BASES[base][1], token)
            if wev not in evs or info[wev][1] != close or ts >= close: continue
            listed = True
            acc.pair_frames[('%s-%s' % (base, token), kind)] += 1
            hrs = (close - ts) / 3600.0
            for K in sorted(set(mk) & set(evs[wev])):
                books = {'D': mk[K], 'W': evs[wev][K]}
                # consistency of derived fields (na = 1 - yb, nb = 1 - ya)
                for m in books.values():
                    if m.get('yb') is not None and m.get('na') is not None:
                        acc.checked_n += 1
                        if cents(m['na']) != 100 - cents(m['yb']): acc.mismatch_na += 1
                    if m.get('ya') is not None and m.get('nb') is not None:
                        acc.checked_n += 1
                        if cents(m['nb']) != 100 - cents(m['ya']): acc.mismatch_nb += 1
                two = all(m.get('yb') is not None and m.get('ya') is not None for m in books.values())
                for A, B in (('D', 'W'), ('W', 'D')):
                    a, b = books[A], books[B]
                    if a.get('ya') is None or b.get('yb') is None: continue
                    ya, yb = cents(a['ya']), cents(b['yb'])
                    na = 100 - yb
                    if not (1 <= ya <= 99 and 1 <= na <= 99): continue    # a 0/100 price is not a tradable quote
                    szA, szB = a.get('yas') or 0.0, b.get('ybs') or 0.0    # size on A's yes ask; size on B's yes bid == B's NO ask
                    net = 100 - (ya + na) - fee_pc(ya) - fee_pc(na)        # cents per contract
                    rec = dict(ts=ts, kind=kind, pair='%s-%s' % (base, token), A=A, B=B, K=K, ya=ya, yb=yb, na=na, gap=ya - yb,
                               net=net, szA=szA, szB=szB, sized=(szA >= 1 and szB >= 1), hrs=hrs, strict=two)
                    acc.obs['relaxed'].append(rec); relaxed = True
                    if net > 0: lk_r = True
                    if two:
                        acc.obs['strict'].append(rec); strict = True
                        if net > 0: lk_s = True
        if listed: acc.frames_pairlisted[(day_of(ts), kind)] += 1
        if strict: acc.frames_strict[(day_of(ts), kind)] += 1
        if relaxed: acc.frames_relaxed[(day_of(ts), kind)] += 1
        if lk_s: acc.frames_lock_strict[(day_of(ts), kind)] += 1
        if lk_r: acc.frames_lock_relaxed[(day_of(ts), kind)] += 1

def pct(xs, q):
    xs = sorted(xs); i = q * (len(xs) - 1); lo = int(math.floor(i)); hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)

def cnt(c, kind=None): return sum(v for (d, k), v in c.items() if kind is None or k == kind)

def gap_table(obs, keyf, order, title):
    print('  %s   (gap = ya_A - yb_B in cents, both directions pooled; n = frame x rung x direction observations)' % title)
    print('  %-8s %7s %8s %8s %8s %8s %6s %6s' % ('cell', 'n', 'mean', 'median', 'p90', 'min', 'n<=0', 'n<0'))
    for k in order + ['ALL']:
        g = [o['gap'] for o in obs if k == 'ALL' or keyf(o) == k]
        if not g: print('  %-8s %7d' % (k, 0)); continue
        print('  %-8s %7d %8.2f %8.2f %8.2f %8.0f %6d %6d' % (k, len(g), statistics.fmean(g), statistics.median(g), pct(g, .9), min(g),
              sum(1 for x in g if x <= 0), sum(1 for x in g if x < 0)))

def report(acc):
    print('=' * 100); print(acc.label); print('=' * 100)
    print('frames in selection: %d  (full %d, fine %d)' % (cnt(acc.frames_total), cnt(acc.frames_total, 'full'), cnt(acc.frames_total, 'fine')))
    for d in sorted({d for d, k in acc.frames_total}):
        print('   %s  full %4d  fine %4d  | pair listed: full %4d fine %4d | strict quote pair: full %4d fine %4d | relaxed: full %4d fine %4d' % (
            d, acc.frames_total[(d, 'full')], acc.frames_total[(d, 'fine')], acc.frames_pairlisted[(d, 'full')], acc.frames_pairlisted[(d, 'fine')],
            acc.frames_strict[(d, 'full')], acc.frames_strict[(d, 'fine')], acc.frames_relaxed[(d, 'full')], acc.frames_relaxed[(d, 'fine')]))
    print('frames with both events of a pair listed: %d (full %d, fine %d)' % (cnt(acc.frames_pairlisted), cnt(acc.frames_pairlisted, 'full'), cnt(acc.frames_pairlisted, 'fine')))
    print('   by pair/kind:', dict(sorted(acc.pair_frames.items())))
    print('frames WITH A QUOTE PAIR  strict (both books two-sided at some same K): %d (full %d, fine %d)' % (cnt(acc.frames_strict), cnt(acc.frames_strict, 'full'), cnt(acc.frames_strict, 'fine')))
    print('frames WITH A QUOTE PAIR  relaxed (ya_A and yb_B exist at some same K): %d (full %d, fine %d)' % (cnt(acc.frames_relaxed), cnt(acc.frames_relaxed, 'full'), cnt(acc.frames_relaxed, 'fine')))
    print('derived-field check na==1-yb, nb==1-ya: %d checked, %d + %d mismatches' % (acc.checked_n, acc.mismatch_na, acc.mismatch_nb))
    for mode in ('strict', 'relaxed'):
        obs = acc.obs[mode]
        print('-' * 100); print('TEST 1 [%s quote pair]: %d observations (frame x rung x direction)' % (mode.upper(), len(obs)))
        pos = [o for o in obs if o['net'] > 0]
        possz = [o for o in pos if o['sized']]
        sized = [o for o in obs if o['sized']]
        print('  locks with net > 0 (any size): %d, in %d frames' % (len(pos), len({o['ts'] for o in pos})))
        print('  locks with net > 0 AND displayed size >= 1 on both legs: %d' % len(possz))
        print('  observations with displayed size >= 1 on both legs: %d' % len(sized))
        if obs:
            b = max(obs, key=lambda o: o['net'])
            print('  best net, any size   : %.2f c/contract  %s' % (b['net'], fmt(b)))
        if sized:
            b = max(sized, key=lambda o: o['net'])
            print('  best net, WITH size  : %.2f c/contract  %s' % (b['net'], fmt(b)))
            top = sorted(sized, key=lambda o: -o['net'])[:5]
            print('  top 5 with size:'); [print('     %.2f  %s' % (o['net'], fmt(o))) for o in top]
        else:
            print('  best net, WITH size  : none (no observation has size on both legs)')
        gg = [o['gap'] for o in obs if o['gap'] <= 0]
        print('  gross crossings (gap <= 0): %d ; gap<0: %d ; distinct frames with gap<=0: %d' % (len(gg), sum(1 for x in gg if x < 0), len({o['ts'] for o in obs if o['gap'] <= 0})))
        gap_table(obs, lambda o: pband(o['ya']), BANDS, 'gap by price band (band of ya_A)')
        gap_table(obs, lambda o: hbucket(o['hrs']), HBS, 'gap by hours to close')
        gap_table([o for o in obs if o['sized']], lambda o: pband(o['ya']), BANDS, 'gap by price band, SIZED observations only')
        gap_table([o for o in obs if o['sized']], lambda o: hbucket(o['hrs']), HBS, 'gap by hours to close, SIZED observations only')
        print('  by series, gap pooled:')
        for pr in sorted({o['pair'] for o in obs}):
            g = [o['gap'] for o in obs if o['pair'] == pr]
            print('    %-22s n=%6d mean %.2f median %.2f p90 %.2f min %d' % (pr, len(g), statistics.fmean(g), statistics.median(g), pct(g, .9), min(g)))
        print('  by frame kind: ', {k: len([o for o in obs if o['kind'] == k]) for k in ('full', 'fine')})

def fmt(o):
    return '%s %s ts=%s (%.2fh to close) K=%.3f buy YES %s @%dc (size %.2f) + NO %s @%dc (=100-yb %d; size %.2f) gap=%d' % (
        o['pair'], o['kind'], dt.datetime.fromtimestamp(o['ts'], UTC).strftime('%m-%d %H:%M:%S'), o['hrs'], o['K'], o['A'], o['ya'], o['szA'],
        o['B'], o['na'], o['yb'], o['szB'], o['gap'])

def main():
    prim = Acc('PRIMARY: frames with ts on UTC 2026-12-21 and 2026-12-28 (fine=True stream)')
    supp = Acc('SUPPLEMENTARY (not in the pre-registration scope): all frames 2026-12-19..12-28 where a D/W same-date pair is listed')
    # one pass over the stream 12-19..12-31 for both selections
    fr_all = list(panel.frames(DATA, start=ts_of(2026, 12, 19), end=ts_of(2027, 1, 1), fine=True))
    print('frames read 12-19..12-31 UTC: %d (fine %d)' % (len(fr_all), sum(1 for f in fr_all if f.get('fine'))))
    # which D/W date tokens exist at all on 12-29..12-31
    toks = collections.defaultdict(set)
    for f in fr_all:
        for m in f['markets']:
            if m.get('series') in SER: toks[(m['series'])].add(m['event'].rsplit('-', 1)[1])
    for s in sorted(toks): print('  date tokens listed, %-10s: %s' % (s, ' '.join(sorted(toks[s]))))
    common = {b: sorted(toks[p[0]] & toks[p[1]]) for b, p in BASES.items()}
    print('  tokens present in BOTH D and W: %s' % common)
    process(fr_all, prim, lambda ts: day_of(ts) in PRIMARY_DAYS)
    process(fr_all, supp, lambda ts: SUPP_START <= ts < SUPP_END)
    report(prim); report(supp)

main()
