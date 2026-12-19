# Committee memo: p2_mention_lp_inside (NEWLIST-001 + MAKER-003, "Mention LP-inside maker")

Gate: SHIP, hash ecefe8af6d45b532 (matches), clock fast. Smoke, replay and churn: 0 fills; warning "never traded". The 23:08Z book produced 0 quotes.

## Bull
- **The template it trades against is real.** Live KXEARNINGSMENTIONAVGO-26DEC09 shows 100-300-lot levels 5-9c wide with zero 24h volume: VMware 0.92/0.97, VCF 0.78/0.87, Tomahawk 6 0.82/0.91, SerDes (2+ times) 0.45/0.52. In the snapshot, most strikes in 25 mention events are 6-9c wide with vol24 under 4.
- **Maker-free.** It checks the fee every tick (:82).
- **Evidence for the lean.** Bartlett & O'Hara: single-name takers buy YES 60% of the time, while 31% settle YES (MAKER-003).
- **Sound quoting.**
  - Quotes sit 1-2c inside the template and never below f + ask_off.
  - Held inventory is offered back first (:147-161).
  - Quotes are pulled before the call (:90), with fades and pulls on prints (:111-127).
  - `fair` is P(YES) (:174), and NO room is sized on 1 − f (:151).
- **Tiny.** 10 lots (:73), about $5 of risk per strike.

What would have to be true: takers on these dead strikes are uninformed, and markout at settlement is at least +1c over 60 fills. How fast: calls settle within about a day. With a few calls a week in scope, 60 fills takes more than 30 days.

## Bear
1. **The engine cannot see its markets.**
   - Strikes with vol24 under 4 (:84) are dropped by the universe filter (min_vol24 25) unless their series is priority-scanned.
   - Priority comes from series_prefixes_by_pod, capped at max_prefix_series 180 (config/fund.json:213) and filled in pod_priority order (:170).
   - P4's KXHIGH/KXLOW (108 series, :209-210) and P6's prefixes (67 series) take 175. That leaves P2 five: KXEARNINGSMENTIONAAL, AAOI, AAP, AAPL and ABBV.
   - None of the five has a call inside lead_days 6 (:72) before late January (AAL: 27JAN28). So the bot quotes nothing, and the idle rule retires it about 5 days after seating.
2. **First in line to be picked off.** Inside the template every taker hits us first. Near the call, a taker on a dead strike has read the last transcript. The edge is the assumed 1-2c lean (:140).
3. **Horizon.** exp is 14 days after the call (AVGO: call Dec 9, exp Dec 23), and max_settle_days 20 (:72) allows entries 6 days ahead. Settlement usually comes sooner, but the backstop is past 14 days.
4. **Its own kill test.** "Fewer than 20 fills in 30 days" will probably trip by design: strikes with vol24 under 4 rarely print.
5. **Overlap.** P1's p1_mention_no and P2's p2_mention_noskew trade the same events, on different strikes chosen by vol24.

Committee view: DO NOT SEAT — as the scan stands, only five alphabetically-first mention series are scanned (config/fund.json:170-213) and none has a call inside :72's window; once Engineering frees the prefix budget (e.g. replaces the P4 prefixes at :209-210 with the 14 exact city series), SEAT AT REDUCED ALLOCATION ($2,500).
