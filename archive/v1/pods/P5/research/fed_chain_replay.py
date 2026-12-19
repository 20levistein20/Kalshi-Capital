# MACRO-006 replay: cross-meeting Fed chain (hard taker baskets = Sleeve A, soft chain-anchored maker = Sleeve B)
# around the Dec 9 2026 FOMC statement (19:00Z) and the Dec 10 Nov-CPI print (13:30Z).
# Read-only on data/. Usage from the repo root:
#   python3 pods/P5/research/fed_chain_replay.py [--rows] [--sleeveA-all]
#     --rows         per snapshot x far-ladder strike: yb/ya (sizes), dv to next snapshot, chain mid, fair, proxied neighbours
#     --sleeveA-all  every evaluable Sleeve A basket in the two windows (not only the best per snapshot)
#
# DATA. Every slow-tick snapshot in data/snaps/2026-12-09, -10, -11 (gzipped JSON, top of book only: yb/ybs/ya/yas, last,
# lifetime vol, close). The engine universe keeps a non-held, non-watched market only if vol24 >= 25 and spread <= 25c
# (engine/adapters/kalshi.py _finish; config/fund.json universe.min_vol24 / max_spread), so most far-ladder strikes are
# ABSENT from most snapshots (KXFED-27MAR: only T4.50, plus T4.25 from 12-09 19:57Z). The script never invents a quote
# for an absent market: Sleeve A needs every leg displayed; Sleeve B substitutes absent in-band NEIGHBOURS by a declared
# proxy (below) and tags every fair that used one.
#
# KNOWN OUTCOME. KXFED-26DEC settled T4.00 yes / T4.25 no (KXFEDDECISION-26DEC-H25 yes): source FINAL in
# pods/P5/research/fomc_eve_replay.py (public get_market, 2026-12-10T19:51Z). So U_Dec = 4.25 from the 19:00Z statement on.
# Before 19:00Z the Dec ladder (closes 18:55Z) and Dec buckets (18:59Z) are live inputs.
#
# FEES (engine/fees.py, schedule effective 2026-07-07): taker = ceil_cent(0.07*C*P*(1-P)), maker = ceil_cent(0.0175*C*P*(1-P));
# KXFED and KXFEDDECISION are in config/fund.json fees.maker_series, and every snapshot market carries fee ['k',1.0,1].
#
# SLEEVE A (hard, taker), every snapshot, adjacent listed pairs (26DEC,27JAN), (27JAN,27MAR), (27MAR,27APR), strike x on B:
#   U1: NO B>x + YES A>x + YES B-H25 + YES B-H26           pays >= $1
#   U2: NO B>x + YES A>(x-.25) + YES B-H26                 pays >= $1
#   L1: YES B>x + NO A>x + YES B-C25 + YES B-C26           pays >= $1
#   FM (first moment, band 4.00-4.75, n=4): all B-YES, all A-NO, NO H25, 2x NO H26, YES C25, 2x YES C26 pays n+3 = 7;
#      and the mirror (all B-NO, all A-YES, YES H25, 2x YES H26, NO C25, 2x NO C26) also pays 7.
#   Cost at displayed asks (YES leg: ya, size yas; NO leg: 1-yb, size ybs). Lots = floor(0.5 * min leg size / weight)
#   (idea: half displayed size). Taker fee per unit = sum over legs of weight * fee(leg px, lots)/lots.
#   QUALIFIES iff every leg is displayed, every leg shows >= 10*weight lots, no leg closes within 15 min, and
#   payout - cost - fees >= 1c per unit. Windows: statement 12-09 18:30Z..22:00Z, CPI 12-10 13:00Z..16:30Z (-30 min..+3 h).
#   After 19:00Z the Dec ladder is settled, so (26DEC,27JAN) is not a tradable basket (it is MACRO-001's same-meeting
#   check); it is reported separately as "JAN vs settled DEC (info)".
#
# SLEEVE B (soft, maker), MACRO-006 "Trading rule", applied per snapshot t to every in-band strike (4.00-4.75) of the
# 27JAN, 27MAR, 27APR ladders that is displayed with a two-sided or one-sided book:
#   chain(B) = S_Dec + sum_{k in JAN..B} D_k,  D_k = H25 + 2*H26 - C25 - 2*C26 (mids)
#     S_Dec = sum of Dec-ladder band mids before 19:00Z (absent strike -> proxy), = 1 exactly after (U_Dec = 4.25).
#     A bucket that is absent from the snapshot -> D_k undefined -> no fair, no quote (no invention).
#   mid of a displayed market: (yb+ya)/2; one-sided: ya/2 or (1+yb)/2 (fomc_eve_replay.py convention).
#   fair_raw(B,x) = chain(B) - sum of the other in-band strikes of B (displayed -> mid; absent -> PROXY).
#   PROXY (declared, only for absent neighbours): P(U_B > y) with independent meeting moves, each meeting's move
#     distribution = its bucket mids normalised (C26=-50, C25=-25, H0=0, H25=+25, H26=+50), U_Dec as above (before 19:00Z:
#     4.00 + Dec move). A fair whose proxied neighbour is "central" (proxy in [0.05, 0.95]) is tagged PROXY-HEAVY.
#   Clip: to the hard band from the previous ladder A and B's buckets (U1, U2, L0, L1, L2 at mids; A absent -> proxy),
#     then to monotonicity against B's displayed neighbours. lo > hi -> midpoint, tagged.
#   Quote AS WRITTEN: YES bid = min(fair-6c floored to the cent, yb+1c); YES ask = max(fair+6c ceiled, ya-1c);
#     post-only (bid < ya, ask > yb), 1c..99c, posted only if edge after the 10-lot maker fee >= 6c. No yb (ya): the
#     fair-6c (fair+6c) price alone. q_ahead = displayed size at the touch if our price is at or behind it, else 0.
#   Sensitivity WORKED-EXAMPLE: the idea's own 08:15Z example (MAR-T4.50 bid 21-22 / ask 35 on a 17/56 book) quotes at
#     fair -/+ (6c + fee) inside the spread, which the written formula does not produce. Run as variant "EX".
#   Pull/freeze: no quote at t if any chain mid (Dec band strikes, every Dec/Jan/Mar/Apr bucket) moved >= 3c since the
#     previous snapshot, or if t is in [reveal-15 min, reveal+30 min]. Reveals: 12-09 19:00Z (statement + SEP), 12-10 13:30Z.
#     A quote posted at t whose window reaches into a blackout, or whose chain moved >= 3c by t+1, is kept but FLAGGED
#     (a 2-min bot would have pulled it mid-window; the snapshot cannot say whether the prints came before the pull).
#   Fill (engine/broker.py process_resting: prints at our price consume q_ahead first, prints through fill directly, each
#     print counts at execution.maker_print_fraction = 0.5): window t -> next snapshot (<= 45 min), dv = lifetime vol
#     delta; REACHED iff dv > 0 and last(t+1) at/through our price (bid: last <= p; ask: last >= p); fill =
#     floor(min(10, 0.5*dv - q_ahead)). Credits the whole window's dv to our side (upper bound: the CPI tape check in
#     2026-12-10-cpi-ladder-maker-replay.md §5 found this overstates fills ~5x).
#   Edge at fill = fair(t) - p (bid) or p - fair(t) (ask). Markout = same vs the fair at the snapshot nearest
#     (t+1) + 30 min (+-20 min). Mark at the bid at the last snapshot: YES long at yb, NO long at 1-ya (none: last-10%).
import glob, gzip, json, math, sys
from datetime import datetime, timezone

sys.path.insert(0, '.')
from engine.fees import fee as kfee  # noqa: E402

CFG = json.load(open('config/fund.json'))
ARGS = sys.argv[1:]
UTC = timezone.utc
T = lambda *a: datetime(*a, tzinfo=UTC).timestamp()
iso = lambda t: datetime.fromtimestamp(t, UTC).strftime('%m-%d %H:%MZ')
STATEMENT, CPI = T(2026, 12, 9, 19, 0), T(2026, 12, 10, 13, 30)
REVEALS = [STATEMENT, CPI]
BLACK = [(r - 15 * 60, r + 30 * 60) for r in REVEALS]
WINDOWS = {'stmt 12-09': (STATEMENT - 1800, STATEMENT + 3 * 3600), 'cpi 12-10': (CPI - 1800, CPI + 3 * 3600)}
MEET = ['26DEC', '27JAN', '27MAR', '27APR']
BAND = [4.00, 4.25, 4.50, 4.75]
MOVES = {'C26': -0.50, 'C25': -0.25, 'H0': 0.0, 'H25': 0.25, 'H26': 0.50}
U_DEC_SETTLED, U_DEC_BEFORE = 4.25, 4.00
Q, EDGE, FREEZE = 10, 0.06, 0.03
EPS = 1e-9


def lt(mt, x):
    return f'KXFED-{mt}-T{x:.2f}'


def bt(mt, b):
    return f'KXFEDDECISION-{mt}-{b}'


def load():
    out = []
    for p in sorted(glob.glob('data/snaps/2026-12-09/*.json.gz') + glob.glob('data/snaps/2026-12-10/*.json.gz')
                    + glob.glob('data/snaps/2026-12-11/*.json.gz')):
        d = json.load(gzip.open(p))
        ms = {m['id'][2:]: m for m in d['markets'] if m.get('series') in ('KXFED', 'KXFEDDECISION')
              and any(f'-{mt}-' in m['id'] for mt in MEET)}
        out.append((d['ts'], p, ms))
    return out


def mid1(m):
    if m is None:
        return None
    yb, ya = m.get('yb'), m.get('ya')
    if yb is not None and ya is not None:
        return (yb + ya) / 2.0
    if ya is not None:
        return ya / 2.0
    if yb is not None:
        return (1.0 + yb) / 2.0
    return None


def settled(ts):
    return ts >= STATEMENT


def move_dist(ms, mt):
    px = {b: mid1(ms.get(bt(mt, b))) for b in MOVES}
    px = {b: v for b, v in px.items() if v is not None}
    s = sum(px.values())
    return {MOVES[b]: v / s for b, v in px.items()} if s > 0 else None


def proxy(ms, ts, mt, x):
    """P_ind(U_mt > x): independent meeting moves from normalised bucket mids. Only for ABSENT markets."""
    dist = {U_DEC_SETTLED: 1.0} if settled(ts) else None
    if dist is None:
        md = move_dist(ms, '26DEC')
        if md is None:
            return None
        dist = {}
        for d, p in md.items():
            dist[round(U_DEC_BEFORE + d, 2)] = dist.get(round(U_DEC_BEFORE + d, 2), 0) + p
    for k in MEET[1:MEET.index(mt) + 1]:
        md = move_dist(ms, k)
        if md is None:
            return None
        nd = {}
        for u, p in dist.items():
            for d, q in md.items():
                nd[round(u + d, 2)] = nd.get(round(u + d, 2), 0) + p * q
        dist = nd
    return sum(p for u, p in dist.items() if u > x + EPS)


def lad_val(ms, ts, mt, x, tags=None):
    """Probability used for ladder strike (mt,x): settled Dec exact; displayed -> mid1; absent -> proxy (tagged)."""
    if mt == '26DEC' and settled(ts):
        return 1.0 if U_DEC_SETTLED > x + EPS else 0.0
    v = mid1(ms.get(lt(mt, x)))
    if v is not None:
        return v
    v = proxy(ms, ts, mt, x)
    if tags is not None and v is not None:
        tags.append((mt, x, v))
    return v


def D(ms, mt):
    v = [mid1(ms.get(bt(mt, b))) for b in ('H25', 'H26', 'C25', 'C26')]
    if any(x is None for x in v):
        return None
    return v[0] + 2 * v[1] - v[2] - 2 * v[3]


def chain(ms, ts, mt):
    tags = []
    if settled(ts):
        s = sum(1.0 for x in BAND if U_DEC_SETTLED > x + EPS)
    else:
        if ms.get(bt('26DEC', 'H25')) is None and ms.get(lt('26DEC', 4.00)) is None:
            return None, tags
        s = 0.0
        for x in BAND:
            v = lad_val(ms, ts, '26DEC', x, tags)
            if v is None:
                return None, tags
            s += v
    for k in MEET[1:MEET.index(mt) + 1]:
        d = D(ms, k)
        if d is None:
            return None, tags
        s += d
    return s, tags


def fair(ms, ts, mt, x):
    c, tags = chain(ms, ts, mt)
    if c is None:
        return None
    ntags = []
    others = 0.0
    for y in BAND:
        if abs(y - x) < EPS:
            continue
        v = lad_val(ms, ts, mt, y, ntags)
        if v is None:
            return None
        others += v
    raw = c - others
    # hard band from previous ladder A + B buckets (mids)
    A = MEET[MEET.index(mt) - 1]
    b = {k: mid1(ms.get(bt(mt, k))) for k in MOVES}
    a = lambda y: lad_val(ms, ts, A, y, ntags)
    lo, hi = 0.0, 1.0
    try:
        hi = min(hi, a(x) + b['H25'] + b['H26'], a(x - 0.25) + b['H26'])
        lo = max(lo, a(x) - (b['C25'] + b['C26']), a(x - 0.25) - (b['C26'] + b['C25'] + b['H0']), a(x + 0.25) - b['C26'])
    except TypeError:
        return None
    # monotonicity vs displayed neighbours of B
    dn, up = mid1(ms.get(lt(mt, x - 0.25))), mid1(ms.get(lt(mt, x + 0.25)))
    if dn is not None:
        hi = min(hi, dn)
    if up is not None:
        lo = max(lo, up)
    bad = lo > hi + EPS
    f = (lo + hi) / 2 if bad else min(max(raw, lo), hi)
    heavy = any(0.05 <= v <= 0.95 for _, _, v in ntags)
    prox = list(dict.fromkeys((a, round(y, 2), round(v, 4)) for a, y, v in ntags + tags))
    return dict(fair=f, raw=raw, chain=c, lo=lo, hi=hi, bad=bad, prox=prox, heavy=heavy)


def fpc(m, p, n=Q, maker=True):
    return kfee(CFG, m, p, n, maker) / n


fl = lambda v: math.floor(v * 100 + 1e-6) / 100.0
ce = lambda v: math.ceil(v * 100 - 1e-6) / 100.0


def quotes(m, f, variant):
    out = []
    yb, ya = m.get('yb'), m.get('ya')
    if variant == 'AW':
        pb = fl(f - EDGE) if yb is None else min(fl(f - EDGE), round(yb + 0.01, 2))
        pa = ce(f + EDGE) if ya is None else max(ce(f + EDGE), round(ya - 0.01, 2))
    else:  # EX: fair -/+ (6c + fee), worked example
        pb = fl(f - EDGE - fpc(m, max(0.01, fl(f - EDGE))))
        pa = ce(f + EDGE + fpc(m, min(0.99, ce(f + EDGE))))
    if 0.01 - EPS <= pb <= 0.99 + EPS and (ya is None or pb < ya - EPS) and f - pb - fpc(m, pb) >= EDGE - EPS:
        out.append(('bid', round(pb, 2), 0.0 if yb is None or pb > yb + EPS else float(m.get('ybs') or 0)))
    if 0.01 - EPS <= pa <= 0.99 + EPS and (yb is None or pa > yb + EPS) and pa - f - fpc(m, pa) >= EDGE - EPS:
        out.append(('ask', round(pa, 2), 0.0 if ya is None or pa < ya - EPS else float(m.get('yas') or 0)))
    return out


def chain_mids(ms, ts):
    out = {}
    if not settled(ts):
        for x in BAND:
            v = mid1(ms.get(lt('26DEC', x)))
            if v is not None:
                out[lt('26DEC', x)] = v
    for mt in MEET:
        for b in MOVES:
            v = mid1(ms.get(bt(mt, b)))
            if v is not None:
                out[bt(mt, b)] = v
    return out


def in_black(t0, t1=None):
    t1 = t0 if t1 is None else t1
    return any(t0 < b1 and t1 >= b0 for b0, b1 in BLACK)


# ------------------------------------------------------------------------------------------------ Sleeve A
def leg(ms, tk, side, w):
    m = ms.get(tk)
    if m is None:
        return None
    if side == 'Y':
        px, sz = m.get('ya'), m.get('yas') or 0.0
    else:
        px, sz = (None if m.get('yb') is None else round(1 - m['yb'], 4)), m.get('ybs') or 0.0
    return dict(tk=tk, side=side, w=w, px=px, sz=sz, m=m)


def basket(ms, ts, legs, payout):
    if any(l is None for l in legs):
        return None
    if any(l['px'] is None for l in legs):
        return dict(ok=False, why='no ask', legs=legs)
    lots = math.floor(min(0.5 * l['sz'] / l['w'] for l in legs) + EPS)
    n = max(lots, 1)
    cost = sum(l['w'] * l['px'] for l in legs)
    fees = sum(l['w'] * kfee(CFG, l['m'], l['px'], n, False) / n for l in legs)
    net = payout - cost - fees
    size_ok = all(l['sz'] >= 10 * l['w'] - EPS for l in legs)
    late = any(l['m']['close'] - ts < 900 for l in legs)
    return dict(ok=size_ok and not late and net >= 0.01 - EPS, gross=payout - cost, net=net, lots=lots, size_ok=size_ok,
                late=late, legs=legs)


def sleeve_a(snaps):
    rows = []
    for ts, _, ms in snaps:
        pairs = [('27JAN', '27MAR'), ('27MAR', '27APR')]
        pairs = ([('26DEC', '27JAN')] if not settled(ts) else []) + pairs
        for A, B in pairs:
            strikes = sorted({float(t.split('-T')[1]) for t in ms if t.startswith(f'KXFED-{B}-T')})
            for x in strikes:
                for name, legs in (
                        ('U1', [leg(ms, lt(B, x), 'N', 1), leg(ms, lt(A, x), 'Y', 1), leg(ms, bt(B, 'H25'), 'Y', 1),
                                leg(ms, bt(B, 'H26'), 'Y', 1)]),
                        ('U2', [leg(ms, lt(B, x), 'N', 1), leg(ms, lt(A, x - 0.25), 'Y', 1), leg(ms, bt(B, 'H26'), 'Y', 1)]),
                        ('L1', [leg(ms, lt(B, x), 'Y', 1), leg(ms, lt(A, x), 'N', 1), leg(ms, bt(B, 'C25'), 'Y', 1),
                                leg(ms, bt(B, 'C26'), 'Y', 1)])):
                    r = basket(ms, ts, legs, 1.0)
                    if r is not None:
                        rows.append(dict(ts=ts, pair=f'{A}->{B}', kind=name, x=x, **r))
            for name, sY, sN in (('FM', 'Y', 'N'), ('FM-mirror', 'N', 'Y')):
                legs = [leg(ms, lt(B, x), sY, 1) for x in BAND] + [leg(ms, lt(A, x), sN, 1) for x in BAND]
                legs += [leg(ms, bt(B, 'H25'), sN, 1), leg(ms, bt(B, 'H26'), sN, 2), leg(ms, bt(B, 'C25'), sY, 1),
                         leg(ms, bt(B, 'C26'), sY, 2)]
                r = basket(ms, ts, legs, len(BAND) + 3.0)
                rows.append(dict(ts=ts, pair=f'{A}->{B}', kind=name, x=None, **(r or dict(ok=False, why='leg absent'))))
        if settled(ts):   # info only: Jan ladder vs the settled Dec range (MACRO-001's identity), payout S_Dec + 3 = 4
            for name, sY, sN in (('FM', 'Y', 'N'), ('FM-mirror', 'N', 'Y')):
                legs = [leg(ms, lt('27JAN', x), sY, 1) for x in BAND]
                legs += [leg(ms, bt('27JAN', 'H25'), sN, 1), leg(ms, bt('27JAN', 'H26'), sN, 2),
                         leg(ms, bt('27JAN', 'C25'), sY, 1), leg(ms, bt('27JAN', 'C26'), sY, 2)]
                pay = (1.0 + 3) if name == 'FM' else (len(BAND) - 1.0 + 3)
                r = basket(ms, ts, legs, pay)
                rows.append(dict(ts=ts, pair='settledDEC->27JAN (info)', kind=name, x=None,
                                 **(r or dict(ok=False, why='leg absent'))))
    return rows


def report_a(snaps, rows):
    print('\n=== SLEEVE A (hard baskets at displayed asks, taker fees, >=10 lots/leg, no leg in last 15 min, net >= 1c)')
    win_of = lambda ts: next((k for k, (a, b) in WINDOWS.items() if a <= ts <= b), 'outside')
    for scope in list(WINDOWS) + ['outside', 'ALL']:
        sel = [r for r in rows if scope == 'ALL' or win_of(r['ts']) == scope]
        nsnap = len({r['ts'] for r in sel})
        ev = [r for r in sel if 'net' in r]
        q = [r for r in ev if r['ok']]
        print(f'-- {scope}: snapshots {nsnap}, baskets with every leg displayed {len(ev)} '
              f'(of {len(sel)} attempted), with every leg priced {sum(1 for r in ev if "gross" in r)}, '
              f'QUALIFYING {len(q)} ({len({(r["pair"], r["kind"], r["x"]) for r in q})} distinct)')
        for pair in sorted({r['pair'] for r in sel}):
            for kind in ('U1', 'U2', 'L1', 'FM', 'FM-mirror'):
                pr = [r for r in ev if r['pair'] == pair and r['kind'] == kind and 'gross' in r]
                if not pr:
                    na = sum(1 for r in sel if r['pair'] == pair and r['kind'] == kind)
                    if na:
                        print(f'   {pair:28s} {kind:9s} priced   0 of {na} attempts (a leg absent from the snapshot or without an ask)')
                    continue
                b = max(pr, key=lambda r: r['net'])
                xs = '' if b['x'] is None else f" x={b['x']:.2f}"
                print(f"   {pair:28s} {kind:9s} priced {len(pr):3d}  best net {b['net']*100:+6.1f}c (gross {b['gross']*100:+5.1f}c)"
                      f" at {iso(b['ts'])}{xs} min-leg-size-ok={b['size_ok']} late={b['late']} lots={b['lots']}")
    if '--sleeveA-all' in ARGS:
        for r in rows:
            if 'gross' in r and win_of(r['ts']) != 'outside':
                legs = ' '.join(f"{l['side']}{'' if l['w'] == 1 else l['w']}:{l['tk'].replace('KXFEDDECISION-', 'D-').replace('KXFED-', '')}"
                                f"@{l['px']}x{l['sz']:.0f}" for l in r['legs'])
                print(f"   {iso(r['ts'])} {r['pair']} {r['kind']} {r['x']} net {r['net']*100:+.1f}c ok={r['ok']} | {legs}")


# ------------------------------------------------------------------------------------------------ Sleeve B
def sleeve_b(snaps, variant, strict=False, hair=1.0):
    fills, nq, nquoted_w, blocked = [], {}, 0, {'blackout': 0, 'freeze': 0, 'nofair': 0, 'heavy': 0, 'noedge': 0}
    for i, (ts, _, ms) in enumerate(snaps):
        nxt = snaps[i + 1] if i + 1 < len(snaps) and snaps[i + 1][0] - ts <= 45 * 60 else None
        cm = chain_mids(ms, ts)
        prev = chain_mids(snaps[i - 1][2], snaps[i - 1][0]) if i > 0 else {}
        moved = max([abs(cm[k] - prev[k]) for k in cm if k in prev] or [0.0])
        moved_next = 0.0
        if nxt:
            cn = chain_mids(nxt[2], nxt[0])
            moved_next = max([abs(cn[k] - cm[k]) for k in cm if k in cn] or [0.0])
        for mt in MEET[1:]:
            for x in BAND:
                m = ms.get(lt(mt, x))
                if m is None:
                    continue
                if in_black(ts):
                    blocked['blackout'] += 1
                    continue
                if moved >= FREEZE - EPS:
                    blocked['freeze'] += 1
                    continue
                f = fair(ms, ts, mt, x)
                if f is None:
                    blocked['nofair'] += 1
                    continue
                if strict and f['heavy']:
                    blocked['heavy'] += 1
                    continue
                qs = quotes(m, f['fair'], variant)
                if not qs:
                    blocked['noedge'] += 1
                    continue
                nquoted_w += 1
                for side, p, qa in qs:
                    k = (lt(mt, x), side)
                    nq[k] = nq.get(k, 0) + 1
                    if not nxt or lt(mt, x) not in nxt[2]:
                        continue
                    m1 = nxt[2][lt(mt, x)]
                    dv = max(0.0, m1['vol'] - m['vol'])
                    last = m1.get('last')
                    reach = dv > 0 and last is not None and (last <= p + EPS if side == 'bid' else last >= p - EPS)
                    if not reach:
                        continue
                    n = math.floor(min(Q, 0.5 * dv / hair - qa) + EPS)
                    rec = dict(t=lt(mt, x), side=side, p=p, qa=qa, dv=dv, last=last, ts=ts, end=nxt[0], f=f, n=max(n, 0),
                               flag_black=in_black(ts, nxt[0]), flag_move=moved_next >= FREEZE - EPS,
                               pre15=any(r - 900 <= nxt[0] and ts < r for r in REVEALS))
                    if n >= 1:
                        rec['fee'] = kfee(CFG, m, p, n, True)
                        rec['edge'] = (f['fair'] - p) if side == 'bid' else (p - f['fair'])
                        f30 = None
                        near = sorted((abs(s3[0] - (nxt[0] + 1800)), j) for j, s3 in enumerate(snaps))
                        if near and near[0][0] <= 1200:
                            ts3, _, ms3 = snaps[near[0][1]]
                            g = fair(ms3, ts3, mt, x)
                            if g is not None:
                                f30 = (ts3, g['fair'])
                        rec['f30'] = f30
                        rec['mk30'] = None if f30 is None else ((f30[1] - p) if side == 'bid' else (p - f30[1]))
                        lm = snaps[-1][2].get(lt(mt, x))
                        if side == 'bid':
                            mark = lm.get('yb') if lm and lm.get('yb') is not None else (0.9 * lm['last'] if lm else None)
                            rec['pnl'] = None if mark is None else n * (mark - p) - rec['fee']
                        else:
                            mark = (1 - lm['ya']) if lm and lm.get('ya') is not None else (0.9 * (1 - lm['last']) if lm else None)
                            rec['pnl'] = None if mark is None else n * (mark - (1 - p)) - rec['fee']
                    fills.append(rec)
    return fills, nq, nquoted_w, blocked


def report_b(snaps, variant, strict=False, hair=1.0):
    fills, nq, nw, blocked = sleeve_b(snaps, variant, strict, hair)
    lab = {'AW': 'AS WRITTEN (min(fair-6c, yb+1c) / max(fair+6c, ya-1c))', 'EX': 'WORKED-EXAMPLE (fair -/+ (6c+fee))'}[variant]
    print(f"\n=== SLEEVE B {lab}{' STRICT (no PROXY-HEAVY fair)' if strict else ''}"
          f"{f' TAPE-HAIRCUT (dv/{hair:g})' if hair != 1 else ''}")
    print(f"strike-snapshots blocked: {blocked}; strike-snapshots with >=1 quote: {nw}")
    for k in sorted(nq):
        print(f'   quoted {k[0]} {k[1]}: {nq[k]} snapshots')
    real = [r for r in fills if r['n'] >= 1]
    print(f'reached windows: {len(fills)} (queue not cleared: {len(fills) - len(real)}); FILLS: {len(real)}, '
          f'lots {sum(r["n"] for r in real)}')
    for r in sorted(fills, key=lambda r: r['ts']):
        f = r['f']
        px = ','.join(f'{mt}-T{y:.2f}={v:.3f}' for mt, y, v in f['prox']) or '-'
        head = (f"{iso(r['ts'])}->{iso(r['end'])} {r['t']} {r['side']} @{r['p']:.2f} q_ahead {r['qa']:.0f} dv {r['dv']:.1f} "
                f"last {r['last']} fair {f['fair']:.3f} (raw {f['raw']:.3f}, band {f['lo']:.3f}-{f['hi']:.3f}, chain {f['chain']:.3f}"
                f"{', HEAVY' if f['heavy'] else ''}) proxies {px}")
        if r['n'] < 1:
            print('   ' + head + ' -> 0 lots')
            continue
        mk = 'n/a' if r['mk30'] is None else f"{r['mk30']*100:+.1f}c (fair {r['f30'][1]:.3f} @{iso(r['f30'][0])})"
        print(f"   {head} -> {r['n']} lots, edge {r['edge']*100:+.1f}c, markout30 {mk}, fee ${r['fee']:.2f}, "
              f"mark-at-bid P&L ${r['pnl']:+.2f}{' FLAG:blackout-overlap' if r['flag_black'] else ''}"
              f"{' FLAG:chain-moved>=3c-by-t+1' if r['flag_move'] else ''}{' FLAG:WITHIN-15MIN-PRE-REVEAL' if r['pre15'] else ''}")
    if real:
        L = sum(r['n'] for r in real)
        me = sum(r['edge'] * r['n'] for r in real) / L
        mo = [r for r in real if r['mk30'] is not None]
        mmo = (sum(r['mk30'] * r['n'] for r in mo) / sum(r['n'] for r in mo)) if mo else None
        pnl = sum(r['pnl'] for r in real if r['pnl'] is not None)
        print(f"TOTALS {variant}: fills {len(real)}, lots {L}, lot-weighted mean edge at fill {me*100:+.2f}c, "
              f"mean markout30 {'n/a' if mmo is None else f'{mmo*100:+.2f}c'} (n={len(mo)}), "
              f"mark-at-bid P&L at {iso(snaps[-1][0])} ${pnl:+.2f}, fills flagged pre-reveal "
              f"{sum(1 for r in real if r['pre15'])}, blackout-overlap {sum(1 for r in real if r['flag_black'])}")
    else:
        print(f'TOTALS {variant}: fills 0, lots 0')
    return fills


def capacity(snaps):
    print('\n=== FLOW on the in-band far-ladder strikes (all windows <= 45 min, whether quoted or not)')
    span = (snaps[-1][0] - snaps[0][0]) / 86400
    print(f'span {iso(snaps[0][0])} .. {iso(snaps[-1][0])} = {span:.2f} days, {len(snaps)} snapshots')
    tot = 0.0
    for mt in MEET[1:]:
        for x in BAND:
            tk = lt(mt, x)
            n_in, dvs, ups = 0, 0.0, []
            for i in range(len(snaps) - 1):
                a, b = snaps[i], snaps[i + 1]
                if tk in a[2]:
                    n_in += 1
                if tk in a[2] and tk in b[2] and b[0] - a[0] <= 45 * 60:
                    d = b[2][tk]['vol'] - a[2][tk]['vol']
                    if d > 0:
                        dvs += d
                        ups.append(f"{iso(a[0])}+{d:.0f}(last {b[2][tk].get('last')})")
            if n_in:
                if mt != '27JAN':
                    tot += dvs
                print(f'   {tk}: in {n_in} snapshots, dv {dvs:.1f} lots in {len(ups)} windows: {" ".join(ups[:12])}')
    print(f'   MAR+APR in-band dv total {tot:.1f} lots -> at the 50% print fraction <= {0.5*tot:.1f} lots '
          f'= {0.5*tot/span*7:.1f} lots/week upper bound if every print were on our side at our price')


def gap_summary(snaps):
    """The idea's premise: far-ladder mids sit away from the chain fair. Two-sided books only, raw (unclipped) fair."""
    print('\n=== MID - CHAIN FAIR (raw), two-sided books, before / after the 19:00Z statement '
          '(n, mean, min, max in c; "clean" = fair with no PROXY-HEAVY neighbour)')
    for mt in MEET[1:]:
        for x in BAND:
            tk = lt(mt, x)
            for lab, sel in (('before', lambda t: t < STATEMENT), ('after', lambda t: t >= STATEMENT)):
                g, gc = [], []
                for ts, _, ms in snaps:
                    m = ms.get(tk)
                    if not sel(ts) or m is None or m.get('yb') is None or m.get('ya') is None:
                        continue
                    f = fair(ms, ts, mt, x)
                    if f is None:
                        continue
                    d = ((m['yb'] + m['ya']) / 2 - f['raw']) * 100
                    g.append(d)
                    if not f['heavy']:
                        gc.append(d)
                if g:
                    s = lambda v: f'n={len(v)} mean {sum(v)/len(v):+.1f} [{min(v):+.1f},{max(v):+.1f}]' if v else 'n=0'
                    print(f'   {tk} {lab:6s} all: {s(g)}   clean: {s(gc)}')


def rows_table(snaps):
    print('\n=== ROWS: snapshot | strike | yb x ybs / ya x yas | dv->next | D_JAN/D_MAR/D_APR | chain(B) | fair raw->clipped [band] | proxies')
    for i, (ts, _, ms) in enumerate(snaps):
        for mt in MEET[1:]:
            for x in BAND:
                m = ms.get(lt(mt, x))
                if m is None:
                    continue
                dv = '-'
                if i + 1 < len(snaps) and lt(mt, x) in snaps[i + 1][2]:
                    dv = f"{snaps[i + 1][2][lt(mt, x)]['vol'] - m['vol']:.0f}"
                f = fair(ms, ts, mt, x)
                fs = '-' if f is None else (f"{f['chain']:.3f} | {f['raw']:.3f}->{f['fair']:.3f} [{f['lo']:.3f},{f['hi']:.3f}]"
                                            f"{' HEAVY' if f['heavy'] else ''} | "
                                            + (','.join(f'{a}-T{y:.2f}={v:.3f}' for a, y, v in f['prox']) or '-'))
                ds = '/'.join('-' if D(ms, k) is None else f'{D(ms, k):.3f}' for k in MEET[1:])
                print(f"{iso(ts)} | {lt(mt, x)} | {m.get('yb')}x{m.get('ybs') or 0:.0f} / {m.get('ya')}x{m.get('yas') or 0:.0f} | {dv} | {ds} | {fs}")


def main():
    snaps = load()
    print(f'snapshots: {len(snaps)} ({snaps[0][1]} .. {snaps[-1][1]}); reveals {[iso(r) for r in REVEALS]}; '
          f'windows {[(k, iso(a), iso(b)) for k, (a, b) in WINDOWS.items()]}')
    report_a(snaps, sleeve_a(snaps))
    report_b(snaps, 'AW')
    report_b(snaps, 'AW', strict=True)
    report_b(snaps, 'AW', hair=5.0)
    report_b(snaps, 'EX')
    capacity(snaps)
    gap_summary(snaps)
    if '--rows' in ARGS:
        rows_table(snaps)


if __name__ == '__main__':
    main()
