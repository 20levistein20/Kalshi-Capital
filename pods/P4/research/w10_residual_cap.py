# WEATHER-010 pre-registration evidence: would a residual-capped microprice-fair KXHIGH ladder maker have made money?
# P4 researcher, 2026-12-15. Stdlib only. READ-ONLY on data/ (opens files for reading, never writes there).
#
# Question: LESSONS.md "## P4-07" splits the three microprice-fair ladder makers (P4-07, P4-02, P2-05) into matched
# YES+NO pairs (+$9.86 on 502 legs) and net residual (-$41.51 on 545 ct). Its rule: cap net residual per market in
# contracts, quote only the reducing side at the cap, and stop adding when price has drifted since the first fill.
# This replays the ledger's own fills under that rule. It is a counterfactual on realised flow, not a simulation of
# a new bot: it can only remove fills, never add the fills a capped bot might have got instead.
#
# Inputs: data/fills/*.jsonl (buy / sell / settle rows of the three bots; settle rows of every bot for outcomes);
#         data/meta/settled.json (cross-check of outcomes only). No snaps are used: the drift stop is keyed on fill
#         prices (the price the bot itself was bidding), which needs no extra data.
# Outcomes: from settle rows (Y side px 1.0 => YES won; N side px 1.0 => NO won). Two P2-05 markets have no settle row
#         (KXHIGHAUS-26DEC14-B54.5, KXHIGHAUS-26DEC15-B58.5): Kalshi public get_market read 2026-12-15 05:12Z returned
#         result "" (status active) for both, so they are unresolved. P2-05 sold its whole position in both at
#         retirement, so convention R needs no outcome for them; convention L excludes them (as LESSONS did).
#
# Conventions
#   L ("LESSONS"): buys only, markets that have a settle row for that bot, every bought contract held to result,
#     sells ignored. This is the convention that reproduces LESSONS (P2-05 residual -$9.54 on 125 ct).
#   R ("realised", headline): every buy; a sell of side S is applied against the counterfactual holding of S
#     (inventory sell: min(qty, held); retirement sell: all held) at its px less its fee; what is left settles at
#     result. At C = inf this equals each bot's ledger realised P&L (data/accounts real: P4-07 -26.71, P4-02 +4.60,
#     P2-05 -12.971). Sells are always "reducing" for the cap (they lower |net|).
#   Decomposition (both): per bot-market, m = min(YES bought, NO bought) with average buy prices aY, aN;
#     matched P&L = m * (1 - aY - aN), legs = 2m; residual = total - matched, residual ct = YES + NO - 2m.
#     (P2-05 has no buy pairs, so its sells only ever close residual.)
# Counterfactual A (net cap C): per bot and market, in time order, net = (Y bought - Y sold) - (N bought - N sold).
#     A YES buy is accepted for min(qty, C - net) contracts (always >= 0 since |net| <= C is kept), a NO buy for
#     min(qty, C + net): the reducing part of a buy is always taken, the crossing part only up to the cap.
# Counterfactual B (drift stop X, with C = 20): additionally, per bot-market and side, ref = px of the first accepted
#     accumulating (|net|-increasing) buy on that side. A later accumulating buy on that side with px <= ref - X is
#     rejected and the side is latched off for accumulating buys for the rest of that market (reducing buys still
#     taken). The reference never resets.
# Grouping: city from the ticker (KXHIGH<CITY>-), day = the market's observation date in the ticker (26DEC10 -> Dec 10).
#     P4 cities CHI MIA NY PHIL; P2 cities AUS DEN LAX. Unit for bootstrap and leave-one-day-out: city-day (pooled
#     across bots). Bootstrap: 2000 draws over city-days with replacement, seed 20261215.
import glob, json, math, os, random, re, statistics, sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
BOTS = ['P4-07', 'P4-02', 'P2-05']
P4C = {'CHI', 'MIA', 'NY', 'PHIL'}
P2C = {'AUS', 'DEN', 'LAX'}
INF = float('inf')
CAPS = [5, 10, 20, 40]
DRIFTS = [3, 5, 8]
SEED = 20261215
NBOOT = 2000
LESSONS = {'P4-07': (9.35, 434, -36.06, 328), 'P4-02': (0.51, 68, 4.09, 92), 'P2-05': (0.0, 0, -9.54, 125)}
LEDGER_REAL = {'P4-07': -26.71, 'P4-02': 4.60, 'P2-05': -12.971}


def load():
    rows, outcome, osrc = [], {}, {}
    for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'fills', '*.jsonl'))):
        with open(f) as fh:
            for line in fh:
                r = json.loads(line)
                if r.get('side') == 'settle' and r['inst'].startswith('K:KXHIGH'):
                    _, tk, sd = r['inst'].split(':')
                    yes = (r['px'] == 1.0) if sd == 'Y' else (r['px'] == 0.0)
                    if tk in outcome and outcome[tk] != yes:
                        sys.exit('conflicting settle rows for ' + tk)
                    outcome[tk] = yes
                    osrc[tk] = 'ledger settle row'
                if r.get('bot') in BOTS:
                    rows.append(r)
    meta = json.load(open(os.path.join(ROOT, 'data', 'meta', 'settled.json')))
    return rows, outcome, osrc, meta


def parse(tk):
    m = re.match(r'KXHIGH([A-Z]+)-26DEC(\d\d)-', tk)
    return m.group(1), int(m.group(2))


def build(rows):
    ev = defaultdict(list)  # (bot, ticker) -> events in time order
    for r in rows:
        if r['side'] == 'settle':
            continue
        _, tk, sd = r['inst'].split(':')
        ev[(r['bot'], tk)].append(dict(ts=r['ts'], kind=r['side'], sd=sd, q=float(r['qty']), px=float(r['px']),
                                       fee=float(r.get('fee') or 0.0), tag=r.get('tag')))
    for k in ev:
        ev[k].sort(key=lambda e: (e['ts'], 0 if e['kind'] == 'buy' else 1))
    return ev


def replay(events, cap=INF, drift=None, conv='R'):
    """Return accepted buys [(sd,q,px)] and sells [(sd,q,px,fee)] for one bot-market."""
    yb = nb = ys = ns = 0.0
    ref = {'Y': None, 'N': None}
    off = {'Y': False, 'N': False}
    buys, sells = [], []
    for e in events:
        net = (yb - ys) - (nb - ns)
        if e['kind'] == 'sell':
            if conv == 'L':
                continue
            held = (yb - ys) if e['sd'] == 'Y' else (nb - ns)
            q = held if e['tag'] == 'retired-by-pm' else min(e['q'], held)
            if q > 1e-9:
                fee = e['fee'] * q / e['q']
                sells.append((e['sd'], q, e['px'], fee))
                if e['sd'] == 'Y':
                    ys += q
                else:
                    ns += q
            continue
        s = net if e['sd'] == 'Y' else -net          # signed position in this side's direction
        red = min(e['q'], max(0.0, -s))              # reducing part, always taken
        acc_room = max(0.0, cap - max(0.0, s)) if s >= 0 else cap
        acc = min(e['q'] - red, acc_room)
        if acc > 1e-9 and drift is not None:
            if off[e['sd']]:
                acc = 0.0
            elif ref[e['sd']] is not None and ref[e['sd']] - e['px'] >= drift / 100.0 - 1e-9:
                off[e['sd']] = True
                acc = 0.0
            elif ref[e['sd']] is None:
                ref[e['sd']] = e['px']
        q = red + acc
        if q > 1e-9:
            buys.append((e['sd'], q, e['px']))
            if e['sd'] == 'Y':
                yb += q
            else:
                nb += q
    return buys, sells


def pnl(buys, sells, yes_won):
    """-> (matched pnl, legs, residual pnl, residual ct, total) ; yes_won None only allowed if flat."""
    Y = sum(q for s, q, p in buys if s == 'Y'); N = sum(q for s, q, p in buys if s == 'N')
    cY = sum(q * p for s, q, p in buys if s == 'Y'); cN = sum(q * p for s, q, p in buys if s == 'N')
    hY = Y - sum(q for s, q, p, f in sells if s == 'Y'); hN = N - sum(q for s, q, p, f in sells if s == 'N')
    proceeds = sum(q * p - f for s, q, p, f in sells)
    if yes_won is None:
        assert hY < 1e-9 and hN < 1e-9, 'open position in unresolved market'
        pay = 0.0
    else:
        pay = hY * (1.0 if yes_won else 0.0) + hN * (0.0 if yes_won else 1.0)
    total = pay + proceeds - cY - cN
    m = min(Y, N)
    matched = m * (1 - cY / Y - cN / N) if m > 0 else 0.0
    return matched, 2 * m, total - matched, Y + N - 2 * m, total


def run(ev, outcome, cap=INF, drift=None, conv='R'):
    """-> dict (bot, ticker) -> (matched, legs, resid, rct, total)"""
    out = {}
    for (bot, tk), es in ev.items():
        if conv == 'L' and tk not in outcome:
            continue
        b, s = replay(es, cap, drift, conv)
        out[(bot, tk)] = pnl(b, s, outcome.get(tk))
    return out


def agg(res, keep=lambda bot, tk: True):
    a = [0.0] * 5
    for (bot, tk), v in res.items():
        if keep(bot, tk):
            a = [x + y for x, y in zip(a, v)]
    return a


def fmt(a):
    ct = a[1] + a[3]
    per = 100 * a[4] / ct if ct else float('nan')
    return '%+8.2f %5.0f | %+8.2f %5.0f | %+8.2f %6.0f ct %+6.2fc/ct' % (a[0], a[1], a[2], a[3], a[4], ct, per)


HDR = '  matched$  legs |  resid$    ct |   total$  contracts  per-ct'


def cityday(tk):
    c, d = parse(tk)
    return '%s-%02d' % (c, d)


def main():
    rows, outcome, osrc, meta = load()
    ev = build(rows)
    print('W10 residual-cap replay of the microprice-fair KXHIGH ladder makers (P4-07, P4-02, P2-05)')
    print('rows for the three bots:', len(rows), ' bot-markets:', len(ev))

    # ---- outcomes
    print('\n== Outcomes (per market traded by the three bots)')
    tks = sorted({tk for _, tk in ev})
    for tk in tks:
        mk = meta.get('K:' + tk)
        chk = '' if mk is None else ('meta ok' if (mk[0] == 1.0) == outcome.get(tk) else 'META MISMATCH')
        o = outcome.get(tk)
        print('  %-28s %-8s %-20s %s' % (tk, {True: 'YES', False: 'NO', None: 'unresolved'}[o],
                                         osrc.get(tk, 'Kalshi get_market 12-15 05:12Z: result ""'), chk))

    # ---- step 1 baseline
    print('\n== 1. Baseline (no cap). Convention L reproduces LESSONS; convention R = ledger realised')
    for conv in ('L', 'R'):
        res = run(ev, outcome, conv=conv)
        print(' convention', conv, HDR)
        for bot in BOTS:
            a = agg(res, lambda b, t: b == bot)
            extra = ''
            if conv == 'L':
                L = LESSONS[bot]
                extra = '  LESSONS %+.2f/%d, %+.2f/%d -> diff %+.2f/%+.0f, %+.2f/%+.0f' % (
                    L[0], L[1], L[2], L[3], a[0] - L[0], a[1] - L[1], a[2] - L[2], a[3] - L[3])
            else:
                extra = '  ledger real %+.3f -> diff %+.3f' % (LEDGER_REAL[bot], a[4] - LEDGER_REAL[bot])
            print('  %-6s' % bot, fmt(a), extra)
        print('  %-6s' % 'pooled', fmt(agg(res)))

    # ---- configs
    cfgs = [('base', INF, None)] + [('C=%d' % c, c, None) for c in CAPS] + \
           [('C=20,X=%d' % x, 20, x) for x in DRIFTS]
    R = {name: run(ev, outcome, c, x, 'R') for name, c, x in cfgs}
    Lr = {name: run(ev, outcome, c, x, 'L') for name, c, x in cfgs}
    groups = [('pooled', lambda b, t: True), ('P4 cities', lambda b, t: parse(t)[0] in P4C),
              ('P2 cities', lambda b, t: parse(t)[0] in P2C)] + [(b, (lambda bb: lambda b, t: b == bb)(b)) for b in BOTS]

    print('\n== 2/3. Counterfactuals, convention R (headline). Columns:', HDR)
    for gname, keep in groups:
        print(' [%s]' % gname)
        for name, _, _ in cfgs:
            print('  %-10s' % name, fmt(agg(R[name], keep)))
    print('\n== 2/3. Same grid, convention L (sells ignored, LESSONS basis), totals only')
    print('  %-10s %9s %9s %9s %9s %9s %9s' % ('cfg', 'pooled', 'P4city', 'P2city', 'P4-07', 'P4-02', 'P2-05'))
    for name, _, _ in cfgs:
        print('  %-10s' % name + ''.join(' %+9.2f' % agg(Lr[name], k)[4] for _, k in groups))

    # ---- step 4 city-day split
    cds = sorted({cityday(t) for _, t in ev if t in outcome or True})
    names = [n for n, _, _ in cfgs]
    print('\n== 4. By city-day (convention R, pooled over bots), total $ per config')
    print('  %-8s %5s ' % ('cityday', 'ct') + ''.join('%11s' % n for n in names))
    cdv = {}
    for cd in cds:
        keep = lambda b, t, cd=cd: cityday(t) == cd
        cdv[cd] = {n: agg(R[n], keep)[4] for n in names}
        ct = agg(R['base'], keep)
        print('  %-8s %5.0f ' % (cd, ct[1] + ct[3]) + ''.join('%+11.2f' % cdv[cd][n] for n in names))
    print('  n city-days = %d (P4 cities %d, P2 cities %d)' % (
        len(cds), sum(cd.split('-')[0] in P4C for cd in cds), sum(cd.split('-')[0] in P2C for cd in cds)))
    days = sorted({int(cd.split('-')[1]) for cd in cds})
    print('\n  By observation day (pooled):')
    print('  %-8s' % 'day' + ''.join('%11s' % n for n in names))
    for d in days:
        print('  Dec %-4d' % d + ''.join('%+11.2f' % sum(v[n] for cd, v in cdv.items() if int(cd.split('-')[1]) == d)
                                         for n in names))
    print('\n  Leave-one-day-out (pooled total with that observation day removed):')
    print('  %-10s' % 'drop' + ''.join('%11s' % n for n in names))
    for d in days:
        print('  -Dec %-5d' % d + ''.join('%+11.2f' % sum(v[n] for cd, v in cdv.items() if int(cd.split('-')[1]) != d)
                                          for n in names))
    for gname, cs in (('P4 cities', P4C), ('P2 cities', P2C)):
        print('  %s without Dec 10:' % gname + ''.join(
            ' %s %+.2f' % (n, sum(v[n] for cd, v in cdv.items() if cd.split('-')[0] in cs and not cd.endswith('-10')))
            for n in names))

    # ---- step 5 bounds
    pooled = {n: agg(R[n])[4] for n in names}
    best = max((n for n in names if n != 'base'), key=lambda n: pooled[n])
    print('\n== 5. Bounds. Best config after the fact (pooled, R): %s %+.2f ; C=20 %+.2f ; base %+.2f' % (
        best, pooled[best], pooled['C=20'], pooled['base']))
    rng = random.Random(SEED)
    draws = {n: [] for n in names}
    bestcount = defaultdict(int)
    optim = []
    for _ in range(NBOOT):
        smp = [rng.choice(cds) for _ in cds]
        tot = {n: sum(cdv[cd][n] for cd in smp) for n in names}
        for n in names:
            draws[n].append(tot[n])
        bn = max((n for n in names if n != 'base'), key=lambda n: tot[n])
        bestcount[bn] += 1
        optim.append(tot[bn] - tot[best])

    def ci(v):
        v = sorted(v)
        return v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1], sum(x > 0 for x in v) / len(v)

    for n in ['base', 'C=20', best]:
        lo, hi, pp = ci(draws[n])
        print('  %-10s pooled total %+7.2f  95%% boot [%+7.2f, %+7.2f]  P(total>0) %.2f' % (n, pooled[n], lo, hi, pp))
    for n in ['C=20', best]:
        d = [a - b for a, b in zip(draws[n], draws['base'])]
        lo, hi, pp = ci(d)
        print('  %-10s minus base %+7.2f  95%% boot [%+7.2f, %+7.2f]  P(diff>0) %.2f' % (
            n, pooled[n] - pooled['base'], lo, hi, pp))
    print('  selection: share of bootstrap draws in which each config is the best non-base one:',
          ', '.join('%s %.2f' % (n, bestcount[n] / NBOOT) for n in names if n != 'base'))
    print('  selection: mean (best-in-draw minus %s-in-draw) = %+.2f, i.e. the optimism of picking after the fact' % (
        best, statistics.mean(optim)))
    # P4 cities only (the scope a P4 bot may trade under CIO ruling R2): same bootstrap on P4 city-days
    p4cds = [cd for cd in cds if cd.split('-')[0] in P4C]
    rng = random.Random(SEED)
    d4 = {n: [] for n in names}
    for _ in range(NBOOT):
        smp = [rng.choice(p4cds) for _ in p4cds]
        for n in names:
            d4[n].append(sum(cdv[cd][n] for cd in smp))
    for n in ['base', 'C=20', best]:
        lo, hi, pp = ci(d4[n])
        print('  P4 cities (%d city-days) %-10s total %+7.2f  95%% boot [%+7.2f, %+7.2f]  P(total>0) %.2f' % (
            len(p4cds), n, sum(cdv[cd][n] for cd in p4cds), lo, hi, pp))

    # ---- step 6 matched-pair rate and timing (actual fills, buys only, per bot-market)
    print('\n== 6. Matched-pair rate and opposite-fill timing (actual buys, per bot-market)')
    gaps, cgaps, tot_ct, tot_m = [], [], 0.0, 0.0
    ncens = nfill = 0
    for (bot, tk), es in sorted(ev.items()):
        bs = [e for e in es if e['kind'] == 'buy']
        Y = sum(e['q'] for e in bs if e['sd'] == 'Y'); N = sum(e['q'] for e in bs if e['sd'] == 'N')
        m = min(Y, N); tot_ct += Y + N; tot_m += 2 * m
        print('  %-6s %-26s YES %3.0f NO %3.0f  matched share %4.0f%%' % (bot, tk, Y, N, 100 * 2 * m / (Y + N)))
        for i, e in enumerate(bs):
            nfill += 1
            nxt = [f['ts'] for f in bs[i + 1:] if f['sd'] != e['sd']]
            if nxt:
                gaps.append((nxt[0] - e['ts']) / 3600)
            else:
                ncens += 1
        # FIFO contract matching: delay from a contract's fill to the opposite fill that matched it
        q = []  # open lots (sd, qty, ts)
        for e in bs:
            left = e['q']
            while left > 1e-9 and q and q[0][0] != e['sd']:
                sd, qq, ts = q[0]
                k = min(qq, left)
                cgaps.append(((e['ts'] - ts) / 3600, k))
                left -= k
                if qq - k > 1e-9:
                    q[0] = (sd, qq - k, ts)
                else:
                    q.pop(0)
            if left > 1e-9:
                q.append((e['sd'], left, e['ts']))
    print('  pooled matched share of contracts: %.0f / %.0f = %.1f%%' % (tot_m, tot_ct, 100 * tot_m / tot_ct))
    print('  per-fill time to first later opposite-side fill (same bot, market): n=%d of %d fills; median %.2f h;'
          ' IQR %.2f-%.2f h; %d fills never saw an opposite fill' % (
              len(gaps), nfill, statistics.median(gaps), *statistics.quantiles(gaps, n=4)[::2], ncens))
    w = sorted(cgaps)
    half, acc = sum(k for _, k in w) / 2, 0.0
    for g, k in w:
        acc += k
        if acc >= half:
            print('  FIFO contract-weighted median delay to the matching opposite fill: %.2f h over %.0f matched pairs'
                  % (g, 2 * half / 1))
            break


if __name__ == '__main__':
    main()
