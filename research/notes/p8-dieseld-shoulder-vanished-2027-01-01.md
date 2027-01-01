# P8: the KXDIESELD 2-hour shoulder cell existed on 40 of 75 days, then stopped being quoted (2027-01-01)

Author: P8 quant researcher subagent. Written 2027-01-01 about 10Z. Data: candle history to the 2026-12-19 close, the engine's recorded books to 2027-01-01 09:47Z (13 KXDIESELD events from 2026-12-20; the 11 the question names are the ones closing 12-22 to 01-01). Reproduce: `python3 -I research/notes/code/p8-dieseld-shoulder-vanished-2027-01-01.py` from the repo root (read-only, default readers only, about a minute; prints the tables in the appendix). The cell is scored with `scripts/cell.py`'s own functions, and the script's first line checks it reproduces `+10.38c / t 4.08 / 40 close days` before any split is shown (it does). No hold-out look was made: default readers only, no `holdout=` argument, no `scripts/holdout.py`. This is one cell of 798 already looked at (`scripts/leads.py`), and everything below is description of one price path, not a test.

The cell: buy NO on a KXDIESELD rung whose YES mid is 10 to under 25c, spread at most 5c, at the newest frame 1.5 to 2.5 h before the close; net of the taker fee on a 100 lot, held to settlement, nested rungs of one event one bet, one event a close day. Every KXDIESELD event closes at :59 past the hour (05:59Z in August to October, 04:59Z in December), so the one hourly candle frame in the window is 1.98 h out in all 120 candle-month events.

## Verdict (one paragraph)

It is **(a)**: a regime that has ended, and it was shorter than the lead table's "40 close days" suggests. The cell existed on 40 of the 75 close days from 2026-09-14 to 2026-11-27 (53%), on 0 of the 23 before (Aug 22 to Sep 13) and on 0 of the 35 since (22 candle days and 13 recorded-book days). **(b) is rejected**: Kalshi's ladder did not change. It lists 21 rungs in 104 of the 120 candle-month events and more (25, 31 or 41) in the other 16, never fewer, and 100.0% of 2,574 adjacent strike gaps are exactly 0.50c in every month (98.5% of 203 on the books; the 3 wider gaps are rungs the engine did not record in the 12-20 to 12-25 events, which hold only 8 to 14). **(c) is rejected**: the absence is the same on the candle source (0 of 22 events, Nov 28 to Dec 19) and on the recorded books (0 of 13 events, 177 frames in the window, one single rung-observation at YES mid 10-25c in all of them: a 0.13/0.35 quote with 0.02 and 1.0 contracts displayed, which resolved YES), so there is no quote that is merely untradeable; and the recorded books cannot tell us the size behind this cell because the cell never appeared on them. What changed is the market's own price for the rung the cell sells: the first rung out of the money at the 2-hour mark had a weekly median YES mid of 30.5 to 43c from Aug 22 to Sep 25, 16.8 to 38.5c from Sep 26 to Nov 6, then 11.0, 14.5 and 10.5c in the three weeks to Nov 27 (already on the 10c floor of the band, cell on 3 to 5 days of 7), and 2.0 to 3.5c in each of the five weeks since; from Nov 28 the ladder steps from about 93c to about 3c across a single 0.5c rung (median step 89 points, n=24 days with both rungs quoted, against 52.5 on cell days), so the 10-25c band falls between two rungs. Over the same months the market-implied width (strike gap between the 75c and 25c rungs, interpolated) fell from 1.1-1.4c to 0.3c. The cell paid while the market's spread was wider than what happened (implied over realised sd about 2.2 in Sep, 1.3 in Oct, 1.7 in Nov, 1.2 in Dec 1-19, 1.0 on the books; rough, Table 8): inside the window the rungs at 10-25c (any spread) hit YES 2 times in 55 (3.6%) at a mean mid of 15.8c, while after 11-27 the 0-5c rungs that do exist are priced where they land (1 hit in 37, 2.7%, at 2.4c). The data cannot say whether the market makers learned or diesel's steady fall made the print predictable (mean print change +2.7c a day in Sep, -2.3 in Nov, -2.9 in Dec 1-19; since 11-27 the market-implied change has median -2.46c (24 days), yesterday's change -2.48c (35) and the day's absolute change 2.58c (34); median |error| 0.10c in Nov and 0.12c in Dec 1-19): that is one price path and both stories fit it. And the lead was thin to begin with: 1 losing day in 40 (2026-10-24, YES mid 15.5c, -85.9c), 1 YES hit against 6.1 expected at the rungs' own mids (exact P = 0.011 before fees, in a family of 798 cells), all of it inside one 75-day window of candle closes with no size.

## What would have to be true for it to come back

On the 2-hour frame the first rung out of the money must again be quoted at YES mid 10-25c at a spread of at most 5c. In sample that held on 40 of 75 days when (i) the step in YES mid between the two rungs nearest the money was 52.5 points (median, cell days) rather than 89, which leaves the first rung out of the money at 10-25c, (ii) the money rungs were tight (median widest spread 4.0c on cell days; in the first three weeks 10 to 18% of transition rungs were at spread <= 5c, the money rungs' median widest spread was 22.5c, and the cell did not exist), and (iii) the market was pricing more dispersion than happened (implied over realised sd 1.3 to 2.2; at 1.0 to 1.2 it is gone). The ladder is 0.5c wide, so this needs the market to be unsure of the print by about a rung, which it was when the daily change was erratic (Sep: sd 3.56c; Oct: mean -0.33c, sd 1.21c, existence 45%) and was not when the price trended steadily (Nov: sd 0.92c, Dec 1-19: 1.33c). Nothing in the recorded data says when the trend breaks. The width measure alone does not separate the months (median 0.3c in Nov, when the cell existed on 43% of days, and 0.3c in Dec, when it did not): the level of the first rung out of the money does (AUC 0.97 after 11-27, but that row is mechanical, it is the quote that defines the cell). At other horizons the rung still exists after 11-27 only earlier in the night: existence at 3 h is 4 of 22 candle days and 0 of 13 book days, at 6 h 7 of 22 and 4 of 12, at 1 h 1 of 22 and 0 of 13 (Table 14: existence counts only, no P&L was read and no new cell is proposed).

## Kill line the forward board can read

The lead table's "readable by 2027-03-14" assumes 2.3 qualifying close days a week; the last five weeks gave 0. So count the event, not the P&L: **KILL the KXDIESELD 2-hour shoulder lead (write the null, free the board slot) if, on books recorded after the registration, fewer than 5 of the 60 close days from 2027-01-02 to 2027-03-02 have a rung at YES mid 10-25c with spread at most 5c at the newest frame 1.5 to 2.5 h before the close; or, once it returns, if 2 of its first 15 qualifying rungs resolve YES.** Arithmetic (Table 15, independent days, which understates how long a live cell can go dry): at the window's 53% a day the chance of fewer than 5 in 60 is 1e-14, at 25% it is 0.0002, at 10% it is 0.27 (and at 10% a day the board needs about 200 close days to reach its 20, so that is a lead nobody can read this year); two YES hits in 15 rungs has probability 0.053 at the in-sample hit rate of 2.5% and 0.69 if the rungs hit at their mean mid of 15.2%. One YES hit costs about 85c against about +13c for each day that does not hit, so the board's `LOSING FORWARD` (10+ units, t <= -2) would be slow to fire on this book: the hit count is the quicker line.

## (1) By calendar month, Aug 22 to Jan 1 (Tables 1, 1b, 2)

| month (close day, UTC) | source | events | rungs Kalshi lists, median | rungs with a candle in the 1.98 h frame, median | rungs with a two-sided quote, median | strike gap between rungs | events with a rung at YES mid 10-25c, any spread | events with it at spread <= 5c (cell exists) | cell net c a contract | t | n close days (losing) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Aug 22-31 | candles | 10 | 21 | 12 | 8 | 0.50c (100% of 200 gaps) | 5 (50%) | 0 (0%) | n/a | n/a | 0 |
| Sep | candles | 30 | 21 (13 events list 25 to 41) | 12 | 8 | 0.50c (100% of 744) | 19 (63%) | 13 (43%) | +13.61 | 10.19 | 13 (0) |
| Oct | candles | 31 | 21 | 9 | 5 | 0.50c (100% of 620) | 21 (68%) | 14 (45%) | +4.80 | 0.68 | 14 (1) |
| Nov | candles | 30 | 21 | 8 | 3 | 0.50c (100% of 600) | 14 (47%) | 13 (43%) | +13.16 | 12.33 | 13 (0) |
| Dec 1-19 | candles | 19 | 21 (3 events list 31) | 8 | 2 | 0.50c (100% of 410) | 0 (0%) | 0 (0%) | n/a | n/a | 0 |
| Dec 20-Jan 1 | books | 13 | 21 (the engine records 8-14 for the 6 events 12-20 to 12-25 and 21 for the 7 events 12-26 to 01-01) | n/a (books: median 21 [13-21] markets at the 2 h frame) | 2 | 0.50c (98.5% of 203) | 1 (8%) | 0 (0%) | n/a | n/a | 0 |
| all candle months | candles | 120 | 21 | - | - | 0.50c | 59 | 40 (33%) | **+10.38** | **4.08** | 40 (1) |

Reading it:
- **Spacing and rung count did not move.** 0.50c between every pair of adjacent rungs of the listed ladder in all five candle months (n = 2,574 gaps); 21 rungs listed in 104 of 120 events, 25 to 41 in the other 16 (13 in Sep, 3 in Dec 1-19). What did move: rungs with lifetime volume above 0 (median 20 in late Aug, 21 in Sep, 13 in Oct, 12 in Nov, 10 in Dec 1-19, 12 on the books) and rungs with a two-sided quote at 2 h (8, 8, 5, 3, 2, 2): the tails go to 0-5c or 95-100c and stop being two-sided quotes. That is a consequence of the distribution narrowing, not a cause.
- **Candle rung counts are not listed counts.** A candle frame holds only rungs that have a candle row, so "rungs with a candle" (12 to 8) undercounts; the listed column is Kalshi's own list (history markets) for the candle months and the engine's record for the books.
- **The cell does not fade; it switches off.** Existence by 7-day block (Table 3, of 7): 0, 0, 0 (Aug 22 to Sep 11), then 3, 6, 6, 2, 2, 2, 5, 3, 3, 5, 3 (Sep 12 to Nov 27), then 0 in each of the 5 blocks since. Strip (Table 4): Nov is `....XXXX....XX.XXXX..X..X.X...` and Dec is blank. The longest drought before 11-27 was 23 days (the build-up, Aug 22 to Sep 13); the current one is 35.
- **Onset is a liquidity story, offset is a sharpness story.** In the first 3 weeks (E) 10 to 18% of transition rungs (mid 5-95c) had spread <= 5c, the money rungs' widest spread was 22.5c at the median, and 5 of the 10 August events had a band rung only at spread > 5c; the first cell day was Sep 14 (block Sep 12-18: 32%), the block of Sep 19-25 reached 92% with the cell on 6 of 7 days, and later blocks ran between 18% and 100%. From Nov 28 the band is skipped: Table 5 gives, for the 32 events of Dec 1 to Jan 1, 21 where the quoted ladder jumps from at least 25c to under 10c between adjacent rungs, 10 where the quoted rungs do not bracket the band, and 1 (12-25) with a band rung at spread > 5c.
- **Monthly net and t are arithmetic on 13 or 14 numbers.** Sep +13.61c (t 10.19) has no losing day, so its t measures the spread of the winners; Oct +4.80c (t 0.68) holds the only loss; Nov +13.16c (t 12.33) has none. cell.py wants 20 close days and a t of 2.0 on the whole cell, and none of the months can be read alone.

## (2) What differs between the days the cell exists and the days it does not (Table 6)

Groups: E = before the first cell day (n = 23), A = cell days (n = 40), B = no cell between the first and last cell day (n = 35), C = after the last cell day (22 candle + 13 book days). Medians [p25-p75]. Only the rows marked ex ante could ever be a filter; MECHANICAL rows restate the quote that defines the cell, EX POST rows use the day's own settle print. AUC is the chance that a cell day's value exceeds a non-cell day's (0.5 = no difference). **All of it is descriptive; no p-value is claimed** (serially dependent days, the split points chosen by looking, one cell of 798).

| | E before | A cell | B no cell, inside | C after | AUC A vs B / A vs C | kind |
|---|---|---|---|---|---|---|
| strike gap between rungs, cents | 0.50 | 0.50 | 0.50 | 0.50 | 0.47 / 0.50 | ex ante: **no difference** |
| rungs Kalshi lists | 21 | 21 | 21 | 21 | - | no difference (16 events list 25-41, mostly Sep 2-18) |
| rungs with a candle / listed in the frame | 11 [9-14] | 14 [8-21] | 9 [6-14] | 12 [8-14] | 0.65 / 0.57 | count, source-dependent |
| rungs with a two-sided quote | 8 [5-9] | 6 [3-8] | 4 [3-7] | 2 [2-3] | 0.58 / 0.88 | comparable across sources |
| YES mid of the last rung at or above 50c | 61.0 | 81.8 [62.9-90.6] | 82.0 | 92.8 [84.4-96.8] | 0.45 / 0.27 | MECHANICAL |
| YES mid of the first rung below 50c (the one the cell sells) | 31.7 | 17.5 [13.5-28.0] | 27.0 [10.2-36.0] | 2.8 [2.0-3.5] | 0.48 / 0.97 | MECHANICAL |
| step between those two mids, points | 38.0 | 52.5 | 57.0 | 89.2 [80.6-93.6] | 0.50 / 0.10 | MECHANICAL |
| widest spread of the two money rungs, c | 22.5 [8.0-71.2] | 4.0 [2.8-4.0] | 8.0 [3.0-35.0] | 3.5 [2.0-8.2] | 0.33 / 0.46 | ex ante quote (partly mechanical) |
| IQR width of the implied distribution, c | 1.2 | 0.5 [0.3-0.8] | 0.5 [0.4-0.6] | 0.3 [0.3-0.3] | 0.49 / 0.86 | MECHANICAL |
| trailing 5-day range of the AAA settle prints D-5..D-1, c a gallon | 6.1 [2.2-16.9] | 7.4 [3.3-10.9] | 5.4 [4.1-8.3] | 10.2 [8.4-12.5] | 0.54 / 0.31 | ex ante |
| yesterday's change in the print, c (signed) | +1.27 | -1.34 | -1.06 | -2.48 | 0.52 / 0.77 | ex ante |
| market-implied change (50c strike minus yesterday's print), c | +1.31 | -1.47 | -1.09 | -2.46 | 0.52 / 0.71 | ex ante quote |
| abs change in the print on the day, c | 1.39 | 1.82 | 1.22 | 2.58 | 0.62 / 0.37 | EX POST |
| abs forecast error (print minus the 50c strike), c | 0.29 | 0.16 | 0.15 | 0.11 | 0.48 / 0.57 | EX POST |

- **Rung spacing: identical.** **Rung count: identical as listed**; the quoted count falls from 8 to 2 only because the tails stop being two-sided.
- **The two rungs nearest the money at 2 h:** on cell days 81.8c and 17.5c, a step of 52.5 points, so the lower rung is the band rung; after 11-27 93c and 2.8c, a step of 89 points, so no rung lands in 10-25c. Before 09-14 the two rungs were 61c and 32c at spreads of 22.5c: there was a band rung but nobody could sell NO into it at a spread <= 5c.
- **Trailing realised range: the days after the cell are not calmer.** The AAA prints' 5-day range is 10.2c a gallon after 11-27 against 7.4c on cell days (AUC 0.31: post days have the *larger* range), the price fell 2 to 3c a day, and the market's implied change matches both yesterday's change and the outcome. A falling, predictable, steady price is what the ladder resolves to one rung; a calm price is not needed.
- **The perp cannot help.** KXDIESELFUTURE candles cover 2026-12-10 16:00 to 12-31 22:00 (331 hourly rows, with gaps); 16 events have a trailing 5-day range (3.4 to 9.6% of the last close, median 8.4%), and all 16 are after the last cell day, so there is no cell day to contrast them with (Table 11). It also tracks wholesale ULSD in dollars, not the AAA retail price the ladder settles on.
- **The shoulder was over-priced, and is priced where it lands now (Table 13, descriptive, nested rungs).** In the window, 10-25c rungs of any spread: 55 rungs on 49 events, mean mid 15.8c, YES 3.6%; 25-50c: 36 rungs, 35.6c, 16.7%; 50-75c: 43 rungs, 63.8c, 69.8%; 75-90c: 43 rungs, 83.5c, 88.4% (a one-sided centre bias would not do that; a too-wide distribution does). Before the window the 10-25c bin has 13 rungs on 10 events, mean 14.2c, YES 23.1%: too few, too wide to say anything. After 11-27 only 1 rung sits at 10-25c (the 12-25 quote above, which resolved YES).
- **Yesterday's direction (Table 12):** the 40 cell days split 24 after a falling day (+12.9c, 0 hits), 3 flat, 13 after a rising day (+5.3c, 1 hit, the only loss). Three cuts of 40 numbers: not a finding.

## Limits, so nobody over-reads this

- Candle closes are hourly best bid and ask with no size; "rungs with a candle" depends on trading. The recorded-book sample is 13 events (7 with a complete 21-rung record), days not months, and says only that the quote is not there.
- The implied width and the sd ratio interpolate between adjacent 0.5c rungs and assume a normal: good to about 0.1c, and at a width of 0.3c that is a third of the number. They show the direction, not the size, and the width cannot tell Nov (cell on 43% of days) from Dec (0%): both read 0.3c.
- The cutoff 2026-11-27 and the window start 2026-09-14 are read off the same data that found the cell: the 0 of 35 (P about 3e-11 if days were independent at the 42-day rate of 50%) only says this is not a drought like the earlier ones.
- "The market learned" and "the price became predictable" both fit one price path. Only a regime change that reverses the trend (or lists more dispersion) would tell them apart, and it would have to happen on the forward board.
- The engine's recorded ladder was 8 to 14 rungs for the 12-20 to 12-25 events and 21 from 12-26 (whether Kalshi's list or the engine's discovery changed is not something these files show). The 7 events from 12-26 are the clean book sample: 0 of 7.
- The untracked file `research/notes/p8-dieseld-no-shoulder-2h-2027-01-01.md` is the plain `cell.py` output of the same cell; this note does not depend on it.

## Appendix: the script's output, verbatim (run 2027-01-01 about 10Z)

### Reproduction check (scripts/cell.py's functions; KXDIESELD, NO, YES mid 10-25c, spread <= 5c, 1.5-2.5 h)

candles: 40 close days, +10.38c a contract, t 4.08, 1 losing, worst -85.9c, halves +12.79c / +7.97c  ->  REPRODUCES +10.38c / t 4.08 / 40 days

Hit count on the 40 cell rungs: 1 YES hit(s) against 6.1 expected if each rung's YES mid were its probability. P(at most 1 hit(s) in 40) = 0.0108 (exact Poisson-binomial on the rungs' mids, before the fee and the spread). Cells looked at before this one: 798 (scripts/leads.py); 0.05/798 = 6.3e-05.
The losing day: K:KXDIESELD-26OCT24 (close 2026-10-24), YES mid 15.5c, the rung resolved YES, net -85.9c.
books (cell.py's rule, newest frame in the window): 0 close days with the cell of 13 events; ANY frame in the window: 0.
Events: candles 120 (2026-08-22 to 2026-12-19), books 13 (2026-12-20 to 2027-01-01; 11 of them close on 2026-12-22 or later).
AAA settle prints found for 132 days (2026-08-22 to 2026-12-31).

### Table 1. The ladder by month (close day of the event, UTC; frame nearest 1.98 h before the close)

| month | source | events | median rungs listed [p25-p75] (n) | median rungs quoted two-sided | median rungs with YES mid 5-95c | median strike gap, cents (share of all adjacent gaps that are exactly 0.50c, n gaps) | events with a rung at mid 10-25c, any spread | events with such a rung at spread <= 5c (the cell exists) |
|---|---|---|---|---|---|---|---|---|
| Aug 22-31 | candles | 10 | 12 [9-15] (10) | 8 | 4 | 0.50 (87%, 113) | 5 (50%) | 0 (0%) |
| Sep | candles | 30 | 12 [10-21] (30) | 8 | 5 | 0.50 (91%, 390) | 19 (63%) | 13 (43%) |
| Oct | candles | 31 | 9 [6-20] (31) | 5 | 2 | 0.50 (92%, 337) | 21 (68%) | 14 (45%) |
| Nov | candles | 30 | 8 [6-13] (30) | 3 | 2 | 0.50 (93%, 253) | 14 (47%) | 13 (43%) |
| Dec 1-19 (candles) | candles | 19 | 8 [6-12] (19) | 2 | 1 | 0.50 (94%, 154) | 0 (0%) | 0 (0%) |
| Dec 20-Jan 1 (books) | books | 13 | 21 [13-21] (13) | 2 | 1 | 0.50 (98%, 200) | 1 (8%) | 0 (0%) |

Note: on the candle rows "rungs listed" means rungs with a candle; on the books rows it means markets the engine saw (and, on the books, ANY frame in the window counts for the last column; on candles there is one frame).

### Table 2. The cell scored as cell.py scores it, by month (net of the taker fee on a 100 lot, NO at 1 - YES bid, held to settlement)

| month | source | close days with the cell | net c / contract | t | losing days | worst day | mean YES mid of the rungs | YES hit rate of the rungs | rungs |
|---|---|---|---|---|---|---|---|---|---|
| Aug 22-31 | candles | 0 | n/a | n/a | 0 | n/a | n/a | n/a | 0 |
| Sep | candles | 13 | +13.61c | 10.19 | 0 | +7.5c | 16.4c | 0.0% | 13 |
| Oct | candles | 14 | +4.80c | 0.68 | 1 | -85.9c | 14.2c | 7.1% | 14 |
| Nov | candles | 13 | +13.16c | 12.33 | 0 | +8.4c | 15.0c | 0.0% | 13 |
| Dec 1-19 (candles) | candles | 0 | n/a | n/a | 0 | n/a | n/a | n/a | 0 |
| Dec 20-Jan 1 (books) | books | 0 | n/a | n/a | 0 | n/a | n/a | n/a | 0 |
| ALL candles | candles | 40 | +10.38c | 4.08 | 1 | -85.9c | 15.2c | 2.5% | 40 |

A month has 8-30 close days; cell.py wants 20 and a t bar of 2.0 on the whole cell. The monthly t values are arithmetic on 1 to 30 numbers and carry no significance: read the mean and n.

### Table 1b. The ladder as Kalshi lists it, by month (every market of the event, not only rungs with a candle)

| month | source of the count | events | rungs in the event: median (events with exactly 21 / with more than 21) | rungs with lifetime volume > 0: median [p25-p75] (n) | adjacent strike gaps of the whole listed ladder: share at exactly 0.50c (n gaps); largest gap |
|---|---|---|---|---|---|
| Aug 22-31 | history markets + volume | 10 | 21 (10 / 0) | 20 [17-21] (10) | 100.0% (200); 0.5c |
| Sep | history markets + volume | 30 | 21 (17 / 13) | 21 [21-23] (30) | 100.0% (744); 0.5c |
| Oct | history markets + volume | 31 | 21 (31 / 0) | 13 [8-21] (31) | 100.0% (620); 0.5c |
| Nov | history markets + volume | 30 | 21 (30 / 0) | 12 [10-14] (30) | 100.0% (600); 0.5c |
| Dec 1-19 (candles) | history markets + volume | 19 | 21 (16 / 3) | 10 [8-12] (19) | 100.0% (410); 0.5c |
| Dec 20-Jan 1 (books) | engine frames (max volume seen) | 13 | 21 (7 / 0) | 12 [10-13] (13) | 98.5% (203); 2c |

Events with more than 21 rungs (candle months): 2026-09-02, 2026-09-03, 2026-09-04, 2026-09-09, 2026-09-10, 2026-09-11, 2026-09-12, 2026-09-14, 2026-09-15, 2026-09-16, 2026-09-17, 2026-09-18, 2026-09-29, 2026-12-07, 2026-12-08, 2026-12-19.
Rungs the engine recorded per book event (settle record): 2026-12-20: 10; 2026-12-21: 8; 2026-12-22: 14; 2026-12-23: 13; 2026-12-24: 11; 2026-12-25: 13; 2026-12-26: 21; 2026-12-27: 21; 2026-12-28: 21; 2026-12-29: 21; 2026-12-30: 21; 2026-12-31: 21; 2027-01-01: 21.

### Table 3. Week by week (7-day blocks from 2026-08-22, close day; frame nearest 1.98 h before the close)

| block | events | cell exists | net c (mean of the cell days) | median rungs quoted | median YES mid of the last rung >= 50c | median YES mid of the first rung below 50c | transition rungs (mid 5-95c) with spread <= 5c: share (n) | median IQR width, cents (n) |
|---|---|---|---|---|---|---|---|---|
| 2026-08-22 to 2026-08-28 | 7 | 0 | n/a | 6 | 55.5 | 30.5 | 10% (29) | 1.1 (6) |
| 2026-08-29 to 2026-09-04 | 7 | 0 | n/a | 9 | 68.0 | 33.0 | 18% (34) | 1.2 (6) |
| 2026-09-05 to 2026-09-11 | 7 | 0 | n/a | 8 | 72.5 | 33.5 | 12% (33) | 1.2 (2) |
| 2026-09-12 to 2026-09-18 | 7 | 3 | +14.4 | 8 | 62.5 | 43.0 | 32% (34) | 1.4 (3) |
| 2026-09-19 to 2026-09-25 | 7 | 6 | +13.8 | 8 | 62.5 | 31.0 | 92% (38) | 0.9 (7) |
| 2026-09-26 to 2026-10-02 | 7 | 6 | +11.9 | 7 | 74.0 | 25.0 | 64% (36) | 0.6 (7) |
| 2026-10-03 to 2026-10-09 | 7 | 2 | +8.4 | 8 | 73.5 | 18.5 | 41% (29) | 0.6 (7) |
| 2026-10-10 to 2026-10-16 | 7 | 2 | +13.6 | 7 | 82.2 | 38.5 | 18% (28) | 0.8 (5) |
| 2026-10-17 to 2026-10-23 | 7 | 2 | +11.7 | 4 | 90.5 | 23.0 | 64% (11) | 0.4 (4) |
| 2026-10-24 to 2026-10-30 | 7 | 5 | -6.3 | 3 | 88.5 | 16.8 | 100% (13) | 0.4 (5) |
| 2026-10-31 to 2026-11-06 | 7 | 3 | +15.1 | 5 | 80.0 | 22.5 | 100% (17) | 0.5 (7) |
| 2026-11-07 to 2026-11-13 | 7 | 3 | +11.3 | 4 | 84.0 | 11.0 | 75% (16) | 0.3 (6) |
| 2026-11-14 to 2026-11-20 | 7 | 5 | +14.1 | 3 | 97.5 | 14.5 | 100% (10) | 0.3 (7) |
| 2026-11-21 to 2026-11-27 | 7 | 3 | +10.6 | 2 | 95.5 | 10.5 | 100% (7) | 0.3 (5) |
| 2026-11-28 to 2026-12-04 | 7 | 0 | n/a | 2 | 91.8 | 2.5 | 50% (4) | 0.3 (6) |
| 2026-12-05 to 2026-12-11 | 7 | 0 | n/a | 2 | 92.5 | 3.5 | 40% (5) | 0.3 (5) |
| 2026-12-12 to 2026-12-18 | 7 | 0 | n/a | 1 | 94.0 | 2.5 | 67% (3) | 0.3 (2) |
| 2026-12-19 to 2026-12-25 | 7 | 0 | n/a | 2 | 88.5 | 2.0 | 0% (3) | 0.3 (4) |
| 2026-12-26 to 2027-01-01 | 7 | 0 | n/a | 3 | 91.5 | 3.5 | 50% (6) | 0.3 (7) |

### Table 4. Existence strip (X = the cell exists that close day, . = it does not), one character a close day

- Aug 22-31                `..........`  (from 2026-08-22)
- Sep                      `.............X..XXXXXXX.XXX.XX`  (from 2026-09-01)
- Oct                      `XX.X..X......XX....XX..XXX..XXX`  (from 2026-10-01)
- Nov                      `....XXXX....XX.XXXX..X..X.X...`  (from 2026-11-01)
- Dec 1-19 (candles)       `...................`  (from 2026-12-01)
- Dec 20-Jan 1 (books)     `.............`  (from 2026-12-20)

### Table 5. Why the cell is absent on a day (mutually exclusive, by month)

| month | events | cell exists | a rung at 10-25c exists but every such rung has spread > 5c | no rung at 10-25c; the quoted ladder jumps over the band (a rung >= 25c next to one < 10c) | no rung at 10-25c and no jump (band not bracketed by quoted rungs) |
|---|---|---|---|---|---|
| Aug 22-31 | 10 | 0 | 5 | 4 | 1 |
| Sep | 30 | 13 | 6 | 1 | 10 |
| Oct | 31 | 14 | 7 | 7 | 3 |
| Nov | 30 | 13 | 1 | 14 | 2 |
| Dec 1-19 (candles) | 19 | 0 | 0 | 10 | 9 |
| Dec 20-Jan 1 (books) | 13 | 0 | 1 | 11 | 1 |

Books rows use the frame nearest 2 h for the last three columns; "cell exists" there means ANY frame in the window.

First close day with the cell (candles): 2026-09-14; last: 2026-11-27; cell days 40; calendar days from first to last inclusive 75.

### Table 6. Days the cell exists vs. days it does not (frame nearest 1.98 h before the close)

E = before the first cell day (2026-08-22 to 2026-09-13, candles, n=23); A = cell exists (candles, n=40); B = no cell between the first and last cell day (candles, n=35); C = after 2026-11-27: candles 22 + books 13 = 35. Cells show median [p25-p75] (n). Rows marked MECHANICAL are defined by the same quotes that define the cell (a rung at 10-25c is a rung in 5-95c): they describe the cell, they do not explain it. Rows marked EX POST use the day's own settle print and could never be a filter.

| feature | E before | A cell days | B no cell, inside | C after | AUC(A vs B) | AUC(A vs C) | kind |
|---|---|---|---|---|---|---|---|
| rungs in the frame (with a candle / listed) | 11 [9-14] (23) | 14 [8-21] (40) | 9 [6-14] (35) | 12 [8-14] (35) | 0.65 | 0.57 | count, source-dependent |
| rungs quoted two-sided (0 < bid < ask < 1) | 8 [5-9] (23) | 6 [3-8] (40) | 4 [3-7] (35) | 2 [2-3] (35) | 0.58 | 0.88 | count, comparable across sources |
| strike gap between listed rungs, cents | 0.50 [0.50-0.50] (22) | 0.50 [0.50-0.50] (40) | 0.50 [0.50-0.50] (35) | 0.50 [0.50-0.50] (35) | 0.47 | 0.50 | ex ante |
| rungs with YES mid 5-95c | 4 [3-6] (23) | 2 [2-5] (40) | 2 [2-4] (35) | 1 [0-1] (35) | 0.60 | 0.96 | MECHANICAL |
| IQR width of the implied distribution (strike at mid 25c minus strike at mid 75c), cents | 1.2 [0.9-1.4] (14) | 0.5 [0.3-0.8] (39) | 0.5 [0.4-0.6] (24) | 0.3 [0.3-0.3] (24) | 0.49 | 0.86 | MECHANICAL |
| YES mid of the last rung with mid >= 50c (just in the money) | 61.0 [56.0-72.0] (18) | 81.8 [62.9-90.6] (40) | 82.0 [69.8-94.0] (27) | 92.8 [84.4-96.8] (24) | 0.45 | 0.27 | MECHANICAL |
| YES mid of the next rung up (first rung out of the money) | 31.7 [15.5-39.1] (18) | 17.5 [13.5-28.0] (40) | 27.0 [10.2-36.0] (27) | 2.8 [2.0-3.5] (24) | 0.48 | 0.97 | MECHANICAL |
| step in mid between those two rungs, points | 38.0 [23.9-45.6] (18) | 52.5 [39.2-76.2] (40) | 57.0 [43.2-66.8] (27) | 89.2 [80.6-93.6] (24) | 0.50 | 0.10 | MECHANICAL |
| strike gap between those two rungs, cents | 0.50 [0.50-0.50] (18) | 0.50 [0.50-0.50] (40) | 0.50 [0.50-0.50] (27) | 0.50 [0.50-0.50] (24) | 0.48 | 0.48 | ex ante |
| spread of the wider of the two money rungs, cents | 22.5 [8.0-71.2] (18) | 4.0 [2.8-4.0] (40) | 8.0 [3.0-35.0] (27) | 3.5 [2.0-8.2] (24) | 0.33 | 0.46 | ex ante quote |
| trailing 5-day range of the AAA settle prints D-5..D-1, cents a gallon | 6.1 [2.2-16.9] (19) | 7.4 [3.3-10.9] (40) | 5.4 [4.1-8.3] (35) | 10.2 [8.4-12.5] (35) | 0.54 | 0.31 | ex ante (prints are filed 2-14 h after each close) |
| yesterday's |change| in the print, cents | 1.27 [0.47-4.12] (21) | 1.82 [1.26-2.55] (40) | 1.30 [0.61-2.16] (35) | 2.48 [1.67-3.41] (35) | 0.64 | 0.40 | ex ante |
| yesterday's signed change in the print, cents | +1.27 [-0.03-+4.12] (21) | -1.34 [-2.02-+1.06] (40) | -1.06 [-1.87--0.35] (35) | -2.48 [-3.41--1.67] (35) | 0.52 | 0.77 | ex ante |
| market-implied change (50c strike minus yesterday's print), cents | +1.31 [-0.09-+4.12] (17) | -1.47 [-2.19-+0.95] (40) | -1.09 [-1.83--0.54] (27) | -2.46 [-3.20--1.47] (24) | 0.52 | 0.71 | ex ante quote |
| |today's change| in the print, cents | 1.39 [0.50-4.31] (22) | 1.82 [1.34-2.53] (40) | 1.22 [0.59-2.16] (35) | 2.58 [1.66-3.47] (34) | 0.62 | 0.37 | EX POST |
| forecast error: today's print minus the 50c strike, cents | -0.21 [-1.02-+0.01] (18) | +0.10 [-0.03-+0.20] (40) | -0.01 [-0.17-+0.12] (27) | -0.04 [-0.13-+0.08] (23) | 0.63 | 0.70 | EX POST |
| |forecast error|, cents | 0.29 [0.15-1.23] (18) | 0.16 [0.06-0.21] (40) | 0.15 [0.09-0.23] (27) | 0.11 [0.06-0.17] (23) | 0.48 | 0.57 | EX POST |

AUC = P(a random cell day has the larger value than a random day of the other group), ties half; 0.50 is no difference. No p-value is claimed: days are serially dependent (the price trends), the split points were chosen by looking, and this is one cell of 798.

### Table 7. How odd is the silence after 2026-11-27? (descriptive; the boundary was chosen by looking)

- The 42 days up to and including 2026-11-27: the cell exists on 21 of 42 events (50%).
- After it: 0 of 35 events (22 candle days, 13 recorded-book days).
- If days were independent at 50%, P(none of 35) = 2.9e-11. Days are NOT independent (one price path) and the boundary is post hoc: read it as 'not a gap of the kind the earlier months produced', nothing sharper.
- Longest run of consecutive no-cell days on or before 2026-11-27: 23 (candles, ending 2026-09-13). The current run since 2026-11-27 is 35 days.

### Table 8. The underlying and the market's forecast of it, by month (AAA settle prints, cents a gallon; EX POST, descriptive)

| month | events with a print and a 50c strike | mean change a day | mean abs change | sd of change | mean market-implied change | mean forecast error (print - 50c strike) | median abs forecast error | realised sd-equivalent (median abs error / 0.6745) | median IQR width, cents (n) | implied sd-equivalent (IQR / 1.349) | implied / realised |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Aug 22-31 | 10 | +0.06 | 0.57 | 0.69 | +0.54 | -0.47 | 0.21 | 0.31 | 1.0 (9) | 0.75 | 2.4 |
| Sep | 23 | +2.71 | 3.47 | 3.56 | +1.79 | -0.14 | 0.24 | 0.35 | 1.0 (20) | 0.77 | 2.2 |
| Oct | 27 | -0.33 | 1.04 | 1.21 | -0.39 | -0.01 | 0.19 | 0.29 | 0.5 (24) | 0.37 | 1.3 |
| Nov | 28 | -2.26 | 2.26 | 0.92 | -2.30 | +0.05 | 0.10 | 0.14 | 0.3 (27) | 0.25 | 1.7 |
| Dec 1-19 (candles) | 10 | -2.91 | 2.91 | 1.33 | -2.65 | -0.06 | 0.12 | 0.18 | 0.3 (10) | 0.21 | 1.2 |
| Dec 20-Jan 1 (books) | 10 | -1.68 | 1.76 | 1.31 | -1.69 | -0.02 | 0.15 | 0.22 | 0.3 (11) | 0.21 | 1.0 |

The sd-equivalents treat both distributions as normal and the 50c strike as interpolated between two adjacent rungs; with a 0.5c rung spacing and an IQR near 0.3c they are rough to about +-0.1c. They say which way the ratio moved, not its size.

### Table 9. The recorded books, one row per event (frame nearest 2 h; "in window" counts every frame 1.5-2.5 h out)

| event close day | frame h | frames in window | rungs listed | with volume | rungs mid 5-95c | money rungs: YES mid just in / first out (strike gap c, widest spread c) | any frame with a rung at 10-25c | ... at spread <= 5c |
|---|---|---|---|---|---|---|---|---|
| 2026-12-20 | 1.83 | 2 | 9 | 9 | 0 | n/a | no | no |
| 2026-12-21 | 2.13 | 2 | 7 | 7 | 0 | 96.0 / 1.5 (0.5, 2) | no | no |
| 2026-12-22 | 2.06 | 2 | 13 | 13 | 1 | 81.0 / 1.5 (0.5, 12) | no | no |
| 2026-12-23 | 2.00 | 1 | 13 | 13 | 1 | 76.5 / 2.5 (0.5, 11) | no | no |
| 2026-12-24 | 2.01 | 1 | 11 | 11 | 0 | 98.0 / 3.5 (0.5, 2) | no | no |
| 2026-12-25 | 2.00 | 1 | 13 | 13 | 1 | n/a | yes | no |
| 2026-12-26 | 2.02 | 2 | 21 | 12 | 1 | 91.5 / 3.5 (0.5, 7) | no | no |
| 2026-12-27 | 1.98 | 33 | 21 | 11 | 2 | 65.0 / 5.0 (0.5, 10) | no | no |
| 2026-12-28 | 1.98 | 32 | 21 | 12 | 1 | 67.0 / 2.5 (0.5, 24) | no | no |
| 2026-12-29 | 1.99 | 34 | 21 | 15 | 1 | 90.5 / 4.5 (0.5, 1) | no | no |
| 2026-12-30 | 1.98 | 18 | 21 | 12 | 0 | 97.5 / 4.0 (0.5, 2) | no | no |
| 2026-12-31 | 1.98 | 16 | 21 | 9 | 1 | 93.0 / 2.5 (0.5, 4) | no | no |
| 2027-01-01 | 1.99 | 33 | 21 | 9 | 0 | 98.0 / 1.5 (0.5, 2) | no | no |

### Table 10. Every quoted rung-observation on the recorded books in the 1.5-2.5 h window (177 frames, 13 events)

| YES mid bin | rung-observations | at spread <= 5c | median spread c |
|---|---|---|---|
| 0-5c | 236 | 236 | 1.0 |
| 5-10c | 41 | 41 | 1.0 |
| 10-25c | 1 | 0 | 22.0 |
| 25-50c | 0 | 0 | n/a |
| 50-75c | 68 | 5 | 15.0 |
| 75-90c | 14 | 3 | 12.0 |
| 90-95c | 38 | 34 | 1.0 |
| 95-100c | 151 | 151 | 1.0 |

### Table 11. The diesel perp (KXDIESELFUTURE) and the days it covers

Perp candles held: 331 hourly rows from 2026-12-10 16:00 to 2026-12-31 22:00 (UTC, candle end times). The perp tracks wholesale ULSD in dollars a gallon, not the AAA retail price the ladder settles on.

Events with a trailing 5-day perp range (>= 48 candles in the 120 h before the frame): 16, from 2026-12-15 to 2027-01-01. Cell days among them: 0. Cell days in the whole sample: 40, the last on 2026-11-27.

| close day | source | trailing 5-day perp range, % of last close | trailing 5-day range of the AAA prints, c a gal | cell exists |
|---|---|---|---|---|
| 2026-12-15 | candles | 8.74 | 13.5 | no |
| 2026-12-16 | candles | 7.33 | 12.1 | no |
| 2026-12-17 | candles | 6.53 | 11.6 | no |
| 2026-12-18 | candles | 8.53 | 12.9 | no |
| 2026-12-19 | candles | 8.71 | 9.4 | no |
| 2026-12-20 | books | 8.71 | 13.8 | no |
| 2026-12-21 | books | 8.72 | 13.1 | no |
| 2026-12-22 | books | 3.41 | 12.6 | no |
| 2026-12-23 | books | 5.01 | 12.8 | no |
| 2026-12-24 | books | 6.02 | 7.4 | no |
| 2026-12-25 | books | 9.63 | 6.8 | no |
| 2026-12-26 | books | 9.63 | 4.8 | no |
| 2026-12-27 | books | 9.63 | 6.9 | no |
| 2026-12-30 | books | 5.54 | 6.5 | no |
| 2026-12-31 | books | 8.20 | 4.6 | no |
| 2027-01-01 | books | 7.98 | 3.5 | no |

Perp range over those 16 no-cell days: median 8.37%. With no cell day inside the perp's coverage there is no contrast to draw: the perp cannot say why the cell existed.

### Table 12. Cell days by the direction of the price the day before (ex ante cut; one cut, descriptive)

| yesterday's change in the AAA print | cell days | mean net c | YES hit rate of the rungs |
|---|---|---|---|
| fell (< -0.5c) | 24 | +12.9 | 0.0% |
| flat (-0.5..+0.5c) | 3 | +12.2 | 0.0% |
| rose (> +0.5c) | 13 | +5.3 | 7.7% |
| unknown | 0 | n/a | n/a |

### Table 13. Calibration of EVERY quoted rung at the frame nearest 1.98 h, by YES-mid bin and period (descriptive; rungs of one event are nested, so n overstates the evidence)

| YES mid bin | before 2026-09-14: rungs / events / mean mid / YES hit | 2026-09-14 to 2026-11-27: rungs / events / mean mid / YES hit | after 2026-11-27: rungs / events / mean mid / YES hit |
|---|---|---|---|
| 0-5c | 23 / 12 / 2.3c / 4.3% | 86 / 57 / 2.2c / 0.0% | 37 / 28 / 2.4c / 2.7% |
| 5-10c | 4 / 4 / 7.1c / 0.0% | 28 / 27 / 7.0c / 0.0% | 1 / 1 / 5.0c / 0.0% |
| 10-25c | 13 / 10 / 14.2c / 23.1% | 55 / 49 / 15.8c / 3.6% | 1 / 1 / 24.0c / 100.0% |
| 25-50c | 17 / 13 / 37.1c / 11.8% | 36 / 29 / 35.6c / 16.7% | 1 / 1 / 33.5c / 0.0% |
| 50-75c | 29 / 20 / 63.8c / 55.2% | 43 / 33 / 63.8c / 69.8% | 4 / 4 / 67.6c / 75.0% |
| 75-90c | 21 / 14 / 81.5c / 76.2% | 43 / 36 / 83.5c / 88.4% | 6 / 6 / 83.3c / 83.3% |
| 90-95c | 13 / 12 / 92.7c / 100.0% | 24 / 23 / 92.0c / 100.0% | 7 / 7 / 92.2c / 100.0% |
| 95-100c | 40 / 19 / 97.1c / 97.5% | 80 / 47 / 97.4c / 98.8% | 27 / 20 / 97.8c / 100.0% |

### Table 14. EXISTENCE of a rung at YES mid 10-25c with spread <= 5c at other horizons (counts of events only; no P&L is read and no new cell is proposed)

Periods by close day: inside = 2026-09-14 to 2026-11-27 (candles), after = later than 2026-11-27 (candles and books, frame nearest the horizon within +-0.5 h).

| hours before the close | inside: events with the rung / events | after, candles | after, books |
|---|---|---|---|
| 0.98 | 25 / 75 | 1 / 22 | 0 / 13 |
| 1.98 | 40 / 75 | 0 / 22 | 0 / 13 |
| 2.98 | 40 / 75 | 4 / 22 | 0 / 13 |
| 5.98 | 39 / 75 | 7 / 22 | 4 / 12 |

### Table 15. Arithmetic for the kill line (binomial, days treated as independent; they are not, droughts cluster (the first 23 days had no cell), so these probabilities UNDERSTATE how often a live cell goes dry)

Existence rate inside the cell's life (2026-09-14 to 2026-11-27): 40 of 75 = 53%. Since: 0 of 35.

| a daily existence rate of | P(0 qualifying days in the next 30 close days) | P(fewer than 5 in the next 60) | close days to collect the board's 20 days (20 / rate) |
|---|---|---|---|
| 53% | 1.18e-10 | 1.22e-14 | 38 |
| 25% | 0.000179 | 0.000239 | 80 |
| 10% | 0.0424 | 0.271 | 200 |
| 5% | 0.215 | 0.82 | 400 |

If the cell returns: P(2 or more YES hits among its first 15 rungs) = 0.053 at the in-sample hit rate 2.5%, 0.688 if the rungs hit at their mean mid 15.2% (no edge). Each YES hit costs about 85c, against about +13c for each day that does not hit: 1 hit erases 6-7 winning days.
