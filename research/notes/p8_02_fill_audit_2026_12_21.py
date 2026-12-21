#!/usr/bin/env python3
"""P8-02 (ladder overreaction fade) fill audit, 2026-12-21. Research only: reads data/, never writes it, no network,
no connector call. Run from anywhere:  python3 research/notes/p8_02_fill_audit_2026_12_21.py > out.txt

What it does, for each ENTRY (buy) fill of P8-02 in data/fills/*.jsonl:
  A  rebuilds the parent's inputs at that tick from data/snaps + data/meta/perp_bars.json + perp_tape.json and checks
     they reproduce the ledger `fair` and the `excess` in the tag (if they do not, the reconstruction is not trusted);
  B  vol the parent used (realized_vol on 96 'ref' bars blended 0.5 with the prior, clamped) vs a gap-skipping 7-day
     hourly-candle vol (steps > 3960 s dropped from numerator and span; floor 0.75 x prior);
  C  the ladder's own implied vol (free-centre least squares on the anchors, replay's rules; nearest-the-money fit;
     centre-fixed-at-perp fit) and the fair the bot's own formula gives at each vol;
  D  leave-one-out ladder fair for the rung (free centre and sigma; and perp + older-step basis), held-out error;
  E  booked edge vs edge under each alternative fair (same convention as the ledger: side fair - px);
  F  markouts at later recorded snapshots (mid and bid of the side held), the part explained by the perp move,
     the mark now, the settle state, the depth-book exit value of the open positions;
  G  the share of P8-02's life P&L sitting in each open position (ledger equity row + account file).
Prices are dollars per contract (0.47 = 47c). Strikes in underlying units. Nothing here looks past a tick except in the
markout section (F), which is labelled as after-the-fact."""
import json, gzip, glob, math, bisect, datetime, os, sys, re, importlib.util
from collections import defaultdict
import numpy as np
from scipy.optimize import least_squares, minimize_scalar
from scipy.stats import norm

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..') + '/'
sys.path.insert(0, R)
from engine.sdk import prob_above, realized_vol, strike_prob, YEAR_S   # read-only imports of the engine's own maths
from engine.fees import kalshi_fee                                    # taker fee formula (read-only)

def hm(x): return datetime.datetime.fromtimestamp(x, datetime.timezone.utc).strftime('%m-%d %H:%M:%S')
def c1(x): return 'None' if x is None else '%+.1fc' % (100 * x)       # signed cents
def c0(x): return 'None' if x is None else '%.1fc' % (100 * x)
def pr(*a): print(*a, flush=True)

# ------------------------------------------------------------------ load (all read-only)
snap_files = sorted(glob.glob(R + 'data/snaps/*/*.json.gz'))
SN = [json.load(gzip.open(f)) for f in snap_files]
SN.sort(key=lambda s: s['ts'])
ST = [s['ts'] for s in SN]
STEPS = []
for dd in sorted(glob.glob(R + 'data/episodes/2026-12-*/steps.jsonl.gz')):
    for l in gzip.open(dd, 'rt'): STEPS.append(json.loads(l))
STEPS.sort(key=lambda s: s['ts'])
assert len(STEPS) == len(SN) and all(abs(a - b['ts']) < 1e-6 for a, b in zip(ST, STEPS)), 'snaps and episode steps misaligned'
MK = [{m['id']: m for m in s['markets']} for s in SN]
TAPE = json.load(open(R + 'data/meta/perp_tape.json'))
BARS = json.load(open(R + 'data/meta/perp_bars.json'))
CANDLES = json.load(open(R + 'data/cache/perp_candles.json'))['candles']
TICKS = {}
for l in open(R + 'data/ticks.jsonl'):
    d = json.loads(l); TICKS[d['ts']] = d
SETTLED = json.load(open(R + 'data/meta/settled.json'))
RULES = json.load(open(R + 'data/meta/rules.json'))

spec = importlib.util.spec_from_file_location('p8_02_strat', R + 'strategies/p8_flow/p8_ladder_overreaction_fade.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
PAR = mod.LadderOverreactionFade.PARAMS          # the bot's own constants, read from its file
SERIES = PAR['series']; VP = PAR['vol_prior']

fills = []
for f in sorted(glob.glob(R + 'data/fills/*.jsonl')):
    for l in open(f):
        if '"P8-02"' in l:
            d = json.loads(l)
            if d['bot'] == 'P8-02': fills.append(d)
fills.sort(key=lambda d: d['ts'])
acct = json.load(open(R + 'data/accounts/P8-02.json'))

def step_of(ts):
    k = min(range(len(ST)), key=lambda i: abs(ST[i] - ts)); assert abs(ST[k] - ts) < 1e-3; return k

# ------------------------------------------------------------------ the parent's inputs (replicated from the bot + engine)
def perp_q(k, perp): return SN[k]['perps']['P:' + perp]
def _mid(q):                                                    # engine/perptape._mid
    b, a = q.get('bid'), q.get('ask')
    return (b + a) / 2.0 if (b and a) else (q.get('mark') or q.get('last') or q.get('ref'))
def S_of(k, perp):
    q = perp_q(k, perp); return q['ref'] / (q.get('cs') or 1.0)
def bars_seen(k, perp, n=96):
    """ctx.perp_hist(perp,'ref',res='bars',n=96,und=True) as the bot saw it at tick k: bars of earlier 30-min slots are
    final in the file; the current slot's bar held THIS tick's quote (the file now holds its later value)."""
    q = perp_q(k, perp); slot = int(ST[k] // 1800) * 1800; cs = q.get('cs') or 1.0
    rows = [r for r in BARS[perp] if r[0] < slot] + [[slot, round(_mid(q), 6), q.get('ref'), None, int(bool(q.get('open')))]]
    out = [(r[0], r[2] / cs) for r in rows if r[2] is not None]
    return out[-n:], rows
def tape_at(k, perp, ts):                                       # the bot's tape_at(): tape within 3600 s, else bars within 2400 s
    cs = perp_q(k, perp).get('cs') or 1.0
    for res in ('tape', 'bars'):
        h = [(r[0], r[4] / cs) for r in TAPE[perp] if r[4] is not None] if res == 'tape' else bars_seen(k, perp)[0]
        best = None
        for t, v in h:
            if t <= ts: best = (t, v)
            else: break
        if best and ts - best[0] <= (3600.0 if res == 'tape' else 2400.0): return best[1], best[0], res
    return None, None, None
def parent_vol(k, perp, ser):
    vp = float(VP[ser]); ser_b, rows = bars_seen(k, perp, int(PAR['vol_n']))
    v = realized_vol(ser_b)
    vol = vp if v is None else max(0.5 * vp, min(2.0 * vp, (1.0 - PAR['vol_w']) * vp + PAR['vol_w'] * v))
    return vol, v, vp, ser_b

# ------------------------------------------------------------------ hourly, gap-skipping estimator (no look-ahead)
def hourly_series(perp, now):
    """Kalshi hourly candle closes (ts labels the hour END: checked against the tape) up to now, then the engine tape's
    mid at each later on-the-hour (latest tape row at or before the hour, within 600 s); last 7 days only."""
    pts = [(r[0], r[4]) for r in CANDLES[perp] if r[4] is not None and r[0] <= now]
    last = pts[-1][0] if pts else 0
    tp = TAPE[perp]; xs = [r[0] for r in tp]
    H = (int(last // 3600) + 1) * 3600
    while H <= now:
        i = bisect.bisect_right(xs, H) - 1
        if i >= 0 and H - xs[i] <= 600:
            b, a = tp[i][1], tp[i][2]
            v = (b + a) / 2.0 if (b and a) else tp[i][3]
            if v: pts.append((H, v))
        H += 3600
    return [p for p in pts if p[0] > now - 7 * 86400 and p[0] <= now]
def gap_skip_vol(series, max_step=3960.0):
    acc = span = 0.0; n = 0; dropped = 0
    for (t0, a), (t1, b) in zip(series, series[1:]):
        dt = t1 - t0
        if dt <= 0 or dt > max_step or not a or not b:
            dropped += (1 if dt > max_step else 0); continue
        acc += math.log(b / a) ** 2; span += dt; n += 1
    return (math.sqrt(acc / span * YEAR_S) if span > 0 and n >= 3 else None), n, span, dropped

# ------------------------------------------------------------------ ladder fits (replay's rules)
def pabove(cen, K, t, s):
    sd = s * math.sqrt(t); return norm.cdf((np.log(cen / np.asarray(K, float)) - 0.5 * sd * sd) / sd)
def fit_free(Ks, mids, t, c0_):
    Ks = np.asarray(Ks, float); mids = np.asarray(mids, float); best = None
    for s0 in (0.05, 0.1, 0.2, 0.4):
        try:
            r = least_squares(lambda x: pabove(math.exp(x[0]), Ks, t, math.exp(x[1])) - mids, [math.log(c0_), math.log(s0)], method='lm')
        except Exception: continue
        if best is None or r.cost < best.cost: best = r
    return None if best is None else (math.exp(best.x[0]), math.exp(best.x[1]), best.cost)
def fit_sigma_only(Ks, mids, t, cen):
    Ks = np.asarray(Ks, float); mids = np.asarray(mids, float)
    grid = np.exp(np.linspace(math.log(0.005), math.log(5.0), 500))
    sse = [float(np.sum((pabove(cen, Ks, t, g) - mids) ** 2)) for g in grid]
    i = int(np.argmin(sse)); lo, hi = grid[max(i - 1, 0)], grid[min(i + 1, len(grid) - 1)]
    r = minimize_scalar(lambda ls: float(np.sum((pabove(cen, Ks, t, math.exp(ls)) - mids) ** 2)), bounds=(math.log(lo), math.log(hi)), method='bounded')
    return math.exp(r.x)
def mid_of(m): return (m['yb'] + m['ya']) / 2
def twosided(m): return m.get('yb') is not None and m.get('ya') is not None and m['ya'] > m['yb']
def anchors(k, ev):
    out = []
    for tid, m in MK[k].items():
        if m['event'] == ev and twosided(m) and (m.get('strike') or {}).get('type') == 'greater' and m['strike'].get('floor') is not None \
                and 0.03 <= mid_of(m) <= 0.97 and m['ya'] - m['yb'] <= 0.0501:
            out.append(tid)
    return sorted(out, key=lambda t: MK[k][t]['strike']['floor'])
def tyears(k, m): return max(m['close'] - ST[k], 60.0) / YEAR_S
def ladder_fits(k, ev, rung):
    """free-centre fit on all anchors; LOO for `rung`; near-the-money fits; held-out errors for every anchor. None if < 3 anchors."""
    an = anchors(k, ev)
    if len(an) < 3: return dict(n=len(an), an=an)
    m0 = MK[k][an[0]]; t = tyears(k, m0)
    Ks = [MK[k][a]['strike']['floor'] for a in an]; md = [mid_of(MK[k][a]) for a in an]
    full = fit_free(Ks, md, t, float(np.median(Ks)))
    d = dict(n=len(an), an=an, t=t, Ks=Ks, md=md, full=full)
    d['loo'] = {}
    if len(an) >= 4:                                              # leave-one-out needs at least 3 left for 2 parameters + 1 check
        for j, tid in enumerate(an):
            idx = [i for i in range(len(an)) if i != j]
            fj = fit_free([Ks[i] for i in idx], [md[i] for i in idx], t, full[0])
            pos = 'bottom' if j == 0 else ('top' if j == len(an) - 1 else 'interior')
            d['loo'][tid] = dict(F=float(pabove(fj[0], Ks[j], t, fj[1])), c=fj[0], s=fj[1], pos=pos, mid=md[j])
    d['rung_in'] = rung in an
    # nearest-the-money: the 4 anchors whose mid is closest to 0.5, excluding the rung itself
    oth = [i for i, a in enumerate(an) if a != rung]
    ntm = sorted(oth, key=lambda i: abs(md[i] - 0.5))[:4]
    d['ntm_idx'] = sorted(ntm)
    if len(ntm) >= 3:
        d['ntm'] = fit_free([Ks[i] for i in ntm], [md[i] for i in ntm], t, float(np.median([Ks[i] for i in ntm])))
    return d
def basis_older(k, ev, perp):
    """median (ladder centre - perp S) over the 4 OLDER steps (needs >= 2), replay's F_perp rule."""
    ds = []
    for j in range(1, 5):
        if k - j < 0: break
        a = anchors(k - j, ev)
        if len(a) < 6: continue
        t = tyears(k - j, MK[k - j][a[0]]); Ks = [MK[k - j][x]['strike']['floor'] for x in a]; md = [mid_of(MK[k - j][x]) for x in a]
        S = S_of(k - j, perp); fj = fit_free(Ks, md, t, S)
        ds.append(fj[0] - S)
    return (float(np.median(ds)), ds) if len(ds) >= 2 else (None, ds)


def event_series(ev, perp, min_an=5):
    """free-centre ladder fit at every snapshot where the event has >= min_an anchors and the perp is open: [(k, n, centre - perp S, sigma)]."""
    out = []
    for j in range(len(SN)):
        a = anchors(j, ev)
        if len(a) < min_an or perp_q(j, perp).get('ref') is None or not perp_q(j, perp).get('open'): continue   # closed-perp (weekend) steps would compare the ladder with a stale ref
        t = tyears(j, MK[j][a[0]]); S = S_of(j, perp)
        fj = fit_free([MK[j][x]['strike']['floor'] for x in a], [mid_of(MK[j][x]) for x in a], t, S)
        out.append((j, len(a), fj[0] - S, fj[1]))
    return out
def stats(v): return 'n=%d median %+.3f min %+.3f max %+.3f' % (len(v), float(np.median(v)), min(v), max(v)) if v else 'n=0'

# ------------------------------------------------------------------ report
pr('P8-02 fill audit, 2026-12-21. Everything below is computed by this script from data/ unless marked [read].')
pr('snapshots: %d (%s .. %s); fills of P8-02 in data/fills: %d [read]' % (len(SN), hm(ST[0]), hm(ST[-1]), len(fills)))
for f in fills:
    pr('  FILL [read]', hm(f['ts']), f['side'], f['qty'], f['inst'], 'px', f['px'], 'fee', f['fee'], 'fair', f.get('fair'), 'edge', f.get('edge'), 'tag', f['tag'])
pr('bot PARAMS read from the strategy file:', {k: PAR[k] for k in ('vol_prior', 'vol_n', 'vol_w', 'margin', 'jump_min', 'max_gap', 'p_lo', 'p_hi', 'notional', 'stop_min')})
_g = [r for r in CANDLES['KXGOLDPERP'] if r[0] == max(r2[0] for r2 in CANDLES['KXGOLDPERP'])][0]
_tp = TAPE['KXGOLDPERP']; _xs = [r[0] for r in _tp]
def _tmid(t): i = bisect.bisect_right(_xs, t) - 1; return (_tp[i][1] + _tp[i][2]) / 2, _xs[i]
_a, _ta = _tmid(_g[0]); _b, _tb = _tmid(_g[0] + 3600)
pr('candle ts label check (gold, last cached candle %s close %.4f): tape mid at the label %.4f (row %s) vs at label+1h %.4f (row %s) -> %s' % (
    hm(_g[0]), _g[4], _a, hm(_ta), _b, hm(_tb), 'label = hour END (close matches the tape AT the label)' if abs(_g[4] - _a) < abs(_g[4] - _b) else 'label = hour START'))

RESULT = {}
entries = [f for f in fills if f['side'] == 'buy']
for f in entries:
    k = step_of(f['ts']); tok = f['inst']; mid_id, side = tok.rsplit(':', 1); m = MK[k][mid_id]; ser = m['series']; perp = SERIES[ser]
    K = m['strike']['floor']; ev = m['event']; now = ST[k]; T_y = (m['close'] - now) / YEAR_S
    pr('\n' + '=' * 110)
    pr('ENTRY FILL: %s  %s %d @ %.2f  (%s)  step k=%d  tick ts %s' % (tok, side, f['qty'], f['px'], hm(f['ts']), k, hm(now)))
    pr('market [snap k]: close %s (%.2f h to close)  strike %s  YES %s/%s sizes %s/%s  NO %s/%s  vol24 %s' % (
        hm(m['close']), (m['close'] - now) / 3600, K, m['yb'], m['ya'], m['ybs'], m['yas'], m['nb'], m['na'], m['vol24']))
    rt = RULES.get(mid_id); pr('rules text [read]:', (rt or '')[:200])
    tk = TICKS.get(int(round(f['ts']))) or TICKS.get(int(f['ts'])); ms = tk['ms'] if tk else None
    pr('tick duration ms (data/ticks.jsonl) [read]: %s  -> quotes in the snapshot were fetched up to %.0f s after the stamp %s' % (ms, (ms or 0) / 1000, hm(now)))
    pr('perp [read from snapshot]: %s "%s" und %s' % (perp, SN[k]['perps']['P:' + perp].get('title'), SN[k]['perps']['P:' + perp].get('und')))
    ask_snap = m['ya'] if side == 'Y' else m['na']
    bk = STEPS[k]['books'].get(mid_id[2:])
    dep = None
    if bk:
        src = bk['no'] if side == 'Y' else bk['yes']                      # token asks = 1 - opposite-side bids
        dep = [(round(1 - px_, 4), sz) for px_, sz in src]
    pr('fill px %.2f vs snapshot ask of the token %s -> %s ; depth-book asks of the token (steps[k].books) %s ; lots available at <= px: %s (fill qty %d)' % (
        f['px'], ask_snap, 'SAME' if ask_snap is not None and abs(ask_snap - f['px']) < 1e-9 else 'DIFFERENT', None if dep is None else dep[:4],
        None if dep is None else round(sum(sz for p_, sz in dep if p_ <= f['px'] + 1e-9), 2), f['qty']))

    # ---- A. the parent's inputs
    q = perp_q(k, perp); S = S_of(k, perp)
    vol, v_real, vp, bser = parent_vol(k, perp, ser)
    nb = len(bser); flat = sum(1 for (t0, a), (t1, b) in zip(bser, bser[1:]) if a == b)
    fn = strike_prob(m, lambda KK: prob_above(S, KK, T_y, vol))
    pr('A. parent inputs: perp %s ref %.4f cs %s open %s -> S %.4f ;  bars used %d (%s .. %s), flat steps (ref unchanged) %d of %d' % (
        perp, q['ref'], q['cs'], q['open'], S, nb, hm(bser[0][0]), hm(bser[-1][0]), flat, nb - 1))
    pr('   realized_vol(bars)=%s  prior=%.2f  blend 0.5/0.5 -> %.4f (clamp [%.3f, %.3f])  T=%.5f y' % (
        'None' if v_real is None else '%.4f' % v_real, vp, vol, 0.5 * vp, 2 * vp, T_y))
    fair_yes_led = f['fair']
    pr('   fair recomputed (YES) %.4f  vs ledger fair %.4f  diff %+.4f  %s' % (fn, fair_yes_led, fn - fair_yes_led, 'REPRODUCED' if abs(fn - fair_yes_led) < 6e-4 else 'NOT reproduced'))
    # reproduce the fade signal
    h = [(ST[j], MK[j][mid_id]) for j in range(max(0, k - 2), k + 1) if mid_id in MK[j]]
    (t_prev, mp), (t_now, mn) = h[-2], h[-1]
    mid_prev, mid_now = mid_of(mp), mid_of(mn)
    S_prev, tp_ts, tp_res = tape_at(k, perp, t_prev)
    f_prev = prob_above(S_prev, K, max(m['close'] - t_prev, 1.0) / YEAR_S, vol)
    jump = mid_now - mid_prev; explained = fn - f_prev; excess = jump - explained
    pr('   signal: mid_prev %.3f (%s) -> mid_now %.3f jump %+.3f ; S_prev %.4f (%s row %s) f_prev %.4f explained %+.3f excess %+.3f ; ledger tag: %s -> %s' % (
        mid_prev, hm(t_prev), mid_now, jump, S_prev, tp_res, hm(tp_ts), f_prev, explained, excess, f['tag'],
        'REPRODUCED' if abs(excess - float(re.search(r'[-+]\d\.\d+', f['tag']).group())) < 2e-3 else 'NOT reproduced'))
    pr('   guards: p_lo<=f_now<=p_hi %s ; |f_now - mid_prev| = %.3f <= max_gap %.2f %s' % (PAR['p_lo'] <= fn <= PAR['p_hi'], abs(fn - mid_prev), PAR['max_gap'], abs(fn - mid_prev) <= PAR['max_gap']))
    # perp drift while quotes were being fetched
    xs = [r[0] for r in TAPE[perp]]; i0 = bisect.bisect_right(xs, now + 1) - 1
    nxt = [r for r in TAPE[perp] if r[0] > now + 1][:2]
    cs = q['cs']
    pr('   perp ref in tape at the tick %.4f (row %s) ; next tape rows: %s  (underlying units: %s)' % (
        TAPE[perp][i0][4] / cs, hm(xs[i0]), [(hm(r[0])[6:], round(r[4] / cs, 3)) for r in nxt], 'ref/cs'))

    # perp drift between the stamp and the end of the tick (the quotes were fetched in that window); linear interpolation of the tape
    def S_interp(t):
        rows = TAPE[perp]; xs_ = [r[0] for r in rows]; i = bisect.bisect_right(xs_, t) - 1
        if i < 0 or i >= len(rows) - 1: return None
        w = (t - xs_[i]) / (xs_[i + 1] - xs_[i]); return (rows[i][4] + w * (rows[i + 1][4] - rows[i][4])) / cs
    S0i, S1i, Sh = S_interp(now), S_interp(now + (ms or 0) / 1000.0), S_interp(now + (ms or 0) / 2000.0)
    fetch_note = None if (S0i is None or S1i is None) else (S1i - S0i, Sh - S0i)
    pr('   perp S interpolated from the tape: at the stamp %s, at stamp+tick/2 %s, at stamp+tick %s -> drift to the end of the tick %s, to its midpoint %s (underlying units)' % (
        None if S0i is None else round(S0i, 3), None if Sh is None else round(Sh, 3), None if S1i is None else round(S1i, 3),
        None if fetch_note is None else '%+.3f' % fetch_note[0], None if fetch_note is None else '%+.3f' % fetch_note[1]))
    # ---- B. hourly estimator
    hs = hourly_series(perp, now); vh, nh, span_h, drp = gap_skip_vol(hs)
    vh_floor = None if vh is None else max(0.75 * vp, vh)
    vh_blend = None if vh is None else max(0.5 * vp, min(2.0 * vp, 0.5 * vp + 0.5 * vh))
    pr('B. hourly 7-day estimator: %d hourly points (%s .. %s), %d steps used (span %.1f h), %d gaps > 3960 s dropped; vol %s ; floored at 0.75 x prior (%.3f) -> %s ; [sensitivity: blended 0.5 with prior, clamped -> %s]' % (
        len(hs), hm(hs[0][0]), hm(hs[-1][0]), nh, span_h / 3600, drp, 'None' if vh is None else '%.4f' % vh, 0.75 * vp, 'None' if vh_floor is None else '%.4f' % vh_floor, 'None' if vh_blend is None else '%.4f' % vh_blend))

    # ---- C/D. ladder
    L = ladder_fits(k, ev, mid_id)
    pr('C. ladder anchors at k (mid 3-97c, two-sided, spread <= 5c): %d  strikes %s' % (L['n'], L.get('Ks')))
    fairs = {}
    fairs['booked (S_perp, bot vol)'] = fn
    fairs['S_perp, hourly vol (floor .75 prior)'] = None if vh_floor is None else strike_prob(m, lambda KK: prob_above(S, KK, T_y, vh_floor))
    if 'full' in L and L['full']:
        cF, sF, _ = L['full']; resid = (2 * L['full'][2] / L['n']) ** .5
        pr('   full-ladder fit (free centre, sigma; includes the rung): centre %.3f  sigma %.4f  rms resid %.2fc ; perp S %.3f -> basis (centre - S) %+.3f (%.2f%% of S)' % (cF, sF, 100 * resid, S, cF - S, 100 * (cF - S) / S))
        fairs['S_perp, ladder sigma (full fit)'] = strike_prob(m, lambda KK: prob_above(S, KK, T_y, sF))
        fairs['ladder centre & sigma, full fit (in-sample)'] = float(pabove(cF, K, L['t'], sF))
    if L.get('ntm'):
        cN, sN, _ = L['ntm']
        pr('   near-the-money fit (4 anchors closest to 50c, rung excluded; strikes %s): centre %.3f sigma %.4f ; basis %+.3f' % ([L['Ks'][i] for i in L['ntm_idx']], cN, sN, cN - S))
        fairs['S_perp, ntm ladder sigma (rung excluded)'] = strike_prob(m, lambda KK: prob_above(S, KK, T_y, sN))
        sS = fit_sigma_only([L['Ks'][i] for i in L['ntm_idx']], [L['md'][i] for i in L['ntm_idx']], L['t'], S)
        pr('   sigma-only fit with the centre FIXED at perp S on the same 4 rungs: sigma %.4f  (rms resid %.2fc)' % (
            sS, 100 * math.sqrt(np.mean((pabove(S, [L['Ks'][i] for i in L['ntm_idx']], L['t'], sS) - np.array([L['md'][i] for i in L['ntm_idx']])) ** 2))))
        fairs['S_perp, ntm sigma centre-fixed (rung excluded)'] = strike_prob(m, lambda KK: prob_above(S, KK, T_y, sS))
    # single-rung implied vol at centre = perp S
    near = sorted(L.get('an', []), key=lambda a: abs(mid_of(MK[k][a]) - 0.5))[:2]
    for a in near:
        Ka, ma = MK[k][a]['strike']['floor'], mid_of(MK[k][a])
        g = np.exp(np.linspace(math.log(0.01), math.log(8.0), 2000)); pv = pabove(S, Ka, L['t'], g)
        sg = [x for x, y in zip(g, pv) if abs(y - ma) < 0.004]
        pr('   single-rung implied vol at centre = perp S: K %s mid %.3f -> %s' % (Ka, ma, ('%.3f..%.3f' % (min(sg), max(sg))) if sg else 'NONE (no sigma in 1%-800% gives that mid with centre = perp S)'))
    if m['strike']['type'] == 'greater' and L.get('loo') and mid_id in L['loo']:
        lo = L['loo'][mid_id]
        pr('   LOO (rung excluded, free centre & sigma): centre %.3f sigma %.4f -> YES fair %.4f ; rung position: %s ; rung mid %.3f' % (lo['c'], lo['s'], lo['F'], lo['pos'], lo['mid']))
        fairs['LOO ladder fair (rung excluded)'] = lo['F']
        errs = defaultdict(list)
        for tid, d in L['loo'].items(): errs[d['pos']].append(abs(d['F'] - d['mid']))
        allerr = [abs(d['F'] - d['mid']) for d in L['loo'].values()]
        pr('   held-out |F_loo - mid| at this tick over the %d anchors: MAE %.2fc ; by position %s' % (len(allerr), 100 * np.mean(allerr), {p: '%.2fc (n=%d)' % (100 * np.mean(e), len(e)) for p, e in errs.items()}))
        b, ds = basis_older(k, ev, perp)
        pr('   older-step basis (ladder centre - perp S) at k-1..k-4 [need >=6 anchors each]: %s -> median %s' % (['%+.3f' % x for x in ds], 'None' if b is None else '%+.3f' % b))
        if b is not None:
            fairs['perp + older-step basis, LOO sigma'] = float(pabove(S + b, K, L['t'], lo['s']))
    else:
        pr('   LOO: NOT possible (anchors %d < 4, or rung not an anchor); the 3-anchor free fit is exactly-determined and has no held-out test' % L['n'])
    pr('   rung mid %.3f  bid %.2f ask %.2f' % (mid_of(m), m['yb'], m['ya']))
    # ---- ladder-wide move k-1 -> k (is the 'excess' rung-specific, or did the whole ladder move?)
    Lp = ladder_fits(k - 1, ev, mid_id)
    if Lp.get('full') and Lp['n'] >= 3:
        cP, sP, _ = Lp['full']; Sp = S_of(k - 1, perp)
        pr('   ladder at k-1 (%s): %d anchors%s, centre %.3f sigma %.4f (basis %+.3f) ; at k centre %s sigma %s ; perp dS %+.3f ; centre change %s' % (
            hm(ST[k - 1])[6:], Lp['n'], ' (few: read with care)' if Lp['n'] < 5 else '', cP, sP, cP - Sp, '%.3f' % L['full'][0] if L.get('full') else 'n/a', '%.4f' % L['full'][1] if L.get('full') else 'n/a', S - Sp,
            '%+.3f' % (L['full'][0] - cP) if L.get('full') else 'n/a'))
    else:
        pr('   ladder at k-1: fewer than 3 anchors (%d), no centre/sigma comparison' % Lp.get('n', 0))
    ks = sorted(set(MK[k][a_]['strike']['floor'] for a_ in L.get('an', [])) | {K})
    near_k = sorted(ks, key=lambda x: abs(x - K))[:7]
    chg = []
    for x in sorted(near_k):
        tid_ = [t_ for t_, mm in MK[k].items() if mm['event'] == ev and (mm.get('strike') or {}).get('floor') == x]
        if not tid_ or tid_[0] not in MK[k - 1] or not twosided(MK[k - 1][tid_[0]]) or not twosided(MK[k][tid_[0]]): continue
        chg.append((x, mid_of(MK[k - 1][tid_[0]]), mid_of(MK[k][tid_[0]])))
    pr('   mid change k-1 -> k on the 7 strikes nearest the rung: ' + '  '.join('%g: %.3f->%.3f (%+.1fc)' % (x, a_, b_, 100 * (b_ - a_)) for x, a_, b_ in chg))
    if fetch_note is not None and L.get('full'):
        cF, sF, _ = L['full']; dm = float(pabove(cF + fetch_note[1], K, L['t'], sF) - pabove(cF, K, L['t'], sF)); dm = dm if side == 'Y' else -dm
        pr('   stale-perp effect: if the ladder quotes were struck at the tick midpoint, the perp had drifted %+.3f by then; under the full-fit ladder that moves the held-side rung by %s (the bot used the stamp-time perp)' % (fetch_note[1], c1(dm)))
    Ln = ladder_fits(len(SN) - 1, ev, mid_id)
    if Ln.get('full'):
        pr('   ladder at the LATEST snapshot %s (after the fact): %d anchors%s, centre %.3f sigma %.4f ; perp S %.3f -> centre - S %+.3f ; T left %.2f h' % (
            hm(ST[-1])[6:], Ln['n'], ' (few: read with care)' if Ln['n'] < 5 else '', Ln['full'][0], Ln['full'][1], S_of(len(SN) - 1, perp), Ln['full'][0] - S_of(len(SN) - 1, perp), Ln['t'] * YEAR_S / 3600))
    # persistence of the ladder-vs-perp offset
    es = event_series(ev, perp, 5)
    pre = [r for r in es if r[0] <= k]; post = [r for r in es if r[0] > k]
    pr('   ladder centre minus perp S, open-perp steps with >= 5 anchors: up to and incl. the fill %s ; sigma median %s' % (stats([r[2] for r in pre]), '%.3f' % np.median([r[3] for r in pre]) if pre else 'n/a'))
    pr('      the five steps up to the fill: %s' % [(hm(ST[r[0]])[6:11], r[1], round(r[2], 3), round(r[3], 3)) for r in pre[-5:]])
    pr('      AFTER THE FACT (k+1..latest): %s ; sigma median %s ; last: %s' % (stats([r[2] for r in post]), '%.3f' % np.median([r[3] for r in post]) if post else 'n/a', [(hm(ST[r[0]])[6:11], r[1], round(r[2], 3), round(r[3], 3)) for r in post[-3:]]))

    # ---- E. edges
    px = f['px']; fee_ct = f['fee'] / f['qty']
    def sidefair(F): return None if F is None else (F if side == 'Y' else 1.0 - F)
    pr('E. EDGE TABLE (held side %s; edge = side fair - px, ledger convention; net = minus the ledger taker fee %.4f/ct)' % (side, fee_ct))
    pr('   %-52s %9s %9s %9s' % ('fair source (YES prob)', 'YES fair', 'side fair', 'edge (net)'))
    rows = []
    for name, F in fairs.items():
        if F is None: continue
        sf = sidefair(F); rows.append((name, F, sf, sf - px, sf - px - fee_ct))
        pr('   %-52s %9.4f %9.4f %9s (%s)' % (name, F, sf, c1(sf - px), c1(sf - px - fee_ct)))
    mid_side = mid_of(m) if side == 'Y' else 1 - mid_of(m)
    pr('   %-52s %9.4f %9.4f %9s' % ('market mid of the side held', mid_of(m), mid_side, c1(mid_side - px)))
    pr('   ledger: fair %.4f edge %.4f (side fair - px = %.4f)' % (f['fair'], f['edge'], (fair_yes_led if side == 'Y' else 1 - fair_yes_led) - px))
    if fairs.get('S_perp, ladder sigma (full fit)') is not None and fairs.get('ladder centre & sigma, full fit (in-sample)') is not None:
        e0 = sidefair(fn) - px; e1 = sidefair(fairs['S_perp, ladder sigma (full fit)']) - px; e2 = sidefair(fairs['ladder centre & sigma, full fit (in-sample)']) - px
        pr('   DECOMPOSITION of the booked edge %s: vol (bot sigma %.3f -> ladder sigma %.3f, centre kept at perp S) %s ; centre (perp S %.3f -> ladder centre %.3f) %s ; what is left against the ladder fit %s' % (
            c1(e0), vol, L['full'][1], c1(e1 - e0), S, L['full'][0], c1(e2 - e1), c1(e2)))
    if L.get('loo') and mid_id in L['loo']:
        dev = sidefair(L['loo'][mid_id]['F']) - (mid_of(m) if side == 'Y' else 1 - mid_of(m))
        mae_all = float(np.mean([abs(d_['F'] - d_['mid']) for d_ in L['loo'].values()]))
        pr('   rung-specific cheapness vs the rest of the ladder (LOO fair - mid, side held) %s ; held-out MAE at this tick %.2fc ; booked edge / held-out MAE = %.1fx (LESSONS: > ~2x is a bug)' % (c1(dev), 100 * mae_all, (f['edge'] / mae_all)))
    RESULT[tok] = dict(rows=rows, k=k, side=side, px=px, S=S, vol=vol, vh=vh_floor, L=L, m=m, perp=perp, f=f)

    # ---- F. markouts (after the fact; not available to the bot)
    pr('F. MARKOUTS of the side held (px %.2f); mid/bid of the token; perp S; part of the mid move explained by the perp move under the full-fit ladder (centre shifted by dS)' % px)
    pr('   %-12s %6s %8s %9s %9s %8s %9s %12s' % ('snapshot', 'k+', 'S', 'tok mid', 'tok bid', 'bid-size', 'mid-px', 'bid-px'))
    last = len(SN) - 1
    for j in sorted(set([1, 2, 3, 4, 8, 16, last - k])):
        kj = k + j
        if kj > last: continue
        mj = MK[kj].get(mid_id)
        if mj is None: pr('   %s  k+%d: market not in snapshot' % (hm(ST[kj]), j)); continue
        tmid = mid_of(mj) if (mj.get('yb') is not None and mj.get('ya') is not None) else None
        tmid = None if tmid is None else (tmid if side == 'Y' else 1 - tmid)
        tbid = mj.get('yb') if side == 'Y' else mj.get('nb'); tbs = mj.get('ybs') if side == 'Y' else mj.get('nbs')
        Sj = S_of(kj, perp)
        expl = ''
        if 'full' in L and L['full'] and tmid is not None and tbid is not None and j <= 4:
            cF, sF, _ = L['full']; dS = Sj - S
            dP = float(pabove(cF + dS, K, tyears(kj, mj), sF) - pabove(cF, K, L['t'], sF)); dP = dP if side == 'Y' else -dP
            expl = '  (perp dS %+.3f -> explained %s of the token mid move %s ; rest %s)' % (dS, c1(dP), c1(tmid - mid_side), c1((tmid - mid_side) - dP))
        pr('   %-12s %6s %8.3f %9s %9s %8s %9s %12s%s' % (hm(ST[kj])[3:], '+%d' % j, Sj, 'None' if tmid is None else '%.3f' % tmid, 'None' if tbid is None else '%.2f' % tbid,
                                                   tbs, 'None' if tmid is None else c1(tmid - px), 'None' if tbid is None else c1(tbid - px), expl))


pr('\n' + '=' * 110)
pr('Perp tape after the LAST entry fill (no later snapshot exists for it) [read from data/meta/perp_tape.json]:')
fl = entries[-1]; perpL = SERIES[MK[step_of(fl['ts'])][fl['inst'].rsplit(':', 1)[0]]['series']]; csL = perp_q(len(SN) - 1, perpL)['cs']
pr('   %s rows after %s: %s' % (perpL, hm(fl['ts']), [(hm(r[0])[6:], round(r[4] / csL, 3)) for r in TAPE[perpL] if r[0] > fl['ts']]))
# ------------------------------------------------------------------ exit of the gold round trip, settle state, marks, shares
pr('\n' + '=' * 110)
pr('POSITIONS, SETTLE STATE AND SHARE OF LIFE P&L')
nk = len(SN) - 1
pr('latest snapshot: %s ; clock at run: %s UTC' % (hm(ST[nk]), datetime.datetime.now(datetime.timezone.utc).strftime('%m-%d %H:%M:%S')))
for f in fills:
    if f['side'] == 'sell': pr('exit fill [read]:', hm(f['ts']), f['inst'], f['qty'], '@', f['px'], 'fee', f['fee'], f['tag'])
ledger_real = acct['real']; pr('account file [read]: cash %.2f real %.2f fees %.2f n_fills %d n_closed %d n_settled %d' % (acct['cash'], acct['real'], acct['fees'], acct['n_fills'], acct['n_closed'], acct['n_settled']))
eq_rows = [l.strip().split(',') for l in open(R + 'data/equity/2026-12-21.csv') if ',P8-02,' in l]
eq_last = eq_rows[-1]; pr('equity ledger last P8-02 row [read]: ts %s (%s) equity %s base %s fills %s' % (eq_last[0], hm(float(eq_last[0])), eq_last[2], eq_last[3], eq_last[4]))
life = float(eq_last[2]) - float(eq_last[3])
pr('life P&L from the equity ledger row: %+.2f' % life)
tot_unreal = 0.0; parts = {}
for tk_, p in acct['pos'].items():
    mid_id, side = tk_.rsplit(':', 1); mj = MK[nk].get(mid_id)
    bid = (mj.get('yb') if side == 'Y' else mj.get('nb')) if mj else None
    bs = (mj.get('ybs') if side == 'Y' else mj.get('nbs')) if mj else None
    ask = (mj.get('ya') if side == 'Y' else mj.get('na')) if mj else None
    settled = mid_id in SETTLED or mid_id[2:] in SETTLED
    mk_snap = bid
    un_snap = p['q'] * (mk_snap - p['avg']) if mk_snap is not None else None
    un_acct = p['q'] * (p['mk'] - p['avg'])
    pr('open %s: q %g avg %.2f fee %.2f ; close field %s ; in data/meta/settled.json: %s' % (tk_, p['q'], p['avg'], p['fee'], hm(p['close']), settled))
    pr('   mark: latest snapshot bid %s (bid size %s, ask %s) -> unrealised vs entry %s ; account-file mk %.2f (last fast tick) -> %s' % (
        bid, bs, ask, 'None' if un_snap is None else '%+.2f' % un_snap, p['mk'], '%+.2f' % un_acct))
    ev_book = STEPS[nk]['books'].get(mid_id[2:])
    if ev_book:
        lv = ev_book['yes'] if side == 'Y' else ev_book['no']
        rem, got = p['q'], 0.0; walk = []
        for px_, sz in lv:
            tkq = min(rem, sz); got += tkq * px_; rem -= tkq; walk.append((px_, sz))
            if rem <= 1e-9: break
        avg_ = got / (p['q'] - rem) if p['q'] - rem > 0 else None
        fee_ = kalshi_fee(avg_, p['q'] - rem) if avg_ else 0.0
        pr('   depth book (steps[%d].books) side bids %s ; selling %g at those bids -> %s (unfilled %g) ; taker fee on the filled part %.2f -> net vs entry %s' % (
            nk, lv[:6], p['q'], ('avg %.4f = %+.2f vs entry' % (avg_, got - (p['q'] - rem) * p['avg'])) if avg_ else 'n/a', rem, fee_, ('%+.2f' % (got - (p['q'] - rem) * p['avg'] - fee_)) if avg_ else 'n/a'))
    parts[tk_] = un_snap
    if un_snap is not None: tot_unreal += un_snap
pr('')
real = acct['real']
pr('decomposition at the latest snapshot marks (bid): realised (fees, gold round trip) %+.2f + unrealised %+.2f = %+.2f ; equity-ledger life P&L %+.2f ; difference %+.2f' % (real, tot_unreal, real + tot_unreal, life, life - (real + tot_unreal)))
pr('share of life P&L (%+.2f):' % life)
for tk_, u in parts.items(): pr('   %-34s unrealised %+8.2f  = %6.1f%% of life P&L' % (tk_, u, 100 * u / life))
pr('   %-34s realised   %+8.2f  = %6.1f%% (fees %.2f on entries, gold round trip net of fees %+.2f)' % ('closed / fees', real, 100 * real / life, acct['fees'],
   sum((f['px'] * (1 if f['side'] == 'sell' else -1) * f['qty']) for f in fills if 'GOLDD' in f['inst']) - sum(f['fee'] for f in fills if 'GOLDD' in f['inst'])))
pr('   unsettled marks in total: %+.2f = %.1f%% of life P&L' % (tot_unreal, 100 * tot_unreal / life))
# what the Brent mark would be without the 1-lot top-of-book bid, using the depth book
pr('done')
