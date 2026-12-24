"""CRACK-212: does a year-end contract EXPIRY move the energy perps' own reference index, and what dated
index moves (the RBOB/diesel stepped blend) can still fake a crack signal?   Descriptive, causal, read-only.
Run from the repo root:  python3 -I research/notes/crack_212_roll_premise.py
Reads only data/cache/perp_candles.json (hourly OHLC, ts = candle open), data/meta/perp_bars.json
(30-min rows [ts, mid, ref, rel_spread, open]) and data/meta/perp_tape.json (read-only).
Constants typed below come from pages opened 2026-12-24 (see the idea file, Sources):
  * Kalshi help article 19008072: WTI/Brent/HH = constant one-month index rolling continuously;
    RBOB/diesel = blend of two months, weight moves front->next in five equal steps between the 5th and 9th business days.
  * CFTC filing ptc12092666588 (RBOB, read by CRACK-211): step at 5:30 PM ET, 20 points each, step = 20% of (Next-Front).
  * TradingView ICE-Europe heating-oil curve copy, retrieved 2026-12-06 14:50Z, NO quote time (a PROXY for NYMEX ULSD).
  * TradingView NYMEX HO1! page copy retrieved 2026-12-03: HO1! expiry Dec 31 2026.
"""
import json, math, statistics as st, datetime as dt
UTC = dt.timezone.utc
C = json.load(open('data/cache/perp_candles.json'))['candles']
B = json.load(open('data/meta/perp_bars.json'))
T = json.load(open('data/meta/perp_tape.json'))
def F(x): return dt.datetime.fromtimestamp(x, UTC).strftime('%a %m-%d %H:%MZ')

# ---------------------------------------------------------------- 1. calendar
HOL = {dt.date(2026, 12, 25), dt.date(2027, 1, 1), dt.date(2027, 1, 18), dt.date(2027, 2, 15)}
def bdays(y, m):
    d, out = dt.date(y, m, 1), []
    while d.month == m:
        if d.weekday() < 5 and d not in HOL: out.append(d)
        d += dt.timedelta(1)
    return out
print('== 1. stepped-blend calendar (business days 5-9, step at 22:30Z = 5:30 PM EST)')
for y, m, fr, nx in [(2026, 12, 'Jan', 'Feb'), (2027, 1, 'Feb', 'Mar'), (2027, 2, 'Mar', 'Apr')]:
    s = bdays(y, m)[4:9]
    print(f'  {y}-{m:02d}: blend {fr}->{nx}; steps', [f'{d:%a %m-%d}' for d in s])
print('  => from the 5th step on Fri 2026-12-11 (22:30Z) the RBOB and diesel indices are 100% FEB 2027 contracts until Fri 2027-01-08.')
print('     The Dec-31 expiry of the JAN contracts (HO1! expiry 12-31, tradingview copy 12-03) carries weight 0 in either index.')
print('     WTI/Brent/HH indices are constant one-month and roll continuously (no expiry-day weight change by construction).')

# ---------------------------------------------------------------- 2. what the ledger shows at the two expiries it holds
print('\n== 2. WTI Jan-27 last trade Mon 2026-12-21 (CME rule 3 bd before 25th; chart-site dates in OVERREACT-812 note): perp REF across the day')
w = [(r[0], r[2], r[1]) for r in B['KXWTIFUTURE']]
for t, ref, mid in w:
    d = dt.datetime.fromtimestamp(t, UTC)
    if d.date() == dt.date(2026, 12, 21) and d.hour in (20, 21, 22, 23): print('  ', F(t), f'ref {ref/0.01:.2f} mid {mid/0.01:.2f}')
    if d.date() == dt.date(2026, 12, 22) and d.hour in (0, 1): print('  ', F(t), f'ref {ref/0.01:.2f} mid {mid/0.01:.2f}')

def ser(tk): return {int(r[0]): r for r in C[tk]}
W, Bt, R, D = ser('KXWTIFUTURE'), ser('KXBRENTFUTURE'), ser('KXRBOBFUTURE'), ser('KXDIESELFUTURE')

# ---------------------------------------------------------------- 3. across-break REF change (22:00-23:00Z halt), every night in bars
print('\n== 3. REF across the nightly 22:00-23:00Z break, bars (ref at last bar <=21:30Z vs first bar >=23:00Z), bp of price')
print('   (CME is shut in the break, so a ref change here is the reopen gap + any index step; scale = same-length changes at other hours)')
def refchg(tk):
    rows = B[tk]; out = []
    byd = {}
    for r in rows:
        d = dt.datetime.fromtimestamp(r[0], UTC); byd.setdefault(d.date(), []).append((d, r))
    for day, rs in sorted(byd.items()):
        pre = [r for d, r in rs if d.hour < 22 and d.hour >= 20]
        post = [r for d, r in rs if d.hour == 23]
        if pre and post and day.weekday() < 4 and post[0][2] and pre[-1][2]:
            out.append((day, 1e4 * math.log(post[0][2] / pre[-1][2])))
    return out
def scale(tk, hrs=2):
    rows = [r for r in B[tk] if r[4] == 1]; m = {int(r[0]): r[2] for r in rows}
    ch = []
    for t, v in m.items():
        t2 = t + hrs * 3600
        d = dt.datetime.fromtimestamp(t, UTC)
        if t2 in m and 0 <= d.hour <= 18 and d.hour + hrs <= 20: ch.append(1e4 * math.log(m[t2] / v))
    return ch
for tk in ['KXWTIFUTURE', 'KXBRENTFUTURE', 'KXDIESELFUTURE', 'KXRBOBFUTURE', 'KXHHGASFUTURE']:
    rc = refchg(tk); sc = scale(tk)
    med = st.median(sc); mad = st.median([abs(x - med) for x in sc]) * 1.4826
    print(f'  {tk:15s} nights Mon-Thu: ' + ', '.join(f'{d:%m-%d} {v:+.0f}' for d, v in rc) + f' | 2h same-session robust sd {mad:.0f} bp (n {len(sc)})')

# ---------------------------------------------------------------- 4. nightly-break residual on 14 days of hourly candles, diesel and RBOB vs WTI
print('\n== 4. nightly-break residual (product close of the 21:00Z candle -> close of the 00:00Z candle, minus beta*WTI same; same windows as CRACK-211 section 7), Mon-Thu nights')
def lc(S, t): return math.log(S[t][4]) if t in S else None
def nights(P):
    out = []
    for t in sorted(P):
        d = dt.datetime.fromtimestamp(t, UTC)
        if d.hour == 21 and d.weekday() < 4:
            t23 = t + 3 * 3600   # 00:00Z candle (WTI prints no 23:00Z candle)
            if t23 in P and t in W and t23 in W: out.append((d.date(), 1e4 * (lc(P, t23) - lc(P, t)), 1e4 * (lc(W, t23) - lc(W, t))))
    return out
for nm, P in [('diesel', D), ('RBOB', R)]:
    n = nights(P)
    xs = [a for _, _, a in n]; ys = [b for _, b, _ in n]
    # beta from hourly returns of the same candles (open hours only), not from the nights themselves
    hs = [(1e4 * (lc(P, t + 3600) - lc(P, t)), 1e4 * (lc(W, t + 3600) - lc(W, t))) for t in sorted(P) if t + 3600 in P and t in W and t + 3600 in W and 0 <= dt.datetime.fromtimestamp(t, UTC).hour <= 19]
    sxy = sum(a * b for a, b in hs); sxx = sum(b * b for _, b in hs); beta = sxy / sxx
    res = [(d, y - beta * x) for (d, y, x) in n]
    v = [r for _, r in res]
    print(f'  {nm}: beta {beta:.2f} on {len(hs)} hourly pairs; nights n {len(v)} mean {st.mean(v):+.1f} bp sd {st.pstdev(v):.1f} bp')
    print('     ' + ', '.join(f'{d:%m-%d} {r:+.0f}' for d, r in res))

# ---------------------------------------------------------------- 5. the Dec steps the ledger holds (steps 4 and 5)
print('\n== 5. the two December steps visible in candles (step 4 Thu 12-10 22:30Z, step 5 Fri 12-11 22:30Z = weekend gap)')
for nm, P in [('diesel', D), ('RBOB', R)]:
    t21 = int(dt.datetime(2026, 12, 10, 21, tzinfo=UTC).timestamp()); t00 = t21 + 3 * 3600
    t_fri = int(dt.datetime(2026, 12, 11, 21, tzinfo=UTC).timestamp()); t_mon = int(dt.datetime(2026, 12, 14, 0, tzinfo=UTC).timestamp())
    wt = lambda a_, b_: (f'WTI {1e4*(lc(W,b_)-lc(W,a_)):+.0f} bp' if (a_ in W and b_ in W) else 'WTI candle missing')
    print(f'  {nm}: Thu 12-10 21:00 close {P[t21][4]:.4f} -> Fri 12-11 00:00 close {P[t00][4]:.4f} ({1e4*(lc(P,t00)-lc(P,t21)):+.0f} bp; {wt(t21,t00)})')
    print(f'        Fri 12-11 21:00 close {P[t_fri][4]:.4f} -> Mon 12-14 00:00 close {P[t_mon][4]:.4f} ({1e4*(lc(P,t_mon)-lc(P,t_fri)):+.0f} bp; {wt(t_fri,t_mon)})')

# ---------------------------------------------------------------- 6. expected January diesel steps from the (proxy) curve
print('\n== 6. January diesel roll, expected size (PROXY: ICE-Europe heating-oil copy 2026-12-06 14:50Z, no quote time; NOT NYMEX ULSD)')
UHO = {'UHOF2027 (exp 12-30)': 3.4600, 'UHOG2027 (exp 01-28)': 3.4400, 'UHOH2027 (exp 02-25)': 3.3974, 'UHOJ2027 (exp 03-30)': 3.3299}
for k, v in UHO.items(): print('  ', k, v)
feb, mar = 3.4400, 3.3974
tot = mar - feb
print(f'  Dec roll (Jan->Feb) proxy spread {3.4400-3.4600:+.4f} $/gal -> {5} steps of {(3.4400-3.4600)/5*100:+.2f} c = {1e4*(3.4400-3.4600)/5/3.46:+.0f} bp each (inside the nightly sd above: invisible)')
print(f'  Jan roll (Feb->Mar): total {tot*100:+.2f} c/gal = {1e4*tot/feb:+.0f} bp = {tot*42:+.2f} $/bbl; per step {tot*20:+.3f} c = {1e4*tot/5/feb:+.1f} bp = {tot*42/5:+.3f} $/bbl')
print(f'  captured by a weekend-free hold Sun 2027-01-10 23:05Z -> Thu 2027-01-14 23:05Z (steps Jan 11,12,13,14 = 80%): {0.8*tot*100:+.2f} c = {0.8*1e4*tot/feb:+.0f} bp')

# ---------------------------------------------------------------- 7. size of that step against the diesel crack's own noise
print('\n== 7. against the diesel crack (42*diesel - WTI/0.01 $/bbl), hourly candles 12-10..12-24, consecutive hours, open hours')
ts = sorted(set(D) & set(W)); crack = {t: D[t][4] * 42 - W[t][4] / 0.01 for t in ts}
steps = [crack[b] - crack[a] for a, b in zip(ts, ts[1:]) if b - a == 3600 and 0 <= dt.datetime.fromtimestamp(b, UTC).hour <= 19]
med = st.median(steps); mad = st.median([abs(x - med) for x in steps]) * 1.4826
lvl = list(crack.values())
print(f'  crack level n {len(lvl)} mean {st.mean(lvl):.2f} sd {st.pstdev(lvl):.2f} $/bbl; hourly step robust sd {mad:.3f}, plain sd {st.pstdev(steps):.3f}')
print(f'  one January step {tot*42/5:+.3f} $/bbl = {abs(tot*42/5)/mad:.1f} robust hourly sds; the five {tot*42:+.2f} $/bbl = {abs(tot*42)/st.pstdev(lvl):.1f} sds of the 14-day crack level')
# nightly sd of the product itself
nn = nights(D)
print('  diesel nightly-break move itself (unhedged) sd', f'{st.pstdev([y for _, y, _ in nn]):.1f} bp over {len(nn)} nights; a January step is {abs(1e4*tot/5/feb):.1f} bp')

# ---------------------------------------------------------------- 8. cost wall and hold noise of a single diesel leg
print('\n== 8. single diesel leg, paper broker: fee 12 bp/fill + one crossed median spread')
sp = [(r[2] - r[1]) / ((r[1] + r[2]) / 2) for r in T['KXDIESELFUTURE'] if r[1] and r[2] and r[2] >= r[1]]
sp = sorted(sp); med_sp = sp[len(sp) // 2]; p90 = sp[int(0.9 * len(sp))]
wall = 24 + 1e4 * med_sp
print(f'  tape rows {len(sp)} median rel spread {1e4*med_sp:.1f} bp (p90 {1e4*p90:.1f}); wall = 24 + {1e4*med_sp:.1f} = {wall:.1f} bp')
hh = [1e4 * (lc(D, b) - lc(D, a)) for a, b in zip(sorted(D), sorted(D)[1:]) if b - a == 3600 and 0 <= dt.datetime.fromtimestamp(b, UTC).hour <= 19]
sd_h = st.pstdev(hh); hold_h = 92
print(f'  diesel hourly sd {sd_h:.1f} bp (n {len(hh)}); sqrt-time to {hold_h} open hours {sd_h*math.sqrt(hold_h):.0f} bp')
gross = 0.8 * 1e4 * -tot / feb
print(f'  SHORT diesel, proxy curve: gross {gross:+.0f} bp, net of wall {gross-wall:+.0f} bp, signal/noise on P&L {(gross-wall)/(sd_h*math.sqrt(hold_h)):.2f} (a probe would NOT be informative on P&L)')
print(f'  the observable that does not carry the 485 bp hold noise is the nightly-break residual, powered in section 11')

# ---------------------------------------------------------------- 9. basis mid vs ref by condition (descriptive), for the holiday-liquidity question
print('\n== 9. mid-vs-ref basis |mid/ref-1| in bp by state, bars (descriptive; the Dec 24-27 holiday is NOT in the ledger yet)')
for tk in ['KXDIESELFUTURE', 'KXRBOBFUTURE', 'KXWTIFUTURE', 'KXBRENTFUTURE']:
    g = {'open normal': [], 'break 22-23Z open=1': [], 'closed (open=0)': []}
    for r in B[tk]:
        if not r[2]: continue
        d = dt.datetime.fromtimestamp(r[0], UTC)
        v = 1e4 * abs(r[1] / r[2] - 1)
        if r[4] == 0: g['closed (open=0)'].append(v)
        elif d.hour == 22: g['break 22-23Z open=1'].append(v)
        else: g['open normal'].append(v)
    print(f'  {tk:15s} ' + ' | '.join(f'{k}: n {len(v)} med {st.median(v):.1f} p90 {sorted(v)[int(.9*len(v))]:.1f} max {max(v):.0f}' for k, v in g.items() if v))
last = max(r[0] for r in B['KXDIESELFUTURE'])
print('  last bar in the ledger:', F(last), '; Dec 24 close per connector next_close_ts 1798137900 =', F(1798137900))

# ---------------------------------------------------------------- 10. Brent-WTI across the two expiry nights the candle cache holds (candle close 22:00Z -> 00:00Z)
print('\n== 10. Brent-WTI ($/bbl) across the break on the two expiry nights in the candles (Brent Jan LTD Mon 11-30, WTI Jan LTD Mon 12-21)')
sp = {t: Bt[t][4] / 0.01 - W[t][4] / 0.01 for t in set(Bt) & set(W)}
hs = sorted(t for t in sp if t + 3600 in sp)
d1 = [sp[t + 3600] - sp[t] for t in hs]
med = st.median(d1); mad = st.median([abs(x - med) for x in d1]) * 1.4826
for lab, day in [('Brent LTD 11-30', dt.datetime(2026, 11, 30, 22, tzinfo=UTC)), ('WTI LTD 12-21', dt.datetime(2026, 12, 21, 22, tzinfo=UTC))]:
    a = int(day.timestamp()); b = a + 7200
    if a in sp and b in sp: print(f'  {lab}: 22:00Z candle {sp[a]:.2f} -> 00:00Z candle {sp[b]:.2f} = {sp[b]-sp[a]:+.2f}  (hourly robust sd {mad:.3f}; n steps {len(d1)})')

# ---------------------------------------------------------------- 11. power of the pre-registered January observable
print('\n== 11. power of the January observable S = sum(resid on 4 roll nights Jan 11-14) - 4 x mean(resid on the 8 prior Mon-Thu non-roll nights)')
nn = nights(D)
xs = [a for _, _, a in nn]; ys = [b for _, b, _ in nn]
hs2 = [(1e4 * (lc(D, t + 3600) - lc(D, t)), 1e4 * (lc(W, t + 3600) - lc(W, t))) for t in sorted(D) if t + 3600 in D and t in W and t + 3600 in W and 0 <= dt.datetime.fromtimestamp(t, UTC).hour <= 19]
beta_d = sum(a * b for a, b in hs2) / sum(b * b for _, b in hs2)
rr = [y - beta_d * x for y, x in zip(ys, xs)]
sd1 = st.pstdev(rr) * math.sqrt(len(rr) / (len(rr) - 1))
sdS = sd1 * math.sqrt(4 + 16 / 8)
E_S = 4 * 1e4 * tot / 5 / feb
print(f'  nightly resid sd {sd1:.1f} bp (n {len(rr)}, sample sd); sd(S) = sd*sqrt(4+16/8) = {sdS:.1f} bp; expected S on the proxy curve {E_S:+.0f} bp = {E_S/sdS:+.1f} sd(S)')
print(f'  smallest expected S that is 3 sd(S) from zero: {3*sdS:.0f} bp, i.e. a NYMEX Feb->Mar spread of {-3*sdS/4*5/1e4*feb*100:.1f} c/gal or wider (backwardation)')
sg = [1e4 * (r[1] / r[2] - 1) for r in B['KXDIESELFUTURE'] if r[4] == 1 and r[2] and dt.datetime.fromtimestamp(r[0], UTC).hour != 22]
print(f'  diesel signed premium mid/ref-1, open bars outside the break: n {len(sg)} median {st.median(sg):+.1f} bp p5/p95 {sorted(sg)[int(.05*len(sg))]:+.1f}/{sorted(sg)[int(.95*len(sg))]:+.1f} (K1 baseline)')

# ---------------------------------------------------------------- 12. Dec 24-27 closed-book funding exposure of the paper engine (engine/perps.py rule, read-only arithmetic)
print('\n== 12. paper-engine funding on a frozen closed book (engine/perps.py: instants 00/08/16 ET = 05/13/21Z in winter; rate = (mid-ref)/ref clamped +-2%, deadband 1 bp)')
cl = {}
for tk in ['KXDIESELFUTURE', 'KXRBOBFUTURE', 'KXHHGASFUTURE', 'KXWTIFUTURE', 'KXBRENTFUTURE']:
    v = [(r[1] / r[2] - 1) for r in B[tk] if r[4] == 0 and r[2]]
    cl[tk] = v
    cl_rate = [0.0 if abs(x) <= 1e-4 else max(-0.02, min(0.02, x)) for x in v]
    print(f'  {tk:15s} closed bars n {len(v)} signed premium min/median/max {1e4*min(v):+.0f}/{1e4*st.median(v):+.0f}/{1e4*max(v):+.0f} bp -> per-instant rate to a LONG (pays +): min/median/max {1e4*min(cl_rate):+.0f}/{1e4*st.median(cl_rate):+.0f}/{1e4*max(cl_rate):+.0f} bp')
import datetime as _d
inst = [t for d in range(24, 28) for h in (5, 13, 21) for t in [int(_d.datetime(2026, 12, d, h, tzinfo=UTC).timestamp())] if int(_d.datetime(2026, 12, 24, 18, 45, tzinfo=UTC).timestamp()) < t < int(_d.datetime(2026, 12, 27, 23, 0, tzinfo=UTC).timestamp())]
print(f'  funding instants between the Thu 12-24 18:45Z close and a Sun 12-27 23:00Z reopen (reopen time NOT published; assumed): {len(inst)}')
print('  NOT an edge and not traded: this is a snapshot-premise artefact of a frozen template book (CRACK-204 cites the Kalshi GERMANYPERP filing for a time-averaged premium; I did not read the funding formula of the energy filings); reported for Engineering/CRO.')
