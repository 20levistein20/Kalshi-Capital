# Committee memo: p1_altdata_tail_no (LONGSHOT-001 mechanism, "Alt-data ladder tail NO")

Gate: SHIP, hash cf9267149088e860 (matches), clock slow. Smoke 0/0/0 fills, replay 0 fills; warning "never traded in three synthetic worlds". Live (fund snapshot 23:08Z, run through the bot): one bid, KXSTREAMARRAY-26DEC08-T80 NO 26 @ 0.94, fair 0.045.

## Bull
- **New, unrelated subjects, maker-free.** 68 Carbon Arc ladders (one app, chain or index each), all `quadratic` on GET /series. That fits P1's "many unrelated subjects" mandate. BDW's Financials slope is 0.032***.
- **Careful code.**
  - Exact series list (:35-44).
  - A rules check that must name Carbon Arc (:136-138); live KXHULUAPP-26DEC08-T77 rules do.
  - A ladder-coherence filter (:149-151).
  - An exact worst case with resting bids counted (:82-95).
  - `fair` is P(YES) (:152).
  - Flow fades (:118-127).
- **The arithmetic is honest.** Edge = 0.25y − 0.5c, so only rungs with YES ≥ 3.6c pass. That is 1.5c a contract at 8c.
- **Settles in time.** KXHULUAPP-26DEC08 closes Dec 8 04:59Z and expects expiration Dec 15 06:30Z, inside 14 days.

What would have to be true: 4-12c rungs settle YES at no more than 75% of their price. How fast: one release a month. The thesis wants 300 fills over 40 releases, which at 26 lots and a few qualifying rungs a month takes years. Nothing shows in 21 days.

## Bear
1. **The window contradicts the file's own premise.** Lines :20-23 say late flow is informed: "the month is over before the value is recorded, and data vendors see it." Yet :132-135, with max_days 16 (:76), admit a release only once exp is 16 days away or less.
   - Live: KXHULUAPP-26DEC08 measures November, so quoting opens Nov 29 06:30Z and runs to Dec 7. That is almost entirely after November has ended, and the same holds every month.
   - The snapshot shows it: 30 of 32 alt-data rungs sit at 1-3c or 96-99c. A 4-12c rung now is the informed estimate next to the realised value, not a hype tail.
   - Page & Clemen (LONGSHOT-001 review): the bias shrinks near expiry.
2. **No small fix.** Quoting while the month runs means settling 15-45 days later, which breaks the 14-day horizon.
3. **Reach.** None of the 68 series is in config/fund.json series_by_pod. Rungs arrive only through close-time windows (vol24 ≥ 25, top-900 cut): 32 rungs over 20 series, so :149-151 checks fragments.
4. **Overlap.** P8's p8_sweep_maker bids NO on the same rungs, in the same queue (live: KXESPNAPP-26DEC08-T81, KXNFLXAPP-26DEC08-T80, KXPEACOCKAPP-26DEC08-T106).
5. **Payoff.** The cap is 0.5% × equity (:170), which is $25 at Rookie. That earns about $0.40 a fill against $24 per hit.

Committee view: DO NOT SEAT — the quoting window (:132-135 with max_days at :76) only ever opens after the measured month has ended, the period the file itself (:20-23) calls informed, and there is no fix inside the 14-day horizon.
