# P5-02 touch-race bot replayed on the recorded frames (Trader P5, 2026-12-29)

Bot: `strategies/p5_path/p5_touch_race.py` (P5-02, CADENCE slow). Replayed unchanged through the real engine with
`scripts/backtest.py --mode fine`. Every figure below is from a command output of this session; nothing was
edited under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`. No Kalshi account tool was called.

**Short answer.** At min_edge 0.075 the bot makes 2 fills (silver 20 contracts, gold 5), P&L -0.67 USD of which
-0.42 is fees and -0.25 is marking the two longs to the bid; no exit fires, no bet is closed, the verdict line says
"nothing shown". Plain and lagged-perp runs agree to the cent. The one trade that has had time to show anything
(silver, 2 h 4 min) did NOT converge: the model fair rose 0.633 -> 0.730 while the quote stayed 0.52 / 0.53. This is
a plumbing check on 2.7 days and says nothing about edge.

## 1. Commands (run from the repo root)

Override: `backtest.py` cannot read `pods/P5/overrides.json` (the live min_edge 0.075 for P5-02, "re-applied
2026-12-25"), but it takes `--params`, which goes into the sandbox roster. Every run below passes
`--params '{"min_edge": 0.075}'` and its header prints `params={'min_edge': 0.075}`. I also ran the default 0.06
(section 5). F = `strategies/p5_path/p5_touch_race.py`.

```
python3 scripts/backtest.py F --mode fine --params '{"min_edge": 0.075}' --series KXGOLDHIT
python3 scripts/backtest.py F --mode fine --params '{"min_edge": 0.075}' --series KXGOLDHIT --perp-lag 1
python3 scripts/backtest.py F --mode fine --params '{"min_edge": 0.075}' --series KXSILVERHIT
python3 scripts/backtest.py F --mode fine --params '{"min_edge": 0.075}' --series KXSILVERHIT --perp-lag 1
python3 scripts/backtest.py F --mode fine --params '{"min_edge": 0.075}'
python3 scripts/backtest.py F --mode fine --params '{"min_edge": 0.075}' --perp-lag 1
python3 scripts/backtest.py F --mode fine --params '{"min_edge": 0.075}' --clock fast [--series KXGOLDHIT|KXSILVERHIT] [--perp-lag 1]   (6 runs)
```

(The CLI rewrites the tracked file `research/backtests/p5_touch_race.json` on every run; I restored it with
`git checkout` so the tree holds only this note and two probe scripts.)

## 2. Results (min_edge 0.075)

| run | steps | fills | pnl | fees | edge@fill | contracts got / displayed |
|---|---|---|---|---|---|---|
| KXGOLDHIT plain | 128 | 1 | -0.12 | 0.07 | 0.0914 | 5 / 11.03 (45%) |
| KXGOLDHIT `--perp-lag 1` | 128 | 1 | -0.12 | 0.07 | 0.0885 | 5 / 11.03 (45%) |
| KXSILVERHIT plain | 128 | 1 | -0.55 | 0.35 | 0.1028 | 20 / 40 (50%) |
| KXSILVERHIT `--perp-lag 1` | 128 | 1 | -0.55 | 0.35 | 0.102 | 20 / 40 (50%) |
| all series plain | 1443 | 2 | -0.67 | 0.42 | 0.10052 | 25 / 51.03 (49%) |
| all series `--perp-lag 1` | 1443 | 2 | -0.67 | 0.42 | 0.0993 | 25 / 51.03 (49%) |
| `--clock fast`, all three scopes, plain and lagged | identical to the rows above | | | | | |

Plain (upper bound) and lagged (lower bound) agree on fills, contracts, P&L and fees; only the edge at fill moves
(0.003 on gold, 0.0008 on silver). So by the rule in `_COMMON.md` the result "counts", but what counts is 2 fills.

**`perp clock` lines, quoted whole.**

Gold and silver plain (identical text for both series):
> perp clock: in 106 of 128 replayed ticks with perps the perp index is NEWER than the tick's quotes (median +65 s against the tick's start; the quotes were fetched before it). Those ticks were recorded before the engine fetched the perps first (2026-12-29). A bot that prices an event quote from a perp saw the index AFTER the quote it was filled at: for such a bot this run is an UPPER BOUND, `--perp-lag 1` is the lower bound, and only a result both runs agree on counts. A bot that never reads the perps is not affected

All series plain:
> perp clock: in 1089 of 1443 replayed ticks with perps the perp index is NEWER than the tick's quotes (median +25 s against the tick's start; the quotes were fetched before it). Those ticks were recorded before the engine fetched the perps first (2026-12-29). A bot that prices an event quote from a perp saw the index AFTER the quote it was filled at: for such a bot this run is an UPPER BOUND, `--perp-lag 1` is the lower bound, and only a result both runs agree on counts. A bot that never reads the perps is not affected

Lagged: gold
> perp clock: --perp-lag 1: each tick was served the perps of the recorded tick 1 before it (median age of the index against the tick's start 103 s; 1 ticks had none that far back). LOWER BOUND for a bot that prices an event quote from a perp: a live bot sees an index a few seconds old, this one a tick old

silver: the same text with 103 s; all series: the same text with "median age ... 95 s". The `--clock fast` runs print the same perp clock lines as the plain/lagged runs of the same scope.

**Verdict line, quoted whole** (identical in all 12 runs, including `--clock fast`):
> verdict (unit: close day): no closed bet: nothing shown

Also printed in every run: `bets by event ... none`, `bets by close time ... none`, `bets by close day: none`,
`1 events still open at the end` per metal (2 in the all-series run), `ranking rules off in this replay ... neither would ever have fired`.

## 3. What the bot did

Both fills are Yes buys of a "which barrier first" race that closes 2027-12-31 04:59:00 UTC (ticker `30DEC27`).

| | silver `KXSILVERHIT-30DEC272359-40V45` ($40 first) | gold `KXGOLDHIT-30DEC272359-3500V3850` ($3,500 first) |
|---|---|---|
| fill time (UTC) | 2026-12-29 15:37:04 | 2026-12-29 17:41:00 (the last recorded frame) |
| buy | 20 @ 0.53 (displayed ask size 40), fee 0.35 | 5 @ 0.75 (displayed 11.03), fee 0.07 |
| model fair at fill, plain / lag 1 | 0.6328 / 0.632 | 0.8414 / 0.8385 |
| logged edge (tag) | 0.085 / 0.084 | 0.078 / 0.075 (lagged edge sits on the 0.075 threshold) |
| bid at last frame | 0.52 | 0.74 |
| mark to bid (qty x (bid - px)) | -0.20 | -0.05 |
| P&L = marks - fees | -0.55 | -0.12 |

Total -0.67 = -0.25 marks - 0.42 fees. This reproduces the engine's own `-0.67`.
Cross-check against the live ledger (read only, `data/fills` and `data/accounts/P5-02.json`): live P5-02 holds exactly
these two lots, same timestamps, quantities, prices, fees, marks 0.52 / 0.74. The replay is therefore the live bot.

**Contracts got vs displayed**: 25 of 51.03 (49%): the engine fills `execution.fill_fraction` of the displayed size.
None under 5 contracts.

**P&L per event / close day.** The script has no closed event, so its tables are empty ("none"). By hand, both
events are open and close at the same instant (one close time, one close day, 2027-12-31): silver -0.55, gold -0.12.

**Independent bets.** Two fills, two events, one close day, and economically one: gold and silver races are one
correlated metals move (both are Yes = "the metal falls to its lower barrier first", both bought as spot fell).
Treat n as 1 correlated bet, and 0 closed bets.

**Exits.** No sell fired in any run (0 exits). The exit rule is `fair < bid - 0.01` or `fair < avg - 0.15`. Checked on
every model call after the fills (silver: the fill tick plus 4 later frames, gold: the fill tick only): fair stayed
above the bid and above avg - 0.15 each time (silver fair 0.633 -> 0.730 against a 0.52 bid), so it never triggered.
The replay starts flat on 12-27, so it cannot show the live exit that did fire: P5-02's earlier gold NO lot (10 @ 0.38
bought 12-24 06:33Z, before coverage) was sold 12-28 15:29Z "exit edge gone/stop" (live `data/fills`). That is a live
fact, not a replay result, and its sale (10 @ 0.28) is not in the replay's P&L.

## 4. Do the trades converge to the model fair?

Not shown; the only evidence points the wrong way. Numbers are from a logging wrapper around `TouchRace.model`
(`research/notes/code/p5_race_replay_path_probe_2026-12-29.py`; same -0.67 P&L as the stock run, so it does not change the bot).

- **Silver**, after the 15:37Z fill (4 later 30-minute frames, to 17:41Z): fair 0.6328 -> 0.6552 -> 0.6997 -> 0.7012 -> 0.7301
  (silver perp 41.77 -> 41.29) while the book sat at bid 0.52 / ask 0.53 in every frame, the market's cumulative volume
  at 279.66 in all 12 frames from 12:01Z to 17:41Z, last trade 0.53. The gap fair - ask went 0.103 -> 0.200: it widened, nothing converged.
  Mark-to-bid is -0.20. The model fair is not a P&L; at the last fair the position would be +4.00 (lag 1: fair 0.7227), but the bid says
  otherwise and the race settles in 2027.
- **Gold**: filled on the last frame, so there is no later tick: convergence is untestable.
- The edge was a quote that stopped moving while the perp did. Across all 127 quoted silver ticks the mean of (model fair - book mid) is +0.0115
  (range -0.023 to +0.205), gold -0.0098 (range -0.069 to +0.096): away from the stale-quote spells the model sits near the book, which is not an edge claim either.
- Why vol barely matters here: the deadline is about a year away, so lo and hi (vol x 0.75 / 1.25) agree to four decimals (silver 0.6328 / 0.6328).
  Fair is the driftless log gambler's ruin ln(S/L)/ln(U/L) (silver check: 1 - ln(41.77/40)/ln(45/40) = 0.632).
  The 0.075 override exists because that formula overstates by about 1.2c against the settlement feed (`pods/P5/overrides.json`).

## 5. Min-edge sensitivity (default 0.06, run through the same probe, not the CLI)

`python3 research/notes/code/p5_race_replay_fills_probe_2026-12-29.py <lag> - '{}' data`: lag 0 and lag 1 both give 2 fills,
pnl -0.67, fees 0.42. The silver fill is the same (15:37:04). The gold fill moves one hour earlier (16:38:50 vs 17:41:00) at the same
0.75 price, edge tag 0.064 (below 0.075, which is why 0.075 waits). The live fill at 17:41 matches 0.075, so the live override is in force.

## 6. Limits

1. **Not two-minute frames for this bot.** The near-close recorder keeps only markets within 3 h of close; these
   races close in 2027. In every run "1315 near-close frames held no such market and were skipped": the bot saw only
   the 128 full 30-minute frames. `--clock fast` therefore changes nothing (identical rows). The 2-minute detail the mode is built for is not used here.
2. **Coverage**: books 2026-12-27 00:29Z to 2026-12-29 17:41Z (17:48Z all-series), 3 recorded days, 128 frames, 2.7 days. Frames within a day
   are heavily autocorrelated. The all-series run found no entry in the 7 WHEN-touch markets (gold 4000 x2 deadlines, silver 50 x2, WTI 90 x3) or in the other race rungs.
   There is no `KXWTIHIT` race in the frames. The frames hold 3 gold and 2 silver race rungs.
3. **Marks, not outcomes.** The races settle 2027-12-31; P&L is -0.25 at the bid minus 0.42 fees, no result exists, zero closed bets.
   "-0.67" is plumbing: it says the fills, fees, size and marks reproduce the live ledger, not that the bot has or lacks edge.
4. **Taker only, starts flat, perp clock.** Plain runs are upper bounds (index newer than the quotes in 106 of 128 / 1089 of 1443 ticks); lag 1 is a tick (~95-103 s)
   too old; both agree here. Fill size is the engine's fill fraction of the displayed size; no latency is modeled.
5. **One correlated bet** (section 3). The strategy's own wrong-if test needs 30 settled touch trades; this has 0 settled.
6. **min_edge** passed by `--params`, not read from `pods/P5/overrides.json`. Before 12-25 05:30Z the live bot ran at 0.06 (override lost); the replay applies 0.075 throughout.
7. The by-hand marks and fair path in sections 3-4 come from my probe scripts (`research/notes/code/p5_race_replay_*_2026-12-29.py`), which wrap the same
   `run_fine` call as the CLI; their P&L and fills equal the CLI's (-0.67, 2 fills, 25 contracts of 51.03).
