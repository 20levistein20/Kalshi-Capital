# P4 shoulder, 3-10c NO: independent falsification (2026-12-28)

Question: seat a capped Rookie mutant of P4-07 that sells NO (taker, at the ask, held to the AAA print, one bet per event, $50 cap)
on the highest-priced 'greater' rung of KXAAAGASD / KXDIESELD whose YES mid is 3-10c (spread <= 5c), 0.5-1.25 h before the close.

Script: `research/notes/p4-shoulder-lowband-falsify-2026-12-28.py` (re-run: `PYTHONPATH=. python3 research/notes/p4-shoulder-lowband-falsify-2026-12-28.py`, 11 s).
Output: `research/notes/p4-shoulder-lowband-falsify-2026-12-28.out.txt`. Written from the raw panel; `scripts/cell.py` was run only afterwards, to compare.
Read-only: `engine.panel` frames, outcomes, prints. No account tool, no connector call.

## Frames used (stated, as the fund's rules require)
- **H = hourly closing quotes** (`panel.history_frames`): `yb`/`ya` are the CLOSING best bid and ask of the hour, one quote an hour, sizes 0. At a 04:59Z close the only H frame inside 0.5-1.25 h is the 04:00Z one, h = 0.98. 239 of 257 events are scored from H (events to 12-19).
- **R = recorded 30-minute frames** (`panel.frames`, real displayed size): 18 events (12-20 to 12-28). The last R frame inside the window sits at a mean h of 0.84.
- **F = recorded near-close frames, ~2 minutes apart** (`panel.frames(fine=True)`, real size, partial, from 12-26): used only in section 4.
- An event is scored from R when R has a frame in the window, else from H; sources are not averaged.
- Fee per contract = ceil_to_cent(0.07 x 100 x p x (1-p)) / 100 on a 100-lot (the engine's convention: the total is rounded up to the cent, then divided by 100; mean 0.32c here). Band edges use integer mills, so 3.0c and 10.0c mids are in.

## 1. The cell, re-derived blind
| | events | close days | wins | losses | mean net / contract | t (events) | t (close days) | $/event at $50 | worst event |
|---|---|---|---|---|---|---|---|---|---|
| all | 117 | 90 | 116 | 1 | +3.63c (day-weighted +3.27c) | 4.12 | 2.88 | +1.91 (total +223.17) | -49.10 (-96.3c) |
| H only | 108 | 84 | 107 | 1 | +3.60c (day-weighted +3.21c) | 3.77 | 2.64 | +1.90 | -49.10 |
| R only | 9 | 6 | 9 | 0 | +3.94c | | | +2.02 | +0.93 |
| KXAAAGASD | 63 | 63 | 63 | 0 | +4.40c | | | +2.29 | +0.93 |
| KXDIESELD | 54 | 54 | 53 | 1 | +2.73c | 1.44 | | +1.46 | -49.10 |

- The t on zero-loss rows (gas, the 5-10c band) is not a measure of anything: the variance is the spread of win sizes, not of outcomes. Use the loss counts.
- The one loss: `KXDIESELD-26DEC18`, H frame h 0.98, strike 5.11, bid/ask 4/5c, NO ask 96c, print 5.1468 (net -96.3c). The previous day's print was also 5.1468. Gas printed 3.3662 on both days too (the gas rung in the cell that day was 25-27c, outside the band). Prints equal to the previous day's: 1 of 128 day pairs per series, both on 12-18.
- Outcome vs print (YES iff print > floor): 0 disagreements in 117. History quotes of an hour in which the rung did not trade (`volh` = 0): 8 of 108.
- Mean win 4.49c; mean NO ask 95.2c; mean YES mid 5.70c. Selected rung mid < 5c: 52 events, 1 loss, +0.80c; mid >= 5c: 65 events, 0 losses, +5.89c.
- **Stock bot filters** (`px_cap` 0.92, `edge_min` 0.03, `shrink` 0.5, as in the file): **15 of 117** selected rungs pass. NO ask <= 0.92: 19 of 117; <= 0.95: 55; <= 0.97: 102. The mutant is a different bot, not a band change: `px_cap`, `edge_min` and the `fair` rule (0.5 x mid) all bind, and the file's declared `mid_lo` BANDS (0.08-0.15) do not reach 0.03.

**Comparison with `scripts/cell.py`** (`--band 3-10 --h 0.5-1.25 --tried 6`, run afterwards, `--no-write`): it reports 106 events on 84 close days, +2.98c, t 2.46, 1 losing day, worst -96.3c, halves +3.84c / +2.13c; recorded books 9 events on 6 close days. Mine on H alone: 108 events on 84 close days, day-weighted +3.21c, t 2.64, 1 loss, worst -96.3c, halves (by day) +4.24c / +2.18c; R: 9 events on 6 days. Close days, the loss, the worst event and the recorded 9/6 reproduce. Not reproduced: 108 vs 106 events and +3.21c vs +2.98c. I take the highest-mid rung per event where cell.py takes the event's rungs together; I did not find the 2-event difference and did not read cell.py to chase it.

## 2. The tail
- n 117, 1 loss, observed loss rate 0.85%. Clopper-Pearson one-sided 95% upper bound **3.99%** (two-sided upper 4.67%).
- Mean win +4.49c, loss -96.3c: break-even loss rate **4.45%** (4.51% at -95c). P(true loss rate < break-even | Beta(2,117)) = **0.970**. One more loss in the same 117 gives 1.71%, still below break-even.
- Expected $ per event at $50 (51.8 contracts, win +2.32, loss -49.84): loss rate 1% +1.80, 2% +1.28, 4% +0.24, 6% -0.81. At the observed 0.85%: +1.88. At the 95% upper bound: +0.24.
- **Same arithmetic in the regime the bot would trade:**

| cell | n | losses | mean win | break-even loss rate | observed | CP95 upper | P(edge > 0) | $/event at $50 (at CP95 upper) |
|---|---|---|---|---|---|---|---|---|
| closes from 11-15 | 29 | 1 | 3.70c | 3.70% | 3.45% | 15.3% | 0.305 | +0.13 (-6.03) |
| closes from 12-01 | 20 | 1 | 3.68c | 3.68% | 5.00% | 21.6% | 0.180 | -0.68 (-9.28) |
| density <= 3, all dates | 68 | 1 | 4.58c | 4.54% | 1.47% | 6.8% | 0.827 | +1.60 (-1.17) |
| 5-10c, all | 65 | 0 | 5.89c | 5.84% | 0.00% | 4.5% | | (+0.70) |
| 5-10c, from 11-15 | 8 | 0 | 5.84c | 5.79% | 0.00% | 31.2% | | (-13.28) |

- **Calibration of the price paid** (hits expected if the NO buyer's implied P(YES) = the YES bid were right; Poisson): closes before 11-15: n 88, expected 4.47, observed 0, P(X <= 0) = **0.0114**. From 11-15: n 29, expected 1.15, observed 1, P(X <= 1) = 0.681. From 12-01: n 20, expected 0.79, observed 1.
- **Independent tail observations.** Losses: 1, on 1 close day (12-18, both series, print equal to the previous day's). Distance of the print below the strike, in strike steps of 0.005 (selected rungs): 0-0.25 steps 18; 0.25-0.5: 8; 0.5-1: 31 (**57 within one step**); 1-2: 35; 2-3: 18; 3-5: 6. These 57 are not independent price moves: the selected rung is the first one above the print, so a distance under one step is the common case; they say how little the print has to move. In the recorded era, strike minus print for the 9 wins is +0.44, +0.14, +0.54, +0.09, +0.19, +0.08, +0.03, +0.37, +0.79c: 5 of 9 under 0.2c.
- Moves of the print itself (day over day, steps of 0.005): gas up >= 1 step on 21 of 128 day pairs (since 11-15: 4 of 43), >= 2 steps 14 (1); diesel 30 of 128 (0 of 43), >= 2 steps 25 (0). Print minus the ladder-implied 50% strike (events with a bracketing pair): 194 events, 4 at >= +1 step, 14 at <= -1 step, sd 0.70 steps; since 11-15: 53 events, 0 at >= +1 step, 1 at <= -1 step, sd 0.30. Moves inside the last hour are not observed anywhere in the data; the print is posted after the close.
- A forward test that could bring the 95% upper bound under 3.70%: 80 events with 0 losses, 127 with 1, 168 with 2. At the 12-01 to 12-28 pace (20 bets in 28 days, 0.71 a day) 80 events take 112 days.

## 3. Regime (band 3-10c unless stated; `tried` below)
| cell | n | W | L | mean net | mean mid |
|---|---|---|---|---|---|
| Aug / Sep / Oct / Nov | 9 / 29 / 33 / 26 | all | 0 / 0 / 0 / 0 | +3.94 / +4.57 / +4.50 / +5.17c | 5.6 / 6.1 / 5.6 / 6.3c |
| Dec | 20 | 19 | 1 | -1.32c | 4.5c |
| density <= 1 live rung | 21 | 20 | 1 | +0.13c | 5.9c |
| density 2-3 | 47 | 47 | 0 | +4.43c | 5.5c |
| density >= 4 | 49 | 49 | 0 | +4.36c | 5.8c |
| closes before 11-15 | 88 | 88 | 0 | +4.74c | 6.1c |
| closes from 11-15 | 29 | 28 | 1 | +0.25c | 4.6c |
| density <= 1, from 11-15 | 13 | 12 | 1 | -3.17c | 5.4c |
| density 2-3, from 11-15 | 15 | 15 | 0 | +2.98c | 3.9c |
| density >= 4, from 11-15 | 1 | 1 | 0 | +3.73c | 4.5c |

**5-10c sub-band** (rung with the highest mid inside 5-10c): 65 events, 0 losses, +5.89c. Aug 6 (+4.82c), Sep 19 (+5.55c), Oct 18 (+5.97c), Nov 18 (+6.44c), Dec 4 (+6.31c); density <= 1: 12 (+6.23c); 2-3: 24 (+6.11c); >= 4: 29 (+5.57c); from 11-15: 8 (+5.84c); from 12-01: 4 (+6.31c). All zero-loss, so the one loss of the 3-10c cell (rung at 4/5c) is not in this cell by construction; the same equal-print day on a 5-10c rung would have been a loss.

Reference, band 10-25c, same method: 68 events, 3 losses, +9.71c; before 11-15: 57, 3 losses, +8.72c; from 11-15: 11, 0 losses, +14.81c.

So: the edge measured over all dates lives in the 88 events before 11-15 (density mix there 8 / 32 / 48 events at <= 1 / 2-3 / >= 4). From 11-15 there are 29 events, 1 loss, +0.25c, and the price paid is matched by the hit frequency (1.15 expected, 1 observed). In density <= 1 from 11-15: 13 events, 1 loss, -3.17c. The density split pooled over dates (+4.4c at 2-3 and >= 4, +0.13c at <= 1) is mostly a date split; the cross table shows 8 events at density <= 1 before 11-15 (+5.49c).

## 4. Recorded books (12-19 to 12-28)
18 events closing 12-20 to 12-28 have a recorded window (R frames; F frames for 12-27 and 12-28). **9 of 18** had a 3-10c rung (spread <= 5c) at some frame: gas 12-22 (NO ask 96c, ybs 2158), diesel 12-22 (98c, 4000), diesel 12-23 (96c, 4000), gas 12-24 (94c, 1015), diesel 12-24 (98c, 4001), gas 12-25 (93c, 2019), diesel 12-26 (96c, 4000), gas 12-27 (96c, ybs 103 at the first R frame), diesel 12-27 (96c, 1189). 9 wins of 9 (YES = 0). $50 at fill_frac 0.4 buys 450 contracts for $432.62 and returned +$17.35; only gas 12-27 was size-limited (41 contracts, $39.47). The two events with F frames (12-27): 23 of 23 frames in the window qualify, 03:45-04:27Z; gas NO ask 92-96c, ybs min/median/max 17 / 2023 / 4481; diesel 96c, ybs 1055 / 1189 / 1295. 12-28: both events had F frames (23 each) and no rung in the band. Any 10-25c rung (spread <= 5c) in a window frame: 1 of 18 (gas 12-23).

Last 12 days with history included (closes 12-17 to 12-28): 24 events, 12 with a 3-10c rung (50%), 11 wins, 1 loss (12-18), mean -4.29c, -$2.17 an event at $50.

## 5. The density claim
Live rungs (both quotes, mid 2-98c) per event at the last window frame, by ISO week of the close (frame A) | PM's frame nearest 1.0 h in 0.4-1.6 h gives the same within 0.2 (frame B in the output):
W35 5.0, W36 4.5, W37 6.4, W38 6.4, W39 5.6, W40 5.0, W41 3.9, W42 3.4, W43 2.5, W44 2.0, W45 2.0, W46 1.6, W47 1.3, W48 1.1, W49 1.2, W50 1.3, W51 0.9, W52 1.9.
Share of events with a 10-25c rung (spread <= 5c): W44-W46 21 / 21 / 7%; W47 50%; W48 7%; W49 14%; W50 0%; W51 0%; W52 7%. Pooled: since 11-15, 88 events, mean 1.30 live rungs, 11 events (12%) with a 10-25c rung, 29 (33%) with a 3-10c rung; since 12-01: 56 events, 3 (5%) and 20 (36%); recorded days since 12-19: 20 events, 1 (5%) and 11 (55%).

**The PM's measurement reproduces**: about one live rung per event since W47 (0.9-1.3), about six in September (6.4 in W37 and W38). The change is gradual from W39 (5.6) to W47 (1.3), not a step. The 10-25c band holds a rung on 3 of 56 events since 12-01; the 3-10c band on 20 of 56.

**The PM's scripts.** No look-ahead found: both use frames with `ts` < the close, neither reads outcomes. `spacing.py` takes the frame nearest 1.0 h in 0.4-1.6 h, wider than the bot's 0.5-1.25 h; re-done on the last frame in 0.5-1.25 h the weekly table moves by at most 0.2 rungs. `fine_scan.py` covers 12-26 to 12-28 only and the 10-25c band only. Band edges: of 71 rungs in 10-25c on the primary frames, 0 are classified differently by a float compare of `(yb+ya)/2`. The scripts measure the old band; they say nothing about the 3-10c cell, which is where the proposal's risk sits.

## 6. Count
`tried` = **49** cells printed with a result in this run (section 1-3 cells, the tail and calibration cells, the 5-10c and 10-25c cells), against `--tried 6` in the PM's command. A t of 2.46 to 4.12 on one cell chosen from a family of 49 is not an adjusted t.

## INVESTMENT COMMITTEE

### BULL (numbers from this run)
117 events on 90 close days, 116 wins, 1 loss, +3.63c a contract, +$223.17 at the $50 cap. Before 11-15 the buyer of NO paid for 4.47 expected YES hits and got 0 (Poisson P = 0.0114): a measured over-price, on both series, in every month Aug-Nov (n 9, 29, 33, 26, all zero losses). The one-sided 95% upper bound on the loss rate is 3.99% against a break-even of 4.45%; P(edge > 0) = 0.970. With the ladder at <= 3 live rungs (68 events across all dates, 1 loss) the break-even is 4.54% and P(edge > 0) = 0.827, so the edge was not only a wide-ladder effect: density 2-3 and >= 4 give +4.43c and +4.36c with 0 losses. The 5-10c sub-band has 65 events, 0 losses, +5.89c, a 95% upper bound of 4.5% against a break-even of 5.84%, and holds at density <= 1 (12 events, +6.23c) and in December (4 events, +6.31c). Where a 10-25c rung still exists, 11 events from 11-15 have 0 losses and +14.81c. On recorded books the quote exists: 9 of 18 events had a rung, size displayed 1015 to 4001 contracts at 8 of 9, 23 consecutive near-close frames on 12-27 (03:45-04:27Z), so entry is not minute-critical; $432.62 staked returned +$17.35. The worst case is the stake, -$49.10, 0.05% of a $100,000 desk, and a paper seat is how the sample at <= 3 live rungs grows: forward days.

### BEAR (numbers from this run)
The edge sits in weeks with 4.5-6.4 live rungs; W47-W51 carry 0.9-1.3. From 11-15: 29 events, 1 loss, +0.25c; from 12-01: 20 events, 1 loss, -1.32c; last 12 days: 24 events, 12 bets, 11 wins, 1 loss, -$2.17 an event. The price paid is matched by the hit frequency there (1.15 expected hits, 1 observed, P = 0.68), so there is no measured over-price in the traded regime. The break-even loss rate from 11-15 is 3.70% against an observed 3.45%, a 95% upper bound of 15.3% and P(edge > 0) = 0.305; at that upper bound the cell loses $6.03 an event. Density <= 1 from 11-15: 13 events, 1 loss, -3.17c. A win is +2.32 dollars and a loss -49.84: one loss takes 21 wins. The tail has 1 independent observation (a single close day on which both prints equalled the previous day's), not 117; 57 of 117 prints landed within one step below the strike, 26 within half a step, and 5 of the 9 recorded-era wins cleared the strike by under 0.2c. Fee is 0.32c against a mean net of 3.63c; mid < 5c rungs give +0.80c on 52 events. A zero-loss 5-10c record (0 of 65, 0 of 8 from 11-15, CP95 upper 31.2% on the 8) is the same rungs one pick over: the loss rung was 4/5c. The stock bot passes 15 of 117 rungs (`px_cap` 0.92, `edge_min` 0.03, `shrink` 0.5), so this is a different bot whose own `fair` (0.5 x mid) is a free parameter. 49 cells were looked at against `--tried 6`. A forward test that could clear the break-even needs 80 zero-loss events, 112 days at 0.71 bets a day.

### RECOMMENDATION: **REJECT** the 3-10c mutant as an edge seat.
Reasons, in order: (1) the whole measured edge (88 events before 11-15, 0 hits against 4.47 expected) is in a regime where the ladder carried 4.5-6.4 live rungs; the 29 events in the regime it would trade give +0.25c, hit frequency equal to price, P(edge > 0) = 0.305; (2) the payoff is +2.32 dollars against -49.84, the break-even loss rate (3.70%) equals the observed (3.45%) and the one loss is the 1 equal-print day among 128 day pairs, a tail the 117 events cannot size; (3) the bot as filed passes 15 of 117 rungs, so the seat is a rewrite of its price cap and its fair rule, not a band change.

If the PM overrules anyway (paper cost is small): cap $25 an event, one bet per event, NO ask <= 0.98, and retire on the first of: 2 losses in any 40 settled events; cumulative net below -$30; or 40 settled events with mean net per contract not above +0.5c. State beforehand that the seat is a forward measurement of the density <= 3 cell and not a King's Trader candidate.

**What would change my mind:** (a) 80 further settled events in the traded regime (density <= 3) with 0 losses, or 127 with 1, which brings the 95% upper bound under 3.70%; or (b) calibration on forward events showing hits at or below a quarter of the hits the bid implies (0 observed against 4.47 expected is what the old regime showed), over at least 40 events; or (c) a rule, written before the data, that separates the 12-18-type day (print equal to the previous day's) from the other days, tested on days it has not seen.
