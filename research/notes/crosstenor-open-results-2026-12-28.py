"""Results of the still-open CROSSTENOR ideas 603, 605, 615, 616, 607, 617, 618 (Head of Research shift 2026-12-28 bell C).

Run (read-only, no network, deterministic):  python3 -I research/notes/crosstenor-open-results-2026-12-28.py
Reads only data/ through engine.panel (frames, outcomes, prints, history_markets) and data/fills (to see whether any bot ever held a leg).
Nothing under data/ is written.  No Kalshi account tool is used.

FREEZE: frames after 2026-12-29 00:45Z are ignored so the .out.txt is reproducible (the ledger's last frame at write time is 00:43:58Z).
Rules fixed BEFORE any number was printed (they are the ideas' own pre-declared tests, quoted in each section; nothing is tuned):
 * fee = ceil(0.07*C*P*(1-P)) per order, rounded up to the cent (engine/fees.py form), C = min(displayed sizes, cap).
 * nested rungs / buckets on one close are ONE bet; frames of one close are not independent; every count says its unit.
 * only quotes recorded at or before the decision time are used for a decision; outcomes are used only for scoring and for the
   'decided side' label that the idea itself defines (605 K5 says so in its docstring).
"""
import collections
import datetime
import glob
import json
import math
import os
import statistics as st
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, ROOT)
from engine import panel  # noqa: E402

DATA = os.path.join(ROOT, 'data')
UTC = datetime.timezone.utc
FREEZE = datetime.datetime(2026, 12, 29, 0, 45, tzinfo=UTC).timestamp()


def Z(y, mo, d, h=0, mi=0):
    return datetime.datetime(y, mo, d, h, mi, tzinfo=UTC).timestamp()


def hm(ts):
    return time.strftime('%m-%d %H:%MZ', time.gmtime(ts))


def fee(C, p):
    """taker fee in dollars for an order of C contracts at price p, rounded up to the cent."""
    return math.ceil(round(0.07 * C * p * (1 - p) * 100, 6)) / 100.0


def med(x):
    x = [v for v in x if v is not None]
    return st.median(x) if x else None


def r2(x, n=2):
    return None if x is None else round(x, n)


OUT = panel.outcomes(DATA)
PRINTS = panel.prints(DATA)
HIST = panel.history_markets(DATA)
FR = [f for f in panel.frames(DATA, fine=True) if f['ts'] <= FREEZE]
FULL = [f for f in FR if not f.get('fine')]
print(f'frames (30-min, full): {len(FULL)}, with the near-close fine frames: {len(FR)}; first {hm(FULL[0]["ts"])}, last {hm(FULL[-1]["ts"])}; outcomes {len(OUT)}; prints {len(PRINTS)}')


def mk(f, event):
    return [m for m in f['markets'] if m['event'] == event]


# =====================================================================================================================
print('\n' + '=' * 110 + '\n## CROSSTENOR-603 (gold year-end DIRY vs month-end MON, zone pair)  [close 2026-12-31 22:00Z NOT passed]\n' + '=' * 110)
print('Pre-declared kill test 1 (due 2026-12-24 00:00Z, on the weekday frames of Mon 12-21 .. Wed 12-23): kill if the median net edge of the')
print('3606.99/3600 zone pair (1 - MON YES ask - DIRY NO ask - fees at C = min(sizes, 30)) is below +3c, OR fewer than half the frames show >= 10')
print('contracts executable on both legs, OR the median DIRY-minus-MON mid gap at 3600 (MON interpolated 3566.99..3606.99) is below 3c.')
MON, DIRY = 'K:KXGOLDMON-26DEC3117', 'K:KXGOLDDIRY-26DEC31H1700'


def mid(m):
    if m and m.get('yb') is not None and m.get('ya') is not None:
        return (m['yb'] + m['ya']) / 2
    return None


def zrow(f):
    mon = {round(m['strike']['floor'], 2): m for m in mk(f, MON) if m['strike'].get('floor') is not None}
    dy = {round(m['strike']['floor'], 2): m for m in mk(f, DIRY) if m['strike'].get('floor') is not None}
    a, b = mon.get(3606.99), dy.get(3600.0)
    row = {'ts': f['ts'], 'n': 0, 'net': None, 'netz': None, 'gap': None, 'cost': None}
    lo, hi = mon.get(3566.99), mon.get(3606.99)
    zone = None
    if mid(lo) is not None and mid(hi) is not None:
        zone = max(0.0, (mid(lo) - mid(hi)) * (6.99 / 40.0))
    if mid(b) is not None and zone is not None:
        row['gap'] = (mid(b) - (mid(hi) + (mid(lo) - mid(hi)) * (6.99 / 40.0))) * 100
    if a and b and a.get('ya') is not None and b.get('yb') is not None:
        pa, pb = a['ya'], 1 - b['yb']
        n = int(min(a.get('yas') or 0, b.get('ybs') or 0, 30))
        if n >= 1:
            fees = fee(n, pa) + fee(n, pb)
            row.update(n=n, net=(n - n * (pa + pb) - fees) / n * 100, cost=pa + pb)
            if zone is not None:
                row['netz'] = row['net'] - zone * 100
    return row


Zrows = [zrow(f) for f in FULL]
w0, w1 = Z(2026, 12, 21), Z(2026, 12, 24)
test = [r for r in Zrows if w0 <= r['ts'] < w1]
print(f'\nframes in the test window 12-21 00:00Z .. 12-24 00:00Z: {len(test)} (3 weekday close-days; the frames are not independent)')
print('day        frames  median net (idea formula)  median net minus zone loss  share with >=10 ct both legs  median gap@3600')
for day in ('2026-12-21', '2026-12-22', '2026-12-23'):
    d = [r for r in test if time.strftime('%F', time.gmtime(r['ts'])) == day]
    print(f'{day}  {len(d):5d}  {r2(med([r["net"] for r in d])):>10}c  {r2(med([r["netz"] for r in d])):>14}c  {sum(1 for r in d if r["n"] >= 10) / len(d):>14.2f}  {r2(med([r["gap"] for r in d])):>12}c')
pn = med([r['net'] for r in test])
pz = med([r['netz'] for r in test])
sh = sum(1 for r in test if r['n'] >= 10) / len(test)
pg = med([r['gap'] for r in test])
print(f'POOLED ({len(test)} frames): median net {r2(pn)}c (bar +3c) -> {"FIRED" if pn < 3 else "not fired"};  zone-adjusted median {r2(pz)}c;  share with >=10 contracts on both legs {sh:.2f} (bar 0.50) -> {"FIRED" if sh < .5 else "not fired"};  median gap {r2(pg)}c (bar 3c) -> {"FIRED" if pg < 3 else "not fired"}')
print(f'frames with net >= +3c AND >= 10 contracts: {sum(1 for r in test if r["n"] >= 10 and r["net"] >= 3)} of {len(test)}')
print('\nBy UTC day over the whole ledger (NOT part of the test; it shows the regime):')
bd = collections.OrderedDict()
for r in Zrows:
    bd.setdefault(time.strftime('%F', time.gmtime(r['ts'])), []).append(r)
for day, d in bd.items():
    print(f'  {day}  frames {len(d):3d}  median net {r2(med([r["net"] for r in d]))}c  median net-zone {r2(med([r["netz"] for r in d]))}c  share>=10ct {sum(1 for r in d if r["n"] >= 10) / len(d):.2f}  median gap@3600 {r2(med([r["gap"] for r in d]))}c')
lf = FULL[-1]
r = Zrows[-1]
print(f'last frame {hm(lf["ts"])}: pair net {r2(r["net"])}c at {r["n"]} ct, gap@3600 {r2(r["gap"])}c')
gold = (lf.get('perps') or {}).get('P:KXGOLDPERP', {})
print('gold perp ref at the last frame:', gold.get('ref'))
settled603 = [k for k in OUT if k.startswith('K:KXGOLDMON-26DEC31') or k.startswith('K:KXGOLDDIRY-26DEC31')]
print('settled MON/DIRY rungs in the ledger (kill test 2 needs them):', len(settled603), '(close 12-31 22:00Z has not passed)')

# =====================================================================================================================
print('\n' + '=' * 110 + '\n## CROSSTENOR-605 (WTI weekly bucket vs daily on one ICE print)\n' + '=' * 110)
print('Pre-declared: K1 weekly result recorded within 15 min of its 19:30Z close (kill if > 120 min on 2 of the first 3 co-listed events, or if the')
print('daily decidable side is already >= 0.985 before the result is visible); K2 stale side with size >= 100 and net >= 1.5c 10-120 min after the')
print('weekly result (kill if it fails on 2 of the first 3 events); K3 identity (permanent); K4 closes move (permanent); K5 prevalence of decided-side')
print('quotes (>= 100 ct, net >= 1c, a frame >= 30 min after the print) on the dailies since 12-22 (a measurement; < 40% of the first 10 dates = one-off).')
ev = collections.defaultdict(lambda: {'close': None, 'ts': None, 'v': None, 'n': 0})
for mid_, ln in HIST.items():
    m = ln['m']
    if m.get('series') in ('KXWTIW', 'KXWTI') and ln.get('ts'):
        e = ev[m['event']]
        e['close'] = m['close']
        e['ts'] = ln['ts'] if e['ts'] is None else min(e['ts'], ln['ts'])
        e['v'] = ln.get('v')
        e['n'] += 1
for f in FULL:
    for m in f['markets']:
        if m['series'] in ('KXWTIW', 'KXWTI') and m['id'] in OUT:
            e = ev[m['event']]
            e['close'] = m['close']
            t = OUT[m['id']][1]
            e['ts'] = t if e['ts'] is None else min(e['ts'], t)
            e['v'] = (PRINTS.get(m['event']) or {}).get('v', e['v'])
print('\nweekly (KXWTIW) result time vs its own close (19:30Z since the clock change, 18:30Z before), and the same-date daily (KXWTI) close and result time:')
print('weekly event             close          result          lag   same-date daily event     daily close   daily result   weekly print  daily print  weekly result before daily close?')
lags = []
rows605 = []
for e, x in sorted(ev.items(), key=lambda kv: kv[1]['close'] or 0):
    if not e.startswith('K:KXWTIW-') or x['close'] is None or x['ts'] is None:
        continue
    date = e.split('-')[1][:7]
    cands = [d for d in ev if d.startswith('K:KXWTI-' + date) and ev[d]['close']]
    d = cands[0] if cands else None
    dd = ev[d] if d else None
    lag = (x['ts'] - x['close']) / 60
    lags.append(lag)
    before = None
    if dd:
        before = x['ts'] < dd['close']
    rows605.append((e, lag, dd, before))
    print(f'{e:24s} {hm(x["close"])}  {hm(x["ts"])}  {lag:6.0f}m  {d or "-":24s} ' + (f'{hm(dd["close"])}  {hm(dd["ts"]) if dd["ts"] else "-"}  ' if dd else '-  -  ') +
          f'{x["v"]!s:>8}  {(dd["v"] if dd else None)!s:>8}  {before}')
print(f'-> {len(lags)} weeklies: lag min {min(lags):.0f} min, median {med(lags):.0f} min, max {max(lags):.0f} min; weeklies resolved within 120 min of close: {sum(1 for l in lags if l <= 120)}')
colist = [r for r in rows605 if r[2] and (r[2]['close'] - ev[r[0]]['close']) > 3600]
print(f'weeklies with a same-date daily that closes AFTER them (the 23:30Z daily, since 12-18): {len(colist)}: ' + ', '.join(f'{r[0]} (lag {r[1]:.0f} min, result before daily close: {r[3]})' for r in colist))
print('IDENTITY (K3): same print on both products of one date:')
for e, lag, dd, before in rows605:
    if dd:
        wv, dv = ev[e]['v'], dd['v']
        print(f'   {e}: weekly print {wv}  daily print {dv}  equal: {wv is not None and dv is not None and abs(wv - dv) < 1e-9}')

print('\nK5 / K2-style measurement on every settled WTI daily in the ledger. print = daily close - 4 h (the 19:30Z the idea assumes);')
print('decided side = the side the result paid (buy YES on a YES rung at its ask, buy NO at 1 - yes bid on a NO rung); an "offer" exists only if that side has a displayed ask size > 0;')
print('executable = size >= 100 and net >= +1c at C = 100; a frame counts if it is >= 30 min after the print and before the daily close.')
print('event               print  close  frames(post-print)  decided-side offers(rung-frames)  of which size>=100&net>=1c  frames after +30 min with one  best (net c, time, strike, price, size)')
k5 = []
for E in ('K:KXWTI-26DEC2118', 'K:KXWTI-26DEC2218', 'K:KXWTI-26DEC2318', 'K:KXWTI-26DEC2418', 'K:KXWTI-26DEC2818'):
    close = None
    for f in FULL:
        for m in mk(f, E):
            close = m['close']
            break
        if close:
            break
    pr = close - 4 * 3600
    nfr = noff = nbig = 0
    big_frames = set()
    best = None
    for f in FR:
        if not (pr <= f['ts'] <= close):
            continue
        ms = [m for m in mk(f, E) if m['id'] in OUT]
        if not ms:
            continue
        nfr += 1
        for m in ms:
            res = OUT[m['id']][0]
            if res == 1.0:
                p, sz = m.get('ya'), m.get('yas') or 0
            else:
                p, sz = (None if m.get('yb') is None else 1 - m['yb']), m.get('ybs') or 0
            if p is None or sz <= 0:
                continue
            noff += 1
            C = max(1, int(min(sz, 100)))
            net = (C - C * p - fee(C, p)) / C * 100
            if sz >= 100 and net >= 1.0:
                nbig += 1
                if f['ts'] >= pr + 1800:
                    big_frames.add(f['ts'])
                    if best is None or net > best[0]:
                        best = (round(net, 2), hm(f['ts']), m['strike']['floor'], round(p, 2), round(sz))
    k5.append((E, bool(big_frames)))
    print(f'{E:19s} {hm(pr)} {hm(close)} {nfr:8d} {noff:20d} {nbig:30d} {len(big_frames):22d}   {best}')
later = [q for q in k5 if q[0] != 'K:KXWTI-26DEC2118']
print(f'-> dates since the idea was written (12-22, 12-23, 12-24, 12-28): {sum(1 for q in later if q[1])} of {len(later)} show a decided-side quote with >= 100 contracts and net >= +1c at >= 30 min after the print; the base day 12-21: {k5[0][1]}')

wres = min(OUT[k][1] for k in OUT if k.startswith('K:KXWTIW-26DEC2414-'))
d_res = min(OUT[k][1] for k in OUT if k.startswith('K:KXWTI-26DEC2418-'))
print(f'\n12-24: weekly result {hm(wres)} ({(wres - Z(2026, 12, 24, 19, 30)) / 60:.0f} min after its 19:30Z close); daily closed 23:30Z and resolved {hm(d_res)}. '
      f'Frames between "weekly result + 10 min" and the daily close: {sum(1 for f in FR if wres + 600 <= f["ts"] <= Z(2026, 12, 24, 23, 30))} -> the K2 window is EMPTY on this event.')
evs = sorted({m['event'] for f in FULL[-30:] for m in f['markets'] if m['series'] in ('KXWTI', 'KXWTIW', 'KXWTIDIRY')})
print('WTI events listed in the last 30 frames:', evs)

# =====================================================================================================================
print('\n' + '=' * 110 + '\n## CROSSTENOR-615 (WTI weekly bucket vs daily threshold ladder, 3-leg replication)\n' + '=' * 110)
print('Pre-declared K1: alive only if some frame between 12-24 00:24Z and 19:00Z has a 3-leg set with net >= +1.0c at size >= 20 contracts (else the 12-24 print is a null).')
print('K2: dated stop 2027-01-16 (the same test on later co-listed prints); K3 identity after the 12-24 results.')


def wti_sets(f, we, de):
    W = mk(f, we)
    D = {round(m['strike']['floor'], 2): m for m in mk(f, de) if m['strike'].get('type') == 'greater'}
    out = []
    for b in W:
        s = b['strike']
        if s.get('type') != 'between':
            continue
        lo, hi = round(s['floor'], 2), round(s['cap'], 2)
        k1, k2 = round(lo - 0.01, 2), hi
        if k1 not in D or k2 not in D:
            continue
        A, B1, B2 = b, D[k1], D[k2]
        for name, legs, payoff in (
                ('L1', ((A, 'ya', 'yas', 1), (B1, 'yb', 'ybs', 0), (B2, 'ya', 'yas', 1)), 1),
                ('L2', ((A, 'yb', 'ybs', 0), (B1, 'ya', 'yas', 1), (B2, 'yb', 'ybs', 0)), 2)):
            ps, ss, okl = [], [], True
            for m, pk, sk, yes in legs:
                q = m.get(pk)
                if q is None:
                    okl = False
                    break
                ps.append(q if yes else 1 - q)
                ss.append(m.get(sk) or 0)
            if not okl:
                continue
            n = int(min(min(ss), 100))
            if n < 1:
                continue
            fees = sum(fee(n, p) for p in ps)
            out.append((f['ts'], name, lo, (payoff - sum(ps)) * 100, (n * payoff - n * sum(ps) - fees) / n * 100, n))
    return out


sets = []
for f in FULL:
    sets += wti_sets(f, 'K:KXWTIW-26DEC2414', 'K:KXWTI-26DEC2418')
fr_l = sorted({s[0] for s in sets})
k1w = [s for s in sets if Z(2026, 12, 24, 0, 24) <= s[0] <= Z(2026, 12, 24, 19, 0)]
print(f'co-listed frames {len(fr_l)} ({hm(fr_l[0])}..{hm(fr_l[-1])}); 3-leg sets {len(sets)}; gross>0 {sum(1 for s in sets if s[3] > 0)}; net>0 {sum(1 for s in sets if s[4] > 0)}')
print(f'K1 window (12-24 00:24Z..19:00Z): frames {len({s[0] for s in k1w})}, sets {len(k1w)}, net>0 {sum(1 for s in k1w if s[4] > 0)}; sets with net >= +1.0c at size >= 20: {sum(1 for s in k1w if s[4] >= 1.0 and s[5] >= 20)}')
print('best five sets in the K1 window by net (time, leg set, bucket, gross c, net c, size):', [(hm(s[0]), s[1], s[2], round(s[3], 2), round(s[4], 2), s[5]) for s in sorted(k1w, key=lambda s: -s[4])[:5]])
print('best set at size >= 20:', max(((hm(s[0]), s[1], s[2], round(s[3], 2), round(s[4], 2), s[5]) for s in k1w if s[5] >= 20), key=lambda s: s[4]))
verdict615 = 'K1 NOT MET -> the 12-24 print is a null (not a kill by itself; the K2 stop is 2027-01-16)' if not any(s[4] >= 1.0 and s[5] >= 20 for s in k1w) else 'K1 met'
print('K1 verdict:', verdict615)
wb = {k.split('-')[-1]: OUT[k][0] for k in OUT if k.startswith('K:KXWTIW-26DEC2414-')}
dr = {k.split('-')[-1]: OUT[k][0] for k in OUT if k.startswith('K:KXWTI-26DEC2418-')}
print('K3 identity on 12-24: weekly YES bucket(s):', [k for k, v in wb.items() if v == 1.0], '; daily last YES rung', max(float(k[1:]) for k, v in dr.items() if v == 1.0), 'first NO rung', min(float(k[1:]) for k, v in dr.items() if v == 0.0),
      '; prints', PRINTS['K:KXWTI-26DEC2418']['v'], PRINTS['K:KXWTIW-26DEC2414']['v'])
print('\nNext co-listing in the ledger: KXWTIW-26DEC3114 (buckets, close 12-31 19:30Z) beside KXWTIDIRY-26DEC31H1430 ($5 grid, same 19:30Z close). No KXWTI daily for 12-30/12-31 is listed.')
wE, dE = 'K:KXWTIW-26DEC3114', 'K:KXWTIDIRY-26DEC31H1430'
cnt = 0
complete = 0
bestst = None
for f in FULL:
    W = {round(m['strike']['floor']): m for m in mk(f, wE) if m['strike'].get('type') == 'between'}
    D = {round(m['strike']['floor']): m for m in mk(f, dE) if m['strike'].get('type') == 'greater'}
    if not W or not D:
        continue
    cnt += 1
    ks = sorted(D)
    for k1, k2 in zip(ks, ks[1:]):
        if k2 - k1 != 5:
            continue
        bs = [W.get(b) for b in range(k1, k2)]
        if any(b is None or b.get('ya') is None for b in bs) or D[k1].get('yb') is None or D[k2].get('ya') is None:
            continue
        complete += 1
        ps = [b['ya'] for b in bs] + [1 - D[k1]['yb'], D[k2]['ya']]
        n = int(min([b.get('yas') or 0 for b in bs] + [D[k1].get('ybs') or 0, D[k2].get('yas') or 0, 30]))
        if n < 1:
            continue
        net = (n - n * sum(ps) - sum(fee(n, p) for p in ps)) / n * 100
        if bestst is None or net > bestst[0]:
            bestst = (round(net, 2), hm(f['ts']), k1, k2, n, round((1 - sum(ps)) * 100, 2))
print(f'frames with both: {cnt}; complete 7-leg strips (5 buckets + 2 DIRY rungs, L1 only): {complete}; best (net c, time, k1, k2, size, gross c) {bestst}  (EXPLORATORY: not a pre-declared test of 615; exact only up to the atoms at the strip edges)')

# =====================================================================================================================
print('\n' + '=' * 110 + '\n## CROSSTENOR-616 (AAA weekly-to-month-end bridge)\n' + '=' * 110)
print('Pre-declared K1 (three checkpoints: first frame after the weekly settles, 12-29 12:00Z, 12-30 12:00Z): recompute the bridge with S(Dec 28) from the settled weekly')
print('and sig3 = demeaned sd of three-day changes of every AAA print available through Dec 27; kill if the MEDIAN package net edge (C = 30 fees, both legs at the touch)')
print('across the three checkpoints is below +1.0c, or if the gaps do not keep their signs (3.30 cheap, 3.40 rich). K2 from the first frame of KXAAAGASD-26DEC31 (~12-30 14:42Z).')
S28 = PRINTS['K:KXAAAGASW-26DEC28']['v']
settle_ts = PRINTS['K:KXAAAGASW-26DEC28']['ts']
print(f'S(Dec 28) = {S28} (weekly print; daily print {PRINTS["K:KXAAAGASD-26DEC28"]["v"]}); weekly result time {hm(settle_ts)}')
ser = {}
for e, p in PRINTS.items():
    if e.startswith('K:KXAAAGASD-26') and p.get('close'):
        ser[e.split('-')[1]] = (p['close'], p['v'])
vals = [(k, v[1]) for k, v in sorted(ser.items(), key=lambda kv: kv[1][0])]
idx = {k: i for i, (k, v) in enumerate(vals)}


def three_day_sd(first, last):
    i0, i1 = idx[first], idx[last]
    ch = [vals[i + 3][1] - vals[i][1] for i in range(i0, i1 - 2)]
    m = sum(ch) / len(ch)
    sd = (sum((c - m) ** 2 for c in ch) / (len(ch) - 1)) ** 0.5
    return len(ch), m * 100, sd * 100


print('AAA daily prints available:', len(vals), vals[0][0], '..', vals[-1][0])
n1, m1, s1 = three_day_sd('26NOV01', '26DEC27')
print(f'3-day changes 11-01..12-27 (the idea\'s window extended to 12-27): n={n1} overlapping, mean {m1:.2f}c, demeaned sd {s1:.2f}c  (the idea used 2.94c on 11-01..12-21)')
n2, m2, s2 = three_day_sd(vals[0][0], '26DEC27')
print(f'3-day changes over all {len(vals)} prints {vals[0][0]}..26DEC27: n={n2}, mean {m2:.2f}c, demeaned sd {s2:.2f}c')
SIG = s1 / 100.0


def ncdf(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def bridge(s28, sig, mu=0.0, k=3.30):
    return 1 - ncdf((k - s28 - mu) / sig)


M = 'K:KXAAAGASM-26DEC31'
rows616 = []
pb30, pb40 = bridge(S28, SIG, 0, 3.30), bridge(S28, SIG, 0, 3.40)
for f in FULL:
    if f['ts'] < settle_ts:
        continue
    ms = {round(m['strike']['floor'], 3): m for m in mk(f, M) if m['strike'].get('type') == 'greater'}
    a, b = ms.get(3.3), ms.get(3.4)
    row = {'ts': f['ts'], 'm30': mid(a), 'm40': mid(b), 'a30': a and a.get('ya'), 'b40': b and b.get('yb'), 'net': None, 'why': ''}
    if a and b and a.get('ya') is not None and b.get('yb') is not None:
        n = int(min(a.get('yas') or 0, b.get('ybs') or 0, 30))
        if n >= 1:
            p1, p2 = a['ya'], 1 - b['yb']
            fees = fee(n, p1) + fee(n, p2)
            row['net'] = ((pb30 - pb40) + 1 - (p1 + p2) - fees / n) * 100         # payoff = 1 + 1[3.30 < S <= 3.40]
        else:
            row['why'] = 'no size'
    else:
        row['why'] = 'no ask at 3.30' if not (a and a.get('ya') is not None) else 'NO leg missing (3.40 has no YES bid, so its NO cannot be bought)'
    rows616.append(row)
print(f'\nbridge (mu = 0, sig3 = {SIG * 100:.2f}c, S28 = {S28}): P(S31 > 3.30) = {pb30:.3f}, P(S31 > 3.40) = {pb40:.4f}, P(inside) = {pb30 - pb40:.3f}')
print(f'frames after the weekly result: {len(rows616)}')
print('time          M3.30 mid  bridge   gap(bridge-mid)   M3.40 mid  bridge  gap     package net (c, C=30 at the touch)   reason if none')
seen_ts = set()
for r in rows616[:3] + rows616[3::6] + rows616[-2:]:
    if r['ts'] in seen_ts:
        continue
    seen_ts.add(r['ts'])
    g30 = None if r['m30'] is None else (pb30 - r['m30']) * 100
    g40 = None if r['m40'] is None else (pb40 - r['m40']) * 100
    print(f'{hm(r["ts"])}   {r["m30"]!s:>7}  {pb30:.3f}  {r2(g30)!s:>8}c       {r["m40"]!s:>7}  {pb40:.4f}  {r2(g40)!s:>6}c   {r2(r["net"])!s:>8}   {r["why"]}')
neg30 = sum(1 for r in rows616 if r['m30'] is not None and pb30 - r['m30'] < 0)
print(f'sign check (pre-declared: 3.30 CHEAP = bridge above the month-end mid; 3.40 RICH = month-end mid above the bridge): 3.30 bridge-minus-mid is NEGATIVE (3.30 rich, sign reversed) in {neg30} of {sum(1 for r in rows616 if r["m30"] is not None)} frames after the weekly result; '
      f'3.40 has a YES bid in {sum(1 for r in rows616 if r["b40"] is not None)} of {len(rows616)} frames (its YES ask is 0.01-0.02 against a bridge of {pb40:.3f}, so it is not rich either).')
for sg in (2.0, 2.94, 3.22, 4.0, 4.79):
    b = bridge(S28, sg / 100.0, 0, 3.30)
    print(f'   sensitivity: sig3 {sg:.2f}c -> bridge P(S31>3.30) {b:.3f}; frames with 3.30 bridge-minus-mid < 0: {sum(1 for r in rows616 if r["m30"] is not None and b - r["m30"] < 0)} of {sum(1 for r in rows616 if r["m30"] is not None)}')
first = rows616[0]
print(f'CHECKPOINT 1 (first frame after the weekly result, {hm(first["ts"])}): package net {r2(first["net"])}c; reason {first["why"] or "-"}')
nn = [r['net'] for r in rows616 if r['net'] is not None]
print(f'frames with an executable package at all: {len(nn)} of {len(rows616)}; median net {r2(med(nn))}c; frames with net >= +1.0c: {sum(1 for x in nn if x >= 1.0)}')
lastr = rows616[-1]
print(f'last frame {hm(lastr["ts"])}: M3.30 mid {lastr["m30"]} vs bridge {pb30:.3f}; M3.40 yes bid {lastr["b40"]} mid {lastr["m40"]} vs bridge {pb40:.4f}')
dd = {round(m['strike']['floor'], 3): m for m in mk(FULL[-1], 'K:KXAAAGASD-26DEC29') if m['strike'].get('floor') is not None}
print('KXAAAGASD-26DEC29 (next-day print) last-frame mids at 3.315/3.32/3.325/3.33:', [mid(dd.get(k)) for k in (3.315, 3.32, 3.325, 3.33)], '-> the Dec-29 print is already priced near 3.322 (1.3c under S28)')
print('Checkpoints 2 and 3 (12-29 12:00Z, 12-30 12:00Z) and K2 (KXAAAGASD-26DEC31 listed ~12-30 14:42Z) are in the future; KXAAAGASD-26DEC31 in the ledger:', any(m['event'] == 'K:KXAAAGASD-26DEC31' for m in FULL[-1]['markets']))

# =====================================================================================================================
print('\n' + '=' * 110 + '\n## CROSSTENOR-607 (Hormuz AVG-A60 vs NORM-B270101 nested-window lock)\n' + '=' * 110)
print('Pre-declared: K0 entry needs yb(AVG-A60) - ya(NORM-B270101) >= 0.005 with >= 200 displayed on each leg; K1 (the test) = do both legs settle consistently, checked 2027-01-06 and')
print('through 2027-04-06 (AVG expires 04-05); K2: if by 2026-12-26 the AVG 1c bid is gone or yb - ya < 0.005 in the latest frame and no fill happened -> killed (closed before fill).')
AVG, NORM = 'K:KXHORMUZAVG-27JAN01-A60', 'K:KXHORMUZNORM-26MAR17-B270101'
hist607 = []
for f in FULL:
    a = n = None
    for m in f['markets']:
        if m['id'] == AVG:
            a = m
        elif m['id'] == NORM:
            n = m
    hist607.append((f['ts'], a, n))


def k0(a, n):
    return bool(a and n and a.get('yb') is not None and n.get('ya') is not None and (a.get('ybs') or 0) >= 200 and (n.get('yas') or 0) >= 200 and a['yb'] - n['ya'] >= 0.005 - 1e-12)


print('changes of (AVG yes bid, NORM yes ask) from 12-24 on:')
prev = None
for ts, a, n in hist607:
    if a is None and n is None:
        continue
    key = (a and a.get('yb'), n and n.get('ya'), a is not None)
    if key != prev and ts >= Z(2026, 12, 24):
        print(f'  {hm(ts)}  AVG yb {a and a.get("yb")} x {a and a.get("ybs")} | NORM ya {n and n.get("ya")} x {n and n.get("yas")} | K0 entry available: {k0(a, n)}')
    prev = key
avail = [ts for ts, a, n in hist607 if k0(a, n)]
print(f'frames with the K0 entry condition true: {len(avail)} of {len([1 for ts, a, n in hist607 if a])} frames in which AVG-A60 is recorded; first {hm(avail[0])}, last {hm(avail[-1])}')
la = [(ts, a, n) for ts, a, n in hist607 if ts <= Z(2026, 12, 26, 23, 59) and a][-1]
print(f'K2 date check: last frame on or before 12-26 23:59Z with AVG recorded = {hm(la[0])}: AVG yb {la[1].get("yb")} x {la[1].get("ybs")}, NORM ya {la[2].get("ya")} -> yb - ya = {la[1]["yb"] - la[2]["ya"]:.3f} >= 0.005: K2 NOT fired on its date')
lastbid = max(ts for ts, a, n in hist607 if a and a.get('yb') is not None)
lastavg = max(ts for ts, a, n in hist607 if a)
print(f'AVG-A60 last recorded {hm(lastavg)}; last frame with a YES bid {hm(lastbid)}; hours since then to the last frame: {(FULL[-1]["ts"] - lastbid) / 3600:.1f}; the leg that makes the lock (AVG NO at 1 - yes bid) is not offered now')
held = 0
for p in glob.glob(os.path.join(DATA, 'fills', '*.jsonl')):
    with open(p) as fh:
        for ln in fh:
            if 'HORMUZAVG' in ln or 'HORMUZNORM' in ln:
                held += 1
print('fills in data/fills on either leg:', held)
print('outcomes for either market:', [k for k in OUT if k in (AVG, NORM)], '(none: NORM expires 2027-01-01, AVG 2027-04-05)')

# =====================================================================================================================
print('\n' + '=' * 110 + '\n## CROSSTENOR-617 (Hormuz weekly trio, Dirichlet clustering) and CROSSTENOR-618 (GASCOMBO partition)\n' + '=' * 110)
print('617 K1/K2 are evaluated on 2027-02-03 with 12 finalised weeks (kill if the 95% likelihood set of alpha contains the median market-implied alpha). The ledger holds 6 finalised weeks')
print("(the hand-transcribed table of the idea) + the week Dec 21-27, which prints Tue 2026-12-29 15:00Z. Check of the idea's hand-transcribed table against the ledger/history outcomes:")


def rung_res(prefix):
    return {k.split('-')[-1]: v[0] for k, v in OUT.items() if k.startswith(prefix + '-')}


for lab, code in (('Nov 9-15', '26NOV15'), ('Nov 16-22', '26NOV22'), ('Nov 23-29', '26NOV29'), ('Nov30-Dec6', '26DEC06'), ('Dec 7-13', '26DEC13'), ('Dec 14-20', '26DEC20')):
    p = rung_res('K:KXHORMUZPEAK-' + code)
    w = rung_res('K:KXHORMUZWEEKLY-' + code)
    yes_p = sorted(int(k[1:]) for k, v in p.items() if v == 1.0 and k[1:].isdigit())
    no_p = sorted(int(k[1:]) for k, v in p.items() if v == 0.0 and k[1:].isdigit())
    yes_w = sorted(int(k[1:]) for k, v in w.items() if v == 1.0 and k[1:].isdigit())
    no_w = sorted(int(k[1:]) for k, v in w.items() if v == 0.0 and k[1:].isdigit())
    print(f'  {lab:11s} PEAK rungs settled {len(p):2d}: M in ({yes_p[-1] if yes_p else None}, {no_p[0] if no_p else None}]'
          f' | WEEKLY rungs {len(w):2d}: S in ({yes_w[-1] if yes_w else None}, {no_w[0] if no_w else None}]')
print('  (idea table: Nov 9-15 S<=20 M>=6; Nov 16-22 S<=20 M<=5; Nov 23-29 S<=15 M<=5; Nov30-Dec6 S 16-20 M=7; Dec 7-13 S 26-27 M>=11; Dec 14-20 S 26-30 M=7)')
print('  Dec 21-27 settled rungs in the ledger (WEEKLY, PEAK):', len(rung_res('K:KXHORMUZWEEKLY-26DEC27')), len(rung_res('K:KXHORMUZPEAK-26DEC27')), '(prints 12-29 15:00Z)')
lastf = FULL[-1]
for e, lab in (('K:KXHORMUZPEAK-26DEC27', 'PEAK Dec 21-27'), ('K:KXHORMUZWEEKLY-26DEC27', 'WEEKLY Dec 21-27')):
    rows = sorted([(m['strike']['floor'], m.get('yb'), m.get('ya')) for m in mk(lastf, e) if m['strike'].get('floor') is not None])
    print(f'  last frame {hm(lastf["ts"])} {lab}: ' + ' '.join(f'>{int(k)}:{b}/{a}' for k, b, a in rows))
leg_frames = collections.Counter()
for f in FULL:
    n = sum(1 for m in f['markets'] if m['event'] == 'K:KXHORMUZGASCOMBO-27AUG')
    leg_frames[n] += 1
lastcombo = max((f['ts'] for f in FULL for m in f['markets'] if m['event'] == 'K:KXHORMUZGASCOMBO-27AUG'), default=None)
print(f'\n618: frames by number of GASCOMBO legs recorded: {dict(leg_frames)} (a lock needs 8 legs + NORM-B270701); last frame with any leg: {hm(lastcombo)}; NORM-B270701 recorded in {sum(1 for f in FULL if any(m["id"] == "K:KXHORMUZNORM-26MAR17-B270701" for m in f["markets"]))} frames.')
print('618 K0 (recorder keeps all eight legs in >= 90% of frames by 2027-01-07) and K1 (manual pulls 12-31, 01-07, 01-14, 01-21, 01-28) are in the future; nothing in the ledger can test the lock today.')
print('\n' + '=' * 110 + '\n## 604 re-open scan R1 on the frames so far (same-close weekly vs month-end ladders of Dec 31 22:00Z; no pre-declared status change)\n' + '=' * 110)
CLOSE = Z(2026, 12, 31, 22, 0)
PAIRS = {'BRENT': ('KXBRENTW', 'KXBRENTMON'), 'COPPER': ('KXCOPPERW', 'KXCOPPERMON'), 'GOLD': ('KXGOLDW', 'KXGOLDMON'), 'NATGAS': ('KXNATGASW', 'KXNATGASMON'), 'SILVER': ('KXSILVERW', 'KXSILVERMON')}
res = collections.defaultdict(list)
nfr = collections.Counter()
ncommon = collections.Counter()
for f in FULL:
    if f['ts'] < CLOSE - 8 * 86400:
        continue
    by = collections.defaultdict(dict)
    for m in f['markets']:
        if abs(m['close'] - CLOSE) < 60 and m['strike'] and m['strike'].get('type') == 'greater':
            by[m['series']][round(m['strike']['floor'], 4)] = m
    for u, (w, mo) in PAIRS.items():
        W, MM = by.get(w), by.get(mo)
        if not W or not MM:
            continue
        common = sorted(set(W) & set(MM))
        if not common:
            continue
        nfr[u] += 1
        ncommon[u] += len(common)
        for k in common:
            a, b = W[k], MM[k]
            for x, y in ((a, b), (b, a)):         # buy YES(K) in one ladder and NO(K) in the other: pays exactly $1 if both read one print
                if x.get('ya') is None or y.get('yb') is None:
                    continue
                p1, p2 = x['ya'], 1 - y['yb']
                n = int(min(x.get('yas') or 0, y.get('ybs') or 0, 30))
                if n < 1:
                    continue
                res[u].append((f['ts'], k, (1 - p1 - p2) * 100, (n - n * (p1 + p2) - fee(n, p1) - fee(n, p2)) / n * 100, n))
for u in PAIRS:
    r = res[u]
    b = max(r, key=lambda x: x[3]) if r else None
    print(f'{u:7s} frames with common strikes {nfr[u]:3d}  common rung-frames {ncommon[u]:5d}  same-strike locks evaluated {len(r):5d}  gross>0 {sum(1 for x in r if x[2] > 0):3d}  net>0 {sum(1 for x in r if x[3] > 0):2d}  best (time, strike, gross c, net c, size) {None if b is None else (hm(b[0]), b[1], round(b[2], 2), round(b[3], 2), b[4])}')
print('(frames are not independent; one close per underlying; GOLD has no common strike between W and MON; 0 settled)')
print('\nDONE')
