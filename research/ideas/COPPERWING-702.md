---
id: COPPERWING-702
title: KXCOPPERD upper-wing NO (YES mid 2-10c, the lowest such rung, 11 h before the 5 PM ET print), forward board only
family: NEW:wingfav
desk: P7
mandate: P7
author: Quant P7
status: gated
claimed_by: null
created: 2027-01-01
---

## Hypothesis
Eleven hours before a KXCOPPERD close, the 'greater than K' rungs priced 2-10c (the upper wing) pay less often than their price: on Kalshi's candle quotes 0 of 368 such rungs on 61 close days finished YES. UNPROVEN: no losing close day yet, a t on zero variance. It is one cell of 798 counted by the lead table (bar t 3.84), at one horizon on one side of one ladder.

## Mechanism (why the edge exists and who is on the other side)
A guess, not a finding: takers buy a cheap far-from-the-money 'above' rung half a day out as a lottery ticket, and makers quote it a tick or two inside the true probability; the premium is paid for a rare -96c day. The data cannot tell that premium from a short-tail book that has not blown up yet. The mirror wing (YES 90-98c) is -2.34c with 4 losing of 54 days and the same cell at 1 h is -0.32c, so it is not a width error that pays on both sides.

## Markets and data
- KXCOPPERD only (in `universe.series_by_pod` P7). Kalshi hourly candle quotes (history mode) and the recorded books. Clock: slow (30 minutes): at 11 h from the close the market is outside the 3 h near-close recorder, so the bot sees only the 30-minute full frames.
- Entry: among the event's two-sided 'greater' rungs with a YES mid in [2c, 10c) and a spread of at most 5c, the one with the LOWEST strike (the nested rung that carries the risk: if any higher band rung pays YES, this one pays too), NO bought at the ask (1 - YES bid), once per event, never added to, never a second rung. P(YES) passed as `fair` is the rung's leave-one-out monotone ladder fit (the file family's `pav_down` + interpolation, both neighbours quoted) else the rung's own YES mid. No new fair model. Sized off the displayed NO size at the ask, at most half of it, at most 50 contracts, at most `loss_budget_usd` 100 of worst-case loss (NO price + fee per contract), inside `ctx.limits.market_loss`.

## Expected edge net of fees and spread, and capacity
Candle cell (`python3 scripts/cell.py --series KXCOPPERD --band 2-10 --side no --h 11-13 --tried 798 --no-write`): 61 close days, 0 of 368 rungs paid YES, +2.99c a contract net of the taker fee (`ceil(0.07*C*P*(1-P))`, about 0.3c at a 95c NO), t 23.23 on zero variance, 0 losing days, first half +2.87c, second half +3.10c; verdict "unproven: no losing day in 61". One paying rung costs about -96c, which takes the mean from +2.99c to about +1.4c; the break-even loss rate is about 3% and 0 of 61 days cannot exclude 5%. The cell scores the mean of all band rungs of an event at the newest hourly frame inside 11-13 h, which is the quote exactly 11.0 h out; this file buys one rung (the lowest), so its per-event result is the cell's riskiest rung. The file's stated edge at fill is about minus the fee and half the spread (history: -3.1c a contract) because fair is the ladder's own price: the claim lives in the held-to-settlement outcome alone.
Capacity: on recorded books the displayed size at the NO ask (= YES bid size) of the lowest band rung is almost always dust (0.01 to 1 contract) and 500 in a minority of frames; `cell.py` reads a median of 1, 10th percentile 0. Order of magnitude: one to a few contracts, at most $100 of risk an event.

## Kill condition (pre-declared)
Wrong if the first event in which a band rung finishes YES on any board close day, or the median displayed size at the NO ask is under 5 contracts in half of the bets, or 40 forward close days pass with no loss and t under 3.12.

## Risks and failure modes
- Selection: one of 798 cells, found on the same hourly quotes it is scored on. The same-day likelihood note (`research/notes/p7-copper-wing12-likelihood-2027-01-01.md`, a separate read by Quant P7, not part of this file's evidence) finds 0 hits against 4.77 expected on the ladder's own mids (P about 0.007 before the 798) and that the same wing paid as often as priced at other hours.
- It is an 11 h claim, not an 11-13 h claim. The same rule (lowest band rung, NO at the ask) read on history frames at 12 h paid YES on 2 of 45 close days and at 13 h on 4 of 46 (at 11 h: 0 of 61). See "Variants".
- Candle quotes are one closing quote an hour with no trade behind them: 52 of the 61 history fills hit a quote of an hour in which the rung did not trade. The size is ASSUMED (20 a side) in history mode.
- Short-tail book: wins of about +0.6c a contract on a 100c payout, a loss of about -9.4 dollars on a 10-lot. Repeats the "no loss yet" state of COPPERFAV-701 (LESSONS: a t on no variance is not a t).
- No fills on recorded books so far (see Evidence): the board row may sit at TOO FEW DAYS for a long time.

## Evidence this shift (2027-01-01, `strategies/p7_industrial/p7_copper_wing_12h_no.py`)
Gate: `SHIP: strategies/p7_industrial/p7_copper_wing_12h_no.py  (clock: slow)` on the first run (window 11-13 h) and again on the final file (window 11-11.5 h). Backtest JSON: `research/backtests/p7_copper_wing_12h_no.json` (the tool keeps the last run of each mode; it holds the FINAL file's history and fine runs). Gate record: `research/gate/p7_copper_wing_12h_no.json`.

### Variant 1: the window exactly as specified, h in [11, 13] (first file; history run and fine run are not kept in the JSON)
- `--mode history --series KXCOPPERD`: 61 bets, 57 won, 4 lost, net -3.73 on assumed size, mean -0.06 a close day, t -0.19, worst -9.35, best +0.84; the four losing close days are KXCOPPERD-26AUG2517, 26SEP1517, 26OCT2717, 26NOV0317. 50 of 61 fills on a quote of an hour with no trade. Verdict: `verdict: LOSES on Kalshi's history: -3.73 over 61 close days (mean -0.06 a day)`.
- `--mode fine --series KXCOPPERD`: the 12 h window is visible only in the 30-minute full frames (256 full frames and 796 near-close frames on 5 recorded events; the bot acted on the 256). 2 fills (KXCOPPERD-26DEC28 at 12.7 h and 26DEC30 at 13.0 h, 500.08 displayed at each), both won, +5.6, 100 contracts got of 1000.16 displayed. Verdict: `verdict (unit: close day): positive on only 2 independent close days: not evidence yet (20+ wanted)`. One tick later: `one tick later: none of the 2 taker fills has a recorded row of its market within 200 s after it (markets far from their close that did not trade again): the result has no lower bound for the age of the quote`.
- Why it loses: the cell's 0 of 368 is the quote exactly 11.0 h out (the newest hourly frame in the window). The bot's first tick in 11-13 h is the 13 h one, where the lowest band rung (mids 7-10c) paid YES on 4 of 46 close days: as often as priced.

### Variant 2 (FINAL, the file as delivered): h in [11.0, 11.5], everything else unchanged
This is a change made after seeing variant 1's loss, to encode the cell the scan actually scored (the quote 11 h out). It adds no information: on the history frames it replays the cell's own observation, so its 61 wins are the cell again, not a second test.
- `--mode history --series KXCOPPERD`: 61 bets, 61 won, 0 lost, net +34.97 on assumed size, mean 0.57 a close day, t 35.86, worst +0.27, best +0.84; 52 of 61 fills on a quote of an hour with no trade. Verdict: `verdict: quotes-only evidence: t 35.86 on 61 close days. The size behind the quotes is ASSUMED, so this supports a capped Rookie seat on recorded books, which is the test of fills; it is not proof of an edge` (read it as: zero variance, no loss yet).
- `--mode fine --series KXCOPPERD`: the window is visible in the 30-minute full frames; **0 fills** on the 5 recorded events. The band rung's displayed NO size in the 11.0-11.5 h frames was 0.01 (12-22), 1 (12-23), 0.08 (12-28, 12-29, 12-31) and no frame fell inside 11-11.5 h on 12-30: under the 2 contracts needed for half-size to reach one. Verdict: `verdict (unit: close day): no closed bet: nothing shown`. No one-tick-later line (no fill). The file cannot be made to take a fill on recorded books at its own entry hour; the band was not loosened.

### Variants and looks counted
- Two file designs gated and run: variant 1 (window 11-13 h) and variant 2 (11-11.5 h). No `--params` variant. The window was changed after seeing variant 1's result.
- Three diagnostic reads of the same rule on the in-sample history frames (`panel.history_frames`, default readers) at entry 11, 12 and 13 h: 0 of 61, 2 of 45 and 4 of 46 YES hits of the lowest band rung. Plus the `cell.py` run quoted above (798 cells counted by the lead table).
- Hold-out: not opened, no look spent.

## Not seated, not a hold-out candidate
Not seated: no loss yet, no fill on recorded books at the entry hour, the session's history result is the scan's own cell. Not a hold-out candidate: the pooled HO-FUND-003 and HO-FUND-005 cover other horizons and bands, and a one-loss hold-out cannot reach t 3.02 on a 3c win (one -96c day against +3c days puts the mean near +1.4c with a t far below the bar). It goes on the forward board only; `forward.py register` is the PM's step.

## Sources (each opened by the author)
- `python3 scripts/cell.py --series KXCOPPERD --band 2-10 --side no --h 11-13 --tried 798 --no-write` (run 2027-01-01)
- `research/backtests/p7_copper_wing_12h_no.json`, `research/gate/p7_copper_wing_12h_no.json`
- `research/notes/p7-copper-wing12-likelihood-2027-01-01.md` (a separate Quant P7 read, opened after the runs above)
- `research/ideas/COPPERFAV-701.md` and `strategies/p7_industrial/p7_copper_lasthour_fav.py` (the template)
