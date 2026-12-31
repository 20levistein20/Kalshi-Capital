# P5-02 stop_gap: would "off" (1.0) or 0.25 have done better than 0.15? (2026-12-31)

Bot: `strategies/p5_path/p5_touch_race.py` (seated as P5-02, live override `min_edge 0.075` from `pods/P5/overrides.json`).
Exit rule (line ~158): sell when `fair < bid - take_gap` (0.01) or `fair < avg - stop_gap` (0.15 default).
Trigger: 2026-12-30 10:03:07Z bought 41 YES KXWTIHIT-31DEC272359-76V83 at 0.71; 2026-12-31 04:00:01Z the stop_gap clause sold them at 0.52 (net -9.11, model fair 0.5563).

Raw output of every run: `research/notes/code/p5_stopgap_blind_2026_12_31.out.txt`. Helper: `research/notes/code/p5_stopgap_blind_2026_12_31.py`
(it calls `scripts/backtest.py` itself, in-process, so the report lines are the tool's own; it only adds a read-only hook on
`Context.sell` that reads the on_tick locals to say WHICH clause caused each sell, then prints what the position was worth if held
and the replay-vs-ledger comparison). Paper only; nothing under data/, engine/, fund/, config/, scripts/, tests/ edited; no hold-out
(no `holdout=` argument, `data/meta/panel/history/` never opened); no Kalshi account tool called.
Note: every `backtest.py` run rewrites `research/backtests/p5_touch_race.json`; I restored it with `git checkout` afterwards.

## Commands (all from the repo root; each one is prefixed in the helper by `python3 research/notes/code/p5_stopgap_blind_2026_12_31.py strategies/p5_path/p5_touch_race.py`)

| # | args | tag |
|---|---|---|
| 1 | `--mode fine --series KXWTIHIT,KXGOLDHIT,KXSILVERHIT` | fine baseline (stop_gap 0.15) |
| 2 | `--mode fine --series KXWTIHIT,KXGOLDHIT,KXSILVERHIT --params '{"stop_gap": 0.25}'` | fine 0.25 |
| 3 | `--mode fine --series KXWTIHIT,KXGOLDHIT,KXSILVERHIT --params '{"stop_gap": 1.0}'` | fine off |
| 4-6 | the same three with `--mode snaps` | snaps baseline, 0.25, off |
| 7 | `--mode history --series KXWTIHIT,KXGOLDHIT,KXSILVERHIT` (baseline only, a probe) | history |

Three runs per mode, no other parameter variants. (The fine baseline was in fact executed three times: once through `scripts/backtest.py` directly and once as a first test of the helper, both before the logged run 1; same numbers each time, only run 1 is in the .out.txt. Seven runs are in the .out.txt.)
`--series` is read only by the history and fine modes; snaps replays every ledger snapshot and the bot ignores other series anyway.
Params shown by the tool: baseline `{'min_edge': 0.075}` (the live override, source "seated P5-02: overrides.json"); variants add `stop_gap`.

## Which modes could see the race markets

* **fine: ran.** Recorded books 2026-12-27 00:29Z to 2026-12-31 11:45Z, 210 full 30-minute frames + 45 near-close frames, 11 markets on 11 events. These
  markets close 2028-01-01 04:59Z (a year out), so they are never near-close: the bot saw them only on the 30-minute full frames; the 2428 near-close frames held none.
* **snaps: ran.** 540 steps. Same fills and P&L as fine (same quotes). It prints no verdict, no bets-by-day and no one-tick-later line (those are fine/history lines).
* **history: ran, empty.** "0 hourly frames, 0 rungs on 0 events (series KXGOLDHIT,KXSILVERHIT,KXWTIHIT)": Kalshi's filed history holds no HIT markets, and the file reads perps, which those frames
  lack in the replayed hours. Verdict "no closed bet: nothing shown". No variants run.
* **sim** is synthetic plumbing; **candles** replays perp candles only (no event markets). Not run.

## Results, per run (numbers exactly as printed)

| run | fills | exits by clause (filled) | sell orders raised | pnl net (fees incl.) | bets by close day |
|---|---|---|---|---|---|
| fine, 0.15 | 4 | stop_gap 1, take_gap 0 | 1 | `pnl -9.78 (-0.00098)`, fees 1.74; the closed bet -9.11 | 1 (0 won, 1 lost) |
| fine, 0.25 | 5 | stop_gap 2 (08:08:23Z 22 of 41 at 0.44; 10:12:38Z 19 at 0.06), take_gap 0 | 5 (3 not filled: 08:39, 09:10, 09:41, clause BOTH) | `pnl -20.02 (-0.002)`, fees 1.48; the closed bet -19.35 | 1 (0 won, 1 lost) |
| fine, off (1.0) | 3 | none filled; 3 take_gap sell orders raised (08:39, 09:10, 09:41Z) | 3, 0 filled | `pnl -27.92 (-0.00279)`, fees 1.02; no closed bet (the 41 stay open, marked at the bid) | none |
| snaps, 0.15 / 0.25 / off | 4 / 5 / 3 | identical to the three fine runs | 1 / 5 / 3 | -9.78 / -20.02 / -27.92 | no line printed |

Verdict lines, whole:
* fine 0.15: `verdict (unit: close day): LOSES on the recorded books: -9.11 over 1 close day (mean -9.11 each)`
* fine 0.25: `verdict (unit: close day): LOSES on the recorded books: -19.35 over 1 close day (mean -19.35 each)`
* fine off:  `verdict (unit: close day): no closed bet: nothing shown`
* snaps: none printed (mode has no verdict line). history: `verdict: no closed bet: nothing shown`.

One-tick-later line (fine; identical text in all three): `one tick later: none of the 4 taker fills has a recorded row of its market within 200 s after it (markets far from their close that did not trade again): the result has no lower bound for the age of the quote`
(5 fills in the 0.25 run, 3 in the 1.0 run). So there is NO one-tick-later check for any of these fills.

Independent bets each result rests on: **1 close day / 1 event / 1 market (KXWTIHIT 76V83)** in the baseline and the 0.25 run; the "off" run has 0 closed bets (its pnl is a mark on an open position). The gold (5) and silver (20) buys are still open in all runs ("2 events still open at the end").
Other fine lines: `taker fills 4: 107 contracts got of 876.04 displayed at the fill (12%)`; perp clock: the file reads perps, so these are UPPER-bound runs (106 of 255 ticks hold a perp index newer than the quotes) and I did not run `--perp-lag 1` (it is another variant; not asked).

## What the stop_gap exit gave up, or saved (baseline exit, held side = YES bid)

Baseline has exactly one stop_gap exit: 04:00:01Z, 41 YES, `fair 0.5563 < avg 0.71 - 0.15`; `fair < bid - 0.01` was False (bid 0.52), so it was the stop_gap clause alone. Take_gap exits in the baseline: 0.
Recorded YES bid / ask / displayed bid size on the frames after the exit:

| time Z (12-31) | bid | ask | bid size shown |
|---|---|---|---|
| 04:00 (exit) | 0.52 | 0.60 | 374.01 |
| 04:30, 05:02 | 0.52 | 0.60 | 374.01, 397.01 |
| 05:33 (high after exit) | 0.54 | 0.60 | 100 |
| 06:04, 06:35 | 0.53, 0.51 | 0.59, 0.58 | 418.01, 350.01 |
| 07:06 to 09:41 | 0.44 | 0.53 | 417.01, 462.01, 45.01, then 0.01 from 08:39 |
| 10:12 to 11:45 (last frame) | 0.06 | 0.97 | 17,872 |

Held, 41 contracts: 21.32 at the exit bid (0.52); 22.14 at the best later bid (0.54, +0.82 over the exit); **2.46 at the last recorded bid (0.06)**. Cost basis 29.11 before fees.
**Final result: none. The market is not settled** (no result in the ledger; close 2028-01-01 04:59Z), so what holding would have paid is unknown.

Read the table with care: `last` is 0.69 on every frame from 02:27 to the end and `vol` is 1336.02 on every frame I printed from 07:06 to the end (I did not print it earlier), so no trade is visible in that stretch. The 0.44 quote from 07:06 has 0.01 contracts behind it from 08:39 (stale), and from 10:12 the book is 0.06 / 0.97 with 17,872 / 34,364 shown, which looks like a near-empty ladder, not a market that traded at 0.06. I cannot tell from the ledger whether 0.06 is a real bid; it is simply what the engine marks a held position at.
The model's own fair kept falling after the exit (0.4534 at 08:08, 0.4122, 0.3485, 0.3768, 0.3246 at 10:12), so the model did not argue for holding either.

Why the variants lose in the replay: with 0.25 the stop does not fire until 08:08Z, where only 45 contracts were shown at 0.44 (the fill is half the displayed size: 22 sold); the other 19 sit through the 0.01-size book and are sold at 0.06. With stop_gap off the take_gap clause fires three times (fair 0.41, 0.35, 0.38 against bid 0.44) but the displayed size at 0.44 was 0.01, so nothing fills and the 41 end marked at 0.06. **Both variants' extra loss is entirely the 07:06-onwards book, not a model signal**, and the "off" number (-27.92) is an unrealised mark on a quote that may not be tradeable.

## Does the baseline reproduce the live P5-02 fills?

Yes where they overlap. Replay fills (fine and snaps): buy 20 KXSILVERHIT-30DEC272359-40V45-YES:Y @ 0.53 fee 0.35 (12-29 15:37:04Z); buy 5 KXGOLDHIT-30DEC272359-3500V3850-YES:Y @ 0.75 fee 0.07 (17:41:00Z); buy 41 KXWTIHIT-31DEC272359-76V83-YES:Y @ 0.71 fee 0.6 (12-30 10:03:07Z); sell 41 same @ 0.52 fee 0.72 (12-31 04:00:01Z).
These four match the ledger rows (data/fills, bot P5-02) to the second, contract, price and fee. Not reproduced: the ledger's gold NO buy (12-24 06:33:47Z, 10 @ 0.38, edge 0.062) and its exit (12-28 15:29:08Z, 10 @ 0.28): the buy is before the fine window and, in snaps, the replay uses the live `min_edge 0.075` while the buy had `edge 0.062` (overrides.json says the bot ran at 0.06 until 12-25); I did not test that explanation with a 0.06 run (no extra variants).

## Answer

* On the recorded books both variants did **worse** than stop_gap 0.15: -19.35 (0.25) and an open -27.92 mark (off) against -9.11, on the one position that is in the sample. The later bids were 0.52, 0.52, 0.52, 0.54, 0.53, then 0.51 (06:35Z) and lower: the best was 2c above the exit price.
* **n is far too small to tell.** It is one stop_gap exit, one bet, one close day, one market; no settled result; no one-tick-later check; the part of the book that drives the difference (after 07:06Z) is a thin or degenerate quote. The tool's own verdict for 0.15 and 0.25 is a LOSS on 1 close day, which is a count of one, not evidence about the parameter. This note does not support a change to stop_gap in either direction.
* What would settle it: more closed stop_gap exits across the race and when series (the live ledger holds only two sells by this bot, both tagged "exit edge gone/stop": 12-28 gold NO at 0.28 and 12-31 WTI at 0.52; the clause behind the gold one is not recorded), and the WTI market's own result, which arrives with its close on 2028-01-01.

## Not done

No `--perp-lag 1` run (not a stop_gap variant); no settled result for the WTI market (does not exist yet); no one-tick-later numbers (none available for these fills); no check that the 0.06/0.97 book is a real, tradeable quote (public-market tools were not called).
