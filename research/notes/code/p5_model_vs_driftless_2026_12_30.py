"""P5 quant 2026-12-30: P5-02's own model() against the driftless gambler's-ruin fair (desk trader request 2, 12-30 09:50Z). Read-only on data/.
Run from the repo root:  python3 -I research/notes/code/p5_model_vs_driftless_2026_12_30.py > research/notes/p5-model-vs-driftless-2026-12-30.out.txt
Pre-registered in research/notes/p5-stale-episodes-2026-12-30.md (section PRE-REGISTERED, part 2), written before the first run.

The bot is the file strategies/p5_path/p5_touch_race.py (hash printed; it is the roster hash) called through its own `model()`, with the params the live bot
runs (defaults + roster params + pods/P5/overrides.json through engine.runner.apply_overrides, as scripts/backtest.py seated_params does).
Inputs rebuilt as on_tick built them: now = the frame ts (equal to the fill ts), S = that frame's own perp ref / cs, vol0 = realized_vol of the 30-min `ref`
bars (n = 336, und) cut at now.  Driftless F = ln(U/S)/ln(U/L) (P that the lower barrier is hit first, no deadline).
"""
import sys, json, math, time, hashlib, importlib
sys.path.insert(0, '.')
from pathlib import Path
from engine import panel, perptape
from engine.runner import apply_overrides
from engine.sdk import realized_vol, YEAR_S
from engine.model import Obj
from engine.fees import fee_per_contract

CUT = 1798656400.0
BOT = 'P5-02'
iso = lambda t: time.strftime('%m-%d %H:%MZ', time.gmtime(t))
cfg = json.load(open('config/fund.json'))
roster = json.load(open('fund/roster.json'))['bots']
seat = [b for b in roster if b['id'] == BOT][0]
ov = (json.load(open('pods/%s/overrides.json' % seat['pod'])) or {}).get(BOT) or {}
mod = importlib.import_module(seat['module'])
cls = [v for v in vars(mod).values() if isinstance(v, type) and v.__module__ == mod.__name__ and hasattr(v, 'MAP')][0]
params = apply_overrides(cls, seat.get('params'), ov)
bot = cls(params)
p = bot.p
fh = hashlib.sha256(Path('strategies/p5_path/p5_touch_race.py').read_bytes()).hexdigest()[:16]
print('bot %s module %s hash %s (roster hash %s: %s)' % (BOT, seat['module'], fh, seat.get('hash'), 'EQUAL' if fh == seat.get('hash') else 'DIFFERENT'))
print('params: roster %s + overrides %s -> min_edge %s vol_mult %s vol_w %s vol_unc %s vol_floor %s band_buf %s take_gap %s stop_gap %s n_bars %s min_bars %s' % (
    seat.get('params'), ov.get('params'), p.min_edge, p.vol_mult, p.vol_w, p.vol_unc, p.vol_floor, p.band_buf, p.take_gap, p.stop_gap, p.n_bars, p.min_bars))

frames = [f for f in panel.frames(Path('data')) if f['ts'] <= CUT]
byts = {f['ts']: i for i, f in enumerate(frames)}
bars = json.load(open('data/meta/perp_bars.json'))
BAR_S = float((cfg.get('perps') or {}).get('bar_minutes', 30)) * 60.0


class Ctx:
    def __init__(self, now):
        self.now = now


def vol0_at(pk, now, cs):
    """What on_tick passes to model(): realized_vol of the last n_bars `ref` bars (else `mid`) up to now, divided by cs."""
    ph = perptape.PerpHistory({}, bars, None, now=now, bar_s=BAR_S)
    s = [(t, v / cs) for t, v in ph.series(pk, 'ref', 'bars', n=p.n_bars)] or [(t, v / cs) for t, v in ph.series(pk, 'mid', 'bars', n=p.n_bars)]
    return (realized_vol(s) if len(s) >= p.min_bars else None), len(s)


def F_of(S, L, U):
    return math.log(U / S) / math.log(U / L)


def anatomy(fr, m, prevfr):
    """model() and the driftless fair for market dict m in frame fr."""
    pk, shape, prior = bot.MAP[m['series']]
    q = fr['perps'].get('P:' + pk)
    cs = q.get('cs') or 1.0
    S = (q.get('ref') or ((q.get('bid') or 0) + (q.get('ask') or 0)) / 2 or 0.0) / cs
    vol0, nb = vol0_at(pk, fr['ts'], cs)
    out = {'S': S, 'vol0': vol0, 'nbars': nb, 'ref_age': (fr['ts'] - q['ref_ts']) if q.get('ref_ts') else None, 'open': q.get('open')}
    mk = Obj(m)
    ab = bot.parse_race(m['id'])
    out['parse'] = ab
    if ab is None or vol0 is None:
        return out
    A, Bb = ab
    L, U = min(A, Bb), max(A, Bb)
    out['L'], out['U'] = L, U
    r = bot.model(Ctx(fr['ts']), mk, S, vol0)
    out['r'] = r
    T = (m['close'] - fr['ts']) / YEAR_S
    w = p.vol_w if T > 0.25 else 0.5 * p.vol_w
    vol = max(((1 - w) * vol0 + w * prior) * p.vol_mult, p.vol_floor)
    out.update(T_days=T * 365.0, w=w, vol_eff=vol, prior=prior)
    if L < S < U:
        out['F'] = F_of(S, L, U)
        out['exit_prob'] = bot.race(S, A, Bb, T, vol) + bot.race(S, Bb, A, T, vol)
    if prevfr is not None:
        qp = prevfr['perps'].get('P:' + pk)
        if qp and qp.get('ref'):
            Sp = qp['ref'] / (qp.get('cs') or 1.0)
            out['S_prev'] = Sp
            if L < Sp < U:
                out['F_prev'] = F_of(Sp, L, U)
    return out


# ---- the fills -------------------------------------------------------------------------------------------------
fills = []
for fp in sorted(Path('data/fills').glob('*.jsonl')):
    for line in open(fp):
        if line.strip():
            d = json.loads(line)
            if d.get('bot') == BOT and d['ts'] <= CUT:
                fills.append(d)
fills.sort(key=lambda d: d['ts'])
print('\nP5-02 fills in data/fills: %d (%d buys, %d sells)' % (len(fills), sum(1 for f in fills if f['side'] == 'buy'), sum(1 for f in fills if f['side'] == 'sell')))
for f in fills:
    print(' %s %-4s %3d %-48s @ %.2f fee %.2f%s' % (iso(f['ts']), f['side'], f['qty'], f['inst'], f['px'], f['fee'], ('  recorded fair %s edge %s' % (f.get('fair'), f.get('edge'))) if f['side'] == 'buy' else '  (' + f.get('tag', '') + ')'))

print('\nMODEL FAIR vs DRIFTLESS FAIR AT EACH BUY (YES-probabilities; lo/hi = the vol band vol*(1 -/+ vol_unc); the bot enters YES on lo, NO on 1-hi, exits on the mid)')
rows = []
for f in [x for x in fills if x['side'] == 'buy']:
    i = byts.get(f['ts'])
    if i is None:
        print(' %s: no frame with this exact ts; skipped' % iso(f['ts']))
        continue
    fr = frames[i]
    mid, side = f['inst'].rsplit(':', 1)
    m = next(x for x in fr['markets'] if x['id'] == mid)
    a = anatomy(fr, m, frames[i - 1] if i else None)
    r = a['r']
    lo, hi = r
    mm = 0.5 * (lo + hi)
    Fs, Fp = a['F'], a.get('F_prev')
    sgn = 1.0 if side == 'Y' else -1.0
    fair_side = lambda x: x if side == 'Y' else 1.0 - x
    fee_ct = f['fee'] / f['qty']
    px = f['px']
    print('\n %s  %s %s  %d @ %.2f (fee %.4f/ct)  quote at the frame %s/%s, YES' % (iso(f['ts']), mid[2:].replace('-YES', ''), side, f['qty'], px, fee_ct, m.get('yb'), m.get('ya')))
    print('   perp ref %.4f (this frame; age vs frame ts %s s), previous frame ref %s; bars used %d; open %s; T = %.2f days to close' % (
        a['S'], ('%.0f' % a['ref_age']) if a['ref_age'] is not None else 'n/a (no ref_ts then)', ('%.4f' % a['S_prev']) if 'S_prev' in a else 'n/a', a['nbars'], a['open'], a['T_days']))
    print('   vol0 %.4f -> shrink w %.2f to prior %.2f, x vol_mult %.2f, floor %.2f -> vol_eff %.4f; band %.4f .. %.4f; P(leave the band before the close) %.6f' % (
        a['vol0'], a['w'], a['prior'], p.vol_mult, p.vol_floor, a['vol_eff'], a['vol_eff'] * (1 - p.vol_unc), a['vol_eff'] * (1 + p.vol_unc), a['exit_prob']))
    print('   model lo %.4f mid %.4f hi %.4f | recorded fair %.4f (%s) | driftless F(same ref) %.4f, F(previous frame ref) %s' % (
        lo, mm, hi, f['fair'], 'REPRODUCED' if abs(mm - f['fair']) < 1e-4 else 'NOT REPRODUCED, diff %+.4f' % (mm - f['fair']), Fs, ('%.4f' % Fp) if Fp is not None else 'n/a'))
    print('   mid - F(same ref) %+.4f ; lo - F %+.4f ; hi - F %+.4f   [YES-probability points; negative = the model sits below the driftless fair]' % (mm - Fs, lo - Fs, hi - Fs))
    booked = f['edge']
    d_same = fair_side(Fs) - px
    d_prev = (fair_side(Fp) - px) if Fp is not None else None
    print('   edge per contract on side %s: booked (fill record) %+.4f | tag %s | driftless gross at same ref %+.4f, net of fee %+.4f | driftless gross at previous-frame ref %s, net %s' % (
        side, booked, f.get('tag', '').split('edge')[-1].strip(), d_same, d_same - fee_ct, ('%+.4f' % d_prev) if d_prev is not None else 'n/a',
        ('%+.4f' % (d_prev - fee_ct)) if d_prev is not None else 'n/a'))
    rows.append((f, mm - Fs, lo - Fs, booked, d_same, d_prev, fee_ct))

print('\nSUMMARY OF THE BUYS (cents per contract; the bot sits at the lower end of its band for a YES entry)')
print(' %-12s %-34s %-4s | %7s %7s | %7s %9s %11s' % ('fill', 'rung', 'side', 'mid-F', 'lo-F', 'booked', 'drift@same', 'drift@prev'))
for f, dm, dl, bk, ds, dp, fee_ct in rows:
    print(' %-12s %-34s %-4s | %+6.2fc %+6.2fc | %+6.2fc %+8.2fc %s' % (iso(f['ts']), f['inst'].split(':')[1][:34], f['inst'].rsplit(':', 1)[1], dm * 100, dl * 100, bk * 100, ds * 100,
          ('%+10.2fc' % (dp * 100)) if dp is not None else '       n/a'))

# ---- a frame: every race rung, model against driftless ---------------------------------------------------------
def standing_aside(a):
    """Why model() returned None for a rung it can parse (the on_tick `continue`: no entry, and NO exit test for a held position)."""
    L, U, S = a['L'], a['U'], a['S']
    if not (L * (1 + p.band_buf) < S < U * (1 - p.band_buf)):
        return 'S %.2f is inside band_buf %.0f%% of a barrier (L*(1+buf) = %.2f, U*(1-buf) = %.2f): model() returns None' % (S, 100 * p.band_buf, L * (1 + p.band_buf), U * (1 - p.band_buf))
    return 'model() returned None'


def table_at(fr, prevfr, title):
    print('\n%s %s (ts %.0f): every race rung, model against driftless (S = this frame\'s ref, what the bot reads; F_prev = previous frame\'s ref)' % (title, iso(fr['ts']), fr['ts']))
    print(' %-34s %7s %5s %5s | %7s %6s %6s %6s | %6s %6s | %s' % ('rung', 'S', 'yb', 'ya', 'T_days', 'lo', 'mid', 'hi', 'F', 'F_prev', 'mid-F   lo-F   P(exit by close)'))
    out = {}
    for m in sorted(fr['markets'], key=lambda x: x['id']):
        if m['series'] not in bot.MAP or bot.MAP[m['series']][1] != 'race' or not m['id'].endswith('-YES'):
            continue
        a = anatomy(fr, m, prevfr)
        out[m['id']] = (m, a)
        nm = m['id'][2:].replace('-YES', '')
        if a['parse'] is None:
            print(' %-34s parse_race(%r) is None: the bot cannot price this rung (a decimal barrier is written with D); yb %s ya %s' % (nm, m['id'][2:], m.get('yb'), m.get('ya')))
            continue
        if a.get('r') is None:
            print(' %-34s %7.2f %5s %5s | model() None: %s | driftless F %s, F_prev %s' % (nm, a['S'], m.get('yb'), m.get('ya'), standing_aside(a),
                  ('%.4f' % a['F']) if 'F' in a else 'n/a', ('%.4f' % a['F_prev']) if 'F_prev' in a else 'n/a'))
            continue
        lo, hi = a['r']
        mm = 0.5 * (lo + hi)
        print(' %-34s %7.2f %5s %5s | %7.2f %6.4f %6.4f %6.4f | %6.4f %6s | %+.4f %+.4f %.6f' % (nm, a['S'], m.get('yb'), m.get('ya'), a['T_days'], lo, mm, hi, a['F'],
              ('%.4f' % a['F_prev']) if 'F_prev' in a else 'n/a', mm - a['F'], lo - a['F'], a['exit_prob']))
    return out


import calendar
t_tr = calendar.timegm((2026, 12, 30, 9, 50, 0))
j = max(i for i, f in enumerate(frames) if f['ts'] <= t_tr)
table_at(frames[j], frames[j - 1], "THE TRADER'S 09:50Z (last frame at or before it):")
table_at(frames[j + 1], frames[j], 'NEXT FRAME AFTER 09:50Z:')
latest = table_at(frames[-1], frames[-2], 'LATEST FRAME')
fr = frames[-1]
prevfr = frames[-2]

print('\nENTRY TEST at the latest frame (taker cost = ask + fee per contract, engine.fees.fee_per_contract; min_edge %.3f): edge on the bot\'s fair (YES: lo, NO: 1-hi) and on the driftless F' % p.min_edge)
for mid_, (m, a) in sorted(latest.items()):
    if a.get('r') is None or 'F' not in a or not (m.get('yb') and m.get('ya') and m.get('na')):
        continue
    lo, hi = a['r']
    cy = m['ya'] + fee_per_contract(cfg, m, m['ya'])
    cn = m['na'] + fee_per_contract(cfg, m, m['na'])
    print(' %-34s YES: bot %+.4f driftless %+.4f | NO: bot %+.4f driftless %+.4f | ask %.2f / NO ask %.2f | enters: %s' % (
        mid_[2:].replace('-YES', ''), lo - cy, a['F'] - cy, (1 - hi) - cn, (1 - a['F']) - cn, m['ya'], m['na'],
        'YES' if (0.03 <= m['ya'] <= 0.97 and lo - cy >= p.min_edge) else ('NO' if (0.03 <= m['na'] <= 0.97 and m['yb'] <= p.yes_cap and (1 - hi) - cn >= p.min_edge) else 'no')))

pos = {}
for f in fills:
    q, c = pos.get(f['inst'], (0, 0.0))
    if f['side'] == 'buy':
        pos[f['inst']] = (q + f['qty'], c + f['qty'] * f['px'])
    else:
        avg = c / q if q else 0.0
        pos[f['inst']] = (q - f['qty'], c - f['qty'] * avg)
print('\nEXIT TEST on the open positions at the latest frame (bot rule: sell if fair < bid - take_gap %.2f or fair < avg - stop_gap %.2f; fair = side probability from the mid of the band)' % (p.take_gap, p.stop_gap))
for inst, (q, c) in sorted(pos.items()):
    if q <= 0:
        continue
    mid, side = inst.rsplit(':', 1)
    m, a = latest[mid]
    avg = c / q
    bid = m['yb'] if side == 'Y' else m['nb']
    if a.get('r') is None:
        print(' %-34s %s x%d avg %.3f bid %s | model() is None (%s): on_tick `continue`s, so the exit rule is NOT evaluated for this position; on the driftless F (%.4f) it would read side fair %.4f -> %s' % (
            mid[2:].replace('-YES', ''), side, q, avg, bid, standing_aside(a), a['F'], a['F'] if side == 'Y' else 1 - a['F'],
            'FIRES' if ((a['F'] if side == 'Y' else 1 - a['F']) < bid - p.take_gap or (a['F'] if side == 'Y' else 1 - a['F']) < avg - p.stop_gap) else 'does not fire'))
        continue
    mm = 0.5 * (a['r'][0] + a['r'][1])
    for lab, py in (('model mid', mm), ('driftless F', a['F'])):
        fair = py if side == 'Y' else 1 - py
        print(' %-34s %s x%d avg %.3f bid %s | %-11s side fair %.4f -> exit rule %s' % (mid[2:].replace('-YES', ''), side, q, avg, bid, lab, fair,
              'FIRES' if (fair < bid - p.take_gap or fair < avg - p.stop_gap) else 'does not fire'))

# ---- where the deadline term (the only place the vol band enters) would start to matter: the formula, not data --------
print('\nILLUSTRATION (the formula, not data): model mid - F against time to the close, at the S and vol_eff of the fills; the vol band changes nothing until the close is a few months away')
for lab, nm, S_, vol_eff_ in (('gold 3500V3850 at the 12-29 17:41Z fill', 'K:KXGOLDHIT-30DEC272359-3500V3850-YES', 3553.3, 0.1763),
                              ('silver 40V45 at the 12-29 15:37Z fill', 'K:KXSILVERHIT-30DEC272359-40V45-YES', 41.768, 0.3448)):
    A, Bb = bot.parse_race(nm)
    L, U = min(A, Bb), max(A, Bb)
    F_ = F_of(S_, L, U)
    print(' %s (S %.2f, vol_eff %.4f, F %.4f):' % (lab, S_, vol_eff_, F_))
    for days in (366, 240, 180, 120, 90, 60, 30, 14, 7, 2):
        T = days / 365.0
        v = [bot.race(S_, A, Bb, T, vol_eff_ * k) for k in (1 - p.vol_unc, 1.0, 1 + p.vol_unc)]
        print('   %3d days: lo %.4f mid %.4f hi %.4f | band mid - F %+.4f lo - F %+.4f' % (days, min(v), 0.5 * (min(v) + max(v)), max(v), 0.5 * (min(v) + max(v)) - F_, min(v) - F_))
