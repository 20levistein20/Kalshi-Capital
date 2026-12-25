# P4 weekly-ladder crossing moves with the perps closed (quant P4, 2026-12-25) — paper, measurement only, no edge claimed

Script `research/notes/p4-crossing-move-2026-12-25.py` (`python3 -I`, read-only, self-updating), output `research/notes/p4-crossing-move-2026-12-25.out.txt` (reproducible, md5 stable on rerun).
Every number below is printed in that output ([C]). Frames 12-19 23:36Z -> 12-25 16:43Z (269).

## Verdict: UNDERPOWERED (n = 0 independent closed episodes under the frozen rule; 1 if print-straddling windows are allowed, and its outcome is still pending)
Not "supported", and not "not supported": there is no closed-perp sample to test.

## What was reproduced / not reproduced
- W-28 13:08Z 3.3399 and 14:09Z 3.3422 on 12-25: **match** to 4 dp (same `cross_lin`). [C]
- The desk's **3.3373 -> 3.3444 is not in the ledger.** 3.3373 occurs at 04:00Z and 10:36Z; no frame is at 3.3444. The path is 3.3373 (10:36Z) -> 3.3397 (13:39Z) -> 3.3422 (14:09Z) -> 3.3428 (15:42Z) -> 3.3454 (16:13Z) -> 3.3453 (16:43Z). The nearest equivalent is +0.55c in 5.1 h or +0.81c in 5.6 h, **not 2-3 h**. [C]
- **That rise straddles the 12-25 daily print**, ledger ts 15:45Z (3.3492; 12-24 was 3.3541). So even in the best reading it is not a "no print" move.

## How "perps closed" is decided
`frame['perps'][KXRBOBFUTURE|KXDIESELFUTURE]['open']` (both 0 = CLOSED). Closed spans in the ledger: 12-19 23:36Z -> 12-20 22:59Z (weekend, W-21 live) and 12-24 18:48Z -> now (holiday, W-28 live), 90 frames. `open = 1` is not enough for the placebo: on 12-24 08:05-09:36Z both perps are open but frozen wide templates (engine `bar_flags` note), so I mirror the engine's frozen/wide test at frame level and class those 4 frames AMBIG (dropped). Cross-check against the engine's own bar flags: 268 of 269 frames agree (12-23 21:52Z is LIVE here, AMBIG there; one frame, immaterial). [C]
A window counts as CLOSED / OPEN only if **every** frame from t0 to t1 has that class.

## Results (frozen rule: |move| >= 0.50c within 3h06m, no AAA print ledger-ts inside the window, t0 >= 6 h after the event's first frame)
| | CLOSED | OPEN (placebo) |
|---|---|---|
| windows kept (W-21 + W-28) | 6 + 232 | 0 + 681 (66 mixed/AMBIG dropped; 74 print-straddling dropped) |
| largest window move | **+0.48c** (12-25 14:09Z) | +1.10c |
| trigger episodes (mode A, any lag) | **0** | 8 on 2 UTC days (12-22, 12-23) |
| independent days scored on +3h | 0 | 2: reverted -0.08c, continued +0.92c |
| sign test two-sided / permutation | n/a | p = 1.0 / 1.0 (n = 2) |
- Print-exclusion OFF (not the frozen rule): one extra CLOSED episode, **12-25 16:13Z, W-28, 3.3397 -> 3.3454, +0.57c**. +3h read pending (needs a frame near 19:13Z), next daily print (12-26) pending, so no outcome. At that frame the 3.35 rung was 0.18/0.25 (7c wide). [C]
- Placebo episodes counted as episodes (NOT independent): 4 continued, 4 reverted (mode B: 3/3); overlapping trigger frames 17 continued / 13 reverted. Against the next daily print: it moved the same way as the crossing in 0 of the 2 independent days. One of those placebo triggers is a single-frame spike (12-22 09:32Z 3.3744 between 3.3665 and 3.3693) and the 12-23 ones straddle a rung-set change (16 -> 22 rungs at 16:00Z). [C]
- Threshold sensitivity (exploratory, not the frozen threshold): 0.2c gives 5 closed episodes on 3 days (2 scored, 1 continued / 1 reverted); 0.3c 5 / 2 days (1 scored, continued); 0.4c 1 episode. Nothing here can carry a test. [C]
- W-21 (the 12-19/20 weekend): the Saturday ladder was pinned one-sided, only 9 of 58 frames had a two-sided straddle, 0 triggers.

## n and independence (plainly)
n = 0 closed episodes (frozen rule), 1 with print-straddling allowed, over one week and one holiday gap. Episodes: consecutive triggers (same sign, within 3h) are one; independent unit = one per UTC day. Only one weekly event is listed at a time in this ledger (W-21 closed 12-21 04:59Z, W-28 first listed 12-21 15:37Z), so there is no cross-event overlap yet; the rule still takes one bet per day if two overlap. A sign test cannot reach p < 0.05 below 5 independent days; one weekend gives ~2.

## Fee wall (ceil(0.07*q*p*(1-p)) per order; ladder fee `['k',1.0,0]`, so the maker fee is 0) [C]
Taker fee per contract: p=0.5 -> 2.00c (q=1), 1.80c (q=10), 1.75c (q=100+); p=0.2 or 0.8 -> 2.00 / 1.20 / 1.12c; p=0.1 or 0.9 -> 1.00 / 0.70 / 0.63c. Straddle-rung spread (ya-yb): CLOSED median 1c, p75 3c, max 11c; OPEN median 1c, p75 2c, max 12c. Ladder slope near the crossing: 0.46 of price per 1c of crossing (closed), 0.18 (open); strikes are 1c apart so a 0.5c crossing move is a 9-23c move in the straddle rung's price.
Using all overlapping 3h pairs per class (descriptive only): mean |3h crossing move| 0.22c (closed, 38 pairs) -> expected |rung price move| 9.5c; 0.33c (open, 119 pairs) -> 5.9c.
- **Taker**, entry only (hold to the mark or print): cost = half spread 0.5c + 1.75c fee = 2.25c, so he needs **62% direction accuracy** (closed) / 69% (open). Round trip (exit at the bid, two fees): 4.5c, **74% / 88%**. In crossing terms the wall is only ~0.05-0.08c of crossing; the binding constraint is being right about direction, not move size, and the spread at a trigger frame can be 7c (12-25 16:13Z: half spread 3.5c + fee 1.3c = 4.8c, 0.08c of crossing).
- **Maker** (fee 0, so only the spread): earns ~0.5c per fill and can tolerate ~47% conditional hit rate, but fills concentrate on the side the move is running through, so the conditional rate is the number to measure, and none exists for closed episodes.

## Frozen forward rule (the script prints it; scores it on any new day)
Universe KXAAAGASW events, one bet per UTC day. Trigger at t1: RBOB and diesel `open == 0` in every frame t0..t1, t1-t0 <= 3h06m, both ends two-sided straddle, t0 >= first event frame + 6h, no AAA print (daily or weekly ledger ts) in (t0, t1], |x(t1)-x(t0)| >= 0.50c (largest over t0). Same-sign triggers within 3h = one episode, decided at its first t1. Direction **FADE** (pre-declared from the request's "no information" framing, not fitted to 12-25 data; hit = sign(m)*(x(t1+3h)-x(t1)) < 0, frame within +-20 min). Secondary: next daily print moves with/against the crossing; tertiary: crossing closer to the event's own W print. Placebo: same trigger with class OPEN. **UNDERPOWERED until >= 15 independent closed days are scored**; then SUPPORTED iff one-sided exact binomial p <= 0.05 and mean fade move x slope beats half spread + fee; NOT SUPPORTED iff p > 0.20; else UNDERPOWERED. If the placebo shows the same direction at p <= 0.05 the effect is the ladder's, not closure's. Pace: ~2 closed days a weekend, so ~8 weekends (weekend ladders can be pinned), i.e. not before late February unless holiday gaps add days.

## Caveats
- The 12-25 closed block has 232 closed windows and the biggest is +0.48c; the thing the desk saw is not a closed-perp, no-print move in this ledger.
- Crossing noise: rungs 1c apart (sometimes 2c, 3.36/3.38 on 12-22), linear-in-mid interpolation, rung-set changes on 12-23 (16 -> 19 -> 23 rungs). A 0.5c threshold is near that noise on thin frames.
- Prints: "no print" uses ledger timestamps (when the engine recorded the print), not AAA's publication time, which may be earlier.
- W-28 final print is pending (12-28), so the final-print column is empty for every episode; W-21 had no episode.
- Post-hoc features (print exclusion, warm-up, 3h06m tolerance) were set after seeing the 12-25 path; they are frozen from here, but the 12-25 data cannot validate them.
