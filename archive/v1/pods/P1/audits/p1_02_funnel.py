# P1-02 (DogMoneylineNo) filter-funnel replay over every recorded frame. Read-only on data/.
# Usage (repo root):
#   python3 pods/P1/audits/p1_02_funnel.py [--dh <bare clone of the data branch>] [--old <dir of older snaps>]...
# --dh : bare repo holding data-branch history (e.g. git init --bare dh; git -C dh fetch --filter=blob:none
#        --shallow-since=2026-12-08 <origin> data:refs/heads/data). Used for the real P1-02 account per ledger commit
#        (resting orders, watch, mem.frz, pos) - the only record of what the live bot actually quoted.
# --old : a directory of <HHMM>.json.gz snaps recovered from data-branch history (e.g. snaps/2026-12-02, pruned
#         from the working tree); named <...>/<YYYY-MM-DD>/. Frames before the seat are reported separately.
# Two independent methods per frame:
#   A. the real DogMoneylineNo.on_tick through engine.sdk.Context on engine.runner.build_view(snap) with a fresh
#      account (no memory, no positions, no resting); its candidates are read back from ctx._watch (= ranked[:20]).
#   B. a gate-by-gate counter that mirrors on_tick's filter order, using the bot's own start_of/game_code and the
#      engine fee (engine.fees.fee, the function ctx.fee calls) at min_qty, maker=True.
import argparse, collections, glob, gzip, json, math, os, subprocess, sys
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, ROOT)
from engine.fees import fee as engine_fee                      # noqa: E402
from engine.model import new_account                           # noqa: E402
from engine.runner import build_view                           # noqa: E402
from engine.sdk import Context, History                        # noqa: E402
from engine.store import Store                                 # noqa: E402
from fund import risk as R                                     # noqa: E402
from strategies.p1_tail.p1_dog_ml_no import DogMoneylineNo, game_code   # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--dh')
ap.add_argument('--old', action='append', default=[])
args = ap.parse_args()

iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime('%m-%d %H:%M')
cfg = Store(ROOT, os.path.join(ROOT, 'data')).config()
roster = json.load(open(os.path.join(ROOT, 'fund', 'roster.json')))
B = next(b for b in roster['bots'] if b['id'] == 'P1-02')
RP = B.get('params')
S = DogMoneylineNo(RP)
P = S.p
SEAT = float(B['seated'])
print('P1-02 roster params:', RP, '-> engine builds DogMoneylineNo(%r); seated %s UTC' % (RP, iso(SEAT)))
print('params:', dict(P))

GATES = ['legs>2', 'one_sided', 'sum', 'no_start', 'window', 'spread', 'band', 'edge', 'PASS']
SUB = {'window': ('early(lead>max)', 'late(lead<pull)'), 'band': ('below_lo', 'above_hi')}


def frame_files():
    fs = []
    for d in args.old:
        day = os.path.basename(os.path.normpath(d))
        fs += [(f, day) for f in sorted(glob.glob(os.path.join(d, '*.json.gz')))]
    fs += [(f, f.split('/')[-2]) for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'snaps', '*', '*.json.gz')))]
    return fs


def counter(markets, now, S):
    """Method B: per game, the first gate that kills it, in on_tick order, plus every gate evaluated on its own."""
    p = S.p
    games, nocode = {}, collections.Counter()
    for m in markets:
        if m.series in p.series and m.close:
            g = game_code(m)
            if g is None:
                nocode[m.series] += 1
                continue
            games.setdefault(g, []).append(m)
    out = {}
    for g in sorted(games):
        legs = sorted(games[g], key=lambda m: m.id)
        r = {'series': legs[0].series, 'n_legs': len(legs), 'kill': None, 'sub': None, 'fails': set()}
        out[g] = r
        if len(legs) > 2:
            r['kill'] = 'legs>2'; continue
        if any(m.ya is None or m.yb is None for m in legs):
            r['kill'] = 'one_sided'
            dog = min([m for m in legs if m.ya is not None] or legs, key=lambda m: (m.ya if m.ya is not None else 9, m.id))
            r['dog'], r['ya'] = dog.id, dog.ya
            continue
        if len(legs) == 2:
            s = legs[0].ya + legs[1].ya
            r['sum'] = s
            if not (p.sum_lo <= s <= p.sum_hi):
                r['fails'].add('sum')
        dog = min(legs, key=lambda m: (m.ya, m.id))
        r['dog'], r['ya'], r['yb'] = dog.id, dog.ya, dog.yb
        st = S.start_of(dog)
        if st is None:
            r['fails'].add('no_start')
        else:
            lead = st - now
            r['lead_h'] = lead / 3600.0
            if not (p.pull_min * 60.0 <= lead <= p.max_lead_h * 3600.0):
                r['fails'].add('window'); r['wsub'] = SUB['window'][0] if lead > p.max_lead_h * 3600.0 else SUB['window'][1]
        if dog.ya - dog.yb > p.max_spread:
            r['fails'].add('spread')
        y = dog.ya
        if not (p.lo <= y <= p.hi):
            r['fails'].add('band'); r['bsub'] = SUB['band'][0] if y < p.lo else SUB['band'][1]
        L = round(1.0 - y, 4)
        fair = y * (1.0 - p.flb_m)
        fee_pc = engine_fee(cfg, dog, L, p.min_qty, maker=True) / p.min_qty
        edge = (1.0 - fair) - L - fee_pc - p.haircut
        r['edge'] = edge
        if not (edge >= p.min_edge):
            r['fails'].add('edge')
        for gname in ('sum', 'no_start', 'window', 'spread', 'band', 'edge'):
            if gname in r['fails']:
                r['kill'] = gname
                r['sub'] = r.get('wsub') if gname == 'window' else r.get('bsub') if gname == 'band' else None
                break
        else:
            r['kill'] = 'PASS'
    return out, nocode


def method_a(view, now, S):
    """Method A: the real on_tick through engine.sdk.Context, fresh account. Returns (candidate market ids, orders)."""
    acct = new_account('P1-02', 'P1', 5000.0, now)
    cap = 100000.0
    limits = {'market_loss': R.MAX_MARKET_LOSS_FRAC * cap,
              'subject_loss': min(R.MAX_SUBJECT_LOSS_FRAC * cap, R.SUBJECT_ROOM_FRAC * 2500.0),
              'fund_subject_loss': R.FUND_SUBJECT_LOSS_FRAC * 1e6, 'room': 2500.0, 'size_mult': 1.0,
              'state': 'green', 'blocked': False}
    hist = History([(now, {m['id']: m for m in view['markets']})])
    ctx = Context(now=now, tick=0, bot='P1-02', pod='P1', cfg=cfg, acct=acct, equity=5000.0, view=view,
                  history=hist, limits=limits)
    S.on_tick(ctx)
    return list(ctx._watch), list(ctx.orders)


# ------------------------------------------------------------------------------------------- per-frame funnel
frames = []
for f, day in frame_files():
    d = json.load(gzip.open(f))
    frames.append((float(d['ts']), day, f, d))
frames.sort(key=lambda x: x[0])
print('\nframes: %d (%s .. %s); seated frames (ts >= seat): %d; older/pre-seat: %d' % (
    len(frames), iso(frames[0][0]), iso(frames[-1][0]), sum(t >= SEAT for t, *_ in frames), sum(t < SEAT for t, *_ in frames)))
print('frame dirs:', dict(collections.Counter(day for _, day, _, _ in frames)))

per_frame = []        # (now, seated, games dict, candsA set(games), ordersA)
disagree = []
trunc20 = 0
hdr = ('frame', 'NBAev', 'NFLev', '1-2leg+2q', 'sumOK', 'start', 'inWin', 'spread', 'band', 'edge', 'CAND', 'A', 'A_ord', 'first-kill counts')
print('\nPer frame (counts are games; NBA+NFL; columns are cumulative survivors in on_tick order; A = real on_tick candidates)')
print(' '.join('%-11s' % h if i == 0 else '%-6s' % h for i, h in enumerate(hdr[:-1])), hdr[-1])
for now, day, f, d in frames:
    view = build_view(d, {})
    games, nocode = counter(view['markets'], now, S)
    candA, ordA = method_a(view, now, S)
    if len(candA) >= 20:
        trunc20 += 1
    gA = {game_code(view['by_id'][mid]) for mid in candA}
    gB = {g for g, r in games.items() if r['kill'] == 'PASS'}
    if gA != gB:
        disagree.append((iso(now), sorted(gA - gB), sorted(gB - gA)))
    kc = collections.Counter(r['kill'] for r in games.values())
    ev = collections.Counter(r['series'] for r in games.values())
    surv, left = [], len(games)
    for gname in GATES[:-1]:
        left -= kc[gname]
        surv.append(left)
    # surv[i] = games surviving gate i; columns: after legs+one_sided, sum, start, window, spread, band, edge
    row = ['%s%s' % (iso(now), '' if now >= SEAT else '*'), ev['KXNBAGAME'], ev['KXNFLGAME'], surv[1], surv[2], surv[3],
           surv[4], surv[5], surv[6], surv[7], len(gB), len(gA), len(ordA)]
    print(' '.join('%-11s' % x if i == 0 else '%-6s' % x for i, x in enumerate(row)),
          {k: v for k, v in kc.items() if k != 'PASS'}, ('nocode %s' % dict(nocode)) if nocode else '')
    per_frame.append((now, now >= SEAT, games, gA, ordA))
print('(* = frame before P1-02 was seated)')
print('\nMETHOD AGREEMENT: frames where on_tick candidate games != counter PASS games: %d of %d; frames with >=20 '
      'candidates (watch truncation): %d' % (len(disagree), len(frames), trunc20))
for x in disagree:
    print('  ', x)
nA_orders_vs_cands = [(iso(now), len(gA), len(o)) for now, s, g, gA, o in per_frame if len(gA) != len(o)]
print('frames where on_tick placed fewer orders than candidates (size/fee-at-q checks): %d %s' % (
    len(nA_orders_vs_cands), nA_orders_vs_cands[:10]))

# ------------------------------------------------------------------------------------------- aggregate
def agg(rows, label):
    gm = collections.defaultdict(list)
    for now, seated, games, gA, o in rows:
        for g, r in games.items():
            gm[g].append((now, r))
    print('\n== %s: %d frames, %d distinct game events (%s)' % (
        label, len(rows), len(gm), dict(collections.Counter(v[0][1]['series'] for v in gm.values()))))
    gf = collections.Counter(r['kill'] for v in gm.values() for _, r in v)
    print('game-frames by first-kill gate:', {g: gf[g] for g in GATES})
    best = {}
    for g, v in gm.items():
        best[g] = max(GATES.index(r['kill']) for _, r in v)
    for ser in ('KXNBAGAME', 'KXNFLGAME'):
        c = collections.Counter(GATES[b] for g, b in best.items() if gm[g][0][1]['series'] == ser)
        print('  %s distinct games by furthest gate reached (killed there at its best frame; PASS = candidate at >=1 frame): %s'
              % (ser, {g: c[g] for g in GATES}))
    return gm


seated_rows = [x for x in per_frame if x[1]]
pre_rows = [x for x in per_frame if not x[1]]
if pre_rows:
    gpre = agg(pre_rows, 'PRE-SEAT frames (older snaps, informational)')
    pn = collections.defaultdict(lambda: [set(), set(), set()])
    for g, v in gpre.items():
        x = pn[(v[0][1]['series'], g[:7])]; x[0].add(g)
        if any(r['kill'] not in ('legs>2', 'one_sided', 'sum', 'no_start') and 'window' not in r['fails'] for _, r in v):
            x[1].add(g)
        if any(r['kill'] == 'PASS' for _, r in v):
            x[2].add(g)
    print('  pre-seat per night (present / in window at >=1 frame / candidates):',
          {'%s %s' % k: (len(a), len(b), len(c)) for k, (a, b, c) in sorted(pn.items()) if b})
    for g, v in sorted(gpre.items()):
        pv = [r for _, r in v if r['kill'] == 'PASS']
        if pv:
            print('  pre-seat candidate %s %s dog %s YES ask %.2f-%.2f, %d of %d frames' % (
                v[0][1]['series'], g, pv[0]['dog'][2:], min(r['ya'] for r in pv), max(r['ya'] for r in pv), len(pv), len(v)))
gm = agg(seated_rows, 'SEATED frames (P1-02 live)')

# sub-splits of the window and band gates (game-frames, seated, first kill)
ws = collections.Counter((r['series'], r.get('sub')) for v in gm.values() for _, r in v if r['kill'] in ('window', 'band'))
print('window/band first-kill sub-split (game-frames):', dict(ws))

# single-gate-fail analysis: game-frames that pass legs/quotes and fail exactly one of the later gates
one = collections.Counter(); one_g = collections.defaultdict(set)
inband_fail = collections.Counter(); inband_fail_g = collections.defaultdict(set)
for g, v in gm.items():
    for now, r in v:
        if r['kill'] in ('legs>2', 'one_sided'):
            continue
        fl = r['fails']
        if len(fl) == 1:
            k = next(iter(fl)); one[k] += 1; one_g[k].add(g)
        if 'band' not in fl and fl:
            for k in fl:
                inband_fail[k] += 1; inband_fail_g[k].add(g)
cand_games = {g for g, v in gm.items() if any(r['kill'] == 'PASS' for _, r in v)}
print('\nGame-frames failing EXACTLY ONE gate (all other gates pass), seated: %s' % dict(one))
print('  distinct games, never a candidate, that failed exactly one gate at some frame: %s' % {
    k: len(s - cand_games) for k, s in one_g.items()})
print('Dog YES ask in [lo,hi] but some gate fails (seated game-frames, a frame can fail several): %s' % dict(inband_fail))
print('  distinct never-candidate games per failing gate (dog in band): %s' % {
    k: len(s - cand_games) for k, s in inband_fail_g.items()})

# in-window, in-band, edge failures: the ask levels
ie = collections.Counter(round(r['ya'], 2) for v in gm.values() for _, r in v
                         if r['kill'] not in ('legs>2', 'one_sided') and r['fails'] == {'edge'})
print('edge-only failures by dog YES ask (game-frames):', dict(sorted(ie.items())))
print('edge at min_qty by YES ask (engine fee, maker, qty %d): %s' % (P.min_qty, {
    y / 100: round(y / 100 - y / 100 * (1 - P.flb_m) - engine_fee(cfg, {'fee': ['k', 1.0, 1]}, round(1 - y / 100, 4), P.min_qty, True)
                   / P.min_qty - P.haircut, 5) for y in range(5, 27)}))

# distinct in-window games: dog ask distribution (each game's in-window frames)
print('\nIn-window (all gates before window pass, lead in window) game-frames by dog YES ask bucket:')
bk = collections.Counter(); bkg = collections.defaultdict(set)
for g, v in gm.items():
    for now, r in v:
        if r['kill'] in ('legs>2', 'one_sided', 'sum', 'no_start') or 'window' in r['fails']:
            continue
        y = r['ya']; b = '<6c' if y < P.lo else '6-9c' if y < 0.10 else '10-15c' if y <= 0.15 else '16-25c' if y <= P.hi else '26-35c' if y <= 0.35 else '>35c'
        bk[(r['series'], b)] += 1; bkg[(r['series'], b)].add(g)
print('  game-frames', dict(sorted(bk.items())))
print('  distinct games (a game can sit in several buckets over time)', {k: len(s) for k, s in sorted(bkg.items())})
iw = collections.Counter(); iwg = collections.defaultdict(set)
for g, v in gm.items():
    for now, r in v:
        if r['kill'] in ('legs>2', 'one_sided', 'sum', 'no_start') or 'window' in r['fails']:
            continue
        k = r['kill'] + ('/' + r['sub'] if r.get('sub') else '')
        iw[(r['series'], k)] += 1; iwg[(r['series'], k)].add(g)
print('In-window game-frames by first-kill gate after the window:', dict(sorted(iw.items())))
print('  distinct games:', {k: sorted(s) for k, s in sorted(iwg.items())})

# ------------------------------------------------------------------------------------------- per night
print('\nPer night (game date in ticker), seated frames:')
nights = collections.defaultdict(lambda: collections.defaultdict(set))
for g, v in gm.items():
    ser = v[0][1]['series']; night = g[:7]
    nights[(ser, night)]['present'].add(g)
    for now, r in v:
        if r['kill'] not in ('legs>2', 'one_sided', 'sum', 'no_start') and 'window' not in r['fails']:
            nights[(ser, night)]['in_window'].add(g)
        if r['kill'] == 'PASS':
            nights[(ser, night)]['cand'].add(g)
t0, t1 = seated_rows[0][0], seated_rows[-1][0]
FULL = set()          # games whose whole baseline quoting window [start-26h, start-pull] lies inside the seated frames
for (ser, night), s in sorted(nights.items(), key=lambda kv: (kv[0][0], datetime.strptime(kv[0][1], '%y%b%d'))):
    # window coverage: for each game, share of its quoting window [start-26h, start-pull] inside [first, last seated frame]
    cov = []
    for g in s['present']:
        st = None
        for now, r in gm[g]:
            if r.get('lead_h') is not None:
                st = now + r['lead_h'] * 3600.0
        if st is None:
            continue
        w0, w1 = st - P.max_lead_h * 3600.0, st - P.pull_min * 60.0
        cov.append(max(0.0, min(w1, t1) - max(w0, t0)) / (w1 - w0))
        if cov[-1] >= 0.999:
            FULL.add(g)
    full = sum(c >= 0.999 for c in cov)
    print('  %s %s: games present %d, in window at >=1 frame %d, candidates %d %s | window coverage by frames: full %d, '
          'partial %d, none %d' % (ser, night, len(s['present']), len(s['in_window']), len(s['cand']), sorted(s['cand']),
                                   full, sum(0 < c < 0.999 for c in cov), sum(c == 0 for c in cov)))

fn = collections.Counter(g[:7] for g in FULL)
print('Fully observed game windows: %d games on nights %s; candidates among them: %d %s' % (
    len(FULL), dict(fn), len(FULL & {g for v in nights.values() for g in v['cand']}),
    sorted(FULL & {g for v in nights.values() for g in v['cand']})))

# ------------------------------------------------------------------------------------------- candidate list + fills
fills = []
for fp in sorted(glob.glob(os.path.join(ROOT, 'data', 'fills', '*.jsonl'))):
    for l in open(fp):
        if '"P1-02"' in l:
            x = json.loads(l)
            if x.get('bot') == 'P1-02':
                fills.append(x)
acct_now = json.load(open(os.path.join(ROOT, 'data', 'accounts', 'P1-02.json')))
print('\nP1-02 fills in data/fills: %d' % len(fills))
for x in fills:
    print('  %s %s %s %d @ %.2f fee %.2f fair %.3f edge %.3f' % (iso(x['ts']), x['inst'], x['side'], x['qty'], x['px'], x['fee'],
                                                               x['fair'], x['edge']))
print('account now: n_fills %s, pos %s, orders %d, mem %s, watch %s' % (
    acct_now['n_fills'], sorted(acct_now['pos']), len(acct_now['orders']), acct_now['mem'], acct_now['watch']))
filled = {x['inst'][:-2] for x in fills}

print('\nDistinct candidate games (seated frames, method B; method A identical unless listed above):')
for g in sorted(cand_games):
    v = [(now, r) for now, r in gm[g] if r['kill'] == 'PASS']
    dogs = sorted({r['dog'] for _, r in v})
    ys = [r['ya'] for _, r in v]; es = [r['edge'] for _, r in v]; ls_ = [r['lead_h'] for _, r in v]
    print('  %s dog %s | YES ask %.2f-%.2f | edge %.4f-%.4f | %d frames %s..%s | lead %.1f-%.1f h | filled: %s' % (
        g, ','.join(d[2:] for d in dogs), min(ys), max(ys), min(es), max(es), len(v), iso(v[0][0]), iso(v[-1][0]),
        min(ls_), max(ls_), 'YES' if any(d in filled for d in dogs) else 'no'))
for x in fills:
    g = x['inst'].split('-')[1]
    if g not in cand_games:
        print('  FILLED but never a candidate at a recorded frame:', x['inst'])

# ------------------------------------------------------------------------------------------- one-parameter relaxations
print('\nOne-parameter relaxations (all other params as roster/class; seated frames; distinct candidate games, method B,'
      ' with method A count in brackets; "+new" = games never a candidate at baseline):')
base_n = len(cand_games)
print('  baseline: %d games %s' % (base_n, sorted(cand_games)))
VAR = [('lo', [0.05, 0.04, 0.03]), ('hi', [0.30, 0.35, 0.40]), ('min_edge', [0.003, 0.002, 0.001, 0.0]),
       ('max_spread', [0.04, 0.05, 0.10]), ('max_lead_h', [30.0, 36.0, 48.0]), ('pull_min', [30.0, 15.0, 0.0]),
       ('sum_lo', [0.95, 0.90]), ('sum_hi', [1.12, 1.20]), ('haircut', [0.002, 0.0]), ('flb_m', [0.15, 0.20]),
       ('min_qty', [50, 100])]
views = [(now, build_view(d, {})) for now, day, f, d in frames if now >= SEAT]
for k, vals in VAR:
    out = []
    for v in vals:
        S2 = DogMoneylineNo(dict(RP or {}, **{k: v}))
        cb, ca = set(), set()
        for now, view in views:
            games, _ = counter(view['markets'], now, S2)
            cb |= {g for g, r in games.items() if r['kill'] == 'PASS'}
            candA, _ = method_a(view, now, S2)
            ca |= {game_code(view['by_id'][mid]) for mid in candA}
        new = cb - cand_games
        lab = sorted('%s:%s%s' % ('NFL' if gm[g][0][1]['series'] == 'KXNFLGAME' else 'NBA', g, '' if g in FULL else '(partial)')
                     for g in new)
        out.append('%s=%s: %d [%d] +new %d (full-window %d) %s' % (k, v, len(cb), len(ca), len(new), len(new & FULL), lab))
    print('  ' + '\n    '.join(out))
print('  (full-window = the game\'s whole baseline 26h..45min window was observed; "(partial)" gains are partly edge-of-sample)')

# ------------------------------------------------------------------------------------------- NFL
print('\nNFL (KXNFLGAME):')
nfl = {g: v for g, v in gm.items() if v[0][1]['series'] == 'KXNFLGAME'}
print('  distinct NFL game events in seated frames: %d; frames with >=1 NFL event: %d of %d' % (
    len(nfl), sum(any(r['series'] == 'KXNFLGAME' for r in games.values()) for _, s, games, _, _ in seated_rows), len(seated_rows)))
leads = sorted((min(r['lead_h'] for _, r in v if r.get('lead_h') is not None), g) for g, v in nfl.items()
               if any(r.get('lead_h') is not None for _, r in v))
print('  min lead (h) reached per NFL game over all seated frames (start_of, NFL glen %.1f h): %s' % (
    P.series['KXNFLGAME'], [(g, round(l, 1)) for l, g in leads[:12]]))
inw = [g for g, v in nfl.items() if any('window' not in r['fails'] and r['kill'] not in ('legs>2', 'one_sided', 'no_start')
                                        for _, r in v)]
print('  NFL games in the lead window at >=1 seated frame: %d %s' % (len(inw), inw))
print('  NFL first-kill (game-frames): %s' % dict(collections.Counter(r['kill'] for v in nfl.values() for _, r in v)))

# ------------------------------------------------------------------------------------------- live ledger orders
if args.dh:
    DH = args.dh
    cl = [l.split() for l in subprocess.run(['git', '-C', DH, 'log', '--reverse', '--format=%H %ct', 'data'],
                                           capture_output=True, text=True).stdout.splitlines()]
    tl = []
    for h, ct in cl:
        ls = subprocess.run(['git', '-C', DH, 'ls-tree', h, 'accounts/P1-02.json'], capture_output=True, text=True).stdout
        if not ls.strip():
            continue
        a = json.loads(subprocess.run(['git', '-C', DH, 'cat-file', 'blob', ls.split()[2]], capture_output=True,
                                      text=True).stdout)
        tl.append((int(ct), a))
    print('\nLIVE LEDGER (data-branch history): %d commits with accounts/P1-02.json, %s .. %s' % (
        len(tl), iso(tl[0][0]), iso(tl[-1][0])))
    on = [(ct, a) for ct, a in tl if a.get('orders')]
    print('  commits with >=1 resting P1-02 order: %d of %d (%.1f%%)' % (len(on), len(tl), 100.0 * len(on) / len(tl)))
    byinst = collections.defaultdict(list)
    for ct, a in on:
        for o in a['orders']:
            byinst[o['inst']].append((ct, o['limit'], o['qty']))
    live_games = set()
    for inst, v in sorted(byinst.items(), key=lambda kv: kv[1][0][0]):
        live_games.add(inst.split('-')[1])
        print('  resting %s: %d commits %s..%s limits %s qty %s' % (inst, len(v), iso(v[0][0]), iso(v[-1][0]),
                                                                    sorted({x[1] for x in v}), sorted({x[2] for x in v})))
    wfirst = {}
    for ct, a in tl:
        for w in a.get('watch') or []:
            wfirst.setdefault(w, ct)
    print('  first appearance in watch (watch = ranked candidates, cumulative):', {k[2:]: iso(v) for k, v in wfirst.items()})
    print('  replay candidate games: %d; with a live resting order at some commit: %d; never quoted live: %s' % (
        len(cand_games), len(cand_games & live_games), sorted(cand_games - live_games)))
    print('  live-quoted games never a candidate at a recorded frame: %s' % sorted(live_games - cand_games))
    for g in sorted(live_games - cand_games):
        ts_o = [ct for inst, v in byinst.items() if inst.split('-')[1] == g for ct, _, _ in v]
        print('    %s: live order at %s; recorded frames within 90 min:' % (g, [iso(t) for t in ts_o]))
        for now, r in gm.get(g, []):
            if any(abs(now - t) <= 5400 for t in ts_o):
                print('      %s kill %-8s %s dog %s ya %s yb %s lead %.1f h' % (iso(now), r['kill'], r.get('sub') or '',
                                                                          r.get('dog', '?')[2:], r.get('ya'), r.get('yb'),
                                                                          r.get('lead_h') or float('nan')))
    # frame-level comparison: replay candidates vs the account at the first commit after the frame
    print('  frame-level: replay candidate games vs P1-02 resting orders at the first ledger commit after the frame:')
    nm = collections.Counter()
    for now, s, games, gA, o in seated_rows:
        nxt = next(((ct, a) for ct, a in tl if ct >= now), None)
        if nxt is None:
            continue
        ct, a = nxt
        rest = {x['inst'].split('-')[1] for x in a.get('orders') or []}
        held = {t.split('-')[1] for t in a.get('pos') or {}}
        frz = set((a.get('mem') or {}).get('frz') or [])
        cb = {g for g, r in games.items() if r['kill'] == 'PASS'}
        for g in cb | rest:
            if g in cb and g in rest:
                nm['cand & resting'] += 1
            elif g in cb:
                why = 'held' if g in held else 'frozen' if g in frz else 'unexplained'
                nm['cand, not resting (%s)' % why] += 1
                if why == 'unexplained':
                    print('    %s cand %s not resting at commit %s (orders %s)' % (iso(now), g, iso(ct),
                                                                              [x['inst'] for x in a.get('orders') or []]))
            else:
                nm['resting, not cand'] += 1
                print('    %s resting %s but not a replay candidate (%s)' % (iso(now), g, games.get(g, {}).get('kill')))
    print('  frame-level tally:', dict(nm))
    days = (tl[-1][0] - SEAT) / 86400.0
    print('  live span since seat: %.2f days' % days)
    n_f = len(fills)
    lo95 = {0: 0.0, 1: 0.0253, 2: 0.2422, 3: 0.6187}.get(n_f); hi95 = {0: 3.689, 1: 5.572, 2: 7.225, 3: 8.767}.get(n_f)
    if lo95 is not None:
        print('  fill pace: %d filled games in %.2f days -> %.1f per 21 days; exact Poisson 95%% CI %.1f..%.1f per 21 days'
              % (n_f, days, n_f / days * 21, lo95 / days * 21, hi95 / days * 21))
