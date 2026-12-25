# P6 ladder event scorer: a reusable test for the first metal ladders with enough independent closes (quant note, 2026-12-25)

Measurement tooling only; no bot built or seated; nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, `strategies/` touched; no Kalshi tool called.
Script `research/notes/code/p6_ladder_event_scorer.py` (read-only, numpy + scipy, deterministic); output on the gold and silver daily ladders `research/notes/code/p6_ladder_event_scorer.out.txt`.

## Why
Every P6 ladder result so far rests on 3-8 independent closes (the daily gold and silver ladders: 4 closes each; week, month and year-end ladders: 1 event each). The only corner of the desk's universe with enough independent closes on a ledger timescale is the hourly platinum and palladium ladders (about 20 closes a day a metal). Their series are in `series_by_pod/P6`, but **no frame of KXPLATINUMH, KXPALLADIUMH, KXPLATINUM15M or KXPALLADIUM15M is in the 253 snapshots yet** (the hourly metals ladders are probably not listed over the holiday; only KXPLATINUMLOWM and KXPALLADIUMHIGHM appear, 44 and 7 frames). So the test could not be run today; it is now one command.

## What it does (rules fixed before looking at outcomes; one margin 0.05, nothing tuned)
Per event (one close = one bet, nested rungs are not independent): calibration bias (outcome - mid), longshot YES/NO and favourite YES taker P&L net of the Kalshi fee, and a leave-one-out ladder-shape fair (fit L and sd to the other rungs, enter on the held-out rung when fair - ask - fee >= 5c). It prints the mean over events, t, and the number of events needed for 80% power to see +2c. Verdict `candidate` needs >= 30 events and t >= 3.34 (the fund's Bonferroni bar); anything less is `unproven`.

## Validation (it reproduces an independent replica)
A blind subagent (told only the data layout and fee rule, not this script or any P6 note) computed the same per-event calibration and bucket P&L for KXGOLDD/KXSILVERD at the frames nearest 1 h and 2 h before close. Every per-event cell I compared matches to the cent: KXGOLDD -2 h bias +16.30 / -2.42 / +31.70 / +8.30 (mean +13.47), longshot YES -4.27 / -7.45 / -3.21 / -3.56, longshot NO +2.80 / +5.14 / +1.86 / +2.02; KXSILVERD 26DEC23 -2 h longshot YES +45.73 and NO -47.20. (The replica excludes 26DEC21 at -1 h because its nearest frame is 906 s away; so does the script's default 900 s tolerance.)

## What the gold and silver daily ladders say (8 events at -2 h, 6 at -1 h): nothing provable
- Longshot NO is positive on 7 of 8 events at -2 h (+1.9 to +5.6c) and longshot YES negative on the same 7; one silver event (26DEC23, a 6c-ask rung that settled YES) reverses it (+45.7 / -47.2). The pooled means are 1.49c and -3.18c with sd 18c: t 0.24 and -0.50. Power: 600+ events for +2c. At -1 h (6 events, the 26DEC23 silver rung had no two-sided 6c ask in that frame) longshot YES is -4.36c (sd 1.7, t -6.2) and longshot NO +2.17c (t +3.3): consistent in sign on every event but still `unproven` (6 events, no event has lost for the NO side yet, the calibration table's warning), and the -2 h frame shows how one 6c rung that hits wipes it out.
- Calibration bias is +15c with t 3.5 on 8 events but is an artefact of the sample, not a mispricing: only two-sided rungs near the money enter, the daily ladder's quoted strikes sit below the settle on days gold rose, and the sign depends on the day's move (-2.4 to +31.7c). Do not read it as an edge.
- The leave-one-out path never fires: two-sided rungs per frame are 3-10, below the 5 it needs plus a margin. The hourly ladders must have 5+ two-sided rungs per frame to be testable at all; that is the first thing to read on the first frames.

## Next
1. When KXPLATINUMH/KXPALLADIUMH frames exist (recorder item 3 asks for 20/10/5-minute frames before each close): `python3 -I research/notes/code/p6_ladder_event_scorer.py --series KXPLATINUMH KXPALLADIUMH --offsets 40 20 10`. Seat nothing below 30 scored events.
2. The expected answer, as the recorder request already says, is probably no taker edge; the value is turning "untested" into "tested".
