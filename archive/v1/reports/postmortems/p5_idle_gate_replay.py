"""P5 idle post-mortems (CRO, 2026-12-15 bell B): gate funnel for P5-02/03/04/06/08 over every recorded slow-tick
frame in data/snaps (12-09 01:36Z .. 12-15 00:21Z). Read-only. Each frame's markets are wrapped in engine.model.Market
and passed to each bot's OWN gate functions; the loops around them mirror on_tick with no positions/resting orders.
Extends pods/P5/research/duty_gates.py (which stopped at 12-11 01:28Z) to the whole life of the bots.
Limits: frames are ~30 min apart (bots ran on 2-min fast ticks); a frame keeps only markets with vol24 > 0 or held/
resting/watched by some bot; no frames 12-11 17:07Z .. 12-13 06:00Z (engine outage).
Run from the repo root: python3 reports/postmortems/p5_idle_gate_replay.py"""
import collections, datetime as dt, glob, gzip, json, sys
from types import SimpleNamespace as NS

sys.path.insert(0, '.')
from engine.model import Market
from engine.fees import fee as _fee
from strategies.p5_macro.p5_fed_identity import FedIdentity
from strategies.p5_macro.p5_infl_tail_premium import InflTailPremium
from strategies.p5_macro.p5_ladder_band_maker import LadderBandMaker
from strategies.p5_macro.p5_gas_weekly_final import GasWeeklyFinal
from strategies.p5_macro.p5_cpi_combo_maker_m1 import CpiComboMaker

iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%m-%dT%H:%MZ')
SEAT, DIED = 1796781370.67, 1797292878.90


def bot(cls, **over):
    s = cls.__new__(cls)
    s.p = NS(**{**cls.PARAMS, **over})
    return s


def ctx_for(now, markets, equity):
    by = {m.id: m for m in markets}
    return NS(now=now, equity=equity, positions={}, resting=[],
              limits=NS(blocked=False, market_loss=500.0, subject_loss=1500.0),
              get=by.get, subject=lambda m: m.event, pos=lambda t: 0.0,
              fee=lambda mid, px, q, maker=False: _fee({}, by.get(mid), px, q, maker),
              cost_per=lambda mid, px, maker=False: px + _fee({}, by.get(mid), px, 100, maker) / 100.0)


frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    if SEAT - 3600 <= d['ts'] <= DIED + 1800:
        frames.append((d['ts'], [Market(m) for m in d['markets']]))
frames.sort(key=lambda x: x[0])
print(f'frames {len(frames)} {iso(frames[0][0])}..{iso(frames[-1][0])}')

# ------------------------------------------------------------------ P5-02 Fed identity ($2,500 Rookie equity)
fed = bot(FedIdentity)
fed_dx = bot(FedIdentity, min_net=-1.0, min_qty=1)
fed_dx2 = bot(FedIdentity, min_net=-1.0, min_qty=1, min_px=0.0, max_px=1.0)
C = collections.Counter(); fed_best = []; fed_best2 = []; fed_events = {}
for now, ms in frames:
    ctx = ctx_for(now, ms, 2500.0)
    ladders, books = {}, {}
    for m in ms:
        if m.series in ('KXFED', 'KXFEDDECISION') and m.close:
            fed_events.setdefault(m.event, m.close)
        key = fed.meeting(m)
        if key is None or m.close is None:
            continue
        left = m.close - now
        if left < fed.p.min_left_s or left > fed.p.max_days * 86400:
            continue
        s = m.strike or {}
        if m.series == fed.p.ladder and s.get('type') in ('greater', 'greater_or_equal') and s.get('floor') is not None:
            ladders.setdefault(key, []).append(m)
        elif m.series == fed.p.buckets:
            books.setdefault(key, []).append(m)
    for key in sorted(ladders):
        C['meeting-frames in window'] += 1
        C['last in-window frame ' + key] = iso(now)
        bk = fed.parse_buckets(books.get(key) or [])
        if bk is None:
            C['buckets do not parse'] += 1; continue
        u = fed.infer_upper(ctx, ladders[key], bk)
        if u is None:
            C['U not inferred'] += 1; continue
        C[f'U={u}'] += 1
        for lm in sorted(ladders[key], key=lambda x: x.strike['floor']):
            ys = fed.mapped(lm.strike['floor'], u, bk)
            if ys is None:
                continue
            C['mapped strike-frames'] += 1
            if fed.best_basket(ctx, lm, bk, ys, set()) is not None:
                C['PASS'] += 1
            if fed_dx.best_basket(ctx, lm, bk, ys, set()) is not None:
                C['basket with every leg 2-98c (any net)'] += 1
            dx2 = fed_dx2.best_basket(ctx, lm, bk, ys, set())
            if dx2 is not None:
                fed_best2.append((round(dx2[0], 4), iso(now), lm.id[2:], [(mk.id[2:], sd, px) for mk, sd, px, _ in dx2[2]]))
print('\n== P5-02', dict(C))
print('  KXFED/KXFEDDECISION events in archive (close):', {e[2:]: iso(c) for e, c in sorted(fed_events.items())})
if fed_best2:
    nets = sorted(b[0] for b in fed_best2)
    print(f'  any-price baskets: n {len(nets)} max {nets[-1]:+.4f} median {nets[len(nets)//2]:+.4f}')
    print('  best:', max(fed_best2))

# ------------------------------------------------------------------ P5-03 gas weekly final ($2,500)
gas = bot(GasWeeklyFinal)
gas_lo = bot(GasWeeklyFinal, min_px=0.0, max_px=1.0, min_edge=-1.0)
hist = {}; G = collections.Counter(); gas_rows = []; gas_best = None; gas_events = {}
for now, ms in frames:
    events = {}
    for m in ms:
        s = m.strike or {}
        if m.series == gas.p.series and m.close and s.get('type') in ('greater', 'greater_or_equal') and s.get('floor') is not None:
            events.setdefault(m.event, []).append(m)
    for ev, lad in events.items():
        gas_events[ev] = min(x.close for x in lad)
    for ev in list(hist):
        if ev not in events:
            del hist[ev]
    day = dt.datetime.fromtimestamp(now, dt.timezone.utc).strftime('%Y-%m-%d')
    for ev in events:
        lv = gas.level(sorted(events[ev], key=lambda x: x.strike['floor']))
        if lv is not None:
            hist.setdefault(ev, {})[day] = round(lv, 4)
    ctx = ctx_for(now, ms, 2500.0)
    for ev in sorted(events):
        lad = sorted(events[ev], key=lambda x: x.strike['floor'])
        close = min(m.close for m in lad)
        left_h = (close - now) / 3600.0
        if left_h > gas.p.window_h or left_h * 60 < gas.p.min_left_min:
            continue
        G['frames in final 18 h'] += 1
        c = gas.level(lad)
        twos = [m for m in lad if m.yb is not None and m.ya is not None and m.ya - m.yb <= gas.p.anchor_spread]
        if c is None:
            G['level None'] += 1
            gas_rows.append((iso(now), ev[2:], round(left_h, 1), 'level None', f'{len(lad)} strikes, {len(twos)} two-sided<=6c: ' +
                             ' '.join(f"{m.strike['floor']:.3f}:{m.yb}/{m.ya}" for m in lad)))
            continue
        band = gas.band(hist.get(ev) or {})
        outside = 0
        for m in lad:
            k = m.strike['floor']
            if k < c - band:
                side, fair = 'Y', 1 - gas.p.eps
            elif k > c + band:
                side, fair = 'N', gas.p.eps
            else:
                continue
            outside += 1
            px, sz = m.ask(side), m.ask_size(side)
            if px is None or not sz:
                G['outside-band strike: no ask'] += 1; continue
            p_side = fair if side == 'Y' else 1 - fair
            e = p_side - ctx.cost_per(m.id, px)
            if gas_best is None or e > gas_best[0]:
                gas_best = (round(e, 4), iso(now), m.id[2:], side, px)
            if px < gas.p.min_px or px > gas.p.max_px:
                G['outside-band strike: ask outside 3-97c'] += 1; continue
            if e < gas.p.min_edge:
                G['edge < 2c'] += 1; continue
            G['PASS'] += 1
        gas_rows.append((iso(now), ev[2:], round(left_h, 1), f'level {c:.4f} band {band:.3f}', f'{outside} strikes outside band'))
print('\n== P5-03', dict(G))
print('  KXAAAGASW events seen (close):', {e[2:]: iso(c) for e, c in sorted(gas_events.items())})
for r in gas_rows:
    print('  ', r)
print('  best edge after fee on any outside-band strike, any price:', gas_best)

# ------------------------------------------------------------------ P5-04 infl tail premium ($5,000 Rookie)
infl = bot(InflTailPremium)
I = collections.Counter(); infl_best = {}; infl_ev = {}
for now, ms in frames:
    ctx = ctx_for(now, ms, 5000.0)
    events = {}
    for m in ms:
        s = m.strike or {}
        if m.series in set(infl.p.series) and m.close is not None and s.get('type') in ('greater', 'greater_or_equal') and s.get('floor') is not None:
            events.setdefault(m.event, []).append(m)
    for ev in sorted(events):
        lad = sorted(events[ev], key=lambda x: x.strike['floor'])
        close = min(m.close for m in lad)
        infl_ev[ev[2:]] = iso(close)
        days = (close - now) / 86400.0
        if days < infl.p.min_days or days > infl.p.max_days:
            continue
        I[(ev[2:], 'event-frames in window')] += 1
        centre, half = infl.centre(lad)
        if centre is None:
            I[(ev[2:], 'centre None')] += 1; continue
        gate = infl.p.gate_yoy if 'YOY' in (lad[0].series or '') else infl.p.gate_mom
        for m in lad:
            if m.yb is None or m.ya is None or m.na is None:
                continue
            ymid = 0.5 * (m.yb + m.ya)
            if not (infl.p.lo <= ymid <= infl.p.hi):
                continue
            I[(ev[2:], 'strike-frames 3-15c')] += 1
            dist = m.strike['floor'] + half - centre
            if ev[2:] not in infl_best or dist > infl_best[ev[2:]][0]:
                infl_best[ev[2:]] = (round(dist, 3), gate, iso(now), m.id[2:], f'{m.yb}/{m.ya}', round(centre, 3))
            if dist < gate:
                continue
            I[(ev[2:], 'past gate')] += 1
            px = min(round(1.0 - m.ya, 2), round(m.na - 0.01, 2))
            qty = int(min(infl.p.qty, 25.0 / px, 75.0 / px))
            I[(ev[2:], f'qty>=min_qty at $5k' if qty >= infl.p.min_qty else 'qty<min_qty')] += 1
print('\n== P5-04')
for k, v in sorted(I.items()):
    print('  ', k, v)
print('  closest approach (thr+half-centre, gate, frame, strike, yb/ya, centre):')
for k, v in sorted(infl_best.items()):
    print('    ', k, v)
print('  CPI events and closes:', infl_ev)

# ------------------------------------------------------------------ P5-06 ladder band maker ($2,500)
band = bot(LadderBandMaker)
B = collections.Counter(); band_ev = {}; thin_examples = []
for now, ms in frames:
    ctx = ctx_for(now, ms, 2500.0)
    events = {}
    for m in ms:
        if m.series in set(band.p.series) and m.close is not None and band.threshold(m) is not None:
            events.setdefault(m.event, []).append(m)
    for ev in sorted(events):
        evms = events[ev]
        close = min(m.close for m in evms)
        band_ev[ev[2:]] = (iso(close), iso(close - band.p.max_days * 86400))
        left = close - now
        if left < band.p.stop_h * 3600 or left > band.p.max_days * 86400:
            continue
        B[(ev[2:], 'event-frames in window')] += 1
        lad = sorted(evms, key=band.threshold)
        B[(ev[2:], 'rungs')] += len(lad)
        tight = [m for m in lad if m.yb is not None and m.ya is not None and m.ya - m.yb <= band.p.anchor_spread]
        thin = [m for m in lad if (m.ya or 1.0) - (m.yb or 0.0) >= band.p.thin_spread]
        B[(ev[2:], 'tight <=2c')] += len(tight)
        B[(ev[2:], 'thin >=3c')] += len(thin)
        tid = {m.id for m in tight}
        for i, m in enumerate(lad):
            if m in thin and 0 < i < len(lad) - 1:
                nb = (lad[i - 1].id in tid, lad[i + 1].id in tid)
                B[(ev[2:], 'thin interior rungs, both neighbours tight' if all(nb) else 'thin interior rungs, a neighbour not tight')] += 1
                if all(nb):
                    thin_examples.append((iso(now), m.id[2:], m.yb, m.ya, lad[i - 1].yb, lad[i - 1].ya, lad[i + 1].yb, lad[i + 1].ya))
        plan = band.plan_event(ctx, evms)
        B[(ev[2:], 'planned')] += len(plan)
        B[(ev[2:], 'planned with entry quote')] += sum(1 for v in plan.values() if v[1] is not None or v[2] is not None)
print('\n== P5-06')
for k, v in sorted(B.items()):
    print('  ', k, v)
print('  thin rungs with two tight neighbours (frame, rung, yb, ya, prev yb/ya, next yb/ya):')
for r in thin_examples:
    print('    ', r)
print('  events in archive (close, enters 14-d window):')
for k, v in sorted(band_ev.items()):
    print('    ', k, v)

# ------------------------------------------------------------------ P5-08 combo maker m1 ($2,500)
cm = bot(CpiComboMaker)
Q = collections.Counter(); combo_ev = {}; prints = []
prev = {}
for now, ms in frames:
    ctx = ctx_for(now, ms, 2500.0)
    combos, head, core = {}, {}, {}
    for m in ms:
        key = cm.month(m)
        if key is None:
            continue
        if m.series == cm.p.combo:
            combos.setdefault(key, []).append(m)
        elif m.series == cm.p.head:
            head.setdefault(key, []).append(m)
        elif m.series == cm.p.core:
            core.setdefault(key, []).append(m)
    for key, cells in combos.items():
        close = min(m.close or 0 for m in cells)
        combo_ev[key] = iso(close)
        left = close - now
        if left <= cm.p.stop_min * 60 or left > cm.p.max_days * 86400:
            continue
        Q[(key, 'frames quotable')] += 1
        grid = cm.parse(cells)
        ph, pc = cm.ladder(head.get(key) or []), cm.ladder(core.get(key) or [])
        if grid is None or ph is None or pc is None:
            Q[(key, 'grid/ladder None')] += 1; continue
        for m in cells:
            bd = cm.band(m.id, grid, ph, pc)
            if bd is None:
                continue
            lo, hi, _ = bd
            bid = int((lo - cm.p.edge) * 100 + 1e-9) / 100.0
            if m.ya is not None:
                bid = min(bid, round(m.ya - 0.01, 2))
            ask = -int(-(hi + cm.p.edge) * 100 + 1e-9) / 100.0
            if m.yb is not None:
                ask = max(ask, round(m.yb + 0.01, 2))
            q_bid = bid >= cm.p.min_px and (m.yb is None or bid > m.yb + 1e-9)
            q_ask = ask <= cm.p.max_px and (m.ya is None or ask < m.ya - 1e-9)
            Q[(key, 'cell-frames with a quote')] += int(q_bid or q_ask)
            pv = prev.get(m.id)
            if pv is not None and (m.vol or 0) > pv[0] + 1e-9:
                dv = round((m.vol or 0) - pv[0], 2)
                prints.append((iso(now), m.id[2:], dv, m.last, pv[1], pv[2]))
            prev[m.id] = (m.vol or 0, bid if q_bid else None, ask if q_ask else None)
print('\n== P5-08')
for k, v in sorted(Q.items()):
    print('  ', k, v)
print('  combo events in archive (close):', combo_ev)
print('  cell volume increases between quotable frames (frame, cell, dvol, last, prior-frame bot bid, prior-frame bot ask):')
for r in prints:
    print('    ', r)
