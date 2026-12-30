---
id: LADDERFAIR-321
title: Natgas daily ladder, last 0.6-1.6 h before close - the 10-50c YES shoulder rungs are overpriced; buy NO and hold to settlement, one capped bet per event (lead from hourly candle closes, not yet confirmed on recorded frames)
family: ladderfair
desk: P3
mandate: P3
author: Quant P3 (bell A)
status: seated
claimed_by: null
created: 2026-12-25
---

## Hypothesis
On KXNATGASD ladders in the last two hours before the 22:00Z close, YES rungs priced 10-50c hit less often than their price. Measured on Kalshi's hourly candle closes (history, not yet recorded frames): hit rate about 11% against a mean mid of about 27%, so buying NO at the NO ask and holding to settlement earned about +14c per contract net of the taker fee over 31 settled days, with 5 of 31 events losing (worst about -40c per contract averaged over an event's rungs). This is a lead, not a result: the cell was found by scanning, and a separate researcher's pre-registered validation (`research/notes/p3-shoulder-sell-history-2026-12-25.md`, `.prereg.txt`, `.out.txt`, read after the bot was built and gated) landed while this file was being written and reports **NOT SUPPORTED** by its own rule: headline +14.09c per contract, 90% event bootstrap [+7.69, +19.86] (30 events, 116 rungs, 13 YES hits; hit 0.102 vs mid 0.271), both halves positive, 5 of 30 events lose (worst -40.31c), natgas beats the pooled placebo by +12.67c [+4.74, +20.05], but **T3, the leave-one-out ladder-fit net per contract, is -3.59c [-3.79, -3.40]** (a single rung is not cheap against the rest of its own ladder; any edge is in the whole ladder's width). This is the same third prong as this bot's THESIS kill, so the kill condition below is already failing on history; the bot's only open question is whether the recorded-frame outcomes (realised net) and the ladder-fit edge on its own fills tell a different story.

## Mechanism (why the edge exists and who is on the other side)
Two pieces, both unproven as mechanism and only consistent with the numbers: (1) the ladder prices the last hours with a width wider than the Pyth NATGAS print actually moves (realised miss about 0.64 of the implied sd at 1 h; `research/notes/p3-ladder-calibration-history-A-2026-12-25.md`: rms z 0.607, 90% [0.498, 0.785] at 1 h, the one horizon where the pre-registered width rule was met, p 0.0023; at 3 h p was 0.0491, not established); (2) the payers are takers (retail) buying 'above' shoulder rungs as cheap lottery tickets, so the rung mid carries a longshot premium. The buyer of the YES rung is the counterparty; we take their price at the NO ask and hold. The bot takes no view of the underlying level: P(YES) = 0.55 x the rung's own mid (history ratio of hit to mid was about 0.41; 0.55 is deliberately conservative). Because that fair is a function of the rung's own price, "edge at fill" in the ledger is a constant, not a measurement (LESSONS "Measuring edge", first bullet); judge only by settled outcomes.

## Markets and data
- Series: KXNATGASD only (`m.series == "KXNATGASD"`, exact string); all rungs are "greater" strikes. Live ids look like KXNATGASD-26DEC2817-T3.130.
- Data: ladder quotes only (yb/ya, sizes, NO ask = 1 - yb); no perps, no external feed. Window h = (close - now)/3600 in [h_lo 0.6, h_hi 1.6]; eligible rung: two-sided, spread <= 0.05, YES mid in [0.10, 0.50).
- Clock: slow (30 min): about two frames per event fall in the window. Rungs are `ctx.watch`ed from h_hi + 0.5 h so depth is fetched for the buy frame.
- Bot: `strategies/p3_natgas/p3_natgas_shoulder_sell.py`, built and gated only, NOT seated. Fixed by the lead and not tuned: h_lo 0.6 [0.4, 0.8], h_hi 1.6 [1.2, 2.0], max_spread 0.05 [0.02, 0.08], mid [0.10, 0.50), shrink 0.55 [0.40, 0.80], edge_min 0.04 [0.03, 0.10], event_cap_usd 150 [0, 300], at most 3 rungs per event, limit never above 0.92, buy only (no exits), no averaging down.

## Expected edge net of fees and spread, and capacity
Taker fee per contract `ceil(0.07*C*P*(1-P))/C` on the NO price P: 1.75c at 0.50, 1.4c at 0.73, 0.6c at 0.90. Bot rule: trade if (1 - 0.55 x mid) - NO ask - fee >= 0.04. With a 2c spread the lowest passing mid is about 0.13; at mid 0.27 (NO ask 0.74): 0.8515 - 0.74 - 0.0135 = +9.8c on the model; the history realised +14c per contract on the whole 10-50c cell at 11% hit (the model assumes a 15% hit at mid 27%, deliberately worse than history).
Capacity: one bet per event, cost budget $150 shared across at most 3 rungs (a $100k desk's per-market cap is $500), taker fills at 50% of displayed size. In the backtest this meant about 200-235 contracts per event. Worst case is the whole event budget ($150, price settles above every bought rung): about 0.15% of a $100k desk. Dailies are not listed every day, so the 5-day idle rule can retire the bot; this is acknowledged in the THESIS.

## Gate and backtest (all numbers: `research/gate/p3_natgas_shoulder_sell.json`, `research/backtests/p3_natgas_shoulder_sell.json`)
- Gate: `python3 scripts/admit.py` returned SHIP on the first run (no problems, no warnings, no similarity flag). Smoke worlds: 2, 1, 1 fills; PnL -137.15, +30.54, +41.56 (plumbing only). Live-frame replays: 3 fills (-8.59) on 12-23, 2 fills (-2.89) on 12-24, 0 on 12-25.
- Backtest, snaps mode (recorded frames, 281 steps over 6.0 days, 12-19 to 12-25; 4 events settled, 12-21 to 12-24; NO sizes derived from the YES bid sizes by the backtester):

| variant (`--params`) | buys / fills | contracts | cost | fees | net | in-sample half | out-of-sample half |
|---|---|---|---|---|---|---|---|
| default (shrink 0.55, spread 0.05) | 13 buys / 26 fills (13 settlements) | 859 | $588.44 | $12.41 | +$258.15 (+30.1c per contract) | +$147.38 (7 buys) | +$103.75 (6 buys) |
| shrink 0.70 | 12 buys / 24 fills | 874 | $588.93 | $12.99 | +$272.08 (+31.1c per contract) | +$147.38 (7 buys) | +$117.68 (5 buys) |
| max_spread 0.08 | 13 buys / 26 fills | 859 | $588.44 | $12.41 | +$258.15 (identical: the 0.05 cap did not bind on any frame in this sample) | +$147.38 (7 buys) | +$103.75 (6 buys) |

  All 13 filled rungs and all 4 events won (no event lost). Per event cost $145-149 against the $150 cap (3 rungs per event; one 7-lot top-up on 12-22 from the second frame; no rung bought twice). Shrink 0.70 dropped one rung (the 0.87 NO) and put its budget into the other two on 12-23.
- Candles mode (perp candles only): 0 steps with ladder markets, 0 buys, +$0. Reason: the backtester's candle frames carry perps only (`candle_snaps` builds 596 steps with 0 event-contract markets), so a ladder strategy cannot trade there at all. Nothing was changed to manufacture fills. The hourly ladder history (`panel.history_frames`) has sizes 0 and cannot fill in any case.
- Sim mode: 7 and 5 fills, +161.11 and +248.37, plumbing only.
- `edge@fill` (0.135 default) is the constant 0.45 x mid-ish artifact of fair = 0.55 x mid, not a measurement.

## Kill condition (pre-declared)
The THESIS clause, fixed now: Wrong if after 20 settled events the realised net per contract after fees is not above 0, OR any single event's loss exceeds 3x the average event gain, OR the leave-one-out ladder-fit edge on its fills is not positive. Note for the reviewer: at the $150 cap, the second prong cannot fire while the average event gain is above $50 (the backtest average was about $65: 3 x $65 = $194 > $150), so the first and third prongs are the operative ones unless the cap is raised. 20 events is about 20 trading days of dailies; the bot will not reach it inside the 5-day idle window on its own unless it fills nearly every day.

## Risks and failure modes
- Candle closing quotes only: the lead is measured on one quote an hour with sizes 0; depth and the true NO ask are unknown. The recorded-frame backtest is 4 events: 4 of 4 wins is what a 5-in-31 loss rate gives about 50% of the time ((26/31)^4), so it is not evidence.
- One regime (about 31 usable settled days, 10-21 to 12-24); Pyth NATGAS vs HHGAS1M basis unverified (LESSONS P3-01).
- Short-tail seller: a NO book on nested 'above' rungs loses all rungs together when gas spikes through them; 5 of 31 events lost in the measured cell. The related wing-NO study found the same shape with a loss day: `research/notes/p3-natgas-wing-history-B-2026-12-25.md`, rungs <= 10c: -1.36c per contract at 6 h (n 16 days, 90% [-9.37, +3.02]), worst day -681c per event-sum, LOO -0.72c. This idea uses 10-50c mids and a 0.6-1.6 h window, a different cell, but the same short-tail risk and the same warning: a carry that wins most days can be negative after one loss.
- Selection: the cell was found by scanning (`python3 scripts/calibration.py --history`, Bonferroni t threshold 3.85 over 424 tests). In the repo's current `research/calibration/history.json` (generated 2026-12-25 20:38Z; a different cut than the lead's) KXNATGASD 0-2h NO net is +12.17c (obs) / +13.05c (event mean, t 8.14, 22 events, 'candidate' but 45 obs) at 10-25c and +9.68c / +12.82c (event mean t 1.55, 23 events, hit 25% vs mid 37.95%, 'no edge') at 25-50c. The lead's own cells (10-25c: 30 events, 60 rungs, 1 YES hit, +12.1c; 25-50c: 31 events, 59 rungs, 12 hits, mean mid 37c, +13.6c) came from another run and I did not reproduce them; the stronger half of the cell is the 10-25c part, where a hit costs 75-90c.
- Control: the lead reports milder, same-sign effects on Brent, gold, silver, copper, diesel and AAA daily ladders in the same window, so this may be a generic last-hour shoulder bias rather than a natgas width effect. I did not re-run the control. A generic bias would be more likely to persist, but it is also a bet against a very common market structure.
- Width evidence is thin: LADDERFAIR-320 (rejected as a family trade) found the last two hours at ratio 0.77 for natgas and flagged N_eff about 2.2 of 5 ladders per close-day; LADDERFAIR-318 (width) did not reach n 60. Nothing here is independent of those 35 days.
- Lessons that apply: "Measuring edge" (fair is a function of price, so booked edge is not a measurement), "Ladders and subjects" (nested rungs are one bet: the cap is per event), "Fees and spreads" (fee wall; the 4c edge_min is above 1.5-2c fee), "Process" (log funnel counters each tick: the bot logs events / in-window / eligible / pass / orders every tick).
- Idle rule: dailies are not listed every day (longest fill-less stretch in the replay 1.88 days); live eligibility is a calendar question for the seat memo.
- Do not claim an edge: no backtest here can prove one.

## Sources (each opened by the author; the reviewer opens them again)
- `research/notes/p3-ladder-calibration-history-A-2026-12-25.md` (+ `.out.txt`, `.prereg.txt`) - KXNATGASD ladder width vs outcome on 35 days: rms z 0.607 at 1 h, 0.738 at 3 h.
- `research/notes/p3-natgas-wing-history-B-2026-12-25.md` (+ `.out.txt`) - wing NO (<= 10c) is negative net of fees on 16 days: the same short-tail shape, a different cell.
- `research/calibration/history.md` and `history.json` (`python3 scripts/calibration.py --history`) - the 0-2h NO cells quoted above.
- `research/ideas/LADDERFAIR-320.md` - closing-clock test of the five daily ladders, rejected as a family; natgas-only dated re-open.
- No external sources; every number is from files in this repository.

## Update 2026-12-26 (Head of Engineering, Fable improvement run): narrowed by `scripts/cell.py`, mutant m1 gated
- `research/notes/last-hour-shoulder-2026-12-26.md` and `.natgas.cell.md`: the 10-25c cell holds only at the last hourly quote (+12.39c, t 12.22, 35 events, 1 loss; +1.69c two hours out; negative at 3 h and 6 h); the 25-50c cell loses on 10 of 36 events (t 2.16); the mirror (YES on 75-90c) is +1.58c, t 0.30, so the effect is one-sided; WTI as a placebo shows nothing. Other 5 PM ET dailies: Brent +9.96c (t 2.76), gold, silver, copper not told apart from luck. 12 variants were looked at in that run and are listed in the note.
- `strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py` (gate SHIP, parent this idea's file): mid 10-25c, window 0.6-1.25 h, and a kill rule without the leave-one-out prong (that prong cannot test a claim about the whole shoulder against the print, and fired before any fill). History mode: 36 fills on 29 close days, 28 won, 1 lost, t 4.49, out-of-sample half +19.63, size ASSUMED. Snaps: 8 fills, +$89.73 on 4 events, 500 contracts displayed at the quote. READY TO SEAT line in pods/P3/NOTES.md; not seated by that run.
- Variants now on this idea's count: the parent as gated (t 1.83), `mid_hi 0.25` (t 3.32), `mid_lo 0.25` (t 1.44), and m1 (t 4.49): four. m1 was chosen after seeing the first three and the horizon table, so its history t is in-sample; only forward events on recorded books count.

## Update 2026-12-30 (Quant P3, bell C): P3-04's first live close lost; variants counted
- Live: KXNATGASD-26DEC2917 settled 2.793; P3-04's T2.790 NO (bought 20:47Z, h 1.20, 22c YES) lost, net -31.89 on the event (-35.0c a contract after fees). Trace and entry-hour table: `research/notes/p3-1229-loss-trace-2026-12-30.md` (blind-verified; n = 2 closes, descriptive).
- Variants on this cell's count now: the four above plus the pre-declared fine-mode runs of 12-29/12-30 (`h_hi 1.1`, `edge_min 0.06`, slow clock) = 7 looks; `h_hi 1.1` was chosen after seeing the 12-29 loss, so it is in-sample and must not be seated on `research/notes/p3-tonight-1229-runner.out.txt` (+66.01 on 2 close days, "not evidence yet").
- The first-cross fast-clock entry and cell.py's last-frame-in-window entry are different observations; the 49-day candle t does not cover P3-04's actual entries. Forward events on recorded books only.
