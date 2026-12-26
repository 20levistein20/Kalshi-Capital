# P8-05 fill arrival: news, frame clock, or the print tape? (quant P8, 2026-12-26, read-only)

Script `research/notes/p8-fill-arrival-2026-12-26.py` (`python3 -I`, stdlib, deterministic, 2 s); full output `p8-fill-arrival-2026-12-26.out.txt`. Data: ledger tick 4666 (06:06:56Z), 295 frames 12-19 23:36Z to 12-26 06:02Z, 26,413 recorded prints (after dropping 432 exact duplicates), 2-minute perp tape for the whole span. Prints are filed by `engine/recorder.py:60/:90` into `data/episodes/*/steps.jsonl.gz` (chosen markets only, per slow step); `ctx.trades` is built in `engine/fetch.py` from the same fetch.

**Answer in one line: the 10 fills arrive with prints into the standing book, not with the 30-minute frame and not demonstrably with ladder steps.** n is 10 fills (59 lots), 5 episodes, 5 rungs, 2 series (WTI 12-28, Brent 12-28): no read on edge or on rate, only on mechanism.

## (a) Ladder mid steps per rung-hour (wide >= 4 ticks, >= 12 h to close, the strategy's own filters; step = yes mid moved >= 1 tick between consecutive frames)
Nearest-2 rungs per event (the set P8-05 quotes), perp shut or flat:

| window / perp state | rung-pairs | rung-hours | steps >= 1 tick /h | steps >= 2 ticks /h | event-pairs with a step |
|---|---|---|---|---|---|
| WEEKEND 12-19/20, shut | 390 | 198 | 0.72 | 0.16 | 94 of 203 |
| HOLIDAY 12-24 18:30Z to now, shut | 384 | 196 | 1.06 | 0.29 | 137 of 207 |
| ORDINARY (Mon-Thu), flat | 254 | 131 | 1.52 | 1.15 | 132 of 162 |
| ORDINARY, moving (for reference) | 465 | 239 | 1.64 | 1.30 | 264 of 300 |

All eligible wide rungs, shut (weekend + holiday): 2,054 rung-pairs, 1,047 rung-hours, 811 steps = 0.78/h, 0.18/h at >= 2 ticks (re-derived independently, same numbers). Shut-window steps are about half the ordinary rate at 1 tick (0.72-1.06 vs 1.52-1.64 per hour) and roughly one fifth to one seventh of it at 2 ticks: **most freeze steps are 1-tick quote noise, but 36-54% of shut rung-frame pairs still carry a >= 1-tick step**, so "the frames carry no new information" does not hold. By series (nearest-2, shut, weekend/holiday per hour): WTI 0.62/1.15 (217 h), Brent 0.54/0.72 (32 h), copper 0.72/1.18 (68 h), natgas 0.96/0.76 (78 h). Gold and silver (perps open, flat) have only 34 rung-pairs in the weekend/holiday windows (0.36/h weekend, 1.30/h holiday): too few. Steps that carried the book through a bid+1 quote: 39 of 349 shut-window steps (11%); the broker does not fill on that.

## (b) The 10 fills (broker rule printed from `engine/broker.py:426-462` in the .out)
- Recorded hit print found for 8 fills: **7 at the standing bid displayed in the frame before** (through our bid+1 quote by one tick, no book move needed), 1 at our limit. 2 fills (5 and 6, WTI T80.49 03:00:55/03:02:55Z) have no recorded print (the known tape gap).
- **0 of 10 had the book step through the quote** (held-token ask at the next frame <= limit); all 10 marked +1.0c to +4.0c mid, -1.0c to +2.0c bid.
- Mid stepped >= 1 tick in the frame interval before the fill: 7 of 10 fills (2 of 5 episodes); across the fill: 3 of 10 fills (3 episodes); either: 4 of 5 episodes (Brent T88.50 had neither). The base rate of a step per interval on shut nearest-2 rungs is 36-54%, so two intervals give about 60-80%: 4 of 5 does not separate news from no news.
- Tick clock: 2 of 10 fills on a slow (30-min) tick, 8 on fast ticks; 0.7 expected by chance (P(>= 2) about 0.14). Fills sat 0 to 29 minutes after the last frame, nothing clusters at the frame.

## (c) Fills per hour of quoting vs a Poisson at the weekday print rate
- Reconstructed quoting (strategy rules re-run on frames, inventory from fills): 6.2 wall-hours from 23:30Z, 70.7 rung-side-hours strict (WTI 10.5, Brent 8.4, **copper 24.9, natgas 24.9**, gold 1.0, silver 1.0) or 103.5 loose (>= 3-tick books). Observed 1.60 fills/h and 0.80 episodes/h of quoting; 0.53 fills per WTI+Brent rung-side-hour.
- Weekday rate on the same kind of rungs, tape-covered: WTI 0 fill-capable ticks in 52 rung-side-hours, Brent 1 in 41. Poisson expectation for the quoted hours: 0.70 fill-ticks strict (0.20 energy); at the exact 95% upper limit of the weekday rate (energy only) 1.57; P(>= 5 episodes) = 0.022 there; loose 5.6 is dominated by one silver tick in 2 hours and says nothing. **The weekday rate on these rungs cannot be measured here (0 and 1 events)**, so this is a bound, not a rate.
- Flow per rung-hour is not lower in the freeze: venue `vol` per nearest-2 rung-hour, weekday vs freeze, is WTI 7.7 vs 14.3 contracts, Brent 5.3 vs 31.3 (these figures do not use the tape).
- **The 2.27 h with no fill (03:03Z to 05:19Z)**: WTI inventory hit 37 lots at 03:02:55Z, room 50 - 37 = 13 < 20, so the strategy stopped quoting WTI (ladder_cap). What stayed quoted (Brent T88 for 0.8 h, copper T5.50/5.52, natgas) had 0 recorded prints in the window; the Brent fills at 05:19Z rest on a 17-contract print at 05:18:47Z. Copper and natgas rungs (49.8 of 70.7 rung-side-hours, 70%) record 0 prints in the tape (natgas weekday coverage is 1 pair) and 0.5-2.3 contracts per rung-hour of venue volume.
- Fill counts per UTC hour 2,1,1,2,0,4 over the 6 full quoting hours: variance/mean 1.12, weak (n = 6).

## What the data cannot say
Edge or adverse selection (10 fills, 5 episodes); a weekday rate (0 and 1 events); the real queue (the paper broker fills at 0.5 x print against a tape without our quote); the quote set between frames (the strict reconstruction reproduces 5 of 10 real fills, loose 7 of 10); WTI freeze flow in the tape (recorded 6% of venue volume on the weekend, 26% on the holiday, so tape-based WTI rates are lower bounds); gold/silver (n too small).

## The sentence that would change the decision
If Mon-Thu ordinary-hours WTI and Brent fills on 12-28 to 12-31 (perps open, quotes live) come in under about 0.05 per quoted rung-side-hour (this sample: 0 of 52 and 1 of 41 weekday hours), P8-05's n grows only in freezes, so the desk should count remaining freeze windows, not calendar days, against the 30-fill early stop and the 2027-01-14 verdict (and stop spending 70% of the quote budget on copper and natgas rungs that never print).

## Did not reconcile
1. The request says 6 fills then none for about 3 h; the ledger holds 10 fills (4 Brent T88 fills 05:19:31-05:29:30Z), so the quiet spell is 2.27 h.
2. "The ladder frames carry no new information" is false for mid steps (above); true only for steps of >= 2 ticks in the weekend window.
3. The tape reproduces fill quantities for fills 1-4 and 7-10 (print capacity >= filled), fills 5-6 have no print; the T80.49 gap is not explained here.
