"""P8 rule-out model. stdlib only: python3 -I research/notes/p8-ercot-ttf-rule-out-2026-12-24-model.py
Every INPUT below is copied from a page/file named in the note; every ASSUMPTION is labelled and swept, not asserted."""
import math, statistics as st
def fee_total(c, p): return math.ceil(round(0.07 * c * p * (1 - p) * 100, 6)) / 100   # $ for c lots
def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))

# ---------------- ERCOT (INPUTS) ----------------
# ercot.com/content/cdr/html/real_time_spp stored copy, retrieved 2026-12-23 13:09Z, page "Last updated Dec 23, 2026 07:02":
dec23_rt = [19.70,16.25,20.92,22.72,22.00,22.70,22.48,21.34,24.80,24.72,22.72,19.44,16.58,17.11,21.35,21.16,20.54,19.11,18.80,24.52,25.02,24.08,25.38,27.53,25.83,25.01,24.72,27.81]
print('Dec 23 RT HB_HOUSTON 0015-0700 (', len(dec23_rt), 'of 96 intervals): mean %.2f  min %.2f max %.2f sd %.2f' % (st.mean(dec23_rt), min(dec23_rt), max(dec23_rt), st.pstdev(dec23_rt)))
# callmepower.com/energy-markets/ercot-prices stored copy retrieved 2026-12-23 22:51Z (page dates internally inconsistent):
docs = {'Dec21 RT': 17.73, 'Dec21 DA': 18.95, 'Dec22 DA': 17.75, 'Dec23 DA': 15.81}
print('documented daily Houston Hub values:', docs)
print('=> the only full-day values found are Dec 21-23, all below 20; Dec 1-20 NOT found on any page opened.')
N = 31; target = 20.0   # Dec has 31 days, 96 15-min intervals each; equality resolves No; average is simple mean of intervals
print('\nNeeded: month sum of daily means must exceed %.0f (=%d days x %.0f). Remaining-days average R needed after d complete days with MTD mean M:' % (N*target, N, target))
print('  R = (%d - M*d)/(%d - d)' % (N*target, N))
print('  d=23 (Dec 1-23 done; Dec 24-31 = 8 days left)')
for M in (17, 18, 19, 20, 21, 22, 23, 24, 26):
    d = 23; R = (N*target - M*d) / (N - d)
    print('   MTD mean %5.1f -> remaining 8 days must average > %6.2f' % (M, R))
# Sensitivity (ASSUMPTION grid, not documented): remaining-8-day average ~ Normal(r0, sR). r0 anchored to the
# documented Dec 21-23 level ~17, sR is an unknown dispersion swept 3..8.
print('\nP(month avg > 20) under ASSUMED r0=17 (documented Dec21-23 level), remaining-days avg sd sR swept; rows MTD mean M (UNKNOWN):')
print('   M \\ sR   3      5      8')
for M in (18, 19, 20, 21, 22, 23, 24):
    d = 23; need = (N*target - M*d) / (N - d); out = []
    for sR in (3, 5, 8):
        out.append('%.3f' % (1 - ncdf((need - 17.0) / sR)))
    print('   %4.1f   %s   (need R>%.2f)' % (M, '  '.join(out), need))
# quotes (connector get_market/get_market_orderbook 2026-12-24 06:52Z)
print('\nERCOT T20 live: YES bid .96 x192, YES ask .99 x100 (NO ask .04 x192). maker fee 0 (fee [k,1.0,0]).')
for side, price, cap in (('BUY YES taker @.99', .99, 100), ('BUY NO taker @.04', .04, 192)):
    print('  %s  fee/contract at %d lots = $%.4f; fee/1 lot = $%.2f; breakeven true prob for side = %.4f (1-lot) / %.4f (full size)' % (side, cap, fee_total(cap, price)/cap, fee_total(1, price), price + fee_total(1, price), price + fee_total(cap, price)/cap))
print('  NO side needs P(avg<=20) > ~5.0c to clear fee; YES side needs P(avg>20) > .991 (full size) / 1.00 (1 lot) at the 99c ask: no edge unless certain')
print('  maker (post-only, fee 0) is the only fee-free route; its fill rate is not measured here')

# ---------------- TTF (INPUTS) ----------------
S = 72.37        # kalshi.com/markets/kxttfw/... page AI digest: "The Dec. 24 quote was $72.37 per unit at 03:00 UTC" (secondary, stored copy)
K = 74.0
S16 = 74.0       # oilprice.com article 2026-12-16 08:30 CST: front-month $74 (EUR 69.075)/MWh after -3.6%
import datetime as dt
now = dt.datetime(2026,12,24,6,52,tzinfo=dt.timezone.utc); T = dt.datetime(2026,12,24,18,59,59,tzinfo=dt.timezone.utc)
print('\nTTF: minutes from 06:52Z retrieval to 18:59:59Z read = %.0f ; from 03:00Z reference quote = %.0f' % ((T-now).total_seconds()/60, (T-dt.datetime(2026,12,24,3,0,tzinfo=dt.timezone.utc)).total_seconds()/60))
print('strike distance: ln(74/72.37) = %.4f (%.2f%%)' % (math.log(K/S), 100*(K/S-1)))
print('P(S_T>74) lognormal zero-drift, sigma over the horizon = ASSUMED sweep (documented single-day moves: -3.6% Dec 16 oilprice, -2.8% Dec 11 Kalshi digest):')
ask, bid = .15, .08   # yes ask / yes bid, connector 06:52Z, 100 lots each
for sig in (0.01, 0.015, 0.02, 0.025, 0.03, 0.04):
    p = 1 - ncdf((math.log(K/S)) / sig)
    f_yes = fee_total(1, ask); f_no = fee_total(1, 1-bid)
    e_yes = p - ask - f_yes; e_no = (1 - p) - (1 - bid) - f_no
    print('  sigma %.1f%%  P(YES)=%.3f   net edge/contract: buy YES @%.2f = %+.3f ; buy NO @%.2f = %+.3f (1-lot fee: %.2f / %.2f)' % (100*sig, p, ask, e_yes, 1-bid, e_no, f_yes, f_no))
# bid-side: sell YES = buy NO at 1-bid. Break-even P(YES):
print('  YES taker breakeven P > %.2f ; NO taker breakeven P(YES) < %.2f ; live mid ~ %.3f' % (ask + fee_total(1, ask), bid - fee_total(1, 1-bid), (ask+bid)/2))
print('  full-size (100 lots) fee/contract: YES@.15 %.4f ; NO@.92 %.4f' % (fee_total(100, .15)/100, fee_total(100, .92)/100))
