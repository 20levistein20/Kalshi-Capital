"""CROSSTENOR-605 K5, re-run on every settled KXWTI daily in the ledger (Quant P1, 2026-12-31).

K5 as pre-declared in research/ideas/CROSSTENOR-605.md: on each WTI daily date, is there a DECIDED-side quote (the side
that settled) that a taker could lift with displayed size >= 100 contracts and net >= +1c a contract after the taker fee, in a
frame at least 30 min after the ICE print (print = close - 14400 s, config fine.settle_offset_s)?  Kill when fewer than 40%
of the first 10 dates qualify.  Results are used ONLY to label which side settled (this scores a stale quote, it trades nothing).

Run: python3 -I research/notes/code/p1_k5_wti_decided_quotes_2026-12-31.py     (read-only, no network, deterministic)
Reads data through engine.panel (recorded frames only; the hold-out window is not touched: these events close after 2026-08-22).
Frames are 30-minute full frames plus near-close frames (a market within 3 h of `st` is seen every 2 minutes; after `st` only
the 30-minute frames carry it, so a quote that lived minutes between two frames is invisible: a LOWER bound on existence).
Also prints the same count at print + 10 min (the 12-21 pattern appeared at +10..13 min), for context, not as the test.
"""
import sys, os, math, datetime, collections
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, ROOT)
from engine import panel  # noqa: E402

DATA = os.path.join(ROOT, 'data')
UTC = datetime.timezone.utc
OFF = 14400.0


def hm(ts):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')


def fee_ct(p, c):
    raw = 0.07 * c * p * (1 - p)
    return (math.ceil(raw * 100 - 1e-9) / 100.0) / c if raw > 0 else 0.0


OUT = panel.outcomes(DATA)
res = {}
for mid, v in OUT.items():
    if mid.startswith('K:KXWTI-') and '-T' in mid:
        res[mid] = int(round(v[0]))
events = collections.defaultdict(dict)
for mid, r in res.items():
    events[mid.rsplit('-T', 1)[0]][mid] = r

rows = collections.defaultdict(list)       # event -> list of (ts, mid, side, price, size, net)
seen_frames = collections.Counter()
close_of = {}
for fr in panel.frames(DATA):
    for m in fr['markets']:
        mid = m['id']
        if mid not in res:
            continue
        ev = m['event']
        close_of[ev] = m['close']
        st = m['close'] - OFF
        if fr['ts'] < st + 600 or fr['ts'] > m['close']:
            continue
        seen_frames[ev] += 1
        r = res[mid]
        if r == 1:
            p, sz = m.get('ya'), m.get('yas')
        else:
            yb = m.get('yb')
            p, sz = (None if yb is None else round(1 - yb, 4)), m.get('ybs')
        if not p or p >= 1 or not sz:
            continue
        net = (1.0 - p) - fee_ct(p, max(1, min(100, int(sz))))
        rows[ev].append((fr['ts'], mid, 'YES' if r == 1 else 'NO', p, sz, net))

print('event            print      frames>=+10m  lift@+10m  qual@+30m(size>=100,net>=+1c)  best qualifying quote')
dates = 0
qual_dates = 0
for ev in sorted(events, key=lambda e: close_of.get(e, 0)):
    if ev not in close_of:
        continue
    st = close_of[ev] - OFF
    rr = rows.get(ev, [])
    first = [x for x in rr if x[0] >= st + 600]
    q = [x for x in rr if x[0] >= st + 1800 and x[4] >= 100 and x[5] >= 0.01]
    best = max(q, key=lambda x: x[5]) if q else None
    dates += 1
    qual_dates += 1 if q else 0
    b = f'{best[2]} {best[1].rsplit("-T",1)[1]} ask {best[3]:.2f} x {best[4]:.0f} net {best[5]*100:+.2f}c at {hm(best[0])}' if best else '-'
    print(f'{ev[2:]:<18} {hm(st)}  {seen_frames[ev]:>5}        {len(first):>5}     {len(q):>5}                          {b}')
print(f'\ndates scored: {dates}; dates with a qualifying quote 30+ min after the print: {qual_dates} ({(qual_dates / dates * 100) if dates else 0:.0f}%)')
print('K5 kill rule: fewer than 40% of the first 10 dates qualify -> one-off. Dates counted from the 12-21 base day.')
