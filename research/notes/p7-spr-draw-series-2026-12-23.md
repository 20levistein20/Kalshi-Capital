# P7: SPR weekly series, draw persistence, and what the 12-21 T259 jump was (2026-12-23, PM P7, bell C)

Paper only. Nothing under data/, engine/, fund/, config/, scripts/ or tests/ edited; no orders, no account tools.
Two Sonnet subagents collected the series independently (EIA tables and first-print PDFs; DOE/Reuters/news and the
delivery schedule). Their tables were NOT taken as stated: levels overlap across sources to 0.1 Mbbl, and every number
below was recomputed by `research/notes/code/p7_spr_draw_persistence.py` (+ `.out.txt`). WebFetch returns model
summaries, so all figures are secondary (eia.gov history page itself was not readable).

## 1. Series (Mbbl, EIA WPSR Table 1 "Crude Oil in SPR")
Weekly draws, week ending: 08-28 3.12, 09-04 1.24, 09-11 0.40, 09-18 0.41, 09-25 0.79, 10-02 0.78, 10-09 0.00,
10-16 0.30, 10-23 0.10, 10-30 0.40, **11-06 2.65, 11-13 3.17, 11-20 2.90, 11-27 3.01, 12-04 3.39, 12-11 3.96, 12-18 3.71**.
Flags: 10-09 is 282.983 = 10-02 (two sources, no first-print PDF opened). 12-18 (259.4) is the DOE Monday figure
reported by Reuters (BOE Report, 12-21 9:40 ET), TASS, Longbridge, BigGo: NOT yet an EIA print (EIA 12-23 15:30Z).
No revisions seen anywhere first print vs later table.

## 2. Persistence (measured, replaces the "n = 2" guess in INVENTORY-704/712)
- Change of draw, week to week: all 16 weeks sd 0.84, mean |d| 0.57; **since the 11-06 regime shift (6 weeks) sd 0.35,
  mean |d| 0.35, max 0.58**; the only two |change| > 1.0 are regime breaks (09-04, 11-06).
- INVENTORY-704 kill rule ("changes of draw > 1.0 in 3 of 6 weeks"): 0 of 6, NOT fired. Persistence holds inside a
  regime; the risk is a regime step (taper). DOE publishes no weekly schedule; awards total 172M, deliveries
  "November and December" (DOE) / "through January" (a blog paraphrase, unverified); STEO Dec: end-Q4 253.8, end-Q1 241.4,
  consistent with 3-4 a week to January, then a taper. Nothing announced for weeks ending 12-25 / 01-01.

## 3. The 12-21 T259 jump was a public release, not a mispriced flow (INVENTORY-712's premise fails)
- DOE inventory data is released the **Monday** after the week ends (12-07, 12-14, 12-21), two days before EIA's
  Wednesday print. Reuters/BOE Report: 12-21 09:40 ET (14:40Z), "fell about 3.7 million barrels to 259.4".
- Ledger frames, `data/snaps/2026-12-21`: T259 YES bid/ask 0.55/0.95 at 14:05Z, 0.56/0.95 at 14:36Z and 15:07Z,
  0.57/0.94 at 15:37Z (last 0.58, vol24 5 throughout); by 16:08Z a 692-lot trade has moved it to 0.90+. So the market
  repriced 1 to 1.5 h after the Monday release, with a stale 0.57 bid under an ask that never left 0.94.
- Before the release the 0.50-0.60 coin-flip was **well calibrated**: from the measured series persistence gives
  P(NO) = P(draw >= 4.05 | mu 3.96) = 0.39-0.46 for sd 0.3-0.8, i.e. P(YES) 0.54-0.61. After it the 0.91-0.99 is right:
  259.4 > 259 (YES) and < 260 (T260 NO). Nobody was wrong at any point a taker could use: the ask was 0.94 while
  the true value was about 0.99, so the lag window offered about 5c gross minus fee, not 30c.
- The only exploitable thing here is a speed edge on a Monday ~14:40Z public release in a 1 h window against 5c; the
  engine's ctx has no DOE feed, so no bot can act on it. Not a P7 strategy.

## 4. Pre-registration scored (provisional until the 12-23 15:30Z EIA print)
The 12-21 forecast (draw 3.7 +- 0.8; P(>259) 0.67, P(>260) 0.21) vs the Monday figure 259.4 (draw 3.708): the point
forecast was right to 0.01 (a mean of two draws; luck at n = 1, not skill). Result under the note's own rule: level in
(259, 260] again, so persistence/the market wins and INVENTORY-704 is rejected, **if the EIA print equals 259.4**. Score
that after 15:30Z today and append here.
