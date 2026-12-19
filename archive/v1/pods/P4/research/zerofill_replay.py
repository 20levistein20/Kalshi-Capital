# Zero-fill funnels for P4-01 (bucket basket), P4-03 (KXLOW running min), P4-04 (pre-dawn floor), P4-05 (station floor).
# Pattern of research/tailno_replay.py: every snapshot frame in data/snaps/2026-12-* (Dec 9 00:00Z ->) with the
# cache/ext.json of the latest data-branch commit AT OR BEFORE the frame (no look-ahead; obs readings stamped after
# the frame are dropped by the bots' own filters). Each funnel re-implements on_tick's filter ORDER with the
# strategy module's own helpers/params, and every frame is cross-checked against the bot's REAL on_tick run in an
# engine Context (fresh account: cash = equity = live alloc, no positions); any mismatch is printed and counted.
# P4-03's running-min memory is carried across EVERY data commit (as the live bot carries it across fast ticks),
# using its own running_low(); P4-04's once-per-forecast memory is carried across frames.
# Usage (from the repo root, after `bash scripts/sync_data.sh`):
#   SP=<scratch>; git init --bare $SP/dh; git -C $SP/dh fetch --depth 500 <origin url> data:data
#   git -C $SP/dh log --format="%H %s" data --since=2026-12-08T22:00Z > $SP/commits.txt
#   python3 pods/P4/research/zerofill_replay.py $SP <01|03|04|05> ['{"param": value}'] [--frames]
# Outcomes of PASS markets: data/meta/settled.json, then research/nws_obs_forward.json (KXHIGH settled/decided
# bucket), then research/zerofill_results.json (Kalshi `result` read with the public get_market tool).
import bisect, collections, gzip, glob, json, math, os, pickle, subprocess, sys
from datetime import datetime, timezone
from types import SimpleNamespace as NS

sys.path.insert(0, '.')
from engine.sdk import Context, History, norm_cdf, worst_loss  # noqa: E402
from engine.model import Market, new_account  # noqa: E402
from engine.fees import fee as kfee  # noqa: E402
import strategies.p4_weather.p4_bucket_basket as B  # noqa: E402
import strategies.p4_weather.p4_low_floor as L  # noqa: E402
import strategies.p4_weather.p4_night_floor as N  # noqa: E402
import strategies.p4_weather.p4_obs_floor as O  # noqa: E402

SP, BOT = sys.argv[1], sys.argv[2]
OVR = json.loads(next((a for a in sys.argv[3:] if a.startswith('{')), '{}'))
SHOW_FRAMES = '--frames' in sys.argv
CLS = {'01': B.P4BucketBasket, '03': L.P4LowFloor, '04': N.P4NightFloor, '05': O.P4ObsFloor}[BOT]
CFG = json.load(open('config/fund.json'))
ACCT = json.load(open(f'data/accounts/P4-{BOT}.json'))
EQ = float(ACCT['alloc'])
RULES = json.load(open('data/meta/rules.json'))
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
t_of = lambda s: datetime.strptime(s, '%Y-%m-%dT%H:%MZ').replace(tzinfo=timezone.utc).timestamp()

# ---- data commits and their ext feeds (only nws_*/obs_* kept; cached in the scratch dir)
cm = sorted((l.split()[-1], l.split()[0]) for l in open(SP + '/commits.txt'))
cts = [c[0] for c in cm]
cache_p = SP + '/ext_cache.pkl'
EXT = pickle.load(open(cache_p, 'rb')) if os.path.exists(cache_p) else {}
dirty = False
for _, h in cm:
    if h not in EXT:
        raw = subprocess.run(['git', '-C', SP + '/dh', 'show', h + ':cache/ext.json'], capture_output=True, text=True).stdout
        e = json.loads(raw or '{}')
        EXT[h] = {k: {'ts': v.get('ts'), 'data': v.get('data')} for k, v in e.items()
                  if (k.startswith('obs_') or k.startswith('nws_')) and v.get('data') is not None}
        dirty = True
if dirty:
    pickle.dump(EXT, open(cache_p, 'wb'))

# ---- outcomes
SETTLED = json.load(open('data/meta/settled.json'))
FWD = {r['event']: (r.get('settled_bucket') or r.get('decided_bucket'), 'settled' if r.get('settled_bucket') else 'decided')
       for r in json.load(open('pods/P4/research/nws_obs_forward.json'))['rows'] if r.get('settled_bucket') or r.get('decided_bucket')}
XR = json.load(open('pods/P4/research/zerofill_results.json')) if os.path.exists('pods/P4/research/zerofill_results.json') else {}


def outcome(mid):
    """(1 YES / 0 NO / None, source) from settled data only."""
    if mid in SETTLED:
        return int(SETTLED[mid][0] >= 0.5), 'ledger'
    t = mid[2:]
    ev, sfx = t.rsplit('-', 1)
    if ev in FWD:
        return int(FWD[ev][0] == sfx), 'fwd-' + FWD[ev][1]
    if t in XR and XR[t] in ('yes', 'no'):
        return int(XR[t] == 'yes'), 'get_market'
    return None, 'open'


def bot():
    s = CLS.__new__(CLS)
    CLS.__init__(s, OVR)
    return s


def ctx_for(now, markets, ext, mem):
    acct = new_account(f'P4-{BOT}', 'P4', EQ, now)
    acct['mem'] = mem
    view = {'markets': markets, 'by_id': {m['id']: m for m in markets}, 'ext': ext, 'rules': RULES, 'settled': {},
            'trades': {}}
    return Context(now=now, tick=0, bot=f'P4-{BOT}', pod='P4', cfg=CFG, acct=acct, equity=EQ, view=view,
                   history=History([]), limits={'blocked': False})


S = bot(); P = S.p
K = collections.Counter()          # funnel kills (unit noted per key)
PASS = collections.OrderedDict()   # market id -> list of (frame iso, side, px, qty, fair)
DIAG = collections.defaultdict(collections.Counter)
EXTRA = collections.defaultdict(list)
UNIV = set()
mismatch = 0


# ============ P4-01 bucket-sum basket
def f01(ctx, now):
    out = set()
    ev = {}
    for m in ctx.series(*P.prefixes):
        ev.setdefault(m.event, []).append(m)
        UNIV.add(m.id)
    for e in sorted(ev):
        ms = sorted(ev[e], key=lambda x: x.id)
        K['ev-frames (ladders seen)'] += 1
        if len(ms) < 2 or not all(m.mx == 1 for m in ms):
            K['ev x <2 legs or not mx'] += 1; continue
        K['ev in scope'] += 1
        # unconstrained slack for the arithmetic (no min_px, no size, no fee)
        ybs = sorted([m.yb for m in ms if m.yb is not None], reverse=True)
        no_gross = max([sum(ybs[:k]) - 1.0 for k in range(2, len(ybs) + 1)], default=None)
        exh = B.exhaustive(ms)
        all_ya = all(m.ya is not None for m in ms)
        yes_gross = 1.0 - sum(m.ya for m in ms) if exh and all_ya else None
        EXTRA['slack'].append((now, e, no_gross, yes_gross, len(ms), exh,
                               sum(1 for m in ms if m.ya is not None and m.ya < P.min_px), ms, ctx))
        best = None
        cand = sorted([m for m in ms if m.yb is not None and m.yb >= P.min_px and (m.ybs or 0) >= 2], key=lambda m: (-m.yb, m.id))
        nstage = 'NO: <2 legs with yb>=min_px & ybs>=2' if len(cand) < 2 else None
        for k in range(2, len(cand) + 1):
            legs = [(m, round(1.0 - m.yb, 6)) for m in cand[:k]]
            q = S.size(ctx, legs, [m.ybs for m in cand[:k]], ctx.subject(ms[0]), legs[0][1])
            if q < 1:
                nstage = nstage or 'NO: q<1'; continue
            gain = (sum(m.yb for m in cand[:k]) - 1.0) * q - S.fees(ctx, legs, q)
            if gain / q >= P.min_profit and (best is None or gain > best[0]):
                best = (gain, 'N', legs, q)
            else:
                nstage = 'NO: net/q < min_profit'
        K['NO-basket kill: ' + (nstage or 'PASS')] += 1
        ystage = None
        if not exh:
            ystage = 'YES: ladder not exhaustive (strikes)'
        elif not all(m.ya is not None and m.ya >= P.min_px and (m.yas or 0) >= 2 for m in ms):
            ystage = 'YES: a leg ya<min_px or yas<2 (or no ask)'
        else:
            legs = [(m, m.ya) for m in sorted(ms, key=lambda m: (m.ya, m.id))]
            q = S.size(ctx, legs, [m.yas for m in ms], ctx.subject(ms[0]), sum(px for _, px in legs[:-1]))
            if q < 1:
                ystage = 'YES: q<1'
            else:
                gain = (1.0 - sum(m.ya for m in ms)) * q - S.fees(ctx, legs, q)
                EXTRA['yes_eligible'].append((now, e, 1.0 - sum(m.ya for m in ms), S.fees(ctx, legs, q) / q, q, len(ms)))
                if gain / q >= P.min_profit and (best is None or gain > best[0]):
                    best = (gain, 'Y', legs, q)
                else:
                    ystage = 'YES: net/q < min_profit'
        K['YES-basket kill: ' + (ystage or 'PASS')] += 1
        if best:
            K['PASS ev-frames'] += 1
            for m, px in best[2]:
                PASS.setdefault(m.id, []).append((iso(now), best[1], px, best[3], None))
                out.add(m.id)
    return out


# ============ P4-03 KXLOW running min
LOWMEM = {}


def f03(ctx, now):
    out = set()
    events = {}
    for m in ctx.markets:
        if m.series in L.LOWS and m.series in set(P.series) and m.strike:
            events.setdefault(m.event, []).append(m)
            UNIV.add(m.id)
    for e in sorted(events):
        ms = sorted(events[e], key=lambda x: x.id)
        city, off, cli = L.LOWS[ms[0].series]
        K['ev-frames (ladders seen)'] += 1
        text = ctx.rules(ms[0].id) or ''
        if text and cli not in text.upper():
            K['ev x station mismatch'] += 1; continue
        day = L.climate_day(ms[0].close, off)
        if day is None or ctx.now < day[0] or (ms[0].close and ctx.now >= ms[0].close):
            K['ev x not inside its LST day'] += 1; continue
        K['ev in LST day'] += 1
        feed = (ctx.ext.get('obs_' + city) or {}).get('data')
        DIAG['obs'][('feed present' if feed else 'feed MISSING')] += 1
        low = S.running_low(ctx, e, feed, day)
        if low is None:
            K['ev x running low None (<confirm readings)'] += 1; continue
        K['ev with a running low'] += 1
        bound = low + int(P.buffer_f)
        subj = ctx.subject(ms[0])
        for m in ms:
            K['mkt-frames in day with low'] += 1
            r = L.yes_degrees(m)
            if r is None:
                K['m x strike unparseable'] += 1; continue
            lo, hi = r
            if lo is not None and lo > bound:
                side, fair = 'N', P.fail_p
            elif lo is None and hi is not None and hi >= bound:
                side, fair = 'Y', 1.0 - P.fail_p
            else:
                K['m x not decided'] += 1; continue
            K['m decided (%s)' % ('dead->NO' if side == 'N' else 'low tail->YES')] += 1
            EXTRA['dead_ids'].append((m.id, side))
            px, depth = m.ask(side), m.ask_size(side)
            DIAG['decided: stale-side ask'][('none' if px is None else '%.2f' % px if px >= 0.9 else '<0.90')] += 1
            if px is None:
                K['m x no ask on decided side'] += 1; continue
            EXTRA['decided_with_ask'].append((iso(now), m.id[2:], f'low {low}F', side, px, m.bid('Y' if side == 'N' else 'N'), round(depth, 2)))
            if px < P.min_px:
                K['m x ask < min_px'] += 1; continue
            if px > P.max_px:
                K['m x ask > max_px'] += 1; continue
            other = m.bid('Y' if side == 'N' else 'N')
            if other is not None and other > P.max_conflict:
                K['m x conflict (opp bid > max_conflict)'] += 1; continue
            cost = ctx.cost_per(m.id, px)
            win = fair if side == 'Y' else 1.0 - fair
            if win - cost < P.min_edge:
                K['m x edge < min_edge'] += 1; EXTRA['edgefail'].append((iso(now), m.id, side, px, round(win - cost, 4))); continue
            room = min(P.mkt_frac * ctx.equity - SPENT.get(m.id, 0.0), P.subj_frac * ctx.equity - SPENT.get(subj, 0.0))
            qty = min(int(max(0.0, room) / cost), int(P.max_qty), int(0.5 * depth))
            if qty < 1:
                K['m x qty<1 (depth or budget)'] += 1; continue
            K['PASS mkt-frames'] += 1
            SPENT[m.id] = SPENT.get(m.id, 0.0) + qty * cost; SPENT[subj] = SPENT.get(subj, 0.0) + qty * cost
            PASS.setdefault(m.id, []).append((iso(now), side, px, qty, fair))
            out.add(m.id)
    return out


# ============ P4-04 pre-dawn floor
ONCE = {}


def f04(ctx, now):
    out = set()
    groups = {}
    for m in ctx.markets:
        if m.series in N.CITIES and m.series in P.series and m.strike:
            groups.setdefault(m.event, []).append(m)
            UNIV.add(m.id)
    live = {m.id for g in groups.values() for m in g}
    for k in [k for k in ONCE if k not in live]:
        del ONCE[k]
    for e in sorted(groups):
        ms = sorted(groups[e], key=lambda x: x.id)
        key, off = N.CITIES[ms[0].series]
        K['ev-frames (ladders seen)'] += 1
        b = N.day_bounds(ms[0].close, off)
        if b is None or not (b[0] - P.lead_before_h * N.H <= ctx.now < b[0] + P.act_until_h * N.H):
            K['ev x outside [day start - lead_before_h, + act_until_h)'] += 1; continue
        K['ev in act window'] += 1
        ext = ctx.ext.get(key) or {}
        hours = [(t, v) for t, v in N.hourly(ext.get('data')) if b[0] <= t < b[1]]
        flag = S.window_day(hours, b[0])
        if not flag:
            K['ev x forecast hours missing (<10 day hours or no night)'] += 1; continue
        EXTRA['gap'].append((iso(now), e, round(flag[2] - flag[1], 1)))
        if not flag[0]:
            K['ev x not a window day (night max < day max - flag_gap_f)'] += 1; continue
        K['ev window day'] += 1
        near = [v for t, v in hours if t < b[0] + 7 * N.H and t >= ctx.now - N.H and t - ctx.now <= P.max_lead_h * N.H]
        if not near:
            K['ev x no near-term pre-dawn hour'] += 1; continue
        floor_t = max(near) - P.bias_f
        us = [N.yes_top(m) for m in ms if N.yes_top(m) is not None]
        low_m = min(ms, key=lambda m: N.yes_top(m) if N.yes_top(m) is not None else 1e9)
        EXTRA['floor'].append((iso(now), e[2:], f'day {flag[1]:.0f} night {flag[2]:.0f} (pre-dawn {max([v for t, v in hours if t < b[0] + 7 * N.H] or [float("nan")]):.0f}, evening {max([v for t, v in hours if t >= b[0] + 19 * N.H] or [float("nan")]):.0f}) floor {floor_t:.0f}',
                               f'lowest top {min(us) if us else None} (NO ask {low_m.na})', round(min(us) + 0.5 - floor_t, 1) if us else None))
        stamp = ext.get('ts') or 0
        subj = ctx.subject(ms[0])
        for m in ms:
            K['mkt-frames on window days'] += 1
            u = N.yes_top(m)
            if u is None:
                K['m x open upper tail'] += 1; continue
            if u + 0.5 >= floor_t:
                K['m x not below floor (u+0.5 >= floor)'] += 1; continue
            if ONCE.get(m.id) == stamp:
                K['m x once per forecast'] += 1; continue
            fair = norm_cdf((u + 0.5 - floor_t) / P.sigma_f)
            na = m.na
            if na is None or not (P.min_no_px <= na <= P.max_no_px):
                K['m x NO ask none/out of band'] += 1; EXTRA['band'].append((iso(now), m.id, na, round(1 - fair, 3))); continue
            cost = ctx.cost_per(m.id, na)
            if (1.0 - fair) - cost < P.min_edge:
                K['m x edge < min_edge'] += 1; EXTRA['edgefail'].append((iso(now), m.id, na, round(1 - fair - cost, 3))); continue
            room = min(P.mkt_frac * ctx.equity - SPENT.get(m.id, 0.0), P.subj_frac * ctx.equity - SPENT.get(subj, 0.0))
            qty = min(int(max(0.0, room) / cost), int(P.max_qty))
            if qty < 1:
                K['m x qty<1 (budget)'] += 1; continue
            K['PASS mkt-frames'] += 1
            SPENT[m.id] = SPENT.get(m.id, 0.0) + qty * cost; SPENT[subj] = SPENT.get(subj, 0.0) + qty * cost
            ONCE[m.id] = stamp
            PASS.setdefault(m.id, []).append((iso(now), 'N', na, qty, fair))
            out.add(m.id)
    return out


# ============ P4-05 station floor
def f05(ctx, now):
    out = set()
    lad = {}
    for m in ctx.markets:
        if m.series in set(P.series) and m.series in O.CITIES and m.strike:
            lad.setdefault(m.event, []).append(m)
            UNIV.add(m.id)
    for e in sorted(lad):
        ms = sorted(lad[e], key=lambda x: x.id)
        city, off = O.CITIES[ms[0].series]
        K['ev-frames (ladders seen)'] += 1
        text = ctx.rules(ms[0].id) or ''
        if text and O.CLI[ms[0].series] not in text.upper():
            K['ev x station mismatch'] += 1; continue
        w = O.lst_window(ms[0].close, off)
        if w is None or ctx.now < w[0] or ctx.now >= w[1] + 3 * 3600:
            K['ev x outside [LST day start, end + 3h)'] += 1; continue
        K['ev in window'] += 1
        feed = (ctx.ext.get('obs_' + city) or {}).get('data')
        DIAG['obs'][('feed present' if feed else 'feed MISSING')] += 1
        top, n = O.station_floor(feed, w[0], w[1], ctx.now, max(1, int(P.confirm)))
        if top is None:
            K['ev x <confirm readings in window'] += 1; continue
        K['ev with a station max'] += 1
        dead_at = top - 1 - P.buffer_f
        for m in ms:
            K['mkt-frames in window with max'] += 1
            u = O.top_integer(m)
            if u is None or u > dead_at:
                K['m x not dead'] += 1; continue
            K['m dead'] += 1
            EXTRA['dead_ids'].append((m.id, 'N'))
            na = m.na
            DIAG['dead: YES bid'][('none' if m.yb is None else '%.2f' % m.yb if m.yb < 0.1 else '>=0.10')] += 1
            if na is None:
                K['m x no NO ask (no YES bid)'] += 1; continue
            EXTRA['decided_with_ask'].append((iso(now), m.id[2:], f'max {top}F', 'N', na, m.yb, round(m.nas or 0, 2)))
            if na < P.min_no_px:
                K['m x NO ask < min_no_px'] += 1; continue
            if na > P.max_no_px:
                K['m x NO ask > max_no_px'] += 1; continue
            if m.yb is not None and m.yb > P.max_yes_bid:
                K['m x conflict (yb > max_yes_bid)'] += 1; continue
            cost = ctx.cost_per(m.id, na)
            if (1.0 - P.fail_p) - cost < P.min_edge:
                K['m x edge < min_edge'] += 1; EXTRA['edgefail'].append((iso(now), m.id, na, round(1 - P.fail_p - cost, 4))); continue
            subj = ctx.subject(m)
            room = max(0.0, min(P.mkt_frac * ctx.equity - SPENT.get(m.id, 0.0), P.subj_frac * ctx.equity - SPENT.get(subj, 0.0)))
            qty = min(int(room / cost), int(P.max_qty), int(0.5 * (m.nas or 0.0)))
            if qty < 1:
                K['m x qty<1 (depth or budget)'] += 1; continue
            K['PASS mkt-frames'] += 1
            SPENT[m.id] = SPENT.get(m.id, 0.0) + qty * cost; SPENT[subj] = SPENT.get(subj, 0.0) + qty * cost
            PASS.setdefault(m.id, []).append((iso(now), 'N', na, qty, P.fail_p))
            out.add(m.id)
    return out


FUN = {'01': f01, '03': f03, '04': f04, '05': f05}[BOT]
VER_MEM = {'once': {}} if BOT == '04' else {}
frames = sorted(glob.glob('data/snaps/2026-12-*/*.json.gz'))
nfr = 0; prev_t = None; ext_lag = []
for f in frames:
    d = json.load(gzip.open(f)); now = d['ts']
    if now < t_of('2026-12-09T00:00Z'):
        continue
    i = bisect.bisect_right(cts, iso(now)) - 1
    if i < 0:
        continue
    nfr += 1
    for x in d['markets']:   # engine/runner._compact drops nbs/nas; restore them as engine/adapters/kalshi.normalise sets them
        if x.get('nas') is None:
            x['nas'] = (x.get('ybs') or 0.0) if x.get('na') is not None else 0.0
        if x.get('nbs') is None:
            x['nbs'] = (x.get('yas') or 0.0) if x.get('nb') is not None else 0.0
    markets = [Market(x) for x in d['markets'] if not x.get('stale')]
    if BOT == '03':        # carry the running-min memory across every data commit since the previous frame
        evs = {}
        for m in markets:
            if m.series in L.LOWS and m.strike:
                evs.setdefault(m.event, m)
        for j in range(0, i + 1):
            tj = t_of(cts[j])
            if prev_t is not None and tj <= prev_t:
                continue
            for e, m in evs.items():
                city, off, _ = L.LOWS[m.series]
                day = L.climate_day(m.close, off)
                if day is None or tj < day[0]:
                    continue
                S.running_low(NS(memory=LOWMEM, now=min(tj, now)), e,
                              (EXT[cm[j][1]].get('obs_' + city) or {}).get('data'), day)
        prev_t = t_of(cts[i])
    ext = EXT[cm[i][1]]
    ext_lag.append(max([float(v['ts']) - now for v in ext.values() if v.get('ts')] or [0]))
    ctx = ctx_for(now, markets, ext, LOWMEM if BOT == '03' else {})
    SPENT = {}          # per-tick spend, as the bots' own `spent`/`used` (positions stay empty: zero fills)
    got = FUN(ctx, now)
    # cross-check against the bot's real on_tick
    vb = bot()
    vctx = ctx_for(now, markets, ext, LOWMEM if BOT == '03' else VER_MEM)
    vb.on_tick(vctx)
    real = {o['inst'][:-2] for o in vctx.orders}
    if real != got:
        mismatch += 1
        print('MISMATCH', iso(now), sorted(real ^ got))
    if SHOW_FRAMES:
        print(iso(now), 'pass', sorted(x[2:] for x in got))

print(f'P4-{BOT} params override {OVR}  equity ${EQ:,.0f}  frames {nfr} ({frames[0][-20:-8]} .. {frames[-1][-20:-8]})  '
      f'on_tick cross-check mismatches: {mismatch}  max ext ts - frame ts: {max(ext_lag):+.0f}s')
print(f'universe: {len(UNIV)} distinct markets in the bot\'s series across frames')
for k, v in K.items():
    print(f'  {k:62s} {v}')
for k, c in DIAG.items():
    print(f'  [{k}]', dict(sorted(c.items())))
print(f'PASS: {sum(len(v) for v in PASS.values())} mkt-frames on {len(PASS)} markets')
tot = collections.Counter()
for mid, rows in PASS.items():
    t0, side, px, qty, fair = rows[0]
    res, src = outcome(mid)
    m = Market({'id': mid, 'fee': ['k', 1.0, 0]})
    fee1 = kfee(CFG, m, px, max(1, qty)) / max(1, qty)            # taker fee per contract at the bot's qty
    pnl = None if res is None else ((1.0 if (res == 1) == (side == 'Y') else 0.0) - px - fee1)
    if pnl is not None:
        tot['n'] += 1; tot['wins'] += pnl > 0; tot['pnl_ct'] += pnl; tot['pnl_$'] += pnl * qty
    print(f'  {mid[2:]:30s} first {t0} {side} @{px:.2f} x{qty} ({len(rows)} frames)  fee/ct {fee1:.4f}  '
          f'result {res} [{src}]  P&L/ct {"open" if pnl is None else f"{pnl:+.4f}"}')
if tot['n']:
    print(f'  scored {tot["n"]}: wins {tot["wins"]}, mean P&L/ct {tot["pnl_ct"] / tot["n"]:+.4f}, $ at first-frame qty {tot["pnl_$"]:+.2f}')
if BOT == '01':
    sl = EXTRA['slack']
    bn = max((x for x in sl if x[2] is not None), key=lambda x: x[2])
    by = max((x for x in sl if x[3] is not None), key=lambda x: x[3], default=None)
    print(f'  best NO-basket gross (max_k sum top-k YES bids - 1, no min_px/size): {bn[2]:+.3f} at {iso(bn[0])} {bn[1]} ({bn[4]} legs)')
    if by:
        print(f'  best YES-basket gross (1 - sum all asks, exhaustive ladders): {by[3]:+.3f} at {iso(by[0])} {by[1]} ({by[4]} legs, {by[6]} legs < min_px)')
    def show(x, side):
        ms, c = x[7], x[8]
        if side == 'N':
            legs_all = sorted([m for m in ms if m.yb is not None], key=lambda m: -m.yb)
            k = max(range(2, len(legs_all) + 1), key=lambda k: sum(m.yb for m in legs_all[:k]))
            legs = [(m, round(1 - m.yb, 6)) for m in legs_all[:k]]
            gross = sum(m.yb for m in legs_all[:k]) - 1
            print(f'    NO-basket arithmetic {x[1][2:]} {iso(x[0])}: buy NO on {k} legs, pays {k - 1}, cost {sum(px for _, px in legs):.2f}, gross/unit {gross:+.3f}')
            for m, px in legs:
                print(f'      {m.id[2:]:28s} YES bid {m.yb:.2f} (size {m.ybs or 0:.2f}) -> NO ask {px:.2f}; taker fee/ct @1 {c.fee(m.id, px, 1):.2f} @100 {c.fee(m.id, px, 100) / 100:.4f}'
                      f'{"  <min_px" if m.yb < P.min_px else ""}{"  size<2" if (m.ybs or 0) < 2 else ""}')
        else:
            legs = [(m, m.ya) for m in ms]
            gross = 1 - sum(px for _, px in legs)
            print(f'    YES-basket arithmetic {x[1][2:]} {iso(x[0])}: buy YES on all {len(ms)} legs, pays 1, cost {sum(px for _, px in legs):.2f}, gross/unit {gross:+.3f}')
            for m, px in legs:
                print(f'      {m.id[2:]:28s} YES ask {px:.2f} (size {m.yas or 0:.2f}); taker fee/ct @1 {c.fee(m.id, px, 1):.2f} @100 {c.fee(m.id, px, 100) / 100:.4f}'
                      f'{"  <min_px" if px < P.min_px else ""}{"  size<2" if (m.yas or 0) < 2 else ""}')
        for q in (1, 10, 100):
            f = sum(c.fee(m.id, px, q) for m, px in legs)
            print(f'      q={q:3d}: fees {f:.2f} = {f / q:.4f}/unit -> net/unit {gross - f / q:+.4f}')
    # fee wall, most generous case: any leg price, no size limit, fees at the q=100 per-contract rate
    nets_n, nets_y, gross_n, gross_y = [], [], [], []
    for x in sl:
        ms, c = x[7], x[8]
        lg = sorted([m for m in ms if m.yb is not None], key=lambda m: -m.yb)
        if len(lg) >= 2:
            best_n = max(sum(m.yb for m in lg[:k]) - 1 - sum(c.fee(m.id, 1 - m.yb, 100) for m in lg[:k]) / 100 for k in range(2, len(lg) + 1))
            nets_n.append(best_n); gross_n.append(x[2])
            if best_n == max(nets_n):
                bnn = x
        if x[3] is not None:
            nets_y.append(x[3] - sum(c.fee(m.id, m.ya, 100) for m in ms) / 100); gross_y.append(x[3])
    for nm, g, n in (('NO', gross_n, nets_n), ('YES', gross_y, nets_y)):
        print(f'  {nm}-basket over {len(g)} ladder-frames: gross > 0 in {sum(v > 0 for v in g)}, > 2c in {sum(v > 0.02 for v in g)}, '
              f'> 3c in {sum(v > 0.03 for v in g)}; net of fees @q=100 (no min_px/size) > 0 in {sum(v > 0 for v in n)}, max {max(n):+.4f}')
    show(bn, 'N')
    if bnn is not bn:
        print('    (best NO-basket NET frame differs from best gross frame:)'); show(bnn, 'N')
    if by:
        show(by, 'Y')
    print(f'  ladder-frames exhaustive with every ask present: {sum(1 for x in sl if x[3] is not None)} / {len(sl)}; '
          f'exhaustive by strikes: {sum(1 for x in sl if x[5])}')
    ye = EXTRA['yes_eligible']
    if ye:
        b = max(ye, key=lambda x: x[2] - x[3])
        print(f'  YES-eligible ladder-frames (all legs >= min_px, q>=1): {len(ye)}; best gross {b[2]:+.3f} fee/ct {b[3]:.4f} net {b[2] - b[3]:+.4f} at {iso(b[0])} {b[1]} q={b[4]}')
if BOT == '04' and EXTRA['gap']:
    g = collections.defaultdict(list)
    for t, e, v in EXTRA['gap']:
        g[e].append(v)
    print('  window-day gap (night max - day max, F) per city-day over in-window frames: ' +
          ', '.join(f'{e[2:]} {max(v):+.0f}' for e, v in sorted(g.items())))
if BOT == '04' and EXTRA['floor']:
    fl = [x for x in EXTRA['floor'] if x[4] is not None]
    print(f'  floor margin (lowest bracket top + 0.5 - floor_t, F; > 0 = nothing to floor) over {len(fl)} flagged ev-frames: '
          f'min {min(x[4] for x in fl):+.1f}, median {sorted(x[4] for x in fl)[len(fl) // 2]:+.1f}')
    for x in sorted(fl, key=lambda x: x[4])[:6]:
        print('   ', x)
if BOT == '03':     # validate the carried running-min memory against the live bot's memory in the synced ledger
    live = (ACCT.get('mem') or {}).get('low') or {}
    for e in sorted(live):
        a = sorted(live[e].items(), key=lambda kv: (kv[1], kv[0])); b = sorted(((LOWMEM.get('low') or {}).get(e) or {}).items(), key=lambda kv: (kv[1], kv[0]))
        print(f'  memory check {e[2:]}: live {[v for _, v in a]} replay {[v for _, v in b]} {"OK" if [v for _, v in a] == [v for _, v in b] else "DIFF"}')
if EXTRA['decided_with_ask']:      # near misses: decided markets that showed a stale-side ask at all
    seen = {}
    for t, mid, info, side, px, opp, dep in EXTRA['decided_with_ask']:
        seen.setdefault(mid, (t, info, side, px, opp, dep))
    for mid, (t, info, side, px, opp, dep) in seen.items():
        res, src = outcome('K:' + mid)
        f100 = kfee(CFG, {'fee': ['k', 1.0, 0]}, px, 100) / 100
        pnl = None if res is None else (1.0 if (res == 1) == (side == 'Y') else 0.0) - px - f100
        print(f'  near miss {mid} first {t} {info}: {side} ask {px:.2f} (opp bid {opp}, depth {dep}) result {res} [{src}] '
              f'hypothetical P&L/ct (taker, q=100 fee) {"open" if pnl is None else f"{pnl:+.4f}"}')
if EXTRA['dead_ids']:     # soundness of the decided classification at these params, whatever the price
    ids = dict(EXTRA['dead_ids'])
    sc = collections.Counter(); unk = []
    for mid, side in sorted(ids.items()):
        res, src = outcome(mid)
        if res is None:
            sc['open/unknown'] += 1
            if '26DEC09' in mid: unk.append(mid[2:])
        else:
            sc['right' if (res == 1) == (side == 'Y') else 'WRONG'] += 1
            if (res == 1) != (side == 'Y'): print('  WRONG decided call:', mid[2:], side)
    print(f'  decided calls (distinct markets): {len(ids)}; vs settled outcome {dict(sc)}; Dec 9 without an outcome: {unk}')
if BOT in ('03', '05'):     # buffer_f matters only if readings are coarse: share of whole-degC readings per station feed
    seen = collections.defaultdict(dict)
    for _, h in cm:
        for k, v in EXT[h].items():
            if k.startswith('obs_'):
                for f_ in (v.get('data') or {}).get('features') or []:
                    pr = f_.get('properties') or {}; tv = (pr.get('temperature') or {}).get('value')
                    if isinstance(tv, (int, float)):
                        seen[k][pr.get('timestamp')] = tv
    print('  obs readings (distinct, all commits): ' + ', '.join(
        f'{k[4:]} {len(v)} ({sum(abs(x * 10 - round(x) * 10) < 1e-6 for x in v.values()) / len(v):.0%} whole degC)' for k, v in sorted(seen.items())))
if BOT == '03':     # is KXLOWT in the engine's universe? (snapshots keep only vol24 > 0 markets, so this is a lower bound)
    per = collections.defaultdict(set)
    for mid in UNIV:
        per[mid[2:].split('-')[0]].add(mid[2:].rsplit('-', 1)[0])
    print('  KXLOWT in snapshots (series: distinct markets / city-days): ' + ', '.join(
        f'{s} {sum(1 for m in UNIV if m[2:].startswith(s + "-"))}/{len(per[s])}' for s in sorted(L.LOWS)))
if BOT == '04':     # forward look from the latest commit's NWS hourly forecast (data available now, not look-ahead)
    ext = EXT[cm[-1][1]]; tnow = t_of(cts[-1])
    print(f'  window-day outlook from the {cts[-1]} forecast (gap = night max - day max; pre-dawn = 00-07 LST max):')
    for ser, (key, off) in sorted(N.CITIES.items()):
        hs = N.hourly((ext.get(key) or {}).get('data')); row = []
        for dd in range(1, 6):
            s0 = (math.floor((tnow + off * N.H) / 86400.0) + dd) * 86400.0 - off * N.H
            hh = [(t, v) for t, v in hs if s0 <= t < s0 + 86400]
            fl = S.window_day(hh, s0)
            if fl:
                pd = max(v for t, v in hh if t < s0 + 7 * N.H)
                row.append(f'{datetime.fromtimestamp(s0 - off * N.H, timezone.utc):%d}: {"FLAG" if fl[0] else "-"} gap {fl[2] - fl[1]:+.0f} pre-dawn-day {pd - fl[1]:+.0f}')
        print(f'    {ser:11s} ' + ' | '.join(row))
for k in ('decided_with_ask', 'band', 'edgefail'):
    if EXTRA[k]:
        print(f'  {k}: {len(EXTRA[k])}, first 12:', EXTRA[k][:12])
