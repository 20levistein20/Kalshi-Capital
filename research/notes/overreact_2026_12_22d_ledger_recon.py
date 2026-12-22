"""P8 ledger reconstruction (read-only on data/). Run: python3 -I research/notes/overreact_2026_12_22d_ledger_recon.py
Re-adds every fill of P8-01..P8-04 to the cent with Decimal, classifies each position as exit-realised /
settled / unsettled, compares with data/accounts, and prices the counterfactual 'held to settlement'.
Extra outcomes (not in settled.json) were read from the public connector get_market on 2026-12-22T10:25Z:
  KXGOLDD-26DEC2117-T3638 / T3648 / T3678 -> result 'no' (finalized)."""
import json, glob, math, datetime as dt
from decimal import Decimal as D, ROUND_HALF_UP
ROOT = '/home/claude/kalshi-capital/'
bots = ['P8-01', 'P8-02', 'P8-03', 'P8-04']
fills = []
for f in sorted(glob.glob(ROOT + 'data/fills/*.jsonl')):
    for l in open(f):
        r = json.loads(l)
        if r['bot'] in bots: fills.append(r)
settled = json.load(open(ROOT + 'data/meta/settled.json'))
CONNECTOR = {'K:KXGOLDD-26DEC2117-T3638': 0.0, 'K:KXGOLDD-26DEC2117-T3648': 0.0, 'K:KXGOLDD-26DEC2117-T3678': 0.0}
def outcome(tok):
    if tok in settled: return settled[tok][0], 'settled.json'
    if tok in CONNECTOR: return CONNECTOR[tok], 'connector get_market 2026-12-22T10:25Z'
    return None, 'unknown'
def c(x): return D(str(x)).quantize(D('0.01'), ROUND_HALF_UP)
def fee_taker(q, p): return D(math.ceil(0.07 * q * p * (1 - p) * 100 - 1e-9)) / 100
acct = {b: json.load(open(ROOT + 'data/accounts/%s.json' % b)) for b in bots}
tot = {}
for b in bots:
    print('=' * 100); print(b, 'status', acct[b]['status'], 'paused', acct[b]['paused'], 'alloc', acct[b]['alloc'])
    pos = {}      # inst -> [qty, cost incl entry fees]
    real = D(0); fees = D(0); rows = []
    for r in [x for x in fills if x['bot'] == b]:
        inst = r['inst']; tok, side = inst.rsplit(':', 1)
        q = D(str(r['qty'])); p = D(str(r['px'])); fee = D(str(r['fee']))
        t = dt.datetime.fromtimestamp(r['ts'], dt.UTC).strftime('%m-%d %H:%M:%S')
        if r['side'] == 'buy':
            p_ = pos.setdefault(inst, [D(0), D(0), D(0)])
            p_[0] += q; p_[1] += q * p; p_[2] += fee; fees += fee
            # taker fee check on this fill's own lot
            chk = '' if r['maker'] else ' fee_chk=%s' % fee_taker(float(q), float(p))
            print(t, 'BUY ', inst, q, '@', p, 'fee', fee, 'maker' if r['maker'] else 'taker', chk, '| fair', r.get('fair'), 'edge', r.get('edge'))
        elif r['side'] == 'sell':
            p_ = pos[inst]; avg = p_[1] / p_[0]
            gross = q * (p - avg); fees += fee
            entry_fee = p_[2] * q / p_[0]
            pnl = gross - fee - entry_fee
            real += pnl
            print(t, 'SELL', inst, q, '@', p, 'fee', fee, 'tag', r['tag'], '| avg cost', avg.quantize(D('0.0001')), 'net pnl', c(pnl), '(exit-realised)')
            p_[0] -= q; p_[1] -= q * avg; p_[2] -= entry_fee
            rows.append((inst, 'exit-realised', q, c(pnl)))
        else:   # settle
            p_ = pos[inst]; avg = p_[1] / p_[0]
            pnl = q * (p - avg) - p_[2] * q / p_[0]
            real += pnl
            print(t, 'SETL', inst, q, '@', p, 'ledger pnl', r.get('pnl'), '| recomputed', c(pnl), '(settled)')
            assert abs(float(c(pnl)) - r['pnl']) < 0.011, (c(pnl), r['pnl'])
            p_[0] -= q; p_[1] -= q * avg; p_[2] -= p_[2] * q / (p_[0] + q)
            rows.append((inst, 'settled', q, c(pnl)))
    print('RECOMPUTED realised', c(real), 'fees', c(fees), '| account real', acct[b]['real'], 'fees', acct[b]['fees'],
          'n_fills', acct[b]['n_fills'], 'n_closed', acct[b]['n_closed'], 'n_wins', acct[b]['n_wins'], 'n_settled', acct[b]['n_settled'])
    assert abs(float(c(real)) - acct[b]['real']) < 0.011, 'RECON MISMATCH %s' % b
    assert abs(float(c(fees)) - acct[b]['fees']) < 0.011, 'FEE MISMATCH %s' % b
    open_left = {k: v[0] for k, v in pos.items() if v[0] > D('0.0001')}
    print('open inventory after all fills:', open_left or 'none')
    tot[b] = dict(real=c(real), rows=rows)

# ---- counterfactual: every entry held to its settlement (entry fees paid, no exit fee) ----
print('=' * 100); print('COUNTERFACTUAL: same entries held to settlement')
cf = {}
for b in bots:
    pos = {}
    for r in [x for x in fills if x['bot'] == b and x['side'] == 'buy']:
        p_ = pos.setdefault(r['inst'], [D(0), D(0), D(0)])
        p_[0] += D(str(r['qty'])); p_[1] += D(str(r['qty'])) * D(str(r['px'])); p_[2] += D(str(r['fee']))
    s = D(0); lots = D(0)
    for inst, (q, cost, fee) in pos.items():
        tok, side = inst.rsplit(':', 1)
        res, src = outcome(tok)
        if res is None: print(b, inst, 'NO OUTCOME'); continue
        win = (res == 1.0) == (side == 'Y')
        pnl = (q if win else D(0)) - cost - fee
        s += pnl; lots += q
        print(b, inst, 'qty', q, 'avg', (cost / q).quantize(D('0.0001')), 'fee', fee, 'outcome YES=%s' % res, '->', 'WIN' if win else 'LOSS', 'pnl', c(pnl), '[%s]' % src)
    cf[b] = (c(s), lots)
    print(b, 'held-to-settle net', c(s), 'on', lots, 'lots')
print()
for b in bots:
    r = tot[b]['real']; s, l = cf[b]
    print('%s ledger realised %8s | held-to-settle %8s | lots %s' % (b, r, s, l))
print('desk ledger realised', sum(tot[b]['real'] for b in bots), '| held-to-settle', sum(cf[b][0] for b in bots))
# bandit-family view: fades only (P8-02 + P8-03) vs makers (P8-01 + P8-04)
fade = tot['P8-02']['real'] + tot['P8-03']['real']; fl = cf['P8-02'][1] + cf['P8-03'][1]
print('FADE (P8-02+P8-03): ledger', fade, 'per lot %.4f' % (fade / fl), '| held-to-settle', cf['P8-02'][0] + cf['P8-03'][0], 'per lot %.4f' % ((cf['P8-02'][0] + cf['P8-03'][0]) / fl), 'lots', fl)
mk = tot['P8-01']['real']; ml = cf['P8-01'][1]
print('MAKER (P8-01+P8-04): ledger', mk, 'per lot %.4f' % (mk / ml), '| held-to-settle', cf['P8-01'][0], 'per lot %.4f' % (cf['P8-01'][0] / ml), 'lots', ml)
