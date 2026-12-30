"""P7 Hormuz history, part (3): KXHORMUZWEEKLY vs KXHORMUZPEAK of the same week.
PEAK = the week's highest single-day count, so  W/7 <= PEAK <= W  (W = the week's count). Do the two ladders imply consistent centres,
is the gap g = m_P - m_W/7 >= 0, and does g predict either ladder's error? Plus the hard rung bounds P(W>7K) <= P(P>K) <= P(W>K).
Run: python3 -I research/notes/code/p7_hormuz_hist_wpeak.py > research/notes/code/p7_hormuz_hist_wpeak.out.txt   (deterministic)
Candle weeks and recorded weeks together for the moments (flagged); the executable-bound scan uses frames of both ladders at the same timestamp."""
import math
import statistics
import sys
sys.path.insert(0, '/home/claude/kalshi-capital/research/notes/code')
import p7_hormuz_hist_common as C

ev = C.load()
out = C.header('P7 Hormuz ladders on history, (3) WEEKLY vs PEAK', ev)
Wv = {e['event'].split('-')[1]: e for e in ev.values() if e['series'] == C.W}
Pv = {e['event'].split('-')[1]: e for e in ev.values() if e['series'] == C.P}
weeks = sorted(set(Wv) & set(Pv), key=lambda k: Wv[k]['close'])
out.append(f'weeks with both ladders: {len(weeks)} ({weeks[0]}..{weeks[-1]}); both prints known: ' + str(sum(1 for k in weeks if Wv[k]['print'] is not None and Pv[k]['print'] is not None)))

# realised relation
out += ['', '=== realised: print_P vs print_W/7 (logic: W/7 <= P <= W) ===', 'week    print_W print_P  W/7   P-W/7  ratio P/(W/7)  logic']
real = []
for k in weeks:
    w, p = Wv[k]['print'], Pv[k]['print']
    if w is None or p is None:
        out.append(f'{k}  {"n/a" if w is None else int(w):>5}  {"n/a" if p is None else int(p):>5}   (a print is missing)')
        continue
    ok = (p >= w / 7.0 - 1e-9) and (p <= w + 1e-9)
    real.append((k, w, p))
    out.append(f'{k}  {w:5.0f}  {p:5.0f}  {w/7:5.2f}  {p-w/7:+5.2f}   {p/(w/7):6.2f}       {"ok" if ok else "VIOLATED (data fault)"}')
if real:
    out.append(f'realised ratio P/(W/7): mean {statistics.fmean([p/(w/7) for _, w, p in real]):.2f}, median {statistics.median([p/(w/7) for _, w, p in real]):.2f}, min {min(p/(w/7) for _, w, p in real):.2f}, max {max(p/(w/7) for _, w, p in real):.2f}  (n {len(real)})')

# implied centres
out += ['', '=== implied centres: g = m_P - m_W/7 (must be >= 0); both ladders from the frame at h ===',
        'h    n   mean g   share g<0   min g   max g  | mean ratio m_P/(m_W/7)  realised ratio (same weeks)  | n with prints  r(g,eW)  t   rho(g,eW)  | r(g,eP)  t   rho(g,eP)']
flag = {}
detail = {}
for h in C.HORIZONS:
    rows = []
    for k in weeks:
        pw, pp = C.pick(Wv[k], h), C.pick(Pv[k], h)
        if not pw or not pp:
            continue
        mw, mp = C.moments(C.mids_of(pw[2])), C.moments(C.mids_of(pp[2]))
        if not mw or not mp:
            continue
        rows.append((k, mw['mean'], mp['mean'], Wv[k]['print'], Pv[k]['print']))
    detail[h] = rows
    if not rows:
        continue
    g = [mp - mw / 7.0 for _, mw, mp, _, _ in rows]
    ratio = [mp / (mw / 7.0) for _, mw, mp, _, _ in rows]
    pr = [(k, mw, mp, w, p) for k, mw, mp, w, p in rows if w is not None and p is not None]
    realr = [p / (w / 7.0) for _, _, _, w, p in pr]
    gg = [mp - mw / 7.0 for _, mw, mp, _, _ in pr]
    eW = [w - mw for _, mw, mp, w, p in pr]
    eP = [p - mp for _, mw, mp, w, p in pr]
    rW, rP = C.pearson(gg, eW), C.pearson(gg, eP)
    sW = C.pearson(C.ranks(gg), C.ranks(eW)) if len(pr) > 2 else None
    sP = C.pearson(C.ranks(gg), C.ranks(eP)) if len(pr) > 2 else None
    tW, tP = C.rt(rW, len(pr)), C.rt(rP, len(pr))
    flag[h] = (len(pr), tW, tP)
    out.append(f'{h:3d} {len(rows):3d}  {statistics.fmean(g):+6.2f}   {sum(1 for v in g if v < 0)/len(g):6.2f}   {min(g):+6.2f} {max(g):+6.2f} | {statistics.fmean(ratio):6.2f}                    '
               f'{(statistics.fmean(realr) if realr else float("nan")):6.2f}                      | {len(pr):3d}   {C.fmt(rW,2,True):>6} {C.fmt(tW,2,True):>6} {C.fmt(sW,2,True):>6}  | {C.fmt(rP,2,True):>6} {C.fmt(tP,2,True):>6} {C.fmt(sP,2,True):>6}')
out += ['', 'per week at 24 h: week  m_W  m_W/7  m_P   g    print_W print_P  eW=printW-mW  eP=printP-mP']
for k, mw, mp, w, p in detail.get(24, []):
    out.append(f'  {k}  {mw:6.2f} {mw/7:6.2f} {mp:6.2f} {mp-mw/7:+6.2f}   ' + (f'{w:5.0f} {p:5.0f}  {w-mw:+7.2f}  {p-mp:+7.2f}' if w is not None and p is not None else 'print missing'))
out += ['', 'pre-registered flag: g predicts an error only if |t| >= 3 at two or more horizons with >= 12 weeks: ' +
        ('FLAGGED' if sum(1 for h, (n, a, b) in flag.items() if n >= 12 and ((a is not None and abs(a) >= 3) or (b is not None and abs(b) >= 3))) >= 2 else 'not flagged'),
        'n by horizon (weeks with both prints and frames): ' + ', '.join(f'{h}h:{flag[h][0]}' for h in flag)]

# hard bounds on rungs
out += ['', '=== hard rung bounds: P(W>7K) <= P(P>K) <= P(W>K), same timestamp, hourly candle closes + recorded frames ===',
        'executable: buy YES(W>K) at ask + NO(P>K) at 1-bid locks 1 if bid_P(K) > ask_W(K);  buy YES(P>K) + NO(W>7K) locks 1 if bid_W(7K) > ask_P(K). Profit = locked gain - taker fees on both legs.',
        'candle quotes are closing quotes of different markets in the same hour and size 0: a count here is not a fill.']
n_pairs = {'A': 0, 'B': 0}
n_viol_mid = {'A': 0, 'B': 0}
n_viol_exec = {'A': 0, 'B': 0}
net_pos = {'A': 0, 'B': 0}
best = {'A': (None, None), 'B': (None, None)}
wk_viol = {'A': set(), 'B': set()}
for k in weeks:
    ew, ep = Wv[k], Pv[k]
    fw = {ts: d for ts, src, d in ew['frames']}
    for ts, src, dp in ep['frames']:
        dw = fw.get(ts)
        if dw is None:
            continue
        hh = (ep['close'] - ts) / 3600.0
        if hh < 0:
            continue
        for K, xp in dp.items():
            # A: P>K <= W>K
            xw = dw.get(K)
            if xw is not None and None not in (xp[0], xp[1], xw[0], xw[1]) and 0 < xp[0] < xp[1] and 0 < xw[0] < xw[1]:
                n_pairs['A'] += 1
                if (xp[0] + xp[1]) / 2 > (xw[0] + xw[1]) / 2:
                    n_viol_mid['A'] += 1
                if xp[0] > xw[1]:
                    n_viol_exec['A'] += 1
                    prof = (xp[0] - xw[1] - C.fee(xw[1]) - C.fee(1 - xp[0])) * 100
                    if prof > 0:
                        net_pos['A'] += 1
                        wk_viol['A'].add(k)
                    if best['A'][0] is None or prof > best['A'][0]:
                        best['A'] = (prof, (k, round(hh, 1), K))
            # B: W>7K <= P>K
            xw7 = dw.get(7 * K)
            if xw7 is not None and None not in (xp[0], xp[1], xw7[0], xw7[1]) and 0 < xp[0] < xp[1] and 0 < xw7[0] < xw7[1]:
                n_pairs['B'] += 1
                if (xw7[0] + xw7[1]) / 2 > (xp[0] + xp[1]) / 2:
                    n_viol_mid['B'] += 1
                if xw7[0] > xp[1]:
                    n_viol_exec['B'] += 1
                    prof = (xw7[0] - xp[1] - C.fee(xp[1]) - C.fee(1 - xw7[0])) * 100
                    if prof > 0:
                        net_pos['B'] += 1
                        wk_viol['B'].add(k)
                    if best['B'][0] is None or prof > best['B'][0]:
                        best['B'] = (prof, (k, round(hh, 1), K))
for key, nm in (('A', 'P(P>K) <= P(W>K)  [same K]'), ('B', 'P(W>7K) <= P(P>K)')):
    out.append(f'{nm}: rung-frame pairs with both sides quoted {n_pairs[key]}; mid violations {n_viol_mid[key]}; executable (bid above ask) {n_viol_exec[key]}; '
               f'of which positive after fees {net_pos[key]} in {len(wk_viol[key])} weeks; best locked profit ' + ('none (no executable violation)' if best[key][0] is None else f'{best[key][0]:+.2f}c at {best[key][1]}'))
print('\n'.join(out))
