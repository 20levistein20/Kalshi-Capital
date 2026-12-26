**VERDICT: one-clock-hour pocket not told apart from luck.** Final tally of looks: **91** (the lead's 14 plus 77 distinct cells, windows, bands and pools of mine; it may double count a few of the lead's). Nothing here is a seat, an idea or a bot.

# P3 natgas: what is "buy YES on the 75-90c rungs, the candle 6 h before the close"? (2026-12-26)

Desk P3 quant helper. Pre-registered before any outcome statistic of this study was computed: `research/notes/p3-natgas-6h-yes-2026-12-26.prereg.txt` (four labelled addenda were added after runs; each says what I had seen when I wrote it). Script `research/notes/p3-natgas-6h-yes-2026-12-26.py`, output `research/notes/p3-natgas-6h-yes-2026-12-26.out.txt`. Run `python3 -I research/notes/p3-natgas-6h-yes-2026-12-26.py > ...out.txt` (about 50 s; byte-identical on re-run: two consecutive runs compared with `cmp` after the last edit of the script). Every number below is in the out file. `scripts/cell.py` is imported unchanged; the lead's 6 h command was also run through its command line (all 38 output lines, minus the "Generated" line, appear in the out file) and the `--h 5-7` and `--max-spread 3` commands' verdict lines match the out file. Data: Kalshi's hourly candle closes (sizes unknown), 2026-09-21 to 2026-12-17 closes; the ledger was not touched.

Cell **C0** = KXNATGASD, buy YES at the ask, YES mid 75-90c, the candle 6.0 h before the market's own close, spread at most 5c, net of the taker fee, nested rungs one bet, one event per close day (the out file checks "max 1 event per close day").

## 1. The short answer

1. **The cell reproduces exactly and the number is right; the reading of it is the problem.** cell.py's line, whole: "**Verdict (pool by close day): holds on candle quotes: +11.19c a contract, t 3.74, 2 losing of 36 close days, worst -69.1c, halves +11.15c / +11.22c. A lead to confirm on recorded books, not a seat on its own.**" An independent recomputation straight from the raw `markets.jsonl` and candle files (own fee rounding, no `engine.panel`, no cell.py) gives 36 days, +11.1851c, t 3.7390, 2 losing, max per-day difference 0.000000c.
2. **"Vanishes when the window widens" is a tool behaviour, not a robustness failure.** cell.collect keeps the NEWEST frame inside `--h`. With hourly frames `--h 5-7` is the single candle at 5.0 h, not a widened 6 h cell. Registered as a prediction and confirmed: its line, whole, "**Verdict (pool by close day): positive but not told apart from luck: +0.99c over 36 close days, t 0.2 (bar 2.0).**" equals the 5 h cell of this study exactly (n 36, +0.99c, t 0.20, 7 losing days). So what the lead saw is "6 h pays, its neighbour 5 h does not", which is a neighbour comparison (section 5), not a window test.
3. **The cell is a short-tail book and t is the wrong yardstick.** 34 of 36 days win between +11.41c and +20.79c (mean winning day +15.42c); 2 days lose, -52.55c (Thu 2026-10-22) and -69.05c (Mon 2026-11-02): mean losing day -60.80c. Break-even losing share 20.2%; observed 5.6% (Clopper-Pearson upper limit 14.1% at 90%, 16.5% at 95%, one-sided). Against a ladder exactly calibrated at the mid (one uniform per day, nested rungs, the cell's own asks and fees, 10000 draws) the null mean is -2.77c and the chance of a mean at or above +11.19c is **0.0045** (0.0043 in a second stand-alone run), against the t-based two-sided p of 0.00066. The simulated chance of 2 or fewer losing days is 0.0057 (null mean 8.4 losing days). After 12 hours that is **0.0540**; after the final tally of 91 looks it is 0.4095.
4. **It is not an artefact of the clock, the weekday, the quote quality or the data.** The Thursday/EIA candidate, the UTC-16:00Z candidate and the wide/stale-quote candidate are each killed by their own pre-registered rule (sections 2-3). The cell is also not the "16:00Z candle" for 21 of its 36 days.
5. **But 6 h is not told apart from its neighbours or from the best of 12 hours.** It ranks 1 of 12 by t and by mean among H = 1..12, and the within-day permutation family-wise p is 0.2253 on t (the pre-registered statistic) and 0.2198 on the mean (added after seeing the first). Every other hour from 1 to 9 is also above its own calibrated null (8 of 8, mean excess +5.84c against +13.96c at 6 h), none individually significant. The 12-cell band grid (section 4) fits none of the three patterns I declared. Rule 1 (artefact) is false; rule 2 (mechanism supported) fails on (d3) and (c). The rule's label is the verdict; where my reading differs from it I say so in section 7.

## 2. (a) The clock: Thursday, the weekday, DST, neighbours

Sample facts: KXNATGASD events exist on Mon-Thu only (64 settled events in history: Mon 15, Tue 17, Wed 16, Thu 16; 48 have candle frames; 16 do not, from 2026-08-24 to 2026-12-08, filed later or never traded: the data cannot say which; 5120 markets of all series are still in the candle queue). There is no Friday event. The close is 21:00Z through 2026-10-29 (23 events) and 22:00Z from 2026-11-02 (25 events): the daylight-time change moves "5 PM ET" from 21:00Z to 22:00Z. So **the 6 h candle is the 15:00Z one on 21 of the 36 C0 days and the 16:00Z one on 15 of them**. The right clock for this cell is 11:00 ET, i.e. 6 h before the close.

**a1, weekday split (n is small).**

| C0 days | n | mean | losing | worst |
|---|---|---|---|---|
| Mon | 9 | +6.82c | 1 | -69.1c |
| Tue | 8 | +14.78c | 0 | +11.4c |
| Wed | 8 | +14.62c | 0 | +13.4c |
| Thu (EIA 10:30 ET print) | 11 | +9.65c | 1 | -52.6c |
| not Thursday | 25 | +11.86c (t 3.49) | 1 | -69.1c |

Thursday minus non-Thursday is -2.21c; one-sided permutation p 0.5351 (10000 label shuffles, seed 20261226). Tue and Wed show t of 30.20 and 28.66 because eight wins within 1.4c of each other have no spread: that t means nothing. Pre-registered kill rules for the Thursday/EIA candidate: (i) non-Thursday alone mean at least +5c and t at least 2: **fires** (+11.86c, t 3.49); (ii) Thursday not above non-Thursday (p above 0.10): **fires**. The candidate is dead. Thursdays excluding 2026-11-12 (the week the EIA release reportedly moved to Friday, per the desk's notes; secondary, I did not verify it) give +8.53c, n 10. The print's size and sign are not in the data, so nothing finer than the weekday can be tested.

**a2, the DST regime (same 11:00 ET, different UTC hour).** Closes 21:00Z, quote 15:00Z: n 21, +11.65c, t 3.61, 1 losing. Closes 22:00Z, quote 16:00Z: n 15, +10.53c, t 1.84, 1 losing. The pre-registered "16:00Z days only" reading (EDT n at least 5 and mean at most +2c) is false, and so is "rests on outliers" (the best 3 days are 15.49% of the sum). A UTC-16:00Z clock artefact is killed. The two halves cell.py prints (+11.15c / +11.22c) are roughly this split in time order.

**a3, neighbours, reported as neighbours.** Same cell, same method: H = 4: +5.57c (n 37, t 1.37, 5 losing); H = 5: +0.99c (n 36, t 0.20, 7 losing); H = 7: +4.58c (n 32, t 0.98, 7 losing); H = 8: +2.96c (n 34, t 0.55, 5 losing). On C0's own 36 days only ("the same days"): H = 4 +4.39c (n 33), H = 5 +0.34c (n 34), H = 7 +4.58c (n 32), H = 8 +2.12c (n 32); none has t above 0.98. The lead's literal UTC hours on C0's days: 15:00Z +10.12c (n 33, t 2.79; it is H = 6 on 21 days and H = 7 on 15), 16:00Z **+1.24c** (n 35, t 0.24; H = 5 on 21 days, H = 6 on 15), 17:00Z +4.14c (n 34), 18:00Z -2.26c (n 34). Read literally as UTC, the lead's "16:00Z" cell does not exist: the effect follows "6 h before the close", not the UTC hour.

## 3. (b) Stale or wide candle closes

Census at H = 6 over the 47 natgas events with a frame: 2247 rungs; 1659 two-sided; 219 two-sided in the 75-90c band; 335 bid-only (no ask), 110 of them with a bid or last in 70-95c; 253 ask-only, none near the band; no locked or crossed. The 219 band rungs: spread 1c or less 16, 2c 4, 3c 29, **4c 132**, over 5c 38; 130 traded in the candle hour and 89 did not. A 4c spread is the norm on these rungs, so the cell buys at the ask of a standing 4c market, and a third of the near-band rungs (the 110 bid-only ones) have no ask to buy at all.

Spread cap, cell.py's `--max-spread`: 2c n 11, +15.30c, 0 losing; **3c n 20, +14.51c, 0 losing**; 5c n 36, +11.19c, 2 losing; 8c n 36, +11.21c; no cap n 37, +9.73c, t 3.36, 2 losing. cell.py's own line for the 3c cap, whole: "**Verdict (pool by close day): unproven: no losing day in 20 (a short-tail book has shown nothing until it has lost).**" Rung detail explains why: on 2026-10-22 the cell's six rungs (bid/ask 0.87/0.91 down to 0.74/0.78) were all 4c wide and the four with strikes 3.150 to 3.165 lost, so the 3c cap removes the day; on 2026-11-02 five of six rungs were 4c wide and lost, the cap keeps the one 1c-wide rung (a win, +11.26c). So the cap passes my registered "artefact killed" test (3c mean at least +8c, t at least 2, traded subset at least +8c) only because it filters the losers out; it shows nothing about the tail (0 of 20 losing days: 95% one-sided upper limit 13.9%, against a break-even of 14.6% if a losing day costs -85c). Registered reading, as written: quote artefact NOT confirmed; artefact "killed" in the sense of the rule; but that is a weaker statement than it sounds.

Traded vs untraded rungs (volume in the candle hour above zero): traded +10.88c (n 32, 2 losing), untraded +10.98c (n 23, 1 losing). No difference, so a stale quote with no trade is not carrying it. The bid-only rungs the cell cannot buy (104 rungs on 20 events, mean bid 0.8109) all won (hit 1.0000), so the unbuyable neighbours were also underpriced, which points at the upper shoulder as a whole rather than at the asks.

## 4. (c) The mirror and the neighbouring bands (natgas, 6 h, spread at most 5c)

| side | YES-mid band | n days | mean | t | losing | sim P(null at or above observed) |
|---|---|---|---|---|---|---|
| yes | 0-10c | 27 | -0.97c | -0.23 | 24 | 0.3595 |
| yes | 10-25c | 36 | -2.56c | -0.42 | 29 | 0.4694 |
| yes | 25-50c | 38 | +3.29c | 0.45 | 20 | 0.1810 |
| yes | 50-75c | 41 | +3.26c | 0.50 | 15 | 0.1734 |
| **yes** | **75-90c (C0)** | 36 | **+11.19c** | 3.74 | 2 | 0.0043 |
| yes | 90-100c | 32 | +4.08c | 13.70 | 0 | 0.0445 |
| no | 0-10c | 27 | -3.21c | -0.78 | 3 | 0.6453 |
| no | 10-25c | 36 | -2.72c | -0.45 | 8 | 0.5325 |
| no | 25-50c | 38 | -9.73c | -1.32 | 19 | 0.8191 |
| no | 50-75c | 41 | -9.86c | -1.53 | 26 | 0.8267 |
| no | 75-90c | 36 | -16.78c | -5.59 | 34 | 0.9962 |
| no | 90-100c | 32 | -8.56c | -23.49 | 32 | 1.0000 |

The mirror cell (NO 10-25c) is -2.72c here; cell.py's own mirror row for the same cell prints -2.19c, t -0.36, because it reflects the band through 50c and its boundary is (10, 25] where the band convention is [10, 25). Either way the lower wing pays nothing: this is **one-sided**, as the lead's note said for the 1 h cell. The NO 75-90c and NO 90-100c rows are the same rungs as the YES cells traded the other way, so their t is not a second observation. C0 ranks 2 by t among the 12 (the 90-100c YES cell, which has no losing day, outranks it). None of my three declared patterns fits (centre-low needs every YES cell above zero and every NO cell below it; width error needs NO 10-25c above zero; favourite-longshot needs both and YES 10-25c below zero), and no second independent cell has the right sign with |t| at least 2, so rule (c) fails. Post hoc, against the calibrated null, the YES excess over calibration (observed minus null mean) runs 0-10c +1.19c, 10-25c +0.20c, 25-50c +6.46c, 50-75c +6.49c, 75-90c +13.89c, 90-100c +6.20c: nothing below 25c, a smaller same-sign excess from 25c up, a peak at 75-90c. That is the shape of an underpriced upper shoulder, and only the 75-90c cell (p 0.0043) and the 90-100c cell (p 0.0445) are individually distinguishable from calibration.

## 5. (d) Placebos by clock, and the best-of-12 question

**d1, same-clock siblings** (Brent, gold, silver, copper close at 21:00Z or 22:00Z like natgas; a few gold/silver/copper days at 19:30Z), YES 75-90c at 6 h, by event: Brent -3.14c (n 49), gold +3.29c (n 50), silver +5.14c (n 52), copper -0.82c (n 49). Pooled by close day: +1.18c, n 52, t 0.42, 18 losing. cell.py's line, whole: "**Verdict (pool by close day): positive but not told apart from luck: +1.18c over 52 close days, t 0.42 (bar 2.0).**" The effect is not an 11:00 ET fact of the fund.

**d2, other clocks, apart.** KXWTI (closes 2:30 PM ET; 18:30Z and 19:30Z; one 23:30Z): same ET hour 11:00 ET -8.74c (n 62, t -1.64), literal 16:00Z -10.63c (n 62, t -1.98). KXAAAGASD (close 03:59Z/04:59Z): -0.89c and -1.11c, n 43 and 44. KXDIESELD (close 03:59Z to 05:59Z; AAA and diesel are price-index ladders, a different mechanism): **+8.67c (n 32, t 1.94) and +11.16c (n 27, t 2.78, 1 losing)**. So one of the six placebo cells shows a pocket of the same size at a clock that has nothing to do with natgas, which says that a +10c, t 2-3 cell of this shape (an 82c favourite, one or two big losers) appears by chance without any mechanism often enough to matter.

**d3, natgas at H = 1..12** (YES 75-90c, spread at most 5c; H = 6 is cell.py's collector for the same window, checked by assertion at every hour):

| H | 1 | 2 | 3 | 4 | 5 | **6** | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| n days | 37 | 41 | 39 | 37 | 36 | **36** | 32 | 34 | 31 | 30 | 30 | 20 |
| mean | +2.31c | +5.02c | +1.39c | +5.57c | +0.99c | **+11.19c** | +4.58c | +2.96c | +3.28c | -2.89c | -7.09c | +1.15c |
| t | 0.43 | 1.18 | 0.28 | 1.37 | 0.20 | **3.74** | 0.98 | 0.55 | 0.54 | -0.41 | -0.94 | 0.16 |
| losing | 5 | 5 | 7 | 5 | 7 | **2** | 7 | 5 | 4 | 6 | 8 | 4 |

6 h ranks 1 of 12 by t and by mean; it is the only hour with t at least 2. Null: 10000 within-day shuffles of the hourly nets across hour labels (41 days with any hour; the same count of values per day), seed 20261226. Family-wise p that the best of 12 hours reaches t = 3.74: **0.2253**. The t null has a very heavy tail (95th percentile of the best-of-12 t is 9.31, 99th 35.65) because a shuffle can build a label whose days all won and so has no spread; so, post hoc, the same shuffles on the MEAN: the best of 12 reaches +11.19c with p **0.2198** (null median of the best mean +9.57c). Bonferroni over 12 hours on the t p-value: 0.0079. Calibrated-null simulation per hour (one-sided p of the observed mean): H1 0.2403, H2 0.0887, H3 0.2425, H4 0.0691, H5 0.2827, **H6 0.0045**, H7 0.1180, H8 0.1858, H9 0.1905, H10 0.5295, H11 0.7469, H12 0.3364; only 6 h is at or below 0.05. Pre-registered rule d3 (p at most 0.05 and |t| below 2 at 5 h and 7 h): **false**.

These two nulls ask different questions and both matter. Against a calibrated ladder, 6 h stands out (p 0.0045, 0.0540 after the 12 hours). Against its own neighbours it does not (p 0.22), because hours 1-9 are all above calibration by +3.54c to +8.24c (mean +5.84c; H10 -0.17c, H11 -4.33c, H12 +3.71c).

## 6. (e) The print against the ladder centre

Method (fixed in the prereg): two-sided rungs, spread at most 10c, strikes sorted, mid = P(settle above K); the median is interpolated linearly in strike between the first adjacent pair with mid1 at least 0.5 and mid2 below it; no bracketing pair = missing (9 days at 6 h, no extrapolation); d = print - median in cents of the underlying; the print is `panel.prints` (the venue's expiration value). 54 adjacent mid pairs are non-monotone (noted, not dropped). The logit interpolation gives identical rows.

- **H = 6, all days with print and frame:** n 38, mean **+1.60c**, sd 4.80c, t 2.05 (p2 0.0472), median +1.23c, d above zero on 21 of 38. **C0's days:** n 33, mean +1.83c, sd 4.88c, t 2.15 (p2 0.0392), median +1.00c, above zero on 18 of 33. The ladder centre is low by about a cent and a half to two cents against the print at 6 h, and it is marginal.
- **Not stable and not specific to 6 h.** The mean sits on a few large up days (2026-12-03 +13.45c, 2026-11-18 +11.53c, 2026-10-13 +7.90c, 2026-11-12 +7.90c, 2026-11-10 +7.73c, 2026-09-22 +7.70c); the two losing C0 days have d -5.10c and -4.52c; many winning days have d of -2c to -3c. sd 4.80c against a mean of 1.60c fails my informal "stable amount" reading. By hour (all days): H1 -0.16c, H2 +0.24c, H3 +0.37c, H4 +0.66c, H5 +0.91c, **H6 +1.60c**, H7 +1.94c (t 1.94), H8 +1.64c, H9 +1.50c, H10 +2.19c, H11 +2.69c, H12 +2.88c; only 6 h has t at or above 2, but it is the hour with the most days and not the largest mean. A bias that is positive at 11 of 12 hours cannot by itself explain a cell that pays at one hour; it fits the hours-1-to-9 plateau of section 5 better.
- **Not Thursday.** d at H = 6 on Thursdays -0.03c (n 10), on other days +2.18c (n 28, t 2.89). Same verdict as a1: not an EIA effect.
- **Scale check (descriptive).** With finite-difference slopes from the neighbouring rungs, a shift of +1.83c predicts a gross gain of +9.13c per contract against +11.30c observed (ratio 0.81, 33 events; 5 rungs skipped). With a smooth density from the ladder's own inter-quartile width (sigma_iqr median 4.96c, 31 C0 days): +8.91c predicted against +11.80c observed, ratio 0.76. z = (print - median) / sigma_iqr: mean +0.252 (t 1.65), rms 0.885 on all 32 days (0.897 on C0's 31): the print sits a quarter of a sigma above the median and the ladder is slightly wider than what happened. Pearson r between a C0 day's net and its d is +0.383 (p 0.0279, n 33), carried by the two losing days.
- The pre-registered (e) reading, as written (t at least 2 on C0's days and the scale at least half) is **true**. I report it as written and I do not lean on it: p 0.04 to 0.05 among 12 hours, 9 days missing, a positive bias at most hours, and sd three times the mean.

## 7. The verdict and where I depart from it

Rule 1 (artefact) is false: no quote artefact was confirmed, the 16:00Z-days-only reading is false, and the independent computation agrees. Rule 2 (mechanism supported) needs d3, b, c and e together and fails on d3 and c. So the label is **one-clock-hour pocket not told apart from luck**.

My own reading beside the label, because "one clock hour" overstates one thing and the rule cannot say it: the 6 h cell is not a UTC-clock or weekday artefact and not a quote-quality artefact, and it is not isolated from its neighbours either. What the data show is a small, same-sign YES underpricing on the upper rungs of the natgas ladder at 1 to 9 h (8 of 8 other hours above calibration, +5.84c on average), peaking at 6 h (+13.96c), with a print above the ladder median by about a quarter of a sigma. None of that is separately established: each hour is one to two sigma, the hours share the same 30-odd days, the sample is one season (two DST regimes), and the best case against calibration is p 0.0045 before any correction for the choice among hours, bands and series. A pre-registered forward test on recorded books is the only thing that can separate "a persistent upper-shoulder underpricing" from "one lucky hour".

## 8. What cannot be tested with the data present

- Size and fillability: history frames carry no depth. Recorded frames cover 2026-12-21 to 12-24 only; cell.py's recorded-books row reports 4 events, 24 rungs, +14.99c a day, 0 losing days, displayed size median 500 contracts at the quote taken. 4 for 4 is no evidence (at the observed losing share of 5.6% four wins in four has probability 0.796; at the calibrated-null losing share of 23.3% it has 0.347).
- The EIA print's size and sign, and the release date on 2026-11-12 and 2026-11-25 (secondary notes only).
- Fridays (no event), and whether the 16 events without frames would change the picture (the candle queue still holds 5120 markets across series; re-run the script unchanged when it fills).
- Why the 6 h hour. No mechanism is demonstrated: the Thursday/EIA, the UTC-16:00Z and the quote-quality candidates are each killed, the siblings show nothing, and the centre-bias candidate is marginal and not hour-specific.

## 9. Doubts about the tools

1. **cell.py `--h` takes the newest frame in the window**, so `--h 5-7` is the 5 h cell and `--h 5.5-6.5` the 6 h cell on hourly data. The lead's "2 h window" comparison is the 5 h neighbour. A pooled or averaged window would be a different (and uncomputed) cell.
2. **t on a short-tail pool.** A cell with no losing day gets a huge t (YES 90-100c: t 13.70; the 3c cap: t 22.27; Tue and Wed: t 30) and cell.py then says "unproven"; a cell with two losers of 36 gets t 3.74 and "holds". Neither t is a usable p-value. The calibrated-null simulation in this script (p 0.0045) is a better yardstick; engineering may want it in cell.py.
3. **The mirror boundary** in cell.py is (lo, hi] on the reflected mid, the cell's is [lo, hi): -2.19c versus -2.72c for the same nominal cell.
4. **cell.py's halves are time halves** and here coincide roughly with the DST regime (21 EDT days then 15 EST days), so "both halves positive" is also "both regimes positive".
5. **`--tried` is only printed**; no correction is applied anywhere. The Bonferroni arithmetic in the out file is mine.
6. **Candle quotes**: `ts` is the END of the hour and `yb`/`ya` the closing quote of the hour, so the "6 h" quote is the last quote of the hour ending 6 h before the close; a rung with no ask at that moment (110 near-band rungs) is not buyable and so is not in the cell.
7. **The earlier "+10.36c, t 3.45, 35 days" in the last-hour note differs from today's +11.19c, t 3.74, 36 days.** One more day has been filed; I did not reconstruct the older cut.
8. The e-section "losing" column in the out file counts days with d below zero, not losing trades.

## 10. Next

Nothing to seat. If the lead wants a forward test, pre-register it on recorded books: log, each Monday to Thursday at 11:00 ET (6 h before the close), every natgas rung with a YES mid of 75-90c, an ask and a spread of at most 5c (the ask, the size displayed, the spread), and score at the settle; at 20 events decide on the net per contract and the count of losing events, with the loss share's break-even (20.2% at the history's -60.80c) as the bar and the hours 1 to 9 logged beside it so the plateau reading can be tested at the same time. Re-run `python3 -I research/notes/p3-natgas-6h-yes-2026-12-26.py` unchanged when the candle queue fills.
