---
id: LADDERFAIR-616
title: Gold/silver ladder width and centre re-measured on ALL 67 history closes per metal (was 29) - the "ladders too narrow, std z 1.26-1.31" lead does NOT replicate (std z 1.16 / 1.00 at 2 h), 0 of 96 cells reach the bar; the one residue (centre 25-44 bp above the print at 8-24 h, t -1.8, metals only) is unproven - NOT BUILT, dated forward test
family: ladderfair
desk: P6
mandate: P6
author: Quant P6 (bell E, claim quant:P6:2026122615)
status: rejected
claimed_by: null
created: 2026-12-26
---

## Hypothesis
LADDERFAIR-613 (2026-12-25) found on 29 closes per metal that the daily gold and silver ladders were too narrow (std z 1.26 / 1.31 / 1.03 / 1.25 at 2 / 4 / 8 / 24 h, tails under-priced) and called it "one unproven width lead". Its sample was short only because Kalshi's candle backfill had reached 2026-10-29. The backfill has since filled in (status.py: candle days 120, 2026-08-22 to 2026-12-19; every one of the 67 gold and 67 silver daily events and 17+17 weekly events now has hourly frames). Claim to test, same pre-registration and same script, nothing re-tuned: with 2.3 times the closes, the width excess holds (std z >= 1.2 at 2-4 h) and a wing rung clears the fee.

## Mechanism (why the edge exists and who is on the other side)
Retail makers pricing the rungs with a vol that ignores fat tails would leave the wings cheap to buy. The measurement below says that on this sample they do not: the width is about right. No counterparty is identified; there is no edge to explain.

## Markets and data
KXGOLDD, KXSILVERD (67 closes each, 2026-08-24 to 2026-12-17), KXGOLDW, KXSILVERW (17 each). Kalshi's own history through `engine.panel.history_frames` (hourly CLOSING quotes, sizes 0, no perps; a taker fill at the touch is an ASSUMPTION; 24.6% of two-sided rung records repeat the prior hour; 28.4% of records are one-sided). Script: `research/notes/code/p6_hist_pit_v2.py` = the 12-25 script with two empty-`min`/`max` guards (it crashed on "no event without a frame" once every event had one); nothing else changed. Output: `research/notes/p6_hist_pit_v2.out.txt`. Placebo: `research/notes/code/p6_hist_pit_placebo.py` (identical code, series swapped), output `research/notes/p6_hist_pit_placebo.out.txt`. Note: `research/notes/p6-hist-pit-extended-2026-12-26.md`. Design: `research/notes/p6-hist-pit-2026-12-25.prereg.txt` (fixed before any outcome statistic; the bar there is t >= 3.47, Bonferroni over 96 cells).

## Expected edge net of fees and spread, and capacity
Measured (z = (ln print - ln L)/sd on the ladder's own lognormal fit; clusters = UTC close days; std z = 1 means the width is right):
- Width, daily pooled gold+silver: std z 1.09 / 1.14 / 0.96 / 1.29 at 2 / 4 / 8 / 24 h (CI at 2 h [0.96, 1.25]); gold alone 1.16 / 1.12 / 0.93 / 1.28, silver alone 1.00 / 1.17 / 0.98 / 1.30. The 12-25 values 1.26 / 1.31 / 1.03 / 1.25 were 29-close draws. 90% band coverage 0.87-0.90 at 2-8 h (nominal 0.90). Only the 24 h cell stays wide (1.29, mean z^2 t +2.2 on pooled daily): a day-ahead ladder is about 0.2 of an sd too narrow, and copper at 24 h is also wide (1.52), WTI 1.19.
- Level bias (res - mid, cents, mean over clusters): gold daily -0.9 / +0.4 / -3.7 / -3.7 (t -0.40 / +0.19 / -1.61 / -1.23), silver daily -1.9 / -0.5 / -3.6 / -5.6 (t -0.92 / -0.25 / -1.70 / -1.73). The recorded-frame +14c at 2 h is gone (the 12-25 history already said so; 67 closes confirm: -1.4c, t -0.69 pooled).
- Centre: L - print at 2 h +0.3 bp (t +0.05) pooled; at 8 h +25.5 bp (t +1.67) and 24 h +44.0 bp (t +1.60); mean z -0.20 (t -1.82) and -0.27 (t -1.79), same sign in both halves (-0.10 / -0.30 at 8 h; -0.27 / -0.27 at 24 h). Gold and silver z correlate +0.86 to +0.91 on the same day, so this is ONE series, not two. Placebo (WTI, Brent, copper, natgas, same code): mean z at 8 h +0.02 / +0.04 / +0.02 / +0.32 and at 24 h -0.03 / +0.07 / -0.19 / +0.14, so no common fit artefact; the lean is metals-specific and unproven.
- Leave-one-out ladder entries (5c margin, taker, held to settlement): daily 2 h 25 entries in 15 clusters, -4.35c (t -0.62); 4 h +13.57c (t +1.01, 12 entries / 7 clusters); 8 h +1.01c; 24 h +23.43c (t +1.21, 8 entries / 5 clusters). 0 of 96 confirmatory cells are a candidate (census: mean z 0 / 13 / 11, bias 0 / 11 / 13, LOO-S 0 / 19 / 5, LOO-F 0 / 19 / 5 for candidate / unproven / no edge); the largest |t| over all cells is 1.94.
- What a trade on the residue would earn if it were real: buying NO on a metals rung at 8-24 h earns the bias (3.7-5.6c on the mean rung) less the taker fee (1.75c at p = 0.5) and half the spread (0.5-1c): about +1c at t below 1, with unknown depth. Not a seat.
Capacity: none claimed.

## Kill condition (pre-declared)
Rejected for seating. The width lead is closed: it was a 29-close draw. The only open item is the metals centre lean at 8-24 h (mean z about -0.2 to -0.3). Forward test fixed now, before any recorded close is scored: on recorded frames with depth (13:30Z near-close frames and the 30-minute frames, `panel.frames`), once 30 recorded gold+silver close days exist (about 2027-01-25), mean z at the 8 h and 24 h frames must be negative in both halves at |t| >= 3.34 with the placebo (KXWTI) at |t| < 2 and the rung chosen has >= 20 contracts displayed at the touch; otherwise the lean is closed as a sample effect. Looked at: 4 pools (daily gold, daily silver, daily pooled, weekly) x 4 horizons x 3 statistics (z, bias, LOO); `--tried 48` if cell.py is used.

## Risks and failure modes
This repeats LADDERFAIR-613's own warning: a 29-close lead that grew into a headline. Closing quotes are one an hour and sizes are 0. The 24 h cells use the quote of the previous afternoon, so a stale quote (24.6% repeats) can look like bias. 67 closes still give a 95% interval on std z of about +-0.15, so a true 1.15 width would not be seen as different from 1.0. Lessons repeated: P8-01/P6-03 (a booked edge that is the ladder's own offset), the "count nested rungs as one bet" rule (done: clusters are close days).

## Sources (each opened by the author; the reviewer opens them again)
- research/notes/p6_hist_pit_v2.out.txt and p6_hist_pit_placebo.out.txt (this shift's runs, reproducible with `python3 -I research/notes/code/p6_hist_pit_v2.py`).
- research/ideas/LADDERFAIR-613.md and research/notes/p6-hist-pit-2026-12-25.md (the 29-close baseline); research/notes/p6-hist-pit-2026-12-25.prereg.txt (the design).
