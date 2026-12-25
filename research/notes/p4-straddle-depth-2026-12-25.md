# P4 straddle depth under the P4-06 thesis-flip exit (desk trader request 2), 2026-12-25, data tick 269 (16:43Z frame)

Paper only, read-only on `data/`, measurement only, **no parameter proposed, no edge claimed**. Script `research/notes/p4-straddle-depth-2026-12-25.py`
(`python3 -I ...py > ...out.txt`, ~4 s, two runs have equal md5; `--line` prints only the desk-book line). Every number below is in `p4-straddle-depth-2026-12-25.out.txt`.
It reuses `p4-daily-anchor-dod` (crossing) and imports `p4-holiday-gap-2026-12-25/h.py` unchanged for the replay (judge() copied from the nogap harness, variant A,
live margin schedule, venue-stamped results revealed from tick 246).

## Definitions
Crossing = the dod note's linear 0.5 YES-mid crossing (both rungs two-sided). Straddle = that pair plus the next rung each side. Sizes = `ybs`/`yas` (lots; a missing side = 0).
thick rung = bid and ask both present and both >= 100 lots (`thk n/4`). pair_min = min bid/ask size over the two pair rungs. THIN = pair_min < 100 on D or on W; NOX = no two-sided
straddle. D = nearest-closing open KXAAAGASD in the frame, W = nearest-closing open KXAAAGASW (W-28; the bot's only held event is W-28).

## Reproduced (dod note)
D-26 13:08Z 3.3479, D-26 14:09Z 3.3486, W-28 13:08Z 3.3399: all three match to 4 dp. Replay: 6 of 6 live fills EXACT, cash 1295.32 = live; anchors identical on every frame.

## (1) every frame: out.txt section 1 (269 frames, D and W side by side)
## (2) THIN per daily event (section 2). Counts, not frequencies: ~31 serially dependent frames per event
| event | first frame | rungs | first frame pair_min / THIN | whole day THIN_D | whole day THIN (D or W) | no pair on D |
|---|---|---|---|---|---|---|
| D-20 | 12-19 23:36Z (listed 13:00Z, before the ledger) | 13-14 | NOX | 1/1 | 1/2 | 10 of 11 |
| D-21 | 12-20 13:19Z | 10-12 | 3 / THIN | 7/17 | 8/17 | 14 of 31 |
| D-22 | 12-21 13:05Z | 3-15 | 13 / THIN | 28/32 | 29/32 | 0 |
| D-23 | 12-22 13:08Z | 4-17 | 1 / THIN | 28/31 | 29/31 | 0 |
| D-24 | 12-23 13:11Z | 7-14 | 5 / THIN | 21/31 | 23/31 | 0 |
| D-25 | 12-24 13:11Z | 10-12 | 1 / THIN | 21/31 | 25/31 | 0 |
| D-26 | 12-25 13:08Z | 5-11 | 1 / THIN | 8/8 (so far) | 8/8 | 0 |
First frame THIN in 6 of 6 events where it can be read (D-20 not readable). Overall: THIN_D 114 of 151 frames with a D pair, THIN_W 73 of 200, THIN either 149 of 218. THIN on D is the
normal state of the straddle, not the exception (median pair_min 1 to 34 lots per event, excluding D-21), so it does not by itself separate a bad anchor from a typical one.
D-26 3.350 rung at 15:42Z: bid 1.99 / ask 2.0 lots, the "2 lots either side" the trader saw (1b dumps 13:08Z and 14:09Z; at 14:09Z the 3.345 ask is 2 and 3.340 is 1/1).

## (3) exit trigger on each roll (variant A as coded; n = 4 rolls inside the bot's life, born 12-21 23:50Z)
| roll frame | anchor (jump vs last prior anchor) | book | shift / need | trigger fired | THIN_D / THIN_W | bot pair |
|---|---|---|---|---|---|---|
| 12-22 13:08Z D-23 | 3.3649 (+1.25c) | NO 3.34, NO 3.36 | -0.19 / 2.61c | no | THIN / THIN | 3.360/3.365 min 1 |
| 12-23 13:11Z D-24 | 3.3630 (+0.46c) | NO 3.34, NO 3.36 | +2.71 / 2.12c | **yes: sold 295 + 149 NO** | THIN (min 5) / ok | 3.360/3.365 min 5 |
| 12-24 13:11Z D-25 | 3.3480 (-0.49c) | YES 3.34, YES 3.36 | +0.59 / 0.84c | no | THIN / THIN | 3.345/3.350 min 1 |
| 12-25 13:08Z D-26 | 3.3480 (-0.01c) | YES 3.34, YES 3.36 | +0.31 / 0.65c | no | THIN / ok | 3.345/3.350 min 1 |
- The only exit in the ledger (and in the replay) fired on a roll frame whose D anchor pair was THIN (min 5 lots), 1 of 1. That is n = 1 and says nothing about cause: I did not test what the exit would have done on another anchor (the exit-anchor and nogap notes did).
- The held YES legs (since 12-23 13:41Z): the YES-leg trigger (shift <= -need) was true on 0 of 101 anchored frames (31+31+31+8) across the four anchor lives; smallest distance +0.70c at 16:43Z (D-26 life), +1.02c (D-25), +1.33c (D-24), +2.17c (D-23). The NO-leg trigger was true on 9 frames (8 THIN) of the D-24 life, 2 (1 THIN) of D-25.
- Two earlier anchor rolls (12-20 13:19Z, 12-21 13:05Z) are before the bot was born and before W-28 was listed (12-21 15:37Z): no exit test exists on them (what-if shows "none"); both D anchors were THIN. So trigger n = 4, not 5-6.

## Could not reproduce / limits
- Every frame holds only the markets the engine kept (vol24 > 0 or watched): "rungs listed" is rungs present in the frame.
- Sizes are the best bid/ask level, in lots, as recorded at the 30-min frame; they can change between frames.
- D-20's real first frame (13:00Z 12-19) is not in the ledger. n = 4 rolls, 1 exit, one week, one regime: no frequency is claimed.
- The what-if for the two pre-birth rolls found no weekly to test, so nothing there to report beyond THIN.
- Self-updating: rerun the script after any sync; events, rolls and the W event are derived from the frames. The replay assumes the bot file and `h.py` as they stand (LEARN_TICK 246 correction copied from the nogap harness).

## One-line summary for the desk book (`summary_line()`; `--line`)
`12-25 16:43Z THIN=Y (D Y, W N) | D-26 r11 x3.3517 str 3.350/3.355 thick 2/4 min bid 0/ask 81 spr 12c THIN | W-28 r14 x3.3453 str 3.340/3.350 thick 2/4 min bid 1043/ask 1045 spr 3c`
Read THIN=Y as: the straddle pair of the D anchor ladder and/or the W ladder shows < 100 lots on a bid or ask side right now.
