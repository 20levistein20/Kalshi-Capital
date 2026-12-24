"""MAKER-813 measurement: sub-penny (tick 0.001) far-tail books, a post-only NO bid one tick inside the touch.

Run from the repo root:  python3 -I research/notes/maker-813-subpenny-tail.py   (reads data/ and fund/risk.py only)
Deterministic, no network, no Kalshi tool, writes nothing. Output: research/notes/maker-813-subpenny-tail.out.txt

PRE-DECLARED RULES (written before the first fill count was looked at)
  Universe   every `commodities` market in data/snaps whose recorded `tick` is 0.001 (the sub-penny books).
  Quote      at frame t, if YES ask - YES bid >= 2 ticks (so there is room to improve) and YES ask <= 0.05:
             rest a post-only NO bid at 1 - (YES ask - tick), i.e. SELL YES one tick inside the ask.
             Improving the best NO bid -> queue ahead 0 (engine/broker.py _queue_ahead).  Maker fee 0
             (fee flag ['k', 1.0, 0] on every one of these series; engine/fees.py).
  Fill       engine/broker.py process_resting: a recorded print after the order's ts, taker side 'yes', print
             price >= our YES ask, counts at maker_print_fraction 0.5; fill at our limit.  Life: 1 frame (A)
             or 8 frames (B).  The tape is partial (3-25% of volume), so fills are a floor.
  Size       500 contracts per quote (= 0.5% of a $100k pod / 0.996, the per-market worst-case-loss cap).
  Markout    per filled contract, cents, NO bought at (1 - L_yes), marked at the NEXT frame's NO bid
             (1 - YES ask(t+1)) = L_yes - ask(t+1);  and to the LAST recorded frame.  Not an outcome:
             nothing here has settled (Dec-31 close).
  Fair bound P(max settle >= K) from the WTI perp's 30-day hourly candles (no future bar used for any
             frame: sigma is the trailing realised sigma of the candles up to the last frame), reflection
             principle, continuous barrier (upper bound for 5 discrete settles), vol multipliers 1x..4x.
  Clusters   strike x day for the markout; the interval is a bootstrap over strike-days (seeded).
"""
import sys, json, gzip, glob, math, random, collections, datetime as dt
sys.dont_write_bytecode = True
sys.path.insert(0, '.')
from fund import risk as R          # read-only import of the locked fractions

random.seed(813)
UTC = dt.timezone.utc
def hh(t): return dt.datetime.fromtimestamp(t, UTC).strftime('%m-%d %H:%MZ')

# ---------------------------------------------------------------- load frames and tape
frames = []
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    frames.append((d['ts'], {m['id']: m for m in d['markets']}, d.get('perps') or {}))
T = [x[0] for x in frames]
prints = {}
for f in sorted(glob.glob('data/episodes/*/steps.jsonl.gz')):
    for l in gzip.open(f):
        for t in json.loads(l).get('trades') or []:
            prints[('K:' + t['t'], t['ts'], t['yp'], t['n'], t['side'])] = 1
by_mkt = collections.defaultdict(list)
for (mid, ts, yp, n, side) in prints:
    by_mkt[mid].append((ts, yp, n, side))
for v in by_mkt.values():
    v.sort()
print(f"frames {len(frames)}  {hh(T[0])} .. {hh(T[-1])};  unique prints {len(prints)}")

# ---------------------------------------------------------------- A. census of tick-0.001 books
sub = {}
for ts, ms, _ in frames:
    for mid, m in ms.items():
        if m.get('tick') == 0.001 and m.get('cat') == 'commodities':
            sub.setdefault(mid, []).append((ts, m))
print("\nA. CENSUS of tick-0.001 commodity books (every frame in which the market is recorded)")
print(f"{'market':44s} {'frames':>6s} {'quoted':>6s} {'med spr(ticks)':>14s} {'med bid':>8s} {'med ask':>8s} "
      f"{'med ybs':>9s} {'med yas':>9s} {'dVol/day':>9s} {'tape ctr':>9s}")
days = (T[-1] - T[0]) / 86400.0
census = {}
for mid, v in sorted(sub.items()):
    q = [(m['yb'], m['ya'], m['ybs'], m['yas']) for _, m in v if m.get('yb') is not None and m.get('ya') is not None]
    if not q:
        continue
    spr = sorted(round((a - b) / 0.001) for b, a, _, _ in q)
    med = lambda xs: sorted(xs)[len(xs) // 2]
    dvol = (v[-1][1].get('vol') or 0) - (v[0][1].get('vol') or 0)
    tape = sum(x[2] for x in by_mkt.get(mid, []))
    census[mid] = dict(n=len(v), q=len(q), spr=med(spr))
    print(f"{mid[2:]:44s} {len(v):6d} {len(q):6d} {med(spr):14d} {med([x[0] for x in q]):8.3f} {med([x[1] for x in q]):8.3f} "
          f"{med([x[2] or 0 for x in q]):9.0f} {med([x[3] or 0 for x in q]):9.0f} {dvol / days:9.0f} {tape:9.0f}")

# ---------------------------------------------------------------- B. fill simulation (broker rule)
TICK = 0.001
def simulate(life_frames, qty=500, ask_max=0.05):
    out = []   # one row per (market, frame) quote: dict
    for i in range(len(frames) - 1):
        ts, ms, _ = frames[i]
        for mid, m in ms.items():
            if m.get('tick') != TICK or m.get('cat') != 'commodities':
                continue
            yb, ya = m.get('yb'), m.get('ya')
            if yb is None or ya is None or ya > ask_max or (ya - yb) < 2 * TICK - 1e-9:
                continue
            L = round(ya - TICK, 6)                 # our YES ask  == NO bid at 1 - L
            horizon = frames[min(len(frames) - 1, i + life_frames)][0]
            got = 0.0
            for (pts, yp, n, side) in by_mkt.get(mid, []):
                if pts <= ts or pts > horizon:
                    continue
                if side == 'yes' and yp >= L - 1e-9:
                    got += 0.5 * n
            fill = min(float(qty), math.floor(got))
            row = dict(mid=mid, i=i, ts=ts, L=L, ya=ya, yb=yb, fill=fill, offered=0.0)
            if fill >= 1:
                # next-frame mark of the NO token: NO bid = 1 - YES ask(t+1)
                m1 = frames[i + 1][1].get(mid)
                row['mk1'] = None if (m1 is None or m1.get('ya') is None) else L - m1['ya']
                mL = frames[-1][1].get(mid)
                row['mkL'] = None if (mL is None or mL.get('ya') is None) else L - mL['ya']
            out.append(row)
    return out

def boot(vals_w, cl, B=4000):
    """cluster bootstrap of the weighted mean; vals_w = list of (cluster, value, weight)"""
    cs = collections.defaultdict(lambda: [0.0, 0.0])
    for c, v, w in vals_w:
        cs[c][0] += v * w; cs[c][1] += w
    keys = list(cs)
    if not keys:
        return (float('nan'),) * 3
    def stat(sel):
        a = sum(cs[k][0] for k in sel); b = sum(cs[k][1] for k in sel)
        return a / b if b else float('nan')
    pt = stat(keys)
    bs = sorted(stat([random.choice(keys) for _ in keys]) for _ in range(B))
    return pt, bs[int(.025 * B)], bs[int(.975 * B)]

for name, life in (("A: rest 1 frame (30 min)", 1), ("B: rest 8 frames (4 h)", 8)):
    rows = simulate(life)
    nq = len(rows); nf = sum(1 for r in rows if r['fill'] >= 1)
    ctr = sum(r['fill'] for r in rows)
    notional = sum(r['fill'] * (1 - r['L']) for r in rows)
    sold_yes_value = sum(r['fill'] * r['L'] for r in rows)         # cents*0.01: premium collected
    print(f"\nB. FILL SIMULATION {name}: quotes {nq}, quotes with a fill {nf}, contracts filled {ctr:.0f}, "
          f"premium collected ${sold_yes_value:.2f} on NO cost ${notional:.2f}")
    by_s = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for r in rows:
        s = r['mid'].split('-')[0][2:]
        by_s[s][0] += 1; by_s[s][1] += r['fill']; by_s[s][2] += r['fill'] * r['L']
    for s, v in sorted(by_s.items()):
        print(f"   {s:16s} quotes {v[0]:5d}  contracts {v[1]:8.0f}  premium ${v[2]:7.2f}")
    fl = [r for r in rows if r['fill'] >= 1]
    for key, lab in (('mk1', 'next-frame NO-bid mark'), ('mkL', 'last-frame NO-bid mark')):
        vw = [(f"{r['mid']}|{dt.datetime.fromtimestamp(r['ts'], UTC):%m-%d}", r[key] * 100, r['fill'])
              for r in fl if r.get(key) is not None]
        if vw:
            pt, lo, hi = boot(vw, None)
            ncl = len(set(c for c, _, _ in vw))
            print(f"   markout {lab}: {pt:+.3f}c/ct  95% [{lo:+.3f}, {hi:+.3f}]  fills {len(vw)}  strike-day clusters {ncl}"
                  f"  mean premium per ct {100 * sum(r['fill'] * r['L'] for r in fl) / max(1, sum(r['fill'] for r in fl)):.3f}c")
        else:
            print(f"   markout {lab}: no fills with a later quote")

# ---------------------------------------------------------------- C. tape ceiling (no queue, no 50% rule)
print("\nC. TAPE CEILING per day: every recorded taker-YES print at <= 0.05 on tick-0.001 markets (what a perfect quote could ever have sold)")
cap = collections.defaultdict(lambda: [0, 0.0, 0.0])
for mid, v in by_mkt.items():
    if mid in sub:
        for (ts, yp, n, side) in v:
            if side == 'yes' and yp <= 0.05:
                s = mid.split('-')[0][2:]
                cap[s][0] += 1; cap[s][1] += n; cap[s][2] += n * yp
for s, v in sorted(cap.items()):
    print(f"   {s:16s} prints {v[0]:4d} contracts {v[1]:9.0f} premium ${v[2]:8.2f}  over {days:.2f} days -> ${v[2] / days:6.2f}/day at 100% share, ${0.5 * v[2] / days:6.2f}/day at the 50% print rule")

# ---------------------------------------------------------------- D. fair bound for KXWTIMAX strikes
print("\nD. FAIR BOUND for KXWTIMAX strikes (P(some Dec settle >= K)), perp-implied, vol multiples; barrier is continuous, so an upper bound")
cd = json.load(open('data/cache/perp_candles.json'))['candles']['KXWTIFUTURE']
cs = 0.01
rets = []
for a, b in zip(cd[:-1], cd[1:]):
    if b[0] - a[0] == 3600 and (b[5] or 0) > 0 and (a[5] or 0) > 0 and a[4] > 0 and b[4] > 0:
        rets.append(math.log(b[4] / a[4]))
sig_h = (sum(r * r for r in rets) / len(rets)) ** 0.5
last_perp = frames[-1][2].get('P:KXWTIFUTURE') or {}
S = last_perp['ref'] / cs
print(f"   candles {len(cd)} ({hh(cd[0][0])} .. {hh(cd[-1][0])}), open hourly returns {len(rets)}, sigma_hour {sig_h:.5f} -> annualised x sqrt(23*252) = {sig_h * math.sqrt(23 * 252):.3f}; perp ref {S:.2f}")
H = 5 * 23                      # about five Dec sessions (Dec 24, 28, 29, 30, 31) x 23 trading hours
def Phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
mkt_last = frames[-1][1]
print(f"   horizon {H} trading hours (assumption: Dec 24, 28, 29, 30, 31)")
print(f"   {'strike':>7s} {'yes bid':>8s} {'yes ask':>8s} " + "".join(f"{'P@%dx'%m:>10s}" for m in (1, 2, 3, 4)) + f" {'vol mult that equals the ask':>30s}")
for k in (115, 120, 125, 130, 135, 140, 150, 160, 180, 200):
    m = mkt_last.get(f'K:KXWTIMAX-26DEC31-T{k}')
    if not m:
        continue
    def P(mult):
        z = math.log((k + 0.01) / S) / (mult * sig_h * math.sqrt(H))
        return 2 * (1 - Phi(z))
    ask = m.get('ya'); bid = m.get('yb')
    lo, hi = 0.2, 30.0
    for _ in range(60):
        mid_ = (lo + hi) / 2
        if P(mid_) > (ask or 0): hi = mid_
        else: lo = mid_
    print(f"   {k:7d} {bid if bid is not None else float('nan'):8.3f} {ask if ask is not None else float('nan'):8.3f} " +
          "".join(f"{P(mu):10.2e}" for mu in (1, 2, 3, 4)) + f" {lo:30.2f}")
print("   (last column: the realised-vol multiple at which the Gaussian barrier probability equals the YES ask; a number far above the\n"
      "    largest multiple that 30 days of hourly bars can show means the ask is a premium over this model, not that the model is right.)")
big = max(abs(r) for r in rets); print(f"   largest single open-hour |log return| in the 30 days: {big:.4f}  (= {big / sig_h:.1f} sigma_hour)")

# ---------------------------------------------------------------- E. capacity under the locked risk gate
print("\nE. CAPACITY under fund/risk.py (read-only import)")
cap_pod = 100000.0
lim_mkt = R.MAX_MARKET_LOSS_FRAC * cap_pod
lim_subj = R.MAX_SUBJECT_LOSS_FRAC * cap_pod
aum = 1000000.0
lim_fund = R.FUND_SUBJECT_LOSS_FRAC * aum
print(f"   per-market cap ${lim_mkt:.0f}, per-subject cap ${lim_subj:.0f}, fund-wide per-subject cap ${lim_fund:.0f} (pod capital {cap_pod:.0f}, AUM {aum:.0f})")
for L in (0.003, 0.004, 0.005, 0.008, 0.016):
    cost = 1 - L                        # NO cost incl zero maker fee
    q_m = math.floor(lim_mkt / cost)
    q_s = math.floor(lim_subj / cost)
    print(f"   YES sold at {L:.3f}: contracts <= {q_m} per market, <= {q_s} per subject (ladder) per pod -> max premium "
          f"${q_m * L:5.2f} per rung, ${q_s * L:5.2f} per ladder per pod, ${math.floor(lim_fund / cost) * L:6.2f} fund-wide, if everything filled and nothing is lost")
print("   break-even true YES frequency of the touch = the sale price (e.g. 0.4c): any tail event that happens more often than the premium makes the book lose")
