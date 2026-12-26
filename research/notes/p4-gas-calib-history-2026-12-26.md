# PASSTHROUGH-412: AAA gasoline ladders on the history sample (P4, 2026-12-26)

Paper only; rerun byte-identical. **Sizes are unknown** (candles carry no depth): a lead, not a seat.

**Question.** After taker fee, is any (series, horizon, price cell, side) of KXAAAGASD/W mispriced? Is the ladder centre biased?

**Sample (smaller than briefed).** Candle files start 2026-10-12: D has 69 of 120 settled events with frames, W 9 of 17 (51 + 8 from Aug-Sep dropped). D ladders open about 16h before close, so D has no 24h frame; W n = 9 per horizon.

**Method (pre-declared in the docstring).** Unit = close day (rungs averaged into one number); frame nearest close-h within 30 min; 8 price cells x YES/NO; fill at the touch (includes half the spread); fee C = 30 assumed; one-sided sign-flip p by close day (and ISO week); tested only if >= 10 events: **m = 48** (of 160 declared), Bonferroni 0.00104; must be net > 0 in both date halves.

**Results (KXAAAGASD; no W cell reaches 10 events).**

| Cell | days | lost | net c/ct | p_day |
|---|---|---|---|---|
| 6h/3h/1h YES or NO, 95-99 (5 cells) | 30-44 | 0 | +1.80 to +1.96 | <0.0001 |
| 12h YES 90-95 | 19 | 0 | +7.18 | <0.0001 |
| 6h YES/NO, 1h NO, 90-95 (3 cells) | 10-14 | 0 | +6.77 to +7.00 | 0.0001-0.0010 |

9 of 48 cells pass the pre-declared screen (about 2.4 expected at p<0.05 by chance). All are 90-99c favourites that never lost. Wings (1-10c) lose in both halves. Mid cells (12h NO 25-50: +16.15c, 21 days, 10 lost, p 0.08) are not significant.

**Why the 9 are not an edge (post-hoc, labelled).** A win pays 2-7c, a loss about 95c, so a sign-flip test says little. Break-even loss rate is 1.8-2.0% (95-99) and about 7% (90-95); the 95% upper bound on the loss rate after 0 losses is 6.6-9.5% and 14.6-25.9%: **above break-even in all 9**. Pooling every 95-99c touch buy at 12..1h: 405 quotes, 4 lost (4 of 68 days, bound 13.0%); by price paid 95c -0.60c, 97c +2.77, 99c +0.42. These rungs are nearly decided.

**Ladder centre** (print - centre, cents, by close day): 12h -0.02 (n 65), 6h +0.05 (n 57, p_day 0.0325, p_week 0.0020, threshold 0.005), 3h +0.02 (n 42), 1h -0.02 (n 36); No day-level bias; the 6h weekly cluster is 0.05c, economically nil. W n 4-7, |bias| <= 0.10c.

**Stale quotes.** 18,143 of 33,642 rung-hours (53.9%) had no trade (raw files agree); at horizon frames 45-49% of D and 54-71% of W rung quotes are stale, mostly wings; the 9 cells are 0-3% stale.

**Verdict.** Measured null for a taker edge: nothing is proven net of fee and loss risk; wings lose; centres are unbiased to about 0.05c. Only the decided-favourite cells pass the screen, and their zero losses cannot exclude a loss rate above break-even.

**Reopen if** recorded frames show dozens of lots at 95-99c asks, a loss-free sample of about 150 close days, or the Aug-Sep candles arrive.
