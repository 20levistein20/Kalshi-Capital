# P4 AAA daily pair maker on the recorded two-minute books: pairs vs naked (2026-12-30)

Quant P4 developer subagent. A measurement, not a seat and not an edge claim. Paper fund; nothing under `data/`, `engine/`, `fund/`, `config/`,
`scripts/`, `tests/` or `pods/` was edited; no connector call; no scheduled task. Bot file: `strategies/p4_fuel/p4_aaa_pair_maker.py`
(sha256 prefix `6faea828f6ce2136`, gate **SHIP** on the first full run of that hash, `python3 scripts/admit.py strategies/p4_fuel/p4_aaa_pair_maker.py`).
Script and output: `research/notes/p4-aaa-pair-maker-2026-12-30.py` / `.out.txt` (full matrix, about 11 minutes, deterministic; the last two full runs were diffed: identical
apart from one table I fixed between them), raw CLI lines: `research/notes/p4-aaa-pair-maker-2026-12-30.cli.txt`.

## Answer in five lines
1. **Plain quoting loses on every run, in both `--prints` modes, on both clocks and on both perp lags.** Settled events only: pairs **-$6.48** (81 sets, **-8.00c a set**),
   naked remainder **-$23.03** (59 contracts, -39.0c a contract), total **-$29.51** on 3 independent close days (12-27, 12-28, 12-29), about -13.4c per settled contract.
2. **The "pairs" are not the spread.** 61 of the 81 sets have their two legs filled 1 to 6 hours apart on a ladder that moved in between (30 gas at -15.83c, 0 of them above zero; 31 diesel at -6.06c), 10 more 10 to 60 minutes apart (0.00c), so they lock the move, not the half-spread
   (-8.0c on average over all 81). The only sets whose legs filled within 10 minutes of each other are 10 diesel sets of the 12-27 event (two 5-lot blocks: +6c and -3c a set): **+1.50c a set, +$0.15 in all, one event**.
3. **The naked remainder dominates and is one-sided.** All 49 naked diesel contracts are NO and lost on both days they existed (12-28 -$17.38, 12-29 -$4.10: the print finished above every rung it was short);
   gas 10 naked contracts -$1.55 (5 YES + 5 NO). Zero naked winners, so there is no "winners share one move" to explain: the losers share one side (short the level) on two diesel close days.
4. **The pull rule changed little and it cannot be told from luck.** Rule on vs off: **$0.00** on the settled events at `--perp-lag 0`, **+$2.55** at `--perp-lag 1` (of -$29.51), and the 12 bps variant +$4.85 (lag 0). Three events carry all of it.
5. **n is a handful.** 3 settled close days and 5 subject groups (gas 12-28, 12-29; diesel 12-27, 12-28, 12-29) against a gate of 20 close days. Of 64 fills, 57 were made in the part of the replay that can fill only on a trade-through (adverse by construction), 7 on the two-minute book; 19 of the 64 are in events not yet settled.

## What was built
`p4_aaa_pair_maker.py`: `NAME "AAA daily pair maker"`, `POD "P4"`, `CADENCE "fast"` (the gate agrees: clock fast). Joins the best YES bid and the best NO bid (= the YES ask) post-only of up to 4 rungs per event
nearest 0.50 whose YES mid is 0.15-0.85 and YES bid 0.05-0.95, 5 lots a side (held plus the new order at most 10 per side per rung, one resting order per side), `ttl` 6 slow ticks, re-posted only when the price moved or under 2 ticks of life are left
(an order at the right price keeps its queue place). Every buy carries `fair` = the rung's own mid (so the logged edge at fill is the distance from the bid to the mid by construction: booked +2.25c a contract gas, +4.73c diesel,
`--json` of the base runs). Series come from `config/fund.json` `universe.series_by_pod["P4"]` through `ctx.cfg`, filtered to the declared daily AAA series; if the config does not hold both declared series the bot
quotes nothing (charter check in code; no other P4 file reads config, `strategies/p8_flow/p8_fastclock_flat_maker_m4.py` only mentions it in a docstring). No quote in the last 13 minutes before a close (the 10-minute rule plus one
two-minute tick, so nothing rests inside the last 10). Event worst case over every AAA value, resting orders counted as filled, kept under `event_cap_usd` $60 (largest *held* worst case seen in the replay: gas $13.55, diesel $21.95).
Maker fee: `m.fee[2]` is 0 on KXAAAGASD, KXAAAGASW, KXDIESELD, KXDIESELW and 1 only on KXAAAGASM (the one-liner in Commands below); the bot also skips a rung whose pair would not lock a positive amount after maker fees.
**The one rule on top: the pull rule.** RBOB (gas) and diesel perp mid, compared with the latest bot-tick observation at least 10 minutes old (an older reference, up to 45 minutes, is read against a threshold scaled by sqrt(age/10 min));
move over 25 bps pulls (cancels and does not quote) the NO side when the perp is up (informed takers buy YES and hit the NO bid) and the YES side when it is down. 25 bps is about the 90th percentile of the absolute 10-minute move of both perps on the
12-24 to 12-30 tape (`data/meta/perp_tape_archive`, 50/75/90/95/99% of the absolute 10-minute move, diesel / RBOB: 0/3.3, 9.6/12.6, 22.9/25.2, 33.3/33.7, 53.0/53.5 bps, closed periods included): chosen before any replay was read.
No other rule: no inventory skew, no price improvement, no taking, no exits (held to the AAA print).

Built in two passes; the first draft is **not** a variant but is disclosed: it keyed resting orders by `inst[2:-2]` while market ids carry the `K:` prefix, so stale quotes were never cancelled and several stale NO bids at different prices filled in one tick
(first gas run: 31 fills, -$10.08 marked). I saw it in the first fills, fixed it (`inst[:-2]`), and the quick re-run gave the 24 fills below. Then I moved the close rule from 10 to 13 minutes (the base numbers did not change: gas 24 fills -$6.30, diesel 40 fills -$23.21 before and after).
The numbers below are all from the final hash.

## Commands (every number below comes from one of these)
```
python3 scripts/admit.py strategies/p4_fuel/p4_aaa_pair_maker.py                              # SHIP
python3 research/notes/p4-aaa-pair-maker-2026-12-30.py > research/notes/p4-aaa-pair-maker-2026-12-30.out.txt   # the whole matrix below, with its own accounting
python3 -W ignore -c "import sys,collections;sys.path.insert(0,'.');from engine import panel;f=collections.defaultdict(set)
for fr in panel.frames('data',fine=True):
    for m in fr.get('markets') or []:
        s=m.get('series') or ''
        if s.startswith(('KXAAAGAS','KXDIESEL')): f[s].add(tuple(m.get('fee') or ()))
print({k:sorted(v) for k,v in sorted(f.items()) if k in ('KXAAAGASD','KXAAAGASW','KXAAAGASM','KXDIESELD','KXDIESELW')})"
# -> {'KXAAAGASD': [('k', 1.0, 0)], 'KXAAAGASM': [('k', 1.0, 1)], 'KXAAAGASW': [('k', 1.0, 0)], 'KXDIESELD': [('k', 1.0, 0)], 'KXDIESELW': [('k', 1.0, 0)]}   (third field = maker fee flag)
```
Each run in `.out.txt` prints the CLI command that makes the same replay (`run_fine` with the CLI's arguments; I checked the CLI against the script for the 10 base/lag/clock runs: verdict lines identical, `.cli.txt`).
Sections of the output: `sed -n '/^POOLED/,/^NAKED/p'`, `sed -n '/^NAKED REMAINDER/,/^(4)/p'`, `sed -n '/^(4) WHAT/,/^WINDOW/p' research/notes/p4-aaa-pair-maker-2026-12-30.out.txt`.

## 1. The backtest lines, whole (base parameters, `--perp-lag 0`, the file's fast clock)
`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXAAAGASD --prints volume`

```
prints: --prints volume: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (the whole step as one print at the last trade's price, behind the displayed queue at that price). 1211 steps became prints (1.13373e+06 contracts; 296 between frames more than 300 s apart, trade-through only; 158 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 50 dropped with no side; maker fills 24 (120 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
verdict (unit: close day): LOSES on the recorded books: -6.3 over 2 close days (mean -3.15 each)  [24 maker fills made from volume steps (--prints volume), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXAAAGASD --prints strict`

```
prints: --prints strict: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (trade-through only: an order is hit only when the last trade went through its price). 1188 steps became prints (1.12859e+06 contracts; 296 between frames more than 300 s apart, trade-through only; 157 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 73 dropped with no side; maker fills 24 (120 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
verdict (unit: close day): LOSES on the recorded books: -6.3 over 2 close days (mean -3.15 each)  [24 maker fills made from volume steps (--prints strict), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXDIESELD --prints volume`

```
prints: --prints volume: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (the whole step as one print at the last trade's price, behind the displayed queue at that price). 616 steps became prints (226202 contracts; 229 between frames more than 300 s apart, trade-through only; 84 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 27 dropped with no side; maker fills 40 (186 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
verdict (unit: close day): LOSES on the recorded books: -23.21 over 3 close days (mean -7.74 each)  [40 maker fills made from volume steps (--prints volume), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXDIESELD --prints strict`

```
prints: --prints strict: resting orders were filled from the VOLUME STEPS between frames, not from recorded prints (trade-through only: an order is hit only when the last trade went through its price). 606 steps became prints (225270 contracts; 229 between frames more than 300 s apart, trade-through only; 83 of markets outside their last hours on the two-minute book before the step, which the engine records since 2026-12-29 19Z), 37 dropped with no side; maker fills 40 (186 contracts, the fund's share is execution.maker_print_fraction of a step). For an order that JOINS the best price `volume` is the upper bound on contracts and `strict` the lower; an order that improves it is filled alike by both (checked 2026-12-29 against the ledger's real print tape on 281 complete two-minute intervals: of the intervals in which a resting bid really was hit the volume rule finds 74% (YES) and 83% (NO) with 3% false; for a bid JOINING the best bid it counts 115% and 162% of the contracts that could hit it and the strict rule 63% and 89% (20% and 28% of the intervals); for a bid one tick BETTER than the best the two rules are the same rule, 112% and 148% of the contracts). A step also holds the trades of the seconds before the order could have rested, and in frames older than 2026-12-29 19Z a market more than 3 h from its close is seen every 30 minutes, where only a trade-through is counted. Count a maker result only when both runs agree
verdict (unit: close day): LOSES on the recorded books: -23.21 over 3 close days (mean -7.74 each)  [40 maker fills made from volume steps (--prints strict), not from recorded prints]
```

The two modes give the same fills here (24 gas, 40 diesel) for a reason that is in the data, not a bug I could find: the orders **join** the best bid behind a displayed queue (median queue ahead 13 contracts gas, 2 contracts diesel at posting,
never an empty queue), and almost every fill is a trade-through, which both rules count. Because the file reads the perps, `lag 0` is an upper bound and `--perp-lag 1` the lower bound (the `perp clock` line: 365 of 588 gas and 365 of 484 diesel ticks hold a perp index newer than the quotes):
the verdict lines of those and of `--clock slow` (one run each as asked, volume; lag also strict):

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXAAAGASD --prints volume --perp-lag 1`
```
verdict (unit: close day): LOSES on the recorded books: -7.55 over 2 close days (mean -3.78 each)  [22 maker fills made from volume steps (--prints volume), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXAAAGASD --prints strict --perp-lag 1`
```
verdict (unit: close day): LOSES on the recorded books: -7.55 over 2 close days (mean -3.78 each)  [22 maker fills made from volume steps (--prints strict), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXAAAGASD --prints volume --clock slow`
```
verdict (unit: close day): LOSES on the recorded books: -6.3 over 2 close days (mean -3.15 each)  [24 maker fills made from volume steps (--prints volume), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXDIESELD --prints volume --perp-lag 1`
```
verdict (unit: close day): LOSES on the recorded books: -19.41 over 3 close days (mean -6.47 each)  [39 maker fills made from volume steps (--prints volume), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXDIESELD --prints strict --perp-lag 1`
```
verdict (unit: close day): LOSES on the recorded books: -19.41 over 3 close days (mean -6.47 each)  [38 maker fills made from volume steps (--prints strict), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXDIESELD --prints volume --clock slow`
```
verdict (unit: close day): LOSES on the recorded books: -25.45 over 3 close days (mean -8.48 each)  [41 maker fills made from volume steps (--prints volume), not from recorded prints]
```

## 2. Pairs vs naked (settled events only; `.out.txt` has every per-event row)
| base, `--prints volume` = `strict` | gas (KXAAAGASD) | diesel (KXDIESELD) | pooled |
|---|---|---|---|
| post-only orders accepted (re-posts included) / rungs | 61 / 9 | 133 / 16 | 194 / 25 |
| fills / contracts (YES, NO) | 24 / 120 (55, 65) | 40 / 186 (71, 115) | 64 / 306 (126, 180) |
| of which more than 3 h from the close / inside the last 3 h | 24 / 0 | 35 / 5 | 59 / 5 |
| settled close days with fills | 12-28, 12-29 | 12-27, 12-28, 12-29 | 12-27, 12-28, 12-29 (3) |
| subject groups (one ladder = one bet) | 2 | 3 | 5 (gas and diesel of one day share a wholesale move) |
| rungs with a fill: both sides / YES only / NO only | 5 / 1 / 3 | 8 / 1 / 6 | 13 / 2 / 9 |
| **completed sets** / locked $ / per set | 30 / -4.75 / -15.83c | 51 / -1.73 / -3.39c | **81 / -6.48 / -8.00c** |
| sets locking above / at / below zero | 0 / 0 / 30 | 25 / 0 / 26 | 25 / 0 / 56 |
| sets by gap between their two fills | 1-6 h: 30 at -15.83c | <=10 min: 10 at **+1.50c**; 10-60 min: 10 at 0.00c; 1-6 h: 31 at -6.06c | |
| **naked remainder**: contracts / $ / per contract | 10 / -1.55 / -15.5c | 49 / -21.48 / -43.8c | **59 / -23.03 / -39.0c** |
| total settled (= pairs + naked, reconciles to the cent with the backtest's per-event nets) | -6.30 | -23.21 | **-29.51** |
| the backtest's own marked P&L incl. the still-open 12-30 events (`--json`) | -11.61 | -28.22 | |

The 64 fills include 19 fills in the 12-30 events (closing 04:59Z 12-30, settling about 15Z), which are open at the end of the data and not scored: gas 10, diesel 9; the settled events hold 45 (gas 14, diesel 31). The pooled `fills` column of the POOLED table counts all 64.

By close day (pairs / naked / total, pooled gas + diesel, $): **12-27** +0.15 / 0.00 / +0.15 (diesel only; the gas 12-27 ladder had no fill: the data start 4.5 h before its close); **12-28** -3.33 / -17.38 / -20.71; **12-29** -3.30 / -5.65 / -8.95.
Naked sign by close day: **0 positive, 2 negative, 1 empty** of 3. The AAA prints (settle_values, change on the day before): gas 12-28 3.3348 (-0.65c), 12-29 3.329 (-0.58c); diesel 12-27 4.9121 (-3.76c), 12-28 4.9074 (-0.47c), 12-29 4.9125 (+0.51c).
The diesel naked book (all NO) was short rungs 4.875 to 4.905 on 12-28 and 4.895 to 4.905 on 12-29; the print finished above all of them both days, (a NO lot bought at 0.75 on the 4.885 rung means the ladder then priced that rung's YES near 0.25; the print landed 2.2c above it).
That is two events carrying -$21.48, one wrong-way book: n_eff of about 2.

### Where the fills are made (this matters for how to read the sign)
| regime of the fill | fills / contracts | settled lots P&L |
|---|---|---|
| 30-minute frames, trade-through only (before 12-29 19Z and over 3 h from the close) | gas 24 / 120, diesel 33 / 159 | gas -9.00c a contract (-$6.30 on 70), diesel **-18.31c** (-$23.80 on 130) |
| two-minute book (inside the last 3 h, or on/after 12-29 19Z) | gas 0, diesel 7 / 27 | diesel **+2.81c a contract (+$0.59 on 21)** |

57 of 64 fills are in the first regime, where a resting order is filled only when the recorded trade went through its price: that is adverse selection by construction, so its negative sign is partly the replay's rule and not a measurement of a real queue.
The second regime is the fairer one and has 7 fills (21 settled contracts, one series, +2.8c a contract): the sign is the one a half-spread gives, but 21 contracts on one series is not a measurement. Neither regime can say what a real queue earns.

## 3. Variants tried (at most 3; all recorded, the worse ones too). Base = the file's defaults, not a variant.
| | params | settled total (pooled, volume = strict) | pairs / sets | naked | note |
|---|---|---|---|---|---|
| base `--perp-lag 0` | defaults | **-29.51** | -6.48 / 81 sets (-8.00c) | -23.03 on 59 | |
| base `--perp-lag 1` | defaults | **-26.96** | -6.23 / 71 sets (-8.77c) | -20.73 on 59 | lower bound for a perp-reading file |
| base `--clock slow` | defaults | -31.75 | -6.65 / 78 (-8.53c) | -25.10 on 62 | volume only; also loses 12-27 (-2.07) |
| **V1** pull rule off | `--params '{"pull_on": 0}'` | -29.51 | -6.48 / 81 | -23.03 on 59 | the same as base at lag 0 |
| **V2** pull 12 bps | `--params '{"pull_bps": 12}'` | -24.66 | -5.83 / 76 (-7.67c) | -18.83 on 54 | better than V1 by $4.85 at lag 0 only; not run at lag 1 |
| **V3** band 0.30-0.70 | `--params '{"mid_lo": 0.30, "mid_hi": 0.70}'` | -18.55 | 0.00 / 45 sets (gas -1.00, diesel +1.00) | -18.55 on 45 | fewer fills (35), same loss per settled contract (-13.7c vs -13.4c) |
V3 and V2 are not winners: V3 lost less only because it traded less; V2's +$4.85 is two 12-29 events and was not confirmed at the lower-bound lag.
Verdict lines of the three variants, whole:

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXAAAGASD --prints volume --params '{"pull_on": 0}'`
```
verdict (unit: close day): LOSES on the recorded books: -6.3 over 2 close days (mean -3.15 each)  [25 maker fills made from volume steps (--prints volume), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXAAAGASD --prints strict --params '{"pull_on": 0}'`
```
verdict (unit: close day): LOSES on the recorded books: -6.3 over 2 close days (mean -3.15 each)  [25 maker fills made from volume steps (--prints strict), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXDIESELD --prints volume --params '{"pull_on": 0}'`
```
verdict (unit: close day): LOSES on the recorded books: -23.21 over 3 close days (mean -7.74 each)  [40 maker fills made from volume steps (--prints volume), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXDIESELD --prints strict --params '{"pull_on": 0}'`
```
verdict (unit: close day): LOSES on the recorded books: -23.21 over 3 close days (mean -7.74 each)  [40 maker fills made from volume steps (--prints strict), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXAAAGASD --prints volume --params '{"pull_bps": 12}'`
```
verdict (unit: close day): LOSES on the recorded books: -5.25 over 2 close days (mean -2.63 each)  [22 maker fills made from volume steps (--prints volume), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXAAAGASD --prints strict --params '{"pull_bps": 12}'`
```
verdict (unit: close day): LOSES on the recorded books: -5.25 over 2 close days (mean -2.63 each)  [22 maker fills made from volume steps (--prints strict), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXDIESELD --prints volume --params '{"pull_bps": 12}'`
```
verdict (unit: close day): LOSES on the recorded books: -19.41 over 3 close days (mean -6.47 each)  [37 maker fills made from volume steps (--prints volume), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXDIESELD --prints strict --params '{"pull_bps": 12}'`
```
verdict (unit: close day): LOSES on the recorded books: -19.41 over 3 close days (mean -6.47 each)  [37 maker fills made from volume steps (--prints strict), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXAAAGASD --prints volume --params '{"mid_lo": 0.30, "mid_hi": 0.70}'`
```
verdict (unit: close day): LOSES on the recorded books: -2.9 over 2 close days (mean -1.45 each)  [13 maker fills made from volume steps (--prints volume), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXAAAGASD --prints strict --params '{"mid_lo": 0.30, "mid_hi": 0.70}'`
```
verdict (unit: close day): LOSES on the recorded books: -2.9 over 2 close days (mean -1.45 each)  [13 maker fills made from volume steps (--prints strict), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXDIESELD --prints volume --params '{"mid_lo": 0.30, "mid_hi": 0.70}'`
```
verdict (unit: close day): LOSES on the recorded books: -15.65 over 3 close days (mean -5.22 each)  [22 maker fills made from volume steps (--prints volume), not from recorded prints]
```

`python3 scripts/backtest.py strategies/p4_fuel/p4_aaa_pair_maker.py --mode fine --series KXDIESELD --prints strict --params '{"mid_lo": 0.30, "mid_hi": 0.70}'`
```
verdict (unit: close day): LOSES on the recorded books: -15.65 over 3 close days (mean -5.22 each)  [22 maker fills made from volume steps (--prints strict), not from recorded prints]
```

## 4. What the pull rule changed (one of the three variants, V1 = the same file with the rule off)
- It fires (a side withheld) on **49 of 588 replayed gas ticks** (RBOB up 21, down 28) and **50 of 484 diesel ticks** (up 33, down 17) at 25 bps, a measurable perp move existing on 457 and 353 ticks (`--perp-lag 0`); at lag 1 it fires on 50 and 52.
- Run against run on settled events: rule on minus rule off = **$0.00 at lag 0** (the only difference is one fill in the open 12-30 event), **+$2.55 at lag 1** (-26.96 vs -29.51; 71 vs 81 sets). 12 bps (V2, lag 0): +$4.85.
- Offline replay of the bot's own `pulled_sides` on the replayed perp quotes against the rule-off fills: at lag 1, 4 gas buys (20 contracts) and 6 diesel buys (30 contracts) fall in a pulled window, the settled ones earned **-$3.15 on 10 and -$7.40 on 20 contracts**, i.e. the rule would have skipped lots that lost -$10.55; the run-vs-run gain is only +$2.55 because
  the skipped quote is re-posted and fills later, and breaks sets. At lag 0 the two gas buys it would have skipped belong to the open event.
- Reading: the sign is the one the mechanism predicts (a perp move is information a resting quote is run over by), the size is $2.55 to $4.85 on a $29.51 loss from 2 to 3 events, and the two clocks disagree on how much (lag 0 an upper bound: it saw the perp after the quote). **Not evidence.** It does not touch the main loss (hours-apart legs and a one-sided naked diesel book), which no 10-minute perp rule addresses.

## 5. Window covered (recorded days only)
- Near-close coverage: 2026-12-27 00:29Z to 2026-12-30 02:44Z (4 recorded days: 12-27, 12-28, 12-29, 12-30), 588 replayed gas ticks (145 full 30-minute frames, 443 near-close frames) and 484 diesel ticks. Gas replay: 68 markets on 4 events (closes 12-27, 12-28, 12-29, 12-30). Settled and scored: gas 12-28, 12-29 (12-27 had no fill: coverage starts 4.5 h before its close); diesel 12-27, 12-28, 12-29. **12-30 events are open** (close 04:59Z, settle about 15Z): re-run the script after about 15:30Z 12-30 to add a fourth close day, and daily after.
- Frames before **12-29 19:00Z** carry no `pv` book for a market outside its last 3 h: far-from-close fills of the 12-27 and 12-28 closes (and of 12-29 before 19Z) are seen every 30 minutes and only on a trade-through. This misses fills that a real queue would have had and over-weights the adverse ones. From 19:00Z the replay fills far rungs against a two-minute-old book.
- Weekly ladders: KXAAAGASW and KXDIESELW have frames only for the 12-28 close in the near-close coverage (about 2,300 and 1,900 rows) plus the next week's listing; one close, so no weekly replay was run (the file declares the daily series only, as the brief says).

## 6. What this cannot show
- **n.** 3 settled close days pooled (gas 2, diesel 3), 5 subject groups; gas and diesel of one day share one wholesale move, and the diesel naked loss is two events. The gate is 20 close days (the P4 flow note puts it at 2027-01-18 at one close a day). No t is meaningful; the verdict lines' t of -1.0 to -1.75 on 2 to 3 days is arithmetic, not a test.
- **Queue position is modelled, not measured.** Orders join the best bid behind the displayed size (execution.maker_print_fraction 0.5 of a print, none until the queue ahead is consumed). Whether the real fund would sit at the front is unknown; an untracked note by another P4 quant, `p4-aaa-passive-flow-2026-12-30.md` (which I did not verify), counts 12 of 98 eligible intervals filled when the displayed queue is respected (91 if it is ignored), 8,378 of 23,689 contracts, over 7.7 h of pv rows: that is the better pointer to what a joined quote gets.
- **Trade-through-only fills before 12-29 19Z** (57 of 64 fills): adverse by construction; the sign there is partly the rule's. The two-minute-book regime has 7 fills.
- One print per market per tick; no path inside two minutes; your own quote would have changed the flow; no cancel latency. `--prints volume` counts 115% to 162% of the contracts that could hit a joining order and `strict` 63% to 89% (roles/_COMMON.md): neither mode differs here.
- The sets are formed by FIFO within a rung over hours and are not a simultaneous pair; a design that completes a pair only when it locks a positive spread was **not** tested (the brief allowed no other rule); the live P8-05 result (34 sets at +2.2c, LESSONS Batch 12) used a bid one tick inside on 4-tick-or-wider rungs, a different quote.
- The result says nothing about the weekly ladders, KXAAAGASM (which charges a maker fee), or any day after 12-30 02:44Z.

## 7. Things that look wrong or cannot be verified
- The first draft bug above (order key prefix) shows the gate (SHIP) does not test this: the same file passed the smoke worlds with it. A re-read of the fills is what found it.
- 10 gas and 13 diesel buys were rejected by the broker's no-averaging-down rule (a held leg 10c+ against, fair not refreshed): the bot is blocked from re-quoting exactly when a leg has moved against it. Counted in `.out.txt` line `(0)`; I did not change the bot for it.
- `--prints volume` and `strict` give identical fills in every run except `--perp-lag 1`, where diesel has 38 (strict) against 39 (volume) fills; the settled results are identical there too. I take that as "all fills are trade-throughs", not as proof.
- The "pairs" matching convention (FIFO within a rung, lock = 1 - YES - NO) and the sign of the lock are mine; the totals reconcile with the backtest's per-event nets to the cent (printed on every run).
- The tools wrote `research/gate/p4_aaa_pair_maker.json` (the gate) and `research/backtests/p4_aaa_pair_maker.json` (the backtest), paths outside the folders I was told to write in; they are tool outputs, untracked, left in place.
- Untracked files `research/notes/p4-aaa-passive-flow-2026-12-30*` in the working tree are not mine.
- No parameter variant beyond the three was run; the other runs are the same defaults at `--perp-lag 1` and `--clock slow` and the CLI cross-checks of the same commands, and one `--json` run of each base for the marked P&L and booked edge.

## Wrong-if status of the bot's own THESIS (not a verdict: the thesis asks for at least 20 closed event days)
Pairs lock under +0.3c a set: **-8.00c now**. Naked loses more than the pairs earn: **-$23.03 vs -$6.48 now**. Pull rule not reducing the naked loss: **+$2.55 at lag 1 (it reduces it), $0.00 at lag 0**. Fewer than 25% of rung-quotes complete a pair: **13 of 25 quoted rungs (52%) had both sides filled** (does not fire). Two of four conditions already point the wrong way after 3 days.
