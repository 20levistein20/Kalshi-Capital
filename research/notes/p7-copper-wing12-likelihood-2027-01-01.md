# P7 — KXCOPPERD "NO on YES 2-10c, 11-13 h out": tested against the ladder's own implied probabilities (2027-01-01)

Quant P7 (industrials). Paper money, in-sample only (default `engine.panel` readers; the months before 2026-08-22 were not opened and no hold-out look was spent). Code: `research/notes/code/p7_copper_wing12_likelihood.py` (own implementation, deterministic, 20 s). Full printed output: `research/notes/code/p7_copper_wing12_likelihood.out.txt`, **md5 of stdout `85b1375304b46b2d9eecb6cd224dbf21` on two consecutive runs**. Nothing committed.

## Verdict

**UNPROVEN. Not a lead for this cell, not a clean null either.** On the ladder's own prices the zero is unlikely (0 hit events against 4.77 expected, exact P = 0.00697), but the number is post-selection, it exists at one candle hour of seven adjacent ones, and the quotes behind it show a median of 1 contract. What the data do show is broader and weaker than the cell: the upper wing paid less often than priced at nearly every horizon from 2 to 23 h, while the downside wing paid as often as or more often than priced. Two wings, two stories; this sample (one 16.6-week down-move) cannot tell a call-skew premium from its own drift.

1. **Event level, 12 h cell** (61 KXCOPPERD close days, last hourly candle 11-13 h out, which is the candle at exactly 11.0 h before the close for all 61): observed hits **0**, expected **4.7650** at the mid, exact Poisson-binomial P(hits ≤ 0) = **0.00696531** (parametric bootstrap 0.00699, 200,000 draws). Ask 5.7600 → 0.00234147; 0.8 × mid 3.8120 → 0.0194547; bid 3.7700 → 0.0202907.
2. **Post-selection:** the cell was one of 798 counted. ×798 (Bonferroni) the mid P is ≥ 1; the scan's bar 0.05/798 = 6.27e-5 is below the best outcome this test can ever give on these prices (P of zero hits is the observed 0.00697), and zero hits would clear that bar only from 119 events at p = 0.078.
3. **It is the lead table's cell with the window widened.** `leads.py` row 5 (window 11.5-12.5, the candle at 12.0 h) reads 45 close days, +2.11c, **2 losing days**; I reproduce it (45 days, +2.11c, 2 losing). The 11-13 window takes the NEWEST frame, which is 11.0 h, where there are 0 hits. At h = 12.0 the event test gives 2 hits against 3.535, P = 0.30268.
4. **Copper vs the placebos (12 h, upper wing):** KXBRENTD 6 hits vs 4.11 expected, KXGOLDD 2 vs 4.985, KXSILVERD 3 vs 5.01, KXWTI 7 vs 6.18; pooled 18 vs 20.285, P = 0.349881. Copper is the only ladder with a count this low, but 1-(1-0.00696531)^5 = 0.0343 that the smallest of five calibrated series is this low, before counting the 798.
5. **Size:** on recorded frames 10-14 h out, 8 events have a book, 6 have a band rung, 13 band rungs in all; displayed at the NO ask median **1** contract, p10 **0.08**; 10 of 13 rungs show under 10; three rungs show 17.51, 500.08 and 501.01.
6. **Forward power:** if the true rate were half the implied one (which is about the break-even of this cell after half-spread and fee: 0.64 of the implied mid), rejecting calibration at 5% with 80% power needs 199 to 361 events (first N) for p between 0.09 and 0.05, and 226 to 434 if the power must stay at 80% from there on: at 3.68 band events a week, 54 to 98 weeks (first N).

## Method (what the code does)

- Frames: Kalshi's hourly candle closes (`panel.history_frames`: the closing best bid and ask of the hour, sizes 0, no depth), in sample; recorded frames (`panel.frames`, full frames, real displayed size) only where stated. The two never mix except in the one labelled supplementary row. The KXCOPPERD candle sample and the recorded sample share no event (0 overlap).
- One event = one close day (KXCOPPERD has one event a day). The observation is the event's newest frame whose hours to the settle are inside the window (cell.py's rule; "rule A"), and for the horizon table also the frame nearest the window centre ("rule B"). A rung is a two-sided 'greater' rung, 0 < bid < ask < 1, spread ≤ 5c, with a binary result, and it is in the band if its YES mid is in [2, 10)c (mirror: 100 - mid in [2, 10)).
- Upper wing hit = some band rung pays YES = (the ladder is nested) the LOWEST-strike band rung pays YES. Checked in the data: 0 events where the two differ. p_e = that rung's YES mid. Variants: YES ask, 0.8 × mid, YES bid. Mirror wing hit = some band rung pays NO = the HIGHEST-strike band rung pays NO, p_e = 1 - YES mid (variants 1 - bid, 0.8 ×, 1 - ask).
- **Direction of the variants.** The brief called the ask "a conservative variant". The claim tested is "fewer hits than priced"; a higher p (the ask) makes that claim look stronger, so the ask flatters it (P 0.00234). The conservative variants are the lower ones: 0.8 × mid (P 0.0195) and the bid (P 0.0203), which is the price a NO buyer actually receives for the YES he is short.
- Exact P = Poisson-binomial by integer dynamic programming over probabilities in millionths (no normal approximation). Bootstrap = Bernoulli(p_e) draws, 200,000 replications, seed derived from the test's label; its Monte Carlo s.e. at P = 0.007 is about 0.0002.
- Reproduction of the scan (my own arithmetic): 61 close days, 368 rungs, YES hit per rung 0.0000, mean mid 4.67c, net +2.99c, 0 losing days; mirror 54 days, net -2.34c, 4 losing days. Both equal `cell.py`'s lines.

## 1. Event level, the scanned cell

Frames used: 61 events, every one at exactly 11.00 h before the close (hourly candles: the newest frame in 11-13 is the 11.0 one; 67 events had a frame in the window, 6 had no traded band rung in it). Band rungs per event: min 1, median 5, max 14. The lowest-strike band rung has a mean spread of **3.26c (max 4.0c)**: candle quotes like 7 / 11 put the mid at 9 and the true probability anywhere in 7-11. Mean p_e = 0.0781; the count's sd under the ladder is 2.094. The per-event list is in the output file.

| cell | events | hits | E (mid) | P(<=obs) mid | P ask | P 0.8 x mid | P bid | P(>=obs) mid | frame h (median, range) |
|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD upper 11-13h newest frame (the scanned cell) | 61 | 0 | 4.7650 | 0.00696531 | 0.00234147 | 0.0194547 | 0.0202907 | 1 | 11.00 (11.0-11.0) |

Recorded frames, same rule (5 events with a band rung at 11-13 h, 2026-12-22, 23, 28, 29, 31; none in the candle sample), supplementary only:

| cell | events | hits | E (mid) | P(<=obs) mid | P ask | P 0.8 x mid | P bid | P(>=obs) mid | frame h (median, range) |
|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD upper 12h recorded frames only | 5 | 0 | 0.3000 | 0.733534 | 0.68789 | 0.781714 | 0.7815 | 1 | 11.36 (11.1-11.5) |
| KXCOPPERD upper 12h candles + recorded | 66 | 0 | 5.0650 | 0.00510929 | 0.00161068 | 0.015208 | 0.0158572 | 1 | 11.00 (11.0-11.5) |

Candles + recorded is one more variant of the same cell, not independent evidence. The recorded-only row (0 of 5, E 0.30) says nothing.

Post-selection, as printed: mid P 0.00696531 → ×798 = capped at 1, Sidak 0.996219; ask 0.00234147 → Sidak 0.845982; 0.8 × mid 0.0194547 and bid 0.0202907 → Sidak 1; the scan's bar 6.26566e-05. Zero hits clears that bar only from N = 189 events at p = 0.05, 134 at 0.07, 119 at 0.0781, 103 at 0.09.

## 1b. The same test at each exact candle hour (added because the scanned hour differs from the lead's hour)

| cell | events | hits | E (mid) | P(<=obs) mid | P ask | P 0.8 x mid | P bid | P(>=obs) mid | frame h (median, range) |
|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD upper h = 9.0 (window 8.5-9.5) | 64 | 2 | 4.8900 | 0.123846 | 0.0560305 | 0.24186 | 0.25304 | 0.961256 | 9.00 (8.5-9.0) |
| KXCOPPERD upper h = 10.0 (window 9.5-10.5) | 62 | 3 | 4.6800 | 0.302021 | 0.168525 | 0.480045 | 0.493699 | 0.856559 | 10.00 (10.0-10.0) |
| KXCOPPERD upper h = 11.0 (window 10.5-11.5; same events as the scanned cell) | 61 | 0 | 4.7650 | 0.00696531 | 0.00234147 | 0.0194547 | 0.0202907 | 1 | 11.00 (11.0-11.0) |
| KXCOPPERD upper h = 12.0 (window 11.5-12.5) | 45 | 2 | 3.5350 | 0.30268 | 0.187944 | 0.456271 | 0.460483 | 0.878495 | 12.00 (12.0-12.0) |
| KXCOPPERD upper h = 13.0 (window 12.5-13.5) | 46 | 4 | 3.7250 | 0.684872 | 0.539251 | 0.824604 | 0.819668 | 0.517551 | 13.00 (13.0-13.0) |
| KXCOPPERD upper h = 14.0 (window 13.5-14.5) | 54 | 2 | 3.9300 | 0.237109 | 0.132071 | 0.384109 | 0.39794 | 0.911787 | 14.00 (14.0-14.0) |
| KXCOPPERD upper h = 15.0 (window 14.5-15.5) | 59 | 1 | 4.5850 | 0.0503435 | 0.0208848 | 0.111129 | 0.115499 | 0.991583 | 15.00 (15.0-15.0) |

Cell-style NO results at the same hours (`cell.py` arithmetic, by close day):

```
h = 9.0: cell-style NO net +2.20c over 64 close days, 2 losing, YES hit per rung 0.008, 379 rungs
h = 10.0: cell-style NO net +2.35c over 62 close days, 3 losing, YES hit per rung 0.009, 348 rungs
h = 11.0: cell-style NO net +2.99c over 61 close days, 0 losing, YES hit per rung 0.000, 368 rungs
h = 12.0: cell-style NO net +2.11c over 45 close days, 2 losing, YES hit per rung 0.014, 287 rungs
h = 13.0: cell-style NO net +0.73c over 46 close days, 4 losing, YES hit per rung 0.024, 289 rungs
h = 14.0: cell-style NO net +2.03c over 54 close days, 2 losing, YES hit per rung 0.009, 318 rungs
h = 15.0: cell-style NO net +2.41c over 59 close days, 1 losing, YES hit per rung 0.008, 382 rungs
```

`leads.py` row 5 for 11.5-12.5 (h = 12.0): 45 close days, +2.11c, t +3.93, 2 losing days, worst -17.8c. Mine: 45 days, +2.11c, 2 losing. The zero-hit hour is the one at 11.0; its neighbours have 3 hits (h 10), 2 (h 12), 4 (h 13) against 4.68, 3.535 and 3.725 expected.

Why h = 11.0 shows none: every hit at a neighbouring hour is an event whose paying rung was OUTSIDE the band at 11.0 (mid 11c to 38.5c), so the 11.0 cell never held it. For h = 12 to 15 the rung had moved up after the earlier quote; for h = 9 and 10 it was above the band at 11.0, traded down into it, and paid anyway. The 10c edge of the band cuts those events out:

| hour | close day | band rung strike | YES bid/ask then | in the h=11.0 cell? | the same rung at h = 11.0 |
|---|---|---|---|---|---|
| 9.0 | 2026-08-25 | 6.7 | 7/11 | no | bid 10 / ask 14 (mid 12.0c) |
| 9.0 | 2026-11-23 | 5.66 | 5/9 | no | bid 19 / ask 23 (mid 21.0c) |
| 10.0 | 2026-08-25 | 6.7 | 6/10 | no | bid 10 / ask 14 (mid 12.0c) |
| 10.0 | 2026-09-09 | 6.84 | 6/10 | no | bid 9 / ask 13 (mid 11.0c) |
| 10.0 | 2026-11-23 | 5.68 | 7/11 | no | bid 11 / ask 15 (mid 13.0c) |
| 12.0 | 2026-08-25 | 6.66 | 7/11 | no | bid 36 / ask 37 (mid 36.5c) |
| 12.0 | 2026-09-09 | 6.84 | 7/11 | no | bid 9 / ask 13 (mid 11.0c) |
| 13.0 | 2026-08-25 | 6.66 | 7/11 | no | bid 36 / ask 37 (mid 36.5c) |
| 13.0 | 2026-09-15 | 6.44 | 9/10 | no | bid 15 / ask 19 (mid 17.0c) |
| 13.0 | 2026-10-27 | 6.7 | 7/11 | no | bid 38 / ask 39 (mid 38.5c) |
| 13.0 | 2026-11-03 | 6.48 | 7/10 | no | bid 24 / ask 28 (mid 26.0c) |
| 14.0 | 2026-08-25 | 6.68 | 6/10 | no | bid 25 / ask 26 (mid 25.5c) |
| 14.0 | 2026-11-09 | 6.46 | 7/9 | no | bid 14 / ask 18 (mid 16.0c) |
| 15.0 | 2026-08-25 | 6.66 | 7/11 | no | bid 36 / ask 37 (mid 36.5c) |

Conditioning on the quote is legitimate under a calibrated ladder (a rung at 11c then pays 11% of the time and the test is unaffected), but it shows how knife-edge the zero is: a band reaching 14c at 11 h would have held rungs of 12c (2026-08-25), 11c (2026-09-09) and 13c (2026-11-23), which all paid. I did not run that band (it would be another look).

## 2. Calibration by horizon, both wings

Rule A is cell.py's: the newest frame inside centre ±1 h. For hourly candles that is the window's low edge, so the real horizon is centre - 1 h (table shows the frame hour). Rule B takes the frame nearest the centre (the centre itself where it exists). Columns: P(hits ≤ observed) exact on mid, ask, 0.8 × mid and bid; P(hits ≥ observed) at the mid for the other tail.

**Rule A, upper wing (YES rungs 2-10c, hit = lowest-strike band rung pays YES):**

| cell | events | hits | E (mid) | P(<=obs) mid | P ask | P 0.8 x mid | P bid | P(>=obs) mid | frame h (median, range) |
|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD upper centre 3h rule A | 65 | 2 | 3.4450 | 0.322787 | 0.180539 | 0.475585 | 0.530179 | 0.86628 | 2.00 (2.0-2.5) |
| KXCOPPERD upper centre 6h rule A | 67 | 2 | 4.0050 | 0.227555 | 0.109549 | 0.372354 | 0.428706 | 0.915994 | 5.00 (5.0-5.5) |
| KXCOPPERD upper centre 9h rule A | 65 | 1 | 4.6050 | 0.0499527 | 0.0204752 | 0.110265 | 0.115968 | 0.991636 | 8.00 (8.0-8.5) |
| KXCOPPERD upper 11-13h newest frame (the scanned cell) | 61 | 0 | 4.7650 | 0.00696531 | 0.00234147 | 0.0194547 | 0.0202907 | 1 | 11.00 (11.0-11.0) |
| KXCOPPERD upper centre 15h rule A | 54 | 2 | 3.9300 | 0.237109 | 0.132071 | 0.384109 | 0.39794 | 0.911787 | 14.00 (14.0-14.0) |
| KXCOPPERD upper centre 18h rule A | 60 | 3 | 4.7700 | 0.287313 | 0.160952 | 0.46462 | 0.47001 | 0.865694 | 17.00 (17.0-17.0) |
| KXCOPPERD upper centre 24h rule A | 40 | 2 | 3.0350 | 0.405973 | 0.274605 | 0.558819 | 0.568995 | 0.818034 | 23.00 (23.0-23.0) |

**Rule A, downside wing (YES rungs 90-98c, hit = highest-strike band rung pays NO):**

| cell | events | hits | E (mid) | P(<=obs) mid | P ask | P 0.8 x mid | P bid | P(>=obs) mid | frame h (median, range) |
|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD mirror centre 3h rule A | 65 | 3 | 3.5550 | 0.520879 | 0.377636 | 0.683156 | 0.679672 | 0.698596 | 2.00 (2.0-2.5) |
| KXCOPPERD mirror centre 6h rule A | 63 | 3 | 4.2200 | 0.383432 | 0.260057 | 0.561238 | 0.535547 | 0.802989 | 5.00 (5.0-5.5) |
| KXCOPPERD mirror centre 9h rule A | 60 | 5 | 4.3000 | 0.741422 | 0.588539 | 0.871793 | 0.870654 | 0.43177 | 8.00 (8.0-8.5) |
| KXCOPPERD mirror centre 12h rule A (the scanned cell's mirror) | 54 | 4 | 3.9550 | 0.638093 | 0.490441 | 0.791731 | 0.781648 | 0.565111 | 11.00 (11.0-11.0) |
| KXCOPPERD mirror centre 15h rule A | 49 | 7 | 3.3600 | 0.982594 | 0.953376 | 0.995153 | 0.995471 | 0.0482864 | 14.00 (14.0-14.5) |
| KXCOPPERD mirror centre 18h rule A | 54 | 7 | 4.0850 | 0.951055 | 0.884403 | 0.984665 | 0.985405 | 0.111151 | 17.00 (17.0-17.5) |
| KXCOPPERD mirror centre 24h rule A | 30 | 4 | 2.4100 | 0.911638 | 0.839755 | 0.959481 | 0.960975 | 0.217788 | 23.00 (23.0-23.5) |

**Rule B, upper wing:**

| cell | events | hits | E (mid) | P(<=obs) mid | P ask | P 0.8 x mid | P bid | P(>=obs) mid | frame h (median, range) |
|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD upper centre 3h rule B | 66 | 4 | 3.5750 | 0.71392 | 0.534383 | 0.842891 | 0.870859 | 0.48331 | 3.00 (2.5-3.0) |
| KXCOPPERD upper centre 6h rule B | 65 | 2 | 4.4400 | 0.169869 | 0.0804724 | 0.302944 | 0.329735 | 0.942384 | 6.00 (5.5-6.0) |
| KXCOPPERD upper centre 9h rule B | 64 | 2 | 4.8900 | 0.123846 | 0.0560305 | 0.24186 | 0.25304 | 0.961256 | 9.00 (8.5-9.0) |
| KXCOPPERD upper centre 12h rule B | 47 | 2 | 3.7150 | 0.270755 | 0.161693 | 0.422109 | 0.427052 | 0.895275 | 12.00 (11.0-12.0) |
| KXCOPPERD upper centre 15h rule B | 59 | 1 | 4.5850 | 0.0503435 | 0.0208848 | 0.111129 | 0.115499 | 0.991583 | 15.00 (15.0-15.0) |
| KXCOPPERD upper centre 18h rule B | 59 | 3 | 4.7700 | 0.28712 | 0.161714 | 0.464526 | 0.467818 | 0.865877 | 18.00 (18.0-18.0) |
| KXCOPPERD upper centre 24h rule B | 51 | 3 | 3.8400 | 0.458216 | 0.283328 | 0.630653 | 0.670467 | 0.749613 | 24.00 (24.0-24.0) |

**Rule B, downside wing:**

| cell | events | hits | E (mid) | P(<=obs) mid | P ask | P 0.8 x mid | P bid | P(>=obs) mid | frame h (median, range) |
|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD mirror centre 3h rule B | 65 | 6 | 3.9750 | 0.899356 | 0.836178 | 0.961252 | 0.945952 | 0.205168 | 3.00 (2.5-3.0) |
| KXCOPPERD mirror centre 6h rule B | 59 | 3 | 3.8000 | 0.467686 | 0.323015 | 0.638086 | 0.635779 | 0.741367 | 6.00 (5.5-6.0) |
| KXCOPPERD mirror centre 9h rule B | 59 | 4 | 4.2250 | 0.583321 | 0.41226 | 0.751628 | 0.759281 | 0.618131 | 9.00 (8.5-9.0) |
| KXCOPPERD mirror centre 12h rule B | 44 | 3 | 3.1050 | 0.622923 | 0.480864 | 0.764494 | 0.76544 | 0.609131 | 12.00 (11.0-12.0) |
| KXCOPPERD mirror centre 15h rule B | 55 | 7 | 4.1700 | 0.945787 | 0.876155 | 0.982774 | 0.982951 | 0.120564 | 15.00 (14.5-15.0) |
| KXCOPPERD mirror centre 18h rule B | 53 | 6 | 3.9100 | 0.906914 | 0.802199 | 0.964747 | 0.969307 | 0.194075 | 18.00 (17.5-18.0) |
| KXCOPPERD mirror centre 24h rule B | 39 | 5 | 3.1550 | 0.908672 | 0.811482 | 0.962116 | 0.968359 | 0.204697 | 24.00 (23.5-24.0) |

Totals over the seven horizons (descriptive: the horizons reuse the same price paths, so no pooled P is claimed):

| wing | rule | hits | E mid | hits / E | horizons with hits < E | horizons with hits > E |
|---|---|---|---|---|---|---|
| upper | A | 12 | 28.555 | 0.420 | 7 | 0 |
| mirror | A | 33 | 25.885 | 1.275 | 2 | 5 |
| upper | B | 17 | 29.815 | 0.570 | 6 | 1 |
| mirror | B | 34 | 26.340 | 1.291 | 3 | 4 |

Reading:
- **12 h is the extreme point of a generally low upper wing, not an isolated cell.** Upper-wing hits are below the expectation at 7 of 7 horizons (rule A) and 6 of 7 (rule B): 12 hits against 28.555 expected (0.420) and 17 against 29.815 (0.570). Two more values sit at P about 0.05 (frame at 8 h: 1 hit vs 4.605, P = 0.0499527; at 15 h: 1 vs 4.585, P = 0.0503435), and only 11 h is below 0.02.
- **The downside wing says the opposite:** 33 hits against 25.885 (1.275, rule A) and 34 against 26.340 (1.291, rule B); most extreme, a 7-hit 14-h row against 3.36 expected (P(≥7) = 0.0482864). At the scanned hour itself the mirror is calibrated (4 hits vs 3.955).
- **One story or two: two.** A ladder that is simply too wide for the move left would show fewer hits than priced on BOTH wings. The upper wing is rich and the downside is not (slightly cheap). That is the shape of a skew premium (upside lottery overpaid) or of a sample that fell: the lowest-strike band rung, a proxy for the level, sits at 6.38-6.94 through 2026-11-12 and at 5.46-6.20 from 2026-11-16 to 12-17. With 16.6 weeks and one trend, the two cannot be separated, and a forward test on one more trend would not separate them either.

## 3. Placebo: identical test at 12 h, upper wing

KXWTI is keyed on its SETTLE instant (`fine.settle_of` with config `fine.settle_offset_s` KXWTI = 14400 s since 2026-12-18): in the candle sample only 1 of its 82 events is after that date, so the others have settle = close (19:30Z) and the window is counted to that; its frame hour is 11.5. The other three have no configured offset.

| cell | events | hits | E (mid) | P(<=obs) mid | P ask | P 0.8 x mid | P bid | P(>=obs) mid | frame h (median, range) |
|---|---|---|---|---|---|---|---|---|---|
| KXCOPPERD upper 11-13h newest frame (the scanned cell) | 61 | 0 | 4.7650 | 0.00696531 | 0.00234147 | 0.0194547 | 0.0202907 | 1 | 11.00 (11.0-11.0) |
| KXBRENTD upper 11-13h newest frame | 54 | 6 | 4.1100 | 0.886187 | 0.824074 | 0.955537 | 0.933959 | 0.226223 | 11.00 (11.0-11.0) |
| KXGOLDD upper 11-13h newest frame | 63 | 2 | 4.9850 | 0.115388 | 0.071657 | 0.230048 | 0.180525 | 0.964542 | 11.00 (11.0-11.0) |
| KXSILVERD upper 11-13h newest frame | 67 | 3 | 5.0100 | 0.252399 | 0.168546 | 0.425648 | 0.363434 | 0.886066 | 11.00 (11.0-11.5) |
| KXWTI upper 11-13h newest frame (settle keyed; 1 of 82 events carry the 4 h offset) | 79 | 7 | 6.1800 | 0.723972 | 0.616012 | 0.87956 | 0.82054 | 0.423729 | 11.50 (11.5-11.5) |
| four placebos pooled (same-day events of different series treated as independent) | 263 | 18 | 20.2850 | 0.349881 | 0.172212 | 0.728249 | 0.586561 | 0.734113 | 11.00 (11.0-11.5) |

`cell.py`-style NO results at the same window, by close day: KXBRENTD -2.67c (54 days, 6 losing), KXGOLDD +1.59c (63, 2), KXSILVERD +2.27c (67, 3), KXWTI -3.12c (78, 7; `cell.py` prints -3.05c over 79 events, by event instead of by day). The pooled row treats same-day events of different series as independent (they are not; the P is approximate).

Is copper special? Only weakly and not by much of a margin: Brent and WTI show a few more hits than priced (6 vs 4.11, 7 vs 6.18), gold and silver lean the same way as copper (2 vs 4.985 and 3 vs 5.01, P 0.115 and 0.252), copper alone is at 0.007. The chance that the smallest of five independent calibrated series is that low is 0.0343, before the 798.

## 4. Size on RECORDED frames (full frames, newest frame 10-14 h out, no candle)

Displayed contracts at the NO ask = the YES bid size of each band rung (YES mid 2-10c, spread ≤ 5c):

| close day | h | rungs quoted | band rungs | NO ask (c) per band rung | displayed at the NO ask | settled |
|---|---|---|---|---|---|---|
| 2026-12-21 | 10.45 | 9 | 0 | - | - | None |
| 2026-12-22 | 10.39 | 13 | 5 | 92, 95, 95, 97, 98 | 0.01, 501.01, 0.9, 1, 1 | True |
| 2026-12-23 | 10.35 | 11 | 2 | 95, 97 | 1, 17.51 | True |
| 2026-12-24 | 10.15 | 12 | 0 | - | - | None |
| 2026-12-28 | 10.09 | 9 | 3 | 94, 96, 98 | 0.09, 0.08, 1 | True |
| 2026-12-29 | 10.48 | 7 | 1 | 94 | 500.08 | True |
| 2026-12-30 | 10.41 | 9 | 1 | 95 | 0.08 | True |
| 2026-12-31 | 10.24 | 47 | 1 | 98 | 0.08 | True |
recorded events with a frame 10-14 h out: 8; with at least one band rung: 6; band rungs: 13
displayed at the NO ask, per rung: median 1, p10 0.08 (cell.py's definition), min 0.01, max 501.01; rungs showing under 10: 10 of 13; zero: 0
per event: best single rung median 9.255 (min 0.08, max 501.01); whole band summed median 9.84 (min 0.08, max 503.92); the paper engine fills half of what is displayed

Reading: events with a recorded book 8, with a band rung 6 (2026-12-21 and 12-24 had none), 13 band rungs. Per rung: median 1, p10 0.08 (`cell.py`'s definition: sorted[int(0.1 (n-1))]), min 0.01, max 501.01; 10 of 13 rungs show under 10 contracts. Per event the best single rung has a median of 9.255 and the whole band summed a median of 9.84; the paper engine fills half of what is displayed. The three rungs that show size are 501.01 (2026-12-22), 17.51 (12-23) and 500.08 (12-29), i.e. two resting bids of about 500 and one of 17; the other ten are dust (0.01 to 1). `cell.py` printed median 1, p10 0 for the 11-13 window. This is 8 events: it says the cell is **not tradeable at any size on the books the engine has recorded**, and nothing about the future.

## 5. What this test can and cannot show

Exact one-sided binomial, size at most 5%, p = the implied per-event hit probability, alternative = half of it. "First" = the smallest N at which the power reaches the level; "always" = from which N on it never falls back under it (the test is discrete, so power is a sawtooth in N).

Sample mean implied p = 0.0781; 3.68 band events a week in the candle sample (61 over 16.6 weeks). Break-even: the cell's net at zero hits is +2.99c on a mean mid of 4.67c, so NO breaks even at a true hit rate of about **0.64 of the implied mid** (half-spread and fee are the rest). "Half the implied rate" is therefore about break-even, not a fat edge: rejecting calibration is a weaker statement than making money.

p = 0.05: zero hits first rejects calibration at N = 59 events; power 50%: first at N = 181, always from N = 234; power 80%: first 361, always from 434; power 90%: first 506, always from 554 (calendar weeks at 3.68 events a week: 80% first 98.1, always 117.9)
| N events | reject if hits <= | exact size | power at half the implied rate | expected hits under implied | under half |
|---|---|---|---|---|---|
| 61 | 0 | 0.0437663 | 0.213443 | 3.05 | 1.52 |
| 100 | 1 | 0.0370812 | 0.283408 | 5.00 | 2.50 |
| 150 | 2 | 0.0181541 | 0.273409 | 7.50 | 3.75 |
| 200 | 4 | 0.0264468 | 0.438269 | 10.00 | 5.00 |
| 250 | 6 | 0.0313849 | 0.565714 | 12.50 | 6.25 |
| 300 | 8 | 0.0340658 | 0.66285 | 15.00 | 7.50 |
| 400 | 12 | 0.0355059 | 0.793972 | 20.00 | 10.00 |
| 500 | 16 | 0.0342902 | 0.872118 | 25.00 | 12.50 |
| 600 | 20 | 0.0319545 | 0.919669 | 30.00 | 15.00 |
| 800 | 29 | 0.03943 | 0.979582 | 40.00 | 20.00 |

p = 0.07: zero hits first rejects calibration at N = 42 events; power 50%: first at N = 129, always from N = 167; power 80%: first 257, always from 292; power 90%: first 343, always from 394 (calendar weeks at 3.68 events a week: 80% first 69.8, always 79.4)
| N events | reject if hits <= | exact size | power at half the implied rate | expected hits under implied | under half |
|---|---|---|---|---|---|
| 61 | 0 | 0.0119525 | 0.113806 | 4.27 | 2.13 |
| 100 | 2 | 0.0257885 | 0.315907 | 7.00 | 3.50 |
| 150 | 5 | 0.0447589 | 0.571417 | 10.50 | 5.25 |
| 200 | 7 | 0.0274171 | 0.59873 | 14.00 | 7.00 |
| 250 | 10 | 0.0338924 | 0.737779 | 17.50 | 8.75 |
| 300 | 13 | 0.0381187 | 0.829089 | 21.00 | 10.50 |
| 400 | 19 | 0.0422076 | 0.927117 | 28.00 | 14.00 |
| 500 | 25 | 0.0429399 | 0.968637 | 35.00 | 17.50 |
| 600 | 31 | 0.0419464 | 0.986384 | 42.00 | 21.00 |
| 800 | 43 | 0.0377595 | 0.99738 | 56.00 | 28.00 |

p = sample mean 0.078: zero hits first rejects calibration at N = 37 events; power 50%: first at N = 115, always from N = 149; power 80%: first 230, always from 262; power 90%: first 308, always from 338 (calendar weeks at 3.68 events a week: 80% first 62.5, always 71.2)
| N events | reject if hits <= | exact size | power at half the implied rate | expected hits under implied | under half |
|---|---|---|---|---|---|
| 61 | 1 | 0.0434714 | 0.307008 | 4.76 | 2.38 |
| 100 | 3 | 0.0424417 | 0.449659 | 7.80 | 3.90 |
| 150 | 6 | 0.0475025 | 0.630886 | 11.70 | 5.85 |
| 200 | 9 | 0.0460951 | 0.744032 | 15.60 | 7.80 |
| 250 | 12 | 0.0424978 | 0.818696 | 19.50 | 9.75 |
| 300 | 15 | 0.0382691 | 0.869711 | 23.40 | 11.70 |
| 400 | 22 | 0.0471795 | 0.956568 | 31.20 | 15.60 |
| 500 | 28 | 0.0353245 | 0.976296 | 39.00 | 19.50 |
| 600 | 35 | 0.0384846 | 0.991949 | 46.80 | 23.40 |
| 800 | 49 | 0.0409038 | 0.999075 | 62.40 | 31.20 |

p = 0.09: zero hits first rejects calibration at N = 32 events; power 50%: first at N = 100, always from N = 129; power 80%: first 199, always from 226; power 90%: first 266, always from 293 (calendar weeks at 3.68 events a week: 80% first 54.1, always 61.4)
| N events | reject if hits <= | exact size | power at half the implied rate | expected hits under implied | under half |
|---|---|---|---|---|---|
| 61 | 1 | 0.0223184 | 0.233563 | 5.49 | 2.75 |
| 100 | 4 | 0.0473867 | 0.529925 | 9.00 | 4.50 |
| 150 | 7 | 0.0350428 | 0.636799 | 13.50 | 6.75 |
| 200 | 11 | 0.0471587 | 0.807529 | 18.00 | 9.00 |
| 250 | 14 | 0.0323429 | 0.840197 | 22.50 | 11.25 |
| 300 | 18 | 0.0375846 | 0.913287 | 27.00 | 13.50 |
| 400 | 26 | 0.0437359 | 0.974702 | 36.00 | 18.00 |
| 500 | 34 | 0.0462459 | 0.992616 | 45.00 | 22.50 |
| 600 | 42 | 0.046678 | 0.997835 | 54.00 | 27.00 |
| 800 | 58 | 0.0444355 | 0.999811 | 72.00 | 36.00 |


On this sample's n = 61 at the mid p_e: reject at ≤ 1 hit (exact size 0.0430487), power 0.306071 if the true rate is half the implied.

What the test cannot show:
- It tests **calibration of the ladder** (the implied probability), which is not the same as profit: profit needs the true rate below the BID (yb - fee ≈ 0.64 × mid), and the rung is filled at displayed size 1.
- Exact P assumes independent days. Consecutive closes share a price path (a persistent drift or a vol shock changes every p_e together); that is the very regime the test is meant to detect, so the effective N is below 61 and the exact P is, if anything, too small. I made no correction.
- The zero-variance problem: a cell with no hit has no t (`cell.py`: "unproven: no losing day"). The likelihood test gives a number where t gives none, but the forward board and the vault both score t on close days (the vault's bar also demands a losing day), so neither can read this cell as it stands; one hit in the forward window ends the zero without proving anything.
- Candle quotes are hourly closing bids and asks with unknown size; the quote at the print hour may be stale, the spread on the scanned rung is 3.26c on average, and nothing says a taker could have had the price.
- No forward registration exists for this cell; a forward test would have to register the rule (window, band, lowest-strike rung, p = the mid at the frame) before the first event.

## 6. The honest count

**41 cells** of data were scored by this script (each in 4 price variants, 164 likelihood tests), plus the recorded-frame size table (1): **42**. They are: the scanned cell; its recorded-only and candles + recorded variants (2); exact hours 9, 10, 12, 13, 14, 15 (6); upper wing at centres 3, 6, 9, 15, 18, 24 under rule A (6; the 12 h one is the scanned cell); the downside wing at all 7 centres under rule A (7); the upper wing at all 7 centres under rule B (7); the downside wing at all 7 centres under rule B (7); the four placebos and their pool (5). The reproduction of the scan's cell and its mirror, the neighbouring-hit listing and the power grids are arithmetic on cells already counted, or on p alone.

Counted before my work and part of the selection this P sits under: the scan's 798 cells; the `cell.py` horizon rows (1, 2, 3 and 6 h, cell and mirror); the mirror; the KXWTI placebo; the `leads.py` 12 h (11.5-12.5) row. Not counted and not run: the 2-12c band, any other band, any other series as a cell of its own. Before the script I also printed event counts per window and hours-to-close per event (no outcomes) to design it, and I re-ran the whole script several times as I added the exact-hour table, the bid variant and the placebo chance line; the tables above are from the final run (md5 above), and no cell was added or dropped after seeing its number, except that the exact-hour table and the bid variant were added after I saw that the lead's own window (h = 12.0) had 2 hits and that the ask flatters the claim.

## Where that leaves the cell

- **Lead, null or unproven: unproven.** A nominal P of 0.007 to 0.020 (mid, 0.8, bid) from one hour out of seven, picked from 798, on quotes of unknown size, in one trending sample, with a median displayed size of 1 contract.
- What survives as a hypothesis, not a result: the upper wing of the copper daily pays less often than its price (0.42 to 0.57 of the implied count over 2-23 h, 0 to 4 hits a horizon) while its downside wing pays 1.28 to 1.29 times. A test of that is a different registration (both wings, one pre-declared horizon set, events not cells) and needs about 230 events at p = 0.078 for 80% power against half the implied rate: some 60 to 70 weeks of forward copper closes, or the hold-out via `holdout.py` if the desk decides to spend a look on an event-level registration the vault can score.
- Do not seat it and do not put the 11-13 window on the forward board as a cell: its only evidence is the window edge.
