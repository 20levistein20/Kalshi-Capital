# P6 gold/silver last-hour shoulder NO: our own bot, gate and backtests (2026-12-27)

Nothing here is seated. File: `strategies/p6_metals/p6_gold_silver_shoulder_no.py` (uncommitted), written from the SDK
(`engine/sdk.py`, STRATEGY_GUIDE.md) and the cell definition in `research/notes/last-hour-shoulder-2026-12-26.md`;
P3's `p3_natgas_shoulder_sell_m1.py` was read for the cell only.

## The bot (pre-declared, never changed after the first run)
Taker NO buy on KXGOLDD / KXSILVERD rungs, spread <= 5c, YES mid 10-25c, only 0.4-1.02 h before the event's close
(slow ticks land at about 1.0 h and 0.5 h). Fair P(YES) = 0.60 x the rung's own mid. That 0.60 is a restated mid, not
an outside model, and it was rounded from the pooled hit-rate / mid ratio on the same candles (gold 0.11 of a 16.6c mid,
silver 0.07 of 16.3c: about 0.55), so edge at fill (0.057) is by construction and proves nothing; only the realised P&L counts.
Size: $6 per market (0.24% of a $2,500 Rookie; the limit is 0.5% = $12.50), $10 per event, 2 rungs per event,
never above `size_mult` 1. Held to settlement. Wrong-if line: 20 settled events with net not above 0, or 3 of 10
consecutive events losing, or fills under 5 contracts a rung after 10 events.

## Commands (all run from the repo root after `bash scripts/sync_data.sh`, tick 334, 2026-12-27 02:23Z)
```
python3 scripts/admit.py strategies/p6_metals/p6_gold_silver_shoulder_no.py
python3 scripts/backtest.py strategies/p6_metals/p6_gold_silver_shoulder_no.py --mode history --days 120 --series KXGOLDD
python3 scripts/backtest.py strategies/p6_metals/p6_gold_silver_shoulder_no.py --mode history --days 120 --series KXSILVERD
python3 scripts/backtest.py strategies/p6_metals/p6_gold_silver_shoulder_no.py --mode history --days 120 --series KXGOLDD,KXSILVERD
python3 scripts/backtest.py strategies/p6_metals/p6_gold_silver_shoulder_no.py --mode snaps --days 9
python3 scripts/cell.py --series KXGOLDD,KXSILVERD --placebo KXWTI --band 10-25 --side no --tried 9
```
No `--params` variants were run: one parameter set, one run each. (`cell.py` was passed `--tried 9`: the 8 earlier
looks at this cell plus this pool.)

## Gate
`SHIP` on the first run, no REWORK, no warnings, no `--parent` needed (the duplicate check passed against every file,
including P3's; it is not a copy). Smoke fills 2, 5, 2, all positive; replays on recorded frames: 0 fills.
`python3 scripts/validate.py --strict`: valid. `python3 -m pytest -q tests`: 441 passed.

## History mode (Kalshi hourly closes 2026-08-22 to 2026-12-19; ASSUMES 20 contracts a side, taker gets half; one quote an hour)
Verdict lines, whole:
- KXGOLDD: `verdict: positive but not told apart from luck: t 0.62 on 29 close days (2+ wanted); 3 losing days, worst -5.88 against a mean of 0.24`
- KXSILVERD: `verdict: positive but not told apart from luck: t 1.5 on 28 close days (2+ wanted); 2 losing days, worst -5.75 against a mean of 0.49`
- Both: `verdict: positive but not told apart from luck: t 1.22 on 41 close days (2+ wanted); 4 losing days, worst -11.23 against a mean of 0.5`

| run | fills | net $ | close days (won/lost) | mean $/day | t | out-of-sample half $ | first half $ (total minus OOS) | max DD | fills on a no-trade hour |
|---|---|---|---|---|---|---|---|---|---|
| gold | 29 | +6.93 | 29 (26/3) | 0.24 | 0.62 | +3.20 (sharpe 0.91, 17 fills) | +3.73 | 0.00061 | 0 of 29 |
| silver | 28 | +13.61 | 28 (26/2) | 0.49 | 1.5 | +10.29 (sharpe 3.59, 17 fills) | +3.32 | 0.00059 | 0 of 28 |
| both | 57 | +20.54 | 41 (37/4) | 0.50 | 1.22 | +13.49 (sharpe 2.36, 34 fills) | +7.05 | 0.00113 | 0 of 57 |

Max drawdown is the tool's fraction of the replay's $10,000 bot (net +20.54 prints as 0.00205), i.e. about $11.30 on
the pool, which is one day on which a gold and a silver event both lost (-11.23). Per contract, `cell.py` on the same
pool without the sizing: `+6.17c over 41 close days, t 1.46 (bar 2.0)`; the cell and the bot agree it is not told apart
from luck. The tool prints close-day totals, not one line per day.

## Recorded frames
`--mode snaps --days 9`: 334 steps, **0 fills**, pnl 0.0. `cell.py`'s "Recorded books" section: 0 events on 0 close
days in the 0.5-1.5 h window for gold and silver. So n = 0: recorded books say nothing about whether the quote is there
in size. (Entry-time table: one rung on one day at 120, 90 and 10 minutes before the close, none at 75-20; the table pools the
series given, size displayed 6, 0 and 565.) Gold/silver size on the real book is unconfirmed.

## What the evidence supports
Right sign, same as the earlier note, the tool says "not told apart from luck" for gold, silver and both. Four close
days in 41 lose (worst -$11.23, a gold and a silver event on one day; singles are about -$5.8) against a +$0.50 mean day: a short-tail seller's profile. Both halves are positive.
The 0.4-1.0 h window means history mode can only trade the hourly close one hour out; the live bot also sees the
half-hour tick, which no history has. Gold and silver can lose on the same day (the worst day), so they are not two
independent bets. On the same pool `cell.py` gives the mirror cell (buy YES on 75-90c rungs) -1.54c over 40 close days, t -0.27, 7 losing days: one-sided, which is the longshot-premium/centre-bias shape and not a width error, as for gold and silver alone in the earlier note (mirror -0.03c). Same pool one, two, three and six hours out: +6.17c (t 1.46), -1.79c (t -0.39), -1.77c (t -0.44), +7.34c (t 2.65); the six-hour positive is not what this bot trades. The cause is still not shown.
