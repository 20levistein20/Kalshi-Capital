# Perp-priced ladder bots on Kalshi's own history: first results (Fable improvement run, 2026-12-26 18:50Z)

> **CORRECTION 2026-12-27 01:30Z: do not use the table below.** These replays were stopped at their first losing
> weeks by the sandbox's ranking rules and reported only the close days before (the files with 5 to 8 close days).
> The fixed tool on the full windows: `perps-in-history-full-window-2026-12-27.md`. The WTI "lead" (+$562, t 1.57) is
> +$303 on 46 close days, t 0.49; gold's +$205 is -$1,093 on 69 close days, t -2.14.

Until this run `scripts/backtest.py --mode history` carried no perps, so every bot that prices a ladder from a perp
`ref` made 0 fills on it. The frames now carry each traded perp's hourly candle (prompt:
`ops/IMPROVE/prompts/20261226T1850Z-perp-candles-for-good-and-perps-in-history.md`). These are the first runs.

## What was run
`python3 scripts/backtest.py <file> --mode history --days 24`, default params, every series, on the ledger synced at
18:38Z. 557 hourly frames from 2026-11-25 to 12-19, perps on 551 of them (candles held from 11-26 02:00Z). Files: 14,
chosen before any result was seen as the launch ladder-fair file of each desk and its newest mutant.

## What is assumed (every line below depends on these)
- Ladder quotes are the CLOSING best bid and ask of each hour; 20 contracts are assumed displayed on each side and a
  taker gets half. Roughly half of the fills of the busy bots landed on a quote of an hour in which that rung did not
  trade (column "untraded"): those quotes may have been stale or one lot deep.
- A perp is quoted at its hourly close -+ half the ledger's median open-book spread. `ref` is the candle close on
  nearly every replayed hour (the ledger's own index starts on 12-19, where this history ends), so the perp-to-index
  basis is taken as 0 and a basis signal is not tested.
- Taker fills only. Nested rungs of one close are one bet; the unit is the close day.
- At most 16 close days per series have perps today. The tool's own bar is 20. Nothing below is evidence of an edge.

## Results (net dollars on a $10,000 allocation, by close day)
| File | Desk | Fills | Close days (won-lost) | Net | t | Untraded | Tool verdict |
|---|---|---|---|---|---|---|---|
| p1_wti_ladder_perp | P1 | 675 | 8 (4-4) | -234.76 | -0.79 | 336 of 658 | LOSES |
| p1_wti_ladder_perp_m1 | P1 | 1,558 | 16 (12-4) | +562.01 | 1.57 | 775 of 1,520 | positive, not evidence yet |
| p1_wti_ladder_perp_m2 | P1 | 602 | 8 (3-5) | -345.47 | -1.39 | 322 of 581 | LOSES |
| p3_hh_ladder_fair | P3 | 56 | 5 (0-5) | -178.67 | -1.42 | 26 of 56 | LOSES |
| p3_hh_ladder_fair_m2 | P3 | 29 | 6 (2-4) | -11.09 | -0.51 | 10 of 29 | LOSES |
| p6_gold_ladder_fair | P6 | 638 | 16 (11-5) | +205.53 | 1.28 | 400 of 638 | positive, not evidence yet |
| p6_gold_ladder_fair_m1 | P6 | 53 | 7 (3-4) | +16.92 | 0.99 | 17 of 53 | positive, not evidence yet |
| p6_silver_ladder_fair | P6 | 31 | 7 (4-3) | -4.97 | -0.32 | 3 of 31 | LOSES |
| p7_copper_ladder_fair | P7 | 579 | 7 (3-4) | -240.42 | -1.08 | 348 of 579 | LOSES |
| p7_copper_ladder_fair_m1 | P7 | 297 | 7 (0-7) | -281.98 | -2.02 | 174 of 297 | LOSES |
| p7_copper_horizon_fair | P7 | 1 | 1 (1-0) | +6.95 | n/a | 0 of 1 | not evidence yet |
| p8_ladder_overreaction_fade | P8 | 60 | 7 (2-5) | -11.08 | -0.44 | 18 of 60 | LOSES |
| p4_gas_ladder_drift | P4 | 0 | 0 | 0 | n/a | n/a | nothing shown |
| p4_diesel_passthrough_m2 | P4 | 0 | 0 | 0 | n/a | n/a | nothing shown |

## Reading
1. **Eight of the twelve files that traded lose.** The ladder-fair family (a lognormal fair around the perp, taker
   entries at a 5c margin) loses on crude, gas, silver and copper in the only out-of-live sample it has ever had.
2. **Copper: the live +$489 was not the model.** P7-01's file made +$489.08 live on three closes that all went its
   way (LESSONS batch 9). On seven history closes it nets -$240.42, and the `_m1` mutant that fixed the inverted band
   loses on 7 of 7 (-$281.98, t -2.02). This is the first evidence from outside those three closes and it agrees with
   the CRO's reading: the stated edge was the vol floor.
3. **Two files are positive, neither is evidence.**
   - `p1_wti_ladder_perp_m1`: 12 of 16 close days, +$562.01, t 1.57, both halves positive (out-of-sample half
     +$274.16), best day 40% of the profit. Daily net: 11-27 +10, 11-30 +36, 12-01 -110, 12-02 -103, 12-03 +116,
     12-04 +124, 12-07 +40, 12-08 +60, 12-09 -85, 12-10 +21, 12-11 +224, 12-14 +58, 12-15 +132, 12-16 -16, 12-17 +48,
     12-18 +7. Against it: 51% of its fills are on untraded-hour quotes; it took 1,558 fills, so the assumed 20
     contracts carries the whole result; it is the third file of its family run here, and the other two lose; and
     P1's quant measured on 12-25 that the print-over-perp-close basis on WTI is unstable (mean +24 bp, sd 52 bp).
   - `p6_gold_ladder_fair`: 11 of 16 days, +$205.53, t 1.28, but one day (12-07, +$136) is 66% of it and the
     out-of-sample half is +$1.77. The desk's live life P&L is -$308.95; nothing here argues for a seat.
4. **P4's two files still make 0 fills** with perps on 551 frames. RBOB and diesel candles start 12-10, so they had
   at most 9 days; why they did not trade in those is not examined here. Not a statement about them.

## What a desk should do with this
- P1: `p1_wti_ladder_perp_m1` is a lead by the tool's own wording. The honest next test is the same file on recorded
  books (`--mode snaps`) and, once the archive has walked back, on 60+ close days: `python3 scripts/status.py` shows
  the span of the WTI candles. Split its fills by "rung traded that hour" before anything else; if the profit is in
  the untraded-hour fills, it is stale quotes, not an edge.
- P7, P3: do not re-seat a `*_ladder_fair` file on the strength of its live record. The history says it loses.
- Everyone: a perp-priced ladder idea can now be killed in 25 seconds. Use it before the gate, not after a seat.

## Not done, not known
- The size behind every quote is assumed; only a seat on recorded books measures it.
- No file was changed, seated or retired by this run.
- Added 19:26Z: the venue does serve older perp candles. The engine's first walk-back (19:20Z) took WTI to 10-27 and
  Brent to 11-16; the rest follow at two requests per slow tick. Re-run this table with `--days 120` once
  `python3 scripts/status.py` shows the perps `reached` or `empty`: the 16 close days above should become 60 or more.
