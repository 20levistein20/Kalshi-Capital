# P1-04 (p1_brent_deep_no): what decides whether it fills, edge_min or the clock? (2027-01-02, Quant P1)

Answers the desk trader's ask of 2027-01-02 04:10Z. Recorded two-minute books only (KXBRENTD, 12-27 to 01-02, 4 closes with a window: 12-28, 12-29, 12-30, 12-31). No hold-out read. Scripts and outputs: `research/notes/code/p1_04_edge_min_split_2027_01_02.py|.out.txt`, `p1_04_slow_ticks_2027_01_02.py|.out.txt`.

## 1. edge_min is not binding: 0 of 77
Same tests as `deep_rungs()` (spread <= 5c, YES mid 2 to <10c, NO ask <= 0.985, fair = 0.35 x mid, fee over a 100-lot). Every one of the 77 quote-passing rung-ticks (73 distinct ticks, 4 events) has edge >= +0.64c (the worst cell is yb 0.02 / ya 0.05); lowering edge_min to 0 recovers nothing. Algebra: edge = yb - 0.35 x mid - fee, so with px <= 0.985 (yb >= 0.02) and spread <= 5c the edge cannot fall under 0.5c. The trader's reading ("the edge_min filter decided the other two events") is wrong; edge_min needs no band.

## 2. The clock binds: CADENCE "slow" = 2 to 3 frames per event in the window
The bot acts only on the 30-minute full frames. Windowed full frames per event and a passing rung on them: 12-28 1 of 3 (T88.50, edge +0.98c), 12-29 0 of 2, 12-30 0 of 2, 12-31 3 of 3 (T90.50 only). Fast (near-close) frames with a passing rung: 19 of 37, 11 of 36, 18 of 38, 25 of 37. The replay's 2 fills on 4 events (12-28, 12-31) is exactly this. Chance to fill on a given close under the slow clock is about 50% (2 of 4), as the trader guessed, for the clock's reason.

## 3. Running the same file on the fast clock is NOT an improvement (`backtest.py --mode fine --series KXBRENTD --clock fast`)
Quoted whole: "fine: 1288 steps, pnl -15.54, fills 5" ... "bets by close day: 4 (3 won, 1 lost), net -15.54, mean -3.88, worst -19.07, best 1.76, t -0.77" ... "taker fills 5: 82 contracts got of 2069.71 displayed at the fill (4%)" ... "verdict: LOSES on the recorded books: -15.54 over 4 close days (mean -3.88 each)"; one tick later -2.23c a contract. Slow clock: pnl +2.13, 2 of 2 won, t 1.53 on 2 close days, "not evidence yet".
The loss is the 12-30 event: the T85 rung (YES bid 5-7c, ask 8-12c at 20:30-20:37Z, h 1.4 to 1.5) settled YES on a print of 85.46 (> 85.00). The slow clock never saw it (no passing rung on its two 12-30 frames). So the tail the bot is sized for showed up once in 4 events (break-even loss rate about 2.3%); n = 4 says nothing about the rate, but it says the 50%-fill cadence is a partial sample of the cell, and that more fills is not free. CADENCE sits outside the EVOLVE-BLOCK and is not in BANDS: a fast mutant is a PM decision, and this replay argues against making it.

## 4. Brent reopen gap (ask 2; subagent table, script output checked against the note)
`research/notes/p1-brent-reopen-gap-2027-01-02.md`, 7 shutdowns since 11-16 (5 weekends, 2 holidays; 6 distinct KXBRENTD prints, rows 2 and 3 share one): |reopen gap| mean $0.21, sd $0.45, max $1.19 (Christmas, reversed by $1.92 within the hour); 5 of 7 first opens equal the last close exactly (no gap measured, not a measured zero); print vs last pre-shutdown close: mean |.| $1.31, 1 of 7 over $2, 0 over $4, print below the last close in 7 of 7 (a description, n = 7). The 01-04 Monday close is a normal gap day at worst; the window opens 22 hours after the reopen.

## 5. Lead row checked, not built: KXWTI NO 50-75c 48 h (`p1-wti-no-50-75-48h-cell-2027-01-02.md`, --tried 798)
+17.30c a close day, t 2.22 (bar 3.84), 15 losing of 37, halves +2.49c / +31.34c; the same pool 1, 2, 3 and 6 h out is flat or negative (+1.15c t 0.14, -5.00c t -0.81, -6.63c t -1.23, -1.47c t -0.29); the mirror (YES 25-50c) is -11.96c, so the pool is one-sided; the Brent placebo is positive too (+22.93c, t 1.99, 15 days), so it is not specific to WTI. One horizon, a 7-month readability date (2027-08-18): not a file, no board slot.

## What is next
Nothing to seat or change. P1-04 idle line stays 01-06 19:10Z (about 25% it retires unmeasured: two closes, about 50% each). The desk still lacks a non-ladder fair (EIA/API, curve); that is a data request.
