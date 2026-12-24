"""SPREADMR-214 (researcher run 2026-12-24): KXWTIVSBRENT-26DEC31 priced against a model built from the two
UNDERLYINGS' OWN year-end ladders (KXWTIDIRY and KXBRENTMON, settle Dec 31) plus the two perps' hourly candles.
Read-only. Run: python3 -I -W ignore research/notes/spreadmr-r-20261224-wtivsbrent-ladders.py
Inputs: data/snaps/2026-12-24/0329.json.gz (frame ts 03:29:15Z), data/cache/perp_candles.json (ts 00:55Z).
The ONLY typed external numbers are the Jan-2-2026 settles (Brent 60.75, WTI 57.32; The Star 2026-01-03, opened) and the
connector quotes of the two head-to-head markets (get_market 2026-12-24T03:51Z). Everything else is read from files.
"""
import json, gzip, math, datetime as dt
import numpy as np
from scipy import stats, optimize

def utc(ts): return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime('%m-%d %H:%MZ')
Phi = stats.norm.cdf

# ---------- 0. external inputs (typed, labelled)
W0, B0 = 57.32, 60.75                 # Jan 2 2026 settles (The Star, Reuters, opened 2026-12-24). Official OPEN not stated on any page.
R0 = W0 / B0
ALT_R0 = {'Reuters 01:46Z quotes 57.56/60.99 (P2 note, not re-opened)': 57.56/60.99,
          'Reuters 04:09Z quotes 57.76/61.20 (P2 note, not re-opened)': 57.76/61.20}
MKT = dict(wti_yes_bid=0.06, wti_yes_ask=0.09, wti_yes_bid_sz=48.14, wti_yes_ask_sz=200.0,   # get_market 2026-12-24T03:51Z
           brent_yes_bid=0.91, brent_yes_ask=0.95, brent_yes_ask_sz=53.0)                   # orderbook: Brent NO bid 0.05 x5 -> ask .95; size = best NO level per book
print(f'== 0. base ratio W0/B0 = {W0}/{B0} = {R0:.5f}; ln = {math.log(R0):.5f}')

# ---------- 1. snapshot ladders
snap = json.load(gzip.open('data/snaps/2026-12-24/0329.json.gz')); T0 = snap['ts']
print('snapshot', utc(T0))
def rungs(series, ev_prefix):
    out = []
    for m in snap['markets']:
        if m['series'] == series and m['id'].startswith(ev_prefix):
            k = float(m['id'].rsplit('-T', 1)[1])
            yb, ya = m.get('yb'), m.get('ya')
            if yb is None or ya is None: continue
            if ya - yb > 0.06: continue                 # drop one-sided / wide
            out.append((k, (yb + ya) / 2, ya - yb, m['close']))
    return sorted(out)
def fit(rs, label):
    K = np.array([r[0] for r in rs]); P = np.array([r[1] for r in rs]); sp = np.array([r[2] for r in rs])
    def loss(x):
        lm, ls = x
        return np.sum(((1 - Phi((np.log(K) - lm) / abs(ls))) - P) ** 2 / (sp + 0.01))
    best = None
    for s0 in (0.02, 0.04, 0.08):
        r = optimize.minimize(loss, [np.log(np.median(K)), s0], method='Nelder-Mead', options=dict(xatol=1e-7, fatol=1e-12, maxiter=4000))
        if best is None or r.fun < best.fun: best = r
    lm, ls = best.x[0], abs(best.x[1]); med = math.exp(lm)
    resid = (1 - Phi((np.log(K) - lm) / ls)) - P
    print(f'  {label}: {len(K)} two-sided rungs, median {med:.2f}, log-sd to settle {ls:.4f}, max |resid| {np.abs(resid).max()*100:.1f}c')
    return med, ls
print('\n== 1. ladder fits (lognormal on rung mids, spread<=6c)')
bm = rungs('KXBRENTMON', 'K:KXBRENTMON-26DEC3117'); wd = rungs('KXWTIDIRY', 'K:KXWTIDIRY-26DEC31H1430')
bd = rungs('KXBRENTD', 'K:KXBRENTD-26DEC2417');     wt = rungs('KXWTI', 'K:KXWTI-26DEC2418')
for name, rs in (('BRENTMON Dec31', bm), ('WTIDIRY Dec31', wd), ('BRENTD Dec24', bd), ('WTI Dec24', wt)):
    print('  ', name, [(r[0], round(r[1], 3)) for r in rs])
mB31, sB31 = fit(bm, 'Brent Dec31 (KXBRENTMON, 17:00 ET)')
mW31, sW31 = fit(wd, 'WTI Dec31 (KXWTIDIRY, 14:30 ET)')
mB24, sB24 = fit(bd, 'Brent Dec24 (KXBRENTD, 17:00 ET)')
mW24, sW24 = fit(wt, 'WTI Dec24 (KXWTI)')
pf = snap['perps']
pB = (pf['P:KXBRENTFUTURE']['bid'] + pf['P:KXBRENTFUTURE']['ask']) / 2 / pf['P:KXBRENTFUTURE']['cs'] / 100 * 100
pW = (pf['P:KXWTIFUTURE']['bid'] + pf['P:KXWTIFUTURE']['ask']) / 2 / pf['P:KXWTIFUTURE']['cs'] / 100 * 100
pB, pW = pf['P:KXBRENTFUTURE']['mark'] / pf['P:KXBRENTFUTURE']['cs'], pf['P:KXWTIFUTURE']['mark'] / pf['P:KXWTIFUTURE']['cs']
print(f'  perp marks (price/cs): Brent {pB:.2f}  WTI {pW:.2f}  spread {pB-pW:.2f}  ratio {pW/pB:.4f}')
print(f'  ladder Dec24 centres: Brent {mB24:.2f} WTI {mW24:.2f} spread {mB24-mW24:.2f} ratio {mW24/mB24:.4f}')
print(f'  ladder Dec31 centres: Brent {mB31:.2f} WTI {mW31:.2f} spread {mB31-mW31:.2f} ratio {mW31/mB31:.4f}')
print(f'  Dec24 -> Dec31 ladder centre change: Brent {mB31-mB24:+.2f}  WTI {mW31-mW24:+.2f}  (a Brent roll step of $1+ would show as Brent minus WTI <= -1)')
print(f'  needed ratio {R0:.4f}: from ladder Dec31 centre ln-gap {math.log(R0/(mW31/mB31)):.4f}; from perp ratio {math.log(R0/(pW/pB)):.4f}')

# ---------- 2. perp candles: correlation, ratio vol, OU (trading-hour clock, bad print dropped)
d = json.load(open('data/cache/perp_candles.json'))['candles']
Wc = {int(r[0]): r for r in d['KXWTIFUTURE']}; Bc = {int(r[0]): r for r in d['KXBRENTFUTURE']}
ts = sorted(set(Wc) & set(Bc))
w = np.array([Wc[t][4] for t in ts]) * 100; b = np.array([Bc[t][4] for t in ts]) * 100
lw, lb = np.log(w), np.log(b); lr = lw - lb
print('\n== 2. perp candles: joint hourly bars', len(ts), utc(ts[0]), '->', utc(ts[-1]), '(candles exist only for open hours: no closed-book bars)')
gap = np.diff(ts) / 3600.0
step_ok = gap <= 4                      # consecutive open hours only (drops weekend/holiday gaps from the return set)
dW, dB, dR = np.diff(lw), np.diff(lb), np.diff(lr)
# jump rule (SPREADMR-203 spirit): drop bars where |dR| > 8 robust sd (the 11-24 21:00Z Brent print)
mad = 1.4826 * np.median(np.abs(dR - np.median(dR)))
jump = np.abs(dR) > 8 * mad
print(f'  robust sd of hourly ln-ratio step {mad*1e4:.1f} bps; jumps dropped {int(jump.sum())} at', [utc(ts[i+1]) for i in np.where(jump)[0]])
ok = step_ok & ~jump
# also drop the step AFTER a dropped jump (the reversal leg)
idx = np.where(jump)[0]
for i in idx:
    if i + 1 < len(ok): ok[i + 1] = False
print(f'  usable consecutive-hour steps: {int(ok.sum())} of {len(dR)}')
sW, sB, sR = dW[ok].std(ddof=1), dB[ok].std(ddof=1), dR[ok].std(ddof=1)
rho = np.corrcoef(dW[ok], dB[ok])[0, 1]
print(f'  hourly sd (bps): WTI {sW*1e4:.1f}  Brent {sB*1e4:.1f}  ln-ratio {sR*1e4:.1f}; hourly corr {rho:.3f} (identity check sd_r = {math.sqrt(sW**2+sB**2-2*rho*sW*sB)*1e4:.1f})')
# trading hours left: from snapshot to Dec 31 19:30Z. Dec 24 closes 18:45Z (CME holiday), Dec 25-27 closed (reopen Sun 12-27 23:00Z), daily 22-23Z break.
t_now = T0
def hours_between(a, b):
    # open-hour clock: count hours in [a,b) that are open under the rule used by the candles in the sample
    n = 0; t = a
    while t < b:
        h = dt.datetime.fromtimestamp(t, dt.timezone.utc)
        wd = h.weekday()
        closed = (wd == 5) or (wd == 4 and h.hour >= 22) or (wd == 6 and h.hour < 23) or (h.hour == 22)
        if h.date() == dt.date(2026, 12, 24) and (h.hour > 18 or (h.hour == 18 and h.minute >= 45)): closed = True
        if h.date() == dt.date(2026, 12, 25): closed = True
        if h.date() == dt.date(2026, 12, 26): closed = True
        if h.date() == dt.date(2026, 12, 27) and h.hour < 23: closed = True
        if not closed: n += 1
        t += 3600
    return n
t_end = dt.datetime(2026, 12, 31, 19, 30, tzinfo=dt.timezone.utc).timestamp()
Htr = hours_between(int(t_now), int(t_end)); Hcal = (t_end - t_now) / 3600
print(f'  hours to Dec 31 19:30Z: calendar {Hcal:.1f}, open-market (holiday schedule assumed) {Htr}')

# ---------- 3. model P(YES) = P(ln W_T/B_T > ln R0)
def p_yes(center_ln, sd):
    return 1 - Phi((math.log(R0) - center_ln) / sd)
print('\n== 3. P(YES) = P(WTI/Brent ratio at Dec 31 > %.4f)' % R0)
rows = []
# M1: ladder centres and ladder vols, perp correlation (random walk on the ratio)
sd_ladder = math.sqrt(sW31**2 + sB31**2 - 2 * rho * sW31 * sB31)
c_ladder = math.log(mW31 / mB31)
rows.append(('M1 ladder centres + ladder vols + perp hourly corr', c_ladder, sd_ladder))
# M1b: but hourly correlation may understate multi-day correlation; use rho=0.97 too
for r_ in (0.97, 0.99):
    rows.append((f'M1b same, corr forced {r_}', c_ladder, math.sqrt(sW31**2 + sB31**2 - 2 * r_ * sW31 * sB31)))
# M1c: perfect rank coupling (rho = 1) with the ladders' own fitted vols: the dispersion FLOOR the two ladders imply (|sdW - sdB| only)
rows.append(('M1c ladder centres + ladder vols, rho = 1 (dispersion floor)', c_ladder, abs(sW31 - sB31)))
# M1d: ladder centres, but both vols = realised hourly sd x sqrt(open hours), rho = 1 (what the ladders would imply if WTIDIRY were priced at realised vol)
rows.append(('M1d ladder centres, realised vols (x sqrt open h), rho = 1', c_ladder, abs(sW - sB) * math.sqrt(Htr)))
# M2: perp ratio random walk on open-hour clock
rows.append(('M2 perp ratio, random walk, open-hour clock', math.log(pW / pB), sR * math.sqrt(Htr)))
# M2b: ladder centre, perp ratio vol
rows.append(('M2b ladder centre, perp ratio vol (open-hour clock)', c_ladder, sR * math.sqrt(Htr)))
# M3: AR(1)/OU on ln ratio, hourly open-hour steps only
y = lr[:-1][ok]; dy = dR[ok]
X = np.column_stack([np.ones_like(y), y]); beta = np.linalg.lstsq(X, dy, rcond=None)[0]
res = dy - X @ beta; s2 = res @ res / (len(dy) - 2); se = math.sqrt(s2 * np.linalg.inv(X.T @ X)[1, 1])
phi = 1 + beta[1]; mu = -beta[0] / beta[1] if beta[1] < 0 else float('nan')
hl = -math.log(2) / math.log(phi) if 0 < phi < 1 else float('inf')
sd_stat = math.sqrt(s2 / (1 - phi**2)) if phi < 1 else float('nan')
print(f'  AR(1) on ln ratio ({len(dy)} steps): b {beta[1]:.4f} t {beta[1]/se:.2f} half-life {hl:.1f} h; sample mean ratio {math.exp(mu):.4f}; stationary sd {sd_stat*1e4:.0f} bps (hourly resid sd {math.sqrt(s2)*1e4:.1f})')
x0 = math.log(pW / pB)
mean_H = mu + (x0 - mu) * phi ** Htr
sd_H = math.sqrt(s2 * (1 - phi ** (2 * Htr)) / (1 - phi**2))
rows.append(('M3 OU on perp ratio, sample mean (reverts to the 30d mean)', mean_H, sd_H))
# M3b: add uncertainty of the slow mean: sd of weekly mean of ln ratio over the sample (blocks of 120 open hours)
blk = [lr[i:i+100].mean() for i in range(0, len(lr) - 100, 100)]
sd_mean = float(np.std(blk, ddof=1)) if len(blk) > 2 else float('nan')
print(f'  block means of ln ratio (100 open hours each): {[round(math.exp(v),4) for v in blk]}  sd {sd_mean*1e4:.0f} bps')
rows.append(('M3b OU + slow-mean uncertainty (block-mean sd added)', mean_H, math.sqrt(sd_H**2 + sd_mean**2)))
# M4: empirical: all overlapping windows of Htr open hours on the ln ratio (no model), displacement distribution
vals = []
lr_c = lr.copy()
for i in range(len(lr) - 1):
    pass
# windows by index of consecutive-open bars within continuous stretches
disp = []
for i in range(len(lr) - Htr):
    j = i + Htr
    if ts[j] - ts[i] <= (Htr + 130) * 3600 and not (ts[i] <= 1795554000 <= ts[j] and False):
        disp.append(lr[j] - lr[i])
disp = np.array(disp)
print(f'  empirical {Htr}-open-hour displacement of ln ratio: n windows {len(disp)} (overlapping; <= {len(lr)//Htr} independent), sd {disp.std()*1e4:.0f} bps, max up {disp.max()*1e4:.0f} bps, min {disp.min()*1e4:.0f}; needed from perp ratio {math.log(R0/(pW/pB))*1e4:.0f} bps; windows >= needed: {int((disp >= math.log(R0/(pW/pB))).sum())}')
print(f'  {"model":62s} centre ratio  sd(bps)  P(YES)')
for name, c, sd in rows:
    print(f'  {name:62s} {math.exp(c):.4f}   {sd*1e4:6.0f}   {100*p_yes(c, sd):5.2f}%')
# scenarios on R0 (base uncertainty) for the two bracket models
print('\n  R0 sensitivity (M1 and M3b):')
for nm, r0 in [('settles 57.32/60.75', R0)] + list(ALT_R0.items()):
    save = R0
    p1 = 1 - Phi((math.log(r0) - rows[0][1]) / rows[0][2]); p3 = 1 - Phi((math.log(r0) - rows[-1][1]) / rows[-1][2])
    print(f'    {nm:62s} R0 {r0:.4f}  M1 {100*p1:.2f}%  M3b {100*p3:.2f}%')
# ---------- 4. edge arithmetic (taker, ceil to cent)
def fee(C, p): return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100
print('\n== 4. NO side (WTI NO = Brent YES) arithmetic; market quotes get_market 03:51Z')
for side, price, C in (('WTI NO at 0.94 (1 - WTI YES bid 0.06)', 0.94, 48.14), ('Brent YES at 0.95 (1 - Brent NO bid 0.05)', 0.95, 5.0)):
    f = fee(C, price)
    print(f'  {side}: C={C:.2f} cost {price*C:.2f} fee {f:.2f} (= {100*f/C:.2f}c/ct); win +{100*(1-price):.0f}c gross, loss -{100*price:.0f}c; break-even P(YES) = {100*((1-price)*C - f)/C/(1):.2f}% before the loss term')
    for p in (0.005, 0.01, 0.02, 0.03, 0.05, 0.065, 0.09):
        ev = (1 - p) * (1 - price) - p * price - f / C
        print(f'     P(YES) {100*p:4.1f}%: EV {100*ev:+6.2f} c/contract')
print('  max loss per contract at 0.94 = 94c = 15.7x the 6c win; one subject, resolves 2027-01-01 04:59Z.')
