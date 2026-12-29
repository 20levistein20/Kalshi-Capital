# P8: would a rank 3-4 book quote, and could flow fill it? (2026-12-29, measurement only)

Script `p8-rung34-eligibility-2026-12-29.py`, output `.out.txt` (rerun twice, diff empty). Paper fund, no bot, no orders.
**Sample.** The 30-minute FULL frames from `panel.frames(start=2026-12-19)`: 440 frames, nine full days (12-20..12-28), 12-29 to 08:26Z, one frame on 12-19. In all, 37 events (rank 1-2), 31 (rank 3-4) and 22 (rank 5+) with an eligible rung, closing on **7 close days** (12-21..24, 12-28..30; none 12-25..27). Frames are 30 min apart and not independent; nested rungs are one bet; an event that stays open three days counts once per day in the per-day rows. **About 10 days is not a significance test.**
**Filters** are the bot's, nothing tuned: yb, ya, nb present, status active, close - ts > 12 h, spread >= 4 ticks, 0.05 <= mid <= 0.95, rank = place by |mid-0.5| among the eligible rungs of one event. Parameters I added: flow intervals over 3600 s are dropped (none were), tape guard 900 s, a >= 8-interval sensitivity. Looks: about 14 tables, each printed once.

## (a) Does the rank 3-4 book exist?
| | events with an eligible rung | events per frame-day, 9 full days | frames with one (of 440) |
|---|---|---|---|
| rank 1-2 | 37 | mean 8.7, median 7 (7-11) | 436 |
| **rank 3-4** | **31** | **mean 6.0, median 6 (5-7)** | 362 |
| rank 5+ | 22 | mean 4.2 (3-6) | 296 |

Rank 3-4 events by series (distinct events / close days): WTI 7/7, Brent 6/6, natgas 6/6, silver 5/5, copper 4/4, gold 3/3. At one frame the rank 3-4 book exists on average for WTI 1.07 events, natgas 0.53, copper 0.34, Brent 0.10, gold 0.05, silver 0.04. So **WTI, natgas and copper carry it; gold, silver and Brent have a rank 3+ rung in about 10% of frames or fewer** (23, 46 and 19 of 440 frames).

## (b) What it looks like (pooled rung-frames)
Spread median **4 ticks** for all ranks and series, because the filter is >= 4 and the ladders sit at 4. Brent rank 5+ is the exception (7.5). Displayed size on the best yes bid and best no bid: median **500 / 500** in every cell (`nbs` = `yas`); 95-97% of rank 1-4 observations show >= 100. A quote one tick inside puts us first at a new level, so this is depth behind us, not a queue. Mid median: rank 1-2 **0.51** (p10-p90 0.26-0.81), rank 3-4 **0.60** (0.20-0.86), rank 5+ 0.73. Rank 3-4 mids are further out but not extreme.

## (c) Flow (volume steps between consecutive full frames, markets eligible at the earlier frame; 6,579 intervals)
| | cells (rung-day) | steps median / mean | zero-volume share | contracts mean per cell | steps per 100 eligible intervals |
|---|---|---|---|---|---|
| rank 1-2 | 566 | 0 / 0.48 | 75% | 29.6 | **10.2** |
| **rank 3-4** | 347 | 0 / 0.30 | **81%** | 21.4 | **6.2** |
| rank 5+ | 335 | 0 / 0.33 | 76% | 20.3 | 4.9 |

Cells are short (median 2 intervals), so also: cells with >= 8 intervals: rank 1-2 median 1, mean 1.90, zero 38% (90 cells); rank 3-4 median 0, mean 0.95, zero 54% (63 cells). At event-day level (one bet): zero-volume 25% for rank 1-2 against **50% for rank 3-4**; mean contracts per event-day 188 against 120 (median 22 against 0.2). Split by perp gate: steps per 100 intervals 9.4 vs 4.7 in quote-gate frames. **By series the order is not uniform**: Gold (30 vs 25) and Brent (24 vs 15) are higher for rank 3-4, WTI (6.7 vs 11.6), silver, copper and natgas are lower. Contract totals are dominated by a few big prints. A volume step is any trade in the market; the share of steps whose last print is at or through our one-tick-inside price is 92% (rank 3-4) against 93% (rank 1-2), from one print per 30 minutes, so it says nothing about our queue.

## (d) Perp flat or shut at eligible frames
Perp state is my reconstruction of the bot's 24 h 2-minute tape: `panel.frames(fine=True)` perp rows (2-min from 12-27 02:00Z, dense from 12-28) plus `data/meta/perp_tape.json` (24 h to 12-29 08:05Z, used only up to the frame's time). Same definition: 5 rows, 0.667 quantile, 120 rows, hold 5, reopen window 20:00-23:30Z. It differs from the live tape in that before 12-28 an open perp has no 2-min tape, so its state is **unknown**, not moving (43% of rank 1-2 and 25% of rank 3-4 eligible frames). Shut perps (weekends, holiday 12-25..27) need no tape. The json-only rerun agrees with the stitched state on 72 of 72 perp-frames, which checks only the last six hours. The archive `perp_tape_archive/` (since 12-24) is not read through `engine.panel`, so I did not use it; it would fill 12-24..27.
Rank 3-4 eligible frames: flat 7%, **shut 65%**, moving 4%, unknown 25%; quote-ready (flat held 5 rows or shut, outside the reopen window) **58%** of all, 77% of known. For the open perps only (179 and 83 pairs, 12-28 on): flat 66% (the quantile by design), flat held 5 rows 46%, quote-ready 41%. **The headline share is mostly shut-perp weekends**; with the perp open the book is quote-ready under half the time.

## (e) Count against the bot's caps (empty inventory, lots 10, ladder_cap 50)
The cap of 50 contracts allows two rungs a series at once, so a rank 3-4 bot quotes at most 2 rungs per series. With the gate applied on frames of known state, quoted events a day (lower bound before 12-28): rank 3-4 5 (12-25), 5 (12-26), 5 (12-27), 4 (12-28); rank 1-2 5, 4, 5, 8. The cap changes no event count.

## Answer
1. Quote: yes. **About 6 events a day are eligible (5-7; 31 distinct events on 7 close days; about 2 at once), about 4-5 a day once the perp gate applies** (lower bound, known-state days only), mostly WTI, natgas and copper; it is thin on gold, silver and Brent.
2. Flow per rung-day: **lower than rank 1-2** in the pool (6.2 against 10.2 steps per 100 intervals; zero-volume 81% against 75% of cells, 50% against 25% of event-days), but higher for gold and Brent; 31 events, no test.
3. A rank 3-4 bot will quote and its fills will come at a lower rate than P8-05's; nothing here shows whether a fill earns money.
