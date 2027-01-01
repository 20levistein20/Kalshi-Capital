#!/usr/bin/env python3
"""P8: why and when the KXDIESELD 'buy NO on YES mid 10-25c, 1.5-2.5 h before the close' cell stopped existing.

Run from the repo root:   python3 -I research/notes/code/p8-dieseld-shoulder-vanished-2027-01-01.py
Read-only, default readers only (markets closing on or after the hold-out boundary, 2026-08-22); prints markdown to
stdout and writes nothing. It never passes holdout= to a reader, never calls panel.set_holdout and never opens
data/meta/panel/history/ itself. The cell is scored with scripts/cell.py's own functions (collect, events_of,
pooled, stats), so the overall row must read +10.38c / t 4.08 / 40 close days (checked at the top of the output).

Sources (never mixed in one number):
  candles  panel.history_frames: Kalshi's hourly candle CLOSES, one frame an hour, sizes unknown. KXDIESELD closes at
           04:59Z (winter) / 05:59Z (summer), so the frame 1.98 h before the close is the only one in the 1.5-2.5 h window.
           A candle frame lists only rungs that HAVE a candle row: a rung that never traded is absent. Rung counts of
           this source are therefore "rungs with a candle", not "rungs listed".
  books    panel.frames(fine=True): the engine's own recorded books (about 45-minute full frames from 2026-12-19, plus
           two-minute near-close frames from 2026-12-27). Rung counts are the markets the engine saw.
"""
import calendar
import math
import pathlib
import statistics
import sys
import time
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, '.')
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

from engine import panel          # noqa: E402
import cell                       # noqa: E402  (scripts/cell.py: the fund's own scoring)

DATA = str(ROOT / 'data')
SERIES = 'KXDIESELD'
WIN = (1.5, 2.5)                  # hours before the close, the cell's window
BAND = (10.0, 25.0)               # YES mid, cents, low inclusive
MAXSPR = 5.0
H_REF = 1.98                      # the candle frame's distance to the close: the like-for-like point on the books
DAY = 86400.0


# ----------------------------------------------------------------------------------------------- small helpers
def D(ts):
    return time.strftime('%Y-%m-%d', time.gmtime(ts))


def F(ts):
    return time.strftime('%Y-%m-%d %H:%M', time.gmtime(ts))


def dts(day):
    return float(calendar.timegm(time.strptime(day, '%Y-%m-%d')))


def prev_day(day, k):
    return D(dts(day) - k * DAY)


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def mean(xs):
    xs = [x for x in xs if x is not None]
    return statistics.fmean(xs) if xs else None


def quant(xs, p):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    i = p * (len(xs) - 1)
    lo, hi = int(math.floor(i)), int(math.ceil(i))
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def fmt(x, f='{:.1f}'):
    return 'n/a' if x is None else f.format(x)


def medn(xs, f='{:.1f}'):
    """'median [p25-p75] (n)' over the non-None values."""
    v = [x for x in xs if x is not None]
    if not v:
        return 'n/a (0)'
    return f"{fmt(statistics.median(v), f)} [{fmt(quant(v, .25), f)}-{fmt(quant(v, .75), f)}] ({len(v)})"


def auc(a, b):
    """P(a > b) + half the ties over all pairs (Mann-Whitney U / (n_a n_b)). Descriptive only."""
    a = [x for x in a if x is not None]
    b = [x for x in b if x is not None]
    if not a or not b:
        return None
    return sum((x > y) + 0.5 * (x == y) for x in a for y in b) / (len(a) * len(b))


def ev_date(ev):
    """'K:KXDIESELD-26AUG22' -> '2026-08-22' (the close's UTC date, as the event is named)."""
    return D(calendar.timegm(time.strptime(ev.split('-')[-1], '%y%b%d')))


def group_of(day, src):
    if day < '2026-09-01':
        return '1 Aug 22-31'
    if day < '2026-10-01':
        return '2 Sep'
    if day < '2026-11-01':
        return '3 Oct'
    if day < '2026-12-01':
        return '4 Nov'
    return '5 Dec 1-19 (candles)' if src == 'candles' else '6 Dec 20-Jan 1 (books)'


# ----------------------------------------------------------------------------------------------- load
def load():
    results = cell.binary(panel.outcomes(DATA))
    offs = cell.settle_offsets()
    frames = {'candles': [], 'books': []}
    for src, gen in (('candles', panel.history_frames(DATA)), ('books', panel.frames(DATA, fine=True))):
        for fr in gen:
            if not fr.get('ok', True) or fr.get('ts') is None:
                continue
            ms = [m for m in fr.get('markets') or [] if m.get('series') == SERIES and m.get('close')]
            if not ms:
                continue
            ts = fr['ts']
            if not any(0.0 < (m['close'] - ts) / 3600.0 <= 8.0 for m in ms):
                continue
            frames[src].append({'ts': ts, 'ok': True, 'markets': ms})
    return results, offs, frames


def quotes(ms):
    """Sorted [(strike cents, yb, ya, mid c, spread c, id)] of the rungs with a valid two-sided quote (cell.py's rule)."""
    out = []
    for m in ms:
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
            continue
        fl = (m.get('strike') or {}).get('floor')
        if fl is None:
            continue
        out.append((fl * 100.0, yb, ya, (yb + ya) * 50.0, round((ya - yb) * 100.0, 6), m.get('id')))
    return sorted(out, key=lambda x: x[0])


def cross(qs, p):
    """Strike (cents) where the YES mid first falls through p, linear between adjacent quoted rungs; None if not bracketed."""
    for a, b in zip(qs, qs[1:]):
        if a[3] >= p > b[3]:
            return a[0] + (b[0] - a[0]) * (a[3] - p) / (a[3] - b[3])
    return None


def features(ms):
    qs = quotes(ms)
    fl = sorted(m['strike']['floor'] * 100.0 for m in ms if (m.get('strike') or {}).get('floor') is not None)
    gaps = [b - a for a, b in zip(fl, fl[1:])]
    f = {'listed': len(ms), 'quoted': len(qs), 'traded': sum(1 for m in ms if (m.get('vol') or 0) > 0),
         'trans': sum(1 for x in qs if 5.0 <= x[3] <= 95.0),
         'gap': statistics.median(gaps) if gaps else None, 'gaps': gaps, 'qs': qs,
         'spr_trans': [x[4] for x in qs if 5.0 <= x[3] <= 95.0]}
    lo, hi = BAND
    inb = [x for x in qs if lo - 1e-9 <= x[3] < hi - 1e-9]
    f['band_any'] = bool(inb)
    f['band_ok'] = any(x[4] <= MAXSPR + 1e-9 for x in inb)
    f['jump'] = any(a[3] >= hi and b[3] < lo for a, b in zip(qs, qs[1:]))
    f['mid_dn'] = f['mid_up'] = f['money_gap'] = f['money_spr'] = None
    for i in range(1, len(qs)):                       # the two rungs either side of the 50% crossing
        if qs[i - 1][3] >= 50.0 > qs[i][3]:
            f['mid_dn'], f['mid_up'] = qs[i - 1][3], qs[i][3]
            f['money_gap'] = qs[i][0] - qs[i - 1][0]
            f['money_spr'] = max(qs[i - 1][4], qs[i][4])
            break
    f['step'] = None if f['mid_dn'] is None else f['mid_dn'] - f['mid_up']
    s75, s25 = cross(qs, 75.0), cross(qs, 25.0)
    f['s50'] = cross(qs, 50.0)
    f['iqr'] = None if s75 is None or s25 is None else s25 - s75
    return f


def build(frames, results, offs):
    """One row per (source, event): the frame nearest H_REF inside the window, its features, the cell's own score."""
    rows, scored = [], {}
    for src in ('candles', 'books'):
        pick, inwin = {}, defaultdict(list)
        for fr in frames[src]:
            byev = defaultdict(list)
            for m in fr['markets']:
                byev[m['event']].append(m)
            for ev, ms in byev.items():
                h = (ms[0]['close'] - fr['ts']) / 3600.0
                if WIN[0] <= h <= WIN[1]:
                    inwin[ev].append(ms)
                    cur = pick.get(ev)
                    if cur is None or abs(h - H_REF) < abs(cur[0] - H_REF):
                        pick[ev] = (h, fr['ts'], ms)
        got = cell.collect(frames[src], results, [SERIES], {'main': WIN}, offs)['main']      # the fund's own scoring
        evs = {e['event']: e for e in cell.events_of(got, BAND, 'no', MAXSPR)}
        scored[src] = evs
        for ev, (h, ts, ms) in pick.items():
            f = features(ms)
            f.update(src=src, ev=ev, close=ms[0]['close'], day=D(ms[0]['close']), h=h, ts=ts, frames_in_window=len(inwin[ev]))
            ff = [features(mm) for mm in inwin[ev]]
            f['any_frame_band'] = any(x['band_any'] for x in ff)
            f['any_frame_ok'] = any(x['band_ok'] for x in ff)
            f['scored'] = evs.get(ev)
            # candles: exactly cell.py's event (one frame in the window). books: the cell exists if ANY frame in the window has it.
            f['cell'] = (evs.get(ev) is not None) if src == 'candles' else f['any_frame_ok']
            f['grp'] = group_of(f['day'], src)
            rows.append(f)
    rows.sort(key=lambda r: r['close'])
    return rows, scored


# ----------------------------------------------------------------------------------------------- prints, perp
def add_prints(rows):
    pr = panel.prints(DATA)
    px = {}
    for e, v in pr.items():
        if e.startswith('K:KXDIESELD-') and v.get('v') is not None:
            px[ev_date(e)] = float(v['v']) * 100.0               # cents a gallon
    for r in rows:
        d = r['day']
        p0, p1, p2 = px.get(d), px.get(prev_day(d, 1)), px.get(prev_day(d, 2))
        have = [x for x in (px.get(prev_day(d, k)) for k in range(1, 6)) if x is not None]
        r['d_ex_post'] = None if p0 is None or p1 is None else p0 - p1          # EX POST: uses the day's own print
        r['lag1'] = None if p1 is None or p2 is None else p1 - p2               # known before the frame
        r['abs_lag1'] = None if r['lag1'] is None else abs(r['lag1'])
        r['range5'] = (max(have) - min(have)) if len(have) >= 4 else None      # prints of D-5..D-1: known before the frame
        r['fc_change'] = None if r['s50'] is None or p1 is None else r['s50'] - p1    # the market's own forecast of the change
        r['err'] = None if r['s50'] is None or p0 is None else p0 - r['s50']    # EX POST forecast error
        r['abs_d'] = None if r['d_ex_post'] is None else abs(r['d_ex_post'])
        r['abs_err'] = None if r['err'] is None else abs(r['err'])
    return px


def add_perp(rows):
    pc = panel.perp_candles(DATA).get('KXDIESELFUTURE') or []
    cov = (F(pc[0][0]), F(pc[-1][0]), len(pc)) if pc else None
    for r in rows:
        w = [c for c in pc if r['ts'] - 5 * DAY < c[0] <= r['ts']]
        r['perp_n'] = len(w)
        r['perp_range'] = None
        if len(w) >= 48:
            r['perp_range'] = (max(c[2] for c in w) - min(c[3] for c in w)) / w[-1][4] * 100.0   # % of the last close
    return cov


# ----------------------------------------------------------------------------------------------- tables
def month_tables(rows):
    groups = sorted({r['grp'] for r in rows})
    print('### Table 1. The ladder by month (close day of the event, UTC; frame nearest 1.98 h before the close)\n')
    print('| month | source | events | median rungs listed [p25-p75] (n) | median rungs quoted two-sided | median rungs with YES mid 5-95c | '
          'median strike gap, cents (share of all adjacent gaps that are exactly 0.50c, n gaps) | events with a rung at mid 10-25c, any spread | events with such a rung at spread <= 5c (the cell exists) |')
    print('|---|---|---|---|---|---|---|---|---|')
    for g in groups:
        rs = [r for r in rows if r['grp'] == g]
        n = len(rs)
        a, c = sum(r['band_any'] for r in rs), sum(r['cell'] for r in rs)
        gp = [x for r in rs for x in r['gaps']]
        sh = sum(abs(x - 0.5) < 1e-6 for x in gp) / len(gp) if gp else None
        print(f"| {g[2:]} | {rs[0]['src']} | {n} | {medn([r['listed'] for r in rs], '{:.0f}')} | "
              f"{fmt(med([r['quoted'] for r in rs]), '{:.0f}')} | {fmt(med([r['trans'] for r in rs]), '{:.0f}')} | "
              f"{fmt(med([r['gap'] for r in rs]), '{:.2f}')} ({fmt(None if sh is None else sh * 100, '{:.0f}')}%, {len(gp)}) | {a} ({a / n:.0%}) | {c} ({c / n:.0%}) |")
    print('\nNote: on the candle rows "rungs listed" means rungs with a candle; on the books rows it means markets the engine saw '
          '(and, on the books, ANY frame in the window counts for the last column; on candles there is one frame).')
    print('\n### Table 2. The cell scored as cell.py scores it, by month (net of the taker fee on a 100 lot, NO at 1 - YES bid, held to settlement)\n')
    print('| month | source | close days with the cell | net c / contract | t | losing days | worst day | mean YES mid of the rungs | YES hit rate of the rungs | rungs |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    for g in groups + ['ALL candles']:
        rs = [r for r in rows if r['src'] == 'candles'] if g == 'ALL candles' else [r for r in rows if r['grp'] == g]
        evs = [r['scored'] for r in rs if r['scored'] is not None]
        st = cell.pooled(evs)
        nr = sum(e['rungs'] for e in evs)
        mid = sum(e['mid'] * e['rungs'] for e in evs) / nr if nr else None
        hit = sum(e['hit'] * e['rungs'] for e in evs) / nr if nr else None
        lab = g if g == 'ALL candles' else g[2:]
        src = 'candles' if g == 'ALL candles' else rs[0]['src']
        print(f"| {lab} | {src} | {st['n']} | {cell._c(st['mean'])} | {cell._t(st['t'])} | {st['lost']} | "
              f"{cell._c(st['worst'], '{:+.1f}c')} | {fmt(mid, '{:.1f}c')} | {fmt(None if hit is None else hit * 100, '{:.1f}%')} | {nr} |")
    print('\nA month has 8-30 close days; cell.py wants 20 and a t bar of 2.0 on the whole cell. The monthly t values are '
          'arithmetic on 1 to 30 numbers and carry no significance: read the mean and n.')


def weekly(rows):
    print('\n### Table 3. Week by week (7-day blocks from 2026-08-22, close day; frame nearest 1.98 h before the close)\n')
    print('| block | events | cell exists | net c (mean of the cell days) | median rungs quoted | median YES mid of the last rung >= 50c | '
          'median YES mid of the first rung below 50c | transition rungs (mid 5-95c) with spread <= 5c: share (n) | median IQR width, cents (n) |')
    print('|---|---|---|---|---|---|---|---|---|')
    t0 = dts('2026-08-22')
    blocks = defaultdict(list)
    for r in rows:
        blocks[int((dts(r['day']) - t0) // (7 * DAY))].append(r)
    for b in sorted(blocks):
        rs = blocks[b]
        nets = [r['scored']['net'] for r in rs if r['scored'] is not None]
        iq = [r['iqr'] for r in rs if r['iqr'] is not None]
        sp = [x for r in rs for x in r['spr_trans']]
        sh = sum(x <= MAXSPR + 1e-9 for x in sp) / len(sp) * 100 if sp else None
        print(f"| {rs[0]['day']} to {rs[-1]['day']} | {len(rs)} | {sum(r['cell'] for r in rs)} | "
              f"{fmt(mean(nets), '{:+.1f}')} | {fmt(med([r['quoted'] for r in rs]), '{:.0f}')} | {fmt(med([r['mid_dn'] for r in rs]))} | "
              f"{fmt(med([r['mid_up'] for r in rs]))} | {fmt(sh, '{:.0f}')}% ({len(sp)}) | {fmt(med(iq))} ({len(iq)}) |")


def strip(rows):
    print('\n### Table 4. Existence strip (X = the cell exists that close day, . = it does not), one character a close day\n')
    byg = defaultdict(list)
    for r in rows:
        byg[r['grp']].append(r)
    for g in sorted(byg):
        print(f"- {g[2:]:24s} `{''.join('X' if r['cell'] else '.' for r in byg[g])}`  (from {byg[g][0]['day']})")


def reasons(rows):
    print('\n### Table 5. Why the cell is absent on a day (mutually exclusive, by month)\n')
    print('| month | events | cell exists | a rung at 10-25c exists but every such rung has spread > 5c | no rung at 10-25c; the quoted ladder jumps over the band (a rung >= 25c next to one < 10c) | no rung at 10-25c and no jump (band not bracketed by quoted rungs) |')
    print('|---|---|---|---|---|---|')
    for g in sorted({r['grp'] for r in rows}):
        rs = [r for r in rows if r['grp'] == g]
        a = sum(r['cell'] for r in rs)
        b = sum((not r['cell']) and r['band_any'] for r in rs)
        c = sum((not r['cell']) and (not r['band_any']) and r['jump'] for r in rs)
        print(f"| {g[2:]} | {len(rs)} | {a} | {b} | {c} | {len(rs) - a - b - c} |")
    print('\nBooks rows use the frame nearest 2 h for the last three columns; "cell exists" there means ANY frame in the window.')


def groups_table(rows):
    cd = sorted(r['close'] for r in rows if r['src'] == 'candles' and r['cell'])
    first_cell, last_cell = D(cd[0]), D(cd[-1])
    print(f"\nFirst close day with the cell (candles): {first_cell}; last: {last_cell}; cell days {len(cd)}; "
          f"calendar days from first to last inclusive {int((dts(last_cell) - dts(first_cell)) // DAY) + 1}.")
    E = [r for r in rows if r['day'] < first_cell]
    A = [r for r in rows if r['src'] == 'candles' and r['cell']]
    B = [r for r in rows if r['src'] == 'candles' and not r['cell'] and first_cell <= r['day'] <= last_cell]
    C = [r for r in rows if r['day'] > last_cell]
    print(f"\n### Table 6. Days the cell exists vs. days it does not (frame nearest {H_REF} h before the close)\n")
    print(f"E = before the first cell day (2026-08-22 to {prev_day(first_cell, 1)}, candles, n={len(E)}); A = cell exists (candles, n={len(A)}); "
          f"B = no cell between the first and last cell day (candles, n={len(B)}); C = after {last_cell}: candles "
          f"{sum(r['src'] == 'candles' for r in C)} + books {sum(r['src'] == 'books' for r in C)} = {len(C)}. "
          "Cells show median [p25-p75] (n). Rows marked MECHANICAL are defined by the same quotes that define the cell "
          "(a rung at 10-25c is a rung in 5-95c): they describe the cell, they do not explain it. Rows marked EX POST use "
          "the day's own settle print and could never be a filter.\n")
    print('| feature | E before | A cell days | B no cell, inside | C after | AUC(A vs B) | AUC(A vs C) | kind |')
    print('|---|---|---|---|---|---|---|---|')
    spec = [
        ('rungs in the frame (with a candle / listed)', 'listed', '{:.0f}', 'count, source-dependent'),
        ('rungs quoted two-sided (0 < bid < ask < 1)', 'quoted', '{:.0f}', 'count, comparable across sources'),
        ('strike gap between listed rungs, cents', 'gap', '{:.2f}', 'ex ante'),
        ('rungs with YES mid 5-95c', 'trans', '{:.0f}', 'MECHANICAL'),
        ('IQR width of the implied distribution (strike at mid 25c minus strike at mid 75c), cents', 'iqr', '{:.1f}', 'MECHANICAL'),
        ('YES mid of the last rung with mid >= 50c (just in the money)', 'mid_dn', '{:.1f}', 'MECHANICAL'),
        ('YES mid of the next rung up (first rung out of the money)', 'mid_up', '{:.1f}', 'MECHANICAL'),
        ('step in mid between those two rungs, points', 'step', '{:.1f}', 'MECHANICAL'),
        ('strike gap between those two rungs, cents', 'money_gap', '{:.2f}', 'ex ante'),
        ('spread of the wider of the two money rungs, cents', 'money_spr', '{:.1f}', 'ex ante quote'),
        ('trailing 5-day range of the AAA settle prints D-5..D-1, cents a gallon', 'range5', '{:.1f}', 'ex ante (prints are filed 2-14 h after each close)'),
        ("yesterday's |change| in the print, cents", 'abs_lag1', '{:.2f}', 'ex ante'),
        ("yesterday's signed change in the print, cents", 'lag1', '{:+.2f}', 'ex ante'),
        ("market-implied change (50c strike minus yesterday's print), cents", 'fc_change', '{:+.2f}', 'ex ante quote'),
        ("|today's change| in the print, cents", 'abs_d', '{:.2f}', 'EX POST'),
        ("forecast error: today's print minus the 50c strike, cents", 'err', '{:+.2f}', 'EX POST'),
        ('|forecast error|, cents', 'abs_err', '{:.2f}', 'EX POST'),
    ]
    for lab, key, f, kind in spec:
        e, a, b, c = [r[key] for r in E], [r[key] for r in A], [r[key] for r in B], [r[key] for r in C]
        print(f"| {lab} | {medn(e, f)} | {medn(a, f)} | {medn(b, f)} | {medn(c, f)} | {fmt(auc(a, b), '{:.2f}')} | {fmt(auc(a, c), '{:.2f}')} | {kind} |")
    print('\nAUC = P(a random cell day has the larger value than a random day of the other group), ties half; 0.50 is no difference. '
          'No p-value is claimed: days are serially dependent (the price trends), the split points were chosen by looking, and '
          'this is one cell of 798.')
    return first_cell, last_cell


def tail_bound(rows, last_cell):
    t0 = dts(last_cell)
    pre = [r for r in rows if r['src'] == 'candles' and t0 - 42 * DAY < dts(r['day']) <= t0]
    post = [r for r in rows if r['day'] > last_cell]
    p = sum(r['cell'] for r in pre) / len(pre)
    print(f"\n### Table 7. How odd is the silence after {last_cell}? (descriptive; the boundary was chosen by looking)\n")
    print(f"- The 42 days up to and including {last_cell}: the cell exists on {sum(r['cell'] for r in pre)} of {len(pre)} events ({p:.0%}).")
    print(f"- After it: {sum(r['cell'] for r in post)} of {len(post)} events ({sum(r['src'] == 'candles' for r in post)} candle days, "
          f"{sum(r['src'] == 'books' for r in post)} recorded-book days).")
    print(f"- If days were independent at {p:.0%}, P(none of {len(post)}) = {(1 - p) ** len(post):.1e}. Days are NOT independent "
          "(one price path) and the boundary is post hoc: read it as 'not a gap of the kind the earlier months produced', nothing sharper.")
    run = best = 0
    bstart = None
    for r in [r for r in rows if r['src'] == 'candles' and r['day'] <= last_cell]:
        if r['cell']:
            run = 0
        else:
            run += 1
            if run > best:
                best, bstart = run, r['day']
    print(f"- Longest run of consecutive no-cell days on or before {last_cell}: {best} (candles, ending {bstart if bstart else 'n/a'}). "
          f"The current run since {last_cell} is {len(post)} days.")


def underlying(rows):
    print('\n### Table 8. The underlying and the market\'s forecast of it, by month (AAA settle prints, cents a gallon; EX POST, descriptive)\n')
    print('| month | events with a print and a 50c strike | mean change a day | mean abs change | sd of change | mean market-implied change | '
          'mean forecast error (print - 50c strike) | median abs forecast error | realised sd-equivalent (median abs error / 0.6745) | '
          'median IQR width, cents (n) | implied sd-equivalent (IQR / 1.349) | implied / realised |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|')
    for g in sorted({r['grp'] for r in rows}):
        rs = [r for r in rows if r['grp'] == g]
        d = [r['d_ex_post'] for r in rs if r['d_ex_post'] is not None]
        nn = sum(1 for r in rs if r['err'] is not None)
        iq = [r['iqr'] for r in rs if r['iqr'] is not None]
        ma = med([r['abs_err'] for r in rs])
        rsd = None if ma is None else ma / 0.6745
        isd = None if not iq else statistics.median(iq) / 1.349
        print(f"| {g[2:]} | {nn} | {fmt(mean(d), '{:+.2f}')} | {fmt(mean([abs(x) for x in d]), '{:.2f}')} | "
              f"{fmt(statistics.stdev(d) if len(d) > 2 else None, '{:.2f}')} | {fmt(mean([r['fc_change'] for r in rs]), '{:+.2f}')} | "
              f"{fmt(mean([r['err'] for r in rs]), '{:+.2f}')} | {fmt(ma, '{:.2f}')} | {fmt(rsd, '{:.2f}')} | "
              f"{fmt(statistics.median(iq) if iq else None)} ({len(iq)}) | {fmt(isd, '{:.2f}')} | "
              f"{fmt(None if rsd is None or isd is None else isd / rsd, '{:.1f}')} |")
    print('\nThe sd-equivalents treat both distributions as normal and the 50c strike as interpolated between two adjacent rungs; '
          'with a 0.5c rung spacing and an IQR near 0.3c they are rough to about +-0.1c. They say which way the ratio moved, not its size.')


def books_table(rows):
    print('\n### Table 9. The recorded books, one row per event (frame nearest 2 h; "in window" counts every frame 1.5-2.5 h out)\n')
    print('| event close day | frame h | frames in window | rungs listed | with volume | rungs mid 5-95c | '
          'money rungs: YES mid just in / first out (strike gap c, widest spread c) | any frame with a rung at 10-25c | ... at spread <= 5c |')
    print('|---|---|---|---|---|---|---|---|---|')
    for r in rows:
        if r['src'] != 'books':
            continue
        md = 'n/a' if r['mid_dn'] is None else f"{r['mid_dn']:.1f} / {r['mid_up']:.1f} ({r['money_gap']:.1f}, {r['money_spr']:.0f})"
        print(f"| {r['day']} | {r['h']:.2f} | {r['frames_in_window']} | {r['listed']} | {r['traded']} | {r['trans']} | {md} | "
              f"{'yes' if r['any_frame_band'] else 'no'} | {'yes' if r['any_frame_ok'] else 'no'} |")


def book_scan():
    """Every quoted rung-observation in the 1.5-2.5 h window of the recorded books (all frames), binned by YES mid."""
    bins = [(0, 5), (5, 10), (10, 25), (25, 50), (50, 75), (75, 90), (90, 95), (95, 100.0001)]
    cnt = {b: [0, 0, []] for b in bins}
    nframes, evs = 0, set()
    for fr in panel.frames(DATA, fine=True):
        ts, got = fr.get('ts'), False
        for m in fr.get('markets') or []:
            if m.get('series') != SERIES or not m.get('close'):
                continue
            if not WIN[0] <= (m['close'] - ts) / 3600.0 <= WIN[1]:
                continue
            got = True
            evs.add(m['event'])
            yb, ya = m.get('yb'), m.get('ya')
            if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
                continue
            mid, spr = (yb + ya) * 50.0, (ya - yb) * 100.0
            for b in bins:
                if b[0] - 1e-9 <= mid < b[1] - 1e-9:
                    cnt[b][0] += 1
                    cnt[b][1] += spr <= MAXSPR + 1e-9
                    cnt[b][2].append(spr)
                    break
        nframes += got
    print(f'\n### Table 10. Every quoted rung-observation on the recorded books in the 1.5-2.5 h window ({nframes} frames, {len(evs)} events)\n')
    print('| YES mid bin | rung-observations | at spread <= 5c | median spread c |')
    print('|---|---|---|---|')
    for b in bins:
        n, k, sp = cnt[b]
        print(f"| {b[0]}-{min(b[1], 100):g}c | {n} | {k} | {fmt(med(sp))} |")


def perp_table(rows, cov):
    print('\n### Table 11. The diesel perp (KXDIESELFUTURE) and the days it covers\n')
    print(f"Perp candles held: {cov[2]} hourly rows from {cov[0]} to {cov[1]} (UTC, candle end times). The perp tracks wholesale "
          "ULSD in dollars a gallon, not the AAA retail price the ladder settles on.")
    have = [r for r in rows if r['perp_range'] is not None]
    cells = [r for r in rows if r['cell']]
    print(f"\nEvents with a trailing 5-day perp range (>= 48 candles in the 120 h before the frame): {len(have)}, "
          f"from {have[0]['day'] if have else 'n/a'} to {have[-1]['day'] if have else 'n/a'}. Cell days among them: "
          f"{sum(r['cell'] for r in have)}. Cell days in the whole sample: {len(cells)}, the last on {D(max(r['close'] for r in cells))}.\n")
    print('| close day | source | trailing 5-day perp range, % of last close | trailing 5-day range of the AAA prints, c a gal | cell exists |')
    print('|---|---|---|---|---|')
    for r in have:
        print(f"| {r['day']} | {r['src']} | {r['perp_range']:.2f} | {fmt(r['range5'])} | {'yes' if r['cell'] else 'no'} |")
    print(f"\nPerp range over those {len(have)} no-cell days: median {fmt(med([r['perp_range'] for r in have]), '{:.2f}')}%. "
          "With no cell day inside the perp's coverage there is no contrast to draw: the perp cannot say why the cell existed.")


def trend_split(rows):
    A = [r for r in rows if r['src'] == 'candles' and r['cell'] and r['scored'] is not None]
    print("\n### Table 12. Cell days by the direction of the price the day before (ex ante cut; one cut, descriptive)\n")
    print("| yesterday's change in the AAA print | cell days | mean net c | YES hit rate of the rungs |")
    print('|---|---|---|---|')
    for lab, fn in (('fell (< -0.5c)', lambda x: x is not None and x < -0.5),
                    ('flat (-0.5..+0.5c)', lambda x: x is not None and -0.5 <= x <= 0.5),
                    ('rose (> +0.5c)', lambda x: x is not None and x > 0.5), ('unknown', lambda x: x is None)):
        rs = [r for r in A if fn(r['lag1'])]
        nr = sum(r['scored']['rungs'] for r in rs)
        hit = sum(r['scored']['hit'] * r['scored']['rungs'] for r in rs) / nr if nr else None
        print(f"| {lab} | {len(rs)} | {fmt(mean([r['scored']['net'] for r in rs]), '{:+.1f}')} | "
              f"{fmt(None if hit is None else hit * 100, '{:.1f}%')} |")


def binom_tail(ps, k):
    """P(number of successes <= k) for independent Bernoulli(ps) (Poisson-binomial, exact DP)."""
    dp = [1.0]
    for p in ps:
        nd = [0.0] * (len(dp) + 1)
        for i, v in enumerate(dp):
            nd[i] += v * (1 - p)
            nd[i + 1] += v * p
        dp = nd
    return sum(dp[:k + 1])


def calibration(rows, results, first_cell, last_cell):
    """YES hit rate of every two-sided quoted rung at the frame nearest 1.98 h, by YES-mid bin, for three periods."""
    bins = [(0, 5), (5, 10), (10, 25), (25, 50), (50, 75), (75, 90), (90, 95), (95, 100.0001)]
    per = [('before ' + first_cell, lambda r: r['day'] < first_cell),
           (f'{first_cell} to {last_cell}', lambda r: first_cell <= r['day'] <= last_cell),
           ('after ' + last_cell, lambda r: r['day'] > last_cell)]
    print('\n### Table 13. Calibration of EVERY quoted rung at the frame nearest 1.98 h, by YES-mid bin and period (descriptive; rungs of one event are nested, so n overstates the evidence)\n')
    print('| YES mid bin | ' + ' | '.join(f'{lab}: rungs / events / mean mid / YES hit' for lab, _ in per) + ' |')
    print('|---|' + '---|' * len(per))
    for b in bins:
        cells = []
        for lab, fn in per:
            ps, hs, evs = [], [], set()
            for r in rows:
                if not fn(r):
                    continue
                for x in r['qs']:
                    res = results.get(x[5])
                    if res is None or not b[0] - 1e-9 <= x[3] < b[1] - 1e-9:
                        continue
                    ps.append(x[3]), hs.append(res), evs.add(r['ev'])
            cells.append(f"{len(ps)} / {len(evs)} / {fmt(mean(ps), '{:.1f}')}c / {fmt(None if not hs else 100 * mean(hs), '{:.1f}')}%")
        print(f"| {b[0]}-{min(b[1], 100):g}c | " + ' | '.join(cells) + ' |')


def hit_count_check(scored):
    evs = list(scored['candles'].values())
    ps = [e['mid'] / 100.0 for e in evs]
    k = int(round(sum(e['hit'] * e['rungs'] for e in evs)))
    print(f"\nHit count on the 40 cell rungs: {k} YES hit(s) against {sum(ps):.1f} expected if each rung's YES mid were its probability. "
          f"P(at most {k} hit(s) in {len(ps)}) = {binom_tail(ps, k):.4f} (exact Poisson-binomial on the rungs' mids, before the fee and the spread). "
          f"Cells looked at before this one: 798 (scripts/leads.py); 0.05/798 = {0.05 / 798:.1e}.")
    for e in evs:
        if e['net'] < 0:
            print(f"The losing day: {e['event']} (close {D(e['close'])}), YES mid {e['mid']:.1f}c, the rung resolved YES, net {e['net']:+.1f}c.")



def existence_by_horizon(frames, first_cell, last_cell):
    """Existence ONLY (no P&L, no new cell): share of events with a quoted rung at YES mid 10-25c and spread <= 5c in the frame
    nearest each horizon (within +-0.5 h), inside the cell's window of days and after it."""
    targets = (0.98, 1.98, 2.98, 5.98)
    got = {}
    for src in ('candles', 'books'):
        best = {}
        for fr in frames[src]:
            byev = defaultdict(list)
            for m in fr['markets']:
                byev[m['event']].append(m)
            for ev, ms in byev.items():
                h = (ms[0]['close'] - fr['ts']) / 3600.0
                for t in targets:
                    if abs(h - t) <= 0.5 and (ev, t) not in best or (ev, t) in best and abs(h - t) <= 0.5 and abs(h - t) < best[(ev, t)][0]:
                        best[(ev, t)] = (abs(h - t), ms)
        for (ev, t), (_, ms) in best.items():
            got[(src, ev, t)] = features(ms)['band_ok']
    print('\n### Table 14. EXISTENCE of a rung at YES mid 10-25c with spread <= 5c at other horizons (counts of events only; no P&L is read and no new cell is proposed)\n')
    print(f'Periods by close day: inside = {first_cell} to {last_cell} (candles), after = later than {last_cell} (candles and books, frame nearest the horizon within +-0.5 h).\n')
    print('| hours before the close | inside: events with the rung / events | after, candles | after, books |')
    print('|---|---|---|---|')
    for t in targets:
        cells = []
        for lab, fn in (('inside', lambda src, d: src == 'candles' and first_cell <= d <= last_cell),
                        ('after-c', lambda src, d: src == 'candles' and d > last_cell),
                        ('after-b', lambda src, d: src == 'books')):
            ks = [(k, v) for k, v in got.items() if k[2] == t and fn(k[0], ev_date(k[1]))]
            cells.append(f"{sum(v for _, v in ks)} / {len(ks)}")
        print(f"| {t:g} | {cells[0]} | {cells[1]} | {cells[2]} |")



def add_ladder_sizes(rows, frames):
    """Rungs that exist in the event (Kalshi's own list for the candle months: history markets; the engine's record for the books)
    and rungs with lifetime volume > 0. Candle frames hold only rungs that have a candle row, so they undercount both."""
    pr = panel.prints(DATA)
    hm = panel.history_markets(DATA)
    vol, strikes = defaultdict(dict), defaultdict(dict)
    for mid, r in hm.items():
        m = r.get('m') or {}
        if m.get('series') == SERIES:
            vol[m['event']][mid] = r.get('vol') or 0.0
            strikes[m['event']][mid] = (m.get('strike') or {}).get('floor')
    for fr in frames['books']:
        for m in fr['markets']:
            cur = vol[m['event']]
            cur[m['id']] = max(cur.get(m['id'], 0.0), m.get('vol') or 0.0)
            strikes[m['event']][m['id']] = (m.get('strike') or {}).get('floor')
    for r in rows:
        v = vol.get(r['ev']) or {}
        r['n_event'] = len(v) or (pr.get(r['ev']) or {}).get('n')
        r['n_vol'] = sum(1 for x in v.values() if x > 0) if v else None
        fl = sorted(x * 100.0 for x in (strikes.get(r['ev']) or {}).values() if x is not None)
        r['list_gaps'] = [b - a for a, b in zip(fl, fl[1:])]


def ladder_table(rows):
    print('\n### Table 1b. The ladder as Kalshi lists it, by month (every market of the event, not only rungs with a candle)\n')
    print('| month | source of the count | events | rungs in the event: median (events with exactly 21 / with more than 21) | rungs with lifetime volume > 0: median [p25-p75] (n) | adjacent strike gaps of the whole listed ladder: share at exactly 0.50c (n gaps); largest gap |')
    print('|---|---|---|---|---|---|')
    for g in sorted({r['grp'] for r in rows}):
        rs = [r for r in rows if r['grp'] == g]
        n21 = sum(r['n_event'] == 21 for r in rs)
        more = sum((r['n_event'] or 0) > 21 for r in rs)
        gp = [x for r in rs for x in r['list_gaps']]
        sh = sum(abs(x - 0.5) < 1e-6 for x in gp) / len(gp) * 100 if gp else None
        src = 'history markets + volume' if rs[0]['src'] == 'candles' else 'engine frames (max volume seen)'
        print(f"| {g[2:]} | {src} | {len(rs)} | {fmt(med([r['n_event'] for r in rs]), '{:.0f}')} ({n21} / {more}) | "
              f"{medn([r['n_vol'] for r in rs], '{:.0f}')} | {fmt(sh, '{:.1f}%')} ({len(gp)}); {fmt(max(gp) if gp else None, '{:g}')}c |")
    big = [r['day'] for r in rows if (r['n_event'] or 0) > 21]
    print(f"\nEvents with more than 21 rungs (candle months): {', '.join(big)}.")
    bk = [f"{r['day']}: {r['n_event']}" for r in rows if r['src'] == 'books']
    print(f"Rungs the engine recorded per book event (settle record): {'; '.join(bk)}.")



def kill_arithmetic(scored, first_cell, last_cell, rows):
    """Plain binomial arithmetic behind the kill line (no data is read that is not already above)."""
    inside = [r for r in rows if r['src'] == 'candles' and first_cell <= r['day'] <= last_cell]
    r_in = sum(r['cell'] for r in inside) / len(inside)
    print(f"\n### Table 15. Arithmetic for the kill line (binomial, days treated as independent; they are not, droughts cluster (the first 23 days had no cell), so these probabilities UNDERSTATE how often a live cell goes dry)\n")
    print(f"Existence rate inside the cell's life ({first_cell} to {last_cell}): {sum(r['cell'] for r in inside)} of {len(inside)} = {r_in:.0%}. Since: 0 of {sum(1 for r in rows if r['day'] > last_cell)}.\n")
    print('| a daily existence rate of | P(0 qualifying days in the next 30 close days) | P(fewer than 5 in the next 60) | close days to collect the board\'s 20 days (20 / rate) |')
    print('|---|---|---|---|')
    for rate in (r_in, 0.25, 0.10, 0.05):
        p0 = (1 - rate) ** 30
        p4 = sum(math.comb(60, k) * rate ** k * (1 - rate) ** (60 - k) for k in range(5))
        print(f"| {rate:.0%} | {p0:.3g} | {p4:.3g} | {20 / rate:.0f} |")
    mid = mean([e['mid'] for e in scored['candles'].values()]) / 100.0
    hit_in = 1 / 40
    print(f"\nIf the cell returns: P(2 or more YES hits among its first 15 rungs) = "
          f"{1 - sum(math.comb(15, k) * hit_in ** k * (1 - hit_in) ** (15 - k) for k in range(2)):.3f} at the in-sample hit rate {hit_in:.1%}, "
          f"{1 - sum(math.comb(15, k) * mid ** k * (1 - mid) ** (15 - k) for k in range(2)):.3f} if the rungs hit at their mean mid {mid:.1%} (no edge). "
          "Each YES hit costs about 85c, against about +13c for each day that does not hit: 1 hit erases 6-7 winning days.")



def main():
    results, offs, frames = load()
    rows, scored = build(frames, results, offs)
    px = add_prints(rows)
    add_ladder_sizes(rows, frames)
    cov = add_perp(rows)
    print(f"# Reproduction check (scripts/cell.py's functions; {SERIES}, NO, YES mid {BAND[0]:g}-{BAND[1]:g}c, spread <= {MAXSPR:g}c, {WIN[0]}-{WIN[1]} h)\n")
    st = cell.pooled(list(scored['candles'].values()))
    ok = st['n'] == 40 and round(st['mean'], 2) == 10.38 and round(st['t'], 2) == 4.08
    print(f"candles: {st['n']} close days, {cell._c(st['mean'])} a contract, t {cell._t(st['t'])}, {st['lost']} losing, worst "
          f"{cell._c(st['worst'], '{:+.1f}c')}, halves {cell._c(st['h1'])} / {cell._c(st['h2'])}  ->  "
          f"{'REPRODUCES +10.38c / t 4.08 / 40 days' if ok else 'DOES NOT REPRODUCE: DISTRUST EVERY SPLIT BELOW'}")
    hit_count_check(scored)
    nb = sum(1 for r in rows if r['src'] == 'books')
    print(f"books (cell.py's rule, newest frame in the window): {len(scored['books'])} close days with the cell of {nb} events; "
          f"ANY frame in the window: {sum(r['cell'] for r in rows if r['src'] == 'books')}.")
    cn = sum(1 for r in rows if r['src'] == 'candles')
    print(f"Events: candles {cn} ({rows[0]['day']} to {max(r['day'] for r in rows if r['src'] == 'candles')}), "
          f"books {nb} ({min(r['day'] for r in rows if r['src'] == 'books')} to {rows[-1]['day']}; "
          f"{sum(1 for r in rows if r['src'] == 'books' and r['day'] >= '2026-12-22')} of them close on 2026-12-22 or later).")
    print(f"AAA settle prints found for {len(px)} days ({min(px)} to {max(px)}).\n")
    month_tables(rows)
    ladder_table(rows)
    weekly(rows)
    strip(rows)
    reasons(rows)
    first_cell, last_cell = groups_table(rows)
    tail_bound(rows, last_cell)
    underlying(rows)
    books_table(rows)
    book_scan()
    perp_table(rows, cov)
    trend_split(rows)
    calibration(rows, results, first_cell, last_cell)
    existence_by_horizon(frames, first_cell, last_cell)
    kill_arithmetic(scored, first_cell, last_cell, rows)


if __name__ == '__main__':
    main()
