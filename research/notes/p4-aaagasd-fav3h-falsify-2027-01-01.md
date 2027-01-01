# Falsifying P4's lead: buy YES on KXAAAGASD rungs at a YES mid of 90-98c, 2.5-3.5 h before the close

2027-01-01. Paper only. Every number below is in `p4-aaagasd-fav3h-falsify-2027-01-01.out.txt`, produced by
`p4-aaagasd-fav3h-falsify-2027-01-01.py` (read-only; `scripts/cell.py` functions and `engine.panel` default readers;
no `holdout=`, no `set_holdout`, `data/meta/panel/history/` never opened). Data: candle closes 2026-08-23..12-14 and the
recorded books 12-19..12-31 (days, not months).

## Looks counted

**12 `cell.py` runs** in this task (runs 1-12 in the RUN LOG of the out file), `--tried` 798, 799, ... 809 (798 + runs made
before each one). So this lead has now had **810 cells** looked at fund-wide. Each run also prints 4-7 horizon rows and a
mirror row; those are not counted in `--tried`. The Part 2 tables are my own cuts of the same 64 days (about a dozen
sub-cut tables); treat any subgroup read from them as a post-hoc look, not evidence.

**The hourly grid makes "neighbouring windows" fewer than they look.** History frames are one closing quote an hour, at
hh:00 ET against a 23:59 ET close, i.e. 0.98, 1.98, 2.98 ... h before the close. So `--h 2-3` and `--h 2.5-3.5` score the SAME
frame (2.98 h): runs 1 and 2 are identical to the line (+3.01c, t 3.65, 64 days). Likewise `--h 3-4` and `--h 3.5-4.5` are the
3.98 h frame (runs 3, 4 identical). The independent points are the frames at 0.98, 1.98, 2.98, 3.98, 4.98, 5.98, 7.98 h.

## 1. The cell and its neighbours (cell.py, quoted whole)

The lead, reproduced (run 1):

`**Verdict (pool by close day): holds on candle quotes: +3.01c a contract, t 3.65, 1 losing of 64 close days, worst -46.7c, halves +2.01c / +4.02c. A lead to confirm on recorded books, not a seat on its own.**`

Horizon profile, same cell ("hours to close" is the window centre; the frame scored is the hourly close 1 minute before it: 0.98, 1.98, 2.98 ... h):

| hours to close | cell days | cell net / day | cell t | mirror days | mirror net / day | mirror t |
|---|---|---|---|---|---|---|
| 1 | 53 | +0.88c | 0.42 | 71 | +3.73c | 17.67 |
| 2 | 59 | +1.91c | 1.09 | 71 | +2.32c | 1.71 |
| 3 | 64 | +3.01c | 3.65 | 72 | +1.11c | 0.59 |
| 4 | 66 | +2.60c | 1.70 | 79 | +0.31c | 0.15 |
| 5 | 60 | +2.60c | 1.57 | 69 | +1.12c | 0.56 |
| 6 | 68 | +1.26c | 0.61 | 74 | +1.11c | 0.57 |
| 8 | 76 | -0.00c | -0.00 | 81 | -0.99c | -0.41 |

Neighbouring windows (runs 3, 5, 6; runs 2 and 4 repeat runs 1 and 3 exactly) and bands (runs 7-9), pool lines:

- run 3, YES 90-98, 3-4 h: `positive but not told apart from luck: +2.60c over 66 close days, t 1.7 (bar 2.0).` line `| KXAAAGASD | 66 | 72 | 94.8c | 0.99 | +2.60c | 1.70 | 1 | -96.3c | +0.78c | +4.42c |`
- run 5, YES 90-98, 4-5 h: `positive but not told apart from luck: +2.60c over 60 close days, t 1.57 (bar 2.0).` line `| KXAAAGASD | 60 | 69 | 94.6c | 0.99 | +2.60c | 1.57 | 1 | -94.4c | +0.45c | +4.76c |`
- run 6, YES 90-98, 5-6 h: `positive but not told apart from luck: +1.26c over 68 close days, t 0.61 (bar 2.0).` line `| KXAAAGASD | 68 | 79 | 94.7c | 0.97 | +1.26c | 0.61 | 2 | -97.2c | -2.04c | +4.57c |`
- run 7, YES 85-90, 2.5-3.5 h: `not evidence yet: 19 close days, 20 needed.` line `| KXAAAGASD | 19 | 19 | 87.5c | 0.95 | +5.40c | 1.03 | 1 | -88.7c | +0.15c | +10.12c |`
- run 8, YES 95-98, 2.5-3.5 h: `unproven: no losing day in 43 (a short-tail book has shown nothing until it has lost).` line `| KXAAAGASD | 43 | 45 | 96.6c | 1.00 | +2.40c | 18.11 | 0 | +0.9c | +2.04c | +2.75c |`
- run 9, YES 90-95, 2.5-3.5 h: `positive but not told apart from luck: +2.26c over 26 close days, t 0.58 (bar 2.0).` line `| KXAAAGASD | 26 | 26 | 92.6c | 0.96 | +2.26c | 0.58 | 1 | -94.4c | -1.44c | +5.96c |`

**Read.** The MEAN is smooth: +0.88 / +1.91 / +3.01 / +2.60 / +2.60 / +1.26 / 0.00c from 0.98 h out to 7.98 h out, a hump
between 2 and 5 h, and it is +2.3 to +5.4c in every price band at 2.98 h. The T is not: 3.65 at 2.98 h against 1.70, 1.57 (the
3.98 and 4.98 h frames, same mean +2.60c) and 1.09 / 0.61 on the other side. **The t spike is the size of one loss, not a
difference in mean**: every cell has 1 (or 2) losing days; at 2.98 h the losing day is -46.7c, at 3.98 and 4.98 h the worst
day is -96.3c and -94.4c. Bands 95-98 (0 losses, t 18.11) and 85-90 / 90-95 carry no information about price structure: a
book with no loss has an undefined sd, and one with one loss is a one-observation test.

**Why -46.7c is not -94.4c (the lead's t leans on this).** The losing day is `K:KXAAAGASD-26SEP18` (Friday): two nested in-band
rungs at the 2.98 h frame, 4.4650 (bid 0.96 / ask 0.99, won, +0.9c) and 4.4700 (bid 0.91 / ask 0.94, lost, -94.4c). The print
came in at 4.4687, 0.13c below the 4.4700 floor, after a +3.01c rise on the day (previous print 4.4386). cell.py averages nested rungs
into one day: (+0.9 - 94.4) / 2 = -46.7c. Scored rung by rung there are 71 rungs, 70 hits, **+2.34c, t 1.66** (my `rung-level`
line); scored by the event's worst rung, **+2.11c, t 1.36**. Calibration null: a 95c bet has sd about 21c, not the 6.6c the
sample sd shows with one loss; total net over sqrt(sum p(1-p)) gives **z 1.23** for the lead (0.74-1.03 for the neighbours), and
P(at most one loss in 64 days | break-even win rate about 95.6%, price plus fee) = **0.296**. Those z values and that probability are my own
arithmetic, not cell.py's.

With 798 looks already behind this cell, a t of 3.65 on a one-loss sample is what selection would be expected to
pick out; it is not what a 2.3c edge with an honest sd looks like (rung-level t 1.66).

## 2. Decomposition of the 64 candle close days (2026-08-23 .. 2026-12-14)

Reproduction: `64 close days, 71 rungs, mean +3.01c, t 3.65, losing days 1, worst -46.7c`. Winning days: 63, mean +3.80c, min
+0.93c, max +8.42c (a 95c bet pays 1-8c; there are no big days, so it does not rest on a few days: dropping the 5 best days
leaves +2.59c t 2.96, the 10 best +2.22c t 2.36). It rests on the single loss not repeating.

By month (days, net/day, losing): Aug 7 +4.80c 0; **Sep 24 +1.16c 1 (the -46.7c day)**; Oct 21 +4.04c 0; Nov 10 +4.01c 0; Dec 2 +3.26c 0.
The candle window ends with 2 December days (last 12-14) and 10 November days.

By weekday: Mon 12 +3.85c; Tue 10 +3.26c; Wed 11 +4.67c; Thu 13 +3.95c; **Fri 6 -4.68c (1 losing: Sep 18)**; Sat 7 +3.93c; Sun 5 +2.42c.
Nothing but the one day.

By the AAA move on the print day (print minus previous day's print, ex post): `rose` 22 days +1.44c 1 losing (mean move 1.95c);
`flat` (|move| <= 0.10c) 4 days +4.44c; `fell` 38 days +3.78c 0 losing. By size of the move: small 23 days +3.59c, mid 20 days
+4.08c, big 21 days +1.37c (1 losing). The loss came on a day the national average rose +3.0c: the risk is a big up-move
after the quote. This uses the ex-post print, it cannot be traded on; only "a rung above the previous print" can be known:

Rungs by where the floor sits against the previous day's print (ex ante, cents): floor more than 1c ABOVE the previous
print: 10 rungs, hit 0.90, -5.89c (the loss is here); floor 0-1c above: 8 rungs +3.26c; 0-1c below: 27 rungs +3.97c; 1-2c below: 11 +3.47c;
2-4c below: 15 +3.54c (all hit). Filtering on it would be a new cell found after the loss on 10 rungs, so it is a hypothesis
for the forward board, not a result.

By distance of the rung below the ladder centre at the quote (strike where the YES mid crosses 50c): under 1c 56 rungs +2.33c (hit 0.98,
mean ask 95.6c); 1-2c 11 rungs +2.37c; 2-3c 3 rungs +2.48c. So the bet is on the rung or two just under the centre (56 of 71
within 1c below it); no rung-type contrast is available (nearly all are adjacent to the centre). By price: ask 90-93c 6 rungs +8.11c;
93-95c 12 rungs -2.26c (hit 0.92, the loss); 95-97c 17 rungs +4.17c; 97-99c 31 rungs +2.22c. By nesting: a single in-band rung
57 rungs +3.86c; two nested 14 rungs -3.88c (the loss day again).

**Was there an ask?** On a bit over half the days. At the 2.98 h frame 120 days had a quote; the lead cell has a tradable in-band
rung (mid 90-98c, two-sided, spread <= 5c) on **64 of 120 days; 56 days had none** (57 days one rung, 7 days two). 469 rungs with a
YES bid of 89-99c on those frames had **no ask at all** (bids: 99c 404, 98c 60, 97c 4, 95c 1; all 469 resolved YES; they are above the band
and cannot be bought). So the lead trades one rung on a bit over half the days, exactly the rung that has moved from "no ask" to
"asked 94-99c". Mean ask of the scored rungs 95.99c, mean bid 94.27c, mean spread 1.72c. Candle closes carry no size.

## 3. Recorded books (12-19 to now): days, not months

12 settled recorded events have a frame in the window (the 13th, 27JAN01, has no result yet). Newest frame in 2.5-3.5 h (cell.py's
rule; fine frames put it at 2.5-2.6 h). Fee = 0.07 x p x (1-p) rounded up to the cent for ONE contract (so 1c on a 94-97c ask),
beside cell.py's 100-lot average:

| event | frame (UTC) | h to close | rung | bid | ask | ask size | result | net 1-lot fee | net 100-lot fee |
|---|---|---|---|---|---|---|---|---|---|
| K:KXAAAGASD-26DEC23 | 12-23 02:28 | 2.51 | 3.3550 | 0.95 | 0.96 | 4098 | YES | +3.0c | +3.7c |
| K:KXAAAGASD-26DEC26 | 12-26 02:26 | 2.54 | 3.3500 | 0.94 | 0.95 | 1030 | YES | +4.0c | +4.7c |
| K:KXAAAGASD-26DEC27 | 12-27 02:27 | 2.53 | 3.3400 | 0.96 | 0.97 | 747 | YES | +2.0c | +2.8c |
| K:KXAAAGASD-26DEC30 | 12-30 02:25 | 2.56 | 3.3350 | 0.94 | 0.95 | 767 | YES | +4.0c | +4.7c |

The other 8 days (DEC20, 21, 22, 24, 25, 28, 29, 31) have NO rung in the band: every rung with a bid had bid 0.99 with no ask, or the first
asked rung was already 0.98/0.99 (e.g. `K:KXAAAGASD-26DEC24 ... 3.3500 0.98/0.99 x8653`). Result: **4 close days with a rung, 4 wins, 0 losses, net
+3.25c a day with the 1-lot fee, +3.96c with the 100-lot fee (min +2.0c)**. At the frame nearest 3.0 h (+-5 min): 5 days with a rung (DEC23, 24,
26, 27, 30), 5 wins, +2.80c (1-lot) / +3.54c (100-lot), asks 0.95-0.98, ask sizes 1028-3051. Displayed ask size is 747-4098 contracts.
**This is 4-5 days out of 12: it shows the quote and its size exist on about a third of the days, not that the cell pays.** There was no loss in these days; the lead's one loss was on a +3.0c rise day and I did not check whether any recorded day moved that much.

## 4. Placebos (cell.py, never pooled; run 1 per-series lines and runs 10-12)

- `| KXDIESELD (placebo) | 66 | 83 | 95.0c | 0.99 | +2.26c | 1.44 | 1 | -98.1c | +3.45c | +1.07c |`. Sign positive, t 1.44, one loss of -98.1c. Its horizon profile (run 10, labels 1/2/3/6): +3.15c (t 13.19) / +2.02c (1.29) / +2.26c (1.44) / +2.54c (1.71): **flat in horizon, no hump at 3 h.**
- `| KXAAAGASW (placebo) | 8 | 10 | 95.3c | 1.00 | +3.61c | 6.04 | 0 | +1.9c | +2.79c | +4.43c |` 8 days, no loss: verdict "not evidence yet: 8 close days, 20 needed".
- `| KXDIESELW (placebo) | 2 | 2 | 96.0c | 1.00 | +1.86c | n/a | 0 | +0.9c | +0.93c | +2.79c |` 2 days: nothing.

All three placebos are positive too. AAA and diesel move together and the fuel ladders share a construction, so these are not independent tests;
at best they say the sign is not AAA-specific, and the diesel line shows no 3-hour peak.

## Verdict

**Spike in t, not in mean; and the t is an artefact of averaging one loss.** The mean is a smooth positive function of horizon (+1.91c at
1.98 h, +3.01c at 2.98 h, +2.60c at 3.98 h and 4.98 h, +1.26c at 5.98 h, 0.00c at 7.98 h) and of price (+2.26 to +5.40c in every band), with the
neighbouring t values at 1.09, 1.70, 1.57, 0.61 against the lead's 3.65, and the whole t contrast is that the one losing day costs -46.7c
at 2.98 h (two nested rungs averaged) and -94 to -96c at 3.98 and 4.98 h. Rung by rung the lead is +2.34c, t 1.66; against a break-even coin
the z is 1.2 and a 1-loss-in-64 record has probability 0.30 at a fair price; the decomposition shows it rests on one loss not recurring
(the 63 winning days pay 0.9-8.4c each, so it does not rest on a few big days), the one loss came on a +3.0c rise day on a rung the print missed by 0.13c
and is the only day that tells the tail, and the band has a tradable ask on 64 of 120 days (4 of 12 recorded, 747-4098 displayed). A rough power
figure: a 2.3c edge against a 21c null sd needs about 700 rung-days for t 3, more than three years at 0.6 rungs a day. **I would not seat it. Put it on the forward board only**, scored rung by rung (not averaged by day) with the loss-day
filter (rung above the previous day's print) written down as a hypothesis before any bet, and with the bar the board sets (t 3.12). Do not quote
"t 3.65, 1 of 64" as evidence: it is the best of seven frames and 810 looks, on a sample whose sd is set by one loss.
