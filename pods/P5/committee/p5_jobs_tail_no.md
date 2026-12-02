Previous view: DO NOT SEAT — a parameter-for-parameter copy of P1's LONGSHOT-003 bot (p1_macro_tail_no); seat at $10,000 only if P1 declines its bot.

# Committee memo: p5_jobs_tail_no (LONGSHOT-003 lower-tail leg, "Jobs & GDP lower-tail seller")

Gate: SHIP, hash 1e957b2aae6cfe63 (matches), clock fast. Smoke, replay and churn: 0 fills; warning "never traded", and no episode is a jobs market. On the 23:08Z book it posts 3 bids: KXPAYROLLS-26NOV-T-25000 YES 26 @ 0.96 (fair 0.968), KXPAYROLLS-26NOV-T0 YES 27 @ 0.91, and KXJOBREVISIONS-26DEC04-T-100000 YES 29 @ 0.86. All three close Dec 4 13:29Z.

## Bull
- **The re-cut answers the last memo.** It now sells the LOWER tail, the opposite side of P1's upper-tail bot.
  - On "above K" strikes it buys YES at the YES bid; on "below K" strikes it buys NO (:68-76).
  - `fair` is always P(YES) (:138).
- **The fund holds a strangle, not a doubled bet.** P1 holds NO on high KXPAYROLLS strikes and P5 holds YES on low ones. The gate enumerates one series' number line (fund/subjects.py:128-141), so at most one tail can lose on R:JOBS-26NOV.
- **Partly hedged inside the bot.** Its low-U3 tail is a strong-economy outcome; its weak-payrolls tail is a weak one.
- **The old bug is fixed.** Resting buys now count in every cap (:105-107).
- **Low fees.** The filter caps the maker fee at 0.25c (:151); at 0.96 × 26 the fee is $0.02.
- **The best-evidenced mechanism.** BDW's Economics slope is 0.034*** (LONGSHOT-003, VERIFIED), and these ladders close before the print.

What would have to be true: 4-15c lower tails settle YES at no more than 80% of their price. How fast: the Dec 4 release brings 3-6 fills; 150 fills over 10 releases takes months.

## Bear
1. **The idle gap.**
   - After Dec 4, the next payrolls ladder (KXPAYROLLS-26DEC, closes Jan 8) enters the 14-day window (:56) only on Dec 25. KXGDP next closes Jan 28.
   - Weekly KXJOBLESSCLAIMS (live: KXJOBLESSCLAIMS-26DEC03, closes Thursdays 13:29Z) would keep it alive. But it is not in P5's series_by_pod (config/fund.json:123-137) and was absent from the snapshot.
   - So the idle rule retires it around Dec 9.
2. **Knife-edge sizing.** cap_m = 0.5% × equity (:112) is $25 at Rookie, which buys 26 contracts at 0.96 against min_qty 25 (:61). Below about $4,800 of equity the 96c strikes stop. At a $5,000 allocation it never trades.
3. **Payoff.** About $0.19 per fill against $25 when the tail hits.
4. **The edge is a parameter.** The planning value `over` 0.20 (:52, :137) passes every in-band strike.
5. **Overlap with P8.** p8_sweep_maker bids on the same ladder (live: KXPAYROLLS-26NOV-T-100000 YES @ 0.94, T30000 YES @ 0.78).
6. **Mandate.** P5's mandate is nowcasts and implied rates. This is LONGSHOT-003 (`mandate: P1`), so the upper/lower split is a coordination agreement the two PMs should record.

Committee view: SEAT ($10,000) — now complementary to P1's upper-tail bot rather than a copy; not below $10,000 (min_qty at :61), and ask Engineering to add KXJOBLESSCLAIMS to P5's series list (config/fund.json:123-137) or expect idle retirement after Dec 4.
