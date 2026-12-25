#!/usr/bin/env python3
"""P6 ladder-arbitrage blind replication (read-only on data/snaps; writes only the findings .md).

Run:  python3 -I research/notes/code/p6_ladder_arb_replica.py

Combinations tested (all legs bought at the TOP-OF-BOOK ask, payoff floor = 1 per set):
 (a) MONO  : 'above' markets, same (und, close), strikes L<H : YES_L @ya + NO_H @na
     (a1 same series, a2 cross series incl. D/W sharing a close)
 (b) CROSS : nearest-strike pairs across KXGOLDMON <-> KXGOLDDIRY (same close)
 (c) HIGHM : HIGHM(K) YES + NO of 'above' market, strike S>=K, close <= HIGHM close, same metal
     LOWM  : LOWM(K)  YES + YES of 'above' market, strike S<K  (S==K is NOT rule-certain, counted apart)
Fee per leg per order = ceil_to_cent(0.07*C*P*(1-P)), computed in exact integer arithmetic.
Size of a NO ask = ybs (the YES bid size at 1-na); frames carry no nbs/nas.
"""
import glob, gzip, json, math, statistics as st, datetime, collections, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
SNAPS = os.path.join(ROOT, 'data', 'snaps')
OUT_MD = os.path.join(ROOT, 'research', 'notes', 'p6-ladder-arb-replica-2026-12-25.md')
CS = (1, 10, 100)
PATH_SERIES = {'KXGOLDHIGHM': ('GOLD', 'H'), 'KXGOLDLOWM': ('GOLD', 'L'),
               'KXSILVERHIGHM': ('SILVER', 'H'), 'KXSILVERLOWM': ('SILVER', 'L')}


def cents(p):
    return None if p is None else int(round(p * 100))


def fee_c(C, pc):
    """0.07*C*P*(1-P) dollars, rounded UP to the cent, returned in cents. exact integers."""
    n = 7 * C * pc * (100 - pc)          # = fee_dollars * 1e6
    return -(-n // 10000)


def ts_str(t):
    return datetime.datetime.fromtimestamp(t, datetime.UTC).strftime('%Y-%m-%d %H:%MZ')


def load():
    frames = []
    for f in sorted(glob.glob(os.path.join(SNAPS, '*', '*.json.gz'))):
        d = json.load(gzip.open(f))
        frames.append((f, d))
    return frames


class Q:  # normalised quote
    __slots__ = ('id', 'series', 'strike', 'close', 'yb', 'ya', 'yas', 'ybs', 'metal')

    def __init__(s, m, metal):
        s.id = m['id']; s.series = m['series']; s.close = m['close']; s.metal = metal
        k = m.get('strike') or {}
        s.strike = k.get('floor') if k.get('floor') is not None else k.get('cap')
        s.yb = cents(m.get('yb')); s.ya = cents(m.get('ya'))
        s.yas = m.get('yas'); s.ybs = m.get('ybs')

    # YES ask / size ; NO ask = 100 - yb, size = ybs
    def yes_leg(s):
        return (s.ya, s.yas) if s.ya is not None and (s.yas or 0) > 0 else None

    def no_leg(s):
        return (100 - s.yb, s.ybs) if s.yb is not None and (s.ybs or 0) > 0 else None

    def spread(s):
        return None if s.yb is None or s.ya is None else s.ya - s.yb


def combos_for_frame(markets):
    above, path = [], []
    for m in markets:
        if m.get('status') != 'active':
            continue
        s = m['series']
        if s in PATH_SERIES:
            if m.get('strike') is None:
                continue
            path.append((PATH_SERIES[s], Q(m, PATH_SERIES[s][0])))
        elif m.get('und') in ('GOLD', 'SILVER') and m.get('strike') and m['strike']['type'] == 'greater' \
                and s in ('KXGOLDMON', 'KXGOLDDIRY', 'KXSILVERMON', 'KXGOLDD', 'KXGOLDW', 'KXSILVERD', 'KXSILVERW'):
            above.append(Q(m, m['und']))
    out = []   # (cat, yesQ, noQ-or-yesQ2, kind2)  kind2 'NO' or 'YES'
    eq_notcertain = 0
    groups = collections.defaultdict(list)
    for q in above:
        groups[(q.metal, q.close)].append(q)
    for g in groups.values():
        g.sort(key=lambda q: q.strike)
        for i, lo in enumerate(g):
            for hi in g[i + 1:]:
                if hi.strike > lo.strike:
                    cat = 'A_same_series' if lo.series == hi.series else 'A_cross_series'
                    out.append((cat, lo, hi, 'NO'))
        # (b) nearest-strike MON<->DIRY (gold only has DIRY)
        mon = [q for q in g if q.series == 'KXGOLDMON']
        diry = [q for q in g if q.series == 'KXGOLDDIRY']
        pairs = set()
        for a, b in ((mon, diry), (diry, mon)):
            for q in a:
                lower = [x for x in b if x.strike < q.strike]
                upper = [x for x in b if x.strike > q.strike]
                if lower:
                    pairs.add((max(lower, key=lambda x: x.strike).id, q.id))   # (L, H)
                if upper:
                    pairs.add((q.id, min(upper, key=lambda x: x.strike).id))
        byid = {q.id: q for q in g}
        for l, h in pairs:
            out.append(('B_cross_MON_DIRY_nearest', byid[l], byid[h], 'NO'))
    for (metal_kind, pq) in path:
        metal, kind = metal_kind
        K = pq.strike
        for q in above:
            if q.metal != metal or q.close > pq.close:
                continue
            if kind == 'H':
                if q.strike >= K:           # strict-above rule on both sides: S==K is certain
                    out.append(('C_HIGHM', pq, q, 'NO'))
            else:
                if q.strike < K:
                    out.append(('C_LOWM', pq, q, 'YES'))
                elif q.strike == K:
                    eq_notcertain += 1
    return out, eq_notcertain


def evaluate(combo):
    cat, a, b, k2 = combo
    la = a.yes_leg()
    lb = b.no_leg() if k2 == 'NO' else b.yes_leg()
    if la is None or lb is None:
        return None
    return la, lb


def main():
    frames = load()
    nframes_total = len(frames)
    frames = [(f, d) for f, d in frames if d.get('ok')]
    cats = ['A_same_series', 'A_cross_series', 'B_cross_MON_DIRY_nearest', 'C_HIGHM', 'C_LOWM']
    # per cat per C: counts
    stat = {c: {C: dict(frames_pos=set(), n_pos=0, n_pos_sized=0, frames_pos_sized=set(), n_eval=0, best=None)
                for C in CS} for c in cats}
    gross = {c: dict(frames=set(), n=0, n_eval=0, frames_eval=set()) for c in cats}
    ncombo_total = 0
    eq_total = 0
    markets_used = set()
    inv_ids = collections.defaultdict(set)      # cat -> market ids in an evaluable combo
    spreads_seen = collections.defaultdict(list)  # cat -> spread cents per (market, frame)
    misses = {C: {} for C in CS}     # pairkey -> best record
    misses_cat = {C: {} for C in CS}  # (cat, pairkey) -> best record
    ab_equal = 0
    for fi, (f, d) in enumerate(frames):
        out, eq = combos_for_frame(d['markets'])
        eq_total += eq
        seen_in_frame = collections.defaultdict(set)
        for combo in out:
            cat, a, b, k2 = combo
            ev = evaluate(combo)
            if ev is None:
                continue
            (pa, sa), (pb, sb) = ev
            ncombo_total += 1
            markets_used.add(a.id); markets_used.add(b.id)
            inv_ids[cat].update([a.id, b.id])
            for q in (a, b):
                if (q.id) not in seen_in_frame[cat]:
                    seen_in_frame[cat].add(q.id)
                    if q.spread() is not None:
                        spreads_seen[cat].append(q.spread())
            gross[cat]['n_eval'] += 1
            gross[cat]['frames_eval'].add(fi)
            if pa + pb < 100:
                gross[cat]['n'] += 1; gross[cat]['frames'].add(fi)
            for C in CS:
                cost = C * (pa + pb) + fee_c(C, pa) + fee_c(C, pb)
                miss = cost / C - 100.0          # cents per set; <0 means profit
                s = stat[cat][C]
                s['n_eval'] += 1
                if cost < 100 * C:
                    s['n_pos'] += 1; s['frames_pos'].add(fi)
                    if min(sa, sb) >= C:
                        s['n_pos_sized'] += 1; s['frames_pos_sized'].add(fi)
                rec = dict(miss=miss, cat=cat, ts=d['ts'], a=a.id, b=b.id, k2=k2, pa=pa, pb=pb, sa=sa, sb=sb,
                           size_ok=min(sa, sb) >= C, spA=a.spread(), spB=b.spread())
                key = (a.id, b.id, k2)
                cur = misses[C].get(key)
                if cur is None or miss < cur['miss']:
                    misses[C][key] = rec
                ck = (cat,) + key
                cur = misses_cat[C].get(ck)
                if cur is None or miss < cur['miss']:
                    misses_cat[C][ck] = rec
    # ---- gold centre gap ----
    def centre(markets, series, maxspread=None):
        pts = []
        for m in markets:
            if m['series'] != series or m.get('status') != 'active':
                continue
            yb, ya = m.get('yb'), m.get('ya')
            if yb is None or ya is None:
                continue
            if maxspread is not None and (ya - yb) > maxspread + 1e-9:
                continue
            pts.append((m['strike']['floor'], (yb + ya) / 2))
        pts.sort()
        for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
            if p0 >= 0.5 > p1:
                return k0 + (0.5 - p0) / (p1 - p0) * (k1 - k0) if p1 != p0 else k0
        return None

    def summ(x):
        if not x:
            return None
        return dict(mean=st.mean(x), sd=st.stdev(x) if len(x) > 1 else float('nan'), min=min(x), max=max(x), n=len(x))

    rows = []
    for f, d in frames:
        r = dict(ts=d['ts'], day=f.split(os.sep)[-2])
        gp = d['perps'].get('P:KXGOLDPERP')
        r['ref'] = gp.get('ref') if gp else None
        r['mark'] = gp.get('mark') if gp else None
        r['open'] = gp.get('open') if gp else None
        for tag, ms in (('all', None), ('sp10', 0.10)):
            r['mon_' + tag] = centre(d['markets'], 'KXGOLDMON', ms)
            r['diry_' + tag] = centre(d['markets'], 'KXGOLDDIRY', ms)
        rows.append(r)
    res = {}
    ratios = [r['mon_all'] / r['ref'] for r in rows if r['mon_all'] and r['ref']]
    scale = 1000.0     # perp price is quoted in thousand-oz units (ref 3.6356 <-> 3635.6 $/oz); checked via ratios
    res['ratio_med'] = st.median(ratios) if ratios else None
    for tag in ('all', 'sp10'):
        both = [r for r in rows if r['mon_' + tag] is not None and r['diry_' + tag] is not None]
        gap = [r['mon_' + tag] - r['diry_' + tag] for r in both]
        res['gap_' + tag] = summ(gap)
        res['mon_n_' + tag] = sum(1 for r in rows if r['mon_' + tag] is not None)
        res['diry_n_' + tag] = sum(1 for r in rows if r['diry_' + tag] is not None)
        bp = [r for r in both if r['ref']]
        res['gap_withref_' + tag] = summ([r['mon_' + tag] - r['diry_' + tag] for r in bp])
        res['mon_minus_perp_' + tag] = summ([r['mon_' + tag] - r['ref'] * scale for r in rows if r['mon_' + tag] and r['ref']])
        res['diry_minus_perp_' + tag] = summ([r['diry_' + tag] - r['ref'] * scale for r in rows if r['diry_' + tag] and r['ref']])
        if len(bp) > 2:
            g = [r['mon_' + tag] - r['diry_' + tag] for r in bp]
            rf = [r['ref'] for r in bp]
            mg, mr = st.mean(g), st.mean(rf)
            sgx = math.sqrt(sum((x - mg) ** 2 for x in g)); sry = math.sqrt(sum((y - mr) ** 2 for y in rf))
            res['corr_gap_ref_' + tag] = sum((x - mg) * (y - mr) for x, y in zip(g, rf)) / (sgx * sry) if sgx and sry else None
            # gap vs |diry centre - perp|
        bd = collections.defaultdict(list)
        for r in both:
            bd[r['day']].append(r['mon_' + tag] - r['diry_' + tag])
        res['gap_by_day_' + tag] = {k: (st.mean(v), len(v)) for k, v in sorted(bd.items())}
        op = [r['mon_' + tag] - r['diry_' + tag] for r in both if r['open'] == 1]
        res['gap_perp_open_' + tag] = summ(op)
    res['n_frames_open_perp'] = sum(1 for r in rows if r['open'] == 1)
    # equal strike MON/DIRY check
    eqk = set()
    for f, d in frames:
        m = {q['strike']['floor'] for q in d['markets'] if q['series'] == 'KXGOLDMON' and q.get('strike')}
        dr = {q['strike']['floor'] for q in d['markets'] if q['series'] == 'KXGOLDDIRY' and q.get('strike')}
        eqk |= (m & dr)
    # ---- build md ----
    L = []
    P = L.append
    first_ts, last_ts = frames[0][1]['ts'], frames[-1][1]['ts']
    P('# P6 ladder-arbitrage blind replication (2026-12-25)\n')
    P('Script: `research/notes/code/p6_ladder_arb_replica.py` (run with `python3 -I`). Read-only on `data/snaps`.\n')
    P('## Data used')
    P(f'- frames found: {nframes_total}; frames with ok=true used: {len(frames)}; span {ts_str(first_ts)} .. {ts_str(last_ts)}')
    P(f'- distinct markets in at least one evaluable combination (both legs quoted with ask>0 size): {len(markets_used)}')
    P(f'- evaluable (frame, combination) observations: {ncombo_total}')
    P('- families: KXGOLDMON, KXGOLDDIRY, KXSILVERMON, KXGOLDD, KXGOLDW, KXSILVERD, KXSILVERW (type greater, active) grouped by (und, close epoch); '
      'KXGOLDHIGHM/LOWM, KXSILVERHIGHM/LOWM (path). KXGOLDEVENT/KXSILVEREVENT have und=None and no shared close: excluded.')
    P('- NO-ask size = ybs (frames have no nbs/nas); YES-ask size = yas. Top of book only; depth beyond the best ask is not recorded.')
    P('- Rules read via connector get_market: MON and DIRY both "close price of the 1-minute candlestick ... is above K" (strict). DIRY subtitle says "or above" but rules text is strict. '
      'HIGHM rule text (get_market KXGOLDHIGHM-...-T3850): any one-minute close from Pyth Gold (feed 3712) strictly above K after 5:20 PM ET Dec 9 2026 and before 12 AM ET Jan 1 2027; LOWM rules were not fetched and are assumed symmetric (strictly below). '
      f'MON/DIRY strikes that coincide in any frame: {sorted(eqk) if eqk else "none"}.')
    P(f'- LOWM(K) with an above-market at S==K (not rule-certain, excluded): {eq_total} (frame,pair) observations.\n')
    P('## Fee-surviving risk-free combinations (net edge > 0 after both taker fees)')
    P('Fee = ceil-to-cent(0.07*C*P*(1-P)) per leg per order. "pos" = guaranteed floor payoff 1 per set exceeds cost; "pos&size" additionally needs min(yas, NO-ask size) >= C.\n')
    P('| category | C | obs evaluated | frames with pos | obs pos | frames pos&size | obs pos&size | gross (pre-fee) obs cost<1 | gross frames |')
    P('|---|---|---|---|---|---|---|---|---|')
    for c in cats:
        for C in CS:
            s = stat[c][C]
            P(f"| {c} | {C} | {s['n_eval']} | {len(s['frames_pos'])} | {s['n_pos']} | {len(s['frames_pos_sized'])} | {s['n_pos_sized']} | {gross[c]['n']} | {len(gross[c]['frames'])} |")
    P('')
    P('Best (smallest) cost/C - 1 in cents per set over all frames and pairs, per category (negative = profit):')
    for c in cats:
        P(f'- {c}: ' + ', '.join(f"C={C}: {min((r['miss'] for r in misses_cat[C].values() if r['cat'] == c), default=float('nan')):.2f}" for C in CS))
    P('')
    allpos = {C: set().union(*[stat[c][C]['frames_pos'] for c in cats]) for C in CS}
    P('Frames (of %d) with at least one net-positive combination, any category: ' % len(frames) +
      ', '.join(f'C={C}: {len(allpos[C])}' for C in CS) + '\n')
    sp_all = []
    P('## Median bid-ask spread (cents, YES side) of markets involved, per (market, frame) observation')
    for c in cats:
        v = spreads_seen[c]
        sp_all += v
        P(f"- {c}: median {st.median(v) if v else 'n/a'} (n obs {len(v)}, distinct markets {len(inv_ids[c])})")
    P(f"- all categories pooled (obs counted per category): median {st.median(sp_all) if sp_all else 'n/a'} (n {len(sp_all)})\n")
    for C in CS:
        P(f'## Top 10 closest misses, C={C} (distinct pairs, best frame each; miss = cost/C - 1 in cents per set, positive = loss locked in)')
        P('| miss c | category | YES leg (ask c, size) | 2nd leg (kind ask c, size) | frame ts | spreads c (leg1/leg2) |')
        P('|---|---|---|---|---|---|')
        top = sorted(misses[C].values(), key=lambda r: r['miss'])[:10]
        for r in top:
            P(f"| {r['miss']:.2f} | {r['cat']} | {r['a']} ({r['pa']}, {r['sa']}) | {r['k2']} {r['b']} ({r['pb']}, {r['sb']}) | {ts_str(r['ts'])} | {r['spA']}/{r['spB']} |")
        sp_top = [x for r in top for x in (r['spA'], r['spB']) if x is not None]
        P(f"\nMedian spread of the legs of these 10: {st.median(sp_top) if sp_top else 'n/a'}c\n")
    P('## Centre gap, KXGOLDMON vs KXGOLDDIRY (mid crosses 0.5, linear interpolation between adjacent strikes; first crossing)')
    P(f'- frames with MON centre: {res["mon_n_all"]}, DIRY centre: {res["diry_n_all"]} (all quotes); with spread<=10c filter: MON {res["mon_n_sp10"]}, DIRY {res["diry_n_sp10"]}')
    for tag, lab in (('all', 'all two-sided quotes'), ('sp10', 'quotes with spread <= 10c')):
        g = res['gap_' + tag]
        if g:
            P(f"- gap MON-DIRY ($/oz), {lab}: mean {g['mean']:.3f}, sd {g['sd']:.3f}, min {g['min']:.3f}, max {g['max']:.3f}, n frames {g['n']}")
        gp = res['gap_perp_open_' + tag]
        if gp:
            P(f"  - restricted to frames with gold perp open=1: mean {gp['mean']:.3f}, sd {gp['sd']:.3f}, min {gp['min']:.3f}, max {gp['max']:.3f}, n {gp['n']}")
        for k, nm in (('mon_minus_perp_', 'MON centre - perp ref*1000'), ('diry_minus_perp_', 'DIRY centre - perp ref*1000')):
            g = res[k + tag]
            if g:
                P(f"  - {nm}: mean {g['mean']:.2f}, sd {g['sd']:.2f}, min {g['min']:.2f}, max {g['max']:.2f}, n {g['n']}")
        if res.get('corr_gap_ref_' + tag) is not None:
            P(f"  - Pearson corr(gap, perp ref): {res['corr_gap_ref_' + tag]:.3f}")
        P('  - mean gap by day (n): ' + ', '.join(f'{k}: {v[0]:.2f} ({v[1]})' for k, v in res['gap_by_day_' + tag].items()))
    P(f"- perp key: `P:KXGOLDPERP`, field `ref` (index reference; also `mark`, `last`, `bid`, `ask`). Scale check: median(MON centre / ref) = {res['ratio_med']:.1f}; ref*1000 used as $/oz. Frames with perp open=1: {res['n_frames_open_perp']}.\n")
    P('## Caveats')
    P('- Top of book only, quotes are snapshots minutes apart (no latency/queue model); sizes shown are what the snapshot displayed at the best ask.')
    P('- Same-print equivalence across series (MON, DIRY, D, W) is taken from identical close epochs and the rule text of MON/DIRY; D/W same-close pairing is by close epoch only.')
    P('- Any state where payoff is 2 (strike in between) is ignored: edge is measured on the certain floor of 1.')
    open(OUT_MD, 'w').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__':
    main()
