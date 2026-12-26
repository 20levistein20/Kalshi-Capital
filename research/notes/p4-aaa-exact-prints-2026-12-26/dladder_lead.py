"""dladder_lead.py -- P4 research, PAPER MONEY. Multi-day centre error of the daily AAA ladders (KXAAAGASD, KXDIESELD).

PROCEDURE (declared before computing; the script runs exactly this):
 Data: engine.panel.history_frames('data') (candle frames to 2026-12-19; yb/ya = CLOSING bid/ask of the hour, sizes 0)
   plus engine.panel.frames('data') (recorded frames, 2026-12-19..); a frame is used only for the event it quotes and
   only if ts <= the event's close. Truth: aaa_exact_prints.csv (gas, diesel, $/gal).
 1. Event = (series, ticker date). Leads L = 96, 72, 48, 24 h. Frame = the last frame of that event with ts <= close - L*3600.
    No such frame -> event counted as "no frame at lead". Rungs = 'above K' (strike.floor), mid = (yb+ya)/2, TWO-SIDED only
    (yb and ya both present, ya >= yb). Need >= 4 two-sided rungs, else skip ("thin"). Centre = 0.5 crossing by linear
    interpolation between the first adjacent pair (ascending K) with mid_lo >= 0.5 > mid_hi; none -> skip ("no crossing").
 2. e = (exact print on the event date - centre) in cents. Per lead x fuel: n, mean (bias), se = sd/sqrt(n), RMSE.
    Benchmarks (prints dated before the frame's UTC date only): last = print(frame_date-1); trend = last + 0.5*(last -
    print(frame_date-8)). Their RMSE is over the same events (print - benchmark, cents).
 3. Per lead x fuel, one obs per event: (a) OLS e on trailing 7d change (last - print(frame_date-8), cents): slope, se, n;
    (b) mean e on Mondays (event date is a Monday) vs other days: difference, Welch se, n Mondays; (c) mean e when the
    event date is the 1st of a month or 2026-11-26, 2026-12-24, 2026-12-25: list each.
 4. Wall = taker fee 1.75c + half spread 0.5c ~ 2.3c per contract near the money. Density d = 100*0.3989/sigma pp of
    probability per cent of centre shift (sigma = RMSE of e in cents), so a centre bias b cents is worth d*b cents per
    contract; wall-clearing bias = 2.3/d; also at the briefed d = 22.5 pp/c. Events needed to detect bias b at 2 SE:
    n = (2*sd/b)^2. Reported also for the 0.3c verdict threshold.
 5. Verdict: 'MULTI-DAY LADDER BIASED (|bias| >= 0.3c and |t| >= 2 at some lead)' / 'UNBIASED WITHIN SE' / 'UNDERPOWERED'.
    A (lead, fuel) cell with n < 10 is UNDERPOWERED; if every cell has n < 10 the verdict is UNDERPOWERED.
 Added after finding that no event is quoted at the declared leads (labelled DIAGNOSTIC, not part of the verdict): the
 coverage table (first-quote lead per event), and the same battery at L = 12 h, the longest lead that exists.
Run (repo root):  python3 -I -W ignore research/notes/p4-aaa-exact-prints-2026-12-26/dladder_lead.py
"""
import sys, csv, math, datetime as dt
from collections import defaultdict
sys.path.insert(0, '.')
from engine import panel

D = 'data'
OUT = 'research/notes/p4-aaa-exact-prints-2026-12-26/'
SERIES = {'KXAAAGASD': 'gas', 'KXDIESELD': 'diesel'}
LEADS = [96, 72, 48, 24]
DIAG = [12]
HOL = {'2026-11-26': 'Thanksgiving', '2026-12-24': 'Dec24', '2026-12-25': 'Dec25'}
MON = {'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12}

prints = {}
for r in csv.DictReader(open(OUT + 'aaa_exact_prints.csv')):
    prints[r['date']] = {'gas': float(r['gas']), 'diesel': float(r['diesel'])}


def evdate(ev):                                   # 'K:KXAAAGASD-26DEC19'
    t = ev.split('-')[-1]
    return dt.date(2000 + int(t[:2]), MON[t[2:5].lower()], int(t[5:7]))


# ---- frames per event
frames = defaultdict(dict)      # event -> ts -> {id: rec}
close = {}
fuel = {}
def take(fr):
    for m in fr['markets']:
        s = m.get('series')
        if s in SERIES and m['close'] >= fr['ts'] and m.get('strike') and m['strike'].get('floor') is not None:
            e = m['event']; close[e] = m['close']; fuel[e] = SERIES[s]
            frames[e].setdefault(fr['ts'], {})[m['id']] = m
for fr in panel.history_frames(D):
    take(fr)
nh = len(frames)
for fr in panel.frames(D):
    take(fr)
events = sorted(frames, key=lambda e: (close[e], e))
out = []
def P(s=''):
    out.append(s)

P('dladder_lead.out: multi-day centre error of the daily AAA ladders (paper money; no look-ahead; re-runnable)')
P(f'events with any frame: {len(events)} (history candle frames: {nh} events; recorded frames add the rest)')
first_lead = {}
for e in events:
    first_lead[e] = (close[e] - min(frames[e])) / 3600
P('')
P('COVERAGE: hours before close at which an event is first quoted (any rung, any frame)')
for f in ('gas', 'diesel'):
    v = sorted(first_lead[e] for e in events if fuel[e] == f)
    P(f'  {f}: events {len(v)}, first-quote lead min {v[0]:.1f}h median {v[len(v)//2]:.1f}h max {v[-1]:.1f}h; '
      + ', '.join(f'with a frame at >= {L}h: {sum(1 for x in v if x >= L)}' for L in LEADS + DIAG))
P('  listing window of every settled daily rung in history_markets (close - open, hours): '
  + ', '.join(f'{h}h x{n}' for h, n in sorted(__import__("collections").Counter(
      round((v["m"]["close"] - v["m"]["open"]) / 3600) for v in panel.history_markets(D).values()
      if v["m"].get("series") in SERIES).items())))


def centre(rungs):
    pts = []
    for m in rungs.values():
        yb, ya = m.get('yb'), m.get('ya')
        if yb is None or ya is None or ya < yb:
            continue
        pts.append((m['strike']['floor'], (yb + ya) / 2))
    pts.sort()
    if len(pts) < 4:
        return None, 'thin', len(pts)
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 > p1:
            return k0 + (p0 - 0.5) / (p0 - p1) * (k1 - k0), 'ok', len(pts)
    return None, 'nocross', len(pts)


def mean(x): return sum(x) / len(x)
def sd(x):
    m = mean(x); return math.sqrt(sum((a - m) ** 2 for a in x) / (len(x) - 1)) if len(x) > 1 else float('nan')
def fmt(x, d=3): return 'nan' if x != x else f'{x:.{d}f}'

def pr(day, f):
    p = prints.get(day.isoformat())
    return None if p is None else p[f]


def run(L):
    res = {}
    for f in ('gas', 'diesel'):
        rows = []; cnt = defaultdict(int)
        for e in [x for x in events if fuel[x] == f]:
            d = evdate(e)
            tgt = pr(d, f)
            if tgt is None:
                cnt['no_print'] += 1; continue
            ts = [t for t in frames[e] if t <= close[e] - L * 3600]
            if not ts:
                cnt['no_frame'] += 1; continue
            t = max(ts)
            c, why, nr = centre(frames[e][t])
            if c is None:
                cnt[why] += 1; continue
            fd = dt.datetime.utcfromtimestamp(t).date()
            last = pr(fd - dt.timedelta(1), f); prev = pr(fd - dt.timedelta(8), f)
            if last is None or prev is None:
                cnt['no_bench'] += 1; continue
            rows.append(dict(e=e, d=d, err=(tgt - c) * 100, el=(tgt - last) * 100,
                             et=(tgt - (last + 0.5 * (last - prev))) * 100, tr=(last - prev) * 100, nr=nr,
                             lead=(close[e] - t) / 3600))
        res[f] = (rows, cnt)
    return res


def report(L, tag):
    P('')
    P(f'=== LEAD {L}h {tag} ===')
    res = run(L)
    P(f'{"fuel":7}{"n":>4}{"bias_c":>9}{"se":>8}{"t":>7}{"RMSE":>8}{"RMSE_last":>10}{"RMSE_trend":>11}   skipped')
    stats = {}
    for f, (rows, cnt) in res.items():
        n = len(rows)
        sk = ', '.join(f'{k} {v}' for k, v in sorted(cnt.items())) or 'none'
        if n == 0:
            P(f'{f:7}{0:>4}{"-":>9}{"-":>8}{"-":>7}{"-":>8}{"-":>10}{"-":>11}   {sk}'); stats[f] = None; continue
        er = [r['err'] for r in rows]
        b, s = mean(er), sd(er) / math.sqrt(n) if n > 1 else float('nan')
        rm = math.sqrt(mean([x * x for x in er]))
        rl = math.sqrt(mean([r['el'] ** 2 for r in rows])); rt = math.sqrt(mean([r['et'] ** 2 for r in rows]))
        t = b / s if s == s and s > 0 else float('nan')
        P(f'{f:7}{n:>4}{fmt(b):>9}{fmt(s):>8}{fmt(t,2):>7}{fmt(rm):>8}{fmt(rl):>10}{fmt(rt):>11}   {sk}')
        stats[f] = dict(n=n, b=b, s=s, t=t, rm=rm, sdv=sd(er))
    for f, (rows, cnt) in res.items():
        n = len(rows)
        if n == 0:
            P(f'  [{f}] no events: (a) (b) (c) not computable'); continue
        P(f'  [{f}] rung counts per event: min {min(r["nr"] for r in rows)} max {max(r["nr"] for r in rows)}; actual lead h: {min(r["lead"] for r in rows):.1f}-{max(r["lead"] for r in rows):.1f}')
        x = [r['tr'] for r in rows]; y = [r['err'] for r in rows]
        if n >= 3 and sd(x) > 0:
            mx, my = mean(x), mean(y); sxx = sum((a - mx) ** 2 for a in x)
            sl = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx
            ic = my - sl * mx; resid = sum((b - ic - sl * a) ** 2 for a, b in zip(x, y))
            se = math.sqrt(resid / (n - 2) / sxx)
            P(f'  [{f}] (a) e on trailing-7d change (c): slope {fmt(sl)} se {fmt(se)} t {fmt(sl/se,2)} n {n}')
        else:
            P(f'  [{f}] (a) slope not computable, n {n}')
        mo = [r['err'] for r in rows if r['d'].weekday() == 0]; ot = [r['err'] for r in rows if r['d'].weekday() != 0]
        if len(mo) >= 2 and len(ot) >= 2:
            df = mean(mo) - mean(ot); se = math.sqrt(sd(mo) ** 2 / len(mo) + sd(ot) ** 2 / len(ot))
            P(f'  [{f}] (b) Monday mean {fmt(mean(mo))} (n {len(mo)}) vs other {fmt(mean(ot))} (n {len(ot)}): diff {fmt(df)} se {fmt(se)}')
        else:
            P(f'  [{f}] (b) Mondays n {len(mo)}, other n {len(ot)}: not computable (need >= 2 each)')
        sp = [r for r in rows if r['d'].day == 1 or r['d'].isoformat() in HOL]
        P(f'  [{f}] (c) special dates: ' + ('; '.join(f'{r["d"]} ({HOL.get(r["d"].isoformat(), "1st of month")}) e {fmt(r["err"])}' for r in sp) if sp else 'none in sample'))
    return stats


for L in LEADS:
    report(L, '(declared)')
diag = {L: report(L, '(DIAGNOSTIC, added after finding no declared-lead frames; not in the verdict)') for L in DIAG}

# ---- wall and power
P('')
P('=== WALL AND POWER (step 4) ===')
P('wall = 1.75c fee + 0.5c half spread = 2.3c (as briefed, 2.25 rounded). sigma and sd(e) from the DIAGNOSTIC 12h lead (the only lead measured).')
for f in ('gas', 'diesel'):
    s = diag[12][f]
    if not s:
        P(f'  {f}: no sigma'); continue
    d = 100 * 0.3989 / s['rm']
    bw = 2.3 / d; bw2 = 2.3 / 22.5
    nn = lambda b: (2 * s['sdv'] / b) ** 2
    P(f'  {f}: RMSE {fmt(s["rm"])}c, sd(e) {fmt(s["sdv"])}c -> density {fmt(d,1)} pp per cent of centre; wall-clearing centre bias {fmt(bw)}c '
      f'(at the briefed 22.5 pp/c: {fmt(bw2)}c). Measured 12h bias {fmt(s["b"])}c, se {fmt(s["s"])}c, n {s["n"]}.')
    P(f'      events for 2 SE detection: of {fmt(bw)}c -> {math.ceil(nn(bw))}; of {fmt(bw2)}c -> {math.ceil(nn(bw2))}; of the 0.3c verdict bias -> {math.ceil(nn(0.3))}')
P('  at declared leads 96/72/48/24h: n = 0 events per lead and fuel (see COVERAGE).')

# ---- verdict
dstats = {L: run(L) for L in LEADS}
tot = {L: {f: len(dstats[L][f][0]) for f in dstats[L]} for L in LEADS}
P('')
P('=== VERDICT ===')
mx = max(v for L in tot for v in tot[L].values())
if mx < 10:
    P(f'UNDERPOWERED: events per declared lead (96/72/48/24h) gas {[tot[L]["gas"] for L in LEADS]} diesel {[tot[L]["diesel"] for L in LEADS]}; '
      f'the daily rungs are listed only {min(first_lead.values()):.1f}-{max(first_lead.values()):.1f}h before close, so no multi-day ladder exists to measure. No edge or P&L claim.')
open(OUT + 'dladder_lead.out.txt', 'w').write('\n'.join(out) + '\n')
print('\n'.join(out))
