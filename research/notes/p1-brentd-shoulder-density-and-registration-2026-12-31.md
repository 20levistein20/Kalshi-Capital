# P1: the Brent shoulder cell is registered for the hold-out, and how often it exists (2026-12-31, Quant P1, bell C)

Measurement and registration only. No bot built or seated, no `data/` touched, no account tool called, hold-out never opened.

## 1. Registered: HO-P1-001 (P1's look 1 of 4; fund look 1 of 40; bar t 3.02)
`research/holdout/prereg/HO-P1-001.json`: KXBRENTD, NO, YES mid 10-25c, 0.5-1.5 h before the close, spread <= 5c (the `p1_brent_last_hour_shoulder`
cell, LADDERFAIR-112). In sample, `holdout.py check`: +7.98c a contract, t 2.01, 2 losing of 34 close days, worst -85.9c, halves +8.24c / +7.73c.
Hold-out filed for it: 2,253 rungs on 86 events back to 2026-03-22. It cannot run before the backfill finishes (about 2027-01-01 12Z); `run` refuses
earlier and `--partial` would spend the look. I chose the cell, not the bot file: the bot look is asked only if the cell CONFIRMS (a bot look on an
unconfirmed cell cannot change what the desk does). NOT CONFIRMED closes LADDERFAIR-112 as in-sample only; nobody registers another Brent band.

## 2. How often the cell exists (in-sample frames only; `research/notes/code/p1_brentd_cell_density_2026-12-31.py`)
Newest frame 0.5-1.5 h before the close, KXBRENTD, rung YES mid in [10,25) with spread <= 5c.

| source | month | events | with cell rung | rungs |
|---|---|---|---|---|
| hourly candles | 2026-08 (from 08-22) | 5 | 1 | 1 |
| | 09 | 17 | 10 | 10 |
| | 10 | 16 | 12 | 13 |
| | 11 | 15 | 8 | 8 |
| | 12 (to 12-17) | 11 | 3 | 3 |
| recorded frames | 12-21 to 12-30 | 7 | 1 | 1 |

34 of 64 events (53%) on candles, falling by month (59%, 75%, 53%, 27%); 4 of the 18 events since 12-01 (22%). A blind Sonnet re-derivation from the raw
frames (own script, no sight of mine) reproduced every cell of both tables, and the recorded ladders below.
**The last-hour ladder is two or three two-sided rungs, not twenty** (12-21 to 12-30 recorded: 2, 3, 2, 2, 2, 2, 2 rungs with a two-sided quote, YES mids
e.g. 4/92, 2/30.5/98.5, 26.5/98, 14.5/98.5, 10.5/90.5): Kalshi leaves a few strikes quoted near the print, so the cell is usually one rung or none.

## 3. What a confirmed cell would be worth (arithmetic, not a forecast)
About 5 Brent daily closes a week x ~22% firing (December rate) = ~1.1 firings a week. At the shoulder bot's $100 event cap (about 118 NO lots at 0.85):
+8c x 118 = about $9 a firing, about $10 a week. At the risk limit (worst case 0.5% of $100k = $500, about 590 lots): about $47 a firing, about
$52 a week, i.e. 0.05% of desk capital a week, against a one-day loss of about $500 (about 10 wins). The King of the week made +$532. So even
CONFIRMED, this cell does not move P1's rank; it is a probe that costs nothing. P1 needs a second, frequent, independent mechanism to be a contender;
none is on file (cross-tenor locks 0, WTI perp-fair t 0.49, AAA-like momentum loses to the ladder centre).

## 4. Next
- After the backfill (about 2027-01-01 12Z): `python3 scripts/holdout.py run HO-P1-001`; quote the verdict whole.
- 12-31 22:00Z: `python3 -I pods/P1/desk/gates.py` (G2, G3 roll) and the fine-frame lock re-run on the D/W/MON triple close.
