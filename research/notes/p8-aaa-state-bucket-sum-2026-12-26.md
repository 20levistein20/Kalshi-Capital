# AAA state daily-change books: is there a taker bucket-sum lock? (P8 quant, 2026-12-26, bell E)

**Question.** The 45 `KXAAAGASCD<state>` events list five exclusive buckets. If they are exhaustive, buying all five YES pays exactly 1.00 and buying all five NO pays exactly 4.00, so a sum of asks under 1 (or of NO asks under 4) after five taker fees is a lock, with no model. MAKER-813 looked at these books only as a maker; no earlier note tests the sum as a taker lock (strike monotonicity, twin books and path-vs-terminal were already null: CROSSTENOR-603, `p8-bucket-threshold-identity`).

**Method** (`p8-aaa-state-bucket-sum-2026-12-26.py`, stdlib plus `engine.panel`, one pass over every recorded frame 2026-12-19 to 12-26). Every frame of every `KXAAAGASCD*-<date>` event with all five buckets two-sided: 2,379 complete frames over 315 events. Fee per contract on a 100 lot, `ceil(0.07 q p (1-p))`, on each leg. Exhaustiveness checked against `panel.outcomes`.

**Result: null.**
- Exhaustive and exclusive on the ledger: 291 of 291 five-bucket settled events had exactly one YES (9 four-bucket events and 1 single also had one).
- Raw asks do dip under 1: the minimum sum of five YES asks is 0.97 (KXAAAGASCDNV 12-21), but the fees on five legs are about 4c on that frame (3.0c gross edge), so the best frame is **-0.96c per set** after fees. Positive frames: **0 of 2,379**.
- The NO side (buy five NOs, receive 4.00): best frame **-0.13c**, **0 of 2,379** positive. It is the closer one (median sum of bids 0.76, max 1.04 on KXAAAGASCDOK 12-21), but still negative after fees and the depth behind those quotes is unknown.
- The median sum of asks is 1.26 and of bids 0.76: the books are wide (10-19c spreads, MAKER-813), so the lock never opens at the touch.

**Limits.** One week of recorded frames (frames are 30-minute snapshots; a lock lasting under that would not show); size at the quote not used; maker-side versions are MAKER-813 (rejected). Tried: 2 sides x 1 pool, no parameter was tuned.

**Use.** Do not build this. It joins the monotonicity and twin-book locks as a measured null. A reopen condition: any frame with the NO-set net above 0 after fees, which the script prints as `positive`.
