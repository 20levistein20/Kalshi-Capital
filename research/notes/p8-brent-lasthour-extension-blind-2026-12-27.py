import sys, math, statistics, datetime, collections
sys.path.insert(0, '/home/claude/kalshi-capital')
from engine import panel
DATA = '/home/claude/kalshi-capital/data'
SERIES = 'KXBRENTD'
EPS = 1e-9
USE_RECORDED = '--recorded' in sys.argv   # also scan recorded frames (30-min, not hourly candles)

outc = panel.outcomes(DATA)
# per market: list of (ts, yb, ya, src)
obs = collections.defaultdict(list)
meta = {}
def feed(frames, src):
    for fr in frames:
        ts = fr['ts']
        for m in fr['markets']:
            if m.get('series') != SERIES: continue
            meta[m['id']] = (m['event'], m['close'])
            obs[m['id']].append((ts, m.get('yb'), m.get('ya'), src))
feed(panel.history_frames(DATA), 'candle')
if USE_RECORDED:
    feed(panel.frames(DATA), 'rec')

def fee_c(p, rnd):
    """taker fee per contract, cents; p in dollars. rnd: round the 100-lot fee up to the cent."""
    tot = 0.07 * 100 * p * (1 - p) * 100     # cents for 100 contracts
    if rnd: tot = math.ceil(tot - 1e-9)
    return tot / 100

def run(lo_h, hi_h, rnd=True, verbose=True):
    rows = []; skipped = collections.Counter()
    for mid, lst in obs.items():
        ev, close = meta[mid]
        if mid not in outc: skipped['no outcome'] += 1; continue
        cand = [o for o in lst if lo_h*3600 - EPS <= close - o[0] <= hi_h*3600 + EPS]
        if not cand: skipped['no frame in window'] += 1; continue
        ts, yb, ya, src = max(cand, key=lambda o: o[0])    # newest
        if not yb or not ya or yb <= 0 or ya <= 0 or ya >= 1 or yb >= 1 or ya < yb:
            skipped['not two-sided'] += 1; continue
        if ya - yb > 0.05 + EPS: skipped['spread>5c'] += 1; continue
        mid_ = (yb + ya) / 2
        if not (0.10 - EPS <= mid_ < 0.25 - EPS): skipped['mid out of [10,25)'] += 1; continue
        y = outc[mid][0]
        price = round(1 - yb, 4)
        no_pay = 1 - y
        net = (no_pay - price) * 100 - fee_c(price, rnd)
        rows.append(dict(mid=mid, ev=ev, close=close, ts=ts, yb=yb, ya=ya, ymid=mid_, y=y, net=net, src=src))
    # events
    evs = collections.defaultdict(list)
    for r in rows: evs[r['ev']].append(r)
    ev_rows = []
    for ev, rs in evs.items():
        ev_rows.append(dict(ev=ev, close=rs[0]['close'], n=len(rs), net=statistics.mean(r['net'] for r in rs),
                            yes=any(r['y'] >= 0.5 for r in rs), yesn=sum(r['y'] >= 0.5 for r in rs)))
    days = collections.defaultdict(list)
    for e in ev_rows:
        d = datetime.datetime.fromtimestamp(e['close'], datetime.timezone.utc).strftime('%Y-%m-%d')
        days[d].append(e)
    dl = []
    for d in sorted(days):
        es = days[d]
        dl.append(dict(date=d, events=len(es), rungs=sum(e['n'] for e in es),
                       net=statistics.mean(e['net'] for e in es), yes=any(e['yes'] for e in es),
                       yesn=sum(e['yesn'] for e in es)))
    return rows, ev_rows, dl, skipped

def tstat(xs):
    n = len(xs)
    if n < 2: return float('nan')
    sd = statistics.stdev(xs)
    return statistics.mean(xs) / (sd / math.sqrt(n)) if sd > 0 else float('nan')

def report(lo, hi, rnd=True):
    rows, evr, dl, sk = run(lo, hi, rnd)
    print(f"\n===== window {lo}-{hi} h before the market's own close; fee rounding {'up to cent per 100 lot' if rnd else 'none'} =====")
    print('skipped markets by reason:', dict(sk))
    n = len(dl)
    nets = [d['net'] for d in dl]
    print(f"rungs={len(rows)} events={len(evr)} close days={n}")
    print(f"mean YES mid (rung-weighted)={statistics.mean(r['ymid'] for r in rows)*100:.2f}c ; mean NO price paid={statistics.mean(1-r['yb'] for r in rows)*100:.2f}c")
    print(f"YES hit rate: rungs {sum(r['y']>=0.5 for r in rows)}/{len(rows)} = {sum(r['y']>=0.5 for r in rows)/len(rows):.3f}; events {sum(e['yes'] for e in evr)}/{len(evr)}; days {sum(d['yes'] for d in dl)}/{n}")
    print(f"mean net per close day={statistics.mean(nets):.3f}c  sd={statistics.stdev(nets):.3f}  t={tstat(nets):.3f}")
    print(f"mean net per event={statistics.mean(e['net'] for e in evr):.3f}c ; per rung={statistics.mean(r['net'] for r in rows):.3f}c")
    print(f"losing days={sum(x<0 for x in nets)} of {n}; worst day={min(dl,key=lambda d:d['net'])['date']} {min(nets):.2f}c; best {max(nets):.2f}c")
    h = n // 2
    for nm, part in (('first half', dl[:h]), ('second half', dl[h:])):
        xs = [d['net'] for d in part]
        print(f"{nm}: {part[0]['date']}..{part[-1]['date']} days={len(xs)} mean={statistics.mean(xs):.3f}c t={tstat(xs):.2f} losing={sum(x<0 for x in xs)} YES days={sum(d['yes'] for d in part)}")
    print(f"first date in sample={dl[0]['date']} last={dl[-1]['date']}; any date before 2026-09-22: {any(d['date']<'2026-09-22' for d in dl)} ({sum(d['date']<'2026-09-22' for d in dl)} days)")
    print(f"sources of observations: {collections.Counter(r['src'] for r in rows)}")
    print("date, events, rungs, net_c, YES_hit (n rungs YES)")
    for d in dl:
        print(f"{d['date']} ev={d['events']} rungs={d['rungs']} net={d['net']:+8.2f} YES={'Y' if d['yes'] else 'n'} ({d['yesn']})")
    return dl

if __name__ == '__main__':
    print('KXBRENTD markets seen in frames:', len(obs), '; with outcome:', sum(m in outc for m in obs))
    print('frame source: panel.history_frames' + (' + panel.frames (recorded)' if USE_RECORDED else ' only'))
    for lo, hi in ((0.5, 1.5), (1.5, 2.5)):
        report(lo, hi, True)
    print('\n--- sensitivity: unrounded fee ---')
    for lo, hi in ((0.5, 1.5), (1.5, 2.5)):
        _, _, dl, _ = run(lo, hi, False)
        x = [d['net'] for d in dl]; print(lo, hi, f"mean {statistics.mean(x):.3f} t {tstat(x):.2f} n {len(x)}")
