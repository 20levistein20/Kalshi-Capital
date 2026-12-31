"""P7 copper artefact check, part (b): does the perp's own book (bid/ask/last/mark/ref) move together?
(1) 30-minute frames (engine.panel.frames; only ~5 frames in 01:30-04:30Z) carry bid/ask/last/mark/ref/ref_ts.
(2) the 2-minute perp tape (engine.perptape.stitch; [ts,bid,ask,last,ref], no mark) gives basis stats and lead/lag."""
import sys, math, datetime as dt, statistics as st
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel, perptape
D = Path('data')
def U(s): return int(dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=dt.timezone.utc).timestamp())
def Z(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%H:%M:%S')
print('== (1) frames')
print('tick_ts  ref_ts   bid    ask    last   mark   ref   | mid-ref(bp) mark-ref(bp) last-ref(bp) spread(bp) | bidsz asksz')
for f in panel.frames(D, start=U('2026-12-31 00:00'), end=U('2026-12-31 05:00')):
    p = f['perps'].get('P:KXCOPPERPERP')
    if not p: continue
    mid = (p['bid'] + p['ask']) / 2
    print(Z(f['ts']), Z(p['ref_ts']), p['bid'], p['ask'], p['last'], p['mark'], p['ref'], '| %7.1f %7.1f %7.1f %7.1f | %s %s' % (
        1e4 * (mid / p['ref'] - 1), 1e4 * (p['mark'] / p['ref'] - 1), 1e4 * (p['last'] / p['ref'] - 1), 1e4 * (p['ask'] - p['bid']) / mid, p['bs'], p['as']))
print('\n== (2) tape basis and lead/lag')
rows = [dict(t=r[0], bid=r[1], ask=r[2], last=r[3], ref=r[4], mid=(r[1] + r[2]) / 2) for r in perptape.stitch(D, start=U('2026-12-30 23:00'), end=U('2026-12-31 05:00'), tickers=['KXCOPPERPERP'])['KXCOPPERPERP']]
def stats(a, b, label):
    xs = [r for r in rows if U(a) <= r['t'] < U(b)]
    mr = [1e4 * (r['mid'] / r['ref'] - 1) for r in xs]; lr = [1e4 * (r['last'] / r['ref'] - 1) for r in xs]; sp = [1e4 * (r['ask'] - r['bid']) / r['mid'] for r in xs]
    print('%-22s n=%3d mid-ref bp: mean %6.2f sd %5.2f maxabs %6.2f | last-ref bp: mean %6.2f sd %5.2f maxabs %6.2f | spread bp median %.2f max %.2f | ref unchanged vs previous tick: %d' % (
        label, len(xs), st.mean(mr), st.pstdev(mr), max(map(abs, mr)), st.mean(lr), st.pstdev(lr), max(map(abs, lr)), st.median(sp), max(sp), sum(1 for a_, b_ in zip(xs, xs[1:]) if a_['ref'] == b_['ref'])))
stats('2026-12-31 00:00', '2026-12-31 02:40', 'before 00:00-02:40')
stats('2026-12-31 02:40', '2026-12-31 03:35', 'during 02:40-03:35')
stats('2026-12-31 03:35', '2026-12-31 05:00', 'after 03:35-05:00')
xs = [r for r in rows if U('2026-12-31 02:40') <= r['t'] < U('2026-12-31 03:35')]
dref = [math.log(b['ref'] / a['ref']) for a, b in zip(xs, xs[1:])]
dmid = [math.log(b['mid'] / a['mid']) for a, b in zip(xs, xs[1:])]
dlast = [math.log(b['last'] / a['last']) for a, b in zip(xs, xs[1:])]
def corr(x, y):
    mx, my = st.mean(x), st.mean(y); return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))
print('\nlead/lag over the move, 2-min log changes (n=%d): corr(dref_t,dmid_t)=%.3f  corr(dref_t,dmid_t+1)=%.3f  corr(dref_t+1,dmid_t)=%.3f  corr(dref_t,dlast_t)=%.3f' % (
    len(dref), corr(dref, dmid), corr(dref[:-1], dmid[1:]), corr(dref[1:], dmid[:-1]), corr(dref, dlast)))
base = [r for r in rows if r['t'] <= U('2026-12-31 02:28')][-1]
print('\nbase tick', Z(base['t']), 'ref', base['ref'], 'mid', round(base['mid'], 4), 'last', base['last'])
for thr in (0.01, 0.02, 0.05, 0.10):
    out = []
    for k in ('ref', 'mid', 'last'):
        f = next((r for r in rows if r['t'] > base['t'] and r[k] >= base[k] * (1 + thr)), None)
        out.append('%s %s' % (k, Z(f['t']) if f else 'never'))
    print('first tick >= +%2d%% vs base:' % int(thr * 100), ' | '.join(out))
w = [r for r in rows if base['t'] < r['t'] <= U('2026-12-31 05:00')]
mx = max(w, key=lambda r: r['ref'])
print('max ref in 02:28-05:00', mx['ref'], Z(mx['t']), '  +%.2f%% vs base ref' % (100 * (mx['ref'] / base['ref'] - 1)))
# the largest 2-minute ref step
steps = sorted(((math.log(b['ref'] / a['ref']), Z(a['t']), Z(b['t'])) for a, b in zip(w, w[1:])), reverse=True)[:4]
print('largest 2-min ref steps (log, from, to):', [(round(s[0], 4), s[1], s[2]) for s in steps])
