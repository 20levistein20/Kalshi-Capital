"""SPREADMR-217 step 2: how does the one live crude head-to-head (KXWTIVSBRENT-26DEC31) track the perp WTI/Brent ratio?
Read-only on data/snaps. Per frame: synthetic YES-WTI quote from BOTH legs' books (bid = max(WTI yb, 1-BRENT ya),
ask = min(WTI ya, 1-BRENT yb)), mid, and the perp ln(WTI/Brent) from open books only.
Question: is the contract's repricing per unit of ratio move larger than its own cost wall (the synthetic spread
+ fee)?  Run: python3 -I research/notes/spreadmr_217_tracking.py
"""
import json, gzip, glob, math, statistics as st, datetime as dt, math
W, B = 'K:KXWTIVSBRENT-26DEC31-WTI', 'K:KXWTIVSBRENT-26DEC31-BRENT'
rows = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    q = {m['id']: m for m in d['markets'] if m['series'] == 'KXWTIVSBRENT'}
    pw, pb = d['perps'].get('P:KXWTIFUTURE'), d['perps'].get('P:KXBRENTFUTURE')
    if W not in q or B not in q or not pw or not pb:
        continue
    bid = max(q[W]['yb'], 1 - q[B]['ya']); ask = min(q[W]['ya'], 1 - q[B]['yb'])
    openp = pw['open'] == 1 and pb['open'] == 1 and (pw['ask'] - pw['bid']) / pw['bid'] < 0.0050 and (pb['ask'] - pb['bid']) / pb['bid'] < 0.0050
    lr = math.log(((pw['bid'] + pw['ask']) / 2 * 100) / ((pb['bid'] + pb['ask']) / 2 * 100))
    rows.append((d['ts'], bid, ask, (bid + ask) / 2, lr, openp))
print('frames with both legs and both perps:', len(rows), ' first', dt.datetime.utcfromtimestamp(rows[0][0]), 'last', dt.datetime.utcfromtimestamp(rows[-1][0]))
mids = [r[3] for r in rows]
print('synthetic YES-WTI mid: distinct values %d, min %.3f, max %.3f, median %.3f' % (len(set(mids)), min(mids), max(mids), st.median(mids)))
sp = [r[2] - r[1] for r in rows]
print('synthetic bid-ask: median %.3f, p10 %.3f, p90 %.3f' % (st.median(sp), sorted(sp)[len(sp)//10], sorted(sp)[9*len(sp)//10]))
good = [r for r in rows if r[5]]
print('frames with both perp books open and < 50 bps wide:', len(good))
# level relation and one-frame changes
x = [r[4] for r in good]; y = [r[3] for r in good]
def corr(a, b):
    ma, mb = st.mean(a), st.mean(b)
    num = sum((p - ma) * (q - mb) for p, q in zip(a, b)); den = math.sqrt(sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b))
    return num / den if den else float('nan')
print('level corr(mid, perp ln ratio) = %.3f ; ln ratio range %.4f..%.4f (%.0f bps) ; mid range %.3f..%.3f' % (corr(x, y), min(x), max(x), 1e4*(max(x)-min(x)), min(y), max(y)))
dx = [x[i] - x[i-1] for i in range(1, len(x))]; dy = [y[i] - y[i-1] for i in range(1, len(y))]
nz = sum(1 for v in dy if abs(v) > 1e-9)
print('one-frame changes: n %d, frames where the mid moved %d (%.0f%%), corr(d mid, d ln ratio) = %.3f' % (len(dy), nz, 100*nz/len(dy), corr(dx, dy)))
# slope of mid on ln ratio (OLS) vs the model delta
mx, my = st.mean(x), st.mean(y)
sl = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sum((a - mx) ** 2 for a in x)
print('OLS slope of YES mid on ln ratio: %.2f cents per 1%% of ratio (n %d, level regression, one regime, autocorrelated: descriptive only)' % (sl * 0.01 * 100, len(x)))
# model delta: P=Phi((ln r - gap)/sd) with gap 1.72%..3.05% and sd 1.19%..2.52% (SPREADMR-214 M1/M1c) -> dP/dlnr = phi(z)/sd
def phi(z): return math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
for name, gap, sd in (('M1c', 0.0172, 0.0119), ('M1', 0.0172, 0.0252), ('M2', 0.0305, 0.0201)):
    z = gap / sd
    print('model %s: z %.2f, P(YES) %.3f, delta = %.1f cents per 1%% ratio move' % (name, z, 0.5 * math.erfc(z / math.sqrt(2)), 100 * 0.01 * phi(z) / sd))
# hourly ln ratio sd from the perp candles (cache), for the lead-lag bound
c = json.load(open('data/cache/perp_candles.json'))
print('candle cache keys', list(c.keys())[:6])

# daily table (UTC date): mean synthetic mid, mean bid/ask, mean ln ratio (open-book frames only), n frames
print('\nper UTC day: n_frames  mean_mid  mean_bid  mean_ask  mean_perp_ln_ratio(open frames)  ratio')
days = {}
for ts, bid, ask, mid, lr, op in rows:
    k = dt.datetime.utcfromtimestamp(ts).date().isoformat(); days.setdefault(k, []).append((bid, ask, mid, lr, op))
for k, v in sorted(days.items()):
    o = [t[3] for t in v if t[4]]
    print(' ', k, len(v), '%.3f %.3f %.3f' % (st.mean(t[2] for t in v), st.mean(t[0] for t in v), st.mean(t[1] for t in v)),
          ('%.4f  ratio %.4f' % (st.mean(o), math.exp(st.mean(o)))) if o else 'no open-book frame')
