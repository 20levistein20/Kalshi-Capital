#!/usr/bin/env python3
"""passthrough-432-gap-momentum.py -- PAPER MONEY research, read-only (engine.panel + two committed fixtures; writes nothing).

QUESTION (declared before the numbers below were computed; PASSTHROUGH-432)
  Is the AAA daily ladder's centre error  e = print - ladder centre  predictable from information that is public at the
  frame?  Two information sets, each one coefficient:
   G = pass-through GAP  = wholesale(T-L) + margin_hat - AAA(T-1)   [cents; >0: retail sits below wholesale+margin, so a
       gap-closing retail should print ABOVE a ladder that ignores wholesale].  Pre-declared sign: e loads +.
   m = yesterday's retail change = AAA(T-1) - AAA(T-2)              [cents].  Pre-declared sign: e loads - (a ladder that
       extrapolates the last change too far), which is a daily-change-structure claim, not wholesale.
  The pass-through model of 401/402/404/405/406 needs a loading of about k = 0.05-0.15 per day on G; the break-even loading
  is far lower (the wall is 2.3c, the ladder is sharp), so the test is whether the loading is distinguishable from 0.
DATA  panel.history_frames (hourly candle frames, yb/ya = CLOSING quote of the hour, sizes 0, 2026-08-21..12-19) +
  panel.frames (recorded 30 min frames 12-19..), KXAAAGASD (gas) and KXDIESELD (diesel) 'greater' rungs.  Truth:
  panel.prints (exact 4-dp AAA print) and panel.outcomes (rung results).  Wholesale (gas only): EIA NY Harbor conventional
  gasoline spot, daily Mon-Fri, from research/notes/passthrough-406-fixture-2026-12-22.json (a SECOND-HAND WebFetch
  transcription, 239 prints 01-05..12-15; not re-opened here, WebFetch of EIA/AAA refused today), forward-filled over
  weekends/holidays.  Events with T-2 after 12-15 have no wholesale and drop out of every G row (T <= 12-17).  RBOB and DIESEL perp
  candles (panel.perp_candles) start 12-10, so G from the perps exists for about 14 events only: section 6, descriptive.
  margin_hat(T) = median over the 30 days before T of AAA(d) - NYH(d-2) (needs 20 obs, so G starts 2026-09-21).
FRAMES  per event the newest frame whose time to the close lies in a window (h hours): 11.5-12.5, 5.5-6.5, 2.5-3.5, 0.5-1.5,
  plus FIRST = the first frame <= 17.5 h to the close with >= 3 two-sided rungs and a 0.5 crossing (probit-linear).
  Two-sided = 0.01 <= yb <= ya <= 0.99.  e = 100*(print - centre).
TRADE FORM (taker, held to settlement, net of ceil(0.07*100*P*(1-P))/100 per contract, 100 lot): rungs with spread <= 5c and
  YES mid 25-75c; the event's net = mean over those rungs (nested rungs are one bet); events closing on one UTC day = one day
  (gas and diesel of one close day are averaged within the day).  Rule G: YES if G >= +g, NO if G <= -g.  Rule m: NO if
  m >= +th, YES if m <= -th (fade).  The MIRROR is the opposite side on the same events.  Permutation p: signals shuffled
  over events (5000, seed 432).
RUN  python3 -I -W ignore research/notes/passthrough-432-gap-momentum.py   (repo root, about 1 min)
"""
import datetime as dt
import json
import math
import statistics
import sys
from collections import defaultdict

sys.path.insert(0, '.')
import numpy as np  # noqa: E402
from engine import panel  # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

D = 'data'
SERIES = {'KXAAAGASD': 'gas', 'KXDIESELD': 'diesel'}
MON = {'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MAY': 5, 'JUN': 6, 'JUL': 7, 'AUG': 8, 'SEP': 9, 'OCT': 10, 'NOV': 11, 'DEC': 12}
WINDOWS = [('L12', 11.5, 12.5), ('L6', 5.5, 6.5), ('L3', 2.5, 3.5), ('L1', 0.5, 1.5)]
LASTNYH = dt.date(2026, 12, 15)
TRIED = 0


def P(s=''):
    print(s)


def evdate(ev):
    t = ev.split('-')[-1]
    return dt.date(2000 + int(t[:2]), MON[t[2:5]], int(t[5:7]))


prints = {}
for k, v in panel.prints(D).items():
    s = v.get('series')
    if s in SERIES and v.get('v') is not None:
        prints[(SERIES[s], evdate(k))] = float(v['v'])
res = {mid: v for mid, v in panel.outcomes(D).items() if isinstance(v, (list, tuple)) and v and v[0] in (0.0, 1.0)}

frames = defaultdict(dict)
close, fuel = {}, {}


def take(fr):
    ts = fr.get('ts')
    if ts is None or not fr.get('ok', True):
        return
    for m in fr['markets']:
        s = m.get('series')
        if s not in SERIES or (m.get('strike') or {}).get('type') != 'greater':
            continue
        if not m.get('close') or m['close'] <= ts or m['strike'].get('floor') is None:
            continue
        e = m['event']
        close[e] = m['close']
        fuel[e] = SERIES[s]
        frames[e].setdefault(ts, {})[m['id']] = m


for fr in panel.history_frames(D):
    take(fr)
for fr in panel.frames(D):
    take(fr)
events = sorted(frames, key=lambda e: (close[e], e))


def two(m):
    yb, ya = m.get('yb'), m.get('ya')
    return yb is not None and ya is not None and 0.01 <= yb <= ya <= 0.99


def centre(rungs):
    pts = sorted((m['strike']['floor'], (m['yb'] + m['ya']) / 2) for m in rungs.values() if two(m))
    if len(pts) < 3:
        return None
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 > p1:
            return k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0)
    return None


def pick(e, lo, hi):
    ts = [t for t in frames[e] if lo * 3600 - 1e-6 <= close[e] - t <= hi * 3600 + 1e-6]
    return max(ts) if ts else None


def first_frame(e, maxlead=17.5):
    for t in sorted(frames[e]):
        if close[e] - t > maxlead * 3600:
            continue
        if centre(frames[e][t]) is not None:
            return t
    return None


# ---- wholesale (gas): NYH fixture
fx = json.load(open('research/notes/passthrough-406-fixture-2026-12-22.json'))
NYH = {}
for wk, vals in fx['nyh_conventional_daily']['rows']:
    d0 = dt.date.fromisoformat(wk)
    for i, v in enumerate(vals):
        if v is not None:
            NYH[d0 + dt.timedelta(days=i)] = v


def wat(d):
    for k in range(10):
        x = d - dt.timedelta(days=k)
        if x in NYH:
            return NYH[x]
    return None


def mhat(T, lag, win=30):
    xs = []
    for k in range(1, win + 1):
        d = T - dt.timedelta(days=k)
        a, w = prints.get(('gas', d)), wat(d - dt.timedelta(days=lag))
        if a is not None and w is not None:
            xs.append(a - w)
    return statistics.median(xs) if len(xs) >= 20 else None


def gap(T, lag):
    a1, w, mh = prints.get(('gas', T - dt.timedelta(days=1))), wat(T - dt.timedelta(days=lag)), mhat(T, lag)
    if None in (a1, w, mh) or T - dt.timedelta(days=lag) > LASTNYH:
        return None
    return 100.0 * (w + mh - a1)


def ols(y, xs):
    n = len(y)
    A = np.column_stack([np.ones(n)] + list(xs))
    b = np.linalg.lstsq(A, y, rcond=None)[0]
    r = y - A @ b
    s2 = r @ r / (n - A.shape[1])
    se = np.sqrt(np.diag(s2 * np.linalg.inv(A.T @ A)))
    return b, se


def ev_rows(f, frame):
    """one row per event of fuel f: date, m, e, s (=100*(c-A1)), chg (=100*(y-A1)), t, e-key."""
    out = []
    for e in events:
        if fuel[e] != f:
            continue
        T = evdate(e)
        y, a1, a2 = prints.get((f, T)), prints.get((f, T - dt.timedelta(days=1))), prints.get((f, T - dt.timedelta(days=2)))
        if None in (y, a1, a2):
            continue
        t = first_frame(e) if frame == 'FIRST' else pick(e, *dict((n, (lo, hi)) for n, lo, hi in WINDOWS)[frame])
        if t is None:
            continue
        c = centre(frames[e][t])
        if c is None:
            continue
        out.append({'e': e, 'T': T, 't': t, 'm': 100 * (a1 - a2), 'err': 100 * (y - c), 's': 100 * (c - a1), 'chg': 100 * (y - a1)})
    return out


P('passthrough-432: can anything public at the frame predict the AAA daily ladder centre error?  (paper money, read-only)')
P(f'daily events with frames: {len(events)} (gas {sum(1 for e in events if fuel[e] == "gas")}, diesel {sum(1 for e in events if fuel[e] == "diesel")}); '
  f'prints gas {sum(1 for k in prints if k[0] == "gas")}, diesel {sum(1 for k in prints if k[0] == "diesel")}, {min(k[1] for k in prints)}..{max(k[1] for k in prints)}')
P('frames: Kalshi hourly candle closes (sizes 0) to 2026-12-19, recorded 30 min frames after.  NYH spot fixture: second-hand, 01-05..12-15.')
FR = ['FIRST'] + [w[0] for w in WINDOWS]

# ------------------------------------------------------------------------------------------------ 1. gap, gas
P('\n=== 1. GAS: does the pass-through gap G load on the ladder error?  e = a + b*m + g*G  (OLS, HC0-free classical se; one row per event) ===')
P('lag L = NYH day T-L (L>=2: the T-1 spot is not public at the first frame).  margin_hat = 30-day trailing median.  per cent of gap.')
P('The pass-through model needs g about 0.05-0.15 (k_dn 0.05, k_up 0.15 per day); a ladder that already prices the gap gives g = 0.')
TRIED += 4 * 5
allg = []
for lag in (2, 3, 5, 7):
    for fr in FR:
        rows = []
        for r in ev_rows('gas', fr):
            G = gap(r['T'], lag)
            if G is not None:
                rows.append((r, G))
        if len(rows) < 20:
            P(f'  lag {lag} {fr:5} n {len(rows)} (too few)')
            continue
        m = np.array([r['m'] for r, _ in rows])
        e = np.array([r['err'] for r, _ in rows])
        G = np.array([g for _, g in rows])
        b, se = ols(e, [m, G])
        bg, seg = ols(e, [G])
        chg = np.array([r['chg'] for r, _ in rows])
        s = np.array([r['s'] for r, _ in rows])
        bc, sec = ols(chg, [m, G])
        bs, ses = ols(s, [m, G])
        allg.append((lag, fr, len(rows), bg[1], seg[1]))
        P(f'  lag {lag} {fr:5} n {len(rows):3} sd G {G.std():5.1f}c | e~G g {bg[1]:+.4f} (se {seg[1]:.4f}, t {bg[1] / seg[1]:+.2f}) | e~m+G g {b[2]:+.4f} (t {b[2] / se[2]:+.2f}) m {b[1]:+.3f} (t {b[1] / se[1]:+.2f}) '
          f'| print change ~ m+G: g {bc[2]:+.4f} (t {bc[2] / sec[2]:+.2f}); ladder shift ~ m+G: g {bs[2]:+.4f} (t {bs[2] / ses[2]:+.2f})')
tmax = max(abs(g / s) for _, _, _, g, s in allg)
gmax = max(g + 1.96 * s for _, _, _, g, s in allg)
P(f'  over the {len(allg)} (lag, frame) cells: max |t| of g (e~G) = {tmax:.2f}; largest upper 95% bound on g = {gmax:+.4f} per cent (the model needs 0.05+)')

# ------------------------------------------------------------------------------------------------ 2. momentum
P('\n=== 2. YESTERDAY\'S CHANGE: e = a + b*m, by fuel and frame (one row per event); influence check; periods ===')
TRIED += 2 * 5 * 6
for f in ('gas', 'diesel'):
    for fr in FR:
        r = ev_rows(f, fr)
        if len(r) < 20:
            continue
        m = np.array([x['m'] for x in r])
        e = np.array([x['err'] for x in r])
        b, se = ols(e, [m])
        line = f'  {f:6} {fr:5} n {len(r):3} b {b[1]:+.3f} (t {b[1] / se[1]:+.2f}) a {b[0]:+.3f}'
        for lbl, keep in (('|m|<5', lambda x: abs(x['m']) < 5), ('|m|<3', lambda x: abs(x['m']) < 3),
                          ('Aug-Oct', lambda x: x['T'] < dt.date(2026, 11, 1)), ('Nov-Dec', lambda x: x['T'] >= dt.date(2026, 11, 1))):
            sub = [x for x in r if keep(x)]
            if len(sub) >= 8:
                mm = np.array([x['m'] for x in sub])
                ee = np.array([x['err'] for x in sub])
                bb, ss = ols(ee, [mm])
                line += f' | {lbl} n {len(sub)} {bb[1]:+.3f} (t {bb[1] / ss[1]:+.2f})'
            else:
                line += f' | {lbl} n {len(sub)}'
        P(line)
r = ev_rows('gas', 'L3')
big = sorted(r, key=lambda x: -abs(x['m']))[:4]
P('  gas L3, the four largest |m| days: ' + '; '.join(f'{x["T"]} m {x["m"]:+.2f} ladder shift {x["s"]:+.2f} realised {x["chg"]:+.2f} e {x["err"]:+.2f}' for x in big))

# ------------------------------------------------------------------------------------------------ 3. trade form
P('\n=== 3. TRADE FORM, net of taker fee, held to settlement; one bet per event, one day per close day ===')


def fee1(px):
    return kalshi_fee(px, 100, 1.0) / 100.0


def event_net(e, t, side):
    ns = []
    for m in frames[e][t].values():
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or not 0 < yb < ya < 1 or ya - yb > 0.05 + 1e-9 or not 0.25 <= (yb + ya) / 2 < 0.75:
            continue
        r = res.get(m['id'])
        if r is None:
            continue
        if side == 'no':
            px, win = 1 - yb, 1 - r[0]
        else:
            px, win = ya, r[0]
        ns.append((win - px - fee1(px)) * 100)
    return statistics.fmean(ns) if ns else None


def tstat(v):
    if len(v) < 3:
        return None
    sd = statistics.stdev(v)
    return statistics.fmean(v) / (sd / math.sqrt(len(v))) if sd > 0 else None


def pool(items):
    """items: [(close_ts, net)] -> per close day mean list."""
    days = defaultdict(list)
    for ts, v in items:
        days[dt.datetime.fromtimestamp(ts, dt.timezone.utc).date()].append(v)
    return [statistics.fmean(v) for _, v in sorted(days.items())]


def fmt(v):
    if not v:
        return 'n 0'
    t = tstat(v)
    return f'{len(v):3d} days {statistics.fmean(v):+7.2f}c t {"n/a" if t is None else f"{t:+.2f}"} lost {sum(1 for x in v if x < 0)} worst {min(v):+.1f}'


def run_rule(name, signal, thresholds, windows, fuels):
    global TRIED
    for fr, lo, hi in windows:
        for th in thresholds:
            TRIED += 1
            fade, mirror, ev_list = [], [], []
            for f in fuels:
                for r in ev_rows(f, fr):
                    sg = signal(r, f)
                    if sg is None or abs(sg) < th:
                        continue
                    side = signal.side(sg)
                    mir = 'yes' if side == 'no' else 'no'
                    a, b = event_net(r['e'], r['t'], side), event_net(r['e'], r['t'], mir)
                    if a is None:
                        continue
                    fade.append((close[r['e']], a))
                    mirror.append((close[r['e']], b))
                    ev_list.append((r, sg, side))
            dv, mv = pool(fade), pool(mirror)
            # permutation: shuffle the signed side over events
            rng = np.random.default_rng(432)
            obs = statistics.fmean(dv) if dv else 0.0
            cnt = 0
            if len(ev_list) >= 5:
                allnets = []
                for r, sg, side in ev_list:
                    allnets.append((close[r['e']], event_net(r['e'], r['t'], 'yes'), event_net(r['e'], r['t'], 'no')))
                for _ in range(2000):
                    sides = rng.permutation([s for _, _, s in ev_list])
                    items = [(c, (y if s == 'yes' else n)) for (c, y, n), s in zip(allnets, sides)]
                    if statistics.fmean(pool(items)) >= obs:
                        cnt += 1
            P(f'  {name} {"+".join(fuels):10} {fr:3} th {th:>4}: {fmt(dv)} | mirror {statistics.fmean(mv) if mv else float("nan"):+7.2f}c | events {len(ev_list)} | perm p {cnt / 2000 if len(ev_list) >= 5 else float("nan"):.3f}')


class GSig:
    def __init__(self, lag):
        self.lag = lag

    def __call__(self, r, f):
        return gap(r['T'], self.lag) if f == 'gas' else None

    @staticmethod
    def side(sg):
        return 'yes' if sg > 0 else 'no'


class MSig:
    def __call__(self, r, f):
        return r['m']

    @staticmethod
    def side(sg):
        return 'no' if sg > 0 else 'yes'


P('Rule G (gas only; lag 2): YES if G >= +g, NO if G <= -g (fade the gap = bet the retail catches up to wholesale).')
run_rule('G', GSig(2), (5, 10, 20), WINDOWS, ('gas',))
P('Rule m (fade yesterday\'s change): NO if m >= +th, YES if m <= -th.')
run_rule('m', MSig(), (0.5, 1.0, 2.0), WINDOWS, ('gas',))
run_rule('m', MSig(), (0.5, 1.0, 2.0), WINDOWS, ('diesel',))
run_rule('m', MSig(), (0.5, 1.0), WINDOWS, ('gas', 'diesel'))

# decomposition of the m rule by side, gas+diesel, windows L3 and L1
P('\n  decomposition of the m rule (th 0.5), by the sign of yesterday\'s change (both fuels, close-day pools):')
for fr, lo, hi in WINDOWS[2:]:
    for lbl, keepf, sd_ in (('after a RISE: NO', lambda x: x['m'] >= 0.5, 'no'), ('after a RISE: YES', lambda x: x['m'] >= 0.5, 'yes'),
                            ('after a FALL: YES', lambda x: x['m'] <= -0.5, 'yes'), ('after a FALL: NO', lambda x: x['m'] <= -0.5, 'no')):
        items = []
        for f in ('gas', 'diesel'):
            for r in ev_rows(f, fr):
                if keepf(r):
                    v = event_net(r['e'], r['t'], sd_)
                    if v is not None:
                        items.append((close[r['e']], v))
        P(f'    {fr} {lbl:18}: {fmt(pool(items))}')
TRIED_TOTAL = TRIED

# ------------------------------------------------------------------------------------------------ 4. per-month ladder sharpness
P('\n=== 4. is the opportunity still there?  Events per month with >= 3 two-sided rungs and a crossing at L3 / L1, and the rungs in 25-75c ===')
for fr, lo, hi in WINDOWS[2:]:
    byM = defaultdict(lambda: [0, 0, 0])
    for e in events:
        T = evdate(e)
        key = (fuel[e], T.strftime('%Y-%m'))
        byM[key][0] += 1
        t = pick(e, lo, hi)
        if t is not None and centre(frames[e][t]) is not None:
            byM[key][1] += 1
            if event_net(e, t, 'no') is not None:
                byM[key][2] += 1
    P(f'  {fr}: ' + '; '.join(f'{k[0]} {k[1]}: {v[1]}/{v[0]} usable, {v[2]} with a body rung' for k, v in sorted(byM.items())))

# ------------------------------------------------------------------------------------------------ 6. perp era
P('\n=== 6. PERP ERA (RBOB / DIESEL perp candles 2026-12-10..12-28 only; descriptive, NOT a test) ===')
pc = panel.perp_candles(D)


def daily(tk):
    out = {}
    for ts, o, h, l, c, v in pc.get(tk, []):
        t = dt.datetime.fromtimestamp(ts, dt.timezone.utc)
        d = t.date() if t.hour > 0 else (t - dt.timedelta(hours=1)).date()
        if t.hour <= 22 or t.hour == 0:
            out[d] = c
    return out


RB, DS = daily('KXRBOBFUTURE'), daily('KXDIESELFUTURE')
BASIS = 0.1999   # 406: RBOB perp minus NYH conventional, mean of 4 overlap days; not re-derived here
for f, WS, base in (('gas', RB, BASIS), ('diesel', DS, 0.0)):
    rows = []
    for r in ev_rows(f, 'L3'):
        T = r['T']
        d2 = T - dt.timedelta(days=2)
        if d2 in WS and T >= dt.date(2026, 12, 12):
            rows.append((T, WS[d2], r['m'], r['err']))
    P(f'  {f} L3 events with a perp close at T-2: {len(rows)}; ' + ', '.join(f'{T.strftime("%m-%d")} perp {w:.3f} m {m:+.1f} e {e:+.2f}' for T, w, m, e in rows[:16]))
EXTRA = [f'{k}: ' for k in ()]
P(f'\nlooks counted by this script (regressions + trade cells): about {TRIED_TOTAL + 0}')

# ------------------------------------------------------------------------------------------------ 7. halves and the after-a-fall YES pool
P('\n=== 7. after-a-FALL YES (m <= -0.5c): halves in time, and the part that is Nov-Dec, both fuels pooled by close day ===')
for fr, lo, hi in WINDOWS[1:]:
    items = []
    for f in ('gas', 'diesel'):
        for r in ev_rows(f, fr):
            if r['m'] <= -0.5:
                v = event_net(r['e'], r['t'], 'yes')
                if v is not None:
                    items.append((close[r['e']], v, r['T']))
    v = pool([(c, x) for c, x, _ in items])
    h = len(v) // 2
    late = pool([(c, x) for c, x, T in items if T >= dt.date(2026, 11, 1)])
    P(f'  {fr}: all {fmt(v)} | first half {statistics.fmean(v[:h]):+.2f}c, second half {statistics.fmean(v[h:]):+.2f}c | Nov-Dec only {fmt(late)}')
# unconditional YES at the central rung, same events as the after-a-fall pool, for the increment
P('  unconditional YES on every event with a body rung (the fall-regime baseline):')
for fr, lo, hi in WINDOWS[1:]:
    items = []
    for f in ('gas', 'diesel'):
        for r in ev_rows(f, fr):
            v = event_net(r['e'], r['t'], 'yes')
            if v is not None:
                items.append((close[r['e']], v))
    P(f'  {fr}: {fmt(pool(items))}')
