# P5 path-quote lead/lag, replication B (event study) - 2026-12-27

Paper only. Script `p5-pathquote-leadlag-2026-12-27-B.py` (deterministic, re-run byte-identical), output `...-B.out.txt`. Written independently of replication A (not read).

**Question (pre-registered).** After a large move in a perp's `ref`, do the quotes of PATH rungs of that underlying keep adjusting over the next 2 hours (does the book lag the perp)?

**Design (as fixed).** Trigger = recorded frame t, |ln(ref_t/ref_t-1)| >= 0.4%, frame gap 20-45 min, perp `open`==1, ref age <= 3 h, `ok` true for t-1..t+4. Rungs: two-sided, spread <= 0.08, mid in [0.05,0.95] at t, > 24 h to close, barrier not crossed by the perp's own hourly candles (plus frame refs after the last candle) since the rule-text window start, vol = trailing 14-day hourly-candle vol, calendar-time annualised, >= 100 candles. Expected move = d*x (d = dP/dlnS of the reflection touch probability, central difference); absorbed(k) = (mid_t+k - mid_t-1)/(d*x), rows with |d*x| >= 0.01, k = 0,1,2,4. Median and 10%-trimmed mean, event-cluster bootstrap (cluster = trigger frame x underlying, 4000 resamples, seed 20261227, 90% percentile interval). Lag = absorbed(k) - absorbed(0) per row. Interpretations I fixed before running: open and fresh are required at t-1 AND t (drops reopen jumps); t+k needs every frame gap in 20-45 min; halves split at the median trigger time; independent clusters = trigger hours > 3 h apart per underlying, greedy from the first.
Series dropped: KXGOLDHIT, KXSILVERHIT, KXWTIHIT (double-barrier "A before B", the single-barrier formula does not price them; KXWTIHIT also has no rule text). Window start was determinable for all 15 other series (12-09 22:20Z for the monthlies, 12-14 22:00Z for KXWHEN*); no series dropped for that reason.

**Data actually available.** 347 frames, all ok, 12-19 23:36Z to 12-27 08:41Z (gaps 29.7-46.6 min, one > 45). Perp candles to 12-24 19:00Z (WTI/Brent/copper/natgas, 632-1333 rows from 10-06 or 11-16) and to 12-27 01:00Z (gold, silver). Before 12-25 the recorder kept only ~11 two-sided path rows per frame (91 after the 12-26 reserve change); every trigger is from 12-20 23:30Z to 12-24 17:17Z (gold, silver stale/closed afterwards, energy closed over the holiday). Perp moves >= 0.4% passing all trigger filters: 114 (WTI 19, Brent 14, gold 1, silver 36, copper 3, natgas 41). Silver and natgas rungs were never usable (silver HIGHM never two-sided; natgas/gold/copper spreads > 0.08 or mids outside the band); Brent had 1 trigger with a rung but |d*x| < 0.01.

**Sample that survives: 10 rung rows, 10 clusters, 7 independent clusters, one underlying (WTI), 2 series (KXWHENWTIHIT 6, KXWTIHIGHM 4), all upper barriers, 4 up / 6 down moves, 5 + 5 by time.** (14 rows before the |d*x| screen; 254 rows lost to the spread cap, mid band, missing neighbours.) This is too small for any conclusion; the intervals below are mostly uninformative.

| absorbed(k), all 10 rows | median [90% CI] | trimmed mean [90% CI] |
|---|---|---|
| k=0 (t) | +0.26 [+0.02, +0.50] | +0.27 [+0.07, +0.60] |
| k=1 (+30 min) | +0.43 [+0.19, +0.58] | +0.42 [-0.06, +0.70] |
| k=2 (+60 min) | +0.29 [+0.00, +0.74] | +0.20 [-0.53, +0.75] |
| k=4 (+120 min) | +0.37 [-0.19, +1.04] | +0.34 [-0.41, +1.04] |

By underlying: WTI is the whole sample, so identical. By direction: up (n=4) median 0.15 / 0.39 / 0.21 / 0.37, down (n=6) 0.38 / 0.49 / 0.47 / 0.52, every k >= 1 interval contains 0. Halves: H1 (n=5) 0.25 / 0.37 / 0.03 / 0.54, intervals span -2.3 to +2.5; H2 (n=5) 0.39 / 0.53 / 0.39 / 0.19. Lag(2) median: all 0.00 [-0.41,+0.19]; H1 0.00 [-2.84,+1.27]; H2 0.00 [-0.41,+0.19] (medians are exactly 0 because most mids do not tick between frames). Dropping rows whose barrier the perp crosses by t+4: none to drop, identical.
**Economics** (sign(d*x)*(mid_t+2 - mid_t), cents, 10 rows): gross mean -0.80 c [-2.40,+0.60] vs round-trip cost 7.87 c (2 x (half spread + 0.07 p(1-p))); up -0.50, down -1.00, H1 -1.60, H2 +0.00. Net about -8.7 c. No cell clears the cost; none has a positive gross mean worth the name.
**tried:** 89 summary/bootstrap cells (absorbed overall + 1 underlying + 2 directions + 2 halves x 4 k x 2 stats, lag cells, uncrossed sensitivity, 7 economics cells, 1 counts-only feasibility line). Counts-only, not analysed: the same trigger frames carry 104 two-sided in-band rows at spread <= 0.15 versus 15 at <= 0.08, so the spread cap, not the triggers, is what starved the sample.

**Verdict.** On 10 rows (7 independent triggers, WTI only) the book absorbs about a quarter to two-fifths of the reflection-model move by the next frame and shows no significant further adjustment out to two hours (lag(2) median 0 in both halves), so there is no evidence the path book lags the perp and no edge claimed (lag does not exclude zero in either half; economics miss the cost by about 8 c); the sample is too small to say the book is efficient either.

**Caveats.**
- Frames are 30 minutes apart, so a lag shorter than a frame is invisible and "t" already contains up to 30 minutes of book reaction; the first-frame ratio 0.26 can mean slow absorption or an overstated model delta (the 12-27 calibration note found the reflection model too high near the money; d is at realised vol, the venue's ladders imply other vols).
- Mids tick in 0.5-1 c steps against spreads of 3-8 c, so many absorbed values are quantisation noise; medians of paired lags are exactly 0.
- Perps are not the venue's source: rungs settle on Pyth one-minute closes, the perp `ref` is a different index (natgas basis sd 338 bp per the 12-26 note; no natgas row survived anyway). Hourly candle highs understate one-minute touches, so "not decided" can be wrong at the margin.
- Weekend, holiday and closed-hour gaps: perp open 0 triggers excluded; all triggers sit in a 3.5-day window (12-20 to 12-24) in one down-trending, Christmas-week regime; gold/silver stale after 12-24 18:45Z, energy candles end 12-24 19:00Z.
- Rungs enter the study on the first of several correlated triggers per hour; the cluster bootstrap treats trigger frames as independent, which overstates precision (7 independent clusters).
- Not repeatable until more triggers have rungs with spreads <= 0.08: re-run after the recorder's extra rows (since 12-26 13:00Z) cover a week of open-market hours; nothing in this note supports sizing a bot.
