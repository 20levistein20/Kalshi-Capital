"""P8 bucket-vs-threshold identity scan (research, read-only, stdlib only, deterministic).

Run from anywhere:  python3 -I research/notes/p8-bucket-threshold-identity-2026-12-22.py
Reads data/snaps/*/*.json.gz only. No network, no account tool, writes nothing.

PRE-REGISTRATION (written before any result of this scan was read; the only data looked at beforehand was the
SHAPE of the snapshot rows -- field names, strike types, which series have floor+cap -- and one frame's quotes
for the mx=1 sets, not any bundle P&L).
  H1 (bucket vs threshold, the task's main claim). Inside one event (and, as a second scope, inside one
     (und, close) group), a bucket [f, c] (strike type 'between', floor and cap both set) and two thresholds
     T_a = 'greater' floor f-0.01 (or 'greater_or_equal' floor f) and T_b = 'greater' floor c (or
     'greater_or_equal' floor c+0.01) obey YES(B)+YES(T_b) == YES(T_a).
       BUY  bundle: buy B at ask, buy T_b at ask, sell T_a at bid  -> net/lot = bid(T_a)-ask(B)-ask(T_b)
       SELL bundle: sell B at bid, sell T_b at bid, buy T_a at ask -> net/lot = bid(B)+bid(T_b)-ask(T_a)
  H2 (exclusive sets). For an exclusive set (series flag mx==1) that is COMPLETE in a frame, i.e. every market
     of the event's full roster is present and two-sided (yb and ya both present) and the frame time is before
     the close:  BUY all YES: sum(ask) < 1 ;  SELL all YES: sum(bid) > 1.  Full roster is declared per family
     (exhaustiveness is assumed from the family, ties are not excluded -- a caveat):
       KXAAAGASCD* : 5 markets (LD, SD, MC, SI, LI);  KXHORMUZMAX : 7 daily markets;
       KXWTIVSBRENT / KXGOLDVSSILVER : 2 markets.  An event whose observed roster (union over all frames of
     ids ever seen) is smaller than the declared size can never be complete (the snapshot drops vol24=0 markets).
     KXWTIW 'between' buckets are exclusive but NOT exhaustive (no tail markets exist in the ledger), so they
     are never 'complete'; they are reported only in the supplementary SELL-subset test below.
  SUPPLEMENTARY (not part of the pass bar): SELL-subset test. For any exclusive (mx==1) event in a frame, any
     set of >=2 two-sided markets pays at most 1 in total, so selling every YES at the bid is riskless when
     sum(bid) > 1 + fees, completeness NOT required. Reported separately, never counted toward H1/H2.
  Execution / fees (fixed): taker, every leg; engine fee formula ceil_to_cent(0.07*mult*n*p*(1-p)) per leg order
     (engine/fees.py; mult from the market's fee field), n = bundle size. Bundle size
     N = min(100, floor(0.5 * min(displayed size at the touch of every leg))): the paper broker fills at most
     50% of a displayed level; bought legs use yas, sold legs use ybs. Net $ = N*gross_per_lot - sum of leg fees.
     A 'passing hit' = N >= 10 and net > 0. Cluster = distinct (event, frame). Frames: every file in
     data/snaps, in order; a market is used only if status == 'active' and the frame ts < close.
  PASS BAR (declared): passing hits in >= 3 distinct (event, frame) clusters spanning >= 2 distinct events,
     for H1 and H2 judged together. Otherwise: null. No threshold is tuned after seeing output.
"""
import gzip, json, glob, math, os, collections, importlib.util

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
fs = sorted(glob.glob(os.path.join(ROOT, 'data', 'snaps', '*', '*.json.gz')))
TOL = 1e-6


def fee_leg(m, p, n):
    mult = 1.0
    f = m.get('fee')
    if isinstance(f, list) and len(f) > 1 and isinstance(f[1], (int, float)):
        mult = float(f[1])
    raw = 0.07 * mult * n * p * (1.0 - p)
    return math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0


# self-check: my fee == engine/fees.py on a grid (loaded by path, no package import)
spec = importlib.util.spec_from_file_location('efees', os.path.join(ROOT, 'engine', 'fees.py'))
efees = importlib.util.module_from_spec(spec)
spec.loader.exec_module(efees)
bad = 0
for p in [0.01, 0.03, 0.05, 0.14, 0.15, 0.37, 0.5, 0.77, 0.95, 0.98]:
    for n in [1, 3, 10, 25, 43, 100]:
        for mult in [1.0, 0.5]:
            if abs(fee_leg({'fee': ['k', mult, 0]}, p, n) - efees.kalshi_fee(p, n, mult)) > 1e-12:
                bad += 1
print('fee self-check vs engine/fees.py mismatches:', bad)

FAMILY_SIZE = {'KXHORMUZMAX': 7, 'KXWTIVSBRENT': 2, 'KXGOLDVSSILVER': 2}


def declared_size(series):
    if series.startswith('KXAAAGASCD'):
        return 5
    return FAMILY_SIZE.get(series)


def clip(legs):
    """legs: list of (market, side, size) -> N lots (>=0)."""
    sz = min(s for _, _, s in legs)
    return min(100, int(math.floor(0.5 * sz + 1e-9)))


def two_sided(m):
    return m.get('yb') is not None and m.get('ya') is not None


# ---------- pass 1: structure inventory and rosters ----------
type_series = collections.defaultdict(collections.Counter)   # (type, floor?, cap?) -> series counts
roster = collections.defaultdict(set)                          # event -> ids ever seen (commodities)
ev_series = {}
ev_types = collections.defaultdict(set)
ev_fr = collections.defaultdict(set)
nframes_ok = 0
frames = []
for f in fs:
    d = json.load(gzip.open(f, 'rt'))
    if not d.get('ok'):
        continue
    nframes_ok += 1
    tag = f.split('snaps' + os.sep)[1].replace('.json.gz', '')
    ms = [m for m in d['markets'] if m.get('cat') == 'commodities']
    frames.append((tag, d['ts'], ms))
    for m in ms:
        st = m.get('strike') or {}
        k = (st.get('type'), st.get('floor') is not None, st.get('cap') is not None)
        type_series[k][m['series']] += 1
        roster[m['event']].add(m['id'])
        ev_series[m['event']] = m['series']
        ev_types[m['event']].add(st.get('type'))
        ev_fr[m['event']].add(tag)

print('frames in ledger:', len(fs), ' usable (ok):', nframes_ok, ' first', frames[0][0], ' last', frames[-1][0])
print('strike-type inventory (type, has_floor, has_cap): n series, n market-frames')
for k, c in sorted(type_series.items(), key=lambda x: str(x[0])):
    print('  ', k, 'series', len(c), 'market-frames', sum(c.values()))
bucket_series = sorted({s for k, c in type_series.items() if k[1] and k[2] for s in c})
print('series with bucket strikes (floor AND cap set):', bucket_series)
mixed_ev = [e for e, t in ev_types.items()
            if 'between' in t and any(x in t for x in ('greater', 'greater_or_equal', 'less'))]
print('events mixing bucket (between) with threshold (greater/greater_or_equal/less) strikes:', len(mixed_ev))
bucket_ev = sorted(e for e, t in ev_types.items() if 'between' in t)
print('events containing bucket strikes:', bucket_ev)
for e in bucket_ev:
    print('   roster of', e, sorted(i.split('-')[-1] for i in roster[e]), 'frames seen', len(ev_fr[e]))

import datetime
_cl = collections.defaultdict(set)
for _tag, _ts, _ms in frames:
    for _m in _ms:
        if _m.get('und') == 'WTI':
            _cl[(_m['series'], _m['event'], datetime.datetime.fromtimestamp(_m['close'], datetime.timezone.utc).strftime('%Y-%m-%d %H:%MZ'))].add(_tag)
print('WTI-underlying events and close times (frames seen):')
for _k in sorted(_cl, key=lambda k: k[2]):
    print('  ', _k, len(_cl[_k]))

# ---------- H1: bucket vs threshold ----------
def match(m, kind, x):
    st = m.get('strike') or {}
    fl = st.get('floor')
    return fl is not None and st.get('type') == kind and abs(fl - x) < TOL


h1_cand = {'event': 0, 'undclose': 0}      # (bucket, Ta, Tb) triples found in any frame
h1_hits = []
h1_gross_pos = 0
n_bucket_markets_checked = 0
for tag, ts, ms in frames:
    live = [m for m in ms if m.get('status') == 'active' and ts < m['close']]
    for scope in ('event', 'undclose'):
        groups = collections.defaultdict(list)
        for m in live:
            key = m['event'] if scope == 'event' else (m.get('und'), m['close'])
            groups[key].append(m)
        for key, g in groups.items():
            buckets = [m for m in g if (m.get('strike') or {}).get('type') == 'between'
                       and (m['strike'].get('floor') is not None) and (m['strike'].get('cap') is not None)]
            for b in buckets:
                n_bucket_markets_checked += 1
                f, c = b['strike']['floor'], b['strike']['cap']
                tas = [m for m in g if match(m, 'greater', f - 0.01) or match(m, 'greater_or_equal', f)]
                tbs = [m for m in g if match(m, 'greater', c) or match(m, 'greater_or_equal', c + 0.01)]
                for ta in tas:
                    for tb in tbs:
                        h1_cand[scope] += 1
                        if not all(two_sided(x) for x in (b, ta, tb)):
                            continue
                        for name, legs, gross in (
                            ('BUY', [(b, 'a', b.get('yas') or 0), (tb, 'a', tb.get('yas') or 0), (ta, 'b', ta.get('ybs') or 0)],
                             ta['yb'] - b['ya'] - tb['ya']),
                            ('SELL', [(b, 'b', b.get('ybs') or 0), (tb, 'b', tb.get('ybs') or 0), (ta, 'a', ta.get('yas') or 0)],
                             b['yb'] + tb['yb'] - ta['ya'])):
                            if gross > 1e-12:
                                h1_gross_pos += 1
                                n = clip(legs)
                                fee = sum(fee_leg(mm, (mm['ya'] if s == 'a' else mm['yb']), n) for mm, s, _ in legs) if n else 0
                                h1_hits.append((tag, b['event'], name, n, round(gross, 4), round(n * gross - fee, 4) if n else None, round(n * gross, 4)))
print()
print('H1 bucket-vs-threshold: (bucket, T_a, T_b) triples found in any frame: within event', h1_cand['event'],
      ' within (und, close)', h1_cand['undclose'], ' bucket-market-frame checks', n_bucket_markets_checked)
print('H1 gross-positive bundle observations:', h1_gross_pos, ' passing hits:', len([h for h in h1_hits if h[3] >= 10 and h[5] and h[5] > 0]))

# ---------- H2: complete exclusive sets; supplementary SELL subsets ----------
h2 = collections.Counter()
h2_hits = []
sup_hits = []
sup_pos = 0
ev_frames_total = collections.Counter()
ev_frames_complete = collections.Counter()
ev_frames_exclusive = collections.Counter()
sum_stats = collections.defaultdict(list)   # event -> list of (sumask, sumbid) on complete frames
for tag, ts, ms in frames:
    live = [m for m in ms if m.get('status') == 'active' and ts < m['close'] and m.get('mx') == 1]
    by = collections.defaultdict(list)
    for m in live:
        by[m['event']].append(m)
    for e, g in by.items():
        ev_frames_total[e] += 1
        size = declared_size(ev_series[e])
        ts_g = [m for m in g if two_sided(m)]
        if len(ts_g) >= 2:
            ev_frames_exclusive[e] += 1
            # supplementary SELL subset: all two-sided markets present (exclusive, completeness not needed)
            legs = [(m, 'b', m.get('ybs') or 0) for m in ts_g]
            gross = sum(m['yb'] for m in ts_g) - 1.0
            if gross > 1e-12:
                sup_pos += 1
                n = clip(legs)
                fee = sum(fee_leg(m, m['yb'], n) for m in ts_g) if n else 0
                sup_hits.append((tag, e, len(ts_g), n, round(gross, 4), round(n * gross - fee, 4) if n else None, round(n * gross, 4)))
        complete = (size is not None and len(roster[e]) == size and len(g) == size and len(ts_g) == size)
        if not complete:
            continue
        ev_frames_complete[e] += 1
        sa = sum(m['ya'] for m in g)
        sb = sum(m['yb'] for m in g)
        sum_stats[e].append((sa, sb))
        for name, legs, gross in (
            ('BUY', [(m, 'a', m.get('yas') or 0) for m in g], 1.0 - sa),
            ('SELL', [(m, 'b', m.get('ybs') or 0) for m in g], sb - 1.0)):
            h2[(name, 'gross_pos')] += gross > 1e-12
            if gross > 1e-12:
                n = clip(legs)
                fee = sum(fee_leg(m, (m['ya'] if s == 'a' else m['yb']), n) for m, s, _ in legs) if n else 0
                h2_hits.append((tag, e, name, n, round(gross, 4), round(n * gross - fee, 4) if n else None, round(n * gross, 4)))

print()
print('H2 exclusive (mx==1) events seen live:', len(ev_frames_total), ' event-frames:', sum(ev_frames_total.values()))
print('   by family (series prefix): events live | events whose observed roster == declared size | event-frames live | COMPLETE event-frames | events with >=1 complete frame | min sum(ask) | max sum(bid) over complete frames')
fam = collections.defaultdict(lambda: {'ev': set(), 'full': set(), 'fr': 0, 'cf': 0, 'cev': set(), 'mina': [], 'maxb': [], 'size': None})
for e in ev_frames_total:
    ser = ev_series[e]
    k = 'KXAAAGASCD*' if ser.startswith('KXAAAGASCD') else ser
    r = fam[k]
    r['ev'].add(e)
    r['fr'] += ev_frames_total[e]
    r['cf'] += ev_frames_complete[e]
    sz = declared_size(ser)
    r['size'] = sz
    if sz is not None and len(roster[e]) == sz:
        r['full'].add(e)
    if ev_frames_complete[e]:
        r['cev'].add(e)
        r['mina'].append(min(x[0] for x in sum_stats[e]))
        r['maxb'].append(max(x[1] for x in sum_stats[e]))
for k in sorted(fam):
    r = fam[k]
    print('     %-18s declared %-4s events %3d | full roster %3d | event-frames %4d | complete %4d | events w/ complete %3d | min sum(ask) %s | max sum(bid) %s' % (
        k, r['size'], len(r['ev']), len(r['full']), r['fr'], r['cf'], len(r['cev']),
        ('%.3f' % min(r['mina'])) if r['mina'] else 'n/a', ('%.3f' % max(r['maxb'])) if r['maxb'] else 'n/a'))
tot_c = sum(ev_frames_complete.values())
print('   COMPLETE (event, frame) sets total:', tot_c, ' distinct events with >=1 complete frame:',
      len([e for e in ev_frames_complete if ev_frames_complete[e]]))
cnt = collections.Counter(); contig = 0; pairs_total = 0
for tag, ts, ms in frames:
    bs = sorted([m for m in ms if m['series'] == 'KXWTIW' and m.get('status') == 'active' and ts < m['close']], key=lambda m: m['strike']['floor'])
    if bs:
        cnt[len(bs)] += 1
        for i in range(len(bs) - 1):
            pairs_total += 1
            contig += abs(bs[i]['strike']['cap'] + 0.01 - bs[i + 1]['strike']['floor']) < TOL
print('   KXWTIW frames by number of bucket markets present (roster 5; true ladder is wider and has tails, none in ledger):', dict(sorted(cnt.items())),
      ' adjacent bucket pairs', pairs_total, 'contiguous', contig)
print('   H2 gross-positive complete-set observations: BUY(sum ask<1)', h2[('BUY', 'gross_pos')],
      ' SELL(sum bid>1)', h2[('SELL', 'gross_pos')])

# ---------- results ----------
def summarize(label, hits, nidx, netidx, eventidx):
    execu = [h for h in hits if h[nidx] >= 1]
    netpos = [h for h in execu if h[netidx] > 0]
    passing = [h for h in netpos if h[nidx] >= 10]
    cl = {(h[eventidx], h[0]) for h in passing}
    evs = {h[eventidx] for h in passing}
    print('%s: gross-positive %d | executable (N>=1) %d | net>0 after fees %d | net>0 with N>=10: %d' % (
        label, len(hits), len(execu), len(netpos), len(passing)))
    print('   distinct (event, frame) clusters among N>=10 net>0: %d ; distinct events: %d' % (len(cl), len(evs)))
    if netpos:
        best = max(netpos, key=lambda h: h[netidx])
        print('   largest single-frame net $: %.4f  %s' % (best[netidx], best))
    else:
        print('   largest single-frame net $ among executable hits (all negative):',
              max([h[netidx] for h in execu]) if execu else 'n/a (no executable gross-positive hit)')
    if execu:
        print('   largest single-frame GROSS $ before fees: %.4f' % max(h[6] for h in execu))
    return len(cl), len(evs), netpos

print()
print('=== RESULTS ===')
c1, e1, _ = summarize('H1 bucket-vs-threshold', h1_hits, 3, 5, 1)
c2, e2, np2 = summarize('H2 complete exclusive sets', h2_hits, 3, 5, 1)
print('   H2 hit tuple = (frame, event, side, N lots, gross per lot, net $ after fees (None if N=0), gross $ before fees)')
for h in [h for h in h2_hits if h[2] == 'BUY']:
    print('   h2 BUY hit', h)
sell = [h for h in h2_hits if h[2] == 'SELL' and h[3] >= 1]
print('   H2 SELL hits executable:', len(sell), ' by event:', dict(collections.Counter(h[1] for h in sell)))
if sell:
    print('   H2 SELL best gross $ (before fees): %.4f ; best net $: %.4f ; hit at max N: %s' % (
        max(h[6] for h in sell), max(h[5] for h in sell), max(sell, key=lambda h: (h[3], h[0]))))
print()
print('SUPPLEMENTARY (not in the pass bar): SELL on all two-sided markets of an exclusive event (no completeness needed)')
print('   event-frames with >=2 two-sided exclusive markets:', sum(ev_frames_exclusive.values()),
      ' sum(bid)>1 gross-positive:', sup_pos)
c3, e3, np3 = summarize('SUPP sell-subset', sup_hits, 3, 5, 1)
by_ev = collections.defaultdict(list)
for h in sup_hits:
    by_ev[h[1]].append(h)
for e in sorted(by_ev):
    v = by_ev[e]
    nets = [h[5] for h in v if h[5] is not None and h[3] >= 1]
    print('   %-28s gross-pos frames %d, executable %d, best net %s, max N %d, n distinct (set size) %s' % (
        e, len(v), len(nets), ('%.4f' % max(nets)) if nets else 'n/a', max(h[3] for h in v),
        sorted({h[2] for h in v})))
print()
cl = c1 + c2
print('PASS BAR (H1+H2): clusters %d (need >=3), events %d (need >=2)' % (c1 + c2, len({h[1] for h in h1_hits + h2_hits if h[3] >= 10 and h[5] and h[5] > 0})))
passed = (c1 + c2) >= 3 and len({h[1] for h in h1_hits + h2_hits if h[3] >= 10 and h[5] and h[5] > 0}) >= 2
print('VERDICT:', 'PASS' if passed else 'NULL (pass bar not met)')
