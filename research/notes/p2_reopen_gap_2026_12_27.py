"""P2 reopen-gap reversion test (2026-12-27). Spec: research/notes/p2-reopen-gap-2026-12-27.md section 0 (pre-registered
before any result was computed). Run from repo root: python3 -I research/notes/p2_reopen_gap_2026_12_27.py
Deterministic, no network, reads engine.panel.perp_candles('data') only. Nothing is tuned: threshold 2 x hourly sd, h in 4/8/24."""
import sys, math, statistics as st, datetime as dt
sys.path.insert(0, '.')
from engine import panel

FEE = 0.0012                       # 12 bps per fill per leg (config/fund.json perps.fees.taker_bps)
K = 2.0                            # threshold = K x sd of hourly spread changes over the 14 days before the Friday close
MINCH = 72                         # minimum hourly changes in that window
HS = (4, 8, 24)
BAD = ('KXBRENTFUTURE', 11, 24, 22)  # bad Brent print: candle with ts_end Tue 2026-11-24 22:00Z
T80 = {1: 1.376, 2: 1.061, 3: 0.978, 4: 0.941, 5: 0.920, 6: 0.906, 7: 0.896, 8: 0.889, 9: 0.883, 10: 0.879}
Z80, ZPW = 1.2816, 0.8416
F = lambda t: dt.datetime.fromtimestamp(int(t), dt.timezone.utc).strftime('%a %m-%d %H:%MZ')

cd = panel.perp_candles('data')
bad_ts = int(dt.datetime(2026, BAD[1], BAD[2], BAD[3], tzinfo=dt.timezone.utc).timestamp())
ser = {}
for k in ('KXBRENTFUTURE', 'KXWTIFUTURE', 'KXRBOBFUTURE', 'KXDIESELFUTURE'):
    ser[k] = {int(r[0]): r for r in cd[k]}
nbad = bad_ts in ser['KXBRENTFUTURE']
if nbad: print(f"EXCLUDED bad Brent bar ts_end {F(bad_ts)} o,h,l,c = {ser['KXBRENTFUTURE'][bad_ts][1:5]}"); del ser['KXBRENTFUTURE'][bad_ts]
else: print("note: bad Brent bar not found")

# pairs: value(t, field) -> $/bbl spread; notionals of legs
def px(k, t, f):  # f: 1=o 4=c
    return ser[k][t][f]
PAIRS = {
 'BRENT-WTI': dict(legs=('KXBRENTFUTURE', 'KXWTIFUTURE'),
                   val=lambda t, f: 100*(px('KXBRENTFUTURE', t, f)-px('KXWTIFUTURE', t, f)),
                   notl=lambda t, f: (100*px('KXBRENTFUTURE', t, f), 100*px('KXWTIFUTURE', t, f)), norm=0),
 'RBOB-crack': dict(legs=('KXRBOBFUTURE', 'KXWTIFUTURE'),
                   val=lambda t, f: 42*px('KXRBOBFUTURE', t, f)-100*px('KXWTIFUTURE', t, f),
                   notl=lambda t, f: (42*px('KXRBOBFUTURE', t, f), 100*px('KXWTIFUTURE', t, f)), norm=1),
 'DIESEL-crack': dict(legs=('KXDIESELFUTURE', 'KXWTIFUTURE'),
                   val=lambda t, f: 42*px('KXDIESELFUTURE', t, f)-100*px('KXWTIFUTURE', t, f),
                   notl=lambda t, f: (42*px('KXDIESELFUTURE', t, f), 100*px('KXWTIFUTURE', t, f)), norm=1)}

def joint(p): return sorted(set.intersection(*[set(ser[k]) for k in PAIRS[p]['legs']]))

def stats(xs):
    n = len(xs)
    if n == 0: return dict(n=0)
    m = sum(xs)/n
    if n < 2: return dict(n=n, m=m, sd=None, t=None, lo=None)
    sd = st.stdev(xs); se = sd/math.sqrt(n)
    return dict(n=n, m=m, sd=sd, t=(m/se if se > 0 else float('inf')), lo=(m - T80[n-1]*se) if n-1 in T80 else None)

def weekends(p):
    """list of dicts: Friday close time (last joint bar), first joint bar after, T0=start of first candle."""
    ts = joint(p); out = []
    for i in range(1, len(ts)):
        d = ts[i]-ts[i-1]
        t1 = dt.datetime.fromtimestamp(ts[i], dt.timezone.utc)
        if d >= 24*3600 and ((t1.weekday() == 6 and t1.hour == 23) or (t1.weekday() == 0 and t1.hour == 0)):
            ok = all(max(ser[k]) >= ts[i] and max(t for t in ser[k] if t < ts[i]) == ts[i-1] for k in PAIRS[p]['legs'])  # each leg's own last-before == joint's
            out.append(dict(tf=ts[i-1], t1=ts[i], T0=ts[i]-3600, ok=ok))
    return out

def sd_window(p, tf):
    ts = joint(p); V = PAIRS[p]['val']; ch = []
    for i in range(1, len(ts)):
        if ts[i] <= tf and ts[i] > tf-14*86400 and ts[i]-ts[i-1] == 3600:
            ch.append(V(ts[i], 4)-V(ts[i-1], 4))
    return (st.stdev(ch), len(ch)) if len(ch) > 1 else (None, len(ch))

def trade(p, w, sgn, h, entry):
    """entry 'close1' (primary) or 'open0' (secondary). returns (gross$, fee$, normaliser$) or None."""
    P = PAIRS[p]; V = P['val']; legs = P['legs']; T0 = w['T0']
    if entry == 'close1': te, fe, tx = T0+3600, 4, T0+3600+h*3600; 
    else: te, fe, tx = w['t1'], 1, T0+h*3600
    for k in legs:
        if te not in ser[k] or tx not in ser[k]: return None
        ts = sorted(t for t in ser[k] if te <= t <= tx)
        if any(b-a > 3*3600 for a, b in zip(ts, ts[1:])): return None   # another break inside the window
    gross = sgn*(V(tx, 4)-V(te, fe))*(-1)   # sgn = sign of gap move; fade => short the spread when gap>0
    n0 = P['notl'](te, fe); n1 = P['notl'](tx, 4)
    fee = FEE*(abs(n0[0])+abs(n0[1])+abs(n1[0])+abs(n1[1]))
    return gross, fee, n0[P['norm']]

rows = []   # all results
print(f"\nbp = 1e4 x $/bbl / crude-leg entry notional (Brent for the spread, WTI for cracks); fee = 12 bps x 4 fills\n")
byc = {}
for p in PAIRS:
    print(f"=== {p} === joint bars {len(joint(p))} {F(joint(p)[0])} .. {F(joint(p)[-1])}")
    V = PAIRS[p]['val']
    for w in weekends(p):
        tf, T0 = w['tf'], w['T0']
        gm = V(w['t1'], 1)-V(tf, 4)
        sd, nch = sd_window(p, tf)
        elig = sd is not None and nch >= MINCH and w['ok']
        fires = elig and abs(gm) > K*sd
        sgn = 1 if gm > 0 else -1
        brk = (w['t1']-tf)/3600
        print(f"  Fri close {F(tf)} -> first reopen candle starts {F(T0)} ({brk:.0f} h break){' [short Friday session, last candle before 22:00Z]' if tf % 86400 != 22*3600 else ''}"
              f"{'' if w['ok'] else ' [legs disagree: DROPPED]'}")
        print(f"     spread Fri close {V(tf,4):8.3f}  reopen open {V(w['t1'],1):8.3f}  gap move {gm:+7.3f} $/bbl   sd_h {sd if sd is None else round(sd,4)} ({nch} chg)  thr {None if sd is None else round(K*sd,3)}  eligible={elig} fires={fires}")
        for h in HS:
            for ent in ('close1', 'open0'):
                r = trade(p, w, sgn, h, ent)
                if r is None: continue
                g, fee, nm = r
                rows.append(dict(p=p, tf=tf, h=h, ent=ent, elig=elig, fires=fires, gb=1e4*g/nm, fb=1e4*fee/nm, nb=1e4*(g-fee)/nm, gd=g, fd=fee))
        for h in HS:
            r = trade(p, w, sgn, h, 'close1'); 
            if r: print(f"       h={h:2d} entry@first-close: fade gross {r[0]:+7.3f} $  fee {r[1]:.3f} $  -> gross {1e4*r[0]/r[2]:+7.1f} bp  net {1e4*(r[0]-r[1])/r[2]:+7.1f} bp")
            else: print(f"       h={h:2d} NA (exit candle or window not available)")

def table(sel, title):
    print(f"\n{title}")
    print(f"{'pair':13s}{'h':>3s} {'n':>2s} {'gross bp':>9s} {'fee bp':>7s} {'net bp':>8s} {'sd':>7s} {'t':>6s} {'lo80 net':>9s}  clears(n>=5 & lo80>0)")
    out = {}
    for p in PAIRS:
        for h in HS:
            xs = [r for r in rows if r['p'] == p and r['h'] == h and sel(r)]
            n = len(xs)
            if n == 0: print(f"{p:13s}{h:3d}  0  (no gated weekend with a valid exit)"); continue
            s = stats([r['nb'] for r in xs]); g = sum(r['gb'] for r in xs)/n; fb = sum(r['fb'] for r in xs)/n
            lo = s.get('lo'); cl = (n >= 5 and lo is not None and lo > 0)
            fmt = lambda v, f='{:7.1f}': 'undef' if v is None else f.format(v)
            print(f"{p:13s}{h:3d} {n:2d} {g:9.1f} {fb:7.1f} {s['m']:8.1f} {fmt(s.get('sd')):>7s} {fmt(s.get('t'),'{:6.2f}'):>6s} {fmt(lo,'{:9.1f}'):>9s}  {cl}")
            out[(p, h)] = (n, g, fb, s)
    return out

prim = table(lambda r: r['ent'] == 'close1' and r['fires'], "PRIMARY (pre-registered decision cells): gated (|gap move| > 2 sd_h), entry at close of first reopen candle")
table(lambda r: r['ent'] == 'close1' and r['elig'], "DESCRIPTIVE ONLY: fade EVERY eligible gap (no gate), same entry")
table(lambda r: r['ent'] == 'open0' and r['fires'], "SECONDARY / optimistic upper bound (entry at the reopen OPEN, not tradable by a taker): gated")
table(lambda r: r['ent'] == 'open0' and r['elig'], "DESCRIPTIVE ONLY: ungated, entry at the reopen OPEN (optimistic)")

print("\nSAMPLE SIZE (primary cells with n>=2, from observed net mean m and sd s):")
for (p, h), (n, g, fb, s) in prim.items():
    if n >= 2:
        if s['m'] <= 0: print(f"  {p} h={h}: net mean {s['m']:.1f} bp <= 0 (gross {g:.1f} < fee {fb:.1f}): no number of weekends helps at this effect size")
        else: print(f"  {p} h={h}: weekends for lo80>0: {(Z80*s['sd']/s['m'])**2:.1f}; for 80% power: {((Z80+ZPW)*s['sd']/s['m'])**2:.1f}")
print("  (none: every primary cell has n<2, so no gated sd exists; the planning table below uses the UNGATED per-weekend sd as a proxy)")
print("\nPLANNING TABLE (post-hoc arithmetic, not a result): BRENT-WTI, primary entry, ungated per-weekend sd s as proxy; weekends needed so that lo80 of net > 0")
print("if the TRUE net edge were e bp:  n_lo80 = (1.2816 s/e)^2 ;  n_80%power = (1.2816+0.8416)^2 (s/e)^2 ;  gated weekends fire at rate f, so calendar weekends = n / f")
fire = {p: sum(1 for r in rows if r['p'] == p and r['h'] == 4 and r['ent'] == 'close1' and r['fires'])/max(1, sum(1 for r in rows if r['p'] == p and r['h'] == 4 and r['ent'] == 'close1' and r['elig'])) for p in PAIRS}
print(f"  observed fire rate (gated/eligible weekends): { {p: round(v,2) for p,v in fire.items()} }")
for h in HS:
    xs = [r['nb'] for r in rows if r['p'] == 'BRENT-WTI' and r['h'] == h and r['ent'] == 'close1' and r['elig']]
    s_ = st.stdev(xs)
    for e in (10, 20, 40):
        n1 = (Z80*s_/e)**2; n2 = ((Z80+ZPW)*s_/e)**2
        print(f"  h={h:2d} s={s_:5.1f} bp  e={e:2d} bp: n_lo80 {n1:6.1f}  n_power80 {n2:6.1f}  calendar weekends at f={fire['BRENT-WTI']:.2f}: {n2/max(fire['BRENT-WTI'],1e-9):6.0f}")

# outlier scan (descriptive, nothing is dropped)
print("\nOUTLIER SCAN of hourly spread changes (|x - median| > 6 MAD), left in:")
for p in PAIRS:
    ts = joint(p); V = PAIRS[p]['val']
    d = [(ts[i], V(ts[i], 4)-V(ts[i-1], 4)) for i in range(1, len(ts)) if ts[i]-ts[i-1] == 3600]
    xs = [x for _, x in d]; med = st.median(xs); mad = st.median(abs(x-med) for x in xs)
    fl = [(F(t), round(x, 3)) for t, x in d if abs(x-med) > 6*mad]
    print(f"  {p}: n={len(d)} MAD {mad:.3f} flagged {len(fl)}: {fl[:12]}")

# the open question: last close and first recorded reopen
print("\nLAST RECORDED CLOSES / FIRST REOPEN VALUES")
for k in ('KXBRENTFUTURE', 'KXWTIFUTURE', 'KXRBOBFUTURE', 'KXDIESELFUTURE'):
    t = max(ser[k]); r = ser[k][t]
    print(f"  {k}: last candle ts_end {F(t)} o {r[1]} h {r[2]} l {r[3]} c {r[4]}")
tl = min(max(ser[k]) for k in PAIRS['BRENT-WTI']['legs']+PAIRS['DIESEL-crack']['legs'])
print(f"  ref spreads at the last joint bar {F(tl)} (desk refs 7.96 / 52.95 / 21.34): Brent-WTI {PAIRS['BRENT-WTI']['val'](tl,4):.2f}  diesel-crack {PAIRS['DIESEL-crack']['val'](tl,4):.2f}  RBOB-crack {PAIRS['RBOB-crack']['val'](tl,4):.2f}")
reop = dt.datetime(2026, 12, 27, 23, tzinfo=dt.timezone.utc).timestamp()
late = {k: [F(t) for t in ser[k] if t > tl] for k in ser}
print(f"  candles after the last joint bar: {late}   archive newest of all four: {F(max(max(s) for s in ser.values()))}; reopen Sun 12-27 23:00Z recorded: {any(t >= reop for k in ser for t in ser[k])}")
for p in PAIRS:
    sd, nch = sd_window(p, max(joint(p)))
    print(f"  mechanical threshold for that holiday-extended gap, {p}: sd_h {sd:.4f} ({nch} chg, 14d to last bar) -> fire if |gap move| > {K*sd:.3f} $/bbl")
