# CPI-ladder maker replay (P5 shortlist idea 1: fair-anchored post-only maker on front-month CPI threshold ladders,
# last ~36 h to close). Read-only on data/. Replays a hypothetical maker over the fund's own engine snapshots of the
# Nov 2026 ladders (KXCPI / KXCPICORE / KXCPIYOY / KXCPICOREYOY-26NOV), scores every simulated fill at settlement.
#
# Usage (repo root):  python3 pods/P5/research/cpi_ladder_replay.py [--edge 0.02] [--q 25] [--table] [--fills]
#   --table  prints the full per-strike x per-snapshot table (bid/ask, sizes, dvol to next snap, where `last` landed)
#   --fills  prints every simulated fill
#
# Inputs
#   data/snaps/2026-12-09/*.json.gz, data/snaps/2026-12-10/*.json.gz (engine top-of-book snapshots, ~30 min apart).
#   engine/runner._compact drops nbs/nas; we restore them as P4's zerofill_replay.py does (NO bid size = YES ask size).
#   FINAL below: lifetime volume, last trade and result after close, read with the public Kalshi get_market tool at
#   2026-12-10T19:51:57Z-19:52:11Z. Used for (a) the 13:16Z -> close window (no snapshot after close lists these
#   markets) and (b) the outcome. Strikes not in FINAL get the outcome from the print (headline MoM -0.1, core MoM 0.2,
#   YoY 3.7, core YoY 2.9) and have no last-window volume.
#
# Pre-declared rules (written before looking at any fill result)
#   FAIR  For strike k of a "greater than" ladder: anchors = the OTHER strikes of the same ladder in the same snapshot with
#         a two-sided book and spread <= 2c (MACRO-007's anchor rule). lo/hi = nearest anchor strictly below / above k.
#         fair = Phi( z_lo + (k-lo)/(hi-lo) * (z_hi - z_lo) ), z = Phi^-1(anchor mid). Probit interpolation between the two
#         neighbours: exact if the outcome is normal, monotone by construction (lies between the neighbour mids), and the
#         strike's own book is never used. No anchor on a side -> no fair, no quote.
#   QUOTE At every snapshot t, for each strike with a two-sided own book and a fair, per side choose the most aggressive
#         post-only price with edge >= EDGE (default 2c) AFTER the maker fee (engine/fees.py, fee(L, Q)/Q, Q=25):
#           YES bid: 1c inside (yb+1c, only if < ya; q_ahead 0), else join yb (q_ahead = ybs).
#           NO  bid: 1c inside (1-ya+1c, only if < 1-yb; q_ahead 0), else join 1-ya (q_ahead = yas = displayed NO bid).
#         edge YES = fair - L - fee/Q;  edge NO = (1-fair) - L - fee/Q.  The order lives one window (t -> next snap) and
#         is re-posted with a fresh queue at the next snap (as the bots' re-posts do).
#   FILL  Window = consecutive snapshots <= 45 min apart, plus the last pre-close snapshot -> close (FINAL).
#         dvol = lifetime vol(t+1) - vol(t). The window's prints REACHED the quote only if last(t+1) is at or through it
#         (YES bid at L: last <= L; NO bid at L: last >= 1-L) and dvol > 0.
#         STRICT (primary): fill = floor(min(Q, 0.5*dvol - q_ahead)) if >= 1, for at AND through prints (we do not know
#           how much of dvol traded at/through our price, so all of it is credited, at the engine's 50% print fraction,
#           and the displayed queue is always paid first).
#         ENGINE-LIKE (upper bound): prints through L fill directly (engine/broker.py process_resting): if last(t+1) is
#           strictly through, fill = floor(min(Q, 0.5*dvol)).
#         Both credit the whole window's volume to our side; the census showed that is an upper bound on side.
#   SCORE P&L at settlement = qty*(outcome - L) - maker fee (YES), qty*((1-outcome) - L) - fee (NO). Markout 60 min =
#         mid of the snapshot nearest fill_time+60 min (within 20 min, before close) minus L (in the side's token);
#         fill_time = window end. Fills in windows starting within 3 h of the ladder's close are tagged LATE (the
#         release-adverse run-up; the ladders close 13:25/13:29Z, before the 13:30Z print, so nothing fills 13:25-15:30Z).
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
CONTROL = '--control' in ARGS   # capacity control: no fair, quote every strike both sides (edge column = vs fair anyway)
EVENTS = ('K:KXCPI-26NOV', 'K:KXCPICORE-26NOV', 'K:KXCPIYOY-26NOV', 'K:KXCPICOREYOY-26NOV')
PRINT = {'K:KXCPI-26NOV': -0.1, 'K:KXCPICORE-26NOV': 0.2, 'K:KXCPIYOY-26NOV': 3.7, 'K:KXCPICOREYOY-26NOV': 2.9}
# ticker: (lifetime volume_fp, last_price, result) from get_market, fetched 2026-12-10T19:51:57-19:52:11Z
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


# ---------- load frames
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
    frames.append((d['ts'], ms, p))
CLOSE = {}
for _, ms, _ in frames:
    for m in ms.values():
        CLOSE[m['event']] = m['close']

two = lambda m: m.get('yb') is not None and m.get('ya') is not None
mid = lambda m: (m['yb'] + m['ya']) / 2.0


def fair_of(ms, m):
    k = m['strike']['floor']
    anc = sorted((x['strike']['floor'], mid(x)) for x in ms.values()
                 if x['event'] == m['event'] and x['id'] != m['id'] and two(x) and x['ya'] - x['yb'] <= 0.02 + 1e-9)
    lo = [a for a in anc if a[0] < k - 1e-9]
    hi = [a for a in anc if a[0] > k + 1e-9]
    if not lo or not hi:
        return None
    (kl, pl), (kh, ph) = lo[-1], hi[0]
    zl, zh = ND.inv_cdf(min(max(pl, 1e-4), 1 - 1e-4)), ND.inv_cdf(min(max(ph, 1e-4), 1 - 1e-4))
    return ND.cdf(zl + (k - kl) / (kh - kl) * (zh - zl))


def fee_per(m, L, q=Q):
    return kfee(CFG, m, L, q, True) / q


# ---------- windows: (t0, ms0, t1, after-state per ticker: (vol, last) or None, ms1 or None)
wins = []
for i in range(len(frames) - 1):
    t0, ms0, _ = frames[i]
    t1, ms1, _ = frames[i + 1]
    if t1 - t0 <= 45 * 60:
        wins.append((t0, ms0, t1, {k: (v['vol'], v.get('last')) for k, v in ms1.items()}, ms1))
t_last, ms_last, _ = frames[-1]
wins.append((t_last, ms_last, max(CLOSE.values()),
             {'K:' + k: (v[0], v[1]) for k, v in FINAL.items()}, None))   # last snapshot -> close
FINAL_T0 = t_last

# ---------- per strike x snapshot table
if '--table' in ARGS:
    print('ticker | snap | yb x ybs | ya x yas | last | vol | dvol->next | last(next) vs touch | fair')
    for t0, ms0, t1, after, _ in wins:
        for mid_ in sorted(ms0, key=lambda x: (ms0[x]['event'], ms0[x]['strike']['floor'])):
            m = ms0[mid_]
            a = after.get(mid_)
            dv = (a[0] - m['vol']) if a else None
            where = ''
            if a and dv and dv > 0 and a[1] is not None:
                l = a[1]
                if m.get('yb') is not None and l < m['yb'] - 1e-9: where = 'through bid'
                elif m.get('yb') is not None and abs(l - m['yb']) < 1e-9: where = 'at bid'
                elif m.get('ya') is not None and l > m['ya'] + 1e-9: where = 'through ask'
                elif m.get('ya') is not None and abs(l - m['ya']) < 1e-9: where = 'at ask'
                else: where = 'inside/one-sided'
            f = fair_of(ms0, m) if two(m) else None
            print(f"{mid_[2:]} | {iso(t0)} | {m.get('yb')} x {m.get('ybs')} | {m.get('ya')} x {m.get('yas')} | "
                  f"{m.get('last')} | {m['vol']:.0f} | {'' if dv is None else f'{dv:.0f}'} | {where} | "
                  f"{'' if f is None else f'{f:.3f}'}")

# ---------- simulate
quotes, fills, fair_rows = [], [], []
for t0, ms0, t1, after, ms1 in wins:
    for tid, m in ms0.items():
        if not two(m):
            continue
        f = fair_of(ms0, m)
        if f is None:
            continue
        y = outcome(m)
        fair_rows.append((t0, tid, f, mid(m), y))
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
            if CONTROL:    # fair-free control: always quote both sides at the best post-only price, own mid in 3-97c
                pick = cands[0] if 0.03 <= mid(m) <= 0.97 else None
            else:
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
            lastt = last if side == 'Y' else r2(1 - last)          # print price in our token
            if lastt > L + 1e-9:
                continue                                             # did not reach our price
            through = lastt < L - 1e-9
            strict = math.floor(min(Q, 0.5 * dv - qa) + 1e-9)
            eng = math.floor(min(Q, 0.5 * dv) + 1e-9) if through else strict
            if max(strict, eng) < 1:
                continue
            res = y if side == 'Y' else 1 - y
            # 60-min markout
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
                                      pnl=q * (res - L) - fe, mk=mk, late=late, final=(t0 == FINAL_T0),
                                      maker_fee=bool(m['fee'][2])))

# ---------- report
print(f'frames {len(frames)} ({iso(frames[0][0])} -> {iso(frames[-1][0])}), windows {len(wins)} (incl. final '
      f'{iso(FINAL_T0)} -> close), EDGE {EDGE}, Q {Q}')
nq = len(quotes)
print(f'quotes posted (strike x side x snapshot): {nq}; inside {sum(q[4]=="inside" for q in quotes)}, '
      f'join {sum(q[4]=="join" for q in quotes)}; late(<3h) {sum(q[7] for q in quotes)}')
by = {}
for q in quotes:
    by.setdefault((q[1][2:], q[2]), []).append(q)
print('quotes by strike/side: ' + '; '.join(f'{k[0]} {k[1]} x{len(v)} (edge med {sorted(x[6] for x in v)[len(v)//2]*100:.1f}c)'
                                            for k, v in sorted(by.items())))
for rule in ('strict', 'engine'):
    F = [x for x in fills if x['rule'] == rule]
    for lab, sel in (('all', F), ('early (>3h to close)', [x for x in F if not x['late']]),
                     ('late (<3h to close)', [x for x in F if x['late']]),
                     ('  of which final 13:16->close', [x for x in F if x['final']])):
        lots = sum(x['q'] for x in sel)
        pnl = sum(x['pnl'] for x in sel)
        fees = sum(x['fee'] for x in sel)
        mks = [x['mk'] * x['q'] for x in sel if x['mk'] is not None]
        mkl = sum(x['q'] for x in sel if x['mk'] is not None)
        print(f'[{rule}] {lab}: fills {len(sel)}, lots {lots}, net P&L ${pnl:.2f} (fees ${fees:.2f}), '
              f'per lot {100*pnl/lots if lots else 0:.2f}c, edge@fill {100*sum(x["edge"]*x["q"] for x in sel)/lots if lots else 0:.2f}c, '
              f'60m markout {100*sum(mks)/mkl if mkl else float("nan"):.2f}c on {mkl} lots')
agg = {}
for x in fills:
    if x['rule'] == 'strict':
        a = agg.setdefault((x['tid'], x['side']), [0, 0, 0.0, 0.0, x['res']])
        a[0] += 1; a[1] += x['q']; a[2] += x['pnl']; a[3] += x['edge'] * x['q']
print('[strict] by strike/side: ' + '; '.join(f'{k[0]} {k[1]} fills {v[0]} lots {v[1]} pnl ${v[2]:+.2f} '
                                              f'(edge@fill {100*v[3]/v[1]:.1f}c, side won {v[4]})' for k, v in sorted(agg.items())))
for ev in EVENTS:
    s = [v for k, v in agg.items() if k[0].startswith(ev[2:] + '-')]
    print(f'[strict] {ev[2:]}: fills {sum(v[0] for v in s)}, lots {sum(v[1] for v in s)}, pnl ${sum(v[2] for v in s):+.2f}')
if '--fills' in ARGS:
    print('rule | window | ticker | side | how | L | q_ahead | dvol | last(t+1) | at/through | qty | fair | edge | res | fee | pnl | mk60 | late')
    for x in fills:
        print(f"{x['rule']} | {iso(x['t0'])}->{iso(x['t1'])} | {x['tid']} | {x['side']} | {x['how']} | {x['L']:.2f} | "
              f"{x['qa']:.0f} | {x['dv']:.0f} | {x['last']:.2f} | {'thru' if x['through'] else 'at'} | {x['q']} | "
              f"{x['fair']:.3f} | {100*x['edge']:.1f}c | {x['res']} | {x['fee']:.2f} | {x['pnl']:+.2f} | "
              f"{'' if x['mk'] is None else f'{100*x[chr(109)+chr(107)]:+.1f}c'} | {'L' if x['late'] else ''}")

# ---------- tape cross-check: the one ladder strike with a real taker-side tape (data/episodes, partial slices)
TAPE = {}
for day in ('2026-12-09', '2026-12-10'):
    for l in gzip.open(f'data/episodes/{day}/steps.jsonl.gz', 'rt'):
        for t in json.loads(l)['trades']:
            TAPE.setdefault(t['t'], set()).add((t['ts'], t['yp'], t['n'], t['side']))
print('tape cross-check (engine rule on real prints: taker side, price, 0.5 x n, queue paid by at-prints first):')
for x in [x for x in fills if x['rule'] == 'strict' and x['tid'] in TAPE]:
    pr = sorted(p for p in TAPE[x['tid']] if x['t0'] < p[0] <= x['t1'])
    tot = sum(p[2] for p in pr)
    qa, got = x['qa'], 0.0
    for ts_, yp, n, s in pr:
        px = yp if x['side'] == 'Y' else r2(1 - yp)
        if s != ('no' if x['side'] == 'Y' else 'yes') or px > x['L'] + 1e-9:
            continue
        av = 0.5 * n
        if abs(px - x['L']) < 1e-9:
            use = min(qa, av); qa -= use; av -= use
        got += av
    print(f"  {x['tid']} {x['side']} @{x['L']:.2f} {iso(x['t0'])}->{iso(x['t1'])}: snapshot rule {x['q']} lots; tape "
          f"{len(pr)} prints / {tot:.0f} lots (window dvol {x['dv']:.0f}) -> engine fill {math.floor(min(Q, got) + 1e-9)} lots")

# ---------- does the fair carry information? (independent of fills)
def brier(rows, k):
    return sum((r[k] - r[4]) ** 2 for r in rows) / len(rows)
inner = [r for r in fair_rows if 0.03 <= r[3] <= 0.97]
print(f'fair vs own mid, all strike-snapshots with a fair (n {len(fair_rows)}): Brier fair {brier(fair_rows, 2):.4f} vs mid {brier(fair_rows, 3):.4f}')
print(f'  own mid in 3-97c (n {len(inner)}): Brier fair {brier(inner, 2):.4f} vs mid {brier(inner, 3):.4f}')
sig = [r for r in fair_rows if abs(r[2] - r[3]) >= 0.02]
if sig:
    g = sum((r[4] - r[3]) * (1 if r[2] > r[3] else -1) for r in sig) / len(sig)
    print(f'  |fair - mid| >= 2c (n {len(sig)}, {len(set(r[1] for r in sig))} strikes): mean (outcome - mid) in the fair\'s '
          f'direction {100*g:+.2f}c per contract (gross, mid fill, no fee)')
    for tid in sorted(set(r[1] for r in sig)):
        rs = [r for r in sig if r[1] == tid]
        print(f'    {tid[2:]}: n {len(rs)}, fair-mid med {100*sorted(r[2]-r[3] for r in rs)[len(rs)//2]:+.1f}c, '
              f'outcome {rs[0][4]}, mean signed gain {100*sum((r[4]-r[3])*(1 if r[2]>r[3] else -1) for r in rs)/len(rs):+.1f}c')
