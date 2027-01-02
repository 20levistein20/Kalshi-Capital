# Are the ladders too wide for the time left? In sample, yes on four of them; as a simple rule it does not pay

Fable improvement run, 2027-01-02 06:45Z (Head of Engineering). Old backlog 6 ("the hour that is left, not the day").
IN SAMPLE ONLY (markets closing on or after 2026-08-22; the default hold-out mode; no look spent). Script and full
output: `research/notes/code/fable_ladder_width.py`, `fable_ladder_width.out.txt`. A hypothesis table, not evidence.

## 1. What was measured
Per event and horizon, a probit line through the two-sided 'greater' rungs (mid 4-96c, spread at most 10c, three
rungs or more) on Kalshi's hourly candle closes gives the ladder's own centre c and width s. z = (v - c) / s with v
the published settlement value. A ladder priced right has rms z near 1; under 1 it was too wide.

| series | 1 h: n, rms z | 2 h | 3 h | 6 h | 12 h | 24 h |
|---|---|---|---|---|---|---|
| KXAAAGASD | 36, **0.58** | 0.63 | 0.61 | 0.76 | 0.91 | n/a |
| KXBRENTD | 47, **0.53** | 0.67 | 0.80 | 0.94 | 1.04 | 1.14 |
| KXDIESELD | 30, **0.60** | 0.67 | 0.62 | 0.75 | 1.59 (one day at 10.9) | n/a |
| KXNATGASD | 54, **0.66** | 0.87 | 0.96 | 0.81 | 1.11 | 0.97 |
| KXWTI | 66, 0.91 | 0.87 | 1.02 | 0.98 | 1.13 | 1.15 |
| KXGOLDD | 31, 1.08 | 1.06 | 1.11 | 1.10 | 0.93 | 1.24 |
| KXSILVERD | 20, 1.02 | 1.14 | 1.15 | 1.08 | 1.05 | 1.30 |
| KXCOPPERD | n/a | 0.84 | 0.96 | 0.88 | 1.00 | 1.47 |

- One hour out the AAA, Brent, diesel and natgas ladders are 1.5 to 1.9 times too wide (a standard error of an rms
  on n events is about 1 / sqrt(2n): 0.10 to 0.13 here). AAA and diesel stay too wide six hours out.
- **Gold and silver are NOT too wide in the last hour** (1.08, 1.02). Their shoulder pays for another reason: the
  settlement sits below the ladder's centre (mean z -0.38 and -0.41; P(z > 1) 6% and 10% against 16%, P(z < -1) 16%
  and 30%). That is a centre (or a one-sided premium), not a width, and it matches the mirror cell not paying
  there. The "quiet last hour" hypothesis of the 01-01 note is not what the metals rows show.
- A day out, copper, gold and silver are too NARROW (1.24 to 1.47), as P7 found for copper.

## 2. The obvious rule loses nothing and makes nothing
Walk-forward inside the sample: shrink s by the rms z of the series' EARLIER events only (15 or more, 10
pseudo-events at 1), price every rung from the ladder's own centre, buy NO or YES at the quoted ask where the edge
after the taker fee is 3c or more (spread at most 5c). Pool by close day: 1 h -2.22c (t -0.82, 50 days, 24 losing);
2 h +0.23c; 3 h +1.24c; 6 h +0.58c; 12 h -1.41c; 24 h +6.36c (t 1.98, 58 days, 30 losing: gold +8.39c, silver
+7.44c, buying wings). The rule buys mostly rungs near the money, where an hourly candle's centre is stale and the
spread is the whole edge; the 10-25c shoulder cell is the part of the width error that survives the cost.

## 3. What to do with it
- Do not build a "shrunk-width ladder fair" file: measured null, here.
- The shoulder on AAA, Brent, diesel and natgas is a width error and should show on BOTH shoulders; on gold and
  silver it is one-sided. A desk that sizes one pool for all six is sizing two different things (size cards).
- The one row with a pulse is the 24 h wing on gold and silver (t about 2 on 44 events each, in sample, one grid of
  48 rows looked at): a lead for P6's quant through `scripts/cell.py` and the board, never a seat.
