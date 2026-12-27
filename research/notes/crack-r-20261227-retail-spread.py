#!/usr/bin/env python3
"""CRACK-230: does the RETAIL diesel-minus-gasoline spread (AAA prints, 4 months of settled KXDIESELD / KXAAAGASD events)
mean-revert far enough that the day-ahead ladders (KXDIESELD vs KXAAAGASD) mis-centre it by more than the two-leg wall?

Run from the repo root:  python3 research/notes/crack-r-20261227-retail-spread.py
PRE-DECLARED (written before any result was computed):
  s_t      = AAA diesel print(t) - AAA gas print(t), cents, from panel.prints (events of the D series), t = event date.
  dev_t    = s_{t-1} - mean(s over the 28 calendar days ending t-1)   (causal, needs >= 14 observed days).
  e_X(t,h) = print_X(t) - ladder centre_X(t,h), centre = the 0.5 crossing of rung mids in the last hourly history frame at or
             before close - h hours (h = 12 for the main test; 6 and 24 reported). e_S = e_D - e_G (cents).
  Claim    : slope of e_S on dev is NEGATIVE (a spread above its 28-day mean prints LOWER than the two ladders imply).
  Trade    : if |dev| >= 1 trailing sd (28 d) -> dev>0: buy NO on the diesel rung nearest its centre and YES on the gas rung
             nearest its centre; dev<0 the reverse; taker at the quoted ask (bid for the NO side = 1 - yb), fee ceil(0.07*P*(1-P)) per
             contract, 1 contract each leg, held to the print. The unit is the event date (one close day = one bet).
  Verdict  : a lead only if mean net > 0 with a day-cluster t >= 2 in BOTH halves and n >= 20 trigger days; else null.
Caveats stated in the output: history frames carry the CLOSING quote of each hour, sizes 0 (unknown depth).
"""
import math, re, sys, datetime as dt, statistics as st, random
sys.path.insert(0, '.')
from engine import panel
D = 'data'
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}

def evdate(ev):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', ev)
    return dt.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3)))

pr = panel.prints(D)
P = {'D': {}, 'G': {}}
for ev, v in pr.items():
    s = v['series']
    if s == 'KXDIESELD': P['D'][evdate(ev)] = (ev, v)
    if s == 'KXAAAGASD': P['G'][evdate(ev)] = (ev, v)
days = sorted(set(P['D']) & set(P['G']))
print(f"matched D/G event dates: {len(days)}  {days[0]} .. {days[-1]}")
s = {d: 100 * (P['D'][d][1]['v'] - P['G'][d][1]['v']) for d in days}
cal = [d for d in days]
gaps = [(b - a).days for a, b in zip(cal, cal[1:])]
print(f"calendar gaps >1 day: {sum(g > 1 for g in gaps)}  (max gap {max(gaps)})")
sv = [s[d] for d in days]
print(f"spread cents: mean {st.mean(sv):.1f} sd {st.pstdev(sv):.1f} first {sv[0]:.1f} last {sv[-1]:.1f}")
ds = [b - a for a, b, g in zip(sv, sv[1:], gaps) if g == 1]
print(f"daily change: n {len(ds)} mean {st.mean(ds):+.2f}c sd {st.pstdev(ds):.2f}c")

def dev(d):
    w = [s[x] for x in cal if 0 < (d - x).days <= 28 and x < d]
    prev = d - dt.timedelta(days=1)
    if prev not in s or len(w) < 14: return None
    return s[prev] - st.mean(w[-28:]), st.pstdev(w)
# AR(1) of daily change on deviation (print-only, no ladder): reversion speed
xs, ys = [], []
for d in days:
    r = dev(d)
    if r and (d - dt.timedelta(days=1)) in s:
        xs.append(r[0]); ys.append(s[d] - s[d - dt.timedelta(days=1)])
def ols(x, y):
    n = len(x); mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x); b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    res = [c - my - b * (a - mx) for a, c in zip(x, y)]
    se = math.sqrt(sum(r * r for r in res) / (n - 2) / sxx)
    return b, se, n
b, se, n = ols(xs, ys)
print(f"print-only: next-day spread change on deviation: slope {b:+.3f} (se {se:.3f}, n {n}; daily rows overlap in the 28-d mean, se is optimistic) -> half-life {(-math.log(2) / math.log(1 + b)) if -1 < b < 0 else float('nan'):.1f} d")

# ---- ladder centres from history frames ----
HM = panel.history_markets(D)
ev_rungs = {}
for k, v in HM.items():
    m = v['m']
    if m['series'] in ('KXDIESELD', 'KXAAAGASD') and m['strike'].get('type') == 'greater':
        ev_rungs.setdefault(m['event'], []).append((m['strike']['floor'], k, v['res'], m['close']))
ev_close = {e: r[0][3] for e, r in ev_rungs.items()}
want = set(ev_rungs)
H = (24, 12, 6)
snap = {}   # (event,h) -> {rung_id: (yb, ya)}
need = {}
for e in want:
    for h in H: need[(e, h)] = ev_close[e] - h * 3600
t0 = min(need.values()) - 7200; t1 = max(ev_close.values()) + 3600
frames = list(panel.history_frames(D, start=t0, end=t1))
print(f"history frames read: {len(frames)}")
# for each (event,h) pick last frame ts <= need
fts = [f['ts'] for f in frames]
import bisect
for (e, h), tneed in need.items():
    i = bisect.bisect_right(fts, tneed) - 1
    if i < 0 or tneed - fts[i] > 2 * 3600: continue
    f = frames[i]
    q = {}
    for m in f['markets']:
        if m.get('event') == e and m.get('yb') is not None and m.get('ya') is not None:
            q[m['id']] = (m['yb'], m['ya'])
    if len(q) >= 5: snap[(e, h)] = q

def centre(e, q):
    pts = sorted((fl, (q[k][0] + q[k][1]) / 2) for fl, k, r, c in ev_rungs[e] if k in q)
    for (f0, p0), (f1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 >= p1 and p0 > p1:
            return f0 + (p0 - 0.5) / (p0 - p1) * (f1 - f0)
    return None
def fee(p): return math.ceil(0.07 * p * (1 - p) * 100 - 1e-9) / 100

ctr = {}
for (e, h), q in snap.items():
    c = centre(e, q)
    if c is not None: ctr[(e, h)] = c
def evid(series, d):
    return P['D' if series == 'D' else 'G'][d][0]
rows = {h: [] for h in H}
for d in days:
    r = dev(d)
    if not r: continue
    for h in H:
        ed, eg = evid('D', d), evid('G', d)
        if (ed, h) in ctr and (eg, h) in ctr:
            eD = 100 * (P['D'][d][1]['v'] - ctr[(ed, h)]); eG = 100 * (P['G'][d][1]['v'] - ctr[(eg, h)])
            rows[h].append((d, r[0], r[1], eD, eG, eD - eG))
for h in H:
    R = rows[h]
    if len(R) < 8: print(f"h={h}: n {len(R)} too few"); continue
    b, se, n = ols([x[1] for x in R], [x[5] for x in R])
    print(f"h={h:>2}h  n {n:>3}  e_D mean {st.mean(x[3] for x in R):+.2f}c  e_G mean {st.mean(x[4] for x in R):+.2f}c  sd(e_S) {st.pstdev([x[5] for x in R]):.2f}c   slope e_S on dev {b:+.4f} (se {se:.4f}, t {b / se:+.2f})")

# ---- the trade at h=12 ----
def pick(e, h, c, side):
    q = snap[(e, h)]
    best = min(((abs(fl - c), fl, k, r) for fl, k, r, cl in ev_rungs[e] if k in q), key=lambda x: x[0])
    _, fl, k, r = best
    yb, ya = q[k]
    if side == 'yes': cost = ya; pay = 1.0 if r >= 0.5 else 0.0
    else: cost = 1 - yb; pay = 1.0 if r < 0.5 else 0.0
    return pay - cost - fee(cost), (ya - yb) / 2
def trade(h, th):
    out = []
    for d, dv, sd, eD, eG, eS in rows[h]:
        if sd <= 0 or abs(dv) < th * sd: continue
        ed, eg = evid('D', d), evid('G', d)
        if dv > 0: a, hs1 = pick(ed, h, ctr[(ed, h)], 'no'); c, hs2 = pick(eg, h, ctr[(eg, h)], 'yes')
        else:      a, hs1 = pick(ed, h, ctr[(ed, h)], 'yes'); c, hs2 = pick(eg, h, ctr[(eg, h)], 'no')
        out.append((d, a + c, hs1 + hs2))
    return out
def summ(tag, T):
    if len(T) < 3: print(f"{tag}: n {len(T)}"); return
    v = [x[1] for x in T]; n = len(v)
    t = st.mean(v) / (st.pstdev(v) * math.sqrt(n / (n - 1)) / math.sqrt(n)) if st.pstdev(v) > 0 else float('nan')
    half = len(T) // 2
    print(f"{tag}: n {n} mean net {st.mean(v):+.3f} $/pair  t {t:+.2f}  wins {sum(x > 0 for x in v)}  halves {st.mean(v[:half]):+.3f} / {st.mean(v[half:]):+.3f}  mean half-spread both legs {st.mean(x[2] for x in T) * 100:.1f}c")
print("--- trade (pre-declared: threshold 1.0 sd, h=12) ---")
T = trade(12, 1.0); summ("h=12 th=1.0", T)
print("--- sensitivity (NOT used to select; every cell I looked at) ---")
for h in (6, 12, 24):
    for th in (0.5, 1.0, 1.5):
        summ(f"h={h:>2} th={th}", trade(h, th))
# placebo-style context (NOT a selection): the reversed rule (follow the deviation) on the same days
def trade_flip(h, th):
    out = []
    for d, dv, sd, eD, eG, eS in rows[h]:
        if sd <= 0 or abs(dv) < th * sd: continue
        ed, eg = evid('D', d), evid('G', d)
        if dv < 0: a, hs1 = pick(ed, h, ctr[(ed, h)], 'no'); c, hs2 = pick(eg, h, ctr[(eg, h)], 'yes')
        else:      a, hs1 = pick(ed, h, ctr[(ed, h)], 'yes'); c, hs2 = pick(eg, h, ctr[(eg, h)], 'no')
        out.append((d, a + c, hs1 + hs2))
    return out
summ("reversed rule h=12 th=1.0", trade_flip(12, 1.0))
R = rows[12]
# wall: two-leg cost of an ATM pair, mid-price fee + half-spread
hs = []
for d, dv, sd, eD, eG, eS in R:
    for e in (evid('D', d), evid('G', d)):
        q = snap[(e, 12)]; c = ctr[(e, 12)]
        fl, k = min(((abs(fl - c), k) for fl, k, r, cl in ev_rungs[e] if k in q))[0], min(((abs(fl - c), k) for fl, k, r, cl in ev_rungs[e] if k in q))[1]
        yb, ya = q[k]; hs.append((ya - yb) / 2 + fee((yb + ya) / 2))
print(f"wall: median one-leg cost (half-spread + fee) at the rung nearest the centre, h=12: {st.median(hs) * 100:.2f}c of probability; two legs {2 * st.median(hs) * 100:.2f}c")
# convert: a rung nearest centre moves ~ (1/(sd*2.5)) probability per cent of centre; ladder sd from rung width
sds = []
for d, *_ in R:
    for e in (evid('D', d), evid('G', d)):
        q = snap[(e, 12)]
        pts = sorted((fl, (q[k][0] + q[k][1]) / 2) for fl, k, r, c in ev_rungs[e] if k in q)
        lo = [f for f, p in pts if p >= 0.84]; hi = [f for f, p in pts if p <= 0.16]
        if lo and hi: sds.append((min(hi) - max(lo)) * 100 / 2)
print(f"ladder-implied sd at h=12 (half the 84%-16% width), median {st.median(sds):.2f}c, n {len(sds)}")
sdc = st.median(sds)
slope_prob = 0.4 / sdc          # probability per cent of centre at the money (normal pdf at 0 / sd)
wall = 2 * st.median(hs)
print(f"at the money one cent of centre moves a rung's probability by about {slope_prob * 100:.0f}c, so the two-leg wall of {wall * 100:.1f}c needs a mean directional miss of about {wall / slope_prob:.2f}c of the spread")
eS_dir = [(-x[5] if x[1] > 0 else x[5]) for x in R if abs(x[1]) >= x[2]]
print(f"observed directional miss when |dev| >= 1 sd (positive = spread error in the predicted direction): mean {st.mean(eS_dir):+.2f}c, se {st.pstdev(eS_dir) / math.sqrt(len(eS_dir)):.2f}c, n {len(eS_dir)}")
# print-only weekly check: non-overlapping 7-day pairs (one origin per 7th day, five phases), 7-day change on the deviation at the origin
for ph in range(7):
    xs, ys = [], []
    for idx in range(ph, len(days) - 7, 7):
        d = days[idx]; r = dev(d + dt.timedelta(days=1))
        if r and days[idx + 7] == d + dt.timedelta(days=7): xs.append(r[0]); ys.append(s[days[idx + 7]] - s[d])
    if len(xs) >= 8:
        b, se, n = ols(xs, ys); print(f"weekly non-overlapping phase {ph}: 7-day spread change on deviation slope {b:+.3f} (se {se:.3f}, n {n})")
# ---- the wholesale half of the claim: how many days can be tested at all? ----
pc = panel.perp_candles(D)
def daily_close(tk):
    out = {}
    for ts_end, o, h, l, c, v in pc.get(tk, []):
        t = dt.datetime.fromtimestamp(ts_end, dt.timezone.utc)
        if t.hour == 22 and t.minute == 0: out[t.date()] = c      # candle ENDING 22:00Z = the 5 PM ET close
    return out
dd, rb = daily_close('KXDIESELFUTURE'), daily_close('KXRBOBFUTURE')
both = sorted(set(dd) & set(rb))
print(f"wholesale ULSD-RBOB perp spread: {len(both)} days with both 22:00Z closes ({both[0] if both else None} .. {both[-1] if both else None}); overlap with retail days {len([d for d in both if d in s])}")
print("=> a retail-vs-wholesale spread test needs >= 30 independent weeks; this has ~%.1f. NOT TESTABLE (reopen 2027-01-09 per SPREADMR-216, still ~4 weeks)." % (len(both) / 5))
