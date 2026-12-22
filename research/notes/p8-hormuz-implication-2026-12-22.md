# P8: Hormuz weekly-total vs single-day-peak implication bundles — 2026-12-22 (research, read-only)

Script `p8-hormuz-implication-2026-12-22.py`, output `.out.txt` (deterministic, reads only `data/snaps`, no network). Paper only; nothing under data/, engine/, fund/, config/, scripts/, tests/ touched. Bundles and bar were fixed in the script docstring before the first number was printed.

## Question
KXHORMUZWEEKLY (seven-day total T) and KXHORMUZPEAK (highest single-day count P) cover the same dates (rules text: "summing daily counts from Dec 14 to Dec 20" / "highest single-day count from Dec 14 to Dec 20", IMF PortWatch, same close 15:00Z and expected expiry 21:00Z). With non-negative integer counts P <= T <= 7P, so two riskless two-leg bundles exist: A (same K: buy WEEKLY>K YES, buy PEAK>K NO; gross = PEAK bid - WEEKLY ask) and B (T>K implies P>J, J = ceil((K+1)/7)-1: buy PEAK>J YES, buy WEEKLY>K NO; gross = WEEKLY bid - PEAK ask). Earlier identity scans covered same-number pairs and exclusive sets, not implication bounds across different quantities.

## Result: null, no bundle is even gross-positive
- 118 frames (12-19 23:36Z to 12-22 11:36Z), 2 paired weeks (26DEC20, 26DEC27), 236 event-frame pairs.
- A: 189 rung pairs with both quotes, 0 gross-positive, best gross -0.13 (12-20 12:49Z, WEEKLY-26DEC20-T5 ask 0.99 vs PEAK-26DEC20-T5 bid 0.86). B: 2,191 pairs with both quotes, 0 gross-positive, best gross -0.01 (12-20 00:06Z, WEEKLY-26DEC20-T14 bid 0.98 vs PEAK-26DEC20-T2 ask 0.99). Two taker fees would make even a gross of 0 negative.
- 0 crossed or locked books. Pass bar (>= 10 lots, >= 3 clusters, >= 2 events) NOT MET.
- Verified: an independent subagent reimplementation from the spec (never shown my code) gave identical counts (189 / 2,191 / 0 / 0, same best misses). A second subagent re-read the rules text through the public `get_market` on four rungs.

## Caveats
- Rules text states the quantity, source, dates and close; it does NOT state UTC, Mon-Sun, inclusive endpoints, one PortWatch series, a revision clause, or what happens if a day is missing. T >= P is an inference from the wording ("summing daily counts" / "highest single-day count"). If PortWatch revised a day between the two determinations the bundle would not be riskless; with the null it does not matter.
- Frames are 30 minutes apart with books fetched over about 91-121 s: the test cannot see a sub-minute violation, only a standing one. The Dec 27 week is open and quiet; the Dec 20 week decides today (14:00-15:00Z window, OVERREACT-822), where a decided-side stale quote (not an implication) is the open test.
- Only two weeks and 2.5 days exist. A is testable only for K <= 14 (PEAK grid 2-14), where WEEKLY rungs are deep in the money.

## Verdict and next
No bot, no seat. Re-run unchanged (same command) when a third weekly pair exists (12-29) or after the 12-22 decision; open only if a frame shows gross > 0. Not tested: KXHORMUZMAX (which day) vs PEAK (no clean bound), KXHORMUZAVG (7-day moving average of a different window).
