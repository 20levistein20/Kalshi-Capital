# P4 daily-anchor roll study (KXAAAGASD), 2026-12-25 — read-only research helper note

Question: how often does the daily anchor (crossing of the next-listed KXAAAGASD ladder) move >= 1.10c ($0.011) at the
day-to-day roll, and how big is the usual same-day drift from ~13Z to the close? Everything marked **[C]** was computed by
`research/notes/p4-daily-anchor-dod-2026-12-25.py` (rerun it to reproduce); **[R]** was only read from a file or the desk note.

## Bottom line
- **n is far too small to claim a frequency.** Fixed-clock rolls: n = 5 (12-20 -> 12-25), 2 flagged >= 1.10c (-1.51c, +3.14c).
  Wilson 95% interval for 2/5 is about 12%-77%; the 5 days are consecutive (serially dependent), one week, one price regime
  (3.33-3.36), Christmas week. Report it as "2 of 5, uninformative", not as 40%. [C]
- Same-day drift, 13Z read -> last pre-close read (n = 5 events): -0.05, +1.89, -0.70, -1.03, -0.02c (mean |.| 0.74c, median 0.70c;
  1 of 5 >= 1.10c). 13Z -> 14Z read (n = 6): 0.00, +0.02, -0.11, -0.42, -0.10, +0.07c (all < 0.5c, mean |.| 0.12c). [C]
- **Structural fact for P-06's exit:** a daily event is open only 13:00Z (day before its date) -> 04:59Z (its date). Between ~05Z
  and 13Z NO daily ladder is open (the nearest frame to 12:00Z carries zero D events on all 6 days), so the anchor does not
  "roll" on the clock: it disappears for ~8h and reappears at ~13:05-13:19Z as a brand-new event. There is no 12Z reading to take. [C]
- The first frame after listing is a sparse, wide-spread ladder (3-10 rungs vs 11-17 thirty minutes later), so a 13Z read is the
  noisiest read of the day (see D23: 3.3649 at 13:08Z, 3.3634 at 13:40Z, rung 3.365 quoted 0.31/0.68). [C]

## Data and assumptions
- `panel.frames(data, start=2026-12-19 00:00Z)`: 264 frames, 12-19 23:36Z -> 12-25 14:09Z. 12-19 has ONE frame (23:36Z), 12-20..24 have 47
  (30-min cadence), 12-25 has 28 so far. One gap of 46.6 min (12-21 01:03Z). No day without frames; 12-19 is effectively absent. [C]
- Crossing = linear in the rung YES **mid** between the first adjacent pair (full sorted strike list) with mid >= 0.5 then mid < 0.5;
  **both** rungs need yb AND ya, else the frame does not qualify. The older rungs of a pinned ladder are bid-only (0.98/0.99, no ask) or
  ask-only (0.01), which is why D20/D21 qualify rarely. Rungs are `K:KXAAAGASD-<date>-<strike>`, strike from `strike.floor`, spacing 0.005
  (frames sometimes lack a rung, so a straddle can span 0.01). [C]
- Cross-check vs the strategy: `p4_gas_ladder_drift.crossing` uses probit-linear interpolation and accepts a one-sided bid >= 0.5 as the
  rung value. I computed it too ("S-style" counts below). On 12-25 it differs from my linear value by < 0.1c. [C]
- Reproduction of the desk note: D26 at 13:08Z = 3.3479 (S-style 3.3480; note said 3.3481); at 14:09Z = 3.3486 (note said "about 3.350" — I get
  0.14c lower); W-28 at 13:08Z = 3.3399 (matches the note), 14:09Z = 3.3422 (note ~3.342, matches). [C]
- "Nearest frame to a clock time" = the frame closest in time-of-day, among frames on the event's listing day, within 30 min. Day n anchor
  A(n) = crossing at the clock time of the open daily on day n (that is the event dated n+1). Jump = A(n) - A(n-1). Event D20 was listed
  12-19 13:00Z but data starts 23:36Z, so A(12-19) does not exist: first jump is 12-20 -> 12-21.
- Last pre-close read = last frame with ts < close that qualifies (closes are 04:59Z); it can be hours stale (listed).

## (1)(2) Per event [C]  (frames = frames with the event listed; qual = two-sided straddle frames; S = S-style frames)
| event | listed (first frame) | frames | qual | S | rungs | first qual read | 13Z read (rungs) | 14Z read | last qual read | last S-style |
|---|---|---|---|---|---|---|---|---|---|---|
| D20 | 12-19 23:36Z (listed 13:00Z, before data) | 11 | 1 | 2 | 13-14 | 3.3425 (00:37Z) | none | none | 3.3425 (00:37Z) | 3.3424 (02:08Z) |
| D21 | 12-20 13:19Z | 31 | 17 | 26 | 10-12 | 3.3380 | 3.3380 (10) | 3.3380 | 3.3375 (12-21 00:01Z) | 3.3381 (04:54Z) |
| D22 | 12-21 13:05Z | 32 | 32 | 32 | 3-15 | 3.3336 | 3.3336 (3) | 3.3338 | 3.3525 (04:57Z) | 3.3524 |
| D23 | 12-22 13:08Z | 31 | 31 | 31 | 4-17 | 3.3649 | 3.3649 (4) | 3.3639 | 3.3580 (04:31Z) | 3.3584 |
| D24 | 12-23 13:11Z | 31 | 31 | 31 | 7-14 | 3.3630 | 3.3630 (7) | 3.3588 | 3.3526 (04:30Z) | 3.3529 |
| D25 | 12-24 13:11Z | 31 | 31 | 31 | 10-12 | 3.3479 | 3.3479 (10) | 3.3469 | 3.3477 (04:30Z) | 3.3481 |
| D26 | 12-25 13:08Z | 3 | 3 | 3 | 5-11 | 3.3479 | 3.3479 (5) | 3.3486 (14:09Z) | open (still listed, close 12-26 04:59Z) | 3.3486 |
Qualifying frames: 146 of 170 event-frames (86%); 24 misses are all D20 (10) and D21 (14), pinned ladders with one-sided straddle rungs.
The 13Z reading is the first frame in every case (listing lags 13:00Z by 5-19 min). Last read before close is ~29 min stale at best
(frames are every 30 min and the closing frame is ~04:30Z, the 04:57Z D22 frame is the exception).

## (3) Roll jumps  [C]
Fixed clock 13:00Z (nearest frame, which is the first listing frame), jump = A(n) - A(n-1):
| roll | from -> to | jump | flag >= 1.10c |
|---|---|---|---|
| 12-20 -> 12-21 | D21 3.3380 (10 rungs) -> D22 3.3336 (3 rungs) | -0.45c | no |
| 12-21 -> 12-22 | D22 3.3336 (3) -> D23 3.3649 (4) | +3.14c | **yes** |
| 12-22 -> 12-23 | D23 3.3649 (4) -> D24 3.3630 (7) | -0.20c | no |
| 12-23 -> 12-24 | D24 3.3630 (7) -> D25 3.3479 (10) | -1.51c | **yes** |
| 12-24 -> 12-25 | D25 3.3479 (10) -> D26 3.3479 (5) | +0.00c | no |
n = 5, flagged 2, mean |jump| 1.06c, median 0.45c.
Robustness (same rolls, later clocks, ladders fuller): 13:40Z -> -0.47, +3.02, -0.23, -1.52, +0.16c; 14:10Z -> -0.39, +3.01, -0.51, -1.19, +0.17c.
Same 2 flagged at each clock (D22->D23 and D24->D25 days), mean |jump| 1.08c / 1.05c. The flag set does not depend on the clock.
The big +3c day is real, not a sparse-ladder artefact: D22 ended at 3.3525 (it drifted +1.89c after 13Z) and D23 listed at ~3.364.
The roll the bot actually sees (last qualifying D(n) read -> first qualifying D(n+1) read, 8-13h apart, D20/D21 sources are stale
by 4-5h): D20->D21 -0.45c, D21->D22 -0.39c, D22->D23 +1.25c (flag), D23->D24 +0.50c, D24->D25 -0.47c, D25->D26 +0.02c; n = 6, 1 flagged.
12Z clock: not computable (no open daily at 12Z on any day). Nothing between 12-19 and 12-20 13Z.

## (4) Same-day drift of each event after its 13Z read  [C]
| event | 13Z read | to 14Z | to last qual read | largest excursion from 13Z read (qual frames after) |
|---|---|---|---|---|
| D21 | 3.3380 | 0.00c | -0.05c (stale: 00:01Z) | -0.05c (16) |
| D22 | 3.3336 | +0.02c | +1.89c | +1.89c (31) |
| D23 | 3.3649 | -0.11c | -0.70c | -0.72c (30) |
| D24 | 3.3630 | -0.42c | -1.03c | -1.03c (30) |
| D25 | 3.3479 | -0.10c | -0.02c | -0.20c (30) |
| D26 | 3.3479 | +0.07c | +0.07c (14:09Z, so far) | +0.07c (2) |
D26 so far (13:08Z -> 14:09Z): +0.07c. Intraday it is quiet for the first hour and moves late (D22, D24 moved most of their drift after 14Z).
n = 5 closed events; 1 of 5 reached 1.10c, 1 more (D24) reached 1.03c. Too few to say the drift tail frequency either.

## (5) One-day-ahead error vs settlement  [C from panel.outcomes; settle value v is [R] engine-derived from settle_values.json]
Bucket = (highest rung paid 1, lowest rung paid 0]; error = distance from the crossing to the bucket (0 if inside); "vs v" = crossing - v.
| event | settled bucket | v [R] | last read -> dist / vs v | 13Z read -> dist / vs v |
|---|---|---|---|---|
| D20 | (3.340, 3.345] | 3.3424 | 3.3425 -> 0.00 / +0.01c | none |
| D21 | (3.340, 3.345] | 3.3403 | 3.3375 -> 0.25c / -0.28c | 3.3380 -> 0.20c / -0.23c |
| D22 | (3.350, 3.355] | 3.3506 | 3.3525 -> 0.00 / +0.19c | 3.3336 -> 1.64c / -1.70c |
| D23 | (3.355, 3.360] | 3.3592 | 3.3580 -> 0.00 / -0.12c | 3.3649 -> 0.49c / +0.57c |
| D24 | (3.350, 3.355] | 3.3541 | 3.3526 -> 0.00 / -0.15c | 3.3630 -> 0.80c / +0.89c |
| D25 | no outcome on file at sync (closed 04:59Z today) | | | |
| D26 | open | | | |
Last pre-close read: inside the bucket 4 of 5 (D21 0.25c outside), mean |vs v| 0.15c. 13Z read: inside 0 of 4, mean |vs v| 0.85c, one >= 1.10c
(D22 -1.70c). So the one-day-ahead (~16h) error of the 13Z anchor is on the order of the 1.10c threshold; realised settlements
moved -0.21, +1.03, +0.86, -0.51c day to day (v differences, n = 4, [R]-derived). Rung count per settled event is 12-17.

## Could not verify / caveats
- 13Z anchor is a function of a sparse first frame; D22 read straddled a 0.01-wide gap (3.33 -> 3.34, no 3.335 rung) and D23 had a 0.31/0.68 quote.
- Settle value v and "no outcome for D25" are what the synced data holds today; D25 may settle after this sync.
- I did not rerun the strategy bot, test its exit rule on these days, or check whether the engine's own `anchor` memory matches (no strategy memory read).
- No claim here that the anchor roll is or is not tradable; only the measured sizes above. Nothing under data/, engine/, fund/, config/, scripts/, tests/ touched.
