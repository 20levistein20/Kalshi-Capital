#!/usr/bin/env python3
"""P1-07: what the 30-resting-order cap costs (read-only on data/).

Question: config/fund.json execution.max_resting_orders = 30 (engine/broker.py _rest rejects the 31st order with
"too many resting orders"). P1-07 shows rej=86. How many quotable games does the cap cost, and which ones?

Method (every data/snaps/<day>/<HHMM>.json.gz; each frame is exactly one slow tick, mapped by ts to data/ticks.jsonl):
  * view = engine.runner.build_view(frame); the bot's REAL on_tick runs through engine.sdk.Context.
  * Full candidate set: the module-global name `sorted` inside the strategy module is shadowed by a wrapper that records
    the one call made on cands.items(); that list IS the bot's `ranked` (every gate passed, ordered by -edge at min_qty).
    No candidate logic is copied.
  * Orderable set: a second instance with max_new = 1e9 (everything else as live) on a fresh account; its orders go
    through the real engine.broker.Broker with max_resting_orders raised to 1e9 (all other broker checks live, gate=None).
    Checks: the live-param instance's orders == the first max_new orderable orders, and every order is a candidate.
  * STATIC model (asked for): per frame the 30 slots go to the top 30 orderable orders by edge rank; rank >= 30 = shut out.
  * DYNAMIC model (closer to live): one persistent account from the seat time; each frame = one slow tick: Broker.process_
    resting (no prints, so only ttl expiry), then the live-param on_tick is called repeatedly on the same view (standing in
    for the 15 fast ticks, until nothing changes), every order through the real Broker with the live cap of 30.
    Resting orders count toward the cap; memory (at/frz) persists; no fills, no positions (held games are not removed),
    equity/cash 5000. Orders on markets absent from a frame are left resting until ttl (as the live code does).
  * One-parameter variants of the EVOLVE-BLOCK replayed in both models.
  * Current state: the live data/accounts/P1-07.json (orders, mem, cash) replayed on the latest frame.

Usage (repo root): python3 pods/P1/audits/p1_07_cap.py > pods/P1/audits/p1_07_cap.out.txt
"""
import builtins, collections, copy, glob, gzip, json, os, re, sys
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, ROOT)
from engine.broker import Broker                               # noqa: E402
from engine.model import new_account                           # noqa: E402
from engine.runner import build_view                           # noqa: E402
from engine.sdk import Context, History                        # noqa: E402
from engine.store import Store                                 # noqa: E402
from fund import risk as R                                     # noqa: E402
import strategies.p1_tail.p1_dog_ml_no_m1 as MOD               # noqa: E402

iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime('%m-%d %H:%M')
cfg = Store(ROOT, os.path.join(ROOT, 'data')).config()
CAP = cfg['execution']['max_resting_orders']
MAX_PER_TICK = cfg['tick']['max_orders_per_tick']
cfg_nocap = copy.deepcopy(cfg)
cfg_nocap['execution']['max_resting_orders'] = 10 ** 9
roster = json.load(open(os.path.join(ROOT, 'fund', 'roster.json')))
B = next(b for b in roster['bots'] if b['id'] == 'P1-07')
SEAT = float(B['seated'])
BASE = dict(B.get('params') or {})
EQ = 5000.0

# ---- capture the bot's own ranked list
_real_sorted = builtins.sorted
_DICT_ITEMS = type({}.items())
CAPTURED = []


def _sorted_hook(it, *a, **k):
    r = _real_sorted(it, *a, **k)
    if isinstance(it, _DICT_ITEMS):
        CAPTURED.append(r)
    return r


MOD.sorted = _sorted_hook


def limits():
    cap = 100000.0
    return {'market_loss': R.MAX_MARKET_LOSS_FRAC * cap,
            'subject_loss': min(R.MAX_SUBJECT_LOSS_FRAC * cap, R.SUBJECT_ROOM_FRAC * 2500.0),
            'fund_subject_loss': R.FUND_SUBJECT_LOSS_FRAC * 1e6, 'room': 2500.0, 'size_mult': 1.0,
            'state': 'green', 'blocked': False}


def call(S, view, now, tick, acct, eq):
    """Run the real on_tick; returns (ranked candidates, orders, ctx)."""
    del CAPTURED[:]
    ctx = Context(now=now, tick=tick, bot='P1-07', pod='P1', cfg=cfg, acct=acct, equity=eq, view=view,
                  history=History([(now, {m['id']: m for m in view['markets']})]), limits=limits())
    S.on_tick(ctx)
    assert len(CAPTURED) == 1, len(CAPTURED)
    return CAPTURED[0], list(ctx.orders), ctx


def gname(c):
    return c[1][4]


# ---- frames <-> slow ticks
slow = {}
for line in open(os.path.join(ROOT, 'data', 'ticks.jsonl')):
    r = json.loads(line)
    if r.get('slow'):
        slow[r['n']] = r['ts']
paths = sorted(glob.glob(os.path.join(ROOT, 'data', 'snaps', '*', '*.json.gz')))
FR = []
for f in paths:
    d = json.load(gzip.open(f))
    if not d.get('ok', True):
        continue
    t = float(d['ts'])
    ns = [n for n, tt in slow.items() if abs(tt - t) <= 5]
    assert len(ns) == 1, (f, ns)
    FR.append((f, t, ns[0]))
LAST_SLOW_TS = slow[max(slow)]

VARIANTS = [('base', {}), ('max_lead_h=8', {'max_lead_h': 8.0}), ('max_lead_h=12', {'max_lead_h': 12.0}),
            ('max_lead_h=18', {'max_lead_h': 18.0}), ('max_new=4', {'max_new': 4}), ('max_new=16', {'max_new': 16}),
            ('lo=0.08', {'lo': 0.08}), ('lo=0.10', {'lo': 0.10}), ('hi=0.20', {'hi': 0.20}),
            ('min_edge=0.008', {'min_edge': 0.008}), ('pull_min=90', {'pull_min': 90.0}), ('ttl=2', {'ttl': 2}),
            ('max_spread=0.030001', {'max_spread': 0.030001})]   # float: 0.14-0.11 = 0.030000000000000013 > 0.03


class Run:
    def __init__(self, name, over):
        self.name = name
        prm = dict(BASE, **over)
        self.S = MOD.DogMoneylineNo(prm)
        self.S_all = MOD.DogMoneylineNo(dict(prm, max_new=10 ** 9))
        self.dyn_acct = None
        self.dyn_rej = 0
        self.st_rows = []         # per frame: (frame ts, tick, n_cand, n_orderable, list of orderable recs)
        self.dyn_rows = []        # per frame: (ts, n_resting, n_shut, n_noncand_slots, shut recs, resting toks)
        self.rest_reject = collections.Counter()

    def frame(self, view, now, tick, check):
        acct = new_account('P1-07', 'P1', EQ, now)
        ranked, orders_all, _ = call(self.S_all, view, now, tick, acct, EQ)
        cand = {tok: c for tok, c in ranked}
        bk = Broker(cfg_nocap, now, tick, view['by_id'], {}, None)
        recs = []
        for o in orders_all:
            assert o['inst'] in cand, ('order outside the candidate set', o['inst'])
            n0 = len(acct['orders'])
            bk.execute(acct, o)
            if len(acct['orders']) == n0:
                self.rest_reject[acct['last_reject']] += 1
                continue
            edge, m, L, fair, g = cand[o['inst']]
            st = self.S.start_of(m)
            recs.append({'tok': o['inst'], 'g': g, 'ser': 'W' if 'NCAAWB' in m.series else 'M', 'edge': edge,
                         'ya': m.ya, 'L': L, 'q': acct['orders'][-1]['qty'], 'lead': (st - now) / 3600.0,
                         'start': st})
        if check:
            acct2 = new_account('P1-07', 'P1', EQ, now)
            _, orders_lim, _ = call(self.S, view, now, tick, acct2, EQ)
            k = self.S.p.max_new
            a = [(o['inst'], o['qty'], o['limit']) for o in orders_lim]
            b = [(o['inst'], o['qty'], o['limit']) for o in orders_all[:k]]
            assert a == b, ('live on_tick orders != first max_new orderable', iso(now))
        self.st_rows.append((now, tick, len(ranked), len(recs), recs))
        return recs

    def dyn(self, view, now, tick, recs):
        if now < SEAT:
            return
        if self.dyn_acct is None:
            self.dyn_acct = new_account('P1-07', 'P1', EQ, now)
        a = self.dyn_acct
        bk = Broker(cfg, now, tick, view['by_id'], {}, None)
        bk.process_resting(a)
        ranked = []
        for _ in range(15):
            before = [o['id'] for o in a['orders']]
            ranked, orders, _ = call(self.S, view, now, tick, a, EQ)
            for o in orders[:MAX_PER_TICK]:
                n0 = len(a['orders'])
                bk.execute(a, o)
                if len(a['orders']) == n0:
                    self.dyn_rej += 1
            if [o['id'] for o in a['orders']] == before:
                break
        cand_now = {tok for tok, _ in ranked}
        resting = {o['inst'] for o in a['orders']}
        shut = [r for r in recs if r['tok'] in cand_now and r['tok'] not in resting]
        noncand = sum(1 for o in a['orders'] if o['inst'] not in cand_now)
        self.dyn_rows.append((now, tick, len(a['orders']), len(shut), noncand, shut, resting))


runs = [Run(n, o) for n, o in VARIANTS]
views_last = None
for f, now, tick in FR:
    view = build_view(json.load(gzip.open(f)), {})
    for r in runs:
        recs = r.frame(view, now, tick, check=True)
        r.dyn(view, now, tick, recs)
    views_last = (view, now, tick)

base = runs[0]
post = [row for row in base.st_rows if row[0] >= SEAT]


def static_summary(run, rows):
    slot_games, seen, lostf = set(), {}, collections.Counter()
    best = {}
    for now, tick, nc, no, recs in rows:
        for i, rc in enumerate(recs):
            seen.setdefault(rc['g'], []).append((now, i, rc))
            if i < CAP:
                slot_games.add(rc['g'])
            else:
                lostf[rc['g']] += 1
            b = best.get(rc['g'])
            if b is None or i < b[1]:
                best[rc['g']] = (now, i, rc)
    lost = sorted(g for g in seen if g not in slot_games)
    return seen, slot_games, lost, lostf, best


def dyn_summary(run):
    seen, quoted = set(), set()
    for now, tick, nr, ns, nonc, shut, resting in run.dyn_rows:
        quoted |= {t for t in resting}
    tok2g = {}
    for now, tick, nc, no, recs in run.st_rows:
        if now < SEAT:
            continue
        for rc in recs:
            tok2g[rc['tok']] = rc['g']
            seen.add(rc['g'])
    qg = {tok2g.get(t) for t in quoted if t in tok2g}
    return seen, qg, sorted(seen - qg)


P = print
P('P1-07 30-resting-order cap replay   (cap=%d from config/fund.json execution.max_resting_orders)' % CAP)
P('frames: %d slow ticks %d..%d (%s .. %s); bot seated %s -> %d post-seat frames used below'
  % (len(FR), FR[0][2], FR[-1][2], iso(FR[0][1]), iso(FR[-1][1]), iso(SEAT), len(post)))
P('gap: no frames between %s and %s (engine outage; tick_no did not advance)' %
  (iso(max(t for _, t, _ in FR if t < 1797100000)), iso(min(t for _, t, _ in FR if t > 1797100000))))
P('check passed on every frame and variant: live-param on_tick orders == first max_new of the full orderable list, '
  'all orders inside the captured candidate set')
P('broker rejections in the uncapped static run (base, all frames): %s' % dict(base.rest_reject))

P('\n== Per frame (base, post-seat): candidates (all gates) / orderable (sizing + broker, no cap) vs %d' % CAP)
P('  frame        tick  cand  orderable  shut(static)  | dyn: resting  non-cand slots  shut(dyn)')
dmap = {row[0]: row for row in base.dyn_rows}
for now, tick, nc, no, recs in post:
    dr = dmap.get(now)
    P('  %s  %4d  %4d  %9d  %12d  | %12d  %14d  %9d' % (iso(now), tick, nc, no, max(0, no - CAP),
                                                       dr[2], dr[4], dr[3]))

seen, slot_games, lost, lostf, best = static_summary(base, post)
P('\n== STATIC model (top-30 by edge each frame), post-seat')
P('(a) frames with orderable > 30: %d of %d (candidates > 30: %d)' % (
    sum(1 for r in post if r[3] > CAP), len(post), sum(1 for r in post if r[2] > CAP)))
P('    distinct orderable games: %d; held a top-30 slot in >=1 frame: %d' % (len(seen), len(slot_games)))
P('(b) truly lost games (orderable in >=1 frame, never in the top 30 of any frame): %d' % len(lost))
P('    %-20s %s %5s %6s %6s %4s %9s %13s %s' % ('game', 'ser', 'frames', 'ya', 'edge', 'qty', 'best rank', 'lead h range',
                                               'edge*qty $'))
ev_lost = 0.0
for g in _real_sorted(lost, key=lambda g: best[g][1]):
    xs = seen[g]
    now, i, rc = best[g]
    leads = [x[2]['lead'] for x in xs]
    ev = rc['edge'] * rc['q']
    ev_lost += ev
    P('    %-20s  %s  %5d  %5.2f  %6.4f %4d %9d   %5.1f..%5.1f  %6.2f' % (g, rc['ser'], len(xs), rc['ya'], rc['edge'], rc['q'],
                                                                  i + 1, min(leads), max(leads), ev))
P('(c) game-frames shut out (orderable, rank > 30): %d (of %d orderable game-frames)' % (
    sum(lostf.values()), sum(r[3] for r in post)))
P('(d) per calendar day (frame UTC day):')
byday = collections.defaultdict(lambda: [0, 0, 0, set(), 0])
for now, tick, nc, no, recs in post:
    d = byday[iso(now)[:5]]
    d[0] += 1
    d[1] += no > CAP
    d[2] += max(0, no - CAP)
    d[3] |= {rc['g'] for rc in recs[CAP:]}
    d[4] = max(d[4], no)
P('    day    frames  frames>30  game-frames shut  games shut in >=1 frame  max orderable')
for k in _real_sorted(byday):
    d = byday[k]
    P('    %s  %6d  %9d  %16d  %23d  %13d' % (k, d[0], d[1], d[2], len(d[3]), d[4]))
lost_by_date = collections.Counter(g[:7] for g in lost)
P('    truly lost games by game date: %s' % dict(_real_sorted(lost_by_date.items())))
P('    truly lost by series: %s' % dict(collections.Counter(best[g][2]['ser'] for g in lost)))
P('EV upper bound, truly lost (edge at min_qty x bot size at the game\'s best-ranked frame): $%.2f over %d games'
  % (ev_lost, len(lost)))

dseen, dquoted, dlost = dyn_summary(base)
P('\n== DYNAMIC model (resting orders count toward the cap, ttl expiry, memory kept; no fills/positions), post-seat')
P('    frames where an orderable candidate was shut out: %d of %d; game-frames shut out: %d; engine rejects: %d' % (
    sum(1 for r in base.dyn_rows if r[3] > 0), len(base.dyn_rows), sum(r[3] for r in base.dyn_rows), base.dyn_rej))
P('    slot-frames held by orders on non-candidate markets (stale/outside window): %d' % sum(r[4] for r in base.dyn_rows))
P('    distinct orderable games %d; quoted (rested >=1 frame) %d; never quoted (truly lost) %d' % (
    len(dseen), len(dquoted), len(dlost)))
ev_dlost = 0.0
for g in dlost:
    now, i, rc = best[g] if g in best else (None, None, None)
    ev_dlost += rc['edge'] * rc['q'] if rc else 0.0
    P('    %-20s %s ya %.2f edge %.4f qty %d best static rank %d lead %.1f h' % (g, rc['ser'], rc['ya'], rc['edge'],
                                                                           rc['q'], i + 1, rc['lead']))
P('    EV upper bound, dynamic truly lost: $%.2f' % ev_dlost)
P('    in both models: %s' % _real_sorted(set(lost) & set(dlost)))

# ---- fill rate
filled = set()
for f in glob.glob(os.path.join(ROOT, 'data', 'fills', '*.jsonl')):
    for line in open(f):
        x = json.loads(line)
        if x.get('bot') == 'P1-07' and x.get('side') == 'buy':
            filled.add(MOD.game_code(type('M', (), {'event': x['inst'].rsplit('-', 1)[0]})()))
P('\n== Fill rate')
P('    games with a P1-07 buy fill (data/fills/*.jsonl): %d' % len(filled))
P('    of those, quoted in the dynamic replay: %d; in a static top-30 slot: %d' % (
    len(filled & dquoted), len(filled & slot_games)))
fr_d = len(filled) / max(1, len(dquoted))
fr_s = len(filled) / max(1, len(slot_games))
P('    fill rate per quoted game: %d/%d = %.2f (dynamic) ; %d/%d = %.2f (static)' % (
    len(filled), len(dquoted), fr_d, len(filled), len(slot_games), fr_s))
P('    expected value lost ~ upper bound x fill rate: static $%.2f x %.2f = $%.2f ; dynamic $%.2f x %.2f = $%.2f' % (
    ev_lost, fr_s, ev_lost * fr_s, ev_dlost, fr_d, ev_dlost * fr_d))

# ---- one-parameter variants
P('\n== One-parameter EVOLVE-BLOCK variants (post-seat). static: games with a top-30 slot / truly lost; '
  'dynamic: games rested / never rested')
bl_s, bl_d = set(lost), set(dlost)
bq_s, bq_d = slot_games, dquoted
P('  %-20s %6s %6s %6s %6s %6s %6s | %6s %6s %6s %6s %6s | %s' % (
    'variant', 'frm>30', 'quoted', 'lost', 'recov', 'new', 'dropd', 'quoted', 'lost', 'recov', 'new', 'dropd', 'rejects'))
for r in runs:
    rows = [x for x in r.st_rows if x[0] >= SEAT]
    s_seen, s_slot, s_lost, _, _ = static_summary(r, rows)
    d_seen, d_q, d_lost = dyn_summary(r)
    P('  %-20s %6d %6d %6d %6d %6d %6d | %6d %6d %6d %6d %6d | %d' % (
        r.name, sum(1 for x in rows if x[3] > CAP), len(s_slot), len(s_lost), len(bl_s & s_slot), len(s_slot - bq_s),
        len(bq_s - s_slot), len(d_q), len(d_lost), len(bl_d & d_q), len(d_q - bq_d), len(bq_d - d_q), r.dyn_rej))
P('  recov = base-lost games quoted under the variant; new = games quoted only under the variant; '
  'dropd = base-quoted games the variant no longer quotes.')
P('  no variant changes PARAMS["series"], so none quotes a parent (P1-02: NBA/NFL) game.')

# ---- current state
view, now, tick = views_last
live = json.load(open(os.path.join(ROOT, 'data', 'accounts', 'P1-07.json')))
P('\n== CURRENT STATE: live data/accounts/P1-07.json on the latest frame %s (slow tick %d)' % (iso(now), tick))
P('    live: %d resting orders, rej=%d, last_reject=%r, mem.at %d entries, frz %s, positions %d, cash %.2f' % (
    len(live['orders']), live['rej'], live['last_reject'], len(live['mem'].get('at') or {}), live['mem'].get('frz'),
    len(live['pos']), live['cash']))
acct = copy.deepcopy(live)
acct['orders'] = []
ranked, orders_all, _ = call(base.S_all, view, now, tick, acct, live['cash'])
cand = {t: c for t, c in ranked}
bk = Broker(cfg_nocap, now, tick, view['by_id'], {}, None)
ordl = []
for o in orders_all:
    n0 = len(acct['orders'])
    bk.execute(acct, o)
    if len(acct['orders']) > n0:
        ordl.append(o['inst'])
live_toks = {o['inst'] for o in live['orders']}
stale = [o for o in live['orders'] if o['inst'] not in cand]
P('    orderable candidates now (live mem, no cap): %d; candidates (all gates): %d' % (len(ordl), len(ranked)))
P('    live resting orders on a current candidate: %d; on non-candidates: %d' % (len(live_toks & set(cand)), len(stale)))
for o in stale:
    mid = o['inst'][:-2]
    eta = LAST_SLOW_TS + (o['exp'] - max(slow)) * 1800.0
    P('      stale  %-42s placed %s  exp tick %d (~%sZ)  market in frame: %s' % (
        o['inst'], iso(o['ts']), o['exp'], iso(eta), mid in view['by_id']))
P('    shut out by the cap now (orderable, no live resting order), by edge rank:')
for i, t in enumerate(ordl):
    if t in live_toks:
        continue
    edge, m, L, fair, g = cand[t]
    st = base.S.start_of(m)
    pull = st - base.S.p.pull_min * 60.0
    P('      rank %2d  %-20s %s ya %.2f edge %.4f start ~%sZ lead %.1f h  pull %sZ  in mem.at: %s' % (
        i + 1, g, 'W' if 'NCAAWB' in m.series else 'M', m.ya, edge, iso(st), (st - now) / 3600.0, iso(pull),
        m.id in (live['mem'].get('at') or {})))
in_slot_rank = [i + 1 for i, t in enumerate(ordl) if t in live_toks]
P('    ranks of the %d live Dec-13 resting orders among orderable now: %s' % (len(in_slot_rank), in_slot_rank))
exps = collections.Counter(o['exp'] for o in live['orders'])
P('    live order expiries (tick: count): %s; last slow tick %d at %s' % (dict(_real_sorted(exps.items())), max(slow),
                                                                         iso(LAST_SLOW_TS)))
for t in ordl:
    if t not in live_toks:
        o = next(x for x in orders_all if x['inst'] == t)
        P('    shut-out order the bot would place: %s qty %d at %.2f -> edge x qty $%.2f; x fill rate %.2f = $%.2f' % (
            t, o['qty'], o['limit'], cand[t][0] * o['qty'], fr_d, cand[t][0] * o['qty'] * fr_d))

P('\n    mem.at entries with no live resting order (at is pruned to markets in view, not to candidates):')
at = live['mem'].get('at') or {}
last2 = {r[0]: r for r in base.st_rows[-2:]}
for mid in at:
    if mid + ':N' in live_toks:
        continue
    m = view['by_id'].get(mid)
    marks = []
    for ts_, row in _real_sorted(last2.items()):
        rk = [i + 1 for i, rc in enumerate(row[4]) if rc['tok'] == mid + ':N']
        marks.append('%s: %s' % (iso(ts_)[6:], ('orderable rank %d' % rk[0]) if rk else 'not a candidate'))
    if m is None:
        P('      %-40s not in the latest frame | %s' % (mid, '; '.join(marks)))
        continue
    st = base.S.start_of(m)
    legs = [x for x in view['markets'] if x.event == m.event and x.series == m.series]
    psum = sum(x.ya for x in legs) if all(x.ya is not None for x in legs) else None
    P('      %-40s ya %s yb %s spread %s pair sum %s start ~%sZ lead %.1f h | %s' % (
        mid, m.ya, m.yb, None if m.ya is None or m.yb is None else round(m.ya - m.yb, 3),
        None if psum is None else round(psum, 3), iso(st) if st else None,
        (st - now) / 3600.0 if st else float('nan'), '; '.join(marks)))
P('\n    DYNAMIC model, last two frames: shut-out games and stale slots')
for row in base.dyn_rows[-2:]:
    P('      %s resting %d, non-candidate slots %d, shut out: %s' % (
        iso(row[0]), row[2], row[4], [(r['g'], round(r['edge'], 4), r['q']) for r in row[5]]))
