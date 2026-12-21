---
id: PASSTHROUGH-404
title: AAA gas D/W ladders - live-ladder anchor plus calibrated pass-through drift to later events
family: passthrough
desk: P4
mandate: P4
author: "quant P4 (gas model, independent of the parked P4-01/P4-03 lineage)"
status: draft
claimed_by: null
created: 2026-12-21
---

## Hypothesis
The nearest-closing daily KXAAAGASD ladder already prices today's AAA level. Later daily and weekly ladders (KXAAAGASW) are priced as that level plus the market's own drift. If pump prices keep closing the gap to lagged RBOB plus a long-run margin (k_up 0.05, k_down 0.022 per day, lag 5-6 days: `research/notes/p4-passthrough-calibration-2026-12-21.md`), the later ladder's 0.5 crossing can sit off the model centre by more than fee and spread. The bot reads the level off the live ladder (no AAA print history needed), carries it forward, and trades only the gap.

## Mechanism (why the edge exists and who is on the other side)
Counterparty: retail-anchored participants who set later-dated rungs close to the posted number (flat extension plus a drift they do not tie to wholesale). Honest limit: nothing in the ledger shows the later ladders do NOT already price the drift. The calibration note could not test that; its only out-of-sample evidence is against a random walk on EIA weekly data (gas FIT_fixed 7-day RMSE ratio 0.90, t 2.1, below the multiple-testing bar). The measured drift is margin-dominated: with the prior margin 0.75 the model says -1.8c from the D-22 anchor to the weekly Dec 28 event while the ladder prices +1.5c (22:17Z frame); at margin 0.90-1.00 the sign flips. **No edge is claimed; this is a test of one structured hypothesis.**

## Markets and data
- KXAAAGASD and KXAAAGASW (exact series match; ids `K:KXAAAGASD-<date>-<strike>`, no `-T`, verified on the 71 D/W ids in data/snaps: 71 of 71 parse; diesel, state and monthly ids are excluded by the series match).
- KXRBOBFUTURE: `ref` of the 30-min bars (never the book mid, which sat 8c low on the closed weekend), stitched behind the 30-day hourly candle closes (`ctx.perp_hist(res="hourly")`, cut at the first engine bar).
- ctx.settled (filled live only for watched/held/resting ids): AAA prints as bracket mids, used only for a margin cross-check and a self-disable.
- Clock: slow. Weekend RBOB is flat (forward-filled), AAA posts daily.

## Model
1. Anchor: nearest-closing open D event; its YES curve crosses 0.5 between the last rung >= 0.5 and the next rung (adjacent in the FULL sorted list; a bid-only rung counts when its bid >= 0.5); probit-linear interpolation.
2. Centre for each open D/W event whose ticker date is after the anchor's (days from the ticker, not `close`): daily recursion A += k (RBOB(day - lag_days) + margin - A), k_up above target, k_down below. margin = PARAM prior (0.75, vs the perp), shrunk toward the median of any prints with weight prior_w 120 (about 26 weeks), so prints barely move it.
3. Gates (funnel counters in memory every tick): no_bars, no_anchor, margin_off, no_events_beyond, no_cross, close_soon, shift_small, gap_too_big, held, blocked, edge_small, no_size, sized_ok. shift = centre - the later ladder's own crossing; it must exceed (taker fee at 0.5 + half spread) / density + margin_z x margin_sd x (sensitivity of the centre to the margin) + 0.15c interpolation allowance, and stay under max_gap 4c.
4. Fair: the later ladder's own curve moved by trust (0.5) x shift, within fair_cap 0.15 of the rung mid. Every order carries fair (= P(YES)).
5. Sizing: one ladder = one subject; at most 2 rungs per event, one entry per event (no adding, so no averaging down), $150 probe notional x size_mult, <= 0.8 x market_loss, <= 0.5 x subject_loss, <= 50% of displayed ask size, gas book <= 10% of equity. Hold to settlement; close only if the shift flips beyond the entry threshold.
6. Watch: rungs a-1, a, b, b+1 of the nearest-closing D and W event (full list, bid-only rungs included), at most 6 ids per event, at most 16 wanted of the engine's 20; newest crossing ids first; open events before closed-unresolved ones; an id is re-added only when the engine's list has pushed it out.

## Expected edge net of fees and spread, and capacity
Taker fee ceil(0.07 C p (1-p)): 1.75c per contract at 50c; a 1c centre shift moves a weekly rung near the money by about 11c of probability (density 12.8 per dollar at the Dec 28 ladder), so the cost wall in centre terms is only about 0.2c; the binding allowance is the margin's uncertainty (margin_sd 0.10 x sensitivity 0.13-0.30 = 1.3-3c at 6 days). Booked edges therefore look large (7-12c at fill in the replay) and are mostly the model's bet on the margin level, which is unmeasured. Capacity is limited by the $150 probe size and the displayed 2,000-lot depth, not by liquidity.

## Kill condition (pre-declared)
Kill if after 30 settled trades realised edge at fill vs outcome is below +1c/contract, or net P&L < 0 after 21 days, or the median margin seen on 3+ prints sits more than 0.30 from the prior for 10 days (the bot disables itself at that point: gate margin_off), or the 7-day-ahead forecast RMSE of the centre (from the first 60 prints) is not below the random walk's.

## Risks and failure modes
- LESSONS "model usually came to the market": in the replay the weekly ladder repriced up 4c in 6 h and the bot (short) fills at the first frame that clears the threshold; the hypothetical mark at the last frame was -$78.84 on $143 (a mark at bids, not a result).
- Margin prior (0.75 vs observed anchor-minus-lagged-RBOB about 1.00) sets the sign of the drift; basis RBOB perp vs NYH spot rests on 4 days.
- One subject per day, one weekly ladder: all trades are one correlated bet; settled-trade count will be slow (about 1 event per day at most).
- Idle rule: it may not fill for 5 days if the shift never clears the gate.
- Weekend/holiday RBOB flat bars; AAA holiday posting unknown.

## Backtests and variants (ALL recorded)
- Gate: SHIP, hash f16fcf6e3f1e2d9f (research/gate/p4_gas_ladder_drift.json); the only warning is "never traded in three synthetic worlds" (160-tick sim worlds have no 6-day RBOB history, so every tick is no_bars; the live-frame replay below names the condition).
- scripts/backtest.py default: sim#0 +455.92 (10 fills), sim#1 -653.25 (10 fills) = plumbing only; snaps 0 fills; candles 0 fills (perps only; no ladders in that mode).
- --params variants (exactly 3, chosen before looking): (1) {"lag_days":5.0}: sim#0 +455.92, sim#1 -626.95, snaps 0, candles 0. (2) {"margin":0.9}: sim#0 +140.90 (2 fills), sim#1 0.0 (0 fills), snaps 0, candles 0. (3) {"trust":1.0}: sim#0 +471.80, sim#1 -610.17, snaps 0, candles 0.
- Why snaps = 0 is NOT evidence: the backtester's sandbox has no candle cache, so the bot sees bars from 12-19 23:30 only and is `no_bars` for the 16 frames that reach the event stage; and the recorded frames carry no nbs/nas, so a NO buy cannot fill there (`replay_backtest_like.txt` reproduces both).
- Live-input replay (the engine's run_tick over the 92 recorded frames, watch-filtered settled, bars only as the ledger holds them): research/notes/p4-gas-ladder-drift-2026-12-21.md. Replay sensitivity runs (not backtests, not used to pick defaults): margin 0.65 / 0.90 / 1.00, lag 5, margin_z 0.5.

## Sources (each opened by the author)
- research/notes/p4-passthrough-calibration-2026-12-21.md - speeds 0.051/0.022, lag 6 (5-7), gas margin 0.92 vs NYH spot, vs perp about 0.70-0.75 (low confidence), long-window or fixed margin required.
- research/notes/p4-live-bot-audit-2026-12-21.md and p4-ladder-anchor-eligibility-2026-12-21.md - regex `-T` bug, ref vs mid, 27 h of bars vs 5-day lag, anchor crossing behaviour.
- Kalshi public `get_market` reads of the finalised D-20, D-21 and W-21 rungs (public_results.json in the replay folder): prints in (3.340, 3.345] on both dates.
