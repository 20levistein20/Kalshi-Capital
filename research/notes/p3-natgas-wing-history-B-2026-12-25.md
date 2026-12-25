# P3 natgas: wing NO on KXNATGASD history (B, economics), 2026-12-25

**Sample.** Candles exist only for closes from 2026-10-21, so 32 of 64 history events cannot be priced. With 4 recorded days at most 35 days are usable (29 usable ladders at 6 h, 16 with a wing rung). n >= 60 is unreachable.

**History frames differ from recorded ones:** one closing quote per hour (yb/ya), sizes 0 (depth unknown), no perps.

**Headline (6 h, W1: yes-mid <= 10c, K >= fit centre + 1.5 sd; buy NO at 1 - yb, taker, fee ceil(0.07 x 100 x P(1-P)), hold):**
- n = 16 days, 158 rungs. Event-sum **-23.27c/day**, bootstrap 90% [-110.24, +23.51]; per contract (day-weighted) **-1.36c** [-9.37, +3.02].
- Halves +16.53 / -63.06c. Worst day -681.37 (26DEC0317, print 3.682, seven rungs at 0.94-0.99 lost); worst three days -668.32.
- Leave-one-out edge (fit P(NO) - ask - fee): **-0.72c** per contract [-1.05, -0.42].

**This contradicts the earlier hint at the headline lead.** At 24/12/3/1 h no wing lost; realised +2.49 (n 7), +2.06 (n 6), +2.11 (n 21), +1.77c (n 27) per contract, LOO -1.18, -1.03, -0.07 [-0.30, +0.15], -0.22c. Their t-statistics (15 to 18) mean nothing: a loss costs about 98c, a win 2c. Post hoc, 3 h: break-even is 16.6% of days with one rung hit; 0 of 21 seen, 95% upper bound 13.3%, so break-even is not excluded. The highest LOO edge over all 20 cells is +0.34c (n 3); none reaches 1c.

**1-tick floor.** 73 of 158 headline rungs (46%) had yb = 1c: NO ask 99c, at most 0.93c net of the 0.07c fee. They realised -5.92c (the loss day), LOO -0.55c; above-floor rungs +0.70 realised, -0.54 LOO. Break-even loss rate 2.07%, observed 4.43% (one day).

**Favourite side (F1, buy YES).** Realised +1.5 to +2.4c, LOO -1.68c at 6 h, -0.28c at 3 h and 1 h; one loss, a print equal to the strike.

**Cross-check.** 68 events, 5,902 rungs: 0 result/print disagreements, 0 missing prints or results, 17 ties (print = strike) all NO. For 8 events (7 in the set) the print lies outside the served strikes.

**Caveats.** Closing quotes only; ask depth unknown, no size claimed; qualification uses the mid (a 1c/17c quote qualified); selection by two-sided quotes; one regime; Pyth NATGAS vs HHGAS1M; LOO scores against a normal tail, so it is model-dependent. 20 cells, one pre-named, same days.

**Verdict.** Bar (n >= 60 days and post-fee edge above 1c surviving leave-one-out) **not met**: n 16 (35 at most), headline realised and LOO edges negative. No wing-seller edge is measured; the small positive carry is an unobserved short tail.
