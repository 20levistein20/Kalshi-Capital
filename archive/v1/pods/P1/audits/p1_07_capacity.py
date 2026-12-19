#!/usr/bin/env python3
"""P1-07 capacity: do maker fills scale with order size? (read-only on data/; writes only to a temp sandbox)

Question: P1-07 posts ~28-33 NO contracts per game at $5,000 equity. If it posted 2x/4x/6x (equity $10k/$20k/$30k),
how many more contracts would the engine's maker-queue model have filled on the same recorded prints?

Method
  * Episodes: every data/episodes/<day>/ whose metadata lists a KXNCAAMBGAME/KXNCAAWBGAME market. Days are merged
    into contiguous segments (A = episodes that end before the bot's seat time, B = the rest) and written to a temp
    folder as one merged episode per segment: steps concatenated by ts, market info = the EARLIEST day's entry,
    settlement = union. Merging is needed because engine.replay.episode_snapshots settles every market with a result
    at the last step of an episode (end-of-episode reveal); per-day replay would reveal next-day results early.
  * Snapshots come from engine.replay.episode_snapshots(every=1) on the merged episode (no look-ahead: settlement only
    at the first step at/after close; the end-of-segment reveal happens only at the very last step).
  * Each snapshot is one SLOW tick of engine.runner.run_tick (fast=None) in a sandbox (config/fund.json, fund/pods.json
    copied; roster = P1-07 alone, real module, cadence fast). Every fill goes through the real Broker + Gate.
  * FAST mode (main): between recorded steps i and i+1 the driver adds fast ticks every 120 s (run_tick fast='auto',
    as the live loop does), up to 28 min after step i. A fast tick carries step i's book (the latest book known at
    that time; stale, never future) and the prints of step i+1 whose own ts falls in (previous tick, this tick].
    This reproduces the live clock: maker prints processed every 2 min, pull at 2-min granularity, and the bot's
    cancel of the remainder right after a partial fill (held game) after ~2 min of flow, not 30.
  * SLOW mode (sensitivity): recorded steps only (30-min ticks).
  * Equity: roster alloc = target; one empty warm-up tick seats the bot (rookie half), the driver sets rookie_until to
    the warm-up time and the first real (slow) tick tops it up to alloc_req with the engine's own allocation code.
  * Per game: posted = original qty of the last order placed before the first fill (or the largest order if never
    filled); filled = sum of buy fills. Coverage = share of recorded steps between first post and the pull (45 min
    before the estimated start) in which the market's book was recorded (prints exist only for recorded markets).
  * Validation: a $5,000 FAST run of segment B starting at the bot's seat time, compared game by game with the live
    P1-07 buy fills in data/fills.
  * Flow ceiling: for every game P1-07 filled live, all recorded prints that hit a NO bid at the live fill price
    (taker side yes, NO price <= L) after the order time until the pull. Order time = the validation replay's first
    post on that token (live order ts in the ledger is overwritten as prints are consumed), else the first recorded
    step in the window. q_ahead = the replay order's q_ahead, else Broker._queue_ahead on that first recorded book.

Usage (repo root): TMPDIR=<scratch> python3 pods/P1/audits/p1_07_capacity.py > pods/P1/audits/p1_07_capacity.out.txt
"""
import collections
import glob
import gzip
import json
import multiprocessing as mp
import os
import pathlib
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine.broker import Broker                     # noqa: E402
from engine.model import Market                      # noqa: E402
from engine.recorder import read_episode             # noqa: E402
from engine.replay import episode_snapshots          # noqa: E402
from engine.runner import run_tick                   # noqa: E402
from engine.store import Store, read_json            # noqa: E402
from fund import ladder as LAD                       # noqa: E402
from fund import risk as R                           # noqa: E402
import strategies.p1_tail.p1_dog_ml_no_m1 as MOD     # noqa: E402

DATA = ROOT / 'data'
BOT = 'P1-07'
MODULE = 'strategies.p1_tail.p1_dog_ml_no_m1'
SER = ('KXNCAAMBGAME', 'KXNCAAWBGAME')
LEVELS = [5000.0, 10000.0, 20000.0, 30000.0]
FAST_S = 120.0
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime('%m-%d %H:%M')
B = next(b for b in json.load(open(ROOT / 'fund' / 'roster.json'))['bots'] if b['id'] == BOT)
SEAT = float(B['seated'])
S0 = MOD.DogMoneylineNo(B.get('params'))
PULL_S = S0.p.pull_min * 60.0


def gcode(tok_or_ticker):
    t = tok_or_ticker[2:] if tok_or_ticker.startswith('K:') else tok_or_ticker
    t = t[:-2] if t.endswith((':N', ':Y')) else t
    return MOD.game_code(Market({'event': t.rsplit('-', 1)[0]}))


# ------------------------------------------------------------------ episodes and segments
EPS = []
for d in sorted(glob.glob(str(DATA / 'episodes' / '*'))):
    meta, steps, sett = read_episode(pathlib.Path(d))
    if steps and any(t.startswith(SER) for t in (meta.get('markets') or {})):
        EPS.append((pathlib.Path(d), meta, steps, sett))
SEGS = {'A': [e for e in EPS if e[2][-1]['ts'] < SEAT], 'B': [e for e in EPS if e[2][-1]['ts'] >= SEAT]}
SEGS = {k: v for k, v in SEGS.items() if v}
INFO, RAW = {}, []          # earliest market info; all raw steps (for coverage / flow ceiling)
for _, meta, steps, _ in EPS:
    for t, i in meta['markets'].items():
        INFO.setdefault(t, i)
    RAW += steps
RAW.sort(key=lambda s: s['ts'])


def pull_of(ticker):
    i = INFO.get(ticker) or {}
    st = S0.start_of(Market({'series': i.get('series'), 'exp': i.get('exp'), 'close': i.get('close')}))
    return None if st is None else st - PULL_S


def coverage(ticker, t0, t1):
    st = [s for s in RAW if t0 <= s['ts'] <= t1]
    return (sum(1 for s in st if ticker in s['books']), len(st))


def merged_dir(tmp, seg):
    out = pathlib.Path(tmp) / ('ep_' + seg)
    out.mkdir(parents=True, exist_ok=True)
    meta, steps, sett = {'name': 'merged-' + seg, 'step_s': 1800, 'markets': {}}, [], {}
    for _, m, st, se in SEGS[seg]:
        for t, i in m['markets'].items():
            meta['markets'].setdefault(t, i)
        steps += st
        sett.update(se)
    steps.sort(key=lambda s: s['ts'])
    with gzip.open(out / 'steps.jsonl.gz', 'wt', encoding='utf-8') as f:
        for s in steps:
            f.write(json.dumps(s, separators=(',', ':')) + '\n')
    json.dump(meta, open(out / 'metadata.json', 'w'))
    json.dump(sett, open(out / 'settlement.json', 'w'))
    return out


def build_ticks(snaps, raw, start_ts, fast):
    """snaps = episode_snapshots(every=1) of the merged episode; raw = its raw steps (same order, 1:1).
    FAST: prints that episode_snapshots drops because they are stamped after their own step's ts (fetched during the
    tick) are put back at the first 120-s tick after their ts (never earlier than their own timestamp)."""
    assert len(snaps) == len(raw) and all(x['ts'] == y['ts'] for x, y in zip(snaps, raw))
    idx = [i for i, s in enumerate(snaps) if s['ts'] >= start_ts]
    snaps, raw = [snaps[i] for i in idx], [raw[i] for i in idx]
    out, rescued = [], 0.0
    for i, s in enumerate(snaps):
        if i == 0 or not fast:
            out.append(('slow', s))
            continue
        prev = snaps[i - 1]
        subs = []
        k = 1
        while prev['ts'] + k * FAST_S < s['ts'] - 30 and k * FAST_S <= 1680:
            subs.append(prev['ts'] + k * FAST_S)
            k += 1
        edges = subs + [s['ts']]
        buckets = [dict() for _ in edges]
        late = [p for p in raw[i - 1]['trades'] if prev['ts'] < p['ts'] <= s['ts']]
        rescued += sum(p['n'] for p in late)
        allp = [(mid, p) for mid, ps in (s.get('trades') or {}).items() for p in ps] + \
               [('K:' + p['t'], {'ts': p['ts'], 'yp': p['yp'], 'n': p['n'], 'side': p['side']}) for p in late]
        for mid, p in allp:
            j = next(j for j, e in enumerate(edges) if p['ts'] <= e)
            buckets[j].setdefault(mid, []).append(p)
        for j, t in enumerate(subs):
            mk = [m for m in prev['markets'] if not (m.get('close') and m['close'] <= t)]
            out.append(('fast', {'ts': t, 'ok': True, 'markets': mk, 'resolved': {}, 'trades': buckets[j], 'ext': {}}))
        out.append(('slow', dict(s, trades=buckets[-1])))
    return out, rescued


# ------------------------------------------------------------------ one replay
def run(job):
    seg, start_ts, equity, fast, tmpbase = job
    tmp = pathlib.Path(tempfile.mkdtemp(prefix='p107cap_', dir=tmpbase))
    root, data = tmp / 'root', tmp / 'data'
    (root / 'config').mkdir(parents=True)
    (root / 'fund').mkdir(parents=True)
    shutil.copy(ROOT / 'config' / 'fund.json', root / 'config' / 'fund.json')
    shutil.copy(ROOT / 'fund' / 'pods.json', root / 'fund' / 'pods.json')
    json.dump({'bots': [{'id': BOT, 'pod': 'P1', 'name': B['name'], 'module': MODULE, 'cadence': 'fast',
                         'alloc': equity, 'params': B.get('params')}]}, open(root / 'fund' / 'roster.json', 'w'))
    st = Store(root, data)
    orders, rej, errors = {}, collections.Counter(), collections.Counter()
    lim = {'mkt_min': 1e18, 'subj_min': 1e18, 'use_max': 0.0, 'use_game': None}
    ep = merged_dir(tmp, seg)
    snaps = episode_snapshots(ep, every=1)[1]
    ticks, rescued = build_ticks(snaps, read_episode(ep)[1], start_ts, fast)
    t0 = ticks[0][1]['ts'] - 600.0           # warm-up: seat the bot, then let the engine top it up to alloc_req
    run_tick(root, data, now=t0, snapshot={'ts': t0, 'ok': True, 'markets': [], 'trades': {}, 'resolved': {}, 'ext': {}},
             build_site=False, record=False)
    a = st.account(BOT)
    a['rookie_until'] = t0
    st.save_account(a)
    prev_rej, first_alloc = a.get('rej', 0), None
    for mode, snap in ticks:
        now = snap['ts']
        s = run_tick(root, data, now=now, snapshot=snap, build_site=False, record=False,
                     fast=None if mode == 'slow' else 'auto')
        for e in s['errors']:
            errors[e['err']] += 1
        a = st.account(BOT)
        if first_alloc is None:
            first_alloc = (a['alloc'], a['flows'], a['cash'])
        if a.get('rej', 0) > prev_rej:
            rej[str(a.get('last_reject'))[:60]] += a['rej'] - prev_rej
            prev_rej = a['rej']
        live_ids = set()
        for o in a['orders']:
            live_ids.add((seg, o['id']))
            if (seg, o['id']) not in orders:
                orders[(seg, o['id'])] = {'inst': o['inst'], 'qty': o['qty'], 'limit': o['limit'], 'ts': now,
                                          'q_ahead': o['q_ahead'], 'gone': None}
        for k, o in orders.items():
            if o['gone'] is None and k not in live_ids:
                o['gone'] = now                    # prints up to this tick were processed against it
        # locked limits: worst-case loss per game (cost of position + resting buys) vs the gate's limits this tick
        pod = st.state()['pods']['P1']
        eq = a['cash'] + sum(p['q'] * p.get('mk', p['avg']) for p in a['pos'].values())
        pod_eq = pod['cash'] + eq
        lim['mkt_min'] = min(lim['mkt_min'], R.MAX_MARKET_LOSS_FRAC * pod_eq)
        lim['subj_min'] = min(lim['subj_min'], min(R.MAX_SUBJECT_LOSS_FRAC * pod_eq,
                                                   R.SUBJECT_ROOM_FRAC * max(0.0, LAD.room(pod, pod_eq))))
        use = collections.Counter()
        for tok, p in a['pos'].items():
            use[gcode(tok)] += p['q'] * p['avg'] + p.get('fee', 0.0)
        for o in a['orders']:
            if o['side'] == 'buy':
                use[gcode(o['inst'])] += o['qty'] * o['limit'] + o.get('fee_est', 0.0)
        for g, v in use.items():
            if v > lim['use_max']:
                lim['use_max'], lim['use_game'] = v, g
    fills = []
    for f in sorted((data / 'fills').glob('*.jsonl')):
        fills += [json.loads(x) for x in open(f) if x.strip()]
    fills = [f for f in fills if f.get('bot') == BOT]
    a = st.account(BOT)
    eq = a['cash'] + sum(p['q'] * p.get('mk', p['avg']) for p in a['pos'].values())
    out = {'equity': equity, 'fast': fast, 'segs': [seg], 'rescued': rescued, 'start': start_ts, 'orders': orders,
           'fills': fills, 'rej': dict(rej), 'errors': dict(errors), 'lim': lim, 'alloc0': [first_alloc],
           'ticks': len(ticks), 'final_eq': eq, 'flows': a['flows'], 'open_pos': len(a['pos']),
           'status': a.get('status')}
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def combine(rs):
    out = {'equity': rs[0]['equity'], 'fast': rs[0]['fast'], 'segs': [], 'rescued': 0.0, 'start': rs[0]['start'],
           'orders': {}, 'fills': [], 'rej': collections.Counter(), 'errors': collections.Counter(), 'alloc0': [],
           'ticks': 0, 'final_eq': 0.0, 'flows': 0.0, 'open_pos': 0, 'status': [],
           'lim': {'mkt_min': 1e18, 'subj_min': 1e18, 'use_max': 0.0, 'use_game': None}}
    for r in rs:
        for k in ('segs', 'alloc0', 'fills'):
            out[k] += r[k]
        for k in ('rescued', 'ticks', 'final_eq', 'flows', 'open_pos'):
            out[k] += r[k]
        out['orders'].update(r['orders'])
        out['rej'].update(r['rej'])
        out['errors'].update(r['errors'])
        out['status'].append(r['status'])
        out['lim']['mkt_min'] = min(out['lim']['mkt_min'], r['lim']['mkt_min'])
        out['lim']['subj_min'] = min(out['lim']['subj_min'], r['lim']['subj_min'])
        if r['lim']['use_max'] > out['lim']['use_max']:
            out['lim']['use_max'], out['lim']['use_game'] = r['lim']['use_max'], r['lim']['use_game']
    out['rej'], out['errors'] = dict(out['rej']), dict(out['errors'])
    return out


# ------------------------------------------------------------------ per-game summary
def games(res):
    by_tok = collections.defaultdict(list)
    for oid, o in sorted(res['orders'].items()):
        by_tok[o['inst']].append(o)
    buys = collections.defaultdict(list)
    for f in res['fills']:
        if f['side'] == 'buy':
            buys[f['inst']].append(f)
    rows = {}
    for tok, os_ in by_tok.items():
        fb = buys.get(tok, [])
        t_fill = min(f['ts'] for f in fb) if fb else None
        before = [o for o in os_ if t_fill is None or o['ts'] < t_fill]
        posted = before[-1]['qty'] if (fb and before) else max(o['qty'] for o in os_)
        filled = sum(f['qty'] for f in fb)
        risk = sum(f['qty'] * f['px'] + f['fee'] for f in fb)
        pull = pull_of(tok[2:-2])
        cov = coverage(tok[2:-2], os_[0]['ts'], pull if pull else os_[0]['ts'])
        rows[gcode(tok)] = {'tok': tok, 'posted': posted, 'filled': filled, 'risk': risk, 'first': os_[0]['ts'],
                            'q_ahead': os_[0]['q_ahead'], 'limit': os_[0]['limit'], 'n_orders': len(os_),
                            't_fill': t_fill, 'cov': cov, 'full_cov': cov[1] > 0 and cov[0] == cov[1]}
    return rows


def summ(rows, keep=None):
    rs = [r for g, r in rows.items() if keep is None or g in keep]
    fl = [r for r in rs if r['filled'] > 0]
    return {'quoted': len(rs), 'filled_games': len(fl), 'contracts': sum(r['filled'] for r in fl),
            'posted_on_filled': sum(r['posted'] for r in fl),
            'mean_frac': (sum(r['filled'] / r['posted'] for r in fl) / len(fl)) if fl else 0.0,
            'risk': sum(r['risk'] for r in fl), 'limited': sum(1 for r in fl if r['filled'] < r['posted']),
            'posted_med': sorted(r['posted'] for r in rs)[len(rs) // 2] if rs else 0}


def pnl(res):
    return res['final_eq'] - res['flows']


# ------------------------------------------------------------------ main
if __name__ == '__main__':
    P = print
    t_start = time.time()
    tmpbase = tempfile.mkdtemp(prefix='p107cap_runs_')
    segs = sorted(SEGS)
    jobs = [(g, 0.0, e, f, tmpbase) for f in (True, False) for e in LEVELS for g in segs] + \
           [('B', SEAT, 5000.0, True, tmpbase)]
    with mp.get_context('fork').Pool(min(len(jobs), max(1, (os.cpu_count() or 2)))) as pool:
        res = pool.map(run, jobs)
    shutil.rmtree(tmpbase, ignore_errors=True)
    VAL = res[-1]
    FAST = {e: combine([r for r in res[:-1] if r['fast'] and r['equity'] == e]) for e in LEVELS}
    SLOW = {e: combine([r for r in res[:-1] if not r['fast'] and r['equity'] == e]) for e in LEVELS}
    out = [FAST[e] for e in LEVELS] + [SLOW[e] for e in LEVELS] + [VAL]

    P('P1-07 capacity replay (real engine.replay.episode_snapshots -> engine.runner.run_tick -> Broker/Gate)')
    P('bot seated %s; params = PARAMS defaults (roster params %s); pull %d min before start' % (
        iso(SEAT), B.get('params'), S0.p.pull_min))
    for k in segs:
        P('segment %s: %s' % (k, ', '.join('%s (%d steps %s..%s)' % (d.name, len(st), iso(st[0]['ts']), iso(st[-1]['ts']))
                                         for d, _, st, _ in SEGS[k])))
    gaps = [(iso(RAW[i - 1]['ts']), iso(RAW[i]['ts'])) for i in range(1, len(RAW)) if RAW[i]['ts'] - RAW[i - 1]['ts'] > 3600]
    P('gaps > 1 h between recorded steps: %s' % gaps)
    for r in out:
        P('run eq=%6.0f %s segs=%s start=%s: ticks %d, alloc/flows/cash after top-up %s, engine errors %s, rejects %s, '
          'bot status at end %s, late prints put back (all markets) %.0f contracts' % (
              r['equity'], 'FAST' if r['fast'] else 'SLOW', '+'.join(r['segs']),
              iso(r['start']) if r['start'] else 'segment start', r['ticks'],
              [tuple(round(x, 2) for x in t) for t in r['alloc0']], r['errors'] or 0, r['rej'], r['status'], r['rescued']))

    # ---------------- recorded coverage of NCAA markets
    P('\n== Recording coverage (prints exist only for markets the recorder chose at that step)')
    for d, meta, st, _ in EPS:
        n = [sum(1 for t in s['books'] if t.startswith(SER)) for s in st]
        npr = sum(1 for s in st for p in s['trades'] if p['t'].startswith(SER))
        P('  %s: NCAA markets in metadata %3d; NCAA books per step min/median/max %d/%d/%d; NCAA prints %d' % (
            d.name, sum(1 for t in meta['markets'] if t.startswith(SER)), min(n), sorted(n)[len(n) // 2], max(n), npr))

    P('\n== Tape sampling: NCAA print volume by (print ts - its step ts); episode_snapshots drops prints stamped after the step')
    for d, meta, st, _ in EPS:
        b = collections.Counter()
        for s_ in st:
            for p in s_['trades']:
                if p['t'].startswith(SER):
                    lag = s_['ts'] - p['ts']
                    b['after step (dropped)' if lag < 0 else ('0-4 min before' if lag <= 240 else '>4 min before')] += p['n']
        tot = sum(b.values()) or 1.0
        P('  %s: %s of %.0f contracts' % (d.name, {k: round(v / tot, 3) for k, v in sorted(b.items())}, tot))

    # ---------------- 3. baseline validation
    P('\n== Baseline validation: $5,000 FAST replay of segment B from the seat time vs live data/fills')
    live = []
    for f in sorted(glob.glob(str(DATA / 'fills' / '*.jsonl'))):
        live += [json.loads(x) for x in open(f) if x.strip()]
    live = [f for f in live if f.get('bot') == BOT and f.get('side') == 'buy']
    lg = collections.defaultdict(lambda: {'q': 0, 'px': None, 'ts': None, 'tok': None})
    for f in live:
        g = lg[gcode(f['inst'])]
        g['q'] += f['qty']
        g['px'] = f['px']
        g['tok'] = f['inst']
        g['ts'] = f['ts'] if g['ts'] is None else min(g['ts'], f['ts'])
    vrows = games(VAL)
    vs = summ(vrows)
    P('  live: %d games filled, %d contracts (%s .. %s)' % (len(lg), sum(g['q'] for g in lg.values()),
                                                         iso(min(g['ts'] for g in lg.values())), iso(max(g['ts'] for g in lg.values()))))
    P('  replay: %d games quoted, %d filled, %d contracts; in-sample P&L $%.2f' % (vs['quoted'], vs['filled_games'],
                                                                              vs['contracts'], pnl(VAL)))
    both = sorted(g for g in lg if g in vrows and vrows[g]['filled'] > 0)
    live_only = sorted(g for g in lg if not (g in vrows and vrows[g]['filled'] > 0))
    rep_only = sorted(g for g, r in vrows.items() if r['filled'] > 0 and g not in lg)
    P('  filled in both: %d games (live %d contracts, replay %d); live only: %d games (%d contracts); replay only: %d games (%d)' % (
        len(both), sum(lg[g]['q'] for g in both), sum(vrows[g]['filled'] for g in both), len(live_only),
        sum(lg[g]['q'] for g in live_only), len(rep_only), sum(vrows[g]['filled'] for g in rep_only)))
    P('  %-18s %6s %5s %5s | %6s %6s %6s %8s %s' % ('game', 'live t', 'liveq', 'L', 'rep q', 'posted', 'qahead', 'cov', 'why (live-only)'))
    for g in sorted(lg, key=lambda g: lg[g]['ts']):
        x, r = lg[g], vrows.get(g)
        t = x['tok'][2:-2]
        in_meta = t in INFO
        pl = pull_of(t)
        win = (max(SEAT, pl - (S0.p.max_lead_h * 3600.0 - PULL_S)), pl) if pl else (SEAT, SEAT)
        cv = coverage(t, *win)
        if r and r['filled'] > 0:
            why = ''
        elif not in_meta:
            why = 'market never recorded in any episode'
        elif cv[0] == 0:
            why = 'not recorded in the quote window (%d steps)' % cv[1]
        elif r is None:
            why = 'recorded %d/%d window steps; replay never quoted it' % cv
        else:
            why = 'quoted (%d orders), recorded prints did not reach it' % r['n_orders']
        P('  %-18s %s %5d %5.2f | %6s %6s %6s %8s %s' % (
            g, iso(x['ts'])[3:], x['q'], x['px'], r['filled'] if r else '-', r['posted'] if r else '-',
            int(r['q_ahead']) if r else '-', '%d/%d' % (r['cov'] if r else cv), why))
    if rep_only:
        P('  replay-only fills: %s' % [(g, vrows[g]['filled'], iso(vrows[g]['t_fill'])) for g in rep_only])
    out_fill = [g for g in live_only if 1797007630 < lg[g]['ts'] < 1797141600]
    P('  live fills stamped inside the outage window (12-11 17:07Z..12-13 06:00Z): %d' % len(out_fill))
    PR = collections.defaultdict(list)
    for s_ in RAW:
        for p in s_['trades']:
            PR[p['t']].append(p)
    hit = 0
    for f in live:
        t, L = f['inst'][2:-2], f['px']
        if any(f['ts'] - 130 < p['ts'] <= f['ts'] and p['side'] == 'yes' and round(1 - p['yp'], 6) <= L + 1e-6 for p in PR[t]):
            hit += 1
    P('  tape completeness check: live maker fills with a recorded print at/through L in the 130 s before the fill: '
      '%d of %d' % (hit, len(live)))

    # ---------------- live-ledger bound (engine rule: after any fill the game is held and the rest is cancelled)
    from engine.fees import fee as calc_fee
    from engine.sdk import kelly_binary
    cfg = json.load(open(ROOT / 'config' / 'fund.json'))
    ser_fee = {}
    for t, i in INFO.items():
        ser_fee.setdefault(i.get('series'), i.get('fee'))
    part_q = full_q = n_part = n_full = 0
    for g, x in lg.items():
        f0 = next(f for f in live if gcode(f['inst']) == g)
        t, L = x['tok'][2:-2], x['px']
        m = {'fee': (INFO.get(t) or {}).get('fee') or ser_fee.get(t.split('-')[0])}
        per = L + calc_fee(cfg, m, L, 100, True) / 100.0
        k = kelly_binary(1.0 - f0['fair'], per) * S0.p.kelly * 5000.0 / per
        q_est = int(min(0.005 * 5000.0 / per, k))
        x['q_est'] = q_est
        if x['q'] >= q_est - 1:
            full_q += x['q']
            n_full += 1
        else:
            part_q += x['q']
            n_part += 1
    P('\n== Live-ledger bound (posted re-computed with the bot formula at equity $5,000; full = filled >= posted - 1)')
    P('  live games: %d full (%d contracts), %d partial (%d contracts). Partial fills were burst-limited: the bot cancels the'
      % (n_full, full_q, n_part, part_q))
    P('  rest after any fill, so a bigger order fills the same. Upper bound at k x size = partial + k x full:')
    P('  %s' % {('%dx' % k): '%d contracts = %.2fx' % (part_q + k * full_q, (part_q + k * full_q) / (part_q + full_q))
                for k in (2, 4, 6)})

    # ---------------- 4. per equity level
    base_rows = games(FAST[5000.0])
    def table(R_, title, keep=None):
        P('\n== %s' % title)
        P('  %-7s %6s %7s %7s %9s %8s %9s %8s %7s %9s %8s' % ('equity', 'posted', 'quoted', 'filled', 'contracts',
                                                          'meanfrac', '$ at risk', 'flow-lim', 'x base', 'P&L(IS)', 'open pos'))
        b = summ(games(R_[5000.0]), keep)['contracts']
        for e in LEVELS:
            s = summ(games(R_[e]), keep)
            P('  %7.0f %6d %7d %7d %9d %8.2f %9.2f %8d %7.2f %9.2f %8d' % (
                e, s['posted_med'], s['quoted'], s['filled_games'], s['contracts'], s['mean_frac'], s['risk'],
                s['limited'], s['contracts'] / b if b else float('nan'), pnl(R_[e]), R_[e]['open_pos']))
    table(FAST, 'Per equity level, FAST clock (main), all segments (posted = median contracts per quoted game)')
    full = {g for g, r in base_rows.items() if r['full_cov']}
    table(FAST, 'Same, only games whose $5,000 quote window was fully recorded (%d games)' % len(full), keep=full)
    table(SLOW, 'Sensitivity: SLOW clock (30-min ticks only), all segments')

    P('\n== Per game, FAST clock: filled contracts at each level (posted in brackets), games filled at any level')
    G = {e: games(FAST[e]) for e in LEVELS}
    allg = sorted({g for e in LEVELS for g, r in G[e].items() if r['filled'] > 0}, key=lambda g: G[5000.0].get(g, {}).get('first') or 0)
    P('  %-18s %5s %7s %6s  %s' % ('game', 'L', 'qahead', 'cov', '   '.join('%6.0f' % e for e in LEVELS)))
    for g in allg:
        r0 = G[5000.0].get(g) or next(G[e][g] for e in LEVELS if g in G[e])
        P('  %-18s %5.2f %7d %6s  %s' % (g, r0['limit'], r0['q_ahead'], '%d/%d' % r0['cov'], '  '.join(
            ('%3d(%3d)' % (G[e][g]['filled'], G[e][g]['posted'])) if g in G[e] else '   -    ' for e in LEVELS)))
    same = [g for g in allg if all(g in G[e] and G[e][g]['filled'] > 0 for e in LEVELS)]
    P('  games filled at every level: %d; contracts on them: %s' % (
        len(same), {int(e): sum(G[e][g]['filled'] for g in same) for e in LEVELS}))
    for e in LEVELS[1:]:
        newg = [g for g in G[e] if G[e][g]['filled'] > 0 and not (g in G[5000.0] and G[5000.0][g]['filled'] > 0)]
        lost = [g for g in G[5000.0] if G[5000.0][g]['filled'] > 0 and not (g in G[e] and G[e][g]['filled'] > 0)]
        P('  eq %.0f vs 5000: games filled only at %.0f: %s; filled at 5000 but not at %.0f: %s' % (e, e, newg, e, lost))

    P('\n== Locked limits (per tick, from the sandbox pod: capital $100k, Green)')
    for e in LEVELS:
        lm = FAST[e]['lim']
        P('  eq %6.0f: max worst-case loss on one game (position + resting) $%.2f (%s); market limit min $%.2f; '
          'subject limit min $%.2f; hit: %s; gate sizing rejects: %d' % (
              e, lm['use_max'], lm['use_game'], lm['mkt_min'], lm['subj_min'],
              'yes' if lm['use_max'] > min(lm['mkt_min'], lm['subj_min']) - 1e-6 else 'no',
              sum(v for k, v in FAST[e]['rej'].items() if k.startswith('sizing'))))
    P('  strategy cap per game = min(market limit, subject limit, 0.005 x equity): $%s' % (
        {int(e): round(min(500.0, 1500.0, 0.005 * e), 2) for e in LEVELS}))
    P('  equity at which 0.005 x equity reaches the $%.0f market limit: $%.0f (above the $%.0f allocation cap)' % (
        R.MAX_MARKET_LOSS_FRAC * 100000.0, R.MAX_MARKET_LOSS_FRAC * 100000.0 / S0.p.mkt_frac, R.BOT_ALLOC_MAX))

    # ---------------- 5. flow ceiling for live-filled games
    P('\n== Flow ceiling from recorded prints, games P1-07 filled live (NO bid at the live fill price L)')
    P('  t0 = validation replay first post on the token (else first recorded window step); end = pull (start - 45 min)')
    P('  at = contracts printed AT L, thru = printed through L (NO price < L); engine max for one never-cancelled order')
    P('  = 0.5 x thru + max(0, 0.5 x at - q_ahead)')
    P('  at_r / thru_r = the same prints, only while the $5,000 validation replay had an order resting at L')
    P('  %-18s %5s %5s %11s %11s %6s %7s %7s %7s %9s %6s %6s %8s' % ('game', 'L', 'liveq', 't0', 'pull', 'cov', 'qahead',
                                                                'at', 'thru', 'eng.max', 'at_r', 'thru_r', 'src'))
    rows5 = []
    for g in sorted(lg, key=lambda g: lg[g]['ts']):
        x = lg[g]
        t, L = x['tok'][2:-2], x['px']
        pl = pull_of(t)
        r = vrows.get(g)
        src = 'replay'
        if r:
            t0, qa = r['first'], r['q_ahead']
        else:
            lo = max(SEAT, pl - (S0.p.max_lead_h * 3600.0 - PULL_S)) if pl else SEAT
            st_ = [s for s in RAW if lo <= s['ts'] <= (pl or lo) and t in s['books']]
            if not st_:
                P('  %-18s %5.2f %5d  no recorded book in the quote window -> no ceiling' % (g, L, x['q']))
                continue
            s0 = st_[0]
            t0, src = s0['ts'], 'book'
            bk = s0['books'][t]
            yes, no = bk.get('yes') or [], bk.get('no') or []
            m = Market({'id': 'K:' + t, 'lv': {'yes': yes, 'no': no}, 'nb': no[0][0] if no else None,
                        'nbs': no[0][1] if no else 0.0})
            qa = Broker._queue_ahead(None, m, 'N', 'buy', L)
        wins = [(o['ts'], o['gone'] or 1e18) for o in VAL['orders'].values()
                if o['inst'] == x['tok'] and abs(o['limit'] - L) < 1e-6]
        at = thru = at_r = thru_r = 0.0
        for p in PR[t]:
            if not (t0 < p['ts'] <= pl) or p['side'] != 'yes':
                continue
            px = round(1.0 - p['yp'], 6)
            rest = any(a_ < p['ts'] <= b_ for a_, b_ in wins)
            if abs(px - L) < 1e-6:
                at += p['n']
                at_r += p['n'] if rest else 0.0
            elif px < L:
                thru += p['n']
                thru_r += p['n'] if rest else 0.0
        cv = coverage(t, t0, pl)
        em = 0.5 * thru + max(0.0, 0.5 * at - qa)
        rows5.append((g, x['q'], qa, at, thru, em, cv, at_r, thru_r))
        P('  %-18s %5.2f %5d %11s %11s %6s %7d %7d %7d %9.1f %6d %6d %8s' % (
            g, L, x['q'], iso(t0), iso(pl), '%d/%d' % cv, qa, at, thru, em, at_r, thru_r, src))
    if rows5:
        fc = [r for r in rows5 if r[6][1] and r[6][0] == r[6][1]]
        P('  games with a ceiling: %d (fully recorded window: %d)' % (len(rows5), len(fc)))
        for lab, rs in (('all', rows5), ('fully recorded', fc)):
            if not rs:
                continue
            em = sorted(r[5] for r in rs)
            P('  %s: engine max per game median %.1f, min %.1f, max %.1f; games with engine max >= 30 / 60 / 120 / 180: '
              '%d / %d / %d / %d of %d; at-price prints > q_ahead in %d; through-prints > 0 in %d' % (
                  lab, em[len(em) // 2], em[0], em[-1], sum(1 for v in em if v >= 30), sum(1 for v in em if v >= 60),
                  sum(1 for v in em if v >= 120), sum(1 for v in em if v >= 180), len(em),
                  sum(1 for r in rs if 0.5 * r[3] > r[2]), sum(1 for r in rs if r[4] > 0)))
        P('  totals: live filled %d; raw window at %.0f / thru %.0f; while replay resting at %.0f / thru %.0f; '
          'q_ahead median %.0f' % (sum(r[1] for r in rows5), sum(r[3] for r in rows5), sum(r[4] for r in rows5),
                                   sum(r[7] for r in rows5), sum(r[8] for r in rows5),
                                   sorted(r[2] for r in rows5)[len(rows5) // 2]))

    P('\n== Live resting orders now (data/accounts/P1-07.json; ts there = last print consumed, not the post time)')
    acct = json.load(open(DATA / 'accounts' / 'P1-07.json'))
    qs = sorted(o['q_ahead'] for o in acct['orders'])
    for o in acct['orders']:
        P('  %-36s qty %2d L %.2f q_ahead %9.1f' % (o['inst'][2:-2], o['qty'], o['limit'], o['q_ahead']))
    P('  live q_ahead: n %d, median %.0f, min %.0f, max %.0f; at/below 2 x qty: %d' % (
        len(qs), qs[len(qs) // 2], qs[0], qs[-1], sum(1 for o in acct['orders'] if o['q_ahead'] <= 2 * o['qty'])))
    rq = sorted(r['q_ahead'] for r in base_rows.values())
    P('  replay ($5,000 FAST, all segments) q_ahead at first post: n %d, median %.0f' % (len(rq), rq[len(rq) // 2]))
    P('\nwall time %.0f s' % (time.time() - t_start))
