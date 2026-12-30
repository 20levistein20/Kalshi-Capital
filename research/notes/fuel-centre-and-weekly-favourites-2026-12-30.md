# Two things the Fable audit measured before choosing its improvement (2026-12-30 13:00Z)

Paper only, read-only (`engine.panel`: Kalshi history candles, recorded frames, settlement prints). No bot, no seat.

## 1. A forecast of the AAA print does not beat the weekly ladder's own centre

Script and output: `code/fable_fuel_centre_vs_momentum.py` / `.out.txt` (about 20 s).

Why look: KXAAAGASW and KXAAAGASM were 45.5% of the venue's commodity contracts in the 24 h to 12:36Z, the fund has no
feed for the AAA number, and the daily print is very smooth: on 130 daily prints (08-22 to 12-29) the daily change has
a lag-1 autocorrelation of 0.73 (gasoline) and 0.81 (diesel), and 0.61 / 0.58 at lag 7. Out of sample (the coefficient
fitted only on earlier prints) that momentum cuts a random walk's error by 30 to 40% at 1 to 7 days.

The ladder already has it, and more. Decision instant 17:00Z, ladder centre = the 0.5 crossing of the rung mids at the
first frame after it, scored against the weekly settlement print; the unit is the weekly event:

| days out | events | gasoline: ladder centre rmse | AR momentum rmse | AR closer | diesel: ladder | AR | AR closer |
|---|---|---|---|---|---|---|---|
| 2 | 13 / 12 | 0.32c | 1.23c | 2 of 13 | 0.91c | 1.28c | 4 of 12 |
| 3 | 13 / 12 | 0.87c | 1.93c | 3 of 13 | 1.29c | 1.88c | 3 of 12 |
| 4 | 13 / 12 | 1.21c | 2.90c | 1 of 13 | 2.10c | 3.33c | 3 of 12 |
| 5 | 13 / 13 | 2.67c | 3.90c | 4 of 13 | 4.38c | 5.16c | 5 of 13 |
| 6 | 13 / 12 | 2.86c | 5.49c | 2 of 13 | 3.11c | 9.40c | 1 of 12 |
| 7 | 13 / 13 | 4.54c | 9.39c | 6 of 13 | 4.64c | 7.52c | 1 of 13 |

The slope of (print - centre) on (AR forecast - centre) is between -0.57 and +0.39 with no pattern: where the momentum
forecast disagrees with the ladder, the ladder is right. A ladder centre that is within a third of a cent two days out
is priced by people who see station-level prices; a time-series model of the prints, with or without RBOB, will not
out-forecast it. One day out the table shows AR at 0.23c against 0.33c (9 of 15): that is the 1c rung spacing in the
interpolated centre, not a finding (the daily ladder calls the next print's direction 100 times in 124, PASSTHROUGH-418).

What it does not say: horizons of one event are not independent (13 weeks, not 80 observations); the centre is not the
width (whether the wings are too fat is the shoulder cell, PASSTHROUGH-420); the monthly ladder has 3 events.

Reading for P4 and for the dispatcher: do not spend quant shifts on a level or drift forecast for the AAA weekly and
monthly ladders. The trader's daily frozen "zero-drift / trend / ladder median" readings can stop: this table is that
test on 13 weeks.

## 2. WEEKFAV-701 on the fund's own cell tool: 13 close days, and it lives in the last two hours

Output: `weekly-favourites-cell-2026-12-30.md` (`scripts/cell.py --series KXBRENTW,KXNATGASW,KXGOLDW,KXSILVERW,KXCOPPERW
--band 75-90 --side yes --h 2-6 --placebo KXWTIW,KXBRENTD,KXNATGASD,KXGOLDD --tried 60 --horizons 1,2,3,4,5,6,9`).

- Verdict line: "not evidence yet: 13 close days, 20 needed". 22 events, no losing day, +15.65c a day. With the unit
  right (13 Fridays), no loss in 13 bets at about 82c has a chance of about 8% under a calibrated price, before the 60
  cells looked at.
- By horizon it is at 1 h (9 days, +14.91c) and 2 h (13 days, +15.41c) before the 5:00 PM ET close and gone by 3 h
  (+6.80c, t 0.97), 4 h (+3.72c), 5 h, 6 h. The idea file's window "2 to 6 h" is one frame: the newest in the window.
- One-sided: the mirror (NO on the 10-25c rungs) is +3.29c, t 0.38, 2 losing days. Not a width error.
- The same cell on the daily ladders that share the close and the print: Brent +6.36c (50 events, t 1.66, 4 losses),
  gas +2.77c (t 0.68), gold -5.44c (t -0.98). KXWTIW has no rung in the cell (its weekly is a bucket ladder).
- Recorded books: 2 events on one day (12-24), 220 to 500 contracts displayed.

Reading: a lead on 13 days, concentrated in the last two hours, one-sided, not shared by the dailies. The next weekly
close is 12-31 22:00Z. P7 holds the idea; nothing here changes its kill rule or seats anything.
