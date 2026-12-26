# P6 centre lean: drift and short-delta exposure, not a measured mispricing (blind re-test, 2026-12-26)

Role: Quant P6 (blind re-test; own code). Script `research/notes/code/p6_centre_lean_blind_2026-12-26.py`, output
`research/notes/p6_centre_lean_blind_2026-12-26.out.txt` (deterministic; two runs identical). Read-only on `data/`
through `engine.panel`. Did not use `scripts/cell.py` or `p6_hist_pit*.py` as the engine (fee checked against
`engine.fees`: 0 mismatches over 99 prices; result == (print > strike) on all 3,629 scored rung-observations).

**Data and caveats.** KXGOLDD and KXSILVERD 2026-08-24..12-24, 71 close days each (70 and 71 with a usable 8 h
ladder). Ladder quotes are Kalshi's HOURLY CLOSING bid/ask (candles) to 12-19 and the engine's 30-minute recorded
frames after; for the candle part the displayed SIZE IS UNKNOWN (0), so a taker fill at the touch is an assumption and
nothing here says what size could be had. Only 8 of the ~140 scored events come from recorded frames. Perp hourly
closes (`panel.perp_candles`) start 2026-10-27 for gold and 2026-11-26 for silver and copper, 2026-10-14 for WTI, so the
perp comparison covers 33 gold, 16 silver, 45 WTI and 16 copper close days at 8 h (fewer at 24 h). Perp units were
converted by a fixed power of ten (gold /1000, silver /10, WTI /100, copper /1) and checked against the print at the
close (ln print/perp: gold -3 bp, silver -1 bp, copper -3 bp, WTI +35 bp, the last a contract-month basis the WTI
ladder also carries). Mon-Thu closes only. Y below means ln(print/reference) in bp; negative = reference ABOVE the print.

## 1. Model-free drift test (close-day clusters; mean, sd, t)

| | h | n | Y vs ladder median (interp) | Y vs perp | metal's own move ref->print (no basis) | ladder centre vs perp spot |
|---|---|---|---|---|---|---|
| gold, all days | 8 | 70 | -18.2 bp (sd 90, t -1.68) | | | |
| gold, perp days | 8 | 33 | -18.3 (t -0.94) | -20.3 (t -1.04) | **-16.6 (t -0.84)** | **-2.0 (t -1.46)** |
| gold, all days | 24 | 69 | -25.0 (sd 156, t -1.33) | | | |
| gold, perp days | 24 | 33 | -21.2 (t -0.68) | -20.1 (t -0.65) | -16.8 (t -0.55) | +1.2 (t +0.72) |
| silver, all days | 8 | 71 | -23.7 (sd 166, t -1.20) | | | |
| silver, perp days | 8 | 16 | -13.1 (t -0.27) | -20.0 (t -0.41) | -16.5 (t -0.34) | -6.8 (t -1.11) |
| silver, all days | 24 | 70 | -53.9 (sd 287, t -1.57) | | | |
| gold+silver pooled (day mean) | 8 / 24 | 71 / 70 | **-21.1 (t -1.43) / -40.7 (t -1.57)** | | | |

The claim as stated (about 25 bp at 8 h, 44 bp at 24 h, t about -1.8) is reproduced in size by the pooled row, with
t of -1.4 and -1.6 (lognormal-fit centre: -19.4 and -34.7, t -1.3). It is not significant on its own.

**What the lean is made of.** On gold, ln(print/ladder median) at 8 h = -18 bp splits into the ladder centre vs perp
spot (-2 bp: the ladder is centred ON the spot, if anything a hair below it) plus the metal's own fall between the
reference time and the print (-16.6 bp). At 24 h the exact, basis-free reference is the previous day's print (same
Pyth feed): gold printed -25.6 bp lower than the day before on the 50 days that have a previous close (t -1.13), the
ladder centre sat +1.7 bp above that previous print (it prices ~no drift), and the Y against the ladder on the same
days is -27.3 bp. Silver: -59.8 bp realised, ladder +1.5 bp, Y -61.3. So the ladder centre is where spot was; what
makes it "above the print" is that these metals fell on average over the sample (gold 4,651 on 08-24 to 3,637 on
12-24; silver 69.0 to 42.6).

**Is the fall just the metal's average drift?** Mean 8 h log return of the same perp candles over every window of
the same span: gold all-hours -7.0 bp (t -1.09, 58 start-date clusters), intra-week Mon-Thu windows -12.5 bp (t -1.30);
close-day windows -16.6. Close-day minus all-hours -9.6 bp (se about 21, t -0.46); minus intra-week -4.1 (t -0.18). So
gold's move before the close is no larger than what ordinary windows did, within noise: the "excess lean" over all-hours
drift is +11 bp at 8 h and +3 bp at 24 h (all-hours) / +6 and +2 bp (intra-week), both far inside their standard
errors (about 20 to 35 bp). At 24 h the all-hours 24 h window drift is -18.3 bp against a lean of +21 bp: drift
explains about nine tenths. Silver (16 days) is too short to say anything either way (excess +16 / +3 bp at 8 h, se about
50). The test cannot show that the lean is zero; it shows the lean is not distinguishable from the drift, and that the
drift itself has the same t (-1.1 to -1.6) as the lean.

## 2. NO on YES-mid 10-25c, rescored from first principles
One observation per rung at the newest frame within +-30 min of the horizon, NO bought at 1 - YES bid, taker fee
ceil(0.07*100*p(1-p)) per 100-lot, held to settlement from outcomes, rungs -> event -> close day (gold and silver of a
day averaged). Mean price paid 84c, hit rate 0.89 to 0.91.

| h | gold net (t) | silver net (t) | **gold+silver pooled by day** | losing days | first half | second half |
|---|---|---|---|---|---|---|
| 6 | +6.57c (2.15) | +5.58c (1.66) | **+6.12c, sd 25.3, t +2.03, n 71** | 10/71 | +8.94c (t 2.75) | +3.37c (t 0.67) |
| 7 | +3.08c (0.85) | +5.03c (1.48) | **+4.16c, t +1.29** | 13/71 | +2.96c (0.59) | +5.34c (1.30) |
| 8 | +6.44c (2.09) | +0.68c (0.17) | **+3.65c, t +1.17** | 13/71 | +3.41c (0.80) | +3.88c (0.85) |

Context at other horizons (same code): 4 h -2.21c (t -0.52), 5 h +1.40c (t +0.39). Gross (pre-fee) at 6 h is +7.04c, fee
0.93c. Mirror cell YES 75-90c at the ask: 6 h +3.14c (t +0.96), 7 h -1.55c, 8 h -3.10c. I do NOT reproduce the note's
6 h +7.34c, t 2.65 (67 days); I get +6.1c, t 2.03 on 71 days, probably a different pooling or filter. The one horizon
that reaches t 2 is 6 h, out of five horizons shown and decaying across halves; the next horizons are not
distinguishable from zero and the hit-rate gain is bought with a left tail: these are tail-risk trades (price 84c to
win 16c).

## 3. Conditioning on the day's move: the cell is a short-delta position
Move proxies: P8 = ln(print/perp 8 h before) (perp days only, 49 metal-days), PP24 = ln(print/previous print) (full sample,
exact, 102), SURP = outcome relative to the ladder (mechanical: shown only for completeness, its splits and intercept
prove nothing). Cell horizon 6 h, gold+silver:

| split on the metal's own move | P8 | PP24 |
|---|---|---|
| above-median days (up days) | **-11.7c** (n 16) | +0.6c (n 29) |
| below-median days (down days) | +15.6c (n 19, sd 2) | +10.2c (n 30, t 2.8) |
| move >= 0 (up or flat) | **-11.7c (n 15, t -1.1)** | +0.6c (n 29, t 0.10) |
| move < 0 | +15.5c | +10.4c (t 3.0) |
| OLS slope | -8.9c per +100 bp (t -2.1) | -1.6c per 100 bp (t -1.6) |
| OLS intercept (net at zero move) | **+0.2c (t 0.03)** | +3.9c (t 0.95) |

Quartiles of the 8 h perp move (h = 6, 49 metal-days): Q1 (-200 bp) +15.4c, Q2 (-42) +15.7c, Q3 (+23) +2.7c, Q4 (+126)
-23.6c. At 7 h and 8 h the picture is the same: up or flat days -10c / -13c (P8), PP24 -8.8c / -13.1c; intercepts -3.2c to
+3.9c, none significant. The cell collects about +15c on every day the metal does not rise by roughly a rung and gives
back -12c to -24c on up days; its average is positive here because gold and silver fell. It does not pay on up or
flat days (P8) or only at zero (PP24, 6 h), and its P&L at a zero move is not distinguishable from 0.

## 4. Placebo, same code, KXWTI and KXCOPPERD
Cell NO 10-25c, WTI+copper pooled by day (88 days): 6 h **-3.48c** (t -1.05), 7 h -1.96c, 8 h -0.76c (t -0.29). WTI -5.0c,
-3.9c, -4.2c (first half -12.8c to -11.3c, second +2.6c to +6.1c); copper -0.95c, +0.30c, +1.98c. Mirror YES 75-90: -0.15c,
-1.90c, +0.04c. Same exposure shape: placebo up-or-flat days -7.5c to -19.4c, down days +4c to +15c. Centre lean on the placebos
(Y vs ladder median): WTI -0.7 bp (8 h, t -0.03), -14.6 bp (24 h, t -0.49); copper +6.8 bp (8 h, t +0.66), -31.4 bp (24 h, t -1.35).
WTI did not drift down (+19.9 bp a day print to print, t 0.58) and NO lost 4c to 5c: the gold/silver profit shows up
where the underlying fell and not where it rose, which is what exposure predicts.

## 5. Variations looked at
208 statistics are printed in the output (the stat, OLS and quartile lines). Design fixed before looking: band
10-25c and horizons 6/7/8 from the claim; drift horizons 8 and 24; two centre definitions (interpolated, lognormal
fit), both shown; two drift comparators (all-hours, Mon-Thu); mirror band 75-90c; horizon profile 4 and 5 added for
context; three move proxies x two splits (median, sign) x three horizons x OLS, all shown. Nothing was tuned to a result;
no parameter was changed after a run (an arithmetic units bug in the all-hours difference lines was fixed after the first
run, and pooled gold+silver lines, an outcome-vs-print consistency check and a SURP warning label were added, none of which
changes any other number). No multiple-comparison correction is applied to the t's quoted: across the five horizons
the one at t 2.03 is about p 0.04 two-sided, about 0.2 after five looks.

## Verdict
**Drift/exposure; a one-sided centre lean is unproven.** (a) The ladder centre sits on the perp spot (gold -2 bp at 8 h,
+1 bp at 24 h) and on the previous print (+1.7 bp); the gap to the print is the metal's own fall, which is as large as
the all-hours average fall within noise (close-day move minus all-hours -9.6 bp, t -0.5). (b) The NO 10-25c cell is a
short upside position: +15c on down days, -12c on up or flat days (P8), ~0 at a zero move, with its average driven by a
falling sample; the same code on WTI and copper, which did not fall, is negative or zero. (c) The only horizon with t about
2 (6 h) fades across halves, 4 h and 5 h are nil, and the 7 and 8 h cells are not distinguishable from zero.
None of this proves the lean is zero: the standard errors are 15-35 bp and the sample is one down-trending
4-month stretch.

**What would change it:** (1) a rising or flat stretch of the metals (or the same cell on up-drift days out of sample)
in which the lean persists with the same sign: a drift cannot do that; (2) 60+ more close days with perp references
(silver and copper have 16) so the excess over all-hours drift has a standard error under 10 bp; (3) recorded books with
size at the quote (the candle quotes have none); (4) a delta-hedged version (NO plus a small perp long sized by the rung's
delta) that still pays net of the fee and the perp cost.

## Surprises not explained
- Copper's ladder centre is BELOW the perp by 12-14 bp at both horizons (t -3.0, -6.4 at 8 h and 24 h; 16 and 8 days)
  and 14 bp below the previous print at 24 h (t -7.9, 40 days) while the print vs perp basis is only -3 bp. Not a
  drift: a feed or perp-basis feature I could not identify.
- The WTI ladder centre is +36 bp above the perp at 8 h and the print is +35 bp above the perp at the close: the ladder knows the
  contract-month basis, so a "centre above the perp" there is the basis, not the lean.
- I get +6.1c, t 2.03 at 6 h where the note has +7.34c, t 2.65 on 67 days; reason not established.
