# P6-02 mutant m1 (hourly-candle fit): replay and eligibility calendar (2026-12-21, quant P6)

Script: `research/notes/code/p6_ratio_m1_replay.py` (stdlib only, read-only on `data/`, runs in about 1 s: `python3 research/notes/code/p6_ratio_m1_replay.py`). Every number below is printed by it.
Data: `data/cache/perp_candles.json` (fetched 2026-12-21 00:01 UTC, 715 aligned hourly candles for gold and silver, 2026-11-21 01:00 to 2026-12-21 00:00 UTC) and `data/meta/perp_bars.json` (for the live-path state only). The engine refreshes the candle cache daily, so a later run of the script will print different numbers.
How it replays: the script imports the mutant class and runs its own `fit()` and `on_tick()` through the real `engine.sdk.Context` and `engine.perptape.PerpHistory`. Nothing is copied. Only the pair cost (flat 51.4 bps), free cash (5,000) and a look-ahead assert are replaced. At each hour the history holds candles with ts <= that hour only, and every `perp_hist` call asserts it. Parameters are the mutant's own, untouched.

## 1. Verdict

1. **The mutant removes the blindness.** The history has 620 hours that pass `min_bars` 96 (the first tradable hour is 2026-11-25 00:00). Today the window is the full 480 candles, the fit is valid, half-life 60.4 h, t-stat -1.64 (screen is <= -1.0), so it would not return at L47 or at the t-stat screen. Adding the engine's three post-candle bars (to 03:00) gives the same picture (hl 60.8 h, t -1.63).
2. **It will trade rarely.** In 30 days only 8 hours qualify (1.3% of the 620 hours with enough history, 2.0% of the 404 hours not blocked by the weekend window). They form 4 episodes by the strict "consecutive hours" rule and 1 cluster (2026-12-14 20:00 to 12-15 21:00, 8 entry hours in 26 h). The mutant makes **1 round trip in 30 days**. The first half has 0 entry hours and the second half has all 8.
3. **Evidence of net edge: none that can be measured.** The one round trip is +213.7 bps gross, **+162.3 bps net** (51.4 bps cost), 97 h hold, exit "weekend flat" at z +0.99 (the model exit at z 0.4 was never reached). n = 1: a 100% win rate and +162 bps cannot be told from luck. The cost hurdle (77.1 bps) is not binding; z_in 2.0 is.
4. **Round trips by 2026-12-25: most likely 0, at most 1.** Entries are possible in 112 of the next 120 hourly ticks and the last possible entry tick before the Referee's 5-day idle date (2026-12-25 20:49 UTC) is **Fri 2026-12-25 16:00 UTC**. The ratio needs to move +347 bps (to 0.8777) or -480 bps (to 0.8075) from the last close to hit |z| = 2. Crude base rate: expected 0.28 entry events (1 cluster) to 1.11 (4 episodes), so P(at least one entry) is 24% to 67%. The two figures are a range because the 8 entry hours are autocorrelated fragments of one event. P(at least 2) is small under either unit. A trade entered by Fri 16:00 is closed by the weekend flat at Fri 21:00 UTC at the latest, so a round trip completed by 12-25 needs an entry by then. So P(no fill, P6-02 retired on 12-25) is 33% to 76%.
5. **It agrees with the funnel note.** All 9 funnel rows are identical to the note's harness-convention column and to a fresh run of `p6_ratio_funnel.py` (section 4).

## 2. Funnel (hours; stateless, each hour evaluated whether or not a position is held)

Gates in the order of the mutant's code path. Half split at 2026-12-06 00:30 UTC (the midpoint of the 715 candles).

| Gate | All 30 d | First half | Second half (out-of-sample) |
|---|---|---|---|
| hours replayed | 715 | 357 | 358 |
| history >= min_bars 96 | 620 | 262 | 358 |
| of which blocked: < 6 h to Fri 22:00 UTC close | 216 | 86 | 130 |
| eligible (history ok, not blocked) | 404 | 176 | 228 |
| OU fit valid (b < 0, phi > 0) | 404 | 176 | 228 |
| half-life in [3, 300] bars (hours) | 404 | 176 | 228 |
| t-stat <= -1.0 | 392 | 164 | 228 |
| \|z\| >= 2.0 | 8 | 0 | 8 |
| gross >= 1.5 x 51.4 = 77.1 bps (entry hours) | 8 | 0 | 8 |

- The fit is valid in all 404 eligible hours and the half-life band passes in all 404. Only the t-stat screen cuts (12 hours, all first half) and then `z_in` (384 of 392 hours fail it).
- `on_tick` was cross-checked against the gates: on 619 hours where the book was flat it placed an entry exactly when the gates said so (0 mismatches).
- The window reaches the full 480 candles at 2026-12-11 04:00. All 8 entry hours came after that.
- The weekend rule blocks 216 of 620 hours (34.8%). See section 6: the perps do not close at the weekend in this data.

Entry episodes (consecutive entry hours = one episode):

| Episode (UTC) | Entry hours | z |
|---|---|---|
| Mon 12-14 20:00 | 1 | +2.07 |
| Mon 12-14 22:00 to Tue 12-15 00:00 | 3 | +2.02 to +2.01 |
| Tue 12-15 02:00 | 1 | +2.00 |
| Tue 12-15 19:00 to 21:00 | 3 | +2.13 to +2.09 |

First half 0 episodes, second half 4. Merged when less than 24 h apart (descriptive only, not a gate) they are 1 cluster, 8 entry hours in 26 h. Only the first of these hours became a trade, since the bot was already holding for the other seven (the replay asserts it never enters while holding).

## 3. Simulated round trips

| Entry UTC | Side | z in | hl (h) | Exit reason | Hold (h) | z out | Gross bps | Net bps | Half |
|---|---|---|---|---|---|---|---|---|---|
| Mon 12-14 20:00 | short gold / long silver | +2.07 | 44.0 | weekend flat (Fri 12-18 21:00) | 97.0 | +0.99 | +213.7 | **+162.3** | 2nd |

- **All:** n = 1, net sum +162.3 bps, wins 1/1. **First half:** 0 round trips. **Second half (out-of-sample):** n = 1, +162.3 bps, 1/1.
- Gross is exact two-leg P&L in bps of one leg's notional, `(s_exit/s_entry - g_exit/g_entry) x 1e4`; the log-ratio version used by the funnel note gives +212.3. Net = gross - 51.4.
- In dollars at the bot's sizing of min(2,500, 0.45 x 5,000) = 2,250 per leg this is about +$36 (about +$18 at half size). Arithmetic: 0.01623 x 2,250.
- The exit was the weekend flat, not the model. With the entry-frozen mu and sd the ratio went from z +2.07 to +0.99 over 97 h. The time stop (min(3 x 44, 336) = 132 h) was not reached.
- No position was open at the end of the data.

## 4. Comparison with the funnel note (parent logic on hourly candles, "harness convention": window 480, min 96, hl 3 to 300)

| Gate | Note | Funnel script re-run | m1 replay |
|---|---|---|---|
| hours replayed | 715 | 715 | 715 |
| pass history length | 620 | 620 | 620 |
| blocked by weekend window | 216 | 216 | 216 |
| fit ok | 404 | 404 | 404 |
| half-life band | 404 | 404 | 404 |
| t-stat | 392 | 392 | 392 |
| \|z\| >= 2 | 8 | 8 | 8 |
| cost hurdle / entries | 8 | 8 | 8 |

They agree on every row. Differences in presentation only:
- The note calls the 8 entry hours "one episode, 12-14 to 12-15, z 2.0 to 2.13". The replay finds the same hours and the same z range (max 2.13) and splits them into 4 episodes by the strict consecutive-hour rule (1 cluster).
- The funnel script now computes a pair cost of 50.16 bps (hurdle 75.24) from today's `_spread`; the note quoted 51.4 and this replay uses the specified flat 51.4 (hurdle 77.1). Neither changes the count because `z_in` binds.
- The note's candles-mode backtest of the parent reported 0 fills (status retired) and called it inconclusive. The mutant's replay (which has no retirement rule) makes 1 trade in the same candles. That is consistent with the note's reading: the first qualifying hour (12-14) lies about 24 days into the data, so the harness's 5-day idle rule retires the parent long before it.
- The note's 4-trade mini-backtest (-202 bps) used the "live-equivalent" 240 h window, a different configuration. It is not the mutant's and is not comparable to the +162 bps here.

## 5. Eligibility calendar

State at the last candle (2026-12-21 00:00 UTC): ratio 0.84821, fitted mu 0.84255, sd 0.01755 (206.9 bps of ratio), half-life 60.4 h, t -1.64, **z now +0.32**. Both screens pass.

To trigger now (|z| >= 2, which is the binding condition; the cost hurdle alone needs |z| >= 0.77):

| Direction | Ratio level | Move from last close | Model gross at that level |
|---|---|---|---|
| ratio rich: short gold / long silver | >= 0.87765 | +347 bps (+3.47%) | 320 bps |
| ratio cheap: long gold / short silver | <= 0.80746 | -480 bps (-4.80%) | 348 bps |

The same fit through the live data path (candles plus the three engine bars to 03:00): ratio 0.85021, z +0.38, triggers at 0.87886 (+337 bps) or 0.80833 (-493 bps).

Next 120 hourly ticks (weekend window and history screens only; future z is unknown):

| 24 h block (UTC) | Ticks | Entry-eligible | Blocked |
|---|---|---|---|
| day 1: 12-21 01:00 to 12-22 00:00 | 24 | 24 | 0 |
| day 2: 12-22 01:00 to 12-23 00:00 | 24 | 24 | 0 |
| day 3: 12-23 01:00 to 12-24 00:00 | 24 | 24 | 0 |
| day 4: 12-24 01:00 to 12-25 00:00 | 24 | 24 | 0 |
| day 5: 12-25 01:00 to 12-26 00:00 | 24 | 16 | 8 |

So on all 5 days the mutant could enter, on 4 of them at every hour and on day 5 until **Fri 12-25 16:00**, the last tick with 6 h to the close. P6-02 was born 2026-12-20 20:49 UTC, so the 5-day idle clock runs out at 2026-12-25 20:49, inside the no-entry window. History is never the constraint (480 of 480 candles throughout). The only live gates are the screens (hl, t-stat), which pass now, and z.

Base rate for the 112 eligible hours (in-sample, n tiny, hours autocorrelated): 4 episodes / 404 eligible replay hours gives 1.11 expected episodes (P >= 1 is 67%). 1 cluster / 404 gives 0.28 (P >= 1 is 24%). The exact Poisson 95% interval for one observed event is 0.03 to 5.57 events per 404 eligible hours, so the data cannot separate a rare event from an event every few days.

## 6. Sensitivity (the one run): drop weekend-flat candles from the fit

Definition: candles inside the Fri 22:00 to Sun 23:00 UTC closure where both metals' hourly mids equal the previous hour's.
Result: **0 candles qualify.** The 242 candles inside the closure window are all non-flat (gold and silver print moving hourly candles on Saturday and Sunday), and no candle anywhere in the 715 has both mids unchanged. Nothing is removed, so the entry hours (8 vs 8), episodes (4 vs 4), round trips (1 vs 1) and net (+162.3 vs +162.3 bps) are identical. This is a null by construction, not evidence of robustness. I ran no substitute variant.

A consequence the PM should know: in this data the perps trade through the weekend (consistent with `docs/PERPS_SPEC.md`: "Gold and silver showed live books on Saturday"; the engine bars carry `open` = 1 on every row). The mutant's no-entry window (6 h before Fri 22:00 until Sun 23:00) and 2 h weekend flat therefore block 34.8% of eligible-history hours of a market that is open. I did not test what that costs, since a variant would be tuning. The single round trip ended on this rule.

Also run, not a parameter: scale invariance. With contract sizes (0.001, 0.01) instead of (1, 1) the funnel and trades are identical (the ratio scale cancels in z, hl, t and gross bps).

## 7. Sample-size and fidelity limits

- **One event.** 8 entry hours, 1 cluster, 1 round trip in 30 days, all in the later half. The first half cannot say anything (0 entries; 176 eligible hours). The "out-of-sample half" is just the later 15 days: no parameter was fitted on the first half, but the PM chose the hourly switch after the funnel note had shown these same candles. The data is one regime (ratio range 0.800 to 0.892, 11.5%).
- **No inference from n = 1.** Win rate 1/1 and +162 bps are consistent with zero edge. With a 2.0 sd entry on a 60 h half-life, a positive average is plausible but unproven. The bot's own kill test needs 40 round trips, which at one per month is more than 3 years.
- **Fills.** Entry and exit fill at the hour's candle close with only the flat 51.4 bps for spread and fees. No partial fills, no slippage beyond that, no funding (97 h is about 12 funding intervals; the pair is dollar-neutral but the two legs' funding rates differ), hourly ticks instead of the live 30-minute ticks.
- **Timestamp assumption.** Candle ts is the close time (`end_period_ts`, `engine/adapters/perps.py:176`; the cache fetched at 00:01:10 holds a 00:00 candle). If a stamp were the start of the hour, every decision would use a candle that closes an hour later (one hour of look-ahead). I believe it is not, but I did not test it.
- **Candle close is not the book mid.** The mutant reads candle closes and the replay uses the same close as the live mid.
- **Live path differs after the last candle.** The cache refreshes daily; between refreshes `perp_hist(res="hourly")` stitches the engine's own bars after the last candle. At the 25 on-the-hour overlaps the engine bar mid differs from the candle close by +2.7 bps (gold) and +4.8 bps (silver) on average, up to +32.8 and +92.2 bps at the Sunday 23:00 reopening. The live fit therefore mixes two slightly different series; the effect on today's fit is small (z +0.32 vs +0.38).
- **Gaps.** The candles contain one 3 h and three 2 h gaps. The mutant treats every candle as one 3600 s bar.
- **Parent comparison.** The engine's own backtest harness was not re-run. The comparison is on the funnel numbers in the funnel note, which the script reproduces by running `p6_ratio_funnel.py`.

## 8. What this means for the PM

- Swapping to hourly candles is enough to clear the blindness gate. It does not make the bot a high-activity bot: expect one entry event per month, not per week.
- There is no measurable edge yet (1 trade, +162 bps net). The honest status is "unproven and rare". Whether P6-02 trades before its idle retirement is close to a coin flip (P(entry by Fri 12-25 16:00) about 24% to 67%, from a rate resting on one event).
- If the mutant is seated, `LESSONS.md` says to seat it as a replacement rather than beside the parent (two bots on one identity split one book). I did not touch the roster.
- Not tested: the weekend rule's cost (market is open), 30-minute ticks, funding, the timestamp convention, and a longer history than 30 days.
