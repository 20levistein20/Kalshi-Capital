"""Scan EVERY frame in data/snaps for containment locks among AAA-settled contracts (national US gas, US diesel, TX gas).
A contract side set S_A subset of S_B  =>  buy B-side at its ask + complement-of-A side at its ask pays >= $1.
Classes: same_print_identical (both terminal, same date, same strike, different events), same_print_bracket,
within_event, path_dominance. Net of taker fees ceil(0.07*C*P*(1-P)) per leg (engine.fees.kalshi_fee).
Outputs scan_locks.json (all gross-positive hits and per-frame coverage) and prints a summary."""
import json, sys, collections, itertools, os
sys.path.insert(0, os.path.dirname(__file__))
from common import *

def sets(mk):
    """contract sides of a market as (polarity, kind-tag, date-or-window, strike)."""
    k = mk['kind']
    if k == 'T':
        return {'Y': ('Tgt', mk['date'], mk['strike']), 'N': ('Tle', mk['date'], mk['strike'])}
    if k == 'MAX':
        return {'Y': ('Mgt', (mk['wstart'], mk['date']), mk['strike']), 'N': ('Mle', (mk['wstart'], mk['date']), mk['strike'])}
    return {'Y': ('mlt', (mk['wstart'], mk['date']), mk['strike']), 'N': ('mge', (mk['wstart'], mk['date']), mk['strike'])}

def inwin(d, w): return w[0] <= d <= w[1]
def sub(w1, w2): return w2[0] <= w1[0] and w1[1] <= w2[1]

def contained(a, b):
    """is set a subset of set b (ties treated as impossible; returns (bool, tie_risk))."""
    ta, ca, xa = a; tb, cb, xb = b
    if ta == 'Tgt' and tb == 'Tgt': return (ca == cb and xa >= xb, False)
    if ta == 'Tle' and tb == 'Tle': return (ca == cb and xa <= xb, False)
    if ta == 'Tgt' and tb == 'Mgt': return (inwin(ca, cb) and xa >= xb, False)
    if ta == 'Mle' and tb == 'Tle': return (inwin(cb, ca) and xa <= xb, False)
    if ta == 'Mgt' and tb == 'Mgt': return (sub(ca, cb) and xa >= xb, False)
    if ta == 'Mle' and tb == 'Mle': return (sub(cb, ca) and xa <= xb, False)
    if ta == 'Tle' and tb == 'mlt': return (inwin(ca, cb) and xa <= xb, xa == xb)
    if ta == 'mge' and tb == 'Tgt': return (inwin(cb, ca) and xa >= xb, xa == xb)
    if ta == 'mlt' and tb == 'mlt': return (sub(ca, cb) and xa <= xb, False)
    if ta == 'mge' and tb == 'mge': return (sub(cb, ca) and xa >= xb, False)
    return (False, False)

def klass(mA, mB):
    if mA['ev'] == mB['ev']: return 'within_event'
    if mA['kind'] == 'T' and mB['kind'] == 'T' and mA['date'] == mB['date']:
        return 'same_print_identical' if mA['strike'] == mB['strike'] else 'same_print_bracket'
    return 'path_dominance'

def comp(s): return 'N' if s == 'Y' else 'Y'

def run(frames=None, out='scan_locks.json'):
    hits = []; cover = []; pairs = []; seen = set(); best = {}; nev = collections.Counter(); touch = collections.Counter(); near = collections.Counter(); bestnet = {}
    for path in (frames or FRAMES):
        d = load(path)
        if not d.get('ok', True): continue
        ms = [p for p in (parse(m) for m in d['markets']) if p]
        by = collections.defaultdict(list)
        for p in ms: by[(p['fuel'], p['geo'])].append(p)
        cv = collections.Counter(); cv['t'] = fts(path)
        for fam, L in by.items():
            for A in L:
                sA = sets(A)
                for B in L:
                    if A is B: continue
                    sB = sets(B)
                    for pa in 'YN':
                        for pb in 'YN':
                            ok, tie = contained(sA[pa], sB[pb])
                            if not ok: continue
                            k = klass(A, B)
                            # lock = buy B-side at ask and complement(A-side) at ask
                            legB = Side(B, pb).ask; legA = Side(A, comp(pa)).ask
                            if k in ('same_print_identical', 'same_print_bracket') and A['id'] < B['id'] and pa == 'Y' and pb == 'Y' and k == 'same_print_identical':
                                cv['ident_pairs_listed'] += 1
                                if A['yb'] is not None and A['ya'] is not None and B['yb'] is not None and B['ya'] is not None:
                                    cv['ident_pairs_2sided'] += 1
                                pairs.append(dict(t=fts(path), A=A['id'], B=B['id'], Ayb=A['yb'], Aya=A['ya'], Aybs=A['ybs'], Ayas=A['yas'],
                                                  Byb=B['yb'], Bya=B['ya'], Bybs=B['ybs'], Byas=B['yas']))
                            if legB[0] is None or legA[0] is None: continue
                            gross = 1 - legB[0] - legA[0]
                            nev[k] += 1
                            if abs(gross) < 1e-9: touch[k] += 1
                            if -0.0100001 <= gross < -1e-9: near[k] += 1
                            if k not in best or gross > best[k][0]:
                                best[k] = (round(gross, 4), fts(path), A['id'] + ':' + comp(pa), B['id'] + ':' + pb, legA, legB)
                            if gross <= 1e-9: continue
                            key = (fts(path), frozenset([(B['id'], pb), (A['id'], comp(pa))]))
                            if key in seen: continue
                            seen.add(key)
                            r = lock_net(legB[0], legB[1], B['fm'], legA[0], legA[1], A['fm'])
                            r2 = lock_net(legB[0], legB[1], B['fm'], legA[0], legA[1], A['fm'], cap_frac=0.5)
                            hits.append(dict(t=fts(path), cls=k, tie=tie, A=f"{A['id']}:{comp(pa)}", B=f"{B['id']}:{pb}",
                                             askA=legA[0], askB=legB[0], szA=legA[1], szB=legB[1], **{('r_'+kk): vv for kk, vv in (r or {}).items()},
                                             **{('h_'+kk): vv for kk, vv in (r2 or {}).items()}))
        cover.append(dict(cv))
    json.dump(dict(hits=hits, cover=cover, pairs=pairs, best=best, nev=dict(nev), touch=dict(touch), near=dict(near)), open(os.path.join(os.path.dirname(__file__), out), 'w'))
    print('touching (cost exactly $1.00):', dict(touch), ' within 1c short of a lock:', dict(near))
    return hits, cover, best, nev

if __name__ == '__main__':
    hits, cover, best, nev = run()
    print('pair evaluations by class', dict(nev)); print('best gross by class (incl. negative):'); [print('  ', k, v) for k, v in best.items()]
    print('frames', len(FRAMES), 'gross-positive hits', len(hits))
    c = collections.Counter(h['cls'] for h in hits); print(c)
    for cls in c:
        H = [h for h in hits if h['cls'] == cls]
        print('---', cls, 'hits', len(H), 'frames', len({h['t'] for h in H}), 'max gross', max(h['r_gross'] for h in H if 'r_gross' in h),
              'net>0 (full top):', sum(1 for h in H if h.get('r_net_best', -1) > 0), 'net_cap>0:', sum(1 for h in H if h.get('r_net_cap', -1) > 0))
