"""Kill-condition arithmetic for OVERREACT-802 and MAKER-801 against the ledger. python3 -I <this>. Read-only on data/."""
import json, glob, gzip, math, statistics as st, datetime as dt
ROOT = '/home/claude/kalshi-capital/'
U = lambda t: dt.datetime.fromtimestamp(t, dt.UTC).strftime('%Y-%m-%d %H:%MZ')
frames = []
for f in sorted(glob.glob(ROOT + 'data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f, 'rt'))
    if d.get('ok'): frames.append((d['ts'], {m['id']: m for m in d['markets']}))
frames.sort(key=lambda x: x[0])
fills = [json.loads(l) for f in sorted(glob.glob(ROOT + 'data/fills/*.jsonl')) for l in open(f)]
acct = {b: json.load(open(ROOT + 'data/accounts/%s.json' % b)) for b in ('P8-01', 'P8-02', 'P8-03', 'P8-04')}
print('== clocks')
for b, a in acct.items():
    print(b, 'born', U(a['born']), 'died', U(a['died']) if a.get('died') else '-', 'paused', a['paused'], 'status', a['status'],
          '| +5d idle', U(a['born'] + 5 * 86400), '| +21d', U(a['born'] + 21 * 86400), '| rookie_until', U(a['rookie_until']))
mk = [m for m in frames[-1][1].values() if m['series'] == 'KXGOLDD'][:1]
print('KXGOLDD fee field (latest frame):', mk[0]['fee'] if mk else 'none', '-> [kind, multiplier, maker_flag]; maker flag 0 = no maker fee')

# ---- MAKER-801: independent markout of P8-01's 15 maker fills at the NEXT recorded frame (and +2) vs fill price
print('\n== MAKER-801 / P8-01: next-frame markout vs fill price (fee 0 on KXGOLDD maker)')
def mid(tok, side, fr):
    m = fr[1].get(tok)
    if not m: return None
    b, a = (m.get('yb'), m.get('ya')) if side == 'Y' else (m.get('nb'), m.get('na'))
    if b is None or a is None: return None
    return (a + b) / 2, b
rows = []
for r in [x for x in fills if x['bot'] == 'P8-01' and x['side'] == 'buy']:
    tok, side = r['inst'].rsplit(':', 1)
    nxt = [fr for fr in frames if fr[0] > r['ts'] + 150]      # first frame at least 150 s after the fill (> one tick's quote fetch)
    out = []
    for k in (0, 1):
        v = mid(tok, side, nxt[k]) if len(nxt) > k else None
        out.append(None if v is None else (v[0] - r['px'], v[1] - r['px']))
    rows.append((r, out))
    print(U(r['ts']), r['inst'][-8:], 'qty %3d px %.2f  edge_booked %+.4f | +1 frame mid %s bid %s | +2 frames mid %s bid %s' % (r['qty'], r['px'], r['edge'],
          *(('%+.3f' % out[0][0], '%+.3f' % out[0][1]) if out[0] else ('-', '-')), *(('%+.3f' % out[1][0], '%+.3f' % out[1][1]) if out[1] else ('-', '-'))))
for k, name in ((0, '+1 frame'), (1, '+2 frames')):
    v = [(r['qty'], o[k][0], o[k][1]) for r, o in rows if o[k]]
    q = sum(x[0] for x in v)
    print(name, 'n_fills', len(v), 'lots', q, 'qty-weighted mid markout %+.4f bid markout %+.4f' % (sum(x[0] * x[1] for x in v) / q, sum(x[0] * x[2] for x in v) / q),
          '| booked edge qty-weighted %+.4f' % (sum(r['qty'] * r['edge'] for r, _ in rows) / sum(r['qty'] for r, _ in rows)))
# by rung (independent clusters = rung-sessions)
for tok in ('T3648:Y', 'T3678:N'):
    v = [(r['qty'], o[0][0]) for r, o in rows if r['inst'].endswith(tok) and o[0]]
    if v: print(tok, 'fills', len(v), 'qty-weighted +1-frame mid markout %+.4f' % (sum(a * b for a, b in v) / sum(a for a, _ in v)))
vals = [o[0][0] for _, o in rows if o[0]]
sd = st.pstdev(vals); print('per-fill +1 frame mid markout: mean %+.4f sd %.4f n %d' % (st.mean(vals), sd, len(vals)))
# power: fills needed to resolve a +1c markout at 80% power, one-sided 5% (z 1.645 + 0.842), treating fills as independent (generous: they are 2 rungs of one ladder)
for delta in (0.01, 0.005):
    print('fills needed to detect %.1fc markout with sd %.1fc: %d (independent fills; this sample is ONE ladder-event: effective n = 1)' % (delta * 100, sd * 100, math.ceil(((1.645 + 0.842) * sd / delta) ** 2)))
print('P8-01 pace: 15 fills in %.2f h of life; 12 of them on one rung within %.0f min' % ((acct['P8-01']['died'] - acct['P8-01']['born']) / 3600, (1797803921.949682 - 1797801181.3244603) / 60))

# ---- OVERREACT-802: how many settled fades, and what n could prove
print('\n== OVERREACT-802 fades (P8-02 + P8-03 forks): per-position, equal weight and lot weight')
pos = [  # name, lots, avg cost, ledger net (exit-or-settled), held-to-settle net, settled-by-bot?, ladder-event
    ('P8-02 Brent T88 YES', 250, 0.47, 128.14, 128.14, True, 'KXBRENTD-26DEC2117'),
    ('P8-02 gold T3638 YES', 1, 0.57, 0.02, -0.59, False, 'KXGOLDD-26DEC2117'),
    ('P8-02 WTI T81.49 NO', 14, 0.07, -1.05, -1.05, True, 'KXWTI-26DEC2118'),
    ('P8-03 gold T3618 NO', 1071, 0.2571, 216.33, -289.72, False, 'KXGOLDD-26DEC2117'),
]
for n, l, c, led, hs, sb, ev in pos:
    print('%-24s lots %5d  ledger %8.2f (%+.4f/ct)  held-to-settle %8.2f (%+.4f/ct)  settled-by-bot %s' % (n, l, led, led / l, hs, hs / l, sb))
eq_l = st.mean(p[3] / p[1] for p in pos); eq_h = st.mean(p[4] / p[1] for p in pos)
print('equal-weight per position: ledger %+.4f/ct, held-to-settle %+.4f/ct' % (eq_l, eq_h))
L = sum(p[1] for p in pos); print('lot-weight: ledger %+.4f/ct, held-to-settle %+.4f/ct, lots %d' % (sum(p[3] for p in pos) / L, sum(p[4] for p in pos) / L, L))
print('fades settled by the bot itself: %d of %d positions (kill clause needs 60); ladder-events: %d (all on 2026-12-21)' % (sum(p[5] for p in pos), len(pos), len({p[6] for p in pos})))
print('P8-02 account: n_settled', acct['P8-02']['n_settled'], 'paused', acct['P8-02']['paused'], '(a paused bot cannot take a new fade); P8-03 retired -> no fade bot of this idea can trade')
# settlement-payoff power: per-contract payoff sd = sqrt(p(1-p)); p at entry
for p in (0.25, 0.47):
    s = math.sqrt(p * (1 - p))
    print('entry p=%.2f payoff sd/ct %.3f:' % (p, s), ' n for +3c: %d, +5c: %d, +10c: %d settled independent fades (80%% power, one-sided 5%%); with n=60 the detectable edge is %.1fc' % (
        math.ceil(((1.645 + 0.842) * s / 0.03) ** 2), math.ceil(((1.645 + 0.842) * s / 0.05) ** 2), math.ceil(((1.645 + 0.842) * s / 0.10) ** 2), 100 * (1.645 + 0.842) * s / math.sqrt(60)))
# mid-change criterion from the 4 entries (from overreact_2026_12_22d_fade_markout.out.txt): held-side mid F0 -> F+1
mc = {'Brent': 0.58 - 0.46, 'gold3638': 0.635 - 0.565, 'WTI': 0.035 - 0.055, 'gold3618(P8-03)': 0.70 - 0.275}
print('held-side mid change F0->F+1 (c):', {k: round(v * 100, 1) for k, v in mc.items()}, 'mean %.1fc sd %.1fc, positive in %d of 4' % (100 * st.mean(mc.values()), 100 * st.stdev(mc.values()), sum(v > 0 for v in mc.values())))
sdm = st.stdev(mc.values()); print('at that sd, n for the mid-change test to resolve +2c: %d; +5c: %d (independent fades)' % (math.ceil(((1.645 + 0.842) * sdm / 0.02) ** 2), math.ceil(((1.645 + 0.842) * sdm / 0.05) ** 2)))
