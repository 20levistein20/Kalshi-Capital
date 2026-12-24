"""STORAGE-313 - does the KXNATGASD ladder widen for the EIA gas-storage release, and would the two wings pay if it does not?
Researcher (storage), 2026-12-24. Read-only on data/ and engine/. Run from the repo root:  python3 -I research/notes/storage-313-release-width.py
Deterministic (no randomness, no network). stdlib + numpy only.

DECLARED BEFORE THE FIRST PRINT (nothing below was tuned after seeing a number; the only exploration done before writing this was a census of how many
two-sided rungs each KXNATGASD frame holds, no widths, no prices of outcomes).

Claim under test. The weekly EIA gas-storage release (Thursday 10:30 ET = 15:30Z; Wed 2026-12-23 12:00 ET = 17:00Z) adds variance to the Pyth NATGAS index
that settles KXNATGASD (close 22:00Z). If the ladder's quoters price the day from a time-to-close variance model with no release calendar, the ladder's implied
sd just before the print is NOT larger than on a no-release day at the same clock time, and the two wings (YES at about mu+1.5 sd, NO at about mu-1.5 sd)
are cheap by more than fee plus spread. Counterparty: whoever quotes those wings (asks of 3-10c, 500 deep on this ladder) from a calendar-blind width.

UNIT OF EVIDENCE = ONE RELEASE (not a frame, not a rung, not a ladder-day).
  n releases in the ledger frames: 1 (2026-12-23 17:00Z).  n releases in the HH hourly candles (data/cache/perp_candles.json starts 2026-11-23):
  4 on dates I can name from the repo (Thu 12-03, 12-10, 12-17 at 15:30Z; Wed 12-23 at 17:00Z) plus 1 UNVERIFIED (Wed 11-25 17:00Z, Thanksgiving week; P8's list used
  Thu 11-26, which is the holiday itself; the schedule page that would decide it could not be opened this session). Both counts are printed (4 and 5).

Quantities (all fixed here):
  S(frame)  = sd of the normal fit P(S>K) = 1 - Phi((K-mu)/sd) to the mids of two-sided rungs with spread <= 4c of the event whose close is nearest after the frame
              (monotone-fixed, at least 6 rungs, least squares on probability over a grid of mu, sd; same rule on every day).
  V(frame)  = S / (mu * sqrt(T/8760)), the implied annualised vol (T = hours to close), so days with different time to close compare.
  PRE       = newest frame with ts <= release - 15 min (STORAGE-305's rule). CONTROLS = the frame of each other KXNATGASD event (12-21, 12-22) nearest the same UTC
              clock time as PRE (same 22:00Z close, same perp state of open book), within +-20 min.
  e         = excess release-hour move of the HH perp: sqrt(mean over releases of [r_rel^2 - base^2]) where r_rel = log(close/open) of the hourly candle that holds the print
              (15:00Z candle for 15:30Z; 17:00Z candle for 17:00Z) and base^2 = mean r^2 of the SAME clock-hour candle on other Mon-Fri days (excluding release days and
              11-26, 11-27, 12-24, 12-25), candles with volume 0 or no range dropped. (The 15:00Z candle holds only the half hour after the print, so e is understated there.)
  rho_hat   = sqrt(S_pre^2 + (e*mu)^2) / S_pre, the widening the print should cause if the ladder priced NO release.
  rho_need  = the multiplier on the PRE ladder's sd (mu fixed) at which the two-wing strangle bought at the PRE frame's asks (YES at the rung nearest mu+1.5 S, NO at
              1 - bid on the rung nearest mu-1.5 S, both with spread <= 4c, one contract each, exact engine/fees.kalshi_fee taker fee for 100 lots / 100) has expected
              net 0 under the model. The strangle is ONE subject (one ladder), never two bets.

Pass rules (fixed now):
  P1 ECON   passes if rho_need <= rho_hat - 0.05; fails if rho_need > rho_hat; otherwise MARGINAL.
  P2 WIDTH  "ladder did NOT widen" if V_pre(release day) / mean V(controls) < 1 + 0.5*(rho_hat - 1); otherwise "ladder widened".
  Verdict: OPEN-PROBE only if P1 passes AND P2 says not widened; otherwise NULL (state which leg failed). With n = 1 release no verdict is a finding:
  this script's job is to say whether the forward test (STORAGE-313.md kill conditions) is worth running and what it would have to show.
Look-ahead: every ledger input is a frame with ts <= PRE for the economics; the controls and e use only candles/frames already closed. The settlement of the 12-23
event is NOT used in any decision statistic (it is printed once at the end, labelled OUTCOME, for the single worked strangle).
"""
import json, gzip, glob, math, re, datetime as dt, collections, importlib.util
import numpy as np

UTC = dt.timezone.utc
def hm(t): return dt.datetime.fromtimestamp(t, UTC).strftime('%m-%d %H:%M:%S')
spec = importlib.util.spec_from_file_location('fees', 'engine/fees.py'); fees = importlib.util.module_from_spec(spec); spec.loader.exec_module(fees)
def fee_c(px): return fees.kalshi_fee(px, 100, 1.0, False, False) / 100.0          # $ per contract, taker, rounded on a 100-lot
def Phi(x): return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

FR = [json.load(gzip.open(f, 'rt')) for f in sorted(glob.glob('data/snaps/*/*.json.gz'))]
print('ledger frames %d  %s -> %s' % (len(FR), hm(FR[0]['ts']), hm(FR[-1]['ts'])))

def rungs(ms, maxsp=0.04):
    out = []
    for m in ms:
        yb, ya = m.get('yb'), m.get('ya')
        if not (yb and ya and ya < 1) or ya - yb > maxsp + 1e-9: continue
        k = float(re.search(r'-T?([0-9.]+)$', m['id']).group(1))
        out.append((k, (yb + ya) / 2.0, yb, ya, m))
    out.sort()
    fixed = []
    for k, mid, yb, ya, m in out:                        # monotone fix: P(S>K) non-increasing in K
        if fixed and mid > fixed[-1][1]: mid = fixed[-1][1]
        fixed.append((k, mid, yb, ya, m))
    return fixed

def fit(rs):
    """least-squares normal fit of mids; returns (mu, sd, rms, n) or None"""
    if len(rs) < 6: return None
    K = np.array([r[0] for r in rs]); P = np.array([r[1] for r in rs])
    best = None
    lo, hi = K.min() - 0.3, K.max() + 0.3
    for mu in np.linspace(lo, hi, 241):
        for sd in np.exp(np.linspace(math.log(0.01), math.log(1.0), 160)):
            z = (K - mu) / sd
            model = 1.0 - 0.5 * (1.0 + np.vectorize(math.erf)(z / math.sqrt(2.0)))
            e = float(np.sum((model - P) ** 2))
            if best is None or e < best[0]: best = (e, mu, sd)
    e, mu, sd = best                                      # one local refinement around the coarse optimum
    for step_mu, step_sd in ((0.004, 0.02), (0.001, 0.005)):
        for mu2 in np.arange(mu - 6 * step_mu, mu + 6.5 * step_mu, step_mu):
            for sd2 in np.exp(np.arange(math.log(sd) - 6 * step_sd, math.log(sd) + 6.5 * step_sd, step_sd)):
                z = (K - mu2) / sd2
                model = 1.0 - 0.5 * (1.0 + np.vectorize(math.erf)(z / math.sqrt(2.0)))
                e2 = float(np.sum((model - P) ** 2))
                if e2 < e: e, mu, sd = e2, mu2, sd2
    return mu, sd, math.sqrt(e / len(rs)), len(rs)

def event_frame(d):
    by = collections.defaultdict(list)
    for m in d['markets']:
        if m['series'] == 'KXNATGASD' and m['close'] > d['ts'] + 1800: by[m['event']].append(m)
    if not by: return None, []
    ev = min(by, key=lambda e: by[e][0]['close'])
    return ev, by[ev]

def table(d):
    ev, ms = event_frame(d)
    if not ev: return None
    rs = rungs(ms); f = fit(rs)
    if not f: return None
    mu, sd, rms, n = f
    T = (ms[0]['close'] - d['ts']) / 3600.0
    return dict(t=d['ts'], ev=ev, mu=mu, sd=sd, rms=rms, n=n, T=T, V=sd / (mu * math.sqrt(T / 8760.0)), rs=rs, close=ms[0]['close'])

# ------------------------------------------------------------------ PART 1: the release in the ledger (2026-12-23 17:00Z)
REL = dt.datetime(2026, 12, 23, 17, 0, tzinfo=UTC).timestamp()
print('\nPART 1  ladder width around the 2026-12-23 17:00Z release (event KXNATGASD-26DEC2317, close 22:00Z)')
rows = {}
for d in FR:
    if abs(d['ts'] - REL) <= 5400:
        r = table(d)
        if r and r['ev'].endswith('26DEC2317'): rows[d['ts']] = r
for t in sorted(rows):
    r = rows[t]; print('  %s  %+6.1f min  rungs<=4c used %2d  mu %.4f  sd %.4f  rms %.4f  T %.2f h  V %.3f' % (hm(t), (t - REL) / 60, r['n'], r['mu'], r['sd'], r['rms'], r['T'], r['V']))
pre_t = max(t for t in rows if t <= REL - 900)
PRE = rows[pre_t]
print('  PRE = %s (%.1f min before the print), V_pre %.3f, sd_pre %.4f, mu_pre %.4f' % (hm(pre_t), (REL - pre_t) / 60, PRE['V'], PRE['sd'], PRE['mu']))

print('\n  CONTROLS: other KXNATGASD events, frame nearest the same UTC clock time as PRE (within 20 min)')
ctrl = []
pre_clock = (pre_t % 86400)
for d in FR:
    r = table(d)
    if not r or r['ev'].endswith('26DEC2317'): continue
    dd = dt.datetime.fromtimestamp(d['ts'], UTC)
    if abs((d['ts'] % 86400) - pre_clock) <= 1200 and r['T'] > 3:
        ctrl.append((d['ts'], r))
byev = {}
for t, r in ctrl:
    k = r['ev']
    if k not in byev or abs((t % 86400) - pre_clock) < abs((byev[k][0] % 86400) - pre_clock): byev[k] = (t, r)
for k in sorted(byev):
    t, r = byev[k]; print('  %s  %-24s rungs %2d  mu %.4f  sd %.4f  rms %.4f  T %.2f h  V %.3f' % (hm(t), k, r['n'], r['mu'], r['sd'], r['rms'], r['T'], r['V']))
cV = [r['V'] for t, r in byev.values()]

# ------------------------------------------------------------------ PART 2: the excess move of the HH perp in the release hour (hourly candles)
print('\nPART 2  HH perp release-hour excess move (hourly candles, data/cache/perp_candles.json)')
cd = json.load(open('data/cache/perp_candles.json'))['candles']['KXHHGASFUTURE']
by = {dt.datetime.fromtimestamp(t, UTC): (o, h, l, c, v) for t, o, h, l, c, v in cd}
print('  candles %d  %s -> %s' % (len(by), min(by), max(by)))
def ret(c): return math.log(c[3] / c[0]) if c[0] > 0 and c[3] > 0 else None
REL_C = [(dt.date(2026, 12, 3), 15, 'Thu 15:30Z'), (dt.date(2026, 12, 10), 15, 'Thu 15:30Z'), (dt.date(2026, 12, 17), 15, 'Thu 15:30Z'), (dt.date(2026, 12, 23), 17, 'Wed 17:00Z')]
UNV = [(dt.date(2026, 11, 25), 17, 'Wed 17:00Z UNVERIFIED')]
excl = {dt.date(2026, 11, 26), dt.date(2026, 11, 27), dt.date(2026, 12, 24), dt.date(2026, 12, 25)} | {x[0] for x in REL_C + UNV}
def base2(h):
    xs = []
    for t, c in by.items():
        if t.hour == h and t.weekday() < 5 and t.date() not in excl and c[4] > 0 and c[1] > c[2]:
            r = ret(c)
            if r is not None: xs.append(r * r)
    return (sum(xs) / len(xs), len(xs)) if xs else (None, 0)
def excess(cells):
    ex, per = [], []
    for day, h, tag in cells:
        c = by.get(dt.datetime(day.year, day.month, day.day, h, tzinfo=UTC))
        if not c: print('   %s %02dZ: no candle' % (day, h)); continue
        b2, nb = base2(h); r = ret(c)
        per.append((day, h, r, math.sqrt(b2), nb, c[4], c[1] > c[2]))
        ex.append(r * r - b2)
        print('   %s %-22s candle %02d:00Z  ret %+.3f%%  range %.3f%%  base rms (same hour, %d other days) %.3f%%  excess r^2-base^2 %+.4f %%^2  vol %.0f' % (day, tag, h, 100 * r, 100 * math.log(c[1] / c[2]), nb, 100 * math.sqrt(b2), 1e4 * (r * r - b2), c[4]))
    return ex
ex4 = excess(REL_C)
print('   --- with the unverified Wed 11-25 17:00Z release:')
ex5 = excess(UNV)
m4 = sum(ex4) / len(ex4); e4 = math.sqrt(max(m4, 0.0))
m5 = (sum(ex4) + sum(ex5)) / (len(ex4) + len(ex5)); e5 = math.sqrt(max(m5, 0.0))
print('  e (4 verified releases) = %.3f%%   e (5 incl. 11-25) = %.3f%%   (mean excess variance %+.5f and %+.5f in %%^2 x1e-4 units: %.2f, %.2f)' % (100 * e4, 100 * e5, m4 * 1e4, m5 * 1e4, m4 * 1e4, m5 * 1e4))

# ------------------------------------------------------------------ PART 3: arithmetic for the strangle at the PRE frame
print('\nPART 3  two-wing strangle priced at the PRE frame (asks at that frame; model: same mu, sd multiplied by rho)')
preframe = [d for d in FR if d['ts'] == pre_t][0]
ev, ms = event_frame(preframe); rs = rungs(ms)
mu, sd = PRE['mu'], PRE['sd']
def nearest(target, side):
    c = [r for r in rs]
    return min(c, key=lambda r: abs(r[0] - target))
ru, rl = nearest(mu + 1.5 * sd, 'u'), nearest(mu - 1.5 * sd, 'l')
yes_px, no_px = ru[3], 1.0 - rl[2]                         # buy YES at the ask of the upper rung; buy NO = sell YES at the bid of the lower rung
print('  upper rung T%.3f YES ask %.2f (bid %.2f)  fee %.4f | lower rung T%.3f NO price %.2f (YES bid %.2f)  fee %.4f' % (ru[0], yes_px, ru[2], fee_c(yes_px), rl[0], no_px, rl[2], fee_c(no_px)))
cost = yes_px + fee_c(yes_px) + no_px + fee_c(no_px)
print('  total cost of the pair, fee included: %.4f $ per contract pair (spread already paid by buying at the ask)' % cost)
def pair_value(rho):
    s = sd * rho
    pu = 1.0 - Phi((ru[0] - mu) / s)                      # P(S > Ku)
    pl = Phi((rl[0] - mu) / s)                            # P(S <= Kl) -> NO wins
    return pu + pl
print('  model rho    P(YES wins)+P(NO wins)    net per pair ($)')
for rho in (1.00, 1.05, 1.10, 1.15, 1.20, 1.30, 1.40, 1.50):
    print('   %.2f        %.4f                  %+.4f' % (rho, pair_value(rho), pair_value(rho) - cost))
lo, hi = 0.5, 3.0
for _ in range(80):
    mid_ = (lo + hi) / 2
    if pair_value(mid_) - cost < 0: lo = mid_
    else: hi = mid_
rho_need = hi
S_pre, mu_pre = PRE['sd'], PRE['mu']
rho4 = math.sqrt(S_pre ** 2 + (e4 * mu_pre) ** 2) / S_pre
rho5 = math.sqrt(S_pre ** 2 + (e5 * mu_pre) ** 2) / S_pre
print('  rho_need (net = 0) = %.3f' % rho_need)
print('  e4*mu = $%.4f, e5*mu = $%.4f against ladder sd_pre $%.4f  ->  rho_hat (4 releases) %.3f, rho_hat (5) %.3f' % (e4 * mu_pre, e5 * mu_pre, S_pre, rho4, rho5))

# ------------------------------------------------------------------ PART 4: declared verdict
print('\nPART 4  declared rules')
def p1(rh): return 'PASS' if rho_need <= rh - 0.05 else ('FAIL' if rho_need > rh else 'MARGINAL')
Rlvl = PRE['V'] / (sum(cV) / len(cV)) if cV else None
for tag, rh in (('4 verified releases', rho4), ('5 incl. unverified 11-25', rho5)):
    thr = 1.0 + 0.5 * (rh - 1.0)
    p2 = None if Rlvl is None else ('ladder did NOT widen' if Rlvl < thr else 'ladder widened')
    print('  [%s] rho_hat %.3f | P1 ECON: rho_need %.3f vs rho_hat -> %s | V_pre/mean V(controls, n=%d) = %s, threshold %.3f -> P2 WIDTH: %s' % (tag, rh, rho_need, p1(rh), len(cV), 'n/a' if Rlvl is None else '%.3f' % Rlvl, thr, p2))
    v = 'OPEN-PROBE' if (p1(rh) == 'PASS' and p2 == 'ladder did NOT widen') else 'NULL'
    print('     declared verdict: %s' % v)
print('  independent releases behind the ledger leg: 1 (n = 1: no verdict is a finding); behind the candle leg: 4 (5 with the unverified one)')

# ------------------------------------------------------------------ PART 5: the single worked strangle's outcome (labelled OUTCOME; not used above)
print('\nPART 5  OUTCOME for the one worked strangle (event close 22:00Z 12-23): final recorded frames of the event, last-trade of the two rungs')
for d in FR:
    if dt.datetime.fromtimestamp(d['ts'], UTC) > dt.datetime(2026, 12, 23, 21, 0, tzinfo=UTC) and d['ts'] < REL + 6 * 3600:
        for m in d['markets']:
            if m['event'].endswith('KXNATGASD-26DEC2317') and abs(float(re.search(r'-T?([0-9.]+)$', m['id']).group(1)) - ru[0]) < 1e-9 or (m['event'].endswith('KXNATGASD-26DEC2317') and abs(float(re.search(r'-T?([0-9.]+)$', m['id']).group(1)) - rl[0]) < 1e-9):
                print('   %s %s yes bid/ask %s/%s last %s' % (hm(d['ts']), m['id'], m.get('yb'), m.get('ya'), m.get('last')))

# ------------------------------------------------------------------ PART 6: POST-HOC DESCRIPTIVE (written after Parts 1-5 had printed; NOT part of the declared verdict)
print('\nPART 6  POST-HOC descriptive, added after the declared parts printed (they are what the forward test is built from, not evidence)')
print('  6a. why the declared strangle is not a wing: rungs with spread <= 4c end at T%.3f above and T%.3f below; mu_pre %.4f, sd_pre %.4f -> the upper rung sits %.2f sd above mu, the lower %.2f sd below' % (max(r[0] for r in rs), min(r[0] for r in rs), mu, sd, (ru[0] - mu) / sd, (mu - rl[0]) / sd))
rs_any = rungs(ms, maxsp=1.0)
def nearest_any(target): return min(rs_any, key=lambda r: abs(r[0] - target))
ru2, rl2 = nearest_any(mu + 1.5 * sd), nearest_any(mu - 1.5 * sd)
yes2, no2 = ru2[3], 1.0 - rl2[2]
cost2 = yes2 + fee_c(yes2) + no2 + fee_c(no2)
def pv2(rho):
    s = sd * rho
    return (1.0 - Phi((ru2[0] - mu) / s)) + Phi((rl2[0] - mu) / s)
lo, hi = 0.5, 3.0
for _ in range(80):
    m_ = (lo + hi) / 2
    if pv2(m_) - cost2 < 0: lo = m_
    else: hi = m_
print('  6b. wings at the rungs nearest +-1.5 sd with ANY two-sided quote: upper T%.3f (%.2f sd, YES ask %.2f, bid %.2f), lower T%.3f (%.2f sd, YES bid %.2f, ask %.2f); pair cost incl. fee %.4f; rho_need %.3f' % (ru2[0], (ru2[0] - mu) / sd, yes2, ru2[2], rl2[0], (mu - rl2[0]) / sd, rl2[2], rl2[3], cost2, hi))
print('      spreads on those wings: upper %.2f, lower %.2f; net per pair at rho 1.10 / 1.20 / 1.30 : %+.4f %+.4f %+.4f' % (ru2[3] - ru2[2], rl2[3] - rl2[2], pv2(1.1) - cost2, pv2(1.2) - cost2, pv2(1.3) - cost2))
thu = ex4[:3]
mt = sum(thu) / 3.0; et = math.sqrt(mt)
rt = math.sqrt(S_pre ** 2 + (et * mu_pre) ** 2) / S_pre
print('  6c. Thursday-15:30Z releases only (3 candles, each holds only the half hour AFTER the print): e %.3f%%  rho_hat %.3f  (declared-rule cell of 4 gave %.3f; Wed 17:00Z cells had NEGATIVE excess, n = 1 verified + 1 unverified)' % (100 * et, rt, rho4))
print('      ratio of the largest to the mean of the three excess variances: %.2f (one candle, 12-10, carries %.0f%% of the total)' % (max(thu) / mt, 100 * max(thu) / sum(thu)))
need_e = math.sqrt(max(rho_need ** 2 - 1.0, 0.0)) * S_pre / mu_pre
print('  6d. e needed for net 0 with the declared wings: %.3f%% (rho_need %.3f); with the 6b wings: %.3f%%' % (100 * need_e, rho_need, 100 * math.sqrt(max(hi ** 2 - 1.0, 0.0)) * S_pre / mu_pre))
# 6e. the lower wing alone (the only wing the recorder holds near 1.5 sd): NO at 1 - YES bid of T3.115, one contract, same model
pn = 1.0 - rl[2]; cn = pn + fee_c(pn)
def pw(rho): return Phi((rl[0] - mu) / (sd * rho))
lo, hi = 0.5, 3.0
for _ in range(80):
    m_ = (lo + hi) / 2
    if pw(m_) - cn < 0: lo = m_
    else: hi = m_
print('  6e. lower wing alone: NO on T%.3f at %.2f + fee %.4f = %.4f; P(win) at rho 1.00/1.10/1.16/1.20 = %.4f %.4f %.4f %.4f; rho_need %.3f; net per contract at rho 1.00/1.10/1.16 = %+.4f %+.4f %+.4f' % (rl[0], pn, fee_c(pn), cn, pw(1.0), pw(1.1), pw(1.16), pw(1.2), hi, pw(1.0) - cn, pw(1.1) - cn, pw(1.16) - cn))
print('      the upper wing (+1.5 sd = %.3f) is NOT in the ledger frame: the recorder keeps only vol24 > 0 rungs and the highest rung with any quote at PRE is T%.3f (%.2f sd). A strangle cannot be priced from the ledger today; this is an Engineering/recorder gap, stated in STORAGE-313.' % (mu + 1.5 * sd, max(r[0] for r in rs_any), (max(r[0] for r in rs_any) - mu) / sd))
