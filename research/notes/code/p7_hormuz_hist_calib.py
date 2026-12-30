"""P7 Hormuz history, part (2): calibration by price band, the twelve pre-registered claim cells, net of the taker fee 0.07*p*(1-p), clustered by WEEK
(nested rungs of a week are one bet). Independent of scripts/cell.py (p7_hormuz_hist_cells.py runs that and compares).
Run: python3 -I research/notes/code/p7_hormuz_hist_calib.py > research/notes/code/p7_hormuz_hist_calib.out.txt   (deterministic)
Data: hourly CANDLE closing bid/ask (sizes 0) for the headline; recorded weeks (26DEC20, 26DEC27) reported apart, never pooled with candles.
Rung rule as scripts/cell.py: 0 < yb < ya < 1 (both sides quoted), spread <= 5c, 'greater' rungs, YES-mid band [lo, hi)."""
import math
import statistics
import sys
sys.path.insert(0, '/home/claude/kalshi-capital/research/notes/code')
import p7_hormuz_hist_common as C

ev = C.load()
out = C.header('P7 Hormuz ladders on history, (2) calibration by price band and the twelve claim cells', ev)
HS = (72, 24, 6)
CLAIM = [(s, side, band, h) for s in (C.W, C.P) for (side, band) in (('yes', (3, 15)), ('yes', (85, 97))) for h in HS]
assert len(CLAIM) == 12
GRID_BANDS = [(1, 3), (3, 15), (15, 35), (35, 65), (65, 85), (85, 97), (97, 99)]
MAXSP = 5.0


def week_rows(e, h, ge=False):
    """[(yb, ya, pay, K)] usable rungs of event e at the frame for horizon h (rung rule of cell.py). None if no frame."""
    pk = C.pick(e, h)
    if pk is None:
        return None
    rows = []
    for K, x in sorted(pk[2].items()):
        yb, ya = x[0], x[1]
        if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
            continue
        if round((ya - yb) * 100, 6) > MAXSP + 1e-9:
            continue
        pay = e['res'].get(K)
        if pay is None:
            continue
        rows.append((yb, ya, pay, K))
    return rows


def cell_weeks(series, side, band, h, src):
    """per-week results of one cell: list of dicts in close order. src 'candle' or 'rec'."""
    lo, hi = band
    res = []
    for e in sorted((x for x in ev.values() if x['series'] == series and ((x['src'] != 'rec') == (src == 'candle'))), key=lambda x: x['close']):
        rows = week_rows(e, h)
        if not rows:
            continue
        nets, mids, hits, prices = [], [], [], []
        for yb, ya, pay, K in rows:
            mid = (yb + ya) * 50.0
            if not lo - 1e-9 <= mid < hi - 1e-9:
                continue
            if side == 'yes':
                px, win = ya, pay
            else:
                px, win = 1.0 - yb, 1.0 - pay
            nets.append((win - px - C.fee(px)) * 100.0)
            mids.append(mid)
            hits.append(pay)
            prices.append(px + C.fee(px))
        if nets:
            res.append({'e': e, 'net': statistics.fmean(nets), 'rungs': len(nets), 'mid': statistics.fmean(mids),
                        'hit': statistics.fmean(hits), 'cost': statistics.fmean(prices),
                        'won': statistics.fmean([(1.0 if (win_ > 0) else 0.0) for win_ in [(h_ if side == 'yes' else 1 - h_) for h_ in hits]])})
    return res


def summarize(weeks):
    v = [w['net'] for w in weeks]
    n = len(v)
    if n == 0:
        return {'n': 0}
    mean = statistics.fmean(v)
    t = C.tstat(v)
    k = n // 2
    h1 = statistics.fmean(v[:k]) if k else None
    h2 = statistics.fmean(v[k:]) if n - k else None
    lost = sum(1 for x in v if x < 0)
    rungs = sum(w['rungs'] for w in weeks)
    won = sum(w['won'] * w['rungs'] for w in weeks) / rungs
    cost = sum(w['cost'] * w['rungs'] for w in weeks) / rungs
    return {'n': n, 'mean': mean, 't': t, 'h1': h1, 'h2': h2, 'lost': lost, 'rungs': rungs, 'worst': min(v), 'best': max(v),
            'won': won, 'be_win': cost, 'mid': statistics.fmean([w['mid'] for w in weeks]),
            'bound': (1 - 0.05 ** (1.0 / n)) if lost == 0 else None, 'sd': statistics.stdev(v) if n > 1 else None}


def verdict(st):
    """pre-registered: HOLDS n>=20, mean>0, t>=3.2, both halves>0; NULL mean<=0 (n>=8) or (n>=12 and t<1.0); UNPROVEN otherwise."""
    if st['n'] == 0:
        return 'no weeks'
    if st['n'] >= 20 and st['mean'] > 0 and st['t'] is not None and st['t'] >= 3.2 and st['h1'] > 0 and st['h2'] > 0:
        return 'HOLDS'
    if st['n'] >= 8 and st['mean'] <= 0:
        return 'NULL'
    if st['n'] >= 12 and (st['t'] is None or st['t'] < 1.0):
        return 'NULL'
    return 'UNPROVEN'


out += ['', '=== claim cells (pre-registered, 12; --tried 12) : buy YES at the ask, rungs with YES mid in the band, spread <= 5c, hold to the print ===',
        'n = candle WEEKS with a rung in the band at the frame; net in cents per contract after 0.07*p*(1-p); lost = weeks with a negative mean; won = rung-level YES win share; be = break-even win share (price + fee)',
        'cell                               n  rungs  mid    won   be     net/wk   t     sd    lost  worst   best  | 1st half 2nd half | 95% bound weekly loss rate | verdict']
claims = {}
for (s, side, band, h) in CLAIM:
    wk = cell_weeks(s, side, band, h, 'candle')
    st = summarize(wk)
    claims[(s, side, band, h)] = (wk, st)
    nm = f'{s[5:]:8s} {"LS-YES" if band == (3, 15) else "FAV-YES"} {band[0]}-{band[1]}c h{h}'
    if st['n'] == 0:
        out.append(f'{nm:34s} 0 weeks')
        continue
    out.append(f'{nm:34s} {st["n"]:2d} {st["rungs"]:5d} {st["mid"]:5.1f} {st["won"]:.3f} {st["be_win"]:.3f} {st["mean"]:+8.2f} {C.fmt(st["t"], 2, True):>6} {C.fmt(st["sd"], 1):>5} '
               f'{st["lost"]:3d}/{st["n"]:<2d} {st["worst"]:+7.1f} {st["best"]:+7.1f} | {C.fmt(st["h1"], 2, True):>7} {C.fmt(st["h2"], 2, True):>7} | '
               f'{"n/a (lost %d)" % st["lost"] if st["bound"] is None else format(st["bound"], ".3f")} | {verdict(st)}')
out.append('')
out.append('per-week detail of every claim cell (candle weeks): week, rungs in band, mean YES mid (c), YES win share, net (c)')
for key, (wk, st) in claims.items():
    s, side, band, h = key
    out.append(f'  [{s[5:]} {"LS-YES" if band == (3, 15) else "FAV-YES"} {band[0]}-{band[1]} h{h}] ' + '; '.join(f'{w["e"]["event"][-6:]} {w["rungs"]}x {w["mid"]:.0f}c {w["hit"]:.2f} {w["net"]:+.1f}' for w in wk))
out.append('')
out.append('recorded weeks (real quotes, 30-min frames; separate, never pooled with candles): net per contract in cents')
for key in CLAIM:
    s, side, band, h = key
    wk = cell_weeks(s, side, band, h, 'rec')
    out.append(f'  [{s[5:]} {"LS-YES" if band == (3, 15) else "FAV-YES"} {band[0]}-{band[1]} h{h}] ' + ('; '.join(f'{w["e"]["event"][-6:]} {w["rungs"]}x {w["mid"]:.0f}c {w["net"]:+.1f}' for w in wk) if wk else 'no week'))

# POST-HOC (descriptive, not a verdict input): how much of each claim cell is its single best week?
out += ['', '=== POST-HOC: each claim cell without its single best week (descriptive; the pre-registered verdict above is unchanged) ===',
        'cell                               n   best week           its net   mean without it   t without it']
for key, (wk, st) in claims.items():
    s_, side_, band_, h_ = key
    if not wk:
        continue
    b = max(wk, key=lambda w: w['net'])
    rest = [w['net'] for w in wk if w is not b]
    nm = f'{s_[5:]:8s} {"LS-YES" if band_ == (3, 15) else "FAV-YES"} {band_[0]}-{band_[1]}c h{h_}'
    out.append(f'{nm:34s} {len(wk):2d}  {b["e"]["event"][-6:]:8s} {b["net"]:+9.1f}   {statistics.fmean(rest):+10.2f}        {C.fmt(C.tstat(rest), 2, True):>6}')
out.append('')

# mirror (buy NO) of each claim cell, for the reader: not a claim
out += ['', '=== mirror cells (buy NO on the same rungs; NOT claim cells, printed because a width error pays on both sides) ===',
        'cell                               n  rungs  net/wk   t    lost']
for (s, side, band, h) in CLAIM:
    wk = cell_weeks(s, 'no', band, h, 'candle')
    st = summarize(wk)
    if st['n']:
        out.append(f'{s[5:]:8s} NO on YES {band[0]}-{band[1]}c h{h:<3d}        {st["n"]:2d} {st["rungs"]:5d} {st["mean"]:+8.2f} {C.fmt(st["t"], 2, True):>6} {st["lost"]:3d}/{st["n"]}')

# descriptive grid
out += ['', '=== DESCRIPTIVE calibration grid (not a claim source; 84 cells W,P): YES-mid band x side x horizon, candle weeks ===',
        'series  h   band    side  n   rungs  mean mid   YES freq | net/wk    t    lost']
for s in (C.W, C.P):
    for h in HS:
        for band in GRID_BANDS:
            for side in ('yes', 'no'):
                wk = cell_weeks(s, side, band, h, 'candle')
                st = summarize(wk)
                if not st['n']:
                    out.append(f'{s[5:9]:6s} {h:3d} {band[0]:2d}-{band[1]:<3d}  {side:3s}   0')
                    continue
                yesf = sum(w['hit'] * w['rungs'] for w in wk) / st['rungs']
                out.append(f'{s[5:9]:6s} {h:3d} {band[0]:2d}-{band[1]:<3d}  {side:3s} {st["n"]:3d} {st["rungs"]:5d} {st["mid"]:7.1f}c  {yesf:7.3f}  | {st["mean"]:+8.2f} {C.fmt(st["t"], 2, True):>6} {st["lost"]:3d}')

# M ladder (at least K; own closes), descriptive only
out += ['', '=== KXMAXSHIPSHORMUZ (monthly max, "at least K", rungs close at their own times; 5 candled months): DESCRIPTIVE, unproven by construction ===',
        'h   band    side  months  rungs  mean mid  YES freq  net/rung-mean']
mev = sorted([e for e in ev.values() if e['series'] == C.M], key=lambda e: e['close'])
out.append('months used: ' + ', '.join(f'{e["event"][-6:]}({e["day"]})' for e in mev))
for h in HS:
    for band in GRID_BANDS:
        for side in ('yes', 'no'):
            lo, hi = band
            wks = []
            for e in mev:
                nets, mids, hits = [], [], []
                for K in sorted(e['rclose']):
                    pk = C.pick_rung(e, K, h)
                    if pk is None:
                        continue
                    yb, ya = pk[2][0], pk[2][1]
                    pay = e['res'].get(K)
                    if pay is None or yb is None or ya is None or not 0.0 < yb < ya < 1.0 or (ya - yb) * 100 > MAXSP + 1e-9:
                        continue
                    mid = (yb + ya) * 50
                    if not lo <= mid < hi:
                        continue
                    px, win = (ya, pay) if side == 'yes' else (1 - yb, 1 - pay)
                    nets.append((win - px - C.fee(px)) * 100)
                    mids.append(mid)
                    hits.append(pay)
                if nets:
                    wks.append((statistics.fmean(nets), len(nets), statistics.fmean(mids), statistics.fmean(hits)))
            if wks:
                out.append(f'{h:3d} {band[0]:2d}-{band[1]:<3d}  {side:3s}  {len(wks):4d}  {sum(w[1] for w in wks):5d}  {statistics.fmean([w[2] for w in wks]):7.1f}c  '
                           f'{sum(w[3] * w[1] for w in wks) / sum(w[1] for w in wks):7.3f}  {statistics.fmean([w[0] for w in wks]):+8.2f}')
import json
claims_json = {f'{s[5:]}|{side}|{band[0]}-{band[1]}|{h}': {k: (round(v, 6) if isinstance(v, float) else v) for k, v in st.items() if k in ('n', 'mean', 't', 'h1', 'h2', 'lost', 'rungs')}
               for (s, side, band, h), (wk, st) in claims.items()}
with open('/home/claude/kalshi-capital/research/notes/code/p7_hormuz_hist_calib.claims.json', 'w') as f:
    json.dump(claims_json, f, indent=1, sort_keys=True)
print('\n'.join(out))
