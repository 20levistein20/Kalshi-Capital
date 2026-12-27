# P3-03 shoulder internals: which rungs the live rule takes, and what the cell is worth in dollars (Quant P3, 2026-12-27)

Nothing here is a seat, a retirement or a tuning. Every number below is copied from
`p3-shoulder-internals-2026-12-27.score.out.txt` (or `.select.out.txt` / `.coverage.out.txt` where named).
Pre-registration: `p3-shoulder-internals-2026-12-27.prereg.txt` (written before any outcome was read; its sha256 is printed
at the top of the score output).

## Verdict (one line)
**Unreadable at this n.** The edge_min filter takes 52 rungs on 44 close days (+12.44c a bet, 2 YES hits) and rejects 43
rungs on 36 close days (+9.77c a bet, 0 YES hits); difference +2.67c, Welch t 0.83, below the pre-registered bar (both
classes >= 20 days: met; |t| >= 2: not met; same sign in both halves: met).

## Files and commands (from the repo root; each script is read-only; re-run of select + score is byte-identical)
```
python3 -I research/notes/p3-shoulder-internals-2026-12-27.select.py   > ...select.out.txt     # stage 1: quotes only, writes ...taken.frozen.json (sha256 51c4556507787a626a0f1577e94ea696a73a7707ee5e269bbd0706f525d9001a)
python3 -I research/notes/p3-shoulder-internals-2026-12-27.score.py    > ...score.out.txt      # stage 2: reads the frozen file, then the outcomes
python3 -I research/notes/p3-shoulder-internals-2026-12-27.score.py --selftest                 # SYNTHETIC outcomes, code test only, never reported
python3 -I research/notes/p3-shoulder-internals-2026-12-27.coverage.py > ...coverage.out.txt   # which close days are missing
```
Also saved: `...status-p3-line.out.txt` (the `scripts/status.py` line for P3, the source of the live room 4,610.07).

## Sample and the history caveat
KXNATGASD, one event a close day (so event = close day). **H** = Kalshi's hourly candles from before the engine existed:
`yb/ya` are the CLOSING bid and ask of the hour (one quote an hour, nothing in between), the size is unknown, so the displayed
depth is ASSUMED = 20 per side (the taker gets half), as `backtest.py --mode history` does. In H the bot's window 0.6-1.25 h
holds exactly one frame per event (h = 1.000). **R** = the engine's recorded frames, real displayed size (500 at every rung taken).
63 H events (2026-08-24 to 2026-12-17) + 4 settled R events (12-21 to 12-24) = **67 close days**; the 12-28 event has no result
and no frame in the window yet. H and R never overlap (0 events in both).

## What the filter does (A, LOOK 1)
Replay of l.60-107 of the bot with the seated parameters; per event the LAST eligible frame in the window (the instruction). The
rule takes **52 rungs on 44 of the 67 close days** (H 48 rungs on 41 of 63 days; R 4 rungs on 3 of 4). Events by rungs taken: 1 rung
on 37, 2 on 6, 3 on 1 (mean 1.18 rungs an event, not 3). Mean YES mid of the rungs taken 19.3c; the bot's assumed P(YES) = 0.55 x mid
is 10.6c on average (5.51 expected hits); observed YES hits **2 of 52** (the mid alone would say 10.03). No taken rung is a non-"greater" strike.

| set | rungs | days with a take | YES hits | net / bet | t (days) | losing days | worst | halves |
|---|---|---|---|---|---|---|---|---|
| H (depth assumed) | 48 | 41 | 2 | +11.99c | 3.50 | 2 | -86.8c | +11.56c / +12.41c |
| R (recorded) | 4 | 3 | 0 | +18.56c | (3 days: t 22.16 means nothing) | 0 | +17.0c | +19.83c / +17.93c |
| H+R pooled, labelled | 52 | 44 | 2 | +12.44c | 3.89 | 2 | -86.8c | +11.74c / +13.14c |

Losing events (both in H; each is one rung): **2026-09-14** T3.005, mid 15.0c, NO ask 0.86, YES hit, -86.85c a contract;
**2026-11-12** T3.680, mid 24.0c, NO ask 0.78, YES hit, -79.21c. At the bot's own size (cap $150, no depth limit) the two cost
-$149.37 (172 lots) and -$149.70 (189 lots); at displayed 20 (10 lots) -$8.69 and -$7.93; at displayed 100 (50 lots) -$43.43 and -$39.61;
at displayed 5 (2 lots) -$1.74 and -$1.59. There is no losing recorded event (R: 3 events, 4 rungs, 0 hits).

Variant (labelled, R only, never pooled): at the FIRST eligible frame (the live bot's first tick, h 1.14-1.15) the rungs are the same on
12-23 and different on 12-22 (T3.195 + T3.200 instead of T3.185) and 12-24 (T3.115 + T3.120 instead of T3.110); 6 rungs, 0 hits, +16.34c a bet on 3 days.
The last-eligible frame for R events is h 0.628-0.633 on two of three days, i.e. later than where the bot buys.

## The taken rungs against the cell's rejected rungs (B, LOOK 2)
Cell = YES mid 10-25c, spread <= 5c, at the same frame: 96 rungs on 52 close days (2 YES hits, +11.19c a bet, t 5.43, halves +9.49c / +12.89c).
Classes: TAKEN 52 rungs; REJ_EDGE (edge < 0.04) 43; REJ_MAXR (edge ok, 4th or lower) 1 rung (+12.20c); REJ_PX 0. A "day" counts for a class in a
bucket if one rung of it sits there, so the day counts of different buckets overlap.

| mid bucket | class | rungs | independent days | YES hits (expected at the mid) | hit rate (Wilson95 upper) | net / rung | net / bet (t) | halves |
|---|---|---|---|---|---|---|---|---|
| 10-13c | TAKEN | 1 | 1 | 0 (0.12) | 0.000 (0.793) | +11.26c | +11.26c | n/a |
| 10-13c | REJ_EDGE | 26 | 23 | 0 (2.85) | 0.000 (0.129) | +8.86c | +8.79c (t 49.37) | +9.07c / +8.54c |
| 13-16c | TAKEN | 7 | 7 | 1 (0.99) | 0.143 (0.513) | -1.81c | -1.81c (t -0.13) | -20.50c / +12.20c |
| 13-16c | REJ_EDGE | 17 | 17 | 0 (2.36) | 0.000 (0.184) | +11.15c | +11.15c (t 62.22) | +11.02c / +11.26c |
| 16-20c | TAKEN | 15 | 15 | 0 (2.60) | 0.000 (0.204) | +14.67c | +14.67c (t 45.94) | +15.32c / +14.10c |
| 16-20c | REJ_EDGE | 0 | 0 | | | | | |
| 20-25c | TAKEN | 29 | 29 | 1 (6.32) | 0.034 (0.172) | +15.79c | +15.79c (t 4.64) | +19.36c / +12.47c |
| 20-25c | REJ_EDGE | 0 | 0 | | | | | |
| all | TAKEN | 52 | 44 | 2 (10.03) | 0.038 (0.130) | +13.01c | +12.44c (t 3.89) | +11.74c / +13.14c |
| all | REJ_EDGE | 43 | 36 | 0 (5.21) | 0.000 (0.082) | +9.76c | +9.77c (t 48.62) | +9.58c / +9.97c |

Reading it:
- The filter is a cut on mid and spread (`edge = 0.45 x mid - spread/2 - fee`, l.74-76, edge_min l.83), so the classes barely overlap: above 16c every
  rung is taken, below 13c all but one is rejected. The only bucket where both classes exist in size is 13-16c (7 taken, 17 rejected): TAKEN -1.81c (its
  one hit is the 09-14 loss) against REJ_EDGE +11.15c, difference -12.96c, Welch t -0.91 (7 vs 17 days).
- Overall difference TAKEN minus REJ_EDGE +2.67c, Welch t 0.83; by halves of the 52 union days +1.48c / +3.57c.
- The t of 48-62 on the REJ_EDGE rows is a zero-variance artefact (no hit, so every bet earns about the same): not evidence of a precise edge. Its
  day-level sd is 1.21c against 21.23c for TAKEN. Neither class has a hit rate told apart from the other.
- Both of the cell's YES hits sit in rungs the filter takes. That is 2 of 52 against 0 of 43 and is what "unreadable" looks like with 2 events.

## Dollars under the live caps (C, LOOK 3)
Bot sizing, event cap $150 split over the rungs taken, `qty = min(floor(budget / (NO ask + fee)), floor(0.5 x depth))`, per-order fee rounded up, held to
settlement. Over the 67 close days (44 with fills):

| displayed depth per side | qty cap a rung | cost / event (cap used) | $ / event with fills: mean, worst | total H+R | per close day | % of $100,000 | % of $2,500 (of $5,000) |
|---|---|---|---|---|---|---|---|
| 5 | 2 | $1.97 (1.3%) | +0.30, -1.74 | +$13.25 | +$0.198 | +0.0132% | +0.53% (+0.26%) |
| 20 (history assumption) | 10 | $9.83 (6.6%) | +1.53, -8.69 | +$67.42 | +$1.006 | +0.0674% | +2.70% (+1.35%) |
| 100 | 50 | $49.13 (32.8%) | +7.69, -43.43 | +$338.25 | +$5.049 | +0.3382% | +13.53% (+6.77%) |
| real recorded size (500), R only, 3 events | 250 | $149.38 (99.6%) | +34.29, +31.04 (no loss) | +$102.86 | +$25.715 (4 days) | +0.1029% | +4.11% (+2.06%) |
| no depth limit, cap $150 | none | $149.39 | +22.59, -149.70 | +$993.84 | n/a | +0.994% | +39.8% |

(H alone: depth 5 +$11.82, depth 20 +$60.17, depth 100 +$301.92; R alone at those depths +$1.43, +$7.25, +$36.33. The $2,500 allocation is the instruction's; the 12-26
audit says $5,000, shown in brackets.)
Capacity: at the history default of 20 displayed the cell is **rounding error** (+$67.42 in 67 close days, 0.0674% of the desk). On recorded books
the displayed size is 500 at every rung taken (50 to 250 lots a rung), the $150 cap binds (99.6% used) and the cell is **cap-limited, not
size-limited**; the 3 recorded events say +$102.86, which is 3 events (R is not a rate). With no size limit and the $150 cap the 67 days earn +$993.84,
or $296.67 per 20 close days = 0.2967% of the desk (the "cap $150, no depth limit" row of the D table).

## The cap needed for 1% of the desk in 20 close days, and the locked limits (D, LOOK 4)
- Target $1,000 (1% of $100,000) = $50.00 a close day over 20 close days. TAKEN, no depth limit, cap $150: net +$993.84 on cost $6,573.16 over 44 events, so
  r = +0.15120 of cost; f = 44 / 67 = 0.6567. **C\* = $504 an event; at half the measured net $1,007.** The whole cell (every 10-25c rung, one contract each):
  r = +0.13372, f = 52 / 67 = 0.7761, C\* = $482 ($964 at half).
- Locked limits (fund/risk.py, read only): $500 a market (0.5%), subject min($1,500, 0.30 x room): $1,500 green (room $5,000), **$1,383.02 at the live room
  $4,610.07** (saved status line). Nested NO legs on one close are one subject (U:NG@close), worst loss = the whole cost, so an event must fit $1,383.02
  and each rung $500; the largest event cost the limits allow is $1,383.02 (cash $2,500 does not bind). C\* = $504 **fits** the locked limits.
- Three things bind before the locked limits do:
  1. **One rung is one market.** 37 of 44 taken events have 1 rung, and the bot's `budget = min(budget, lim.market_loss)` (l.100-101) caps a one-rung event at $500;
     at cap $550 (C\* rounded up to a multiple of 50) the worst scored event is -$499.76. Above $500 only the 7 events with 2-3 rungs can use the cap (no depth limit:
     cap $550 +$3,393.77 over 67 days = +1.0131% per 20 close days; cap $1,383 +$4,082.65 = +1.2187%; cap $150 +0.2967%).
  2. **Displayed size.** The cost the displayed size allows per event (sum over rungs of floor(0.5 x depth) x cost) is mean $9.83 at depth 20, $49.13 at 100, and
     $272.78 on the 3 recorded events (min $200.43, max $415.10). C\* $504 is above all three: at cap $550 on recorded depth the 3 events cost $272.76 and earn
     +$181.71 over 4 days (+0.9085% per 20 days, 3 events: an anecdote, not a rate).
  3. **The bot ladder.** BOT_HALVE 10% x $2,500 = $250, BOT_RETIRE 15% = $375. One full loss at cap $150 is $149.91 = 6.0% of $2,500 (0.150% of the desk); at cap $550
     $549.49 = 22.0% (above both lines); at $1,383 $1,381.95 = 55.3%. At the cap of $550 (C\* rounded up) one full loss is past the retire line at an allocation of $2,500; the measured loss rate is
     2 of 44 events.
- So the answer to "would the limits and the displayed size even allow it": the locked sizing limits allow C\* ($504 <= $1,383.02); the displayed size on the only recorded
  books (3 events) allows about half of it ($272.78 a mean event); the bot ladder at a $2,500 allocation does not.

## n needed (all from the output; arithmetic, no further outcome look)
Close days per arm to tell two classes D cents apart (two-sided 5%, 80% power, pooled day-level sd 15.04c): D = 10c: 36; 5c: 143; 2c: 888; 1c: 3,551; the measured +2.67c: 500.
These are lower bounds: REJ_EDGE has shown no loss, so its sd (1.21c) is a floor, and the first loss in that class raises n. To tell the taken rungs' hit rate (3.85%)
from their break-even YES rate (16.86%): 36 independent bets (one-sided 5%, 80% power); rule of three: 18 rungs with 0 hits bring the 95% upper bound below break-even.

What a mutant could change (`BANDS` of the bot; selection counts are from the frozen cell, no outcome used):
| knob (band) | what it moves in this sample | n that would tell |
|---|---|---|
| edge_min 0.03-0.10 | rungs taken / days with a take: 0.03: 79/50, 0.04: 52/44, 0.05: 38/35, 0.06: 27/26, 0.08: 8/8, 0.10: 0/0 (of 67 days) | the D-table sizes above: 143 days/arm for 5c, 888 for 2c; every step up cuts the days with a take |
| mid_lo / shrink 0.40-0.80 | shrink and mid_lo only shift the same edge cut (edge = (1 - shrink x mid) - NO ask - fee) | same as edge_min |
| max_rungs (3) | one rung of 96 is REJ_MAXR (+12.20c); 7 events take 2-3 rungs | unreadable: 1 rung |
| window h_lo 0.4-0.8 / h_hi 1.0-1.6 | H holds one quote an hour, so any window containing h = 1.0 gives the same H sample; only R (3 events) can differ, and it already does on 2 of 3 days (first tick vs last) | recorded books only: every day adds one event |
| max_spread 0.02-0.08 | not measured in this study (the frozen cell is spread <= 5c) | not measured |
| event_cap_usd 0-300, fill_frac | dollars only; at displayed 20 or 100 the cap never binds (6.6% / 32.8% used) | no n: size, not signal |

## Defects and cautions found (cited)
1. `strategies/p3_natgas/p3_natgas_shoulder_sell_m1.py` l.71 states the band as mid 0.10-0.25 but l.74-76 + l.83 cut it by `edge_min` (as the 12-26 audit item 5 says): 52 of the 96 cell rungs
   are taken; 26 of the 27 rungs at 10-13c are rejected. The bot trades the upper-mid part of its cell.
2. l.100-101: the $500 market limit caps every one-rung event whatever `event_cap_usd` is (37 of 44 events); the cap only matters for the 7 events with 2-3 rungs.
3. l.55 (`pos.q * pos.avg`, fees excluded from held cost) is the audit's item 8; not tested here (the replay does not model the second tick).
4. Data: `2026-12-08` (Tue) has a KXNATGASD event in `panel.history_markets` but no candle frame, so it is not in the 63 H events; the four other Mon-Thu gaps are the US
   holidays 09-07, 10-12, 11-11, 11-26 and Friday 12-18 lists nothing (`.coverage.out.txt`). One close day of 68 is therefore missing from the denominator of f.
5. The R events' last eligible frame (h 0.63) is not where the live bot buys (h 1.14-1.15) on two of three days; the pre-registered primary follows the instruction (last eligible frame), the first-tick variant is above.

## Looks (4 pre-registered) and disclosures
Looks: A, B, C, D (one pass each). Not looks: the byte-identical re-run, the `--selftest` (synthetic outcomes, never quoted), the selection counts by edge_min (no outcome), the
n-needed arithmetic. Disclosed: after the first reading of real results I added printouts to `score.py` (events by rungs taken, the losing events at cap $150 with no depth limit, the bot-ladder lines);
no scoring formula changed and `diff` shows every earlier output line unchanged. A cosmetic fix (the "n/a" + "c" label, no H rows in the real-depth block) was made before the first real run.
The status line used for the room was re-run at the time of the script; room 4,610.07, the same value `status.py` printed at 10:51Z.
No git command was run; nothing under data/, engine/, fund/, config/, scripts/, tests/ or another desk's files was edited.
