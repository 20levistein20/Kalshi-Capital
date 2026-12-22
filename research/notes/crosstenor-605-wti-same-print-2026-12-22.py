"""CROSSTENOR-605: one ICE print, two Kalshi closes.  KXWTIW (weekly buckets) and KXWTIDIRY close AT the ICE 14:30 ET settle
(19:30Z); the KXWTI daily (thresholds) has closed 4 h later (23:30Z) since the 12-18 event.  This script measures, on the recorded
ledger only, (S0) which same-settle-instant pairs exist at all, (S1) what the daily ladder quotes in the 4 h after the print,
(S2) what the trade tape paid for the decided side as a function of the delay after the print, (S3) which of those rungs a weekly
$1 bucket result would have decided, (S4) how soon after close the ledger sees a result.

Run:  python3 -I research/notes/crosstenor-605-wti-same-print-2026-12-22.py        (read-only; no network; deterministic)
Reads only data/snaps/*/*.json.gz, data/episodes/*/steps.jsonl.gz, data/meta/settled.json.  Nothing under data/ is touched.

PRE-REGISTERED RULES (fixed before any outcome was joined; the outcome file is used for SCORING only):
 * the information set of the trader being priced is "the ICE print is public at 19:30Z" (or "the weekly bucket result is public");
   labels 'decided' come from data/meta/settled.json + monotonicity, which a print-aware trader knows at the print.
   Look-ahead disclosure: this is a what-a-print-aware-trader-would-have-earned measurement, not a model forecast.
 * fee per order = ceil(0.07*C*p*(1-p)) rounded up to the cent, shown per contract at C = 100 (a 100-lot order).
 * a tape print where the taker bought the decided side at price q is a fill that was available at q; it is the executable-price
   proxy (no queue model).  Size is the print size.  Depth books come from the episode steps.
 * one settle = one independent observation.  Everything below is ONE settle (2026-12-21) unless it says otherwise.
"""
import gzip, glob, json, math, os, re, datetime, collections

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
UTC = datetime.timezone.utc


def T(ts):
    return datetime.datetime.fromtimestamp(ts, UTC)


def hm(ts):
    return T(ts).strftime('%m-%d %H:%M:%S')


def fee_ct(p, c=100):
    raw = 0.07 * c * p * (1 - p)
    return (math.ceil(raw * 100 - 1e-9) / 100.0) / c if raw > 0 else 0.0


# FREEZE: the ledger keeps growing; frames and episode steps after this instant are ignored so the committed .out.txt is reproducible.
# To extend the study to later settles, raise FREEZE (and re-run); nothing else needs to change.
FREEZE = datetime.datetime(2026, 12, 22, 6, 30, tzinfo=UTC).timestamp()
FILES = sorted(glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz')))
frames = []
for f in FILES:
    d = json.load(gzip.open(f))
    if d['ts'] > FREEZE:
        continue
    frames.append({'ts': d['ts'], 'mk': {m['id']: m for m in d['markets']}, 'perps': d['perps']})
print(f'frames: {len(frames)}  first {hm(frames[0]["ts"])}Z  last {hm(frames[-1]["ts"])}Z')
SETTLED = json.load(open(os.path.join(R, 'data', 'meta', 'settled.json')))
print(f'settled.json entries: {len(SETTLED)}')

# ------------------------------------------------------------------------------------------------ S0
print('\n## S0. Same-settle-instant pairs in the ledger')
COM = re.compile(r'^KX(GOLD|SILVER|WTI|BRENT|NATGAS|COPPER)(D|W|MON|DIRY)?$')
ev = {}
for x in frames:
    for m in x['mk'].values():
        mm = COM.match(m['series'])
        if mm:
            e = ev.setdefault((m['series'], m['event']), {'close': m['close'], 'n': 0, 'first': x['ts'], 'last': x['ts']})
            e['n'] += 1
            e['last'] = x['ts']


def settle_instant(series, event, close):
    """Pyth ladders and KXWTIW/KXWTIDIRY settle at close; the KXWTI daily (ticker hour code 18) closes 4 h after the
    14:30 ET settle (LADDERFAIR-104; the 4 h is read from `close`, not from a rule text)."""
    if series == 'KXWTI' and event.endswith('18'):
        return close - 4 * 3600
    return close


grp = collections.defaultdict(list)
for (s, e), v in sorted(ev.items(), key=lambda kv: kv[1]['close']):
    u = COM.match(s).group(1)
    grp[(u, settle_instant(s, e, v['close']))].append((s, e, v))
print('(underlying, settle instant UTC) groups with >= 2 series in the ledger:')
n_dw = 0
for (u, st), lst in sorted(grp.items(), key=lambda kv: (kv[0][0], kv[0][1])):
    ser = sorted({s for s, _, _ in lst})
    if len(ser) >= 2:
        print(f'  {u:7s} {hm(st)}Z  {ser}')
        if any(s.endswith('D') or s == 'KXWTI' for s in ser) and any(s.endswith('W') for s in ser):
            n_dw += 1
print(f'  -> daily-vs-weekly same-settle groups present in the ledger: {n_dw}')
print('events by series (close UTC, settle instant UTC, frames in which the event is recorded):')
for (s, e), v in sorted(ev.items(), key=lambda kv: (kv[0][0], kv[1]['close'])):
    if s in ('KXWTI', 'KXWTIW', 'KXWTIDIRY', 'KXBRENTD', 'KXBRENTW', 'KXGOLDD', 'KXGOLDW', 'KXNATGASD', 'KXNATGASW'):
        print(f'  {s:10s} {e:28s} close {hm(v["close"])}Z settle {hm(settle_instant(s, e, v["close"]))}Z frames {v["n"]} first {hm(v["first"])} last {hm(v["last"])}')


# ------------------------------------------------------------------------------------------------ outcomes
def outcome_map(prefix):
    known = {}
    for k, v in SETTLED.items():
        if k.startswith(prefix):
            known[float(k[len(prefix):])] = int(round(v[0]))
    yes = [k for k, r in known.items() if r == 1]
    no = [k for k, r in known.items() if r == 0]
    lo = max(yes) if yes else None
    hi = min(no) if no else None
    assert lo is None or hi is None or lo < hi, 'inconsistent settled results'
    return known, lo, hi


def label(k, lo, hi):
    if lo is not None and k <= lo:
        return 1
    if hi is not None and k >= hi:
        return 0
    return None


def run_event(EV, PRINT):
    EVT = EV[2:]
    # ------------------------------------------------------------------------------------------------ S1 post-print frames
    known, LO, HI = outcome_map(EV + '-T')
    if LO is None or HI is None:
        print('  no bracket yet (needs one YES and one NO rung in settled.json): skipped')
        return
    NEAR = [round(LO - 0.5, 2), LO, HI]
    print(f'\n## S1. KXWTI 12-21 daily ladder, frames around and after the 19:30Z print (settled results: YES for strikes <= {LO}, '
          f'NO for >= {HI}; settle in ({LO}, {HI}])')
    print('lift YES = pay yes_ask; lift NO = pay 1 - yes_bid; size = displayed top-of-book size on the side lifted; net = 1 - cost - fee per contract (C=100).')
    rows_s1 = []
    for x in frames:
        if x['ts'] < PRINT - 40 * 60 or x['ts'] > PRINT + 4 * 3600 + 1800:
            continue
        pr = x['perps'].get('P:KXWTIFUTURE', {})
        print(f'-- frame {hm(x["ts"])}Z  ({(x["ts"]-PRINT)/60:+.0f} min vs print)  WTI perp ref/cs {pr.get("ref", float("nan"))/pr.get("cs", 1):.2f}')
        ms = sorted([m for m in x['mk'].values() if m['event'] == EV], key=lambda m: m['strike']['floor'])
        for m in ms:
            k = m['strike']['floor']
            lab = label(k, LO, HI)
            lab_s = 'undecided' if lab is None else ('YES' if lab == 1 else 'NO')
            if k < 79.0 or k > 84.0:
                continue
            yb, ya, ybs, yas = m.get('yb'), m.get('ya'), m.get('ybs'), m.get('yas')
            line = f'   K {k:6.2f} decided {lab_s:9s} yes bid {yb} x{ybs}  ask {ya} x{yas}'
            if x['ts'] <= PRINT:
                line += '   (pre-print frame: no decided-side lift computed)'
            elif lab == 1 and ya:
                net = 1 - ya - fee_ct(ya)
                line += f'   lift YES @ {ya:.2f}: net {100*net:+.2f}c x {yas:g}'
                rows_s1.append((x['ts'], k, 'YES', ya, yas, net))
            elif lab == 0 and yb:
                c = 1 - yb
                net = 1 - c - fee_ct(c)
                line += f'   lift NO @ {c:.2f}: net {100*net:+.2f}c x {ybs:g}'
                rows_s1.append((x['ts'], k, 'NO', c, ybs, net))
            print(line)
    post = [r for r in rows_s1 if r[0] > PRINT]
    print(f'post-print frame-level decided-side quotes: {len(post)}; with displayed size >= 10 and net > 0: '
          f'{sum(1 for r in post if r[4] >= 10 and r[5] > 0)}; sum over those of min(size,100) x net, $ (one lift per frame-rung, frames overlap): '
          f'{sum(min(r[4],100)*r[5] for r in post if r[4]>=10 and r[5]>0):.2f}')

    # ------------------------------------------------------------------------------------------------ S1b depth books
    print('\n## S1b. Depth books (episode steps; 5 levels; YES ask = 1 - best NO bid, NO ask = 1 - best YES bid)')
    steps = []
    for p in sorted(glob.glob(os.path.join(R, 'data', 'episodes', '*', 'steps.jsonl.gz'))):
        for line in gzip.open(p):
            _r = json.loads(line)
            if _r['ts'] <= FREEZE:
                steps.append(_r)
    steps.sort(key=lambda r: r['ts'])
    print(f'episode steps: {len(steps)} ({hm(steps[0]["ts"])} .. {hm(steps[-1]["ts"])})')
    for r in steps:
        if not (PRINT <= r['ts'] <= PRINT + 4 * 3600):
            continue
        print(f'-- step {hm(r["ts"])}Z')
        for k2 in NEAR:
            b = r['books'].get(f'{EVT}-T{k2:.2f}')
            if not b:
                continue
            lab = label(k2, LO, HI)
            if lab == 1:
                lv = [(round(1 - p, 2), s) for p, s in b['no'][:4]]
                print(f'   {k2}: decided YES; YES asks (price,size) {lv}')
            else:
                lv = [(round(1 - p, 2), s) for p, s in b['yes'][:4]]
                print(f'   {k2}: decided NO ; NO asks (price,size) {lv}')

    # ------------------------------------------------------------------------------------------------ S2 tape
    print('\n## S2. Trade tape on the decided rungs after the print (taker bought the decided side)')
    seen = set()
    tape = []
    prev_ts = None
    gaps = []
    for r in steps:
        ts_list = [t['ts'] for t in r['trades']]
        if prev_ts is not None and ts_list:
            gaps.append((hm(r['ts']), round((min(ts_list) - prev_ts) / 60, 1), len(ts_list)))
        prev_ts = r['ts']
        for t in r['trades']:
            k = (t['t'], t['ts'], t['yp'], t['n'], t['side'])
            if k in seen:
                continue
            seen.add(k)
            tape.append(t)
    print(f'unique prints in the episode files: {len(tape)}')
    print('tape completeness check, steps after the print: (step time, minutes from previous step to its earliest print, prints in step): '
          + '; '.join(f'{a} {b}m n{c}' for a, b, c in gaps if a.startswith('12-21 19') or a.startswith('12-21 2')))
    w = [t for t in tape if t['t'].startswith(EVT + '-T')]
    _fa = sorted([t for t in w if t['ts'] >= PRINT], key=lambda t: t['ts'])
    if not _fa:
        print('  no post-print prints in the episode files yet: skipped')
        return
    first_after = _fa[0]
    print(f'KXWTI-26DEC2118 prints: {len(w)}; first print on or after 19:30:00Z: {hm(first_after["ts"])}Z ({first_after["t"]} {first_after["yp"]} x{first_after["n"]} {first_after["side"]})')
    T0 = first_after['ts']
    quiet = [t for t in w if PRINT <= t['ts'] < T0]
    print(f'prints on this event between 19:30:00Z and the first post-print print: {len(quiet)}; T0 (measured first print) = {hm(T0)}Z, {(T0-PRINT)/60:.1f} min after 19:30:00Z')
    BINS = [(0, 5), (5, 15), (15, 30), (30, 60), (60, 120), (120, 240)]
    print('decided-side taker prints by minutes after T0 (all rungs of the event with an outcome; price paid = yes price for YES, 1-yes price for NO)')
    print('  bucket(min)   prints  contracts  vwap_paid  gross_c  fee_c@100  net_c   $net(sum n*net)   wrong-side contracts')
    for (a, b) in BINS:
        n = 0; c = 0.0; paid = 0.0; fee = 0.0; wrong = 0.0
        for t in w:
            m = (t['ts'] - T0) / 60
            if not (a <= m < b):
                continue
            k = float(t['t'].split('-T')[1])
            lab = label(k, LO, HI)
            if lab is None:
                continue
            side = 1 if t['side'] == 'yes' else 0
            if side != lab:
                wrong += t['n']
                continue
            q = t['yp'] if side == 1 else 1 - t['yp']
            n += 1; c += t['n']; paid += t['n'] * q; fee += t['n'] * fee_ct(q)
        if c:
            v = paid / c; g = 1 - v; f = fee / c
            print(f'  [{a:3d},{b:3d})  {n:7d} {c:10.1f} {v:10.4f} {100*g:8.2f} {100*f:9.2f} {100*(g-f):6.2f} {c*(g-f):12.2f}   {wrong:10.1f}')
        else:
            print(f'  [{a:3d},{b:3d})  {n:7d} {c:10.1f}      n/a   wrong-side {wrong:.1f}')
    print('same table split by rung (>= 5 min after T0 only, i.e. after the first sweep):')
    print('  rung   side  contracts  vwap_paid  net_c   $net')
    for k in sorted({float(t['t'].split('-T')[1]) for t in w}):
        lab = label(k, LO, HI)
        if lab is None:
            continue
        c = 0.0; paid = 0.0; fee = 0.0
        for t in w:
            if float(t['t'].split('-T')[1]) != k or (t['ts'] - T0) / 60 < 5:
                continue
            side = 1 if t['side'] == 'yes' else 0
            if side != lab:
                continue
            q = t['yp'] if side == 1 else 1 - t['yp']
            c += t['n']; paid += t['n'] * q; fee += t['n'] * fee_ct(q)
        if c >= 5:
            v = paid / c
            print(f'  {k:6.2f} {"YES" if lab==1 else "NO ":4s} {c:10.1f} {v:10.4f} {100*(1-v-fee/c):6.2f} {c*(1-v-fee/c):8.2f}')
    print('delay scenarios (learn the outcome L min after T0, buy every decided-side print in the next 30 min at its printed price; fee at C=100):')
    print('   L(min)  contracts  vwap_paid  net_c/ct   $net   rungs')
    for L in (0, 5, 15, 30, 60, 90, 120):
        c = 0.0; paid = 0.0; fee = 0.0; rungs = set()
        for t in w:
            m = (t['ts'] - T0) / 60
            if not (L <= m < L + 30):
                continue
            k = float(t['t'].split('-T')[1]); lab = label(k, LO, HI)
            if lab is None:
                continue
            side = 1 if t['side'] == 'yes' else 0
            if side != lab:
                continue
            q = t['yp'] if side == 1 else 1 - t['yp']
            c += t['n']; paid += t['n'] * q; fee += t['n'] * fee_ct(q); rungs.add(k)
        if c:
            v = paid / c
            print(f'   {L:5d} {c:10.1f} {v:10.4f} {100*(1-v-fee/c):9.2f} {c*(1-v-fee/c):7.2f}   {sorted(rungs)}')
        else:
            print(f'   {L:5d}  no prints')
    tot_c = 0.0
    for t in w:
        k = float(t['t'].split('-T')[1]); lab = label(k, LO, HI)
        if lab is not None and (t['ts'] - T0) / 60 >= 5 and (1 if t['side'] == 'yes' else 0) == lab:
            tot_c += t['n']
    print(f'decided-side contracts in the tape from 5 min after T0 to the close: {tot_c:.0f} (all rungs, one settle; the tape is incomplete, see the coverage line)')

    print('tape coverage check: contracts in the tape on each rung from 19:30:00Z to 23:30:00Z (any side) vs the change in the snapshot vol24 field between the 19:12Z and 23:20Z frames')
    fr_a = [x for x in frames if abs(x['ts'] - (PRINT - 17 * 60)) < 120][0]
    fr_b = [x for x in frames if abs(x['ts'] - datetime.datetime(2026, 12, 21, 23, 20, tzinfo=UTC).timestamp()) < 120][0]
    for k2 in NEAR:
        idk = f'{EV}-T{k2:.2f}'
        tp = sum(t['n'] for t in w if t['t'] == idk[2:] and PRINT <= t['ts'] < PRINT + 4 * 3600)
        va = fr_a['mk'][idk]['vol24']; vb = fr_b['mk'][idk]['vol24']
        print(f'  K {k2}: tape {tp:9.1f}   vol24 {va:9.1f} -> {vb:9.1f} (delta {vb-va:9.1f}); tape/delta {tp/max(vb-va,1e-9):.2f}')
    print('  (vol24 is a rolling 24 h sum, so the delta also loses trades that dropped out of the window; treat the tape as a lower bound on volume.)')

    # ------------------------------------------------------------------------------------------------ S3 weekly decidability
    print('\n## S3. Which rungs a same-print weekly $1 bucket result would decide (KXWTIW buckets are "between b.00 and b.99")')
    b = math.floor(LO + 0.01 + 1e-9)
    pinned = HI <= b + 0.99 + 1e-9
    print(f'daily results bracket the settle in [{LO + 0.01:.2f}, {HI:.2f}] -> bucket [{b}.00, {b}.99] ' + ('(pinned: the bracket lies inside one bucket)' if pinned else '(NOT pinned)'))
    dec_c = 0.0; dec_net = 0.0; und_c = 0.0; und_net = 0.0
    for t in w:
        m = (t['ts'] - T0) / 60
        if m < 5:
            continue
        k = float(t['t'].split('-T')[1]); lab = label(k, LO, HI)
        if lab is None:
            continue
        side = 1 if t['side'] == 'yes' else 0
        if side != lab:
            continue
        q = t['yp'] if side == 1 else 1 - t['yp']
        net = 1 - q - fee_ct(q)
        weekly_decides = (k <= b - 0.01 + 1e-9) or (k >= b + 0.99 - 1e-9)
        if weekly_decides:
            dec_c += t['n']; dec_net += t['n'] * net
        else:
            und_c += t['n']; und_net += t['n'] * net
    print(f'post-sweep (>= 5 min after T0) decided-side tape: weekly-decidable rungs {dec_c:.0f} contracts, ${dec_net:.2f} net; '
          f'NOT weekly-decidable (strike inside the bucket, the x.49 rungs) {und_c:.0f} contracts, ${und_net:.2f} net')
    print(f'  share of tape net dollars on weekly-decidable rungs: {100*dec_net/max(dec_net+und_net,1e-9):.1f}%')
    print('  of the weekly-decidable dollars, those on the two rungs next to the bucket edges (b-0.01 and b+0.99) vs the far rungs:')
    for k in sorted({float(t['t'].split('-T')[1]) for t in w}):
        lab = label(k, LO, HI)
        if lab is None or not ((k <= b - 0.01 + 1e-9) or (k >= b + 0.99 - 1e-9)):
            continue
        c = 0.0; net_d = 0.0
        for t in w:
            if float(t['t'].split('-T')[1]) != k or (t['ts'] - T0) / 60 < 5:
                continue
            side = 1 if t['side'] == 'yes' else 0
            if side != lab:
                continue
            q = t['yp'] if side == 1 else 1 - t['yp']
            c += t['n']; net_d += t['n'] * (1 - q - fee_ct(q))
        if c >= 5:
            print(f'    K {k:6.2f} {"YES" if lab==1 else "NO "} contracts {c:9.1f}  net ${net_d:8.2f}  ({100*net_d/c:5.2f}c/ct)')




# which WTI daily events have a settled bracket?
wti_events = sorted({k.rsplit('-T', 1)[0] for k in SETTLED if k.startswith('K:KXWTI-') and '-T' in k})
print('\nWTI daily events with at least one settled rung:', wti_events)
for EV in wti_events:
    m = re.match(r'K:KXWTI-(\d\d)([A-Z]{3})(\d\d)18$', EV)
    if not m:
        print('  skipped (not a 18-code event):', EV)
        continue
    d = datetime.datetime.strptime(f'20{m.group(1)}{m.group(2)}{m.group(3)}', '%Y%b%d').replace(hour=19, minute=30, tzinfo=UTC)
    print('\n' + '=' * 110 + f'\n## EVENT {EV}  (print = {d:%Y-%m-%d %H:%M}Z)')
    run_event(EV, d.timestamp())

# ------------------------------------------------------------------------------------------------ S4 result latency
print('\n## S4. How long after close does the ledger first record a result (settled.json ts minus market close)')
closes = {}
for x in frames:
    for m in x['mk'].values():
        closes[m['id']] = m['close']
rows = []
for k, v in SETTLED.items():
    if k in closes:
        rows.append((k[2:].split('-')[0], (v[1] - closes[k]) / 60))
by = collections.defaultdict(list)
for s, lag in rows:
    by[s].append(lag)
for s in sorted(by):
    xs = sorted(by[s])
    print(f'  {s:12s} n={len(xs):2d} minutes from close to first recorded result: min {xs[0]:.1f} median {xs[len(xs)//2]:.1f} max {xs[-1]:.1f}')
print('  (settled.json holds the time of the engine tick that first saw the result: an upper bound on Kalshi\'s own lag; '
      'no KXWTIW or KXWTIDIRY result is in the ledger yet.)')

# ------------------------------------------------------------------------------------------------ S5 arithmetic
print('\n## S5. Fee wall arithmetic')
print('fee per contract at C=100 (taker, ceil to the cent per order) by price paid:')
for p in (0.90, 0.93, 0.95, 0.96, 0.97, 0.98, 0.99):
    print(f'  p={p:.2f}: fee {100*fee_ct(p):.2f}c   gross edge {100*(1-p):.0f}c   net {100*(1-p-fee_ct(p)):.2f}c')
