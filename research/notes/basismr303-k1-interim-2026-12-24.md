# BASISMR-303 K1: interim read, 2026-12-24 (2 of 10 windows)

**K1 cannot be decided on 2 of 10 windows.** Neither window so far points towards a kill. No edge is claimed, and nothing here changes the idea's status or seats a bot.

Script: `basismr303_k1_interim_2026-12-24.py`; output: `basismr303_k1_interim_2026-12-24.out.txt` (byte-identical on re-run). It reads `perp_tape.json` and `perp_bars.json` from `data` commit `65c20964`, so the rolling 24 h tape does not move the result. The two tapes overlap on 38 timestamps (12-23 13:35Z to 14:46Z), with 0 disagreements.

## Windows (KXHHGASFUTURE; bps; positive = longs pay)

| Window end (19:30Z) | Valid rows | Valid hours (rows x 2 min) | Real premium, bps/day | Overnight 00:00-11:30Z | US 11:30-19:30Z | Evening 19:30-00:00Z | Paper, sum of 3 instants | Paper / real | Counts for K1 |
|---|---|---|---|---|---|---|---|---|---|
| 12-21 (check) | 619 | 20.6 | -33.41 | -51.99 | -4.27 | -62.33 | -143.59 | 4.30x | no (predates) |
| 12-22 | 746 | 24.9 | -41.73 | -46.92 | -45.50 | -21.78 | -127.33 | 3.05x | **yes** |
| 12-23 | 748 | 24.9 | -60.30 | -59.19 | -60.22 | -63.28 | -189.49 | 3.14x | **yes** |
| 12-24, partial to 13:35Z | 500 | 16.7 | -64.13 | -71.08 | -76.26 (65 rows) | -43.67 | -199.80 | not a ratio (partial) | not yet |

The split columns are the mean real-rule premium in each block. All real figures use touch prices for the $1,000 impact prices, so their magnitude is an upper bound.

## K1 tally

- Windows counted: **2 of 10**.
- Positive-premium windows: **0** (kill at 4).
- Median premium so far: **-51.02 bps** (kill if above -15 over the 10).
- "After 2026-12-22" is read as including the window ending 12-22 19:30Z, as the idea's Markets section does.

## Reproduction of BASISMR-303

The 12-21 window reproduces: -33.41 bps (difference +0.002) on 619 rows (difference 0).

The paper figure does **not** match the idea's 87.5 bps (2.62x), because the day is defined differently. The idea summed the 05:00, 13:00 and 21:00Z instants of 12-21. This read sums the instants inside the funding window, so it takes 12-20 21:00Z in place of 12-21 21:00Z. That 12-20 instant charged -77.86 bps on a closed Sunday book. The engine charges it anyway.

## Data caveats

- **The open flag does not mark the daily CME break.** Rows from 22:00 to 23:00Z pass the filter with a frozen reference (one distinct value in the 12-22 and 12-23 windows). The real rule counts only underlying-open seconds. Excluding that hour gives -42.60 (12-22) and -60.10 (12-23). Neither changes a K1 outcome. The table keeps the pre-declared 303 filter. Later reads should decide this explicitly.
- **Hours are approximate.** Tape rows are about 116 s apart, not 120 s, so "rows x 2 min" overstates hours by about 3-4%. The 24.9 h figures are really about 24 h, including the break hour.
- **Other sensitivity.** Dropping rows that exactly repeat the previous one gives -42.70 (12-22) and -60.61 (12-23).

## Christmas

- **12-24 window.** It already has 16.7 valid hours (15.6 without the break hour), so it should clear 12 hours even with an early close. It becomes the third K1 window once 19:30Z passes; re-run then.
- **CME hours.** CME's [2026 Christmas settlement-times PDF](https://www.cmegroup.com/tools-information/holiday-calendar/files/2026/christmas-holiday-settlement-times-2026.pdf) gives a 13:30 ET energy settlement on 12-24 and no settlements on 12-25. It gives no trading hours. A third-party page ([financecalendar](https://www.financecalendar.com/event/cme-futures-christmas-eve-2026-early-close/)) expects an energy halt around 12:30 CT (18:30Z), a full close on 12-25 and a reopen on Sunday. Those hours are **unverified** against an exchange source.
- **12-25 window** (12-24 19:30Z to 12-25 19:30Z). If those hours are right, it has no underlying-open time and cannot reach 12 hours. **Do not count it even if the tape says open:** the flag misses the daily break, and how it treats a holiday is untested. Kalshi's holiday handling is unverified.
- **Next window after 12-24.** The weekend gives none, so the next candidate is 12-28.

## Pending risk

The Jan-27 NG contract expires on 12-29 (taken from the idea, not re-checked). A collapse of the discount at the roll counts against K1, and none of the windows above covers it.
