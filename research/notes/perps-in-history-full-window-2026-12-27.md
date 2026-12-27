# Perp-priced ladder bots on the full history, after the replay fix (Fable improvement run, 2026-12-27 01:30Z)

**This replaces the table in `perps-in-history-2026-12-26.md`, which was wrong in a way that matters.** Until commit
`d6aad44` a replay ran the fund's two ranking rules inside its one-bot sandbox: the Referee's weekly cull (worst bot
of a desk) and death by ranking (bottom desk two weeks running). A lone bot is always last, so every replay stopped
for good at the first weekly passes it was under water, went on for weeks with no order, and reported only the close
days before, without a word. In that table every file with 5 to 8 close days (of 16 possible) had been stopped that
way. The rules are now off in replays, the report says when they would have fired live, and a retirement by the rules
that stay on (bot ladder, faulted) is printed in capitals. Prompt:
`ops/IMPROVE/prompts/20261227T0125Z-replays-stopped-at-first-losing-week.md`.

## What was run
`python3 scripts/backtest.py <file> --mode history --days N --series <its series>`, default params, ledger synced
00:41Z. The perp candle archive now reaches back to 10-14 for WTI and 09-10 for gold and silver (copper 11-26, still
walking; Henry Hub 11-16, the venue has no more). The ladder history ends 12-19. Assumptions as before: hourly CLOSING
quotes, 20 contracts assumed a side, taker fills only, perp quoted at its hourly close, basis taken as 0, nested rungs
one bet, the unit is the close day. "Old" is the stopped replay of 12-26.

| File | Days asked | Fills | Close days (won-lost) | Net $ | t | Out-of-sample half | Fills on untraded-hour quotes | Max drawdown | Live ranking rule would first fire | Old (stopped) result | Tool verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| p1_wti_ladder_perp | 120 | 4,519 | 46 (23-23) | +246.66 | 0.41 | +40.76 | 2,056 of 4,385 | 8.9% | pod-black 11-02 | 8 days, -234.76 | positive but not told apart from luck (best day 93% of the profit) |
| p1_wti_ladder_perp_m1 | 120 | 4,514 | 46 (22-24) | +303.40 | 0.49 | +94.07 | 2,061 of 4,376 | 9.0% | pod-black 11-02 | 16 days, +562.01 | positive but not told apart from luck (best day 76% of the profit) |
| p1_wti_ladder_perp_m2 | 120 | 4,315 | 45 (20-25) | +53.11 | 0.11 | -97.37 | 2,134 of 4,149 | 8.7% | weekly-cull 10-19 | 8 days, -345.47 | positive but not told apart from luck (best day 307% of the profit) |
| p6_gold_ladder_fair | 120 | 2,521 | 69 (41-28) | -1,092.66 | -2.14 | -848.86 | 1,155 of 2,521 | 14.6% | weekly-cull 09-14 | 16 days, +205.53 | LOSES |
| p6_gold_ladder_fair_m1 | 120 | 539 | 47 (19-28) | -188.92 | -1.19 | -30.67 | 152 of 539 | 3.4% | weekly-cull 09-21 | 7 days, +16.92 | LOSES |
| p6_silver_ladder_fair | 120 | 358 | 64 (22-42) | -32.54 | -0.31 | +40.75 | 94 of 358 | 1.6% | pod-black 10-19 | 7 days, -4.97 | LOSES |
| p7_copper_ladder_fair | 24 | 1,114 | 17 (8-9) | -402.12 | -1.11 | -178.31 | 714 of 1,114 | 7.5% | weekly-cull 12-07 | 7 days, -240.42 | LOSES |
| p7_copper_ladder_fair_m1 | 24 | 417 | 17 (7-10) | -221.90 | -1.3 | +54.49 | 216 of 417 | 3.0% | weekly-cull 12-07 | 7 days, -281.98 | LOSES |
| p3_hh_ladder_fair | 40 | 594 | 17 (6-11) | -314.91 | -0.62 | -104.18 | 454 of 594 | 4.9% | weekly-cull 11-23 | 5 days, -178.67 | LOSES |

Not re-run in this run's time: `p3_hh_ladder_fair_m2`, `p8_ladder_overreaction_fade`, `p7_copper_horizon_fair`,
and P4's two files (0 fills before). Run them the same way before quoting their old lines.

## Reading
1. **The WTI lead is closed.** `p1_wti_ladder_perp_m1` was "+$562 on 12 of 16 close days, t 1.57". On the 46 close
   days it can trade it is +$303.40, 22 won and 24 lost, t 0.49, and one day is 76% of the profit. Its two siblings
   are the same picture (t 0.41 and 0.11). Nearly half of every file's fills hit a quote of an hour in which the rung
   did not trade. Three variants, 46 days, no t above 0.5: there is no measured edge in pricing the WTI ladder off the
   perp with a taker. Live, the desk would have been shut on 11-02.
2. **Gold loses, and now on a real sample.** `p6_gold_ladder_fair`: 69 close days, -$1,092.66, t -2.14, the
   out-of-sample half -$848.86, drawdown 14.6% (a hair from the bot ladder's -15%). The old "+$205.53" was 16 days.
   Its `_m1` and the silver file lose too. This agrees with the desk's live record (-$308.95).
3. **Copper and Henry Hub lose on 17 close days each** (t -1.1 to -1.3, -0.6). Copper's live +$489 was three closes.
4. **The family, in one line:** nine files of "lognormal fair around the perp, taker entry at a margin" on 17 to 69
   close days: six lose, three are flat (t under 0.5). The research bandit still holds this family at Beta(6, 1), its
   most favoured arm, because it scores five bots' re-marked settled P&L as five wins. That is the next thing to fix
   (backlog).
5. **What survives:** only `p3_natgas_shoulder_sell_m1` (41 close days, 39 won, t 3.98, never under water at a weekly
   pass, so it was unaffected by the bug; same figures before and after). It trades first on 12-28.

## What a desk should do with this
- P1, P6, P7, P3: stop spending shifts on `*_ladder_fair` / `*_ladder_perp` taker variants. A new variant must beat
  this table on the same days before anyone looks at it twice.
- Everyone: re-run any `--mode history`, `snaps` or `candles` result you rely on that is older than this commit and
  spans more than 7 days, if the bot was under water at any Sunday in it. Look for "RETIRED IN THIS REPLAY" and
  "ranking rules off" in the new report.
- A `--days 120` run with thousands of fills takes 4 to 5 minutes; pass `--series`.

## Not done, not known
- The weekly allocator still moves capital in the sandbox (bottom desk -35%), which can shrink size caps late in a long
  losing replay. Not changed; it does not stop a bot.
- Size behind every quote is assumed. No file was changed, seated or retired by this run.
