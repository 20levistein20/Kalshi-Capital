# P1-05 (MentionNo, strategies/p1_tail/p1_mention_no.py) filter-funnel replay over every recorded frame. Read-only on data/.
# Usage (repo root):
#   python3 pods/P1/audits/p1_05_funnel.py [--dh <bare clone of the data branch>]
# --dh : bare repo holding data-branch history (git init --bare dh; git -C dh fetch --filter=blob:none
#        --shallow-since=2026-12-09 <origin> data:refs/heads/data). Gives the real P1-05 account at every ledger commit
#        (orders, pos, mem.frz, watch). With it, both methods run on the account as it stood at the last commit at or
#        before each frame; without it, on a fresh $2,500 account.
# Two independent methods per frame (bot built as the engine builds it: MentionNo(roster params) = {"max_res_days": 20}):
#   A. the real MentionNo.on_tick through engine.sdk.Context on engine.runner.build_view(snap). Its eligible set is the
#      argument of its own ctx.watch(...) call (= ranked want[:20]); its orders are ctx.orders.
#   B. a gate-by-gate counter mirroring on_tick's order: prefix -> strike/"N times" -> cut parse -> res (exp or close
#      within max_res_days) -> window [cut-6d, cut-lead_s) -> frozen subject -> quote (two-sided, y in [lo,hi]) -> edge
#      -> already resting -> sizing (qty >= min_qty, max_new). Every gate is also evaluated on its own ("fails").
import argparse, collections, copy, glob, gzip, json, math, os, subprocess, sys
from datetime import datetime, timezone

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, ROOT)
from engine.fees import fee as engine_fee                      # noqa: E402
from engine.model import new_account                           # noqa: E402
from engine.runner import build_view                           # noqa: E402
from engine.sdk import Context, History                        # noqa: E402
from engine.store import Store                                 # noqa: E402
from fund import risk as R                                     # noqa: E402
from fund.subjects import subject_key                          # noqa: E402
from strategies.p1_tail.p1_mention_no import MentionNo, call_cutoff, _TIMES   # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument('--dh')
args = ap.parse_args()

DAY = 86400.0
iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime('%m-%d %H:%M') if t is not None else '-'
isoy = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime('%Y-%m-%d %H:%M') if t is not None else '-'
cfg = Store(ROOT, os.path.join(ROOT, 'data')).config()
roster = json.load(open(os.path.join(ROOT, 'fund', 'roster.json')))
B = next(b for b in roster['bots'] if b['id'] == 'P1-05')
RP = B.get('params')
S = MentionNo(RP)
P = S.p
SEAT = float(B['seated'])
print('P1-05 roster params:', RP, '-> engine builds MentionNo(%r); seated %s UTC' % (RP, iso(SEAT)))
print('params:', dict(P))
print('maker fee at 100 lots on a mention leg (fee field ["k",1.0,0]) at 0.85: %.4f' % engine_fee(cfg, {'fee': ['k', 1.0, 0]}, 0.85, 100, True))

GATES = ['strike/times', 'no_cut', 'no_res', 'res', 'window', 'frozen', 'quote', 'edge', 'resting', 'size', 'max_new', 'ORDER']
POD_CAP, ROOM = 100000.0, 2500.0
LIMITS = {'market_loss': R.MAX_MARKET_LOSS_FRAC * POD_CAP,
          'subject_loss': min(R.MAX_SUBJECT_LOSS_FRAC * POD_CAP, R.SUBJECT_ROOM_FRAC * ROOM),
          'fund_subject_loss': R.FUND_SUBJECT_LOSS_FRAC * 1e6, 'room': ROOM, 'size_mult': 1.0, 'state': 'green',
          'blocked': False}

# ------------------------------------------------------------------------------------------- live account history
TL = []                      # [(commit ts, account dict)]
if args.dh:
    cl = [l.split() for l in subprocess.run(['git', '-C', args.dh, 'log', '--reverse', '--format=%H %ct', 'data'],
                                           capture_output=True, text=True).stdout.splitlines()]
    for h, ct in cl:
        ls = subprocess.run(['git', '-C', args.dh, 'ls-tree', h, 'accounts/P1-05.json'], capture_output=True, text=True).stdout
        if not ls.strip():
            continue
        a = json.loads(subprocess.run(['git', '-C', args.dh, 'cat-file', 'blob', ls.split()[2]], capture_output=True,
                                      text=True).stdout)
        TL.append((int(ct), a))


def account_at(now):
    """(account, equity, label): the live P1-05 account at the last ledger commit <= now, else a fresh $2,500 one."""
    prev = [x for x in TL if x[0] <= now]
    if prev:
        ct, a = prev[-1]
        a = copy.deepcopy(a)
        eq = a['cash'] + sum(p['q'] * p.get('mk', p['avg']) for p in a['pos'].values())
        return a, eq, 'live@' + iso(ct)
    a = new_account('P1-05', 'P1', 2500.0, now)
    return a, 2500.0, 'fresh'


class RecCtx(Context):
    """Context that records the argument of the bot's own ctx.watch(...) call (its ranked eligible list, top 20)."""
    def watch(self, *mids):
        self.watched = list(mids)
        super().watch(*mids)


def method_a(view, now, S, acct, eq):
    hist = History([(now, {m['id']: m for m in view['markets']})])
    ctx = RecCtx(now=now, tick=0, bot='P1-05', pod='P1', cfg=cfg, acct=acct, equity=eq, view=view, history=hist,
                 limits=LIMITS)
    ctx.watched = []
    S.on_tick(ctx)
    return ctx.watched, list(ctx.orders)


def counter(view, now, S, acct, eq):
    """Method B. Returns {market id: row}; row['kill'] = first gate in on_tick order, row['fails'] = every gate failed alone."""
    p = S.p
    mem = acct.get('mem') or {}
    frz = {k: v for k, v in (mem.get('frz') or {}).items() if v > now}
    out, want = {}, {}
    for m in sorted([m for m in view['markets'] if (m.series or '').startswith(tuple(p.prefixes))], key=lambda x: x.id):
        r = {'event': m.event, 'series': m.series, 'ya': m.ya, 'yb': m.yb, 'nb': m.nb, 'vol24': m.vol24, 'fails': set(),
             'kill': None, 'sub': None}
        out[m.id] = r
        if m.strike or _TIMES.search(m.title or ''):
            r['fails'].add('strike/times')
        cut = call_cutoff(m.event)
        res = m.exp or m.close
        r['cut'], r['res'] = cut, res
        if cut is None:
            r['fails'].add('no_cut')
        if res is None:
            r['fails'].add('no_res')
        elif res - now > p.max_res_days * DAY:
            r['fails'].add('res')
            r['res_sub'] = 'exp==close' if (m.exp is None or m.exp == m.close) else 'exp<close'
        if cut is not None:
            if not (cut - p.days_ahead * DAY <= now < cut - p.lead_s):
                r['fails'].add('window')
                r['win_sub'] = 'early' if now < cut - p.days_ahead * DAY else 'late'
        subj = subject_key(m)
        r['subj'] = subj
        if subj in frz:
            r['fails'].add('frozen')
        q = S.quote(m)
        if q is None:
            r['fails'].add('quote')
            if m.ya is None or m.yb is None:
                r['q_sub'] = 'one_sided'
            else:
                tick = m.tick or 0.01
                nb = m.nb if m.nb is not None else round(1.0 - m.ya, 4)
                L = round(nb + tick, 4) if m.ya - m.yb >= p.improve_spread * tick - 1e-9 else nb
                y = round(1.0 - L, 4)
                r['y'] = y
                r['q_sub'] = 'y<lo' if y < p.lo else 'y>hi'
        else:
            L, y = q
            fair = max(y * 0.5, y - p.over_pp)
            cost = L + engine_fee(cfg, m, L, 100, True) / 100.0
            edge = 1.0 - fair - cost - p.haircut
            r.update(L=L, y=y, fair=fair, cost=cost, edge=edge)
            if not edge >= p.min_edge:
                r['fails'].add('edge')
        for g in GATES[:8]:
            if g in r['fails']:
                r['kill'] = g
                r['sub'] = {'res': r.get('res_sub'), 'window': r.get('win_sub'), 'quote': r.get('q_sub')}.get(g)
                break
        else:
            want[m.token('N')] = (r['edge'], m, r['L'], r['cost'], subj)
    # resting/budget/sizing, exactly as on_tick (resting orders not in want, or at another limit, are cancelled)
    resting = {}
    for o in acct['orders']:
        if o['side'] != 'buy':
            continue
        w = want.get(o['inst'])
        if w is None or abs(w[2] - o['limit']) > 1e-6 or o['subj'] in frz:
            continue
        resting[o['inst']] = o
    spent_s, spent_m = {}, {}
    for tok, x in acct['pos'].items():
        c = x['q'] * x['avg'] + (x.get('fee') or 0.0)
        spent_s[x['subj']] = spent_s.get(x['subj'], 0.0) + c
        spent_m[tok[:-2]] = spent_m.get(tok[:-2], 0.0) + c
    for o in resting.values():
        c = o['qty'] * o['limit'] + (o.get('fee_est') or 0.0)
        spent_s[o['subj']] = spent_s.get(o['subj'], 0.0) + c
        spent_m[o['inst'][:-2]] = spent_m.get(o['inst'][:-2], 0.0) + c
    eq = max(0.0, eq)
    cap_m = min(LIMITS['market_loss'], p.mkt_frac * eq)
    cap_s = min(LIMITS['subject_loss'], p.subj_frac * eq)
    cash = acct['cash'] - sum(o['qty'] * o['limit'] for o in acct['orders'] if o['side'] == 'buy')
    order = sorted(want.items(), key=lambda kv: (-kv[1][0], kv[0]))
    n, orders = 0, []
    for tok, (edge, m, L, cost, subj) in order:
        r = out[m.id]
        if tok in resting:
            r['kill'] = 'resting'; continue
        if n >= p.max_new:
            r['kill'] = 'max_new'; continue
        room = min(cap_m - spent_m.get(m.id, 0.0), cap_s - spent_s.get(subj, 0.0))
        lim = {'budget': room / cost, 'vol24': p.vol_frac * (m.vol24 or 0.0), 'cash': cash / cost}
        qty = math.floor(min(lim.values()))
        r['qty'] = qty
        if qty < p.min_qty:
            r['kill'] = 'size'; r['sub'] = min(lim, key=lim.get); continue
        r['kill'] = 'ORDER'
        orders.append((tok, qty, L))
        spent_s[subj] = spent_s.get(subj, 0.0) + qty * cost
        spent_m[m.id] = spent_m.get(m.id, 0.0) + qty * cost
        n += 1
    return out, [t for t, _ in order], orders


# ------------------------------------------------------------------------------------------- frames
frames = []
for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'snaps', '*', '*.json.gz'))):
    d = json.load(gzip.open(f))
    frames.append((float(d['ts']), f.split('/')[-2], d))
frames.sort(key=lambda x: x[0])
print('\nframes: %d (%s .. %s), by dir %s; audit frames = 2026-12-10 + 2026-12-11 (2026-12-09 shown to explain the fills)'
      % (len(frames), iso(frames[0][0]), iso(frames[-1][0]), dict(collections.Counter(x[1] for x in frames))))
print('live account history: %d ledger commits with accounts/P1-05.json %s' % (
    len(TL), ('(%s .. %s)' % (iso(TL[0][0]), iso(TL[-1][0]))) if TL else '(none: --dh not given, fresh account)'))
print('limits passed to the bot (same for both methods): market_loss %.0f, subject_loss %.0f (pod capital %.0f, room %.0f)' % (
    LIMITS['market_loss'], LIMITS['subject_loss'], POD_CAP, ROOM))

hdr = ['frame', 'acct', 'legs', 'ev', 'strk', 'cut', 'res', 'win', 'frz', 'quote', 'edge', 'WANT', 'A_want', 'ORD', 'A_ord']
print('\nPer frame: mention legs surviving each gate in on_tick order (cumulative), WANT = eligible, ORD = orders;'
      ' A_* = the real on_tick')
print('%-11s %-13s ' % tuple(hdr[:2]) + ' '.join('%5s' % h for h in hdr[2:]) + '  first-kill counts')
per_frame, disagree = [], []
for now, day, d in frames:
    view = build_view(d, {})
    acct, eq, lab = account_at(now)
    rows, wantB, ordB = counter(view, now, S, copy.deepcopy(acct), eq)
    wA, oA = method_a(view, now, S, copy.deepcopy(acct), eq)
    oA_t = sorted((o['inst'], o['qty'], o['limit']) for o in oA)
    same = (wA == [t.rsplit(':', 1)[0] for t in wantB[:20]]) and oA_t == sorted(ordB)
    if not same:
        disagree.append((iso(now), wA, wantB[:20], oA_t, sorted(ordB)))
    kc = collections.Counter(r['kill'] for r in rows.values())
    left, surv = len(rows), []
    for g in GATES[:8]:
        left -= kc[g]
        surv.append(left)
    evs = len({r['event'] for r in rows.values()})
    row = [iso(now), lab[:13], len(rows), evs, surv[0], surv[1], surv[3], surv[4], surv[5], surv[6], surv[7], len(wantB),
           len(wA), len(ordB), len(oA)]
    print('%-11s %-13s ' % tuple(row[:2]) + ' '.join('%5s' % x for x in row[2:]) + '  ' +
          str({k: v for k, v in kc.items() if k not in ('ORDER',)}))
    per_frame.append((now, day, rows, wantB, ordB, acct))
print('\nMETHOD AGREEMENT (A eligible list == B ranked want[:20] AND A orders == B orders): %d of %d frames agree' % (
    len(frames) - len(disagree), len(frames)))
for x in disagree:
    print('  DISAGREE', x)

# ------------------------------------------------------------------------------------------- per event
audit = [x for x in per_frame if x[1] in ('2026-12-10', '2026-12-11')]
print('\n== AUDIT frames (12-10, 12-11): %d frames' % len(audit))
lf = collections.Counter((r['kill'], r['sub']) for _, _, rows, *_ in audit for r in rows.values())
print('leg-frames by first-kill gate (gate, sub): %s' % dict(sorted(lf.items(), key=lambda kv: -kv[1])))
EV = collections.defaultdict(list)
for now, day, rows, *_ in audit:
    for mid, r in rows.items():
        EV[r['event']].append((now, mid, r))
print('\nPer event (audit frames): legs (max per frame), frames present, leg-frames by first kill, res/exp, call cutoff, window')
evrows = []
for e, v in EV.items():
    cut = v[0][2]['cut']
    evrows.append((cut or 9e9, e, v))
for cut, e, v in sorted(evrows):
    nlegs = max(collections.Counter(now for now, _, _ in v).values())
    nfr = len({now for now, _, _ in v})
    k = collections.Counter('%s%s' % (r['kill'], '/' + r['sub'] if r['sub'] else '') for _, _, r in v)
    ress = sorted({r['res'] for _, _, r in v if r['res']})
    c = v[0][2]['cut']
    print('  %-34s legs %2d frames %2d res %s cut %s win [%s, %s) | %s' % (
        e[2:], nlegs, nfr, ','.join(isoy(x)[:10] for x in ress), iso(c) if c else '-',
        iso(c - P.days_ahead * DAY) if c else '-', iso(c - P.lead_s) if c else '-', dict(k)))

# ------------------------------------------------------------------------------------------- the Dec 16-18 events
now, day, rows, wantB, ordB, acct = per_frame[-1]
TARGET = ('GIS-26DEC16', 'NKE-26DEC17', 'KMX-26DEC17', 'ACN-26DEC17', 'BB-26DEC17', 'CCL-26DEC18')
print('\n== NEWEST FRAME %s: the Dec 16-18 events, leg by leg (y = YES price the bot would sell at = 1 - its NO limit)' % iso(now))
allc = collections.Counter(); ys = []
for t in TARGET:
    legs = sorted([(mid, r) for mid, r in rows.items() if r['event'].endswith(t)], key=lambda x: x[1]['ya'] or 9)
    if not legs:
        print('  %s: not in frame' % t); continue
    r0 = legs[0][1]
    res_open = r0['res'] - P.max_res_days * DAY
    print('  %s: %d legs | res %s (res-now %.2f d) -> res gate open from %s | window [%s, %s) | first kills %s' % (
        t, len(legs), isoy(r0['res']), (r0['res'] - now) / DAY, isoy(res_open), iso(r0['cut'] - P.days_ahead * DAY),
        iso(r0['cut'] - P.lead_s), dict(collections.Counter(r['kill'] for _, r in legs))))
    for mid, r in legs:
        fl = sorted(r['fails'])
        print('      %-40s yb %-5s ya %-5s y %-6s vol24 %7.1f fails %s' % (
            mid[2:], r['yb'], r['ya'], r.get('y'), r['vol24'] or 0.0, fl))
        b = 'one-sided' if r['ya'] is None or r['yb'] is None else '<4c' if r['ya'] < P.lo else '4-20c' if r['ya'] <= P.hi \
            else '21-30c' if r['ya'] <= 0.30 else '31-50c' if r['ya'] <= 0.50 else '51-80c' if r['ya'] <= 0.80 else '>80c'
        allc[b] += 1
        if r['ya'] is not None:
            ys.append(r['ya'])
print('  YES ask distribution over the %d Dec 16-18 legs: %s' % (sum(allc.values()), dict(allc)))
ys.sort()
if ys:
    print('  YES ask min %.2f, quartiles %.2f / %.2f / %.2f, max %.2f' % (ys[0], ys[len(ys) // 4], ys[len(ys) // 2], ys[3 * len(ys) // 4], ys[-1]))
inband_only_res = [mid for mid, r in rows.items() if r['event'].endswith(TARGET) and 'quote' not in r['fails']
                   and 'edge' not in r['fails']]
print('  Dec 16-18 legs that pass quote+edge (price is fine) at this frame: %d %s' % (len(inband_only_res), sorted(m[2:] for m in inband_only_res)))
for mid in sorted(inband_only_res):
    r = rows[mid]
    print('      %s fails %s y %.2f vol24 %.1f -> qty cap by vol24 %d' % (mid[2:], sorted(r['fails']), r['y'], r['vol24'] or 0,
                                                                     math.floor(P.vol_frac * (r['vol24'] or 0))))

# when did each Dec 16-18 leg pass quote at any audit frame?
print('\n  Dec 16-18 legs at ANY audit frame: leg-frames passing quote+edge (any res/window state):')
qq = collections.defaultdict(list)
for fnow, day, frows, *_ in audit:
    for mid, r in frows.items():
        if r['event'].endswith(TARGET) and 'quote' not in r['fails'] and 'edge' not in r['fails']:
            qq[mid].append((fnow, r['y'], sorted(r['fails'])))
for mid, v in sorted(qq.items()):
    print('    %s: %d frames %s..%s y %s fails %s' % (mid[2:], len(v), iso(v[0][0]), iso(v[-1][0]),
                                                   sorted({x[1] for x in v}), sorted({tuple(x[2]) for x in v})))
if not qq:
    print('    none')

# ------------------------------------------------------------------------------------------- relaxations (counterfactual)
print('\nOne-parameter relaxations (counterfactual only; newest frame and all audit frames, method B; distinct eligible legs):')
VAR = [('max_res_days', [21.0, 25.0, 30.0, 120.0]), ('hi', [0.25, 0.30, 0.40]), ('lo', [0.03, 0.02, 0.01]),
       ('days_ahead', [7.0, 8.0])]
views = [(fnow, build_view(d, {})) for fnow, day, d in frames if day in ('2026-12-10', '2026-12-11')]
base = set()
for fnow, view in views:
    a, eq, _ = account_at(fnow)
    _, w, _ = counter(view, fnow, S, a, eq)
    base |= set(w)
print('  baseline eligible legs over audit frames: %d %s' % (len(base), sorted(t[2:] for t in base)))
for k, vals in VAR:
    for v in vals:
        S2 = MentionNo(dict(RP or {}, **{k: v}))
        allw, neww, lastw = set(), set(), set()
        for fnow, view in views:
            a, eq, _ = account_at(fnow)
            _, w, _ = counter(view, fnow, S2, a, eq)
            allw |= set(w)
            if fnow == views[-1][0]:
                lastw = set(w)
        neww = allw - base
        evn = collections.Counter(t[2:].split('-')[0].replace('KXEARNINGSMENTION', '') + '-' + t.split('-')[1] for t in neww)
        print('  %s=%s: eligible legs over audit frames %d (+%d new: %s); at newest frame %d' % (
            k, v, len(allw), len(neww), dict(sorted(evn.items())), len(lastw)))
# combined: res gate removed AND band widened, newest frame only
for hi in (0.20, 0.25, 0.30):
    S2 = MentionNo(dict(RP or {}, max_res_days=120.0, hi=hi))
    a, eq, _ = account_at(views[-1][0])
    _, w, _ = counter(views[-1][1], views[-1][0], S2, a, eq)
    print('  max_res_days=120 & hi=%.2f at newest frame: %d eligible %s' % (hi, len(w), sorted(t[2:] for t in w)))

# ------------------------------------------------------------------------------------------- the fills
fills = []
for fp in sorted(glob.glob(os.path.join(ROOT, 'data', 'fills', '*.jsonl'))):
    for l in open(fp):
        if '"P1-05"' in l:
            x = json.loads(l)
            if x.get('bot') == 'P1-05':
                fills.append(x)
print('\nP1-05 rows in data/fills: %d' % len(fills))
for x in fills:
    print('  %s %s %s %s @ %s tag %s' % (iso(x['ts']), x['inst'][2:], x['side'], x['qty'], x['px'], x.get('tag')))
acct_now = json.load(open(os.path.join(ROOT, 'data', 'accounts', 'P1-05.json')))
print('account now: last_fill %s, n_fills %s, n_settled %s, pos %s, orders %d, status %s' % (
    iso(acct_now['last_fill']), acct_now['n_fills'], acct_now.get('n_settled'), sorted(t[2:] for t in acct_now['pos']),
    len(acct_now['orders']), acct_now.get('status')))
print('pos close/exp: %s' % sorted({isoy(p['close']) for p in acct_now['pos'].values()}))

# eligible history of the filled / referenced events (all frames incl. 12-09)
print('\nEligible (WANT) and ORDER leg-frames per event, all frames:')
we = collections.defaultdict(lambda: [0, 0, set()])
for fnow, day, rows, wantB, ordB, a in per_frame:
    for t in wantB:
        e = t.rsplit('-', 1)[0][2:]
        we[e][0] += 1; we[e][2].add(day)
    for t, q, L in ordB:
        we[t.rsplit('-', 1)[0][2:]][1] += 1
for e, (nw, no, days) in sorted(we.items()):
    print('  %s: want leg-frames %d, order leg-frames %d, days %s' % (e, nw, no, sorted(days)))
last_want = max((fnow for fnow, day, rows, wantB, *_ in per_frame if wantB), default=None)
print('last frame with any eligible leg: %s' % iso(last_want))

# ------------------------------------------------------------------------------------------- live ledger
if TL:
    on = [(ct, a) for ct, a in TL if a.get('orders')]
    print('\nLIVE LEDGER: %d commits with accounts/P1-05.json, %s .. %s; commits with >=1 resting order: %d' % (
        len(TL), iso(TL[0][0]), iso(TL[-1][0]), len(on)))
    byinst = collections.defaultdict(list)
    for ct, a in on:
        for o in a['orders']:
            byinst[o['inst']].append((ct, o['limit'], o['qty']))
    for inst, v in sorted(byinst.items(), key=lambda kv: kv[1][0][0]):
        print('  resting %s: %d commits %s..%s limits %s' % (inst[2:], len(v), iso(v[0][0]), iso(v[-1][0]),
                                                           sorted({x[1] for x in v})))
    if on:
        print('  last commit with a resting order: %s' % iso(on[-1][0]))
    frz_seen = sorted({(k, iso(v)) for ct, a in TL for k, v in ((a.get('mem') or {}).get('frz') or {}).items()})
    print('  subjects ever frozen (fade rule) in mem.frz: %s' % frz_seen)
    errs = sorted({(a.get('last_error') or '') for ct, a in TL if a.get('last_error')})
    print('  last_error values seen: %s; max errs %s; last_reject values: %s' % (
        errs, max(a.get('errs', 0) for ct, a in TL), sorted({str(a.get('last_reject'))[:80] for ct, a in TL if a.get('last_reject')})))
    # frame-level: replay ORDERs vs the live account at the first commit after the frame
    nm = collections.Counter()
    for fnow, day, rows, wantB, ordB, a in per_frame:
        nxt = next(((ct, x) for ct, x in TL if ct >= fnow), None)
        if nxt is None:
            continue
        live = {o['inst'] for o in nxt[1].get('orders') or []}
        rep = {t for t, _, _ in ordB} | {t for t in wantB if rows[t.rsplit(':', 1)[0]]['kill'] == 'resting'}
        for t in rep | live:
            nm['both' if t in rep and t in live else 'replay only' if t in rep else 'live only'] += 1
    print('  frame-level tokens (replay ORDER/resting vs live orders at the next commit): %s' % dict(nm))

# ------------------------------------------------------------------------------------------- idle rule
print('\nIdle rule (fund/referee.py daily_exits): quant retired when age >= %d d AND now - last_fill >= %d d AND no pos AND'
      ' no orders. broker.settle() sets last_fill = settle time.' % (R.QUANT_IDLE_DAYS, R.QUANT_IDLE_DAYS))
print('  now: last_fill %s (that row is a settlement), pos %d legs (COST, close %s) -> idle cannot fire while COST is held;'
      ' the COST settlement itself resets last_fill.' % (iso(acct_now['last_fill']), len(acct_now['pos']),
                                                         sorted({isoy(p['close']) for p in acct_now['pos'].values()})))

# ------------------------------------------------------------------------------------------- replay-only tokens, detail
if TL:
    print('\nReplay ORDER tokens with no live resting order at the next commit (detail):')
    for fnow, day, rows, wantB, ordB, a in per_frame:
        nxt = next(((ct, x) for ct, x in TL if ct >= fnow), None)
        if nxt is None:
            continue
        live = {o['inst'] for o in nxt[1].get('orders') or []}
        for t, q, L in ordB:
            if t in live:
                continue
            filled_between = [x for x in fills if x['inst'] == t and fnow - 1 <= x['ts'] <= nxt[0] + 1]
            pos_next = t in (nxt[1].get('pos') or {})
            rej = nxt[1].get('last_reject')
            print('  frame %s %s qty %d @ %.2f | next commit %s: filled in between %s, held at next commit %s, last_reject %s' % (
                iso(fnow), t[2:], q, L, iso(nxt[0]), [(iso(x['ts']), x['qty']) for x in filled_between], pos_next,
                (str(rej)[:70] if rej else None)))

# ------------------------------------------------------------------------------------------- projection (frozen prices)
print('\nPROJECTION (not data: newest-frame prices held fixed, clock moved forward; real on_tick, account as now):')
nf_now, nf_day, nf_d = frames[-1]
nf_view = build_view(nf_d, {})
for tproj in ('2026-12-11 15:05', '2026-12-12 15:05', '2026-12-15 15:05'):
    t = datetime.strptime(tproj, '%Y-%m-%d %H:%M').replace(tzinfo=timezone.utc).timestamp()
    a, eq, lab = account_at(nf_now)
    rows, w, o = counter(nf_view, t, S, copy.deepcopy(a), eq)
    wA, oA = method_a(nf_view, t, S, copy.deepcopy(a), eq)
    print('  now=%s (%s, eq %.0f): eligible %d %s | orders (on_tick) %s | size-killed %s' % (
        tproj, lab, eq, len(w), sorted(x[2:] for x in w), sorted((x['inst'][2:], x['qty'], x['limit']) for x in oA),
        sorted((m[2:], r.get('sub'), r.get('qty')) for m, r in rows.items() if r['kill'] == 'size')))
for k, v in (('max_res_days', 120.0),):
    S2 = MentionNo(dict(RP or {}, **{k: v}))
    a, eq, lab = account_at(nf_now)
    rows, w, o = counter(nf_view, nf_now, S2, copy.deepcopy(a), eq)
    wA, oA = method_a(nf_view, nf_now, S2, copy.deepcopy(a), eq)
    print('  counterfactual %s=%s at the newest frame itself: eligible %d, orders (on_tick) %s, size-killed %s' % (
        k, v, len(w), sorted((x['inst'][2:], x['qty'], x['limit']) for x in oA),
        sorted((m[2:], r.get('sub'), r.get('qty')) for m, r in rows.items() if r['kill'] == 'size')))
