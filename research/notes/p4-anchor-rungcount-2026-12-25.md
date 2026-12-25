# P4 daily-anchor error vs usable-rung count (KXAAAGASD), 2026-12-25, data tick 269 (16:43Z frame)

Paper only, read-only on `data/`, measurement only, **no edge claimed, no threshold tuned** (three rung buckets and three time buckets, nothing else tried).
Script `research/notes/p4-anchor-rungcount-2026-12-25.py` (`python3 -I ...py > ...out.txt`, deterministic, two runs have equal md5); every number below is in
`p4-anchor-rungcount-2026-12-25.out.txt` (section 1 = every event frame). Crossing = `p4_gas_ladder_drift.crossing` imported unchanged, rungs built as the bot's
`open_events` builds them (`rung_value`: mid if two-sided, else a bid >= 0.5). Frames: `engine.panel`, ok only, ts >= 12-20 00:00Z (268 frames, 174 daily-event frames).

## What "actual" is
`settle_values.json` `v` exists for D-20..D-25, so **v is the actual for every scored event; the settled-bracket fallback was never needed** (v lies inside the
settled bracket for all six). D-26 is still open: its 8 frames have no actual and are in no error table. Error = crossing - v, cents.
Jump error = (crossing_this - crossing_prior-day same wall-clock, +-15 min) - (v_this - v_prior).

## Independent events are the sample
6 scored events: D-20 (only 10 frames, 00:06-04:40Z on 12-20; 2 of them have a crossing; its listing frame is before the ledger, so its minutes-since-listing are
censored and it is dropped from the time table), D-21, D-22, D-23, D-24, D-25. Frames of one event are serially dependent (30-min cadence). Every bucket below
is backed by 2-5 events, so **every bucket is underpowered**; "ev-wtd" = mean over events of each event's own mean |error| in the bucket.

## Per event (the real unit)
| event | frames / scored | usable rungs | first frame: usable / err | first frame with 11+: minutes / err | last err | max abs err (usable, time) | large frames (<=10 / 11+) |
|---|---|---|---|---|---|---|---|
| D-20 | 10 / 2 | 7-8 | 7 / no crossing | never | +0.00 | +0.01 | 0 / 0 |
| D-21 | 31 / 26 | 8-9 | 9 / -0.20 | never | -0.22 | -0.29 (9, 22:29Z) | 0 / 0 |
| D-22 | 32 / 32 | 3-13 | 3 / **-1.79** | 31 / **-1.72** | +0.18 | -1.79 (3, 13:05Z) | **1 / 6** |
| D-23 | 31 / 31 | 4-15 | 4 / +0.57 | 32 / +0.43 | -0.08 | +0.57 (4, 13:08Z) | 0 / 0 |
| D-24 | 31 / 31 | 7-12 | 7 / +0.89 | 31 / +0.70 | -0.12 | +0.89 (7, 13:11Z) | 0 / 0 |
| D-25 | 31 / 31 | 8-10 | 10 / -0.12 | never | -0.11 | -0.34 (9, 13:41Z) | 0 / 0 |
| D-26 | 8 / 0 (open) | 4-10 | 4 / n.a. | never | n.a. | n.a. | n.a. |

## Error by usable-rung count (153 scored frames, 6 events; cents)
| usable | n frames | n events | mean | mean abs | max | ev-weighted abs | frames with abs >= 1.10c (events) |
|---|---|---|---|---|---|---|---|
| <=5 | 2 | 2 (D-22, D-23) | -0.61 | 1.18 | -1.79 | 1.18 | 1 (1) |
| 6-10 | 87 | 4 (D-20 n=2, D-21, D-24, D-25) | -0.13 | 0.17 | +0.89 | 0.13 | 0 (0) |
| 11+ | 64 | 3 (D-22, D-23, D-24) | -0.07 | 0.34 | -1.72 | 0.41 | 6 (1) |
| all | 153 | 6 | -0.11 | 0.25 | -1.79 | 0.21 | 7 (1) |

Events per bucket: <=5 = D-22 (1 frame), D-23 (1); 6-10 = D-20 (2), D-21 (26), D-24 (28), D-25 (31); 11+ = D-22 (31), D-23 (30), D-24 (3). The buckets are almost disjoint by event, so the rung-count effect and the event effect cannot be separated.
(13 further frames with 6-10 usable rungs have no crossing and are not scored: D-20 8, D-21 5.)

## Error by minutes since first listing (D-20 excluded: censored; 151 frames, 5 events; cents)
| minutes | n frames | n events | mean | mean abs | max | frames abs >= 1.10c (events) |
|---|---|---|---|---|---|---|
| <30 | 5 | 5 | -0.13 | 0.71 | -1.79 | 1 (1) |
| 30-120 | 15 | 5 | -0.22 | 0.63 | -1.72 | 3 (1) |
| >120 | 131 | 5 | -0.10 | 0.20 | -1.50 | 3 (1) |
Including D-20 with minutes taken from the market's own `open` field puts its 2 scored frames in ">120" (133 frames, 6 events, mean abs 0.20): no change.
Cross-tab (rungs x minutes, frames / events | mean abs c): <=5 & <30: 2/2 | 1.18; 6-10 & <30: 3/3 | 0.40; 6-10 & 30-120: 6/2 | 0.25; 6-10 & >120: 76/3 | 0.16;
11+ & 30-120: 9/3 | 0.88; 11+ & >120: 55/2 | 0.25. **Rung count and age are confounded** (fuller ladders are mostly later frames); the 11+ & 30-120 cell is the worst
populated cell after the sparse ones, and it is D-22 plus the D-23/D-24 first-hour reads (+0.4 to +0.7c).

## Day-over-day anchor jump by usable-rung count of THIS frame (cents)
Raw jump = what a "the anchor moved" exit sees. 127 frames have a prior-day partner (D-22..D-26; D-21 has none: the ledger starts 12-19 23:36Z; D-26 is included in the raw table).
| usable | frames | events | mean jump | mean abs jump | max | frames abs >= 1.10c (events) |
|---|---|---|---|---|---|---|
| <=5 | 3 | 3 | +0.89 | 1.26 | +3.22 | 1 (1) |
| 6-10 | 66 | 3 | -0.58 | 0.64 | -1.52 | 5 (1) |
| 11+ | 58 | 3 | +1.06 | 1.15 | +3.01 | 31 (2) |
| all | 127 | 5 | +0.21 | 0.89 | +3.22 | 37 (3) |

Jump error = raw jump minus the realised change in the print (119 frames, D-22..D-25; D-26 has no v):
| usable (this frame) | frames | events | mean | mean abs | max | ev-weighted abs | frames abs >= 1.10c (events) |
|---|---|---|---|---|---|---|---|
| <=5 | 2 | 2 | +0.39 | 1.97 | +2.36 | 1.97 | 2 (2) |
| 6-10 | 59 | 2 | -0.18 | 0.21 | -1.03 | 0.21 | 0 (0) |
| 11+ | 58 | 3 | +0.20 | 0.57 | +2.15 | 0.43 | 13 (2) |
| all | 119 | 4 | +0.01 | 0.42 | +2.36 | 0.42 | 15 (2) |
Same error bucketed by min(this frame, prior-day frame) usable: <=5: 3 frames / 3 events, mean abs 1.42, 2 large; 6-10: 83 / 3, 0.30, 5 large (1 event); 11+: 33 / 2, 0.61, 8 large (1 event).
Where the large jump errors come from: D-23's 13:08-16:45Z frames read +0.2 to +0.6c off on their own (15 rungs at 13:40Z, err +0.43c), but the prior-day partner (D-22 at the same
clock, 11-12 rungs) was **-1.2 to -1.5c off**, so the jump error (+1.2 to +2.4c) is inherited from a prior-day anchor that already had 11+ rungs.

## The decision: would "act on the anchor only when it has >= 11 usable rungs" have removed the large errors?
(large = abs error >= 1.10c, the flag the dod note used; fixed before looking.)
- **Level error:** 7 of 153 scored frames are large, **all in one event (D-22)**. The rule removes 1 of the 7 (the 13:05Z frame, 3 rungs, -1.79c). The other 6 (13:35Z-16:08Z,
  11-12 usable rungs, -1.72, -1.67, -1.48, -1.50, -1.45, -1.30c) are NOT removed, and 11+ rungs was reached at 31 minutes. Events whose large errors the rule removes entirely: **0 of 1**.
- The other first-listing misses the PM cited (D-23 +0.57c with 4 rungs, D-24 +0.89c with 7) are below 1.10c and are removed by the rule; D-21 (9 rungs) and D-25 (10) were small and are also skipped.
  All 5 first frames are skipped by the rule; 3 of the 6 scored events (D-20, D-21, D-25) never reach 11 usable rungs in a recorded frame, so the rule would never let the bot act on those days at all.
- **Jump error:** 15 large frames in 2 events (D-22, D-23): 2 are <=10 rungs, **13 are 11+** (the rule removes 2, keeps 13). With the both-frames rule (min of the two reads >= 11) 8 large frames in 1 event (D-23) remain.

**Verdict.** On the data on file the rung-count rule would not have removed the large errors: the only large level error (D-22, about -1.5c for the first three hours) persisted at 11-12 usable rungs, and the large
day-over-day jump errors on D-23 are mostly inherited from that same D-22 anchor read at 11-12 rungs. What the rule would have removed is the smaller (0.4-0.9c) first-listing misses on D-23/D-24 and the 3-rung D-22 frame; it would also have
suppressed the anchor entirely on 3 of 6 events. The sparse 13Z ladder is noisier (mean abs 1.18c at <=5 rungs vs 0.17c at 6-10, 0.34c at 11+), but that rests on 2 frames from 2 events, so it is a hint, not a finding.
Every bucket has fewer than 5 independent events, there is one large-error event in total, and the "large error" is a single day's market view being 1.5c from the eventual AAA print (consistent with a real overnight price move
that the ladder priced late, not with rung sparsity). Stated plainly: this does not show the rule helps or hurts; it shows rung count alone would not have caught the one big miss.

## Could not verify / caveats
- **Usable rungs here are rungs recorded in the frame.** `engine/runner.py` `_compact` keeps a row only if vol24 > 0 or held/watched or `frame_keeps`; KXAAAGASD is not in `recorder.frame_keep_series`
  (config/fund.json:271). So a fresh listing shows few rungs partly because few have traded yet. The live bot may see more rungs than the frame holds; I could not check the live `ctx.markets` count. The nogap replay matched 6 of 6 live fills on these frames, which suggests (not proves) the bot saw the same rows.
  This also means rung count in a frame partly measures "how many rungs have traded", i.e. time since listing, so the rung and time tables are not independent evidence.
- 13 frames (D-20, D-21: one-sided pinned ladders) have no crossing and are not in any error statistic; "mean abs" in the 6-10 bucket is for frames that have one.
- Bucket event counts are "events with at least one scored frame in the bucket"; an event can sit in more than one bucket (D-22, D-23, D-24 do).
- D-20 has no listing frame and only 2 scored frames; D-21 has no prior-day partner; D-26 is open (8 frames, no actual). The n here is 6 events over one week, one price regime (3.33-3.36), Christmas week.
- The error is against the final AAA print `v` (engine-derived); I did not re-derive v from AAA. The ladder crossing is a market median at the time, so a "large error" can be a real later price move rather than a stale quote.
- I did not run the bot or test its exit rule; nothing in this note says the rule is or is not profitable.
