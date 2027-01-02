# Brent perp reopen gaps and the next KXBRENTD print (P1 Crude, 2027-01-02)

**Sample: n = 7 shutdowns (ledger span 2026-11-16..2026-12-31). This is a description, not a test.** Two of the seven are
holidays, and five of the seven first opens equal the prior close to the cent (caveat 1), so only two rows show a measured reopen gap.
Script: `research/notes/code/p1_brent_reopen_gap_2027_01_02.py`; its printed output, which every number below copies, is
`research/notes/code/p1_brent_reopen_gap_2027_01_02.out.txt`. Ledger data only (`panel.perp_candles`, `panel.prints`); no hold-out reader.

**Conventions.** Perp price is in units of $100, so 0.9007 = $90.07; every dollar figure is price x 100. Candle `ts` is the
period END, so "shutdown start" is the last candle's ts_end and "reopen" is the first post-gap candle's ts_end minus 1 h
(this gives Sunday 23:00Z, matching the 2027-01-03 23:00Z reopen you quote; on 12-27 the first tape print is 23:00:01Z at
$89.58, equal to the first candle's open). A shutdown is two consecutive candles 4+ h apart (3+ hourly candles missing).
The next KXBRENTD event is the first event in `panel.prints` closing after the reopen. Event closes are 22:00Z (winter).

| # | Shutdown start (last candle end) | Reopen | Type | Last close $ | First open $ | First close $ | Gap $ (open-last) | Gap % | Next KXBRENTD event (close) | Print $ | Open→print $ | Last close→print $ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Fri 11-20 22:00Z | Sun 11-22 23:00Z | weekend | 90.71 | 90.71 | 89.87 | +0.00 | +0.00% | KXBRENTD-26NOV2317 (Mon 11-23 22:00Z) | 86.73 | -3.98 | -3.98 |
| 2 | Thu 11-26 20:00Z | Thu 11-26 23:00Z | holiday (Thanksgiving, 3 h) | 92.43 | 92.43 | 91.94 | +0.00 | +0.00% | KXBRENTD-26NOV3017 (Mon 11-30 22:00Z) | 90.66 | -1.77 | -1.77 |
| 3 | Fri 11-27 20:00Z | Sun 11-29 23:00Z | weekend (early close, day after Thanksgiving) | 91.01 | 90.73 | 90.49 | -0.28 | -0.31% | KXBRENTD-26NOV3017 (Mon 11-30 22:00Z) | 90.66 | -0.07 | -0.35 |
| 4 | Fri 12-04 22:00Z | Sun 12-06 23:00Z | weekend | 91.01 | 91.01 | 90.92 | +0.00 | +0.00% | KXBRENTD-26DEC0717 (Mon 12-07 22:00Z) | 89.38 | -1.63 | -1.63 |
| 5 | Fri 12-11 22:00Z | Sun 12-13 23:00Z | weekend | 83.80 | 83.80 | 84.15 | +0.00 | +0.00% | KXBRENTD-26DEC1417 (Mon 12-14 22:00Z) | 83.04 | -0.76 | -0.76 |
| 6 | Fri 12-18 22:00Z | Sun 12-20 23:00Z | weekend | 89.11 | 89.11 | 89.05 | +0.00 | +0.00% | KXBRENTD-26DEC2117 (Mon 12-21 22:00Z) | 88.73 | -0.38 | -0.38 |
| 7 | Thu 12-24 19:00Z | Sun 12-27 23:00Z | holiday (Christmas Eve early close, 25 Dec, weekend; 76 h) | 88.39 | 89.58 | 87.66 | +1.19 | +1.35% | KXBRENTD-26DEC2817 (Mon 12-28 22:00Z) | 88.06 | -1.52 | -0.33 |

Weekends: rows 1, 3, 4, 5, 6 (row 3 started 2 h early, Black Friday). Holidays: rows 2 and 7. No 1 Jan in the sample (the
current 12-31 20:00Z to 01-03 23:00Z shut is the open one and is excluded).

## Summary (n = 7)
- |reopen gap|: mean **$0.21**, sd **$0.45** (sample sd, n-1), median $0.00, max $1.19. Signed mean +$0.13.
- |gap| over $1: **1 of 7** (row 7, Christmas, +$1.19). Over $2: **0 of 7**.
- |print minus last pre-shutdown close| over $2: **1 of 7** (row 1, -$3.98); over $4: **0 of 7**. Mean $1.31, sd $1.32, median $0.76.
- |print minus first reopen open|: mean $1.44, sd $1.30; over $2: 1 of 7; over $4: 0 of 7.
- Direction: the print sat below the last close in 7 of 7 (mean -$1.31 from last close, -$1.44 from the first open). With n = 7 that describes this window (Brent fell into these Monday closes), not a drift estimate.
- Matched print on the FIRST KXBRENTD close after the reopen: 7 of 7 by ledger order, all on Monday closes, 0 on later days. **But see caveat 2**: row 2's matched event is Mon 11-30, four days after the reopen, because the ledger holds no KXBRENTD event that closed on Fri 11-27.

## Caveats
1. **Five of seven reopen gaps are exactly $0.00.** The first candle's open equals the last pre-shutdown close to the cent in rows 1, 2, 4, 5, 6. I cannot tell whether that means no gap or that the venue seeds the candle open with the previous close; the perp tape only exists from 12-27, and there (row 7) the open is a real first print ($89.58, not the prior close), so the venue does show gaps when they occur. The honest reading is that rows 1, 2, 4, 5, 6 carry no measured gap, not a measured gap of zero. Through the first reopen hour, first close minus last close was -0.84, -0.49, -0.52, -0.09, +0.35, -0.06, -0.73 (rows 1..7), which is a better read of the reopen move; row 7's first hour, +1.19 at the open, reversed by -$1.92 to 87.66 by the end of the hour.
2. **Row 2 shares its event with row 3 and is not the next calendar weekday.** The ledger has no KXBRENTD on 11-26, 11-27 (nor 11-20; only KXBRENTW on 11-20 and 11-27). So rows 2 and 3 use the same print (K:KXBRENTD-26NOV3017), they are not independent, and the effective number of distinct events is 6. Without row 2 (n = 6): |print minus last close| mean $1.24, sd $1.43, over $2: 1, over $4: 0. The script also lists 11-26 as a missing weekday; that day's 22:00Z close fell inside the shutdown, so it is not a missed opportunity.
3. **Candle convention assumed** (ts = period end, reopen = ts_end minus 1 h); checked only against the 12-27 tape and your stated reopen time.
4. **Gap definition.** 3+ missing hourly candles. Seven more 2-missing-candle gaps (every Thursday 08:00Z to 11:00Z, 11-19..12-31) are not counted, nor the 1-hour daily 22:00-23:00Z break. A gap in the candle file could in principle be missing data rather than a shutdown; all seven counted gaps line up with known weekend/holiday closures, and no mid-week gap of 4+ hours appears.
5. **Print.** `panel.prints` keyed `K:KXBRENTD-<yyMONddHH>` (event id), value `v` = the settlement print (matches e.g. 90.12 for 12-31). Only markets closing on or after 2026-08-22 are visible by default, all of these are. Settlement print is taken at the event's close (22:00Z), up to 23 h after a Sunday reopen.
6. Tiny sample: 7 shutdowns (6 distinct events), 2 holidays. No test is implied. It bounds what happened in this window: in none did the reopen gap exceed $2 or the print land more than $4 from the last close; one of seven exceeded $1 (the Christmas one).
