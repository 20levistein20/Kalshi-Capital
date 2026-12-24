"""CROSSTENOR audit of the open ideas 603, 605, 607, 615, 616, 617 on 2026-12-24 (Researcher, crosstenor).
JOB 1 of the 12-24 shift: for each open idea check whether its dated kill / measurement condition has arrived and, where the
ledger can answer today, run EXACTLY the pre-declared test (no new tuning).  Nothing in the idea files is edited.

Run:  python3 -I research/notes/crosstenor-audit-2026-12-24.py     (read-only on data/snaps; no network; deterministic)

PRE-DECLARED RULES REPRODUCED (copied from the idea files, not re-tuned):
 603 test 1 (due 2026-12-24 00:00Z): frames of Mon 12-21 .. Wed 12-23 (about 140). KILL if (a) the median net edge of the
     3606.99/3600 zone pair (buy MON YES >3606.99 at ask + buy DIRY NO >3600 at 1-yb; fee ceil(0.07*C*p*(1-p)) per leg to the cent at
     C = min(sizes, 30)) is below +3c, OR (b) fewer than half of the frames show >=10 contracts executable on both legs,
     OR (c) the median DIRY-minus-MON mid gap at 3600 (MON interpolated between 3566.99 and 3606.99) is below 3c.
     Window frames = ts in [12-21 00:00Z, 12-24 00:00Z).  Both denominators printed for (a)/(b): all window frames and quoted frames.
 605 K0 (2026-12-23 12:00Z): a KXWTI event for 12-24 must be in data/snaps or listed.  K4: KXWTI daily close must still be after the
     KXWTIW close.  K5: decided-side executable quotes (>=100 contracts displayed, net >= +1c after fee at C=100, in a frame >= 30 min
     after the first post-print trade) on fewer than 40% of the first 10 dates after 12-22 => the 12-21 pattern is a one-off.
     Dates available now: 12-23 only (12-24 prints at 19:30Z).  First post-print trade times are read from the episode tape where
     it exists, else taken as print + 8.6 min (the 12-21 value), stated.
 607 K0/K2: standing-quote state: NORM-B270101 YES ask vs AVG-A60 YES bid; K2 trigger date 2026-12-26 (AVG 1c bid gone or yb-ya < 0.005).
     K1 date 2027-01-06.  Only the standing state is printed (no order was ever placed).
 615 K1 (run on/after 12-25 00:30Z): alive only if some frame between 12-24 00:24Z and 19:00Z has a 3-leg weekly/daily replica set with
     net >= +1.0c at size >= 20.  Interim = the frames that exist now (to 12-24 05:01Z); the K1 window is NOT closed.
     Same 3-leg arithmetic as crosstenor-614-wti-bracket-replica.py (L1/L2, fee ceil to the cent per order, C = min(sizes, 100)).
 616 K1 12-28 / 12-29 12:00Z / 12-30 12:00Z; K2 from ~12-30 14:42Z.  617 K dates 2027-02-03.  None due; only the dates are checked.
"""
import gzip, glob, json, math, os, re, datetime, statistics
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
UTC = datetime.timezone.utc


def T(ts):
    return datetime.datetime.fromtimestamp(ts, UTC)


def U(m, d, hh, mm):
    return datetime.datetime(2026, m, d, hh, mm, tzinfo=UTC).timestamp()


def fee(p, c):          # dollars, ceil to cent, per order
    raw = 0.07 * c * p * (1 - p)
    return math.ceil(round(raw * 100, 6)) / 100.0 if raw > 0 else 0.0


frames = []
for f in sorted(glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))):
    d = json.load(gzip.open(f))
    frames.append({'ts': d['ts'], 'mk': {m['id']: m for m in d['markets']}, 'ev': None, 'perps': d['perps'], 'raw': d['markets']})
print(f'frames {len(frames)}  first {T(frames[0]["ts"]):%m-%d %H:%MZ}  last {T(frames[-1]["ts"]):%m-%d %H:%MZ}')


def med(a):
    return statistics.median(a) if a else float('nan')


# ============================================================================================== 603
print('\n===== 603 kill test 1 (due 12-24 00:00Z): zone pair MON>3606.99 YES + DIRY>3600 NO =====')
MON = 'K:KXGOLDMON-26DEC3117-T'
DIRY = 'K:KXGOLDDIRY-26DEC31H1700-T'


def zone(x):
    a = x['mk'].get(MON + '3606.99'); b = x['mk'].get(DIRY + '3600')
    if not a or not b or a.get('ya') is None or b.get('yb') is None or not a.get('yas') or not b.get('ybs'):
        return None
    pa, pb = a['ya'], 1 - b['yb']
    if not (0 < pa < 1 and 0 < pb < 1):
        return None
    c = int(min(a['yas'], b['ybs'], 30))
    if c < 1:
        return None
    net = (1 - pa - pb) - (fee(pa, c) + fee(pb, c)) / c
    return dict(gross=1 - pa - pb, net=net, c=c, ex=c >= 10)


def gap(x):
    d = x['mk'].get(DIRY + '3600'); a = x['mk'].get(MON + '3566.99'); b = x['mk'].get(MON + '3606.99')
    if not (d and a and b) or None in (d.get('yb'), d.get('ya'), a.get('yb'), a.get('ya'), b.get('yb'), b.get('ya')):
        return None
    ma, mb = (a['yb'] + a['ya']) / 2, (b['yb'] + b['ya']) / 2
    w = (3600 - 3566.99) / (3606.99 - 3566.99)
    return (d['yb'] + d['ya']) / 2 - (ma + w * (mb - ma))


def s603(lo, hi, label):
    sub = [x for x in frames if lo <= x['ts'] < hi]
    zs = [(x, zone(x)) for x in sub]
    q = [z for _, z in zs if z]
    ex = [z for z in q if z['ex']]
    gs = [g for g in (gap(x) for x in sub) if g is not None]
    nets = [z['net'] for z in q]
    print(f'[{label}] window frames {len(sub)}; both legs quoted with size {len(q)}; executable (C>=10 both legs) {len(ex)} '
          f'= {len(ex)/len(sub):.3f} of all window frames, {(len(ex)/len(q) if q else float("nan")):.3f} of quoted')
    if nets:
        print(f'   net c/ct at C=min(sizes,30): median {100*med(nets):+.2f} (quoted frames), min {100*min(nets):+.2f}, max {100*max(nets):+.2f}; '
              f'median over executable frames only {100*med([z["net"] for z in ex]):+.2f}; frames net>=+3c: {sum(1 for n in nets if n>=0.03)}')
        print(f'   gross c/ct median {100*med([z["gross"] for z in q]):+.2f}  min {100*min(z["gross"] for z in q):+.2f}  max {100*max(z["gross"] for z in q):+.2f}')
    print(f'   DIRY-minus-MON(interp) mid gap at 3600: frames with all five quotes {len(gs)}; median {100*med(gs):+.2f}c  min {100*min(gs) if gs else float("nan"):+.2f}  max {100*max(gs) if gs else float("nan"):+.2f}')
    return sub, q, ex, gs


W0, W1 = U(12, 21, 0, 0), U(12, 24, 0, 0)
sub, q, ex, gs = s603(W0, W1, 'TEST WINDOW Mon 12-21 00:00Z .. 12-24 00:00Z')
nets = [z['net'] for z in q]
ka = (not nets) or med(nets) < 0.03
kb = len(ex) / len(sub) < 0.5
kc = (not gs) or med(gs) < 0.03
print(f'   KILL (a) median net < +3c: {ka}   (b) executable share of window frames < 0.5: {kb}   (c) median gap < 3c: {kc}   => 603 test 1 verdict: {"KILL" if (ka or kb or kc) else "PASS"}')
for d, lo, hi in ((21, U(12, 21, 0, 0), U(12, 22, 0, 0)), (22, U(12, 22, 0, 0), U(12, 23, 0, 0)), (23, U(12, 23, 0, 0), U(12, 24, 0, 0))):
    s603(lo, hi, f'UTC day 12-{d}')
# where did the gold perp trade over the window, and which of the two rungs were absent (recorder drops vol24=0)
absent_m = sum(1 for x in frames if W0 <= x['ts'] < W1 and (MON + '3606.99') not in x['mk'])
absent_d = sum(1 for x in frames if W0 <= x['ts'] < W1 and (DIRY + '3600') not in x['mk'])
print(f'   frames in window where MON 3606.99 is absent from the snap: {absent_m}; DIRY 3600 absent: {absent_d}')
g = [x['perps']['P:KXGOLDPERP']['ref'] / x['perps']['P:KXGOLDPERP']['cs'] for x in frames if W0 <= x['ts'] < W1 and 'P:KXGOLDPERP' in x['perps']]
print(f'   gold perp ref over the window: first {g[0]:.1f}, min {min(g):.1f}, max {max(g):.1f}, last {g[-1]:.1f}  (the 3606.99/3600 pair is fixed by the idea; gold moved {g[0]-g[-1]:+.1f})')
lastx = frames[-1]
for k in ('3566.99', '3606.99'):
    m = lastx['mk'].get(MON + k)
    print(f'   last frame {T(lastx["ts"]):%m-%d %H:%MZ} MON {k}: ' + (f'{m["yb"]}/{m["ya"]} sizes {m["ybs"]}/{m["yas"]}' if m else 'absent'))
m = lastx['mk'].get(DIRY + '3600')
print(f'   last frame DIRY 3600: ' + (f'{m["yb"]}/{m["ya"]} sizes {m["ybs"]}/{m["yas"]}' if m else 'absent'))
print('   603 test 2 (settled results, 2026-12-31) and test 4 (2027-03-31): not due.')

# ============================================================================================== 605
print('\n===== 605 K0 / K4 / K5 =====')
dl = [(x['ts'], [m for m in x['raw'] if m['event'] == 'K:KXWTI-26DEC2418']) for x in frames]
dl = [(t, ms) for t, ms in dl if ms]
print(f'K0: KXWTI-26DEC2418 first appears in frame {T(dl[0][0]):%m-%d %H:%MZ} (deadline 12-23 12:00Z) -> {"MET" if dl[0][0] < U(12,23,12,0) else "MISSED"}; frames holding it: {len(dl)}')
xw = frames[-1]
cw = {m['close'] for m in xw['raw'] if m['event'] == 'K:KXWTIW-26DEC2414'}
cd = {m['close'] for m in xw['raw'] if m['event'] == 'K:KXWTI-26DEC2418'}
print(f'K4: last-frame KXWTIW-26DEC2414 close {[f"{T(c):%m-%d %H:%MZ}" for c in cw]}; KXWTI-26DEC2418 close {[f"{T(c):%m-%d %H:%MZ}" for c in cd]} -> daily closes {"AFTER" if min(cd) > max(cw) else "NOT after"} weekly: K4 {"not triggered" if min(cd) > max(cw) else "TRIGGERED"}')
extra = sorted({m['event'] for m in xw['raw'] if m['series'] == 'KXWTI'})
print(f'   all KXWTI daily events in the last frame: {extra}  (a 12-28 daily exists; there is no 12-28 weekly in the frame)')

# K5, 12-23 date.  Settle bracket from connector get_market (2026-12-24T05:31Z): T80.99 result yes, T81.49 result no -> settle in (80.99, 81.49].
LO, HI = 80.99, 81.49
PR = U(12, 23, 19, 30)
CL = U(12, 23, 23, 30)
# first post-print trade: episode tape, KXWTI-26DEC2318 rungs
first = None
for f in sorted(glob.glob(os.path.join(R, 'data', 'episodes', '2026-12-23', 'steps.jsonl.gz'))):
    for line in gzip.open(f, 'rt'):
        st = json.loads(line)
        for tr in st.get('trades', []):
            if tr['t'].startswith('KXWTI-26DEC2318') and PR < tr['ts'] < CL:
                first = tr['ts'] if first is None else min(first, tr['ts'])
t0 = first if first else PR + 8.6 * 60
print(f'K5 date 12-23: print {T(PR):%H:%MZ}; first post-print trade {"from episode tape " + T(t0).strftime("%H:%M:%SZ") if first else "NOT FOUND in episode tape -> assumed print+8.6 min = " + T(t0).strftime("%H:%M:%SZ")}; '
      f'settle bracket ({LO}, {HI}] (connector 12-24 05:31Z)')
print('   frames >= first trade + 30 min up to 23:30Z: per rung settled-side buy (YES-settled: YES ask; NO-settled: NO ask = 1 - yes bid; need displayed size and net after fee at C=100)')
nq = 0
rows = 0
for x in frames:
    if not (t0 + 1800 <= x['ts'] <= CL):
        continue
    ms = [m for m in x['raw'] if m['event'] == 'K:KXWTI-26DEC2318']
    if not ms:
        continue
    lift = []
    for m in sorted(ms, key=lambda m: m['strike']['floor']):
        k = m['strike']['floor']
        yes = k <= LO + 1e-9
        no = k >= HI - 1e-9
        if not (yes or no):
            continue
        if yes and m.get('ya') is not None and (m.get('yas') or 0) > 0:
            c = m['ya']; sz = m['yas']
        elif no and m.get('yb') is not None and (m.get('ybs') or 0) > 0:
            c = round(1 - m['yb'], 2); sz = m['ybs']
        else:
            continue
        net = 1 - c - fee(c, 100) / 100
        lift.append((k, 'YES' if yes else 'NO', c, sz, net))
    rows += 1
    good = [l for l in lift if l[3] >= 100 and l[4] >= 0.01]
    nq += 1 if good else 0
    print(f'   frame {T(x["ts"]):%H:%M:%S}Z rungs {len(ms)} decided-side asks displayed {len(lift)}; qualifying (>=100 ct, net>=+1c): {len(good)}  {lift if lift else ""}')
print(f'   12-23 qualifying frames: {nq} of {rows} -> K5 pattern on 12-23: {"PRESENT" if nq else "ABSENT"}')
print('   12-21 and 12-22 (from crosstenor605-k5-2026-12-23.md, not recomputed here): 12-21 present (81.99 NO 0.96 x500 net +3.73c at 20:14Z); 12-22 only 83.99 YES 0.99 x499.5 net +0.93c and 84.49 NO 0.99 x512 net +0.93c (below +1c).')
print('   K5 running count of "first 10 dates after 12-22": 12-23 = 1 date, pattern ABSENT; threshold is 40% of 10 dates => not decidable before 10 dates exist (12-24 is date 2).')
print('   K1/K2/K3 for the 12-24 event need the 19:30Z print: NOT due.  K0 for Jan-8/Jan-15 is a 2027-01-16 test: not due.')

# ============================================================================================== 607
print('\n===== 607 standing quote (K0 entry condition: yb(AVG-A60) - ya(NORM-B270101) >= 0.005 with >=200 displayed each) =====')
NO, AV = 'K:KXHORMUZNORM-26MAR17-B270101', 'K:KXHORMUZAVG-27JAN01-A60'
n = bad = 0
firstbad = None
for x in frames:
    a, b = x['mk'].get(NO), x['mk'].get(AV)
    if not (a and b) or a.get('ya') is None or b.get('yb') is None:
        if a and b and b.get('yb') is None:
            bad += 1
            firstbad = firstbad or x['ts']
        continue
    n += 1
    ok = (b['yb'] - a['ya'] >= 0.005 - 1e-9) and (a['yas'] or 0) >= 200 and (b['ybs'] or 0) >= 200
    if not ok:
        bad += 1
        firstbad = firstbad or x['ts']
print(f'frames with both legs quoted {n}; frames failing the K0 entry condition (incl. AVG with no bid) {bad}; first failing frame {T(firstbad):%m-%d %H:%MZ}' if firstbad else f'frames with both legs quoted {n}; frames failing K0 entry condition: 0')
for x in frames[-3:]:
    a, b = x['mk'].get(NO), x['mk'].get(AV)
    print(f'   {T(x["ts"]):%m-%d %H:%MZ} NORM ask {a["ya"]} x{a["yas"]:g} | AVG yes bid {b["yb"]} x{b["ybs"]:g} ask {b["ya"]} -> gross {b["yb"]-a["ya"]:+.4f}')
print('   K2 (by 2026-12-26: AVG 1c bid gone or yb-ya < 0.005 with no fill) is not yet due; K1 settlement check 2027-01-06 to 2027-04-06: not due.')

# ============================================================================================== 615
print('\n===== 615 K1 interim (frames 12-24 00:24Z .. 19:00Z that exist now; window NOT closed) =====')
T0, T1 = U(12, 24, 0, 24), U(12, 24, 19, 0)
res = []
for x in frames:
    if not (T0 <= x['ts'] <= T1):
        continue
    ev = {}
    for m in x['raw']:
        ev.setdefault(m['event'], []).append(m)
    we = 'K:KXWTIW-26DEC2414'
    de = 'K:KXWTI-26DEC2418'
    if we not in ev or de not in ev:
        continue
    D = {round(m['strike']['floor'], 2): m for m in ev[de] if m.get('strike') and m['strike'].get('type') == 'greater'}
    for b in ev[we]:
        s = b.get('strike') or {}
        if s.get('type') != 'between':
            continue
        lo, hi = round(s['floor'], 2), round(s['cap'], 2)
        k1, k2 = round(lo - 0.01, 2), hi
        if k1 not in D or k2 not in D:
            continue
        B1, B2 = D[k1], D[k2]

        def sz(v):
            return v or 0
        if b.get('ya') is not None and B1.get('yb') is not None and B2.get('ya') is not None:
            p = [b['ya'], 1 - B1['yb'], B2['ya']]
            n_ = int(min(100, sz(b.get('yas')), sz(B1.get('ybs')), sz(B2.get('yas'))))
            if n_ >= 1:
                res.append((x['ts'], 'L1', lo, (1 - sum(p)) * 100, (n_ * 1 - sum(q_ * n_ for q_ in p) - sum(fee(q_, n_) for q_ in p)) / n_ * 100, n_))
        if b.get('yb') is not None and B1.get('ya') is not None and B2.get('yb') is not None:
            p = [1 - b['yb'], B1['ya'], 1 - B2['yb']]
            n_ = int(min(100, sz(b.get('ybs')), sz(B1.get('yas')), sz(B2.get('ybs'))))
            if n_ >= 1:
                res.append((x['ts'], 'L2', lo, (2 - sum(p)) * 100, (n_ * 2 - sum(q_ * n_ for q_ in p) - sum(fee(q_, n_) for q_ in p)) / n_ * 100, n_))
fr = sorted({r[0] for r in res})
print(f'frames in window with a complete 3-leg set: {len(fr)} ({T(fr[0]):%m-%d %H:%MZ} .. {T(fr[-1]):%m-%d %H:%MZ})' if fr else 'no frame in window has a complete 3-leg set')
print(f'sets {len(res)}; gross>0 {sum(1 for r in res if r[3] > 0)}; net>0 {sum(1 for r in res if r[4] > 0)}; net>=+1.0c at size>=20: {sum(1 for r in res if r[4] >= 1.0 and r[5] >= 20)}')
for t in fr:
    rr = [r for r in res if r[0] == t]
    r = max(rr, key=lambda r: r[4])
    print(f'   {T(t):%m-%d %H:%MZ} n={len(rr)} best {r[1]} bucket {r[2]} net {r[4]:+.2f}c gross {r[3]:+.2f}c size {r[5]}')
print('   K1 final reading needs frames to 19:00Z (the 19:30Z print) and is due on/after 12-25 00:30Z.  K2 dated stop 2027-01-16; K3 needs the 12-24 results; K4 needs 4 prints.')

# ============================================================================================== 616, 617
print('\n===== 616 / 617: dates only =====')
print('616 K1 checkpoints 2026-12-28 (first frame after the weekly settles), 12-29 12:00Z, 12-30 12:00Z; K2 from first KXAAAGASD-26DEC31 frame (~12-30 14:42Z); K3 12-31.  Today 12-24: none due.')
ds = sorted({m['event'] for x in frames[-1:] for m in x['raw'] if m['series'] == 'KXAAAGASD'})
print(f'   KXAAAGASD events in last frame: {ds}  (KXAAAGASD-26DEC31 not listed yet: consistent with the 12-30 listing date)')
print('617 K1/K2 on 2027-02-03 (12 finalised weeks needed; 6 exist plus the 12-27 week which prints 12-29): none due.')
