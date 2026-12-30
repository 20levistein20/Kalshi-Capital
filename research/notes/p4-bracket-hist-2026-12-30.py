"""P4 centre-bracket measurement on the AAA daily ladders (KXAAAGASD, KXDIESELD). Pre-registered in
research/notes/p4-bracket-hist-2026-12-30.prereg.txt (read it first; every definition below is that file's).
Read-only (data/ is never written), stdlib only, deterministic.
  python3 -I research/notes/p4-bracket-hist-2026-12-30.py > research/notes/p4-bracket-hist-2026-12-30.out.txt
Run from the repo root (it inserts '.' on sys.path to import engine.panel and engine.fees)."""
import bisect
import collections
import datetime
import math
import statistics
import sys
from statistics import NormalDist

sys.path.insert(0, '.')
from engine import panel                      # noqa: E402
from engine.fees import kalshi_fee            # noqa: E402

DATA = 'data'
SERIES = ('KXAAAGASD', 'KXDIESELD')
SHORT = {'KXAAAGASD': 'GAS', 'KXDIESELD': 'DSL'}
HS = (3, 6, 12, 18, 24)
STALE_S = 5400          # a frame older than 90 minutes at the horizon is stale
MAXSPREAD = 0.10        # R3
LO, HI = 0.02, 0.98     # R2 interior band
MINRUNG = 4
MINCL = 20
BAR_DEAD, BAR_LEAD = 2.0, 2.8
LOTS = 100
ASOF = 1798638900.0     # 2026-12-30 13:55:00Z: frames, results and prints are used only up to this instant, so the output does not change as data/ grows
N01 = NormalDist()


def utc_date(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).date()


def utc_str(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime('%Y-%m-%d %H:%MZ')


# ----------------------------------------------------------------------------- statistics
def crt(xs, cl):
    """mean, cluster-robust SE, t, N, G.  SE = sqrt(G/(G-1) * sum_g U_g^2)/N, U_g = sum of (x - mean) in cluster g."""
    n = len(xs)
    if n == 0:
        return None, None, None, 0, 0
    m = sum(xs) / n
    u = collections.defaultdict(float)
    for x, c in zip(xs, cl):
        u[c] += x - m
    g = len(u)
    if g < 2:
        return m, None, None, n, g
    se = math.sqrt(g / (g - 1.0) * sum(v * v for v in u.values())) / n
    t = m / se if se > 0 else None
    return m, se, t, n, g


def fee_leg(p):
    return kalshi_fee(p, LOTS) / LOTS


def cls(g, net, t):
    """The pre-registered kill rule for one cell."""
    if g == 0:
        return 'EMPTY'
    if g < MINCL or t is None:
        return 'UNPROVEN'
    if net <= 0 or t < BAR_DEAD:
        return 'DEAD'
    if t >= BAR_LEAD:
        return 'LEAD'
    return 'WEAK'


# ----------------------------------------------------------------------------- one frame -> centre bracket
def rungs_of(rows):
    """rows {strike: rec} -> list of valid two-sided rungs sorted by strike: (k, yb, ya, mid, rec)."""
    out = []
    for k in sorted(rows):
        r = rows[k]
        yb, ya = r['yb'], r['ya']
        if yb is None or ya is None:
            continue
        if not (0 < yb <= ya < 1):
            continue
        if ya - yb > MAXSPREAD + 1e-9:
            continue
        out.append((k, yb, ya, (yb + ya) / 2.0, r))
    return out


def centre_of(two):
    """first consecutive pair with mid(K1) > 0.5 >= mid(K2); returns (a, b, centre, n_pairs) or None."""
    pairs = [(a, b) for a, b in zip(two, two[1:]) if a[3] > 0.5 >= b[3]]
    if not pairs:
        return None
    a, b = pairs[0]
    c = a[0] + (a[3] - 0.5) / (a[3] - b[3]) * (b[0] - a[0])
    return a, b, c, len(pairs)


def frame_pick(ev, close, h):
    """last frame with ts <= close - 3600 h; (ts, rows) or (None, reason)."""
    tl = ev['ts']
    i = bisect.bisect_right(tl, close - 3600.0 * h) - 1
    if i < 0:
        return None, 'noframe'
    ts = tl[i]
    if close - 3600.0 * h - ts > STALE_S:
        return None, 'stale'
    return ts, ev['rows'][ts]


def analyse(ev, h, resmap):
    """One event at horizon h -> dict or ('drop', reason)."""
    close = ev['close']
    ts, rows = frame_pick(ev, close, h)
    if ts is None:
        return 'drop', rows
    two = rungs_of(rows)
    interior = [r for r in two if LO <= r[3] <= HI]
    if len(interior) < MINRUNG:
        return 'drop', 'fewrungs'
    cen = centre_of(two)
    if cen is None:
        return 'drop', 'nocross'
    a, b, c, npairs = cen
    r1, r2 = resmap.get(a[4]['id']), resmap.get(b[4]['id'])
    if r1 is None or r2 is None:
        return 'drop', 'nooutcome'
    k1, k2 = a[0], b[0]
    m1, m2 = a[3], b[3]
    imp = 1.0 - m1 + m2
    out = 1 if (r1 == 0 or r2 == 1) else 0
    no1 = 1.0 - a[1]          # NO ask on K1
    ya2 = b[2]                # YES ask on K2
    f1, f2 = fee_leg(no1), fee_leg(ya2)
    net = out - no1 - ya2 - f1 - f2
    ya1 = a[2]                # mirror: YES K1 at its ask, NO K2 at 1 - yb(K2)
    no2 = 1.0 - b[1]
    g1, g2 = fee_leg(ya1), fee_leg(no2)
    pay_in = 1 + (1 - out)
    net_in = pay_in - ya1 - no2 - g1 - g2
    gap = round(1000 * (k2 - k1))
    return dict(ts=ts, lead=(close - ts) / 3600.0, k1=k1, k2=k2, centre=c, m1=m1, m2=m2, imp=imp, out=out, no1=no1, ya2=ya2,
                f1=f1, f2=f2, net=net, net_in=net_in, ya1=ya1, no2=no2, gap=gap, cls='0.5c' if gap == 5 else 'wider',
                multi=npairs > 1, r1=r1, r2=r2, nint=len(interior),
                vol0=((a[4].get('volh') == 0) or (b[4].get('volh') == 0)) if 'volh' in a[4] else None,
                size=min(a[4].get('ybs') or 0.0, b[4].get('yas') or 0.0), id1=a[4]['id'], id2=b[4]['id'],
                yb1=a[1], ya1_=a[2], yb2=b[1], ya2_=b[2])


# ----------------------------------------------------------------------------- selftest
def selftest():
    ok = True

    def chk(name, cond, extra=''):
        nonlocal ok
        print('  selftest %-62s %s %s' % (name, 'ok' if cond else 'FAILED', extra))
        ok = ok and bool(cond)
    mu, sd = 1.0123, 0.0111
    ks = [round(0.980 + 0.005 * i, 3) for i in range(10)]
    rows = {}
    for k in ks:
        p = 1.0 - N01.cdf((k - mu) / sd)
        rows[k] = dict(id='S-%s' % k, yb=p, ya=p, ybs=5.0, yas=5.0)
    two = rungs_of(rows)
    cen = centre_of(two)
    a, b, c, npairs = cen
    chk('centre found, K1 < centre <= K2', a[0] < c <= b[0], '(K1 %.3f centre %.5f K2 %.3f)' % (a[0], c, b[0]))
    exact = N01.cdf((a[0] - mu) / sd) + 1.0 - N01.cdf((b[0] - mu) / sd)
    imp = 1.0 - a[3] + b[3]
    chk('implied P(outside) = Phi((K1-mu)/sd) + 1 - Phi((K2-mu)/sd)', abs(imp - exact) < 1e-12, '(%.6f vs %.6f)' % (imp, exact))
    chk('implied P(inside) + implied P(outside) = 1', abs((a[3] - b[3]) + imp - 1) < 1e-12)
    # exact expectation of OUT under the model equals the implied probability (fine quadrature over the print)
    n = 200000
    acc = 0.0
    for i in range(n):
        v = mu + sd * N01.inv_cdf((i + 0.5) / n)
        acc += 1 if (v <= a[0] or v > b[0]) else 0
    chk('E[OUT] under the generating normal = implied (quadrature)', abs(acc / n - imp) < 1e-4, '(%.5f vs %.5f)' % (acc / n, imp))
    for name, v in (('below K1', a[0] - 0.003), ('equal K1', a[0]), ('inside', (a[0] + b[0]) / 2), ('equal K2', b[0]), ('above K2', b[0] + 0.003)):
        r1 = 1.0 if v > a[0] else 0.0
        r2 = 1.0 if v > b[0] else 0.0
        out = 1 if (r1 == 0 or r2 == 1) else 0
        pay = (1 - r1) + r2                 # NO on K1 pays 1 - res(K1); YES on K2 pays res(K2)
        direct = 1 if (v <= a[0] or v > b[0]) else 0
        pay_in = r1 + (1 - r2)              # YES on K1 + NO on K2
        chk('print %-9s pair pays OUT (%d) and mirror pays 1 + inside' % (name, direct),
            pay == out == direct and pay_in == 1 + (1 - out))
    chk('fee of a 50c leg on 100 contracts = 1.75', abs(kalshi_fee(0.5, 100) - 1.75) < 1e-12)
    chk('fee per contract rounds up (p=0.30, 100 lots: 0.07*21 = 1.47 -> 1.47)', abs(kalshi_fee(0.30, 100) - 1.47) < 1e-12)
    xs = [0.3, -0.4, 0.9, 0.1, -0.2, 0.6]
    m, se, t, nn, g = crt(xs, list(range(6)))
    chk('cluster SE with one event per cluster = sd/sqrt(N)', abs(se - statistics.stdev(xs) / math.sqrt(6)) < 1e-12)
    m, se, t, nn, g = crt([1, 1, 3, 3], ['a', 'a', 'b', 'b'])
    chk('cluster SE of [1,1,3,3] in clusters a,a,b,b = 1.0', abs(se - 1.0) < 1e-12 and g == 2)
    return ok


# ----------------------------------------------------------------------------- loading
def load():
    hm = panel.history_markets(DATA)
    hist_ev = {m['m']['event'] for m in hm.values() if m['m'].get('series') in SERIES}
    outcomes = panel.outcomes(DATA)
    resmap = {k: v[0] for k, v in outcomes.items() if v[1] is not None and v[1] <= ASOF}
    prints = {k: v for k, v in panel.prints(DATA).items() if v.get('ts') is not None and v['ts'] <= ASOF}

    def add(store, f, tag):
        for m in f['markets']:
            if m.get('series') not in SERIES or not m.get('strike') or m['strike'].get('floor') is None:
                continue
            e = store.setdefault(m['event'], dict(series=m['series'], close=m['close'], rows={}))
            rec_ = dict(id=m['id'], yb=m.get('yb'), ya=m.get('ya'), ybs=m.get('ybs'), yas=m.get('yas'))
            if tag == 'h':
                rec_['volh'] = m.get('volh') or 0.0
            e['rows'].setdefault(f['ts'], {})[m['strike']['floor']] = rec_
    hist, rec = {}, {}
    for f in panel.history_frames(DATA):
        add(hist, f, 'h')
    for f in panel.frames(DATA, fine=True, end=ASOF):
        if f['ts'] <= ASOF:
            add(rec, f, 'r')
    for st in (hist, rec):
        for e in st.values():
            e['ts'] = sorted(e['rows'])
    hist = {e: v for e, v in hist.items() if e in hist_ev}
    rec = {e: v for e, v in rec.items() if e not in hist_ev}
    return hist, rec, resmap, prints


def event_ready(ev, resmap, prints, eid):
    """recorded-sample rule: every rung seen has a result, and the event has a print."""
    ids = {r['id'] for rows in ev['rows'].values() for r in rows.values()}
    return all(i in resmap for i in ids) and eid in prints


# ----------------------------------------------------------------------------- tables
def run_cells(name, st, resmap, subset=None):
    """returns {(series, h): [results]} and prints the counting table."""
    res = {}
    print('\n== counting, %s (events per series, usable at each horizon, drops by reason) ==' % name)
    for s in SERIES:
        evs = sorted(e for e, v in st.items() if v['series'] == s and (subset is None or e in subset))
        for h in HS:
            rows, drops = [], collections.Counter()
            for e in evs:
                r = analyse(st[e], h, resmap)
                if isinstance(r, tuple):
                    drops[r[1]] += 1
                else:
                    r['event'] = e
                    r['date'] = utc_date(st[e]['close'])
                    r['close'] = st[e]['close']
                    rows.append(r)
            res[(s, h)] = rows
            ld = sorted(r['lead'] for r in rows)
            print('%s H=%2dh: events %3d usable %3d lead(h) %s | drops %s | >1 crossing pair %d | legs in a zero-volume hour (hist only) %s' % (
                SHORT[s], h, len(evs), len(rows), ('min %.2f med %.2f max %.2f' % (ld[0], statistics.median(ld), ld[-1])) if ld else 'n/a', ' '.join('%s %d' % (k, drops[k]) for k in ('noframe', 'stale', 'fewrungs', 'nocross', 'nooutcome')),
                sum(1 for r in rows if r['multi']), sum(1 for r in rows if r['vol0']) if rows and rows[0]['vol0'] is not None else 'n/a'))
    return res


def fmt(x, w=6, d=3):
    return ('%*.*f' % (w, d, x)) if x is not None else '%*s' % (w, 'n/a')


def table(name, res, sample_note):
    print('\n== MAIN TABLE, %s. %s ==' % (name, sample_note))
    print('probabilities are P(print outside (K1,K2]); d = realised - implied; net = executable per pair at the asks net of taker fee, cents (100-lot fills);')
    print('mirror = the "inside" pair YES@K1 + NO@K2 at the asks; t = cluster-robust (clusters = UTC close dates); class = pre-registered kill rule (Bonferroni bar t >= %.1f over 10 cells)' % BAR_LEAD)
    print('series   H   n  clus | implied realised     d   t(d) | net c/pair    t(net) | mirror net c  t(mirror) | class')
    classes = {}
    for s in SERIES + ('BOTH',):
        for h in HS:
            rows = res[(s, h)] if s != 'BOTH' else res[(SERIES[0], h)] + res[(SERIES[1], h)]
            cl = [r['date'] for r in rows]
            if not rows:
                print('%-6s %3d   0     0 |      -        -      -      - |        -         - |         -          - | EMPTY' % (s[:6] if s == 'BOTH' else SHORT[s], h))
                if s != 'BOTH':
                    classes[(s, h)] = 'EMPTY'
                continue
            imp = sum(r['imp'] for r in rows) / len(rows)
            real = sum(r['out'] for r in rows) / len(rows)
            md, sed, td, n, g = crt([r['out'] - r['imp'] for r in rows], cl)
            mn, sen, tn, _, _ = crt([100 * r['net'] for r in rows], cl)
            mi, sei, ti, _, _ = crt([100 * r['net_in'] for r in rows], cl)
            c = cls(g, mn, tn) if s != 'BOTH' else cls(g, mn, tn) + '*'
            if s != 'BOTH':
                classes[(s, h)] = c
            print('%-6s %3d %3d %5d | %7.3f %8.3f %6.3f %6s | %9.2f %9s | %10.2f %10s | %s' % (
                'BOTH' if s == 'BOTH' else SHORT[s], h, n, g, imp, real, md, fmt(td, 6, 2), mn, fmt(tn, 9, 2),
                mi, fmt(ti, 10, 2), c))
    print('(* BOTH rows are descriptive and do not enter the kill rule; the 10 cells are the GAS and DSL rows.)')
    return classes


def inside_table(name, res):
    print('\n== INSIDE-THE-CENTRE-BRACKET RATE by horizon and gap class, %s (implied = mid(K1) - mid(K2), realised = 1 - OUT; descriptive) ==' % name)
    print('series   H class    n  clus | implied-in realised-in | net c/pair (outside pair)  t')
    for s in SERIES + ('BOTH',):
        for h in HS:
            rows = res[(s, h)] if s != 'BOTH' else res[(SERIES[0], h)] + res[(SERIES[1], h)]
            for cname in ('all', '0.5c', 'wider'):
                rr = [r for r in rows if cname == 'all' or r['cls'] == cname]
                if not rr:
                    if cname == 'all':
                        print('%-6s %3d %-5s    0     0 |          -           - |  -' % ('BOTH' if s == 'BOTH' else SHORT[s], h, cname))
                    continue
                cl = [r['date'] for r in rr]
                mn, sen, tn, n, g = crt([100 * r['net'] for r in rr], cl)
                print('%-6s %3d %-5s %4d %5d | %10.3f %11.3f | %12.2f %s' % (
                    'BOTH' if s == 'BOTH' else SHORT[s], h, cname, n, g, sum(r['m1'] - r['m2'] for r in rr) / n,
                    sum(1 - r['out'] for r in rr) / n, mn, fmt(tn, 8, 2)))


def sample_lines(name, st, res, resmap, prints, h=6):
    s = 'KXAAAGASD'
    rows = sorted(res[(s, h)], key=lambda r: r['close'])
    print('\n== THREE WORKED EVENTS, %s: KXAAAGASD at H = %d h (first, middle, last usable event in time order) ==' % (name, h))
    if not rows:
        print('none')
        return
    pick = [rows[0], rows[len(rows) // 2], rows[-1]]
    for r in pick:
        pv = prints.get(r['event'], {}).get('v')
        print('%s close %s frame %s (lead %.2fh, %d interior rungs)' % (r['event'], utc_str(r['close']), utc_str(r['ts']), r['lead'], r['nint']))
        print('   K1 %.3f yb %.2f ya %.2f mid %.3f | K2 %.3f yb %.2f ya %.2f mid %.3f | centre %.5f gap %dc/1000 %s' % (
            r['k1'], r['yb1'], r['ya1_'], r['m1'], r['k2'], r['yb2'], r['ya2_'], r['m2'], r['centre'], r['gap'], r['cls']))
        print('   implied P(outside) = 1 - %.3f + %.3f = %.4f' % (r['m1'], r['m2'], r['imp']))
        print('   print v = %s ; res(K1) = %s, res(K2) = %s -> OUT = %d (print <= K1 or print > K2) ; d = %d - %.4f = %+.4f' % (
            pv, r['r1'], r['r2'], r['out'], r['out'], r['imp'], r['out'] - r['imp']))
        print('   outside pair: NO@K1 ask = 1 - %.2f = %.2f + YES@K2 ask %.2f = cost %.2f ; fees %.4f + %.4f ; payoff %d ; net %+.4f = %+.2f c per pair' % (
            r['yb1'], r['no1'], r['ya2'], r['no1'] + r['ya2'], r['f1'], r['f2'], r['out'], r['net'], 100 * r['net']))


def crosscheck(name, st, resmap, prints, evs):
    dis = tie = chk = 0
    bad = []
    for e in sorted(evs):
        v = (prints.get(e) or {}).get('v')
        if v is None:
            continue
        for rows in st[e]['rows'].values():
            for k, r in rows.items():
                if r['id'] not in resmap:
                    continue
        seen = {}
        for rows in st[e]['rows'].values():
            for k, r in rows.items():
                seen[r['id']] = k
        for i, k in seen.items():
            if i not in resmap:
                continue
            chk += 1
            if k == v:
                tie += 1
            if (1.0 if v > k else 0.0) != resmap[i]:
                dis += 1
                bad.append((e, k, v, resmap[i]))
    print('cross-check %s: rung results vs (print > strike): %d rungs checked, %d disagreements, %d with print == strike; %s' % (
        name, chk, dis, tie, bad[:5]))


# ----------------------------------------------------------------------------- Q3
def last_frame(ev):
    close = ev['close']
    i = bisect.bisect_right(ev['ts'], close) - 1
    if i < 0:
        return None, None
    return ev['ts'][i], ev['rows'][ev['ts'][i]]


def q3(name, st, prints, evs, verbose):
    print('\n-- Q3 on %s --' % name)
    tot = 0
    single = 0
    amb = 0
    nocross = 0
    noprint = 0
    leads = []
    miss = []
    miss2 = []
    lines = []
    perser = collections.defaultdict(lambda: [0, 0])
    for e in sorted(evs):
        ev = st[e]
        ts, rows = last_frame(ev)
        if ts is None:
            continue
        v = (prints.get(e) or {}).get('v')
        if v is None:
            noprint += 1
            continue
        tot += 1
        perser[ev['series']][0] += 1
        two = rungs_of(rows)
        twoids = {r[4]['id'] for r in two}
        mid_in = [r for r in two if 0.10 < r[3] < 0.90]
        ambig = any(r['id'] not in twoids and any(x is not None and 0.10 < x < 0.90 for x in (r['yb'], r['ya'])) for r in rows.values())
        leads.append((ev['close'] - ts) / 3600.0)
        if len(mid_in) != 1:
            if verbose:
                lines.append('%s %-9s last frame %s lead %.3fh: %d rungs with mid in (0.10,0.90) -> not single%s' % (
                    e[2:], SHORT[ev['series']], utc_str(ts), (ev['close'] - ts) / 3600.0, len(mid_in), ' [ambiguous one-sided rung]' if ambig else ''))
            continue
        single += 1
        perser[ev['series']][1] += 1
        amb += 1 if ambig else 0
        ks_, ms_ = mid_in[0][0], mid_in[0][3]
        k1v, k2v = (ks_, round(ks_ + 0.005, 3)) if ms_ > 0.5 else (round(ks_ - 0.005, 3), ks_)
        if k1v in rows and k2v in rows:
            miss2.append((100 * (v - (k1v + k2v) / 2.0), (v - (k1v + k2v) / 2.0) / (k2v - k1v), 100 * (v - (k1v + k2v) / 2.0), k1v < v <= k2v, k2v - k1v, max(ms_, 1.0 - ms_)))
        cen = centre_of(two)
        if cen is None:
            nocross += 1
            if verbose:
                lines.append('%s %-9s SINGLE lead %.3fh, no two-sided crossing pair; interior rung %.3f mid %.3f (quotes yb %s ya %s); print %.4f ; post-hoc bracket (%.3f, %.3f] miss %+.3fc = %+.2f of width' % (
                    e[2:], SHORT[ev['series']], (ev['close'] - ts) / 3600.0, ks_, ms_, mid_in[0][1], mid_in[0][2], v, k1v, k2v,
                    100 * (v - (k1v + k2v) / 2.0), (v - (k1v + k2v) / 2.0) / (k2v - k1v)))
            continue
        a, b, c, npairs = cen
        w = b[0] - a[0]
        mid = (a[0] + b[0]) / 2.0
        d = v - mid
        miss.append((100 * d, d / w, 100 * (v - c), a[0] < v <= b[0], w))
        if verbose:
            lines.append('%s %-9s SINGLE lead %.3fh rung mids [%s] bracket (%.3f, %.3f] width %.1fc print %.4f miss %+.3fc = %+.2f of width; inside %s%s' % (
                e[2:], SHORT[ev['series']], (ev['close'] - ts) / 3600.0, ' '.join('%.3f@%.3f' % (r[3], r[0]) for r in mid_in), a[0], b[0], 100 * w, v,
                100 * d, d / w, 'yes' if a[0] < v <= b[0] else 'no', ' [ambiguous]' if ambig else ''))
    for ln in lines:
        print('  ' + ln)
    print('  events with a print and a last frame (ts <= close): %d (%s); no print: %d' % (
        tot, ', '.join('%s %d' % (SHORT[k], perser[k][0]) for k in SERIES), noprint))
    ls = sorted(leads)
    if ls:
        print('  lead of the last frame (hours): min %.3f median %.3f max %.3f' % (ls[0], statistics.median(ls), ls[-1]))
    print('  SINGLE-BRACKET books: %d of %d (%.1f%%) (%s); of those ambiguous (a one-sided or wide quote inside 0.10..0.90 exists): %d; single with no crossing pair: %d' % (
        single, tot, 100.0 * single / tot if tot else 0, ', '.join('%s %d of %d' % (SHORT[k], perser[k][1], perser[k][0]) for k in SERIES), amb, nocross))
    n = len(miss)
    landing('PRE-REGISTERED bracket = the consecutive two-sided centre pair (K1,K2)', miss, 'events with a crossing pair')
    landing('POST-HOC variant (NOT pre-registered; one extra look): bracket = the listed 0.5c interval on the side of the single interior rung where the mass is (mid > 0.5: (K*, K*+0.005]; else (K*-0.005, K*])', miss2, 'single-bracket events whose neighbour rung is listed')
    return single, tot, n


def landing(label, miss, what):
    print('  landing, %s' % label)
    n = len(miss)
    if n:
        ab = [abs(x[1]) for x in miss]
        print('  n = %d %s:' % (n, what))
        print('    signed miss from the bracket centre (print - (K1+K2)/2): mean %+.3f c, median %+.3f c ; |miss|: mean %.3f c, median %.3f c' % (
            statistics.mean(x[0] for x in miss), statistics.median(x[0] for x in miss), statistics.mean(abs(x[0]) for x in miss), statistics.median(abs(x[0]) for x in miss)))
        print('    as a fraction of the bracket width: signed mean %+.3f median %+.3f ; |.|: mean %.3f median %.3f' % (
            statistics.mean(x[1] for x in miss), statistics.median(x[1] for x in miss), statistics.mean(ab), statistics.median(ab)))
        print('    |miss|/width <= 0.5 (print inside the bracket): %d ; 0.5 < . <= 1.5: %d ; > 1.5: %d ; print in (K1, K2]: %d of %d' % (
            sum(1 for a_ in ab if a_ <= 0.5), sum(1 for a_ in ab if 0.5 < a_ <= 1.5), sum(1 for a_ in ab if a_ > 1.5), sum(1 for x in miss if x[3]), n))
        if len(miss[0]) > 5:
            print('    P(print in that interval) implied by the single rung, UPPER bound max(mid, 1 - mid) (neighbour mids taken as 1 and 0): mean %.3f ; realised %.3f (%d of %d)' % (
                statistics.mean(x[5] for x in miss), sum(1 for x in miss if x[3]) / n, sum(1 for x in miss if x[3]), n))
        print('    signed miss from the INTERPOLATED centre: mean %+.3f c, median %+.3f c ; bracket widths seen (c): %s' % (
            statistics.mean(x[2] for x in miss), statistics.median(x[2] for x in miss), sorted({round(100 * x[4], 2) for x in miss})))
    else:
        print('  n = 0')


def main():
    print('P4 centre-bracket measurement, KXAAAGASD and KXDIESELD dailies. Pre-registration: research/notes/p4-bracket-hist-2026-12-30.prereg.txt')
    print('SELFTEST')
    if not selftest():
        print('SELFTEST FAILED: no result printed')
        sys.exit(1)
    hist, rec, resmap, prints = load()
    hist_all = sorted(hist)
    print('\nSAMPLES. HISTORY = Kalshi\'s hourly candle frames (closing best bid/ask of each hour, one quote an hour, sizes 0 = depth unknown, no trades between).')
    print('RECORDED = the engine\'s own frames (30-minute full frames and two-minute near-close frames, top of book with displayed size). They are different quote types and are never pooled.')
    for s in SERIES:
        h_ = [e for e in hist_all if hist[e]['series'] == s]
        d_ = sorted(utc_date(hist[e]['close']) for e in h_)
        print('history %-9s events %d, close dates %s .. %s (%d distinct)' % (s, len(h_), d_[0], d_[-1], len(set(d_))))
    rec_ready = {e for e, v in rec.items() if event_ready(v, resmap, prints, e)}
    for s in SERIES:
        a = sorted(e for e, v in rec.items() if v['series'] == s)
        b = sorted(e for e in a if e in rec_ready)
        print('recorded %-9s events seen %d, with every rung resolved and a print %d: %s' % (s, len(a), len(b), ' '.join(e[-5:] for e in b)))
    print('recorded events not yet resolved (excluded, no outcome): %s' % ' '.join(sorted(e[2:] for e in rec if e not in rec_ready)))
    crosscheck('history', hist, resmap, prints, hist_all)
    crosscheck('recorded', rec, resmap, prints, sorted(rec_ready))

    rh = run_cells('HISTORY sample (hourly closing quotes)', hist, resmap)
    cls_h = table('HISTORY sample', rh, 'Hourly CLOSING quotes, depth unknown, ask may be stale. THIS SAMPLE DECIDES THE KILL RULE.')
    inside_table('HISTORY sample', rh)
    sample_lines('HISTORY sample', hist, rh, resmap, prints)

    rr = run_cells('RECORDED sample (engine frames since 2026-12-19)', rec, resmap, subset=rec_ready)
    table('RECORDED sample', rr, 'Engine frames (30-min and two-minute near-close), about 10 close dates (12-20 .. 12-29): below 20 clusters, UNPROVEN by rule, descriptive only.')
    inside_table('RECORDED sample', rr)
    print('\nRECORDED sample: min displayed size on the two ask legs (NO@K1 ask = YES bid size at K1; YES@K2 ask size), contracts, by horizon')
    for h in HS:
        sz = [r['size'] for s in SERIES for r in rr[(s, h)]]
        if sz:
            print('  H=%2dh: n %d min %.1f median %.1f max %.1f ; events with < 100 contracts on one leg: %d' % (h, len(sz), min(sz), statistics.median(sz), max(sz), sum(1 for x in sz if x < 100)))
    sample_lines('RECORDED sample', rec, rr, resmap, prints, 12)

    print('\n== Q3 (desk trader): single-bracket book at the last frame before the close ==')
    ev_rec = sorted(e for e in rec_ready if int(e[-2:]) >= 27 and e[-5:-2] == 'DEC')
    s_rec, t_rec, n_rec = q3('RECORDED D events from 2026-12-27 on (two-minute near-close frames; last frame with ts <= close)', rec, prints, ev_rec, True)
    ev_hist = [e for e in hist_all if (prints.get(e) or {}).get('v') is not None]
    s_h, t_h, n_h = q3('HISTORY events (the last HOURLY frame with ts <= close, a closing quote of an hour; lead about 1 h, not the same instant as a two-minute last frame)', hist, prints, ev_hist, False)
    for s in SERIES:
        q3('HISTORY %s only' % s, hist, prints, [e for e in ev_hist if hist[e]['series'] == s], False)
    if s_rec < 8:
        print('\nANSWER: recorded sample has %d single-bracket events of %d events (%d with a crossing pair): kill-only, n too small. The history sample above (n = %d single-bracket events of %d) is the larger read.' % (s_rec, t_rec, n_rec, s_h, t_h))
    else:
        print('\nANSWER: recorded sample has %d single-bracket events (n >= 8); history read for comparison above.' % s_rec)

    print('\n== VERDICT against the pre-registered kill rule (history sample, 10 cells: GAS and DSL x H = 3, 6, 12, 18, 24) ==')
    for s in SERIES:
        print('%s: %s' % (SHORT[s], ' '.join('H%d=%s' % (h, cls_h[(s, h)]) for h in HS)))
    live = [c for c in cls_h.values() if c not in ('EMPTY',)]
    if any(c == 'LEAD' for c in cls_h.values()):
        v = 'LEAD in at least one cell: replay on recorded two-minute frames before any seat (python3 scripts/backtest.py <file> --mode fine); not a seat'
    elif live and all(c == 'DEAD' for c in live):
        v = 'MEASURED NULL: every cell with >= %d clusters is DEAD; the empty cells cannot prove anything' % MINCL
    else:
        v = 'unproven, not a lead: no cell clears t >= %.1f with net > 0 (cells: %s)' % (BAR_LEAD, ' '.join(sorted(set(live))))
    print('VERDICT: ' + v)


if __name__ == '__main__':
    main()
