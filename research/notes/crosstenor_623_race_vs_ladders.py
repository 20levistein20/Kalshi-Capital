#!/usr/bin/env python3 -I
"""CROSSTENOR-623 analysis (crosstenor, metals; desks P5/P6).  Read-only; run from repo root:
    python3 -I research/notes/crosstenor_623_race_vs_ladders.py
Reads data/snaps/*/*.json.gz (engine ledger), data/cache/perp_candles.json and
research/notes/crosstenor_623_whengoldhit_connector.json (connector quotes saved by hand, 2026-12-24 12:14Z).
Nothing is written.  Questions (pre-declared before the first run):
 Q1 Is the one-market "hit A before B" race (KXGOLDHIT 3500V3850, KXSILVERHIT 40V45) priced at the vol-free
    gambler's-ruin fair P(A first)=(B-S)/(B-A) on the perp ref, and is the residual big enough to clear the taker wall?
 Q2 Do the nested WHENGOLDHIT deadlines (Jan..Jul 2027, same Pyth feed) imply the same vol as the Dec-31 MON ladder?
 Q3 Does the 7-day-out MON ladder, the weekly and the race give one coherent gold level (centre vs ref)?
"""
import json, gzip, glob, math, datetime, sys, collections
import numpy as np
from scipy.stats import norm
from scipy.optimize import brentq, least_squares
sys.path.insert(0, '.')
from engine.fees import kalshi_fee

UTC = datetime.timezone.utc
fs = sorted(glob.glob('data/snaps/*/*.json.gz'))
frames = [json.load(gzip.open(f)) for f in fs]
print('frames', len(frames), datetime.datetime.fromtimestamp(frames[0]['ts'], UTC).strftime('%m-%d %H:%MZ'), '->',
      datetime.datetime.fromtimestamp(frames[-1]['ts'], UTC).strftime('%m-%d %H:%MZ'))
C = 20
def fee_c(p):  # taker fee per contract in cents at lot C (engine formula, rounded up per lot)
    return 100 * kalshi_fee(p, C) / C

# ---------------- Q1 race vs gambler's ruin ----------------
print('\n=== Q1 race (hit A before B) vs vol-free gambler ruin on the perp ref ===')
RACE = {'KXGOLDHIT': ('GOLD', 3500., 3850.), 'KXSILVERHIT': ('SILVER', 40., 45.)}
res = {}
for ser, (und, A, B) in RACE.items():
    rows = []
    for d in frames:
        p = d['perps'].get('P:KX%sPERP' % und)
        for m in d['markets']:
            if m['series'] == ser and m.get('yb') is not None and m.get('ya') is not None and p:
                S = p['ref'] / p['cs']
                rows.append(dict(ts=d['ts'], S=S, yb=m['yb'], ya=m['ya'], ybs=m['ybs'], yas=m['yas'],
                                 gr=(B - S) / (B - A), lg=math.log(B / S) / math.log(B / A)))
    res[ser] = rows
    n = len(rows)
    mid = np.array([(r['yb'] + r['ya']) / 2 for r in rows]); gr = np.array([r['gr'] for r in rows])
    lg = np.array([r['lg'] for r in rows]); S = np.array([r['S'] for r in rows])
    r = mid - gr
    print('\n%s (%s %g V %g): n=%d two-sided frames; ref range %.2f-%.2f' % (ser, und, A, B, n, S.min(), S.max()))
    print('  mid - gambler fair (arith): mean %+.2fc sd %.2fc min %+.1fc max %+.1fc; (log-form fair: mean %+.2fc)' %
          (100 * r.mean(), 100 * r.std(), 100 * r.min(), 100 * r.max(), 100 * (mid - lg).mean()))
    dm, dS = np.diff(mid), np.diff(S)
    b = np.polyfit(dS, dm, 1)[0]
    print('  pass-through dmid/dS per frame: %.5f vs gambler slope %.5f (ratio %.2f); corr %.2f' % (b, -1 / (B - A), b / (-1 / (B - A)), np.corrcoef(dm, dS)[0, 1]))
    rr = r - r.mean()
    print('  residual lag-1 autocorr %.2f; mean spread %.1fc' % (np.corrcoef(rr[:-1], rr[1:])[0, 1], 100 * np.mean([x['ya'] - x['yb'] for x in rows])))
    # executable edge vs the martingale fair, taker, both sides, at lot C (hold to resolution; fair = gr; basis sens +-$1.3 = +-1.3/(B-A))
    basis = (1.3 / 3645.) * float(np.mean(S)) / (B - A)
    for lab, shift in (('central', 0.0), ('fair shifted by a 3.6 bp (gold $1.3) ref-vs-settle basis', basis)):
        out = []
        for x in rows:
            # NO-buy (fade rich YES): cost = 1 - yb ; fair NO = 1 - gr
            e_no = (1 - x['gr'] - shift) - (1 - x['yb']) - fee_c(1 - x['yb']) / 100
            # YES-buy: cost ya; fair YES = gr
            e_yes = (x['gr'] - shift) - x['ya'] - fee_c(x['ya']) / 100
            out.append((e_no, e_yes))
        e = np.array(out)
        pos_no = (e[:, 0] > 0); pos_yes = (e[:, 1] > 0)
        print('  [%s] best-side net edge>0 (NO %d, YES %d of %d frames); max NO %+.1fc max YES %+.1fc; median NO %+.1fc YES %+.1fc' %
              (lab, pos_no.sum(), pos_yes.sum(), n, 100 * e[:, 0].max(), 100 * e[:, 1].max(), 100 * np.median(e[:, 0]), 100 * np.median(e[:, 1])))
        # clusters: consecutive frames (<=45 min apart) with positive net edge on the same side
        for nm, mask in (('NO', pos_no), ('YES', pos_yes)):
            ts = np.array([x['ts'] for x in rows])[mask]
            k = 0 if len(ts) == 0 else 1 + int(np.sum(np.diff(ts) > 45 * 60))
            days = len(set(datetime.datetime.fromtimestamp(t, UTC).strftime('%m-%d') for t in ts))
            sz = [min(x['ybs'] if nm == 'NO' else x['yas'], 1e9) for x, mk in zip(rows, mask) if mk]
            print('     %s: %d frames = %d episodes over %d UTC days; displayed size at those frames: median %s, max %s' %
                  (nm, mask.sum(), k, days, ('%.0f' % np.median(sz)) if sz else '-', ('%.0f' % np.max(sz)) if sz else '-'))
    # latest frame
    x = rows[-1]
    print('  last frame %s: S=%.2f bid %.2f x%.0f ask %.2f x%.0f gambler fair %.3f (mid-fair %+.1fc)' % (
        datetime.datetime.fromtimestamp(x['ts'], UTC).strftime('%m-%d %H:%MZ'), x['S'], x['yb'], x['ybs'], x['ya'], x['yas'], x['gr'],
        100 * ((x['yb'] + x['ya']) / 2 - x['gr'])))


# ---- Q1b: does the gold race residual revert fast enough to trade as a round trip? (pre-declared: NO at ask when mid-fair >= +3c, exit 2 frames later at the NO bid)
print('\n=== Q1b gold race round trip: fade a residual >= +3c (taker in, taker out 2 frames = about 1h later) ===')
rows = res['KXGOLDHIT']
mid = np.array([(x['yb'] + x['ya']) / 2 for x in rows]); gr = np.array([x['gr'] for x in rows]); rsd = mid - gr
d_res = rsd[1:] - rsd[:-1]
b_rev = np.polyfit(rsd[:-1] - rsd.mean(), d_res, 1)[0]
print('  per-frame reversion coefficient of the residual: %.3f (0 = none, -1 = full)' % b_rev)
trades = []
for i in range(len(rows) - 2):
    if rsd[i] >= 0.03 and (i == 0 or rsd[i - 1] < 0.03 or True):
        x0, x2 = rows[i], rows[i + 2]
        if x2['ts'] - x0['ts'] > 2 * 3600: continue
        cost = 1 - x0['yb']; exit_ = 1 - x2['ya']        # buy NO at (1 - yes bid); sell NO at (1 - yes ask)
        pnl = exit_ - cost - fee_c(cost) / 100 - fee_c(exit_) / 100
        trades.append((x0['ts'], rsd[i], cost, exit_, pnl, x0['ybs']))
print('  signals %d' % len(trades))
tt = np.array([t[0] for t in trades])
eps = 0 if len(tt) == 0 else 1 + int(np.sum(np.diff(tt) > 90 * 60))
print('  independent episodes (gaps > 90 min): %d' % eps)
if trades:
    pn = np.array([t[4] for t in trades])
    print('  round-trip net P&L per contract: mean %+.2fc median %+.2fc min %+.1fc max %+.1fc; positive %d of %d; entry depth (YES-bid size) median %.0f' % (
        100 * pn.mean(), 100 * np.median(pn), 100 * pn.min(), 100 * pn.max(), int((pn > 0).sum()), len(pn), np.median([t[5] for t in trades])))
    for t in trades[:3] + trades[-2:]:
        print('    %s resid %+.1fc NO in %.2f out %.2f net %+.1fc size %.0f' % (datetime.datetime.fromtimestamp(t[0], UTC).strftime('%m-%d %H:%MZ'), 100 * t[1], t[2], t[3], 100 * t[4], t[5]))
big = [(datetime.datetime.fromtimestamp(x['ts'], UTC).strftime('%m-%d %H:%MZ'), 100 * r_, x['S']) for x, r_ in zip(rows, rsd) if r_ > 0.06]
print('  frames with residual > +6c: %d; first/last %s %s' % (len(big), big[:1], big[-1:]))

print('  gold race path, last 14 frames (UTC): ts, ref, YES bid x size, YES ask x size, gambler fair, mid-fair')
for x in rows[-14:]:
    print('    %s ref %.1f  %.2f x%-4.0f %.2f x%-4.0f fair %.3f  resid %+.1fc' % (datetime.datetime.fromtimestamp(x['ts'], UTC).strftime('%m-%d %H:%M'), x['S'], x['yb'], x['ybs'], x['ya'], x['yas'], x['gr'], 100 * ((x['yb'] + x['ya']) / 2 - x['gr'])))

# ---------------- Q2 touch-implied vol term structure vs terminal ladders ----------------
print('\n=== Q2 nested WHENGOLDHIT deadlines (4000, Pyth 3712) vs the Dec-31 ladders ===')
cj = json.load(open('research/notes/crosstenor_623_whengoldhit_connector.json'))
now = datetime.datetime(2026, 12, 24, 12, 14, tzinfo=UTC)
last = frames[-1]
S0 = last['perps']['P:KXGOLDPERP']['ref'] / last['perps']['P:KXGOLDPERP']['cs']
Bk = 4000.
def p_touch(s, T):
    b = math.log(Bk / S0); m = -s * s / 2; sq = s * math.sqrt(T)   # price martingale: log drift -s^2/2
    return norm.cdf((-b + m * T) / sq) + math.exp(2 * m * b / (s * s)) * norm.cdf((-b - m * T) / sq)
print('perp ref at last frame (%s): %.1f' % (datetime.datetime.fromtimestamp(last['ts'], UTC).strftime('%m-%d %H:%MZ'), S0))
ivb, iva = [], []
for mk in cj['markets']:
    dt = datetime.datetime.fromisoformat(mk['deadline_close_utc'].replace('Z', '+00:00'))
    T = (dt - now).total_seconds() / (365 * 86400)
    row = []
    for key in ('yes_bid', 'yes_ask'):
        p = mk[key]
        row.append(None if p is None else brentq(lambda s: p_touch(s, T) - p, 0.01, 3.0))
    ivb.append(row[0]); iva.append(row[1])
    print('  deadline %s T=%.3fy  bid %s ask %s  implied vol bid %s ask %s   OI %.0f' % (
        mk['deadline_close_utc'][:10], T, mk['yes_bid'], mk['yes_ask'],
        'n/a' if row[0] is None else '%.3f' % row[0], 'n/a' if row[1] is None else '%.3f' % row[1], mk['open_interest']))
bids = [v for v in ivb if v is not None]
print('  bid-implied vol Feb-Jul: min %.3f max %.3f (spread of term structure %.1f vol pts); ask-implied Feb-Jul: %.3f-%.3f' % (
    min(bids), max(bids), 100 * (max(bids) - min(bids)), min(v for v in iva[1:]), max(v for v in iva[1:])))
# MON ladder implied vol: fit level/sd of normal digital on two-sided rungs of KXGOLDMON in the last 6 frames
def fit_ladder(ser, fr):
    pts = [(m['strike']['floor'], (m['yb'] + m['ya']) / 2, m['close']) for m in fr['markets']
           if m['series'] == ser and m.get('yb') is not None and m.get('ya') is not None and m['ya'] - m['yb'] <= 0.06
           and 0.03 <= (m['yb'] + m['ya']) / 2 <= 0.97 and m.get('strike') and m['strike'].get('floor') is not None]
    if len(pts) < 3: return None
    K = np.array([p[0] for p in pts]); P = np.array([p[1] for p in pts]); cl = pts[0][2]
    r = least_squares(lambda x: norm.cdf((x[0] - K) / abs(x[1])) - P, [S0, 0.01 * S0])
    return r.x[0], abs(r.x[1]), len(pts), cl
print('  Dec-31 ladder (KXGOLDMON, close 22:00Z) fitted normal-digital level and sd, last 6 frames:')
vols = []
for fr in frames[-6:]:
    f = fit_ladder('KXGOLDMON', fr)
    if f:
        Tm = (f[3] - fr['ts']) / (365 * 86400)
        # sd is in dollars at close; annualised vol equivalent = sd/S/sqrt(T) (calendar-time, as the touch pricer uses)
        vols.append(f[1] / S0 / math.sqrt(Tm))
        print('    %s level %.1f (ref %.1f, %+.1f$) sd %.1f$ n=%d rungs -> calendar-time vol %.3f' % (
            datetime.datetime.fromtimestamp(fr['ts'], UTC).strftime('%m-%d %H:%MZ'), f[0], fr['perps']['P:KXGOLDPERP']['ref'] / 0.001,
            f[0] - fr['perps']['P:KXGOLDPERP']['ref'] / 0.001, f[1], f[2], vols[-1]))
cand = json.load(open('data/cache/perp_candles.json'))['candles']['KXGOLDPERP']
cl = np.array([x[4] for x in cand], dtype=float)
rets = np.diff(np.log(cl))
live = rets[rets != 0]
print('  perp hourly candles: %d bars, last %s; flat (zero-return) bars %d of %d' % (
    len(cand), datetime.datetime.fromtimestamp(cand[-1][0], UTC).strftime('%m-%d %H:%MZ'), int((rets == 0).sum()), len(rets)))
for h in (24 * 7, 24 * 14, len(rets)):
    rr_ = rets[-h:]
    print('  hourly realised vol last %d h: %.3f (x sqrt 8760, calendar hours)' % (len(rr_), rr_.std() * math.sqrt(8760)))
print('  MON-implied calendar vol (mean of last 6 frames) %.3f vs touch bids %.3f-%.3f' % (np.mean(vols), min(bids), max(bids)))

# ---------------- Q3 centre coherence across tenors ----------------
print('\n=== Q3 ladder centre minus perp ref by tenor (gold, normal-digital fit, last 40 frames with >=3 rungs) ===')
for ser in ('KXGOLDD', 'KXGOLDW', 'KXGOLDMON'):
    g = []
    for fr in frames[-60:]:
        evs = collections.defaultdict(list)
        for m in fr['markets']:
            if m['series'] == ser: evs[m['event']].append(m)
        for ev, ms in evs.items():
            fk = [m for m in ms if m.get('yb') is not None and m.get('ya') is not None]
            if min(m['close'] for m in fk) - fr['ts'] < 3 * 3600 if fk else True: continue   # skip last 3h to close
            f = fit_ladder(ser, {'markets': fk})
            if f and f[2] >= 3:
                g.append(f[0] - fr['perps']['P:KXGOLDPERP']['ref'] / 0.001)
    if g:
        g = np.array(g)
        print('  %-10s n=%d mean %+.2f$ median %+.2f$ sd %.2f$' % (ser, len(g), g.mean(), np.median(g), g.std()))
