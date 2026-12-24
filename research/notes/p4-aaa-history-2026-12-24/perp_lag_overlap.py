# Overlap / lag check between the wholesale perps (read-only data/) and AAA daily prints. Run from repo root:
#   python3 -I research/notes/p4-aaa-history-2026-12-24/perp_lag_overlap.py
# Reads data/cache/perp_candles.json (hourly OHLCV, [ts,o,h,l,c,v], ts = candle start) and data/meta/perp_bars.json (30-min [ts,mid,ref,spread,open]); never writes data/.
# Convention (as PASSTHROUGH-405): wholesale daily value W(d) = close of the candle stamped 22:00Z on d, forward-filled over weekends/gaps.
# AAA print for date D is known ~04:59Z on D, so W(D-k) with k>=1 is wholesale strictly before the print. No look-ahead.
import csv, json, math, datetime as dt, statistics as st
D = 'research/notes/p4-aaa-history-2026-12-24/'
f = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc)
cand = json.load(open('data/cache/perp_candles.json'))['candles']
bars = json.load(open('data/meta/perp_bars.json'))
def aaa(fn): return {r['date']: float(r['mid']) for r in csv.DictReader(open(D + fn))}
def daily(tk):
    out = {}; rows = cand[tk]
    by = {f(r[0]).strftime('%Y-%m-%d %H'): r[4] for r in rows}
    d0 = f(rows[0][0]).date(); d1 = f(rows[-1][0]).date(); d = d0; last = None; res = {}
    while d <= d1:
        k = d.isoformat() + ' 22'
        if k in by: last = by[k]
        res[d.isoformat()] = (last, k in by); d += dt.timedelta(days=1)
    return res
def corr(x, y):
    mx, my = st.mean(x), st.mean(y); sx = math.sqrt(sum((a-mx)**2 for a in x)); sy = math.sqrt(sum((b-my)**2 for b in y))
    return sum((a-mx)*(b-my) for a, b in zip(x, y)) / (sx*sy) if sx*sy else float('nan')
for name, tk, fn in (('GAS vs RBOB perp (KXRBOBFUTURE)', 'KXRBOBFUTURE', 'gas_prints.csv'), ('DIESEL vs ULSD perp (KXDIESELFUTURE)', 'KXDIESELFUTURE', 'diesel_prints.csv')):
    print('=' * 100); print(name)
    rows = cand[tk]; print('hourly candles: n=%d  %s .. %s' % (len(rows), f(rows[0][0]).strftime('%Y-%m-%d %H:%MZ'), f(rows[-1][0]).strftime('%Y-%m-%d %H:%MZ')))
    b = bars[tk]; print('30-min bars  : n=%d  %s .. %s' % (len(b), f(b[0][0]).strftime('%Y-%m-%d %H:%MZ'), f(b[-1][0]).strftime('%Y-%m-%d %H:%MZ')))
    W = daily(tk); A = aaa(fn)
    days = sorted(d for d in A if d in W and '2026-12-10' <= d <= '2026-12-23')
    print('AAA prints in 1-hour-candle window: %d days (%s..%s); of which wholesale 22Z candle exists on %d (rest forward-filled weekends/gaps)' % (
        len(days), days[0], days[-1], sum(W[d][1] for d in days)))
    bd = set(f(r[0]).strftime('%Y-%m-%d') for r in b)
    bdays = sorted(d for d in A if d in bd and d >= '2026-12-20')
    print('AAA prints that fall in the 30-min-bar window (bars start 12-19 23:30Z): %d (%s)' % (len(bdays), ','.join(x[5:] for x in bdays)))
    wd = [d for d in days if W[d][1]]
    print('wholesale daily moves (c) on trading days:', [(wd[i+1][5:], round((W[wd[i+1]][0]-W[wd[i]][0])*100, 1)) for i in range(len(wd)-1)])
    big = sum(abs(W[wd[i+1]][0]-W[wd[i]][0])*100 >= 3 for i in range(len(wd)-1)); print('trading-day |wholesale move| >= 3c: %d of %d' % (big, len(wd)-1))
    print('\nlevel margin sd, AAA(D) - W(D-k) over the dates where both exist (the PASSTHROUGH-405 metric); n = pairs; margin mean, sd, range (c)')
    for k in range(0, 10):
        ds = [d for d in days if (dt.date.fromisoformat(d)-dt.timedelta(days=k)).isoformat() in W and (dt.date.fromisoformat(d)-dt.timedelta(days=k)).isoformat() >= days[0]]
        m = [(A[d]-W[(dt.date.fromisoformat(d)-dt.timedelta(days=k)).isoformat()][0])*100 for d in ds]
        print('  k=%d n=%2d mean %7.1f sd %5.2f range %5.1f' % (k, len(m), st.mean(m), st.stdev(m), max(m)-min(m)))
    print('\nSAME-DATE comparison (fixes the n-shrinks-with-k artefact above): D = 12-17..12-23 (7 dates, W(D-k) exists for every k=0..7); margin AAA(D)-W(D-k), cents')
    common = [d for d in A if '2026-12-17' <= d <= '2026-12-23']
    for k in range(0, 8):
        m = [(A[d]-W[(dt.date.fromisoformat(d)-dt.timedelta(days=k)).isoformat()][0])*100 for d in sorted(common)]
        print('  k=%d n=%d mean %7.1f sd %5.2f range %5.1f' % (k, len(m), st.mean(m), st.stdev(m), max(m)-min(m)))
    print('\ncorrelation of daily AAA change on D with the 1-day wholesale change ending at D-k (cents), pairs n and 2/sqrt(n):')
    dd = sorted(d for d in A if d in W and '2026-12-10' <= d <= '2026-12-23')
    for k in range(1, 9):
        x = []; y = []
        for i in range(1, len(dd)):
            d = dd[i]; dk = (dt.date.fromisoformat(d)-dt.timedelta(days=k)).isoformat(); dk1 = (dt.date.fromisoformat(d)-dt.timedelta(days=k+1)).isoformat()
            if dk in W and dk1 in W:
                x.append((A[d]-A[dd[i-1]])*100); y.append((W[dk][0]-W[dk1][0])*100)
        print('  k=%d n=%2d corr %+.2f  (2/sqrt(n) = %.2f)  [nonzero wholesale days in sample: %d]' % (k, len(x), corr(x, y), 2/math.sqrt(len(x)), sum(abs(v) > 1e-9 for v in y)))
    print('\ncorrelation using multi-day windows: AAA 3-day change ending D vs wholesale 3-day change ending D-k (overlapping windows; n small):')
    for k in range(1, 8):
        x = []; y = []
        for d in dd:
            i = dd.index(d)
            if i < 3: continue
            dk = (dt.date.fromisoformat(d)-dt.timedelta(days=k)).isoformat(); dk3 = (dt.date.fromisoformat(d)-dt.timedelta(days=k+3)).isoformat()
            if dk in W and dk3 in W:
                x.append((A[d]-A[dd[i-3]])*100); y.append((W[dk][0]-W[dk3][0])*100)
        print('  k=%d n=%2d corr %+.2f  (2/sqrt(n) = %.2f; overlapping windows, effective n is about n/3)' % (k, len(x), corr(x, y), 2/math.sqrt(len(x))))
