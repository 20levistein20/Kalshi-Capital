# P4: does the AAA daily shoulder (NO, YES mid 10-25c) extend past the last hour? (2027-01-02, Quant P4, bell C)

Question (the desk's stated limit is rung rarity, so: would a wider window give P4-07 more rungs at the same edge?).
Measured with `scripts/cell.py --series KXAAAGASD --band 10-25 --side no --placebo KXWTI`, three windows, in sample
only (hold-out not opened), each run filed beside this note (`p4-aaagasd-shoulder-h<lo-hi>-2027-01-02.md`).
`--tried` was 798 for the first reading, 801 for the filed re-runs (the three windows are 3 more looks on the same cell).

| window (h to close) | close days | net / day | t | losing days | halves | mirror YES 75-90c |
|---|---|---|---|---|---|---|
| 0.5-1.5 (P4-07's) | 39 | +9.10c | 2.56 | 2 | +13.99 / +4.45 | -6.91c (t -0.90) |
| 1.5-2.5 | 39 | +4.70c | 0.94 | 4 | +8.90 / +0.71 | -2.59c (t -0.43) |
| 2.5-3.5 | 46 | +5.39c | 1.33 | 4 | +10.25 / +0.53 | +0.47c (t 0.09) |
| 6 (table row) | 68 | +0.10c | 0.02 | - | - | +0.64c |

Reading: past one hour the cell is positive on paper but NOT told apart from luck (t 0.94, 1.33), the second half is
about zero at every wider window (+0.71c, +0.53c) and the one-hour cell's own second half has already fallen from
+13.99c to +4.45c. KXWTI placebo: +2.09c, t 0.37 at the same hour. So the shoulder is a last-hour property, as
HO-FUND-005 (CONFIRMED, one hour) says; widening P4-07's window to 2 or 3 hours is a MEASURED NULL on these
numbers, not a lead. Recorded books (4 events in the hour, 2 in the wider windows) are days, not months.
What it does NOT say: it does not re-test P4-07's fast clock (FW-P4-003 does) or any other band.

Decision: no file written, nothing seated, nothing added to the board (no gated, unseated file with a live lead).
Do not spend a hold-out look or a board slot on 2-3 h AAA daily shoulders.
