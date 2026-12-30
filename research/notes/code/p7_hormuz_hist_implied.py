"""P7 Hormuz history, part (1): the ladder-implied mean and sd from rung mids at 168/120/72/48/24/6 h before the close, against the print.
Run: python3 -I research/notes/code/p7_hormuz_hist_implied.py > research/notes/code/p7_hormuz_hist_implied.out.txt   (deterministic, no clock, no random)
Pre-registration: research/notes/p7-hormuz-history-2026-12-30.prereg.txt (sha256 printed). Weeks with print None are excluded and counted."""
import math
import statistics
import sys
sys.path.insert(0, '/home/claude/kalshi-capital/research/notes/code')
import p7_hormuz_hist_common as C

ev = C.load()
out = C.header('P7 Hormuz ladders on history, (1) implied mean and sd vs the print', ev)
out.append('implied mean/sd: S(K)=P(X>K) from rung mids, PAV non-increasing, linear between rungs; left wing uniform 0..lo, right wing uniform hi+1..hi+ceil((hi-lo)/2).')
out.append('frame rule: newest frame with time to the close in [h-0.5, h+0.5] h; a week-frame needs >=4 rungs bracketing 0.5.')
_bad = _n = 0
for _e in ev.values():
    if _e['print'] is None or _e['series'] == C.M:
        continue
    for _K, _r in _e['res'].items():
        _n += 1
        _bad += int((_e['print'] > _K) != (_r == 1.0))
out.append(f'consistency of the print with the rung results (print > K iff the rung paid YES): {_n} rungs of the weeks with a print, {_bad} inconsistent')
res = {}                      # (series, h) -> list of dict
drops = {}
for s in (C.W, C.P):
    es = sorted([e for e in ev.values() if e['series'] == s], key=lambda e: e['close'])
    for e in es:
        for h in C.HORIZONS:
            pk = C.pick(e, h)
            if pk is None:
                drops[(s, h, 'no frame')] = drops.get((s, h, 'no frame'), 0) + 1
                continue
            mids = C.mids_of(pk[2])
            mo = C.moments(mids)
            if mo is None:
                drops[(s, h, 'ladder unusable')] = drops.get((s, h, 'ladder unusable'), 0) + 1
                continue
            res.setdefault((s, h), []).append({'e': e, 'mo': mo, 'ts': pk[0], 'src': pk[1], 'hh': (e['close'] - pk[0]) / 3600.0})

for s in (C.W, C.P):
    es = sorted([e for e in ev.values() if e['series'] == s], key=lambda e: e['close'])
    out += ['', f'--- {s}: implied mean per week (m) and error m - print, by hours to close ---',
            'week      src     print  | ' + ' | '.join(f'{h:>3}h m   err' for h in C.HORIZONS)]
    for e in es:
        row = []
        for h in C.HORIZONS:
            r = [x for x in res.get((s, h), []) if x['e'] is e]
            if not r:
                row.append(f'{"--":>6} {"--":>6}')
            else:
                m = r[0]['mo']['mean']
                row.append(f'{m:6.2f} ' + (f'{m - e["print"]:+6.2f}' if e['print'] is not None else '  n/a '))
        out.append(f'{e["event"][-6:]}  {e["src"]:6s} {"n/a" if e["print"] is None else format(e["print"], "5.0f"):>5}  | ' + ' | '.join(row))
    # sd table
    out += ['', f'--- {s}: implied sd per week by hours to close ---', 'week      | ' + ' | '.join(f'{h:>4}h' for h in C.HORIZONS)]
    for e in es:
        row = []
        for h in C.HORIZONS:
            r = [x for x in res.get((s, h), []) if x['e'] is e]
            row.append(f'{r[0]["mo"]["sd"]:5.2f}' if r else '   --')
        out.append(f'{e["event"][-6:]}  | ' + ' | '.join(row))

out += ['', '=== (1) summary by series and horizon (weeks with a print; err = implied mean - print) ===',
        'series           h    n  bias   t(bias)  RMSE   MAE  | meanz  sdz   |z|>1 |z|>2  PIT-mean | wing L/R mass | bias[right wing hi+1] bias[hi+(hi-lo)] | candle-only n bias | 1st half bias 2nd half bias']
flags = {}
for s in (C.W, C.P):
    for h in C.HORIZONS:
        r = [x for x in res.get((s, h), []) if x['e']['print'] is not None]
        if not r:
            continue
        err = [x['mo']['mean'] - x['e']['print'] for x in r]
        z = [(x['e']['print'] - x['mo']['mean']) / x['mo']['sd'] for x in r if x['mo']['sd'] > 0]
        pit = [C.mid_pit(x['mo']['pmf'], x['e']['print']) for x in r]
        n = len(r)
        bias = statistics.fmean(err)
        t = C.tstat(err)
        rmse = math.sqrt(statistics.fmean([v * v for v in err]))
        mae = statistics.fmean([abs(v) for v in err])
        mz = statistics.fmean(z)
        sz = statistics.stdev(z) if len(z) > 1 else None
        s1 = sum(1 for v in z if abs(v) > 1) / len(z)
        s2 = sum(1 for v in z if abs(v) > 2) / len(z)
        lm = statistics.fmean([x['mo']['left'] for x in r])
        rm = statistics.fmean([x['mo']['right'] for x in r])
        ba = statistics.fmean([x['mo']['mean_a'] - x['e']['print'] for x in r])
        bb = statistics.fmean([x['mo']['mean_b'] - x['e']['print'] for x in r])
        cr = [x for x in r if x['src'] == 'candle']
        cb = statistics.fmean([x['mo']['mean'] - x['e']['print'] for x in cr]) if cr else None
        k = n // 2
        b1 = statistics.fmean(err[:k]) if k else None
        b2 = statistics.fmean(err[k:]) if n - k else None
        flags[(s, h)] = (n, bias, t, sz, mz)
        out.append(f'{s:16s} {h:3d} {n:3d} {bias:+6.2f} {C.fmt(t, 2, True):>7} {rmse:5.2f} {mae:5.2f} | {mz:+5.2f} {C.fmt(sz, 2):>5} '
                   f'{s1:5.2f} {s2:5.2f} {statistics.fmean(pit):6.3f}   | {lm:.3f}/{rm:.3f} | {ba:+6.2f} {bb:+6.2f} | {len(cr):2d} {C.fmt(cb, 2, True):>6} | {C.fmt(b1, 2, True):>6} {C.fmt(b2, 2, True):>6}')
out += ['', 'dropped week-frames (series, horizon, reason): ' + '; '.join(f'{k}={v}' for k, v in sorted(drops.items())) if drops else 'dropped week-frames: none']
# unscored (print None) weeks: still show how many weeks have a usable ladder
for s in (C.W, C.P):
    nn = [e for e in ev.values() if e['series'] == s and e['print'] is None]
    out.append(f'{s}: {len(nn)} weeks without a print excluded from the table: ' + ', '.join(sorted(e['event'][-6:] for e in nn)))

# POST-HOC sensitivity (NOT pre-registered; labelled so): weeks whose print is None still carry their rung results, which bracket the print:
# res(K)=1 means print > K, res(K)=0 means print <= K, so print in [a, b], a = max{K: res=1}+1 (0 if none), b = min{K: res=0} (inf if none).
out += ['', '=== POST-HOC sensitivity: the weeks with print None, bracketed by their own rung results (not part of the pre-registered table above) ===']
def bracket(e):
    ks = sorted(e['res'])
    yes = [k for k in ks if e['res'][k] == 1.0]
    no = [k for k in ks if e['res'][k] == 0.0]
    return (max(yes) + 1 if yes else 0.0), (min(no) if no else float('inf'))
for s in (C.W, C.P):
    cen = sorted([e for e in ev.values() if e['series'] == s and e['print'] is None], key=lambda e: e['close'])
    out.append(f'{s}: ' + '; '.join(f'{e["event"][-6:]} print in [{bracket(e)[0]:.0f}, {bracket(e)[1]:.0f}]' for e in cen))
out.append('series           h   n(all)  bias_near  RMSE_near  stdz_near | bias_mid(finite brackets only)  RMSE_mid  stdz_mid   [near = nearest print inside the bracket to the ladder mean: a LOWER bound on every error]')
for s in (C.W, C.P):
    for h in C.HORIZONS:
        r = res.get((s, h), [])
        if not r:
            continue
        en, zn, em, zm = [], [], [], []
        for x in r:
            e = x['e']
            m, sd = x['mo']['mean'], x['mo']['sd']
            if e['print'] is not None:
                p_near = p_mid = e['print']
            else:
                a, b = bracket(e)
                p_near = min(max(m, a), b)
                p_mid = (a + b) / 2.0 if b != float('inf') else None
            en.append(m - p_near)
            zn.append((p_near - m) / sd)
            if p_mid is not None:
                em.append(m - p_mid)
                zm.append((p_mid - m) / sd)
        rm = f'{statistics.fmean(em):+6.2f} {math.sqrt(statistics.fmean([v * v for v in em])):6.2f} {statistics.stdev(zm):6.2f} (n {len(em)})' if len(em) > 2 else 'n/a'
        out.append(f'{s:16s} {h:3d} {len(r):4d}   {statistics.fmean(en):+7.2f}   {math.sqrt(statistics.fmean([v * v for v in en])):7.2f}   {statistics.stdev(zn):7.2f}  | {rm}')

# POST-HOC robustness: is the width result a quote-noise artefact? Re-fit using only rungs whose quoted spread is <= 5c / 3c / 2c (missing side read as in rung_mid).
out += ['', '=== POST-HOC robustness of the width test to wide-spread rungs (weeks with a print; z = (print - m)/sd) ===',
        'series           maxspread  h   n   std z   mean z   mean implied sd   RMSE of m']
for s in (C.W, C.P):
    for maxsp in (0.05, 0.03, 0.02):
        for h in (72, 24, 6):
            zs, sds, er = [], [], []
            for e in sorted([x for x in ev.values() if x['series'] == s and x['print'] is not None], key=lambda x: x['close']):
                pk = C.pick(e, h)
                if not pk:
                    continue
                mids = {}
                for K, x in pk[2].items():
                    m = C.rung_mid(x[0], x[1])
                    if m is None:
                        continue
                    yb = 0.0 if x[0] is None else x[0]
                    ya = 1.0 if x[1] is None else x[1]
                    if ya - yb <= maxsp + 1e-9:
                        mids[K] = m
                mo = C.moments(mids)
                if mo:
                    zs.append((e['print'] - mo['mean']) / mo['sd'])
                    sds.append(mo['sd'])
                    er.append(mo['mean'] - e['print'])
            if len(zs) > 2:
                out.append(f'{s:16s} {maxsp*100:4.0f}c     {h:3d} {len(zs):3d}  {statistics.stdev(zs):6.2f}  {statistics.fmean(zs):+6.2f}   {statistics.fmean(sds):8.2f}        {math.sqrt(statistics.fmean([v*v for v in er])):6.2f}')

# base rate for the open freeze KXHORMUZWEEKLY-27JAN03 (research/notes/p7-hormuz-census-freeze-2026-12-29.md: |err| <= 1.5 at 24 h and 6 h vs >= 3 at 24 h)
out += ['', '=== base rate for the open 27JAN03 freeze rule (weeks with a print; err = implied mean - print) ===']
for s in (C.W,):
    r24 = {x['e']['event']: x['mo']['mean'] - x['e']['print'] for x in res.get((s, 24), []) if x['e']['print'] is not None}
    r6 = {x['e']['event']: x['mo']['mean'] - x['e']['print'] for x in res.get((s, 6), []) if x['e']['print'] is not None}
    both = sorted(set(r24) & set(r6))
    out.append(f'{s}: weeks with both a 24 h and a 6 h reading and a print: {len(both)}; |err| <= 1.5 at both: {sum(1 for k in both if abs(r24[k]) <= 1.5 and abs(r6[k]) <= 1.5)}; '
               f'|err| <= 1.5 at 24 h: {sum(1 for k in r24 if abs(r24[k]) <= 1.5)} of {len(r24)}; |err| >= 3 at 24 h: {sum(1 for k in r24 if abs(r24[k]) >= 3)} of {len(r24)}; '
               f'|err| >= 3 at 6 h: {sum(1 for k in r6 if abs(r6[k]) >= 3)} of {len(r6)}')

# reading rules (pre-registered)
out += ['', '=== pre-registered reading rules ===']
for s in (C.W, C.P):
    thr = 1.0 if s == C.W else 0.5
    hs = list(C.HORIZONS)
    biased = []
    for a, b in zip(hs, hs[1:]):
        fa, fb = flags.get((s, a)), flags.get((s, b))
        if fa and fb and fa[2] is not None and fb[2] is not None and abs(fa[2]) >= 3 and abs(fb[2]) >= 3 and abs(fa[1]) >= thr and abs(fb[1]) >= thr:
            biased.append((a, b))
    nar = [h for h in hs if flags.get((s, h)) and flags[(s, h)][0] >= 12 and flags[(s, h)][3] is not None and flags[(s, h)][3] >= 1.5]
    wid = [h for h in hs if flags.get((s, h)) and flags[(s, h)][0] >= 12 and flags[(s, h)][3] is not None and flags[(s, h)][3] <= 0.6]
    out.append(f'{s}: BIASED adjacent horizon pairs {biased or "none"}; TOO NARROW at {nar} ({"YES" if len(nar) >= 3 else "no"}); TOO WIDE at {wid} ({"YES" if len(wid) >= 3 else "no"}) '
               f'[bias bars: |t|>=3 and |bias|>={thr}; narrow std z>=1.5, wide std z<=0.6, >=3 of 6 horizons, n>=12]')
print('\n'.join(out))
