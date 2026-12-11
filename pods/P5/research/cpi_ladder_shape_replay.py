# CPI-ladder SHAPE-fair replay (P5, 2026-12-11). Copy of cpi_ladder_replay.py's data, windows, quote, fill and scoring
# rules (unchanged, line for line), with the fair function swapped for pre-declared shape-aware candidates. Read-only
# on data/. The old script is not modified. Rules: pods/P5/research/2026-12-11-cpi-shape-fair-replay.md section 1.
#
# Usage (repo root):  python3 pods/P5/research/cpi_ladder_shape_replay.py [--edge 0.02] [--q 25] [--fills X] [--rows X]
#   --fills X  print every strict fill of candidate X (B0, A, B or C)
#   --rows X   print every (strike, snapshot, fair, mid, outcome) row of candidate X
#
# Fairs (strike k's own book is never read):
#   B0 baseline: probit interpolation between the nearest ladder anchors (old replay; must reproduce its numbers).
#   A  linear interpolation of the ladder CDF in probability space between the nearest anchors.
#   B  exact-bucket bridge: P(>k) = mid(T(k-0.1)) - mid(E=k)  and/or  mid(T(k+0.1)) + mid(E=k+0.1); mean of legs.
#   C  PCHIP (Fritsch-Butland monotone cubic Hermite) through all ladder anchors in probit space.
# Anchor = same snapshot, two-sided, spread <= 2c (ladder rungs and, for B, exact buckets).
import glob, gzip, json, math, sys
from datetime import datetime, timezone
from statistics import NormalDist

sys.path.insert(0, '.')
from engine.fees import fee as kfee  # noqa: E402

ND = NormalDist()
CFG = json.load(open('config/fund.json'))
ARGS = sys.argv[1:]
arg = lambda k, d: type(d)(ARGS[ARGS.index(k) + 1]) if k in ARGS else d
EDGE, Q = arg('--edge', 0.02), arg('--q', 25)
EVENTS = ('K:KXCPI-26NOV', 'K:KXCPICORE-26NOV', 'K:KXCPIYOY-26NOV', 'K:KXCPICOREYOY-26NOV')
EXACT = {'K:KXECONSTATCPI-26NOV': 'K:KXCPI-26NOV', 'K:KXECONSTATCPICORE-26NOV': 'K:KXCPICORE-26NOV',
         'K:KXECONSTATCPIYOY-26NOV': 'K:KXCPIYOY-26NOV', 'K:KXECONSTATCORECPIYOY-26NOV': 'K:KXCPICOREYOY-26NOV'}
PRINT = {'K:KXCPI-26NOV': -0.1, 'K:KXCPICORE-26NOV': 0.2, 'K:KXCPIYOY-26NOV': 3.7, 'K:KXCPICOREYOY-26NOV': 2.9}
# ticker: (lifetime volume_fp, last_price, result) from get_market, fetched 2026-12-10T19:51:57-19:52:11Z (copied
# unchanged from cpi_ladder_replay.py)
FINAL = {
    'KXCPI-26NOV-T-0.3': (122450.54, 0.95, 'yes'), 'KXCPI-26NOV-T-0.2': (212142.60, 0.66, 'yes'),
    'KXCPI-26NOV-T-0.1': (207180.49, 0.39, 'no'), 'KXCPI-26NOV-T0.0': (227427.66, 0.07, 'no'),
    'KXCPI-26NOV-T0.1': (237766.87, 0.02, 'no'),
    'KXCPICORE-26NOV-T0.0': (19588.86, 0.99, 'yes'), 'KXCPICORE-26NOV-T0.1': (84663.97, 0.79, 'yes'),
    'KXCPICORE-26NOV-T0.2': (148159.21, 0.48, 'no'), 'KXCPICORE-26NOV-T0.3': (99750.88, 0.08, 'no'),
    'KXCPICORE-26NOV-T0.4': (71403.29, 0.01, 'no'),
    'KXCPIYOY-26NOV-T3.4': (309911.87, 0.99, 'yes'), 'KXCPIYOY-26NOV-T3.5': (267733.18, 0.92, 'yes'),
    'KXCPIYOY-26NOV-T3.6': (462685.29, 0.69, 'yes'), 'KXCPIYOY-26NOV-T3.7': (314275.88, 0.31, 'no'),
    'KXCPIYOY-26NOV-T3.8': (333765.38, 0.08, 'no'), 'KXCPIYOY-26NOV-T3.9': (295987.36, 0.02, 'no'),
    'KXCPICOREYOY-26NOV-T2.6': (86374.99, 0.99, 'yes'), 'KXCPICOREYOY-26NOV-T2.7': (52313.63, 0.99, 'yes'),
    'KXCPICOREYOY-26NOV-T2.8': (73610.26, 0.69, 'yes'), 'KXCPICOREYOY-26NOV-T2.9': (125569.27, 0.23, 'no'),
    'KXCPICOREYOY-26NOV-T3.0': (72969.09, 0.01, 'no'),
}
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime('%m-%d %H:%M')
r2 = lambda x: round(x + 1e-9, 2)


def outcome(m):
    t = m['id'][2:]
    if t in FINAL:
        return 1 if FINAL[t][2] == 'yes' else 0
    return 1 if PRINT[m['event']] > m['strike']['floor'] + 1e-9 else 0


# ---------- load frames (ladders exactly as the old script; exact buckets kept on the side, keyed (ladder event, value))
frames = []
for p in sorted(glob.glob('data/snaps/2026-12-09/*.json.gz')) + sorted(glob.glob('data/snaps/2026-12-10/*.json.gz')):
    d = json.load(gzip.open(p))
    ms = {m['id']: m for m in d['markets'] if m.get('event') in EVENTS}
    if not ms:
        continue
    for m in ms.values():
        if m.get('nas') is None:
            m['nas'] = (m.get('ybs') or 0.0) if m.get('na') is not None else 0.0
        if m.get('nbs') is None:
            m['nbs'] = (m.get('yas') or 0.0) if m.get('nb') is not None else 0.0
    ex = {}
    for m in d['markets']:
        if m.get('event') in EXACT:
            ex[(EXACT[m['event']], round(float(m['id'].rsplit('-T', 1)[1]), 1))] = m
    frames.append((d['ts'], ms, p, ex))
CLOSE = {}
for fr in frames:
    for m in fr[1].values():
        CLOSE[m['event']] = m['close']

two = lambda m: m.get('yb') is not None and m.get('ya') is not None
mid = lambda m: (m['yb'] + m['ya']) / 2.0
tight = lambda m: two(m) and m['ya'] - m['yb'] <= 0.02 + 1e-9
clampz = lambda p: ND.inv_cdf(min(max(p, 1e-4), 1 - 1e-4))


def anchors(ms, m):
    return sorted((x['strike']['floor'], mid(x)) for x in ms.values()
                  if x['event'] == m['event'] and x['id'] != m['id'] and tight(x))


def fair_B0(ms, ex, m):          # old replay's probit interpolation
    k = m['strike']['floor']
    anc = anchors(ms, m)
    lo = [a for a in anc if a[0] < k - 1e-9]
    hi = [a for a in anc if a[0] > k + 1e-9]
    if not lo or not hi:
        return None
    (kl, pl), (kh, ph) = lo[-1], hi[0]
    zl, zh = clampz(pl), clampz(ph)
    return ND.cdf(zl + (k - kl) / (kh - kl) * (zh - zl))


def fair_A(ms, ex, m):           # linear in probability space
    k = m['strike']['floor']
    anc = anchors(ms, m)
    lo = [a for a in anc if a[0] < k - 1e-9]
    hi = [a for a in anc if a[0] > k + 1e-9]
    if not lo or not hi:
        return None
    (kl, pl), (kh, ph) = lo[-1], hi[0]
    return pl + (k - kl) / (kh - kl) * (ph - pl)


def fair_B(ms, ex, m):           # exact-bucket bridge
    k = round(m['strike']['floor'], 1)
    rung = {round(x['strike']['floor'], 1): x for x in ms.values()
            if x['event'] == m['event'] and x['id'] != m['id'] and tight(x)}
    legs = []
    dn_r, dn_e = rung.get(round(k - 0.1, 1)), ex.get((m['event'], k))
    if dn_r is not None and dn_e is not None and tight(dn_e):
        legs.append(mid(dn_r) - mid(dn_e))
    up_r, up_e = rung.get(round(k + 0.1, 1)), ex.get((m['event'], round(k + 0.1, 1)))
    if up_r is not None and up_e is not None and tight(up_e):
        legs.append(mid(up_r) + mid(up_e))
    if not legs:
        return None
    return min(max(sum(legs) / len(legs), 0.0), 1.0)


def pchip_eval(xs, ys, x):
    """Fritsch-Butland monotone cubic Hermite (scipy PchipInterpolator rule), evaluated at x inside [xs[0], xs[-1]]."""
    n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    dl = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    if n == 2:
        d = [dl[0], dl[0]]
    else:
        d = [0.0] * n
        for i in range(1, n - 1):
            if dl[i - 1] * dl[i] <= 0:
                d[i] = 0.0
            else:
                w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
                d[i] = (w1 + w2) / (w1 / dl[i - 1] + w2 / dl[i])

        def edge(h0, h1, m0, m1):
            e = ((2 * h0 + h1) * m0 - h0 * m1) / (h0 + h1)
            sg = lambda v: (v > 0) - (v < 0)
            if sg(e) != sg(m0):
                e = 0.0
            elif sg(m0) != sg(m1) and abs(e) > abs(3 * m0):
                e = 3 * m0
            return e
        d[0] = edge(h[0], h[1], dl[0], dl[1])
        d[-1] = edge(h[-1], h[-2], dl[-1], dl[-2])
    i = max(j for j in range(n - 1) if xs[j] <= x + 1e-12)
    i = min(i, n - 2)
    t = (x - xs[i]) / h[i]
    h00, h10, h01, h11 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2
    return h00 * ys[i] + h10 * h[i] * d[i] + h01 * ys[i + 1] + h11 * h[i] * d[i + 1]


def fair_C(ms, ex, m):           # monotone cubic through all anchors in probit space
    k = m['strike']['floor']
    anc = anchors(ms, m)
    if not any(a[0] < k - 1e-9 for a in anc) or not any(a[0] > k + 1e-9 for a in anc):
        return None
    xs, ys = [a[0] for a in anc], [clampz(a[1]) for a in anc]
    return ND.cdf(pchip_eval(xs, ys, k))


FAIRS = {'B0': fair_B0, 'A': fair_A, 'B': fair_B, 'C': fair_C}


def fee_per(m, L, q=Q):
    return kfee(CFG, m, L, q, True) / q


# ---------- windows (as the old script)
wins = []
for i in range(len(frames) - 1):
    t0, ms0, _, ex0 = frames[i]
    t1, ms1, _, _ = frames[i + 1]
    if t1 - t0 <= 45 * 60:
        wins.append((t0, ms0, ex0, t1, {k: (v['vol'], v.get('last')) for k, v in ms1.items()}))
t_last, ms_last, _, ex_last = frames[-1]
wins.append((t_last, ms_last, ex_last, max(CLOSE.values()), {'K:' + k: (v[0], v[1]) for k, v in FINAL.items()}))
FINAL_T0 = t_last


def simulate(fair_fn):
    quotes, fills, rows = [], [], []
    for t0, ms0, ex0, t1, after in wins:
        for tid, m in ms0.items():
            if not two(m):
                continue
            f = fair_fn(ms0, ex0, m)
            if f is None:
                continue
            y = outcome(m)
            rows.append((t0, tid, f, mid(m), y, m['event']))
            yb, ya = m['yb'], m['ya']
            late = t0 >= m['close'] - 3 * 3600
            for side in ('Y', 'N'):
                if side == 'Y':
                    cands = ([(r2(yb + 0.01), 0.0, 'inside')] if r2(yb + 0.01) < ya - 1e-9 else []) + [(yb, m['ybs'] or 0.0, 'join')]
                    val = f
                else:
                    nb, na = r2(1 - ya), r2(1 - yb)
                    cands = ([(r2(nb + 0.01), 0.0, 'inside')] if r2(nb + 0.01) < na - 1e-9 else []) + [(nb, m['yas'] or 0.0, 'join')]
                    val = 1 - f
                pick = next(((L, qa, how) for L, qa, how in cands if val - L - fee_per(m, L) >= EDGE - 1e-9), None)
                if pick is None:
                    continue
                L, qa, how = pick
                e = val - L - fee_per(m, L)
                quotes.append((t0, tid, side, L, how, qa, e, late))
                a = after.get(tid)
                if not a or a[1] is None:
                    continue
                dv, last = a[0] - m['vol'], a[1]
                if dv <= 0:
                    continue
                lastt = last if side == 'Y' else r2(1 - last)
                if lastt > L + 1e-9:
                    continue
                through = lastt < L - 1e-9
                strict = math.floor(min(Q, 0.5 * dv - qa) + 1e-9)
                eng = math.floor(min(Q, 0.5 * dv) + 1e-9) if through else strict
                if max(strict, eng) < 1:
                    continue
                res = y if side == 'Y' else 1 - y
                mk = None
                tgt = t1 + 3600
                near = min(frames, key=lambda fr: abs(fr[0] - tgt))
                if abs(near[0] - tgt) <= 20 * 60 and tid in near[1] and two(near[1][tid]) and near[0] < m['close']:
                    mm = mid(near[1][tid])
                    mk = (mm if side == 'Y' else 1 - mm) - L
                for rule, q in (('strict', strict), ('engine', eng)):
                    if q >= 1:
                        fe = kfee(CFG, m, L, q, True)
                        fills.append(dict(rule=rule, t0=t0, t1=t1, tid=tid[2:], side=side, L=L, how=how, qa=qa, dv=dv,
                                          last=last, through=through, q=q, fair=f, edge=e, res=res, fee=fe,
                                          pnl=q * (res - L) - fe, mk=mk, late=late, final=(t0 == FINAL_T0)))
    return quotes, fills, rows


brier = lambda rows, k: sum((r[k] - r[4]) ** 2 for r in rows) / len(rows) if rows else float('nan')
mad = lambda rows: sum(abs(r[2] - r[3]) for r in rows) / len(rows) if rows else float('nan')

print(f'frames {len(frames)} ({iso(frames[0][0])} -> {iso(frames[-1][0])}), windows {len(wins)}, EDGE {EDGE}, Q {Q}')
RES = {name: simulate(fn) for name, fn in FAIRS.items()}

print('\n== Brier filter (own set of each candidate) ==')
print('cand | n | strikes | Brier fair | Brier own mid | diff | mean|fair-mid| | n 3-97c | Brier fair 3-97 | Brier mid 3-97')
for name, (qs, fs, rows) in RES.items():
    inner = [r for r in rows if 0.03 <= r[3] <= 0.97]
    print(f'{name} | {len(rows)} | {len(set(r[1] for r in rows))} | {brier(rows, 2):.4f} | {brier(rows, 3):.4f} | '
          f'{brier(rows, 2) - brier(rows, 3):+.4f} | {100*mad(rows):.2f}c | {len(inner)} | {brier(inner, 2):.4f} | '
          f'{brier(inner, 3):.4f}')

print('\n== per ladder (own set) ==')
for name, (qs, fs, rows) in RES.items():
    for ev in EVENTS:
        rs = [r for r in rows if r[5] == ev]
        if rs:
            print(f'{name} {ev[2:]}: n {len(rs)}, Brier fair {brier(rs, 2):.4f} vs mid {brier(rs, 3):.4f}, '
                  f'mean|f-m| {100*mad(rs):.2f}c')

print('\n== leave one ladder out (own set minus that ladder): Brier fair vs mid ==')
for name, (qs, fs, rows) in RES.items():
    print(f'{name}: ' + '; '.join(f'without {ev[2:]} n {len(rs)} {brier(rs, 2):.4f} vs {brier(rs, 3):.4f}'
                                  for ev in EVENTS for rs in [[r for r in rows if r[5] != ev]]))

print('\n== common sets ==')
key = lambda r: (r[0], r[1])
sets = {n: {key(r): r for r in RES[n][2]} for n in RES}
common = set(sets['B0']) & set(sets['A']) & set(sets['C'])
print(f'B0 & A & C common rows: {len(common)}; own-mid Brier {brier([sets["B0"][k] for k in common], 3):.4f}; ' +
      ', '.join(f'{n} {brier([sets[n][k] for k in common], 2):.4f}' for n in ('B0', 'A', 'C')))
cb = set(sets['B'])
cb0 = cb & set(sets['B0'])
print(f'B rows {len(cb)}; with a B0 fair too: {len(cb0)}; on those: mid {brier([sets["B"][k] for k in cb0], 3):.4f}, '
      f'B {brier([sets["B"][k] for k in cb0], 2):.4f}, B0 {brier([sets["B0"][k] for k in cb0], 2):.4f}, '
      f'A {brier([sets["A"][k] for k in cb0 if k in sets["A"]], 2):.4f}, C {brier([sets["C"][k] for k in cb0 if k in sets["C"]], 2):.4f}')
print('B rows by strike: ' + ', '.join(f'{t[2:]} x{sum(1 for k in cb if k[1] == t)}' for t in sorted(set(k[1] for k in cb))))

print('\n== maker replay ==')
for name, (qs, fs, rows) in RES.items():
    for rule in ('strict', 'engine'):
        F = [x for x in fs if x['rule'] == rule]
        lots = sum(x['q'] for x in F)
        pnl = sum(x['pnl'] for x in F)
        fees = sum(x['fee'] for x in F)
        mkl = sum(x['q'] for x in F if x['mk'] is not None)
        mks = sum(x['mk'] * x['q'] for x in F if x['mk'] is not None)
        late = [x for x in F if x['late']]
        print(f'{name} [{rule}] quotes {len(qs)}, fills {len(F)}, lots {lots}, net ${pnl:.2f} (fees ${fees:.2f}), per lot '
              f'{100*pnl/lots if lots else 0:.2f}c, edge@fill {100*sum(x["edge"]*x["q"] for x in F)/lots if lots else 0:.2f}c, '
              f'60m markout {100*mks/mkl if mkl else float("nan"):.2f}c on {mkl} lots; late fills {len(late)} '
              f'${sum(x["pnl"] for x in late):.2f}')
    agg = {}
    for x in fs:
        if x['rule'] == 'strict':
            a = agg.setdefault((x['tid'], x['side']), [0, 0, 0.0, x['res']])
            a[0] += 1; a[1] += x['q']; a[2] += x['pnl']
    print(f'  {name} strict by strike/side: ' + '; '.join(f'{k[0]} {k[1]} {v[0]}f/{v[1]}l ${v[2]:+.2f} (won {v[3]})'
                                                     for k, v in sorted(agg.items())))
    for ev in EVENTS:
        s = [v for k, v in agg.items() if k[0].startswith(ev[2:] + '-')]
        print(f'  {name} strict {ev[2:]}: fills {sum(v[0] for v in s)}, lots {sum(v[1] for v in s)}, '
              f'pnl ${sum(v[2] for v in s):+.2f}')

if '--fills' in ARGS:
    n = ARGS[ARGS.index('--fills') + 1]
    print(f'\n{n} strict fills: window | ticker | side | how | L | q_ahead | dvol | last | qty | fair | edge | res | pnl | mk60')
    for x in RES[n][1]:
        if x['rule'] == 'strict':
            print(f"{iso(x['t0'])}->{iso(x['t1'])} | {x['tid']} | {x['side']} | {x['how']} | {x['L']:.2f} | {x['qa']:.0f} | "
                  f"{x['dv']:.0f} | {x['last']:.2f} | {x['q']} | {x['fair']:.3f} | {100*x['edge']:.1f}c | {x['res']} | "
                  f"{x['pnl']:+.2f} | {'' if x['mk'] is None else f'{100*x[chr(109)+chr(107)]:+.1f}c'}")
if '--rows' in ARGS:
    n = ARGS[ARGS.index('--rows') + 1]
    print(f'\n{n} rows: snapshot | ticker | fair | own mid | outcome')
    for r in RES[n][2]:
        print(f'{iso(r[0])} | {r[1][2:]} | {r[2]:.4f} | {r[3]:.3f} | {r[4]}')
