"""CROSSTENOR-605 / K5: does the post-print stale decided-side quote on the KXWTI daily RECUR (12-21, 12-22), and would an
ex-ante perp-distance rule (no ICE feed) have found it?   Adapted from crosstenor-605-wti-same-print-2026-12-22.py (not modified).

Run:  python3 -I research/notes/crosstenor605-k5-2026-12-23.py        (read-only; no network; deterministic)
Reads only data/snaps/*/*.json.gz, data/episodes/*/steps.jsonl.gz, data/meta/settled.json, data/meta/perp_tape.json and the
text research/notes/settlement-basis-2026-12-22.out.txt (for the earlier-days perp-vs-settle table).  Nothing under data/ is touched.

OUTCOMES.  Results are used ONLY to score (and to label which side "settled").  Sources:
  * 12-21 event KXWTI-26DEC2118: data/meta/settled.json (4 rungs 80.49 Y, 80.99 Y, 81.49 Y, 81.99 N).
  * 12-22 event KXWTI-26DEC2218: settled.json holds ONE rung (79.99 Y).  The other results were read BY HAND from the Kalshi
    connector's public get_market (status finalized, `result`) at 2026-12-23T17:51Z and are typed in CONNECTOR_1222 below
    (80.49 Y, 83.49 Y, 83.99 Y, 77.49 Y, 84.49 N, 84.99 N, 85.99 N, 87.99 N).  Every other rung is labelled by monotonicity
    (YES iff strike <= highest YES strike; NO iff strike >= lowest NO strike); that is an inference, not 30 reads.
  * The connector returns `result` only, never a settle value; each day is therefore a BRACKET (highest YES, lowest NO].
  * 12-23 (KXWTI-26DEC2318): get_market on T82.49 at 2026-12-23T17:53Z says status active, result empty.  Not settled; not scored.

RULE UNDER TEST (fixed before any outcome was joined; X in {0.25, 0.50, 0.75}, nothing else tried):
  at a frame at or after print+10 min (19:40Z), r = perp KXWTIFUTURE ref/cs ($/bbl) read in THAT frame.  For each rung of the
  event with strike k: d = k - r.  d < -X -> rule picks YES (buy YES at the ask);  d > +X -> rule picks NO (buy NO = hit the YES bid,
  cost 1 - yes_bid).  |d| <= X -> no trade.  The rule uses no ICE print, no outcome and no other rung's quote.
  A rung-frame is "lift-able" if the picked side has a displayed ask (YES: ya,yas; NO: yb,ybs as the size of the NO ask).
  net per contract = payoff - cost - fee_ct(cost) at C=100 (a LOSS counts -cost - fee, i.e. about -1.00 for a misdecision).
  $ at cap = sum over lift-able rung-frames of  min(size,515) x (payoff - cost) - ceil(7 x C x p(1-p))/100  at the actual lot C.
  Frames are 30 min apart and the same resting quote is seen again, so "all rung-frames" $ is NOT additive; the additive version is
  FIRST lift-able frame per rung (one order per rung per day), also printed.
"""
import gzip, glob, json, math, os, re, datetime, collections

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.normpath(os.path.join(HERE, '..', '..'))
UTC = datetime.timezone.utc
CAP = 515
XS = (0.25, 0.50, 0.75)
FREEZE = datetime.datetime(2026, 12, 23, 18, 0, tzinfo=UTC).timestamp()   # ledger keeps growing; ignore later frames


def T(ts):
    return datetime.datetime.fromtimestamp(ts, UTC)


def hm(ts):
    return T(ts).strftime('%m-%d %H:%M:%S')


def fee_ct(p, c=100):
    raw = 0.07 * c * p * (1 - p)
    return (math.ceil(raw * 100 - 1e-9) / 100.0) / c if raw > 0 else 0.0


def fee_order(c, p):
    return math.ceil(0.07 * c * p * (1 - p) * 100 - 1e-9) / 100.0


def utc(m, d, hh, mm):
    return datetime.datetime(2026, m, d, hh, mm, tzinfo=UTC).timestamp()


FILES = sorted(glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz')))
frames = []
for f in FILES:
    d = json.load(gzip.open(f))
    if d['ts'] > FREEZE:
        continue
    frames.append({'ts': d['ts'], 'mk': {m['id']: m for m in d['markets']}, 'perps': d['perps']})
print(f'frames: {len(frames)}  first {hm(frames[0]["ts"])}Z  last {hm(frames[-1]["ts"])}Z')
SETTLED = json.load(open(os.path.join(R, 'data', 'meta', 'settled.json')))
TAPE = json.load(open(os.path.join(R, 'data', 'meta', 'perp_tape.json')))['KXWTIFUTURE']   # rows [ts, bid, ask, last, ref]


def perp_ref(x):
    p = x['perps']['P:KXWTIFUTURE']
    return round(p['ref'] / p['cs'], 2)


CONNECTOR_1222 = {80.49: 1, 83.49: 1, 83.99: 1, 77.49: 1, 84.49: 0, 84.99: 0, 85.99: 0, 87.99: 0}   # connector get_market, 12-23 17:51Z
EVENTS = [
    # event id, label, ICE print instant, market close
    ('K:KXWTI-26DEC2118', '12-21', utc(12, 21, 19, 30), utc(12, 21, 23, 30)),
    ('K:KXWTI-26DEC2218', '12-22', utc(12, 22, 19, 30), utc(12, 22, 23, 30)),
]

# ---------------------------------------------------------------------------------------------- A. outcomes
print('\n## A. Which KXWTI daily events have a settled result, and what is known')
KNOWN = {}
for ev, lab, PR, CL in EVENTS:
    kn = {}
    for k, v in SETTLED.items():
        if k.startswith(ev + '-T'):
            kn[float(k.split('-T')[1])] = (int(round(v[0])), 'settled.json')
    if lab == '12-22':
        for k, r in CONNECTOR_1222.items():
            if k in kn:
                assert kn[k][0] == r, 'connector vs settled.json disagree'
            else:
                kn[k] = (r, 'connector')
    yes = [k for k, (r, _) in kn.items() if r == 1]
    no = [k for k, (r, _) in kn.items() if r == 0]
    LO, HI = max(yes), min(no)
    assert LO < HI and all(k <= LO for k in yes) and all(k >= HI for k in no)
    KNOWN[ev] = (kn, LO, HI)
    print(f'{ev[2:]}: reads {len(kn)} ({sum(1 for _,(r,s) in kn.items() if s=="settled.json")} settled.json, '
          f'{sum(1 for _,(r,s) in kn.items() if s=="connector")} connector) -> YES for strike <= {LO}, NO for strike >= {HI}; settle in ({LO}, {HI}]  (bracket width {HI-LO:.2f})')
    print('   reads: ' + '; '.join(f'{k} {"Y" if r else "N"}({s[0]})' for k, (r, s) in sorted(kn.items())))
    if HI - LO > 0.5 + 1e-9:
        print('   WARNING bracket wider than one strike step')
print('12-23 daily KXWTI-26DEC2318: NOT settled at run time (connector get_market T82.49 at 2026-12-23T17:53Z: status active, result empty; '
      f'last ledger frame {hm(frames[-1]["ts"])}Z is before the 19:30Z print).  Not scored.')


def label(ev, k):
    _, LO, HI = KNOWN[ev]
    if k <= LO + 1e-9:
        return 1
    if k >= HI - 1e-9:
        return 0
    return None


# ---------------------------------------------------------------------------------------------- B. frames
def quotes(m):
    yb, ya, ybs, yas = m.get('yb'), m.get('ya'), m.get('ybs') or 0.0, m.get('yas') or 0.0
    yes_ask = (ya, yas) if (ya is not None and yas > 0) else None
    no_ask = (round(1 - yb, 2), ybs) if (yb is not None and ybs > 0) else None
    return yb, ybs, ya, yas, yes_ask, no_ask


def buy(side, yes_ask, no_ask):
    return yes_ask if side == 1 else no_ask


ENTRIES = []   # rung-frame records
print('\n## B. Post-print frames (first frame >= print + 10 min until close).  Scoring side = the side that settled (look-ahead; outcomes score only).')
print('rows: strike | settled side | yes bid x size | yes ask x size | d = strike - perp ref | settled-side buy: cost, net c/ct (C=100, after fee) x displayed size')
print('(YES settled -> buy YES at ya, size yas;  NO settled -> buy NO at 1 - yes_bid, size = yes-bid size ybs.  "-" = no displayed ask on that side.)')
print('every rung of the event listed in the frame is printed.')
FR_SEEN = {}
for ev, lab, PR, CL in EVENTS:
    kn, LO, HI = KNOWN[ev]
    mid = (LO + HI) / 2
    win = [x for x in frames if PR + 600 <= x['ts'] <= CL and any(m['event'] == ev for m in x['mk'].values())]
    FR_SEEN[ev] = win
    print(f'\n=== {lab}  {ev[2:]}  print {hm(PR)}Z  close {hm(CL)}Z  frames in window: {len(win)} ({", ".join(T(x["ts"]).strftime("%H:%M:%S") for x in win)})  (frame ts = tick start; quotes are fetched over the next ~90-120 s)')
    n_settled_side_lift = 0
    for x in win:
        r = perp_ref(x)
        ms = sorted([m for m in x['mk'].values() if m['event'] == ev], key=lambda m: m['strike']['floor'])
        print(f'-- frame {hm(x["ts"])}Z ({(x["ts"]-PR)/60:+.0f} min vs print)  perp ref/cs {r:.2f}  rungs listed {len(ms)}  range {ms[0]["strike"]["floor"]}..{ms[-1]["strike"]["floor"]}')
        n_lift = 0
        for m in ms:
            k = m['strike']['floor']
            lb = label(ev, k)
            yb, ybs, ya, yas, yes_ask, no_ask = quotes(m)
            d = k - r
            sd = buy(lb, yes_ask, no_ask)
            if sd:
                cost, size = sd
                net = (1 - cost - fee_ct(cost))
                n_lift += 1
                ssd = f'cost {cost:.2f} net {100*net:+.2f}c x {size:g}'
            else:
                ssd = '-'
            ENTRIES.append(dict(ev=ev, lab=lab, ts=x['ts'], k=k, ref=r, d=d, yb=yb, ybs=ybs, ya=ya, yas=yas, yes_ask=yes_ask, no_ask=no_ask, truth=lb))
            if True:
                print(f'   K {k:6.2f} {"YES" if lb==1 else "NO ":3s} bid {yb} x{ybs:g}  ask {ya} x{yas:g}   d {d:+6.2f}   settled-side buy: {ssd}')
        n_settled_side_lift += n_lift
        print(f'   settled-side asks displayed on {n_lift} of {len(ms)} rungs in this frame')
    print(f'{lab}: settled-side asks displayed, summed over the {len(win)} frames: {n_settled_side_lift} rung-frames')

# ---------------------------------------------------------------------------------------------- C. rule
print('\n## C. Ex-ante perp-distance rule, X in {0.25, 0.50, 0.75} (all three reported; nothing else run)')
RULE = []   # per entry per X
for e in ENTRIES:
    d = e['d']
    for X in XS:
        if abs(d) > X + 1e-9:
            pick = 1 if d < 0 else 0
            ask = buy(pick, e['yes_ask'], e['no_ask'])
            RULE.append(dict(e, X=X, pick=pick, wrong=(pick != e['truth']), ask=ask))


def pnl_ct(r):
    cost, size = r['ask']
    return (1.0 if not r['wrong'] else 0.0) - cost - fee_ct(cost)


def pnl_cap(r):
    cost, size = r['ask']
    c = min(size, CAP)
    return c * ((1.0 if not r['wrong'] else 0.0) - cost) - fee_order(c, cost), c


print('  X     day    rung-frames qualifying | picked side lost (MISDECIDED) | lift-able | misdecided among lift-able | '
      'avg net c/ct (lift-able, after fee, losses included) | displayed ask size min / median / max | $ at cap 515, all lift-able rung-frames (NOT additive)')
for X in XS:
    for ev, lab, PR, CL in EVENTS:
        rs = [r for r in RULE if r['X'] == X and r['ev'] == ev]
        nq = len(rs)
        wrong_all = [r for r in rs if r['wrong']]
        lift = [r for r in rs if r['ask']]
        wl = [r for r in lift if r['wrong']]
        if lift:
            avg = 100 * sum(pnl_ct(r) for r in lift) / len(lift)
            sizes = sorted(r['ask'][1] for r in lift)
            sz = f'{sizes[0]:g} / {sizes[len(sizes)//2]:g} / {sizes[-1]:g}'
            dol = sum(pnl_cap(r)[0] for r in lift)
            print(f'  {X:.2f}  {lab}   {nq:5d} | {len(wrong_all):3d} | {len(lift):3d} | {len(wl):3d} | {avg:+7.2f} | {sz} | ${dol:9.2f}')
        else:
            print(f'  {X:.2f}  {lab}   {nq:5d} | {len(wrong_all):3d} | {len(lift):3d} | {len(wl):3d} | n/a | n/a | $0.00')
print('\nSame, FIRST lift-able frame per rung per day (one order per rung; additive; fee at the actual lot):')
print('  X     day    rungs ordered | misdecided | contracts at cap | cost $ | $ net (after fees)')
for X in XS:
    for ev, lab, PR, CL in EVENTS:
        rs = sorted([r for r in RULE if r['X'] == X and r['ev'] == ev and r['ask']], key=lambda r: (r['k'], r['ts']))
        seen = set(); first = []
        for r in rs:
            if r['k'] in seen:
                continue
            seen.add(r['k']); first.append(r)
        tot = sum(pnl_cap(r)[0] for r in first)
        ctr = sum(pnl_cap(r)[1] for r in first)
        cst = sum(pnl_cap(r)[1] * r['ask'][0] for r in first)
        print(f'  {X:.2f}  {lab}   {len(first):3d} | {sum(1 for r in first if r["wrong"]):3d} | {ctr:9.1f} | {cst:9.2f} | {tot:+9.2f}')
print('(displayed top-of-book only; no depth beyond the best price; a lot that clears the level moves the price.)')

print('\nDetail of every lift-able rung-frame at X = 0.25 (the superset: a row qualifies at every X below its |d|; column "X-levels" lists them).  MISDECIDED marked.')
print('  day   frame(UTC)  strike  pick  perp ref   d      cost   size     outcome            net c/ct   $ at cap (lot)   X-levels')
for ev, lab, PR, CL in EVENTS:
    for r in sorted([r for r in RULE if r['X'] == 0.25 and r['ev'] == ev and r['ask']], key=lambda r: (r['ts'], r['k'])):
        lv = '/'.join(f'{X:.2f}' for X in XS if abs(r['d']) > X + 1e-9)
        dl, c = pnl_cap(r)
        print(f'  {lab}  {T(r["ts"]).strftime("%H:%M:%S")}  {r["k"]:6.2f}  {"YES" if r["pick"]==1 else "NO "}  {r["ref"]:6.2f}  {r["d"]:+6.2f}  {r["ask"][0]:.2f} {r["ask"][1]:8.1f}  {"LOST MISDECIDED" if r["wrong"] else "won            "}  {100*pnl_ct(r):+6.2f}c   ${dl:+9.2f} ({c:g})  {lv}')
n_qual_noask = collections.Counter()
for r in RULE:
    if not r['ask']:
        n_qual_noask[(r['X'], r['lab'])] += 1
print('qualifying rung-frames with NO displayed ask on the picked side (rule fires, nobody is selling it): ' +
      '; '.join(f'X={X:.2f} {lab}: {n_qual_noask[(X, lab)]}' for X in XS for lab in ('12-21', '12-22')))

# ---------------------------------------------------------------------------------------------- C2. depth (episode steps)
print('\n## C2. Episode steps (30-min grid like the snaps; there is NO 2-min step stream in the ledger) with books for the KXWTI daily rungs after print+10 min')
steps = []
for p in sorted(glob.glob(os.path.join(R, 'data', 'episodes', '*', 'steps.jsonl.gz'))):
    for line in gzip.open(p):
        _r = json.loads(line)
        if _r['ts'] <= FREEZE:
            steps.append(_r)
steps.sort(key=lambda r: r['ts'])
for ev, lab, PR, CL in EVENTS:
    evt = ev[2:]
    st = [r for r in steps if PR + 600 <= r['ts'] <= CL and any(k.startswith(evt + '-T') for k in r['books'])]
    print(f'{lab}: steps in window with books for this event: {len(st)} ({", ".join(T(r["ts"]).strftime("%H:%M") for r in st)}); '
          f'rungs with a book per step: {[sum(1 for k in r["books"] if k.startswith(evt + "-T")) for r in st]}')
    for r in st:
        out = []
        for k in sorted(float(b.split('-T')[1]) for b in r['books'] if b.startswith(evt + '-T')):
            b = r['books'][f'{evt}-T{k:.2f}']
            lb = label(ev, k)
            if lb == 1:
                lv = [(round(1 - p, 2), s) for p, s in b['no'][:3]]
            else:
                lv = [(round(1 - p, 2), s) for p, s in b['yes'][:3]]
            if lv:
                out.append(f'{k:.2f}{"Y" if lb==1 else "N"}:{lv}')
        print(f'   step {hm(r["ts"])}Z settled-side ask levels (price,size) top 3: ' + (' '.join(out) if out else 'none on any watched rung'))

# ---------------------------------------------------------------------------------------------- D. perp vs settle gap
print('\n## D. Perp ref at the print vs the interval the daily settled in (gap = settle - perp; interval from the bracket)')
for ev, lab, PR, CL in EVENTS:
    kn, LO, HI = KNOWN[ev]
    print(f'{lab}: settle in ({LO}, {HI}]')
    if lab == '12-22':
        rows = [t for t in TAPE if PR - 1200 <= t[0] <= PR + 900]
        print('   perp_tape rows (2-min) 19:10..19:45Z: ' + ' '.join(f'{T(t[0]).strftime("%H:%M")}={t[4]/0.01:.2f}' for t in rows))
        in_ = [t for t in TAPE if PR <= t[0] <= PR + 600]
        refs = [round(t[4] / 0.01, 2) for t in in_]
        print(f'   rows 19:30:00-19:40:00Z: {len(in_)}; ref min {min(refs):.2f} max {max(refs):.2f} last {refs[-1]:.2f}; '
              f'gap (settle - ref) in ({LO-max(refs):+.2f}, {HI-min(refs):+.2f}] across those rows; at the last row ({T(in_[-1][0]).strftime("%H:%M")}) ({LO-refs[-1]:+.2f}, {HI-refs[-1]:+.2f}]')
        print('   ref inside the settle bracket: ' + ('YES, all rows' if all(LO < v <= HI for v in refs) else 'in-bracket rows %d of %d' % (sum(1 for v in refs if LO < v <= HI), len(refs))))
    else:
        pre = [x for x in frames if PR - 1800 <= x['ts'] <= PR + 900 and any(m['event'] == ev for m in x['mk'].values())]
        print('   no perp_tape coverage for this day (tape holds 24 h: 12-22 17:48Z onward).  Snap refs 19:00-19:45Z: ' +
              ' '.join(f'{T(x["ts"]).strftime("%H:%M")}={perp_ref(x):.2f}' for x in pre))
        print('   (settlement-basis note: hourly candle interpolated to 19:30Z puts the perp at 81.50 +-0.010.)')
        for x in pre:
            r = perp_ref(x)
            print(f'   vs snap ref {r:.2f} at {T(x["ts"]).strftime("%H:%M")}Z: gap ({LO-r:+.2f}, {HI-r:+.2f}]; ref inside bracket: {"YES" if LO < r <= HI else "no"}')

# ---------------------------------------------------------------------------------------------- D2. rule on earlier days
print('\n## D2. The same rule applied to the perp level AT 19:30Z on earlier WTI dailies (misdecision counts from the perp-vs-settle table only; no quotes)')
print('Source: research/notes/settlement-basis-2026-12-22.out.txt section 1 (WTI D rows: perp candle close interpolated to 19:30Z, +- half the hourly step; bracket from connector).')
print('Most of these days (12-07..12-17) closed AT 19:30Z, so there was no stale window; only the perp-vs-settle gap is informative.  Reference is the 19:30Z level, not a >=19:40Z frame ref.')
txt = open(os.path.join(R, 'research', 'notes', 'settlement-basis-2026-12-22.out.txt')).read()
rx = re.compile(r'^WTI\s+D\s+(2026-12-\d\d) 19:30Z\s+\d+\s+([\d.]+)\s+([\d.]+)\s+[\d.]+\s+([\d.]+)\s+(?:\+-([\d.]+)|exact)', re.M)
hist = {}
for m in rx.finditer(txt):
    hist.setdefault(m.group(1), (float(m.group(2)), float(m.group(3)), float(m.group(4)), float(m.group(5) or 0)))
t22 = [t for t in TAPE if t[0] <= utc(12, 22, 19, 30)][-1]
LO22, HI22 = KNOWN['K:KXWTI-26DEC2218'][1], KNOWN['K:KXWTI-26DEC2218'][2]
hist['2026-12-22'] = (LO22, HI22, round(t22[4] / 0.01, 2), 0.0)
print(f'(12-22 row: perp_tape row {T(t22[0]).strftime("%H:%M:%S")}Z ref {t22[4]/0.01:.2f}; the 12-21 row is a live day above.)')
print('day         bracket (lo,hi]      perp@19:30  gap interval (lo-P, hi-P]   misdecided rungs at X=0.25 / 0.50 / 0.75  (x.49/x.99 grid within +-5 of the perp)')
tot_days = {X: 0 for X in XS}
tot_rungs = {X: 0 for X in XS}
for day, (lo, hi, P, pm) in sorted(hist.items()):
    cnt = {}
    for X in XS:
        bad = []
        for base in range(int(P) - 5, int(P) + 6):
            for frac in (0.49, 0.99):
                k = round(base + frac, 2)
                d = k - P
                if abs(d) > X + 1e-9:
                    pick = 1 if d < 0 else 0
                    truth = 1 if k <= lo + 1e-9 else (0 if k >= hi - 1e-9 else None)
                    if truth is not None and pick != truth:
                        bad.append(k)
        cnt[X] = bad
        if bad:
            tot_days[X] += 1
        tot_rungs[X] += len(bad)
    print(f'{day}  ({lo:.2f}, {hi:.2f}]   {P:8.3f}{"+-%.3f" % pm if pm else "        "}  ({lo-P:+.3f}, {hi-P:+.3f}]   {len(cnt[0.25])} {cnt[0.25]} / {len(cnt[0.5])} {cnt[0.5]} / {len(cnt[0.75])} {cnt[0.75]}')
nd = len(hist)
print(f'days with >= 1 misdecided rung (central perp value; the +- interpolation band is not applied): '
      + ' / '.join(f'X={X:.2f}: {tot_days[X]} of {nd}' for X in XS) + ';  total misdecided rungs: ' + ' / '.join(f'{tot_rungs[X]}' for X in XS))

# ---------------------------------------------------------------------------------------------- E. tape
print('\n## E. Trade tape (episode steps), taker prints from print+10 min to close, split by the rule')
print('A print is a fill that was available at that price (no queue model, size = print size).  The rule side uses the latest perp ref at or before the print '
      '(12-22: perp_tape 2-min row; 12-21: latest snap ref, up to 30 min stale; prints before the first window frame are skipped).  Only prints where the taker bought the rule\'s picked side are counted; '
      'a rule-side print on a rung that lost is a misdecided fill.')
seen = set(); tape = []
for r in steps:
    for t in r['trades']:
        k = (t['t'], t['ts'], t['yp'], t['n'], t['side'])
        if k not in seen:
            seen.add(k); tape.append(t)
print(f'unique prints in the episode files (all markets): {len(tape)}')
for ev, lab, PR, CL in EVENTS:
    evt = ev[2:]
    w = sorted([t for t in tape if t['t'].startswith(evt + '-T') and PR + 600 <= t['ts'] <= CL], key=lambda t: t['ts'])
    win = FR_SEEN[ev]
    allc = sum(t['n'] for t in w)
    print(f'{lab}: prints on the event in window {len(w)}, contracts {allc:.0f}')
    dec_ok = [(t, label(ev, float(t['t'].split('-T')[1]))) for t in w]
    dec_ok = [(t, lb) for t, lb in dec_ok if lb is not None and (1 if t['side'] == 'yes' else 0) == lb]
    c = sum(t['n'] for t, _ in dec_ok)
    if c:
        v = sum(t['n'] * (t['yp'] if t['side'] == 'yes' else 1 - t['yp']) for t, _ in dec_ok) / c
        fee = sum(t['n'] * fee_ct(t['yp'] if t['side'] == 'yes' else 1 - t['yp']) for t, _ in dec_ok) / c
        print(f'   all taker prints on the settled side (look-ahead label): contracts {c:.0f}, vwap paid {v:.4f}, net {100*(1-v-fee):+.2f}c/ct, $ {c*(1-v-fee):.2f}')
    for X in XS:
        n = 0; c = 0.0; paid = 0.0; lost = 0.0; nl = 0; dol = 0.0
        for t in w:
            k = float(t['t'].split('-T')[1])
            if lab == '12-22':
                prior = [row for row in TAPE if row[0] <= t['ts']]
                if not prior:
                    continue
                ref = round(prior[-1][4] / 0.01, 2)
            else:
                prior = [x for x in win if x['ts'] <= t['ts']]
                if not prior:
                    continue
                ref = perp_ref(prior[-1])
            d = k - ref
            if abs(d) <= X + 1e-9:
                continue
            pick = 1 if d < 0 else 0
            side = 1 if t['side'] == 'yes' else 0
            if side != pick:
                continue
            q = t['yp'] if side == 1 else 1 - t['yp']
            truth = label(ev, k)
            n += 1; c += t['n']; paid += t['n'] * q
            if pick == truth:
                dol += t['n'] * (1 - q - fee_ct(q))
            else:
                lost += t['n']; nl += 1; dol += t['n'] * (-q - fee_ct(q))
        if c:
            print(f'   X={X:.2f}: rule-side taker prints {n}, contracts {c:.0f}, vwap paid {paid/c:.4f}, MISDECIDED prints {nl} ({lost:.0f} contracts), net $ {dol:+.2f} ({100*dol/c:+.2f}c/ct incl. losses)')
        else:
            print(f'   X={X:.2f}: no rule-side taker prints')
print('\nE2. Settled-side taker prints (look-ahead label) by minutes after the 19:30Z print, and the first prints after 19:30Z (any side), per day:')
for ev, lab, PR, CL in EVENTS:
    evt = ev[2:]
    w = sorted([t for t in tape if t['t'].startswith(evt + '-T') and PR <= t['ts'] <= CL], key=lambda t: t['ts'])
    print(f'{lab}: first 6 prints on the event at or after 19:30:00Z: ' + '; '.join(f'{T(t["ts"]).strftime("%H:%M:%S")} {t["t"].split("-T")[1]} {t["side"]} @yes {t["yp"]} x{t["n"]:g}' for t in w[:6]))
    print('   bucket(min after print)  prints  contracts  vwap_paid  net c/ct (C=100, after fee)  wrong-side contracts (taker bought the side that lost)')
    for a, b in ((0, 10), (10, 30), (30, 60), (60, 120), (120, 240)):
        n = 0; c = 0.0; paid = 0.0; fee = 0.0; wrong = 0.0
        for t in w:
            m = (t['ts'] - PR) / 60
            if not (a <= m < b):
                continue
            lb = label(ev, float(t['t'].split('-T')[1]))
            side = 1 if t['side'] == 'yes' else 0
            if lb is None:
                continue
            if side != lb:
                wrong += t['n']; continue
            q = t['yp'] if side == 1 else 1 - t['yp']
            n += 1; c += t['n']; paid += t['n'] * q; fee += t['n'] * fee_ct(q)
        if c:
            print(f'   [{a:3d},{b:3d})  {n:7d} {c:10.1f} {paid/c:10.4f} {100*(1-paid/c-fee/c):8.2f}c   {wrong:10.1f}')
        else:
            print(f'   [{a:3d},{b:3d})  no settled-side prints; wrong-side contracts {wrong:.1f}')
print('(tape completeness is not verified for these two days; the 12-21 note found it incomplete against vol24, so contracts are lower bounds.)')

# ---------------------------------------------------------------------------------------------- F. K0
print('\n## F. K0: is the 12-24 daily KXWTI-26DEC2418 listed, and the weekly KXWTIW-26DEC2414?')
ev24 = 'K:KXWTI-26DEC2418'
fs = [x for x in frames if any(m['event'] == ev24 for m in x['mk'].values())]
n10 = [x for x in fs if sum(1 for m in x['mk'].values() if m['event'] == ev24) >= 10]
print(f'ledger: {ev24[2:]} first recorded in frame {hm(fs[0]["ts"])}Z ({sum(1 for m in fs[0]["mk"].values() if m["event"] == ev24)} rung); first frame with >= 10 rungs {hm(n10[0]["ts"])}Z; last frame {hm(fs[-1]["ts"])}Z has '
      f'{sum(1 for m in fs[-1]["mk"].values() if m["event"] == ev24)} rungs, close {hm(next(m["close"] for m in fs[-1]["mk"].values() if m["event"] == ev24))}Z')
wk = [x for x in frames if any(m['series'] == 'KXWTIW' for m in x['mk'].values())]
we = sorted({(m['event'], m['close']) for x in wk for m in x['mk'].values() if m['series'] == 'KXWTIW'})
print('ledger KXWTIW events (event, close): ' + '; '.join(f'{e[2:]} {hm(c)}Z' for e, c in we))
print('connector (typed in by hand, 2026-12-23T17:51Z): get_market KXWTI-26DEC2418-T85.49 -> status active, close_time 2026-12-24T23:30:00Z, yes ask 0.03 x74;')
print('   get_event_odds KXWTI-26DEC2418 -> 12 open outcomes on page 1 (85.49..90.99, more_available true);')
print('   get_market KXWTIW-26DEC2414-B81.50 -> status active, close_time 2026-12-24T19:30:00Z ("between 81.00-81.99"), yes bid 0.30 x2506 / ask 0.31 x198.')
print('   => on 12-24 the weekly (19:30Z) and the daily (23:30Z) both resolve on the 12-24 ICE settle.')

# ---------------------------------------------------------------------------------------------- G. first-seen lag
print('\n## G. settled.json "first seen" lag after close (engine tick that first saw the result)')
close_of = {}
for x in frames:
    for m in x['mk'].values():
        close_of[m['id']] = m['close']
for ev, lab, PR, CL in EVENTS:
    rows = [(k, v) for k, v in SETTLED.items() if k.startswith(ev + '-T')]
    for k, v in sorted(rows):
        cl = close_of.get(k, CL)
        nxt = [x['ts'] for x in frames if x['ts'] >= cl][:1]
        print(f'   {k[2:]:28s} result {int(v[0])}  first seen {hm(v[1])}Z = {(v[1]-cl)/60:5.1f} min after close {hm(cl)}Z' + (f'  (first snap frame after close: {hm(nxt[0])}Z)' if nxt else ''))
    print(f'   {lab}: {len(rows)} of the {len(KNOWN[ev][0])} rungs read for this event are in settled.json; the event listed up to {max(sum(1 for m in x["mk"].values() if m["event"]==ev) for x in frames)} rungs.')
lags = sorted((v[1] - close_of[k]) / 60 for k, v in SETTLED.items() if k in close_of)
print(f'   all {len(lags)} settled.json rungs with a known close: lag min {lags[0]:.1f} median {lags[len(lags)//2]:.1f} max {lags[-1]:.1f} minutes')
print('   (settled.json time = engine tick that first saw the result, an upper bound on Kalshi\'s own lag.)')
