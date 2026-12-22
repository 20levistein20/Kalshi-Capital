"""OVERREACT-821 measurement. stdlib only, read-only on data/. Run: python3 -I research/notes/overreact-821-survival-sizing-2026-12-22.py
Question: what size of a ladder-digital position survives the bot ladder (fund/ladder.py bot_step: equity = cash + positions marked at the
BID, HWM ratchets on equity, halve at loss >= 10% of HWM, retire at >= 15%)?  Not an alpha test. The population is HYPOTHETICAL null-edge
entries (buy a token at the ask at a recorded frame, then mark at the bid), so the numbers are the noise-trigger rate of the ladder itself.
Design fixed before reading results (a first run with hold-to-end paths and frame-only marks could not see the P8-03 kill and was replaced;
see Part C): marks come from the 30-min frames PLUS the recorded prints (YES bid = price of a taker-sold print, else price minus the
frame spread; NO bid = 1 - YES ask likewise); fixed holds H = 1 h and 3 h so exposure is the same in every hours-to-settle bucket; an entry is
kept only if frame coverage reaches min(entry + H, settle) - 35 min (the rest are censored and counted); entries need a two-sided book with
spread <= 6c; zone = entry price of the token bought; slot-independent because size is lots per $1000 of slot.
 Part A  lambda*(10%) = the largest lots per $1000 of slot with no halve over the hold; q05 = the size 95% of entries survive. By hours to
         settle, zone, 'hot rung' (mid moved >= 10c since the previous frame = what a fade trades), series; trigger share at fixed sizes.
 Part B  frame-only vs frame+prints (how much of the swing 30-min frames miss).
 Part C  replay of the one real kill, P8-03 (1,071 NO lots on KXGOLDD-26DEC2117-T3618, $1,250 slot, halved 21:43Z, retired 21:49Z).
 Part D  exit variants on the same entries: hold, take-profit +10c / +20c at the bid (sell, pay the taker fee), 1 h time stop.
 Part E  economics of the capped size (arithmetic; edge is an input, never a finding).
Hours-to-settle = close, except KXWTI = close - 4 h (the LADDERFAIR-104 19:30Z assumption, unverified; WTI is dropped after it)."""
import gzip, glob, json, math, os, datetime, random, statistics, collections
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.normpath(os.path.join(HERE, '..', '..'))
U = datetime.timezone.utc
def iso(t): return datetime.datetime.fromtimestamp(t, U).strftime('%m-%d %H:%M:%SZ')
def fee_pl(p): return math.ceil(0.07 * 100 * p * (1 - p) * 100 - 1e-9) / 100 / 100   # $ per contract, engine rule on a 100-lot order
SER = ('KXGOLDD', 'KXSILVERD', 'KXWTI', 'KXBRENTD', 'KXCOPPERD', 'KXNATGASD')
SN = sorted((json.load(gzip.open(f)) for f in glob.glob(os.path.join(R, 'data', 'snaps', '*', '*.json.gz'))), key=lambda s: s['ts'])
STEPS = []
for p in sorted(glob.glob(os.path.join(R, 'data', 'episodes', '*', 'steps.jsonl.gz'))):
    for l in gzip.open(p, 'rt'): STEPS.append(json.loads(l))
random.seed(820)  # seed kept from the original run (idea renumbered 820 -> 821)
def settle_ts(ser, close): return close - 4 * 3600 if ser == 'KXWTI' else close

PERP = {'KXGOLDD': 'KXGOLDPERP', 'KXSILVERD': 'KXSILVERPERP', 'KXWTI': 'KXWTIFUTURE', 'KXBRENTD': 'KXBRENTFUTURE', 'KXCOPPERD': 'KXCOPPERPERP', 'KXNATGASD': 'KXHHGASFUTURE'}
OPENF = [{ser: bool((s['perps'].get('P:' + pk) or {}).get('open')) for ser, pk in PERP.items()} for s in SN]
FR = collections.defaultdict(dict)       # (event, K) -> {frame_idx: (ts, yb, ya, mid)}
META = {}                                # event -> (series, settle ts)
for i, s in enumerate(SN):
    for m in s['markets']:
        if m['series'] not in SER or not m.get('strike') or m['strike'].get('type') != 'greater' or m['strike'].get('floor') is None: continue
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or ya <= yb: continue
        st = settle_ts(m['series'], m['close'])
        if s['ts'] >= st: continue
        META[m['event']] = (m['series'], st)
        FR[(m['event'], float(m['strike']['floor']))][i] = (s['ts'], yb, ya, (yb + ya) / 2)

TR = collections.defaultdict(list); seen = set()
for st in STEPS:
    for t in st.get('trades') or []:
        k = (t['t'], t['ts'], t['yp'], t['n'], t['side'])
        if k in seen: continue
        seen.add(k); TR[t['t']].append((t['ts'], t['yp'], t['side']))
for v in TR.values(): v.sort()

def compress(path):
    """keep only turning points (max drawdown of a piecewise path is unchanged); path = [bid marks in time order]"""
    if len(path) < 3: return path
    out = [path[0]]
    for a, b, c in zip(path, path[1:], path[2:]):
        if (b - a) * (c - b) <= 0 or b == a: out.append(b)
    out.append(path[-1]); return out

def lam_star(path, ask, thr, fee, tp=None, lam_max=4000.0):
    """Largest lots per $1000 of slot with max loss_frac < thr. equity/slot = 1 + lam/1000 * x_t, x_t = bid_t - ask - fee (per contract).
    tp: if set, the first mark >= ask + tp is SOLD at that bid (taker fee paid) and equity is flat afterwards (peak counted before the fee)."""
    xs = []
    for b in path:
        xs.append(b - ask - fee)
        if tp is not None and b >= ask + tp:
            xs.append(b - ask - fee - fee_pl(min(max(b, 0.01), 0.99))); break
    xs = compress(xs)
    def lf(lam):
        e_h = 1.0; worst = 0.0
        for x in xs:
            e = 1.0 + lam / 1000.0 * x
            if e > e_h: e_h = e
            w = (e_h - e) / e_h
            if w > worst: worst = w
        return worst
    if lf(lam_max) < thr: return lam_max
    if lf(1e-6) >= thr: return 0.0
    lo, hi = 0.0, lam_max
    for _ in range(32):
        mid = (lo + hi) / 2
        if lf(mid) < thr: lo = mid
        else: hi = mid
    return lo

def build(e, H, fine=True):
    """marks after entry up to min(ts+H, settle): frames, plus prints when fine. Returns marks list or None when censored."""
    end = min(e['ts'] + H * 3600, e['st']); pts = []
    e['used'] = [i_ for t2, bid, i_ in e['fr'] if e['ts'] < t2 <= end]
    for t2, bid, i_ in e['fr']:
        if e['ts'] < t2 <= end: pts.append((t2, bid))
    if not pts or max(t for t, _ in pts) < end - 35 * 60: return None
    if fine:
        ticker = e['ev'].replace('K:', '') + '-T' + (f"{e['K']:g}")
        for (t, yp, sd) in TR.get(ticker, []):
            if not (e['ts'] < t <= end): continue
            if e['side'] == 'Y': b = yp if sd == 'no' else yp - e['spread']
            else: b = 1 - (yp if sd == 'yes' else yp + e['spread'])
            pts.append((t, min(max(b, 0.0), 1.0)))
    pts.sort(); return [b for _, b in pts]

ENT = []
for (ev, K), fm in FR.items():
    ser, st = META[ev]
    idx = sorted(fm)
    for pos, i in enumerate(idx):
        ts, yb, ya, mid = fm[i]
        if ya - yb > 0.06: continue
        prev = fm.get(i - 1)
        hot = prev is not None and ts - prev[0] <= 45 * 60 and abs(mid - prev[3]) >= 0.10
        # frame path: consecutive frames only (a missing frame ends it)
        nxt = []; j = i
        for k in idx[pos + 1:]:
            if k != j + 1: break
            nxt.append(k); j = k
        for side in ('Y', 'N'):
            ask = ya if side == 'Y' else 1 - yb
            if not (0.03 <= ask <= 0.97): continue
            fr = [(fm[k][0], fm[k][1] if side == 'Y' else 1 - fm[k][2], k) for k in nxt]
            ENT.append(dict(ev=ev, ser=ser, K=K, i=i, ts=ts, side=side, ask=ask, fee=fee_pl(ask), hrs=(st - ts) / 3600, hot=hot,
                            spread=ya - yb, fr=fr, st=st))
print(f'frames {len(SN)} ({iso(SN[0]["ts"])} .. {iso(SN[-1]["ts"])}); ladder events {len(META)}; candidate entries {len(ENT)}; prints {sum(len(v) for v in TR.values())}')

def hb(h): return '<1h' if h < 1 else '1-3h' if h < 3 else '3-6h' if h < 6 else '6-12h' if h < 12 else '>12h'
def zb(p): return 'wing .03-.15' if p < 0.15 else 'mid .15-.35' if p < 0.35 else 'mid .35-.65' if p < 0.65 else 'mid .65-.85' if p < 0.85 else 'fav .85-.97'
HB = ('>12h', '6-12h', '3-6h', '1-3h', '<1h')
cens = collections.Counter(); KEEP = {1: [], 3: []}
for e in ENT:
    e['hb'] = hb(e['hrs']); e['zb'] = zb(e['ask'])
    for H in (1, 3):
        pf = build(e, H, True)
        if pf is None: cens[H] += 1; continue
        pr = build(e, H, False)
        r = dict(e); r['pf'] = pf; r['pr'] = pr
        r['open_all'] = OPENF[e['i']][e['ser']] and all(OPENF[i_][e['ser']] for i_ in e['used'])
        tk = e['ev'].replace('K:', '') + '-T' + (f"{e['K']:g}")
        r['nprint'] = sum(1 for (t, _, _) in TR.get(tk, []) if e['ts'] < t <= min(e['ts'] + H * 3600, e['st']))
        r['liq'] = r['nprint'] >= 10
        r['Lf'] = lam_star(pf, e['ask'], 0.10, e['fee']); r['Lf15'] = lam_star(pf, e['ask'], 0.15, e['fee']); r['Lr'] = lam_star(pr, e['ask'], 0.10, e['fee'])
        KEEP[H].append(r)
print(f'kept entries H=1h {len(KEEP[1])} (censored {cens[1]}), H=3h {len(KEEP[3])} (censored {cens[3]}); events in H=3h: {len(set(r["ev"] for r in KEEP[3]))}')

def q(xs, p):
    xs = sorted(xs)
    if not xs: return float('nan')
    k = (len(xs) - 1) * p; lo = int(math.floor(k)); hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)
def clboot_q(rows, key, p, B=1500):
    cl = collections.defaultdict(list)
    for r in rows: cl[r['ev']].append(r[key])
    names = list(cl); pt = q([x for v in cl.values() for x in v], p)
    if len(names) < 2: return pt, float('nan'), float('nan'), len(names)
    bs = []
    for _ in range(B):
        xs = [x for n in (random.choice(names) for _ in names) for x in cl[n]]
        bs.append(q(xs, p))
    return pt, q(bs, 0.05), q(bs, 0.95), len(names)
def line(name, rows, key='Lf'):
    if not rows: print(f'{name:28s}      0'); return
    pt, lo, hi, n = clboot_q(rows, key, 0.05)
    print(f"{name:28s} {len(rows):6d} {n:4d}  {pt:6.0f} [{lo:5.0f},{hi:6.0f}]  {q([r[key] for r in rows], .25):6.0f} {q([r[key] for r in rows], .5):6.0f}  {q([r['Lf15'] for r in rows], .05):6.0f}")
HDR = 'bucket                         n_ent n_ev  q05_10 [90% cluster-boot]   q25    med    q05_15'
MID = lambda r: 0.15 <= r['ask'] < 0.85

print(f'perp open at entry and on every frame of the hold (the primary filter below): H=3h {sum(1 for r in KEEP[3] if r["open_all"])} of {len(KEEP[3])} kept entries')
for H in (1, 3):
    K_ = [r for r in KEEP[H] if r['open_all']]
    print(f'\n## A. survivable size lambda* (lots per $1000 of bot slot), hold H = {H} h, frames + prints, null-edge entries at the ask, marks at the bid')
    print(HDR)
    print(' -- mid zone .15-.85 by hours to settle at entry')
    for h in HB: line('  mid ' + h, [r for r in K_ if r['hb'] == h and MID(r)])
    line('  mid all hours', [r for r in K_ if MID(r)])
    print(' -- hot rung (mid moved >= 10c since the previous frame), mid zone')
    for h in ('>12h', '6-12h', '3-6h', '1-3h'): line('  hot mid ' + h, [r for r in K_ if r['hot'] and r['hb'] == h and MID(r)])
    line('  hot mid all hours', [r for r in K_ if r['hot'] and MID(r)])
    line('  not-hot mid all hours', [r for r in K_ if not r['hot'] and MID(r)])
    if H == 3:
        print(' -- liquid rungs only (>= 10 prints on the rung inside the hold window), mid zone: the rungs a fade actually trades')
        for h in HB: line('  liquid mid ' + h, [r for r in K_ if r['liq'] and r['hb'] == h and MID(r)])
        line('  liquid mid all hours', [r for r in K_ if r['liq'] and MID(r)])
        line('  illiquid mid all hours', [r for r in K_ if not r['liq'] and MID(r)])
        print(' -- unfiltered (perp-closed frames included), mid zone, for comparison')
        line('  mid all hours, incl. closed', [r for r in KEEP[3] if MID(r)])
        print(' -- by zone (all hours)')
        for z in ('wing .03-.15', 'mid .15-.35', 'mid .35-.65', 'mid .65-.85', 'fav .85-.97'): line('  zone ' + z, [r for r in K_ if r['zb'] == z])
        print(' -- by series (mid zone, entry within 6 h of settle)')
        for s_ in SER: line('  ' + s_, [r for r in K_ if r['ser'] == s_ and MID(r) and r['hrs'] < 6])
        print(' -- by day of the settle (mid zone, within 6 h)')
        for d in sorted(set(iso(r['st'])[:5] for r in K_)): line('  settle ' + d, [r for r in K_ if iso(r['st'])[:5] == d and MID(r) and r['hrs'] < 6])
    print(f' -- share of mid-zone entries that HALVE (>= 10% from HWM) at a fixed size, H = {H} h')
    print('   lots/$1000  ' + '  '.join(f'{h:>6s}' for h in HB) + '   all')
    for lam in (50, 100, 150, 200, 300, 400, 857):
        row = []
        for h in HB:
            rows = [r for r in K_ if r['hb'] == h and MID(r)]
            row.append(sum(1 for r in rows if r['Lf'] < lam) / len(rows) if rows else float('nan'))
        allr = [r for r in K_ if MID(r)]
        print(f'   {lam:9d}   ' + '  '.join(f'{x:6.1%}' for x in row) + f'   {sum(1 for r in allr if r["Lf"] < lam) / len(allr):6.1%}')

print('\n## B. how much of the swing do 30-min frames miss? lambda*_fine / lambda*_frame-only on the same H = 3 h entries (ratio < 1: frames overstate the survivable size)')
rows = [r for r in KEEP[3] if r['open_all'] and MID(r) and r['Lr'] > 0 and r['Lr'] < 4000]
print(f'mid-zone entries with a finite frame-only lambda: {len(rows)}; share where prints change lambda by > 5%: {sum(1 for r in rows if abs(r["Lf"] / r["Lr"] - 1) > .05) / len(rows):.1%}')
for h in HB:
    rr = [r['Lf'] / r['Lr'] for r in rows if r['hb'] == h]
    if rr: print(f'  {h:6s} n {len(rr):5d}  median {q(rr, .5):.2f}  q25 {q(rr, .25):.2f}  q10 {q(rr, .10):.2f}')
allr = [dict(ev=r['ev'], x=r['Lf'] / r['Lr']) for r in rows]
pt, lo, hi, n = clboot_q(allr, 'x', 0.10)
print(f'  pooled q10 ratio {pt:.2f}, cluster-bootstrap 90% [{lo:.2f}, {hi:.2f}] over {n} events. Prints are trade prices (the opposite side is inferred from the frame spread), so a lower bound on the 2-minute swing.')
nopr = sum(1 for r in KEEP[3] if r['open_all'] and MID(r) and len(r['pf']) == len(r['pr']))
print(f'  mid-zone H=3h entries with no print between entry and the end (frame-only = fine): {nopr} of {sum(1 for r in KEEP[3] if r["open_all"] and MID(r))}')

print('\n## C. P8-03 replay: NO on KXGOLDD-26DEC2117-T3618, 1,071 lots on a $1,250 slot = 857 lots per $1000; entry 21:16:06Z; halved 21:43Z; retired 21:49Z')
fills = []
for f in sorted(glob.glob(os.path.join(R, 'data', 'fills', '*.jsonl'))):
    for l in open(f):
        r = json.loads(l)
        if r.get('bot') == 'P8-03': fills.append(r)
buys = [r for r in fills if r['side'] == 'buy']
qty = sum(r['qty'] for r in buys); avg = sum(r['qty'] * r['px'] for r in buys) / qty
print(f'ledger buys: {qty:.0f} lots at avg {avg:.4f} (t = {iso(buys[0]["ts"])}); lots per $1000 of the $1,250 slot = {qty / 1.25:.0f}')
cand = [e for e in ENT if e['ev'] == 'K:KXGOLDD-26DEC2117' and e['K'] == 3618.0 and e['side'] == 'N' and abs(e['ts'] - buys[0]['ts']) < 700][0]
for H in (1, 3):
    pf = build(cand, H, True); pr = build(cand, H, False)
    print(f'  H={H}h: frame-only marks {["%.2f" % b for b in pr]} -> lambda*_10 {lam_star(pr, avg, .10, fee_pl(avg)):.0f}; frames+prints (n={len(pf)}, min {min(pf):.2f}, max {max(pf):.2f}, '
          f'last {pf[-1]:.2f}) -> lambda*_10 {lam_star(pf, avg, .10, fee_pl(avg)):.0f}, lambda*_15 {lam_star(pf, avg, .15, fee_pl(avg)):.0f}')
print('  reading: lambda*_10 below 857 means the model predicts the halve; actual: halved (-11.7% from the 21:37 HWM), retired at -15%.')
print('  actual equity (data/equity, ~10 min sampling): 21:16 1249.45, 21:26 1260.16, 21:37 1827.79 (HWM), 21:43 1613.59 before the halve return (806.79 after), 21:47 881.77')

print('\n## D. exit variants on the same H = 3 h mid-zone entries (frames + prints): lambda*_10 quantiles; fee drag = extra taker fee per entry at the exit when the rule fires')
print('rule                           n_ent  q05_10 [90% cl-boot]       q25     med   share_fired  mean exit-fee drag c/lot')
base = [r for r in KEEP[3] if r['open_all'] and MID(r)]
for name, tp in (('hold (no exit)', None), ('take-profit +10c at the bid', 0.10), ('take-profit +20c at the bid', 0.20)):
    rows = []
    fired = 0; drag = []
    for r in base:
        L = lam_star(r['pf'], r['ask'], 0.10, r['fee'], tp=tp)
        rows.append(dict(ev=r['ev'], L=L))
        if tp is not None and any(b >= r['ask'] + tp for b in r['pf']): fired += 1; b = next(b for b in r['pf'] if b >= r['ask'] + tp); drag.append(fee_pl(min(max(b, .01), .99)))
    pt, lo, hi, n = clboot_q(rows, 'L', 0.05)
    print(f"{name:30s} {len(rows):5d}  {pt:6.0f} [{lo:5.0f},{hi:6.0f}]  {q([x['L'] for x in rows], .25):6.0f} {q([x['L'] for x in rows], .5):6.0f}   {fired / len(rows):6.1%}      " + (f'{100 * statistics.mean(drag):.2f}' if drag else '-'))
print('Same rules for the hot subset (mid zone):')
base_h = [r for r in base if r['hot']]
for name, tp in (('hold (no exit)', None), ('take-profit +10c', 0.10), ('take-profit +20c', 0.20)):
    rows = [dict(ev=r['ev'], L=lam_star(r['pf'], r['ask'], 0.10, r['fee'], tp=tp)) for r in base_h]
    pt, lo, hi, n = clboot_q(rows, 'L', 0.05)
    print(f"  {name:28s} {len(rows):5d}  {pt:6.0f} [{lo:5.0f},{hi:6.0f}]  clusters {n}")

print('\n## E. economics of the survivable size (arithmetic; the edge per lot is an INPUT, not a finding)')
for H, lab in ((1, 'H=1h'), (3, 'H=3h')):
    for h in ('>12h', '3-6h', '1-3h'):
        rows = [r for r in KEEP[H] if r['open_all'] and MID(r) and r['hb'] == h]
        if not rows: continue
        fee = statistics.median(r['fee'] for r in rows); sp = statistics.median(r['spread'] for r in rows)
        q05 = q([r['Lf'] for r in rows], .05)
        print(f'  {lab} {h:6s} q05 {q05:4.0f} lots/$1000 | enter: fee {100 * fee:.2f}c + half-spread {100 * sp / 2:.2f}c; round trip to the bid exit: spread {100 * sp:.2f}c + 2 fees {200 * fee:.2f}c = {100 * (sp + 2 * fee):.2f}c')
        for slot in (1250, 2500, 5000):
            lots = q05 * slot / 1000
            print(f'      slot ${slot:5d}: {lots:6.0f} lots ({lots * 0.5:7.0f} $ notional at 0.50); $ per entry at net edge +1c {lots * .01:6.2f}, +3c {lots * .03:6.2f}; round-trip wall {lots * (sp + 2 * fee):6.2f}')

print('\n## F. pre-declared split by settle day: calibrate q05 on entries whose ladder settles 12-21, test on entries whose ladder settles 12-22 (H = 3 h, perp open, mid zone)')
print('Only the > 12 h bucket has entries on both days (at the 08:32Z data end the 12-22 ladders are 13.5 h from settle); the < 6 h table rests on 12-21 alone.')
for H in (1, 3):
    K_ = [r for r in KEEP[H] if r['open_all'] and MID(r)]
    tr = [r for r in K_ if iso(r['st'])[:5] == '12-21' and r['hb'] == '>12h']; te = [r for r in K_ if iso(r['st'])[:5] == '12-22' and r['hb'] == '>12h']
    if not tr or not te: print(f'  H={H}h: train {len(tr)} test {len(te)} (no split possible)'); continue
    c = q([r['Lf'] for r in tr], .05)
    ev_tr = len(set(r['ev'] for r in tr)); ev_te = len(set(r['ev'] for r in te))
    sh = sum(1 for r in te if r['Lf'] < c) / len(te)
    sh_tr = sum(1 for r in tr if r['Lf'] < c) / len(tr)
    print(f'  H={H}h >12h: train (settle 12-21) n {len(tr)} in {ev_tr} events q05 = {c:.0f}; test (settle 12-22) n {len(te)} in {ev_te} events: share halving at that size {sh:.1%} (train {sh_tr:.1%}); test q05 {q([r["Lf"] for r in te], .05):.0f}, test median {q([r["Lf"] for r in te], .5):.0f} vs train median {q([r["Lf"] for r in tr], .5):.0f}')
    for s_ in SER:
        a = [r for r in te if r['ser'] == s_]; b_ = [r for r in tr if r['ser'] == s_]
        if a and b_: print(f'     {s_:10s} train q05 {q([r["Lf"] for r in b_], .05):5.0f} (n {len(b_)})  test q05 {q([r["Lf"] for r in a], .05):5.0f} (n {len(a)})')

print('\n## G. lower quantiles of lambda*_10 (H = 3 h, perp open, mid zone): a bot makes many entries, so per-entry 5% compounds (1-(1-a)^N); a=1% -> 18% over 20 entries, a=0.25% -> 5%')
print('bucket        n_ent  n_ev   q05   q01  q0.25  min   (liquid-only q05 / q01)')
for h in HB:
    rows = [r for r in KEEP[3] if r['open_all'] and MID(r) and r['hb'] == h]
    lq = [r for r in rows if r['liq']]
    if not rows: continue
    print(f"{h:10s} {len(rows):7d} {len(set(r['ev'] for r in rows)):5d} {q([r['Lf'] for r in rows], .05):6.0f} {q([r['Lf'] for r in rows], .01):5.0f} {q([r['Lf'] for r in rows], .0025):6.0f} {min(r['Lf'] for r in rows):5.0f}   ({q([r['Lf'] for r in lq], .05):.0f} / {q([r['Lf'] for r in lq], .01):.0f}, n {len(lq)})")
print('  distinct (series, rung-side, entry-frame) entries overlap in time, so the quantiles above are per-entry and the effective n is about the number of events x frames, not 7,040.')
