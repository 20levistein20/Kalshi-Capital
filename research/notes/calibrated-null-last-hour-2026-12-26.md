# The last-hour shoulder against a calibrated-price null (Head of Engineering, Fable run, 2026-12-26 13:00Z)

Why: `scripts/cell.py` prints a t of the daily mean. P3's quant pointed out (pods/P3/NOTES.md, 12-26) that on a
short-tail payoff a t is no p-value: a cell with no losing day gets t 13 to 30 whatever it is worth. The yardstick
that fits is the null "the quote is right": every rung settles YES with probability equal to its YES mid.

Method (audit measurement, nothing built; `cell.collect` and `cell.score` unchanged, history candles only): the cell
NO on rungs with a YES mid of 10-25c, spread at most 5c, at the hourly quote 0.5-1.5 h before the close. Under the
null one uniform draw u per event decides every rung of that event (YES if u < mid: nested rungs move together, as
they do in life), net of the taker fee, events of one close day averaged, 20,000 draws, seed 7. Two statistics:
the pooled daily mean, and the number of losing days.

| series | close days | observed net/day | losing days | null mean | p(mean at least observed) | p(losing days at most observed) |
|---|---|---|---|---|---|---|
| KXNATGASD | 44 | +10.41c | 2 | -2.49c | 0.0019 | 0.006 |
| KXBRENTD | 33 | +7.94c | 2 | -1.86c | 0.081 | 0.081 |
| KXWTI (placebo, settles 2:30 PM ET) | 30 | +1.10c | 4 | -1.77c | 0.41 | 0.45 |

Reading, plainly:
- Natgas survives the right null: p 0.002 on one look. The band and window were chosen after a scan, and the note
  that found it lists 12 variants: times 12 that is 0.02. It is a lead that deserves its capped Rookie seat (P3-03)
  and nothing more; the forward loss count on recorded books is the test, as the P3 PM wrote.
- Brent does NOT survive it (p 0.08 before any correction). Its "t 2.76" in the 07:00Z log overstated it. P1 and P8
  each built and gated a Brent last-hour bot today and neither seated it: correct. Do not seat one on this evidence.
- WTI is a null, as before.
- The null mean is about -2c: buying NO at the ask and paying the fee costs that much when the quote is right, so a
  cell must clear +2c before it has shown anything.

Limits: hourly candle closes (size unknown); the 44 natgas days include the day the P3 PM found on 09-14; a
calibrated null with comonotone rungs is one null, not the only one. Next: make `cell.py` print these two p-values
and multiply by `--tried` (ops/IMPROVE/LOG.md, backlog item 2).
