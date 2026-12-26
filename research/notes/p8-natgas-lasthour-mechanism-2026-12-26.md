# Why is the KXNATGASD 10-25c NO cell confined to the last hour? (P8 quant, 2026-12-26)

Read-only on `data/`; no Kalshi account tool, no order, no engine/fund/config edit. Script `p8-natgas-lasthour-mechanism-2026-12-26.py`, output
`p8-natgas-lasthour-mechanism-2026-12-26.out.txt` (two runs compared byte for byte: identical; run it from the repo root,
`python3 research/notes/p8-natgas-lasthour-mechanism-2026-12-26.py`). Its section 0 asserts that it reproduces `scripts/cell.py` event by event
(37 events, +12.33c, t 12.81, 1 losing, worst -19.8c) before anything else is computed. Numbers below are quoted from the `.out.txt`; the LOOK
numbers are its table numbers.

Data: Kalshi's hourly candles (`ts` = END of the hour, closing bid/ask, sizes unknown), 2026-09-17 to 12-17 closes, plus the engine's recorded frames
(12-19 on, real sizes, three KXNATGASD closes that matter here: 12-22, 12-23, 12-24) and the perp hourly candles (`KXHHGASFUTURE`, 11-26 to 12-24,
price x10 = $/MMBtu).

## Answer in five lines
1. **A timestamp, alignment or DST artefact: does not survive.** 2. **"The outcome is already public at 4 PM": the premise is wrong** (the rule is the
5:00 PM one-minute candle, not the 2:30 PM settle). 3. **What the data do support is a width error:** at 4 PM the ladder is about 1.6-1.8x too wide
for the move that follows (sd of the standardised miss 0.62, p 5e-4; 0 of 38 events moved up by more than one ladder sigma against 6 expected), the
last two hours of the day are the quietest of the day in the perp (0.44x), and the 10-25c rungs are the ones whose price a width error moves most.
4. **A timing-free longshot premium exists (2-5c) but it is the size of the taker's costs;** it is not the 12c. 5. **The t of 12.8 overstates the
evidence:** the honest unit is "1 loss in 37", p about 0.001 against a calibrated ladder, lower 95% edge bound about +1c, and that is before the 652-test
scan that found the cell.

## Every look taken
In the script: the 29 tables listed at the end of the `.out.txt` (LOOK 1-29: 48 bucket x horizon cells, 12 hourly cells, 36 series x horizon x side
cells, 24 width cells, the rest single tests). Before the script, in scratch code I did not keep (so they are not reproducible byte for byte, but each
was re-run inside the script): close times of every KXNATGASD event; the first version of the ladder-width table on six series (loose fit); the perp
hour-of-day table; the print-minus-perp table; dumps of the 12-22, 12-23 and 12-24 recorded ladders every 30 minutes for the last three hours (which is
how I found the 500-lot quotes and the thinning bids). On top of that the cell came out of a 652-test scan and 12 variants (the Head of Engineering's
count). Nothing here is corrected for any of that.

## (1) Timestamp, alignment, DST: not the source
- Every one of the 54 KXNATGASD events (49 candle, 5 recorded) closes at **17:00 America/New_York** (24 EDT, 30 EST); `close == exp` on all 5,680
  history rungs (LOOK 2). The rule text says "EST" all year, the clock follows the daylight-saving change. No candle frame is stamped after any close
  (0), and the frame the cell takes is exactly 1.000 h before the close in all 49 events (LOOK 2).
- The candle stamp is the END of the hour, at one-hour resolution. The ladder centre's hourly change against the perp's hourly change (candles also
  stamped at the end): correlation **+0.90 at lag 0**, -0.06 at -1 h, +0.03 at +1 h, +0.27 / +0.25 at -2 / +2 h (150 pairs, 11-26 to 12-17;
  LOOK 5). If the stamps were period starts the peak would sit at +1. At h=1 only 35% of rungs are priced outside 5-95c and the Brier score is 0.074;
  a quote taken a minute before the close would be 100% decided (LOOK 3). The check at h=0 is empty (only 7 rungs have a usable candle stamped at the
  close), so I do not use it.
- **DST split of the cell (LOOK 6):** EDT closes (21:00Z) 20 events, +12.28c, 0 losing; EST closes (22:00Z) 17 events, +12.38c, 1 losing. Same size on
  both clocks.
- What I could not do: the candle ids and the recorded ids do not overlap (no id in common between 9,756 candle ids and 247 recorded ids, LOOK 4), so the candle clock cannot be checked against a
  second real clock, and a shift inside the hour is invisible. On the three recorded closes the cell is +14.6c and +18.9c (two events with a band rung),
  in line, but that is n = 2.

## (2) The settlement source, and whether anyone knows the answer at 4 PM: premise wrong
- Rule on file (LOOK 7): "the close price of the 1-minute candlestick for natural gas on December 28, 2026 at 5:00 PM EST is above 3.145
  USD/MMBtu." It is **not** Henry Hub spot (EIA) and **not** the NYMEX 2:30 PM settlement. The price that decides it does not exist at 4 PM ET; the
  ladder cannot be "stale on a number that is already public". The venue's settle row is 61-101 minutes after the close (median 71; one 70-hour
  outlier on 11-30), so it never helps a trader.
- What the data do show is that the last two hours are quiet. Perp hourly mean |return| (LOOK 8, 18 sessions, all EST): 7 AM-3 PM ET 63bp; the hour
  3-4 PM ET 28.0bp; the hour 4-5 PM ET 27.9bp (ratio 0.44 for each); 5-6 PM 8.7bp. This is the same fact LADDERFAIR-111/-320 reported for crude.
- The ladder prices the last hour but not the whole of the quiet. Ladder-implied hourly sigma (increment of ladder variance between horizons, LOOK 11):
  $0.0224 (the 2-3 PM hour), $0.0145 (3-4 PM), $0.0141 (4-5 PM). Realised, from the print's miss against the centre (median |print - centre| / 0.6745):
  $0.0268, $0.0171, **$0.0077**. So the ladder gets 2-3 PM and 3-4 PM about right and over-prices the 4-5 PM hour by about 1.8x in sigma
  (3.4x in variance). Caveat: the perp says 3-4 PM and 4-5 PM are equally quiet (28bp both), and the print-based estimate of the last hour is the
  noisier of the two (n 38; sigma error about 15%). I report both and do not choose.
- Not what I was asked, but it matters: the perp is a poor anchor for the print. Print minus perp (4 PM) over 11 events: mean -0.065, sd **0.135**,
  range -0.254 to +0.103 (LOOK 9); on the three recorded days the perp sat +0.06 to +0.08 above the print (LOOK 10). The basis moves about 9x the ladder's
  own sigma ($0.0141), so the perp's price says nothing about how far a strike is; only its change does.

## (3) Width of the ladder against the move that followed
This is the central table (LOOK 11; probit fit of the ladder's mids, 10-90c, spread at most 5c, at least 4 rungs; z = (print - centre) / ladder sigma;
a diagnostic that uses the same event's print, never a trading input).

| hours to close | events | mean z | sd z (1.00 = calibrated) | p that sum of z^2 is this low |
|---|---|---|---|---|
| 1 | 38 | -0.15 | **0.62** | 4.8e-4 |
| 2 | 41 | +0.05 | 0.90 | 0.20 |
| 3 | 42 | +0.06 | 0.89 | 0.17 |
| 4 | 41 | +0.08 | 0.76 | 0.015 |
| 6 | 42 | +0.23 | 0.82 | 0.09 |
| 12 | 29 | +0.34 | 1.01 | 0.71 |

- Loose fit (mid 3-97c, spread at most 8c): 0.57 / 0.78 / 0.77 at 1 / 2 / 3 h (LOOK 12). The 37 cell events alone: 0.55.
- **Sign of the miss at h=1 (LOOK 13):** 0 of 38 events ended more than +1 ladder sigma above the 4 PM centre (6.0 expected; P = 0.0014 if the ladder
  were calibrated; P = 0.12 if the ladder is shrunk to sd 0.62, which expects 2.0). 4 ended below -1 (6.0 / 2.0). So the drought is on the upside, but
  at this n it is not told apart from a symmetric 0.6 width error.
- **Walk-forward (LOOK 14; k = sd z of earlier events whose print was filed before the frame; >= 10 earlier events, so 27 events at h=1):**

| h | side | rungs | adverse outcomes | expected if ladder fair | expected if width shrunk (k) | observed net | net if ladder fair | net if shrunk | k |
|---|---|---|---|---|---|---|---|---|---|
| 1 | cell NO 10-25 | 53 | 1 | 8.5 | 3.3 | +12.19c | -2.71c | +7.19c | 0.63 |
| 1 | mirror YES 75-90 | 52 | 6 | 8.5 | 3.4 | +1.84c | -2.51c | +7.48c | 0.63 |
| 2 | cell | 89 | 7 | 13.9 | 13.0 | +6.92c | -2.40c | -1.43c | 0.95 |
| 2 | mirror | 84 | 7 | 13.4 | 12.4 | +4.90c | -2.49c | -1.53c | 0.95 |
| 3 | cell | 147 | 16 | 24.0 | 24.3 | +2.90c | -2.52c | -2.92c | 1.03 |
| 3 | mirror | 130 | 11 | 20.9 | 21.3 | +4.67c | -2.67c | -3.06c | 1.03 |

  Reading: at h=1 the width model, estimated only from earlier days, predicts a cell gain of +7c where a calibrated ladder predicts -2.7c, so most of the
  12c is what a width error predicts. The cell then beats the model by 5c (1 adverse outcome against 3.3). The mirror is the weak point of the story
  (observed +1.8c against +7.5c predicted, 6 adverse outcomes against 3.4; rung level, and nested rungs make the real spread wider): it fits a one-sided
  explanation better than a pure width error, but at 27 events I cannot call it. At h=2 and h=3 **both sides pay in this subsample** while the headline
  cells (all events) are +2.3c / -4.0c: the profile across hours is noisy, which brings me to the claim "confined to the last hour".
- **"Confined to the last hour" is overstated.** Same events, h=1 minus h=2: +4.55c, **t +1.32** (35 events; LOOK 20). The eleven other hourly cells
  (h = 2..12, LOOK 19) average -0.41c with sd 4.27c, so h=1 is 3.0 sd above them (cells share events; indicative only). Brent decays smoothly rather
  than switching off (+10.4 / +6.9 / +5.6c at 1 / 2 / 3 h, LOOK 26) with sd z 0.52 / 0.59 / 0.63 (LOOK 27). What the data support is "strongest in the
  last hour, with the sharpest cut on natgas", not "only in the last hour".

## (4) Favourite/longshot premium unrelated to timing: a small standing component, not the 12c
LOOK 17-18: hit rate minus mean mid, by bucket and horizon. For the four other 5 PM ladders pooled (Brent, gold, silver, copper), the **75-90c bucket
is underpriced by +3.6 / +3.2 / +3.9 / +3.5c at 1 / 2 / 3 / 6 h** (the same at every horizon: a timing-free favourite premium, worth +1.7 / +1.4 / +2.0 /
+1.7c to a taker after fees); the 10-25c bucket is overpriced by -9.0 / -3.1 / -1.9 / -6.1c (fade pays +7.1 / +1.1 / 0.0 / +4.2c). Natgas: 75-90c
+3.2 / +3.3 / +5.1 / +11.5c; 10-25c -14.4 / -4.7 / +0.5 / -2.3c (fade +11.9 / +2.4 / -3.0 / -0.2c). So a standing 2-5c longshot/favourite component
exists, of about the size of a taker's fee and spread, and the natgas 10-25c cell at h=1 is 10c beyond it. Natgas at h=1 also pays in the **25-50c**
bucket (hit 0.21 against a mid of 36.8c, fade +12.9c), the same upper side, which is what a width error predicts and a pure longshot story does not.

## (5) Fewer than 37 independent bets? Close to 37, but the evidence is a count, not a t
- LOOK 22: 37 events on 37 different close days (one natgas event a day, so no same-day clustering inside the series); 73 rungs nested in them (19 events
  with 2 rungs, 7 with 3, 1 with 4, 10 with 1); one event is the entire loss column (11-12: print 3.684, the 3.68 rung, 0.4c through the strike).
- LOOK 23: month Sep +13.6c (6 events), Oct +11.7c (14), Nov +11.2c (12, the one loss), Dec +15.3c (5); Monday closes +13.4c (9), Tue-Thu +12.0c (28).
  Lag-1 autocorrelation of z at h=1: -0.23 (s.e. 0.16): no clustering in time (LOOK 25). One season, one regime (a gas price that rose from 3.0 to
  3.7 and fell back), which I cannot split further.
- **LOOK 24, the honest unit:** with a calibrated ladder and nested rungs coupled through one uniform, 200,000 draws of the same 37 events give a mean
  net of -2.55c and 6.95 losing events on average. P(mean net >= +12.33c) = **0.00084**; P(losing events <= 1) = **0.0043**. The scan's own Bonferroni
  line is 0.05/652 = 7.7e-5, which this does not reach. Clopper-Pearson 95% upper bound on the per-event loss rate: **12.2%**. A winning event earns
  +13.2c, an event on which every rung hits loses about **-86.7c** (the one observed loss lost -19.8c only because 1 of its 3 rungs hit). The break-even
  loss rate is 13.2%, so **at the upper confidence bound the edge is +1.0c**; at the observed rate with full-size losses it is +10.5c.
  A "t of 12.8" on a payoff that is almost constant is not the evidence; this is.

## Mirror and other series (LOOK 26, 27)
| series | cell NO 10-25c at h = 1 | mirror YES 75-90c | sd z at 1 / 2 / 3 / 6 h (loose fit) |
|---|---|---|---|
| KXNATGASD | +12.33c, t 12.8, 1 lost of 37 | +2.34c, t 0.46, 5 lost of 39 | 0.57 / 0.78 / 0.77 / 0.75 |
| KXBRENTD | +10.37c, t 3.06, 1 of 30 | +4.82c, t 0.74 | 0.52 / 0.59 / 0.63 / 0.89 |
| KXGOLDD | +6.61c, t 1.19 | +0.51c | n 6 at h=1; 1.10 / 1.08 / 0.92 |
| KXSILVERD | +6.12c, t 1.02 | -1.81c | n 5 at h=1; 1.25 / 1.08 / 0.90 |
| KXCOPPERD | +3.29c, t 0.44 | +2.09c | n 9 at h=1 (0.54); 0.75 / 0.89 / 0.70 |
| KXWTI (2:30 PM close) | -1.05c, t -0.15 | -0.43c | 0.83 / 0.86 / 0.99 / 0.93 |

The story is consistent where the ladders are testable: natgas, Brent and copper are too wide at every horizon up to 6 h, most at the last; gold and
silver are calibrated at 2 h and beyond but their ladders have fewer than 4 quoted rungs at h=1 (n 5-6), so the last hour cannot be tested for them;
WTI, whose clock ends at 2:30 PM ET, shows neither. The cell has the right sign on all five 5 PM series (5 of 5), only natgas and Brent are clearly
positive. Brent's mirror is also positive (+4.8c), which is what a width error predicts and natgas's is not.

## Is it a mispricing a post-only NO bid could earn? Probably not as a maker; as a taker it is the cell's +12c, unproven
- The quote is there in size to a **taker**: on the three recorded closes the YES bid on the in-band rungs is 500 contracts at 0.12-0.23 (LOOK 29;
  500 is a standing quote size, not a one-off). The cell's net on those recorded days is +14.6c and +18.9c, n = 2.
- A **post-only NO bid** sits one tick inside the spread, as a YES ask at the bid + 1c, and is filled only by YES buyers. LOOK 28: in the final hour the
  YES price on these rungs does not rise, it falls: median last trade **0.01** against a median 4 PM bid of 0.13, with the last trade below the 4 PM bid on
  71 of 73 rungs, and median 1,872 contracts traded per rung in that hour. Proxy fill (last trade of the hour at or above my ask; candles carry no high
  or queue, so this is a loose proxy): **1 of 73 rungs, and that one is the losing rung (-77c)**; the 72 that did not print up paid +13.2c to a taker.
  That is adverse selection in its plainest form: the maker fills where the rung is going to pay. I cannot measure the real fill rate from candles.
  `p8-lasthour-maker-fillsim-2026-12-26.md` (another P8 quant's note, replaying the bot on recorded books) is the right place for the queue question.
- Also at 4 PM: only 37% of the rungs asked at 10-30c still have a YES bid (63% have none) against 14% at 6 h (LOOK 16); the rungs without a bid
  never won in any horizon (0 of 576), so the ask on them is a placeholder, not a probability, and the cell is the 37% that keep a bid. That is
  tradable at 4 PM (no look-ahead) but it shows how thin the book becomes.

## The single most important caveat
**The evidence is 36 winning events and 1 losing event on one ladder in one season, not a t of 12.8.** At the 95% upper bound the loss rate (12.2%)
is within a hair of break-even (13.2%) once a loss takes every rung (-87c, not the -19.8c that happened), the cell was picked from a 652-test scan, and
what supports it beyond the count is a mechanism (a last hour 0.44x as volatile as the day; a ladder 1.6-1.8x too wide for it) that I can show on the
ladder's own prints but not isolate from the perp, whose basis to the print wanders ten times the ladder's sigma. It looks like a real width
mispricing for a taker, not an artefact of timestamps, DST or the settlement clock; it is not shown to be earnable by a post-only bid.

## What would settle it
- 20 more closes (the recorded frames have 4 so far). Pre-register: the loss rate on the cell stays below 13% and the h=1 sd z stays below 0.8.
- Candle highs and lows, or the recorded tape, for the maker fill question; the fill model needs the YES-ask path, not the last print.
- Find the print's source. If it is a feed with its own last-hour dynamics (the perp basis wandering -0.25 to +0.10 says it is not the same series as
  `KXHHGASFUTURE`), the quiet hour might be a property of the feed, which changes how far it can be trusted.
