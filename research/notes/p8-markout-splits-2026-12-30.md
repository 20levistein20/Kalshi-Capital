# P8 markout splits, 2026-12-30 (measurement only: no bot, no edge claim)

**Result: a null by construction. All 206 verdict lines the tool printed are `TOO FEW DAYS`. There is no LEAD, no CLOSED and no
"not told apart from zero" line to quote. The data holds 3 to 4 UTC days per cell and the tool counts nothing under 6.**
The prior is negative and nothing here moves it. No maker book is shown positive after fee by anything that counts.

Files: `p8-markout-splits-2026-12-30.prereg.txt` (the plan, written and hashed before any run), `.out.txt` (raw output).
sha256 prereg `1ce37fb52a2732bfbfb2efd632dbdb7365a49850e07f916aa9f76a02fe3410d8`;
sha256 out `5f5fba976dc7ecb4b157194b5bbefe535e13c80c1e843182e65ec24ee210d97d`.
Tool: `scripts/markout.py` (shared; no new markout script written), `--h 120,300,1800 --mark 300`, repo HEAD `4d584e2`.

## What was run
70 commands, as pre-registered: 7 series x 5 splits (ttc, band, spread, dir, size) x 2 (`--by und` and the default). 70 exit 0, 0 failed.
The batch ran twice: both runs byte-identical (`cmp`), so the data gained no tick between them (last step in both: 12-30 21:45Z).
Run 1 was a first attempt that ran the commands one after another and hit the 10-minute tool timeout after 21 commands. I discarded it and did not use it.
Both kept runs used 4 parallel jobs, one output file per command, joined in prereg order.

**Looks.** The plan implies 70 looks (command runs). Two things make that number soft.
1. `--by und` is redundant here. For every one of the 35 series x split pairs the `--by und` run printed exactly the same cells and numbers as the default
   (each series maps 1:1 to one underlying: GOLD, SILVER, WTI, BRENT, NG, AAAGAS, AAADSL). So there are 35 independent runs and 103 unique cells; the other 35 runs and 103 cells are copies.
2. The tool counts its own looks as cells x 4 judged books (join, mk+1, follow, fade) per run: 206 cells x 4 = 824 over all 70 runs, 103 x 4 = 412 over the unique cells.
   The books `aggr`, `mk@touch` and `mk+1 exit` are not judged but are read below, which is more looks again.
   No unregistered extra command was run.

**Bonferroni bar.** The tool printed none: its bar is only printed on lines for cells with 6 or more days, and there were none.
Computed from its own `bar()` (two-sided 5%, `|t|` never under 3.0), not printed by it:
- per run (2 to 4 cells x 4 books = 8 to 16 looks): `|t|` 3.00 (the floor);
- over the 103 unique cells (412 looks): 3.84; over all 206 cells (824 looks): 4.01; over 70 command looks: 3.38.

## Days the tool used, per series (UTC)
First and last step the tool classified (the same in all 10 runs of each series, and in both runs of the batch).

| series | und | first step | last step | UTC days | steps | unique cells | max days in a cell | max close days in a cell |
|---|---|---|---|---|---|---|---|---|
| KXGOLDD | GOLD | 12-28 19:03Z | 12-30 21:45Z | 12-28, 29, 30 | 1729 | 15 | 3 | 2 |
| KXSILVERD | SILVER | 12-28 19:03Z | 12-30 21:45Z | 12-28, 29, 30 | 755 | 15 | 3 | 2 |
| KXWTI | WTI | 12-28 20:32Z | 12-30 21:45Z | 12-28, 29, 30 | 1245 | 15 | 3 | 2 |
| KXBRENTD | BRENT | 12-28 19:03Z | 12-30 21:45Z | 12-28, 29, 30 | 606 | 15 | 3 | 2 |
| KXNATGASD | NG | 12-28 19:03Z | 12-30 21:45Z | 12-28, 29, 30 | 1059 | 15 | 3 | 2 |
| KXAAAGASD | AAAGAS | 12-27 02:01Z | 12-30 21:45Z | 12-27, 28, 29, 30 | 1316 | 14 | 4 | 4 |
| KXDIESELD | AAADSL | 12-27 02:01Z | 12-30 21:45Z | 12-27, 28, 29, 30 | 529 | 14 | 4 | 4 |

All years 2026. Days are UTC trade days at a horizon and UTC close days at `settle`. Cells far from a close (3-24 h, 1-7 d, over 7 d) exist only from 12-29 19Z
(the `pv` rows), so they hold 1 to 2 days. Days per cell over the 103 unique cells: 1 day x2, 2 days x14, 3 days x64, 4 days x23. Maximum 4, against the 6 needed.
Close days per cell (settle rows): 0 in 9 cells, 1 in 7, 2 in 62, 3 in 3, 4 in 22. Only KXAAAGASD (12 cells) and KXDIESELD (13 cells) have any cell with 3 or more close days, the bar for the settle leg.

## Cells whose verdict is not `TOO FEW DAYS`
- aggr: none. mk@touch: none. join: none. mk+1: none. follow: none. fade: none.
- LEAD lines: none to quote. Every one of the 206 verdict lines reads `TOO FEW DAYS (n of 6): count nothing` with n = 1 to 4.

## Maker books: is any cell positive after fee?
Nothing that counts, because nothing reaches 6 days. Read as description only, over the 103 unique cells, at the +300 mark (net of each book's own fee, mean of 1 to 4 day means):

| book | cells with a +300 value | cells with mean > 0 |
|---|---|---|
| aggr | 101 | 4 |
| mk@touch (first in line, an upper bound) | 101 | 27 |
| join | 101 | 13 |
| mk+1 | 88 | 10 |
| follow | 101 | 2 |
| fade | 101 | 4 |

The cells with a positive `join` or `mk+1` mean, each at most 4 days, all `TOO FEW DAYS`. In cents a contract; (positive days/days); settle = held to the result with its close days:
- join: KXGOLDD spread 3+ ticks +3.76 (2/3), settle +3.50 on 2; KXGOLDD size 10-99 +0.62 (1/3), settle +11.49 on 2; KXSILVERD band over 85c +2.08 (2/3), settle -1.70;
  KXWTI band over 85c +1.16 (2/2), settle +0.27; KXWTI spread 3+ +0.43 (1/2), settle +5.35 on 1; KXWTI size 1-9 +0.34 (1/2); KXBRENTD ttc 3-24 h +1.28 (2/2), no settle;
  KXBRENTD spread 3+ +2.66 (3/3), settle -9.57; KXNATGASD size 1-9 +0.25 (2/3), settle -3.14; KXGOLDD ttc 1-7 d +0.57 (1/2);
  KXDIESELD band over 85c +7.84 (2/4), settle +20.64 on 4; KXDIESELD dir taker bought YES +0.17 (3/4), settle +11.46; KXDIESELD size 1-9 +6.06 (3/4), settle +14.59 on 4.
- mk+1: KXGOLDD band under 15c +0.73 (1/3), settle -8.29; KXGOLDD spread 3+ +2.97 (2/3), settle +2.50; KXGOLDD dir bought YES +0.11 (1/3), settle +10.31; KXWTI spread 3+ +0.54 (1/2);
  KXBRENTD ttc 3-24 h +0.40 (1/2); KXBRENTD ttc 1-7 d +0.64 (1/1 day); KXNATGASD ttc 3-24 h +0.92 (2/2);
  KXDIESELD band over 85c +2.38 (3/4), settle +16.43; KXDIESELD dir bought YES +0.92 (3/4), settle +12.40; KXDIESELD size 1-9 +6.97 (4/4), settle +11.93 on 3.
- mk@touch (an upper bound, not you): 27 cells positive at +300, 18 of them KXAAAGASD (9) or KXDIESELD (9), at +0.04 to +2.63c, e.g. KXAAAGASD size 10-99 +0.29 (4/4), settle +2.40 on 4.

Reading it. These are 1 to 4 numbers per cell, picked after the fact from 103 cells x 4 books, and the tool refuses to count any of them. The KXDIESELD and KXAAAGASD positives sit in cells with
141 to 288 steps on 4 days, and a +7c mean on 4 days is a few large days, not a rate. `join` is positive in 13 of 101 cells and `mk+1` in 10 of 88; both are mostly the opposite sign, and KXAAAGASD has no positive `join` cell at all
(its 9 positive `mk@touch` cells are all under +0.6c and the displayed queue removes them). I make no edge claim and recommend none.

## Caveats to quote with any number here (the tool's own)
One print a step at `last` (a step can hold several prints on both sides; `aggr` prices the whole step at the last one). The `join` queue is the size displayed up to 200 s before the trade
(cancels and hidden joins not seen). A far step exists only since 12-29 19Z. A horizon mark far from a close is the next recorded row, 2 to 32 minutes later (the +300 median lags printed run from
about 240 s to over 690 s). The size a resting quote would have been given is not modelled. A LEAD is something to replay and pre-register, not a seat.

## What would change this
Nothing in this batch. The clock is the days: the `pv` far-from-close rows started 12-29 19Z, so the far cells reach 6 days on about 2027-01-03, and the near-close cells of the five
non-AAA series (3 days each, from 12-28) on about 2027-01-02 (the AAA gas and diesel ones, from 12-27, on about 01-01). Rerun this same plan then, and register the looks again.

## Not mine
The scratchpad held three files `explore1.py` to `explore3.py` that I did not write and did not run.
