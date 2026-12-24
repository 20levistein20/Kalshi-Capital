"""OVERREACT-843: does a ONE-SIDED quote retreat on a perp-linked daily-ladder rung carry information?
(gap-list item 6 of OVERREACT-833 and direction (b) of OVERREACT-816: "which side of the book moved first")

PRE-DECLARED (written before any outcome was computed; counts were looked at first, via the funnel):
  Universe: six daily ladders KXGOLDD KXSILVERD KXCOPPERD KXBRENTD KXNATGASD KXWTI ('greater' rungs), consecutive
    30-min frames (gap 1500-2400 s), rung mid 0.10-0.90 at t, time to close >= 1.0 h at t, both sides quoted at
    t-1, t and t+1, size at the touch >= 5 lots.
  Perp control: expected rung move over a frame = slope x dS, slope = -(mid[K+] - mid[K-]) / (K+ - K-) from the
    neighbouring rungs of the SAME frame (ladder-implied density, per ladder unit), dS = (ref_b - ref_a)/cs of the
    mapped perp between the two frames. Residual retreat uses only frames t-1 and t.
  Signal at t (information at t only): e = slope_t x dS(t-1 -> t) in cents; ra = d_ask - e, rb = d_bid - e (cents).
    ASK-RETREAT  : ra >= +2.0 and |rb| <= 1.0     BID-RETREAT : rb <= -2.0 and |ra| <= 1.0
    (a one-sided widening that the perp does not explain).
  Two rival readings, both pre-declared:
    INFO   (continuation): ask-retreat -> mid rises; bid-retreat -> mid falls   (the maker who leaves sees the move)
    ABSENT (reversion)   : the quote returns -> mid falls after ask-retreat, rises after bid-retreat
  Outcome X: forward excess move of the mid, t -> t+1, in cents, minus slope_t x dS(t -> t+1), signed by INFO.
  Trade test (taker): INFO side buys YES at ask_t (ask-retreat) or buys NO at 1-bid_t (bid-retreat); marked at the
    t+1 mid; fee = engine.fees.kalshi_fee at 25 lots / 25. ABSENT side mirrored (buy NO after ask-retreat, i.e.
    sell into the retreated ask side's... evaluated at the OPPOSITE touch).
  Cluster = event x UTC day (all rungs of one ladder-day move together); statistic = mean of cluster means; 90%
    bootstrap over clusters, seed 843. Null: the same X computed on frames with NO retreat (|ra|,|rb| < 0.5c), signed by
    a random coin (so the null shows the bias of the control itself).
  KILL (pre-declared): the pre-declared reading's net-at-mid taker P&L has a 90% upper bound < +1.0c, OR the gross
    excess |X| is under the taker wall (fee + half-spread). Sample too small if clusters < 8 per direction.
"""
import gzip, json, glob, math, sys, os, random, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
from engine.fees import kalshi_fee

SER = {'KXGOLDD': 'P:KXGOLDPERP', 'KXSILVERD': 'P:KXSILVERPERP', 'KXCOPPERD': 'P:KXCOPPERPERP',
       'KXBRENTD': 'P:KXBRENTFUTURE', 'KXNATGASD': 'P:KXHHGASFUTURE', 'KXWTI': 'P:KXWTIFUTURE'}
LOT = 25
frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    if not d.get('ok', True):
        continue
    frames.append(d)
frames.sort(key=lambda d: d['ts'])
print('frames', len(frames), 'from', frames[0]['ts'], 'to', frames[-1]['ts'])

# per frame: {event: [(K, mid, yb, ya, ybs, yas, id, close)]}, perp level
def index(d):
    ev = collections.defaultdict(list)
    for m in d['markets']:
        s = m.get('series')
        if s not in SER: continue
        st = m.get('strike') or {}
        if st.get('type') != 'greater' or st.get('floor') is None: continue
        yb, ya = m.get('yb'), m.get('ya')
        if not yb or not ya or ya <= yb: continue
        ev[m['event']].append(dict(K=st['floor'], yb=yb, ya=ya, mid=(yb + ya) / 2, ybs=m.get('ybs', 0), yas=m.get('yas', 0),
                                   id=m['id'], close=m['close'], ser=s))
    for v in ev.values(): v.sort(key=lambda r: r['K'])
    lv = {}
    for s, p in SER.items():
        q = d['perps'].get(p)
        if q and q.get('ref') and q.get('cs'): lv[s] = q['ref'] / q['cs']
    return ev, lv

idx = [index(d) for d in frames]

def slope(rungs, i):
    """-d mid / dK from neighbours (per ladder unit), positive for a normal ladder."""
    lo = rungs[i - 1] if i > 0 else rungs[i]
    hi = rungs[i + 1] if i + 1 < len(rungs) else rungs[i]
    if hi['K'] == lo['K']: return None
    return -(hi['mid'] - lo['mid']) / (hi['K'] - lo['K'])

funnel = collections.Counter()
rows = []   # one per rung-frame triple
for t in range(1, len(frames) - 1):
    d0, d1, d2 = frames[t - 1], frames[t], frames[t + 1]
    g1, g2 = d1['ts'] - d0['ts'], d2['ts'] - d1['ts']
    if not (1500 <= g1 <= 2400 and 1500 <= g2 <= 2400):
        funnel['gap'] += 1; continue
    e0, l0 = idx[t - 1]; e1, l1 = idx[t]; e2, l2 = idx[t + 1]
    for ev, rs1 in e1.items():
        if ev not in e0 or ev not in e2: funnel['event missing'] += 1; continue
        p0 = {r['id']: r for r in e0[ev]}; p2 = {r['id']: r for r in e2[ev]}
        ser = rs1[0]['ser']
        if ser not in l0 or ser not in l1 or ser not in l2: funnel['no perp'] += 1; continue
        dS01 = l1[ser] - l0[ser]; dS12 = l2[ser] - l1[ser]
        for i, r in enumerate(rs1):
            funnel['rung-frames'] += 1
            if not (0.10 <= r['mid'] <= 0.90): funnel['mid out'] += 1; continue
            if (r['close'] - d1['ts']) / 3600 < 1.0: funnel['<1h'] += 1; continue
            if r['id'] not in p0 or r['id'] not in p2: funnel['rung missing'] += 1; continue
            a, c = p0[r['id']], p2[r['id']]
            if min(r['ybs'], r['yas'], a['ybs'], a['yas']) < 5: funnel['thin'] += 1; continue
            sl = slope(rs1, i)
            if sl is None: funnel['no slope'] += 1; continue
            e = 100 * sl * dS01
            ra = 100 * (r['ya'] - a['ya']) - e
            rb = 100 * (r['yb'] - a['yb']) - e
            ef = 100 * sl * dS12
            fwd = 100 * (c['mid'] - r['mid']) - ef
            rows.append(dict(ev=ev, day=int(d1['ts'] // 86400), ser=ser, ra=ra, rb=rb, fwd=fwd, raw=100 * (c['mid'] - r['mid']),
                             ya=r['ya'], yb=r['yb'], ya1=c['ya'], yb1=c['yb'], ya0=a['ya'], yb0=a['yb'], mid1=c['mid'], midt=r['mid'], hs=50 * (r['ya'] - r['yb']), ts=d1['ts'],
                             e=e, ef=ef, ttc=(r['close'] - d1['ts']) / 3600))
print('funnel', dict(funnel))
print('usable rung-frame triples', len(rows), 'event-days', len({(r['ev'], r['day']) for r in rows}))

ask = [r for r in rows if r['ra'] >= 2.0 and abs(r['rb']) <= 1.0]
bid = [r for r in rows if r['rb'] <= -2.0 and abs(r['ra']) <= 1.0]
null = [r for r in rows if abs(r['ra']) < 0.5 and abs(r['rb']) < 0.5]
print('ASK-RETREAT n=%d clusters=%d | BID-RETREAT n=%d clusters=%d | NULL (no retreat) n=%d clusters=%d' % (
    len(ask), len({(r['ev'], r['day']) for r in ask}), len(bid), len({(r['ev'], r['day']) for r in bid}),
    len(null), len({(r['ev'], r['day']) for r in null})))

def cmean(rs, fn):
    cl = collections.defaultdict(list)
    for r in rs: cl[(r['ev'], r['day'])].append(fn(r))
    return [sum(v) / len(v) for v in cl.values()]

def boot(vals, n=4000, seed=843):
    if not vals: return (float('nan'),) * 3
    rnd = random.Random(seed); m = sum(vals) / len(vals); bs = []
    for _ in range(n):
        s = [vals[rnd.randrange(len(vals))] for _ in vals]; bs.append(sum(s) / len(s))
    bs.sort(); return m, bs[int(.05 * n)], bs[int(.95 * n)]

def fee_c(px): return 100 * kalshi_fee(px, LOT, 1.0, False, False) / LOT

def report(name, rs, sign_info):
    """sign_info: +1 for ask-retreat (INFO = buy YES), -1 for bid-retreat (INFO = buy NO)"""
    if not rs:
        print(name, 'empty'); return
    # excess move signed by INFO
    gi = cmean(rs, lambda r: sign_info * r['fwd'])
    mi = boot(gi)
    print('\n%s: n=%d clusters=%d' % (name, len(rs), len(gi)))
    print('  INFO-signed perp-controlled excess forward mid move (cents): mean %.2f  90%% [%.2f, %.2f]' % mi)
    print('  raw (uncontrolled) INFO-signed forward mid move: %.2f' % boot(cmean(rs, lambda r: sign_info * r['raw']))[0])
    print('  median |retreat| %.2fc; mean half-spread at t %.2fc; mean fee/ct %.2fc' % (
        sorted(abs(r['ra']) if sign_info > 0 else abs(r['rb']) for r in rs)[len(rs) // 2],
        sum(r['hs'] for r in rs) / len(rs), sum(fee_c(r['ya'] if sign_info > 0 else 1 - r['yb']) for r in rs) / len(rs)))
    # taker P&L at the mid mark: INFO buys YES at ask (sign +1) / NO at 1-yb (sign -1); ABSENT is the mirror trade at the other touch
    def pnl_info(r):
        if sign_info > 0: return 100 * (r['mid1'] - r['ya']) - fee_c(r['ya'])
        return 100 * ((1 - r['mid1']) - (1 - r['yb'])) - fee_c(1 - r['yb'])
    def pnl_abs(r):
        if sign_info > 0: return 100 * ((1 - r['mid1']) - (1 - r['yb'])) - fee_c(1 - r['yb'])
        return 100 * (r['mid1'] - r['ya']) - fee_c(r['ya'])
    print('  taker net at t+1 mid, INFO  trade: mean %.2f  90%% [%.2f, %.2f]' % boot(cmean(rs, pnl_info)))
    print('  taker net at t+1 mid, ABSENT trade: mean %.2f  90%% [%.2f, %.2f]' % boot(cmean(rs, pnl_abs)))
    return gi

gA = report('ASK-RETREAT', ask, +1)
gB = report('BID-RETREAT', bid, -1)
# pooled INFO excess
pool = (cmean(ask, lambda r: r['fwd']) if ask else []) + (cmean(bid, lambda r: -r['fwd']) if bid else [])
print('\nPOOLED INFO-signed excess (ask-retreat up, bid-retreat down): mean %.2f  90%% [%.2f, %.2f]  clusters %d' % (boot(pool) + (len(pool),)))

# null: same control, random sign, no-retreat frames
rnd = random.Random(8430)
nv = []
for r in null:
    nv.append((r, 1 if rnd.random() < 0.5 else -1))
cl = collections.defaultdict(list)
for r, s in nv: cl[(r['ev'], r['day'])].append(s * r['fwd'])
nvals = [sum(v) / len(v) for v in cl.values()]
print('NULL (no retreat, random sign) excess: mean %.2f 90%% [%.2f, %.2f]  clusters %d' % (boot(nvals) + (len(nvals),)))
print('NULL spread of |fwd| (cents): mean %.2f; same for retreat rows: %.2f' % (
    sum(abs(r['fwd']) for r in null) / max(1, len(null)), sum(abs(r['fwd']) for r in ask + bid) / max(1, len(ask + bid))))

# by series and by time to close
print('\nby series (retreat rows, INFO-signed excess, rung-frames / clusters):')
for s in SER:
    rs = [r for r in ask + bid if r['ser'] == s]
    if not rs: continue
    v = [(r['fwd'] if r in ask else -r['fwd']) for r in rs]
    print('  %-10s n=%3d clusters=%2d mean %.2f' % (s, len(rs), len({(r['ev'], r['day']) for r in rs}), sum(v) / len(v)))
print('retreat frequency: %.2f%% of usable triples (ask %.2f%%, bid %.2f%%)' % (
    100 * len(ask + bid) / max(1, len(rows)), 100 * len(ask) / max(1, len(rows)), 100 * len(bid) / max(1, len(rows))))

# power: cluster sd -> min detectable
if pool:
    m = sum(pool) / len(pool); sd = (sum((x - m) ** 2 for x in pool) / max(1, len(pool) - 1)) ** .5
    print('\nPOWER: cluster sd %.2fc over %d clusters -> se %.2fc; a 90%% interval half-width of %.2fc; wall to beat ~ 2.3-3.1c' % (
        sd, len(pool), sd / math.sqrt(len(pool)), 1.645 * sd / math.sqrt(len(pool))))


# ---- retrace of the retreating side (does the quote come back by t+1?) and sensitivity (printed, not selected)
print('\nRETRACE of the retreating quote by t+1 (cents, retreat = quote at t minus quote at t-1, perp-uncontrolled):')
if ask:
    mv = [100 * (r['ya'] - r['ya0']) for r in ask]; bk = [100 * (r['ya'] - r['ya1']) for r in ask]
    print('  ask-retreat: mean retreat %.2fc, mean give-back by t+1 %.2fc (%.0f%% of it); share fully back within 1c: %.0f%%' % (
        sum(mv) / len(mv), sum(bk) / len(bk), 100 * sum(bk) / sum(mv), 100 * sum(1 for r in ask if abs(r['ya1'] - r['ya0']) <= 0.01) / len(ask)))
if bid:
    mv = [100 * (r['yb0'] - r['yb']) for r in bid]; bk = [100 * (r['yb1'] - r['yb']) for r in bid]
    print('  bid-retreat: mean retreat %.2fc, mean give-back by t+1 %.2fc (%.0f%% of it); share fully back within 1c: %.0f%%' % (
        sum(mv) / len(mv), sum(bk) / len(bk), 100 * sum(bk) / sum(mv), 100 * sum(1 for r in bid if abs(r['yb1'] - r['yb0']) <= 0.01) / len(bid)))
print('\nSENSITIVITY of the pooled INFO-signed excess to the retreat threshold (clusters in brackets):')
for th in (1.0, 1.5, 2.0, 3.0, 4.0):
    a = [r for r in rows if r['ra'] >= th and abs(r['rb']) <= 1.0]
    b = [r for r in rows if r['rb'] <= -th and abs(r['ra']) <= 1.0]
    v = (cmean(a, lambda r: r['fwd']) if a else []) + (cmean(b, lambda r: -r['fwd']) if b else [])
    if v:
        m, lo, hi = boot(v)
        print('  threshold %.1fc: n=%3d  mean %.2f  90%% [%.2f, %.2f]  (%d clusters)' % (th, len(a) + len(b), m, lo, hi, len(v)))
# does retreat flag a high-variance state? (descriptive; the mid of a wide book is noisy by construction)
w = [r for r in rows if r['hs'] >= 2.5]
print('\nwide-spread control (half-spread >= 2.5c, any retreat state) mean |fwd| %.2fc over %d rows vs retreat rows %.2fc' % (
    sum(abs(r['fwd']) for r in w) / max(1, len(w)), len(w), sum(abs(r['fwd']) for r in ask + bid) / max(1, len(ask + bid))))
