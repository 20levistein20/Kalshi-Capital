"""Blind replication of the P2 ladder lead-lag pre-registration (2026-12-26). Paper only, read-only.
Run: python3 -I -W ignore p2_leadlag_blind.py > p2_leadlag_blind.out.txt
"""
import sys, math, bisect, collections, datetime as dt
from zoneinfo import ZoneInfo
sys.path.insert(0, '/home/claude/kalshi-capital')
import numpy as np
from engine import panel

DATA = '/home/claude/kalshi-capital/data'
ET = ZoneInfo('America/New_York')
H = 3600.0
W_SER, B_SER = 'KXWTI', 'KXBRENTD'


def utc(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%d %H:%MZ')


# ---------------------------------------------------------------- ladder centre
def pava_noninc(y):
    """Pool-adjacent-violators, equal weights, fitted values non-increasing in index."""
    blocks = []  # [sum, count]
    for v in y:
        blocks.append([v, 1])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] < blocks[-1][0] / blocks[-1][1]:
            s, c = blocks.pop()
            blocks[-1][0] += s
            blocks[-1][1] += c
    out = []
    for s, c in blocks:
        out += [s / c] * c
    return out


def centre(rungs):
    """rungs: [(strike, yb, ya)]. >=4 rungs with both sides quoted; PAVA; 0.5 crossing, linear, no extrapolation."""
    r = sorted((k, (b + a) / 2.0) for k, b, a in rungs if b is not None and a is not None)
    if len(r) < 4:
        return None
    ks = [k for k, _ in r]
    f = pava_noninc([m for _, m in r])
    for i in range(len(f) - 1):
        if f[i] >= 0.5 > f[i + 1]:
            return ks[i] + (f[i] - 0.5) / (f[i] - f[i + 1]) * (ks[i + 1] - ks[i])
    return None


# ---------------------------------------------------------------- regressions
def ols(x, y, intercept):
    x = np.asarray(x, float); y = np.asarray(y, float); n = len(x)
    if n < 4:
        return None
    if intercept:
        xc = x - x.mean(); sxx = (xc ** 2).sum()
        if sxx == 0: return None
        b = (xc * (y - y.mean())).sum() / sxx
        a = y.mean() - b * x.mean()
        e = y - a - b * x
        var = n / (n - 2) * (xc ** 2 * e ** 2).sum() / sxx ** 2
        r2 = 1 - (e ** 2).sum() / ((y - y.mean()) ** 2).sum()
        k = 2
    else:
        sxx = (x ** 2).sum()
        if sxx == 0: return None
        b = (x * y).sum() / sxx
        e = y - b * x
        var = n / (n - 1) * (x ** 2 * e ** 2).sum() / sxx ** 2
        r2 = 1 - (e ** 2).sum() / (y ** 2).sum()   # uncentred R2 for the no-intercept fit
    t = b / math.sqrt(var) if var > 0 else float('nan')
    return dict(b=b, t=t, r2=r2, n=n)


def report_reg(name, days, x, y):
    """days sorted by date. Prints origin and intercept fits, half-sample slopes."""
    print(f'  {name}: n days = {len(days)}')
    res = {}
    if len(days) < 4:
        print('    too few days'); return res
    order = np.argsort(days, kind='stable')
    days = [days[i] for i in order]; x = np.asarray(x)[order]; y = np.asarray(y)[order]
    print(f'    sanity: sd(x)={x.std(ddof=1):.5f} sd(y)={y.std(ddof=1):.5f} mean(y)={y.mean():+.5f} #x==0: {int((x == 0).sum())} first/last day {days[0]} {days[-1]}')
    med = days[len(days) // 2]
    h1 = np.array([d < med for d in days])
    for ic, lab in ((False, 'origin   '), (True, 'intercept')):
        f = ols(x, y, ic)
        f1 = ols(x[h1], y[h1], ic); f2 = ols(x[~h1], y[~h1], ic)
        s1 = np.sign(f1['b']) if f1 else 0; s2 = np.sign(f2['b']) if f2 else 0
        same = bool(s1 != 0 and s1 == s2)
        sig = abs(f['t']) >= 2.5 and same and f['n'] >= 40
        res[lab.strip()] = dict(fit=f, same=same, sig=sig)
        print(f'    {lab}: slope={f["b"]:+.4f} t(HC1)={f["t"]:+.2f} R2={f["r2"]:.4f}{"(uncentred)" if not ic else ""} n={f["n"]} | '
              f'half1(<{med}) slope={f1["b"]:+.4f} n={f1["n"]} ; half2 slope={f2["b"]:+.4f} n={f2["n"]} ; same sign={same} ; '
              f'SIGNAL(|t|>=2.5 & same sign & n>=40)={sig}')
    return res


# ---------------------------------------------------------------- source of frames
class Source:
    def __init__(self, frames, tol):
        self.tol = tol
        self.ts = []          # global frame times
        self.q = collections.defaultdict(dict)    # event -> ts -> [(strike, yb, ya, id)]
        for fr in frames:
            self.ts.append(fr['ts'])
            for m in fr['markets']:
                if m.get('series') in (W_SER, B_SER):
                    st = (m.get('strike') or {}).get('floor')
                    if st is None: continue
                    self.q[m['event']].setdefault(fr['ts'], []).append((st, m.get('yb'), m.get('ya'), m['id']))
        self.ts.sort()
        self._c = {}

    def last_le(self, t):
        i = bisect.bisect_right(self.ts, t)
        return self.ts[i - 1] if i else None

    def first_ge(self, t):
        i = bisect.bisect_left(self.ts, t)
        return self.ts[i] if i < len(self.ts) else None

    def lag_frame(self, t, lag):      # the frame "t - lag"
        target = t - lag
        if self.tol == 0:
            i = bisect.bisect_left(self.ts, target)
            return target if i < len(self.ts) and self.ts[i] == target else None
        f = self.last_le(target)
        return f if f is not None and target - f <= self.tol else None

    def c(self, ev, t):
        if t is None: return None
        k = (ev, t)
        if k not in self._c:
            r = self.q[ev].get(t)
            self._c[k] = centre([(a, b, c) for a, b, c, _ in r]) if r else None
        return self._c[k]

    def rungs(self, ev, t):
        return self.q[ev].get(t, [])


# ---------------------------------------------------------------- event table (static, clock)
def build_events(markets, res_of, prints_of, source_label):
    """markets: iterable of static dicts m with id; returns {event: info}."""
    ev = {}
    for m in markets:
        if m.get('series') not in (W_SER, B_SER): continue
        e = ev.setdefault(m['event'], dict(series=m['series'], closes=set(), exps=set(), rungs={}))
        e['closes'].add(m['close']); e['exps'].add(m.get('exp'))
        e['rungs'][m['id']] = (m['strike']['floor'], res_of(m['id']))
    for k, e in ev.items():
        e['id'] = k
        e['close'] = min(e['closes'])
        p = prints_of(k)
        e['P'] = p
        # clock: closes/exp must agree across rungs, close==exp, and the ET wall-clock in the id (..DDHH) must equal close in ET
        code = k.split('-')[1]
        why = None
        if len(e['closes']) != 1 or len(e['exps']) != 1: why = 'rungs disagree on close/exp'
        elif e['close'] != list(e['exps'])[0]: why = 'close != exp'
        else:
            t = dt.datetime.fromtimestamp(e['close'], ET)
            if len(code) != 9: why = 'event id has no hour code'
            elif not (t.day == int(code[5:7]) and t.hour == int(code[7:9])): why = 'id hour != close ET hour'
        e['clock_bad'] = why
        e['settle'] = e['close']
        e['date'] = dt.datetime.fromtimestamp(e['close'], dt.timezone.utc).strftime('%Y-%m-%d')
    return ev


def pair_days(ev, drops):
    byday = collections.defaultdict(lambda: {W_SER: [], B_SER: []})
    for e in ev.values(): byday[e['date']][e['series']].append(e)
    pairs = {}
    for d, s in sorted(byday.items()):
        w, b = s[W_SER], s[B_SER]
        if not w or not b:
            drops['no WTI+Brent pair on this UTC date'].append(d); continue
        if len(w) > 1 or len(b) > 1:
            drops['>1 event of a series on the UTC date (pair ambiguous)'].append(d); continue
        w, b = w[0], b[0]
        bad = w['clock_bad'] or b['clock_bad']
        if bad:
            drops['settle clock not established: ' + bad].append(d); continue
        if w['P'] is None or b['P'] is None:
            drops['no settlement print'].append(d); continue
        pairs[d] = (w, b)
    return pairs


# ---------------------------------------------------------------- the study
def run_study(src, pairs, drops, label, lags=(1, 2, 3), do_trade=True, resid=None):
    print(f'\n================ {label} ================')
    T1 = {lag: [] for lag in lags}   # rows (day, x, y)
    T2 = []
    dec1, dec2 = {}, {}
    for d, (w, b) in pairs.items():
        Ws, Bs = w['settle'], b['settle']
        # ---- T1
        t1 = src.last_le(Ws - 2 * H)
        if t1 is not None and (Ws - 2 * H) - t1 > src_tol_gap(src):
            drops['T1: decision frame stale (gap in frame grid)'].append(d); continue
        if t1 is None:
            drops['T1: no frame at/before W_settle-2h'].append(d)
        else:
            cW1, cB1 = src.c(w['id'], t1), src.c(b['id'], t1)
            if cW1 is None or cB1 is None:
                drops['T1: ladder centre invalid at t1 (W or B)'].append(d)
            else:
                y1 = math.log(w['P'] / cW1)
                got = 0
                for lag in lags:
                    f0 = src.lag_frame(t1, lag * H)
                    cW0, cB0 = src.c(w['id'], f0), src.c(b['id'], f0)
                    if cW0 is None or cB0 is None:
                        drops[f'T1 lag {lag}h: lagged frame/centre missing'].append(d); continue
                    x1 = math.log(cB1 / cB0) - math.log(cW1 / cW0)
                    T1[lag].append((d, x1, y1)); got += 1
                    if lag == 1: dec1[d] = dict(x=x1, ev=w, t=t1, c=cW1)
    # ---- T2
        t2 = src.first_ge(Ws + 1800)
        if t2 is None or t2 > Bs - 3600:
            drops['T2: no frame in [W_settle+30m, B_settle-60m] (WTI settles after/too near Brent)'].append(d); continue
        tl = src.last_le(Ws - H)
        cWl, cB2 = src.c(w['id'], tl), src.c(b['id'], t2)
        if cWl is None or cB2 is None:
            drops['T2: ladder centre invalid at t_last (W) or t2 (B)'].append(d); continue
        x2 = math.log(w['P'] / cWl); y2 = math.log(b['P'] / cB2)
        T2.append((d, x2, y2)); dec2[d] = dict(x=x2, ev=b, t=t2, c=cB2)
    out = {}
    for lag in lags:
        rows = sorted(T1[lag])
        print(f'\nT1 (Brent -> WTI), x1 on {lag}h lag{"  [PRIMARY]" if lag == 1 else "  [reporting grid]"}')
        out[('T1', lag)] = report_reg(f'T1 lag{lag}h', [r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows])
    rows = sorted(T2)
    print('\nT2 (WTI surprise -> Brent)  [PRIMARY]')
    out[('T2', 0)] = report_reg('T2', [r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows])
    if do_trade:
        for nm, rows, dec in (('T1', sorted(T1[1]), dec1), ('T2', sorted(T2), dec2)):
            sig = out[(nm, 1 if nm == 'T1' else 0)]['origin']['sig'] if out[(nm, 1 if nm == 'T1' else 0)] else False
            trade(nm, rows, dec, src, sig)
    return out


def src_tol_gap(src):
    return 3600.0 if src.tol == 0 else 1e9


def fee_cents_per_contract(p, C=100):
    dollars = math.ceil(round(0.07 * C * p * (1 - p) * 100, 9)) / 100.0   # ceil to the cent on the whole order
    return dollars * 100.0 / C


def trade(nm, rows, dec, src, sig):
    print(f'\nTRADE TEST on {nm} (primary spec: x on 1h lag for T1; x2 for T2). '
          f'Gate "primary test shows SIGNAL" = {sig}' + ('' if sig else '  -> pre-reg gate NOT met: everything below is EXPLORATORY and cannot support a seat'))
    xs = []   # (day, x) of preceding days
    bets = []
    for d, x, _ in rows:
        prev = [abs(v) for dd, v in xs]
        if len(prev) >= 15 and x != 0:
            thr = float(np.percentile(prev, 80))
            if abs(x) >= thr:
                info = dec[d]
                rs = [r for r in src.rungs(info['ev']['id'], info['t']) if r[1] is not None and r[2] is not None]
                if rs:
                    st, yb, ya, mid = min(rs, key=lambda r: (abs(r[0] - info['c']), r[0]))
                    res = info['ev']['rungs'][mid][1]
                    if res is not None:
                        if x > 0: p = ya; win = res
                        else: p = 1 - yb; win = 1 - res
                        gross = (win - p) * 100.0
                        fee = fee_cents_per_contract(p)
                        bets.append(dict(d=d, x=x, thr=thr, strike=st, side='YES' if x > 0 else 'NO', p=p, win=win, net=gross - fee, fee=fee))
        xs.append((d, x))
    if not bets:
        print('  no bets'); return
    net = np.array([b['net'] for b in bets]); n = len(net)
    def tt(a): return a.mean() / (a.std(ddof=1) / math.sqrt(len(a))) if len(a) > 2 and a.std(ddof=1) > 0 else float('nan')
    hit = np.mean([b['win'] == 1 for b in bets])
    med = sorted(b['d'] for b in bets)[n // 2]
    h1 = np.array([b['d'] < med for b in bets])
    print(f'  bets n={n} (one per day), hit rate={hit:.3f}, mean fee={np.mean([b["fee"] for b in bets]):.2f}c')
    print(f'  net cents/contract: mean={net.mean():+.2f} t={tt(net):+.2f} | with extra 1c slippage: mean={(net - 1).mean():+.2f} t={tt(net - 1):+.2f}')
    print(f'  halves (split at median bet day {med}) mean net after slippage: H1={(net[h1] - 1).mean() if h1.any() else float("nan"):+.2f} (n={h1.sum()}), H2={(net[~h1] - 1).mean() if (~h1).any() else float("nan"):+.2f} (n={(~h1).sum()})')
    ok = ((net - 1).mean() >= 2 and tt(net - 1) >= 2.5 and n >= 15 and (net[h1] - 1).mean() > 0 and (net[~h1] - 1).mean() > 0)
    print(f'  seat-worthy per pre-reg decision rule (mean net after slip >=2c, t>=2.5, n>=15, both halves positive): {ok}')
    for b in bets: print(f"    {b['d']} {b['side']} strike {b['strike']} p={b['p']:.2f} x={b['x']:+.4f} (thr {b['thr']:.4f}) win={int(b['win'])} net={b['net']:+.1f}c")


def print_drops(drops, total):
    print('\nDropped days (reason: count; days):')
    for k, v in sorted(drops.items()):
        u = sorted(set(v))
        print(f'  {k}: {len(u)}  {u if len(u) <= 25 else u[:25] + ["..."]}')


# ================================================================ main
def main():
    hm = panel.history_markets(DATA)
    outs = panel.outcomes(DATA)
    allprints = panel.prints(DATA)

    # ---------------- history sample
    hmarkets = [v['m'] for v in hm.values() if v['m'].get('series') in (W_SER, B_SER)]
    # the print of an event = its rungs' v; they must agree
    vs = collections.defaultdict(set)
    for v in hm.values():
        if v['m'].get('series') in (W_SER, B_SER) and v.get('v') is not None: vs[v['m']['event']].add(v['v'])
    def print_hist(e):
        s = vs.get(e)
        return next(iter(s)) if s and len(s) == 1 else None
    res_hist = lambda mid: (hm[mid]['res'] if mid in hm else None)
    ev_h = build_events(hmarkets, res_hist, print_hist, 'history')
    print('STATIC EVENT TABLE (history): events', len(ev_h), ' with conflicting prints:', sum(1 for s in vs.values() if len(s) > 1))
    clocks = collections.Counter()
    for e in ev_h.values():
        t = dt.datetime.fromtimestamp(e['close'], ET)
        clocks[(e['series'], utc(e['close'])[11:], f'{t:%H:%M %Z}', 'close==exp' if not e['clock_bad'] else e['clock_bad'])] += 1
    print('Settle clocks by (series, UTC time, ET wall clock, check): count')
    for k, v in sorted(clocks.items()): print('  ', k, v)
    lag = collections.defaultdict(list)
    for e in ev_h.values():
        mints = min(hm[i]['ts'] for i in e['rungs']); lag[e['series']].append((mints - e['close']) / 60)
    for s, l in lag.items(): print(f'  venue result-ts minus close, minutes ({s}): min {min(l):.0f} median {np.median(l):.0f} max {max(l):.0f}  (ts = when the venue filed the result, NOT the settle clock)')

    drops = collections.defaultdict(list)
    pairs_h = pair_days(ev_h, drops)
    print(f'\nHistory: UTC days with a unique, clock-verified, printed pair: {len(pairs_h)}')

    frames = list(panel.history_frames(DATA))
    src_h = Source(frames, tol=0)
    print('history frames:', len(frames), utc(frames[0]['ts']), '->', utc(frames[-1]['ts']))
    # days whose events have no candle frames at all
    for d in list(pairs_h):
        w, b = pairs_h[d]
        if not src_h.q.get(w['id']) or not src_h.q.get(b['id']):
            drops['no candle frames for W or B event'].append(d); del pairs_h[d]
    print(f'History pairs with candle frames: {len(pairs_h)}  ({min(pairs_h)} .. {max(pairs_h)})')
    wclk = collections.Counter((utc(w['settle'])[11:], utc(b['settle'])[11:]) for w, b in pairs_h.values())
    print('  (WTI settle UTC, Brent settle UTC) among usable pairs:', dict(wclk))
    out_h = run_study(src_h, pairs_h, drops, 'HISTORY (hourly candle closes; yb/ya = closing bid/ask; sizes unknown)')
    print_drops(drops, None)

    # ---------------- recorded sample (separately)
    print('\n\n######## RECORDED FRAMES (2026-12-19 on), reported separately ########')
    rf = list(panel.frames(DATA, start=dt.datetime(2026, 12, 19, tzinfo=dt.timezone.utc).timestamp()))
    rmk = {}
    for fr in rf:
        for m in fr['markets']:
            if m.get('series') in (W_SER, B_SER): rmk[m['id']] = m
    res_r = lambda mid: (outs[mid][0] if mid in outs else None)
    pr = lambda e: (allprints[e]['v'] if e in allprints else None)
    ev_r = build_events(rmk.values(), res_r, pr, 'recorded')
    for e in sorted(ev_r.values(), key=lambda e: e['close']):
        print(f"  {e['id']} close {utc(e['close'])} ET {dt.datetime.fromtimestamp(e['close'], ET):%H:%M} clock_bad={e['clock_bad']} P={e['P']} rungs={len(e['rungs'])}")
    drops_r = collections.defaultdict(list)
    pairs_r = pair_days(ev_r, drops_r)
    src_r = Source(rf, tol=1800)
    print(f'recorded frames: {len(rf)}; pairs: {sorted(pairs_r)}  (lag frame = last frame at/before t-lag, at most 30 min stale)')
    run_study(src_r, pairs_r, drops_r, 'RECORDED (descriptive only; a handful of days)', do_trade=False)
    print_drops(drops_r, None)


main()
