#!/usr/bin/env python3
"""SPREADMR-251 measurement: KXHORMUZMAX-26DEC27 (which day of Dec 21-27 has the most Hormuz transit calls),
Christmas-week weekend-leg mass (Dec 25+26+27) against (i) the exchangeability identity, (ii) three finalised weeks,
(iii) the market's own path in the ledger, and (iv) the fee arithmetic of selling the weekend basket.

Run:  python3 -I -W ignore research/notes/spreadmr-20261225-e2-hormuz-max-weekend.py
Reads only: research/notes/spreadmr-20261225-e2-live-KXHORMUZMAX-26DEC27.json (hand-saved public connector
get_event_odds, fetched 2026-12-25T00:41:38Z) and data/snaps/*/*.json.gz (read-only). No network, no account tools.
Declared before any number printed: break-even and payoff table (section B), pass/fail rule (section E).
"""
import json, gzip, glob, math, random, os, sys, collections

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIVE = os.path.join(ROOT, 'research/notes/spreadmr-20261225-e2-live-KXHORMUZMAX-26DEC27.json')


def fee(c, p):
    """Kalshi taker fee in dollars: ceil(0.07*C*P*(1-P)) rounded UP to the cent."""
    return math.ceil(round(0.07 * c * p * (1 - p) * 100, 9)) / 100.0


# ---------------------------------------------------------------- A. live book
d = json.load(open(LIVE))
print('A. LIVE BOOK  event', d['event']['event_ticker'], 'mutually_exclusive', d['event']['mutually_exclusive'],
      'source', d['event']['settlement_sources'][0]['name'], 'strike_date', d['event']['strike_date'])
live = {}
for m in d['markets']:
    day = m['ticker'].split('-')[-1]
    live[day] = dict(yb=float(m['yes_bid_dollars']), ybs=float(m['yes_bid_size_fp']),
                     ya=float(m['yes_ask_dollars']), yas=float(m['yes_ask_size_fp']),
                     vol24=float(m['volume_24h_fp']), oi=float(m['open_interest_fp']), at=m['fetched_at'])
days = ['DEC21', 'DEC22', 'DEC23', 'DEC24', 'DEC25', 'DEC26', 'DEC27']
print('day    yes_bid x size      yes_ask x size     mid    vol24     oi')
for k in days:
    v = live[k]
    print('%s  %.3f x %9.2f   %.3f x %9.2f   %.3f  %8.2f %8.2f' % (k, v['yb'], v['ybs'], v['ya'], v['yas'],
                                                                 (v['yb'] + v['ya']) / 2, v['vol24'], v['oi']))
wk = ['DEC25', 'DEC26', 'DEC27']
wd = ['DEC21', 'DEC22', 'DEC23', 'DEC24']
sum_bid_all = sum(live[k]['yb'] for k in days)
sum_ask_all = sum(live[k]['ya'] for k in days)
w_bid = sum(live[k]['yb'] for k in wk)
w_ask = sum(live[k]['ya'] for k in wk)
w_mid = sum((live[k]['yb'] + live[k]['ya']) / 2 for k in wk)
print('sum YES bids all 7 = %.3f ; sum YES asks all 7 = %.3f ; weekend (25,26,27) bids %.3f asks %.3f mid %.3f'
      % (sum_bid_all, sum_ask_all, w_bid, w_ask, w_mid))
print('exchangeable weekend share 3/7 = %.4f ; weekday share 4/7 = %.4f' % (3 / 7, 4 / 7))
wd_mid = sum((live[k]['yb'] + live[k]['ya']) / 2 for k in wd)
print('weekday (21-24) mid sum = %.3f ; weekend mid sum = %.3f' % (wd_mid, w_mid))

# ---------------------------------------------------------------- B. weekend NO-basket payoff
print('\nB. SELL-THE-WEEKEND BASKET = buy NO on the weekend legs at the NO ask (= 1 - YES bid).')
print('   Resolution rule (rules_secondary): tied days each pay 1/N, so a YES leg pays y_d in [0,1], sum_d y_d = 1.')
print('   Basket of legs L pays |L| - Y where Y = sum_{d in L} y_d in [0,1]  (min payout |L|-1, max |L|).')


def basket(legs, c_max=None):
    depth = min(live[k]['ybs'] for k in legs)           # NO ask size = YES bid size
    c = int(depth if c_max is None else min(depth, c_max))
    cost_leg = {k: 1 - live[k]['yb'] for k in legs}
    cost = sum(cost_leg.values())
    fees = sum(fee(c, cost_leg[k]) for k in legs) / c    # per basket unit
    brk = len(legs) - cost - fees                        # break-even Y: payout |L|-Y = cost+fees  -> Y* = |L|-cost-fees
    return c, cost, fees, brk


CAP = int(500 / 0.5839)   # locked sizing FUND.md s5: worst-case loss <= 0.5% of a $100,000 desk = $500 per market; 0.5839 = 2-leg max loss/basket (asserted from s5, arithmetic mine)
for legs, name in ((wk, '3-leg 25+26+27'), (['DEC25', 'DEC27'], '2-leg 25+27 (skips the 16-lot DEC26 bid)')):
    for cmax in ((None,) if len(legs) == 3 else (100, CAP)):
        c, cost, fees, brk = basket(legs, cmax)
        print('   %s  C=%4d  cost/basket %.4f  fee/basket %.4f  break-even Y* = %.4f   max loss/basket %.4f  max gain/basket %.4f'
              % (name, c, cost, fees, brk, cost + fees - (len(legs) - 1), (len(legs)) - cost - fees))
c3, cost3, fee3, brk3 = basket(wk, 16)
c2, cost2, fee2, brk2 = basket(['DEC25', 'DEC27'], CAP)
print('   net P&L per basket unit vs realised Y (3-leg, C=16): ' +
      ', '.join('Y=%.3f -> %+.4f' % (y, 3 - y - cost3 - fee3) for y in (0, 1 / 7, 3 / 7, 0.5, 2 / 3, 1.0)))
print('   exchangeable E[Y]=3/7=%.4f -> edge %.4f per 3-leg basket ; market-implied (bid sum) E[Y]=%.3f' % (3 / 7, brk3 - 3 / 7, w_bid))
print('   dollars at risk, 3-leg C=16: max loss $%.2f, max gain $%.2f ; 2-leg C=%d: max loss $%.2f, max gain $%.2f'
      % (16 * (cost3 + fee3 - 2), 16 * (3 - cost3 - fee3), c2, c2 * (cost2 + fee2 - 1), c2 * (2 - cost2 - fee2)))

# ---------------------------------------------------------------- C. exchangeability identity (simulation)
print('\nC. EXCHANGEABILITY CHECK (seeded simulation, 200,000 weeks): for ANY exchangeable count vector each day pays E[y_d]=1/7, ties included.')
random.seed(251)
tot = [0.0] * 7
N = 200000
ties = 0
for _ in range(N):
    lam = random.choice([2.0, 3.0, 4.0])
    cnt = []
    for _d in range(7):
        # Poisson draw via inversion (stdlib only)
        L = math.exp(-lam); k = 0; p = 1.0
        while True:
            p *= random.random()
            if p <= L:
                break
            k += 1
        cnt.append(k)
    mx = max(cnt)
    w = [i for i in range(7) if cnt[i] == mx]
    if len(w) > 1:
        ties += 1
    for i in w:
        tot[i] += 1.0 / len(w)
print('   mean payout per day:', ' '.join('%.4f' % (t / N) for t in tot), ' (1/7 = %.4f)' % (1 / 7), ' share of weeks with a tied max: %.3f' % (ties / N))

# ---------------------------------------------------------------- D. finalised weeks (hand transcribed)
print('\nD. FINALISED WEEKS: day of the peak (result of each KXHORMUZMAX leg, public get_market, fetched 2026-12-25T00:42-00:43Z; hand-transcribed)')
weeks = [('Nov30-Dec6 (26DEC06)', 'Mon Nov 30', False, 'NOV30 yes; DEC01..DEC06 no'),
         ('Dec7-Dec13 (26DEC13)', 'Wed Dec 9', False, 'DEC09 yes; DEC07,08,10,11,12,13 no'),
         ('Dec14-Dec20 (26DEC20)', 'Thu Dec 17', False, 'DEC17 yes; DEC14,15,16,18,19,20 no')]
for w in weeks:
    print('   %-24s peak day %-11s weekend(Fri-Sun)=%s  [%s]' % (w[0], w[1], w[2], w[3]))
n = len(weeks); k = sum(1 for w in weeks if w[2])
print('   weekend peaks %d of %d. P(0 of 3 | p) : p=3/7 -> %.4f ; p=market weekend bid mass %.3f -> %.4f ; p=market mid mass %.3f -> %.4f'
      % (k, n, (1 - 3 / 7) ** 3, w_bid, (1 - w_bid) ** 3, w_mid, (1 - w_mid) ** 3))
print('   Beta(1,1) posterior mean of the weekend-peak frequency = %.3f (n=3: weak). NOTE: this is the base rate with NO elapsed-day information;'
      % ((k + 1) / (n + 2)))
print('   the live quote is conditioned on counts of Dec 21-24 that AIS watchers can see, so the two are not comparable (section E).')

# ---------------------------------------------------------------- E. the market's own path in the ledger
print('\nE. LEDGER PATH of the recorded MAX legs (data/snaps; the recorder drops vol24=0 legs, so early frames hold 1-3 of 7)')
frames = []
for f in sorted(glob.glob(os.path.join(ROOT, 'data/snaps/*/*.json.gz'))):
    dd = json.load(gzip.open(f))
    row = {}
    for m in dd['markets']:
        if m.get('event') == 'K:KXHORMUZMAX-26DEC27':
            row[m['id'].split('-')[-1]] = (m.get('yb'), m.get('ya'))
    frames.append((dd['ts'], row))
import datetime
print('   frames with the event: %d ; first %s ; last %s' % (sum(1 for _, r in frames if r),
      datetime.datetime.utcfromtimestamp(next(t for t, r in frames if r)).strftime('%m-%d %H:%MZ'),
      datetime.datetime.utcfromtimestamp(frames[-1][0]).strftime('%m-%d %H:%MZ')))
print('   frame            ' + '  '.join('%-11s' % k for k in days) + ' | wkend mid(recorded) wkdy mid(recorded)')
shown = 0
for i, (t, r) in enumerate(frames):
    if not r or i % 18 != 0:
        continue
    cells = []
    for k in days:
        if k in r and r[k][0] is not None and r[k][1] is not None:
            cells.append('%.3f/%.3f' % (r[k][0], r[k][1]))
        else:
            cells.append('-          ')
    wm = [(r[k][0] + r[k][1]) / 2 for k in wk if k in r and None not in r[k]]
    dm = [(r[k][0] + r[k][1]) / 2 for k in wd if k in r and None not in r[k]]
    print('   %s  %s | %s (%d) %s (%d)' % (datetime.datetime.utcfromtimestamp(t).strftime('%m-%d %H:%MZ'), '  '.join(cells),
          '%.3f' % sum(wm) if wm else '  -  ', len(wm), '%.3f' % sum(dm) if dm else '  -  ', len(dm)))
last = frames[-1][1]
print('   last ledger frame all-7 present: %s' % all(k in last for k in days))

# ---------------------------------------------------------------- F. verdict arithmetic
print('\nF. WHAT IS AND IS NOT ESTABLISHED')
print('   - Break-even Y* for the 3-leg basket (C=16) = %.4f; exchangeable E[Y] = 0.4286; market bid mass = %.3f.' % (brk3, w_bid))
print('   - Ledger frame 12-21 21:47Z: DEC24 and DEC25 both quoted 0.150/0.160 (1/7 = 0.143), i.e. the book started near EXCHANGEABLE; by 12-24 23:24Z the four')
print('     recorded weekday legs have mid sum 0.315 (exchangeable 0.571) and the weekend legs 0.650 bid sum. That move is consistent with the market updating on counts of')
print('     elapsed days (not visible to this ledger), so it cannot be called a calendar bias; the sign of any edge is NOT identified from the information set we hold.')
print('   - Pre-declared rule: SELL basket scores a WIN if realised Y < Y*; the idea is KILLED as a holiday-bias claim if realised Y >= 0.5')
print('     (a weekend day wins alone, or ties 1:1 with a weekday). One week = one draw; n=1 can never PROVE an edge, only kill this reading.')
