"""CROSSTENOR-629 measurement: the Dec-31 weekly (W) vs month-end (MON) ladders of ONE underlying on ONE 17:00 ET print.

Run (read-only, no network, deterministic):   python3 -I research/notes/code/crosstenor629_w_vs_mon_twin.py
Reads only data/ through engine.panel.frames (full 30-minute frames; the near-close frames start 3 h before the 12-31 22:00Z close, so
none exist yet).  Nothing under data/ is written.  No Kalshi account tool, no network.

PRE-DECLARED BEFORE ANY NUMBER WAS PRINTED (nothing tuned afterwards; every test below is run once and printed whole):
 UNIT   one underlying on the one close (12-31 22:00Z) = ONE bet.  Five underlyings (Brent, copper, gold, natural gas, silver) on ONE close day
        are five correlated observations of one day.  Frames of one close are not independent.  Nothing has settled: no P&L is scored here.
 FEES   taker leg = kalshi_fee(px, C) (ceil to the cent per ORDER of C contracts, engine/fees.py), C = min(100, displayed sizes of the legs).
        Maker leg: fee 0 (every one of these markets carries fee ["k", 1.0, 0]: maker flag 0).
 M1     HARD LOCK.  For a W rung a and a MON rung b (gold: also the year-end DIRY rung c) with strike(lo) <= strike(hi) and ONE leg from each ladder:
        buy YES(lo) at its ask + buy NO(hi) at 1 - yes_bid(hi).  Both ladders are one random variable (same sentence, same print, checked below), so the
        pair pays >= $1.  net = 1 - ya(lo) - (1 - yb(hi)) - fee(leg1)/C - fee(leg2)/C.   Pass bar: any frame with net > 0.
 M2     SOFT TAKER.  Reference = the OTHER ladder's mid at the same strike (exact shared strike), or linearly interpolated between its two nearest
        two-sided rungs (spread <= 4c each, bracketing the strike; flagged INTERP, biased by CDF curvature, never counted as a pass).  Taker YES edge =
        mid_ref - ya - fee/C; taker NO edge = yb - mid_ref - fee/C(on the NO price 1-yb).  Pass bar: exact-strike edge > +1.0c on >= 3 frames in a row
        for one (underlying, strike) with displayed size >= 20 at the quote taken.
 M3     MAKER-HEDGE LOCK (the structural idea: the maker fee is 0, the wide book is MON).  Post-only bid one tick inside MON's best bid (YES) or best ask
        (as a NO bid), and when it is hit hedge at once on the W twin at the SAME strike with a taker order: net = yb_W - (yb_MON + 0.01) - fee(NO on W)/C
        (YES-side post) or ya_MON - 0.01 - ya_W - fee(YES on W)/C (NO-side post).  Also the 'join' variant (post at the MON best bid, no improvement).
        Only exact shared strikes (natgas, silver, Brent, copper).  Pass bar: net > +0.5c on >= 3 frames in a row for one (underlying, strike) AND the
        MON volume at that strike in those frames >= 100 contracts a day.  Capacity upper bound: volume between frames at strikes where the PREVIOUS
        frame's net > 0, all assumed to hit my side.
 FREEZE frames with ts > 2026-12-30T00:05:00Z are ignored.
"""
import collections
import datetime
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, ROOT)
from engine import panel  # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

DATA = os.path.join(ROOT, 'data')
UTC = datetime.timezone.utc
FREEZE = datetime.datetime(2026, 12, 30, 0, 5, tzinfo=UTC).timestamp()
T0 = datetime.datetime(2026, 12, 25, 22, 0, tzinfo=UTC).timestamp()
U = {'BRENT': 'KXBRENT', 'COPPER': 'KXCOPPER', 'GOLD': 'KXGOLD', 'NATGAS': 'KXNATGAS', 'SILVER': 'KXSILVER'}


def hhmm(ts):
    return datetime.datetime.fromtimestamp(ts, UTC).strftime('%m-%d %H:%MZ')


def fee_ct(px, C):
    return kalshi_fee(px, C) / C if C > 0 else 0.0


def ladders(fr):
    """{(underlying, tenor): [rung]} for the 12-31 22:00Z W and MON events and gold's DIRY."""
    out = collections.defaultdict(list)
    for m in fr['markets']:
        s, e = m['series'], m['event']
        for u, root in U.items():
            if s == root + 'W' and e.endswith('26DEC3117'):
                t = 'W'
            elif s == root + 'MON' and e.endswith('26DEC3117'):
                t = 'MON'
            elif s == root + 'DIRY' and e.endswith('26DEC31H1700'):
                t = 'DIRY'
            else:
                continue
            st = m.get('strike') or {}
            if st.get('type') != 'greater' or st.get('floor') is None:
                continue
            out[(u, t)].append({'K': st['floor'], 'yb': m.get('yb'), 'ya': m.get('ya'), 'ybs': m.get('ybs') or 0.0,
                                'yas': m.get('yas') or 0.0, 'vol': m.get('vol') or 0.0, 'last': m.get('last'), 'id': m['id']})
    for v in out.values():
        v.sort(key=lambda r: r['K'])
    return out


def two(r):
    return r['yb'] is not None and r['ya'] is not None and r['yb'] > 0 and r['ya'] < 1


def mid(r):
    return (r['yb'] + r['ya']) / 2.0


def ref_mid(R, K):
    """mid of ladder R at strike K: ('exact', mid, rung) or ('interp', mid, None) or None."""
    ex = [r for r in R if abs(r['K'] - K) < 1e-9 and two(r)]
    if ex:
        return 'exact', mid(ex[0]), ex[0]
    lo = [r for r in R if r['K'] < K and two(r) and r['ya'] - r['yb'] <= 0.04]
    hi = [r for r in R if r['K'] > K and two(r) and r['ya'] - r['yb'] <= 0.04]
    if lo and hi:
        a, b = lo[-1], hi[0]
        w = (K - a['K']) / (b['K'] - a['K'])
        return 'interp', mid(a) + w * (mid(b) - mid(a)), None
    return None


def main():
    global FREEZE, T0
    fine = False
    if len(sys.argv) > 1 and sys.argv[1] == 'final':
        # the dated re-run (CROSSTENOR-629 kill condition K1): final three hours of 2026-12-31 on the two-minute near-close frames
        FREEZE = datetime.datetime(2027, 1, 1, 0, 0, tzinfo=UTC).timestamp()
        T0 = datetime.datetime(2026, 12, 31, 19, 0, tzinfo=UTC).timestamp()
        fine = True
    frames = [fr for fr in panel.frames(DATA, start=T0, end=FREEZE, fine=fine)]
    print('CROSSTENOR-629  W vs MON (and gold DIRY) on the Dec-31 17:00 ET close.   frames: %d  %s -> %s' % (
        len(frames), hhmm(frames[0]['ts']), hhmm(frames[-1]['ts'])))
    # ---- rule sentences (identity check)
    try:
        rules = json.load(open(os.path.join(DATA, 'meta', 'rules.json')))
    except Exception:
        rules = {}
    print('\n== RULES (data/meta/rules.json, the first rung of each ladder)')
    last = frames[-1]
    L = ladders(last)
    for u in U:
        for t in ('W', 'MON', 'DIRY'):
            rs = L.get((u, t))
            if not rs:
                continue
            txt = rules.get(rs[0]['id']) or rules.get(rs[0]['id'].replace('K:', '')) or '?'
            txt = txt if isinstance(txt, str) else json.dumps(txt)
            # normalise the strike out of the sentence
            print('  %-7s %-5s %d rungs  %s' % (u, t, len(rs), txt[:150]))

    # ---- accumulate
    first_both = {}
    nfr = collections.Counter()
    m1_best = {}          # (u, pair) -> (net, ts, desc)
    m1_pos = collections.Counter()
    m1_gross_pos = collections.Counter()
    m1_n = collections.Counter()
    m2_rows = collections.defaultdict(list)    # (u, target, strike, kind) -> [(ts, edgeY, edgeN, sizeY, sizeN)]
    m3_rows = collections.defaultdict(list)    # (u, strike, variant) -> [(ts, net, hedge size)]
    spreads = collections.defaultdict(list)
    prev = None
    midseries = collections.defaultdict(list)   # (u, strike) -> [(ts, midW, midMON)]
    cap_ub = collections.defaultdict(float)    # (u, variant) -> contracts x net upper bound
    cap_vol = collections.defaultdict(float)
    mk = collections.defaultdict(lambda: [0.0, 0.0])
    gaps = collections.defaultdict(list)       # (u) -> signed mid gaps (MON - W) cents at exact strikes
    for fr in frames:
        ts = fr['ts']
        L = ladders(fr)
        cur_m3 = {}
        for u in U:
            W, M, D = L.get((u, 'W'), []), L.get((u, 'MON'), []), L.get((u, 'DIRY'), [])
            if not W or not M:
                continue
            first_both.setdefault(u, ts)
            nfr[u] += 1
            for t, R in (('W', W), ('MON', M), ('DIRY', D)):
                for r in R:
                    if two(r):
                        spreads[(u, t)].append(r['ya'] - r['yb'])
            books = {'W': W, 'MON': M}
            if D:
                books['DIRY'] = D
            # ---- M1
            names = sorted(books)
            for i in range(len(names)):
                for j in range(i + 1, len(names)):
                    A, B = names[i], names[j]
                    best = None
                    for a in books[A]:
                        for b in books[B]:
                            for lo, hi, nlo, nhi in ((a, b, A, B), (b, a, B, A)):
                                if lo['K'] > hi['K'] + 1e-12:
                                    continue
                                if lo['ya'] is None or hi['yb'] is None or lo['ya'] >= 1 or hi['yb'] <= 0:
                                    continue
                                C = int(min(100, lo['yas'], hi['ybs']))
                                if C < 1:
                                    continue
                                gross = hi['yb'] - lo['ya']
                                net = gross - fee_ct(lo['ya'], C) - fee_ct(1 - hi['yb'], C)
                                if best is None or net > best[0]:
                                    best = (net, gross, '%s YES %.4g @%.2f + %s NO %.4g (bid %.2f) C=%d' % (
                                        nlo, lo['K'], lo['ya'], nhi, hi['K'], hi['yb'], C))
                    if best:
                        key = (u, A + '/' + B)
                        m1_n[key] += 1
                        if best[0] > 0:
                            m1_pos[key] += 1
                        if best[1] > 0:
                            m1_gross_pos[key] += 1
                        if key not in m1_best or best[0] > m1_best[key][0]:
                            m1_best[key] = (best[0], ts, best[2], best[1])
            # ---- M2 (W vs MON, both directions); gold also DIRY as a target against W
            for tname, T, Rn, R in (('MON', M, 'W', W), ('W', W, 'MON', M)) + ((('DIRY', D, 'W', W),) if D else ()):
                for r in T:
                    if not two(r):
                        continue
                    rm = ref_mid(R, r['K'])
                    if rm is None:
                        continue
                    kind, mref, rr = rm
                    C = int(max(1, min(100, r['yas'] or 1)))
                    eY = mref - r['ya'] - fee_ct(r['ya'], C)
                    CN = int(max(1, min(100, r['ybs'] or 1)))
                    eN = r['yb'] - mref - fee_ct(1 - r['yb'], CN)
                    m2_rows[(u, tname, r['K'], kind)].append((ts, eY, eN, r['yas'], r['ybs']))
                    if kind == 'exact' and tname in ('MON', 'W'):
                        gaps[(u, tname)].append(mid(r) - mref)
            # ---- M3 (exact shared strikes only)
            Wd = {round(r['K'], 6): r for r in W if two(r)}
            for r in M:
                if two(r) and round(r['K'], 6) in Wd:
                    midseries[(u, round(r['K'], 6))].append((ts, mid(Wd[round(r['K'], 6)]), mid(r)))
            for r in M:
                k = round(r['K'], 6)
                if k not in Wd or not two(r):
                    continue
                w = Wd[k]
                # YES-side post on MON, hedge NO on W (hit W's yes bid)
                for variant, bpx in (('improve', r['yb'] + 0.01), ('join', r['yb'])):
                    if variant == 'improve' and not (bpx < r['ya'] - 1e-9):
                        continue
                    C = int(max(1, min(100, w['ybs'] or 1)))
                    net = w['yb'] - bpx - fee_ct(1 - w['yb'], C)
                    m3_rows[(u, k, 'Ypost-' + variant)].append((ts, net, w['ybs']))
                    cur_m3[(u, k, 'Ypost-' + variant)] = net
                for variant, apx in (('improve', r['ya'] - 0.01), ('join', r['ya'])):
                    if variant == 'improve' and not (apx > r['yb'] + 1e-9):
                        continue
                    C = int(max(1, min(100, w['yas'] or 1)))
                    net = apx - w['ya'] - fee_ct(w['ya'], C)
                    m3_rows[(u, k, 'Npost-' + variant)].append((ts, net, w['yas']))
                    cur_m3[(u, k, 'Npost-' + variant)] = net
        # capacity upper bound from the previous frame's net and this interval's MON volume
        if prev is not None:
            Lp = prev[1]
            for u in U:
                Mp = {round(r['K'], 6): r for r in Lp.get((u, 'MON'), [])}
                Mc = {round(r['K'], 6): r for r in L.get((u, 'MON'), [])}
                for k, rc in Mc.items():
                    rp = Mp.get(k)
                    if rp is None:
                        continue
                    dv = rc['vol'] - rp['vol']
                    if dv <= 0 or dv > 1e7:
                        continue
                    cap_vol[u] += dv
                    wp = {round(r['K'], 6): r for r in Lp.get((u, 'W'), [])}.get(k)
                    wc = {round(r['K'], 6): r for r in L.get((u, 'W'), [])}.get(k)
                    if wp is not None and wc is not None and two(rp) and rc['last'] is not None:
                        n = min(dv, 100.0)
                        if rc['last'] <= rp['yb'] + 1e-9 and wp['yb'] and wc['yb']:     # my YES bid at the MON best bid was hit
                            for nm, w in (('t1', wp), ('t', wc)):
                                mk[(u, nm)][0] += n
                                mk[(u, nm)][1] += n * (w['yb'] - rp['yb'] - fee_ct(1 - w['yb'], 100))
                            mk[(u, 'ev')][0] += 1
                        elif rc['last'] >= rp['ya'] - 1e-9 and wp['ya'] < 1 and wc['ya'] < 1:  # my NO bid (1 - ask) was lifted
                            for nm, w in (('t1', wp), ('t', wc)):
                                mk[(u, nm)][0] += n
                                mk[(u, nm)][1] += n * (rp['ya'] - w['ya'] - fee_ct(w['ya'], 100))
                            mk[(u, 'ev')][0] += 1
                        else:
                            mk[(u, 'mid')][0] += 1
                    for variant in ('Ypost-improve', 'Npost-improve', 'Ypost-join', 'Npost-join'):
                        n = prev[2].get((u, k, variant))
                        if n is not None and n > 0:
                            cap_ub[(u, variant)] += dv * n
        prev = (ts, L, cur_m3)

    print('\n== COVERAGE  frames with BOTH W and MON listed (30-min full frames)')
    for u in U:
        print('  %-7s %3d frames, first %s' % (u, nfr[u], hhmm(first_both[u]) if u in first_both else '-'))

    print('\n== QUOTED SPREAD (cents, two-sided rungs, all frames: median / mean / n)')
    for u in U:
        for t in ('W', 'MON', 'DIRY'):
            v = sorted(spreads.get((u, t), []))
            if v:
                print('  %-7s %-5s median %.1f  mean %.2f  n=%d' % (u, t, 100 * v[len(v) // 2], 100 * sum(v) / len(v), len(v)))

    print('\n== M1 HARD LOCK (cross-ladder monotone pair, taker both legs, C = min(100, sizes))')
    for key in sorted(m1_n):
        b = m1_best[key]
        print('  %-7s %-9s frames %3d | net>0 %d | gross>0 %d | best net %+.2fc (gross %+.2fc) at %s: %s' % (
            key[0], key[1], m1_n[key], m1_pos[key], m1_gross_pos[key], 100 * b[0], 100 * b[3], hhmm(b[1]), b[2]))

    print('\n== M2 SOFT TAKER vs the twin ladder mid (cents; edge = reference mid - ask - fee, or bid - reference mid - fee)')
    print('  exact shared strikes (pass bar: edge > +1.0c on >= 3 consecutive frames, size >= 20):')
    nexact_pass = 0
    for key in sorted(m2_rows):
        u, tname, K, kind = key
        rows = m2_rows[key]
        if kind != 'exact':
            continue
        for side, idx, sz in (('YES', 1, 3), ('NO', 2, 4)):
            e = [(r[0], r[idx], r[sz]) for r in rows]
            pos = sum(1 for x in e if x[1] > 0)
            run = best_run = 0
            for x in e:
                if x[1] > 0.01 and x[2] >= 20:
                    run += 1
                    best_run = max(best_run, run)
                else:
                    run = 0
            if best_run >= 3:
                nexact_pass += 1
            mx = max(e, key=lambda x: x[1])
            if best_run >= 3:
                print('   %-7s target %-4s K=%-8g %s: frames %3d, edge>0 on %3d, max %+.2fc at %s (size %.0f), longest run >1c&>=20 lots: %d' % (
                    u, tname, K, side, len(e), pos, 100 * mx[1], hhmm(mx[0]), mx[2], best_run))
    tot_exact = sum(len(v) * 2 for k, v in m2_rows.items() if k[3] == 'exact')
    pos_exact = sum(1 for k, v in m2_rows.items() if k[3] == 'exact' for r in v for x in (r[1], r[2]) if x > 0)
    pos1_exact = sum(1 for k, v in m2_rows.items() if k[3] == 'exact' for r in v for x in (r[1], r[2]) if x > 0.01)
    print('  exact: %d strike-frame-sides scored, edge>0 on %d, edge>+1c on %d; (underlying,strike,side) cells passing the bar: %d' % (
        tot_exact, pos_exact, pos1_exact, nexact_pass))
    byu = collections.defaultdict(lambda: [0, 0, 0, -9.0])
    for k, v in m2_rows.items():
        if k[3] != 'exact':
            continue
        for r in v:
            for x in (r[1], r[2]):
                b = byu[k[0]]
                b[0] += 1
                b[1] += x > 0
                b[2] += x > 0.01
                b[3] = max(b[3], x)
    for u in sorted(byu):
        b = byu[u]
        print('    %-7s exact sides %5d, >0: %4d, >1c: %4d, max edge %+.2fc' % (u, b[0], b[1], b[2], 100 * b[3]))
    print('  INTERP references (not a pass; curvature bias):')
    byi = collections.defaultdict(lambda: [0, 0, 0, -9.0])
    for k, v in m2_rows.items():
        if k[3] != 'interp':
            continue
        for r in v:
            for x in (r[1], r[2]):
                b = byi[(k[0], k[1])]
                b[0] += 1
                b[1] += x > 0
                b[2] += x > 0.01
                b[3] = max(b[3], x)
    for key in sorted(byi):
        b = byi[key]
        print('    %-7s target %-4s sides %5d, >0: %4d, >1c: %4d, max %+.2fc' % (key[0], key[1], b[0], b[1], b[2], 100 * b[3]))

    print('\n== SIGNED MID GAP MON - W at exact shared strikes (cents): mean / median / n; the persistent centre difference of the two books')
    for u in U:
        for t in ('MON',):
            v = sorted(gaps.get((u, t), []))
            if v:
                print('  %-7s mean %+.2fc  median %+.2fc  n=%d' % (u, 100 * sum(v) / len(v), 100 * v[len(v) // 2], len(v)))

    print('\n== M3 MAKER-HEDGE LOCK (post on MON, hedge on W at the same strike; maker fee 0, taker fee on the hedge)')
    cells = 0
    for key in sorted(m3_rows):
        u, k, var = key
        rows = m3_rows[key]
        pos = sum(1 for r in rows if r[1] > 0)
        pos5 = sum(1 for r in rows if r[1] > 0.005)
        run = best = 0
        for r in rows:
            if r[1] > 0.005:
                run += 1
                best = max(best, run)
            else:
                run = 0
        if best >= 3:
            cells += 1
        mx = max(rows, key=lambda r: r[1])
        if best >= 3:
            print('   %-7s K=%-8g %-13s frames %3d, net>0 on %3d, >0.5c on %3d (longest run %d), max %+.2fc at %s (hedge size %.0f)' % (
                u, k, var, len(rows), pos, pos5, best, 100 * mx[1], hhmm(mx[0]), mx[2]))
    print('  cells (underlying, strike, variant) with net > +0.5c on >= 3 consecutive frames: %d' % cells)
    tot = collections.Counter()
    posn = collections.Counter()
    for (u, k, var), rows in m3_rows.items():
        tot[var] += len(rows)
        posn[var] += sum(1 for r in rows if r[1] > 0)
    for var in sorted(tot):
        print('   variant %-14s strike-frames %5d, net>0 on %4d' % (var, tot[var], posn[var]))
    print('  MON volume (contracts) summed between consecutive frames, all strikes, and the upper bound of contracts x net where the previous frame had net > 0:')
    for u in U:
        ub = {v: cap_ub.get((u, v), 0.0) for v in ('Ypost-improve', 'Npost-improve', 'Ypost-join', 'Npost-join')}
        print('   %-7s MON volume %9.0f contracts over %d frames; upper bound $ (improve Y/N, join Y/N) = %.2f / %.2f / %.2f / %.2f' % (
            u, cap_vol[u], nfr[u], ub['Ypost-improve'], ub['Npost-improve'], ub['Ypost-join'], ub['Npost-join']))

    print('\n== M3 REALISED MARKOUT (adverse selection): MON volume intervals between full frames with a classifiable last trade, my resting join-order assumed filled')
    print('   (bid hit: last <= previous MON bid -> hedge NO on W; ask lifted: last >= previous MON ask -> hedge YES on W; contracts capped 100 per interval;')
    print('    t1 = hedge at the W quote of the PREVIOUS frame (instant hedge, best case); t = hedge at the W quote of the frame after the trade (up to 30 min later))')
    for u in U:
        if mk[(u, 'ev')][0] == 0 and mk[(u, 'mid')][0] == 0:
            continue
        c1, d1 = mk[(u, 't1')]
        c2, d2 = mk[(u, 't')]
        print('   %-7s classified intervals %3d (unclassified inside-spread %3d); contracts %6.0f; mean net t1 %+.2fc ($%.2f), t %+.2fc ($%.2f)' % (
            u, mk[(u, 'ev')][0], mk[(u, 'mid')][0], c1, 100 * d1 / c1 if c1 else float('nan'), d1, 100 * d2 / c2 if c2 else float('nan'), d2))

    print('\n== M4 WHO LEADS (price discovery between the twins, exact strikes, consecutive 30-min frames <= 40 min apart)')
    print('   gap_t = mid_MON - mid_W.  slope_W = d(mid_W)/gap (>0: W moves toward MON, MON leads);  slope_M = d(mid_MON)/gap (<0: MON moves toward W, W leads).')
    print('   OLS through the origin on pooled strike-frames; naive se (frames of one day are NOT independent: read the per-day signs, not the t).')
    for u in U:
        xs, dw, dm, days = [], [], [], []
        for (uu, k), v in midseries.items():
            if uu != u:
                continue
            for a, b in zip(v, v[1:]):
                if b[0] - a[0] > 2400:
                    continue
                xs.append(a[2] - a[1])
                dw.append(b[1] - a[1])
                dm.append(b[2] - a[2])
                days.append(datetime.datetime.fromtimestamp(a[0], UTC).strftime('%m-%d'))
        if len(xs) < 30:
            continue
        sxx = sum(x * x for x in xs)

        def ols(y):
            b = sum(x * yy for x, yy in zip(xs, y)) / sxx
            res = sum((yy - b * x) ** 2 for x, yy in zip(xs, y))
            return b, math.sqrt(res / (len(xs) - 1) / sxx)
        bw, sw = ols(dw)
        bm, sm = ols(dm)
        perday = []
        for d in sorted(set(days)):
            ix = [i for i, dd in enumerate(days) if dd == d]
            sx = sum(xs[i] ** 2 for i in ix)
            if sx > 0 and len(ix) >= 20:
                perday.append('%s W%+.2f/M%+.2f' % (d, sum(xs[i] * dw[i] for i in ix) / sx, sum(xs[i] * dm[i] for i in ix) / sx))
        print('   %-7s n=%5d  slope_W %+.3f (se %.3f)  slope_M %+.3f (se %.3f) | per day: %s' % (u, len(xs), bw, sw, bm, sm, '; '.join(perday)))

    print('\n== INDEPENDENCE: 5 underlyings on ONE close day (12-31); 0 settled; no P&L is scored here.')


if __name__ == '__main__':
    main()
