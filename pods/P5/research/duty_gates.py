# Gate funnel for P5's bots that never sent an order (P5-02, P5-03, P5-04, P5-06), companion to duty.py.
# Read-only: reads snaps/*.json.gz from a scratch bare clone of the data branch (dh/); never touches ./data.
# Each frame's markets are wrapped in engine.model.Market and passed to the bot's OWN gate functions
# (FedIdentity.parse_buckets/infer_upper/mapped/best_basket, InflTailPremium.centre, LadderBandMaker.plan_event);
# the per-frame loops around them mirror each bot's on_tick, with no positions and no resting orders.
# Usage: cd <scratch dir holding dh/>; python3 <repo>/pods/P5/research/duty_gates.py <repo root>
import collections, datetime as dt, gzip, json, subprocess, sys
from types import SimpleNamespace as NS

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else '.')
from engine.model import Market
from engine.fees import fee as _fee
from strategies.p5_macro.p5_fed_identity import FedIdentity
from strategies.p5_macro.p5_infl_tail_premium import InflTailPremium
from strategies.p5_macro.p5_ladder_band_maker import LadderBandMaker
from strategies.p5_macro.p5_gas_weekly_final import GasWeeklyFinal


def git(*a, text=True):
    return subprocess.run(['git', '-C', 'dh', *a], capture_output=True, text=text).stdout


def bot(cls, **over):
    s = cls.__new__(cls)
    s.p = NS(**{**cls.PARAMS, **over})
    return s


def ctx_for(now, markets, equity):
    by = {m.id: m for m in markets}
    return NS(now=now, equity=equity, positions={}, resting=[],
              limits=NS(blocked=False, market_loss=500.0, subject_loss=1500.0),
              get=by.get, subject=lambda m: m.event,
              fee=lambda mid, px, q, maker=False: _fee({}, by.get(mid), px, q, maker),
              cost_per=lambda mid, px, maker=False: px + _fee({}, by.get(mid), px, 100, maker) / 100.0)


fed = bot(FedIdentity)
fed_dx = bot(FedIdentity, min_net=-1.0, min_qty=1)                          # dx: best net even below the bar
fed_dx2 = bot(FedIdentity, min_net=-1.0, min_qty=1, min_px=0.0, max_px=1.0)  # dx2: also allow legs at <2c / >98c
infl, band, gas = bot(InflTailPremium), bot(LadderBandMaker), bot(GasWeeklyFinal)
files = sorted(git('ls-tree', '--name-only', '-r', 'data', 'snaps/').split())
C = collections.Counter()
fed_best, fed_best2, gas_left = [], [], []
fed_u, infl_rows, band_rows = collections.Counter(), collections.Counter(), collections.Counter()
first = last = None
for f in files:
    d = json.loads(gzip.decompress(git('show', 'data:' + f, text=False)))
    now = d['ts']
    first = first or now
    last = now
    ms = [Market(m) for m in d['markets']]
    C['frames'] += 1
    # ---- P5-02 Fed identity (taker baskets)
    ladders, books = {}, {}
    for m in ms:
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
    ctx = ctx_for(now, ms, 2500.0)
    for key in sorted(ladders):
        C['fed meeting-frames in 14 d window'] += 1
        bk = fed.parse_buckets(books.get(key) or [])
        if bk is None:
            C['fed buckets do not parse'] += 1
            continue
        u = fed.infer_upper(ctx, ladders[key], bk)
        if u is None:
            C['fed U not inferred'] += 1
            continue
        fed_u[(key, u)] += 1
        best = best2 = None
        for lm in sorted(ladders[key], key=lambda x: x.strike['floor']):
            ys = fed.mapped(lm.strike['floor'], u, bk)
            if ys is None:
                continue
            C['fed mapped strike-frames'] += 1
            if fed.best_basket(ctx, lm, bk, ys, set()) is not None:
                C['fed PASS (net >= min_net, qty >= min_qty)'] += 1
            dx = fed_dx.best_basket(ctx, lm, bk, ys, set())
            if dx is not None and (best is None or dx[0] > best[0]):
                best = (round(dx[0], 4), lm.id[2:], dx[1])
            dx2 = fed_dx2.best_basket(ctx, lm, bk, ys, set())
            if dx2 is not None and (best2 is None or dx2[0] > best2[0]):
                best2 = (round(dx2[0], 4), lm.id[2:], dx2[1], [(mk.id[2:], sd, px) for mk, sd, px, _ in dx2[2]])
        if best:
            fed_best.append(best)
        if best2:
            fed_best2.append(best2)
    # ---- P5-03 gas weekly final hours: is any KXAAAGASW ladder inside its final window?
    lefts = [(m.close - now) / 3600.0 for m in ms if m.series == gas.p.series and m.close]
    if lefts:
        gas_left.append(min(lefts))
        if min(lefts) <= gas.p.window_h:
            C['gas frames inside final 18 h'] += 1
    # ---- P5-04 inflation tail premium (14 d)
    events = {}
    for m in ms:
        s = m.strike or {}
        if m.series in set(infl.p.series) and m.close is not None and s.get('type') in ('greater', 'greater_or_equal') \
                and s.get('floor') is not None:
            events.setdefault(m.event, []).append(m)
    for ev in sorted(events):
        lad = sorted(events[ev], key=lambda x: x.strike['floor'])
        days = (min(m.close for m in lad) - now) / 86400.0
        if days < infl.p.min_days or days > infl.p.max_days:
            continue
        infl_rows[(ev[2:], 'event-frames in window')] += 1
        centre, half = infl.centre(lad)
        if centre is None:
            infl_rows[(ev[2:], 'centre None')] += 1
            continue
        gate = infl.p.gate_yoy if 'YOY' in (lad[0].series or '') else infl.p.gate_mom
        for m in lad:
            if m.yb is None or m.ya is None or m.na is None:
                continue
            ymid = 0.5 * (m.yb + m.ya)
            if not (infl.p.lo <= ymid <= infl.p.hi):
                continue
            infl_rows[(ev[2:], 'strikes in 3-15c')] += 1
            dist = m.strike['floor'] + half - centre
            k = (ev[2:], 'best (threshold - centre) seen, pp; gate %.2f' % gate)
            infl_rows[k] = round(max(infl_rows.get(k, -9.0), dist), 3)
            if dist < gate:
                continue
            infl_rows[(ev[2:], 'in band AND past gate')] += 1
    # ---- P5-06 ladder band maker
    events = {}
    for m in ms:
        if m.series in set(band.p.series) and m.close is not None and band.threshold(m) is not None:
            events.setdefault(m.event, []).append(m)
    for ev in sorted(events):
        evms = events[ev]
        left = min(m.close for m in evms) - now
        if left < band.p.stop_h * 3600 or left > band.p.max_days * 86400:
            continue
        band_rows[(ev[2:], 'event-frames in window')] += 1
        lad = sorted(evms, key=band.threshold)
        tight = [m for m in lad if m.yb is not None and m.ya is not None and m.ya - m.yb <= band.p.anchor_spread]
        thin = [m for m in lad if (m.ya or 1.0) - (m.yb or 0.0) >= band.p.thin_spread]
        band_rows[(ev[2:], 'rungs')] += len(lad)
        band_rows[(ev[2:], 'tight rungs (<=2c)')] += len(tight)
        band_rows[(ev[2:], 'thin rungs (>=3c)')] += len(thin)
        plan = band.plan_event(ctx, evms)
        band_rows[(ev[2:], 'planned rungs (fair 10-90c, inside band)')] += len(plan)
        band_rows[(ev[2:], 'planned with an entry quote')] += sum(1 for v in plan.values() if v[1] is not None or v[2] is not None)

iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')

# ---- P5-08 (quotes, 0 fills): each resting order in each ledger commit vs the same-side best bid in the latest
# snap at or before that commit (needs commits.txt from duty.py's usage).
snaps = []
for f in files:
    d = json.loads(gzip.decompress(git('show', 'data:' + f, text=False)))
    snaps.append((iso(d['ts']), {m['id']: m for m in d['markets'] if m.get('series') == 'KXCPICOMBO'}))
q8 = collections.Counter()
gaps8 = []
for l in reversed([x.split() for x in open('commits.txt') if x.strip()]):
    h, ts = l[0], l[-1]
    raw = git('show', h + ':accounts/P5-08.json')
    if not raw:
        continue
    acct = json.loads(raw)
    prior = [s for s in snaps if s[0] <= ts]
    if not prior or not acct.get('orders'):
        continue
    book = prior[-1][1]
    for o in acct['orders']:
        mid, side = o['inst'][:-2], o['inst'][-1]
        m = book.get(mid)
        if m is None:
            q8['order-ticks, market not in snap'] += 1
            continue
        best = m.get('yb') if side == 'Y' else m.get('nb')
        q8['order-ticks'] += 1
        if best is None:
            q8['side empty: order would be the best bid'] += 1
        elif o['limit'] > best + 1e-9:
            q8['above the snap best bid (improves)'] += 1
        elif abs(o['limit'] - best) < 1e-9:
            q8['at the snap best bid (joins; may be ours)'] += 1
        else:
            q8['behind the snap best bid'] += 1
            gaps8.append(round(best - o['limit'], 2))
print('P5-08', dict(q8))
if gaps8:
    print('  behind-touch distance (c): median %.0f, max %.0f' % (100 * sorted(gaps8)[len(gaps8) // 2], 100 * max(gaps8)))
print(f'frames {C["frames"]} ({iso(first)}..{iso(last)})')
print('P5-02', {k: v for k, v in C.items() if k.startswith('fed')})
print('  U inferred (meeting, U): frames', dict(fed_u))
if fed_best:
    nets = sorted(b[0] for b in fed_best)
    print(f'  best basket net per meeting-frame (min_net relaxed): n {len(nets)} max {nets[-1]:+.4f} '
          f'median {nets[len(nets) // 2]:+.4f}; top 3 {sorted(fed_best, reverse=True)[:3]}')
else:
    print('  no basket with every leg in 2-98c in any frame')
if fed_best2:
    nets = sorted(b[0] for b in fed_best2)
    print(f'  legs at any price (min_px 0, max_px 1, min_net/min_qty relaxed): n {len(nets)} max {nets[-1]:+.4f} '
          f'median {nets[len(nets) // 2]:+.4f}; best {max(fed_best2)}')
print('P5-03 gas: nearest KXAAAGASW close, hours from frame: min %.1f max %.1f; frames inside 18 h: %d'
      % (min(gas_left), max(gas_left), C['gas frames inside final 18 h']) if gas_left else 'P5-03 gas: no KXAAAGASW markets in snaps')
print('P5-04', dict(sorted(infl_rows.items())))
print('P5-06', dict(sorted(band_rows.items())))
